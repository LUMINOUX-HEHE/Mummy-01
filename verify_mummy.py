import sys
from pathlib import Path
import os

# Add the root directory to sys.path
root_dir = Path("c:/Users/Sahil/Documents/brain")
sys.path.insert(0, str(root_dir))

from mummy.workflow_manager import WorkflowManager
from mummy.core.types import WorkflowState

def verify():
    print("Verifying Mummy Improvements...")
    
    # Initialize Manager
    project_root = root_dir / "test-verify-project"
    project_root.mkdir(exist_ok=True)
    
    try:
        manager = WorkflowManager(project_root)
        print("[OK] WorkflowManager initialized")
        
        # Test Prompt Building
        inputs = {
            "project_plan": "Simple landing page",
            "architecture": "Vanilla HTML",
            "design": "Premium, stunning coffee shop"
        }
        
        prompt = manager._build_agent_prompt("frontend_coding", inputs)
        print(f"[OK] Prompt built. Length: {len(prompt)}")
        
        # Check for premium keywords in built prompt
        premium_keywords = ["Design Soul", "cubic-bezier", "SELF-CRITIQUE"]
        for kw in premium_keywords:
            if kw in prompt:
                print(f"[OK] Found premium requirement: {kw}")
            else:
                print(f"[FAIL] Missing premium requirement: {kw}")
                
        # Test Emotional Intent Keywords
        from mummy.resonance.emotional_intent import create_intent_engine, create_project_brief, EmotionalIntent
        engine = create_intent_engine()
        brief = create_project_brief("test", "A stunning and dominant premium brand experience")
        result = engine.classify_from_brief(brief)
        
        if result.is_success:
            print(f"[OK] Intent classified as: {result.value.emotional_intent.value}")
            if result.value.emotional_intent == EmotionalIntent.AUTHORITY:
                print("[OK] Keywords 'stunning' and 'dominant' correctly mapped to AUTHORITY")
        else:
            print(f"[FAIL] Intent classification failed: {result.error}")

    except Exception as e:
        print(f"[ERROR] Verification failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    verify()
