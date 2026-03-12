"""Shared operating contract helpers for multi-phase coding agents.

These helpers make the frontend and backend phase agents behave more like a
disciplined coding agent: inspect the live workspace snapshot, edit within
bounded targets, avoid duplicate structures, and self-check before finishing.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable, List, Sequence


_EXCLUDED_DIRS = {
    ".git",
    ".next",
    ".turbo",
    ".venv",
    "__pycache__",
    "build",
    "coverage",
    "dist",
    "node_modules",
    "venv",
}

_ALLOWED_EXTENSIONS = {
    "",
    ".css",
    ".env",
    ".graphql",
    ".html",
    ".js",
    ".json",
    ".jsx",
    ".md",
    ".mjs",
    ".py",
    ".scss",
    ".sql",
    ".ts",
    ".tsx",
    ".txt",
    ".yaml",
    ".yml",
}


def _normalize_root(root: str) -> str:
    normalized = str(root or ".").replace("\\", "/").strip("/")
    return normalized or "."


def _is_relevant_file(path: Path, root: Path, max_depth: int) -> bool:
    try:
        relative = path.relative_to(root)
    except ValueError:
        return False

    if any(part in _EXCLUDED_DIRS for part in relative.parts):
        return False
    if len(relative.parts) > max_depth:
        return False
    if path.is_dir():
        return False
    if path.suffix.lower() not in _ALLOWED_EXTENSIONS:
        return False
    return True


def build_workspace_snapshot(
    project_root: Path,
    roots: Sequence[str],
    *,
    max_files_per_root: int = 18,
    max_depth: int = 5,
) -> str:
    """Summarize live workspace files relevant to a phase."""
    sections: List[str] = []

    for root_name in roots:
        normalized_root = _normalize_root(root_name)
        root_path = project_root if normalized_root == "." else project_root / normalized_root
        if not root_path.exists():
            continue

        files: List[str] = []
        for candidate in sorted(root_path.rglob("*")):
            if not _is_relevant_file(candidate, root_path, max_depth):
                continue
            relative = candidate.relative_to(project_root).as_posix()
            files.append(relative)
            if len(files) >= max_files_per_root:
                break

        if not files:
            continue

        sections.append(
            f"Workspace root `{normalized_root}` currently contains:\n"
            + "\n".join(f"- {path}" for path in files)
        )

    if not sections:
        return "No relevant workspace files exist yet for this phase. Create the minimal necessary structure only."

    return "\n\n".join(sections)


def build_agent_operating_contract(
    *,
    surface: str,
    phase_name: str,
    allowed_roots: Sequence[str],
    phase_objective: str,
    tech_summary: str = "",
    repo_intelligence: str = "",
    repo_snapshot: str = "",
) -> str:
    """Build a shared Codex-style operating contract for a phase agent."""
    allowed = ", ".join(f"`{_normalize_root(root)}`" for root in allowed_roots if root is not None)
    surface_upper = surface.upper()

    sections = [
        f"You are the {surface_upper} multi-phase agent for the `{phase_name}` phase in MUMMY.",
        "",
        "OPERATING MODE:",
        "- Behave like a pragmatic coding agent, not a chat assistant.",
        "- Act with extension-grade repository awareness: infer conventions from the live repo, not only from static instructions.",
        "- Read the supplied workspace snapshot before deciding what to write.",
        "- Prefer editing or extending existing files over creating parallel structures.",
        "- Generate only what this phase owns; do not spill major unfinished work into later phases.",
        "- Never invent imports, hooks, services, routes, DTOs, barrels, or manifests without also creating or updating their definitions in the same response.",
        "- Preserve established conventions already visible in the workspace unless the phase explicitly replaces them.",
        "",
        "OUTPUT CONTRACT:",
        "- Output files only using supported file operations or `File:` markers.",
        "- Do not output prose, explanations, READ_FILE requests, or hidden reasoning.",
        "- If you touch a barrel, router, manifest, module registry, or config file, update every affected reference in the same response.",
        "",
        "SELF-CHECK BEFORE FINISHING:",
        "- No duplicate folder systems or competing entry points.",
        "- Every new import resolves to a generated or existing file.",
        "- Paths, extensions, aliases, and framework conventions match the tech stack.",
        "- Changes stay inside the allowed roots unless the task explicitly requests a cross-surface integration file.",
        "",
        f"PHASE OBJECTIVE:\n{phase_objective}",
        "",
        f"ALLOWED ROOTS: {allowed or '`workspace`'}",
    ]

    if tech_summary:
        sections.extend(["", "TECH SUMMARY:", tech_summary.strip()])
    if repo_intelligence:
        sections.extend(["", "FULL REPOSITORY INTELLIGENCE:", repo_intelligence.strip()])
    if repo_snapshot:
        sections.extend(["", "LIVE WORKSPACE SNAPSHOT:", repo_snapshot.strip()])

    return "\n".join(sections).strip() + "\n"
