#!/usr/bin/env python3
"""
Run all tests for the Task Manager
"""

import subprocess
import sys
import os


def run_test_file(test_file):
    """Run a single test file"""
    print(f"\n{'='*60}")
    print(f"Running {test_file}")
    print('='*60)
    
    result = subprocess.run(
        [sys.executable, test_file],
        cwd=os.path.dirname(os.path.abspath(__file__)),
        capture_output=False
    )
    
    return result.returncode


def main():
    """Run all test files"""
    print("\n" + "="*60)
    print("TASK MANAGER - RUNNING ALL TESTS")
    print("="*60)
    
    # Find all test files
    test_dir = os.path.dirname(os.path.abspath(__file__))
    test_files = [
        os.path.join(test_dir, f) for f in os.listdir(test_dir)
        if f.startswith("test_") and f.endswith(".py")
    ]
    
    if not test_files:
        print("No test files found!")
        return 1
    
    print(f"\nFound {len(test_files)} test files:")
    for f in test_files:
        print(f"  - {os.path.basename(f)}")
    
    # Run all tests
    all_passed = True
    for test_file in test_files:
        if run_test_file(test_file) != 0:
            all_passed = False
    
    # Summary
    print("\n" + "="*60)
    if all_passed:
        print("✅ ALL TESTS PASSED!")
    else:
        print("❌ SOME TESTS FAILED")
    print("="*60 + "\n")
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
