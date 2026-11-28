#!/usr/bin/env python3
"""
Entry point script for running the task manager via: python task.py
"""

import sys
import os

# Add the parent directory to the path so we can import task_manager
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from task_manager.main import main

if __name__ == "__main__":
    main()