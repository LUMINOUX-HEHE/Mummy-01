import json
import sys
from unittest.mock import MagicMock, patch

from mummy.core.appspec import (
    build_app_spec,
    build_certification_runtime_plan,
    compile_app_spec,
    execute_certification_runtime,
    resolve_module_packs,
    run_certification_pipeline,
    solve_module_pack_compatibility,
    validate_app_spec,
)
from mummy.core.domain_contracts import (
    build_adapter_plan,
    build_domain_feature_manifest,
    build_generation_contract,
)
from mummy.core.domain_code_generators import DomainSliceScaffolder
from mummy.core.enterprise_feature_matrix import build_enterprise_feature_matrix
from mummy.core.validation_gates import ValidationGates
from mummy.workflow_manager import WorkflowManager


ENTERPRISE_PROMPT = (
    "Build an enterprise project management and collaboration platform with "
    "RBAC, SSO, GraphQL, OpenAPI, Stripe, Redis, Elasticsearch, S3, audit logs, "
    "chat, notifications, analytics, and admin billing."
)

COMPREHENSIVE_ENTERPRISE_PROMPT = (
    "Build a comprehensive enterprise-grade project management and collaboration platform with "
    "multi-tenant organizations, teams, RBAC, OAuth, SSO, user profiles, avatars, email verification, "
    "password reset, projects, workflows, kanban, gantt, milestones, sprints, templates, archive, import/export, "
    "tasks, subtasks, dependencies, comments, mentions, attachments, time tracking, reminders, dashboards, "
    "burndown, burnup, velocity, workload, report builder, PDF and CSV exports, realtime chat, websocket channels, "
    "direct messages, typing indicators, read receipts, message search, pinning, voice, video, WebRTC, notifications, "
    "push notifications for web and mobile, digest options, Slack, Teams, admin panel, system health, billing, "
    "subscriptions, API keys, responsive design, "
    "dark mode, themes, branding, keyboard shortcuts, accessibility, i18n, rate limiting, background jobs, Docker, and CI/CD."
)


def test_appspec_compiler_pipeline_builds_certified_pack_graph():
    matrix = build_enterprise_feature_matrix(
        user_prompt=ENTERPRISE_PROMPT,
        project_scope={
            "needs_backend": True,
            "needs_frontend": True,
            "needs_database": True,
            "project_profile": "enterprise",
            "tech_stack": {
                "backend_framework": "nestjs",
                "frontend_framework": "react",
                "database": "postgres",
                "cache": "redis",
                "search": "elasticsearch",
                "storage": "s3",
            },
        },
    )

    app_spec = build_app_spec(
        user_prompt=ENTERPRISE_PROMPT,
        project_scope={
            "project_profile": "enterprise",
            "tech_stack": {
                "backend_framework": "nestjs",
                "frontend_framework": "react",
                "database": "postgres",
                "cache": "redis",
                "search": "elasticsearch",
                "storage": "s3",
            },
        },
        feature_manifest=matrix["feature_manifest"],
        generation_contract=matrix["generation_contract"],
        adapter_plan=matrix["adapter_plan"],
        recommended_templates={"frontend_template": "react-enterprise-shell", "backend_template": "nestjs-enterprise-platform"},
    )
    validation = validate_app_spec(app_spec)
    module_plan = resolve_module_packs(app_spec)
    compatibility = solve_module_pack_compatibility(app_spec, module_plan)
    compiler_plan = compile_app_spec(app_spec, module_plan, compatibility)
    certification = run_certification_pipeline(app_spec, module_plan, compatibility, compiler_plan)

    assert validation["passed"] is True
    assert "domain.auth_identity.v1" in module_plan["selected_pack_ids"]
    assert "adapter.graphql.v1" in module_plan["selected_pack_ids"]
    assert "adapter.sso.v1" in module_plan["selected_pack_ids"]
    assert "adapter.openapi.v1" in module_plan["selected_pack_ids"]
    assert compatibility["passed"] is True
    assert compiler_plan["passed"] is True
    assert certification["policy_report"]["passed"] is True
    assert certification["human_approval_gate"]["required"] is True


def test_refresh_feature_matrix_writes_appspec_compiler_artifacts(
    temp_project_root,
    mock_artifact_manager,
    mock_skills_manager,
    sample_config,
):
    ai_interface = MagicMock()
    ai_interface.clients = {"mock_provider": MagicMock()}

    with patch("mummy.workflow_manager.get_ai_interface", return_value=ai_interface):
        manager = WorkflowManager(str(temp_project_root))

    manager.artifact_manager = mock_artifact_manager
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    manager.ai_interface = ai_interface
    manager.original_prompt = ENTERPRISE_PROMPT
    manager.project_scope = manager._detect_project_scope(ENTERPRISE_PROMPT)
    mock_artifact_manager.write_artifact("planning/REQUIREMENTS.md", "# Requirements")
    mock_artifact_manager.write_artifact("planning/PROJECT_PLAN.md", "# Plan")
    mock_artifact_manager.write_artifact("architecture/ARCHITECTURE.md", "# Architecture")
    mock_artifact_manager.write_artifact("design/DESIGN_RESEARCH.md", "# Design")

    manager._refresh_enterprise_feature_matrix()

    assert mock_artifact_manager.artifact_exists("planning/APPSPEC.json")
    assert mock_artifact_manager.artifact_exists("planning/APPSPEC_VALIDATION.json")
    assert mock_artifact_manager.artifact_exists("planning/MODULE_PACK_PLAN.json")
    assert mock_artifact_manager.artifact_exists("planning/COMPATIBILITY_SOLUTION.json")
    assert mock_artifact_manager.artifact_exists("planning/COMPILER_PLAN.json")
    assert mock_artifact_manager.artifact_exists("planning/CERTIFICATION_PIPELINE.json")
    assert mock_artifact_manager.artifact_exists("planning/APP_COMPILER_TODO.json")
    assert mock_artifact_manager.artifact_exists("planning/GUARANTEE_ENVELOPE.json")
    assert mock_artifact_manager.artifact_exists("testing/CERTIFICATION_RUNTIME_PLAN.json")
    assert mock_artifact_manager.artifact_exists("testing/CERTIFICATION_RUNTIME.json")

    app_spec_validation = json.loads(mock_artifact_manager.read_artifact("planning/APPSPEC_VALIDATION.json"))
    compatibility = json.loads(mock_artifact_manager.read_artifact("planning/COMPATIBILITY_SOLUTION.json"))
    certification = json.loads(mock_artifact_manager.read_artifact("planning/CERTIFICATION_PIPELINE.json"))
    runtime_report = json.loads(mock_artifact_manager.read_artifact("testing/CERTIFICATION_RUNTIME.json"))
    assert app_spec_validation["passed"] is True
    assert compatibility["passed"] is True
    assert certification["policy_report"]["passed"] is True
    assert runtime_report["passed"] is True


def test_validation_gates_accept_appspec_compiler_artifacts(temp_project_root):
    artifact_root = temp_project_root / ".artifacts" / "planning"
    artifact_root.mkdir(parents=True, exist_ok=True)
    compiler_artifacts = {
        "APPSPEC.json": {"required_domains": ["auth_identity"], "integrations": [], "permissions": [], "entities": [], "workflows": [], "ui_modules": [], "deployment_targets": [], "contract_artifacts": [], "schema_version": "1.0", "compilation_mode": "appspec_compiler", "project_profile": "enterprise"},
        "APPSPEC_VALIDATION.json": {"passed": True, "errors": []},
        "MODULE_PACK_PLAN.json": {"selected_pack_ids": ["core.platform.foundation.v1"]},
        "COMPATIBILITY_SOLUTION.json": {"passed": True, "errors": []},
        "COMPILER_PLAN.json": {"passed": True, "mode": "appspec_compiler"},
        "CERTIFICATION_PIPELINE.json": {"policy_report": {"passed": True, "errors": []}},
    }
    for name, payload in compiler_artifacts.items():
        (artifact_root / name).write_text(json.dumps(payload, indent=2), encoding="utf-8")

    gates = ValidationGates()
    assert gates.validate_app_spec_artifacts(temp_project_root).passed is True
    assert gates.validate_module_pack_compatibility(temp_project_root).passed is True
    assert gates.validate_compiler_certification(temp_project_root).passed is True
    assert gates.validate_certification_runtime(temp_project_root).passed is True


def test_domain_scaffolder_emits_compiler_pack_artifacts(temp_project_root):
    matrix = build_enterprise_feature_matrix(
        user_prompt=ENTERPRISE_PROMPT,
        project_scope={
            "needs_backend": True,
            "needs_frontend": True,
            "needs_database": True,
            "project_profile": "enterprise",
            "tech_stack": {
                "backend_framework": "nestjs",
                "frontend_framework": "react",
                "database": "postgres",
                "cache": "redis",
                "search": "elasticsearch",
                "storage": "s3",
            },
        },
    )
    app_spec = build_app_spec(
        user_prompt=ENTERPRISE_PROMPT,
        project_scope={
            "project_profile": "enterprise",
            "tech_stack": {
                "backend_framework": "nestjs",
                "frontend_framework": "react",
                "database": "postgres",
                "cache": "redis",
                "search": "elasticsearch",
                "storage": "s3",
            },
        },
        feature_manifest=matrix["feature_manifest"],
        generation_contract=matrix["generation_contract"],
        adapter_plan=matrix["adapter_plan"],
        recommended_templates={"frontend_template": "react-enterprise-shell", "backend_template": "nestjs-enterprise-platform"},
    )
    module_plan = resolve_module_packs(app_spec)
    compatibility = solve_module_pack_compatibility(app_spec, module_plan)
    compiler_plan = compile_app_spec(app_spec, module_plan, compatibility)

    def tracked_write(full_path, content, _relative_path):
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding="utf-8")

    (temp_project_root / "backend").mkdir(parents=True, exist_ok=True)
    (temp_project_root / "backend" / "package.json").write_text(
        json.dumps({"scripts": {"test": "jest"}}, indent=2),
        encoding="utf-8",
    )

    scaffolder = DomainSliceScaffolder(temp_project_root, tracked_write)
    materialized = scaffolder.scaffold(
        feature_manifest=matrix["feature_manifest"],
        tech_stack={"backend_framework": "nestjs", "frontend_framework": "react"},
        app_spec=app_spec,
        module_pack_plan=module_plan,
        compiler_plan=compiler_plan,
    )

    assert "planning/auth_identity.modulepack.json" in materialized
    assert "planning/adapters/graphql.json" in materialized
    assert "planning/GOLDEN_FIXTURES.json" in materialized
    assert (temp_project_root / "frontend" / "src" / "features" / "chat" / "useChatSocket.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "chat" / "chat.gateway.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "projects" / "dto" / "projects-summary.dto.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "billing" / "stripe.adapter.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "integrations" / "slack.adapter.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "auth" / "sso" / "sso.service.ts").exists()
    assert (temp_project_root / "backend" / "src" / "openapi" / "openapi.module.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "auth" / "recovery" / "password-reset.service.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "auth" / "preferences" / "user-preferences.service.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "projects" / "project-import-export.service.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "chat" / "presence.service.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "chat" / "direct-messages.service.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "notifications" / "digest.service.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "notifications" / "push-subscriptions.service.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "analytics" / "report-builder.service.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "analytics" / "csv-export.service.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "admin" / "audit-log.service.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "admin" / "subscription-management.service.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "admin" / "user-bulk-actions.service.ts").exists()
    assert (temp_project_root / "backend" / "src" / "infrastructure" / "throttling" / "rate-limit.guard.ts").exists()
    assert (temp_project_root / "backend" / "test" / "integration" / "platform_contracts_integration.spec.ts").exists()
    assert (temp_project_root / "backend" / "test" / "e2e" / "certified_enterprise_e2e.spec.ts").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "projects" / "components" / "GanttTimeline.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "projects" / "components" / "KanbanBoard.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "chat" / "components" / "PinnedMessagesPanel.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "chat" / "components" / "DirectMessagePanel.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "chat" / "components" / "CallControls.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "notifications" / "components" / "NotificationCenter.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "notifications" / "components" / "PushNotificationSettings.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "reports" / "components" / "ReportBuilder.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "analytics" / "components" / "WorkloadDistributionChart.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "admin" / "components" / "SystemHealthPanel.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "admin" / "components" / "AuditLogTable.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "admin" / "components" / "UserBulkActionsPanel.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "platform" / "theme" / "ThemeProvider.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "auth" / "components" / "AvatarUploader.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "pages" / "auth" / "EmailVerificationPage.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "platform" / "accessibility" / "AccessibilityAnnouncer.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "i18n" / "index.ts").exists()
    assert (temp_project_root / "backend" / "test" / "adapters" / "billing_admin_tests.spec.ts").exists()
    assert (temp_project_root / "backend" / "test" / "capabilities" / "projects_capabilities.spec.ts").exists()
    assert "STRIPE_SECRET_KEY=" in (temp_project_root / "backend" / ".env.example").read_text(encoding="utf-8")
    backend_package = json.loads((temp_project_root / "backend" / "package.json").read_text(encoding="utf-8"))
    assert backend_package["scripts"]["test:platform"] == "jest --runInBand test/domain/tenant_isolation_tests.spec.ts"
    assert backend_package["scripts"]["test:unit"] == "jest --runInBand test/domain/tenant_isolation_tests.spec.ts"
    assert backend_package["scripts"]["test:billing"] == "jest --runInBand test/domain/billing_admin_tests.spec.ts"
    assert backend_package["scripts"]["test:projects"] == "jest --runInBand test/domain/project_workflow_tests.spec.ts"
    assert backend_package["scripts"]["test:tasks"] == "jest --runInBand test/domain/task_dependency_tests.spec.ts"
    assert backend_package["scripts"]["test:experience"] == "jest --runInBand test/domain/experience_accessibility_tests.spec.ts"
    assert backend_package["scripts"]["test:integration"] == "jest --runInBand test/integration/platform_contracts_integration.spec.ts"
    assert backend_package["scripts"]["test:e2e"] == "jest --runInBand test/e2e/certified_enterprise_e2e.spec.ts"
    assert "test:sso" in backend_package["scripts"]
    assert "test:openapi" in backend_package["scripts"]


def test_domain_scaffolder_merges_shared_adapter_files_and_configs(temp_project_root):
    def tracked_write(full_path, content, _relative_path):
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding="utf-8")

    (temp_project_root / "backend").mkdir(parents=True, exist_ok=True)
    (temp_project_root / "backend" / "package.json").write_text(
        json.dumps({"scripts": {"test": "jest"}}, indent=2),
        encoding="utf-8",
    )

    scaffolder = DomainSliceScaffolder(temp_project_root, tracked_write)
    scaffolder.scaffold(
        feature_manifest={"required_domains": [], "domains": {}},
        tech_stack={"backend_framework": "nestjs", "frontend_framework": "react"},
        app_spec={
            "integrations": [
                {"name": "slack"},
                {"name": "teams"},
                {"name": "s3"},
                {"name": "gcs"},
                {"name": "webrtc"},
            ]
        },
        module_pack_plan={},
        compiler_plan={},
    )

    notifications_service = (
        temp_project_root / "backend" / "src" / "modules" / "notifications" / "notification-delivery.service.ts"
    ).read_text(encoding="utf-8")
    attachments_service = (
        temp_project_root / "backend" / "src" / "modules" / "attachments" / "attachments.service.ts"
    ).read_text(encoding="utf-8")
    backend_env = (temp_project_root / "backend" / ".env.example").read_text(encoding="utf-8")
    frontend_env = (temp_project_root / "frontend" / ".env.example").read_text(encoding="utf-8")
    backend_package = json.loads((temp_project_root / "backend" / "package.json").read_text(encoding="utf-8"))

    assert "slack" in notifications_service and "teams" in notifications_service
    assert "s3" in attachments_service and "gcs" in attachments_service
    assert (temp_project_root / "frontend" / "src" / "features" / "chat" / "webrtc" / "useWebRtc.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "chat" / "webrtc-signaling.gateway.ts").exists()
    assert (temp_project_root / "backend" / "test" / "adapters" / "notification_provider_tests.spec.ts").exists()
    assert (temp_project_root / "backend" / "test" / "adapters" / "attachment_storage_gate.spec.ts").exists()
    assert "SLACK_BOT_TOKEN=" in backend_env
    assert "TEAMS_APP_ID=" in backend_env
    assert "AWS_ACCESS_KEY_ID=" in backend_env
    assert "GCS_SERVICE_ACCOUNT_JSON=" in backend_env
    assert "VITE_WEBRTC_SIGNALING_URL=" in frontend_env
    assert "test:attachments" in backend_package["scripts"]
    assert "test:webrtc" in backend_package["scripts"]


def test_certification_runtime_executes_override_command(temp_project_root):
    artifacts_root = temp_project_root / ".artifacts" / "testing"
    artifacts_root.mkdir(parents=True, exist_ok=True)
    override_payload = {
        "compile": {
            "command": [sys.executable, "-c", "import sys; sys.exit(0)"],
            "cwd": str(temp_project_root),
        }
    }
    (artifacts_root / "CERTIFICATION_RUNTIME_COMMANDS.json").write_text(
        json.dumps(override_payload, indent=2),
        encoding="utf-8",
    )

    runtime_plan = build_certification_runtime_plan(
        temp_project_root,
        {"mode": "appspec_compiler"},
        {"stages": [{"name": "compile", "blocking": True}]},
    )
    runtime_report = execute_certification_runtime(temp_project_root, runtime_plan)

    assert runtime_plan["runtime_stages"][0]["source"] == "override"
    assert runtime_report["passed"] is True


def test_certification_runtime_discovers_multi_command_stage_bundles(temp_project_root):
    backend_dir = temp_project_root / "backend"
    frontend_dir = temp_project_root / "frontend"
    backend_dir.mkdir(parents=True, exist_ok=True)
    frontend_dir.mkdir(parents=True, exist_ok=True)
    (backend_dir / "package.json").write_text(
        json.dumps(
            {
                "scripts": {
                    "build": "echo backend-build",
                    "lint": "echo backend-lint",
                    "migration:run": "echo backend-migrate",
                    "test:unit": "echo unit",
                    "test:platform": "echo platform",
                    "test:oauth": "echo oauth",
                    "test:projects": "echo projects",
                    "test:tasks": "echo tasks",
                    "test:billing": "echo billing",
                    "test:experience": "echo experience",
                    "test:integration": "echo integration",
                    "test:e2e": "echo e2e",
                }
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (frontend_dir / "package.json").write_text(
        json.dumps(
            {
                "scripts": {
                    "build": "echo frontend-build",
                    "lint": "echo frontend-lint",
                }
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    runtime_plan = build_certification_runtime_plan(
        temp_project_root,
        {
            "mode": "appspec_compiler",
            "ordered_packs": [
                "domain.platform_foundation.v1",
                "domain.auth_identity.v1",
                "domain.projects_workflows.v1",
                "domain.tasks_execution.v1",
                "domain.admin_billing.v1",
                "domain.experience_accessibility.v1",
                "adapter.stripe.v1",
            ],
        },
        {
            "stages": [
                {"name": "compile", "blocking": True},
                {"name": "migrations", "blocking": True},
                {"name": "static_analysis", "blocking": True},
                {"name": "unit_tests", "blocking": True},
                {"name": "domain_tests", "blocking": True},
                {"name": "integration_tests", "blocking": True},
                {"name": "adapter_tests", "blocking": True},
                {"name": "e2e_tests", "blocking": True},
            ]
        },
    )

    compile_stage = runtime_plan["runtime_stages"][0]
    migrations_stage = runtime_plan["runtime_stages"][1]
    static_analysis_stage = runtime_plan["runtime_stages"][2]
    unit_tests_stage = runtime_plan["runtime_stages"][3]
    domain_tests_stage = runtime_plan["runtime_stages"][4]
    integration_tests_stage = runtime_plan["runtime_stages"][5]
    adapter_tests_stage = runtime_plan["runtime_stages"][6]
    e2e_tests_stage = runtime_plan["runtime_stages"][7]

    assert compile_stage["source"] == "package_script_bundle"
    assert len(compile_stage["commands"]) == 2
    assert migrations_stage["command"] == ["npm", "run", "migration:run"]
    assert static_analysis_stage["source"] == "package_script_bundle"
    assert len(static_analysis_stage["commands"]) == 2
    assert unit_tests_stage["command"] == ["npm", "run", "test:unit"]
    assert [command["script"] for command in domain_tests_stage["commands"]] == [
        "test:platform",
        "test:oauth",
        "test:projects",
        "test:tasks",
        "test:billing",
        "test:experience",
    ]
    assert integration_tests_stage["command"] == ["npm", "run", "test:integration"]
    assert adapter_tests_stage["command"] == ["npm", "run", "test:billing"]
    assert e2e_tests_stage["command"] == ["npm", "run", "test:e2e"]


def test_certification_runtime_executes_multi_command_override(temp_project_root):
    artifacts_root = temp_project_root / ".artifacts" / "testing"
    artifacts_root.mkdir(parents=True, exist_ok=True)
    override_payload = {
        "compile": {
            "commands": [
                {
                    "command": [sys.executable, "-c", "import sys; sys.exit(0)"],
                    "cwd": ".",
                    "label": "first",
                },
                {
                    "command": [sys.executable, "-c", "import sys; sys.exit(0)"],
                    "cwd": ".",
                    "label": "second",
                },
            ]
        }
    }
    (artifacts_root / "CERTIFICATION_RUNTIME_COMMANDS.json").write_text(
        json.dumps(override_payload, indent=2),
        encoding="utf-8",
    )

    runtime_plan = build_certification_runtime_plan(
        temp_project_root,
        {"mode": "appspec_compiler"},
        {"stages": [{"name": "compile", "blocking": True}]},
    )
    runtime_report = execute_certification_runtime(temp_project_root, runtime_plan)

    assert runtime_report["passed"] is True
    assert len(runtime_report["results"][0]["command_results"]) == 2


def test_unknown_requested_subsystems_fail_appspec_validation():
    feature_manifest = build_domain_feature_manifest(
        ["platform_foundation"],
        project_scope={"needs_backend": True, "needs_frontend": True, "needs_database": True},
        requested_subsystems=["oauth", "unknown_enterprise_magic"],
    )
    generation_contract = build_generation_contract(
        feature_manifest,
        project_scope={"needs_backend": True, "needs_frontend": True, "needs_database": True},
    )
    adapter_plan = build_adapter_plan(
        feature_manifest.get("required_domains", []),
        feature_manifest.get("requested_subsystems", []),
    )

    app_spec = build_app_spec(
        user_prompt="Build a platform with oauth and unknown_enterprise_magic",
        project_scope={"project_profile": "enterprise", "tech_stack": {"backend_framework": "nestjs", "frontend_framework": "react"}},
        feature_manifest=feature_manifest,
        generation_contract=generation_contract,
        adapter_plan=adapter_plan,
        recommended_templates={},
    )
    validation = validate_app_spec(app_spec)

    assert "unknown_enterprise_magic" in app_spec["unsupported_subsystems"]
    assert validation["passed"] is False
    assert any("unsupported requested subsystems" in error for error in validation["errors"])


def test_domain_scaffolder_emits_richer_capability_bundles_for_comprehensive_prompt(temp_project_root):
    matrix = build_enterprise_feature_matrix(
        user_prompt=COMPREHENSIVE_ENTERPRISE_PROMPT,
        project_scope={
            "needs_backend": True,
            "needs_frontend": True,
            "needs_database": True,
            "project_profile": "enterprise",
            "tech_stack": {
                "backend_framework": "nestjs",
                "frontend_framework": "react",
                "database": "postgres",
                "cache": "redis",
                "search": "elasticsearch",
                "storage": "s3",
            },
        },
    )
    app_spec = build_app_spec(
        user_prompt=COMPREHENSIVE_ENTERPRISE_PROMPT,
        project_scope={
            "project_profile": "enterprise",
            "tech_stack": {
                "backend_framework": "nestjs",
                "frontend_framework": "react",
                "database": "postgres",
                "cache": "redis",
                "search": "elasticsearch",
                "storage": "s3",
            },
        },
        feature_manifest=matrix["feature_manifest"],
        generation_contract=matrix["generation_contract"],
        adapter_plan=matrix["adapter_plan"],
        recommended_templates={"frontend_template": "react-enterprise-shell", "backend_template": "nestjs-enterprise-platform"},
    )
    module_plan = resolve_module_packs(app_spec)
    compatibility = solve_module_pack_compatibility(app_spec, module_plan)
    compiler_plan = compile_app_spec(app_spec, module_plan, compatibility)
    assert "adapter.push.v1" in module_plan["selected_pack_ids"]

    def tracked_write(full_path, content, _relative_path):
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding="utf-8")

    (temp_project_root / "backend").mkdir(parents=True, exist_ok=True)
    (temp_project_root / "backend" / "package.json").write_text(
        json.dumps({"scripts": {"test": "jest"}}, indent=2),
        encoding="utf-8",
    )

    scaffolder = DomainSliceScaffolder(temp_project_root, tracked_write)
    scaffolder.scaffold(
        feature_manifest=matrix["feature_manifest"],
        tech_stack={"backend_framework": "nestjs", "frontend_framework": "react"},
        app_spec=app_spec,
        module_pack_plan=module_plan,
        compiler_plan=compiler_plan,
    )

    assert (temp_project_root / "backend" / "src" / "modules" / "tasks" / "time-tracking.service.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "tasks" / "task-comments.service.ts").exists()
    assert (temp_project_root / "backend" / "src" / "modules" / "notifications" / "push" / "push.service.ts").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "tasks" / "components" / "TaskCommentsPanel.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "tasks" / "components" / "TimeTracker.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "tasks" / "components" / "AttachmentPreviewPanel.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "notifications" / "push" / "usePushNotifications.ts").exists()
    assert (temp_project_root / "frontend" / "public" / "push-sw.js").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "chat" / "components" / "CallControls.tsx").exists()
    assert (temp_project_root / "frontend" / "src" / "features" / "chat" / "webrtc" / "useWebRtc.ts").exists()
    assert (temp_project_root / "backend" / "test" / "adapters" / "push_notification_tests.spec.ts").exists()
    assert "PUSH_FCM_PROJECT_ID=" in (temp_project_root / "backend" / ".env.example").read_text(encoding="utf-8")
    assert "VITE_PUSH_PUBLIC_KEY=" in (temp_project_root / "frontend" / ".env.example").read_text(encoding="utf-8")
    backend_package = json.loads((temp_project_root / "backend" / "package.json").read_text(encoding="utf-8"))
    assert "test:push" in backend_package["scripts"]
    assert "test:webrtc" in backend_package["scripts"]
    assert "test:unit" in backend_package["scripts"]
    assert "test:tasks" in backend_package["scripts"]
    assert "test:experience" in backend_package["scripts"]
    assert "test:e2e" in backend_package["scripts"]
    assert (temp_project_root / "backend" / "test" / "capabilities" / "tasks_capabilities.spec.ts").exists()
