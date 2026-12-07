"""
Validation module for task manager inputs
"""

import re
from datetime import date, datetime
from typing import Optional, Union

from .models import Task, TaskPriority, TaskStatus
from .exceptions import (
    EmptyTitleError,
    InvalidPriorityError,
    InvalidStatusError,
    InvalidDateError,
    DescriptionTooLongError,
    DueDateInPastError,
    ValidationError
)


class TaskValidator:
    """Validates task-related inputs"""
    
    # Maximum lengths for fields
    MAX_TITLE_LENGTH = 100
    MAX_DESCRIPTION_LENGTH = 500
    MAX_DATE_LENGTH = 10  # YYYY-MM-DD
    
    # Date format pattern
    DATE_PATTERN = re.compile(r'^\d{4}-\d{2}-\d{2}$')
    
    @classmethod
    def validate_title(cls, title: str) -> str:
        """Validate task title"""
        if not title or not title.strip():
            raise EmptyTitleError()
        
        title = title.strip()
        
        if len(title) > cls.MAX_TITLE_LENGTH:
            raise ValidationError(
                f"Title exceeds maximum length of {cls.MAX_TITLE_LENGTH} characters",
                field="title",
                value=title
            )
        
        return title
    
    @classmethod
    def validate_description(cls, description: Optional[str]) -> Optional[str]:
        """Validate task description"""
        if description is None:
            return None
            
        description = description.strip()
        
        if len(description) > cls.MAX_DESCRIPTION_LENGTH:
            raise DescriptionTooLongError(description, cls.MAX_DESCRIPTION_LENGTH)
        
        return description if description else None
    
    @classmethod
    def validate_priority(cls, priority: Union[str, TaskPriority]) -> TaskPriority:
        """Validate task priority"""
        if isinstance(priority, TaskPriority):
            return priority
            
        if isinstance(priority, str):
            priority_lower = priority.lower()
            valid_priorities = [p.value for p in TaskPriority]
            
            if priority_lower not in valid_priorities:
                raise InvalidPriorityError(priority)
            
            return TaskPriority(priority_lower)
        
        raise InvalidPriorityError(str(priority))
    
    @classmethod
    def validate_status(cls, status: Union[str, TaskStatus]) -> TaskStatus:
        """Validate task status"""
        if isinstance(status, TaskStatus):
            return status
            
        if isinstance(status, str):
            status_lower = status.lower()
            valid_statuses = [s.value for s in TaskStatus]
            
            if status_lower not in valid_statuses:
                raise InvalidStatusError(status)
            
            return TaskStatus(status_lower)
        
        raise InvalidStatusError(str(status))
    
    @classmethod
    def validate_due_date(cls, due_date: Optional[Union[str, date]]) -> Optional[date]:
        """Validate task due date"""
        if due_date is None:
            return None
            
        if isinstance(due_date, date):
            return due_date
            
        if isinstance(due_date, str):
            if not cls.DATE_PATTERN.match(due_date):
                raise InvalidDateError(due_date)
            
            try:
                parsed_date = datetime.strptime(due_date, '%Y-%m-%d').date()
                return parsed_date
            except ValueError as e:
                raise InvalidDateError(due_date, str(e))
        
        raise InvalidDateError(str(due_date))
    
    @classmethod
    def validate_task_data(cls, data: dict) -> dict:
        """Validate complete task data"""
        validated = {}
        
        if 'title' in data:
            validated['title'] = cls.validate_title(data['title'])
        
        if 'description' in data:
            validated['description'] = cls.validate_description(data['description'])
        
        if 'priority' in data:
            validated['priority'] = cls.validate_priority(data['priority'])
        
        if 'status' in data:
            validated['status'] = cls.validate_status(data['status'])
        
        if 'due_date' in data:
            validated['due_date'] = cls.validate_due_date(data['due_date'])
        
        return validated


class CLIValidator:
    """Validates CLI-specific inputs"""
    
    @staticmethod
    def validate_task_id_format(task_id: str) -> str:
        """Validate task ID format (UUID)"""
        # UUID v4 pattern: 8-4-4-4-12 hex digits
        uuid_pattern = re.compile(
            r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
            re.IGNORECASE
        )
        
        if not uuid_pattern.match(task_id):
            raise ValidationError(
                f"Invalid task ID format: '{task_id}'. Expected UUID format",
                field="task_id",
                value=task_id
            )
        
        return task_id
    
    @staticmethod
    def validate_file_path(path: str) -> str:
        """Validate file path for storage"""
        import os
        
        if not path or not path.strip():
            raise ValidationError(
                "Storage file path cannot be empty",
                field="storage_path"
            )
        
        # For temporary files and paths, we're more lenient
        # Only check for the most problematic characters
        invalid_chars = '<>|"?'
        if any(char in path for char in invalid_chars):
            raise ValidationError(
                f"Storage file path contains invalid characters: {invalid_chars}",
                field="storage_path",
                value=path
            )
        
        # Don't raise error for non-existent files - they might be created later
        return os.path.abspath(path)


# Singleton instances for convenience
Validator = TaskValidator()
CLIValidatorInstance = CLIValidator()


def validate_all_task_fields(title: str, description: str = None, 
                            priority: str = 'medium', 
                            status: str = 'pending', 
                            due_date: str = None) -> dict:
    """
    Convenience function to validate all task fields at once.
    Returns validated and converted values.
    """
    return {
        'title': TaskValidator.validate_title(title),
        'description': TaskValidator.validate_description(description),
        'priority': TaskValidator.validate_priority(priority),
        'status': TaskValidator.validate_status(status),
        'due_date': TaskValidator.validate_due_date(due_date)
    }
