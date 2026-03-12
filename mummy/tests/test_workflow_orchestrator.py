from unittest.mock import MagicMock, patch

from mummy.workflow.orchestrator import WorkflowOrchestrator
from mummy.workflow.state_machine import WorkflowState


def test_workflow_orchestrator_frontend_only_prompt_does_not_report_backend_stack_error(
    temp_project_root,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    skills_manager = MagicMock()

    with patch("mummy.ai_interface.get_ai_interface", return_value=ai_interface), patch(
        "mummy.skills_manager.SkillsManager", return_value=skills_manager
    ):
        orchestrator = WorkflowOrchestrator(str(temp_project_root))
    orchestrator.config.setdefault("system", {})["enable_frontend_coding"] = True

    scope = orchestrator._detect_project_scope(
        "generate a frontend website for coffee shop make it look good and best"
    )

    assert scope["project_profile"] == "solo"
    assert scope["needs_backend"] is False
    assert scope["needs_frontend"] is True
    assert scope["needs_database"] is False
    assert scope["unsupported_requests"] == []


def test_workflow_orchestrator_parallel_research_transitions_to_planning_once(
    temp_project_root,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    skills_manager = MagicMock()

    with patch("mummy.ai_interface.get_ai_interface", return_value=ai_interface), patch(
        "mummy.skills_manager.SkillsManager", return_value=skills_manager
    ):
        orchestrator = WorkflowOrchestrator(str(temp_project_root))
    orchestrator.config.setdefault("system", {})["enable_backend_coding"] = True

    orchestrator.config["system"]["use_parallel_research"] = True
    orchestrator.config["system"]["use_parallel_frontend_backend"] = False

    orchestrator._validate_workflow_prerequisites = MagicMock(return_value={"is_valid": True, "errors": [], "warnings": []})
    orchestrator._detect_project_scope = MagicMock(
        return_value={
            "needs_backend": False,
            "needs_frontend": True,
            "needs_database": False,
            "tech_stack": {"frontend_framework": "react"},
            "is_multipage": False,
            "project_profile": "solo",
            "supported_stack_resolution": {"unsupported_requests": []},
            "unsupported_requests": [],
            "recommended_templates": {},
        }
    )
    orchestrator._auto_apply_template_plan = MagicMock(return_value=None)
    orchestrator._execute_parallel_research = MagicMock()
    orchestrator._execute_planning = MagicMock()
    orchestrator._execute_frontend_architecture = MagicMock()
    orchestrator._execute_design_research = MagicMock()
    orchestrator._execute_frontend_coding = MagicMock()
    orchestrator._install_dependencies_parallel = MagicMock()
    orchestrator._execute_code_validation = MagicMock()
    orchestrator._execute_testing_loop = MagicMock()
    orchestrator._execute_verification = MagicMock()
    orchestrator._generate_forge_reports = MagicMock()
    orchestrator._final_validation_check = MagicMock(return_value=True)
    orchestrator._generate_completion_report = MagicMock(return_value={"status": "SUCCESS", "state_history": []})

    result = orchestrator.orchestrate("generate a frontend website for coffee shop make it look good and best")

    assert result["status"] == "SUCCESS"
    assert orchestrator.state.value == "complete"
    orchestrator._execute_parallel_research.assert_called_once()
    orchestrator._execute_planning.assert_called_once()


def test_execute_frontend_coding_uses_autonomous_agent_by_default(temp_project_root):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    skills_manager = MagicMock()

    with patch("mummy.ai_interface.get_ai_interface", return_value=ai_interface), patch(
        "mummy.skills_manager.SkillsManager", return_value=skills_manager
    ):
        orchestrator = WorkflowOrchestrator(str(temp_project_root))
    orchestrator.config.setdefault("system", {})["enable_frontend_coding"] = True
    orchestrator.config["system"]["use_autonomous_coding_agents"] = True

    orchestrator.project_scope = {
        "needs_backend": False,
        "needs_frontend": True,
        "needs_database": False,
        "tech_stack": {"frontend_framework": "react"},
        "is_multipage": False,
    }
    orchestrator.artifact_manager.write_artifact("planning/PROJECT_PLAN.md", "# Plan")
    orchestrator.artifact_manager.write_artifact("architecture/ARCHITECTURE.md", "# Architecture")
    orchestrator.artifact_manager.write_artifact("design/DESIGN_RESEARCH.md", "# Design")
    orchestrator.invoke_agent = MagicMock(
        return_value={
            "task_status": "SUCCESS",
            "files_changed": ["frontend/src/App.tsx"],
            "result": {"files_changed": ["frontend/src/App.tsx"]},
        }
    )

    orchestrator._execute_frontend_coding()

    assert orchestrator.invoke_agent.call_args.kwargs["agent_name"] == "FRONTEND_CODING_AGENT"
    assert orchestrator.artifact_manager.artifact_exists("coding/FRONTEND_MANIFEST.json")


def test_execute_backend_coding_uses_autonomous_agent_when_artifacts_exist(temp_project_root):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    skills_manager = MagicMock()

    with patch("mummy.ai_interface.get_ai_interface", return_value=ai_interface), patch(
        "mummy.skills_manager.SkillsManager", return_value=skills_manager
    ):
        orchestrator = WorkflowOrchestrator(str(temp_project_root))
    orchestrator.config.setdefault("system", {})["enable_backend_coding"] = True
    orchestrator.config["system"]["use_autonomous_coding_agents"] = True

    orchestrator.project_scope = {
        "needs_backend": True,
        "needs_frontend": False,
        "needs_database": True,
        "tech_stack": {"backend_framework": "nestjs"},
    }
    orchestrator.artifact_manager.write_artifact("architecture/ARCHITECTURE.md", "# Architecture")
    orchestrator.artifact_manager.write_artifact("design/DESIGN_RESEARCH.md", "# Design")
    orchestrator.invoke_agent = MagicMock(
        side_effect=lambda agent_name, inputs: (
            orchestrator.artifact_manager.write_artifact("coding/BACKEND_MANIFEST.json", "{}"),
            orchestrator.artifact_manager.write_artifact("coding/API_CONTRACT.json", "{}"),
            orchestrator.artifact_manager.write_artifact("coding/FRONTEND_API_INTEGRATION.json", "{}"),
            {
                "task_status": "SUCCESS",
                "files_changed": ["backend/src/main.ts"],
                "result": {"files_changed": ["backend/src/main.ts"]},
            },
        )[-1]
    )

    orchestrator._execute_backend_coding()

    assert orchestrator.invoke_agent.call_args.kwargs["agent_name"] == "BACKEND_CODING_AGENT"


def test_execute_parallel_coding_uses_sequential_autonomous_flow(temp_project_root):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    skills_manager = MagicMock()

    with patch("mummy.ai_interface.get_ai_interface", return_value=ai_interface), patch(
        "mummy.skills_manager.SkillsManager", return_value=skills_manager
    ):
        orchestrator = WorkflowOrchestrator(str(temp_project_root))

    orchestrator.config.setdefault("system", {})["enable_backend_coding"] = True
    orchestrator.config["system"]["enable_frontend_coding"] = True
    orchestrator.config["system"]["use_autonomous_coding_agents"] = True
    orchestrator.project_scope = {
        "needs_backend": True,
        "needs_frontend": True,
        "needs_database": True,
        "tech_stack": {"backend_framework": "nestjs", "frontend_framework": "react"},
        "is_multipage": False,
    }
    orchestrator.artifact_manager.write_artifact("planning/PROJECT_PLAN.md", "# Plan")
    orchestrator.artifact_manager.write_artifact("architecture/ARCHITECTURE.md", "# Architecture")
    orchestrator.artifact_manager.write_artifact("design/DESIGN_RESEARCH.md", "# Design")
    orchestrator._user_prompt = "build a full-stack coffee website"
    orchestrator.state = WorkflowState.BACKEND_CODING
    orchestrator._execute_backend_coding = MagicMock()
    orchestrator._execute_frontend_coding = MagicMock()

    orchestrator._execute_parallel_coding()

    orchestrator._execute_backend_coding.assert_called_once()
    orchestrator._execute_frontend_coding.assert_called_once()


def test_execute_architecture_synthesizes_missing_freeze_lock(temp_project_root):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    skills_manager = MagicMock()

    with patch("mummy.ai_interface.get_ai_interface", return_value=ai_interface), patch(
        "mummy.skills_manager.SkillsManager", return_value=skills_manager
    ):
        orchestrator = WorkflowOrchestrator(str(temp_project_root))

    orchestrator.artifact_manager.write_artifact("planning/PROJECT_PLAN.md", "# Plan")
    orchestrator.invoke_agent = MagicMock(
        side_effect=lambda agent_name, inputs: (
            orchestrator.artifact_manager.write_artifact("architecture/ARCHITECTURE.md", "# Architecture"),
            {"task_status": "SUCCESS"},
        )[-1]
    )

    orchestrator._execute_architecture()

    assert orchestrator.artifact_manager.artifact_exists("architecture/FROZEN.lock")
    assert orchestrator.artifact_manager.verify_architecture_freeze() is True
