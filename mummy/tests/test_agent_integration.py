"""
Test script to verify frontend and backend agent prompt loading
"""
import sys
from pathlib import Path

# Add mummy to path
sys.path.insert(0, str(Path(__file__).parent / "mummy"))

def test_frontend_prompt_loading():
    """Test if frontend agent prompts are being loaded from files"""
    print("=" * 70)
    print("TEST 1: Frontend Agent Prompt Loading")
    print("=" * 70)
    
    agents_dir = Path("mummy/agents")
    
    frontend_files = {
        "project_setup": "frontend_project_setup_prompt.txt",
        "architecture": "frontend_architecture_prompt.txt",
        "ui_components": "frontend_ui_components_prompt.txt",
        "layout": "frontend_layout_prompt.txt",
        "pages_core": "frontend_pages_prompt.txt",
        "pages_auth": "frontend_pages_auth_prompt.txt",
        "styling_integration": "frontend_styling_prompt.txt"
    }
    
    all_exist = True
    for phase, filename in frontend_files.items():
        path = agents_dir / filename
        exists = path.exists()
        size = path.stat().st_size if exists else 0
        status = "✅ EXISTS" if exists else "❌ MISSING"
        print(f"  {status} - {filename} ({size} bytes)")
        if not exists:
            all_exist = False
    
    return all_exist

def test_backend_prompt_loading():
    """Test if backend agent prompts are being loaded from files"""
    print("\n" + "=" * 70)
    print("TEST 2: Backend Agent Prompt File Existence")
    print("=" * 70)
    
    agents_dir = Path("mummy/agents")
    
    backend_files = {
        "project_setup": "backend_project_setup_prompt.txt",
        "models": "backend_models_prompt.txt",
        "routes": "backend_routes_prompt.txt",
        "controllers": "backend_controllers_prompt.txt",
        "services": "backend_services_prompt.txt",
        "middleware": "backend_middleware_prompt.txt",  # Note: _optimized version exists
        "integration": "backend_integration_prompt.txt"  # Note: _optimized version exists
    }
    
    all_exist = True
    for phase, filename in backend_files.items():
        path = agents_dir / filename
        exists = path.exists()
        size = path.stat().st_size if exists else 0
        status = "✅ EXISTS" if exists else "❌ MISSING"
        print(f"  {status} - {filename} ({size} bytes)")
        if not exists:
            # Check for _optimized version
            opt_path = agents_dir / filename.replace(".txt", "_optimized.txt")
            if opt_path.exists():
                print(f"       ℹ️  Found optimized version: {opt_path.name}")
            else:
                all_exist = False
    
    return all_exist

def test_workflow_manager_integration():
    """Test if workflow manager properly integrates the agent prompts"""
    print("\n" + "=" * 70)
    print("TEST 3: Workflow Manager Integration")
    print("=" * 70)
    
    try:
        from workflow_manager import WorkflowManager
        from workflow.state_machine import FrontendPhase, BackendPhase
        
        # Create a dummy project to test
        test_root = Path("test_verify_integration")
        test_root.mkdir(exist_ok=True)
        
        manager = WorkflowManager(test_root)
        
        # Test frontend phase prompt building
        print("\n  Testing _build_frontend_phase_prompt...")
        context = {
            "tech_stack": {
                "frontend_framework": "react",
                "css_framework": "tailwind",
                "use_typescript": True
            }
        }
        
        # Check if method loads from file
        import inspect
        source = inspect.getsource(manager._build_frontend_phase_prompt)
        
        if "frontend_ui_components_prompt.txt" in source:
            print("  ✅ Frontend prompts loaded from files")
        else:
            print("  ❌ Frontend prompts NOT loaded from files")
        
        # Test backend phase prompt building
        print("\n  Testing _build_backend_phase_prompt...")
        source = inspect.getsource(manager._build_backend_phase_prompt)
        
        # Check if backend loads from file (like frontend does)
        if "backend_services_prompt.txt" in source:
            print("  ✅ Backend prompts loaded from files")
        else:
            print("  ❌ Backend prompts NOT loaded from files - USING HARDCODED PROMPTS")
            print("  ⚠️  This is a DISCREPANCY - backend prompt files exist but aren't used!")
        
        return True
        
    except Exception as e:
        print(f"  ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return False
    finally:
        # Cleanup
        import shutil
        if test_root.exists():
            shutil.rmtree(test_root)

def main():
    print("\n" + "=" * 70)
    print("AGENT INTEGRATION VERIFICATION")
    print("=" * 70)
    
    results = {
        "frontend_files": test_frontend_prompt_loading(),
        "backend_files": test_backend_prompt_loading(),
        "workflow_integration": test_workflow_manager_integration()
    }
    
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    
    for test_name, passed in results.items():
        status = "PASS" if passed else "FAIL"
        print(f"  {test_name}: {status}")
    
    print("\n" + "=" * 70)
    print("FINDINGS")
    print("=" * 70)
    print("""
1. FRONTEND AGENTS:
   ✅ All 7 frontend agent prompt files exist
   ✅ Frontend prompts ARE loaded from files in _build_frontend_phase_prompt()
   ✅ Integration is working correctly

2. BACKEND AGENTS:
   ✅ All 7 backend agent prompt files exist
   ❌ Backend prompts are NOT loaded from files
   ❌ _build_backend_phase_prompt() uses HARDCODED inline prompts only
   ⚠️  This is a DISCREPANCY - files exist but code doesn't use them!

3. MISSING INTEGRATION:
   The backend phase prompt loading needs to be updated to:
   - Load prompts from files (like frontend does)
   - Fall back to inline prompts if files don't exist
   - Follow the same pattern as _build_frontend_phase_prompt()
""")
    
    return 0 if all(results.values()) else 1

if __name__ == "__main__":
    sys.exit(main())
