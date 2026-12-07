"""
Export and import functionality for tasks
"""

import json
import csv
from pathlib import Path
from typing import List, Optional, Dict, Any
from datetime import date

from .models import Task, TaskStatus, TaskPriority
from .storage import TaskStorage
from .exceptions import (
    TaskManagerError,
    ValidationError,
    StorageWriteError,
    StorageReadError
)
from .validation import CLIValidator


class ExportFormat:
    """Supported export formats"""
    JSON = "json"
    CSV = "csv"
    TXT = "txt"


class TaskExporter:
    """Handles exporting tasks to various formats"""
    
    SUPPORTED_FORMATS = [ExportFormat.JSON, ExportFormat.CSV, ExportFormat.TXT]
    
    def __init__(self, storage: TaskStorage):
        self.storage = storage
    
    def export(self, format_type: str = ExportFormat.JSON, 
               output_path: Optional[str] = None, 
               tasks: Optional[List[Task]] = None) -> str:
        """
        Export tasks to the specified format
        
        Args:
            format_type: Format to export to (json, csv, txt)
            output_path: If provided, save to file. Otherwise return as string
            tasks: Specific tasks to export. If None, export all tasks
            
        Returns:
            Exported data as string (if output_path not provided)
        """
        if format_type not in self.SUPPORTED_FORMATS:
            raise ValidationError(
                f"Unsupported export format '{format_type}'. "
                f"Supported formats: {', '.join(self.SUPPORTED_FORMATS)}",
                field="format"
            )
        
        # Get tasks to export
        if tasks is None:
            tasks = self.storage.get_all_tasks()
        
        # Convert to exportable format
        if format_type == ExportFormat.JSON:
            result = self._export_json(tasks)
        elif format_type == ExportFormat.CSV:
            result = self._export_csv(tasks)
        elif format_type == ExportFormat.TXT:
            result = self._export_txt(tasks)
        
        # Save to file if output_path provided
        if output_path:
            CLIValidator.validate_file_path(output_path)
            try:
                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write(result)
            except Exception as e:
                raise StorageWriteError(output_path, e)
        
        return result
    
    def _export_json(self, tasks: List[Task]) -> str:
        """Export tasks to JSON format"""
        data = []
        for task in tasks:
            task_dict = task.to_dict()
            # Add readable status and priority
            task_dict['status_readable'] = task.status.value
            task_dict['priority_readable'] = task.priority.value
            data.append(task_dict)
        
        return json.dumps(data, indent=2, ensure_ascii=False)
    
    def _export_csv(self, tasks: List[Task]) -> str:
        """Export tasks to CSV format"""
        import io
        output = io.StringIO()
        
        # CSV header
        fieldnames = [
            'id', 'title', 'description', 'status', 'priority', 
            'due_date', 'created_at', 'updated_at'
        ]
        
        writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction='ignore')
        writer.writeheader()
        
        for task in tasks:
            task_dict = task.to_dict()
            writer.writerow(task_dict)
        
        return output.getvalue()
    
    def _export_txt(self, tasks: List[Task]) -> str:
        """Export tasks to plain text format"""
        lines = []
        lines.append("=" * 80)
        lines.append("TASK MANAGER EXPORT")
        lines.append("=" * 80)
        lines.append("")
        
        for i, task in enumerate(tasks, 1):
            lines.append(f"Task {i}:")
            lines.append(f"  Title: {task.title}")
            lines.append(f"  Status: {task.status.value}")
            lines.append(f"  Priority: {task.priority.value}")
            if task.description:
                lines.append(f"  Description: {task.description}")
            if task.due_date:
                lines.append(f"  Due Date: {task.due_date}")
            lines.append(f"  Created: {task.created_at}")
            lines.append(f"  Updated: {task.updated_at}")
            lines.append("-" * 40)
        
        lines.append(f"Total: {len(tasks)} tasks")
        lines.append("=" * 80)
        
        return "\n".join(lines)


class TaskImporter:
    """Handles importing tasks from various formats"""
    
    SUPPORTED_FORMATS = [ExportFormat.JSON, ExportFormat.CSV]
    
    def __init__(self, storage: TaskStorage):
        self.storage = storage
    
    def import_tasks(self, input_path: str, format_type: Optional[str] = None) -> dict:
        """
        Import tasks from a file
        
        Args:
            input_path: Path to the file to import
            format_type: Format of the file (optional, will be guessed)
            
        Returns:
            Dictionary with import statistics (imported, errors, etc.)
        """
        CLIValidator.validate_file_path(input_path)
        
        if not Path(input_path).exists():
            raise StorageReadError(input_path, FileNotFoundError(f"File not found: {input_path}"))
        
        # Guess format if not provided
        if format_type is None:
            format_type = self._guess_format(input_path)
        
        if format_type not in self.SUPPORTED_FORMATS:
            raise ValidationError(
                f"Unsupported import format '{format_type}'. "
                f"Supported formats: {', '.join(self.SUPPORTED_FORMATS)}",
                field="format"
            )
        
        # Read file content
        try:
            with open(input_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            raise StorageReadError(input_path, e)
        
        # Import based on format
        try:
            if format_type == ExportFormat.JSON:
                tasks = self._import_json(content)
            elif format_type == ExportFormat.CSV:
                tasks = self._import_csv(content)
            else:
                tasks = []
        except Exception as e:
            raise TaskManagerError(f"Failed to parse {format_type} file: {e}")
        
        # Add tasks to storage
        imported_count = 0
        errors = []
        
        for task_data in tasks:
            try:
                # Filter out fields that Task doesn't expect
                clean_data = self._filter_task_data(task_data)
                # Create task from dictionary
                task = Task.from_dict(clean_data, validate=False)
                # Check for duplicates
                existing = self.storage.safe_get_task(task.id)
                if not existing:
                    self.storage.add_task(task)
                    imported_count += 1
                else:
                    errors.append(f"Task with ID {task.id} already exists, skipped")
            except Exception as e:
                errors.append(f"Failed to import task: {e}")
        
        return {
            'imported': imported_count,
            'errors': errors,
            'total': len(tasks),
            'success': len(errors) == 0
        }
    
    def _guess_format(self, file_path: str) -> str:
        """Guess the format based on file extension"""
        file_path = file_path.lower()
        
        if file_path.endswith('.json'):
            return ExportFormat.JSON
        elif file_path.endswith('.csv'):
            return ExportFormat.CSV
        elif file_path.endswith('.txt'):
            return ExportFormat.TXT
        else:
            # Default to JSON
            return ExportFormat.JSON
    
    def _import_json(self, content: str) -> List[Dict[str, Any]]:
        """Import tasks from JSON content"""
        data = json.loads(content)
        
        if not isinstance(data, list):
            raise ValueError("JSON file should contain a list of tasks")
        
        return data
    
    def _import_csv(self, content: str) -> List[Dict[str, Any]]:
        """Import tasks from CSV content"""
        import io
        lines = io.StringIO(content)
        reader = csv.DictReader(lines)
        
        tasks = []
        for row in reader:
            task_data = dict(row)
            # Convert empty strings to None for optional fields
            for field in ['description', 'due_date', 'created_at', 'updated_at']:
                if field in task_data and task_data[field] == '':
                    if field == 'due_date':
                        task_data[field] = None
                    elif field in ['created_at', 'updated_at']:
                        task_data[field] = None
            tasks.append(task_data)
        
        return tasks
    
    def _filter_task_data(self, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """Filter task data to only include fields that Task model expects"""
        expected_fields = {
            'title', 'description', 'status', 'priority', 
            'due_date', 'id', 'created_at', 'updated_at'
        }
        return {k: v for k, v in task_data.items() if k in expected_fields}


def get_default_export_path(format_type: str = ExportFormat.JSON) -> str:
    """Get default export file path"""
    from datetime import datetime
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    return f"tasks_export_{timestamp}.{format_type}"


def get_default_import_path(format_type: str = ExportFormat.JSON) -> str:
    """Get default import file path suggestion"""
    return f"tasks_import.{format_type}"
