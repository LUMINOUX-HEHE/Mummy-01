"""
Enterprise feature inventory and phase-focus helpers.

This module turns large product prompts into a machine-readable feature matrix
that the workflow can pass to TODO generation, coding phases, and validation.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any, Dict, List

from .domain_contracts import (
    DOMAIN_PHASE_DEPENDENCIES,
    DOMAIN_PHASE_ORDER,
    ENTERPRISE_DOMAIN_SPECS as CANONICAL_ENTERPRISE_DOMAIN_SPECS,
    build_adapter_plan,
    build_domain_feature_manifest,
    build_domain_phase_plan,
    build_generation_contract,
    detect_requested_subsystems,
)


ENTERPRISE_DOMAIN_SPECS: Dict[str, Dict[str, Any]] = deepcopy(CANONICAL_ENTERPRISE_DOMAIN_SPECS)

ENTERPRISE_CAPABILITY_CATALOG: List[Dict[str, Any]] = [
    {
        "key": "multi_tenant_rbac",
        "name": "Multi-tenant Organizations and RBAC",
        "keywords": ["multi-tenant", "organization", "organizations", "teams", "rbac", "role-based access control"],
        "domains": ["platform_foundation", "org_rbac"],
        "support_level": "ready",
    },
    {
        "key": "oauth_authentication",
        "name": "OAuth2 Authentication",
        "keywords": ["oauth", "oauth2", "google", "github", "microsoft"],
        "domains": ["auth_identity"],
        "support_level": "ready",
    },
    {
        "key": "sso_authentication",
        "name": "Enterprise SSO",
        "keywords": ["sso", "single sign-on", "saml", "oidc", "okta", "azure ad", "entra id"],
        "domains": ["auth_identity"],
        "support_level": "ready",
    },
    {
        "key": "user_profiles_and_recovery",
        "name": "User Profiles, Avatars, Verification, Reset",
        "keywords": ["avatar", "profile", "preferences", "email verification", "password reset", "forgot password"],
        "domains": ["auth_identity", "experience_accessibility"],
        "support_level": "ready",
    },
    {
        "key": "project_workflows",
        "name": "Projects, Workflows, Boards, Gantt, Sprints",
        "keywords": ["project", "workflow", "kanban", "drag-and-drop", "gantt", "milestone", "sprint"],
        "domains": ["projects_workflows"],
        "support_level": "ready",
    },
    {
        "key": "project_templates_and_import_export",
        "name": "Templates, Archives, Import/Export",
        "keywords": ["project templates", "template", "archive", "import/export", "import", "export"],
        "domains": ["projects_workflows"],
        "support_level": "ready",
    },
    {
        "key": "task_execution_suite",
        "name": "Tasks, Subtasks, Dependencies, Labels",
        "keywords": ["task", "subtask", "dependency", "priority", "due date", "labels", "custom fields"],
        "domains": ["tasks_execution"],
        "support_level": "ready",
    },
    {
        "key": "task_comments_and_attachments",
        "name": "Comments, Mentions, Threads, Attachments",
        "keywords": ["comments", "@mentions", "thread replies", "attachments", "preview support"],
        "domains": ["tasks_execution"],
        "support_level": "ready",
    },
    {
        "key": "time_tracking",
        "name": "Time Tracking",
        "keywords": ["time tracking", "timers", "manual entry"],
        "domains": ["tasks_execution"],
        "support_level": "ready",
    },
    {
        "key": "analytics_dashboards",
        "name": "Dashboards and Team Analytics",
        "keywords": ["dashboard", "burndown", "burnup", "velocity", "workload", "team performance"],
        "domains": ["analytics_reporting"],
        "support_level": "ready",
    },
    {
        "key": "report_builder_exports",
        "name": "Custom Reports and PDF/CSV Export",
        "keywords": ["report builder", "reports", "pdf", "csv"],
        "domains": ["analytics_reporting"],
        "support_level": "ready",
    },
    {
        "key": "realtime_chat",
        "name": "Realtime Chat and Channels",
        "keywords": ["real-time chat", "realtime chat", "websocket", "channels", "direct messages"],
        "domains": ["communication_realtime"],
        "support_level": "ready",
    },
    {
        "key": "chat_presence_experience",
        "name": "Typing, Receipts, Search, Pinning",
        "keywords": ["typing indicators", "read receipts", "message search", "pinning", "pinned messages"],
        "domains": ["communication_realtime"],
        "support_level": "ready",
    },
    {
        "key": "voice_video_calls",
        "name": "Voice and Video Calling",
        "keywords": ["voice", "video", "webrtc", "call integration"],
        "domains": ["communication_realtime"],
        "support_level": "ready",
    },
    {
        "key": "notification_delivery",
        "name": "Notification Center and Digests",
        "keywords": ["notification center", "email notifications", "digest", "notification preferences"],
        "domains": ["notifications_integrations"],
        "support_level": "ready",
    },
    {
        "key": "push_notifications",
        "name": "Web and Mobile Push Notifications",
        "keywords": ["push notifications", "mobile notifications", "web push"],
        "domains": ["notifications_integrations"],
        "support_level": "ready",
    },
    {
        "key": "native_mobile_app_shell",
        "name": "Native Mobile App Delivery",
        "keywords": ["native mobile", "ios app", "android app", "react native"],
        "domains": ["experience_accessibility"],
        "support_level": "unsupported",
    },
    {
        "key": "slack_teams_integrations",
        "name": "Slack and Teams Integrations",
        "keywords": ["slack", "teams", "webhook integration"],
        "domains": ["notifications_integrations"],
        "support_level": "ready",
    },
    {
        "key": "admin_operations",
        "name": "Admin Panel, Audit, Billing, API Keys",
        "keywords": ["admin panel", "bulk actions", "audit logs", "system health", "billing", "subscription", "api key"],
        "domains": ["admin_billing"],
        "support_level": "ready",
    },
    {
        "key": "enterprise_ui_accessibility",
        "name": "Responsive UI, Theming, Accessibility, i18n",
        "keywords": ["responsive", "mobile-first", "dark/light mode", "themes", "branding", "keyboard shortcuts", "wcag", "i18n"],
        "domains": ["experience_accessibility"],
        "support_level": "ready",
    },
    {
        "key": "api_contracts",
        "name": "OpenAPI and GraphQL",
        "keywords": ["openapi", "swagger", "graphql"],
        "domains": ["platform_foundation"],
        "support_level": "ready",
    },
    {
        "key": "rate_limiting",
        "name": "Rate Limiting and Throttling",
        "keywords": ["rate limiting", "request throttling", "throttling"],
        "domains": ["platform_foundation"],
        "support_level": "ready",
    },
    {
        "key": "background_jobs",
        "name": "Background Job Processing",
        "keywords": ["background job", "job processing", "worker queue"],
        "domains": ["platform_foundation"],
        "support_level": "ready",
    },
    {
        "key": "storage_and_caching",
        "name": "Storage, Redis, Elasticsearch",
        "keywords": ["s3", "gcs", "redis", "elasticsearch", "full-text search", "caching layer"],
        "domains": ["platform_foundation", "analytics_reporting", "tasks_execution"],
        "support_level": "ready",
    },
    {
        "key": "delivery_pipeline",
        "name": "CI/CD and Docker",
        "keywords": ["ci/cd", "docker", "containerization"],
        "domains": ["platform_foundation"],
        "support_level": "ready",
    },
    {
        "key": "comprehensive_test_coverage",
        "name": "Comprehensive Unit, Integration, E2E Coverage",
        "keywords": ["comprehensive test coverage", "unit", "integration", "e2e"],
        "domains": ["platform_foundation"],
        "support_level": "ready",
    },
]
_LEGACY_ENTERPRISE_DOMAIN_SPECS: Dict[str, Dict[str, Any]] = {
    "platform_foundation": {
        "name": "Platform Foundation",
        "priority": "critical",
        "keywords": [
            "multi-tenant",
            "tenant",
            "restful api",
            "graphql",
            "openapi",
            "docker",
            "ci/cd",
            "redis",
            "elasticsearch",
            "background job",
            "caching",
        ],
        "backend_indicators": [
            "config",
            "database",
            "data-source",
            "dockerfile",
            "openapi",
            "graphql",
            "health",
            "queue",
            "redis",
            "elastic",
        ],
        "frontend_indicators": [
            "app.tsx",
            "main.tsx",
            "router",
            "provider",
            "theme",
            "layout",
        ],
    },
    "auth_identity": {
        "name": "Auth & Identity",
        "priority": "critical",
        "keywords": [
            "oauth",
            "oauth2",
            "google",
            "github",
            "microsoft",
            "sso",
            "authentication",
            "authorization",
            "email verification",
            "password reset",
            "avatar",
            "profile",
        ],
        "backend_indicators": [
            "auth",
            "oauth",
            "jwt",
            "passport",
            "session",
            "profile",
            "user",
            "verify",
            "password",
        ],
        "frontend_indicators": [
            "login",
            "register",
            "forgot",
            "profile",
            "auth",
            "avatar",
        ],
    },
    "org_rbac": {
        "name": "Organizations, Teams & RBAC",
        "priority": "critical",
        "keywords": [
            "organization",
            "organizations",
            "team",
            "teams",
            "rbac",
            "role-based",
            "permission",
            "permissions",
            "role",
            "roles",
        ],
        "backend_indicators": [
            "organization",
            "team",
            "membership",
            "role",
            "permission",
            "rbac",
            "guard",
        ],
        "frontend_indicators": [
            "organization",
            "team",
            "member",
            "role",
            "permission",
            "workspace",
        ],
    },
    "projects_workflows": {
        "name": "Projects & Workflows",
        "priority": "critical",
        "keywords": [
            "project",
            "projects",
            "workflow",
            "kanban",
            "gantt",
            "milestone",
            "sprint",
            "template",
            "archive",
            "import/export",
        ],
        "backend_indicators": [
            "project",
            "workflow",
            "board",
            "gantt",
            "milestone",
            "sprint",
            "template",
            "archive",
        ],
        "frontend_indicators": [
            "project",
            "board",
            "kanban",
            "gantt",
            "milestone",
            "sprint",
            "template",
        ],
    },
    "tasks_execution": {
        "name": "Tasks, Comments & Time Tracking",
        "priority": "critical",
        "keywords": [
            "task",
            "tasks",
            "subtask",
            "dependency",
            "dependencies",
            "priority",
            "due date",
            "reminder",
            "time tracking",
            "timer",
            "comment",
            "@mention",
            "attachment",
            "custom field",
            "label",
        ],
        "backend_indicators": [
            "task",
            "subtask",
            "comment",
            "attachment",
            "time",
            "timer",
            "dependency",
            "label",
            "custom-field",
        ],
        "frontend_indicators": [
            "task",
            "subtask",
            "comment",
            "attachment",
            "time",
            "editor",
            "mention",
            "label",
        ],
    },
    "communication_realtime": {
        "name": "Communication & Realtime",
        "priority": "high",
        "keywords": [
            "chat",
            "websocket",
            "channel",
            "direct message",
            "typing indicator",
            "read receipt",
            "voice",
            "video",
            "webrtc",
            "message search",
            "pinning",
        ],
        "backend_indicators": [
            "chat",
            "message",
            "channel",
            "socket",
            "gateway",
            "websocket",
            "presence",
            "webrtc",
        ],
        "frontend_indicators": [
            "chat",
            "message",
            "channel",
            "socket",
            "presence",
            "call",
            "video",
        ],
    },
    "notifications_integrations": {
        "name": "Notifications & Integrations",
        "priority": "high",
        "keywords": [
            "notification",
            "notifications",
            "digest",
            "push",
            "slack",
            "teams webhook",
            "webhook",
            "email notification",
        ],
        "backend_indicators": [
            "notification",
            "email",
            "push",
            "webhook",
            "slack",
            "teams",
            "digest",
        ],
        "frontend_indicators": [
            "notification",
            "inbox",
            "digest",
            "preference",
            "push",
        ],
    },
    "analytics_reporting": {
        "name": "Analytics & Reporting",
        "priority": "high",
        "keywords": [
            "analytics",
            "dashboard",
            "burndown",
            "burnup",
            "velocity",
            "workload",
            "report builder",
            "pdf",
            "csv",
            "exportable reports",
        ],
        "backend_indicators": [
            "analytics",
            "report",
            "metric",
            "export",
            "burndown",
            "velocity",
            "workload",
            "pdf",
            "csv",
        ],
        "frontend_indicators": [
            "analytics",
            "chart",
            "report",
            "dashboard",
            "burndown",
            "velocity",
            "workload",
        ],
    },
    "admin_billing": {
        "name": "Admin, Billing & API Keys",
        "priority": "high",
        "keywords": [
            "admin panel",
            "audit log",
            "system health",
            "billing",
            "subscription",
            "stripe",
            "api key",
            "bulk actions",
        ],
        "backend_indicators": [
            "admin",
            "audit",
            "billing",
            "stripe",
            "subscription",
            "invoice",
            "api-key",
            "health",
        ],
        "frontend_indicators": [
            "admin",
            "billing",
            "subscription",
            "audit",
            "api-key",
            "health",
            "settings",
        ],
    },
    "experience_accessibility": {
        "name": "UX, Accessibility & Internationalization",
        "priority": "high",
        "keywords": [
            "responsive",
            "mobile-first",
            "dark/light mode",
            "theme",
            "accessibility",
            "wcag",
            "internationalization",
            "i18n",
            "keyboard shortcuts",
            "branding",
        ],
        "backend_indicators": [
            "theme",
            "branding",
            "locale",
            "preference",
        ],
        "frontend_indicators": [
            "theme",
            "dark",
            "light",
            "i18n",
            "locale",
            "shortcut",
            "accessibility",
            "responsive",
        ],
    },
}


BACKEND_PHASE_DOMAIN_FOCUS: Dict[str, List[str]] = {
    "project_setup": ["platform_foundation"],
    "database": [
        "platform_foundation",
        "auth_identity",
        "org_rbac",
        "projects_workflows",
        "tasks_execution",
        "communication_realtime",
        "notifications_integrations",
        "analytics_reporting",
        "admin_billing",
    ],
    "models": [
        "auth_identity",
        "org_rbac",
        "projects_workflows",
        "tasks_execution",
        "communication_realtime",
        "notifications_integrations",
        "analytics_reporting",
        "admin_billing",
    ],
    "routes": [
        "auth_identity",
        "org_rbac",
        "projects_workflows",
        "tasks_execution",
        "communication_realtime",
    ],
    "controllers": [
        "auth_identity",
        "org_rbac",
        "projects_workflows",
        "tasks_execution",
        "communication_realtime",
        "analytics_reporting",
    ],
    "services": [
        "auth_identity",
        "org_rbac",
        "projects_workflows",
        "tasks_execution",
        "communication_realtime",
        "notifications_integrations",
        "analytics_reporting",
        "admin_billing",
    ],
    "middleware": [
        "platform_foundation",
        "auth_identity",
        "org_rbac",
        "notifications_integrations",
        "admin_billing",
    ],
    "security": [
        "auth_identity",
        "org_rbac",
        "admin_billing",
        "platform_foundation",
    ],
    "integration": [
        "platform_foundation",
        "communication_realtime",
        "notifications_integrations",
        "analytics_reporting",
        "admin_billing",
        "experience_accessibility",
    ],
}


FRONTEND_PHASE_DOMAIN_FOCUS: Dict[str, List[str]] = {
    "project_setup": ["platform_foundation", "experience_accessibility"],
    "architecture": ["platform_foundation", "auth_identity", "org_rbac"],
    "ui_components": ["platform_foundation", "experience_accessibility"],
    "layout": ["platform_foundation", "experience_accessibility", "org_rbac"],
    "pages_core": [
        "projects_workflows",
        "tasks_execution",
        "communication_realtime",
        "analytics_reporting",
        "admin_billing",
    ],
    "pages_auth": ["auth_identity", "org_rbac"],
    "styling_integration": [
        "experience_accessibility",
        "platform_foundation",
        "notifications_integrations",
    ],
}

SLICE_OBJECTIVE_TEMPLATES: Dict[str, Dict[str, str]] = {
    "platform_foundation": {
        "backend": "Establish backend runtime foundation, platform services, and delivery infrastructure.",
        "frontend": "Establish frontend app shell, routing, providers, theming, and global UX foundations.",
    },
    "auth_identity": {
        "backend": "Implement authentication, identity, OAuth/SSO, profile, and credential lifecycle capabilities.",
        "frontend": "Implement authentication flows, identity screens, profile UX, and session-aware navigation.",
    },
    "org_rbac": {
        "backend": "Implement organizations, teams, memberships, roles, permissions, and access enforcement.",
        "frontend": "Implement workspace, membership, team, and permission-driven user interfaces.",
    },
    "projects_workflows": {
        "backend": "Implement projects, workflows, planning artifacts, and project lifecycle operations.",
        "frontend": "Implement project, board, workflow, gantt, sprint, and planning experiences.",
    },
    "tasks_execution": {
        "backend": "Implement tasks, subtasks, dependencies, comments, attachments, reminders, and time tracking.",
        "frontend": "Implement task detail, editing, collaboration, attachment, and execution workflows.",
    },
    "communication_realtime": {
        "backend": "Implement chat, messaging, realtime delivery, presence, and call-related backend services.",
        "frontend": "Implement chat, channels, direct messaging, realtime UI states, and communication surfaces.",
    },
    "notifications_integrations": {
        "backend": "Implement notification pipelines, digests, webhooks, and third-party integration delivery.",
        "frontend": "Implement notification center, preferences, delivery states, and integration touchpoints.",
    },
    "analytics_reporting": {
        "backend": "Implement analytics computation, reporting, exports, and metrics-oriented APIs.",
        "frontend": "Implement dashboards, reports, charts, analytics exploration, and export UX.",
    },
    "admin_billing": {
        "backend": "Implement administration, audit, API keys, subscriptions, and billing integrations.",
        "frontend": "Implement admin console, billing views, audit surfaces, and operational controls.",
    },
    "experience_accessibility": {
        "backend": "Support accessibility, localization, and UX policies through backend contracts where required.",
        "frontend": "Implement accessibility, responsiveness, theming, shortcuts, and internationalized UX.",
    },
}


DOMAIN_DELIVERY_ORDER: Dict[str, List[str]] = {
    "backend": [
        "platform_foundation",
        "auth_identity",
        "org_rbac",
        "projects_workflows",
        "tasks_execution",
        "communication_realtime",
        "notifications_integrations",
        "analytics_reporting",
        "admin_billing",
        "experience_accessibility",
    ],
    "frontend": [
        "platform_foundation",
        "auth_identity",
        "org_rbac",
        "projects_workflows",
        "tasks_execution",
        "communication_realtime",
        "notifications_integrations",
        "analytics_reporting",
        "admin_billing",
        "experience_accessibility",
    ],
}


DOMAIN_DEPENDENCIES: Dict[str, List[str]] = {
    "platform_foundation": [],
    "auth_identity": ["platform_foundation"],
    "org_rbac": ["auth_identity"],
    "projects_workflows": ["org_rbac"],
    "tasks_execution": ["projects_workflows"],
    "communication_realtime": ["auth_identity", "org_rbac", "tasks_execution"],
    "notifications_integrations": ["tasks_execution", "communication_realtime"],
    "analytics_reporting": ["projects_workflows", "tasks_execution"],
    "admin_billing": ["org_rbac", "analytics_reporting"],
    "experience_accessibility": ["platform_foundation", "auth_identity"],
}


def build_capability_coverage(source_text: str) -> Dict[str, Any]:
    """Classify requested enterprise capabilities into ready/partial/unsupported."""
    lowered = (source_text or "").lower()
    requested: List[Dict[str, Any]] = []
    ready_requested: List[str] = []
    partial_requested: List[str] = []
    unsupported_requested: List[str] = []

    for capability in ENTERPRISE_CAPABILITY_CATALOG:
        matched_keywords = [
            keyword
            for keyword in capability.get("keywords", [])
            if keyword in lowered
        ]
        if not matched_keywords:
            continue
        entry = {
            "key": capability["key"],
            "name": capability["name"],
            "support_level": capability["support_level"],
            "domains": list(capability.get("domains", [])),
            "matched_keywords": matched_keywords[:8],
        }
        requested.append(entry)
        if capability["support_level"] == "ready":
            ready_requested.append(capability["key"])
        elif capability["support_level"] == "partial":
            partial_requested.append(capability["key"])
        else:
            unsupported_requested.append(capability["key"])

    return {
        "requested": requested,
        "ready_requested": ready_requested,
        "partial_requested": partial_requested,
        "unsupported_requested": unsupported_requested,
        "summary": {
            "requested": len(requested),
            "ready": len(ready_requested),
            "partial": len(partial_requested),
            "unsupported": len(unsupported_requested),
        },
    }


def build_enterprise_feature_matrix(
    user_prompt: str,
    requirements: str = "",
    project_plan: str = "",
    architecture: str = "",
    design: str = "",
    project_scope: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Build a machine-readable domain coverage matrix from project artifacts."""
    project_scope = project_scope or {}
    combined_source = "\n".join(
        part for part in [user_prompt, requirements, project_plan, architecture, design] if part
    ).lower()
    requested_subsystems = detect_requested_subsystems(combined_source)
    capability_coverage = build_capability_coverage(combined_source)

    domains: List[Dict[str, Any]] = []
    required_domains: List[str] = []

    for domain_key, spec in ENTERPRISE_DOMAIN_SPECS.items():
        matched_signals = [kw for kw in spec["keywords"] if kw in combined_source]
        required = bool(matched_signals)
        if domain_key == "platform_foundation":
            required = True
        if domain_key == "experience_accessibility" and project_scope.get("needs_frontend", False):
            required = required or True

        domain_entry = deepcopy(spec)
        domain_entry["key"] = domain_key
        domain_entry["required"] = required
        domain_entry["matched_signals"] = matched_signals[:12]
        domains.append(domain_entry)
        if required:
            required_domains.append(domain_key)

    phase_focus = {
        "backend": _filter_phase_focus(BACKEND_PHASE_DOMAIN_FOCUS, required_domains),
        "frontend": _filter_phase_focus(FRONTEND_PHASE_DOMAIN_FOCUS, required_domains),
    }
    execution_slices = build_execution_slices(required_domains, domains, phase_focus)
    domain_phase_plan = build_domain_phase_plan(required_domains)
    feature_manifest = build_domain_feature_manifest(
        required_domains,
        project_scope=project_scope,
        requested_subsystems=requested_subsystems,
    )
    generation_contract = build_generation_contract(
        feature_manifest,
        project_scope=project_scope,
    )
    adapter_plan = build_adapter_plan(required_domains, requested_subsystems)

    return {
        "generated_at": datetime.now().isoformat(),
        "project_scope": {
            "needs_backend": project_scope.get("needs_backend", False),
            "needs_frontend": project_scope.get("needs_frontend", False),
            "needs_database": project_scope.get("needs_database", False),
        },
        "required_domains": required_domains,
        "requested_subsystems": requested_subsystems,
        "capability_coverage": capability_coverage,
        "domains": domains,
        "domain_phase_plan": domain_phase_plan,
        "feature_manifest": feature_manifest,
        "generation_contract": generation_contract,
        "adapter_plan": adapter_plan,
        "phase_focus": phase_focus,
        "execution_slices": execution_slices,
    }


def build_domain_delivery_plan(matrix: Dict[str, Any]) -> Dict[str, Any]:
    """Create an ordered domain-first delivery plan for backend and frontend."""
    domains_by_key = {domain["key"]: domain for domain in matrix.get("domains", [])}
    execution_slices = matrix.get("execution_slices", {})
    domain_phase_steps = {
        step["domain_key"]: step for step in matrix.get("domain_phase_plan", [])
    }
    plan: Dict[str, Any] = {
        "generated_at": datetime.now().isoformat(),
        "required_domains": matrix.get("required_domains", []),
        "backend": [],
        "frontend": [],
    }

    for phase_type in ("backend", "frontend"):
        slices_by_domain = {
            slice_entry.get("domain_key"): slice_entry
            for slice_entry in execution_slices.get(phase_type, [])
        }
        ordered_domains = DOMAIN_PHASE_ORDER

        for step_index, domain_key in enumerate(ordered_domains, start=1):
            slice_entry = slices_by_domain.get(domain_key)
            if not slice_entry:
                continue

            domain = domains_by_key.get(domain_key, {})
            phase_step = domain_phase_steps.get(domain_key, {})
            plan[phase_type].append(
                {
                    "step": step_index,
                    "domain_key": domain_key,
                    "domain_name": domain.get("name", domain_key),
                    "priority": domain.get("priority", "medium"),
                    "slice_key": slice_entry.get("slice_key"),
                    "phases": slice_entry.get("phases", []),
                    "objective": slice_entry.get("objective", ""),
                    "depends_on": [
                        dependency
                        for dependency in phase_step.get("depends_on", DOMAIN_PHASE_DEPENDENCIES.get(domain_key, []))
                        if dependency in matrix.get("required_domains", [])
                    ],
                    "matched_signals": slice_entry.get("matched_signals", []),
                    "legacy_backend_phases": phase_step.get("legacy_backend_phases", []),
                    "legacy_frontend_phases": phase_step.get("legacy_frontend_phases", []),
                    "required_gates": phase_step.get("required_gates", []),
                }
            )

    return plan


def summarize_domain_delivery_plan(plan: Dict[str, Any]) -> str:
    """Render the domain delivery plan as Markdown for human review."""
    lines = [
        "# Domain Delivery Plan",
        "",
        f"- Generated: {plan.get('generated_at', 'unknown')}",
        "",
        "## Backend Order",
    ]

    for step in plan.get("backend", []):
        dependencies = ", ".join(step.get("depends_on", [])) or "none"
        phases = ", ".join(step.get("phases", [])) or "none"
        lines.append(
            f"- Step {step['step']}: **{step['domain_name']}** (`{step['domain_key']}`) "
            f"-> phases {phases}; depends_on={dependencies}"
        )

    lines.extend(["", "## Frontend Order"])
    for step in plan.get("frontend", []):
        dependencies = ", ".join(step.get("depends_on", [])) or "none"
        phases = ", ".join(step.get("phases", [])) or "none"
        lines.append(
            f"- Step {step['step']}: **{step['domain_name']}** (`{step['domain_key']}`) "
            f"-> phases {phases}; depends_on={dependencies}"
        )

    return "\n".join(lines) + "\n"


def build_feature_status_matrix(
    matrix: Dict[str, Any],
    existing: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Create or refresh the machine-checkable per-domain status matrix."""
    existing = existing or {}
    existing_statuses = existing.get("domain_statuses", {})
    domain_delivery_plan = build_domain_delivery_plan(matrix)
    backend_steps = {step["domain_key"]: step for step in domain_delivery_plan.get("backend", [])}
    frontend_steps = {step["domain_key"]: step for step in domain_delivery_plan.get("frontend", [])}

    domain_statuses: Dict[str, Dict[str, Any]] = {}
    for domain in matrix.get("domains", []):
        domain_key = domain["key"]
        if domain_key not in matrix.get("required_domains", []):
            continue

        previous = existing_statuses.get(domain_key, {})
        manifest_domain = matrix.get("feature_manifest", {}).get("domains", {}).get(domain_key, {})
        domain_statuses[domain_key] = {
            "name": domain.get("name", domain_key),
            "priority": domain.get("priority", "medium"),
            "required": True,
            "matched_signals": domain.get("matched_signals", []),
            "planned": previous.get(
                "planned",
                bool(backend_steps.get(domain_key) or frontend_steps.get(domain_key)),
            ),
            "files_generated": previous.get("files_generated", False),
            "build_passing": previous.get("build_passing", False),
            "tested": previous.get("tested", False),
            "verified": previous.get("verified", False),
            "todo_artifacts": previous.get("todo_artifacts", []),
            "todo_count": previous.get("todo_count", 0),
            "materialized_files": previous.get("materialized_files", []),
            "backend_phases_completed": previous.get("backend_phases_completed", []),
            "frontend_phases_completed": previous.get("frontend_phases_completed", []),
            "required_tests": manifest_domain.get("required_tests", []),
            "required_gates": manifest_domain.get("required_gates", []),
            "required_subsystems": manifest_domain.get("required_subsystems", []),
            "contract_artifacts_validated": previous.get("contract_artifacts_validated", False),
            "notes": previous.get("notes", []),
            "last_updated": previous.get("last_updated"),
            "backend_slice": backend_steps.get(domain_key, {}),
            "frontend_slice": frontend_steps.get(domain_key, {}),
        }

    summary = {
        "required_domains": len(domain_statuses),
        "planned": sum(1 for entry in domain_statuses.values() if entry.get("planned")),
        "files_generated": sum(1 for entry in domain_statuses.values() if entry.get("files_generated")),
        "build_passing": sum(1 for entry in domain_statuses.values() if entry.get("build_passing")),
        "tested": sum(1 for entry in domain_statuses.values() if entry.get("tested")),
        "verified": sum(1 for entry in domain_statuses.values() if entry.get("verified")),
        "contract_artifacts_validated": sum(
            1 for entry in domain_statuses.values() if entry.get("contract_artifacts_validated")
        ),
    }

    return {
        "generated_at": existing.get("generated_at", datetime.now().isoformat()),
        "updated_at": datetime.now().isoformat(),
        "required_domains": matrix.get("required_domains", []),
        "domain_statuses": domain_statuses,
        "summary": summary,
    }


def summarize_feature_status_matrix(status_matrix: Dict[str, Any]) -> str:
    """Render the feature status matrix as concise Markdown."""
    lines = [
        "# Feature Status Matrix",
        "",
        f"- Updated: {status_matrix.get('updated_at', 'unknown')}",
        "",
        "| Domain | Planned | Files | Build | Tested | Verified |",
        "| --- | --- | --- | --- | --- | --- |",
    ]

    for domain_key in status_matrix.get("required_domains", []):
        entry = status_matrix.get("domain_statuses", {}).get(domain_key, {})
        lines.append(
            f"| `{domain_key}` | {'yes' if entry.get('planned') else 'no'} | "
            f"{'yes' if entry.get('files_generated') else 'no'} | "
            f"{'yes' if entry.get('build_passing') else 'no'} | "
            f"{'yes' if entry.get('tested') else 'no'} | "
            f"{'yes' if entry.get('verified') else 'no'} |"
        )

    return "\n".join(lines) + "\n"


def summarize_feature_matrix(matrix: Dict[str, Any]) -> str:
    """Create a concise Markdown summary for human review."""
    required_domains = matrix.get("required_domains", [])
    domains_by_key = {domain["key"]: domain for domain in matrix.get("domains", [])}

    lines = [
        "# Enterprise Feature Matrix",
        "",
        f"- Generated: {matrix.get('generated_at', 'unknown')}",
        f"- Required domains: {len(required_domains)}",
        "",
        "## Required Domains",
    ]

    for domain_key in required_domains:
        domain = domains_by_key.get(domain_key, {})
        signals = domain.get("matched_signals", [])
        signal_text = ", ".join(signals[:6]) if signals else "implicit enterprise requirement"
        lines.append(f"- **{domain.get('name', domain_key)}** (`{domain_key}`): {signal_text}")

    capability_coverage = matrix.get("capability_coverage", {})
    if capability_coverage.get("requested"):
        lines.extend(["", "## Capability Coverage"])
        lines.append(
            f"- Requested: {capability_coverage.get('summary', {}).get('requested', 0)} "
            f"(ready={capability_coverage.get('summary', {}).get('ready', 0)}, "
            f"partial={capability_coverage.get('summary', {}).get('partial', 0)}, "
            f"unsupported={capability_coverage.get('summary', {}).get('unsupported', 0)})"
        )
        for item in capability_coverage.get("requested", []):
            keywords = ", ".join(item.get("matched_keywords", [])[:4]) or "implicit"
            lines.append(
                f"- `{item.get('key')}` [{item.get('support_level')}]: "
                f"{item.get('name')} -> {keywords}"
            )

    lines.extend(["", "## Backend Phase Focus"])
    for phase_name, domain_keys in matrix.get("phase_focus", {}).get("backend", {}).items():
        domain_names = [domains_by_key[key]["name"] for key in domain_keys if key in domains_by_key]
        lines.append(f"- `{phase_name}`: {', '.join(domain_names) if domain_names else 'No domain focus'}")

    lines.extend(["", "## Frontend Phase Focus"])
    for phase_name, domain_keys in matrix.get("phase_focus", {}).get("frontend", {}).items():
        domain_names = [domains_by_key[key]["name"] for key in domain_keys if key in domains_by_key]
        lines.append(f"- `{phase_name}`: {', '.join(domain_names) if domain_names else 'No domain focus'}")

    lines.extend(["", "## Backend Execution Slices"])
    for slice_entry in matrix.get("execution_slices", {}).get("backend", []):
        lines.append(
            f"- `{slice_entry['slice_key']}`: {slice_entry['domain_name']} -> phases {', '.join(slice_entry['phases'])}"
        )

    lines.extend(["", "## Frontend Execution Slices"])
    for slice_entry in matrix.get("execution_slices", {}).get("frontend", []):
        lines.append(
            f"- `{slice_entry['slice_key']}`: {slice_entry['domain_name']} -> phases {', '.join(slice_entry['phases'])}"
        )

    return "\n".join(lines) + "\n"


def summarize_capability_coverage(capability_coverage: Dict[str, Any]) -> str:
    """Render enterprise capability coverage as Markdown."""
    summary = capability_coverage.get("summary", {})
    lines = [
        "# Enterprise Capability Coverage",
        "",
        f"- Requested capabilities: {summary.get('requested', 0)}",
        f"- Ready: {summary.get('ready', 0)}",
        f"- Partial: {summary.get('partial', 0)}",
        f"- Unsupported: {summary.get('unsupported', 0)}",
        "",
        "## Requested Capabilities",
    ]
    for item in capability_coverage.get("requested", []):
        keywords = ", ".join(item.get("matched_keywords", [])[:5]) or "implicit"
        lines.append(
            f"- `{item.get('key')}` [{item.get('support_level')}]: "
            f"{item.get('name')} ({keywords})"
        )
    return "\n".join(lines) + "\n"


def build_guarantee_envelope(
    matrix: Dict[str, Any],
    *,
    certification_pipeline: Dict[str, Any] | None = None,
    certification_runtime: Dict[str, Any] | None = None,
    project_scope: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Build a scoped guarantee statement from the certified enterprise matrix."""
    certification_pipeline = certification_pipeline or {}
    certification_runtime = certification_runtime or {}
    project_scope = project_scope or {}

    capability_coverage = matrix.get("capability_coverage", {})
    ready_requested = sorted(capability_coverage.get("ready_requested", []))
    partial_requested = sorted(capability_coverage.get("partial_requested", []))
    unsupported_requested = sorted(capability_coverage.get("unsupported_requested", []))
    required_domains = list(matrix.get("required_domains", []))
    profile = project_scope.get("project_profile", "unknown")
    tech_stack = dict(project_scope.get("tech_stack", {}))

    policy_passed = bool((certification_pipeline.get("policy_report") or {}).get("passed", False))
    runtime_passed = bool(certification_runtime.get("passed", False))
    has_partial = bool(partial_requested)
    has_unsupported = bool(unsupported_requested)
    human_gate = certification_pipeline.get("human_approval_gate", {}) or {}
    human_approval_required = bool(human_gate.get("required"))

    scoped_ready = (
        profile == "enterprise"
        and policy_passed
        and runtime_passed
        and not has_partial
        and not has_unsupported
    )
    guarantee_level = "scoped_enterprise_guarantee" if scoped_ready else "conditional_enterprise_guarantee"

    supported_product_class = (
        "enterprise-grade web applications on the certified stack envelope"
        if scoped_ready
        else "enterprise-grade web applications within the currently certified envelope"
    )
    explicit_non_goals = ["native mobile app delivery"]
    if has_unsupported:
        explicit_non_goals.extend(unsupported_requested)
    explicit_non_goals = sorted(set(explicit_non_goals))

    if scoped_ready:
        claim_text = (
            "MUMMY guarantees deterministic compilation, scaffolding, and certification of "
            "production-ready enterprise web products that stay inside the certified capability "
            "and stack envelope for this project profile."
        )
    else:
        claim_text = (
            "MUMMY guarantees deterministic compilation, scaffolding, and validation inside the "
            "certified enterprise envelope, but not a full production-ready guarantee for asks "
            "that still depend on partial or unsupported capabilities."
        )

    constraint_notes = [
        "Guarantee scope is limited to enterprise web delivery on certified stacks.",
        "Unsupported capability requests must hard-fail instead of being silently accepted.",
    ]
    if human_approval_required:
        constraint_notes.append("Enterprise AppSpec approval remains a required control gate.")
    if has_partial:
        constraint_notes.append("Partial capabilities remain outside the strongest guarantee language.")

    return {
        "guarantee_level": guarantee_level,
        "claim_text": claim_text,
        "supported_product_class": supported_product_class,
        "project_profile": profile,
        "required_domains": required_domains,
        "ready_capabilities": ready_requested,
        "partial_capabilities": partial_requested,
        "unsupported_capabilities": unsupported_requested,
        "certification_policy_passed": policy_passed,
        "certification_runtime_passed": runtime_passed,
        "human_approval_required": human_approval_required,
        "supported_stack": tech_stack,
        "explicit_non_goals": explicit_non_goals,
        "constraint_notes": constraint_notes,
    }


def summarize_guarantee_envelope(guarantee_envelope: Dict[str, Any]) -> str:
    """Render a compact markdown guarantee statement."""
    lines = [
        "# Guarantee Envelope",
        "",
        f"- Guarantee level: `{guarantee_envelope.get('guarantee_level', 'unknown')}`",
        f"- Product class: {guarantee_envelope.get('supported_product_class', 'unknown')}",
        f"- Policy passed: `{guarantee_envelope.get('certification_policy_passed', False)}`",
        f"- Runtime passed: `{guarantee_envelope.get('certification_runtime_passed', False)}`",
        f"- Human approval required: `{guarantee_envelope.get('human_approval_required', False)}`",
        "",
        "## Claim",
        guarantee_envelope.get("claim_text", ""),
        "",
        "## Ready Capabilities",
    ]
    for capability_key in guarantee_envelope.get("ready_capabilities", []):
        lines.append(f"- `{capability_key}`")

    partial_capabilities = guarantee_envelope.get("partial_capabilities", [])
    unsupported_capabilities = guarantee_envelope.get("unsupported_capabilities", [])
    if partial_capabilities:
        lines.extend(["", "## Partial Capabilities"])
        for capability_key in partial_capabilities:
            lines.append(f"- `{capability_key}`")
    if unsupported_capabilities:
        lines.extend(["", "## Unsupported Capabilities"])
        for capability_key in unsupported_capabilities:
            lines.append(f"- `{capability_key}`")

    lines.extend(["", "## Non-goals"])
    for item in guarantee_envelope.get("explicit_non_goals", []):
        lines.append(f"- {item}")

    lines.extend(["", "## Constraints"])
    for note in guarantee_envelope.get("constraint_notes", []):
        lines.append(f"- {note}")
    return "\n".join(lines) + "\n"


def build_phase_feature_focus(
    matrix: Dict[str, Any],
    phase_type: str,
    phase_name: str,
) -> Dict[str, Any]:
    """Return the required domains and indicators for a single phase."""
    focus_map = matrix.get("phase_focus", {}).get(phase_type, {})
    focused_domains = focus_map.get(phase_name, [])
    domains_by_key = {domain["key"]: domain for domain in matrix.get("domains", [])}

    focus_domains = []
    for domain_key in focused_domains:
        domain = domains_by_key.get(domain_key)
        if not domain:
            continue
        focus_domains.append(
            {
                "key": domain_key,
                "name": domain.get("name", domain_key),
                "priority": domain.get("priority", "medium"),
                "matched_signals": domain.get("matched_signals", []),
                "backend_indicators": domain.get("backend_indicators", []),
                "frontend_indicators": domain.get("frontend_indicators", []),
            }
        )

    return {
        "phase_type": phase_type,
        "phase_name": phase_name,
        "focused_domains": focus_domains,
    }


def build_phase_domain_slices(
    matrix: Dict[str, Any],
    phase_type: str,
    phase_name: str,
) -> List[Dict[str, Any]]:
    """Return execution slices that should be covered in a given phase."""
    slices = matrix.get("execution_slices", {}).get(phase_type, [])
    return [slice_entry for slice_entry in slices if phase_name in slice_entry.get("phases", [])]


def format_phase_feature_focus(focus: Dict[str, Any], phase_type: str) -> str:
    """Render the phase focus into compact prompt-friendly text."""
    indicator_key = "backend_indicators" if phase_type == "backend" else "frontend_indicators"
    lines = []

    for domain in focus.get("focused_domains", []):
        signals = ", ".join(domain.get("matched_signals", [])[:4]) or "implicit"
        indicators = ", ".join(domain.get(indicator_key, [])[:6]) or "none"
        lines.append(
            f"- {domain['name']} [{domain.get('priority', 'medium')}]: "
            f"signals={signals}; implementation-indicators={indicators}"
        )

    return "\n".join(lines) if lines else "- No explicit domain focus recorded for this phase."


def format_phase_domain_slices(slices: List[Dict[str, Any]], phase_type: str) -> str:
    """Render execution slices into compact prompt-friendly text."""
    lines = []
    for slice_entry in slices:
        lines.append(
            f"- {slice_entry['domain_name']} ({slice_entry['slice_key']}): "
            f"phases={', '.join(slice_entry.get('phases', []))}; objective={slice_entry['objective']}"
        )
    return "\n".join(lines) if lines else f"- No explicit {phase_type} execution slices recorded for this phase."


def _filter_phase_focus(
    phase_focus_map: Dict[str, List[str]],
    required_domains: List[str],
) -> Dict[str, List[str]]:
    """Keep only required domains in each phase focus mapping."""
    filtered: Dict[str, List[str]] = {}
    for phase_name, domain_keys in phase_focus_map.items():
        phase_domains = [domain_key for domain_key in domain_keys if domain_key in required_domains]
        filtered[phase_name] = phase_domains
    return filtered


def build_execution_slices(
    required_domains: List[str],
    domains: List[Dict[str, Any]],
    phase_focus: Dict[str, Dict[str, List[str]]],
) -> Dict[str, List[Dict[str, Any]]]:
    """Build explicit backend/frontend execution slices for required domains."""
    domains_by_key = {domain["key"]: domain for domain in domains}
    execution_slices: Dict[str, List[Dict[str, Any]]] = {"backend": [], "frontend": []}

    for phase_type in ("backend", "frontend"):
        focus_map = phase_focus.get(phase_type, {})
        for domain_key in required_domains:
            phases = [phase_name for phase_name, domain_keys in focus_map.items() if domain_key in domain_keys]
            if not phases:
                continue

            domain = domains_by_key.get(domain_key, {})
            execution_slices[phase_type].append(
                {
                    "slice_key": f"{phase_type}:{domain_key}",
                    "domain_key": domain_key,
                    "domain_name": domain.get("name", domain_key),
                    "priority": domain.get("priority", "medium"),
                    "phases": phases,
                    "objective": SLICE_OBJECTIVE_TEMPLATES.get(domain_key, {}).get(
                        phase_type,
                        f"Implement the {domain.get('name', domain_key)} domain for {phase_type}.",
                    ),
                    "matched_signals": domain.get("matched_signals", []),
                }
            )

    return execution_slices
