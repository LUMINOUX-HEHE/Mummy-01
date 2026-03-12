"""
Canonical domain-phase, contract, manifest, and adapter definitions.

This module is the single source of truth for enterprise generation planning.
It replaces prompt-only heuristics with machine-checkable domain manifests,
dependency ordering, contract artifacts, and executable validation gates.
"""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import datetime
from enum import Enum
from typing import Any, Dict, Iterable, List, Optional


class DomainPhase(str, Enum):
    PLATFORM_FOUNDATION = "platform_foundation"
    AUTH_IDENTITY = "auth_identity"
    ORG_RBAC = "org_rbac"
    PROJECTS_WORKFLOWS = "projects_workflows"
    TASKS_EXECUTION = "tasks_execution"
    COMMUNICATION_REALTIME = "communication_realtime"
    NOTIFICATIONS_INTEGRATIONS = "notifications_integrations"
    ANALYTICS_REPORTING = "analytics_reporting"
    ADMIN_BILLING = "admin_billing"
    EXPERIENCE_ACCESSIBILITY = "experience_accessibility"


DOMAIN_PHASE_ORDER: List[str] = [
    DomainPhase.PLATFORM_FOUNDATION.value,
    DomainPhase.AUTH_IDENTITY.value,
    DomainPhase.ORG_RBAC.value,
    DomainPhase.PROJECTS_WORKFLOWS.value,
    DomainPhase.TASKS_EXECUTION.value,
    DomainPhase.COMMUNICATION_REALTIME.value,
    DomainPhase.NOTIFICATIONS_INTEGRATIONS.value,
    DomainPhase.ANALYTICS_REPORTING.value,
    DomainPhase.ADMIN_BILLING.value,
    DomainPhase.EXPERIENCE_ACCESSIBILITY.value,
]


DOMAIN_PHASE_DEPENDENCIES: Dict[str, List[str]] = {
    DomainPhase.PLATFORM_FOUNDATION.value: [],
    DomainPhase.AUTH_IDENTITY.value: [DomainPhase.PLATFORM_FOUNDATION.value],
    DomainPhase.ORG_RBAC.value: [DomainPhase.AUTH_IDENTITY.value],
    DomainPhase.PROJECTS_WORKFLOWS.value: [DomainPhase.ORG_RBAC.value],
    DomainPhase.TASKS_EXECUTION.value: [DomainPhase.PROJECTS_WORKFLOWS.value],
    DomainPhase.COMMUNICATION_REALTIME.value: [
        DomainPhase.AUTH_IDENTITY.value,
        DomainPhase.ORG_RBAC.value,
        DomainPhase.TASKS_EXECUTION.value,
    ],
    DomainPhase.NOTIFICATIONS_INTEGRATIONS.value: [
        DomainPhase.TASKS_EXECUTION.value,
        DomainPhase.COMMUNICATION_REALTIME.value,
    ],
    DomainPhase.ANALYTICS_REPORTING.value: [
        DomainPhase.PROJECTS_WORKFLOWS.value,
        DomainPhase.TASKS_EXECUTION.value,
    ],
    DomainPhase.ADMIN_BILLING.value: [
        DomainPhase.ORG_RBAC.value,
        DomainPhase.ANALYTICS_REPORTING.value,
    ],
    DomainPhase.EXPERIENCE_ACCESSIBILITY.value: [
        DomainPhase.PLATFORM_FOUNDATION.value,
        DomainPhase.AUTH_IDENTITY.value,
    ],
}


VERTICAL_SLICE_TEMPLATE_SET = [
    "entity",
    "dto_schema",
    "service",
    "controller_route",
    "module",
    "frontend_client",
    "frontend_screens",
    "tests",
]


CONTRACT_ARTIFACT_SPECS: List[Dict[str, str]] = [
    {
        "key": "openapi",
        "name": "OpenAPI",
        "path": "contracts/OPENAPI.json",
        "validator": "openapi_schema",
    },
    {
        "key": "graphql_schema",
        "name": "GraphQL Schema",
        "path": "contracts/GRAPHQL_SCHEMA.graphql",
        "validator": "graphql_schema",
    },
    {
        "key": "permission_matrix",
        "name": "Permission Matrix",
        "path": "contracts/PERMISSION_MATRIX.json",
        "validator": "json_schema",
    },
    {
        "key": "entity_relationship_manifest",
        "name": "Entity Relationship Manifest",
        "path": "contracts/ENTITY_RELATIONSHIPS.json",
        "validator": "json_schema",
    },
    {
        "key": "event_catalog",
        "name": "Event Catalog",
        "path": "contracts/EVENT_CATALOG.json",
        "validator": "json_schema",
    },
    {
        "key": "storage_integration_manifest",
        "name": "Storage / Integration Manifest",
        "path": "contracts/STORAGE_INTEGRATIONS.json",
        "validator": "json_schema",
    },
]


EXECUTABLE_GATES: Dict[str, Dict[str, Any]] = {
    "platform_foundation_gate": {
        "name": "Platform Foundation Gate",
        "domains": [DomainPhase.PLATFORM_FOUNDATION.value],
        "script_aliases": ["test:platform", "test:foundation", "test:tenancy"],
        "file_patterns": ["tenant", "platform", "contract", "throttling", "queue"],
    },
    "rbac_gate": {
        "name": "RBAC Gate",
        "domains": [DomainPhase.ORG_RBAC.value],
        "script_aliases": ["test:rbac", "test:permissions", "test:tenant-isolation"],
        "file_patterns": ["rbac", "permission", "tenant", "role"],
    },
    "oauth_gate": {
        "name": "OAuth Gate",
        "domains": [DomainPhase.AUTH_IDENTITY.value],
        "script_aliases": ["test:oauth", "test:auth-flow"],
        "file_patterns": ["oauth", "auth", "login"],
    },
    "chat_gate": {
        "name": "Chat Gate",
        "domains": [DomainPhase.COMMUNICATION_REALTIME.value],
        "script_aliases": ["test:chat", "test:websocket", "test:realtime"],
        "file_patterns": ["chat", "websocket", "socket", "gateway"],
    },
    "notification_delivery_gate": {
        "name": "Notification Delivery Gate",
        "domains": [DomainPhase.NOTIFICATIONS_INTEGRATIONS.value],
        "script_aliases": ["test:notifications", "test:delivery"],
        "file_patterns": ["notification", "email", "slack", "teams"],
    },
    "billing_gate": {
        "name": "Billing Gate",
        "domains": [DomainPhase.ADMIN_BILLING.value],
        "script_aliases": ["test:billing", "test:stripe", "test:admin"],
        "file_patterns": ["billing", "stripe", "subscription"],
    },
    "analytics_export_gate": {
        "name": "Analytics Export Gate",
        "domains": [DomainPhase.ANALYTICS_REPORTING.value],
        "script_aliases": ["test:analytics", "test:export"],
        "file_patterns": ["analytics", "report", "export", "csv"],
    },
    "attachment_storage_gate": {
        "name": "Attachment Storage Gate",
        "domains": [DomainPhase.TASKS_EXECUTION.value, DomainPhase.NOTIFICATIONS_INTEGRATIONS.value],
        "script_aliases": ["test:attachments", "test:storage"],
        "file_patterns": ["attachment", "upload", "storage", "s3", "gcs"],
    },
    "project_workflow_gate": {
        "name": "Project Workflow Gate",
        "domains": [DomainPhase.PROJECTS_WORKFLOWS.value],
        "script_aliases": ["test:projects", "test:workflow", "test:kanban"],
        "file_patterns": ["project", "workflow", "board", "gantt", "sprint"],
    },
    "task_execution_gate": {
        "name": "Task Execution Gate",
        "domains": [DomainPhase.TASKS_EXECUTION.value],
        "script_aliases": ["test:tasks", "test:dependencies", "test:time-tracking"],
        "file_patterns": ["task", "dependency", "comment", "time", "custom-field"],
    },
    "experience_accessibility_gate": {
        "name": "Experience Accessibility Gate",
        "domains": [DomainPhase.EXPERIENCE_ACCESSIBILITY.value],
        "script_aliases": ["test:experience", "test:ux", "test:accessibility"],
        "file_patterns": ["theme", "i18n", "accessibility", "keyboard", "branding"],
    },
}


DEFAULT_PERMISSION_ROLES = [
    "platform_admin",
    "org_owner",
    "org_admin",
    "project_manager",
    "member",
    "guest",
]


ADAPTER_PACKS: Dict[str, Dict[str, Any]] = {
    "oauth": {
        "name": "OAuth Adapter Pack",
        "keywords": ["oauth", "oauth2", "google", "github", "microsoft", "sso"],
        "domains": [DomainPhase.AUTH_IDENTITY.value],
        "required_files": [
            "backend/src/modules/auth/oauth/oauth.service.ts",
            "backend/src/modules/auth/oauth/oauth.controller.ts",
            "backend/src/modules/auth/oauth/oauth.module.ts",
        ],
        "required_config": ["backend/.env.example"],
        "required_tests": ["auth flow tests", "oauth gate"],
    },
    "sso": {
        "name": "SSO Adapter Pack",
        "keywords": ["sso", "single sign-on", "saml", "oidc", "okta", "entra id", "azure ad"],
        "domains": [DomainPhase.AUTH_IDENTITY.value],
        "required_files": [
            "backend/src/modules/auth/sso/sso.service.ts",
            "backend/src/modules/auth/sso/sso.controller.ts",
            "backend/src/modules/auth/sso/sso.module.ts",
            "frontend/src/pages/auth/SsoSettingsPage.tsx",
        ],
        "required_config": ["backend/.env.example"],
        "required_tests": ["sso auth tests", "oauth gate"],
    },
    "stripe": {
        "name": "Stripe Adapter Pack",
        "keywords": ["stripe", "billing", "subscription", "invoice"],
        "domains": [DomainPhase.ADMIN_BILLING.value],
        "required_files": [
            "backend/src/modules/billing/stripe.adapter.ts",
            "backend/src/modules/billing/billing.service.ts",
            "frontend/src/pages/admin/BillingPage.tsx",
        ],
        "required_config": ["backend/.env.example"],
        "required_tests": ["billing/admin tests", "billing gate"],
    },
    "slack": {
        "name": "Slack Adapter Pack",
        "keywords": ["slack"],
        "domains": [DomainPhase.NOTIFICATIONS_INTEGRATIONS.value],
        "required_files": [
            "backend/src/modules/integrations/slack.adapter.ts",
            "backend/src/modules/notifications/notification-delivery.service.ts",
        ],
        "required_config": ["backend/.env.example"],
        "required_tests": ["notification provider tests"],
    },
    "teams": {
        "name": "Teams Adapter Pack",
        "keywords": ["teams", "microsoft teams"],
        "domains": [DomainPhase.NOTIFICATIONS_INTEGRATIONS.value],
        "required_files": [
            "backend/src/modules/integrations/teams.adapter.ts",
            "backend/src/modules/notifications/notification-delivery.service.ts",
        ],
        "required_config": ["backend/.env.example"],
        "required_tests": ["notification provider tests"],
    },
    "push": {
        "name": "Push Notification Adapter Pack",
        "keywords": ["push", "push notifications", "web push", "mobile notifications", "fcm", "firebase messaging"],
        "domains": [DomainPhase.NOTIFICATIONS_INTEGRATIONS.value],
        "required_files": [
            "backend/src/modules/notifications/push/push.service.ts",
            "backend/src/modules/notifications/push/push.controller.ts",
            "backend/src/modules/notifications/push/push.module.ts",
            "frontend/src/features/notifications/push/usePushNotifications.ts",
            "frontend/src/pages/settings/PushNotificationsPage.tsx",
            "frontend/public/push-sw.js",
        ],
        "required_config": ["backend/.env.example", "frontend/.env.example"],
        "required_tests": ["push notification tests"],
    },
    "s3": {
        "name": "S3 Adapter Pack",
        "keywords": ["s3", "amazon s3"],
        "domains": [DomainPhase.TASKS_EXECUTION.value, DomainPhase.NOTIFICATIONS_INTEGRATIONS.value],
        "required_files": [
            "backend/src/modules/attachments/storage/s3.adapter.ts",
            "backend/src/modules/attachments/attachments.service.ts",
        ],
        "required_config": ["backend/.env.example"],
        "required_tests": ["attachment storage gate"],
    },
    "gcs": {
        "name": "GCS Adapter Pack",
        "keywords": ["gcs", "google cloud storage"],
        "domains": [DomainPhase.TASKS_EXECUTION.value, DomainPhase.NOTIFICATIONS_INTEGRATIONS.value],
        "required_files": [
            "backend/src/modules/attachments/storage/gcs.adapter.ts",
            "backend/src/modules/attachments/attachments.service.ts",
        ],
        "required_config": ["backend/.env.example"],
        "required_tests": ["attachment storage gate"],
    },
    "redis": {
        "name": "Redis Adapter Pack",
        "keywords": ["redis", "cache", "queue"],
        "domains": [DomainPhase.PLATFORM_FOUNDATION.value, DomainPhase.COMMUNICATION_REALTIME.value],
        "required_files": [
            "backend/src/infrastructure/cache/redis.adapter.ts",
            "backend/src/infrastructure/queue/queue.module.ts",
        ],
        "required_config": ["backend/.env.example"],
        "required_tests": ["chat websocket tests"],
    },
    "elasticsearch": {
        "name": "Elasticsearch Adapter Pack",
        "keywords": ["elasticsearch", "elastic search", "elastic"],
        "domains": [DomainPhase.PLATFORM_FOUNDATION.value, DomainPhase.ANALYTICS_REPORTING.value],
        "required_files": [
            "backend/src/infrastructure/search/elasticsearch.adapter.ts",
            "backend/src/modules/analytics/search-index.service.ts",
        ],
        "required_config": ["backend/.env.example"],
        "required_tests": ["analytics/export tests"],
    },
    "webrtc": {
        "name": "WebRTC Adapter Pack",
        "keywords": ["webrtc", "voice", "video", "call"],
        "domains": [DomainPhase.COMMUNICATION_REALTIME.value],
        "required_files": [
            "backend/src/modules/chat/webrtc-signaling.gateway.ts",
            "frontend/src/features/chat/webrtc/useWebRtc.ts",
        ],
        "required_config": ["frontend/.env.example", "backend/.env.example"],
        "required_tests": ["chat websocket tests", "chat gate"],
    },
    "graphql": {
        "name": "GraphQL Adapter Pack",
        "keywords": ["graphql"],
        "domains": [DomainPhase.PLATFORM_FOUNDATION.value],
        "required_files": [
            "backend/src/graphql/graphql.module.ts",
            "backend/src/graphql/resolvers/index.ts",
        ],
        "required_config": ["backend/.env.example"],
        "required_tests": ["analytics/export tests"],
    },
    "openapi": {
        "name": "OpenAPI Adapter Pack",
        "keywords": ["openapi", "swagger", "api documentation"],
        "domains": [DomainPhase.PLATFORM_FOUNDATION.value],
        "required_files": [
            "backend/src/openapi/openapi.module.ts",
            "backend/src/openapi/openapi.controller.ts",
            "frontend/src/pages/platform/ApiDocsPage.tsx",
        ],
        "required_config": ["backend/.env.example"],
        "required_tests": ["openapi contract tests"],
    },
}


ENTERPRISE_DOMAIN_SPECS: Dict[str, Dict[str, Any]] = {
    DomainPhase.PLATFORM_FOUNDATION.value: {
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
        "required_endpoints": ["/health", "/tenants", "/api/meta/contracts"],
        "required_entities": ["Tenant", "ApiContract", "IntegrationConfig"],
        "required_ui_routes": ["/", "/app"],
        "required_tests": ["tenant isolation tests"],
        "required_integrations": ["openapi", "graphql", "redis"],
        "required_gates": ["platform_foundation_gate"],
        "required_subsystems": ["openapi", "graphql"],
        "required_file_patterns": {
            "backend": [
                "backend/src/main.ts",
                "backend/src/app.module.ts",
            ],
            "frontend": [
                "frontend/src/App.tsx",
                "frontend/src/main.tsx",
            ],
        },
    },
    DomainPhase.AUTH_IDENTITY.value: {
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
        "required_endpoints": [
            "/auth/login",
            "/auth/register",
            "/auth/logout",
            "/auth/profile",
            "/auth/oauth/:provider",
        ],
        "required_entities": ["User", "IdentityProviderAccount", "SessionToken"],
        "required_ui_routes": ["/login", "/register", "/profile", "/forgot-password"],
        "required_tests": ["auth flow tests"],
        "required_integrations": ["oauth"],
        "required_gates": ["oauth_gate"],
        "required_subsystems": ["oauth"],
        "required_file_patterns": {
            "backend": [
                "backend/src/modules/auth/auth.service.ts",
                "backend/src/modules/auth/auth.controller.ts",
                "backend/src/modules/auth/auth.module.ts",
            ],
            "frontend": [
                "frontend/src/pages/auth/LoginPage.tsx",
                "frontend/src/pages/auth/RegisterPage.tsx",
            ],
        },
    },
    DomainPhase.ORG_RBAC.value: {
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
        "required_endpoints": [
            "/organizations",
            "/organizations/:id/members",
            "/teams",
            "/roles",
            "/permissions",
        ],
        "required_entities": ["Organization", "Team", "Role", "Permission", "Membership"],
        "required_ui_routes": ["/organizations", "/teams", "/settings/access"],
        "required_tests": ["tenant isolation tests", "RBAC permission matrix tests"],
        "required_integrations": [],
        "required_gates": ["rbac_gate"],
        "required_subsystems": [],
        "required_file_patterns": {
            "backend": [
                "backend/src/modules/organizations/organizations.service.ts",
                "backend/src/modules/teams/teams.service.ts",
            ],
            "frontend": [
                "frontend/src/pages/organizations/OrganizationsPage.tsx",
                "frontend/src/pages/settings/AccessControlPage.tsx",
            ],
        },
    },
    DomainPhase.PROJECTS_WORKFLOWS.value: {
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
        "required_endpoints": [
            "/projects",
            "/projects/:id/workflows",
            "/projects/:id/boards",
            "/projects/:id/sprints",
        ],
        "required_entities": ["Project", "Board", "Workflow", "Sprint", "Milestone"],
        "required_ui_routes": ["/projects", "/projects/:id", "/projects/:id/board"],
        "required_tests": ["project workflow tests"],
        "required_integrations": [],
        "required_gates": ["project_workflow_gate"],
        "required_subsystems": [],
        "required_file_patterns": {
            "backend": [
                "backend/src/modules/projects/projects.service.ts",
                "backend/src/modules/sprints/sprints.service.ts",
            ],
            "frontend": [
                "frontend/src/pages/projects/ProjectsPage.tsx",
                "frontend/src/pages/projects/ProjectBoardPage.tsx",
            ],
        },
    },
    DomainPhase.TASKS_EXECUTION.value: {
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
        "required_endpoints": [
            "/tasks",
            "/tasks/:id/comments",
            "/tasks/:id/dependencies",
            "/tasks/:id/attachments",
            "/time-entries",
        ],
        "required_entities": [
            "Task",
            "TaskComment",
            "TaskDependency",
            "Attachment",
            "TimeEntry",
        ],
        "required_ui_routes": ["/tasks", "/tasks/:id", "/my-work"],
        "required_tests": ["task dependency tests", "attachment storage gate"],
        "required_integrations": [],
        "required_gates": ["task_execution_gate", "attachment_storage_gate"],
        "required_subsystems": [],
        "required_file_patterns": {
            "backend": [
                "backend/src/modules/tasks/tasks.service.ts",
                "backend/src/modules/attachments/attachments.service.ts",
            ],
            "frontend": [
                "frontend/src/pages/tasks/TaskDetailPage.tsx",
                "frontend/src/pages/tasks/MyWorkPage.tsx",
            ],
        },
    },
    DomainPhase.COMMUNICATION_REALTIME.value: {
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
        "required_endpoints": [
            "/chat/channels",
            "/chat/channels/:id/messages",
            "/chat/presence",
            "/chat/webrtc/token",
        ],
        "required_entities": ["ChatChannel", "ChatMessage", "PresenceSession"],
        "required_ui_routes": ["/chat", "/chat/:channelId"],
        "required_tests": ["chat websocket tests"],
        "required_integrations": ["webrtc"],
        "required_gates": ["chat_gate"],
        "required_subsystems": ["webrtc"],
        "required_file_patterns": {
            "backend": [
                "backend/src/modules/chat/chat.service.ts",
                "backend/src/modules/chat/chat.gateway.ts",
            ],
            "frontend": [
                "frontend/src/pages/chat/ChatPage.tsx",
                "frontend/src/features/chat/useChatSocket.ts",
            ],
        },
    },
    DomainPhase.NOTIFICATIONS_INTEGRATIONS.value: {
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
        "required_endpoints": [
            "/notifications",
            "/notifications/preferences",
            "/integrations/slack",
            "/integrations/teams",
            "/webhooks",
        ],
        "required_entities": ["Notification", "NotificationPreference", "WebhookEndpoint"],
        "required_ui_routes": ["/notifications", "/settings/notifications", "/settings/integrations"],
        "required_tests": ["notification provider tests"],
        "required_integrations": ["slack", "teams"],
        "required_gates": ["notification_delivery_gate"],
        "required_subsystems": [],
        "required_file_patterns": {
            "backend": [
                "backend/src/modules/notifications/notifications.service.ts",
                "backend/src/modules/integrations/integrations.controller.ts",
            ],
            "frontend": [
                "frontend/src/pages/notifications/NotificationsPage.tsx",
                "frontend/src/pages/settings/IntegrationsPage.tsx",
            ],
        },
    },
    DomainPhase.ANALYTICS_REPORTING.value: {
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
        "required_endpoints": [
            "/analytics/overview",
            "/analytics/workload",
            "/reports",
            "/reports/export/csv",
        ],
        "required_entities": ["AnalyticsSnapshot", "SavedReport", "ExportJob"],
        "required_ui_routes": ["/analytics", "/reports"],
        "required_tests": ["analytics/export tests"],
        "required_integrations": ["elasticsearch"],
        "required_gates": ["analytics_export_gate"],
        "required_subsystems": ["elasticsearch"],
        "required_file_patterns": {
            "backend": [
                "backend/src/modules/analytics/analytics.service.ts",
                "backend/src/modules/analytics/exports.service.ts",
            ],
            "frontend": [
                "frontend/src/pages/analytics/AnalyticsPage.tsx",
                "frontend/src/pages/reports/ReportsPage.tsx",
            ],
        },
    },
    DomainPhase.ADMIN_BILLING.value: {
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
        "required_endpoints": [
            "/admin/health",
            "/admin/audit-logs",
            "/billing/subscriptions",
            "/billing/invoices",
            "/api-keys",
        ],
        "required_entities": ["AuditLog", "Subscription", "Invoice", "ApiKey"],
        "required_ui_routes": ["/admin", "/admin/billing", "/admin/audit-logs"],
        "required_tests": ["billing/admin tests"],
        "required_integrations": ["stripe"],
        "required_gates": ["billing_gate"],
        "required_subsystems": ["stripe"],
        "required_file_patterns": {
            "backend": [
                "backend/src/modules/admin/admin.service.ts",
                "backend/src/modules/billing/billing.service.ts",
            ],
            "frontend": [
                "frontend/src/pages/admin/AdminDashboardPage.tsx",
                "frontend/src/pages/admin/BillingPage.tsx",
            ],
        },
    },
    DomainPhase.EXPERIENCE_ACCESSIBILITY.value: {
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
        "required_endpoints": ["/preferences/theme", "/preferences/locale"],
        "required_entities": ["UserPreference", "ThemeSetting", "LocalePreference"],
        "required_ui_routes": ["/settings/preferences"],
        "required_tests": ["experience accessibility tests"],
        "required_integrations": [],
        "required_gates": ["experience_accessibility_gate"],
        "required_subsystems": [],
        "required_file_patterns": {
            "backend": [
                "backend/src/modules/preferences/preferences.service.ts",
            ],
            "frontend": [
                "frontend/src/pages/settings/PreferencesPage.tsx",
                "frontend/src/i18n/index.ts",
            ],
        },
    },
}


LEGACY_PHASE_COMPATIBILITY: Dict[str, Dict[str, List[str]]] = {
    DomainPhase.PLATFORM_FOUNDATION.value: {
        "backend": ["project_setup", "database", "integration"],
        "frontend": ["project_setup", "architecture", "ui_components", "layout"],
    },
    DomainPhase.AUTH_IDENTITY.value: {
        "backend": ["models", "routes", "controllers", "services", "security", "integration"],
        "frontend": ["pages_auth", "styling_integration"],
    },
    DomainPhase.ORG_RBAC.value: {
        "backend": ["models", "routes", "controllers", "services", "security"],
        "frontend": ["architecture", "layout", "pages_auth", "pages_core"],
    },
    DomainPhase.PROJECTS_WORKFLOWS.value: {
        "backend": ["models", "routes", "controllers", "services", "integration"],
        "frontend": ["pages_core", "styling_integration"],
    },
    DomainPhase.TASKS_EXECUTION.value: {
        "backend": ["models", "routes", "controllers", "services", "integration"],
        "frontend": ["pages_core", "styling_integration"],
    },
    DomainPhase.COMMUNICATION_REALTIME.value: {
        "backend": ["routes", "controllers", "services", "integration"],
        "frontend": ["pages_core", "styling_integration"],
    },
    DomainPhase.NOTIFICATIONS_INTEGRATIONS.value: {
        "backend": ["routes", "controllers", "services", "middleware", "integration"],
        "frontend": ["pages_core", "styling_integration"],
    },
    DomainPhase.ANALYTICS_REPORTING.value: {
        "backend": ["routes", "controllers", "services", "integration"],
        "frontend": ["pages_core", "styling_integration"],
    },
    DomainPhase.ADMIN_BILLING.value: {
        "backend": ["routes", "controllers", "services", "security", "integration"],
        "frontend": ["pages_core", "styling_integration"],
    },
    DomainPhase.EXPERIENCE_ACCESSIBILITY.value: {
        "backend": ["integration"],
        "frontend": ["ui_components", "layout", "styling_integration"],
    },
}


def _format_domain_name(domain_key: str) -> str:
    spec = ENTERPRISE_DOMAIN_SPECS.get(domain_key, {})
    return spec.get("name", domain_key)


def _sorted_required_domains(required_domains: Iterable[str]) -> List[str]:
    required_set = set(required_domains)
    return [domain for domain in DOMAIN_PHASE_ORDER if domain in required_set]


def detect_requested_subsystems(source_text: str) -> List[str]:
    lowered = (source_text or "").lower()
    requested: List[str] = []
    for adapter_key, adapter_spec in ADAPTER_PACKS.items():
        if any(keyword in lowered for keyword in adapter_spec.get("keywords", [])):
            requested.append(adapter_key)
    return requested


def build_domain_phase_plan(required_domains: Iterable[str]) -> List[Dict[str, Any]]:
    ordered_domains = _sorted_required_domains(required_domains)
    plan: List[Dict[str, Any]] = []
    for position, domain_key in enumerate(ordered_domains, start=1):
        spec = ENTERPRISE_DOMAIN_SPECS.get(domain_key, {})
        legacy = LEGACY_PHASE_COMPATIBILITY.get(domain_key, {})
        plan.append(
            {
                "step": position,
                "domain_key": domain_key,
                "domain_name": spec.get("name", domain_key),
                "priority": spec.get("priority", "medium"),
                "depends_on": [
                    dep for dep in DOMAIN_PHASE_DEPENDENCIES.get(domain_key, []) if dep in ordered_domains
                ],
                "legacy_backend_phases": legacy.get("backend", []),
                "legacy_frontend_phases": legacy.get("frontend", []),
                "vertical_slice_templates": list(VERTICAL_SLICE_TEMPLATE_SET),
                "required_gates": list(spec.get("required_gates", [])),
            }
        )
    return plan


def build_domain_feature_manifest(
    required_domains: Iterable[str],
    project_scope: Optional[Dict[str, Any]] = None,
    requested_subsystems: Optional[Iterable[str]] = None,
) -> Dict[str, Any]:
    project_scope = project_scope or {}
    requested_subsystems = set(requested_subsystems or [])
    ordered_domains = _sorted_required_domains(required_domains)

    manifest_domains: Dict[str, Dict[str, Any]] = {}
    for domain_key in ordered_domains:
        spec = deepcopy(ENTERPRISE_DOMAIN_SPECS.get(domain_key, {}))
        spec["domain_key"] = domain_key
        spec["required"] = True
        spec["vertical_slice_templates"] = list(VERTICAL_SLICE_TEMPLATE_SET)
        spec["legacy_phases"] = deepcopy(LEGACY_PHASE_COMPATIBILITY.get(domain_key, {}))
        spec["required_subsystems"] = sorted(
            set(spec.get("required_subsystems", [])) | {
                subsystem
                for subsystem in requested_subsystems
                if domain_key in ADAPTER_PACKS.get(subsystem, {}).get("domains", [])
            }
        )
        manifest_domains[domain_key] = spec

    required_gates: List[str] = []
    for domain_key in ordered_domains:
        required_gates.extend(manifest_domains[domain_key].get("required_gates", []))

    return {
        "generated_at": datetime.now().isoformat(),
        "project_scope": {
            "needs_backend": bool(project_scope.get("needs_backend")),
            "needs_frontend": bool(project_scope.get("needs_frontend")),
            "needs_database": bool(project_scope.get("needs_database")),
        },
        "required_domains": ordered_domains,
        "requested_subsystems": sorted(requested_subsystems),
        "domain_phase_plan": build_domain_phase_plan(ordered_domains),
        "required_contract_artifacts": [deepcopy(spec) for spec in CONTRACT_ARTIFACT_SPECS],
        "required_gates": sorted(set(required_gates)),
        "domains": manifest_domains,
    }


def build_adapter_plan(
    required_domains: Iterable[str],
    requested_subsystems: Optional[Iterable[str]] = None,
) -> Dict[str, Any]:
    ordered_domains = _sorted_required_domains(required_domains)
    requested_subsystems = set(requested_subsystems or [])

    adapters: Dict[str, Dict[str, Any]] = {}
    unsupported_subsystems = sorted(
        subsystem
        for subsystem in requested_subsystems
        if subsystem not in ADAPTER_PACKS
    )
    for adapter_key, adapter_spec in ADAPTER_PACKS.items():
        if adapter_key not in requested_subsystems and not any(
            adapter_key in ENTERPRISE_DOMAIN_SPECS.get(domain_key, {}).get("required_subsystems", [])
            or adapter_key in ENTERPRISE_DOMAIN_SPECS.get(domain_key, {}).get("required_integrations", [])
            for domain_key in ordered_domains
        ):
            continue
        adapters[adapter_key] = {
            "key": adapter_key,
            "name": adapter_spec.get("name", adapter_key),
            "domains": [
                domain_key
                for domain_key in adapter_spec.get("domains", [])
                if domain_key in ordered_domains
            ],
            "required_files": list(adapter_spec.get("required_files", [])),
            "required_config": list(adapter_spec.get("required_config", [])),
            "required_tests": list(adapter_spec.get("required_tests", [])),
        }

    return {
        "generated_at": datetime.now().isoformat(),
        "adapters": adapters,
        "unsupported_subsystems": unsupported_subsystems,
        "supported_subsystems": sorted(adapters),
    }


def build_generation_contract(
    feature_manifest: Dict[str, Any],
    project_scope: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    project_scope = project_scope or {}
    adapter_plan = build_adapter_plan(
        feature_manifest.get("required_domains", []),
        feature_manifest.get("requested_subsystems", []),
    )

    required_gates = sorted(set(feature_manifest.get("required_gates", [])))

    return {
        "generated_at": datetime.now().isoformat(),
        "mode": "contract_first",
        "project_scope": {
            "needs_backend": bool(project_scope.get("needs_backend")),
            "needs_frontend": bool(project_scope.get("needs_frontend")),
            "needs_database": bool(project_scope.get("needs_database")),
        },
        "required_domains": list(feature_manifest.get("required_domains", [])),
        "domain_phase_plan": deepcopy(feature_manifest.get("domain_phase_plan", [])),
        "contract_artifacts": [deepcopy(spec) for spec in CONTRACT_ARTIFACT_SPECS],
        "required_gates": required_gates,
        "adapter_plan": adapter_plan,
        "unsupported_subsystems": list(adapter_plan.get("unsupported_subsystems", [])),
        "vertical_slice_templates": list(VERTICAL_SLICE_TEMPLATE_SET),
        "codegen_policy": {
            "entity": "template",
            "dto_schema": "template",
            "service": "template",
            "controller_route": "template",
            "module": "template",
            "frontend_client": "template",
            "frontend_screens": "template",
            "tests": "template",
        },
    }


def to_graphql_type_name(domain_key: str) -> str:
    return "".join(part.capitalize() for part in domain_key.split("_"))


def generate_contract_artifacts(
    feature_manifest: Dict[str, Any],
    generation_contract: Dict[str, Any],
) -> Dict[str, str]:
    required_domains = feature_manifest.get("required_domains", [])
    domain_entries = feature_manifest.get("domains", {})
    adapter_plan = generation_contract.get("adapter_plan", {}).get("adapters", {})

    openapi_paths: Dict[str, Any] = {}
    for domain_key in required_domains:
        domain = domain_entries.get(domain_key, {})
        for endpoint in domain.get("required_endpoints", []):
            openapi_paths[endpoint] = {
                "get": {
                    "tags": [domain_key],
                    "summary": f"{_format_domain_name(domain_key)} endpoint",
                    "responses": {
                        "200": {"description": "Successful response"},
                    },
                }
            }

    graphql_lines = [
        "schema {",
        "  query: Query",
        "  mutation: Mutation",
        "}",
        "",
        "type Query {",
    ]
    for domain_key in required_domains:
        graphql_lines.append(f"  {domain_key}Summary: {to_graphql_type_name(domain_key)}Summary!")
    graphql_lines.extend(["}", "", "type Mutation {"])
    for domain_key in required_domains:
        graphql_lines.append(f"  sync{to_graphql_type_name(domain_key)}: Boolean!")
    graphql_lines.append("}")
    graphql_lines.append("")
    for domain_key in required_domains:
        graphql_name = to_graphql_type_name(domain_key)
        domain = domain_entries.get(domain_key, {})
        graphql_lines.append(f"type {graphql_name}Summary {{")
        graphql_lines.append("  id: ID!")
        graphql_lines.append("  status: String!")
        for entity_name in domain.get("required_entities", [])[:3]:
            field_name = entity_name[0].lower() + entity_name[1:]
            graphql_lines.append(f"  {field_name}Count: Int!")
        graphql_lines.append("}")
        graphql_lines.append("")

    permission_rows = []
    for domain_key in required_domains:
        domain = domain_entries.get(domain_key, {})
        for role in DEFAULT_PERMISSION_ROLES:
            permission_rows.append(
                {
                    "domain": domain_key,
                    "role": role,
                    "permissions": domain.get("required_endpoints", [])[:4],
                }
            )

    entity_relationships = []
    for domain_key in required_domains:
        domain = domain_entries.get(domain_key, {})
        entities = domain.get("required_entities", [])
        for index, entity_name in enumerate(entities):
            entity_relationships.append(
                {
                    "domain": domain_key,
                    "entity": entity_name,
                    "related_to": entities[index + 1] if index + 1 < len(entities) else None,
                }
            )

    event_catalog = []
    for domain_key in required_domains:
        domain = domain_entries.get(domain_key, {})
        for endpoint in domain.get("required_endpoints", [])[:3]:
            event_catalog.append(
                {
                    "domain": domain_key,
                    "event": f"{domain_key}.{endpoint.strip('/').replace('/', '.') or 'root'}.invoked",
                    "source": endpoint,
                }
            )

    storage_manifest = {
        "required_domains": required_domains,
        "requested_subsystems": feature_manifest.get("requested_subsystems", []),
        "adapters": adapter_plan,
    }

    return {
        "contracts/OPENAPI.json": json.dumps(
            {
                "openapi": "3.1.0",
                "info": {"title": "Generated Enterprise Contract", "version": "1.0.0"},
                "paths": openapi_paths,
                "tags": [{"name": domain_key} for domain_key in required_domains],
            },
            indent=2,
        ),
        "contracts/GRAPHQL_SCHEMA.graphql": "\n".join(graphql_lines).strip() + "\n",
        "contracts/PERMISSION_MATRIX.json": json.dumps(
            {"roles": DEFAULT_PERMISSION_ROLES, "rows": permission_rows},
            indent=2,
        ),
        "contracts/ENTITY_RELATIONSHIPS.json": json.dumps(
            {"entities": entity_relationships},
            indent=2,
        ),
        "contracts/EVENT_CATALOG.json": json.dumps({"events": event_catalog}, indent=2),
        "contracts/STORAGE_INTEGRATIONS.json": json.dumps(storage_manifest, indent=2),
    }


def validate_contract_artifacts(artifacts: Dict[str, str]) -> Dict[str, Any]:
    errors: List[str] = []
    validated: List[str] = []

    for spec in CONTRACT_ARTIFACT_SPECS:
        path = spec["path"]
        content = artifacts.get(path)
        if not content:
            errors.append(f"Missing contract artifact: {path}")
            continue

        try:
            if path.endswith(".json"):
                json.loads(content)
            elif path.endswith(".graphql"):
                if "type Query" not in content or "type Mutation" not in content:
                    raise ValueError("GraphQL schema missing Query/Mutation roots")
            validated.append(path)
        except Exception as exc:
            errors.append(f"{path}: {exc}")

    return {
        "generated_at": datetime.now().isoformat(),
        "passed": not errors,
        "validated_artifacts": validated,
        "errors": errors,
    }


def summarize_domain_feature_manifest(manifest: Dict[str, Any]) -> str:
    lines = [
        "# Domain Feature Manifest",
        "",
        f"- Generated: {manifest.get('generated_at', 'unknown')}",
        f"- Required domains: {len(manifest.get('required_domains', []))}",
        "",
    ]
    for domain_key in manifest.get("required_domains", []):
        domain = manifest.get("domains", {}).get(domain_key, {})
        lines.append(
            f"- `{domain_key}`: endpoints={len(domain.get('required_endpoints', []))}, "
            f"entities={len(domain.get('required_entities', []))}, "
            f"routes={len(domain.get('required_ui_routes', []))}, "
            f"tests={len(domain.get('required_tests', []))}"
        )
    return "\n".join(lines) + "\n"


def summarize_generation_contract(contract: Dict[str, Any]) -> str:
    lines = [
        "# Generation Contract",
        "",
        f"- Mode: {contract.get('mode', 'unknown')}",
        f"- Required domains: {len(contract.get('required_domains', []))}",
        f"- Required gates: {', '.join(contract.get('required_gates', [])) or 'none'}",
        "",
        "## Required Contract Artifacts",
    ]
    for artifact in contract.get("contract_artifacts", []):
        lines.append(f"- `{artifact['key']}` -> `{artifact['path']}`")
    lines.extend(["", "## Domain Phase Plan"])
    for step in contract.get("domain_phase_plan", []):
        dependencies = ", ".join(step.get("depends_on", [])) or "none"
        lines.append(f"- Step {step['step']}: `{step['domain_key']}` depends_on={dependencies}")
    return "\n".join(lines) + "\n"


def summarize_domain_phase_plan(plan: List[Dict[str, Any]]) -> str:
    lines = ["# Domain Phase Plan", ""]
    for step in plan:
        lines.append(
            f"- Step {step['step']}: `{step['domain_key']}` "
            f"(backend={', '.join(step.get('legacy_backend_phases', [])) or 'none'}; "
            f"frontend={', '.join(step.get('legacy_frontend_phases', [])) or 'none'})"
        )
    return "\n".join(lines) + "\n"
