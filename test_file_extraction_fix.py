#!/usr/bin/env python3
"""Test script to verify the file extraction regex fix."""

import re
import sys
from pathlib import Path

# Set UTF-8 encoding for Windows console
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')

# Read the actual content from the BACKEND_PHASE_MODELS.md file
content = Path("projects/fullstack-app/.artifacts/coding/BACKEND_PHASE_MODELS.md").read_text(encoding='utf-8')

print(f"Content length: {len(content)} characters")
print(f"First 500 characters:\n{content[:500]}\n")
print("=" * 80)

# Test the new regex patterns
materialized = []

# Pattern 1: Standard File: markers in comments (case-insensitive to handle FILE:, File:, file:, etc.)
file_blocks = re.findall(
    r'```(?:[\w+-]+)?\n(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+)\s*\*/|(?://|#|--)\s*File:\s*([^\n]+))\n([\s\S]*?)```',
    content,
    re.IGNORECASE
)
print(f"Pattern 1 (inside code block): Found {len(file_blocks)} matches")

# Pattern 1b: File: marker BEFORE code block with comment prefix
if not file_blocks:
    file_blocks = re.findall(
        r'(?:^|\n)(?://|#|--|/\*|<!--)\s*File:\s*([a-zA-Z0-9_\-/\\\.]+\.[a-zA-Z]+)\s*\n```(?:[\w+-]+)?\n([\s\S]*?)```',
        content,
        re.IGNORECASE
    )
    # Convert to same format as pattern 1 (tuple with 4 elements)
    if file_blocks:
        file_blocks = [(path, None, None, file_content) for path, file_content in file_blocks]
    print(f"Pattern 1b (before code block with comment): Found {len(file_blocks)} matches")

# Pattern 1c: File: marker BEFORE code block without comment prefix
if not file_blocks:
    file_blocks = re.findall(
        r'(?:^|\n)File:\s*([a-zA-Z0-9_\-/\\\.]+\.[a-zA-Z]+)\s*\n```(?:[\w+-]+)?\n([\s\S]*?)```',
        content,
        re.IGNORECASE
    )
    # Convert to same format as pattern 1 (tuple with 4 elements)
    if file_blocks:
        file_blocks = [(path, None, None, file_content) for path, file_content in file_blocks]
    print(f"Pattern 1c (before code block without comment): Found {len(file_blocks)} matches")

# Pattern 2: File path on first line after code block start
if not file_blocks:
    file_blocks = re.findall(
        r'```(?:[\w+-]+)?\n([a-zA-Z0-9_\-/]+\.[a-zA-Z]+)\n([\s\S]*?)```',
        content
    )
    # Convert to same format as pattern 1
    file_blocks = [(None, None, path, file_content) for path, file_content in file_blocks]
    print(f"Pattern 2 (first line after code block): Found {len(file_blocks)} matches")

print(f"\nTotal file blocks found: {len(file_blocks)}")

# Extract file paths
for match in file_blocks:
    path = match[0] or match[1] or match[2]
    file_content = match[3] if len(match) > 3 else match[1]
    if path:
        path = path.strip()
        # Validate path is a valid file path
        if '.' not in path or path.startswith('.') and len(path.split('.')) < 2:
            continue
        materialized.append(path)

print(f"\nMaterialized files ({len(materialized)}):")
for i, path in enumerate(materialized, 1):
    print(f"  {i}. {path}")

# Check if we found files
if materialized:
    print(f"\n[SUCCESS] Extracted {len(materialized)} files!")
else:
    print(f"\n[FAILURE] No files extracted!")
    
    # Debug: Show what patterns we're looking for
    print("\n--- DEBUG: Looking for patterns like ---")
    print("// File: backend/src/modules/users/entities/user.entity.ts")
    print("```typescript")
    print("code...")
    print("```")
