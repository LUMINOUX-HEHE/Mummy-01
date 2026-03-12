"""Compiler planning for AppSpec to certified module graph."""

from __future__ import annotations

from typing import Any, Dict, List


FRONTEND_LAYOUT_RECIPES = {
    "dashboard": ["AppShell", "StatsGrid", "ChartPanel", "CommandBar"],
    "projects": ["AppShell", "KanbanBoard", "TimelineChart", "TemplateGallery"],
    "tasks": ["AppShell", "RichTextEditor", "DependencyGraph", "CommentsPane"],
    "chat": ["AppShell", "ChannelRail", "MessageList", "PresencePanel"],
    "admin": ["AppShell", "AuditTable", "BillingPanel", "SettingsDrawer"],
}


def _frontend_recipe(route: str, primitives: List[str]) -> Dict[str, Any]:
    route_lower = route.lower()
    recipe_key = next((key for key in FRONTEND_LAYOUT_RECIPES if key in route_lower), "dashboard")
    return {
        "route": route,
        "layout": "app_shell",
        "recipe": recipe_key,
        "primitives": list(dict.fromkeys(FRONTEND_LAYOUT_RECIPES[recipe_key] + list(primitives))),
    }


def compile_app_spec(
    app_spec: Dict[str, Any],
    module_plan: Dict[str, Any],
    compatibility_solution: Dict[str, Any],
) -> Dict[str, Any]:
    """Build a deterministic compiler plan from the AppSpec."""
    if not compatibility_solution.get("passed"):
        return {
            "passed": False,
            "mode": "appspec_compiler",
            "errors": list(compatibility_solution.get("errors", [])),
            "summary": {"compiled_units": 0},
        }

    backend_units: List[Dict[str, Any]] = []
    frontend_units: List[Dict[str, Any]] = []
    test_matrix: List[Dict[str, Any]] = []

    for domain_key in app_spec.get("required_domains", []):
        domain_entities = [entity["name"] for entity in app_spec.get("entities", []) if entity.get("domain") == domain_key]
        backend_units.append(
            {
                "domain": domain_key,
                "entities": domain_entities,
                "workflow": next(
                    (workflow for workflow in app_spec.get("workflows", []) if workflow.get("domain") == domain_key),
                    {},
                ),
                "pack_binding": next(
                    (binding for binding in module_plan.get("pack_bindings", []) if binding.get("name") == domain_key),
                    {},
                ),
            }
        )
        test_matrix.append(
            {
                "domain": domain_key,
                "tests": [
                    binding_test
                    for binding in module_plan.get("pack_bindings", [])
                    if binding.get("name") == domain_key
                    for binding_test in module_plan.get("selected_packs", {})
                    .get(binding.get("pack_id", ""), {})
                    .get("tests", [])
                ],
            }
        )

    for ui_module in app_spec.get("ui_modules", []):
        frontend_units.append(
            {
                "name": ui_module.get("name"),
                "domain": ui_module.get("domain"),
                "composition": _frontend_recipe(
                    route=str(ui_module.get("route", "")),
                    primitives=list(ui_module.get("primitives", [])),
                ),
            }
        )

    ops_units = [
        {
            "target": target.get("name"),
            "runtime": target.get("runtime"),
            "enabled": target.get("enabled"),
        }
        for target in app_spec.get("deployment_targets", [])
    ]

    golden_fixtures = sorted(
        {
            fixture_id
            for pack_id in compatibility_solution.get("ordered_packs", [])
            for fixture_id in module_plan.get("selected_packs", {}).get(pack_id, {}).get("golden_fixtures", [])
        }
    )

    return {
        "passed": True,
        "mode": "appspec_compiler",
        "source_of_truth": "planning/APPSPEC.json",
        "ordered_packs": list(compatibility_solution.get("ordered_packs", [])),
        "critical_code_paths": list(app_spec.get("critical_code_paths", [])),
        "allowed_ai_zones": list(app_spec.get("allowed_ai_zones", [])),
        "llm_restrictions": {
            "forbidden_invention_zones": list(app_spec.get("critical_code_paths", [])),
            "allowed_ai_zones": list(app_spec.get("allowed_ai_zones", [])),
            "compile_only_from_appspec": True,
        },
        "backend_units": backend_units,
        "frontend_units": frontend_units,
        "ops_units": ops_units,
        "test_matrix": test_matrix,
        "golden_fixtures": golden_fixtures,
        "compile_stages": [
            "parse_appspec",
            "validate_appspec",
            "solve_compatibility",
            "emit_backend_units",
            "emit_frontend_units",
            "emit_ops_units",
            "run_certification_pipeline",
        ],
        "summary": {
            "compiled_units": len(backend_units) + len(frontend_units) + len(ops_units),
            "backend_units": len(backend_units),
            "frontend_units": len(frontend_units),
            "ops_units": len(ops_units),
        },
    }


def summarize_compiler_plan(compiler_plan: Dict[str, Any]) -> str:
    """Render a compact summary for the compiler plan."""
    lines = [
        "# Compiler Plan",
        "",
        f"- Passed: `{compiler_plan.get('passed', False)}`",
        f"- Mode: `{compiler_plan.get('mode', 'unknown')}`",
        f"- Compiled units: {compiler_plan.get('summary', {}).get('compiled_units', 0)}",
        f"- Ordered packs: {', '.join(compiler_plan.get('ordered_packs', [])) or 'none'}",
        "",
        "## Compile Stages",
    ]
    for stage_name in compiler_plan.get("compile_stages", []):
        lines.append(f"- `{stage_name}`")
    lines.extend(["", "## Critical Code Paths"])
    for item in compiler_plan.get("critical_code_paths", []):
        lines.append(f"- `{item}`")
    return "\n".join(lines) + "\n"
