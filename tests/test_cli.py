"""
Tests for the TaskCLI command-line interface (in-process).

Each test drives TaskCLI.run() with a monkeypatched sys.argv and a
temporary storage file, capturing stdout with capsys.
"""

import json
import sys
from datetime import date

import pytest

from task_manager.cli import TaskCLI
from task_manager.models import Task, TaskStatus, TaskPriority
from task_manager.storage import TaskStorage


@pytest.fixture
def storage(tmp_path):
    """A TaskStorage backed by a file inside a temporary directory"""
    return TaskStorage(str(tmp_path / "tasks.json"))


def run_cli(storage, argv, monkeypatch, capsys, inputs=None):
    """Run the CLI in-process with the given arguments.

    Returns the captured (stdout, stderr) after the run.
    `inputs` is an optional list of answers fed to input() prompts.
    """
    monkeypatch.setattr(sys, "argv", ["task"] + argv)
    if inputs is not None:
        answers = iter(inputs)
        monkeypatch.setattr("builtins.input", lambda *a: next(answers))
    TaskCLI(storage).run()
    return capsys.readouterr()


def add_task(storage, title="Buy milk", **kwargs):
    """Add a task directly through the storage and return it"""
    task = Task(title=title, **kwargs)
    storage.add_task(task)
    return task


# ---------------------------------------------------------------------------
# Generic behaviour
# ---------------------------------------------------------------------------

def test_no_command_prints_help(storage, monkeypatch, capsys):
    out, _ = run_cli(storage, [], monkeypatch, capsys)
    assert "usage:" in out.lower()
    assert "add" in out and "list" in out


def test_invalid_command_exits_with_code_2(storage, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["task", "bogus"])
    with pytest.raises(SystemExit) as exc:
        TaskCLI(storage).run()
    assert exc.value.code == 2


def test_invalid_priority_rejected(storage, monkeypatch, capsys):
    with pytest.raises(SystemExit) as exc:
        run_cli(storage, ["add", "x", "-p", "bogus"], monkeypatch, capsys)
    assert exc.value.code == 2


def test_invalid_date_rejected(storage, monkeypatch, capsys):
    with pytest.raises(SystemExit) as exc:
        run_cli(storage, ["add", "x", "--due", "15/01/2024"], monkeypatch, capsys)
    assert exc.value.code == 2


# ---------------------------------------------------------------------------
# add
# ---------------------------------------------------------------------------

def test_add_task_defaults(storage, monkeypatch, capsys):
    out, _ = run_cli(storage, ["add", "Buy milk"], monkeypatch, capsys)
    assert "Task added successfully" in out
    assert "ID:" in out
    tasks = storage.get_all_tasks()
    assert len(tasks) == 1
    assert tasks[0].title == "Buy milk"
    assert tasks[0].priority == TaskPriority.MEDIUM
    assert tasks[0].status == TaskStatus.PENDING


def test_add_task_all_options(storage, monkeypatch, capsys):
    out, _ = run_cli(
        storage,
        ["add", "Call mom", "-d", "Birthday call", "-p", "high",
         "--due", "2099-01-15", "-c", "work", "-c", "family", "-t", "urgent"],
        monkeypatch, capsys,
    )
    assert "Task added successfully" in out
    assert "work" in out and "family" in out and "urgent" in out
    task = storage.get_all_tasks()[0]
    assert task.description == "Birthday call"
    assert task.priority == TaskPriority.HIGH
    assert task.due_date == date(2099, 1, 15)
    assert task.categories == ["work", "family"]
    assert task.tags == ["urgent"]


def test_add_persists_to_file(storage, monkeypatch, capsys):
    run_cli(storage, ["add", "Persisted"], monkeypatch, capsys)
    reloaded = TaskStorage(storage.storage_file)
    assert [t.title for t in reloaded.get_all_tasks()] == ["Persisted"]


# ---------------------------------------------------------------------------
# list
# ---------------------------------------------------------------------------

def test_list_empty(storage, monkeypatch, capsys):
    out, _ = run_cli(storage, ["list"], monkeypatch, capsys)
    assert "No tasks found" in out


def test_list_shows_tasks(storage, monkeypatch, capsys):
    add_task(storage, "Task A")
    add_task(storage, "Task B")
    out, _ = run_cli(storage, ["list"], monkeypatch, capsys)
    assert "Task A" in out and "Task B" in out
    assert "PENDING" in out


def test_list_short(storage, monkeypatch, capsys):
    add_task(storage, "Task A")
    add_task(storage, "Task B")
    out, _ = run_cli(storage, ["list", "--short"], monkeypatch, capsys)
    assert "Total: 2 tasks" in out


def test_list_filter_by_status(storage, monkeypatch, capsys):
    add_task(storage, "Open task")
    add_task(storage, "Done task", status=TaskStatus.COMPLETED)
    out, _ = run_cli(storage, ["list", "-s", "completed"], monkeypatch, capsys)
    assert "Done task" in out
    assert "Open task" not in out


def test_list_filter_by_priority(storage, monkeypatch, capsys):
    add_task(storage, "Low one", priority=TaskPriority.LOW)
    add_task(storage, "High one", priority=TaskPriority.HIGH)
    out, _ = run_cli(storage, ["list", "-p", "high"], monkeypatch, capsys)
    assert "High one" in out
    assert "Low one" not in out


def test_list_filter_by_category_and_tag(storage, monkeypatch, capsys):
    add_task(storage, "Work task", categories=["work"], tags=["urgent"])
    add_task(storage, "Home task", categories=["home"])
    out, _ = run_cli(storage, ["list", "--category", "work"], monkeypatch, capsys)
    assert "Work task" in out and "Home task" not in out
    out, _ = run_cli(storage, ["list", "--tag", "urgent"], monkeypatch, capsys)
    assert "Work task" in out and "Home task" not in out


def test_list_overdue(storage, monkeypatch, capsys):
    add_task(storage, "Overdue one", due_date=date(2000, 1, 1))
    add_task(storage, "Future one", due_date=date(2999, 1, 1))
    out, _ = run_cli(storage, ["list", "--overdue"], monkeypatch, capsys)
    assert "Overdue one" in out
    assert "Future one" not in out
    assert "OVERDUE" in out


def test_list_hides_archived_unless_all(storage, monkeypatch, capsys):
    add_task(storage, "Active task")
    add_task(storage, "Old task", status=TaskStatus.ARCHIVED)
    out, _ = run_cli(storage, ["list"], monkeypatch, capsys)
    assert "Active task" in out and "Old task" not in out
    out, _ = run_cli(storage, ["list", "--all"], monkeypatch, capsys)
    assert "Old task" in out


# ---------------------------------------------------------------------------
# show
# ---------------------------------------------------------------------------

def test_show_existing_task(storage, monkeypatch, capsys):
    task = add_task(storage, "Show me", description="details here")
    out, _ = run_cli(storage, ["show", task.id], monkeypatch, capsys)
    assert "Show me" in out
    assert task.id in out
    assert "details here" in out


def test_show_unknown_task(storage, monkeypatch, capsys):
    out, _ = run_cli(storage, ["show", "does-not-exist"], monkeypatch, capsys)
    assert "not found" in out


# ---------------------------------------------------------------------------
# update
# ---------------------------------------------------------------------------

def test_update_basic_fields(storage, monkeypatch, capsys):
    task = add_task(storage, "Old title")
    out, _ = run_cli(
        storage,
        ["update", task.id, "-t", "New title", "-d", "new desc",
         "-p", "critical", "-s", "in_progress", "--due", "2099-05-05"],
        monkeypatch, capsys,
    )
    assert "Task updated successfully" in out
    updated = storage.get_task(task.id)
    assert updated.title == "New title"
    assert updated.description == "new desc"
    assert updated.priority == TaskPriority.CRITICAL
    assert updated.status == TaskStatus.IN_PROGRESS
    assert updated.due_date == date(2099, 5, 5)


def test_update_status_completed(storage, monkeypatch, capsys):
    task = add_task(storage, "Finish me")
    run_cli(storage, ["update", task.id, "-s", "completed"], monkeypatch, capsys)
    assert storage.get_task(task.id).status == TaskStatus.COMPLETED


def test_update_categories_and_tags(storage, monkeypatch, capsys):
    task = add_task(storage, "CatTag", categories=["a", "b"], tags=["x"])
    run_cli(
        storage,
        ["update", task.id, "-c", "c", "--rm-category", "a",
         "--add-tag", "y", "--rm-tag", "x"],
        monkeypatch, capsys,
    )
    updated = storage.get_task(task.id)
    assert updated.categories == ["b", "c"]
    assert updated.tags == ["y"]


def test_update_clear_categories_and_tags(storage, monkeypatch, capsys):
    task = add_task(storage, "ClearMe", categories=["a"], tags=["x", "y"])
    run_cli(
        storage,
        ["update", task.id, "--clear-categories", "--clear-tags"],
        monkeypatch, capsys,
    )
    updated = storage.get_task(task.id)
    assert updated.categories == []
    assert updated.tags == []


def test_update_unknown_task(storage, monkeypatch, capsys):
    out, _ = run_cli(storage, ["update", "nope", "-t", "x"], monkeypatch, capsys)
    assert "not found" in out


def test_update_without_updates(storage, monkeypatch, capsys):
    task = add_task(storage, "NoChange")
    out, _ = run_cli(storage, ["update", task.id], monkeypatch, capsys)
    assert "No updates provided" in out


# ---------------------------------------------------------------------------
# delete
# ---------------------------------------------------------------------------

def test_delete_force(storage, monkeypatch, capsys):
    task = add_task(storage, "Delete me")
    out, _ = run_cli(storage, ["delete", task.id, "-f"], monkeypatch, capsys)
    assert "deleted successfully" in out
    assert storage.get_task(task.id) is None


def test_delete_confirm_yes(storage, monkeypatch, capsys):
    task = add_task(storage, "Delete me")
    out, _ = run_cli(storage, ["delete", task.id], monkeypatch, capsys, inputs=["yes"])
    assert "deleted successfully" in out
    assert storage.get_all_tasks() == []


def test_delete_confirm_no(storage, monkeypatch, capsys):
    task = add_task(storage, "Keep me")
    out, _ = run_cli(storage, ["delete", task.id], monkeypatch, capsys, inputs=["no"])
    assert "cancelled" in out
    assert storage.get_task(task.id) is not None


def test_delete_unknown_task(storage, monkeypatch, capsys):
    out, _ = run_cli(storage, ["delete", "nope", "-f"], monkeypatch, capsys)
    assert "not found" in out


# ---------------------------------------------------------------------------
# subtask
# ---------------------------------------------------------------------------

def test_subtask_add_list_toggle_rm(storage, monkeypatch, capsys):
    task = add_task(storage, "Parent")

    out, _ = run_cli(storage, ["subtask", task.id, "add", "Step 1"], monkeypatch, capsys)
    assert "Subtask added" in out
    sub = storage.get_task(task.id).subtasks[0]

    out, _ = run_cli(storage, ["subtask", task.id, "list"], monkeypatch, capsys)
    assert "Step 1" in out and "(0/1)" in out

    # toggle by unique id prefix
    out, _ = run_cli(storage, ["subtask", task.id, "toggle", sub.id[:8]], monkeypatch, capsys)
    assert "done" in out
    assert storage.get_task(task.id).subtasks[0].completed is True

    out, _ = run_cli(storage, ["subtask", task.id, "list"], monkeypatch, capsys)
    assert "(1/1)" in out

    out, _ = run_cli(storage, ["subtask", task.id, "rm", sub.id[:8]], monkeypatch, capsys)
    assert "removed" in out
    assert storage.get_task(task.id).subtasks == []


def test_subtask_unknown_task(storage, monkeypatch, capsys):
    out, _ = run_cli(storage, ["subtask", "nope", "list"], monkeypatch, capsys)
    assert "not found" in out


def test_subtask_add_without_title(storage, monkeypatch, capsys):
    task = add_task(storage, "Parent")
    out, _ = run_cli(storage, ["subtask", task.id, "add"], monkeypatch, capsys)
    assert "Usage:" in out


def test_subtask_toggle_unknown_subtask(storage, monkeypatch, capsys):
    task = add_task(storage, "Parent")
    out, _ = run_cli(storage, ["subtask", task.id, "toggle", "zzzz"], monkeypatch, capsys)
    assert "not found" in out


# ---------------------------------------------------------------------------
# categories / tags / stats
# ---------------------------------------------------------------------------

def test_categories_empty(storage, monkeypatch, capsys):
    out, _ = run_cli(storage, ["categories"], monkeypatch, capsys)
    assert "No categories found" in out


def test_categories_listed_with_counts(storage, monkeypatch, capsys):
    add_task(storage, "T1", categories=["work"])
    add_task(storage, "T2", categories=["work", "home"])
    out, _ = run_cli(storage, ["categories"], monkeypatch, capsys)
    assert "work (2 task(s))" in out
    assert "home (1 task(s))" in out


def test_tags_empty_and_listed(storage, monkeypatch, capsys):
    out, _ = run_cli(storage, ["tags"], monkeypatch, capsys)
    assert "No tags found" in out
    add_task(storage, "T1", tags=["urgent"])
    out, _ = run_cli(storage, ["tags"], monkeypatch, capsys)
    assert "urgent (1 task(s))" in out


def test_stats(storage, monkeypatch, capsys):
    add_task(storage, "A", status=TaskStatus.PENDING, priority=TaskPriority.HIGH)
    add_task(storage, "B", status=TaskStatus.COMPLETED, priority=TaskPriority.LOW)
    add_task(storage, "C", due_date=date(2000, 1, 1))  # overdue
    out, _ = run_cli(storage, ["stats"], monkeypatch, capsys)
    assert "Total Tasks: 3" in out
    assert "PENDING" in out and "COMPLETED" in out
    assert "Overdue Tasks: 1" in out


# ---------------------------------------------------------------------------
# export / import
# ---------------------------------------------------------------------------

def test_export_to_file_json(storage, monkeypatch, capsys, tmp_path):
    add_task(storage, "Export me")
    out_file = tmp_path / "out.json"
    out, _ = run_cli(
        storage, ["export", "--format", "json", "-o", str(out_file)],
        monkeypatch, capsys,
    )
    assert "Successfully exported 1 tasks" in out
    data = json.loads(out_file.read_text())
    assert len(data) == 1 and data[0]["title"] == "Export me"


def test_export_to_file_csv(storage, monkeypatch, capsys, tmp_path):
    add_task(storage, "CSV task")
    out_file = tmp_path / "out.csv"
    out, _ = run_cli(
        storage, ["export", "--format", "csv", "-o", str(out_file)],
        monkeypatch, capsys,
    )
    assert "Successfully exported" in out
    content = out_file.read_text()
    assert "CSV task" in content


def test_export_default_output_path(storage, monkeypatch, capsys, tmp_path):
    """`export` without -o must generate a default file name in the cwd"""
    monkeypatch.chdir(tmp_path)
    add_task(storage, "Default export")
    out, _ = run_cli(storage, ["export"], monkeypatch, capsys)
    assert "Successfully exported 1 tasks" in out
    exported = list(tmp_path.glob("tasks_export_*.json"))
    assert len(exported) == 1
    assert json.loads(exported[0].read_text())[0]["title"] == "Default export"


def test_export_invalid_format_rejected(storage, monkeypatch, capsys):
    with pytest.raises(SystemExit) as exc:
        run_cli(storage, ["export", "--format", "xml"], monkeypatch, capsys)
    assert exc.value.code == 2


def test_import_force(storage, monkeypatch, capsys, tmp_path):
    add_task(storage, "To import")
    export_file = tmp_path / "exp.json"
    run_cli(storage, ["export", "-o", str(export_file)], monkeypatch, capsys)

    fresh = TaskStorage(str(tmp_path / "fresh.json"))
    out, _ = run_cli(fresh, ["import", str(export_file), "-f"], monkeypatch, capsys)
    assert "Import completed" in out
    assert "Imported: 1 tasks" in out
    assert [t.title for t in fresh.get_all_tasks()] == ["To import"]


def test_import_nonexistent_file_exits_1(storage, monkeypatch, capsys):
    with pytest.raises(SystemExit) as exc:
        run_cli(storage, ["import", "/no/such/file.json", "-f"], monkeypatch, capsys)
    assert exc.value.code == 1


def test_import_prompt_for_path(storage, monkeypatch, capsys, tmp_path):
    add_task(storage, "Prompted")
    export_file = tmp_path / "exp.json"
    run_cli(storage, ["export", "-o", str(export_file)], monkeypatch, capsys)

    fresh = TaskStorage(str(tmp_path / "fresh2.json"))
    out, _ = run_cli(fresh, ["import", "-f"], monkeypatch, capsys, inputs=[str(export_file)])
    assert "Import completed" in out
    assert len(fresh.get_all_tasks()) == 1


def test_import_declined_confirmation(storage, monkeypatch, capsys, tmp_path):
    add_task(storage, "X")
    export_file = tmp_path / "exp.json"
    run_cli(storage, ["export", "-o", str(export_file)], monkeypatch, capsys)

    fresh = TaskStorage(str(tmp_path / "fresh3.json"))
    with pytest.raises(SystemExit) as exc:
        run_cli(fresh, ["import", str(export_file)], monkeypatch, capsys, inputs=["no"])
    assert exc.value.code == 0
    assert fresh.get_all_tasks() == []


# ---------------------------------------------------------------------------
# notify (config file is relative to cwd -> chdir into tmp_path)
# ---------------------------------------------------------------------------

def test_notify_config_on_status_off(storage, monkeypatch, capsys, tmp_path):
    monkeypatch.chdir(tmp_path)

    out, _ = run_cli(storage, ["notify", "config"], monkeypatch, capsys)
    assert (tmp_path / "notifications.toml").exists()

    out, _ = run_cli(storage, ["notify", "on"], monkeypatch, capsys)
    assert "Notifications enabled" in out

    out, _ = run_cli(storage, ["notify", "status"], monkeypatch, capsys)
    assert "Enabled: True" in out

    out, _ = run_cli(storage, ["notify", "off"], monkeypatch, capsys)
    assert "Notifications disabled" in out

    out, _ = run_cli(storage, ["notify", "status"], monkeypatch, capsys)
    assert "Enabled: False" in out


def test_notify_without_subcommand(storage, monkeypatch, capsys, tmp_path):
    monkeypatch.chdir(tmp_path)
    out, _ = run_cli(storage, ["notify"], monkeypatch, capsys)
    assert "task notify" in out
