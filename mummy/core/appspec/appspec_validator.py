"""Validation for the canonical AppSpec."""

from __future__ import annotations

from typing import Any, Dict, List, Set, Tuple


REQUIRED_TOP_LEVEL_FIELDS = {
    "schema_version",
    "compilation_mode",
    "project_profile",
    "required_domains",
    "unsupported_subsystems",
    "entities",
    "workflows",
    "permissions",
    "integrations",
    "ui_modules",
    "deployment_targets",
    "contract_artifacts",
}


def _dedupe_key(permission: Dict[str, Any]) -> Tuple[str, str, str, str]:
    return (
        str(permission.get("role", "")),
        str(permission.get("resource", "")),
        str(permission.get("action", "")),
        str(permission.get("scope", "")),
    )


def validate_app_spec(app_spec: Dict[str, Any]) -> Dict[str, Any]:
    """Validate shape, required sections, and a few enterprise invariants."""
    errors: List[str] = []
    warnings: List[str] = []

    for field_name in sorted(REQUIRED_TOP_LEVEL_FIELDS):
        if field_name not in app_spec:
            errors.append(f"missing required field: {field_name}")

    if not app_spec.get("required_domains"):
        errors.append("required_domains must not be empty")
    if app_spec.get("unsupported_subsystems"):
        errors.append(
            "unsupported requested subsystems: "
            + ", ".join(sorted(str(item) for item in app_spec.get("unsupported_subsystems", [])))
        )
    if not app_spec.get("entities"):
        warnings.append("entities list is empty")
    if not app_spec.get("permissions"):
        errors.append("permissions list must not be empty")
    if not app_spec.get("ui_modules"):
        warnings.append("ui_modules list is empty")

    seen_permissions: Set[Tuple[str, str, str, str]] = set()
    for permission in app_spec.get("permissions", []):
        permission_key = _dedupe_key(permission)
        if permission_key in seen_permissions:
            warnings.append(
                "duplicate permission rule: "
                f"{permission_key[0]}::{permission_key[1]}::{permission_key[2]}::{permission_key[3]}"
            )
        seen_permissions.add(permission_key)

    if "org_rbac" in app_spec.get("required_domains", []) and not any(
        permission.get("scope") == "tenant" for permission in app_spec.get("permissions", [])
    ):
        errors.append("tenant-scoped permissions required for org_rbac domain")

    integration_names = {integration.get("name") for integration in app_spec.get("integrations", [])}
    contract_artifacts = []
    for artifact in app_spec.get("contract_artifacts", []):
        if isinstance(artifact, dict):
            contract_artifacts.append(str(artifact.get("path", "")))
        else:
            contract_artifacts.append(str(artifact))
    if "graphql" in integration_names and "GRAPHQL_SCHEMA.graphql" not in "".join(contract_artifacts):
        errors.append("graphql integration requires GRAPHQL schema artifact")
    if "openapi" not in integration_names:
        warnings.append("openapi integration missing from AppSpec")
    if "stripe" in integration_names and "admin_billing" not in app_spec.get("required_domains", []):
        errors.append("stripe integration requires admin_billing domain")
    if "webrtc" in integration_names and "communication_realtime" not in app_spec.get("required_domains", []):
        errors.append("webrtc integration requires communication_realtime domain")

    routes = [str(module.get("route", "")) for module in app_spec.get("ui_modules", [])]
    if len(routes) != len(set(routes)):
        errors.append("ui_modules contain duplicate routes")

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "summary": {
            "domain_count": len(app_spec.get("required_domains", [])),
            "entity_count": len(app_spec.get("entities", [])),
            "integration_count": len(app_spec.get("integrations", [])),
        },
    }
