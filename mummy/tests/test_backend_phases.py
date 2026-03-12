"""
Tests for MUMMY backend phases.

Tests backend scope detection and backend phase execution.
"""

import pytest
from pathlib import Path

from mummy.workflow.backend_phases import (
    detect_backend_scope,
    BackendPhaseExecutor,
    BackendPhase,
    BACKEND_PHASES_CONFIG,
)
from mummy.workflow.phase_todo_batches import build_backend_phase_todo_batches


class TestBackendScopeDetection:
    """Tests for backend scope detection from user prompts."""
    
    def test_detect_frontend_only(self):
        """Test frontend-only mode detection."""
        prompts = [
            "Create a frontend-only landing page",
            "Build a static website with no backend",
            "Just frontend UI for my app",
            "HTML and CSS landing page",
        ]
        
        for prompt in prompts:
            scope = detect_backend_scope(prompt)
            assert scope["needs_backend"] is False
            assert scope["needs_database"] is False
    
    def test_detect_full_stack(self):
        """Test full-stack mode detection."""
        prompts = [
            "Create a full stack application",
            "Build a complete app with backend and frontend",
            "End-to-end web application",
        ]
        
        for prompt in prompts:
            scope = detect_backend_scope(prompt)
            assert scope["needs_backend"] is True
            assert scope["needs_database"] is True
    
    def test_detect_backend_only(self):
        """Test backend-only mode detection."""
        prompts = [
            "Create a backend-only API",
            "Build an API server with no frontend",
            "Just the backend for my application",
        ]
        
        for prompt in prompts:
            scope = detect_backend_scope(prompt)
            # Backend-only should still have backend
            assert scope["needs_backend"] is True
    
    def test_default_full_stack(self):
        """Test default to full-stack when not specified."""
        prompt = "Create a web application"
        scope = detect_backend_scope(prompt)
        
        # Default should be full stack
        assert scope["needs_backend"] is True
        assert scope["needs_database"] is True


class TestBackendPhaseExecutor:
    """Tests for BackendPhaseExecutor class."""
    
    def test_executor_initialization(self, temp_project_root, mock_artifact_manager, mock_ai_interface, sample_config):
        """Test executor initialization."""
        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600
        )
        
        assert executor.project_root == temp_project_root
        assert executor.timeout_per_phase == 600
    
    def test_create_minimal_models(self, temp_project_root, mock_artifact_manager, mock_ai_interface, sample_config):
        """Test minimal models creation."""
        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600
        )
        
        executor._create_minimal_models()
        
        # Updated to check for TypeScript entities (new behavior)
        assert (temp_project_root / "src" / "modules" / "users" / "entities" / "user.entity.ts").exists()
    
    def test_create_minimal_api_contract(self, temp_project_root, mock_artifact_manager, mock_ai_interface, sample_config):
        """Test minimal API contract creation."""
        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600
        )
        
        executor._create_minimal_api_contract()
        
        assert mock_artifact_manager.artifact_exists("coding/API_CONTRACT.json")
        assert mock_artifact_manager.artifact_exists("coding/FRONTEND_API_INTEGRATION.json")

    def test_materialize_files_handles_dotdockerignore(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        sample_config,
    ):
        """Test backend extractor accepts dotfiles with long suffixes."""
        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600
        )

        content = """``` OPERATION: WRITE_FILE FILE: backend/.dockerignore --- CONTENT:
node_modules
dist
coverage
```"""

        materialized = executor._materialize_files(content)

        dockerignore = temp_project_root / "backend" / ".dockerignore"
        assert dockerignore.exists()
        assert "node_modules" in dockerignore.read_text(encoding="utf-8")
        assert "backend/.dockerignore" in materialized

    def test_materialize_files_handles_unclosed_json_artifact_block(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        sample_config,
    ):
        """Test backend extractor recovers JSON artifacts from noisy fenced output."""
        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600
        )

        content = """<think>Planning API contract</think>
```json
{
  "api": {
    "version": "v1"
  },
  "endpoints": [
    {
      "method": "GET",
      "path": "/health"
    }
  ]
}
"""

        materialized = executor._materialize_files(content)

        api_contract = temp_project_root / ".artifacts" / "coding" / "API_CONTRACT.json"
        assert api_contract.exists()
        assert '"path": "/health"' in api_contract.read_text(encoding="utf-8")
        assert ".artifacts/coding/API_CONTRACT.json" in materialized

    def test_contract_context_is_cached_until_artifacts_change(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        sample_config,
    ):
        """Backend contract context should only reread artifacts after they change."""
        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600,
        )

        mock_artifact_manager.write_artifact("planning/APPSPEC.json", '{"service":"demo"}')
        read_calls = {"count": 0}
        original_read_artifact = mock_artifact_manager.read_artifact

        def counted_read(path):
            read_calls["count"] += 1
            return original_read_artifact(path)

        mock_artifact_manager.read_artifact = counted_read

        first_context = executor._build_contract_context()
        second_context = executor._build_contract_context()

        assert first_context == second_context
        assert read_calls["count"] == 1

        mock_artifact_manager.write_artifact("planning/APPSPEC.json", '{"service":"demo-v2"}')
        updated_context = executor._build_contract_context()

        assert "demo-v2" in updated_context
        assert read_calls["count"] == 2

    def test_phase_prompt_uses_repo_aware_agent_contract(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        sample_config,
    ):
        """Backend phase prompts should include the shared coding-agent contract."""
        backend_src = temp_project_root / "backend" / "src"
        backend_src.mkdir(parents=True, exist_ok=True)
        (backend_src / "app.module.ts").write_text("export class AppModule {}\n", encoding="utf-8")
        frontend_src = temp_project_root / "frontend" / "src" / "lib"
        frontend_src.mkdir(parents=True, exist_ok=True)
        (frontend_src / "api.ts").write_text("export const api = {};\n", encoding="utf-8")

        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600,
        )

        prompt = executor._build_phase_prompt(
            BackendPhase.PROJECT_SETUP,
            {
                "tech_stack": {
                    "backend_language": "TypeScript",
                    "backend_framework": "nestjs",
                    "database": "PostgreSQL",
                }
            },
        )

        assert "OPERATING MODE:" in prompt
        assert "extension-grade repository awareness" in prompt
        assert "FULL REPOSITORY INTELLIGENCE:" in prompt
        assert "LIVE WORKSPACE SNAPSHOT:" in prompt
        assert "backend/src/app.module.ts" in prompt
        assert "ALLOWED ROOTS: `backend`" in prompt
        assert "frontend/src/lib/api.ts" in prompt

    def test_phase_task_includes_live_workspace_discipline(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        sample_config,
    ):
        """Backend phase tasks should include live workspace and wiring guidance."""
        backend_module = temp_project_root / "backend" / "src" / "modules" / "tasks"
        backend_module.mkdir(parents=True, exist_ok=True)
        (backend_module / "tasks.controller.ts").write_text("export class TasksController {}\n", encoding="utf-8")
        shared_types = temp_project_root / "shared-types" / "src"
        shared_types.mkdir(parents=True, exist_ok=True)
        (shared_types / "index.ts").write_text("export interface Task { id: string }\n", encoding="utf-8")

        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600,
        )

        task = executor._build_phase_task(
            BackendPhase.CONTROLLERS,
            {
                "architecture": "NestJS modules under backend/src/modules",
                "project_description": "Project management platform for tasks and teams.",
                "tech_stack": {
                    "backend_language": "TypeScript",
                    "backend_framework": "nestjs",
                },
            },
        )

        assert "=== FULL REPOSITORY INTELLIGENCE ===" in task
        assert "=== REPO INSPECTION EVIDENCE ===" in task
        assert "=== LIVE BACKEND WORKSPACE ===" in task
        assert "=== EXECUTION BRIEF ===" in task
        assert "backend/src/modules/tasks/tasks.controller.ts" in task
        assert "shared-types/src/index.ts" in task
        assert "Preferred existing files to inspect or update first:" in task
        assert "update the corresponding module/index/app wiring" in task
        assert "export class TasksController" in task

    def test_phase_task_includes_explicit_todo_batch(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        sample_config,
    ):
        """Backend phase tasks should include the active TODO batch payload."""
        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600,
        )

        task = executor._build_phase_task(
            BackendPhase.PROJECT_SETUP,
            {
                "phase_iteration": {"current": 1, "max": 3},
                "todo_items": [{"file_path": "backend/package.json", "action": "EDIT", "reason": "Align package scripts"}],
                "iteration_feedback": "=== ITERATION FEEDBACK ===\nContinue with backend/package.json.",
                "current_phase_todo_batch": "TODO batch 1/1 containing 5 files",
                "current_phase_todo": '{"todo_items":[{"file_path":"backend/package.json"}]}',
                "tech_stack": {"backend_language": "TypeScript", "backend_framework": "nestjs"},
            },
        )

        assert "=== PHASE ITERATION MODE ===" in task
        assert "inspect -> choose targets -> patch -> validate -> re-read -> continue" in task
        assert "=== CURRENT EDIT TARGETS ===" in task
        assert "[EDIT] `backend/package.json`" in task
        assert "=== ITERATION FEEDBACK ===" in task
        assert "=== PHASE TODO BATCH ===" in task
        assert "TODO batch 1/1 containing 5 files" in task
        assert '"file_path":"backend/package.json"' in task

    def test_execute_phase_with_tools_accepts_patched_files(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        sample_config,
    ):
        """Tool-based backend execution should treat patched files as materialized outputs."""
        target = temp_project_root / "backend" / "src" / "main.ts"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("console.log('old');\n", encoding="utf-8")

        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600,
        )

        mock_ai_interface.call_model_with_tools = lambda **kwargs: {
            "files_written": [],
            "files_patched": ["backend/src/main.ts"],
            "files_read": ["backend/src/main.ts"],
            "touched_files": ["backend/src/main.ts"],
            "usage": {"output_tokens": 9},
        }

        result = executor._execute_phase_with_tools(
            BackendPhase.PROJECT_SETUP,
            system_prompt="system",
            user_message="user",
            model="mock-model",
            provider="mock_provider",
            phase_config={"max_tokens": 1000},
            temperature=0.2,
            phase_agent_name="backend_project_setup",
        )

        assert result is not None
        assert result["success"] is True
        assert result["materialized_files"] == ["backend/src/main.ts"]

    def test_validate_phase_services_uses_controller_context_without_name_error(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        sample_config,
    ):
        """Services validation should read controller context through the explicit parameter."""
        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600,
        )

        errors = executor._validate_phase(
            BackendPhase.SERVICES,
            {
                "success": True,
                "materialized_files": ["backend/src/modules/tasks/tasks.service.ts"],
            },
            tech_stack={"backend_language": "TypeScript", "backend_framework": "nestjs"},
            context={
                "controllers_result": {
                    "files": {
                        "backend/src/modules/tasks/tasks.controller.ts": (
                            "import { TasksService } from './tasks.service';\n"
                            "export class TasksController {}"
                        )
                    }
                }
            },
        )

        assert errors == []

    def test_phase_plan_and_review_artifacts_are_written(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        sample_config,
    ):
        """Backend phases should persist plan and review dossiers."""
        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600,
        )

        executor._record_phase_plan(BackendPhase.SERVICES, {})
        executor._record_phase_review(
            BackendPhase.SERVICES,
            {"success": True, "materialized_files": ["backend/src/modules/tasks/tasks.service.ts"]},
            [],
        )

        assert mock_artifact_manager.artifact_exists("planning/phases/backend_services_plan.json")
        assert mock_artifact_manager.artifact_exists("planning/phases/backend_services_plan.md")
        assert mock_artifact_manager.artifact_exists("review/phases/backend_services_review.json")
        assert mock_artifact_manager.artifact_exists("review/phases/backend_services_review.md")

    def test_refresh_phase_result_from_disk_picks_up_recovered_files(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        sample_config,
    ):
        """Backend refresh should surface files written during recovery."""
        service_path = temp_project_root / "backend" / "src" / "modules" / "tasks"
        service_path.mkdir(parents=True, exist_ok=True)
        (service_path / "tasks.service.ts").write_text("export class TasksService {}\n", encoding="utf-8")

        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600,
        )

        refreshed = executor._refresh_phase_result_from_disk(
            BackendPhase.SERVICES,
            {"success": False, "materialized_files": []},
        )

        assert refreshed["success"] is True
        assert "backend/src/modules/tasks/tasks.service.ts" in refreshed["materialized_files"]
        assert "backend/src/modules/tasks/tasks.service.ts" in refreshed["files"]

    def test_backend_todo_batches_split_large_phase_targets(self, temp_project_root):
        """Backend TODO planner should split large phases into multiple batches."""
        batches = build_backend_phase_todo_batches(
            temp_project_root,
            "backend",
            "integration",
            {},
            batch_size=5,
        )

        assert len(batches) == 2
        assert batches[0]["current_phase_todo_batch"] == "TODO batch 1/2 containing 5 files"
        assert batches[1]["current_phase_todo_batch"] == "TODO batch 2/2 containing 2 files"

    def test_emit_batch_progress_reports_batch_message(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        sample_config,
    ):
        """Backend executor should emit parseable batch progress messages."""
        events = []
        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600,
        )

        executor._emit_batch_progress(
            BackendPhase.SERVICES,
            {
                "_phase_progress_callback": lambda phase, progress, message: events.append((phase, progress, message)),
                "_active_phase_index": 4,
                "_active_phase_count": 9,
                "current_phase_todo_batch": "TODO batch 2/3 containing 5 files",
            },
            batch_index=2,
            batch_count=3,
            stage="completed",
        )

        assert events
        assert events[0][0] == "backend_coding"
        assert "TODO batch 2/3 containing 5 files completed" in events[0][2]


class TestBackendPhasesConfig:
    """Tests for backend phases configuration."""
    
    def test_all_phases_have_config(self):
        """Test that all backend phases have configuration."""
        for phase in BackendPhase:
            assert phase in BACKEND_PHASES_CONFIG
    
    def test_phase_config_structure(self):
        """Test that phase config has required fields."""
        required_fields = ["name", "description", "max_tokens", "temperature", "outputs"]
        
        for phase, config in BACKEND_PHASES_CONFIG.items():
            for field in required_fields:
                assert field in config, f"Missing {field} in {phase.value} config"
    
    def test_phase_dependencies(self):
        """Test that phase dependencies are valid."""
        for phase, config in BACKEND_PHASES_CONFIG.items():
            deps = config.get("dependencies", [])
            for dep in deps:
                assert isinstance(dep, BackendPhase)
    
    def test_phase_order(self):
        """Test that phases are in logical order."""
        phase_order = list(BackendPhase)
        assert phase_order[0] == BackendPhase.PROJECT_SETUP  # PROJECT_SETUP is now first
        assert phase_order[-1] == BackendPhase.INTEGRATION
