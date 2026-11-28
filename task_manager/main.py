#!/usr/bin/env python3
"""
Task Manager - Main entry point

A CLI-based task management application that can be used by both
users and agents.
"""

import sys
import os

from .storage import TaskStorage
from .cli import TaskCLI


def get_storage_path() -> str:
    """Get the path to the storage file"""
    # Use a default path in the current directory
    return os.path.join(os.getcwd(), "tasks.json")


def main():
    """Main entry point for the task manager"""
    try:
        # Initialize storage
        storage_path = get_storage_path()
        storage = TaskStorage(storage_path)
        
        # Initialize and run CLI
        cli = TaskCLI(storage)
        cli.run()
    except KeyboardInterrupt:
        print("\nTask manager interrupted. Goodbye!")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()