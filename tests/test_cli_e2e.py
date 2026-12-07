"""
End-to-end tests for the task manager CLI.

Each test runs `python task.py ...` (or `python -m task_manager ...`) in a
subprocess whose working directory is a temporary folder, so the real
tasks.json / notifications.toml of the project are never touched.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TASK_PY = ROOT / "task.py"


def run_task(args, cwd, input_text=None, use_module=False):
    """Run the CLI in a subprocess inside `cwd` and return the CompletedProcess"""
    if use_module:
        cmd = [sys.executable, "-m", "task_manager", *args]
        env = {**os.environ, "PYTHONPATH": str(ROOT)}
    else:
        cmd = [sys.executable, str(TASK_PY), *args]
        env = None
    return subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        input=input_text,
        capture_output=True,
        text=True,
        timeout=60,
    )


def read_tasks(cwd):
    """Read the tasks.json produced in the subprocess working directory"""
    return json.loads((Path(cwd) / "tasks.json").read_text())


# ---------------------------------------------------------------------------
# Basic invocation
# ---------------------------------------------------------------------------

def test_no_args_prints_help(tmp_path):
    result = run_task([], tmp_path)
    assert result.returncode == 0
    assert "usage:" in result.stdout.lower()
    assert "add" in result.stdout and "list" in result.stdout


def test_invalid_command_exits_2(tmp_path):
    result = run_task(["bogus"], tmp_path)
    assert result.returncode == 2
    assert "invalid choice" in result.stderr


def test_invalid_date_exits_2(tmp_path):
    result = run_task(["add", "x", "--due", "not-a-date"], tmp_path)
    assert result.returncode == 2
    assert "Invalid date format" in result.stderr


def test_module_entrypoint_works(tmp_path):
    result = run_task(["list"], tmp_path, use_module=True)
    assert result.returncode == 0
    assert "No tasks found" in result.stdout


# ---------------------------------------------------------------------------
# Full end-to-end workflow
# ---------------------------------------------------------------------------

def test_full_workflow(tmp_path):
    # add two tasks
    r = run_task(["add", "Write report", "-p", "high", "-c", "work", "-t", "urgent"], tmp_path)
    assert r.returncode == 0 and "Task added successfully" in r.stdout
    r = run_task(["add", "Buy groceries", "--due", "2999-01-01"], tmp_path)
    assert r.returncode == 0

    tasks = read_tasks(tmp_path)
    assert len(tasks) == 2
    report_id = next(t["id"] for t in tasks if t["title"] == "Write report")

    # list
    r = run_task(["list"], tmp_path)
    assert r.returncode == 0
    assert "Write report" in r.stdout and "Buy groceries" in r.stdout

    # list with filters
    r = run_task(["list", "-p", "high"], tmp_path)
    assert "Write report" in r.stdout and "Buy groceries" not in r.stdout
    r = run_task(["list", "--category", "work"], tmp_path)
    assert "Write report" in r.stdout and "Buy groceries" not in r.stdout

    # show
    r = run_task(["show", report_id], tmp_path)
    assert r.returncode == 0 and "Write report" in r.stdout and "urgent" in r.stdout

    # update
    r = run_task(["update", report_id, "-s", "in_progress", "--add-tag", "wip"], tmp_path)
    assert r.returncode == 0 and "Task updated successfully" in r.stdout
    task = next(t for t in read_tasks(tmp_path) if t["id"] == report_id)
    assert task["status"] == "in_progress" and "wip" in task["tags"]

    # subtasks
    r = run_task(["subtask", report_id, "add", "Draft outline"], tmp_path)
    assert "Subtask added" in r.stdout
    sub_id = next(
        t for t in read_tasks(tmp_path) if t["id"] == report_id
    )["subtasks"][0]["id"]
    r = run_task(["subtask", report_id, "toggle", sub_id[:8]], tmp_path)
    assert "done" in r.stdout
    r = run_task(["subtask", report_id, "list"], tmp_path)
    assert "Draft outline" in r.stdout and "(1/1)" in r.stdout

    # stats / categories / tags
    r = run_task(["stats"], tmp_path)
    assert "Total Tasks: 2" in r.stdout and "IN_PROGRESS" in r.stdout
    r = run_task(["categories"], tmp_path)
    assert "work (1 task(s))" in r.stdout
    r = run_task(["tags"], tmp_path)
    assert "urgent" in r.stdout and "wip" in r.stdout

    # export, delete, re-import
    export_file = tmp_path / "backup.json"
    r = run_task(["export", "-o", str(export_file)], tmp_path)
    assert r.returncode == 0 and "Successfully exported 2 tasks" in r.stdout

    r = run_task(["delete", report_id, "-f"], tmp_path)
    assert "deleted successfully" in r.stdout
    assert len(read_tasks(tmp_path)) == 1

    # empty the storage completely, then re-import the backup
    groceries_id = next(t["id"] for t in read_tasks(tmp_path))
    run_task(["delete", groceries_id, "-f"], tmp_path)
    r = run_task(["list"], tmp_path)
    assert "No tasks found" in r.stdout

    r = run_task(["import", str(export_file), "-f"], tmp_path)
    assert r.returncode == 0 and "Imported: 2 tasks" in r.stdout
    assert len(read_tasks(tmp_path)) == 2


def test_export_default_filename(tmp_path):
    """`export` without -o must create tasks_export_<timestamp>.json in cwd"""
    run_task(["add", "Something"], tmp_path)
    r = run_task(["export"], tmp_path)
    assert r.returncode == 0, r.stderr
    assert "Successfully exported 1 tasks" in r.stdout
    exported = list(tmp_path.glob("tasks_export_*.json"))
    assert len(exported) == 1
    assert json.loads(exported[0].read_text())[0]["title"] == "Something"


def test_delete_with_confirmation_prompt(tmp_path):
    run_task(["add", "Maybe delete"], tmp_path)
    task_id = read_tasks(tmp_path)[0]["id"]

    r = run_task(["delete", task_id], tmp_path, input_text="no\n")
    assert r.returncode == 0
    assert "cancelled" in r.stdout
    assert len(read_tasks(tmp_path)) == 1

    r = run_task(["delete", task_id], tmp_path, input_text="yes\n")
    assert "deleted successfully" in r.stdout
    assert read_tasks(tmp_path) == []


def test_import_nonexistent_file_exits_1(tmp_path):
    r = run_task(["import", str(tmp_path / "nope.json"), "-f"], tmp_path)
    assert r.returncode == 1
    assert "File not found" in r.stdout


def test_show_unknown_task(tmp_path):
    r = run_task(["show", "unknown-id"], tmp_path)
    assert r.returncode == 0
    assert "not found" in r.stdout


def test_state_isolated_between_runs(tmp_path):
    """A fresh directory starts empty; tasks persist across invocations"""
    r = run_task(["list"], tmp_path)
    assert "No tasks found" in r.stdout
    run_task(["add", "Persistent"], tmp_path)
    r = run_task(["list"], tmp_path)
    assert "Persistent" in r.stdout
