#!/usr/bin/env python3
"""Fix all corrupted sections in workflow_manager.py"""

import re

# Read the file
with open('mummy/workflow_manager.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix 1: Remove corrupted garbage between print statement and _materialize_direct_operations
# Pattern: print(f"\n{'='*60}\n")\n\n,  # Incomplete block at end\n                r'File...
corrupted_pattern = r'print\(f"\\n\{\'\=\'\*60\}\\n"\)\s*\n\s*,\s*# Incomplete block at end\s*\n\s*r\'File:\[.*?\n\s*(?=def _materialize_direct_operations)'

fixed_content = re.sub(
    corrupted_pattern,
    'print(f"\\n{\'=\'*60}\\n")\n\n    def _materialize_direct_operations',
    content,
    flags=re.DOTALL
)

# Count how many replacements were made
count = len(re.findall(corrupted_pattern, content))
print(f"Fixed {count} corrupted sections")

# Write back
with open('mummy/workflow_manager.py', 'w', encoding='utf-8') as f:
    f.write(fixed_content)

print("Done!")
