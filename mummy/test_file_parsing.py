"""
Test file parsing and saving logic for frontend agent
"""

import re
from pathlib import Path


def test_file_parsing():
    """Test the file parsing patterns"""
    
    # Sample response from NVIDIA API
    sample_response = '''```html
<!-- File: index.html -->
<!DOCTYPE html>
<html lang="en">
<head>
    <title>Test</title>
</head>
<body>
    <h1>Hello</h1>
</body>
</html>
```

```css
/* File: styles/main.css */
body {
    background: #fff;
}
```

```javascript
// File: scripts/main.js
console.log("Hello");
```

```json
// File: FRONTEND_MANIFEST.json
{
    "files": ["index.html", "styles/main.css", "scripts/main.js"]
}
```'''

    print("=" * 80)
    print("TEST: File Parsing Patterns")
    print("=" * 80)
    
    # Pattern 1: Original pattern
    file_blocks = re.findall(r'```(?:[\w+-]+)?\n(?://|#|--|<!--)\s*File:\s*([^\n>]+)[\s>]*\n([\s\S]*?)```', sample_response)
    print(f"\nPattern 1 found {len(file_blocks)} files:")
    for path, content in file_blocks:
        print(f"  - {path.strip()}: {len(content)} chars")
    
    # Pattern 2: HTML comment format
    if not file_blocks:
        file_blocks = re.findall(r'```(?:[\w+-]+)?\n<!--\s*File:\s*([^\n>]+)\s*-->\n([\s\S]*?)```', sample_response)
        print(f"\nPattern 2 found {len(file_blocks)} files:")
        for path, content in file_blocks:
            print(f"  - {path.strip()}: {len(content)} chars")
    
    # Pattern 3: No code blocks
    if not file_blocks:
        file_blocks = re.findall(r'(?://|#|--|<!--)\s*File:\s*([^\s\n>]+)[\s>]*\n([\s\S]*?)(?=\n(?://|#|--|<!--)\s*File:|$)', sample_response)
        print(f"\nPattern 3 found {len(file_blocks)} files:")
        for path, content in file_blocks:
            print(f"  - {path.strip()}: {len(content)} chars")
    
    # Pattern 4: HTML no code blocks
    if not file_blocks:
        file_blocks = re.findall(r'<!--\s*File:\s*([^\s\n>]+)\s*-->\n([\s\S]*?)(?=<!--\s*File:|$)', sample_response)
        print(f"\nPattern 4 found {len(file_blocks)} files:")
        for path, content in file_blocks:
            print(f"  - {path.strip()}: {len(content)} chars")
    
    # Pattern 5: Flexible
    if not file_blocks:
        file_blocks = re.findall(r'```[\w+-]*\n.*?File:\s*([^\n]+)\n([\s\S]*?)```', sample_response)
        print(f"\nPattern 5 found {len(file_blocks)} files:")
        for path, content in file_blocks:
            print(f"  - {path.strip()}: {len(content)} chars")
    
    # Test a more specific pattern for HTML comments
    print("\n" + "-" * 40)
    print("Testing specific HTML comment pattern:")
    html_pattern = re.findall(r'```html\n<!--\s*File:\s*([^\n>]+)\s*-->\n([\s\S]*?)```', sample_response)
    print(f"HTML pattern found {len(html_pattern)} files:")
    for path, content in html_pattern:
        print(f"  - {path.strip()}: {len(content)} chars")
    
    # Test CSS pattern
    print("\nTesting CSS pattern:")
    css_pattern = re.findall(r'```css\n/\*\s*File:\s*([^\n]+)\s*\*/\n([\s\S]*?)```', sample_response)
    print(f"CSS pattern found {len(css_pattern)} files:")
    for path, content in css_pattern:
        print(f"  - {path.strip()}: {len(content)} chars")
    
    # Test JS pattern
    print("\nTesting JS pattern:")
    js_pattern = re.findall(r'```javascript\n//\s*File:\s*([^\n]+)\n([\s\S]*?)```', sample_response)
    print(f"JS pattern found {len(js_pattern)} files:")
    for path, content in js_pattern:
        print(f"  - {path.strip()}: {len(content)} chars")
    
    # Test JSON pattern
    print("\nTesting JSON pattern:")
    json_pattern = re.findall(r'```json\n//\s*File:\s*([^\n]+)\n([\s\S]*?)```', sample_response)
    print(f"JSON pattern found {len(json_pattern)} files:")
    for path, content in json_pattern:
        print(f"  - {path.strip()}: {len(content)} chars")
    
    # Combined pattern that should work for all
    print("\n" + "-" * 40)
    print("Testing combined pattern:")
    combined_pattern = re.findall(
        r'```(?:html|css|javascript|json)?\n(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+)\s*\*/|//\s*File:\s*([^\n]+))\n([\s\S]*?)```',
        sample_response
    )
    print(f"Combined pattern found {len(combined_pattern)} files:")
    for match in combined_pattern:
        # Extract the non-empty file path from the three possible groups
        path = match[0] or match[1] or match[2]
        content = match[3]
        print(f"  - {path.strip()}: {len(content)} chars")


if __name__ == "__main__":
    test_file_parsing()
