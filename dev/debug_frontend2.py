import sys
sys.path.insert(0, 'mummy')
from mummy.workflow_manager import WorkflowManager

wm = WorkflowManager('coffee-shop')
wm.load_checkpoint()

print("=== Attempting to invoke frontend_coding agent ===")
try:
    result = wm.invoke_agent(
        agent_name="frontend_coding",
        inputs={
            "architecture": wm.artifact_manager.read_artifact("architecture/ARCHITECTURE.md"),
            "design": wm.artifact_manager.read_artifact("design/DESIGN_SPEC.md")
        },
        timeout=300  # 5 minutes
    )
    print("=== Result ===")
    print(result.get('content', '')[:500] if result else 'No result')
except Exception as e:
    print("=== ERROR ===")
    print(type(e).__name__, str(e))
    import traceback
    traceback.print_exc()
