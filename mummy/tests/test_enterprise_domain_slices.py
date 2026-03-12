import json
from unittest.mock import MagicMock, patch

from mummy.core.enterprise_feature_matrix import (
    build_guarantee_envelope,
    build_domain_delivery_plan,
    build_enterprise_feature_matrix,
    build_feature_status_matrix,
)
from mummy.workflow_manager import BackendPhase, WorkflowManager


def _make_manager(temp_project_root, mock_artifact_manager, mock_skills_manager, sample_config):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.project_scope = {
        "needs_backend": True,
        "needs_frontend": True,
        "needs_database": True,
        "tech_stack": {
            "backend_framework": "nestjs",
            "frontend_framework": "react",
        },
    }
    manager.original_prompt = (
        "Build a multi-tenant enterprise work management platform with authentication, "
        "organizations, teams, RBAC, projects, workflows, tasks, chat, notifications, "
        "analytics, reports, audit logs, API keys, and Stripe billing."
    )
    return manager


def test_domain_delivery_plan_orders_required_domains():
    matrix = build_enterprise_feature_matrix(
        user_prompt=(
            "Build a multi-tenant enterprise work management platform with authentication, "
            "organizations, teams, RBAC, projects, workflows, tasks, chat, notifications, "
            "analytics, reports, audit logs, API keys, and Stripe billing."
        ),
        project_scope={
            "needs_backend": True,
            "needs_frontend": True,
            "needs_database": True,
        },
    )

    delivery_plan = build_domain_delivery_plan(matrix)
    backend_order = [step["domain_key"] for step in delivery_plan["backend"]]

    assert backend_order[:5] == [
        "platform_foundation",
        "auth_identity",
        "org_rbac",
        "projects_workflows",
        "tasks_execution",
    ]
    assert "analytics_reporting" in backend_order
    assert "admin_billing" in backend_order

    status_matrix = build_feature_status_matrix(matrix)
    assert status_matrix["domain_statuses"]["auth_identity"]["planned"] is True
    assert status_matrix["domain_statuses"]["auth_identity"]["files_generated"] is False
    assert status_matrix["summary"]["planned"] == len(status_matrix["required_domains"])


def test_refresh_enterprise_feature_matrix_writes_delivery_and_status_artifacts(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    manager = _make_manager(
        temp_project_root,
        mock_artifact_manager,
        mock_skills_manager,
        sample_config,
    )
    mock_artifact_manager.write_artifact(
        "planning/REQUIREMENTS.md",
        "# Requirements\nAuth, organizations, RBAC, projects, tasks, chat, analytics, Stripe billing.",
    )
    mock_artifact_manager.write_artifact(
        "planning/PROJECT_PLAN.md",
        "# Plan\nIdentity first, then workspace and projects, then tasks, chat, analytics, and billing.",
    )
    mock_artifact_manager.write_artifact(
        "architecture/ARCHITECTURE.md",
        "# Architecture\nNestJS backend, React frontend, PostgreSQL, websockets, audit logs.",
    )
    mock_artifact_manager.write_artifact(
        "design/DESIGN_RESEARCH.md",
        "# Design\nAccessible enterprise theming and responsive layouts.",
    )

    manager._refresh_enterprise_feature_matrix()

    assert mock_artifact_manager.artifact_exists("planning/DOMAIN_DELIVERY_PLAN.json")
    assert mock_artifact_manager.artifact_exists("planning/DOMAIN_DELIVERY_PLAN.md")
    assert mock_artifact_manager.artifact_exists("planning/DOMAIN_PHASE_PLAN.json")
    assert mock_artifact_manager.artifact_exists("planning/DOMAIN_FEATURE_MANIFEST.json")
    assert mock_artifact_manager.artifact_exists("planning/GENERATION_CONTRACT.json")
    assert mock_artifact_manager.artifact_exists("planning/ADAPTER_PLAN.json")
    assert mock_artifact_manager.artifact_exists("planning/TEMPLATE_SCOPE_POLICY.json")
    assert mock_artifact_manager.artifact_exists("planning/TEMPLATE_SCOPE_POLICY.md")
    assert mock_artifact_manager.artifact_exists("planning/ENTERPRISE_CAPABILITY_COVERAGE.json")
    assert mock_artifact_manager.artifact_exists("planning/ENTERPRISE_CAPABILITY_COVERAGE.md")
    assert mock_artifact_manager.artifact_exists("planning/GUARANTEE_ENVELOPE.json")
    assert mock_artifact_manager.artifact_exists("planning/GUARANTEE_ENVELOPE.md")
    assert mock_artifact_manager.artifact_exists("planning/FEATURE_STATUS_MATRIX.json")
    assert mock_artifact_manager.artifact_exists("planning/FEATURE_STATUS_MATRIX.md")
    assert mock_artifact_manager.artifact_exists("contracts/OPENAPI.json")
    assert mock_artifact_manager.artifact_exists("contracts/GRAPHQL_SCHEMA.graphql")
    assert mock_artifact_manager.artifact_exists("contracts/CONTRACT_VALIDATION.json")

    status_matrix = json.loads(
        mock_artifact_manager.read_artifact("planning/FEATURE_STATUS_MATRIX.json")
    )
    assert status_matrix["domain_statuses"]["auth_identity"]["planned"] is True
    assert status_matrix["domain_statuses"]["admin_billing"]["verified"] is False
    assert status_matrix["domain_statuses"]["auth_identity"]["contract_artifacts_validated"] is True

    generation_contract = json.loads(
        mock_artifact_manager.read_artifact("planning/GENERATION_CONTRACT.json")
    )
    guarantee_envelope = json.loads(
        mock_artifact_manager.read_artifact("planning/GUARANTEE_ENVELOPE.json")
    )
    assert generation_contract["mode"] == "contract_first"
    assert "platform_foundation_gate" in generation_contract["required_gates"]
    assert "oauth_gate" in generation_contract["required_gates"]
    assert "project_workflow_gate" in generation_contract["required_gates"]
    assert guarantee_envelope["guarantee_level"] in {
        "scoped_enterprise_guarantee",
        "conditional_enterprise_guarantee",
    }
    assert "native mobile app delivery" in guarantee_envelope["explicit_non_goals"]


def test_enterprise_feature_matrix_classifies_capability_coverage():
    matrix = build_enterprise_feature_matrix(
        user_prompt=(
            "Build an enterprise collaboration platform with multi-tenant RBAC, OAuth, "
            "SSO, GraphQL, OpenAPI, Stripe, Redis, Elasticsearch, S3, push notifications, "
            "mobile notifications, audit logs, and WebRTC."
        ),
        project_scope={
            "needs_backend": True,
            "needs_frontend": True,
            "needs_database": True,
        },
    )

    coverage = matrix["capability_coverage"]
    requested_keys = {item["key"] for item in coverage["requested"]}

    assert "multi_tenant_rbac" in requested_keys
    assert "oauth_authentication" in requested_keys
    assert "sso_authentication" in requested_keys
    assert "push_notifications" in requested_keys
    assert "api_contracts" in requested_keys
    assert "push_notifications" in coverage["ready_requested"]


def test_enterprise_feature_matrix_marks_platform_and_experience_capabilities_ready():
    matrix = build_enterprise_feature_matrix(
        user_prompt=(
            "Build an enterprise collaboration suite with user profiles, avatar upload, email verification, password reset, "
            "projects, workflow design, templates, import/export, tasks, time tracking, comments, attachments, "
            "dashboards, report builder, PDF and CSV exports, realtime chat, direct messages, typing indicators, "
            "voice, video, WebRTC, message search, notification center, push notifications, digest options, audit logs, "
            "billing, API keys, responsive UI, "
            "dark/light mode, themes, branding, keyboard shortcuts, accessibility, i18n, rate limiting, background jobs, "
            "OpenAPI, and comprehensive test coverage with unit, integration, and e2e suites."
        ),
        project_scope={
            "needs_backend": True,
            "needs_frontend": True,
            "needs_database": True,
        },
    )

    coverage = matrix["capability_coverage"]

    assert "user_profiles_and_recovery" in coverage["ready_requested"]
    assert "project_workflows" in coverage["ready_requested"]
    assert "project_templates_and_import_export" in coverage["ready_requested"]
    assert "task_execution_suite" in coverage["ready_requested"]
    assert "task_comments_and_attachments" in coverage["ready_requested"]
    assert "time_tracking" in coverage["ready_requested"]
    assert "analytics_dashboards" in coverage["ready_requested"]
    assert "report_builder_exports" in coverage["ready_requested"]
    assert "realtime_chat" in coverage["ready_requested"]
    assert "chat_presence_experience" in coverage["ready_requested"]
    assert "voice_video_calls" in coverage["ready_requested"]
    assert "notification_delivery" in coverage["ready_requested"]
    assert "push_notifications" in coverage["ready_requested"]
    assert "admin_operations" in coverage["ready_requested"]
    assert "enterprise_ui_accessibility" in coverage["ready_requested"]
    assert "rate_limiting" in coverage["ready_requested"]
    assert "background_jobs" in coverage["ready_requested"]
    assert "comprehensive_test_coverage" in coverage["ready_requested"]


def test_build_guarantee_envelope_promotes_scoped_enterprise_claim():
    matrix = build_enterprise_feature_matrix(
        user_prompt=(
            "Build a comprehensive enterprise-grade project management and collaboration platform with "
            "multi-tenant organizations, RBAC, OAuth, SSO, user profiles, email verification, password reset, "
            "projects, workflows, kanban, gantt, templates, import/export, tasks, comments, time tracking, "
            "analytics, reports, realtime chat, voice, video, WebRTC, notification center, push notifications, "
            "audit logs, billing, API keys, responsive UI, i18n, rate limiting, background jobs, OpenAPI, "
            "and comprehensive test coverage with unit, integration, and e2e suites."
        ),
        project_scope={
            "needs_backend": True,
            "needs_frontend": True,
            "needs_database": True,
            "project_profile": "enterprise",
            "tech_stack": {
                "backend_framework": "nestjs",
                "frontend_framework": "react",
                "database": "postgres",
            },
        },
    )

    guarantee_envelope = build_guarantee_envelope(
        matrix,
        certification_pipeline={
            "policy_report": {"passed": True},
            "human_approval_gate": {"required": True},
        },
        certification_runtime={"passed": True},
        project_scope={
            "project_profile": "enterprise",
            "tech_stack": {
                "backend_framework": "nestjs",
                "frontend_framework": "react",
                "database": "postgres",
            },
        },
    )

    assert guarantee_envelope["guarantee_level"] == "scoped_enterprise_guarantee"
    assert guarantee_envelope["certification_policy_passed"] is True
    assert guarantee_envelope["certification_runtime_passed"] is True
    assert guarantee_envelope["partial_capabilities"] == []
    assert guarantee_envelope["unsupported_capabilities"] == []


def test_update_feature_status_matrix_preserves_progress_across_refresh(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    manager = _make_manager(
        temp_project_root,
        mock_artifact_manager,
        mock_skills_manager,
        sample_config,
    )
    manager._refresh_enterprise_feature_matrix()

    todo_path = "coding/backend_security_TODO.json"
    mock_artifact_manager.write_artifact(
        todo_path,
        json.dumps(
            {
                "phase": "Security Layer",
                "todo_items": [
                    {
                        "file_path": "backend/src/modules/auth/guards/jwt-auth.guard.ts",
                        "purpose": "JWT auth guard",
                        "dependencies": [],
                        "priority": "high",
                        "domain_tags": ["auth_identity"],
                    }
                ],
                "summary": "Create auth security files",
            },
            indent=2,
        ),
    )

    manager._update_feature_status_matrix(
        ["auth_identity"],
        phase_type="backend",
        phase_name="security",
        todo_artifact=todo_path,
        materialized_files=["backend/src/modules/auth/guards/jwt-auth.guard.ts"],
    )

    manager._refresh_enterprise_feature_matrix()
    status_matrix = json.loads(
        mock_artifact_manager.read_artifact("planning/FEATURE_STATUS_MATRIX.json")
    )
    auth_status = status_matrix["domain_statuses"]["auth_identity"]

    assert auth_status["files_generated"] is True
    assert "security" in auth_status["backend_phases_completed"]
    assert "backend/src/modules/auth/guards/jwt-auth.guard.ts" in auth_status["materialized_files"]


def test_small_multi_domain_todos_split_into_domain_batches(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    manager = _make_manager(
        temp_project_root,
        mock_artifact_manager,
        mock_skills_manager,
        sample_config,
    )

    todo_path = "coding/backend_services_TODO.json"
    mock_artifact_manager.write_artifact(
        todo_path,
        json.dumps(
            {
                "phase": "Business Logic Services",
                "todo_items": [
                    {
                        "file_path": "backend/src/modules/auth/auth.service.ts",
                        "purpose": "Auth service",
                        "dependencies": [],
                        "priority": "high",
                        "domain_tags": ["auth_identity"],
                    },
                    {
                        "file_path": "backend/src/modules/projects/projects.service.ts",
                        "purpose": "Projects service",
                        "dependencies": [],
                        "priority": "high",
                        "domain_tags": ["projects_workflows"],
                    },
                    {
                        "file_path": "backend/src/modules/tasks/tasks.service.ts",
                        "purpose": "Tasks service",
                        "dependencies": [],
                        "priority": "high",
                        "domain_tags": ["tasks_execution"],
                    },
                ],
                "summary": "Create domain services",
            },
            indent=2,
        ),
    )

    batch_contexts = manager._build_phase_todo_batch_contexts(
        "backend",
        BackendPhase.SERVICES,
        {},
        todo_path,
    )

    assert len(batch_contexts) == 3
    for batch_context in batch_contexts:
        payload = json.loads(batch_context["current_phase_todo"])
        batch_domains = payload["batch_domains"]
        assert len(batch_domains) == 1
        assert batch_context["current_batch_domains"] == batch_domains
        assert len(batch_context["phase_feature_focus"]["focused_domains"]) == 1
        assert all(
            slice_entry["domain_key"] in batch_domains
            for slice_entry in batch_context["phase_domain_slices"]
        )
