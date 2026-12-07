"""
Task storage and persistence
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import List, Optional
from .models import Task, SubTask, TaskStatus, TaskPriority


class TaskStorage:
    """Handles persistence of tasks to JSON files"""
    
    DEFAULT_STORAGE_FILE = "tasks.json"
    
    def __init__(self, storage_file: str = DEFAULT_STORAGE_FILE):
        self.storage_file = storage_file
        self.tasks: List[Task] = []
        self.load()
    
    def load(self):
        """Load tasks from storage file"""
        if not Path(self.storage_file).exists():
            self.tasks = []
            return
            
        try:
            with open(self.storage_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.tasks = [Task.from_dict(task_data) for task_data in data]
        except (json.JSONDecodeError, KeyError) as e:
            print(f"Warning: Could not load tasks from {self.storage_file}: {e}")
            self.tasks = []
    
    def save(self):
        """Save tasks to storage file"""
        try:
            data = [task.to_dict() for task in self.tasks]
            with open(self.storage_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Error saving tasks to {self.storage_file}: {e}")
    
    def add_task(self, task: Task) -> Task:
        """Add a new task"""
        self.tasks.append(task)
        self.save()
        return task
    
    def get_task(self, task_id: str) -> Optional[Task]:
        """Get a task by ID"""
        for task in self.tasks:
            if task.id == task_id:
                return task
        return None
    
    def safe_get_task(self, task_id: str) -> Optional[Task]:
        """Safely get a task by ID without raising exception"""
        return self.get_task(task_id)
    
    def safe_delete_task(self, task_id: str) -> bool:
        """Safely delete a task by ID without raising exception"""
        return self.delete_task(task_id) is not None
    
    def get_all_tasks(self) -> List[Task]:
        """Get all tasks"""
        return self.tasks.copy()
    
    def update_task(self, task_id: str, updates: dict) -> Optional[Task]:
        """Update a task with provided updates"""
        task = self.get_task(task_id)
        if not task:
            return None
        
        # Apply updates
        if 'title' in updates:
            task.update_title(updates['title'])
        if 'description' in updates:
            task.update_description(updates['description'])
        if 'priority' in updates:
            task.update_priority(updates['priority'])
        if 'due_date' in updates:
            task.update_due_date(updates['due_date'])
        if 'status' in updates:
            if updates['status'] == TaskStatus.COMPLETED:
                task.mark_complete()
            elif updates['status'] == TaskStatus.IN_PROGRESS:
                task.mark_in_progress()
            else:
                # pending / archived
                task.status = updates['status']
                task.updated_at = datetime.now()
        if 'categories' in updates:
            task.set_categories(updates['categories'])
        if 'tags' in updates:
            task.set_tags(updates['tags'])
        
        self.save()
        return task
    
    def delete_task(self, task_id: str) -> bool:
        """Delete a task by ID"""
        for i, task in enumerate(self.tasks):
            if task.id == task_id:
                self.tasks.pop(i)
                self.save()
                return True
        return False

    def add_subtask(self, task_id: str, title: str) -> Optional[SubTask]:
        """Add a subtask to a task; returns the SubTask or None"""
        task = self.get_task(task_id)
        if not task:
            return None
        sub = task.add_subtask(title)
        self.save()
        return sub

    def toggle_subtask(self, task_id: str, subtask_id: str) -> Optional[SubTask]:
        """Toggle a subtask's completed flag; returns the SubTask or None"""
        task = self.get_task(task_id)
        if not task:
            return None
        sub = task.toggle_subtask(subtask_id)
        if sub is not None:
            self.save()
        return sub

    def remove_subtask(self, task_id: str, subtask_id: str) -> bool:
        """Remove a subtask from a task"""
        task = self.get_task(task_id)
        if not task:
            return False
        removed = task.remove_subtask(subtask_id)
        if removed:
            self.save()
        return removed
    
    def get_tasks_by_status(self, status: TaskStatus) -> List[Task]:
        """Get tasks filtered by status"""
        return [task for task in self.tasks if task.status == status]
    
    def get_tasks_by_priority(self, priority: TaskPriority) -> List[Task]:
        """Get tasks filtered by priority"""
        return [task for task in self.tasks if task.priority == priority]
    
    def get_overdue_tasks(self) -> List[Task]:
        """Get tasks that are overdue"""
        from datetime import date
        today = date.today()
        return [
            task for task in self.tasks 
            if task.due_date and task.due_date < today and task.status != TaskStatus.COMPLETED
        ]
    
    def get_tasks_by_category(self, category: str) -> List[Task]:
        """Get tasks filtered by category"""
        return [task for task in self.tasks if category in task.categories]
    
    def get_tasks_by_tag(self, tag: str) -> List[Task]:
        """Get tasks filtered by tag"""
        return [task for task in self.tasks if tag in task.tags]
    
    def get_all_categories(self) -> List[str]:
        """Get all unique categories from all tasks"""
        categories = set()
        for task in self.tasks:
            categories.update(task.categories)
        return sorted(list(categories))
    
    def get_all_tags(self) -> List[str]:
        """Get all unique tags from all tasks"""
        tags = set()
        for task in self.tasks:
            tags.update(task.tags)
        return sorted(list(tags))
