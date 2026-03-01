#!/usr/bin/env python3
"""Fix syntax errors in workflow_manager.py"""

import re
import os

def fix_workflow_manager():
    os.chdir('mummy')
    
    with open('workflow_manager.py', 'r', encoding='utf-8') as f:
        content = f.read()
    
    original_content = content
    
    # Fix 1: Broken print statements that span multiple lines
    # Pattern: print(f"\n{'=...}\n")
    # This needs to become: print(f"\n{'='*60}\n")
    
    # Find all instances of broken print statements
    # Looking for: print(f"\n{' followed by newline, then {'=...}
    broken_print_pattern = r'print\(f"\\n\{\'=\}\\)'
    
    # Let's try a different approach - fix line by line
    lines = content.split('\n')
    fixed_lines = []
    
    i = 0
    while i < len(lines):
        line = lines[i]
        
        # Check for broken print statement starting with print(f"
        if 'print(f"' in line and line.count('"') == 1 and not line.rstrip().endswith('"'):
            # This line has an unclosed string
            # Combine with next few lines until we find the closing
            combined = line
            j = i + 1
            while j < len(lines) and '")' not in combined:
                combined += lines[j]
                j += 1
            
            # Now fix the combined string
            # Expected: print(f"\n{'='*60}\n")
            fixed = '        print(f"\\n' + "{'='*60}" + '\\n")'
            fixed_lines.append(fixed)
            i = j
        # Check for duplicate function definition
        elif 'def _materialize_direct_operationsdef _materialize_direct_operations' in line:
            fixed_lines.append(line.replace('def _materialize_direct_operationsdef _materialize_direct_operations', 'def _materialize_direct_operations'))
            i += 1
        else:
            fixed_lines.append(line)
            i += 1
    
    new_content = '\n'.join(fixed_lines)
    
    if new_content != original_content:
        with open('workflow_manager.py', 'w', encoding='utf-8') as f:
            f.write(new_content)
        print("Fixed syntax errors!")
    else:
        print("No changes needed")

if __name__ == "__main__":
    fix_workflow_manager()
