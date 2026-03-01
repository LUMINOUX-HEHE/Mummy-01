
import sys
import os
import shutil
from pathlib import Path
import json

# Add parent directory to path to import mummy
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mummy.workflow_manager import WorkflowManager
from mummy.core.types import WorkflowState

def test_day8_features():
    print("Testing Day 8 Features...")
    
    project_root = Path("c:/Users/Sahil/Documents/brain/test-day8")
    
    # Ensure project root exists
    project_root.mkdir(parents=True, exist_ok=True)
    
    # Initialize manager
    manager = WorkflowManager(str(project_root))
    
    # Mock project scope (usually detected from prompt)
    manager.project_scope = {
        'needs_backend': True,
        'needs_frontend': True,
        'needs_database': True
    }
    
    # Mock artifacts if missing
    if not (project_root / ".artifacts/architecture/ARCHITECTURE.md").exists():
        os.makedirs(project_root / ".artifacts/architecture", exist_ok=True)
        with open(project_root / ".artifacts/architecture/ARCHITECTURE.md", "w") as f:
            f.write("# Architecture\nTest architecture")
            
    if not (project_root / ".artifacts/design/DESIGN_RESEARCH.md").exists():
        os.makedirs(project_root / ".artifacts/design", exist_ok=True)
        with open(project_root / ".artifacts/design/DESIGN_RESEARCH.md", "w") as f:
            f.write("# Design\nTest design")

    # DELETE existing README.md to test auto-generation
    readme_path = project_root / "README.md"
    if readme_path.exists():
        print("Deleting existing README.md to test auto-generation...")
        os.remove(readme_path)
        
    # DELETE existing .gitignore to test auto-generation
    gitignore_path = project_root / ".gitignore"
    if gitignore_path.exists():
        print("Deleting existing .gitignore to test auto-generation...")
        os.remove(gitignore_path)

    print("\nRunning _generate_forge_reports...")
    try:
        manager._generate_forge_reports("Test prompt for Day 8 verification")
    except Exception as e:
        print(f"Error running reports: {e}")
        import traceback
        traceback.print_exc()

    # VERIFY Results
    print("\nVerifying results...")
    
    # 1. Check Reports
    expected_reports = [
        "BUILD_MANIFEST.json",
        "CONFIDENCE_REPORT.json",
        "PRODUCTION_REPORT.json"
    ]
    
    for report in expected_reports:
        path = project_root / ".artifacts" / report
        if path.exists():
            print(f"✅ Found {report}")
            # Optional: print content
            # with open(path) as f:
            #     print(json.load(f))
        else:
            print(f"❌ Missing {report}")

    # 2. Check Auto-generated Files
    if readme_path.exists():
        print(f"✅ Found README.md (Auto-generated)")
    else:
        print(f"❌ Missing README.md")

    if gitignore_path.exists():
        print(f"✅ Found .gitignore (Auto-generated)")
    else:
        print(f"❌ Missing .gitignore")

if __name__ == "__main__":
    test_day8_features()
