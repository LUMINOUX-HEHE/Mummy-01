#!/usr/bin/env python3
"""Fix all the truncated pattern issues in workflow_manager.py"""

with open('mummy/workflow_manager.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix all occurrences of broken truncated_patterns lines
# These appear as: r'```[\w+-]*\nFile:[^\n]*\n[\s\S]{1,50}(self, content:...
# And: r'```[\w+-]*\n[\s\S]{1,100}(self, content:...

import re

# Fix pattern 1: r'```[\w+-]*\nFile:[^\n]*\n[\s\S]{1,50}(self, content:...
content = re.sub(
    r"r'```\[\\w\+\-\]\*\\nFile:\[\\n\]\*\\n\[\\s\\S\]\{1,50\}\(self, content: str, project_root: Path = None\) -> List\[str\]:",
    "r'''```[\\\\w+-]*\\\\nFile:[^\\\\n]*\\\\n[\\\\s\\\\S]{1,50}$''',  # Incomplete block at end",
    content
)

# Fix pattern 2: r'```[\w+-]*\n[\s\S]{1,100}(self, content:...
content = re.sub(
    r"r'```\[\\w\+\-\]\*\\n\[\\s\\S\]\{1,100\}\(self, content: str, project_root: Path = None\) -> List\[str\]:",
    "r'''```[\\\\w+-]*\\\\n[\\\\s\\\\S]{1,100}$''',  # Very short block at end",
    content
)

# Also check for broken patterns without the method suffix
# r'```[\w+-]*\nFile:[^\n]*\n[\s\S]{1,50}
content = re.sub(
    r"r'```\[\\w\+\-\]\*\\nFile:\[\\n\]\*\\n\[\\s\\S\]\{1,50\}'",
    "r'''```[\\\\w+-]*\\\\nFile:[^\\\\n]*\\\\n[\\\\s\\\\S]{1,50}$'''",
    content
)

content = re.sub(
    r"r'```\[\\w\+\-\]\*\\n\[\\s\\S\]\{1,100\}'",
    "r'''```[\\\\w+-]*\\\\n[\\\\s\\\\S]{1,100}$'''",
    content
)

# Fix pattern 3: r'File:[^\n]+\n```[\w+-]* 
content = re.sub(
    r"r'File:\[\\n\]\+\\n```\[\\w\+\-\]\*'",
    "r'''File:[^\\\\n]+\\\\n```[\\\\w+-]*$''',  # File marker but no content",
    content
)

with open('mummy/workflow_manager.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Fixed!")
