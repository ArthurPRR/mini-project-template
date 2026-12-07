# Task Manager

A CLI-based task management application built with Python.

## Features

- **Add tasks**: Create new tasks with title, description, priority, due date, categories, and tags
- **View tasks**: List all tasks with various filters and formatting options
- **Show task details**: View detailed information about a specific task
- **Update tasks**: Modify task properties including title, description, priority, status, due date, etc.
- **Delete tasks**: Remove tasks from the system
- **Statistics**: View task counts by status, priority, and overdue tasks
- **Export tasks**: Export tasks to JSON, CSV, or TXT format
- **Import tasks**: Import tasks from JSON or CSV files
- **Categories and Tags**: Organize tasks with categories and tags
- **Subtasks**: Manage subtasks within tasks
- **Data persistence**: Tasks are saved to a JSON file for persistence

## Installation

1. Clone this repository or copy the `task_manager` directory
2. Ensure you have Python 3.6+ installed
3. Install dependencies:
```bash
pip install -r requirements.txt
```

## Usage

### Basic Commands

```bash
# Show help
python task.py --help

# Add a task
python task.py add "Buy groceries" --description "Milk, eggs, bread" --priority high

# Add a task with due date
python task.py add "Call mom" --priority medium --due 2024-12-25

# Add a task with category and tags
python task.py add "Finish project" --category work --tag urgent --tag important

# List all tasks
python task.py list

# List tasks with short format
python task.py list --short

# Filter tasks by status
python task.py list --status completed
python task.py list --status pending
python task.py list --status in_progress

# Filter tasks by priority
python task.py list --priority high
python task.py list --priority medium

# Filter tasks by category or tag
python task.py list --category work
python task.py list --tag urgent

# Show overdue tasks
python task.py list --overdue

# View task details
python task.py show <task-id>

# Update a task
python task.py update <task-id> --status completed
python task.py update <task-id> --priority high --due 2024-12-31
python task.py update <task-id> --title "New title" --description "New description"
python task.py update <task-id> --add-category work --add-tag important

# Delete a task
python task.py delete <task-id> --force
python task.py delete <task-id>  # Will prompt for confirmation

# Show statistics
python task.py stats

# Manage categories
python task.py categories

# Manage tags
python task.py tags
```

### Export/Import Commands

```bash
# Export tasks to JSON (default format)
python task.py export --output tasks_backup.json

# Export tasks to CSV
python task.py export --format csv --output tasks_backup.csv

# Export tasks to TXT (human-readable)
python task.py export --format txt --output tasks_backup.txt

# Export all tasks including archived
python task.py export --all --output all_tasks.json

# Import tasks from JSON
python task.py import tasks_backup.json --force

# Import tasks from CSV
python task.py import tasks_backup.csv --format csv

# Import tasks (will prompt for file path)
python task.py import

# Import tasks from JSON with confirmation
python task.py import tasks_backup.json
```

### Subtask Management

```bash
# List subtasks of a task
python task.py subtask <task-id> list

# Add a subtask
python task.py subtask <task-id> add "Buy milk"

# Toggle subtask completion
python task.py subtask <task-id> toggle <subtask-id-or-prefix>

# Remove a subtask
python task.py subtask <task-id> rm <subtask-id-or-prefix>
```

### Alternative Usage

You can also run the task manager as a module:

```bash
python -m task_manager add "New task"
python -m task_manager list
python -m task_manager export --output tasks.json
```

## Project Structure

```
task_manager/
├── __init__.py          # Package initialization
├── __main__.py           # Entry point for python -m task_manager
├── main.py               # Main application entry point
├── models.py             # Data models (Task, TaskStatus, TaskPriority, SubTask)
├── storage.py            # Data persistence layer
├── validation.py         # Input validation module
├── exceptions.py         # Custom exceptions
├── cli.py                # Command-line interface
└── export_import.py      # Export/import functionality

tests/
├── __init__.py          # Test initialization
├── conftest.py          # Pytest fixtures
├── test_models.py        # Model tests
├── test_validation.py    # Validation tests
├── test_storage.py       # Storage tests
└── test_export_import.py # Export/import tests

task.py                  # Convenience entry point script
requirements.txt         # Dependencies
pytest.ini               # Pytest configuration
Makefile                 # Useful commands
TASK_MANAGER.md          # Documentation
```

## Data Model

### Task
- `id`: Unique identifier (UUID)
- `title`: Task title (required, max 100 characters)
- `description`: Task description (optional, max 500 characters)
- `status`: One of: pending, in_progress, completed, archived
- `priority`: One of: low, medium, high, critical
- `due_date`: Due date (optional, YYYY-MM-DD format)
- `created_at`: Creation timestamp
- `updated_at`: Last update timestamp
- `categories`: List of categories (optional)
- `tags`: List of tags (optional)
- `subtasks`: List of subtasks (optional)

### SubTask
- `id`: Unique identifier (UUID)
- `title`: Subtask title
- `completed`: Boolean indicating completion status
- `created_at`: Creation timestamp

## Export/Import Formats

### JSON Format
```json
[
  {
    "title": "Task Title",
    "description": "Task description",
    "status": "pending",
    "priority": "high",
    "due_date": "2024-12-31",
    "id": "uuid",
    "created_at": "iso-timestamp",
    "updated_at": "iso-timestamp",
    "categories": ["category1", "category2"],
    "tags": ["tag1", "tag2"],
    "subtasks": [],
    "status_readable": "pending",
    "priority_readable": "high"
  }
]
```

### CSV Format
```csv
id,title,description,status,priority,due_date,created_at,updated_at
uuid,Task Title,Task description,pending,high,2024-12-31,iso-timestamp,iso-timestamp
```

### TXT Format (Human-readable)
```
================================================================================
TASK MANAGER EXPORT
================================================================================

Task 1:
  Title: Task Title
  Status: pending
  Priority: high
  Description: Task description
  Due Date: 2024-12-31
  Created: iso-timestamp
  Updated: iso-timestamp
----------------------------------------
Total: 1 tasks
================================================================================
```

## Agent Integration

This task manager is designed to be usable by agents (like Mistral Vibe) through its CLI interface. Agents can:

1. **Add tasks**: `python task.py add "Task title" --description "description"`
2. **List tasks**: `python task.py list --short` (compact format for parsing)
3. **Update tasks**: `python task.py update <id> --status completed`
4. **Get task details**: `python task.py show <id>`
5. **Delete tasks**: `python task.py delete <id> --force`
6. **Export tasks**: `python task.py export --format json --output backup.json`
7. **Import tasks**: `python task.py import tasks.json --force`

The `--short` flag on the list command provides a more parseable output format for agents.

## Running Tests

```bash
# Run all tests
python -m pytest tests/

# Run specific test file
python -m pytest tests/test_export_import.py

# Run with coverage
python -m pytest --cov=task_manager --cov-report=html

# Run with verbose output
python -m pytest -v
```

## Makefile Commands

```bash
# Install dependencies
make install

# Run tests
make test

# Run tests with coverage
make test-cov

# Run the application
make run

# Clean up
make clean
```

## Future Enhancements

- Web-based UI
- Task recurring functionality
- Advanced search and filtering
- Task dependencies
- Multiple task lists/projects
- User authentication for multi-user support
- Cloud sync
- Mobile app integration
- Calendar integration

## License

This is part of a class project and is provided as-is.

## Cleanup

To remove all task data:
```bash
rm -f tasks.json
```

To clean up all temporary files:
```bash
make clean
```
