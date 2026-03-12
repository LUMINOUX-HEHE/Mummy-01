from unittest.mock import MagicMock, patch
import json
from types import SimpleNamespace

from mummy.core.streaming_file_extractor import StreamingFileExtractor
from mummy.workflow_manager import (
    BACKEND_PHASES_CONFIG,
    BackendPhase,
    FRONTEND_PHASES_CONFIG,
    FrontendPhase,
    WorkflowException,
    WorkflowManager,
)


def test_stream_phase_with_extraction_handles_operation_write_file(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model_streaming.return_value = iter(
        [
            "<think>planning</think>\n",
            "``` OPERATION: WRITE_FILE FILE: backend/package.json --- CONTENT: {\n",
            '  "name": "demo-backend"\n',
            "}\n```\n",
        ]
    )
    ai_interface.call_model.return_value = {"content": "fallback should not be used"}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.timeout_per_phase = 30

    content = manager._stream_phase_with_extraction(
        system_prompt="Generate backend files",
        user_message="Create package.json",
        model="mock-model",
        provider="mock-provider",
        max_tokens=1000,
        temperature=0.1,
        agent_name="backend_coding",
        is_frontend=False,
        phase_name="backend project setup",
    )

    written_file = temp_project_root / "backend" / "package.json"
    assert written_file.exists()
    assert '"name": "demo-backend"' in written_file.read_text(encoding="utf-8")
    assert "OPERATION: WRITE_FILE" in content
    ai_interface.call_model.assert_not_called()


def test_stream_phase_with_extraction_handles_unfenced_operation_write_file(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model_streaming.return_value = iter(
        [
            "OPERATION: WRITE_FILE FILE: backend/package.json --- CONTENT:\n",
            '{\n  "name": "demo-backend"\n}\n',
            "```\n",
        ]
    )
    ai_interface.call_model.return_value = {"content": "fallback should not be used"}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.timeout_per_phase = 30

    content = manager._stream_phase_with_extraction(
        system_prompt="Generate backend files",
        user_message="Create package.json",
        model="mock-model",
        provider="mock-provider",
        max_tokens=1000,
        temperature=0.1,
        agent_name="backend_coding",
        is_frontend=False,
        phase_name="backend project setup",
    )

    written_file = temp_project_root / "backend" / "package.json"
    assert written_file.exists()
    assert '"name": "demo-backend"' in written_file.read_text(encoding="utf-8")
    assert "OPERATION: WRITE_FILE" in content
    ai_interface.call_model.assert_not_called()


def test_stream_phase_with_extraction_handles_operation_write_file_without_content_colon(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model_streaming.return_value = iter(
        [
            "OPERATION: WRITE_FILE FILE: backend/package.json --- CONTENT\n",
            '{\n  "name": "demo-backend"\n}\n',
            "```\n",
        ]
    )
    ai_interface.call_model.return_value = {"content": "fallback should not be used"}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.timeout_per_phase = 30

    content = manager._stream_phase_with_extraction(
        system_prompt="Generate backend files",
        user_message="Create package.json",
        model="mock-model",
        provider="mock-provider",
        max_tokens=1000,
        temperature=0.1,
        agent_name="backend_coding",
        is_frontend=False,
        phase_name="backend project setup",
    )

    written_file = temp_project_root / "backend" / "package.json"
    assert written_file.exists()
    assert '"name": "demo-backend"' in written_file.read_text(encoding="utf-8")
    assert "OPERATION: WRITE_FILE" in content
    ai_interface.call_model.assert_not_called()


def test_materialize_phase_files_handles_extensionless_dockerfile(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    content = """``` OPERATION: WRITE_FILE FILE: backend/Dockerfile --- CONTENT:
FROM node:20-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
CMD [\\"npm\\", \\"run\\", \\"start:prod\\"]
```"""

    materialized = manager._materialize_phase_files(BackendPhase.PROJECT_SETUP, content)

    dockerfile = temp_project_root / "backend" / "Dockerfile"
    assert dockerfile.exists()
    assert "FROM node:20-alpine" in dockerfile.read_text(encoding="utf-8")
    assert "backend/Dockerfile" in materialized


def test_materialize_phase_files_handles_unfenced_operation_write_file(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    content = """OPERATION: WRITE_FILE FILE: frontend/src/components/ui/Button.types.ts --- CONTENT:
import React from 'react';

export interface ButtonProps {
  children: React.ReactNode;
}
```"""

    materialized = manager._materialize_phase_files(FrontendPhase.UI_COMPONENTS, content)

    button_types = temp_project_root / "frontend" / "src" / "components" / "ui" / "Button.types.ts"
    assert button_types.exists()
    assert "export interface ButtonProps" in button_types.read_text(encoding="utf-8")
    assert "frontend/src/components/ui/Button.types.ts" in materialized


def test_materialize_phase_files_handles_dotdockerignore(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    content = """```typescript
// File: backend/.dockerignore
node_modules
dist
coverage
```
```"""

    materialized = manager._materialize_phase_files(BackendPhase.PROJECT_SETUP, content)

    dockerignore = temp_project_root / "backend" / ".dockerignore"
    assert dockerignore.exists()
    assert "node_modules" in dockerignore.read_text(encoding="utf-8")
    assert "backend/.dockerignore" in materialized


def test_materialize_phase_files_handles_operation_write_file_without_content_colon(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    content = """OPERATION: WRITE_FILE FILE: backend/package.json --- CONTENT
{
  "name": "demo-backend"
}
```"""

    materialized = manager._materialize_phase_files(BackendPhase.PROJECT_SETUP, content)

    written_file = temp_project_root / "backend" / "package.json"
    assert written_file.exists()
    assert '"name": "demo-backend"' in written_file.read_text(encoding="utf-8")
    assert "backend/package.json" in materialized


def test_streaming_file_extractor_handles_dotdockerignore_operation(temp_project_root):
    extractor = StreamingFileExtractor(project_root=temp_project_root)

    extractor.feed(
        "``` OPERATION: WRITE_FILE FILE: backend/.dockerignore --- CONTENT:\n"
        "node_modules\n"
        "dist\n"
        "coverage\n"
        "```\n"
    )

    dockerignore = temp_project_root / "backend" / ".dockerignore"
    assert dockerignore.exists()
    assert "backend/.dockerignore" in extractor.materialized_files
    assert "coverage" in dockerignore.read_text(encoding="utf-8")


def test_streaming_file_extractor_ignores_directory_like_write_targets(temp_project_root):
    extractor = StreamingFileExtractor(
        project_root=temp_project_root,
        frontend_subdir="frontend",
        is_frontend_phase=True,
    )

    extractor.feed(
        "``` OPERATION: WRITE_FILE FILE: src/constants --- CONTENT:\n"
        "do not write directories as files\n"
        "```\n"
        "``` OPERATION: WRITE_FILE FILE: src/constants/theme.ts --- CONTENT:\n"
        "export const theme = {};\n"
        "```\n"
    )

    theme_file = temp_project_root / "frontend" / "src" / "constants" / "theme.ts"
    assert theme_file.exists()
    assert not (temp_project_root / "frontend" / "src" / "constants").is_file()
    assert "frontend/src/constants/theme.ts" in extractor.materialized_files
    assert "frontend/src/constants" not in extractor.materialized_files


def test_streaming_file_extractor_keeps_frontend_only_files_in_frontend_workspace(temp_project_root):
    extractor = StreamingFileExtractor(
        project_root=temp_project_root,
        frontend_subdir="frontend",
        is_frontend_phase=True,
    )

    extractor.feed(
        "```tsx\n"
        "// File: src/App.tsx\n"
        "export default function App() { return <main />; }\n"
        "```\n"
    )

    frontend_app = temp_project_root / "frontend" / "src" / "App.tsx"
    assert frontend_app.exists()
    assert "frontend/src/App.tsx" in extractor.materialized_files


def test_streaming_file_extractor_blocks_conflicting_frontend_paths(temp_project_root):
    extractor = StreamingFileExtractor(
        project_root=temp_project_root,
        frontend_subdir="frontend",
        is_frontend_phase=True,
        write_guard=lambda path: "blocked duplicate router" if path.replace("\\", "/").endswith("src/router/AppRouter.tsx") else "",
    )

    extractor.feed(
        "```tsx\n"
        "// File: src/router/AppRouter.tsx\n"
        "export default function AppRouter() { return null; }\n"
        "```\n"
    )

    assert not (temp_project_root / "frontend" / "src" / "router" / "AppRouter.tsx").exists()
    assert "frontend/src/router/AppRouter.tsx" not in extractor.materialized_files


def test_single_landing_scope_prunes_auth_and_tests_before_compile_fix(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = manager._detect_project_scope(
        "generate a landing page for a portfolio with scrolling animation and best design."
    )

    frontend_root = temp_project_root / "frontend"
    auth_dir = frontend_root / "src" / "pages" / "auth"
    auth_dir.mkdir(parents=True, exist_ok=True)
    (auth_dir / "LoginPage.tsx").write_text("export default function LoginPage() { return null }\n", encoding="utf-8")
    (frontend_root / "tests").mkdir(parents=True, exist_ok=True)
    (frontend_root / "tests" / "smoke.test.tsx").write_text("test('smoke', () => {})\n", encoding="utf-8")
    pages_dir = frontend_root / "src" / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    (pages_dir / "Home.tsx").write_text("export default function Home() { return null }\n", encoding="utf-8")
    (pages_dir / "Settings.tsx").write_text("export default function Settings() { return null }\n", encoding="utf-8")
    (pages_dir / "index.ts").write_text(
        "export { default as Home } from './Home'\nexport { default as Settings } from './Settings'\n",
        encoding="utf-8",
    )

    manager._enforce_frontend_scope_constraints()

    assert not auth_dir.exists()
    assert not (frontend_root / "tests").exists()
    assert not (pages_dir / "Settings.tsx").exists()
    assert "Settings" not in (pages_dir / "index.ts").read_text(encoding="utf-8")


def test_materialize_phase_files_ignores_directory_like_operation_targets(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    content = (
        "``` OPERATION: WRITE_FILE FILE: src/constants --- CONTENT:\n"
        "ignore me\n"
        "```\n"
        "``` OPERATION: WRITE_FILE FILE: src/constants/theme.ts --- CONTENT:\n"
        "export const theme = {};\n"
        "```\n"
    )

    materialized = manager._materialize_phase_files(FrontendPhase.ARCHITECTURE, content)

    assert len(materialized) == 1
    theme_file = temp_project_root / materialized[0]
    assert theme_file.exists()
    assert materialized[0].replace("\\", "/").endswith("src/constants/theme.ts")
    assert all(not item.replace("\\", "/").endswith("src/constants") for item in materialized)


def test_materialize_phase_files_blocks_conflicting_single_landing_frontend_paths(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {
        "needs_frontend": True,
        "needs_backend": False,
        "frontend_requirements": {"page_mode": "single_landing"},
    }

    frontend_router_dir = temp_project_root / "frontend" / "src" / "router"
    frontend_router_dir.mkdir(parents=True, exist_ok=True)
    (frontend_router_dir / "index.tsx").write_text("export const router = {}\n", encoding="utf-8")

    content = (
        "```tsx\n"
        "// File: src/router/AppRouter.tsx\n"
        "export default function AppRouter() { return null; }\n"
        "```\n"
        "```tsx\n"
        "// File: src/pages/Home.tsx\n"
        "export default function Home() { return <main />; }\n"
        "```\n"
    )

    materialized = manager._materialize_phase_files(FrontendPhase.ARCHITECTURE, content)

    assert "frontend/src/pages/Home.tsx" in materialized
    assert "frontend/src/router/AppRouter.tsx" not in materialized
    assert not (frontend_router_dir / "AppRouter.tsx").exists()


def test_materialize_phase_files_blocks_single_landing_routes_directory(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {
        "needs_frontend": True,
        "needs_backend": False,
        "frontend_requirements": {"page_mode": "single_landing"},
    }

    content = (
        "```tsx\n"
        "// File: src/routes/Editor.tsx\n"
        "export default function Editor() { return <main />; }\n"
        "```\n"
        "```tsx\n"
        "// File: src/pages/Home.tsx\n"
        "export default function Home() { return <main />; }\n"
        "```\n"
    )

    materialized = manager._materialize_phase_files(FrontendPhase.ARCHITECTURE, content)

    assert "frontend/src/pages/Home.tsx" in materialized
    assert "frontend/src/routes/Editor.tsx" not in materialized
    assert not (temp_project_root / "frontend" / "src" / "routes" / "Editor.tsx").exists()


def test_materialize_phase_files_does_not_raise_when_all_frontend_candidates_are_guard_blocked(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {
        "needs_frontend": True,
        "needs_backend": False,
        "frontend_requirements": {"page_mode": "single_landing"},
    }
    frontend_ui = temp_project_root / "frontend" / "src" / "components" / "ui"
    frontend_ui.mkdir(parents=True, exist_ok=True)
    (frontend_ui / "Card.tsx").write_text("export const Card = () => null\n", encoding="utf-8")
    (frontend_ui / "Input.tsx").write_text("export const Input = () => null\n", encoding="utf-8")

    content = (
        "```typescript\n"
        "// File: frontend/src/components/ui/Card/Card.types.ts\n"
        "export interface CardProps {}\n"
        "```\n"
        "```typescript\n"
        "// File: frontend/src/components/ui/Input/Input.types.ts\n"
        "export interface InputProps {}\n"
        "```\n"
    )

    materialized = manager._materialize_phase_files(FrontendPhase.UI_COMPONENTS, content)

    assert materialized == []


def test_sync_frontend_registry_files_generates_deterministic_barrels(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {
        "needs_frontend": True,
        "needs_backend": False,
        "frontend_requirements": {"page_mode": "multi_page"},
    }

    frontend_src = temp_project_root / "frontend" / "src"
    pages_dir = frontend_src / "pages"
    ui_dir = frontend_src / "components" / "ui"
    icons_dir = frontend_src / "components" / "icons"
    pages_dir.mkdir(parents=True, exist_ok=True)
    ui_dir.mkdir(parents=True, exist_ok=True)
    icons_dir.mkdir(parents=True, exist_ok=True)

    (pages_dir / "LandingPage.tsx").write_text("export default function LandingPage() { return null }\n", encoding="utf-8")
    (pages_dir / "NotFound.tsx").write_text("export default function NotFound() { return null }\n", encoding="utf-8")
    (ui_dir / "Button.tsx").write_text("export const Button = () => null\n", encoding="utf-8")
    (ui_dir / "Spinner.tsx").write_text("export default function Spinner() { return null }\n", encoding="utf-8")
    (icons_dir / "HomeIcon.tsx").write_text("export const HomeIcon = () => null\n", encoding="utf-8")

    updated_paths = manager._sync_frontend_registry_files()

    pages_index = (pages_dir / "index.ts").read_text(encoding="utf-8")
    ui_index = (ui_dir / "index.ts").read_text(encoding="utf-8")
    components_index = (frontend_src / "components" / "index.ts").read_text(encoding="utf-8")

    assert "frontend/src/pages/index.ts" in updated_paths
    assert "export { default as LandingPage } from './LandingPage'" in pages_index
    assert "export { default as Home } from './LandingPage'" in pages_index
    assert "export { default as NotFound } from './NotFound'" in pages_index
    assert "export * from './Button'" in ui_index
    assert "export { default as Spinner } from './Spinner'" in ui_index
    assert "export * from './ui'" in components_index
    assert "export * from './icons'" in components_index


def test_auto_apply_template_plan_skips_recommended_frontend_template_for_frontend_only_projects(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {
        "needs_frontend": True,
        "needs_backend": False,
        "recommended_templates": {
            "frontend_template": "react-product-shell",
            "backend_template": None,
        },
    }
    manager._template_manager = MagicMock()

    template_name, frontend_template, backend_template = manager._auto_apply_template_plan(
        "build a portfolio landing page"
    )

    assert template_name is None
    assert frontend_template is None
    assert backend_template is None
    manager._template_manager.apply_template.assert_not_called()
    manager._template_manager.apply_fullstack_templates.assert_not_called()


def test_scaffold_domain_slices_skips_frontend_only_projects(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {"needs_backend": False}
    manager._get_enterprise_feature_matrix = MagicMock()

    assert manager._scaffold_domain_slices() == []
    manager._get_enterprise_feature_matrix.assert_not_called()


def test_incremental_frontend_skips_base_template_for_frontend_only_projects(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {
        "needs_backend": False,
        "tech_stack": {"frontend_framework": "react"},
        "is_multipage": False,
    }
    manager._determine_generation_order = MagicMock(return_value=[])
    manager.save_checkpoint = MagicMock()
    manager._generate_materialized_files_report = MagicMock()
    manager.log_state_change = MagicMock()
    mock_artifact_manager.write_artifact("planning/PROJECT_PLAN.md", "")
    mock_artifact_manager.write_artifact("design/DESIGN_RESEARCH.md", "")

    with patch("mummy.workflow_manager.IncrementalFrontendGenerator") as generator_cls:
        generator = generator_cls.return_value
        generator.generate_all.return_value = {
            "generated": 0,
            "total_files": 0,
            "failed": 0,
            "failed_files": [],
            "success_rate": 100.0,
        }

        manager._execute_frontend_coding_incremental()

    generator.initialize.assert_called_once()
    assert generator.initialize.call_args.kwargs["template_name"] == ""


def test_frontend_repo_awareness_context_detects_duplicate_structures(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {
        "needs_frontend": True,
        "needs_backend": False,
        "frontend_requirements": {"page_mode": "single_landing"},
    }

    frontend_src = temp_project_root / "frontend" / "src"
    (frontend_src / "router").mkdir(parents=True, exist_ok=True)
    (frontend_src / "routes").mkdir(parents=True, exist_ok=True)
    (frontend_src / "router" / "index.tsx").write_text("export const router = {}\n", encoding="utf-8")
    (frontend_src / "router" / "AppRouter.tsx").write_text("export default function AppRouter() { return null }\n", encoding="utf-8")
    (frontend_src / "routes" / "index.ts").write_text("export { default as Home } from './home'\n", encoding="utf-8")
    (frontend_src / "providers").mkdir(parents=True, exist_ok=True)
    (frontend_src / "providers" / "ThemeProvider.tsx").write_text("export const ThemeProvider = () => null\n", encoding="utf-8")
    (frontend_src / "context").mkdir(parents=True, exist_ok=True)
    (frontend_src / "context" / "ThemeContext.tsx").write_text("export const ThemeContext = {}\n", encoding="utf-8")
    (frontend_src / "components" / "ui" / "Button").mkdir(parents=True, exist_ok=True)
    (frontend_src / "components" / "ui").mkdir(parents=True, exist_ok=True)
    (frontend_src / "components" / "ui" / "Button.tsx").write_text("export const Button = () => null\n", encoding="utf-8")
    (frontend_src / "components" / "ui" / "Button" / "Button.tsx").write_text("export const Button = () => null\n", encoding="utf-8")
    (frontend_src / "pages").mkdir(parents=True, exist_ok=True)
    (frontend_src / "pages" / "index.ts").write_text("export { default as Home } from './Home'\n", encoding="utf-8")

    context = {
        "current_phase_todo": json.dumps(
            {
                "todo_items": [
                    {"file_path": "src/components/ui/Button.tsx"},
                ]
            }
        )
    }

    repo_context = manager._build_frontend_repo_awareness_context(FrontendPhase.UI_COMPONENTS, context)

    assert "frontend/src/router/index.tsx" in repo_context["frontend_canonical_structure"]["router_entry"]
    assert any("router/" in issue for issue in repo_context["frontend_structure_conflicts"])
    assert any("Duplicate UI component structures exist for `Button`" in issue for issue in repo_context["frontend_structure_conflicts"])
    assert "LIVE FRONTEND REPO AWARENESS" in repo_context["frontend_repo_awareness_text"]
    assert "canonical router entry" in repo_context["frontend_repo_awareness_text"]


def test_frontend_repo_awareness_context_surfaces_live_consistency_issues(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {
        "needs_frontend": True,
        "needs_backend": False,
        "frontend_requirements": {"page_mode": "single_landing"},
    }

    frontend_src = temp_project_root / "frontend" / "src"
    (frontend_src / "components" / "layout").mkdir(parents=True, exist_ok=True)
    (frontend_src / "components" / "layout" / "Layout.tsx").write_text(
        "export const Layout = () => null\n",
        encoding="utf-8",
    )
    (frontend_src / "pages").mkdir(parents=True, exist_ok=True)
    (frontend_src / "pages" / "Home.tsx").write_text(
        "import Layout from '../components/layout/Layout'\n"
        "import { MissingThing } from '@/lib/missing'\n"
        "export default function Home() { return <Layout /> }\n",
        encoding="utf-8",
    )
    (frontend_src / "lib").mkdir(parents=True, exist_ok=True)
    (frontend_src / "lib" / "useBroken.ts").write_text(
        "export function useBroken() {\n"
        "  return <div>broken</div>\n"
        "}\n",
        encoding="utf-8",
    )

    repo_context = manager._build_frontend_repo_awareness_context(
        FrontendPhase.PAGES_CORE,
        {"current_phase_todo": json.dumps({"todo_items": [{"file_path": "src/pages/Home.tsx"}]})},
    )

    consistency = repo_context["frontend_repo_consistency"]
    assert consistency["issue_count"] >= 3
    assert any("Unresolved internal module" in issue for issue in consistency["issues"])
    assert any("Default import/export mismatch" in issue for issue in consistency["issues"])
    assert any("JSX syntax is present" in issue for issue in consistency["issues"])
    assert "live frontend consistency issue" in repo_context["frontend_repo_awareness_text"].lower()


def test_frontend_execution_plan_prefers_editing_existing_targets(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {
        "needs_frontend": True,
        "needs_backend": False,
        "frontend_requirements": {"page_mode": "single_landing"},
    }

    frontend_src = temp_project_root / "frontend" / "src"
    (frontend_src / "pages").mkdir(parents=True, exist_ok=True)
    (frontend_src / "pages" / "Home.tsx").write_text("export default function Home() { return null }\n", encoding="utf-8")

    repo_context = manager._build_frontend_repo_awareness_context(
        FrontendPhase.PAGES_CORE,
        {"current_phase_todo": json.dumps({"todo_items": [{"file_path": "src/pages/Home.tsx"}]})},
    )

    execution_plan = repo_context["frontend_execution_plan"]
    assert "frontend/src/pages/Home.tsx" in execution_plan["primary_targets"]
    assert "EDIT `frontend/src/pages/Home.tsx`" in execution_plan["plan_text"]
    assert "frontend/src/pages/index.ts" in execution_plan["related_targets"]
    assert "frontend/src/router/index.tsx" in execution_plan["related_targets"]


def test_frontend_write_guard_uses_active_execution_plan_to_block_alternate_paths(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {
        "needs_frontend": True,
        "needs_backend": False,
        "frontend_requirements": {"page_mode": "multi_page"},
    }
    manager._active_frontend_execution_plan = {
        "primary_targets": ["frontend/src/pages/Home.tsx"],
        "related_targets": ["frontend/src/pages/index.ts", "frontend/src/router/index.tsx"],
        "stem_targets": {"home": ["frontend/src/pages/Home.tsx"]},
    }

    reason = manager._frontend_write_guard_reason("frontend/src/routes/home.tsx")

    assert reason
    assert "active batch plan" in reason


def test_frontend_write_guard_blocks_unplanned_frontend_files_during_active_batch(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {
        "needs_frontend": True,
        "needs_backend": False,
        "frontend_requirements": {"page_mode": "multi_page"},
    }
    manager._active_frontend_execution_plan = {
        "primary_targets": ["frontend/src/pages/Home.tsx"],
        "related_targets": ["frontend/src/pages/index.ts", "frontend/src/router/index.tsx"],
        "stem_targets": {"home": ["frontend/src/pages/Home.tsx"]},
    }

    reason = manager._frontend_write_guard_reason("frontend/src/pages/About.tsx")

    assert reason
    assert "not in the active frontend execution plan" in reason


def test_sync_frontend_registry_files_accepts_relative_project_root(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
    monkeypatch,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    pages_dir = temp_project_root / "frontend" / "src" / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    (pages_dir / "HomePage.tsx").write_text(
        "export default function HomePage() { return <main>Home</main>; }\n",
        encoding="utf-8",
    )

    monkeypatch.chdir(temp_project_root.parent)

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(temp_project_root.name)

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {
        "needs_frontend": True,
        "needs_backend": False,
        "frontend_requirements": {"page_mode": "multi_page"},
    }

    updated_paths = manager._sync_frontend_registry_files()

    assert "frontend/src/pages/index.ts" in updated_paths
    assert (temp_project_root / "frontend" / "src" / "pages" / "index.ts").exists()


def test_build_frontend_phase_task_includes_repo_awareness_text(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    task = manager._build_frontend_phase_task(
        FrontendPhase.UI_COMPONENTS,
        {
            "frontend_repo_awareness_text": "=== LIVE FRONTEND REPO AWARENESS ===\n- Use frontend/src/router/index.tsx\n",
            "current_phase_todo": json.dumps({"todo_items": [{"file_path": "src/components/ui/Button.tsx"}]}),
        },
    )

    assert "LIVE FRONTEND REPO AWARENESS" in task
    assert "Use frontend/src/router/index.tsx" in task


def test_execute_backend_phase_raises_when_todo_stays_incomplete(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    todo_path = "coding/backend_project_setup_TODO.json"
    mock_artifact_manager.write_artifact(
        todo_path,
        """
        {
          "todo_items": [
            {
              "file_path": "backend/package.json",
              "purpose": "Backend package manifest",
              "priority": "high"
            }
          ]
        }
        """.strip(),
    )

    manager._generate_phase_todo = MagicMock(return_value=todo_path)
    manager._build_backend_phase_prompt = MagicMock(return_value="prompt")
    manager._build_backend_phase_task = MagicMock(return_value="task")
    manager._stream_phase_with_extraction = MagicMock(return_value="```ts\n// File: backend/src/main.ts\nexport {};\n```")
    manager._materialize_phase_files = MagicMock(return_value=["backend/src/main.ts"])
    manager._regenerate_missing_todo_files = MagicMock(return_value=[])

    with patch.object(
        manager,
        "_verify_todo_completion",
        side_effect=lambda *_args, **_kwargs: [
            {
                "file_path": "backend/package.json",
                "purpose": "Backend package manifest",
                "priority": "high",
            }
        ],
    ):
        try:
            manager._execute_backend_phase(BackendPhase.PROJECT_SETUP, {})
            assert False, "Expected strict TODO enforcement to raise"
        except WorkflowException as exc:
            assert "strict TODO enforcement" in str(exc)
            assert "backend/package.json" in str(exc)


def test_execute_frontend_phase_raises_when_todo_stays_incomplete(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    todo_path = "coding/frontend_project_setup_TODO.json"
    mock_artifact_manager.write_artifact(
        todo_path,
        """
        {
          "todo_items": [
            {
              "file_path": "frontend/package.json",
              "purpose": "Frontend package manifest",
              "priority": "high"
            }
          ]
        }
        """.strip(),
    )

    manager._generate_phase_todo = MagicMock(return_value=todo_path)
    manager._build_frontend_phase_prompt = MagicMock(return_value="prompt")
    manager._build_frontend_phase_task = MagicMock(return_value="task")
    manager._stream_phase_with_extraction = MagicMock(return_value="```tsx\n// File: frontend/src/App.tsx\nexport default function App() { return null; }\n```")
    manager._materialize_phase_files = MagicMock(return_value=["frontend/src/App.tsx"])
    manager._regenerate_missing_todo_files = MagicMock(return_value=[])

    with patch.object(
        manager,
        "_verify_todo_completion",
        side_effect=lambda *_args, **_kwargs: [
            {
                "file_path": "frontend/package.json",
                "purpose": "Frontend package manifest",
                "priority": "high",
            }
        ],
    ):
        try:
            manager._execute_frontend_phase(FrontendPhase.PROJECT_SETUP, {})
            assert False, "Expected strict TODO enforcement to raise"
        except WorkflowException as exc:
            assert "strict TODO enforcement" in str(exc)
            assert "frontend/package.json" in str(exc)


def test_frontend_only_template_uses_frontend_workspace(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {
        "needs_frontend": True,
        "needs_backend": False,
        "needs_database": False,
        "tech_stack": {
            "frontend_framework": "react",
            "use_typescript": True,
        },
    }
    manager._template_name = "react-typescript-starter"
    manager._template_manager = MagicMock()
    manager._template_manager.get_template.return_value = SimpleNamespace(
        category=SimpleNamespace(value="frontend")
    )

    frontend_root = temp_project_root / "frontend"
    frontend_root.mkdir(parents=True, exist_ok=True)
    (frontend_root / "package.json").write_text("{}", encoding="utf-8")

    notes = manager._ensure_pre_coding_workspace()

    assert manager._get_frontend_subdir() == "frontend"
    assert manager._get_frontend_root() == frontend_root
    assert frontend_root.exists()
    assert any("frontend/" in note for note in notes)


def test_validate_frontend_project_setup_uses_frontend_workspace(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {
        "needs_frontend": True,
        "needs_backend": False,
        "needs_database": False,
        "tech_stack": {
            "frontend_framework": "react",
            "use_typescript": True,
        },
    }

    frontend_root = temp_project_root / "frontend"
    frontend_root.mkdir(parents=True, exist_ok=True)
    (frontend_root / "package.json").write_text("{}", encoding="utf-8")

    errors = manager._validate_frontend_phase(
        FrontendPhase.PROJECT_SETUP,
        {"success": True, "materialized_files": ["frontend/package.json"]},
    )

    assert "Missing package.json - project setup phase incomplete" not in errors


def test_generate_backend_phase_todo_filters_items_from_other_phases(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model.return_value = {
        "content": json.dumps(
            {
                "phase": "Backend Project Setup",
                "todo_items": [
                    {
                        "file_path": "backend/package.json",
                        "purpose": "Backend package manifest",
                        "priority": "high",
                    },
                    {
                        "file_path": "backend/src/users/users.service.ts",
                        "purpose": "User service",
                        "priority": "high",
                    },
                    {
                        "file_path": "backend/src/users/users.controller.ts",
                        "purpose": "User controller",
                        "priority": "medium",
                    },
                ],
                "summary": "Mixed-phase response",
            }
        )
    }

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    todo_path = manager._generate_phase_todo(
        "backend",
        BackendPhase.PROJECT_SETUP,
        {"project_description": "Enterprise app", "architecture": "Architecture"},
    )

    saved = json.loads(mock_artifact_manager.read_artifact(todo_path))
    saved_paths = [item["file_path"] for item in saved["todo_items"]]

    assert saved_paths == ["backend/package.json"]


def test_generate_frontend_phase_todo_filters_items_from_other_phases(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model.return_value = {
        "content": json.dumps(
            {
                "phase": "Architecture & Routing",
                "todo_items": [
                    {
                        "file_path": "frontend/src/main.tsx",
                        "purpose": "Frontend entry point",
                        "priority": "high",
                    },
                    {
                        "file_path": "frontend/src/components/ui/Button.tsx",
                        "purpose": "Button component",
                        "priority": "medium",
                    },
                    {
                        "file_path": "frontend/src/pages/Login.tsx",
                        "purpose": "Login screen",
                        "priority": "medium",
                    },
                ],
                "summary": "Mixed-phase response",
            }
        )
    }

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    todo_path = manager._generate_phase_todo(
        "frontend",
        FrontendPhase.ARCHITECTURE,
        {
            "project_plan": "Plan",
            "design": "Design",
            "architecture": "Architecture",
        },
    )

    saved = json.loads(mock_artifact_manager.read_artifact(todo_path))
    saved_paths = [item["file_path"] for item in saved["todo_items"]]

    assert saved_paths == ["frontend/src/main.tsx"]


def test_generate_frontend_phase_todo_canonicalizes_alternate_architecture_paths(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model.return_value = {
        "content": json.dumps(
            {
                "phase": "Architecture & Routing",
                "todo_items": [
                    {
                        "file_path": "frontend/src/routes/index.ts",
                        "purpose": "Legacy route registry",
                        "priority": "high",
                    },
                    {
                        "file_path": "frontend/src/routes/home.tsx",
                        "purpose": "Route-level home screen",
                        "priority": "high",
                    },
                    {
                        "file_path": "frontend/src/context/ThemeContext.tsx",
                        "purpose": "Legacy theme context",
                        "priority": "medium",
                    },
                ],
                "summary": "Alternate frontend structures",
            }
        )
    }

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {
        "needs_frontend": True,
        "needs_backend": False,
        "frontend_requirements": {"page_mode": "single_landing"},
    }

    todo_path = manager._generate_phase_todo(
        "frontend",
        FrontendPhase.ARCHITECTURE,
        {
            "project_plan": "Plan",
            "design": "Design",
            "architecture": "Architecture",
        },
    )

    saved = json.loads(mock_artifact_manager.read_artifact(todo_path))
    saved_paths = [item["file_path"] for item in saved["todo_items"]]

    assert "frontend/src/router/index.tsx" in saved_paths
    assert "frontend/src/providers/ThemeProvider.tsx" in saved_paths
    assert "frontend/src/pages/Home.tsx" not in saved_paths
    assert "frontend/src/routes/index.ts" not in saved_paths
    assert "frontend/src/routes/home.tsx" not in saved_paths
    assert "frontend/src/context/ThemeContext.tsx" not in saved_paths


def test_build_phase_todo_batch_contexts_splits_large_backend_todo(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    todo_path = "coding/backend_models_TODO.json"
    mock_artifact_manager.write_artifact(
        todo_path,
        json.dumps(
            {
                "phase": "Data Models & Schemas",
                "todo_items": [
                    {
                        "file_path": f"backend/src/entities/entity_{index}.entity.ts",
                        "purpose": f"Entity {index}",
                        "priority": "high",
                    }
                    for index in range(9)
                ],
                "summary": "Large backend TODO",
            }
        ),
    )

    batch_contexts = manager._build_phase_todo_batch_contexts(
        "backend",
        BackendPhase.MODELS,
        {"project_description": "Enterprise app"},
        todo_path,
    )

    assert len(batch_contexts) == 2
    assert batch_contexts[0]["current_phase_todo_batch"] == "TODO batch 1/2 containing 8 files"
    assert batch_contexts[1]["current_phase_todo_batch"] == "TODO batch 2/2 containing 1 files"


def test_build_phase_todo_batch_contexts_splits_large_frontend_todo(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    todo_path = "coding/frontend_pages_core_TODO.json"
    mock_artifact_manager.write_artifact(
        todo_path,
        json.dumps(
            {
                "phase": "Core Page Components",
                "todo_items": [
                    {
                        "file_path": f"frontend/src/pages/Page{index}.tsx",
                        "purpose": f"Page {index}",
                        "priority": "high",
                    }
                    for index in range(7)
                ],
                "summary": "Large frontend TODO",
            }
        ),
    )

    batch_contexts = manager._build_phase_todo_batch_contexts(
        "frontend",
        FrontendPhase.PAGES_CORE,
        {"project_plan": "Plan"},
        todo_path,
    )

    assert len(batch_contexts) == 2
    assert batch_contexts[0]["current_phase_todo_batch"] == "TODO batch 1/2 containing 6 files"
    assert batch_contexts[1]["current_phase_todo_batch"] == "TODO batch 2/2 containing 1 files"


def test_recover_missing_todo_files_retries_in_small_batches(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    todo_path = "coding/backend_routes_TODO.json"
    todo_items = [
        {
            "file_path": f"backend/src/modules/dashboard/file-{index}.ts",
            "purpose": f"Generated file {index}",
            "priority": "medium",
        }
        for index in range(1, 8)
    ]
    mock_artifact_manager.write_artifact(
        todo_path,
        json.dumps({"todo_items": todo_items}),
    )

    materialized_files = []

    def fake_regenerate(_phase_type, _phase, missing_batch, _context):
        generated_paths = []
        for item in missing_batch:
            generated_paths.append(item["file_path"])
            full_path = temp_project_root / item["file_path"]
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text("// generated\n", encoding="utf-8")
        return generated_paths

    manager._regenerate_missing_todo_files = MagicMock(side_effect=fake_regenerate)

    recovered = manager._recover_missing_todo_files_with_retries(
        "backend",
        BackendPhase.ROUTES,
        todo_path,
        todo_items,
        materialized_files,
        {},
    )

    assert len(recovered) == 7
    assert len(materialized_files) == 7
    assert manager._regenerate_missing_todo_files.call_count == 2
    assert manager._regenerate_missing_todo_files.call_args_list[0].args[2] == todo_items[:5]
    assert manager._regenerate_missing_todo_files.call_args_list[1].args[2] == todo_items[5:]


def test_recover_missing_todo_files_allows_final_partial_batch_beyond_twelve_attempts(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    todo_path = "coding/backend_large_recovery_TODO.json"
    todo_items = [
        {
            "file_path": f"backend/src/modules/recovery/file-{index}.ts",
            "purpose": f"Generated file {index}",
            "priority": "medium",
        }
        for index in range(1, 62)
    ]
    mock_artifact_manager.write_artifact(
        todo_path,
        json.dumps({"todo_items": todo_items}),
    )

    materialized_files = []

    def fake_regenerate(_phase_type, _phase, missing_batch, _context):
        generated_paths = []
        for item in missing_batch:
            generated_paths.append(item["file_path"])
            full_path = temp_project_root / item["file_path"]
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text("// generated\n", encoding="utf-8")
        return generated_paths

    manager._regenerate_missing_todo_files = MagicMock(side_effect=fake_regenerate)

    recovered = manager._recover_missing_todo_files_with_retries(
        "backend",
        BackendPhase.ROUTES,
        todo_path,
        todo_items,
        materialized_files,
        {},
    )

    assert len(recovered) == 61
    assert len(materialized_files) == 61
    assert manager._regenerate_missing_todo_files.call_count == 13
    assert manager._regenerate_missing_todo_files.call_args_list[-1].args[2] == todo_items[60:]


def test_generate_backend_todo_filters_frontend_paths(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model.return_value = {
        "content": """
        {
          "phase": "Data Models & Schemas",
          "todo_items": [
            {
              "file_path": "backend/src/modules/users/entities/user.entity.ts",
              "purpose": "User entity",
              "dependencies": [],
              "priority": "high"
            },
            {
              "file_path": "frontend/src/types/user.types.ts",
              "purpose": "Frontend mirror type",
              "dependencies": [],
              "priority": "medium"
            }
          ],
          "summary": "Mixed scope output"
        }
        """.strip()
    }

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    artifact_path = manager._generate_phase_todo(
        "backend",
        BackendPhase.MODELS,
        {
            "project_description": "Project management platform",
            "architecture": "NestJS backend and React frontend",
            "tech_stack": {"backend_framework": "nestjs", "frontend_framework": "react"},
        },
    )

    saved = json.loads(mock_artifact_manager.read_artifact(artifact_path))
    file_paths = [item["file_path"] for item in saved["todo_items"]]

    assert "backend/src/modules/users/entities/user.entity.ts" in file_paths
    assert "frontend/src/types/user.types.ts" not in file_paths


def test_generate_backend_todo_handles_think_blocks_and_fenced_json(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model.return_value = {
        "content": """
        <think>
        Internal format example:
        {"phase": "ignore-me", "todo_items": []}
        </think>

        ```json
        {
          "phase": "Data Models & Schemas",
          "todo_items": [
            {
              "file_path": "backend/src/modules/users/entities/user.entity.ts",
              "purpose": "User entity",
              "dependencies": [],
              "priority": "high"
            }
          ],
          "summary": "Create backend data models"
        }
        ```

        Additional commentary that should be ignored.
        """.strip()
    }

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    artifact_path = manager._generate_phase_todo(
        "backend",
        BackendPhase.MODELS,
        {
            "project_description": "Project management platform",
            "architecture": "NestJS backend and React frontend",
            "tech_stack": {"backend_framework": "nestjs", "frontend_framework": "react"},
        },
    )

    saved = json.loads(mock_artifact_manager.read_artifact(artifact_path))

    assert saved["phase"] == "Data Models & Schemas"
    assert saved["todo_items"] == [
        {
            "file_path": "backend/src/modules/users/entities/user.entity.ts",
            "purpose": "User entity",
            "dependencies": [],
            "priority": "high",
            "domain_tags": ["auth_identity"],
        }
    ]


def test_generate_backend_todo_handles_unclosed_json_fence(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model.return_value = {
        "content": """
        <think>Planning output</think>
        ```json
        {
          "phase": "Data Models & Schemas",
          "todo_items": [
            {
              "file_path": "backend/src/modules/projects/entities/project.entity.ts",
              "purpose": "Project entity",
              "dependencies": [],
              "priority": "high"
            }
          ],
          "summary": "Create backend project models"
        }
        """.strip()
    }

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    artifact_path = manager._generate_phase_todo(
        "backend",
        BackendPhase.MODELS,
        {
            "project_description": "Project management platform",
            "architecture": "NestJS backend and React frontend",
            "tech_stack": {"backend_framework": "nestjs", "frontend_framework": "react"},
        },
    )

    saved = json.loads(mock_artifact_manager.read_artifact(artifact_path))

    assert saved["todo_items"][0]["file_path"] == "backend/src/modules/projects/entities/project.entity.ts"


def test_generate_backend_models_todo_uses_phase_token_budget(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model.return_value = {
        "content": """
        {
          "phase": "Data Models & Schemas",
          "todo_items": [
            {
              "file_path": "backend/src/modules/users/entities/user.entity.ts",
              "purpose": "User entity",
              "dependencies": [],
              "priority": "high"
            }
          ],
          "summary": "Create backend models"
        }
        """.strip()
    }

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    manager._generate_phase_todo(
        "backend",
        BackendPhase.MODELS,
        {
            "project_description": "Project management platform",
            "architecture": "NestJS backend and React frontend",
            "tech_stack": {"backend_framework": "nestjs", "frontend_framework": "react"},
        },
    )

    assert ai_interface.call_model.call_args.kwargs["max_tokens"] == BACKEND_PHASES_CONFIG[BackendPhase.MODELS]["max_tokens"]


def test_generate_backend_todo_retries_after_invalid_json_response(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model.side_effect = [
        {
            "content": """
            <think>Planning output</think>
            ```json
            {
              "phase": "Data Models & Schemas",
              "todo_items": [
            """.strip()
        },
        {
            "content": """
            {
              "phase": "Data Models & Schemas",
              "todo_items": [
                {
                  "file_path": "backend/src/modules/users/entities/user.entity.ts",
                  "purpose": "User entity",
                  "dependencies": [],
                  "priority": "high"
                }
              ],
              "summary": "Create backend models"
            }
            """.strip()
        },
    ]

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    artifact_path = manager._generate_phase_todo(
        "backend",
        BackendPhase.MODELS,
        {
            "project_description": "Project management platform",
            "architecture": "NestJS backend and React frontend",
            "tech_stack": {"backend_framework": "nestjs", "frontend_framework": "react"},
        },
    )

    saved = json.loads(mock_artifact_manager.read_artifact(artifact_path))

    assert ai_interface.call_model.call_count == 2
    assert saved["todo_items"][0]["file_path"] == "backend/src/modules/users/entities/user.entity.ts"


def test_generate_frontend_todo_handles_noisy_fenced_json(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model.return_value = {
        "content": """
        <think>
        Example:
        {"phase": "ignore-me", "todo_items": []}
        </think>
        ```json
        {
          "phase": "Project Setup & Configuration",
          "todo_items": [
            {
              "file_path": "frontend/package.json",
              "purpose": "Frontend package manifest",
              "dependencies": [],
              "priority": "high"
            },
            {
              "file_path": "backend/src/modules/users/user.entity.ts",
              "purpose": "Out-of-scope backend file",
              "dependencies": [],
              "priority": "low"
            }
          ],
          "summary": "Create frontend setup files"
        }
        ```
        trailing notes
        """.strip()
    }

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    artifact_path = manager._generate_phase_todo(
        "frontend",
        FrontendPhase.PROJECT_SETUP,
        {
            "project_plan": "Project management SPA",
            "design": "Clean enterprise UI",
            "architecture": "React frontend and NestJS backend",
        },
    )

    saved = json.loads(mock_artifact_manager.read_artifact(artifact_path))

    assert saved["phase"] == "Project Setup & Configuration"
    assert saved["todo_items"] == [
        {
            "file_path": "frontend/package.json",
            "purpose": "Frontend package manifest",
            "dependencies": [],
            "priority": "high",
            "domain_tags": ["platform_foundation"],
        }
    ]


def test_generate_frontend_todo_uses_phase_token_budget(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model.return_value = {
        "content": """
        {
          "phase": "Project Setup & Configuration",
          "todo_items": [
            {
              "file_path": "frontend/package.json",
              "purpose": "Frontend package manifest",
              "dependencies": [],
              "priority": "high"
            }
          ],
          "summary": "Create frontend setup files"
        }
        """.strip()
    }

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    manager._generate_phase_todo(
        "frontend",
        FrontendPhase.PROJECT_SETUP,
        {
            "project_plan": "Project management SPA",
            "design": "Clean enterprise UI",
            "architecture": "React frontend and NestJS backend",
        },
    )

    assert ai_interface.call_model.call_args.kwargs["max_tokens"] == FRONTEND_PHASES_CONFIG[FrontendPhase.PROJECT_SETUP]["max_tokens"]


def test_generate_frontend_todo_retries_after_invalid_json_response(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}
    ai_interface.call_model.side_effect = [
        {
            "content": """
            <think>Planning output</think>
            ```json
            {
              "phase": "Project Setup & Configuration",
              "todo_items": [
            """.strip()
        },
        {
            "content": """
            {
              "phase": "Project Setup & Configuration",
              "todo_items": [
                {
                  "file_path": "frontend/package.json",
                  "purpose": "Frontend package manifest",
                  "dependencies": [],
                  "priority": "high"
                }
              ],
              "summary": "Create frontend setup files"
            }
            """.strip()
        },
    ]

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    artifact_path = manager._generate_phase_todo(
        "frontend",
        FrontendPhase.PROJECT_SETUP,
        {
            "project_plan": "Project management SPA",
            "design": "Clean enterprise UI",
            "architecture": "React frontend and NestJS backend",
        },
    )

    saved = json.loads(mock_artifact_manager.read_artifact(artifact_path))

    assert ai_interface.call_model.call_count == 2
    assert saved["todo_items"][0]["file_path"] == "frontend/package.json"


def test_missing_files_regeneration_disabled_by_default(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface

    assert manager._should_run_missing_files_regeneration() is False


def test_continue_workflow_from_skips_missing_files_regeneration_when_disabled(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {"needs_backend": True, "needs_frontend": True}
    manager._execute_backend_coding = MagicMock()
    manager._execute_frontend_coding = MagicMock()
    manager._execute_missing_files_regeneration = MagicMock()
    manager._execute_compile_fixer_pass = MagicMock()
    manager._execute_testing_loop = MagicMock()
    manager._execute_verification = MagicMock()

    manager._continue_workflow_from("BACKEND_CODING")

    manager._execute_missing_files_regeneration.assert_not_called()
    manager._execute_compile_fixer_pass.assert_called_once()
    manager._execute_testing_loop.assert_called_once()
    manager._execute_verification.assert_called_once_with("")
