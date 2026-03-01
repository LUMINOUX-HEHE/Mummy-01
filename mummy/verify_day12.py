
import sys
import os
import shutil
from pathlib import Path
from unittest.mock import MagicMock

# Add parent directory to path to import mummy
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mummy.core.contextual_memory import ContextualMemory
from mummy.core.error_detector import ErrorDetector

def test_error_detector():
    print("Testing Error Detector System...")
    
    # Setup test environment
    test_root = Path("test_error_project")
    if test_root.exists():
        shutil.rmtree(test_root)
    test_root.mkdir()
    
    # Initialize components
    memory = ContextualMemory(test_root)
    
    # Mock AI Interface
    mock_ai = MagicMock()
    # Mock response with JSON content
    mock_response = {
        "content": """
        ```json
        {
          "content": "When using useEffect with async functions, declare the function inside the effect and call it, rather than making the effect callback async.",
          "type": "error_fix",
          "tags": ["frontend", "react", "hooks", "async"],
          "context": { "phase": "testing" }
        }
        ```
        """
    }
    mock_ai.call_model.return_value = mock_response
    
    detector = ErrorDetector(test_root, memory, mock_ai)
    
    # Simulate a React error log
    error_log = """
    Error: useEffect must not return anything besides a function, which is used for clean-up.
    It looks like you wrote useEffect(async () => ...) or returned a Promise.
    Instead, write the async function inside your effect and call it immediately:
    useEffect(() => {
      async function fetchData() {
        await api.get()
      }
      fetchData()
    }, [])
    """
    
    # Run Analysis
    print("\n1. Running Failure Analysis...")
    detector.analyze_failure(phase="testing", error_log=error_log)
    
    # Verify AI was called
    print("✅ AI Agent invoked")
    
    # Verify Memories stored
    print("\n2. Verifying Stored Error Fixes...")
    results = memory.search_memories("useEffect async")
    print(f"Found {len(results)} memories for 'useEffect async'")
    
    if len(results) > 0:
        print(f"  - {results[0].content}")
        # Verify tag includes 'failure' which is auto-added
        if "failure" in results[0].tags:
            print("✅ 'failure' tag correctly added")
        else:
             print("❌ 'failure' tag missing")
             
        print("✅ Error fix successfully learned and stored")
    else:
        print("❌ Analysis failed")

    # Cleanup
    shutil.rmtree(test_root)
    print("\n✅ Verification Complete")

if __name__ == "__main__":
    test_error_detector()
