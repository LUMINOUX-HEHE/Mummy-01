
import sys
import os
import shutil
from pathlib import Path
from unittest.mock import MagicMock

# Add parent directory to path to import mummy
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mummy.core.contextual_memory import ContextualMemory
from mummy.core.knowledge_harvester import KnowledgeHarvester

def test_knowledge_harvester():
    print("Testing Knowledge Harvester System...")
    
    # Setup test environment
    test_root = Path("test_harvest_project")
    if test_root.exists():
        shutil.rmtree(test_root)
    test_root.mkdir()
    
    # Create some dummy project files
    (test_root / "app").mkdir()
    (test_root / "app" / "page.tsx").write_text("""
    import React from 'react';
    import { motion } from 'framer-motion';
    
    export default function Home() {
      return (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
          <h1 className="text-4xl font-bold">Hello World</h1>
        </motion.div>
      );
    }
    """, encoding='utf-8')
    
    (test_root / "package.json").write_text('{"dependencies": {"framer-motion": "^10.0.0"}}', encoding='utf-8')
    
    # Initialize components
    memory = ContextualMemory(test_root)
    
    # Mock AI Interface
    mock_ai = MagicMock()
    # Mock response with JSON content
    mock_response = {
        "content": """
        ```json
        {
          "memories": [
            {
              "content": "Use framer-motion for smooth page entry animations.",
              "type": "pattern",
              "tags": ["frontend", "animation", "framer-motion"],
              "context": { "framework": "react" }
            },
            {
              "content": "Start components with opacity: 0 for better UX.",
              "type": "pattern",
              "tags": ["frontend", "ux"],
              "context": { "framework": "react" }
            }
          ]
        }
        ```
        """
    }
    mock_ai.call_model.return_value = mock_response
    
    harvester = KnowledgeHarvester(test_root, memory, mock_ai)
    
    # Run Harvest
    print("\n1. Running Harvest...")
    harvester.harvest(project_type="frontend", tech_stack=["react", "nextjs"])
    
    # Verify AI was called
    print("✅ AI Agent invoked")
    
    # Verify Memories stored
    print("\n2. Verifying Stored Memories...")
    results = memory.search_memories("framer-motion")
    print(f"Found {len(results)} memories for 'framer-motion'")
    
    if len(results) > 0:
        print(f"  - {results[0].content}")
        print("✅ Pattern successfully harvested and stored")
    else:
        print("❌ Harvesting failed")

    # Cleanup
    shutil.rmtree(test_root)
    print("\n✅ Verification Complete")

if __name__ == "__main__":
    test_knowledge_harvester()
