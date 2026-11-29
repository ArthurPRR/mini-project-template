"""
Notification system for the task manager.

Provides cross-platform desktop notifications and a monitoring system
for task-related events (e.g., due dates, status changes).
"""

import os
import json
import time
import subprocess
import threading
from dataclasses import dataclass, field, asdict
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Callable, Any
from pathlib import Path
import tomllib
import tomli_w

from .models import Task, TaskStatus, TaskPriority
from .storage import TaskStorage


# Default config path
DEFAULT_CONFIG_PATH = "notifications.toml"


@dataclass
class NotificationConfig:
    """Configuration for the notification system."""
    enabled: bool = False
    check_interval_seconds: int = 30
    notify_on_due_soon: bool = True
    due_soon_hours: int = 24
    notify_on_due_today: bool = True
    notify_on_overdue: bool = True
    notify_on_completed: bool = True
    notify_on_added: bool = True
    notify_on_status_change: bool = True
    use_sound: bool = False
    sound_command: str = ""  # Platform-specific sound command
    
    @classmethod
    def load(cls, config_path: str = DEFAULT_CONFIG_PATH) -> "NotificationConfig":
        """Load configuration from a TOML file."""
        path = Path(config_path)
        if not path.exists():
            return cls()  # Default config (disabled)
        
        try:
            with open(path, "rb") as f:
                data = tomllib.load(f)
            return cls(**{k: v for k, v in data.get("notifications", {}).items() if k in cls.__dataclass_fields__})
        except Exception as e:
            print(f"Warning: Could not load notification config: {e}")
            return cls()
    
    def save(self, config_path: str = DEFAULT_CONFIG_PATH):
        """Save configuration to a TOML file."""
        path = Path(config_path)
        data = asdict(self)
        try:
            with open(path, "wb") as f:
                tomli_w.dump({"notifications": data}, f)
        except Exception as e:
            print(f"Warning: Could not save notification config: {e}")


class NotificationManager:
    """Manages task notifications and monitoring."""
    
    def __init__(self, storage: TaskStorage, config: Optional[NotificationConfig] = None):
        self.storage = storage
        self.config = config or NotificationConfig()
        self._last_tasks: Dict[str, Task] = {}  # ID -> Task (snapshot of last state)
        self._monitor_thread: Optional[threading.Thread] = None
        self._running = False
        self._lock = threading.Lock()
    
    def send_desktop_notification(self, title: str, message: str, sound: bool = False):
        """Send a desktop notification using platform-specific methods."""
        if sound and self.config.use_sound and self.config.sound_command:
            self._play_sound()
        
        try:
            if os.name == "posix":  # Linux or macOS
                self._send_posix_notification(title, message)
            elif os.name == "nt":  # Windows
                self._send_windows_notification(title, message)
            else:
                print(f"[Notification] {title}: {message}")  # Fallback
        except Exception as e:
            print(f"Failed to send notification: {e}")
    
    def _send_posix_notification(self, title: str, message: str):
        """Send notification on Linux/macOS."""
        try:
            # Try notify-send (Linux)
            subprocess.run(["notify-send", title, message], check=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            try:
                # Try osascript (macOS)
                subprocess.run([
                    "osascript", "-e",
                    f'display notification "{message}" with title "{title}"'
                ], check=True)
            except (subprocess.CalledProcessError, FileNotFoundError):
                # Fallback to terminal output
                print(f"[Notification] {title}: {message}")
    
    def _send_windows_notification(self, title: str, message: str):
        """Send notification on Windows."""
        try:
            from win10toast import ToastNotifier
            toaster = ToastNotifier()
            toaster.show_toast(title, message, duration=5, threaded=True)
        except ImportError:
            try:
                # PowerShell fallback
                ps_command = f"""
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Task Manager').Show(
    (New-Object Windows.UI.Notifications.ToastNotification -ArgumentList (
        (New-Object Windows.Data.Xml.Dom.XmlDocument).LoadXml('{self._make_windows_toast_xml(title, message)}')
    ))
)"""
                subprocess.run(["powershell", "-Command", ps_command], check=True)
            except Exception:
                print(f"[Notification] {title}: {message}")
    
    def _make_windows_toast_xml(self, title: str, message: str) -> str:
        """Generate XML for Windows toast notification."""
        return f"""<?xml version="1.0" encoding="UTF-8"?>
<toast>
    <visual>
        <binding template="ToastText02">
            <text id="1">{title}</text>
            <text id="2">{message}</text>
        </binding>
    </visual>
</toast>"""
    
    def _play_sound(self):
        """Play notification sound if configured."""
        if self.config.sound_command:
            try:
                subprocess.run(self.config.sound_command, shell=True, check=True)
            except Exception:
                pass
    
    def _should_notify(self, event_type: str) -> bool:
        """Check if notifications are enabled for a specific event type."""
        if not self.config.enabled:
            return False
        
        type_mappings = {
            "due_soon": self.config.notify_on_due_soon,
            "due_today": self.config.notify_on_due_today,
            "overdue": self.config.notify_on_overdue,
            "completed": self.config.notify_on_completed,
            "added": self.config.notify_on_added,
            "status_change": self.config.notify_on_status_change,
        }
        return type_mappings.get(event_type, False)
    
    def notify_task_due_soon(self, task: Task):
        """Notify that a task is due soon."""
        if not self._should_notify("due_soon"):
            return
        
        hours_left = self._get_hours_until_due(task)
        if hours_left is None or hours_left <= 0:
            return
        
        if hours_left <= self.config.due_soon_hours:
            self.send_desktop_notification(
                "Task Due Soon",
                f"'{task.title}' is due in {hours_left:.0f} hours",
                sound=True
            )
    
    def notify_task_due_today(self, task: Task):
        """Notify that a task is due today."""
        if not self._should_notify("due_today"):
            return
        
        if task.due_date and task.due_date == date.today():
            self.send_desktop_notification(
                "Task Due Today",
                f"'{task.title}' is due today",
                sound=True
            )
    
    def notify_task_overdue(self, task: Task):
        """Notify that a task is overdue."""
        if not self._should_notify("overdue"):
            return
        
        today = date.today()
        if task.due_date and task.due_date < today and task.status != TaskStatus.COMPLETED:
            days_overdue = (today - task.due_date).days
            self.send_desktop_notification(
                "Task Overdue",
                f"'{task.title}' is {days_overdue} day(s) overdue",
                sound=True
            )
    
    def notify_task_completed(self, task: Task):
        """Notify that a task was completed."""
        if not self._should_notify("completed"):
            return
        
        self.send_desktop_notification(
            "Task Completed",
            f"'{task.title}' has been marked as completed",
            sound=False
        )
    
    def notify_task_added(self, task: Task):
        """Notify that a new task was added."""
        if not self._should_notify("added"):
            return
        
        self.send_desktop_notification(
            "New Task Added",
            f"'{task.title}' has been added",
            sound=False
        )
    
    def notify_status_change(self, task: Task, old_status: TaskStatus):
        """Notify that a task's status has changed."""
        if not self._should_notify("status_change"):
            return
        
        if old_status == task.status:
            return
        
        self.send_desktop_notification(
            "Task Status Changed",
            f"'{task.title}': {old_status.value} -> {task.status.value}",
            sound=False
        )
    
    def _get_hours_until_due(self, task: Task) -> Optional[float]:
        """Calculate hours until task is due."""
        if task.due_date is None:
            return None
        
        due_datetime = datetime.combine(task.due_date, datetime.min.time())
        now = datetime.now()
        delta = due_datetime - now
        return delta.total_seconds() / 3600
    
    def _get_days_until_due(self, task: Task) -> Optional[int]:
        """Calculate days until task is due."""
        if task.due_date is None:
            return None
        
        today = date.today()
        delta = task.due_date - today
        return delta.days
    
    def check_tasks(self):
        """Check all tasks and send notifications for important events."""
        with self._lock:
            tasks = self.storage.get_all_tasks()
            
            # Check for new tasks (added since last check)
            for task in tasks:
                if task.id not in self._last_tasks:
                    self.notify_task_added(task)
            
            # Check for status changes
            for task in tasks:
                if task.id in self._last_tasks:
                    old_task = self._last_tasks[task.id]
                    if old_task.status != task.status:
                        self.notify_status_change(task, old_task.status)
                        
                        # Specific notifications for status changes
                        if task.status == TaskStatus.COMPLETED:
                            self.notify_task_completed(task)
            
            # Check for due-related notifications
            today = date.today()
            for task in tasks:
                if task.status == TaskStatus.COMPLETED:
                    continue
                
                if task.due_date:
                    days_until = self._get_days_until_due(task)
                    
                    if days_until is not None:
                        if days_until < 0:
                            self.notify_task_overdue(task)
                        elif days_until == 0:
                            self.notify_task_due_today(task)
                        else:
                            hours_until = self._get_hours_until_due(task)
                            if hours_until is not None and hours_until <= self.config.due_soon_hours:
                                self.notify_task_due_soon(task)
            
            # Update last known state
            self._last_tasks = {task.id: task for task in tasks}
    
    def start_monitoring(self):
        """Start the background monitoring thread."""
        if self._running:
            return
        
        if not self.config.enabled:
            print("Notifications are disabled. Enable them in notifications.toml")
            return
        
        self._running = True
        self._last_tasks = {task.id: task for task in self.storage.get_all_tasks()}
        
        def monitor_loop():
            while self._running:
                try:
                    self.check_tasks()
                except Exception as e:
                    print(f"Notification monitor error: {e}")
                time.sleep(self.config.check_interval_seconds)
        
        self._monitor_thread = threading.Thread(target=monitor_loop, daemon=True)
        self._monitor_thread.start()
        print(f"Notification monitor started (check interval: {self.config.check_interval_seconds}s)")
    
    def stop_monitoring(self):
        """Stop the background monitoring thread."""
        self._running = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=5)
            self._monitor_thread = None
        print("Notification monitor stopped")
    
    def is_running(self) -> bool:
        """Check if the monitor is currently running."""
        return self._running and self._monitor_thread is not None
    
    def toggle_monitoring(self, enable: bool):
        """Toggle monitoring on/off."""
        if enable:
            self.config.enabled = True
            self.start_monitoring()
        else:
            self.stop_monitoring()
            self.config.enabled = False
    
    def send_test_notification(self):
        """Send a test notification to verify setup."""
        self.send_desktop_notification(
            "Test Notification",
            "This is a test notification from Task Manager",
            sound=True
        )


# Convenience functions for CLI integration

def get_notification_config(config_path: str = DEFAULT_CONFIG_PATH) -> NotificationConfig:
    """Load or create notification configuration."""
    config = NotificationConfig.load(config_path)
    return config


def create_default_config(config_path: str = DEFAULT_CONFIG_PATH):
    """Create a default notification config file with comments."""
    config_content = """# Notification System Configuration
# Set enabled = true to turn on notifications

[notifications]
enabled = false
check_interval_seconds = 30  # How often to check for changes (in seconds)

# What to notify about
notify_on_due_soon = true      # Notify when task is due within due_soon_hours
due_soon_hours = 24            # Hours before due date to trigger "due soon" notification
notify_on_due_today = true     # Notify when task is due today
notify_on_overdue = true       # Notify when task is past due
notify_on_completed = true     # Notify when task is marked as completed
notify_on_added = true         # Notify when a new task is added
notify_on_status_change = true # Notify when task status changes

# Sound options
use_sound = false
# sound_command = ""           # Uncomment and set to enable sounds
# Examples:
#   Linux: sound_command = "paplay /usr/share/sounds/freedesktop/stereo/complete.oga"
#   macOS: sound_command = "afplay /System/Library/Sounds/Ping.aiff"
#   Windows: sound_command = "powershell -Command \"[System.Media.SystemSounds]::Beep.Play()\""
"""
    with open(config_path, "w") as f:
        f.write(config_content)
    print(f"Created default notification config at: {config_path}")


def run_notification_monitor(storage_file: str = "tasks.json"):
    """Start the notification monitor with default config."""
    config = get_notification_config()
    storage = TaskStorage(storage_file)
    manager = NotificationManager(storage, config)
    manager.start_monitoring()
    
    # Keep the main thread alive
    try:
        while manager.is_running():
            time.sleep(1)
    except KeyboardInterrupt:
        manager.stop_monitoring()


def send_test_notification():
    """Send a test notification."""
    config = get_notification_config()
    storage = TaskStorage("tasks.json")
    manager = NotificationManager(storage, config)
    manager.send_test_notification()
