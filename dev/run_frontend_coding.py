"""Script to resume the frontend coding phase for enterprise-pm project."""
import sys
import os
import json
from pathlib import Path

# Set UTF-8 encoding for stdout to handle unicode characters
if sys.platform == 'win32':
    import codecs
    sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')

# Add the mummy module to the path
sys.path.insert(0, str(Path(__file__).parent))

from mummy.workflow_manager import WorkflowManager

def main():
    project_path = Path("projects/enterprise-pm")
    
    print("=" * 60)
    print("Starting Frontend Coding Phase")
    print("=" * 60)
    print(f"Project: {project_path}")
    print()
    
    # First, ensure the checkpoint has the prompt in project_scope
    checkpoint_path = project_path / ".artifacts" / "CHECKPOINT.json"
    prompt = "Build a BrewHub coffee shop web application with React, TypeScript, and Tailwind CSS"
    
    if checkpoint_path.exists():
        with open(checkpoint_path, 'r', encoding='utf-8') as f:
            checkpoint = json.load(f)
        
        # Check if prompt is in project_scope, if not add it
        if 'prompt' not in checkpoint.get('project_scope', {}):
            checkpoint.setdefault('project_scope', {})['prompt'] = prompt
            # Save the updated checkpoint
            with open(checkpoint_path, 'w', encoding='utf-8') as f:
                json.dump(checkpoint, f, indent=2)
            print(f"Added prompt to checkpoint")
    
    # Initialize the manager
    manager = WorkflowManager(str(project_path))
    
    # Set original_prompt attribute from project_scope if not already set
    if not hasattr(manager, 'original_prompt'):
        manager.original_prompt = manager.project_scope.get('prompt', prompt)
    
    # Load checkpoint to see current state
    checkpoint = manager.load_checkpoint()
    print(f"Current state: {checkpoint.get('state')}")
    print(f"Timestamp: {checkpoint.get('timestamp')}")
    print()
    
    # Resume from checkpoint - this will continue to frontend_coding
    print("Resuming workflow from checkpoint...")
    result = manager.resume_from_checkpoint()
    
    print()
    print("=" * 60)
    print(f"Result: {result.get('status')}")
    print("=" * 60)
    
    if result.get('status') == 'SUCCESS':
        print("\nFrontend coding completed successfully!")
        return 0
    else:
        print(f"\nError: {result.get('error', 'Unknown error')}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
