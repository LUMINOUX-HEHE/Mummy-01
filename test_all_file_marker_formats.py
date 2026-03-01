#!/usr/bin/env python3
"""Comprehensive test for all file marker formats."""

import re
import sys

# Set UTF-8 encoding for Windows console
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')

def extract_files(content: str) -> list:
    """Extract files using the same patterns as workflow_manager.py"""
    materialized = []
    
    # Pattern 1: Standard File: markers in comments (case-insensitive)
    file_blocks = re.findall(
        r'```(?:[\w+-]+)?\n(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+)\s*\*/|(?://|#|--)\s*File:\s*([^\n]+))\n([\s\S]*?)```',
        content,
        re.IGNORECASE
    )
    
    # Pattern 1b: File: marker BEFORE code block with single-line comment prefix
    if not file_blocks:
        file_blocks = re.findall(
            r'(?:^|\n)(?://|#|--)\s*File:\s*([a-zA-Z0-9_\-/\\\.]+\.[a-zA-Z]+)\s*\n```(?:[\w+-]+)?\n([\s\S]*?)```',
            content,
            re.IGNORECASE
        )
        if file_blocks:
            file_blocks = [(path, None, None, file_content) for path, file_content in file_blocks]
    
    # Pattern 1b-2: File: marker with /* */ comment prefix (C-style)
    if not file_blocks:
        file_blocks = re.findall(
            r'(?:^|\n)/\*\s*File:\s*([a-zA-Z0-9_\-/\\\.]+\.[a-zA-Z]+)\s*\*/\s*\n```(?:[\w+-]+)?\n([\s\S]*?)```',
            content,
            re.IGNORECASE
        )
        if file_blocks:
            file_blocks = [(path, None, None, file_content) for path, file_content in file_blocks]
    
    # Pattern 1b-3: File: marker with <!-- --> comment prefix (HTML-style)
    if not file_blocks:
        file_blocks = re.findall(
            r'(?:^|\n)<!--\s*File:\s*([a-zA-Z0-9_\-/\\\.]+\.[a-zA-Z]+)\s*-->\s*\n```(?:[\w+-]+)?\n([\s\S]*?)```',
            content,
            re.IGNORECASE
        )
        if file_blocks:
            file_blocks = [(path, None, None, file_content) for path, file_content in file_blocks]
    
    # Pattern 1c: File: marker BEFORE code block without comment prefix
    if not file_blocks:
        file_blocks = re.findall(
            r'(?:^|\n)File:\s*([a-zA-Z0-9_\-/\\\.]+\.[a-zA-Z]+)\s*\n```(?:[\w+-]+)?\n([\s\S]*?)```',
            content,
            re.IGNORECASE
        )
        if file_blocks:
            file_blocks = [(path, None, None, file_content) for path, file_content in file_blocks]
    
    # Pattern 2: File path on first line after code block start
    if not file_blocks:
        file_blocks = re.findall(
            r'```(?:[\w+-]+)?\n([a-zA-Z0-9_\-/\\\.]+\.[a-zA-Z]+)\n([\s\S]*?)```',
            content
        )
        file_blocks = [(None, None, path, file_content) for path, file_content in file_blocks]
    
    for match in file_blocks:
        path = match[0] or match[1] or match[2]
        if path:
            path = path.strip()
            if '.' not in path or (path.startswith('.') and len(path.split('.')) < 2):
                continue
            materialized.append(path)
    
    return materialized

# Test cases
test_cases = [
    {
        "name": "Pattern 1: // File: inside code block",
        "content": '''```typescript
// File: backend/src/modules/users/user.entity.ts
export class User {
  id: string;
}
```''',
        "expected": ["backend/src/modules/users/user.entity.ts"]
    },
    {
        "name": "Pattern 1b: // File: BEFORE code block (THE FIX)",
        "content": '''// File: backend/src/modules/users/user.entity.ts
```typescript
export class User {
  id: string;
}
```''',
        "expected": ["backend/src/modules/users/user.entity.ts"]
    },
    {
        "name": "Pattern 1b: # File: BEFORE code block (Python style)",
        "content": '''# File: backend/src/modules/users/user.entity.ts
```typescript
export class User {
  id: string;
}
```''',
        "expected": ["backend/src/modules/users/user.entity.ts"]
    },
    {
        "name": "Pattern 1b: -- File: BEFORE code block (SQL style)",
        "content": '''-- File: backend/src/modules/users/user.entity.ts
```typescript
export class User {
  id: string;
}
```''',
        "expected": ["backend/src/modules/users/user.entity.ts"]
    },
    {
        "name": "Pattern 1b: /* File: */ BEFORE code block (C style)",
        "content": '''/* File: backend/src/modules/users/user.entity.ts */
```typescript
export class User {
  id: string;
}
```''',
        "expected": ["backend/src/modules/users/user.entity.ts"]
    },
    {
        "name": "Pattern 1b: <!-- File: --> BEFORE code block (HTML style)",
        "content": '''<!-- File: backend/src/modules/users/user.entity.ts -->
```typescript
export class User {
  id: string;
}
```''',
        "expected": ["backend/src/modules/users/user.entity.ts"]
    },
    {
        "name": "Pattern 1c: File: WITHOUT comment prefix",
        "content": '''File: backend/src/modules/users/user.entity.ts
```typescript
export class User {
  id: string;
}
```''',
        "expected": ["backend/src/modules/users/user.entity.ts"]
    },
    {
        "name": "Pattern 2: File path on first line after code block",
        "content": '''```typescript
backend/src/modules/users/user.entity.ts
export class User {
  id: string;
}
```''',
        "expected": ["backend/src/modules/users/user.entity.ts"]
    },
    {
        "name": "Multiple dots in filename (user.entity.ts)",
        "content": '''// File: backend/src/modules/users/user.entity.ts
```typescript
export class User {
  id: string;
}
```''',
        "expected": ["backend/src/modules/users/user.entity.ts"]
    },
    {
        "name": "Multiple files in one content",
        "content": '''// File: backend/src/modules/users/user.entity.ts
```typescript
export class User {
  id: string;
}
```

// File: backend/src/modules/users/role.entity.ts
```typescript
export class Role {
  id: string;
}
```''',
        "expected": ["backend/src/modules/users/user.entity.ts", "backend/src/modules/users/role.entity.ts"]
    },
]

print("=" * 80)
print("COMPREHENSIVE FILE MARKER FORMAT TEST")
print("=" * 80)

passed = 0
failed = 0

for i, test in enumerate(test_cases, 1):
    result = extract_files(test["content"])
    expected = test["expected"]
    
    if result == expected:
        print(f"\n[TEST {i}] PASS: {test['name']}")
        print(f"  Expected: {expected}")
        print(f"  Got:      {result}")
        passed += 1
    else:
        print(f"\n[TEST {i}] FAIL: {test['name']}")
        print(f"  Expected: {expected}")
        print(f"  Got:      {result}")
        failed += 1

print("\n" + "=" * 80)
print(f"RESULTS: {passed} passed, {failed} failed out of {len(test_cases)} tests")
print("=" * 80)

if failed == 0:
    print("\n[SUCCESS] All file marker formats are working correctly!")
    sys.exit(0)
else:
    print(f"\n[FAILURE] {failed} test(s) failed!")
    sys.exit(1)
