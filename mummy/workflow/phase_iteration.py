"""Helpers for iterative inspect/patch/validate phase execution."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Sequence


def _normalize_path(path: str) -> str:
    return str(path or "").replace("\\", "/").strip()


def _file_fingerprint(path: Path) -> str | None:
    if not path.exists() or path.is_dir():
        return None
    try:
        return hashlib.sha1(path.read_bytes()).hexdigest()
    except Exception:
        return None


def _read_preview(path: Path, max_chars: int = 220) -> str:
    if not path.exists() or path.is_dir():
        return "missing"
    try:
        content = path.read_text(encoding="utf-8")
    except Exception:
        return "unreadable"
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    preview = " ".join(lines[:8]).strip() or "(empty file)"
    if len(preview) > max_chars:
        preview = preview[: max_chars - 3].rstrip() + "..."
    return preview


def inspect_todo_targets(project_root: Path, todo_items: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Capture existence, fingerprint, and snippet data for current TODO targets."""
    inspections: List[Dict[str, Any]] = []
    for item in todo_items:
        file_path = _normalize_path(item.get("file_path"))
        absolute_path = project_root / file_path
        inspections.append(
            {
                "file_path": file_path,
                "action": item.get("action", "EDIT"),
                "exists": absolute_path.exists(),
                "fingerprint": _file_fingerprint(absolute_path),
                "preview": _read_preview(absolute_path),
            }
        )
    return inspections


def format_todo_targets(todo_items: Sequence[Dict[str, Any]]) -> str:
    """Render the current target list in a concise, human-readable form."""
    if not todo_items:
        return "- No explicit target files for this iteration."

    lines = []
    for item in todo_items:
        action = str(item.get("action", "EDIT")).upper()
        file_path = _normalize_path(item.get("file_path"))
        reason = str(item.get("reason", "")).strip()
        suffix = f" - {reason}" if reason else ""
        lines.append(f"- [{action}] `{file_path}`{suffix}")
    return "\n".join(lines)


def rebuild_todo_batch_payload(
    batch_context: Dict[str, Any],
    todo_items: Sequence[Dict[str, Any]],
) -> Dict[str, str]:
    """Rebuild the active TODO payload for a narrowed iteration target set."""
    payload: Dict[str, Any] = {}
    current_phase_todo = batch_context.get("current_phase_todo", "")
    if current_phase_todo:
        try:
            payload = json.loads(current_phase_todo)
        except Exception:
            payload = {}

    summary = payload.get("summary", "Focused TODO items for this iteration.")
    batch_index = payload.get("batch_index", 1)
    batch_count = payload.get("batch_count", 1)
    rebuilt = {
        "summary": summary,
        "batch_index": batch_index,
        "batch_count": batch_count,
        "todo_items": list(todo_items),
    }
    label = f"TODO batch {batch_index}/{batch_count} containing {len(todo_items)} files"
    return {
        "current_phase_todo": json.dumps(rebuilt, indent=2),
        "current_phase_todo_batch": label,
    }


def evaluate_todo_progress(
    project_root: Path,
    todo_items: Sequence[Dict[str, Any]],
    materialized_files: Sequence[str],
    before_state: Sequence[Dict[str, Any]],
) -> Dict[str, Any]:
    """Evaluate whether the latest pass touched the intended targets."""
    normalized_materialized = {_normalize_path(path) for path in materialized_files}
    before_map = {_normalize_path(item["file_path"]): item for item in before_state}

    changed_targets: List[str] = []
    remaining_items: List[Dict[str, Any]] = []
    inspected_after: List[Dict[str, Any]] = []

    for item in todo_items:
        file_path = _normalize_path(item.get("file_path"))
        absolute_path = project_root / file_path
        before = before_map.get(file_path, {})
        exists_after = absolute_path.exists()
        fingerprint_after = _file_fingerprint(absolute_path)
        was_materialized = file_path in normalized_materialized
        changed = exists_after and fingerprint_after != before.get("fingerprint")
        created = exists_after and not bool(before.get("exists"))

        if was_materialized or changed or created:
            changed_targets.append(file_path)

        actionable = str(item.get("action", "EDIT")).upper() == "CREATE"
        if actionable:
            satisfied = exists_after
        else:
            satisfied = exists_after and (was_materialized or changed or created)

        if not satisfied:
            remaining_items.append(dict(item))

        inspected_after.append(
            {
                "file_path": file_path,
                "exists": exists_after,
                "fingerprint": fingerprint_after,
                "preview": _read_preview(absolute_path),
            }
        )

    stalled = len(changed_targets) == 0 and len(todo_items) > 0
    complete = len(remaining_items) == 0 and not stalled
    summary = (
        f"touched={len(changed_targets)}, remaining={len(remaining_items)}, stalled={stalled}"
    )

    return {
        "complete": complete,
        "stalled": stalled,
        "changed_targets": list(dict.fromkeys(changed_targets)),
        "remaining_items": remaining_items,
        "inspected_after": inspected_after,
        "summary": summary,
    }


def build_iteration_feedback(
    *,
    iteration: int,
    max_iterations: int,
    validation: Dict[str, Any],
) -> str:
    """Create feedback text for the next iterative pass."""
    lines = [
        "=== ITERATION FEEDBACK ===",
        f"Iteration {iteration}/{max_iterations} validation summary: {validation.get('summary', 'no summary')}",
    ]
    changed_targets = validation.get("changed_targets", [])
    if changed_targets:
        lines.append("Touched targets:")
        lines.extend(f"- `{path}`" for path in changed_targets[:8])
    remaining_items = validation.get("remaining_items", [])
    if remaining_items:
        lines.append("Continue with these remaining targets only:")
        lines.extend(f"- `{_normalize_path(item.get('file_path'))}`" for item in remaining_items[:8])
    elif validation.get("stalled"):
        lines.append("No target files were patched. Re-read the inspected files and patch the listed targets directly.")
    return "\n".join(lines)
