from pathlib import Path
import json
from unittest.mock import MagicMock, patch

from mummy.agents.coding import FrontendCodingAgent
from mummy.core.tool_handler import ToolHandler
from mummy.workflow.orchestrator import WorkflowOrchestrator
from mummy.workflow_manager import WorkflowManager, WorkflowState


def test_tool_handler_supports_search_delete_and_run_command(temp_project_root):
    target = temp_project_root / "frontend" / "src" / "example.ts"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("export const message = 'hello world';\n", encoding="utf-8")

    handler = ToolHandler(project_root=temp_project_root)

    search_result = handler.execute_tool("search_repo", {"query": "hello world"})
    assert search_result.success is True
    assert "example.ts" in search_result.result

    command_result = handler.execute_tool("run_command", {"command": "cmd /c echo coding-agent-ok"})
    assert command_result.success is True
    assert "coding-agent-ok" in command_result.result.lower()

    delete_result = handler.execute_tool("delete_path", {"path": "frontend/src/example.ts"})
    assert delete_result.success is True
    assert not target.exists()


def test_tool_handler_supports_list_edit_and_task_complete(temp_project_root):
    target = temp_project_root / "frontend" / "src" / "example.tsx"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("export const Example = () => <div>old</div>;\n", encoding="utf-8")

    handler = ToolHandler(project_root=temp_project_root)

    list_result = handler.execute_tool("list_directory", {"path": "frontend/src", "recursive": True, "max_depth": 2})
    assert list_result.success is True
    assert "frontend/src/example.tsx" in list_result.result

    edit_result = handler.execute_tool(
        "edit_file",
        {
            "path": "frontend/src/example.tsx",
            "old_content": "export const Example = () => <div>old</div>;\n",
            "new_content": "export const Example = () => <div>new</div>;\n",
        },
    )
    assert edit_result.success is True
    assert "new" in target.read_text(encoding="utf-8")

    complete_result = handler.execute_tool("task_complete", {"summary": "updated example component"})
    assert complete_result.success is True
    assert handler.summary.task_completed is True
    assert handler.summary.completion_summary == "updated example component"


class _ArtifactStore:
    def __init__(self):
        self.items = {}

    def write_artifact(self, path, content):
        self.items[path] = content

    def artifact_exists(self, path):
        return path in self.items

    def read_artifact(self, path):
        return self.items[path]


def test_frontend_coding_agent_returns_phase_plan_and_completion_summary(temp_project_root):
    frontend_root = temp_project_root / "projects" / "demo" / "frontend"
    frontend_root.mkdir(parents=True, exist_ok=True)

    ai_interface = MagicMock()
    ai_interface.call_model.return_value = {
        "content": (
            '{"phases":['
            '{"name":"Discovery","goal":"Inspect the app shell","todo":["inspect routes","inspect styles"],"validation":["confirm entry points"]},'
            '{"name":"Implementation","goal":"Add dashboard UI","todo":["build dashboard page","wire navigation"],"validation":["run typecheck"]}'
            ']}'
        )
    }
    ai_interface.call_model_with_tools.return_value = {
        "touched_files": ["projects/demo/frontend/src/pages/Dashboard.tsx"],
        "completion_summary": "dashboard page created",
        "usage": {"input_tokens": 12, "output_tokens": 24},
    }

    agent = FrontendCodingAgent(
        project_root=temp_project_root,
        artifact_manager=_ArtifactStore(),
        ai_interface=ai_interface,
        config={"agents": {"frontend_coding": {"provider": "mock", "model": "mock-model"}}},
    )

    with patch.object(agent, "run_validation_loop", return_value=([], [])):
        result = agent.execute("Create a dashboard page", inputs={"project_name": "demo"})

    assert result["task_status"] == "SUCCESS"
    assert len(result["phase_plan"]) == 2
    assert result["phase_plan"][0]["name"] == "Discovery"
    assert result["completion_summary"] == "dashboard page created"
    assert result["files_changed"] == ["projects/demo/frontend/src/pages/Dashboard.tsx"]


def test_workflow_manager_routes_frontend_coding_agent_alias(temp_project_root):
    frontend_root = temp_project_root / "projects" / "demo" / "frontend"
    frontend_root.mkdir(parents=True, exist_ok=True)

    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model.return_value = {"content": '{"todo":["inspect workspace","create dashboard page"]}'}
    ai_interface.call_model_with_tools.return_value = {
        "touched_files": ["projects/demo/frontend/src/pages/Dashboard.tsx"],
        "usage": {"input_tokens": 10, "output_tokens": 20},
    }

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface), patch(
        "mummy.workflow_manager.SkillsManager", return_value=MagicMock()
    ):
        manager = WorkflowManager(str(temp_project_root))

    result = manager.invoke_agent(
        "FRONTEND_CODING_AGENT",
        {"task": "Create a dashboard page", "project_name": "demo"},
    )

    assert result["handled_by"] == "autonomous_coding_agent"
    assert result["task_status"] == "SUCCESS"
    assert manager.artifact_manager.artifact_exists("coding/frontend_coding_agent_run.json")


def test_workflow_manager_routes_frontend_assistant_agent_alias(temp_project_root):
    frontend_root = temp_project_root / "projects" / "demo" / "frontend"
    frontend_root.mkdir(parents=True, exist_ok=True)

    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model.return_value = {"content": '{"phases":[{"name":"Implementation","goal":"Build page","todo":["create dashboard page"],"validation":["check routing"]}]}'}
    ai_interface.call_model_with_tools.return_value = {
        "touched_files": ["projects/demo/frontend/src/pages/Dashboard.tsx"],
        "usage": {"input_tokens": 10, "output_tokens": 20},
    }

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface), patch(
        "mummy.workflow_manager.SkillsManager", return_value=MagicMock()
    ):
        manager = WorkflowManager(str(temp_project_root))

    result = manager.invoke_agent(
        "FRONTEND_ASSISTANT_AGENT",
        {"task": "Create a dashboard page", "project_name": "demo"},
    )

    assert result["handled_by"] == "autonomous_coding_agent"
    assert result["task_status"] == "SUCCESS"
    assert manager.artifact_manager.artifact_exists("coding/frontend_coding_agent_run.json")


def test_workflow_manager_advances_frontend_only_after_design_research(temp_project_root):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface), patch(
        "mummy.workflow_manager.SkillsManager", return_value=MagicMock()
    ):
        manager = WorkflowManager(str(temp_project_root))

    manager.project_scope.update(
        {
            "needs_frontend": True,
            "needs_backend": False,
        }
    )
    manager.state = WorkflowState.DESIGN_RESEARCH

    manager._advance_after_design_research()

    assert manager.state == WorkflowState.FRONTEND_CODING
    checkpoint_path = manager.artifact_manager.artifacts_path / "CHECKPOINT.json"
    checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    assert checkpoint["state"] == "frontend_coding"


def test_orchestrator_routes_backend_coding_agent_alias(temp_project_root):
    backend_root = temp_project_root / "projects" / "demo" / "backend"
    backend_root.mkdir(parents=True, exist_ok=True)

    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model.return_value = {"content": '{"todo":["inspect api modules","add health endpoint"]}'}
    ai_interface.call_model_with_tools.return_value = {
        "touched_files": ["projects/demo/backend/src/health.controller.ts"],
        "usage": {"input_tokens": 8, "output_tokens": 16},
    }
    skills_manager = MagicMock()

    with patch("mummy.ai_interface.get_ai_interface", return_value=ai_interface), patch(
        "mummy.skills_manager.SkillsManager", return_value=skills_manager
    ):
        orchestrator = WorkflowOrchestrator(str(temp_project_root))

    result = orchestrator.invoke_agent(
        "BACKEND_CODING_AGENT",
        {"task": "Add a health endpoint", "project_name": "demo"},
    )

    assert result["handled_by"] == "autonomous_coding_agent"
    assert result["task_status"] == "SUCCESS"
    assert orchestrator.artifact_manager.artifact_exists("coding/backend_coding_agent_run.json")


def test_orchestrator_routes_frontend_assistant_agent_alias(temp_project_root):
    frontend_root = temp_project_root / "projects" / "demo" / "frontend"
    frontend_root.mkdir(parents=True, exist_ok=True)

    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model.return_value = {"content": '{"phases":[{"name":"Implementation","goal":"Build page","todo":["create dashboard page"],"validation":["check routing"]}]}'}
    ai_interface.call_model_with_tools.return_value = {
        "touched_files": ["projects/demo/frontend/src/pages/Dashboard.tsx"],
        "usage": {"input_tokens": 8, "output_tokens": 16},
    }
    skills_manager = MagicMock()

    with patch("mummy.ai_interface.get_ai_interface", return_value=ai_interface), patch(
        "mummy.skills_manager.SkillsManager", return_value=skills_manager
    ):
        orchestrator = WorkflowOrchestrator(str(temp_project_root))

    result = orchestrator.invoke_agent(
        "FRONTEND_ASSISTANT_AGENT",
        {"task": "Create a dashboard page", "project_name": "demo"},
    )

    assert result["handled_by"] == "autonomous_coding_agent"
    assert result["task_status"] == "SUCCESS"
    assert orchestrator.artifact_manager.artifact_exists("coding/frontend_coding_agent_run.json")
