# Task Manager

A CLI-based task management application built with Python.

## Features

- **Add tasks**: Create new tasks with title, description, priority, and due date
- **View tasks**: List all tasks with various filters and formatting options
- **Show task details**: View detailed information about a specific task
- **Update tasks**: Modify task properties including title, description, priority, status, and due date
- **Delete tasks**: Remove tasks from the system
- **Statistics**: View task counts by status, priority, and overdue tasks
- **Overlay GUI**: Always-on-top window showing the current in-progress task
- **Data persistence**: Tasks are saved to a JSON file for persistence

## Installation

1. Clone this repository or copy the `task_manager` directory
2. Ensure you have Python 3.6+ installed

## Usage

### Basic Commands

```bash
# Show help
python task.py --help

# Add a task
python task.py add "Buy groceries" --description "Milk, eggs, bread" --priority high

# Add a task with due date
python task.py add "Call mom" --priority medium --due 2024-12-25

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

# Show overdue tasks
python task.py list --overdue

# View task details
python task.py show <task-id>

# Update a task
python task.py update <task-id> --status completed
python task.py update <task-id> --priority high --due 2024-12-31
python task.py update <task-id> --title "New title" --description "New description"

# Delete a task
python task.py delete <task-id> --force
python task.py delete <task-id>  # Will prompt for confirmation

# Show statistics
python task.py stats

# Launch the always-on-top overlay showing the current task
python task.py overlay
```

### Overlay GUI

`python task.py overlay` opens a small window that stays on top of all other
windows and displays the current task (the one with status `in_progress`):
title, priority (color-coded), due date and description. If several tasks are
in progress, the most recently updated one is shown. Below the current task,
a **collapsible, selectable list of open tasks** (pending and in-progress,
sorted by decreasing priority) lets you pick any task and act on it with two
buttons: **▶ En cours** (set it as the current task) and **✓ Terminer** (mark
it completed). Click **CHOISIR UNE TÂCHE ▸/▾** to expand or collapse the
list (it starts collapsed); the current task is marked ▶ and preselected when
nothing else is selected. Visually it is a dark floating card (Catppuccin
Mocha palette) with **rounded corners** (XShape on X11, normal window
otherwise), a left accent stripe and a badge colored by the current task's
priority, and flat colored action buttons; the card can be moved by dragging
it. The overlay uses a font that covers its symbol glyphs (▶ ✓ ✕ ▸ ▾ ○ ●),
falling back to DejaVu Sans, which it registers with the X server if needed.
The overlay polls
`tasks.json` every 2 seconds, so it updates automatically when you change a
task through the CLI. The overlay uses tkinter (Python standard library), so
it needs a display (X11/Wayland) but no extra dependencies.

### Alternative Usage

You can also run the task manager as a module:

```bash
python -m task_manager add "New task"
python -m task_manager list
```

## Project Structure

```
task_manager/
├── __init__.py          # Package initialization
├── __main__.py           # Entry point for python -m task_manager
├── main.py               # Main application entry point
├── models.py             # Data models (Task, TaskStatus, TaskPriority)
├── storage.py            # Data persistence layer
├── overlay.py            # Always-on-top GUI overlay (tkinter)
└── cli.py                # Command-line interface

task.py                  # Convenience entry point script
requirements.txt         # Dependencies (currently none - uses stdlib)
tasks.json               # Task data storage (created automatically)
```

## Data Model

### Task
- `id`: Unique identifier (UUID)
- `title`: Task title (required)
- `description`: Task description (optional)
- `status`: One of: pending, in_progress, completed, archived
- `priority`: One of: low, medium, high, critical
- `due_date`: Due date (optional, YYYY-MM-DD format)
- `created_at`: Creation timestamp
- `updated_at`: Last update timestamp

## Agent Integration

This task manager is designed to be usable by agents (like Mistral Vibe) through its CLI interface. Agents can:

1. **Add tasks**: `python task.py add "Task title" --description "description"`
2. **List tasks**: `python task.py list --short` (compact format for parsing)
3. **Update tasks**: `python task.py update <id> --status completed`
4. **Get task details**: `python task.py show <id>`
5. **Delete tasks**: `python task.py delete <id> --force`

The `--short` flag on the list command provides a more parseable output format for agents.

## Future Enhancements

- Web-based UI
- Task categories/tags
- Recurring tasks
- Search functionality
- Export/import tasks
- Multiple task lists/projects
- User authentication for multi-user support

## License

This is part of a class project and is provided as-is.

## Cleanup

To remove all task data:
```bash
rm -f tasks.json
```
