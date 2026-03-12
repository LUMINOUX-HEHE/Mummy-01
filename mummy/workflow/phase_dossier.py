"""Helpers for recording per-phase plan, review, and repair artifacts."""

from __future__ import annotations

import json
from typing import Any, Dict


def _slug(surface: str, phase_name: str) -> str:
    return f"{surface}_{phase_name}".replace("/", "_").replace("\\", "_")


def _artifact_base_dir(kind: str) -> str:
    mapping = {
        "plan": "planning/phases",
        "review": "review/phases",
        "repair": "debugging/phases",
    }
    return mapping[kind]


def _markdown_from_payload(title: str, payload: Dict[str, Any]) -> str:
    lines = [f"# {title}", ""]
    for key, value in payload.items():
        pretty_key = key.replace("_", " ").title()
        if isinstance(value, list):
            lines.append(f"## {pretty_key}")
            if value:
                lines.extend(f"- {item}" for item in value)
            else:
                lines.append("- None")
            lines.append("")
            continue
        if isinstance(value, dict):
            lines.append(f"## {pretty_key}")
            if value:
                lines.extend(f"- {sub_key}: {sub_value}" for sub_key, sub_value in value.items())
            else:
                lines.append("- None")
            lines.append("")
            continue
        lines.append(f"## {pretty_key}")
        lines.append(str(value))
        lines.append("")
    return "\n".join(lines).strip() + "\n"


def write_phase_dossier(
    artifact_manager,
    *,
    surface: str,
    phase_name: str,
    kind: str,
    payload: Dict[str, Any],
) -> Dict[str, str]:
    """Persist both JSON and markdown artifacts for a phase lifecycle event."""
    base_dir = _artifact_base_dir(kind)
    slug = _slug(surface, phase_name)
    json_path = f"{base_dir}/{slug}_{kind}.json"
    md_path = f"{base_dir}/{slug}_{kind}.md"
    title = f"{surface.title()} {phase_name} {kind.title()}"

    artifact_manager.write_artifact(json_path, json.dumps(payload, indent=2))
    artifact_manager.write_artifact(md_path, _markdown_from_payload(title, payload))

    return {"json": json_path, "md": md_path}
