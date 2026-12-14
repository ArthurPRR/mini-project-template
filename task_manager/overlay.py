"""
Always-on-top overlay window showing the current (in-progress) task,
with a collapsible, selectable list of open tasks to start or complete them.

Uses tkinter from the standard library, so no extra dependencies are needed.
The overlay polls the JSON storage file periodically, so it stays in sync
with changes made through the CLI (e.g. `task.py update <id> --status ...`).

On X11 the window is drawn as a rounded, borderless card (via the XShape
extension); on other windowing systems it falls back to a normal window.
"""

import math
import os
import tkinter as tk
from datetime import date, datetime
from typing import List, Optional, Tuple

from .models import Task, TaskStatus, TaskPriority
from .storage import TaskStorage

POLL_INTERVAL_MS = 2000  # refresh delay between two reads of tasks.json

# Catppuccin Mocha palette
BG = "#1e1e2e"          # card background
BG_INSET = "#11111b"    # listbox background
BORDER = "#313244"      # card outline / separators
FG = "#cdd6f4"          # main text
FG_DIM = "#a6adc8"      # secondary text
FG_MUTED = "#6c7086"    # captions
SELECT = "#585b70"
TEXT_DARK = "#11111b"

RADIUS = 14   # rounded corner radius of the card
PAD = 10      # padding between the window edge and the card content

PRIORITY_COLORS = {
    TaskPriority.LOW: "#a6e3a1",
    TaskPriority.MEDIUM: "#89b4fa",
    TaskPriority.HIGH: "#fab387",
    TaskPriority.CRITICAL: "#f38ba8",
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

BTN_START = "#89b4fa"       # blue
BTN_START_HOVER = "#a9c6fb"
BTN_DONE = "#a6e3a1"        # green
BTN_DONE_HOVER = "#c0eabb"
BTN_NEUTRAL = "#313244"     # gray
BTN_NEUTRAL_HOVER = "#45475a"

# TkDefaultFont may resolve to a font without the symbol glyphs used by the
# overlay (▶ ✓ ✕ ▸ ▾ ○ ● …, e.g. Helvetica on minimal X servers).
# DejaVu Sans covers them all; on core-X-font systems its family name is
# lowercased ("dejavu sans"), hence the case-insensitive lookup below.
PREFERRED_FONTS = ("DejaVu Sans", "Noto Sans", "Liberation Sans", "Arial")
FONT = PREFERRED_FONTS[0]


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


def _load_xshape():
    """Load libX11/libXext with proper ctypes signatures for rounded windows.

    Returns (x11, xext) or None when unavailable (non-X11 systems).
    """
    import ctypes
    import ctypes.util
    try:
        x11 = ctypes.CDLL(ctypes.util.find_library("X11"))
        xext = ctypes.CDLL(ctypes.util.find_library("Xext"))
    except Exception:
        return None
    p, l, i, u = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_uint
    x11.XOpenDisplay.restype = p
    x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    x11.XDefaultRootWindow.restype = l
    x11.XDefaultRootWindow.argtypes = [p]
    x11.XCreatePixmap.restype = l
    x11.XCreatePixmap.argtypes = [p, l, u, u, u]
    x11.XCreateGC.restype = p
    x11.XCreateGC.argtypes = [p, l, l, p]
    x11.XSetForeground.argtypes = [p, p, l]
    x11.XFillRectangle.argtypes = [p, l, p, i, i, u, u]
    x11.XFillArc.argtypes = [p, l, p, i, i, u, u, i, i]
    x11.XFreePixmap.argtypes = [p, l]
    x11.XFreeGC.argtypes = [p, p]
    x11.XFlush.argtypes = [p]
    x11.XQueryTree.restype = i
    x11.XQueryTree.argtypes = [p, l, ctypes.POINTER(l), ctypes.POINTER(l),
                                ctypes.POINTER(ctypes.POINTER(l)), ctypes.POINTER(u)]
    xext.XShapeCombineMask.argtypes = [p, l, i, i, i, l, i]
    return x11, xext


def _rounded_rect_points(w: int, h: int, r: int, step: int = 5) -> List[float]:
    """Polygon points approximating a rounded rectangle (for Canvas)."""
    pts: List[float] = []
    for cx, cy, a0 in ((w - r, r, 0), (w - r, h - r, 90), (r, h - r, 180), (r, r, 270)):
        for a in range(a0, a0 + 91, step):
            rad = math.radians(a)
            pts += [cx + r * math.cos(rad), cy + r * math.sin(rad)]
    return pts


class TaskOverlay:
    """Small always-on-top window: current task on top, collapsible task list below."""

    WIDTH = 360
    LIST_HEIGHT = 6

    def __init__(self, storage: TaskStorage):
        self.storage = storage
        self.current_task: Optional[Task] = None
        self.listed_tasks: List[Task] = []
        self.selected_id: Optional[str] = None
        self.list_visible = False
        self._popup: Optional[tk.Toplevel] = None
        self._subtasks_shown: List = []
        self._panel_task_id: Optional[str] = None
        self._selected_sub_id: Optional[str] = None
        self._panel_title = ""
        self._panel_progress = (0, 0)

        self.root = tk.Tk()
        # WSLg: keep a plain decorated window — alpha/override-redirect/XShape
        # windows are mapped but never painted by the WSLg compositor.
        self.root.title("Tâche en cours")
        self.root.attributes("-topmost", True)   # stay above all other windows
        self.root.attributes("-alpha", 0.97)
        self.root.resizable(False, False)
        self.root.configure(bg=BG)
        self.font = self._resolve_font()

        # Rounded borderless card on X11; normal decorated window otherwise
        self.rounded = False
        self._xshape = None
        self._xdisplay = None
        self._shape_win = None
        try:
            if self.root.tk.call("tk", "windowingsystem") == "x11":
                self._xshape = _load_xshape()
                if self._xshape is not None:
                    self.rounded = True
        except Exception:
            self.rounded = False

        if self.rounded:
            self.root.overrideredirect(True)
            self._xdisplay = self._xshape[0].XOpenDisplay(None)
            self._last_w = self._last_h = 0
            self.canvas = tk.Canvas(self.root, bg=BG, highlightthickness=0)
            self.canvas.pack(fill="both", expand=True)
            self.canvas.bind("<Configure>", lambda e: self._draw_card())
            self.content = tk.Frame(self.canvas, bg=BG)
            self._win_item = self.canvas.create_window(PAD, PAD, anchor="nw", window=self.content)
            self.content.bind("<Configure>", self._on_content_resize)
            # re-apply the rounded mask once the window itself has its final size
            self.root.bind("<Configure>", self._on_root_configure)
            self.canvas.bind("<Button-1>", self._drag_start)
            self.canvas.bind("<B1-Motion>", self._drag_move)
        else:
            self.content = tk.Frame(self.root, bg=BG)
            self.content.pack(fill="both", expand=True)

        # Accent stripe on the left edge, colored by the current task priority
        self.stripe = tk.Frame(self.content, bg=BORDER, width=5)
        self.stripe.pack(side="left", fill="y")

        self.card = tk.Frame(self.content, bg=BG)
        self.card.pack(side="left", fill="both", expand=True)

        # --- Header row: caption, priority badge, close button ---
        header = tk.Frame(self.card, bg=BG)
        header.pack(padx=14, pady=(12, 2), fill="x")
        self.caption = tk.Label(
            header, text="● TÂCHE EN COURS", bg=BG, fg=FG_MUTED,
            font=(self.font, 9, "bold"),
        )
        self.caption.pack(side="left")
        self.close_button = self._make_button(
            header, "✕", BTN_NEUTRAL, FG_DIM, self.root.destroy, hover=BTN_NEUTRAL_HOVER, small=True,
        )
        self.close_button.pack(side="right")
        self.badge = tk.Label(
            header, text="", bg=BG, fg=TEXT_DARK,
            font=(self.font, 8, "bold"), padx=7, pady=2,
        )
        self.badge.pack(side="right", padx=(0, 6))

        # --- Current task ---
        self.title_label = tk.Label(
            self.card, text="", bg=BG, fg=FG,
            font=(self.font, 13, "bold"), wraplength=self.WIDTH - 32, justify="left",
        )
        self.title_label.pack(padx=14, pady=(2, 2), anchor="w")

        self.meta_label = tk.Label(
            self.card, text="", bg=BG, fg=FG_DIM,
            font=(self.font, 9), wraplength=self.WIDTH - 32, justify="left",
        )
        self.meta_label.pack(padx=14, pady=1, anchor="w")

        self.desc_label = tk.Label(
            self.card, text="", bg=BG, fg=FG_DIM,
            font=(self.font, 9), wraplength=self.WIDTH - 32, justify="left",
        )
        self.desc_label.pack(padx=14, pady=1, anchor="w")

        self.tags_label = tk.Label(
            self.card, text="", bg=BG, fg="#89b4fa",
            font=(self.font, 8, "bold"), wraplength=self.WIDTH - 32, justify="left",
        )
        self.tags_label.pack(padx=14, pady=1, anchor="w")

        self.count_label = tk.Label(
            self.card, text="", bg=BG, fg=FG_MUTED, font=(self.font, 8, "italic"),
        )
        self.count_label.pack(padx=14, pady=(2, 0), anchor="w")

        # --- Collapsible subtasks of the selected/current task ---
        self.sub_frame = tk.Frame(self.card, bg=BG)  # packed only when a task is selected
        self.sub_visible = False
        self.sub_toggle = tk.Button(
            self.sub_frame, text="", anchor="w", command=self.toggle_subtasks,
            bg=BG, fg=FG, activebackground=BG, activeforeground=FG, relief="flat",
            font=(self.font, 9, "bold"), cursor="hand2",
        )
        self.sub_toggle.pack(padx=14, pady=(6, 2), fill="x")

        self.sub_body = tk.Frame(self.sub_frame, bg=BG)  # packed only when expanded
        sub_header = tk.Frame(self.sub_body, bg=BG)
        sub_header.pack(padx=14, fill="x")
        tk.Label(
            sub_header, text="Ajouter une sous-tâche :", bg=BG, fg=FG_DIM,
            font=(self.font, 9),
        ).pack(side="left")
        self._make_button(sub_header, "+", BTN_NEUTRAL, FG, self.open_add_subtask_popup,
                          hover=BTN_NEUTRAL_HOVER, small=True).pack(side="left", padx=(6, 4))
        self.sub_rm_button = self._make_button(
            sub_header, "✕", BTN_NEUTRAL, FG_DIM, self.remove_selected_subtask,
            hover=BTN_NEUTRAL_HOVER, small=True,
        )
        self.sub_rm_button.pack(side="right")

        sub_list_frame = tk.Frame(self.sub_body, bg=BG)
        sub_list_frame.pack(padx=14, pady=(2, 4), fill="x")
        self.sub_listbox = tk.Listbox(
            sub_list_frame, height=4, bg=BG_INSET, fg=FG,
            selectbackground=SELECT, selectforeground=FG, activestyle="none",
            font=(self.font, 9), relief="flat", highlightthickness=0,
            exportselection=False,
        )
        sub_scrollbar = tk.Scrollbar(sub_list_frame, orient="vertical", command=self.sub_listbox.yview)
        self.sub_listbox.configure(yscrollcommand=sub_scrollbar.set)
        self.sub_listbox.pack(side="left", fill="both", expand=True)
        sub_scrollbar.pack(side="right", fill="y")
        self.sub_listbox.bind("<<ListboxSelect>>", self._on_sub_select)
        self.sub_listbox.bind("<Button-1>", self._on_sub_click)  # click a row to toggle it

        # --- Collapsible, selectable list of open tasks ---
        self.separator = tk.Frame(self.card, bg=BORDER, height=1)
        self.separator.pack(fill="x", padx=14, pady=(8, 6))

        self.list_toggle = tk.Button(
            self.card, text="", anchor="w", command=self.toggle_list,
            bg=BG, fg=FG, activebackground=BG, activeforeground=FG, relief="flat",
            font=(self.font, 9, "bold"), cursor="hand2",
        )
        self.list_toggle.pack(padx=14, fill="x")

        self.list_frame = tk.Frame(self.card, bg=BG)  # packed only when expanded

        self.listbox = tk.Listbox(
            self.list_frame, height=self.LIST_HEIGHT, bg=BG_INSET, fg=FG,
            selectbackground=SELECT, selectforeground=FG, activestyle="none",
            font=(self.font, 9), relief="flat", highlightthickness=0,
            exportselection=False,
        )
        scrollbar = tk.Scrollbar(self.list_frame, orient="vertical", command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=scrollbar.set)
        self.listbox.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.listbox.bind("<<ListboxSelect>>", self._on_select)

        # --- Buttons acting on the selected task ---
        self.buttons = tk.Frame(self.card, bg=BG)
        self.buttons.pack(padx=14, pady=(8, 12), anchor="e")
        self.add_button = self._make_button(
            self.buttons, "+ Ajouter", BTN_NEUTRAL, FG, self.open_add_popup,
            hover=BTN_NEUTRAL_HOVER,
        )
        self.add_button.pack(side="left", padx=(0, 6))
        self.start_button = self._make_button(
            self.buttons, "▶ En cours", BTN_START, TEXT_DARK, self.mark_selected_in_progress,
            hover=BTN_START_HOVER,
        )
        self.start_button.pack(side="left", padx=(0, 6))
        self.done_button = self._make_button(
            self.buttons, "✓ Terminer", BTN_DONE, TEXT_DARK, self.mark_selected_done,
            hover=BTN_DONE_HOVER,
        )
        self.done_button.pack(side="left")

        # Drag the card by its background/header (borderless window has no title bar)
        for w in (header, self.caption, self.title_label, self.meta_label,
                  self.desc_label, self.tags_label, self.count_label):
            w.bind("<Button-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)

        self.root.protocol("WM_DELETE_WINDOW", self.root.destroy)

        self.refresh()
        self.root.update_idletasks()
        self.center_top_right()
        if self.rounded:
            self.root.after_idle(self._apply_shape)
        self.root.after(POLL_INTERVAL_MS, self._poll)

    def _resolve_font(self) -> str:
        """Pick an installed font family that covers the overlay's glyphs."""
        import tkinter.font as tkfont

        def lookup():
            try:
                fams = list(tkfont.families(self.root))
            except Exception:
                return None
            lower = {f.lower(): f for f in fams}
            for pref in PREFERRED_FONTS:
                if pref.lower() in lower:
                    return lower[pref.lower()]
            return None

        found = lookup()
        if found is None:
            self._ensure_symbol_font()
            found = lookup()
        return found or "TkDefaultFont"

    def _ensure_symbol_font(self):
        """Best effort: expose DejaVu Sans to the X server so core-X-font Tk
        can render the overlay's symbol glyphs. Local and reversible."""
        import shutil
        import subprocess
        src_dir = "/usr/share/fonts/truetype/dejavu"
        user_fonts = os.path.expanduser("~/.fonts")
        try:
            os.makedirs(user_fonts, exist_ok=True)
            for name in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"):
                src = os.path.join(src_dir, name)
                dst = os.path.join(user_fonts, name)
                if os.path.exists(src) and not os.path.exists(dst):
                    shutil.copy(src, dst)
            if os.path.exists(os.path.join(user_fonts, "DejaVuSans.ttf")):
                subprocess.run(["mkfontscale", user_fonts], capture_output=True)
                subprocess.run(["mkfontdir", user_fonts], capture_output=True)
                subprocess.run(["xset", "fp+", user_fonts], capture_output=True)
                subprocess.run(["xset", "fp", "rehash"], capture_output=True)
        except Exception:
            pass

    # --- rounded card plumbing (X11/XShape) ---

    def _on_content_resize(self, event):
        if not self.rounded:
            return
        self.canvas.config(width=event.width + 2 * PAD, height=event.height + 2 * PAD)
        self.canvas.coords(self._win_item, PAD, PAD)
        self._draw_card()

    def _on_root_configure(self, event):
        if not self.rounded:
            return
        if event.width == self._last_w and event.height == self._last_h:
            return
        self._last_w, self._last_h = event.width, event.height
        self.root.after_idle(self._apply_shape)

    def _draw_card(self):
        """Redraw the rounded card background + outline on the canvas."""
        if not self.rounded:
            return
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w < 2 * RADIUS or h < 2 * RADIUS:
            return
        self.canvas.delete("card")
        pts = _rounded_rect_points(w, h, RADIUS)
        self.canvas.create_polygon(*pts, fill=BG, outline=BORDER, width=1, tags="card")

    def _apply_shape(self):
        """Clip the window to a rounded rectangle using the XShape extension."""
        if not self.rounded:
            return
        try:
            import ctypes
            x11, xext = self._xshape
            dpy = self._xdisplay
            if self._shape_win is None:
                inner = ctypes.c_ulong(self.root.winfo_id())
                root_ret, parent_ret = ctypes.c_ulong(), ctypes.c_ulong()
                children = ctypes.POINTER(ctypes.c_ulong)()
                n = ctypes.c_uint()
                x11.XQueryTree(dpy, inner, ctypes.byref(root_ret), ctypes.byref(parent_ret),
                               ctypes.byref(children), ctypes.byref(n))
                self._shape_win = parent_ret if parent_ret.value != root_ret.value else inner
            w = self.root.winfo_width()
            h = self.root.winfo_height()
            if w < 2 * RADIUS or h < 2 * RADIUS:
                return
            r = RADIUS
            mask = x11.XCreatePixmap(dpy, x11.XDefaultRootWindow(dpy), w, h, 1)
            gc = x11.XCreateGC(dpy, mask, 0, None)
            x11.XSetForeground(dpy, gc, 1)
            x11.XFillRectangle(dpy, mask, gc, 0, r, w, h - 2 * r)
            x11.XFillRectangle(dpy, mask, gc, r, 0, w - 2 * r, h)
            for cx, cy in ((r, r), (w - r, r), (r, h - r), (w - r, h - r)):
                x11.XFillArc(dpy, mask, gc, cx - r, cy - r, 2 * r, 2 * r, 0, 23040)
            xext.XShapeCombineMask(dpy, self._shape_win, 0, 0, 0, mask, 0)  # ShapeBounding, ShapeSet
            x11.XFreePixmap(dpy, mask)
            x11.XFreeGC(dpy, gc)
            x11.XFlush(dpy)
        except Exception:
            # graceful fallback: normal decorated window
            self.rounded = False
            try:
                self.root.overrideredirect(False)
            except Exception:
                pass

    # --- window placement / dragging ---

    def center_top_right(self):
        """Place the window in the top-right corner of the screen."""
        self.root.update_idletasks()
        w = self.root.winfo_width()
        sw = self.root.winfo_screenwidth()
        self.root.geometry(f"+{sw - w - 20}+20")

    def _drag_start(self, event):
        self._drag_dx = event.x_root - self.root.winfo_x()
        self._drag_dy = event.y_root - self.root.winfo_y()

    def _drag_move(self, event):
        self.root.geometry(f"+{event.x_root - self._drag_dx}+{event.y_root - self._drag_dy}")

    # --- periodic refresh ---

    def _poll(self):
        """Periodic refresh: reload tasks and reschedule."""
        self.refresh()
        self.root.after(POLL_INTERVAL_MS, self._poll)

    # --- widgets helpers ---

    def _make_button(self, parent, text, bg, fg, command, hover=None, small=False):
        """Create a flat, colored button with a hover effect."""
        btn = tk.Button(
            parent, text=text, command=command, bg=bg, fg=fg,
            activebackground=bg, activeforeground=fg, relief="flat",
            font=(self.font, 8 if small else 9, "bold"),
            padx=4 if small else 10, pady=1 if small else 4,
            cursor="hand2", disabledforeground=FG_MUTED,
        )
        if hover:
            btn.bind("<Enter>", lambda e, b=btn, c=hover: self._on_hover(b, c))
            btn.bind("<Leave>", lambda e, b=btn, c=bg: self._on_hover(b, c))
        return btn

    @staticmethod
    def _on_hover(btn, color):
        if str(btn.cget("state")) != "disabled":
            btn.config(bg=color)

    def toggle_list(self):
        """Expand/collapse the task list."""
        if self.list_visible:
            self.list_frame.pack_forget()
            self.list_visible = False
        else:
            self.list_frame.pack(padx=14, pady=(2, 4), fill="x", before=self.buttons)
            self.list_visible = True
        self._update_toggle_text()
        self.root.update_idletasks()

    def _update_toggle_text(self):
        arrow = "▾" if self.list_visible else "▸"
        self.list_toggle.config(
            text=f"CHOISIR UNE TÂCHE ({len(self.listed_tasks)})  {arrow}"
        )

    @staticmethod
    def _format_item(task: Task) -> str:
        marker = "▶" if task.status == TaskStatus.IN_PROGRESS else "○"
        tag = PRIORITY_TAG[task.priority]
        title = task.title if len(task.title) <= 32 else task.title[:29] + "…"
        done, total = task.subtask_progress()
        progress = f" ({done}/{total})" if total else ""
        tags = " ".join(f"#{t}" for t in task.tags[:3])
        if len(task.tags) > 3:
            tags += f" +{len(task.tags) - 3}"
        if tags:
            tags = f"  {tags}"
        return f" {marker} [{tag}] {title}{progress}{tags}"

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

        # Header: accent stripe + priority badge follow the current task
        if task is None:
            self.stripe.config(bg=BORDER)
            self.badge.config(text="", bg=BG)
            self.title_label.config(text="✓ Aucune tâche en cours")
            self.meta_label.config(text="", fg=FG_DIM)
            self.desc_label.config(text="")
            self.tags_label.config(text="")
            self.count_label.config(text="")
        else:
            color = PRIORITY_COLORS.get(task.priority, FG_DIM)
            self.stripe.config(bg=color)
            self.badge.config(
                text=PRIORITY_LABELS.get(task.priority, "").upper(), bg=color,
            )
            self.title_label.config(text=task.title)
            meta_parts = [f"Priorité : {PRIORITY_LABELS.get(task.priority, task.priority.value)}"]
            if task.due_date:
                due_str = f"Échéance : {task.due_date.isoformat()}"
                if task.due_date < date.today():
                    due_str += " (EN RETARD)"
                meta_parts.append(due_str)
            self.meta_label.config(text="  •  ".join(meta_parts), fg=color)
            self.desc_label.config(text=task.description or "")
            self.tags_label.config(
                text=" ".join(f"#{t}" for t in task.tags) if task.tags else ""
            )
            if count > 1:
                self.count_label.config(text=f"+{count - 1} autre(s) tâche(s) en cours")
            else:
                self.count_label.config(text="")

        # List of open tasks. Keep the current scroll position across
        # refreshes, and preserve the user's selection: only fall back to the
        # current task when the selected task has disappeared.
        yview = self.listbox.yview()
        self.listed_tasks = get_open_tasks(self.storage)
        self.listbox.delete(0, tk.END)
        for t in self.listed_tasks:
            self.listbox.insert(tk.END, self._format_item(t))
        self.listbox.yview_moveto(yview[0])  # keep the scroll position across refreshes

        ids = [t.id for t in self.listed_tasks]
        previous_selected = self.selected_id
        if self.selected_id not in ids:
            self.selected_id = task.id if task is not None and task.id in ids else None
        selection_changed = self.selected_id != previous_selected
        if self.selected_id:
            index = ids.index(self.selected_id)
            self.listbox.selection_clear(0, tk.END)
            self.listbox.selection_set(index)
            # only scroll when the selection itself changed and is out of view,
            # so the poll does not move the list under the user's cursor
            if selection_changed and self.listbox.bbox(index) is None:
                self.listbox.see(index)
        else:
            self.listbox.selection_clear(0, tk.END)
        self._update_buttons()
        self._update_toggle_text()
        self._update_subtask_panel(task)

    # --- subtasks of the selected/current task ---

    def toggle_subtasks(self):
        """Expand/collapse the subtask body (the toggle row stays visible)."""
        if self.sub_visible:
            self.sub_body.pack_forget()
            self.sub_visible = False
        else:
            self.sub_body.pack(fill="x")
            self.sub_visible = True
        self._update_sub_toggle_text()
        self.root.update_idletasks()

    def _update_sub_toggle_text(self):
        arrow = "▾" if self.sub_visible else "▸"
        done, total = self._panel_progress
        self.sub_toggle.config(
            text=f"SOUS-TÂCHES DE « {self._panel_title} » ({done}/{total})  {arrow}"
        )

    def _update_subtask_panel(self, current_task):
        """Show the subtask toggle for the selected task (or the current one)."""
        panel_task = None
        if self.selected_id:
            panel_task = next(
                (t for t in self.storage.get_all_tasks() if t.id == self.selected_id), None
            )
        if panel_task is None:
            panel_task = current_task

        if panel_task is None:
            self._panel_task_id = None
            self.sub_frame.pack_forget()
            return

        self._panel_task_id = panel_task.id
        if not self.sub_frame.winfo_ismapped():
            self.sub_frame.pack(fill="x", before=self.separator)

        done, total = panel_task.subtask_progress()
        self._panel_progress = (done, total)
        self._panel_title = (
            panel_task.title if len(panel_task.title) <= 24 else panel_task.title[:21] + "…"
        )
        self._update_sub_toggle_text()

        # stable order (creation order): toggling a subtask only changes its
        # mark in place, so rows never move and the selection stays aligned;
        # keep scroll and selection across refreshes
        sub_yview = self.sub_listbox.yview()
        self._subtasks_shown = list(panel_task.subtasks)
        self.sub_listbox.delete(0, tk.END)
        for s in self._subtasks_shown:
            mark = "✓" if s.completed else "○"
            self.sub_listbox.insert(tk.END, f" {mark} {s.title}")
        self.sub_listbox.yview_moveto(sub_yview[0])

        shown_ids = [s.id for s in self._subtasks_shown]
        if self._selected_sub_id in shown_ids:
            index = shown_ids.index(self._selected_sub_id)
            self.sub_listbox.selection_clear(0, tk.END)
            self.sub_listbox.selection_set(index)
        else:
            self._selected_sub_id = None
            self.sub_listbox.selection_clear(0, tk.END)
        self.sub_rm_button.config(state="normal" if self._selected_sub_id else "disabled")

    def _on_sub_select(self, event=None):
        selection = self.sub_listbox.curselection()
        if selection and selection[0] < len(self._subtasks_shown):
            self._selected_sub_id = self._subtasks_shown[selection[0]].id
        else:
            self._selected_sub_id = None
        self.sub_rm_button.config(state="normal" if self._selected_sub_id else "disabled")

    def _on_sub_click(self, event):
        """Clicking a subtask row selects it and toggles its completed flag."""
        if not self._panel_task_id or not self._subtasks_shown:
            return
        index = self.sub_listbox.nearest(event.y)
        if 0 <= index < len(self._subtasks_shown):
            sub = self._subtasks_shown[index]
            self._selected_sub_id = sub.id
            self.sub_rm_button.config(state="normal")
            self.storage.toggle_subtask(self._panel_task_id, sub.id)
            self.refresh()

    def open_add_subtask_popup(self):
        """Open a small modal dialog to type a new subtask title.

        A normal WM-managed Toplevel is used on purpose: borderless
        override-redirect windows never receive keyboard focus on GNOME,
        so an inline entry would not be editable.
        """
        if not self._panel_task_id:
            return
        pop = tk.Toplevel(self.root)
        pop.title("Nouvelle sous-tâche")
        pop.attributes("-topmost", True)
        pop.configure(bg=BG)
        pop.resizable(False, False)

        tk.Label(pop, text="NOUVELLE SOUS-TÂCHE", bg=BG, fg=FG_MUTED,
                 font=(self.font, 9, "bold")).pack(padx=14, pady=(12, 4), anchor="w")
        entry = tk.Entry(pop, bg=BG_INSET, fg=FG, relief="flat",
                         insertbackground=FG, font=(self.font, 10))
        entry.pack(padx=14, fill="x", pady=(0, 4))
        err = tk.Label(pop, text="", bg=BG, fg=PRIORITY_COLORS[TaskPriority.CRITICAL],
                       font=(self.font, 8))
        err.pack(padx=14, anchor="w")

        row = tk.Frame(pop, bg=BG)
        row.pack(padx=14, pady=(4, 12), anchor="e")

        def submit():
            title = entry.get().strip()
            if not title:
                err.config(text="Le titre est obligatoire.")
                return
            self.storage.add_subtask(self._panel_task_id, title)
            pop.destroy()
            self.refresh()

        self._make_button(row, "Ajouter", BTN_DONE, TEXT_DARK, submit,
                          hover=BTN_DONE_HOVER).pack(side="left", padx=(0, 6))
        self._make_button(row, "Annuler", BTN_NEUTRAL, FG_DIM, pop.destroy,
                          hover=BTN_NEUTRAL_HOVER).pack(side="left")

        entry.bind("<Return>", lambda e: submit())
        pop.bind("<Escape>", lambda e: pop.destroy())
        pop.protocol("WM_DELETE_WINDOW", pop.destroy)
        pop.grab_set()  # modal
        pop.update_idletasks()
        x = self.root.winfo_x() - pop.winfo_width() - 10
        if x < 0:
            x = self.root.winfo_x() + self.root.winfo_width() + 10
        pop.geometry(f"+{max(x, 0)}+{self.root.winfo_y()}")
        entry.focus_set()

    def remove_selected_subtask(self):
        """Remove the subtask selected in the subtask list."""
        if self._panel_task_id and self._selected_sub_id:
            self.storage.remove_subtask(self._panel_task_id, self._selected_sub_id)
        self.refresh()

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

    # --- add-task popup ---

    def open_add_popup(self):
        """Open the modal popup used to add a task without the CLI."""
        if self._popup is not None and self._popup.winfo_exists():
            self._popup.lift()
            return

        pop = tk.Toplevel(self.root)
        self._popup = pop
        pop.title("Nouvelle tâche")
        pop.attributes("-topmost", True)
        pop.configure(bg=BG)
        pop.resizable(False, False)

        tk.Label(
            pop, text="NOUVELLE TÂCHE", bg=BG, fg=FG_MUTED,
            font=(self.font, 9, "bold"),
        ).pack(padx=14, pady=(12, 6), anchor="w")

        form = tk.Frame(pop, bg=BG)
        form.pack(padx=14, fill="x")

        self._e_title = tk.Entry(form, bg=BG_INSET, fg=FG, relief="flat",
                                 insertbackground=FG, font=(self.font, 10))
        self._e_desc = tk.Entry(form, bg=BG_INSET, fg=FG, relief="flat",
                                insertbackground=FG, font=(self.font, 9))
        self._e_due = tk.Entry(form, bg=BG_INSET, fg=FG, relief="flat",
                               insertbackground=FG, font=(self.font, 9))
        self._e_tags = tk.Entry(form, bg=BG_INSET, fg=FG, relief="flat",
                                insertbackground=FG, font=(self.font, 9))
        self._popup_priority = tk.StringVar(value=PRIORITY_LABELS[TaskPriority.MEDIUM])
        priority_menu = tk.OptionMenu(
            form, self._popup_priority, *[PRIORITY_LABELS[p] for p in TaskPriority]
        )
        priority_menu.config(bg=BG_INSET, fg=FG, activebackground=SELECT,
                             activeforeground=FG, relief="flat", highlightthickness=0,
                             font=(self.font, 9))
        priority_menu["menu"].config(bg=BG_INSET, fg=FG, activebackground=SELECT,
                                     activeforeground=FG, font=(self.font, 9))

        for label, widget in (
            ("Titre *", self._e_title),
            ("Description", self._e_desc),
            ("Priorité", priority_menu),
            ("Échéance (AAAA-MM-JJ)", self._e_due),
            ("Tags (séparés par des espaces)", self._e_tags),
        ):
            tk.Label(form, text=label, bg=BG, fg=FG_DIM,
                     font=(self.font, 9)).pack(anchor="w", pady=(4, 1))
            widget.pack(fill="x", pady=(0, 2))

        self._popup_error = tk.Label(pop, text="", bg=BG, fg=PRIORITY_COLORS[TaskPriority.CRITICAL],
                                     font=(self.font, 8))
        self._popup_error.pack(padx=14, anchor="w")

        row = tk.Frame(pop, bg=BG)
        row.pack(padx=14, pady=(6, 12), anchor="e")
        self._make_button(row, "Ajouter", BTN_DONE, TEXT_DARK, self._submit_add,
                          hover=BTN_DONE_HOVER).pack(side="left", padx=(0, 6))
        self._make_button(row, "Annuler", BTN_NEUTRAL, FG_DIM, pop.destroy,
                          hover=BTN_NEUTRAL_HOVER).pack(side="left")

        for entry in (self._e_title, self._e_desc, self._e_due, self._e_tags):
            entry.bind("<Return>", lambda e: self._submit_add())
        pop.bind("<Escape>", lambda e: pop.destroy())

        pop.protocol("WM_DELETE_WINDOW", pop.destroy)
        pop.grab_set()  # modal
        pop.update_idletasks()
        # place the popup next to the overlay card
        x = self.root.winfo_x() - pop.winfo_width() - 10
        if x < 0:
            x = self.root.winfo_x() + self.root.winfo_width() + 10
        pop.geometry(f"+{max(x, 0)}+{self.root.winfo_y()}")
        self._e_title.focus_set()

    def _submit_add(self):
        """Validate the popup form and create the task."""
        title = self._e_title.get().strip()
        if not title:
            self._popup_error.config(text="Le titre est obligatoire.")
            return
        due_str = self._e_due.get().strip()
        due_date = None
        if due_str:
            try:
                due_date = datetime.strptime(due_str, "%Y-%m-%d").date()
            except ValueError:
                self._popup_error.config(text="Échéance invalide (format AAAA-MM-JJ).")
                return
        priority = next(
            p for p in TaskPriority if PRIORITY_LABELS[p] == self._popup_priority.get()
        )
        tags = [
            t.lstrip("#").strip()
            for t in self._e_tags.get().split()
            if t.lstrip("#").strip()
        ]
        task = Task(
            title=title,
            description=self._e_desc.get().strip(),
            priority=priority,
            due_date=due_date,
            tags=tags,
        )
        self.storage.add_task(task)
        self._popup.destroy()
        self._popup = None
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
