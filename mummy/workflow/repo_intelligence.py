"""Repository-intelligence helpers for repo-aware multi-phase agents."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Sequence, Tuple


_EXCLUDED_DIRS = {
    ".artifacts",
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

_PRIORITY_ROOTS = (
    "frontend",
    "backend",
    "shared-types",
    "src",
    "apps",
    "packages",
)

_KEY_FILE_NAMES = {
    "package.json",
    "pnpm-workspace.yaml",
    "turbo.json",
    "tsconfig.json",
    "tsconfig.base.json",
    "vite.config.ts",
    "vite.config.js",
    "next.config.js",
    "next.config.mjs",
    "next.config.ts",
    "pyproject.toml",
    "requirements.txt",
    "README.md",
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


def _collect_repo_roots(project_root: Path, focus_roots: Sequence[str]) -> List[str]:
    ordered: List[str] = ["."]
    seen = {"."}

    for root_name in focus_roots:
        normalized = _normalize_root(root_name)
        if normalized in seen:
            continue
        root_path = project_root if normalized == "." else project_root / normalized
        if root_path.exists():
            ordered.append(normalized)
            seen.add(normalized)

    for root_name in _PRIORITY_ROOTS:
        if root_name in seen:
            continue
        root_path = project_root / root_name
        if root_path.exists():
            ordered.append(root_name)
            seen.add(root_name)

    for child in sorted(project_root.iterdir(), key=lambda item: item.name.lower()):
        if not child.is_dir() or child.name in _EXCLUDED_DIRS or child.name in seen:
            continue
        ordered.append(child.name)
        seen.add(child.name)

    return ordered


def _score_path(relative_path: str, focus_roots: Sequence[str]) -> Tuple[int, int, str]:
    normalized = relative_path.lower()
    score = 0

    if any(
        normalized == focus_root.lower() or normalized.startswith(f"{focus_root.lower()}/")
        for focus_root in focus_roots
        if focus_root != "."
    ):
        score += 40

    name = Path(relative_path).name.lower()
    if name in _KEY_FILE_NAMES:
        score += 35

    signal_terms = (
        "app",
        "main",
        "router",
        "route",
        "provider",
        "layout",
        "page",
        "component",
        "hook",
        "api",
        "client",
        "controller",
        "service",
        "module",
        "entity",
        "schema",
        "dto",
        "auth",
    )
    score += sum(4 for term in signal_terms if term in normalized)

    return (-score, normalized.count("/"), normalized)


def _summarize_root_files(
    project_root: Path,
    normalized_root: str,
    *,
    focus_roots: Sequence[str],
    max_files: int,
    max_depth: int,
) -> Tuple[int, List[str], List[str]]:
    root_path = project_root if normalized_root == "." else project_root / normalized_root
    if not root_path.exists():
        return 0, [], []

    relevant: List[str] = []
    key_dirs: List[str] = []

    if normalized_root == ".":
        for child in sorted(project_root.iterdir(), key=lambda item: item.name.lower()):
            if child.name in _EXCLUDED_DIRS:
                continue
            if child.is_file() and child.suffix.lower() in _ALLOWED_EXTENSIONS:
                relevant.append(child.relative_to(project_root).as_posix())
            elif child.is_dir():
                key_dirs.append(child.name)
        relevant.sort(key=lambda rel: _score_path(rel, focus_roots))
        return len(relevant), relevant[:max_files], key_dirs[:6]

    relevant_count = 0
    for candidate in root_path.rglob("*"):
        if not _is_relevant_file(candidate, root_path, max_depth):
            continue
        relevant_count += 1
        relevant.append(candidate.relative_to(project_root).as_posix())

    relevant.sort(key=lambda rel: _score_path(rel, focus_roots))

    for child in sorted(root_path.iterdir(), key=lambda item: item.name.lower()):
        if child.name in _EXCLUDED_DIRS:
            continue
        if child.is_dir():
            key_dirs.append(child.name)

    return relevant_count, relevant[:max_files], key_dirs[:6]


def _read_file_snippet(path: Path, max_chars: int = 240) -> str:
    try:
        content = path.read_text(encoding="utf-8")
    except Exception:
        return "unreadable"

    lines = [line.strip() for line in content.splitlines() if line.strip()]
    snippet = " ".join(lines[:8]).strip()
    if not snippet:
        snippet = "(empty file)"
    if len(snippet) > max_chars:
        snippet = snippet[: max_chars - 3].rstrip() + "..."
    return snippet


def _existing_preferred_files(
    project_root: Path,
    preferred_files: Sequence[str],
    *,
    limit: int,
) -> List[str]:
    existing: List[str] = []
    seen = set()

    for relative_path in preferred_files:
        normalized = relative_path.replace("\\", "/").strip("/")
        if not normalized or normalized in seen:
            continue
        if (project_root / normalized).exists():
            existing.append(normalized)
            seen.add(normalized)
        if len(existing) >= limit:
            break

    return existing


def _detect_repo_relationships(project_root: Path) -> List[str]:
    insights: List[str] = []

    has_frontend = (project_root / "frontend").exists()
    has_backend = (project_root / "backend").exists()
    has_shared_types = (project_root / "shared-types").exists()

    if has_frontend and has_backend:
        insights.append(
            "Frontend and backend both exist. Preserve real API/client contracts instead of inventing parallel stacks."
        )
    if has_shared_types:
        insights.append(
            "`shared-types` exists. Prefer shared DTO/entity contracts over duplicating interfaces separately."
        )
    if (project_root / "frontend" / "src" / "lib").exists():
        insights.append("Frontend already has a `src/lib` layer for shared utilities or API clients.")
    if (project_root / "frontend" / "src" / "hooks").exists():
        insights.append("Frontend already has a `src/hooks` layer. Extend hooks before introducing alternate state access patterns.")
    if (project_root / "backend" / "src" / "modules").exists():
        insights.append("Backend already uses `src/modules`; keep new domain code inside that modular layout.")
    if (project_root / ".artifacts" / "coding" / "API_CONTRACT.json").exists():
        insights.append("A generated API contract artifact already exists at `.artifacts/coding/API_CONTRACT.json`.")
    if (project_root / "package.json").exists() and (project_root / "pnpm-lock.yaml").exists():
        insights.append("The repo appears to use pnpm at the workspace root.")

    return insights


def build_repo_intelligence(
    project_root: Path,
    *,
    focus_roots: Sequence[str] = (),
    preferred_files: Sequence[str] = (),
    max_roots: int = 6,
    max_files_per_root: int = 8,
    max_preferred_files: int = 6,
    max_depth: int = 6,
) -> str:
    """Build a concise, repo-wide intelligence dossier for phase agents."""
    normalized_focus_roots = [_normalize_root(root) for root in focus_roots]
    repo_roots = _collect_repo_roots(project_root, normalized_focus_roots)[:max_roots]

    sections: List[str] = ["=== FULL REPOSITORY INTELLIGENCE ==="]

    root_lines: List[str] = []
    for normalized_root in repo_roots:
        relevant_count, sample_files, key_dirs = _summarize_root_files(
            project_root,
            normalized_root,
            focus_roots=normalized_focus_roots,
            max_files=max_files_per_root,
            max_depth=max_depth,
        )
        if not sample_files and not key_dirs:
            continue

        dir_text = f" dirs={', '.join(key_dirs)}" if key_dirs else ""
        file_text = ", ".join(sample_files) if sample_files else "no relevant files yet"
        root_lines.append(
            f"- `{normalized_root}`: {relevant_count} relevant files visible;{dir_text} sample files: {file_text}"
        )

    if root_lines:
        sections.append("Repo map:")
        sections.extend(root_lines)

    preferred_existing = _existing_preferred_files(
        project_root,
        preferred_files,
        limit=max_preferred_files,
    )
    if preferred_existing:
        sections.append("Priority files to align with before writing:")
        for relative_path in preferred_existing:
            snippet = _read_file_snippet(project_root / relative_path)
            sections.append(f"- `{relative_path}`: {snippet}")

    relationships = _detect_repo_relationships(project_root)
    if relationships:
        sections.append("Cross-surface constraints:")
        sections.extend(f"- {insight}" for insight in relationships)

    if len(sections) == 1:
        sections.append("No broader repository intelligence is available yet. Create the minimal canonical structure only.")

    return "\n".join(sections) + "\n"


def inspect_repository_files(
    project_root: Path,
    *,
    focus_roots: Sequence[str] = (),
    preferred_files: Sequence[str] = (),
    max_files: int = 6,
    max_snippet_chars: int = 320,
) -> Dict[str, object]:
    """Collect concrete repo files and snippets for agent preflight inspection."""
    normalized_focus_roots = [_normalize_root(root) for root in focus_roots]
    selected = _existing_preferred_files(
        project_root,
        preferred_files,
        limit=max_files,
    )

    if len(selected) < max_files:
        for normalized_root in _collect_repo_roots(project_root, normalized_focus_roots):
            root_path = project_root if normalized_root == "." else project_root / normalized_root
            if not root_path.exists():
                continue

            candidates: List[str] = []
            if normalized_root == ".":
                for child in sorted(project_root.iterdir(), key=lambda item: item.name.lower()):
                    if child.is_file() and child.suffix.lower() in _ALLOWED_EXTENSIONS:
                        candidates.append(child.relative_to(project_root).as_posix())
            else:
                for candidate in root_path.rglob("*"):
                    if not _is_relevant_file(candidate, root_path, 6):
                        continue
                    candidates.append(candidate.relative_to(project_root).as_posix())

            candidates.sort(key=lambda rel: _score_path(rel, normalized_focus_roots))
            for relative_path in candidates:
                if relative_path in selected:
                    continue
                selected.append(relative_path)
                if len(selected) >= max_files:
                    break
            if len(selected) >= max_files:
                break

    inspected_files = selected[:max_files]
    evidence_lines = ["=== REPO INSPECTION EVIDENCE ==="]
    for relative_path in inspected_files:
        snippet = _read_file_snippet(project_root / relative_path, max_chars=max_snippet_chars)
        evidence_lines.append(f"- `{relative_path}`: {snippet}")

    if len(inspected_files) == 0:
        evidence_lines.append("- No concrete files inspected yet.")

    return {
        "inspected_files": inspected_files,
        "inspection_text": "\n".join(evidence_lines) + "\n",
    }
