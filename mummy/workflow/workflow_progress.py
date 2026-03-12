"""Workflow-level progress tracking helpers."""

from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any, Dict


_BATCH_PATTERN = re.compile(r"TODO batch (\d+)/(\d+) containing (\d+) files", re.IGNORECASE)


def extract_batch_progress(message: str) -> Dict[str, Any]:
    """Extract TODO-batch metadata from a progress message when present."""
    match = _BATCH_PATTERN.search(message or "")
    if not match:
        return {}
    current, total, file_count = match.groups()
    return {
        "batch_index": int(current),
        "batch_count": int(total),
        "batch_file_count": int(file_count),
    }


def record_workflow_progress(
    artifact_manager,
    state: Dict[str, Any],
    *,
    workflow_id: str,
    phase: str,
    progress: float,
    message: str,
) -> Dict[str, Any]:
    """Update workflow progress state and persist JSON/markdown artifacts."""
    timestamp = datetime.now().isoformat()
    batch_meta = extract_batch_progress(message)

    event = {
        "timestamp": timestamp,
        "phase": phase,
        "progress": progress,
        "message": message,
    }
    if batch_meta:
        event.update(batch_meta)

    state.setdefault("workflow_id", workflow_id)
    state.setdefault("events", []).append(event)
    state["events"] = state["events"][-200:]
    phases = state.setdefault("phases", {})
    phases[phase] = {
        "progress": progress,
        "message": message,
        "updated_at": timestamp,
        **batch_meta,
    }
    state["updated_at"] = timestamp

    artifact_manager.write_artifact("progress/WORKFLOW_PROGRESS.json", json.dumps(state, indent=2))
    artifact_manager.write_artifact("progress/WORKFLOW_PROGRESS.md", build_workflow_progress_markdown(state))
    return state


def build_workflow_progress_markdown(state: Dict[str, Any]) -> str:
    """Render workflow progress as a short markdown report."""
    lines = ["# Workflow Progress", ""]
    workflow_id = state.get("workflow_id", "unknown")
    lines.append(f"- Workflow ID: `{workflow_id}`")
    updated_at = state.get("updated_at")
    if updated_at:
        lines.append(f"- Updated At: {updated_at}")
    lines.append("")

    lines.append("## Phase Status")
    phases = state.get("phases", {})
    if phases:
        for phase_name, info in phases.items():
            summary = f"- `{phase_name}`: {info.get('progress', 0)}% - {info.get('message', '')}"
            if info.get("batch_index") and info.get("batch_count"):
                summary += f" (batch {info['batch_index']}/{info['batch_count']})"
            lines.append(summary)
    else:
        lines.append("- No phase progress recorded yet.")
    lines.append("")

    lines.append("## Recent Events")
    events = state.get("events", [])
    if events:
        for event in events[-10:]:
            summary = f"- {event.get('timestamp')}: `{event.get('phase')}` {event.get('progress')}% - {event.get('message')}"
            lines.append(summary)
    else:
        lines.append("- No events recorded yet.")

    return "\n".join(lines) + "\n"
