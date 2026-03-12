"""Tests for workflow-level progress artifact tracking."""

from mummy.workflow.workflow_progress import (
    extract_batch_progress,
    record_workflow_progress,
)


def test_extract_batch_progress_parses_todo_batch_metadata():
    metadata = extract_batch_progress("Frontend architecture: TODO batch 2/3 containing 6 files completed")

    assert metadata == {
        "batch_index": 2,
        "batch_count": 3,
        "batch_file_count": 6,
    }


def test_record_workflow_progress_writes_json_and_markdown(mock_artifact_manager):
    state = {"workflow_id": "wf-1", "events": [], "phases": {}}

    updated = record_workflow_progress(
        mock_artifact_manager,
        state,
        workflow_id="wf-1",
        phase="frontend_coding",
        progress=42.5,
        message="Frontend pages_core: TODO batch 1/2 containing 3 files started",
    )

    assert updated["phases"]["frontend_coding"]["batch_index"] == 1
    assert mock_artifact_manager.artifact_exists("progress/WORKFLOW_PROGRESS.json")
    assert mock_artifact_manager.artifact_exists("progress/WORKFLOW_PROGRESS.md")
    assert "TODO batch 1/2 containing 3 files started" in mock_artifact_manager.read_artifact("progress/WORKFLOW_PROGRESS.md")
