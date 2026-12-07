"""
Tests for task manager export/import functionality
"""

import pytest
import os
import tempfile
import json
import csv
from datetime import date

from task_manager.models import Task, TaskStatus, TaskPriority
from task_manager.storage import TaskStorage
from task_manager.export_import import TaskExporter, TaskImporter, ExportFormat
from task_manager.exceptions import TaskManagerError, ValidationError, StorageReadError


class TestTaskExporter:
    """Tests for TaskExporter"""
    
    def test_export_json(self, task_storage_with_tasks, tmp_path):
        """Test exporting tasks to JSON"""
        exporter = TaskExporter(task_storage_with_tasks)
        output_file = str(tmp_path / "export.json")
        
        result = exporter.export(ExportFormat.JSON, output_path=output_file)
        
        assert os.path.exists(output_file)
        with open(output_file, 'r') as f:
            data = json.load(f)
        
        assert isinstance(data, list)
        assert len(data) == 3  # task_storage_with_tasks has 3 tasks
        assert all('title' in task for task in data)
    
    def test_export_csv(self, task_storage_with_tasks, tmp_path):
        """Test exporting tasks to CSV"""
        exporter = TaskExporter(task_storage_with_tasks)
        output_file = str(tmp_path / "export.csv")
        
        result = exporter.export(ExportFormat.CSV, output_path=output_file)
        
        assert os.path.exists(output_file)
        with open(output_file, 'r') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        
        assert len(rows) == 3
        assert all('title' in row for row in rows)
    
    def test_export_txt(self, task_storage_with_tasks, tmp_path):
        """Test exporting tasks to TXT"""
        exporter = TaskExporter(task_storage_with_tasks)
        output_file = str(tmp_path / "export.txt")
        
        result = exporter.export(ExportFormat.TXT, output_path=output_file)
        
        assert os.path.exists(output_file)
        with open(output_file, 'r') as f:
            content = f.read()
        
        assert "TASK MANAGER EXPORT" in content
        assert "Total: 3 tasks" in content
    
    def test_export_to_string(self, task_storage_with_tasks):
        """Test exporting to string instead of file"""
        exporter = TaskExporter(task_storage_with_tasks)
        
        result = exporter.export(ExportFormat.JSON, output_path=None)
        
        assert isinstance(result, str)
        data = json.loads(result)
        assert len(data) == 3
    
    def test_export_with_all_flag(self, task_storage_with_tasks, tmp_path):
        """Test exporting all tasks including archived"""
        # Add an archived task
        archived_task = Task(
            title="Archived Task",
            status=TaskStatus.ARCHIVED
        )
        task_storage_with_tasks.add_task(archived_task)
        
        exporter = TaskExporter(task_storage_with_tasks)
        
        # Export all tasks
        all_tasks = task_storage_with_tasks.get_all_tasks()
        result = exporter.export(ExportFormat.JSON, output_path=None, tasks=all_tasks)
        
        data = json.loads(result)
        assert len(data) == 4  # 3 original + 1 archived
    
    def test_export_specific_tasks(self, empty_storage, tmp_path):
        """Test exporting specific tasks"""
        task1 = Task(title="Task 1", priority=TaskPriority.HIGH)
        task2 = Task(title="Task 2", priority=TaskPriority.LOW)
        empty_storage.add_task(task1)
        empty_storage.add_task(task2)
        
        exporter = TaskExporter(empty_storage)
        
        # Export only high priority tasks
        high_priority_tasks = empty_storage.get_tasks_by_priority(TaskPriority.HIGH)
        result = exporter.export(ExportFormat.JSON, output_path=None, tasks=high_priority_tasks)
        
        data = json.loads(result)
        assert len(data) == 1
        assert data[0]['priority'] == 'high'


class TestTaskImporter:
    """Tests for TaskImporter"""
    
    def test_import_json(self, empty_storage, tmp_path):
        """Test importing tasks from JSON"""
        import_file = str(tmp_path / "import.json")
        
        # Create test data
        tasks = [
            {'title': 'Imported Task 1', 'priority': 'high'},
            {'title': 'Imported Task 2', 'priority': 'medium'}
        ]
        
        with open(import_file, 'w') as f:
            json.dump(tasks, f)
        
        importer = TaskImporter(empty_storage)
        result = importer.import_tasks(import_file, ExportFormat.JSON)
        
        assert result['imported'] == 2
        assert result['total'] == 2
        assert result['success'] is True
    
    def test_import_csv(self, empty_storage, tmp_path):
        """Test importing tasks from CSV"""
        import_file = str(tmp_path / "import.csv")
        
        # Create test CSV
        with open(import_file, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=['title', 'description', 'priority'])
            writer.writeheader()
            writer.writerow({'title': 'CSV Task 1', 'priority': 'high'})
            writer.writerow({'title': 'CSV Task 2', 'priority': 'low'})
        
        importer = TaskImporter(empty_storage)
        result = importer.import_tasks(import_file, ExportFormat.CSV)
        
        assert result['imported'] == 2
        assert result['total'] == 2
    
    def test_import_auto_detect_format(self, empty_storage, tmp_path):
        """Test auto-detection of file format"""
        import_file = str(tmp_path / "import.json")
        
        tasks = [{'title': 'Auto Detect Task'}]
        with open(import_file, 'w') as f:
            json.dump(tasks, f)
        
        importer = TaskImporter(empty_storage)
        # Don't specify format, let it auto-detect
        result = importer.import_tasks(import_file)
        
        assert result['imported'] == 1
    
    def test_import_duplicate_tasks(self, empty_storage, tmp_path):
        """Test importing duplicate tasks"""
        import_file = str(tmp_path / "import.json")
        
        # Add a task first
        task = Task(title="Existing Task")
        empty_storage.add_task(task)
        task_id = task.id
        
        # Create import file with same task ID
        tasks = [{'title': 'Existing Task', 'id': task_id}]
        with open(import_file, 'w') as f:
            json.dump(tasks, f)
        
        importer = TaskImporter(empty_storage)
        result = importer.import_tasks(import_file, ExportFormat.JSON)
        
        assert result['imported'] == 0  # Should skip duplicate
        assert len(result['errors']) == 1
    
    def test_import_auto_generated_ids(self, empty_storage, tmp_path):
        """Test importing tasks without IDs (should auto-generate)"""
        import_file = str(tmp_path / "import.json")
        
        tasks = [{'title': 'Task without ID'}]
        with open(import_file, 'w') as f:
            json.dump(tasks, f)
        
        importer = TaskImporter(empty_storage)
        result = importer.import_tasks(import_file, ExportFormat.JSON)
        
        assert result['imported'] == 1
        # Verify the task has an ID
        all_tasks = empty_storage.get_all_tasks()
        assert len(all_tasks) == 1
        assert len(all_tasks[0].id) == 36  # UUID length


class TestExportImportRoundtrip:
    """Test exporting and then importing tasks"""
    
    def test_json_roundtrip(self, empty_storage, tmp_path):
        """Test exporting to JSON and importing back"""
        # Add original tasks
        original_tasks = [
            Task(title="Task 1", description="Description 1", priority=TaskPriority.HIGH),
            Task(title="Task 2", due_date=date(2024, 12, 31)),
        ]
        
        for task in original_tasks:
            empty_storage.add_task(task)
        
        # Export
        exporter = TaskExporter(empty_storage)
        export_file = str(tmp_path / "roundtrip.json")
        exporter.export(ExportFormat.JSON, output_path=export_file)
        
        # Clear storage
        for task in empty_storage.get_all_tasks():
            empty_storage.safe_delete_task(task.id)
        
        assert len(empty_storage.get_all_tasks()) == 0
        
        # Import
        importer = TaskImporter(empty_storage)
        result = importer.import_tasks(export_file, ExportFormat.JSON)
        
        assert result['imported'] == 2
        assert result['success'] is True
        
        # Verify tasks
        imported_tasks = empty_storage.get_all_tasks()
        assert len(imported_tasks) == 2
        
        # Verify first task properties
        task1 = [t for t in imported_tasks if t.title == "Task 1"][0]
        assert task1.description == "Description 1"
        assert task1.priority == TaskPriority.HIGH
    
    def test_csv_roundtrip(self, empty_storage, tmp_path):
        """Test exporting to CSV and importing back"""
        # Add tasks
        original_tasks = [
            Task(title="CSV Task 1", priority=TaskPriority.MEDIUM),
            Task(title="CSV Task 2", description="Test description"),
        ]
        
        for task in original_tasks:
            empty_storage.add_task(task)
        
        # Export to CSV
        exporter = TaskExporter(empty_storage)
        export_file = str(tmp_path / "roundtrip.csv")
        exporter.export(ExportFormat.CSV, output_path=export_file)
        
        # Clear storage
        for task in empty_storage.get_all_tasks():
            empty_storage.safe_delete_task(task.id)
        
        # Import
        importer = TaskImporter(empty_storage)
        result = importer.import_tasks(export_file, ExportFormat.CSV)
        
        assert result['imported'] == 2
        assert len(empty_storage.get_all_tasks()) == 2


class TestExportImportErrors:
    """Test error handling in export/import"""
    
    def test_export_invalid_format(self, empty_storage):
        """Test exporting with invalid format"""
        exporter = TaskExporter(empty_storage)
        
        with pytest.raises(ValidationError):
            exporter.export('invalid_format')
    
    def test_import_invalid_format(self, empty_storage, tmp_path):
        """Test importing with invalid format"""
        import_file = str(tmp_path / "import.json")
        
        with open(import_file, 'w') as f:
            json.dump([{'title': 'Test'}], f)
        
        importer = TaskImporter(empty_storage)
        
        with pytest.raises(ValidationError):
            importer.import_tasks(import_file, 'invalid_format')
    
    def test_import_nonexistent_file(self, empty_storage, tmp_path):
        """Test importing a non-existent file"""
        importer = TaskImporter(empty_storage)
        
        with pytest.raises(StorageReadError):
            importer.import_tasks(str(tmp_path / "nonexistent.json"))
    
    def test_import_invalid_json(self, empty_storage, tmp_path):
        """Test importing an invalid JSON file"""
        import_file = str(tmp_path / "invalid.json")
        
        with open(import_file, 'w') as f:
            f.write("{ invalid json")
        
        importer = TaskImporter(empty_storage)
        
        with pytest.raises(TaskManagerError):
            importer.import_tasks(import_file, ExportFormat.JSON)


class TestExportHelperFunctions:
    """Test helper functions"""
    
    def test_get_default_export_path(self):
        """Test default export path generation"""
        from task_manager.export_import import get_default_export_path
        from datetime import datetime
        
        path = get_default_export_path(ExportFormat.JSON)
        assert path.endswith('.json')
        assert 'tasks_export_' in path
    
    def test_get_default_export_path_csv(self):
        """Test default export path for CSV"""
        from task_manager.export_import import get_default_export_path
        
        path = get_default_export_path(ExportFormat.CSV)
        assert path.endswith('.csv')
    
    def test_get_default_import_path(self):
        """Test default import path suggestion"""
        from task_manager.export_import import get_default_import_path
        
        path = get_default_import_path(ExportFormat.JSON)
        assert path == "tasks_import.json"
