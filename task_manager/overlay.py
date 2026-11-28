"""
Always-on-top overlay window showing the current (in-progress) task,
with a selectable list of open tasks to start or complete them.

Uses tkinter from the standard library, so no extra dependencies are needed.
The overlay polls the JSON storage file periodically, so it stays in sync
with changes made through the CLI (e.g. `task.py update <id> --status ...`).
"""

import os
import tkinter as tk
from datetime import date
from typing import List, Optional, Tuple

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

PRIORITY_TAG = {
    TaskPriority.LOW: "L",
    TaskPriority.MEDIUM: "M",
    TaskPriority.HIGH: "H",
    TaskPriority.CRITICAL: "C",
}

PRIORITY_ORDER = {
    TaskPriority.CRITICAL: 0,
    TaskPriority.HIGH: 1,
    TaskPriority.MEDIUM: 2,
    TaskPriority.LOW: 3,
}

BG = "#1e1e2e"
BG_LIST = "#11111b"
FG = "#cdd6f4"
FG_DIM = "#a6adc8"
FG_MUTED = "#6c7086"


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


def get_open_tasks(storage: TaskStorage) -> List[Task]:
    """Return pending and in-progress tasks sorted by decreasing priority,
    then by due date and creation date."""
    tasks = [
        t for t in storage.get_all_tasks()
        if t.status in (TaskStatus.PENDING, TaskStatus.IN_PROGRESS)
    ]
    return sorted(
        tasks,
        key=lambda t: (PRIORITY_ORDER[t.priority], t.due_date or date.max, t.created_at),
    )


class TaskOverlay:
    """Small always-on-top window: current task on top, selectable task list below."""

    WIDTH = 340
    LIST_HEIGHT = 5

    def __init__(self, storage: TaskStorage):
        self.storage = storage
        self.current_task: Optional[Task] = None
        self.listed_tasks: List[Task] = []
        self.selected_id: Optional[str] = None

        self.root = tk.Tk()
        self.root.title("Tâche en cours")
        self.root.attributes("-topmost", True)   # stay above all other windows
        self.root.attributes("-alpha", 0.95)
        self.root.resizable(False, False)
        self.root.configure(bg=BG)

        # --- Header: current task ---
        tk.Label(
            self.root, text="⏱ TÂCHE EN COURS", bg=BG, fg=FG,
            font=("TkDefaultFont", 9, "bold"),
        ).pack(padx=12, pady=(10, 2), anchor="w")

        self.title_label = tk.Label(
            self.root, text="", bg=BG, fg=FG,
            font=("TkDefaultFont", 12, "bold"), wraplength=self.WIDTH - 24,
            justify="left",
        )
        self.title_label.pack(padx=12, pady=2, anchor="w")

        self.meta_label = tk.Label(
            self.root, text="", bg=BG, fg=FG_DIM,
            font=("TkDefaultFont", 9), wraplength=self.WIDTH - 24, justify="left",
        )
        self.meta_label.pack(padx=12, pady=2, anchor="w")

        self.desc_label = tk.Label(
            self.root, text="", bg=BG, fg=FG_DIM,
            font=("TkDefaultFont", 9), wraplength=self.WIDTH - 24, justify="left",
        )
        self.desc_label.pack(padx=12, pady=2, anchor="w")

        self.count_label = tk.Label(
            self.root, text="", bg=BG, fg=FG_MUTED,
            font=("TkDefaultFont", 8, "italic"),
        )
        self.count_label.pack(padx=12, pady=(2, 0), anchor="w")

        # --- Collapsible, selectable list of open tasks ---
        tk.Frame(self.root, bg="#313244", height=1).pack(fill="x", padx=12, pady=(6, 4))

        self.list_visible = False  # the list starts collapsed
        self.list_toggle = tk.Button(
            self.root, text="CHOISIR UNE TÂCHE  ▸", anchor="w",
            command=self.toggle_list, bg=BG, fg=FG,
            activebackground=BG, activeforeground=FG, relief="flat",
            font=("TkDefaultFont", 9, "bold"), cursor="hand2",
        )
        self.list_toggle.pack(padx=12, fill="x")

        self.list_frame = tk.Frame(self.root, bg=BG)  # packed only when expanded

        self.listbox = tk.Listbox(
            self.list_frame, height=self.LIST_HEIGHT, bg=BG_LIST, fg=FG,
            selectbackground="#45475a", selectforeground=FG, activestyle="none",
            font=("TkDefaultFont", 9), relief="flat", highlightthickness=0,
            exportselection=False,
        )
        scrollbar = tk.Scrollbar(self.list_frame, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=scrollbar.set)
        self.listbox.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.listbox.bind("<<ListboxSelect>>", self._on_select)

        # --- Buttons acting on the selected task ---
        self.buttons = tk.Frame(self.root, bg=BG)
        self.buttons.pack(padx=12, pady=(6, 10), anchor="e")
        self.start_button = tk.Button(
            self.buttons, text="▶ En cours", command=self.mark_selected_in_progress,
            font=("TkDefaultFont", 9), relief="flat", cursor="hand2",
        )
        self.start_button.pack(side="left", padx=(0, 6))
        self.done_button = tk.Button(
            self.buttons, text="✓ Terminer", command=self.mark_selected_done,
            font=("TkDefaultFont", 9), relief="flat", cursor="hand2",
        )
        self.done_button.pack(side="left", padx=(0, 6))
        tk.Button(
            self.buttons, text="✕ Fermer", command=self.root.destroy,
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
        sw = self.root.winfo_screenwidth()
        self.root.geometry(f"+{sw - w - 20}+20")

    def _poll(self):
        """Periodic refresh: reload tasks and reschedule."""
        self.refresh()
        self.root.after(POLL_INTERVAL_MS, self._poll)

    def toggle_list(self):
        """Expand/collapse the task list."""
        if self.list_visible:
            self.list_frame.pack_forget()
            self.list_toggle.config(text="CHOISIR UNE TÂCHE  ▸")
            self.list_visible = False
        else:
            self.list_frame.pack(padx=12, pady=(2, 4), fill="x", before=self.buttons)
            self.list_toggle.config(text="CHOISIR UNE TÂCHE  ▾")
            self.list_visible = True
        self.root.update_idletasks()

    @staticmethod
    def _format_item(task: Task) -> str:
        marker = "▶" if task.status == TaskStatus.IN_PROGRESS else "○"
        tag = PRIORITY_TAG[task.priority]
        title = task.title if len(task.title) <= 34 else task.title[:31] + "…"
        return f"{marker} [{tag}] {title}"

    def _on_select(self, event=None):
        """Track the task selected in the listbox."""
        selection = self.listbox.curselection()
        if selection:
            self.selected_id = self.listed_tasks[selection[0]].id
        else:
            self.selected_id = None
        self._update_buttons()

    def _update_buttons(self):
        state = "normal" if self.selected_id else "disabled"
        self.start_button.config(state=state)
        self.done_button.config(state=state)

    def refresh(self):
        """Reload tasks from disk and update the whole overlay."""
        self.storage.load()
        task, count = get_current_task(self.storage)
        self.current_task = task

        # Header
        if task is None:
            self.title_label.config(text="Aucune tâche en cours 🎉")
            self.meta_label.config(text="", fg=FG_DIM)
            self.desc_label.config(text="")
            self.count_label.config(text="")
        else:
            self.title_label.config(text=task.title)
            color = PRIORITY_COLORS.get(task.priority, FG_DIM)
            meta_parts = [f"Priorité : {PRIORITY_LABELS.get(task.priority, task.priority.value)}"]
            if task.due_date:
                due_str = f"Échéance : {task.due_date.isoformat()}"
                if task.due_date < date.today():
                    due_str += " (EN RETARD)"
                meta_parts.append(due_str)
            self.meta_label.config(text="  •  ".join(meta_parts), fg=color)
            self.desc_label.config(text=task.description or "")
            if count > 1:
                self.count_label.config(text=f"+{count - 1} autre(s) tâche(s) en cours")
            else:
                self.count_label.config(text="")

        # List of open tasks; preselect the current task when there is one
        self.listed_tasks = get_open_tasks(self.storage)
        self.listbox.delete(0, tk.END)
        for t in self.listed_tasks:
            self.listbox.insert(tk.END, self._format_item(t))

        ids = [t.id for t in self.listed_tasks]
        if self.selected_id not in ids:
            # The selected task disappeared (e.g. completed via the CLI):
            # fall back to the current task. A selection made by the user
            # is deliberately preserved across refreshes.
            self.selected_id = task.id if task is not None and task.id in ids else None
        if self.selected_id:
            self.listbox.selection_clear(0, tk.END)
            self.listbox.selection_set(ids.index(self.selected_id))
            self.listbox.see(ids.index(self.selected_id))
        else:
            self.listbox.selection_clear(0, tk.END)
        self._update_buttons()

    def mark_selected_in_progress(self):
        """Set the selected task as the current (in-progress) one."""
        if self.selected_id:
            self.storage.update_task(
                self.selected_id, {"status": TaskStatus.IN_PROGRESS}
            )
        self.refresh()

    def mark_selected_done(self):
        """Mark the selected task as completed."""
        if self.selected_id:
            self.storage.update_task(
                self.selected_id, {"status": TaskStatus.COMPLETED}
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
