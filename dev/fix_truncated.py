#!/usr/bin/env python3
"""Fix the truncated patterns issue in workflow_manager.py"""

with open('mummy/workflow_manager.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Check if the problematic string exists
bad_str = "r'```[\\w+-]*\\nFile:[^\\n]*\\n[\\s\\S]{1,50}(self, content: str, project_root"
if bad_str in content:
    print("Found bad string!")
    # Replace it
    content = content.replace(
        "r'```[\\w+-]*\\nFile:[^\\n]*\\n[\\s\\S]{1,50}(self, content: str, project_root: Path = None) -> List[str]:",
        "r'''```[\\w+-]*\\nFile:[^\\n]*\\n[\\s\\S]{1,50}$''',  # Incomplete block at end"
    )
    with open('mummy/workflow_manager.py', 'w', encoding='utf-8') as f:
        f.write(content)
    print("Fixed!")
else:
    print("Bad string not found")
    # Let's see what's actually there
    import re
    m = re.search(r'truncated_patterns = \[', content)
    if m:
        print("Found truncated_patterns at position", m.start())
        print(repr(content[m.start():m.start()+200]))
