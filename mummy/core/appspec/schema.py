"""Canonical AppSpec schema and derivation helpers."""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List


@dataclass
class EntitySpec:
    name: str
    domain: str
    fields: List[str] = field(default_factory=list)


@dataclass
class WorkflowSpec:
    name: str
    domain: str
    states: List[str]
    transitions: List[Dict[str, str]]


@dataclass
class PermissionRule:
    role: str
    resource: str
    action: str
    scope: str


@dataclass
class IntegrationSpec:
    name: str
    category: str
    required: bool


@dataclass
class UiModuleSpec:
    name: str
    route: str
    domain: str
    layout: str
    primitives: List[str] = field(default_factory=list)


@dataclass
class ReportSpec:
    name: str
    format: str
    domain: str


@dataclass
class DeploymentTargetSpec:
    name: str
    enabled: bool
    runtime: str


@dataclass
class AppSpec:
    schema_version: str
    compilation_mode: str
    project_profile: str
    prompt_digest: str
    required_domains: List[str]
    requested_subsystems: List[str]
    unsupported_subsystems: List[str]
    entities: List[EntitySpec]
    workflows: List[WorkflowSpec]
    permissions: List[PermissionRule]
    integrations: List[IntegrationSpec]
    ui_modules: List[UiModuleSpec]
    reports: List[ReportSpec]
    deployment_targets: List[DeploymentTargetSpec]
    contract_artifacts: List[str]
    critical_code_paths: List[str]
    allowed_ai_zones: List[str]
    recommended_templates: Dict[str, Any]
    source_artifacts: Dict[str, str]


DEFAULT_ROLE_MATRIX = {
    "auth_identity": ["platform_admin", "org_owner", "member"],
    "org_rbac": ["platform_admin", "org_owner", "project_admin", "viewer"],
    "projects_workflows": ["org_owner", "project_admin", "project_manager", "member", "viewer"],
    "tasks_execution": ["project_admin", "project_manager", "member", "viewer"],
    "communication_realtime": ["project_admin", "member"],
    "notifications_integrations": ["platform_admin", "org_owner", "member"],
    "analytics_reporting": ["platform_admin", "org_owner", "project_manager"],
    "admin_billing": ["platform_admin", "billing_admin"],
    "experience_accessibility": ["platform_admin", "member", "viewer"],
}


WORKFLOW_STATE_LIBRARY = {
    "projects_workflows": ["draft", "planned", "active", "paused", "archived"],
    "tasks_execution": ["backlog", "todo", "in_progress", "blocked", "done"],
    "admin_billing": ["trial", "active", "past_due", "canceled"],
    "communication_realtime": ["idle", "connected", "streaming", "ended"],
}


UI_PRIMITIVE_LIBRARY = {
    "dashboard": ["AppShell", "StatsGrid", "ChartPanel", "DataTable"],
    "projects": ["AppShell", "KanbanBoard", "TimelineChart", "FiltersBar"],
    "tasks": ["AppShell", "RichTextEditor", "DependencyGraph", "CommentsPane"],
    "chat": ["AppShell", "ChannelRail", "MessageList", "Composer"],
    "admin": ["AppShell", "AuditTable", "BillingPanel", "SettingsDrawer"],
    "analytics": ["AppShell", "ReportBuilder", "ExportMenu", "ChartPanel"],
}


def _prompt_digest(prompt: str) -> str:
    return hashlib.sha256((prompt or "").encode("utf-8")).hexdigest()[:16]


def _build_entities(feature_manifest: Dict[str, Any]) -> List[EntitySpec]:
    entities: List[EntitySpec] = []
    for domain_key in feature_manifest.get("required_domains", []):
        domain = feature_manifest.get("domains", {}).get(domain_key, {})
        for entity_name in domain.get("required_entities", []):
            entities.append(
                EntitySpec(
                    name=str(entity_name),
                    domain=domain_key,
                    fields=["id", "createdAt", "updatedAt"],
                )
            )
    return entities


def _workflow_transitions(states: List[str]) -> List[Dict[str, str]]:
    transitions: List[Dict[str, str]] = []
    for index in range(len(states) - 1):
        transitions.append({"from": states[index], "to": states[index + 1]})
    return transitions


def _build_workflows(feature_manifest: Dict[str, Any]) -> List[WorkflowSpec]:
    workflows: List[WorkflowSpec] = []
    for domain_key in feature_manifest.get("required_domains", []):
        states = WORKFLOW_STATE_LIBRARY.get(domain_key, ["planned", "generated", "validated", "certified"])
        workflows.append(
            WorkflowSpec(
                name=f"{domain_key}_workflow",
                domain=domain_key,
                states=states,
                transitions=_workflow_transitions(states),
            )
        )
    return workflows


def _build_permissions(feature_manifest: Dict[str, Any]) -> List[PermissionRule]:
    permissions: List[PermissionRule] = []
    for domain_key in feature_manifest.get("required_domains", []):
        domain = feature_manifest.get("domains", {}).get(domain_key, {})
        resources = domain.get("required_entities") or [domain_key]
        for role in DEFAULT_ROLE_MATRIX.get(domain_key, ["platform_admin", "member"]):
            for resource in resources[:4]:
                permissions.append(
                    PermissionRule(
                        role=role,
                        resource=str(resource),
                        action="manage" if "admin" in role or "owner" in role else "read",
                        scope="tenant" if domain_key in {"auth_identity", "org_rbac", "admin_billing"} else "project",
                    )
                )
    return permissions


def _build_integrations(generation_contract: Dict[str, Any]) -> List[IntegrationSpec]:
    adapter_plan = generation_contract.get("adapter_plan", {}).get("adapters", {})
    integrations: List[IntegrationSpec] = []
    for adapter_name, adapter_spec in sorted(adapter_plan.items()):
        integrations.append(
            IntegrationSpec(
                name=adapter_name,
                category=str(adapter_spec.get("category", "adapter")),
                required=bool(adapter_spec.get("required", True)),
            )
        )
    return integrations


def _build_contract_artifacts(generation_contract: Dict[str, Any]) -> List[str]:
    artifacts: List[str] = []
    for artifact in generation_contract.get("contract_artifacts", []):
        if isinstance(artifact, dict):
            artifacts.append(str(artifact.get("path", "")))
        else:
            artifacts.append(str(artifact))
    return [artifact for artifact in artifacts if artifact]


def _build_ui_modules(feature_manifest: Dict[str, Any]) -> List[UiModuleSpec]:
    modules: List[UiModuleSpec] = []
    for domain_key in feature_manifest.get("required_domains", []):
        domain = feature_manifest.get("domains", {}).get(domain_key, {})
        for route in domain.get("required_ui_routes", []):
            layout_key = next(
                (candidate for candidate in UI_PRIMITIVE_LIBRARY if candidate in str(route).lower()),
                "dashboard",
            )
            modules.append(
                UiModuleSpec(
                    name=str(route).strip("/").replace("/", "_") or domain_key,
                    route=str(route),
                    domain=domain_key,
                    layout="app_shell",
                    primitives=list(UI_PRIMITIVE_LIBRARY.get(layout_key, ["AppShell", "DataTable"])),
                )
            )
    return modules


def _build_reports(feature_manifest: Dict[str, Any]) -> List[ReportSpec]:
    reports: List[ReportSpec] = []
    if "analytics_reporting" in feature_manifest.get("required_domains", []):
        reports.extend(
            [
                ReportSpec(name="team_performance", format="csv", domain="analytics_reporting"),
                ReportSpec(name="project_velocity", format="pdf", domain="analytics_reporting"),
            ]
        )
    return reports


def _build_deployment_targets(project_scope: Dict[str, Any]) -> List[DeploymentTargetSpec]:
    tech_stack = project_scope.get("tech_stack", {})
    return [
        DeploymentTargetSpec(name="docker", enabled=True, runtime="containers"),
        DeploymentTargetSpec(name="ci_cd", enabled=True, runtime="pipeline"),
        DeploymentTargetSpec(name=str(tech_stack.get("storage") or "local"), enabled=True, runtime="storage"),
        DeploymentTargetSpec(name=str(tech_stack.get("database") or "sqlite"), enabled=True, runtime="database"),
    ]


def build_app_spec(
    *,
    user_prompt: str,
    project_scope: Dict[str, Any],
    feature_manifest: Dict[str, Any],
    generation_contract: Dict[str, Any],
    adapter_plan: Dict[str, Any],
    recommended_templates: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Build the canonical AppSpec consumed by the compiler pipeline."""
    app_spec = AppSpec(
        schema_version="1.0",
        compilation_mode="appspec_compiler",
        project_profile=str(project_scope.get("project_profile", "solo")),
        prompt_digest=_prompt_digest(user_prompt),
        required_domains=list(feature_manifest.get("required_domains", [])),
        requested_subsystems=list(feature_manifest.get("requested_subsystems", [])),
        unsupported_subsystems=list(adapter_plan.get("unsupported_subsystems", [])),
        entities=_build_entities(feature_manifest),
        workflows=_build_workflows(feature_manifest),
        permissions=_build_permissions(feature_manifest),
        integrations=_build_integrations(generation_contract),
        ui_modules=_build_ui_modules(feature_manifest),
        reports=_build_reports(feature_manifest),
        deployment_targets=_build_deployment_targets(project_scope),
        contract_artifacts=_build_contract_artifacts(generation_contract),
        critical_code_paths=[
            domain_key
            for domain_key in feature_manifest.get("required_domains", [])
            if domain_key in {"auth_identity", "org_rbac", "admin_billing", "communication_realtime"}
        ],
        allowed_ai_zones=[
            "copywriting",
            "screen_text",
            "report_descriptions",
            "non_critical_ui_polish",
            "empty_state_content",
        ],
        recommended_templates=dict(recommended_templates or project_scope.get("recommended_templates", {})),
        source_artifacts={
            "feature_manifest": "planning/DOMAIN_FEATURE_MANIFEST.json",
            "generation_contract": "planning/GENERATION_CONTRACT.json",
            "adapter_plan": "planning/ADAPTER_PLAN.json",
            "project_profile": "planning/PROJECT_PROFILE.json",
            "contract_validation": "contracts/CONTRACT_VALIDATION.json",
        },
    )
    payload = asdict(app_spec)
    payload["adapter_plan"] = adapter_plan
    return payload


def summarize_app_spec(app_spec: Dict[str, Any]) -> str:
    """Render a compact markdown summary for the AppSpec artifact."""
    lines = [
        "# AppSpec",
        "",
        f"- Profile: `{app_spec.get('project_profile', 'unknown')}`",
        f"- Domains: {', '.join(app_spec.get('required_domains', [])) or 'none'}",
        f"- Requested subsystems: {', '.join(app_spec.get('requested_subsystems', [])) or 'none'}",
        f"- Unsupported subsystems: {', '.join(app_spec.get('unsupported_subsystems', [])) or 'none'}",
        f"- Entities: {len(app_spec.get('entities', []))}",
        f"- Workflows: {len(app_spec.get('workflows', []))}",
        f"- Permissions: {len(app_spec.get('permissions', []))}",
        f"- Integrations: {len(app_spec.get('integrations', []))}",
        f"- UI modules: {len(app_spec.get('ui_modules', []))}",
        "",
        "## Critical Code Paths",
    ]
    for item in app_spec.get("critical_code_paths", []):
        lines.append(f"- `{item}`")
    lines.extend(["", "## Allowed AI Zones"])
    for item in app_spec.get("allowed_ai_zones", []):
        lines.append(f"- `{item}`")
    return "\n".join(lines) + "\n"
