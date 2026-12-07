"""
Task data models
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime, date
from typing import Optional, List, Tuple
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
class SubTask:
    """A small checkable item inside a task"""
    title: str
    completed: bool = False
    id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def to_dict(self) -> dict:
        return {"id": self.id, "title": self.title, "completed": self.completed}

    @classmethod
    def from_dict(cls, data: dict) -> 'SubTask':
        return cls(
            title=data.get("title", ""),
            completed=bool(data.get("completed", False)),
            id=data.get("id") or str(uuid.uuid4()),
        )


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
    subtasks: List[SubTask] = field(default_factory=list)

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
        # Serialize subtasks explicitly
        data['subtasks'] = [s.to_dict() for s in self.subtasks]
        return data
    
    @classmethod
    def from_dict(cls, data: dict, validate: bool = False) -> 'Task':
        """Create task from dictionary"""
        from .validation import TaskValidator
        from .exceptions import ValidationError
        
        data = data.copy()
        
        # Convert status and priority back to enums
        try:
            data['status'] = TaskStatus(data.get('status', 'pending'))
        except ValueError:
            data['status'] = TaskStatus.PENDING
        
        try:
            data['priority'] = TaskPriority(data.get('priority', 'medium'))
        except ValueError:
            data['priority'] = TaskPriority.MEDIUM
        
        # Convert datetime strings back to datetime objects
        try:
            data['created_at'] = datetime.fromisoformat(data.get('created_at', datetime.now().isoformat()))
        except (ValueError, TypeError):
            data['created_at'] = datetime.now()
            
        try:
            data['updated_at'] = datetime.fromisoformat(data.get('updated_at', datetime.now().isoformat()))
        except (ValueError, TypeError):
            data['updated_at'] = datetime.now()
        
        # Convert due_date string back to date object
        if data.get('due_date'):
            try:
                data['due_date'] = date.fromisoformat(data['due_date'])
            except (ValueError, TypeError):
                data['due_date'] = None
        else:
            data['due_date'] = None
        
        # Ensure categories and tags are lists
        data['categories'] = data.get('categories', [])
        data['tags'] = data.get('tags', [])
        
        # Convert subtasks back to SubTask objects (absent in older files)
        data['subtasks'] = [SubTask.from_dict(s) for s in data.get('subtasks') or []]
        
        # Validate if requested
        if validate:
            TaskValidator.validate_task_before_create(cls(**data))
        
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

    def add_subtask(self, title: str) -> SubTask:
        """Add a subtask to this task"""
        sub = SubTask(title=title)
        self.subtasks.append(sub)
        self.updated_at = datetime.now()
        return sub

    def find_subtask(self, subtask_id: str) -> Optional[SubTask]:
        """Find a subtask by exact id or unique id prefix"""
        if not subtask_id:
            return None
        matches = [s for s in self.subtasks if s.id == subtask_id or s.id.startswith(subtask_id)]
        return matches[0] if len(matches) == 1 else None

    def toggle_subtask(self, subtask_id: str) -> Optional[SubTask]:
        """Toggle the completed flag of a subtask"""
        sub = self.find_subtask(subtask_id)
        if sub is not None:
            sub.completed = not sub.completed
            self.updated_at = datetime.now()
        return sub

    def remove_subtask(self, subtask_id: str) -> bool:
        """Remove a subtask by id (or unique prefix)"""
        sub = self.find_subtask(subtask_id)
        if sub is None:
            return False
        self.subtasks.remove(sub)
        self.updated_at = datetime.now()
        return True

    def subtask_progress(self) -> Tuple[int, int]:
        """Return (completed subtasks, total subtasks)"""
        done = sum(1 for s in self.subtasks if s.completed)
        return done, len(self.subtasks)
    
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
