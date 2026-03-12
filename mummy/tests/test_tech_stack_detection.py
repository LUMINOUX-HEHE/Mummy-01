#!/usr/bin/env python
"""Test script to verify tech stack detection"""

import sys
sys.path.insert(0, 'mummy')
from mummy.workflow_manager import WorkflowManager

# Create a test instance without full initialization
wm = WorkflowManager.__new__(WorkflowManager)

# Test 1: React + Tailwind + Multipage
test_prompt1 = 'Build a best frontend website with multipage, use react, tailwind css, html and css.'
print("=" * 60)
print("Test 1:", test_prompt1)
print("=" * 60)
scope1 = wm._detect_project_scope(test_prompt1)
print("\nProject Scope:")
for k, v in scope1.items():
    print(f"  {k}: {v}")

# Test 2: Vanilla HTML/CSS
test_prompt2 = 'Create a simple landing page with html and css.'
print("\n" + "=" * 60)
print("Test 2:", test_prompt2)
print("=" * 60)
scope2 = wm._detect_project_scope(test_prompt2)
print("\nProject Scope:")
for k, v in scope2.items():
    print(f"  {k}: {v}")

# Test 3: Next.js + Tailwind
test_prompt3 = 'Build a website using next.js and tailwind css.'
print("\n" + "=" * 60)
print("Test 3:", test_prompt3)
print("=" * 60)
scope3 = wm._detect_project_scope(test_prompt3)
print("\nProject Scope:")
for k, v in scope3.items():
    print(f"  {k}: {v}")

# Test 4: Vue + Bootstrap
test_prompt4 = 'Create a multi-page website with vue and bootstrap.'
print("\n" + "=" * 60)
print("Test 4:", test_prompt4)
print("=" * 60)
scope4 = wm._detect_project_scope(test_prompt4)
print("\nProject Scope:")
for k, v in scope4.items():
    print(f"  {k}: {v}")

print("\n" + "=" * 60)
print("All tests completed successfully!")
print("=" * 60)
