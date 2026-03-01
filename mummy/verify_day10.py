
import sys
import os
import time
import shutil
from pathlib import Path
from unittest.mock import MagicMock

# Add parent directory to path to import mummy
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mummy.core.contextual_memory import ContextualMemory, MemoryItem

def test_contextual_memory():
    print("Testing Contextual Memory System...")
    
    # Setup test environment
    test_root = Path("test_memory_project")
    if test_root.exists():
        shutil.rmtree(test_root)
    test_root.mkdir()
    
    # 1. Initialize Memory
    print("\n1. Testing Initialization...")
    memory = ContextualMemory(test_root)
    print("✅ Memory initialized")
    
    # 2. Add Memories
    print("\n2. Testing Memory Storage...")
    memory.add_memory(
        content="Use TailwindCSS for styling",
        type="preference",
        tags=["css", "frontend", "styling"],
        context={"framework": "nextjs"}
    )
    
    memory.add_memory(
        content="Always use TypeORM with PostgreSQL",
        type="pattern",
        tags=["database", "backend", "orm"],
        context={"language": "typescript"}
    )
    
    memory.add_memory(
        content="Fix for CORS issue: set credentials: true",
        type="error_fix",
        tags=["cors", "backend", "security"],
        context={"error": "cors_error"}
    )
    print("✅ Memories added")
    
    # 3. Search Memories
    print("\n3. Testing Memory Retrieval...")
    
    # Search by tag
    results = memory.search_memories("frontend styling")
    print(f"Found {len(results)} results for 'frontend styling'")
    for mem in results:
        print(f"  - [{mem.type}] {mem.content}")
        
    if len(results) >= 1 and "TailwindCSS" in results[0].content:
        print("✅ Tag search successful")
    else:
        print("❌ Tag search failed")
        
    # Search by context
    results = memory.search_memories("backend", context={"language": "typescript"})
    print(f"Found {len(results)} results for 'backend' with typescript context")
    if len(results) >= 1 and "TypeORM" in results[0].content:
        print("✅ Context search successful")
    else:
        print("❌ Context search failed")

    # 4. Prompt Injection Format
    print("\n4. Testing Prompt Injection Format...")
    context_str = memory.get_context_string("frontend styling")
    print("Generated Context String:")
    print("-" * 40)
    print(context_str)
    print("-" * 40)
    
    if "Relevant Memories" in context_str and "TailwindCSS" in context_str:
        print("✅ Context string format correct")
    else:
        print("❌ Context string format incorrect")

    # Cleanup
    shutil.rmtree(test_root)
    print("\n✅ Verification Complete")

if __name__ == "__main__":
    test_contextual_memory()
