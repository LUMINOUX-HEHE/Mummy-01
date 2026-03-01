#!/usr/bin/env python3
"""Test script to verify the Markdown heading File: pattern fix"""
import re

content = '''### File: backend/src/modules/users/entities/base.entity.ts
```typescript
import { PrimaryGeneratedColumn, CreateDateColumn, UpdateDateColumn } from 'typeorm';

export abstract class BaseEntity {
  @PrimaryGeneratedColumn('uuid')
  id: string;
}
```

### File: backend/src/modules/users/entities/user.entity.ts
```typescript
import { Entity, Column } from 'typeorm';

@Entity('users')
export class User {
  @Column()
  email: string;
}
```'''

# Test the new pattern (from workflow_manager.py)
file_blocks = re.findall(
    r'(?:### |## |# )?File:\s*([a-zA-Z0-9_\-/\\.]+\.[a-zA-Z]+)\s*\n```(?:[\w+-]+)?\n([\s\S]*?)```',
    content,
    re.IGNORECASE
)

print(f'Found {len(file_blocks)} files:')
for path, file_content in file_blocks:
    print(f'  Path: {path}')
    print(f'  Content preview: {file_content[:50]}...')
    print()

# Also test the original format
content2 = '''// File: backend/src/modules/users/entities/base.entity.ts
```typescript
code...
```'''

file_blocks2 = re.findall(
    r'(?:### |## |# )?File:\s*([a-zA-Z0-9_\-/\\.]+\.[a-zA-Z]+)\s*\n```(?:[\w+-]+)?\n([\s\S]*?)```',
    content2,
    re.IGNORECASE
)
print(f'Original format test - Found {len(file_blocks2)} files')
