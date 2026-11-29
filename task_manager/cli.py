"""
Command-line interface for the task manager
"""

import argparse
import sys
from datetime import datetime, date
from typing import List, Optional
import textwrap

from .models import Task, TaskStatus, TaskPriority
from .storage import TaskStorage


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
  task add "Call mom" --priority high --due 2024-01-15
  task list
  task list --status completed
  task list --priority high
  task show <task-id>
  task update <task-id> --status completed
  task delete <task-id>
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
        
        # Delete command
        delete_parser = subparsers.add_parser('delete', help='Delete a task')
        delete_parser.add_argument('task_id', help='Task ID')
        delete_parser.add_argument('-f', '--force', action='store_true',
                                  help='Force delete without confirmation')
        
        # Status command
        status_parser = subparsers.add_parser('stats', help='Show task statistics')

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
        elif args.command == 'stats':
            self.handle_stats(args)
        elif args.command == 'overlay':
            self.handle_overlay(args)
        elif args.command == 'notify':
            self.handle_notify(args)
        else:
            parser.print_help()
    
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
            due_date=args.due
        )
        self.storage.add_task(task)
        print(f"Task added successfully!")
        print(f"  ID: {task.id}")
        print(f"  Title: {task.title}")
        print(f"  Priority: {task.priority.value}")
        if task.due_date:
            print(f"  Due: {task.due_date}")
    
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
        
        # Don't show archived tasks unless --all is specified
        if not args.all:
            tasks = [t for t in tasks if t.status != TaskStatus.ARCHIVED]
        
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
        else:
            print(f"\nDescription: (No description)")
    
    def handle_update(self, args):
        """Handle the update command"""
        updates = {}
        
        if args.title:
            updates['title'] = args.title
        if args.description:
            updates['description'] = args.description
        if args.priority:
            updates['priority'] = TaskPriority(args.priority)
        if args.status:
            updates['status'] = TaskStatus(args.status)
        if args.due:
            updates['due_date'] = args.due
        
        if not updates:
            print("No updates provided. Use -t, -d, -p, -s, or --due to specify updates.")
            return
        
        task = self.storage.update_task(args.task_id, updates)
        if not task:
            print(f"Task with ID '{args.task_id}' not found.")
            return
        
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

    def handle_overlay(self, args):
        """Handle the overlay command: launch the always-on-top GUI window"""
        try:
            from .overlay import run_overlay
        except ImportError as e:
            print(f"Cannot start the overlay: {e}")
            print("The overlay requires tkinter (Python standard library with Tk support).")
            return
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
