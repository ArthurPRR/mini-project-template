"""
Tests for task manager models
"""

import pytest
from datetime import date, datetime
from task_manager.models import Task, TaskStatus, TaskPriority


class TestTaskStatus:
    """Tests for TaskStatus enum"""
    
    def test_all_statuses_exist(self):
        """Test that all expected statuses exist"""
        assert TaskStatus.PENDING.value == "pending"
        assert TaskStatus.IN_PROGRESS.value == "in_progress"
        assert TaskStatus.COMPLETED.value == "completed"
        assert TaskStatus.ARCHIVED.value == "archived"


class TestTaskPriority:
    """Tests for TaskPriority enum"""
    
    def test_all_priorities_exist(self):
        """Test that all expected priorities exist"""
        assert TaskPriority.LOW.value == "low"
        assert TaskPriority.MEDIUM.value == "medium"
        assert TaskPriority.HIGH.value == "high"
        assert TaskPriority.CRITICAL.value == "critical"


class TestTaskCreation:
    """Tests for Task creation"""
    
    def test_task_creation_with_required_fields(self):
        """Test task creation with only required fields"""
        task = Task(title="Test Task")
        
        assert task.title == "Test Task"
        assert task.description == ""
        assert task.status == TaskStatus.PENDING
        assert task.priority == TaskPriority.MEDIUM
        assert task.due_date is None
        assert len(task.id) == 36  # UUID length


class TestTaskSerialization:
    """Tests for Task serialization and deserialization"""
    
    def test_to_dict(self):
        """Test converting task to dictionary"""
        task = Task(
            title="Test Task",
            description="Test description",
            priority=TaskPriority.HIGH,
            due_date=date(2024, 12, 25)
        )
        
        task_dict = task.to_dict()
        
        assert task_dict['title'] == "Test Task"
        assert task_dict['description'] == "Test description"
        assert task_dict['priority'] == "high"
        assert task_dict['status'] == "pending"
        assert task_dict['due_date'] == "2024-12-25"
        assert 'created_at' in task_dict
        assert 'updated_at' in task_dict
        assert 'id' in task_dict
    
    def test_from_dict(self):
        """Test creating task from dictionary"""
        task_data = {
            'title': "From Dict Task",
            'description': "Created from dict",
            'priority': "high",
            'status': "in_progress",
            'due_date': "2024-12-31",
            'categories': [],
            'tags': [],
            'subtasks': []
        }
        
        task = Task.from_dict(task_data)
        
        assert task.title == "From Dict Task"
        assert task.description == "Created from dict"
        assert task.priority == TaskPriority.HIGH
        assert task.status == TaskStatus.IN_PROGRESS
        assert task.due_date == date(2024, 12, 31)


class TestTaskUpdates:
    """Tests for Task update methods"""
    
    def test_mark_complete(self):
        """Test marking a task as completed"""
        task = Task(title="Test Task")
        initial_updated_at = task.updated_at
        
        task.mark_complete()
        
        assert task.status == TaskStatus.COMPLETED
        assert task.updated_at > initial_updated_at
    
    def test_mark_in_progress(self):
        """Test marking a task as in progress"""
        task = Task(title="Test Task")
        initial_updated_at = task.updated_at
        
        task.mark_in_progress()
        
        assert task.status == TaskStatus.IN_PROGRESS
        assert task.updated_at > initial_updated_at
