"""
Command-line interface for the task manager
"""

import argparse
import sys
from datetime import datetime, date
from typing import List, Optional
from pathlib import Path
import textwrap
import traceback
import json

from .models import Task, TaskStatus, TaskPriority
from .storage import TaskStorage
from .exceptions import TaskManagerError
from .export_import import TaskExporter, TaskImporter, ExportFormat, get_default_export_path


class TaskCLI:
    """Main CLI interface for the task manager"""
    
    def __init__(self, storage: TaskStorage):
        self.storage = storage
    
    def run(self):
        """Run the CLI"""
        parser = argparse.ArgumentParser(
            description='Task Manager CLI',
            formatter_class=argparse.RawDescriptionHelpFormatter,
            epilog=textwrap.dedent('''
Examples:
  task add "Buy groceries" --description "Milk, eggs, bread"
  task add "Call mom" --priority high --due 2024-01-15 --category work --tag urgent
  task list
  task list --status completed
  task list --priority high
  task list --category work
  task list --tag urgent
  task show <task-id>
  task update <task-id> --status completed
  task update <task-id> --add-tag important --category personal
  task delete <task-id>
  task subtask <task-id> add "Buy milk"
  task subtask <task-id> toggle <subtask-id>
  task categories
  task tags
  task overlay
''')
        )
        
        # Main subcommands
        subparsers = parser.add_subparsers(dest='command', help='Available commands')
        
        # Add command
        add_parser = subparsers.add_parser('add', help='Add a new task')
        add_parser.add_argument('title', help='Task title')
        add_parser.add_argument('-d', '--description', help='Task description', default='')
        add_parser.add_argument('-p', '--priority', 
                               choices=['low', 'medium', 'high', 'critical'],
                               default='medium',
                               help='Task priority (default: medium)')
        add_parser.add_argument('--due', 
                               type=self.parse_date,
                               help='Due date (YYYY-MM-DD)')
        add_parser.add_argument('-c', '--category', 
                               action='append',
                               default=[],
                               help='Task category (can be used multiple times)')
        add_parser.add_argument('-t', '--tag', 
                               action='append',
                               default=[],
                               help='Task tag (can be used multiple times)')
        
        # List command
        list_parser = subparsers.add_parser('list', help='List tasks')
        list_parser.add_argument('-s', '--status',
                                choices=['pending', 'in_progress', 'completed', 'archived'],
                                help='Filter by status')
        list_parser.add_argument('-p', '--priority',
                                choices=['low', 'medium', 'high', 'critical'],
                                help='Filter by priority')
        list_parser.add_argument('--overdue', action='store_true', 
                                help='Show only overdue tasks')
        list_parser.add_argument('-a', '--all', action='store_true',
                                help='Show all tasks including archived')
        list_parser.add_argument('--short', action='store_true',
                                help='Show short summary')
        list_parser.add_argument('--category', 
                                help='Filter by category')
        list_parser.add_argument('--tag', 
                                help='Filter by tag')
        
        # Show command
        show_parser = subparsers.add_parser('show', help='Show task details')
        show_parser.add_argument('task_id', help='Task ID')
        
        # Update command
        update_parser = subparsers.add_parser('update', help='Update a task')
        update_parser.add_argument('task_id', help='Task ID')
        update_parser.add_argument('-t', '--title', help='New title')
        update_parser.add_argument('-d', '--description', help='New description')
        update_parser.add_argument('-p', '--priority',
                                  choices=['low', 'medium', 'high', 'critical'],
                                  help='New priority')
        update_parser.add_argument('-s', '--status',
                                  choices=['pending', 'in_progress', 'completed', 'archived'],
                                  help='New status')
        update_parser.add_argument('--due',
                                  type=self.parse_date,
                                  help='New due date (YYYY-MM-DD)')
        update_parser.add_argument('-c', '--category', 
                                   action='append',
                                   default=[],
                                   help='Add task category (can be used multiple times)')
        update_parser.add_argument('--rm-category', 
                                   action='append',
                                   default=[],
                                   help='Remove task category (can be used multiple times)')
        update_parser.add_argument('--clear-categories', 
                                   action='store_true',
                                   help='Remove all categories from task')
        update_parser.add_argument('--add-tag', 
                                   action='append',
                                   default=[],
                                   help='Add task tag (can be used multiple times)')
        update_parser.add_argument('--rm-tag', 
                                   action='append',
                                   default=[],
                                   help='Remove task tag (can be used multiple times)')
        update_parser.add_argument('--clear-tags', 
                                   action='store_true',
                                   help='Remove all tags from task')
        
        # Delete command
        delete_parser = subparsers.add_parser('delete', help='Delete a task')
        delete_parser.add_argument('task_id', help='Task ID')
        delete_parser.add_argument('-f', '--force', action='store_true',
                                  help='Force delete without confirmation')
        
        # Categories command
        subparsers.add_parser('categories', help='List all available categories')
        
        # Tags command
        subparsers.add_parser('tags', help='List all available tags')
        
        # Export command
        export_parser = subparsers.add_parser('export', help='Export tasks to file')
        export_parser.add_argument('--format', choices=[ExportFormat.JSON, ExportFormat.CSV, ExportFormat.TXT],
                                  default=ExportFormat.JSON, help='Export format (default: json)')
        export_parser.add_argument('--output', '-o', help='Output file path (default: auto-generated)')
        export_parser.add_argument('--all', action='store_true',
                                  help='Export all tasks including archived')
        
        # Import command
        import_parser = subparsers.add_parser('import', help='Import tasks from file')
        import_parser.add_argument('file', nargs='?', help='File to import (if not provided, prompts for path)')
        import_parser.add_argument('--format', choices=[ExportFormat.JSON, ExportFormat.CSV],
                                  help='File format (auto-detected if not provided)')
        import_parser.add_argument('--force', '-f', action='store_true',
                                  help='Force import without confirmation')
        
        # Status command
        status_parser = subparsers.add_parser('stats', help='Show task statistics')

        # Subtask command
        subtask_parser = subparsers.add_parser('subtask', help='Manage subtasks of a task')
        subtask_parser.add_argument('task_id', help='Task ID')
        subtask_parser.add_argument('action', choices=['list', 'add', 'toggle', 'rm'],
                                    help='list: show subtasks, add: add one, toggle: flip done, rm: remove')
        subtask_parser.add_argument('value', nargs='?',
                                    help='Subtask title (add) or subtask ID/prefix (toggle, rm)')

        # Overlay command
        subparsers.add_parser('overlay', help='Launch the always-on-top overlay showing the current task')

        # Notification commands
        notify_parser = subparsers.add_parser('notify', help='Manage notifications')
        notify_subparsers = notify_parser.add_subparsers(dest='notify_command', help='Notification commands')
        
        # notify on - Enable notifications
        notify_on_parser = notify_subparsers.add_parser('on', help='Enable notifications')
        
        # notify off - Disable notifications
        notify_off_parser = notify_subparsers.add_parser('off', help='Disable notifications')
        
        # notify test - Send a test notification
        notify_test_parser = notify_subparsers.add_parser('test', help='Send a test notification')
        
        # notify start - Start the notification monitor (background process)
        notify_start_parser = notify_subparsers.add_parser('start', help='Start the notification monitor')
        
        # notify stop - Stop the notification monitor
        notify_stop_parser = notify_subparsers.add_parser('stop', help='Stop the notification monitor')
        
        # notify status - Show notification status
        notify_status_parser = notify_subparsers.add_parser('status', help='Show notification status')
        
        # notify config - Initialize notification config file
        notify_config_parser = notify_subparsers.add_parser('config', help='Create default notification config file')

        args = parser.parse_args()
        
        if not args.command:
            parser.print_help()
            return
        
        # Handle each command
        if args.command == 'add':
            self.handle_add(args)
        elif args.command == 'list':
            self.handle_list(args)
        elif args.command == 'show':
            self.handle_show(args)
        elif args.command == 'update':
            self.handle_update(args)
        elif args.command == 'delete':
            self.handle_delete(args)
        elif args.command == 'export':
            self.handle_export(args)
        elif args.command == 'import':
            self.handle_import(args)
        elif args.command == 'categories':
            self.handle_categories(args)
        elif args.command == 'tags':
            self.handle_tags(args)
        elif args.command == 'stats':
            self.handle_stats(args)
        elif args.command == 'subtask':
            self.handle_subtask(args)
        elif args.command == 'overlay':
            self.handle_overlay(args)
        elif args.command == 'notify':
            self.handle_notify(args)
        else:
            parser.print_help()
    
    @staticmethod
    def _print_error(message: str):
        """Print an error message (stdout, like main()'s generic error handler)"""
        print(f"Error: {message}")

    @staticmethod
    def parse_date(date_string: str) -> date:
        """Parse a date string in YYYY-MM-DD format"""
        try:
            return datetime.strptime(date_string, '%Y-%m-%d').date()
        except ValueError:
            raise argparse.ArgumentTypeError(f"Invalid date format: {date_string}. Use YYYY-MM-DD")
    
    @staticmethod
    def parse_priority(priority_string: str) -> TaskPriority:
        """Parse a priority string"""
        return TaskPriority(priority_string)
    
    @staticmethod
    def parse_status(status_string: str) -> TaskStatus:
        """Parse a status string"""
        return TaskStatus(status_string)
    
    def handle_add(self, args):
        """Handle the add command"""
        priority = TaskPriority(args.priority)
        task = Task(
            title=args.title,
            description=args.description,
            priority=priority,
            due_date=args.due,
            categories=args.category,
            tags=args.tag
        )
        self.storage.add_task(task)
        print(f"Task added successfully!")
        print(f"  ID: {task.id}")
        print(f"  Title: {task.title}")
        print(f"  Priority: {task.priority.value}")
        if task.due_date:
            print(f"  Due: {task.due_date}")
        if task.categories:
            print(f"  Categories: {', '.join(task.categories)}")
        if task.tags:
            print(f"  Tags: {', '.join(task.tags)}")
    
    def handle_list(self, args):
        """Handle the list command"""
        tasks = self.storage.get_all_tasks()
        
        # Apply filters
        if args.overdue:
            tasks = self.storage.get_overdue_tasks()
        elif args.status:
            status = TaskStatus(args.status)
            tasks = [t for t in tasks if t.status == status]
        elif args.priority:
            priority = TaskPriority(args.priority)
            tasks = [t for t in tasks if t.priority == priority]
        elif args.category:
            tasks = self.storage.get_tasks_by_category(args.category)
        elif args.tag:
            tasks = self.storage.get_tasks_by_tag(args.tag)
        
        # Don't show archived tasks unless --all is specified
        if not args.all:
            tasks = [t for t in tasks if t.status != TaskStatus.ARCHIVED]
        
        # Apply additional filters (can be combined)
        if args.category and not args.overdue and not args.status and not args.priority and not args.tag:
            # Already filtered above, but in case it was set alongside others
            tasks = [t for t in tasks if args.category in t.categories]
        if args.tag and not args.overdue and not args.status and not args.priority and not args.category:
            # Already filtered above, but in case it was set alongside others
            tasks = [t for t in tasks if args.tag in t.tags]
        
        if not tasks:
            print("No tasks found.")
            return
        
        if args.short:
            self.print_short_list(tasks)
        else:
            self.print_detailed_list(tasks)
    
    def print_short_list(self, tasks: List[Task]):
        """Print a short summary of tasks"""
        print(f"\n{'ID':<36} {'Title':<30} {'Priority':<10} {'Status':<15} {'Due':<12}")
        print("-" * 100)
        
        for task in tasks:
            due_str = task.due_date.isoformat() if task.due_date else "-"
            priority_str = task.priority.value[:3].upper()  # "LOW" -> "LOW"
            print(f"{task.id[:8]}...{' ':<24} {task.title[:28]:<30} {priority_str:<10} {task.status.value:<15} {due_str:<12}")
        
        print(f"\nTotal: {len(tasks)} tasks")
    
    def print_detailed_list(self, tasks: List[Task]):
        """Print a detailed list of tasks"""
        from datetime import datetime, date
        today = date.today()
        
        for i, task in enumerate(tasks, 1):
            due_str = task.due_date.strftime('%Y-%m-%d') if task.due_date else "No due date"
            overdue = task.due_date and task.due_date < today and task.status != TaskStatus.COMPLETED
            
            print(f"\n{i}. {task.title}")
            print(f"   ID: {task.id}")
            print(f"   Status: {task.status.value.upper()}")
            print(f"   Priority: {task.priority.value.upper()}")
            print(f"   Due: {due_str}" + (" (OVERDUE!)" if overdue else ""))
            print(f"   Created: {task.created_at.strftime('%Y-%m-%d %H:%M')}")
            if task.categories:
                print(f"   Categories: {', '.join(task.categories)}")
            if task.tags:
                print(f"   Tags: {', '.join(task.tags)}")
            if task.subtasks:
                done, total = task.subtask_progress()
                print(f"   Subtasks: {done}/{total} done")
            if task.description:
                print(f"   Description: {task.description}")

    def handle_show(self, args):
        """Handle the show command"""
        task = self.storage.get_task(args.task_id)
        if not task:
            print(f"Task with ID '{args.task_id}' not found.")
            return
        
        self.print_task_details(task)
    
    def print_task_details(self, task: Task):
        """Print detailed task information"""
        from datetime import date
        today = date.today()
        
        print(f"\n{'='*50}")
        print(f"  {task.title}")
        print(f"{'='*50}")
        print(f"ID:          {task.id}")
        print(f"Status:      {task.status.value.upper()}")
        print(f"Priority:    {task.priority.value.upper()}")
        print(f"Created:     {task.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Updated:     {task.updated_at.strftime('%Y-%m-%d %H:%M:%S')}")
        
        due_str = task.due_date.strftime('%Y-%m-%d') if task.due_date else "Not set"
        overdue = task.due_date and task.due_date < today and task.status != TaskStatus.COMPLETED
        print(f"Due Date:    {due_str}" + (" (OVERDUE!)" if overdue else ""))
        
        if task.description:
            print(f"\nDescription:")
            print(f"  {task.description}")
        
        if task.categories:
            print(f"\nCategories: {', '.join(task.categories)}")
        
        if task.tags:
            print(f"Tags: {', '.join(task.tags)}")
        else:
            print(f"\nDescription: (No description)")

        done, total = task.subtask_progress()
        if total:
            print(f"\nSubtasks ({done}/{total}):")
            for s in task.subtasks:
                mark = "x" if s.completed else " "
                print(f"  [{mark}] {s.title}  (id: {s.id[:8]}...)")

    def handle_subtask(self, args):
        """Handle the subtask command: list / add / toggle / rm"""
        task = self.storage.get_task(args.task_id)
        if not task:
            print(f"Task with ID '{args.task_id}' not found.")
            return

        action = args.action
        if action == 'list':
            done, total = task.subtask_progress()
            print(f"\nSubtasks of '{task.title}' ({done}/{total}):")
            if not task.subtasks:
                print("  (none)")
            for s in task.subtasks:
                mark = "x" if s.completed else " "
                print(f"  [{mark}] {s.title}  (id: {s.id[:8]}...)")
        elif action == 'add':
            if not args.value:
                print('Usage: task subtask <task-id> add "subtask title"')
                return
            sub = self.storage.add_subtask(task.id, args.value)
            print(f"Subtask added: [{sub.id[:8]}...] {sub.title}")
        elif action in ('toggle', 'rm'):
            if not args.value:
                print(f"Usage: task subtask <task-id> {action} <subtask-id>")
                return
            if action == 'toggle':
                sub = self.storage.toggle_subtask(task.id, args.value)
                if sub:
                    state = "done" if sub.completed else "not done"
                    print(f"Subtask '{sub.title}' -> {state} [{sub.id[:8]}...]")
                else:
                    print(f"Subtask '{args.value}' not found in '{task.title}'.")
            else:
                if self.storage.remove_subtask(task.id, args.value):
                    print(f"Subtask '{args.value}' removed from '{task.title}'.")
                else:
                    print(f"Subtask '{args.value}' not found in '{task.title}'.")

    def handle_update(self, args):
        """Handle the update command"""
        updates = {}
        has_updates = False
        
        if args.title:
            updates['title'] = args.title
            has_updates = True
        if args.description:
            updates['description'] = args.description
            has_updates = True
        if args.priority:
            updates['priority'] = TaskPriority(args.priority)
            has_updates = True
        if args.status:
            updates['status'] = TaskStatus(args.status)
            has_updates = True
        if args.due:
            updates['due_date'] = args.due
            has_updates = True
        
        # Handle categories
        task = self.storage.get_task(args.task_id)
        if not task:
            print(f"Task with ID '{args.task_id}' not found.")
            return
        
        # Apply category updates
        if args.category:
            for category in args.category:
                task.add_category(category)
            has_updates = True
        if args.rm_category:
            for category in args.rm_category:
                task.remove_category(category)
            has_updates = True
        if args.clear_categories:
            task.set_categories([])
            has_updates = True
        
        # Apply tag updates
        if args.add_tag:
            for tag in args.add_tag:
                task.add_tag(tag)
            has_updates = True
        if args.rm_tag:
            for tag in args.rm_tag:
                task.remove_tag(tag)
            has_updates = True
        if args.clear_tags:
            task.set_tags([])
            has_updates = True
        
        if not has_updates:
            print("No updates provided. Use -t, -d, -p, -s, --due, -c, --tag, etc. to specify updates.")
            return
        
        # Apply non-category/tag updates
        if updates:
            self.storage.update_task(args.task_id, updates)
        else:
            # Only category/tag updates - need to save
            self.storage.save()
        
        print("Task updated successfully!")
        self.print_task_details(task)
    
    def handle_delete(self, args):
        """Handle the delete command"""
        task = self.storage.get_task(args.task_id)
        if not task:
            print(f"Task with ID '{args.task_id}' not found.")
            return
        
        print(f"Are you sure you want to delete task '{task.title}'?")
        
        if args.force:
            confirmed = True
        else:
            response = input("Type 'yes' to confirm: ")
            confirmed = response.strip().lower() == 'yes'
        
        if confirmed:
            if self.storage.delete_task(args.task_id):
                print(f"Task '{task.title}' deleted successfully.")
            else:
                print("Failed to delete task.")
        else:
            print("Deletion cancelled.")
    
    def handle_export(self, args):
        """Handle the export command"""
        # Create exporter
        exporter = TaskExporter(self.storage)
        
        # Get tasks to export
        if args.all:
            tasks = self.storage.get_all_tasks()
        else:
            tasks = [t for t in self.storage.get_all_tasks() if t.status != TaskStatus.ARCHIVED]
        
        # Determine output path
        if args.output:
            output_path = args.output
        else:
            output_path = get_default_export_path(args.format)
        
        # Export tasks
        try:
            exporter.export(
                format_type=args.format,
                output_path=output_path,
                tasks=tasks
            )
            print(f"✓ Successfully exported {len(tasks)} tasks to '{output_path}'")
        except TaskManagerError as e:
            self._print_error(f"Export failed: {e}")
            sys.exit(1)
    
    def handle_import(self, args):
        """Handle the import command"""
        # Create importer
        importer = TaskImporter(self.storage)
        
        # Determine input file
        if args.file:
            input_path = args.file
        else:
            # Prompt for file path
            try:
                input_path = input("Enter file path to import: ").strip()
            except (KeyboardInterrupt, EOFError):
                print("\nImport cancelled.")
                sys.exit(130)
            
            if not input_path:
                self._print_error("No file path provided.")
                sys.exit(1)
        
        # Check if file exists
        if not Path(input_path).exists():
            self._print_error(f"File not found: {input_path}")
            sys.exit(1)
        
        # Ask for confirmation if not forced
        if not args.force:
            print(f"Are you sure you want to import tasks from '{input_path}'?")
            print("This may create duplicate tasks if not careful.")
            try:
                response = input("Type 'yes' to confirm: ")
                confirmed = response.strip().lower() == 'yes'
            except KeyboardInterrupt:
                print("\nImport cancelled.")
                sys.exit(130)
            
            if not confirmed:
                print("Import cancelled.")
                sys.exit(0)
        
        # Import tasks
        try:
            result = importer.import_tasks(input_path, args.format)
            
            print(f"✓ Import completed:")
            print(f"  - Imported: {result['imported']} tasks")
            print(f"  - Total in file: {result['total']} tasks")
            
            if result['errors']:
                print(f"  - Errors: {len(result['errors'])}")
                for error in result['errors'][:5]:  # Show first 5 errors
                    print(f"    • {error}")
                if len(result['errors']) > 5:
                    print(f"    ... and {len(result['errors']) - 5} more")
            
            if not result['success']:
                sys.exit(1)
                
        except TaskManagerError as e:
            self._print_error(f"Import failed: {e}")
            sys.exit(1)
    
    def handle_stats(self, args):
        """Handle the stats command"""
        all_tasks = self.storage.get_all_tasks()
        
        # Count by status
        status_counts = {
            status: len([t for t in all_tasks if t.status == status])
            for status in TaskStatus
        }
        
        # Count by priority
        priority_counts = {
            priority: len([t for t in all_tasks if t.priority == priority])
            for priority in TaskPriority
        }
        
        # Overdue tasks
        overdue_count = len(self.storage.get_overdue_tasks())
        
        print(f"\n{'='*40}")
        print(f"  TASK MANAGER STATISTICS")
        print(f"{'='*40}")
        print(f"Total Tasks: {len(all_tasks)}")
        print(f"\nBy Status:")
        for status, count in status_counts.items():
            print(f"  {status.value.upper():<12}: {count}")
        
        print(f"\nBy Priority:")
        for priority, count in priority_counts.items():
            print(f"  {priority.value.upper():<10}: {count}")
        
        print(f"\nOverdue Tasks: {overdue_count}")

    def handle_categories(self, args):
        """Handle the categories command: list all available categories"""
        categories = self.storage.get_all_categories()
        if not categories:
            print("No categories found.")
            return
        
        print(f"\nAvailable categories ({len(categories)}):")
        for i, category in enumerate(categories, 1):
            # Count tasks in this category
            task_count = len(self.storage.get_tasks_by_category(category))
            print(f"  {i}. {category} ({task_count} task(s))")

    def handle_tags(self, args):
        """Handle the tags command: list all available tags"""
        tags = self.storage.get_all_tags()
        if not tags:
            print("No tags found.")
            return
        
        print(f"\nAvailable tags ({len(tags)}):")
        for i, tag in enumerate(tags, 1):
            # Count tasks with this tag
            task_count = len(self.storage.get_tasks_by_tag(tag))
            print(f"  {i}. {tag} ({task_count} task(s))")

    def handle_overlay(self, args):
        """Handle the overlay command: launch the always-on-top GUI window"""
        import os
        
        # Check if display is available (for tkinter GUI)
        if 'DISPLAY' not in os.environ or not os.environ['DISPLAY']:
            print("Cannot start the overlay: No display available (DISPLAY not set)")
            print("The overlay requires a graphical display server (X11/Wayland).")
            print(f"Current DISPLAY: {os.environ.get('DISPLAY', '(not set)')}")
            return
        
        try:
            from .overlay import run_overlay
        except ImportError as e:
            print(f"Cannot start the overlay: {e}")
            print("The overlay requires tkinter (Python standard library with Tk support).")
            return
        
        print("Starting overlay... (Press Ctrl+C to stop)")
        print("Note: The overlay will block this terminal. Run it in a separate terminal or use 'python task.py overlay &'")
        run_overlay(self.storage.storage_file)

    def handle_notify(self, args):
        """Handle notification commands"""
        try:
            from .notifications import (
                NotificationManager,
                NotificationConfig,
                create_default_config,
                get_notification_config,
            )
        except ImportError as e:
            print(f"Notification system not available: {e}")
            print("Ensure notifications.py exists and tomli_w is installed (pip install tomli_w)")
            return

        if args.notify_command == 'on':
            self._enable_notifications()
        elif args.notify_command == 'off':
            self._disable_notifications()
        elif args.notify_command == 'test':
            self._send_test_notification()
        elif args.notify_command == 'start':
            self._start_notification_monitor()
        elif args.notify_command == 'stop':
            self._stop_notification_monitor()
        elif args.notify_command == 'status':
            self._show_notification_status()
        elif args.notify_command == 'config':
            create_default_config()
        else:
            print("Use: task notify <on|off|test|start|stop|status|config>")

    def _enable_notifications(self):
        """Enable notifications in the config file."""
        try:
            from .notifications import NotificationConfig, DEFAULT_CONFIG_PATH
            config = NotificationConfig.load()
            config.enabled = True
            config.save()
            print("Notifications enabled.")
            print(f"Edit {DEFAULT_CONFIG_PATH} to customize settings.")
        except Exception as e:
            print(f"Failed to enable notifications: {e}")

    def _disable_notifications(self):
        """Disable notifications in the config file."""
        try:
            from .notifications import NotificationConfig
            config = NotificationConfig.load()
            config.enabled = False
            config.save()
            print("Notifications disabled.")
        except Exception as e:
            print(f"Failed to disable notifications: {e}")

    def _send_test_notification(self):
        """Send a test notification."""
        try:
            from .notifications import NotificationManager, NotificationConfig
            config = NotificationConfig.load()
            manager = NotificationManager(self.storage, config)
            print("Sending test notification...")
            manager.send_test_notification()
        except Exception as e:
            print(f"Failed to send test notification: {e}")

    def _start_notification_monitor(self):
        """Start the background notification monitor."""
        try:
            from .notifications import run_notification_monitor
            print("Starting notification monitor...")
            print("Press Ctrl+C to stop the monitor.")
            run_notification_monitor(self.storage.storage_file)
        except Exception as e:
            print(f"Failed to start notification monitor: {e}")

    def _stop_notification_monitor(self):
        """Stop the notification monitor (kills the background process)."""
        print("To stop the notification monitor, press Ctrl+C in its terminal window.")
        print("Or you can disable notifications with: task notify off")

    def _show_notification_status(self):
        """Show current notification configuration."""
        try:
            from .notifications import NotificationConfig
            config = NotificationConfig.load()
            print(f"\n{'='*40}")
            print(f"  NOTIFICATION STATUS")
            print(f"{'='*40}")
            print(f"Enabled: {config.enabled}")
            print(f"Check interval: {config.check_interval_seconds} seconds")
            print(f"\nNotification triggers:")
            print(f"  Due soon (within {config.due_soon_hours} hours): {config.notify_on_due_soon}")
            print(f"  Due today: {config.notify_on_due_today}")
            print(f"  Overdue: {config.notify_on_overdue}")
            print(f"  Completed: {config.notify_on_completed}")
            print(f"  Added: {config.notify_on_added}")
            print(f"  Status change: {config.notify_on_status_change}")
            print(f"\nSound: {config.use_sound}")
            if config.sound_command:
                print(f"  Sound command: {config.sound_command}")
        except Exception as e:
            print(f"Failed to show notification status: {e}")
