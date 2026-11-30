#!/usr/bin/env python3
"""
Tests for Categories and Tags functionality
"""

import json
import os
import sys
import tempfile
import shutil
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from task_manager.models import Task, TaskStatus, TaskPriority
from task_manager.storage import TaskStorage


def setup_test_env():
    """Create a temporary directory for testing"""
    test_dir = tempfile.mkdtemp(prefix="task_manager_test_")
    storage_file = os.path.join(test_dir, "tasks.json")
    return test_dir, storage_file


def cleanup_test_env(test_dir):
    """Remove temporary directory"""
    shutil.rmtree(test_dir, ignore_errors=True)


def test_task_model_categories_tags():
    """Test Task model with categories and tags"""
    print("Testing Task model with categories and tags...")
    
    # Test 1: Create task with categories and tags
    task = Task(
        title="Test Task",
        description="Test description",
        categories=["work", "urgent"],
        tags=["backend", "api"]
    )
    assert task.categories == ["work", "urgent"], f"Expected ['work', 'urgent'], got {task.categories}"
    assert task.tags == ["backend", "api"], f"Expected ['backend', 'api'], got {task.tags}"
    print("  ✓ Create task with categories and tags")
    
    # Test 2: Add category
    task.add_category("important")
    assert "important" in task.categories, "Category 'important' should be added"
    assert len(task.categories) == 3, f"Expected 3 categories, got {len(task.categories)}"
    print("  ✓ Add category to task")
    
    # Test 3: Remove category
    task.remove_category("urgent")
    assert "urgent" not in task.categories, "Category 'urgent' should be removed"
    assert len(task.categories) == 2, f"Expected 2 categories, got {len(task.categories)}"
    print("  ✓ Remove category from task")
    
    # Test 4: Add tag
    task.add_tag("testing")
    assert "testing" in task.tags, "Tag 'testing' should be added"
    print("  ✓ Add tag to task")
    
    # Test 5: Remove tag
    task.remove_tag("api")
    assert "api" not in task.tags, "Tag 'api' should be removed"
    print("  ✓ Remove tag from task")
    
    # Test 6: Set categories (order may vary due to set())
    task.set_categories(["new_cat1", "new_cat2"])
    assert set(task.categories) == {"new_cat1", "new_cat2"}, f"Expected {{'new_cat1', 'new_cat2'}}, got {set(task.categories)}"
    print("  ✓ Set categories")
    
    # Test 7: Set tags (order may vary due to set())
    task.set_tags(["new_tag1", "new_tag2"])
    assert set(task.tags) == {"new_tag1", "new_tag2"}, f"Expected {{'new_tag1', 'new_tag2'}}, got {set(task.tags)}"
    print("  ✓ Set tags")
    
    # Test 8: Clear categories
    task.set_categories([])
    assert task.categories == [], f"Expected empty categories, got {task.categories}"
    print("  ✓ Clear categories")
    
    # Test 9: Clear tags
    task.set_tags([])
    assert task.tags == [], f"Expected empty tags, got {task.tags}"
    print("  ✓ Clear tags")
    
    # Test 10: to_dict with categories and tags
    task = Task(
        title="Test",
        categories=["cat1"],
        tags=["tag1"]
    )
    data = task.to_dict()
    assert "categories" in data, "categories should be in to_dict()"
    assert "tags" in data, "tags should be in to_dict()"
    assert data["categories"] == ["cat1"], f"Expected ['cat1'], got {data['categories']}"
    assert data["tags"] == ["tag1"], f"Expected ['tag1'], got {data['tags']}"
    print("  ✓ to_dict() includes categories and tags")
    
    # Test 11: from_dict with categories and tags
    data = {
        "title": "From Dict",
        "description": "",
        "status": "pending",
        "priority": "medium",
        "due_date": None,
        "id": "test-id",
        "created_at": "2024-01-01T00:00:00",
        "updated_at": "2024-01-01T00:00:00",
        "categories": ["cat1", "cat2"],
        "tags": ["tag1", "tag2"]
    }
    task = Task.from_dict(data)
    assert task.categories == ["cat1", "cat2"], f"Expected ['cat1', 'cat2'], got {task.categories}"
    assert task.tags == ["tag1", "tag2"], f"Expected ['tag1', 'tag2'], got {task.tags}"
    print("  ✓ from_dict() handles categories and tags")
    
    # Test 12: Empty categories and tags
    task = Task.from_dict({
        "title": "Empty",
        "description": "",
        "status": "pending",
        "priority": "medium",
        "due_date": None,
        "id": "test-id",
        "created_at": "2024-01-01T00:00:00",
        "updated_at": "2024-01-01T00:00:00"
    })
    assert task.categories == [], f"Expected empty categories, got {task.categories}"
    assert task.tags == [], f"Expected empty tags, got {task.tags}"
    print("  ✓ from_dict() handles missing categories and tags")
    
    print("✅ All Task model tests passed!\n")


def test_storage_categories_tags():
    """Test Storage with categories and tags"""
    print("Testing Storage with categories and tags...")
    
    test_dir, storage_file = setup_test_env()
    
    try:
        storage = TaskStorage(storage_file)
        
        # Test 1: Add task with categories and tags
        task = Task(
            title="Task 1",
            categories=["work"],
            tags=["urgent"]
        )
        storage.add_task(task)
        print("  ✓ Add task with categories and tags")
        
        # Test 2: Add another task
        task2 = Task(
            title="Task 2",
            categories=["personal"],
            tags=["routine"]
        )
        storage.add_task(task2)
        print("  ✓ Add second task with different categories and tags")
        
        # Test 3: Get tasks by category
        work_tasks = storage.get_tasks_by_category("work")
        assert len(work_tasks) == 1, f"Expected 1 work task, got {len(work_tasks)}"
        assert work_tasks[0].title == "Task 1", f"Expected 'Task 1', got {work_tasks[0].title}"
        print("  ✓ Get tasks by category")
        
        # Test 4: Get tasks by tag
        urgent_tasks = storage.get_tasks_by_tag("urgent")
        assert len(urgent_tasks) == 1, f"Expected 1 urgent task, got {len(urgent_tasks)}"
        assert urgent_tasks[0].title == "Task 1", f"Expected 'Task 1', got {urgent_tasks[0].title}"
        print("  ✓ Get tasks by tag")
        
        # Test 5: Get all categories
        categories = storage.get_all_categories()
        assert "work" in categories, "work should be in categories"
        assert "personal" in categories, "personal should be in categories"
        print(f"  ✓ Get all categories: {categories}")
        
        # Test 6: Get all tags
        tags = storage.get_all_tags()
        assert "urgent" in tags, "urgent should be in tags"
        assert "routine" in tags, "routine should be in tags"
        print(f"  ✓ Get all tags: {tags}")
        
        # Test 7: Update task categories
        storage.update_task(task.id, {"categories": ["work", "important"]})
        updated_task = storage.get_task(task.id)
        assert updated_task.categories == ["work", "important"], f"Expected ['work', 'important'], got {updated_task.categories}"
        print("  ✓ Update task categories")
        
        # Test 8: Update task tags
        storage.update_task(task.id, {"tags": ["urgent", "critical"]})
        updated_task = storage.get_task(task.id)
        assert updated_task.tags == ["urgent", "critical"], f"Expected ['urgent', 'critical'], got {updated_task.tags}"
        print("  ✓ Update task tags")
        
        # Test 9: Save and reload
        storage.save()
        storage2 = TaskStorage(storage_file)
        assert len(storage2.get_all_tasks()) == 2, "Should have 2 tasks after reload"
        assert storage2.get_task(task.id).categories == ["work", "important"], "Categories should persist"
        print("  ✓ Persist and reload categories and tags")
        
        print("✅ All Storage tests passed!\n")
        
    finally:
        cleanup_test_env(test_dir)


def test_cli_categories_tags():
    """Test CLI commands for categories and tags"""
    print("Testing CLI commands...")
    
    test_dir, storage_file = setup_test_env()
    original_tasks_json = "tasks.json"
    
    try:
        # Backup original tasks.json
        if os.path.exists(original_tasks_json):
            shutil.copy(original_tasks_json, original_tasks_json + ".backup")
        
        # Copy test storage file to current directory
        shutil.copy(storage_file, original_tasks_json)
        
        from task_manager.cli import TaskCLI
        from task_manager.storage import TaskStorage
        
        storage = TaskStorage(original_tasks_json)
        cli = TaskCLI(storage)
        
        # Test 1: Add task with categories and tags
        import argparse
        args = argparse.Namespace(
            title="CLI Test Task",
            description="CLI description",
            priority="medium",
            due=None,
            category=["cli_test"],
            tag=["test_tag"]
        )
        cli.handle_add(args)
        
        # Verify task was added
        tasks = storage.get_all_tasks()
        assert len(tasks) > 0, "Task should be added"
        assert tasks[-1].categories == ["cli_test"], f"Expected ['cli_test'], got {tasks[-1].categories}"
        assert tasks[-1].tags == ["test_tag"], f"Expected ['test_tag'], got {tasks[-1].tags}"
        print("  ✓ CLI add with categories and tags")
        
        # Test 2: List categories
        args = argparse.Namespace()
        print("\n  Categories:")
        cli.handle_categories(args)
        print()
        
        # Test 3: List tags
        args = argparse.Namespace()
        print("  Tags:")
        cli.handle_tags(args)
        print()
        
        print("✅ All CLI tests passed!\n")
        
    finally:
        # Restore original tasks.json
        if os.path.exists(original_tasks_json + ".backup"):
            shutil.move(original_tasks_json + ".backup", original_tasks_json)
        else:
            if os.path.exists(original_tasks_json):
                os.remove(original_tasks_json)
        cleanup_test_env(test_dir)


def test_edge_cases():
    """Test edge cases"""
    print("Testing edge cases...")
    
    # Test 1: Empty strings in categories/tags
    task = Task(title="Test")
    task.add_category("")
    task.add_tag("")
    assert "" not in task.categories, "Empty category should not be added"
    assert "" not in task.tags, "Empty tag should not be added"
    print("  ✓ Empty strings not added")
    
    # Test 2: Duplicate categories
    task.add_category("work")
    task.add_category("work")
    assert task.categories.count("work") == 1, "Duplicate category should not be added"
    print("  ✓ Duplicate categories not added")
    
    # Test 3: Duplicate tags
    task.add_tag("urgent")
    task.add_tag("urgent")
    assert task.tags.count("urgent") == 1, "Duplicate tag should not be added"
    print("  ✓ Duplicate tags not added")
    
    # Test 4: Remove non-existent category
    task.remove_category("nonexistent")  # Should not raise error
    print("  ✓ Remove non-existent category (no error)")
    
    # Test 5: Remove non-existent tag
    task.remove_tag("nonexistent")  # Should not raise error
    print("  ✓ Remove non-existent tag (no error)")
    
    print("✅ All edge case tests passed!\n")


def main():
    """Run all tests"""
    print("=" * 60)
    print("Running Categories and Tags Tests")
    print("=" * 60 + "\n")
    
    try:
        test_task_model_categories_tags()
        test_storage_categories_tags()
        test_edge_cases()
        test_cli_categories_tags()
        
        print("=" * 60)
        print("✅ ALL TESTS PASSED!")
        print("=" * 60)
        return 0
    except AssertionError as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
