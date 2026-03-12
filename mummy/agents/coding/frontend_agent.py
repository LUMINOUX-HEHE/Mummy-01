"""Autonomous frontend coding agent."""

from __future__ import annotations

from typing import List

from pathlib import Path

from ...core.tool_handler import create_frontend_path_normalizer
from .coding_agent_base import CodingAgentBase, CodingPhasePlan


class FrontendCodingAgent(CodingAgentBase):
    """IDE-style autonomous coding agent for frontend workspaces."""

    agent_interface_name = "FRONTEND_CODING_AGENT"
    config_key = "frontend_coding"
    surface_name = "frontend"
    default_workspace_dir = "frontend"
    run_artifact_basename = "frontend_coding_agent_run"

    def build_path_normalizer(self, workspace_root: Path):
        rel_root = self._relpath(workspace_root)
        use_typescript = True
        package_json = workspace_root / "package.json"
        if package_json.exists():
            try:
                content = package_json.read_text(encoding="utf-8")
                use_typescript = "typescript" in content.lower() or "tsx" in content.lower()
            except Exception:
                use_typescript = True
        return create_frontend_path_normalizer(frontend_subdir=rel_root, use_typescript=use_typescript)

    def collect_relevant_files(self, task: str, workspace_root: Path, max_files: int = 16) -> List[str]:
        """Include common frontend entrypoints and framework-specific files."""
        files = super().collect_relevant_files(task, workspace_root, max_files=max_files)
        candidates = [
            workspace_root / "src" / "App.tsx",
            workspace_root / "src" / "main.tsx",
            workspace_root / "src" / "router" / "AppRouter.tsx",
            workspace_root / "src" / "pages" / "index.ts",
            workspace_root / "src" / "styles" / "globals.css",
            workspace_root / "src" / "styles" / "index.css",
            workspace_root / "src" / "pages" / "_app.tsx",
            workspace_root / "src" / "pages" / "index.tsx",
            workspace_root / "src" / "app" / "page.tsx",
            workspace_root / "next.config.js",
            workspace_root / "next.config.mjs",
            workspace_root / "vite.config.ts",
        ]
        for candidate in candidates:
            if candidate.exists():
                files.append(self._relpath(candidate))
        return self._unique_list(files)[:max_files]

    def _fallback_phase_plan(self, task: str) -> List[CodingPhasePlan]:
        """Use frontend-oriented fallback phases."""
        base_phases = super()._fallback_phase_plan(task)
        if base_phases:
            base_phases[0].validation = [
                "Confirm routing, layout, styling, and data entry points before editing."
            ]
            if len(base_phases) > 1:
                base_phases[1].validation = [
                    "Keep components, pages, hooks, and styles coherent within the live frontend workspace.",
                    "Run targeted commands when imports, routes, or types might be broken.",
                ]
        return base_phases
