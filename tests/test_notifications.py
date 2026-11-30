#!/usr/bin/env python3
"""
Tests for Notification System functionality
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
from task_manager.notifications import NotificationConfig, NotificationManager, create_default_config


def setup_test_env():
    """Create a temporary directory for testing"""
    test_dir = tempfile.mkdtemp(prefix="notifications_test_")
    storage_file = os.path.join(test_dir, "tasks.json")
    config_file = os.path.join(test_dir, "notifications.toml")
    return test_dir, storage_file, config_file


def cleanup_test_env(test_dir):
    """Remove temporary directory"""
    shutil.rmtree(test_dir, ignore_errors=True)


def test_notification_config():
    """Test NotificationConfig class"""
    print("Testing NotificationConfig...")
    
    test_dir, storage_file, config_file = setup_test_env()
    
    try:
        # Test 1: Default config
        config = NotificationConfig()
        assert config.enabled == False, "Default config should have enabled=False"
        assert config.check_interval_seconds == 30, "Default interval should be 30"
        print("  ✓ Default config values")
        
        # Test 2: Load from file (non-existent)
        config = NotificationConfig.load(config_file)
        assert config.enabled == False, "Should return default config if file doesn't exist"
        print("  ✓ Load from non-existent file")
        
        # Test 3: Create and save config
        config.enabled = True
        config.due_soon_hours = 48
        config.save(config_file)
        assert os.path.exists(config_file), "Config file should be created"
        print("  ✓ Save config to file")
        
        # Test 4: Load saved config
        config2 = NotificationConfig.load(config_file)
        assert config2.enabled == True, "Should load enabled=True"
        assert config2.due_soon_hours == 48, "Should load due_soon_hours=48"
        print("  ✓ Load saved config")
        
        # Test 5: Default config creation
        create_default_config(config_file + "_default")
        assert os.path.exists(config_file + "_default"), "Default config file should be created"
        with open(config_file + "_default", "r") as f:
            content = f.read()
            assert "[notifications]" in content, "Should contain [notifications] section"
            assert "enabled = false" in content, "Should have enabled = false"
        print("  ✓ Create default config file")
        
        print("✅ All NotificationConfig tests passed!\n")
        
    finally:
        cleanup_test_env(test_dir)


def test_notification_manager():
    """Test NotificationManager class"""
    print("Testing NotificationManager...")
    
    test_dir, storage_file, config_file = setup_test_env()
    
    try:
        # Setup storage with test tasks
        storage = TaskStorage(storage_file)
        
        # Add test tasks
        from datetime import date, timedelta
        future_date = date.today() + timedelta(days=30)
        past_date = date.today() - timedelta(days=10)
        
        task1 = Task(
            title="Test Task 1",
            due_date=future_date,  # In the future
            priority=TaskPriority.HIGH
        )
        task2 = Task(
            title="Test Task 2",
            due_date=past_date,  # In the past (overdue)
            priority=TaskPriority.MEDIUM,
            status=TaskStatus.PENDING
        )
        task3 = Task(
            title="Test Task 3",
            status=TaskStatus.COMPLETED
        )
        
        storage.add_task(task1)
        storage.add_task(task2)
        storage.add_task(task3)
        
        # Test 1: Create manager with config
        config = NotificationConfig()
        manager = NotificationManager(storage, config)
        assert manager.storage == storage, "Should store storage reference"
        assert manager.config == config, "Should store config reference"
        print("  ✓ Create NotificationManager")
        
        # Test 2: Check hours until due
        from datetime import date, timedelta
        # Use a date well in the future to avoid negative hours
        future_date = date.today() + timedelta(days=365)
        task_due_soon = Task(
            title="Due Soon",
            due_date=future_date
        )
        hours = manager._get_hours_until_due(task_due_soon)
        assert hours is not None, "Should return hours"
        # The task is due in 365 days, so hours should be positive and large
        assert hours > 0, f"Should have positive hours, got {hours}"
        print("  ✓ Calculate hours until due")
        
        # Test 3: Check days until due
        task_due_tomorrow = Task(
            title="Due Tomorrow",
            due_date=date.today() + timedelta(days=1)
        )
        days = manager._get_days_until_due(task_due_tomorrow)
        assert days == 1, f"Should be 1 day, got {days}"
        print("  ✓ Calculate days until due")
        
        # Test 4: Check due soon notification (disabled)
        config.notify_on_due_soon = True
        manager.config = config
        # This should not raise an error even if notifications are disabled globally
        manager.notify_task_due_soon(task1)
        print("  ✓ Notify due soon (config check)")
        
        # Test 5: Check overdue notification
        manager.notify_task_overdue(task2)
        print("  ✓ Notify overdue (config check)")
        
        # Test 6: Check completed notification
        manager.notify_task_completed(task3)
        print("  ✓ Notify completed (config check)")
        
        # Test 7: Check task added notification
        new_task = Task(title="New Task")
        manager.notify_task_added(new_task)
        print("  ✓ Notify task added (config check)")
        
        # Test 8: Check status change notification
        old_status = TaskStatus.PENDING
        task2.status = TaskStatus.IN_PROGRESS
        manager.notify_status_change(task2, old_status)
        print("  ✓ Notify status change (config check)")
        
        # Test 9: Check tasks method
        manager._last_tasks = {}
        manager.check_tasks()
        print("  ✓ Check tasks method")
        
        # Test 10: Manager is not running by default
        assert manager.is_running() == False, "Manager should not be running by default"
        print("  ✓ Manager not running by default")
        
        # Test 11: Test notification filters with enabled config
        config.enabled = True
        manager.config = config
        manager._last_tasks = {}
        manager.check_tasks()
        # After first check, last_tasks should be populated
        assert len(manager._last_tasks) > 0, "Last tasks should be populated"
        print("  ✓ Check tasks with enabled config")
        
        print("✅ All NotificationManager tests passed!\n")
        
    finally:
        cleanup_test_env(test_dir)


def test_notification_manager_monitoring():
    """Test NotificationManager monitoring functionality"""
    print("Testing NotificationManager monitoring...")
    
    test_dir, storage_file, config_file = setup_test_env()
    
    try:
        storage = TaskStorage(storage_file)
        config = NotificationConfig()
        config.enabled = True
        config.check_interval_seconds = 1
        
        manager = NotificationManager(storage, config)
        
        # Test 1: Start monitoring
        manager.start_monitoring()
        assert manager.is_running() == True, "Manager should be running"
        print("  ✓ Start monitoring")
        
        # Test 2: Stop monitoring
        manager.stop_monitoring()
        assert manager.is_running() == False, "Manager should be stopped"
        print("  ✓ Stop monitoring")
        
        print("✅ All monitoring tests passed!\n")
        
    finally:
        cleanup_test_env(test_dir)


def test_send_test_notification():
    """Test sending test notifications"""
    print("Testing test notification...")
    
    test_dir, storage_file, config_file = setup_test_env()
    
    try:
        storage = TaskStorage(storage_file)
        config = NotificationConfig()
        config.enabled = True
        
        manager = NotificationManager(storage, config)
        
        # This should work without errors
        # Note: In a headless environment, it will fall back to print
        manager.send_test_notification()
        print("  ✓ Send test notification")
        
        print("✅ Test notification test passed!\n")
        
    finally:
        cleanup_test_env(test_dir)


def test_platform_notifications():
    """Test platform-specific notification methods"""
    print("Testing platform-specific notifications...")
    
    test_dir, storage_file, config_file = setup_test_env()
    
    try:
        storage = TaskStorage(storage_file)
        config = NotificationConfig()
        
        manager = NotificationManager(storage, config)
        
        # Test 1: send_desktop_notification should work without errors
        # In headless environment, it will fall back to print
        manager.send_desktop_notification("Test Title", "Test Message", sound=False)
        print("  ✓ Send desktop notification (fallback)")
        
        # Test 2: Send with sound (should not crash even if sound is disabled)
        manager.send_desktop_notification("Test Title", "Test Message", sound=True)
        print("  ✓ Send desktop notification with sound (fallback)")
        
        print("✅ All platform notification tests passed!\n")
        
    finally:
        cleanup_test_env(test_dir)


def main():
    """Run all tests"""
    print("=" * 60)
    print("Running Notification System Tests")
    print("=" * 60 + "\n")
    
    try:
        test_notification_config()
        test_notification_manager()
        test_notification_manager_monitoring()
        test_send_test_notification()
        test_platform_notifications()
        
        print("=" * 60)
        print("✅ ALL NOTIFICATION TESTS PASSED!")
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
