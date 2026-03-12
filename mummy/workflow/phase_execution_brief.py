"""Execution-brief helpers for multi-phase frontend/backend agents."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence


def _collect_existing_files(project_root: Path, patterns: Sequence[str], limit: int = 8) -> List[str]:
    collected: List[str] = []
    seen = set()
    for pattern in patterns:
        for path in sorted(project_root.glob(pattern)):
            if path.is_dir():
                continue
            normalized = path.relative_to(project_root).as_posix()
            if normalized in seen:
                continue
            seen.add(normalized)
            collected.append(normalized)
            if len(collected) >= limit:
                return collected
    return collected


def _summarize_dependencies(context: Dict[str, Any], dependency_keys: Sequence[str]) -> str:
    lines: List[str] = []
    for key in dependency_keys:
        result = context.get(key, {})
        if not isinstance(result, dict):
            continue
        success = result.get("success", False)
        files_generated = len(result.get("materialized_files", []))
        lines.append(f"- {key}: success={success}, files={files_generated}")
    return "\n".join(lines) if lines else "- No prior phase dependencies recorded."


def _format_section(title: str, items: Sequence[str], *, empty_text: str) -> str:
    if not items:
        return f"{title}\n- {empty_text}"
    return title + "\n" + "\n".join(f"- {item}" for item in items)


def build_frontend_execution_brief(
    project_root: Path,
    frontend_subdir: str,
    phase_value: str,
    context: Dict[str, Any],
) -> str:
    frontend_root = Path(frontend_subdir)
    phase_map: Dict[str, Dict[str, Any]] = {
        "project_setup": {
            "dependencies": [],
            "edit_patterns": [
                f"{frontend_root.as_posix()}/package.json",
                f"{frontend_root.as_posix()}/tsconfig*.json",
                f"{frontend_root.as_posix()}/vite.config.*",
                f"{frontend_root.as_posix()}/index.html",
            ],
            "expected": [
                f"{frontend_root.as_posix()}/package.json",
                f"{frontend_root.as_posix()}/tsconfig.json",
                f"{frontend_root.as_posix()}/vite.config.ts",
                f"{frontend_root.as_posix()}/src/main.tsx",
            ],
        },
        "architecture": {
            "dependencies": ["project_setup_result"],
            "edit_patterns": [
                f"{frontend_root.as_posix()}/src/App.*",
                f"{frontend_root.as_posix()}/src/main.*",
                f"{frontend_root.as_posix()}/src/router/**/*",
                f"{frontend_root.as_posix()}/src/providers/**/*",
            ],
            "expected": [
                f"{frontend_root.as_posix()}/src/App.tsx",
                f"{frontend_root.as_posix()}/src/router/index.tsx",
                f"{frontend_root.as_posix()}/src/providers/index.ts",
            ],
        },
        "ui_components": {
            "dependencies": ["architecture_result"],
            "edit_patterns": [
                f"{frontend_root.as_posix()}/src/components/ui/**/*",
                f"{frontend_root.as_posix()}/src/lib/**/*",
                f"{frontend_root.as_posix()}/src/utils/**/*",
            ],
            "expected": [
                f"{frontend_root.as_posix()}/src/components/ui/index.ts",
                f"{frontend_root.as_posix()}/src/components/ui/Button.tsx",
                f"{frontend_root.as_posix()}/src/lib/api.ts",
            ],
        },
        "layout": {
            "dependencies": ["architecture_result", "ui_components_result"],
            "edit_patterns": [
                f"{frontend_root.as_posix()}/src/components/layout/**/*",
                f"{frontend_root.as_posix()}/src/router/**/*",
                f"{frontend_root.as_posix()}/src/App.*",
            ],
            "expected": [
                f"{frontend_root.as_posix()}/src/components/layout/index.ts",
                f"{frontend_root.as_posix()}/src/components/layout/Layout.tsx",
            ],
        },
        "pages_core": {
            "dependencies": ["layout_result", "ui_components_result"],
            "edit_patterns": [
                f"{frontend_root.as_posix()}/src/pages/**/*",
                f"{frontend_root.as_posix()}/src/router/**/*",
                f"{frontend_root.as_posix()}/src/App.*",
            ],
            "expected": [
                f"{frontend_root.as_posix()}/src/pages/Home.tsx",
                f"{frontend_root.as_posix()}/src/pages/index.ts",
            ],
        },
        "pages_auth": {
            "dependencies": ["layout_result", "ui_components_result"],
            "edit_patterns": [
                f"{frontend_root.as_posix()}/src/pages/**/*",
                f"{frontend_root.as_posix()}/src/hooks/**/*",
                f"{frontend_root.as_posix()}/src/router/**/*",
            ],
            "expected": [
                f"{frontend_root.as_posix()}/src/pages/Login.tsx",
                f"{frontend_root.as_posix()}/src/hooks/useAuth.ts",
            ],
        },
        "styling_integration": {
            "dependencies": ["pages_core_result", "pages_auth_result", "layout_result", "ui_components_result"],
            "edit_patterns": [
                f"{frontend_root.as_posix()}/src/styles/**/*",
                f"{frontend_root.as_posix()}/src/**/*.css",
                f"{frontend_root.as_posix()}/src/App.*",
                f"{frontend_root.as_posix()}/src/components/**/*",
            ],
            "expected": [
                f"{frontend_root.as_posix()}/src/styles/globals.css",
                f"{frontend_root.as_posix()}/.artifacts/coding/FRONTEND_MANIFEST.json",
            ],
        },
    }

    config = phase_map.get(phase_value, {"dependencies": [], "edit_patterns": [], "expected": []})
    existing = _collect_existing_files(project_root, config["edit_patterns"])
    expected = config["expected"]
    dependencies = _summarize_dependencies(context, config["dependencies"])

    sections = [
        "=== EXECUTION BRIEF ===",
        "Dependency status:",
        dependencies,
        _format_section(
            "Preferred existing files to inspect or update first:",
            existing,
            empty_text="No existing phase-specific files yet. Create the minimal canonical files only.",
        ),
        _format_section(
            "Likely canonical targets if missing:",
            expected,
            empty_text="No canonical targets inferred.",
        ),
    ]
    return "\n".join(sections) + "\n"


def build_backend_execution_brief(
    project_root: Path,
    backend_subdir: str,
    phase_value: str,
    context: Dict[str, Any],
) -> str:
    backend_root = Path(backend_subdir)
    phase_map: Dict[str, Dict[str, Any]] = {
        "project_setup": {
            "dependencies": [],
            "edit_patterns": [
                f"{backend_root.as_posix()}/package.json",
                f"{backend_root.as_posix()}/tsconfig*.json",
                f"{backend_root.as_posix()}/src/main.*",
                f"{backend_root.as_posix()}/src/app.module.*",
            ],
            "expected": [
                f"{backend_root.as_posix()}/package.json",
                f"{backend_root.as_posix()}/src/main.ts",
                f"{backend_root.as_posix()}/src/app.module.ts",
            ],
        },
        "database": {
            "dependencies": ["project_setup_result"],
            "edit_patterns": [
                f"{backend_root.as_posix()}/src/**/*data-source*",
                f"{backend_root.as_posix()}/src/**/*database*",
                f"{backend_root.as_posix()}/src/config/**/*",
            ],
            "expected": [
                f"{backend_root.as_posix()}/src/data-source.ts",
                f"{backend_root.as_posix()}/src/database/database.module.ts",
            ],
        },
        "models": {
            "dependencies": ["project_setup_result", "database_result"],
            "edit_patterns": [
                f"{backend_root.as_posix()}/src/modules/**/*.entity.ts",
                f"{backend_root.as_posix()}/src/modules/**/*.dto.ts",
                f"{backend_root.as_posix()}/models/**/*.py",
            ],
            "expected": [
                f"{backend_root.as_posix()}/src/modules/*/entities/*.entity.ts",
                f"{backend_root.as_posix()}/src/modules/*/dto/*.dto.ts",
            ],
        },
        "routes": {
            "dependencies": ["models_result"],
            "edit_patterns": [
                f"{backend_root.as_posix()}/src/modules/**/*controller.ts",
                f"{backend_root.as_posix()}/src/modules/**/*routes.ts",
            ],
            "expected": [
                f"{backend_root.as_posix()}/src/modules/*/*controller.ts",
            ],
        },
        "controllers": {
            "dependencies": ["models_result", "routes_result"],
            "edit_patterns": [
                f"{backend_root.as_posix()}/src/modules/**/*controller.ts",
                f"{backend_root.as_posix()}/src/modules/**/*module.ts",
            ],
            "expected": [
                f"{backend_root.as_posix()}/src/modules/*/*controller.ts",
                f"{backend_root.as_posix()}/src/modules/*/*.module.ts",
            ],
        },
        "services": {
            "dependencies": ["controllers_result"],
            "edit_patterns": [
                f"{backend_root.as_posix()}/src/modules/**/*service.ts",
                f"{backend_root.as_posix()}/src/modules/**/*repository.ts",
            ],
            "expected": [
                f"{backend_root.as_posix()}/src/modules/*/*service.ts",
            ],
        },
        "middleware": {
            "dependencies": ["routes_result"],
            "edit_patterns": [
                f"{backend_root.as_posix()}/src/common/**/*",
                f"{backend_root.as_posix()}/src/auth/**/*",
            ],
            "expected": [
                f"{backend_root.as_posix()}/src/common/guards/auth.guard.ts",
            ],
        },
        "security": {
            "dependencies": ["models_result", "middleware_result"],
            "edit_patterns": [
                f"{backend_root.as_posix()}/src/auth/**/*",
                f"{backend_root.as_posix()}/src/common/guards/**/*",
            ],
            "expected": [
                f"{backend_root.as_posix()}/src/auth/auth.service.ts",
                f"{backend_root.as_posix()}/src/auth/strategies/jwt.strategy.ts",
            ],
        },
        "integration": {
            "dependencies": ["controllers_result", "services_result", "security_result"],
            "edit_patterns": [
                f"{backend_root.as_posix()}/src/**/*",
                "frontend/src/lib/**/*",
                "frontend/src/hooks/**/*",
                "shared-types/**/*",
            ],
            "expected": [
                ".artifacts/coding/API_CONTRACT.json",
                ".artifacts/coding/FRONTEND_API_INTEGRATION.json",
                "frontend/src/lib/api-client.ts",
                "shared-types/src/index.ts",
            ],
        },
    }

    config = phase_map.get(phase_value, {"dependencies": [], "edit_patterns": [], "expected": []})
    existing = _collect_existing_files(project_root, config["edit_patterns"])
    dependencies = _summarize_dependencies(context, config["dependencies"])

    sections = [
        "=== EXECUTION BRIEF ===",
        "Dependency status:",
        dependencies,
        _format_section(
            "Preferred existing files to inspect or update first:",
            existing,
            empty_text="No existing phase-specific files yet. Create the minimal canonical files only.",
        ),
        _format_section(
            "Likely canonical targets if missing:",
            config["expected"],
            empty_text="No canonical targets inferred.",
        ),
    ]
    return "\n".join(sections) + "\n"
