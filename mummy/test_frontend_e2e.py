"""
End-to-end test for Frontend Coding Agent
Tests the complete flow: API call -> file parsing -> file saving
"""

import os
import sys
import re
from pathlib import Path

# Add mummy to path
sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / ".env")

from ai_interface import get_ai_interface


def test_e2e_frontend_generation():
    """Test complete frontend code generation and file saving"""
    print("=" * 80)
    print("END-TO-END TEST: Frontend Code Generation")
    print("=" * 80)
    
    # Create test output directory
    test_output_dir = Path(__file__).parent / "test_output"
    test_output_dir.mkdir(exist_ok=True)
    
    ai = get_ai_interface()
    
    # Load the frontend coding prompt
    prompt_path = Path(__file__).parent / "agents" / "frontend_coding_prompt.txt"
    system_prompt = prompt_path.read_text(encoding='utf-8')
    
    # Create a simple test task
    user_message = """
Execute frontend_coding task with the following inputs:

**architecture:**
This is a simple coffee shop website with:
- Frontend: Vanilla HTML/CSS/JS
- No backend (frontend-only)
- Static site

**design:**
Color palette: Brown (#6F4E37), Cream (#F5F5DC), White (#FFFFFF)
Typography: Playfair Display for headings, Open Sans for body
Style: Modern, clean, warm coffee shop aesthetic

**api_contract:**
None - frontend only project

**frontend_api_integration:**
None - frontend only project

BEGIN YOUR WORK. Generate the following files:
1. index.html - Complete HTML with hero section
2. styles/main.css - CSS with animations
3. scripts/main.js - JavaScript for interactions
4. FRONTEND_MANIFEST.json - File manifest

Use the exact format:
```html
<!-- File: index.html -->
...code...
```

```css
/* File: styles/main.css */
...code...
```

```javascript
// File: scripts/main.js
...code...
```

```json
// File: FRONTEND_MANIFEST.json
...code...
```
"""
    
    print(f"\nCalling NVIDIA API...")
    print(f"System prompt: {len(system_prompt)} chars")
    print(f"User message: {len(user_message)} chars")
    
    try:
        response = ai.call_model(
            system_prompt=system_prompt,
            user_message=user_message,
            model="qwen/qwen3-coder-480b-a35b-instruct",
            provider="nvidia",
            max_tokens=16000,  # Use the same limit as config.yaml
            temperature=0.7
        )
        
        content = response['content']
        print(f"\n[OK] Response received ({len(content)} chars)")
        print(f"[OK] Usage: {response.get('usage', {})}")
        
        # Parse files using the combined pattern
        file_blocks = re.findall(
            r'```(?:[\w+-]+)?\n(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+)\s*\*/|(?://|#|--)\s*File:\s*([^\n]+))\n([\s\S]*?)```',
            content
        )
        
        # Convert matches to (path, content) tuples
        parsed_blocks = []
        for match in file_blocks:
            path = match[0] or match[1] or match[2]
            file_content = match[3]
            if path:
                parsed_blocks.append((path.strip(), file_content))
        
        print(f"\n[OK] Parsed {len(parsed_blocks)} files from response")
        
        # Save files
        saved_files = []
        for file_path_str, file_content in parsed_blocks:
            file_path_str = file_path_str.strip()
            file_content = file_content.strip()
            
            # Skip if path is invalid
            if not file_path_str or file_path_str.startswith('/') or '..' in file_path_str:
                print(f"[SKIP] Invalid path: {file_path_str}")
                continue
            
            full_path = test_output_dir / file_path_str
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text(file_content, encoding='utf-8')
            saved_files.append(file_path_str)
            print(f"[SAVED] {file_path_str} ({len(file_content)} chars)")
        
        # Verify files exist
        print("\n" + "-" * 40)
        print("Verification:")
        for file_path in saved_files:
            full_path = test_output_dir / file_path
            if full_path.exists():
                print(f"[OK] {file_path} exists ({full_path.stat().st_size} bytes)")
            else:
                print(f"[FAIL] {file_path} does not exist")
        
        # Save full response for debugging
        response_path = test_output_dir / "FULL_RESPONSE.txt"
        response_path.write_text(content, encoding='utf-8')
        print(f"\n[SAVED] Full response to: {response_path}")
        
        return len(saved_files) > 0
        
    except Exception as e:
        print(f"[FAIL] Error: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = test_e2e_frontend_generation()
    print("\n" + "=" * 80)
    print(f"TEST {'PASSED' if success else 'FAILED'}")
    print("=" * 80)
    sys.exit(0 if success else 1)
