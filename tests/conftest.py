"""
Pytest configuration and fixtures for task manager tests
"""

import pytest
import tempfile
import os
from datetime import date, datetime
from pathlib import Path

from task_manager.models import Task, TaskStatus, TaskPriority
from task_manager.storage import TaskStorage
from task_manager.validation import TaskValidator
from task_manager.exceptions import ValidationError, TaskNotFoundError


@pytest.fixture
def temp_storage_file():
    """Create a temporary storage file"""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        yield f.name
    # Cleanup
    if os.path.exists(f.name):
        os.unlink(f.name)


@pytest.fixture
def empty_storage(temp_storage_file):
    """Create an empty task storage"""
    return TaskStorage(temp_storage_file)


@pytest.fixture
def task_storage_with_tasks(temp_storage_file):
    """Create a storage with some test tasks"""
    storage = TaskStorage(temp_storage_file)
    
    # Add some test tasks
    task1 = Task(
        title="Task 1",
        description="First task",
        priority=TaskPriority.HIGH,
        due_date=date(2024, 12, 31)
    )
    
    task2 = Task(
        title="Task 2", 
        description="Second task",
        priority=TaskPriority.MEDIUM,
        status=TaskStatus.IN_PROGRESS
    )
    
    task3 = Task(
        title="Completed Task",
        description="Already completed",
        priority=TaskPriority.LOW,
        status=TaskStatus.COMPLETED
    )
    
    storage.add_task(task1)
    storage.add_task(task2)
    storage.add_task(task3)
    
    return storage


@pytest.fixture
def sample_task():
    """Create a sample task"""
    return Task(
        title="Sample Task",
        description="This is a sample task",
        priority=TaskPriority.MEDIUM,
        due_date=date(2024, 12, 25)
    )


@pytest.fixture
def overdue_task():
    """Create an overdue task"""
    return Task(
        title="Overdue Task",
        description="This task is overdue",
        priority=TaskPriority.HIGH,
        due_date=date(2024, 1, 1),  # Past date
        status=TaskStatus.PENDING
    )


@pytest.fixture
def completed_task():
    """Create a completed task"""
    return Task(
        title="Completed Task",
        description="This task is completed",
        priority=TaskPriority.LOW,
        status=TaskStatus.COMPLETED
    )


# Fixtures for validation tests
@pytest.fixture
def valid_task_data():
    """Valid task data for testing"""
    return {
        'title': "Valid Task",
        'description': "Valid description",
        'priority': 'medium',
        'status': 'pending',
        'due_date': '2024-12-31'
    }


@pytest.fixture
def invalid_task_data():
    """Invalid task data for testing"""
    return {
        'title': '',  # Empty title
        'description': 'A' * 600,  # Too long description
        'priority': 'invalid',  # Invalid priority
        'status': 'invalid',  # Invalid status
        'due_date': 'invalid-date'  # Invalid date
    }
