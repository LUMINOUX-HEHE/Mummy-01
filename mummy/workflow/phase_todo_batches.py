"""Explicit per-phase TODO batch planning for frontend and backend executors."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Sequence


def _dedupe(items: Sequence[str]) -> List[str]:
    seen = set()
    ordered: List[str] = []
    for item in items:
        normalized = str(item).replace("\\", "/")
        if normalized in seen:
            continue
        seen.add(normalized)
        ordered.append(normalized)
    return ordered


def _page_name_to_file(page_name: str) -> str:
    return f"{page_name}.tsx"


def _chunk(items: List[Dict[str, Any]], batch_size: int) -> List[List[Dict[str, Any]]]:
    if not items:
        return []
    return [items[index:index + batch_size] for index in range(0, len(items), batch_size)]


def _to_todo_items(project_root: Path, targets: Sequence[str], reason: str) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    for target in _dedupe(targets):
        action = "EDIT" if (project_root / target).exists() else "CREATE"
        items.append(
            {
                "file_path": target,
                "action": action,
                "reason": reason,
            }
        )
    return items


def _batch_contexts(todo_items: List[Dict[str, Any]], *, batch_size: int, summary: str) -> List[Dict[str, Any]]:
    chunks = _chunk(todo_items, batch_size)
    total = max(1, len(chunks))
    contexts: List[Dict[str, Any]] = []
    if not chunks:
        payload = {"summary": summary, "todo_items": []}
        return [{"current_phase_todo": json.dumps(payload, indent=2), "current_phase_todo_batch": "TODO batch 1/1 containing 0 files"}]
    for index, chunk_items in enumerate(chunks, start=1):
        payload = {
            "summary": f"{summary} Focus only on TODO batch {index}/{total} for this phase.",
            "batch_index": index,
            "batch_count": total,
            "todo_items": chunk_items,
        }
        contexts.append(
            {
                "current_phase_todo": json.dumps(payload, indent=2),
                "current_phase_todo_batch": f"TODO batch {index}/{total} containing {len(chunk_items)} files",
                "todo_items": chunk_items,
            }
        )
    return contexts


def build_frontend_phase_todo_batches(
    project_root: Path,
    frontend_subdir: str,
    phase_value: str,
    context: Dict[str, Any],
    *,
    batch_size: int = 6,
) -> List[Dict[str, Any]]:
    root = frontend_subdir.replace("\\", "/").strip("/")
    req = context.get("frontend_requirements", {}) or {}
    requested_core = req.get("requested_core_pages", ["Home"])
    requested_auth = req.get("requested_auth_pages", ["Login", "Register", "Profile", "ForgotPassword"])

    targets_by_phase = {
        "project_setup": [
            f"{root}/package.json",
            f"{root}/tsconfig.json",
            f"{root}/tsconfig.node.json",
            f"{root}/vite.config.ts",
            f"{root}/index.html",
            f"{root}/src/main.tsx",
            f"{root}/src/App.tsx",
        ],
        "architecture": [
            f"{root}/src/App.tsx",
            f"{root}/src/main.tsx",
            f"{root}/src/router/index.tsx",
            f"{root}/src/pages/index.ts",
            *[f"{root}/src/pages/{_page_name_to_file(page)}" for page in requested_core],
            f"{root}/src/providers/index.ts",
            f"{root}/src/types/index.ts",
        ],
        "ui_components": [
            f"{root}/src/components/ui/Button.tsx",
            f"{root}/src/components/ui/Card.tsx",
            f"{root}/src/components/ui/Input.tsx",
            f"{root}/src/components/ui/Modal.tsx",
            f"{root}/src/components/ui/Alert.tsx",
            f"{root}/src/components/ui/Spinner.tsx",
            f"{root}/src/components/ui/index.ts",
            f"{root}/src/utils/cn.ts",
            f"{root}/src/lib/api.ts",
            f"{root}/src/lib/utils.ts",
        ],
        "layout": [
            f"{root}/src/components/layout/Header.tsx",
            f"{root}/src/components/layout/Sidebar.tsx",
            f"{root}/src/components/layout/Footer.tsx",
            f"{root}/src/components/layout/Layout.tsx",
            f"{root}/src/components/layout/index.ts",
        ],
        "pages_core": [
            *[f"{root}/src/pages/{_page_name_to_file(page)}" for page in requested_core],
            f"{root}/src/pages/index.ts",
            f"{root}/src/router/index.tsx",
        ],
        "pages_auth": [
            *[f"{root}/src/pages/{_page_name_to_file(page)}" for page in requested_auth],
            f"{root}/src/hooks/useAuth.ts",
            f"{root}/src/contexts/AuthContext.tsx",
        ],
        "styling_integration": [
            f"{root}/src/styles/globals.css",
            f"{root}/src/components/ui/theme.ts",
            f"{root}/src/App.tsx",
            ".artifacts/coding/FRONTEND_MANIFEST.json",
        ],
    }

    targets = targets_by_phase.get(phase_value, [])
    todo_items = _to_todo_items(project_root, targets, f"Complete the canonical {phase_value} targets for this phase.")
    summary = f"Canonical frontend targets for phase `{phase_value}`."
    return _batch_contexts(todo_items, batch_size=batch_size, summary=summary)


def _infer_backend_modules_from_context(context: Dict[str, Any]) -> List[str]:
    modules: List[str] = []
    for key in ("models_result", "routes_result", "controllers_result", "services_result"):
        result = context.get(key, {}) or {}
        files = result.get("files", {}) if isinstance(result, dict) else {}
        for path in files.keys():
            normalized = str(path).replace("\\", "/")
            marker = "/src/modules/"
            if marker in normalized:
                remainder = normalized.split(marker, 1)[1]
                module_name = remainder.split("/", 1)[0]
                if module_name:
                    modules.append(module_name)
    return _dedupe(modules)


def build_backend_phase_todo_batches(
    project_root: Path,
    backend_subdir: str,
    phase_value: str,
    context: Dict[str, Any],
    *,
    batch_size: int = 5,
) -> List[Dict[str, Any]]:
    root = backend_subdir.replace("\\", "/").strip("/")
    modules = _infer_backend_modules_from_context(context)
    if not modules:
        modules = ["users"]

    targets_by_phase = {
        "project_setup": [
            f"{root}/package.json",
            f"{root}/tsconfig.json",
            f"{root}/nest-cli.json",
            f"{root}/src/main.ts",
            f"{root}/src/app.module.ts",
        ],
        "database": [
            f"{root}/src/data-source.ts",
            f"{root}/src/database/database.module.ts",
            f"{root}/src/config/database.config.ts",
        ],
        "models": [
            *[f"{root}/src/modules/{module}/entities/{module[:-1] if module.endswith('s') else module}.entity.ts" for module in modules],
            *[f"{root}/src/modules/{module}/dto/create-{module[:-1] if module.endswith('s') else module}.dto.ts" for module in modules],
        ],
        "routes": [
            *[f"{root}/src/modules/{module}/{module}.controller.ts" for module in modules],
        ],
        "controllers": [
            *[f"{root}/src/modules/{module}/{module}.controller.ts" for module in modules],
            *[f"{root}/src/modules/{module}/{module}.module.ts" for module in modules],
        ],
        "services": [
            *[f"{root}/src/modules/{module}/{module}.service.ts" for module in modules],
        ],
        "middleware": [
            f"{root}/src/common/guards/auth.guard.ts",
            f"{root}/src/common/interceptors/logging.interceptor.ts",
            f"{root}/src/common/filters/http-exception.filter.ts",
        ],
        "security": [
            f"{root}/src/auth/auth.module.ts",
            f"{root}/src/auth/auth.service.ts",
            f"{root}/src/auth/strategies/jwt.strategy.ts",
            f"{root}/src/auth/guards/roles.guard.ts",
        ],
        "integration": [
            ".artifacts/coding/API_CONTRACT.json",
            ".artifacts/coding/FRONTEND_API_INTEGRATION.json",
            ".artifacts/coding/BACKEND_MANIFEST.json",
            "frontend/src/lib/api-client.ts",
            "frontend/src/hooks/useAuth.ts",
            "frontend/src/hooks/useApi.ts",
            "shared-types/src/index.ts",
        ],
    }

    targets = targets_by_phase.get(phase_value, [])
    todo_items = _to_todo_items(project_root, targets, f"Complete the canonical {phase_value} targets for this phase.")
    summary = f"Canonical backend targets for phase `{phase_value}`."
    return _batch_contexts(todo_items, batch_size=batch_size, summary=summary)
