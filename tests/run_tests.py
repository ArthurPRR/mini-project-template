#!/usr/bin/env python3
"""
Run all tests for the Task Manager
"""

import subprocess
import sys
import os


def main():
    """Run all tests using pytest"""
    print("\n" + "="*60)
    print("TASK MANAGER - RUNNING ALL TESTS WITH PYTEST")
    print("="*60 + "\n")
    
    # Run pytest on all test files
    test_dir = os.path.dirname(os.path.abspath(__file__))
    
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/", "-v"],
        cwd=os.path.dirname(test_dir),
        capture_output=False
    )
    
    # Summary
    print("\n" + "="*60)
    if result.returncode == 0:
        print("✅ ALL TESTS PASSED!")
    else:
        print("❌ SOME TESTS FAILED")
    print("="*60 + "\n")
    
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
