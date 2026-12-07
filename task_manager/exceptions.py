"""
Custom exceptions for the task manager
"""


class TaskManagerError(Exception):
    """Base exception for all task manager errors"""
    pass


class ValidationError(TaskManagerError):
    """Raised when input validation fails"""
    
    def __init__(self, message: str, field: str = None, value: str = None):
        self.message = message
        self.field = field
        self.value = value
        
        if field and value:
            full_message = f"{message} - Field '{field}' with value '{value}'"
        elif field:
            full_message = f"{message} - Field '{field}'"
        else:
            full_message = message
            
        super().__init__(full_message)


class TaskNotFoundError(TaskManagerError):
    """Raised when a task with the specified ID is not found"""
    
    def __init__(self, task_id: str):
        self.task_id = task_id
        super().__init__(f"Task with ID '{task_id}' not found")


class StorageError(TaskManagerError):
    """Raised when there are issues with task storage"""
    pass


class StorageReadError(StorageError):
    """Raised when there are issues reading from storage"""
    def __init__(self, path: str, error: Exception):
        self.path = path
        self.error = error
        super().__init__(f"Failed to read storage file '{path}': {error}")


class StorageWriteError(StorageError):
    """Raised when there are issues writing to storage"""
    def __init__(self, path: str, error: Exception):
        self.path = path
        self.error = error
        super().__init__(f"Failed to write storage file '{path}': {error}")


class InvalidPriorityError(ValidationError):
    """Raised when an invalid priority value is provided"""
    def __init__(self, priority: str):
        super().__init__(
            f"Invalid priority '{priority}'. Valid values: low, medium, high, critical",
            field="priority",
            value=priority
        )


class InvalidStatusError(ValidationError):
    """Raised when an invalid status value is provided"""
    def __init__(self, status: str):
        super().__init__(
            f"Invalid status '{status}'. Valid values: pending, in_progress, completed, archived",
            field="status",
            value=status
        )


class EmptyTitleError(ValidationError):
    """Raised when a task title is empty or whitespace"""
    def __init__(self):
        super().__init__(
            "Task title cannot be empty or whitespace only",
            field="title"
        )


class InvalidDateError(ValidationError):
    """Raised when a date is in an invalid format"""
    def __init__(self, date_string: str, expected_format: str = "YYYY-MM-DD"):
        super().__init__(
            f"Invalid date format '{date_string}'. Expected format: {expected_format}",
            field="due_date",
            value=date_string
        )


class DescriptionTooLongError(ValidationError):
    """Raised when a description exceeds the maximum allowed length"""
    def __init__(self, description: str, max_length: int):
        super().__init__(
            f"Description exceeds maximum length of {max_length} characters",
            field="description",
            value=description[:50] + "..." if len(description) > 50 else description
        )


class DueDateInPastError(ValidationError):
    """Raised when a due date is in the past (if not allowed)"""
    def __init__(self, due_date: str):
        super().__init__(
            f"Due date '{due_date}' is in the past",
            field="due_date",
            value=due_date
        )


class TaskAlreadyExistsError(TaskManagerError):
    """Raised when trying to create a duplicate task"""
    def __init__(self, title: str):
        super().__init__(f"A task with title '{title}' already exists")
