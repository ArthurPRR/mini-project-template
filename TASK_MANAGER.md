# Task Manager

A CLI-based task management application built with Python.

## Features

- **Add tasks**: Create new tasks with title, description, priority, due date, categories, and tags
- **View tasks**: List all tasks with various filters and formatting options
- **Show task details**: View detailed information about a specific task
- **Update tasks**: Modify task properties including title, description, priority, status, due date, categories, and tags
- **Delete tasks**: Remove tasks from the system
- **Statistics**: View task counts by status, priority, and overdue tasks
- **Overlay GUI**: Always-on-top window showing the current in-progress task
- **Data persistence**: Tasks are saved to a JSON file for persistence
- **Notifications**: Get desktop notifications for task due dates, completions, and status changes (fully toggleable)
- **Categories & Tags**: Organize tasks with categories and tags for better classification and filtering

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

# Add a task with categories and tags
python task.py add "Finish project" --category work --category urgent --tag backend --tag api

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

# Filter tasks by category
python task.py list --category work
python task.py list --category personal

# Filter tasks by tag
python task.py list --tag urgent
python task.py list --tag backend

# Show overdue tasks
python task.py list --overdue

# View task details
python task.py show <task-id>

# Update a task
python task.py update <task-id> --status completed
python task.py update <task-id> --priority high --due 2024-12-31

# Update task categories and tags
python task.py update <task-id> --category work --category important
python task.py update <task-id> --add-tag urgent --rm-tag old-tag
python task.py update <task-id> --clear-categories
python task.py update <task-id> --clear-tags
python task.py update <task-id> --title "New title" --description "New description"

# Delete a task
python task.py delete <task-id> --force
python task.py delete <task-id>  # Will prompt for confirmation

# List all categories
python task.py categories

# List all tags
python task.py tags

# Show statistics
python task.py stats

# Subtasks: a task can contain checkable subtasks
python task.py subtask <task-id> add "Buy milk"
python task.py subtask <task-id> list
python task.py subtask <task-id> toggle <subtask-id-or-prefix>
python task.py subtask <task-id> rm <subtask-id-or-prefix>

# Launch the always-on-top overlay showing the current task
python task.py overlay
```

### Subtasks

A task can contain **subtasks** (small checkable items). Subtask IDs can be
abbreviated to a unique prefix (e.g. the first 8 characters).

```bash
python task.py subtask <task-id> add "Rédiger l'intro"
python task.py subtask <task-id> list          # shows [x]/[ ] and (done/total)
python task.py subtask <task-id> toggle a9edc765
python task.py subtask <task-id> rm a9edc765
```

`show <task-id>` and `list` also display the subtask progress.

### Categories and Tags

The task manager supports organizing tasks with **categories** and **tags** for better classification and filtering.

#### Differences:
- **Categories**: Broad classification (e.g., "work", "personal", "study")
- **Tags**: Specific labels (e.g., "urgent", "backend", "bugfix")

#### Usage:
- A task can have **multiple categories** and **multiple tags**
- Use `--category` flag multiple times to add multiple categories
- Use `--tag` flag multiple times to add multiple tags
- Categories and tags are **case-sensitive**

#### Examples:
```bash
# Add a task with multiple categories and tags
python task.py add "Implement API" --category work --category backend --tag urgent --tag api

# Filter by category
python task.py list --category work

# Filter by tag
python task.py list --tag urgent

# Update categories and tags
python task.py update <task-id> --category new-category --add-tag new-tag
python task.py update <task-id> --rm-category old-category --rm-tag old-tag

# Clear all categories or tags
python task.py update <task-id> --clear-categories
python task.py update <task-id> --clear-tags

# List all available categories and tags
python task.py categories
python task.py tags
```

### Notification Commands

```bash
# Enable notifications
python task.py notify on

# Disable notifications
python task.py notify off

# Send a test notification
python task.py notify test

# Start the background notification monitor
python task.py notify start

# Stop the notification monitor (press Ctrl+C in its terminal)
python task.py notify stop

# Show current notification settings
python task.py notify status

# Create default notification config file
python task.py notify config
```

### Overlay GUI

`python task.py overlay` opens a small window that stays on top of all other
windows and displays the current task (the one with status `in_progress`):
title, priority (color-coded), due date and description. If several tasks are
in progress, the most recently updated one is shown. Below the current task,
a **collapsible, selectable list of open tasks** (pending and in-progress,
sorted by decreasing priority) lets you pick any task and act on it with two
buttons: **▶ En cours** (set it as the current task) and **✓ Terminer** (mark
it completed). The **SOUS-TÂCHES ▸/▾** collapsible tab shows the subtasks of
the selected (or current) task with their progress (done/total, also shown in
the task list): click a subtask row to toggle it, **+** opens a small popup
to type a new subtask (a normal WM-managed dialog, since the borderless card
cannot receive keyboard focus on GNOME), and **✕** removes the selected
subtask. **+ Ajouter** opens a popup to create a task
directly in the overlay (title, description, priority, optional due date
AAAA-MM-JJ; validated before saving). Click **CHOISIR UNE TÂCHE ▸/▾** to expand or collapse the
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
├── cli.py                # Command-line interface
└── notifications.py      # Notification system (desktop notifications, monitoring)

task.py                  # Convenience entry point script
requirements.txt         # Dependencies (tomli, tomli_w for TOML support)
tasks.json               # Task data storage (created automatically)
notifications.toml       # Notification configuration (created automatically)
```

## Data Model

### Task
- `id`: Unique identifier (UUID)
- `title`: Task title (required)
- `description`: Task description (optional)
- `status`: One of: pending, in_progress, completed, archived
- `priority`: One of: low, medium, high, critical
- `due_date`: Due date (optional, YYYY-MM-DD format)
- `subtasks`: List of `SubTask` objects (`id`, `title`, `completed`) — see Subtasks below

### SubTask
- `id`: Unique identifier (UUID)
- `title`: Subtask title
- `completed`: Whether the subtask is done
- `created_at`: Creation timestamp
- `updated_at`: Last update timestamp
- `categories`: List of categories (optional, e.g., ["work", "personal"])
- `tags`: List of tags (optional, e.g., ["urgent", "backend"])

## Agent Integration

This task manager is designed to be usable by agents (like Mistral Vibe) through its CLI interface. Agents can:

1. **Add tasks**: `python task.py add "Task title" --description "description"`
2. **List tasks**: `python task.py list --short` (compact format for parsing)
3. **Update tasks**: `python task.py update <id> --status completed`
4. **Get task details**: `python task.py show <id>`
5. **Delete tasks**: `python task.py delete <id> --force`

The `--short` flag on the list command provides a more parseable output format for agents.

## Notification System

The task manager includes a **fully toggleable notification system** for important task events. Notifications are disabled by default.

### Configuration

Edit `notifications.toml` to customize the notification system:

```toml
[notifications]
enabled = true              # Enable/disable all notifications
check_interval_seconds = 30 # How often to check for changes

# Notification triggers
notify_on_due_soon = true      # Notify when task due within X hours
due_soon_hours = 24            # Hours threshold for "due soon"
notify_on_due_today = true     # Notify when task due today
notify_on_overdue = true       # Notify when task is overdue
notify_on_completed = true     # Notify when task is completed
notify_on_added = true         # Notify when new task is added
notify_on_status_change = true # Notify when task status changes

# Sound options
use_sound = false
# sound_command = "paplay /usr/share/sounds/freedesktop/stereo/complete.oga"  # Linux
# sound_command = "afplay /System/Library/Sounds/Ping.aiff"                 # macOS
# sound_command = "powershell -Command \"[System.Media.SystemSounds]::Beep.Play()\""  # Windows
```

### How It Works

1. The notification monitor runs as a **background process** (`task.py notify start`)
2. It checks `tasks.json` periodically (default: every 30 seconds)
3. When triggered, it sends **desktop notifications** using:
   - `notify-send` on Linux
   - `osascript` on macOS
   - `win10toast` or PowerShell on Windows
4. All notifications can be **individually toggled** in the config file

### Requirements

- **tomli** and **tomli_w**: For TOML configuration file support (`pip install tomli tomli_w`)
- **win10toast** (optional): For better Windows notifications (`pip install win10toast`)
- Platform-specific notification systems (usually pre-installed)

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
