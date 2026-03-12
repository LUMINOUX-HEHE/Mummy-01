import json
from unittest.mock import MagicMock, patch

import pytest

from mummy.core.profile_stack_catalog import (
    ProjectProfile,
    detect_project_profile,
    infer_prompt_execution_scope,
    resolve_profile_stack,
)
from mummy.workflow_manager import WorkflowManager, WorkflowException


def test_detect_project_profile_enterprise_prompt():
    prompt = "Build an enterprise multi-tenant SaaS with RBAC, SSO, audit logs, Stripe, Elasticsearch, and WebRTC."
    assert detect_project_profile(prompt) == ProjectProfile.ENTERPRISE.value


def test_resolve_profile_stack_rejects_unsupported_framework():
    resolution = resolve_profile_stack(
        user_prompt="Build an enterprise platform with Django backend and Vue frontend",
        profile=ProjectProfile.ENTERPRISE.value,
        detected_tech_stack={
            "frontend_framework": "vue",
            "backend_framework": "django",
        },
    )

    assert resolution["unsupported_requests"]
    assert any("django" in issue or "vue" in issue for issue in resolution["unsupported_requests"])


def test_workflow_manager_detects_enterprise_profile_and_supported_stack(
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

    scope = manager._detect_project_scope(
        "Build an enterprise project management platform with SSO, GraphQL, Stripe, Redis, Elasticsearch, and AWS S3."
    )

    assert scope["project_profile"] == ProjectProfile.ENTERPRISE.value
    assert scope["tech_stack"]["backend_framework"] == "nestjs"
    assert scope["tech_stack"]["frontend_framework"] == "react"
    assert scope["tech_stack"]["storage"] == "s3"
    assert scope["unsupported_requests"] == []


def test_workflow_manager_rejects_unsupported_stack_request(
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

    with pytest.raises(WorkflowException):
        manager.project_scope = manager._detect_project_scope(
            "Build an enterprise collaboration app with Laravel backend and Angular frontend."
        )
        if manager.project_scope.get("unsupported_requests"):
            raise WorkflowException("; ".join(manager.project_scope["unsupported_requests"]))


def test_workflow_manager_frontend_only_prompt_does_not_leak_backend_stack(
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

    scope = manager._detect_project_scope(
        "generate a landing page for a portfolio with scrolling animation and best design."
    )

    assert scope["project_profile"] == ProjectProfile.SOLO.value
    assert scope["needs_backend"] is False
    assert scope["unsupported_requests"] == []
    assert scope["recommended_templates"]["frontend_template"] is None
    assert scope["recommended_templates"]["backend_template"] is None
    assert scope["frontend_requirements"]["page_mode"] == "single_landing"
    assert scope["frontend_requirements"]["requested_auth_pages"] == []
    manager.project_scope = scope
    manager.config["system"]["use_missing_files_regeneration"] = True
    assert manager._should_run_missing_files_regeneration() is False


def test_infer_prompt_execution_scope_keeps_portfolio_landing_page_frontend_only():
    scope = infer_prompt_execution_scope(
        "generate a landing page for a portfolio with scrolling animation and best design."
    )

    assert scope["needs_backend"] is False
    assert scope["needs_frontend"] is True
    assert scope["needs_database"] is False
    assert scope["matched_backend_keyword"] is None


def test_refresh_feature_matrix_writes_project_profile_artifact(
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
    manager.original_prompt = (
        "Build an enterprise PM platform with RBAC, GraphQL, OpenAPI, Stripe, Redis, Elasticsearch, and GCS."
    )
    manager.project_scope = manager._detect_project_scope(manager.original_prompt)
    mock_artifact_manager.write_artifact("planning/REQUIREMENTS.md", "# Requirements")
    mock_artifact_manager.write_artifact("planning/PROJECT_PLAN.md", "# Plan")
    mock_artifact_manager.write_artifact("architecture/ARCHITECTURE.md", "# Architecture")
    mock_artifact_manager.write_artifact("design/DESIGN_RESEARCH.md", "# Design")

    manager._refresh_enterprise_feature_matrix()

    profile_artifact = json.loads(mock_artifact_manager.read_artifact("planning/PROJECT_PROFILE.json"))
    assert profile_artifact["project_profile"] == ProjectProfile.ENTERPRISE.value
    assert profile_artifact["supported_stack_resolution"]["resolved_stack"]["storage"] == "gcs"
