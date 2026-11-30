#!/usr/bin/env python3
"""
Simple test suite for Task Manager - Categories and Tags
"""

import sys
import os
import tempfile
import shutil
from datetime import date, timedelta

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from task_manager.models import Task, TaskStatus, TaskPriority
from task_manager.storage import TaskStorage


def test_categories_tags():
    """Test categories and tags functionality"""
    print("\n" + "="*60)
    print("TESTING CATEGORIES AND TAGS")
    print("="*60)
    
    test_dir = tempfile.mkdtemp()
    storage_file = os.path.join(test_dir, 'tasks.json')
    
    try:
        # Test 1: Create task with categories and tags
        print("\n1. Creating task with categories and tags...")
        task = Task(
            title="Test Task",
            categories=["work", "urgent"],
            tags=["backend", "api"]
        )
        assert task.categories == ["work", "urgent"]
        assert task.tags == ["backend", "api"]
        print("   ✓ Task created with categories and tags")
        
        # Test 2: Add/remove categories
        print("\n2. Testing add/remove categories...")
        task.add_category("important")
        assert "important" in task.categories
        task.remove_category("urgent")
        assert "urgent" not in task.categories
        print("   ✓ Add/remove categories works")
        
        # Test 3: Add/remove tags
        print("\n3. Testing add/remove tags...")
        task.add_tag("testing")
        assert "testing" in task.tags
        task.remove_tag("api")
        assert "api" not in task.tags
        print("   ✓ Add/remove tags works")
        
        # Test 4: Storage with categories and tags
        print("\n4. Testing storage with categories and tags...")
        storage = TaskStorage(storage_file)
        storage.add_task(task)
        
        work_tasks = storage.get_tasks_by_category("work")
        assert len(work_tasks) == 1
        print("   ✓ Filter by category works")
        
        backend_tasks = storage.get_tasks_by_tag("backend")
        assert len(backend_tasks) == 1
        print("   ✓ Filter by tag works")
        
        # Test 5: Get all categories and tags
        print("\n5. Testing get all categories and tags...")
        categories = storage.get_all_categories()
        assert "work" in categories
        assert "important" in categories
        print(f"   ✓ All categories: {categories}")
        
        tags = storage.get_all_tags()
        assert "backend" in tags
        assert "testing" in tags
        print(f"   ✓ All tags: {tags}")
        
        # Test 6: Set categories and tags
        print("\n6. Testing set categories and tags...")
        task2 = Task(title="Task 2")
        task2.set_categories(["personal", "hobby"])
        task2.set_tags(["fun", "relax"])
        assert set(task2.categories) == {"personal", "hobby"}
        assert set(task2.tags) == {"fun", "relax"}
        print("   ✓ Set categories and tags works")
        
        # Test 7: Persist and reload
        print("\n7. Testing persist and reload...")
        storage.add_task(task2)
        storage.save()
        
        storage2 = TaskStorage(storage_file)
        reloaded_task = storage2.get_task(task.id)
        assert reloaded_task.categories == task.categories
        assert reloaded_task.tags == task.tags
        print("   ✓ Persist and reload works")
        
        # Test 8: Serialization
        print("\n8. Testing serialization...")
        data = task.to_dict()
        assert "categories" in data
        assert "tags" in data
        assert data["categories"] == task.categories
        assert data["tags"] == task.tags
        print("   ✓ Serialization works")
        
        # Test 9: Deserialization
        print("\n9. Testing deserialization...")
        data["title"] = "From Dict"
        data["description"] = ""
        data["status"] = "pending"
        data["priority"] = "medium"
        data["due_date"] = None
        data["id"] = "test-id"
        data["created_at"] = "2024-01-01T00:00:00"
        data["updated_at"] = "2024-01-01T00:00:00"
        
        task3 = Task.from_dict(data)
        assert task3.categories == task.categories
        assert task3.tags == task.tags
        print("   ✓ Deserialization works")
        
        print("\n✅ ALL CATEGORIES AND TAGS TESTS PASSED!")
        return True
        
    except AssertionError as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        shutil.rmtree(test_dir, ignore_errors=True)


def test_existing_functionality():
    """Test that existing functionality still works"""
    print("\n" + "="*60)
    print("TESTING EXISTING FUNCTIONALITY")
    print("="*60)
    
    test_dir = tempfile.mkdtemp()
    storage_file = os.path.join(test_dir, 'tasks.json')
    
    try:
        storage = TaskStorage(storage_file)
        
        # Test 1: Add tasks
        print("\n1. Testing add tasks...")
        future_date = date.today() + timedelta(days=7)
        past_date = date.today() - timedelta(days=7)
        
        # Note: Default status is PENDING
        storage.add_task(Task('Task 1', priority=TaskPriority.HIGH, due_date=future_date))  # PENDING by default
        storage.add_task(Task('Task 2', priority=TaskPriority.LOW, due_date=past_date))  # PENDING by default
        storage.add_task(Task('Task 3', priority=TaskPriority.MEDIUM, status=TaskStatus.IN_PROGRESS))
        storage.add_task(Task('Task 4', status=TaskStatus.ARCHIVED))
        print("   ✓ Added 4 tasks")
        
        # Test 2: Get by status
        print("\n2. Testing get by status...")
        pending_tasks = storage.get_tasks_by_status(TaskStatus.PENDING)
        assert len(pending_tasks) == 2, f"Expected 2 pending tasks, got {len(pending_tasks)}"
        print("   ✓ Get by status works")
        
        # Test 3: Get by priority
        print("\n3. Testing get by priority...")
        high_tasks = storage.get_tasks_by_priority(TaskPriority.HIGH)
        assert len(high_tasks) == 1
        print("   ✓ Get by priority works")
        
        # Test 4: Get overdue tasks
        print("\n4. Testing get overdue tasks...")
        overdue_tasks = storage.get_overdue_tasks()
        assert len(overdue_tasks) == 1  # Task 2 has past date and is PENDING
        print("   ✓ Get overdue tasks works")
        
        # Test 5: Get all tasks
        print("\n5. Testing get all tasks...")
        all_tasks = storage.get_all_tasks()
        assert len(all_tasks) == 4
        print("   ✓ Get all tasks works")
        
        # Test 6: Update task
        print("\n6. Testing update task...")
        task_id = all_tasks[0].id
        storage.update_task(task_id, {'title': 'Updated Title', 'priority': TaskPriority.CRITICAL})
        updated_task = storage.get_task(task_id)
        assert updated_task.title == 'Updated Title'
        assert updated_task.priority == TaskPriority.CRITICAL
        print("   ✓ Update task works")
        
        # Test 7: Delete task
        print("\n7. Testing delete task...")
        storage.delete_task(task_id)
        remaining_tasks = storage.get_all_tasks()
        assert len(remaining_tasks) == 3
        print("   ✓ Delete task works")
        
        # Test 8: Save and reload
        print("\n8. Testing save and reload...")
        storage.save()
        storage2 = TaskStorage(storage_file)
        reloaded_tasks = storage2.get_all_tasks()
        assert len(reloaded_tasks) == 3
        print("   ✓ Save and reload works")
        
        print("\n✅ ALL EXISTING FUNCTIONALITY TESTS PASSED!")
        return True
        
    except AssertionError as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        shutil.rmtree(test_dir, ignore_errors=True)


def test_cli_integration():
    """Test CLI integration"""
    print("\n" + "="*60)
    print("TESTING CLI INTEGRATION")
    print("="*60)
    
    test_dir = tempfile.mkdtemp()
    storage_file = os.path.join(test_dir, 'tasks.json')
    
    try:
        from task_manager.cli import TaskCLI
        import argparse
        
        storage = TaskStorage(storage_file)
        cli = TaskCLI(storage)
        
        # Test 1: Add task with categories and tags via CLI
        print("\n1. Testing CLI add with categories and tags...")
        args = argparse.Namespace(
            title='CLI Test Task',
            description='Test description',
            priority='medium',
            due=None,
            category=['work', 'test'],
            tag=['urgent', 'cli']
        )
        cli.handle_add(args)
        
        tasks = storage.get_all_tasks()
        assert len(tasks) == 1
        assert set(tasks[0].categories) == {'work', 'test'}
        assert set(tasks[0].tags) == {'urgent', 'cli'}
        print("   ✓ CLI add works")
        
        # Test 2: List categories
        print("\n2. Testing list categories...")
        categories = storage.get_all_categories()
        assert 'work' in categories
        assert 'test' in categories
        print(f"   ✓ List categories: {categories}")
        
        # Test 3: List tags
        print("\n3. Testing list tags...")
        tags = storage.get_all_tags()
        assert 'urgent' in tags
        assert 'cli' in tags
        print(f"   ✓ List tags: {tags}")
        
        print("\n✅ ALL CLI INTEGRATION TESTS PASSED!")
        return True
        
    except AssertionError as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        shutil.rmtree(test_dir, ignore_errors=True)


def test_edge_cases():
    """Test edge cases"""
    print("\n" + "="*60)
    print("TESTING EDGE CASES")
    print("="*60)
    
    try:
        # Test 1: Empty categories and tags
        print("\n1. Testing empty categories and tags...")
        task = Task(title="Test")
        assert task.categories == []
        assert task.tags == []
        print("   ✓ Empty categories and tags")
        
        # Test 2: Empty string not added
        print("\n2. Testing empty string handling...")
        task.add_category("")
        task.add_tag("")
        assert "" not in task.categories
        assert "" not in task.tags
        print("   ✓ Empty strings not added")
        
        # Test 3: Duplicate handling
        print("\n3. Testing duplicate handling...")
        task.add_category("work")
        task.add_category("work")
        assert task.categories.count("work") == 1
        print("   ✓ Duplicates not added")
        
        # Test 4: Remove non-existent
        print("\n4. Testing remove non-existent...")
        task.remove_category("nonexistent")
        task.remove_tag("nonexistent")
        print("   ✓ Remove non-existent doesn't crash")
        
        # Test 5: Clear all
        print("\n5. Testing clear all...")
        task = Task(title="Test", categories=["cat1", "cat2"], tags=["tag1", "tag2"])
        task.set_categories([])
        task.set_tags([])
        assert task.categories == []
        assert task.tags == []
        print("   ✓ Clear all works")
        
        print("\n✅ ALL EDGE CASE TESTS PASSED!")
        return True
        
    except AssertionError as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests"""
    print("\n" + "="*60)
    print("TASK MANAGER - COMPREHENSIVE TEST SUITE")
    print("="*60)
    
    all_passed = True
    
    # Run all test suites
    if not test_categories_tags():
        all_passed = False
    
    if not test_existing_functionality():
        all_passed = False
    
    if not test_cli_integration():
        all_passed = False
    
    if not test_edge_cases():
        all_passed = False
    
    # Summary
    print("\n" + "="*60)
    if all_passed:
        print("✅ ALL TESTS PASSED!")
        print("="*60 + "\n")
        return 0
    else:
        print("❌ SOME TESTS FAILED")
        print("="*60 + "\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
