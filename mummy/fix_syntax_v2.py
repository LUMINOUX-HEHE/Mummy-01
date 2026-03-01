#!/usr/bin/env python3
"""Fix the broken print statement on line 8441 in workflow_manager.py"""

import os

os.chdir('mummy')

with open('workflow_manager.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Look for lines 8439-8446 (0-indexed: 8438-8445)
# The broken code looks like:
# 8441:         print(f"
# 8442: {'='*60}
# 8443: ")

# We need to fix this - line 8441 ends with 'print(f"'
# and we need to make it a complete print statement

# Find line 8441 (0-indexed 8440)
line_8441 = lines[8440]  # 0-indexed
print(f"Line 8441 is: {line_8441!r}")

# Check if it's the broken print
if line_8441.strip().startswith('print(f"') and not line_8441.strip().endswith('")'):
    # This is the broken line
    # Replace lines 8441-8443 with a single fixed line
    fixed_line = '        print(f"\\n' + "{'='*60}" + '\\n")\n'
    lines[8440] = fixed_line
    # Remove lines 8442 and 8443 (0-indexed: 8441, 8442)
    del lines[8441]
    del lines[8441]  # After first deletion, the second broken line is now at 8441
    
    with open('workflow_manager.py', 'w', encoding='utf-8') as f:
        f.writelines(lines)
    print("Fixed!")
else:
    print("Pattern not found")
