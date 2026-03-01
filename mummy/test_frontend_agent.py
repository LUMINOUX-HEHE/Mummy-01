"""
Test script for Frontend Coding Agent only
Tests the NVIDIA API connection and frontend code generation
"""

import os
import sys
from pathlib import Path

# Add mummy to path
sys.path.insert(0, str(Path(__file__).parent))

from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / ".env")

from ai_interface import get_ai_interface
from skills_manager import SkillsManager


def test_nvidia_connection():
    """Test basic NVIDIA API connection"""
    print("=" * 80)
    print("TEST 1: NVIDIA API Connection")
    print("=" * 80)
    
    ai = get_ai_interface()
    
    # Check if NVIDIA client is initialized
    if "nvidia" in ai.clients:
        print("[OK] NVIDIA client initialized")
    else:
        print("[FAIL] NVIDIA client NOT initialized")
        print("Available clients:", list(ai.clients.keys()))
        return False
    
    # Test a simple call
    print("\nTesting simple API call...")
    try:
        response = ai.call_model(
            system_prompt="You are a helpful assistant.",
            user_message="Say 'Hello, NVIDIA!' and nothing else.",
            model="qwen/qwen3-coder-480b-a35b-instruct",
            provider="nvidia",
            max_tokens=100,
            temperature=0.7
        )
        print(f"[OK] Response: {response['content']}")
        print(f"[OK] Usage: {response.get('usage', {})}")
        return True
    except Exception as e:
        print(f"[FAIL] API call failed: {e}")
        return False


def test_frontend_agent_prompt():
    """Test frontend agent with a simple prompt"""
    print("\n" + "=" * 80)
    print("TEST 2: Frontend Agent Simple Prompt")
    print("=" * 80)
    
    ai = get_ai_interface()
    
    # Load the frontend coding prompt
    prompt_path = Path(__file__).parent / "agents" / "frontend_coding_prompt.txt"
    if prompt_path.exists():
        system_prompt = prompt_path.read_text(encoding='utf-8')
        print(f"[OK] Loaded frontend prompt ({len(system_prompt)} chars)")
    else:
        print(f"[FAIL] Prompt file not found: {prompt_path}")
        return False
    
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

BEGIN YOUR WORK. Generate a simple index.html file with a hero section for a coffee shop.
Output the file in this format:
```html
<!-- File: index.html -->
<html>
...your code here...
</html>
```
"""
    
    print(f"User message length: {len(user_message)} chars")
    print("\nCalling NVIDIA API with frontend prompt...")
    
    try:
        response = ai.call_model(
            system_prompt=system_prompt,
            user_message=user_message,
            model="qwen/qwen3-coder-480b-a35b-instruct",
            provider="nvidia",
            max_tokens=4000,
            temperature=0.7
        )
        
        content = response['content']
        print(f"\n[OK] Response received ({len(content)} chars)")
        print(f"[OK] Usage: {response.get('usage', {})}")
        
        # Show first 1000 chars
        print("\n--- Response Preview (first 1000 chars) ---")
        print(content[:1000])
        print("--- End Preview ---\n")
        
        # Check if response contains code blocks
        if "```" in content:
            print("[OK] Response contains code blocks")
        else:
            print("[WARNING] Response does NOT contain code blocks")
        
        if "File:" in content or "<!-- File:" in content:
            print("[OK] Response contains file markers")
        else:
            print("[WARNING] Response does NOT contain file markers")
        
        return True
        
    except Exception as e:
        print(f"[FAIL] API call failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_skills_loading():
    """Test skills loading for frontend agent"""
    print("\n" + "=" * 80)
    print("TEST 3: Skills Loading for Frontend Agent")
    print("=" * 80)
    
    skills_manager = SkillsManager()
    
    # Get skills for frontend coding
    task_text = "Create a modern coffee shop website with HTML, CSS, and JavaScript"
    skills_content = skills_manager.get_agent_skills("frontend_coding", task_text)
    
    if skills_content:
        print(f"[OK] Skills loaded ({len(skills_content)} chars)")
        print("\n--- Skills Preview (first 500 chars) ---")
        print(skills_content[:500])
        print("--- End Preview ---\n")
    else:
        print("[WARNING] No skills loaded for frontend_coding")
    
    return True


def main():
    print("\n" + "=" * 80)
    print("FRONTEND CODING AGENT TEST SUITE")
    print("=" * 80)
    
    results = {}
    
    # Test 1: NVIDIA Connection
    results['nvidia_connection'] = test_nvidia_connection()
    
    # Test 2: Frontend Agent Prompt
    results['frontend_prompt'] = test_frontend_agent_prompt()
    
    # Test 3: Skills Loading
    results['skills_loading'] = test_skills_loading()
    
    # Summary
    print("\n" + "=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)
    for test_name, passed in results.items():
        status = "PASS" if passed else "FAIL"
        print(f"  {test_name}: {status}")
    
    all_passed = all(results.values())
    print(f"\nOverall: {'ALL TESTS PASSED' if all_passed else 'SOME TESTS FAILED'}")
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
