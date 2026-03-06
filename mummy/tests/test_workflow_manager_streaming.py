from unittest.mock import MagicMock, patch

from mummy.workflow_manager import (
    BackendPhase,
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

    with patch.object(manager, "_verify_todo_completion", side_effect=[
        [{"file_path": "backend/package.json", "purpose": "Backend package manifest", "priority": "high"}],
        [{"file_path": "backend/package.json", "purpose": "Backend package manifest", "priority": "high"}],
    ]):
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

    with patch.object(manager, "_verify_todo_completion", side_effect=[
        [{"file_path": "frontend/package.json", "purpose": "Frontend package manifest", "priority": "high"}],
        [{"file_path": "frontend/package.json", "purpose": "Frontend package manifest", "priority": "high"}],
    ]):
        try:
            manager._execute_frontend_phase(FrontendPhase.PROJECT_SETUP, {})
            assert False, "Expected strict TODO enforcement to raise"
        except WorkflowException as exc:
            assert "strict TODO enforcement" in str(exc)
            assert "frontend/package.json" in str(exc)
