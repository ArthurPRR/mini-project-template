"""
Task data models
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime, date
from typing import Optional, List
from enum import Enum
import uuid


class TaskStatus(Enum):
    """Status of a task"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class TaskPriority(Enum):
    """Priority levels for tasks"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class Task:
    """Represents a single task"""
    title: str
    description: str = ""
    status: TaskStatus = TaskStatus.PENDING
    priority: TaskPriority = TaskPriority.MEDIUM
    due_date: Optional[date] = None
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    categories: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        """Convert task to dictionary for serialization"""
        data = asdict(self)
        # Convert enums to strings
        data['status'] = self.status.value
        data['priority'] = self.priority.value
        # Convert datetime to ISO format strings
        data['created_at'] = self.created_at.isoformat()
        data['updated_at'] = self.updated_at.isoformat()
        # Convert date to ISO format string
        if self.due_date:
            data['due_date'] = self.due_date.isoformat()
        else:
            data['due_date'] = None
        # Ensure categories and tags are lists (not tuples from asdict)
        data['categories'] = list(self.categories)
        data['tags'] = list(self.tags)
        return data
    
    @classmethod
    def from_dict(cls, data: dict) -> 'Task':
        """Create task from dictionary"""
        data = data.copy()
        # Convert status and priority back to enums
        data['status'] = TaskStatus(data.get('status', 'pending'))
        data['priority'] = TaskPriority(data.get('priority', 'medium'))
        # Convert datetime strings back to datetime objects
        data['created_at'] = datetime.fromisoformat(data.get('created_at', datetime.now().isoformat()))
        data['updated_at'] = datetime.fromisoformat(data.get('updated_at', datetime.now().isoformat()))
        # Convert due_date string back to date object
        if data.get('due_date'):
            data['due_date'] = date.fromisoformat(data['due_date'])
        else:
            data['due_date'] = None
        # Ensure categories and tags are lists
        data['categories'] = data.get('categories', [])
        data['tags'] = data.get('tags', [])
        return cls(**data)
    
    def mark_complete(self):
        """Mark task as completed"""
        self.status = TaskStatus.COMPLETED
        self.updated_at = datetime.now()
    
    def mark_in_progress(self):
        """Mark task as in progress"""
        self.status = TaskStatus.IN_PROGRESS
        self.updated_at = datetime.now()
    
    def update_priority(self, priority: TaskPriority):
        """Update task priority"""
        self.priority = priority
        self.updated_at = datetime.now()
    
    def update_description(self, description: str):
        """Update task description"""
        self.description = description
        self.updated_at = datetime.now()
    
    def update_title(self, title: str):
        """Update task title"""
        self.title = title
        self.updated_at = datetime.now()
    
    def update_due_date(self, due_date: Optional[date]):
        """Update task due date"""
        self.due_date = due_date
        self.updated_at = datetime.now()
    
    def add_category(self, category: str):
        """Add a category to the task"""
        if category and category not in self.categories:
            self.categories.append(category)
            self.updated_at = datetime.now()
    
    def remove_category(self, category: str):
        """Remove a category from the task"""
        if category in self.categories:
            self.categories.remove(category)
            self.updated_at = datetime.now()
    
    def add_tag(self, tag: str):
        """Add a tag to the task"""
        if tag and tag not in self.tags:
            self.tags.append(tag)
            self.updated_at = datetime.now()
    
    def remove_tag(self, tag: str):
        """Remove a tag from the task"""
        if tag in self.tags:
            self.tags.remove(tag)
            self.updated_at = datetime.now()
    
    def set_categories(self, categories: List[str]):
        """Replace all categories with a new list"""
        self.categories = list(set(categories))  # Remove duplicates
        self.updated_at = datetime.now()
    
    def set_tags(self, tags: List[str]):
        """Replace all tags with a new list"""
        self.tags = list(set(tags))  # Remove duplicates
        self.updated_at = datetime.now()
    
    def __str__(self) -> str:
        return f"Task '{self.title}' ({self.status.value})"
