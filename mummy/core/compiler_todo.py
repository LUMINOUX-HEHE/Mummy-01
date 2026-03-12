"""Explicit TODO inventory for the AppSpec compiler migration."""

from __future__ import annotations

from typing import Any, Dict, List


APP_COMPILER_TODO_ITEMS: List[Dict[str, Any]] = [
    {"id": 1, "title": "Natural language to DSL to code", "status": "implemented_foundation"},
    {"id": 2, "title": "DSL as the only legal generation source", "status": "implemented_foundation"},
    {"id": 3, "title": "Product compiler pipeline", "status": "implemented_foundation"},
    {"id": 4, "title": "Finite certified feature universe", "status": "implemented_foundation"},
    {"id": 5, "title": "Signed versioned module packs", "status": "implemented_foundation"},
    {"id": 6, "title": "Formal compatibility rules", "status": "implemented_foundation"},
    {"id": 7, "title": "Hard fail on unsupported combinations", "status": "implemented_foundation"},
    {"id": 8, "title": "Formal policy verification", "status": "implemented_foundation"},
    {"id": 9, "title": "Schema AST model alignment", "status": "implemented_foundation"},
    {"id": 10, "title": "Deterministic UI composition", "status": "implemented_foundation"},
    {"id": 11, "title": "Generated tests per feature pack", "status": "implemented_foundation"},
    {"id": 12, "title": "Certification pipeline", "status": "implemented_foundation"},
    {"id": 13, "title": "Golden reference app fixtures", "status": "implemented_foundation"},
    {"id": 14, "title": "Remove LLM freedom from critical paths", "status": "implemented_foundation"},
    {"id": 15, "title": "Human approval gate on AppSpec", "status": "implemented_foundation"},
]


def build_app_compiler_todo() -> Dict[str, Any]:
    return {
        "program": "appspec_compiler_guarantee",
        "items": APP_COMPILER_TODO_ITEMS,
        "summary": {
            "total": len(APP_COMPILER_TODO_ITEMS),
            "implemented_foundation": len(APP_COMPILER_TODO_ITEMS),
        },
    }


def summarize_app_compiler_todo(todo: Dict[str, Any]) -> str:
    lines = ["# App Compiler TODO", ""]
    for item in todo.get("items", []):
        lines.append(f"- [{item.get('status')}] {item.get('id')}. {item.get('title')}")
    return "\n".join(lines) + "\n"
