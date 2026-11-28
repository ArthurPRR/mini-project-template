"""
Always-on-top overlay window showing the current (in-progress) task.

Uses tkinter from the standard library, so no extra dependencies are needed.
The overlay polls the JSON storage file periodically, so it stays in sync
with changes made through the CLI (e.g. `task.py update <id> --status ...`).
"""

import os
import tkinter as tk
from datetime import date
from typing import Optional, Tuple

from .models import Task, TaskStatus, TaskPriority
from .storage import TaskStorage

POLL_INTERVAL_MS = 2000  # refresh delay between two reads of tasks.json

PRIORITY_COLORS = {
    TaskPriority.LOW: "#2e7d32",
    TaskPriority.MEDIUM: "#1565c0",
    TaskPriority.HIGH: "#ef6c00",
    TaskPriority.CRITICAL: "#c62828",
}

PRIORITY_LABELS = {
    TaskPriority.LOW: "Basse",
    TaskPriority.MEDIUM: "Moyenne",
    TaskPriority.HIGH: "Haute",
    TaskPriority.CRITICAL: "Critique",
}


def get_current_task(storage: TaskStorage) -> Tuple[Optional[Task], int]:
    """Return (current in-progress task, number of in-progress tasks).

    When several tasks are in progress, the most recently updated one is
    considered the current task.
    """
    in_progress = [
        t for t in storage.get_all_tasks() if t.status == TaskStatus.IN_PROGRESS
    ]
    if not in_progress:
        return None, 0
    in_progress.sort(key=lambda t: t.updated_at, reverse=True)
    return in_progress[0], len(in_progress)


class TaskOverlay:
    """Small always-on-top window displaying the current task."""

    WIDTH = 340

    def __init__(self, storage: TaskStorage):
        self.storage = storage
        self.current_task: Optional[Task] = None

        self.root = tk.Tk()
        self.root.title("Tâche en cours")
        self.root.attributes("-topmost", True)   # stay above all other windows
        self.root.attributes("-alpha", 0.95)
        self.root.resizable(False, False)
        self.root.configure(bg="#1e1e2e")

        # Header
        self.header = tk.Label(
            self.root, text="⏱ TÂCHE EN COURS", bg="#1e1e2e", fg="#cdd6f4",
            font=("TkDefaultFont", 9, "bold"),
        )
        self.header.pack(padx=12, pady=(10, 2), anchor="w")

        # Task title
        self.title_label = tk.Label(
            self.root, text="", bg="#1e1e2e", fg="#cdd6f4",
            font=("TkDefaultFont", 12, "bold"), wraplength=self.WIDTH - 24,
            justify="left",
        )
        self.title_label.pack(padx=12, pady=2, anchor="w")

        # Priority + due date
        self.meta_label = tk.Label(
            self.root, text="", bg="#1e1e2e", fg="#a6adc8",
            font=("TkDefaultFont", 9), wraplength=self.WIDTH - 24, justify="left",
        )
        self.meta_label.pack(padx=12, pady=2, anchor="w")

        # Description
        self.desc_label = tk.Label(
            self.root, text="", bg="#1e1e2e", fg="#a6adc8",
            font=("TkDefaultFont", 9), wraplength=self.WIDTH - 24, justify="left",
        )
        self.desc_label.pack(padx=12, pady=2, anchor="w")

        # Extra in-progress tasks count
        self.count_label = tk.Label(
            self.root, text="", bg="#1e1e2e", fg="#6c7086",
            font=("TkDefaultFont", 8, "italic"),
        )
        self.count_label.pack(padx=12, pady=(2, 0), anchor="w")

        # Buttons
        buttons = tk.Frame(self.root, bg="#1e1e2e")
        buttons.pack(padx=12, pady=(8, 10), anchor="e")
        self.done_button = tk.Button(
            buttons, text="✓ Terminer", command=self.mark_done,
            font=("TkDefaultFont", 9), relief="flat", cursor="hand2",
        )
        self.done_button.pack(side="left", padx=(0, 6))
        tk.Button(
            buttons, text="✕ Fermer", command=self.root.destroy,
            font=("TkDefaultFont", 9), relief="flat", cursor="hand2",
        ).pack(side="left")

        self.root.protocol("WM_DELETE_WINDOW", self.root.destroy)

        self.refresh()
        self.center_top_right()
        self.root.after(POLL_INTERVAL_MS, self._poll)

    def center_top_right(self):
        """Place the window in the top-right corner of the screen."""
        self.root.update_idletasks()
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        sw = self.root.winfo_screenwidth()
        self.root.geometry(f"+{sw - w - 20}+20")

    def _poll(self):
        """Periodic refresh: reload tasks and reschedule."""
        self.refresh()
        self.root.after(POLL_INTERVAL_MS, self._poll)

    def refresh(self):
        """Reload tasks from disk and update the displayed content."""
        self.storage.load()
        task, count = get_current_task(self.storage)
        self.current_task = task

        if task is None:
            self.title_label.config(text="Aucune tâche en cours 🎉")
            self.meta_label.config(text="", fg="#a6adc8")
            self.desc_label.config(text="")
            self.count_label.config(text="")
            self.done_button.config(state="disabled")
            return

        self.title_label.config(text=task.title)

        color = PRIORITY_COLORS.get(task.priority, "#a6adc8")
        meta_parts = [f"Priorité : {PRIORITY_LABELS.get(task.priority, task.priority.value)}"]
        if task.due_date:
            overdue = task.due_date < date.today()
            due_str = f"Échéance : {task.due_date.isoformat()}"
            if overdue:
                due_str += " (EN RETARD)"
            meta_parts.append(due_str)
        self.meta_label.config(text="  •  ".join(meta_parts), fg=color)

        self.desc_label.config(text=task.description or "")
        if count > 1:
            self.count_label.config(text=f"+{count - 1} autre(s) tâche(s) en cours")
        else:
            self.count_label.config(text="")
        self.done_button.config(state="normal")

    def mark_done(self):
        """Mark the currently displayed task as completed."""
        if self.current_task is not None:
            self.storage.update_task(
                self.current_task.id, {"status": TaskStatus.COMPLETED}
            )
        self.refresh()

    def run(self):
        """Start the tkinter main loop."""
        self.root.mainloop()


def run_overlay(storage_file: Optional[str] = None):
    """Launch the overlay on top of the current task storage."""
    if storage_file is None:
        storage_file = os.path.join(os.getcwd(), TaskStorage.DEFAULT_STORAGE_FILE)
    storage = TaskStorage(storage_file)
    TaskOverlay(storage).run()
