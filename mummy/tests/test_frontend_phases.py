"""
Tests for MUMMY frontend phases.

Tests tech stack detection, multipage detection, and frontend phase execution.
"""

import pytest
from pathlib import Path

from mummy.workflow.frontend_phases import (
    detect_tech_stack,
    detect_multipage_requirement,
    build_tech_stack_description,
    build_file_structure,
    FrontendPhaseExecutor,
    FrontendPhase,
    FRONTEND_PHASES_CONFIG,
    determine_frontend_phase_names,
    infer_frontend_requirements,
)
from mummy.workflow.phase_todo_batches import build_frontend_phase_todo_batches


class TestTechStackDetection:
    """Tests for technology stack detection from user prompts."""
    
    def test_detect_react(self):
        """Test React framework detection."""
        prompt = "Create a React app with TypeScript"
        tech_stack = detect_tech_stack(prompt)
        
        assert tech_stack["use_react"] is True
        assert tech_stack["frontend_framework"] == "react"
    
    def test_detect_nextjs(self):
        """Test Next.js framework detection."""
        prompt = "Build a Next.js application"
        tech_stack = detect_tech_stack(prompt)
        
        assert tech_stack["use_nextjs"] is True
        assert tech_stack["use_react"] is True
        assert tech_stack["frontend_framework"] == "nextjs"
    
    def test_detect_vue(self):
        """Test Vue framework detection."""
        prompt = "Create a Vue.js single page application"
        tech_stack = detect_tech_stack(prompt)
        
        assert tech_stack["use_vue"] is True
        assert tech_stack["frontend_framework"] == "vue"
    
    def test_detect_angular(self):
        """Test Angular framework detection."""
        prompt = "Build an Angular enterprise app"
        tech_stack = detect_tech_stack(prompt)
        
        assert tech_stack["use_angular"] is True
        assert tech_stack["frontend_framework"] == "angular"
    
    def test_detect_tailwind(self):
        """Test Tailwind CSS detection."""
        prompt = "Create a website with Tailwind CSS styling"
        tech_stack = detect_tech_stack(prompt)
        
        assert tech_stack["use_tailwind"] is True
        assert tech_stack["css_framework"] == "tailwind"
    
    def test_detect_bootstrap(self):
        """Test Bootstrap CSS detection."""
        prompt = "Build a landing page using Bootstrap"
        tech_stack = detect_tech_stack(prompt)
        
        assert tech_stack["use_bootstrap"] is True
        assert tech_stack["css_framework"] == "bootstrap"
    
    def test_detect_typescript(self):
        """Test TypeScript detection."""
        prompt = "Create a TypeScript React application"
        tech_stack = detect_tech_stack(prompt)
        
        assert tech_stack["use_typescript"] is True
    
    def test_detect_sass(self):
        """Test SASS/SCSS detection."""
        prompt = "Build a site with SASS styling"
        tech_stack = detect_tech_stack(prompt)
        
        assert tech_stack["use_sass"] is True
    
    def test_default_vanilla(self):
        """Test default to React when no framework specified (React is the default)."""
        prompt = "Create a simple website"
        tech_stack = detect_tech_stack(prompt)
        
        # React is the default framework for modern apps
        assert tech_stack["frontend_framework"] == "react"
        assert tech_stack["css_framework"] == "tailwind"  # Tailwind is default CSS
    
    def test_case_insensitive_detection(self):
        """Test that detection is case insensitive."""
        prompts = [
            "REACT application",
            "React app",
            "react project",
        ]
        
        for prompt in prompts:
            tech_stack = detect_tech_stack(prompt)
            assert tech_stack["use_react"] is True


class TestMultipageDetection:
    """Tests for multipage requirement detection."""
    
    def test_detect_multipage_explicit(self):
        """Test explicit multipage detection."""
        prompt = "Create a multipage website with home, about, and contact pages"
        assert detect_multipage_requirement(prompt) is True
    
    def test_detect_multi_page_variant(self):
        """Test 'multi-page' variant detection."""
        prompt = "Build a multi-page application"
        assert detect_multipage_requirement(prompt) is True
    
    def test_detect_multiple_pages(self):
        """Test 'multiple pages' detection."""
        prompt = "I need multiple pages for my site"
        assert detect_multipage_requirement(prompt) is True
    
    def test_single_page_default(self):
        """Test single page default when not specified."""
        prompt = "Create a landing page"
        assert detect_multipage_requirement(prompt) is False


class TestTechStackDescription:
    """Tests for tech stack description builder."""
    
    def test_react_description(self):
        """Test React tech stack description."""
        tech_stack = {
            "frontend_framework": "react",
            "css_framework": "tailwind",
            "use_typescript": True,
        }
        
        description = build_tech_stack_description(tech_stack)
        
        assert "React" in description
        assert "Tailwind CSS" in description
        assert "TypeScript" in description
    
    def test_vue_description(self):
        """Test Vue tech stack description."""
        tech_stack = {
            "frontend_framework": "vue",
            "css_framework": "custom",
            "use_typescript": False,
        }
        
        description = build_tech_stack_description(tech_stack)
        
        assert "Vue.js" in description
        assert "JavaScript" in description
    
    def test_vanilla_description(self):
        """Test vanilla JavaScript description."""
        tech_stack = {
            "frontend_framework": "vanilla",
            "css_framework": "custom",
            "use_typescript": False,
        }
        
        description = build_tech_stack_description(tech_stack)
        
        assert "Vanilla JavaScript" in description


class TestFileStructure:
    """Tests for file structure builder."""
    
    def test_react_structure(self):
        """Test React file structure."""
        structure = build_file_structure(
            frontend_framework="react",
            css_framework="tailwind",
            use_typescript=True,
            is_multipage=False
        )
        
        assert "src/" in structure
        assert "App.tsx" in structure
        assert "package.json" in structure
    
    def test_nextjs_structure(self):
        """Test Next.js file structure."""
        structure = build_file_structure(
            frontend_framework="nextjs",
            css_framework="tailwind",
            use_typescript=True,
            is_multipage=True
        )
        
        assert "app/" in structure
        assert "layout.tsx" in structure
    
    def test_vue_structure(self):
        """Test Vue file structure."""
        structure = build_file_structure(
            frontend_framework="vue",
            css_framework="custom",
            use_typescript=False,
            is_multipage=False
        )
        
        assert "App.vue" in structure
    
    def test_vanilla_structure(self):
        """Test vanilla HTML/CSS/JS structure."""
        structure = build_file_structure(
            frontend_framework="vanilla",
            css_framework="custom",
            use_typescript=False,
            is_multipage=True
        )
        
        assert "index.html" in structure
        assert "about.html" in structure


class TestFrontendPhaseExecutor:
    """Tests for FrontendPhaseExecutor class."""
    
    def test_executor_initialization(self, temp_project_root, mock_artifact_manager, mock_ai_interface, mock_skills_manager, sample_config):
        """Test executor initialization."""
        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600
        )
        
        assert executor.project_root == temp_project_root
        assert executor.timeout_per_phase == 600
    
    def test_create_minimal_project_setup(self, temp_project_root, mock_artifact_manager, mock_ai_interface, mock_skills_manager, sample_config):
        """Test minimal project setup creation."""
        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600
        )
        
        tech_stack = {"frontend_framework": "react", "use_typescript": True}
        executor._create_minimal_project_setup(tech_stack)
        
        # Files are created in frontend/ subdirectory (frontend_subdir defaults to "frontend")
        assert (temp_project_root / "frontend" / "package.json").exists()
        assert (temp_project_root / "frontend" / "tsconfig.json").exists()
    
    def test_create_minimal_ui_components(self, temp_project_root, mock_artifact_manager, mock_ai_interface, mock_skills_manager, sample_config):
        """Test minimal UI components creation."""
        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600
        )
        
        tech_stack = {"frontend_framework": "react", "use_typescript": True}
        executor._create_minimal_ui_components(tech_stack)
        
        # Files are created in frontend/src/components/ui (frontend_subdir defaults to "frontend")
        assert (temp_project_root / "frontend" / "src" / "components" / "ui" / "Button.tsx").exists()
        assert (temp_project_root / "frontend" / "src" / "components" / "ui" / "Card.tsx").exists()
    
    def test_create_minimal_layout(self, temp_project_root, mock_artifact_manager, mock_ai_interface, mock_skills_manager, sample_config):
        """Test minimal layout creation."""
        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600
        )
        
        tech_stack = {"frontend_framework": "react", "use_typescript": True}
        executor._create_minimal_layout(tech_stack)
        
        # Files are created in frontend/src/components (frontend_subdir defaults to "frontend")
        assert (temp_project_root / "frontend" / "src" / "components" / "Layout.tsx").exists()

    def test_landing_page_prompt_uses_minimal_frontend_phases(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        mock_skills_manager,
        sample_config,
    ):
        """Landing-page prompts should skip auth-specific frontend phases."""
        prompt = "Generate a landing page for a portfolio with scrolling animation and best design."
        requirements = infer_frontend_requirements(
            project_plan=prompt,
            is_multipage=False,
            needs_backend=False,
        )

        assert requirements["needs_auth_pages"] is False
        assert requirements["requested_core_pages"] == ["LandingPage"]
        assert determine_frontend_phase_names(requirements) == [
            "project_setup",
            "architecture",
            "ui_components",
            "layout",
            "pages_core",
            "styling_integration",
        ]

        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600,
        )
        task = executor._build_phase_task(
            FrontendPhase.PAGES_CORE,
            {
                "project_plan": prompt,
                "frontend_requirements": requirements,
            },
        )

        assert "single standout landing page or portfolio page" in task
        assert "Do not invent dashboard, settings, admin, login, register, or profile pages" in task

    def test_auth_prompt_only_requests_explicit_auth_pages(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        mock_skills_manager,
        sample_config,
    ):
        """Auth prompts should activate auth phase and keep the scope narrow."""
        prompt = "Create login and forgot password pages for the frontend."
        requirements = infer_frontend_requirements(
            project_plan=prompt,
            is_multipage=False,
            needs_backend=False,
        )

        assert requirements["needs_auth_pages"] is True
        assert requirements["requested_auth_pages"] == ["Login", "ForgotPassword"]
        assert "pages_auth" in determine_frontend_phase_names(requirements)

        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600,
        )
        task = executor._build_phase_task(
            FrontendPhase.PAGES_AUTH,
            {
                "project_plan": prompt,
                "frontend_requirements": requirements,
            },
        )

        assert "Login, ForgotPassword" in task
        assert "Do not add extra auth screens" in task

    def test_contract_context_is_cached_until_artifacts_change(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        mock_skills_manager,
        sample_config,
    ):
        """Contract context should reuse unchanged artifacts across phase builds."""
        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600,
        )

        mock_artifact_manager.write_artifact("planning/APPSPEC.json", '{"app":"demo"}')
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

        mock_artifact_manager.write_artifact("planning/APPSPEC.json", '{"app":"demo-v2"}')
        updated_context = executor._build_contract_context()

        assert "demo-v2" in updated_context
        assert read_calls["count"] == 2

    def test_phase_prompt_uses_repo_aware_agent_contract(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        mock_skills_manager,
        sample_config,
    ):
        """Frontend phase prompts should include the shared coding-agent contract."""
        frontend_root = temp_project_root / "frontend" / "src"
        frontend_root.mkdir(parents=True, exist_ok=True)
        (frontend_root / "App.tsx").write_text("export function App() { return null; }\n", encoding="utf-8")
        backend_root = temp_project_root / "backend" / "src"
        backend_root.mkdir(parents=True, exist_ok=True)
        (backend_root / "app.module.ts").write_text("export class AppModule {}\n", encoding="utf-8")

        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600,
        )

        prompt = executor._build_phase_prompt(
            FrontendPhase.ARCHITECTURE,
            {
                "tech_stack": {
                    "frontend_framework": "react",
                    "css_framework": "tailwind",
                    "use_typescript": True,
                },
                "is_multipage": False,
            },
        )

        assert "OPERATING MODE:" in prompt
        assert "extension-grade repository awareness" in prompt
        assert "FULL REPOSITORY INTELLIGENCE:" in prompt
        assert "Prefer editing or extending existing files over creating parallel structures." in prompt
        assert "LIVE WORKSPACE SNAPSHOT:" in prompt
        assert "frontend/src/App.tsx" in prompt
        assert "backend/src/app.module.ts" in prompt

    def test_phase_task_includes_live_workspace_discipline(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        mock_skills_manager,
        sample_config,
    ):
        """Frontend phase tasks should include live workspace and duplicate-structure guidance."""
        frontend_pages = temp_project_root / "frontend" / "src" / "pages"
        frontend_pages.mkdir(parents=True, exist_ok=True)
        (frontend_pages / "Home.tsx").write_text("export default function Home() { return null; }\n", encoding="utf-8")
        shared_types = temp_project_root / "shared-types" / "src"
        shared_types.mkdir(parents=True, exist_ok=True)
        (shared_types / "index.ts").write_text("export interface Task { id: string }\n", encoding="utf-8")

        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600,
        )

        task = executor._build_phase_task(
            FrontendPhase.PAGES_CORE,
            {
                "project_plan": "Build a dashboard with a home page.",
                "frontend_requirements": {
                    "requested_core_pages": ["Home"],
                    "page_mode": "product_app",
                },
            },
        )

        assert "=== FULL REPOSITORY INTELLIGENCE ===" in task
        assert "=== REPO INSPECTION EVIDENCE ===" in task
        assert "=== LIVE FRONTEND WORKSPACE ===" in task
        assert "=== EXECUTION BRIEF ===" in task
        assert "frontend/src/pages/Home.tsx" in task
        assert "shared-types/src/index.ts" in task
        assert "Preferred existing files to inspect or update first:" in task
        assert "Do not create a second app structure" in task
        assert "export default function Home()" in task

    def test_architecture_task_limits_routes_to_requested_pages(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        mock_skills_manager,
        sample_config,
    ):
        """Architecture task should scope routing to explicit requested pages only."""
        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600,
        )

        task = executor._build_phase_task(
            FrontendPhase.ARCHITECTURE,
            {
                "project_plan": "Build a coffee shop website.",
                "design": "Warm editorial cafe brand.",
                "frontend_requirements": {
                    "requested_core_pages": ["Home", "Menu", "Locations", "NotFound"],
                    "page_mode": "marketing",
                },
            },
        )

        assert "Only wire the explicitly requested core pages above." in task
        assert "Generate the requested core pages only: Home, Menu, Locations, NotFound." in task

    def test_phase_task_includes_explicit_todo_batch(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        mock_skills_manager,
        sample_config,
    ):
        """Frontend phase tasks should include the active TODO batch payload."""
        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600,
        )

        task = executor._build_phase_task(
            FrontendPhase.ARCHITECTURE,
            {
                "phase_iteration": {"current": 1, "max": 3},
                "todo_items": [{"file_path": "frontend/src/App.tsx", "action": "EDIT", "reason": "Update app shell"}],
                "iteration_feedback": "=== ITERATION FEEDBACK ===\nContinue with the app shell target.",
                "current_phase_todo_batch": "TODO batch 1/2 containing 6 files",
                "current_phase_todo": '{"todo_items":[{"file_path":"frontend/src/App.tsx"}]}',
            },
        )

        assert "=== PHASE ITERATION MODE ===" in task
        assert "inspect -> choose targets -> patch -> validate -> re-read -> continue" in task
        assert "=== CURRENT EDIT TARGETS ===" in task
        assert "[EDIT] `frontend/src/App.tsx`" in task
        assert "=== ITERATION FEEDBACK ===" in task
        assert "=== PHASE TODO BATCH ===" in task
        assert "TODO batch 1/2 containing 6 files" in task
        assert '"file_path":"frontend/src/App.tsx"' in task

    def test_execute_phase_with_tools_accepts_patched_files(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        mock_skills_manager,
        sample_config,
    ):
        """Tool-based frontend execution should treat patched files as materialized outputs."""
        target = temp_project_root / "frontend" / "src" / "App.tsx"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("export const title = 'Old';\n", encoding="utf-8")

        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600,
        )

        mock_ai_interface.call_model_with_tools = lambda **kwargs: {
            "files_written": [],
            "files_patched": ["frontend/src/App.tsx"],
            "files_read": ["frontend/src/App.tsx"],
            "touched_files": ["frontend/src/App.tsx"],
            "usage": {"output_tokens": 12},
        }

        result = executor._execute_phase_with_tools(
            FrontendPhase.ARCHITECTURE,
            system_prompt="system",
            user_message="user",
            agent_config={"model": "mock-model", "provider": "mock_provider"},
            phase_config={"max_tokens": 1000, "temperature": 0.2},
            phase_agent_name="frontend_architecture",
            tech_stack={"use_typescript": True},
        )

        assert result is not None
        assert result["success"] is True
        assert result["materialized_files"] == ["frontend/src/App.tsx"]

    def test_phase_plan_and_review_artifacts_are_written(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        mock_skills_manager,
        sample_config,
    ):
        """Frontend phases should persist plan and review dossiers."""
        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600,
        )

        executor._record_phase_plan(FrontendPhase.ARCHITECTURE, {"active_frontend_phases": ["architecture"]})
        executor._record_phase_review(
            FrontendPhase.ARCHITECTURE,
            {"success": True, "materialized_files": ["frontend/src/App.tsx"]},
            [],
            repaired=False,
        )

        assert mock_artifact_manager.artifact_exists("planning/phases/frontend_architecture_plan.json")
        assert mock_artifact_manager.artifact_exists("planning/phases/frontend_architecture_plan.md")
        assert mock_artifact_manager.artifact_exists("review/phases/frontend_architecture_review.json")
        assert mock_artifact_manager.artifact_exists("review/phases/frontend_architecture_review.md")

    def test_refresh_phase_result_from_disk_picks_up_recovered_files(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        mock_skills_manager,
        sample_config,
    ):
        """Frontend refresh should surface files written during recovery."""
        app_path = temp_project_root / "frontend" / "src"
        app_path.mkdir(parents=True, exist_ok=True)
        (app_path / "App.tsx").write_text("export default function App() { return null; }\n", encoding="utf-8")

        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600,
        )

        refreshed = executor._refresh_phase_result_from_disk(
            FrontendPhase.ARCHITECTURE,
            {"success": False, "materialized_files": []},
        )

        assert refreshed["success"] is True
        assert "frontend/src/App.tsx" in refreshed["materialized_files"]
        assert "frontend/src/App.tsx" in refreshed["files"]

    def test_frontend_todo_batches_split_large_phase_targets(self, temp_project_root):
        """Frontend TODO planner should split large phases into multiple batches."""
        batches = build_frontend_phase_todo_batches(
            temp_project_root,
            "frontend",
            "ui_components",
            {},
            batch_size=6,
        )

        assert len(batches) == 2
        assert batches[0]["current_phase_todo_batch"] == "TODO batch 1/2 containing 6 files"
        assert batches[1]["current_phase_todo_batch"] == "TODO batch 2/2 containing 4 files"

    def test_architecture_todo_batches_include_requested_core_page_shells(self, temp_project_root):
        """Architecture TODO planning should include route-shell pages needed by the router."""
        batches = build_frontend_phase_todo_batches(
            temp_project_root,
            "frontend",
            "architecture",
            {
                "frontend_requirements": {
                    "requested_core_pages": ["Home", "Menu", "Locations", "NotFound"],
                }
            },
            batch_size=20,
        )

        targets = [
            item["file_path"]
            for item in batches[0]["todo_items"]
        ]

        assert "frontend/src/pages/Home.tsx" in targets
        assert "frontend/src/pages/Menu.tsx" in targets
        assert "frontend/src/pages/Locations.tsx" in targets
        assert "frontend/src/pages/NotFound.tsx" in targets

    def test_emit_batch_progress_reports_batch_message(
        self,
        temp_project_root,
        mock_artifact_manager,
        mock_ai_interface,
        mock_skills_manager,
        sample_config,
    ):
        """Frontend executor should emit parseable batch progress messages."""
        events = []
        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600,
        )

        executor._emit_batch_progress(
            FrontendPhase.ARCHITECTURE,
            {
                "_phase_progress_callback": lambda phase, progress, message: events.append((phase, progress, message)),
                "_active_phase_index": 1,
                "_active_phase_count": 4,
                "current_phase_todo_batch": "TODO batch 1/2 containing 6 files",
            },
            batch_index=1,
            batch_count=2,
            stage="started",
        )

        assert events
        assert events[0][0] == "frontend_coding"
        assert "TODO batch 1/2 containing 6 files started" in events[0][2]


class TestFrontendPhasesConfig:
    """Tests for frontend phases configuration."""
    
    def test_all_phases_have_config(self):
        """Test that all frontend phases have configuration."""
        for phase in FrontendPhase:
            assert phase in FRONTEND_PHASES_CONFIG
    
    def test_phase_config_structure(self):
        """Test that phase config has required fields."""
        required_fields = ["name", "description", "max_tokens", "temperature", "outputs"]
        
        for phase, config in FRONTEND_PHASES_CONFIG.items():
            for field in required_fields:
                assert field in config, f"Missing {field} in {phase.value} config"
    
    def test_phase_dependencies(self):
        """Test that phase dependencies are valid."""
        for phase, config in FRONTEND_PHASES_CONFIG.items():
            deps = config.get("dependencies", [])
            for dep in deps:
                assert isinstance(dep, FrontendPhase)
