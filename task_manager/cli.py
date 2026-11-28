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
