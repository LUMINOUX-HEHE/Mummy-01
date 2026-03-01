import re
from typing import List, Tuple

def test_save_agent_artifact_logic(content: str):
    """Simulated logic from WorkflowManager._save_agent_artifact"""
    print(f"Content length: {len(content)} characters")
    
    # Combined pattern (Internal markers)
    file_blocks = re.findall(
        r'```(?:[\w+-]+)?\n(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+)\s*\*/|(?://|#|--)\s*File:\s*([^\n]+))\n([\s\S]*?)```',
        content
    )
    
    parsed_blocks = []
    for match in file_blocks:
        path = match[0] or match[1] or match[2]
        file_content = match[3]
        if path:
            parsed_blocks.append((path.strip(), file_content))
            
    # NEW: External markers pattern
    if not parsed_blocks:
        print("No internal file markers found. Trying external markers...")
        # Use the exact same regex as in WorkflowManager
        external_blocks = re.findall(
            r'(?:\*\*|#|<!--|//)\s*File:\s*([^\n*<># ]+)\s*(?:\*\*|-->|)?\n```(?:[\w+-]+)?\n([\s\S]*?)```',
            content
        )
        for match in external_blocks:
            path = match[0]
            file_content = match[1]
            if path and path.strip() not in [b[0] for b in parsed_blocks]:
                parsed_blocks.append((path.strip(), file_content.strip()))
        print(f"External pattern found {len(external_blocks)} file blocks")
        
    print(f"Total file blocks found: {len(parsed_blocks)}")
    for i, (path, _) in enumerate(parsed_blocks):
        print(f"  {i+1}. {path}")
    
    return parsed_blocks

# Sample content from the failed run
sample_content = """
**File: index.html**
```html
<!DOCTYPE html>
<html>...</html>
```

---

**File: css/main.css**
```css
:root { --color: #000; }
```

---

**File: FRONTEND_MANIFEST.json**
```json
{ "files": [] }
```
"""

print("Testing with external markers...")
blocks = test_save_agent_artifact_logic(sample_content)
assert any(b[0] == "index.html" for b in blocks)
assert any(b[0] == "css/main.css" for b in blocks)
assert any(b[0] == "FRONTEND_MANIFEST.json" for b in blocks)
print("SUCCESS: External markers parsed correctly!")
