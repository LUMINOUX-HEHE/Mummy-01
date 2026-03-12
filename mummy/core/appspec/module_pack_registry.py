"""Certified module-pack registry for the AppSpec compiler."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, List

from ..profile_stack_catalog import ProjectProfile


CERTIFIED_MODULE_PACKS: Dict[str, Dict[str, Any]] = {
    "core.platform.foundation.v1": {
        "category": "core",
        "supported_profiles": ["solo", "startup", "enterprise"],
        "dependencies": [],
        "capabilities": ["workspace", "routing", "config", "health_checks"],
        "files": ["package.json", "Dockerfile", ".env.example"],
        "tests": ["workspace_smoke_tests"],
        "signature": "cert::core.platform.foundation.v1::2026.03",
        "golden_fixtures": ["core-platform-reference"],
    },
    "core.product.dsl.v1": {
        "category": "compiler",
        "supported_profiles": ["solo", "startup", "enterprise"],
        "dependencies": ["core.platform.foundation.v1"],
        "capabilities": ["dsl", "schema_validation", "compiler_entrypoint"],
        "files": ["planning/APPSPEC.json", "planning/COMPILER_PLAN.json"],
        "tests": ["appspec_validation_tests"],
        "signature": "cert::core.product.dsl.v1::2026.03",
        "golden_fixtures": ["appspec-reference"],
    },
    "ui.shell.enterprise.v1": {
        "category": "frontend",
        "supported_profiles": ["enterprise"],
        "dependencies": ["core.platform.foundation.v1"],
        "capabilities": ["app_shell", "theme", "i18n", "accessibility"],
        "files": ["frontend/src/platform/AppShell.tsx"],
        "tests": ["frontend_shell_tests"],
        "signature": "cert::ui.shell.enterprise.v1::2026.03",
        "golden_fixtures": ["enterprise-ui-reference"],
    },
    "ops.delivery.pipeline.v1": {
        "category": "ops",
        "supported_profiles": ["startup", "enterprise"],
        "dependencies": ["core.platform.foundation.v1"],
        "capabilities": ["docker", "ci_cd", "health_monitoring", "observability"],
        "files": ["planning/DEPLOYMENT_BLUEPRINT.json"],
        "tests": ["deployment_pipeline_tests"],
        "signature": "cert::ops.delivery.pipeline.v1::2026.03",
        "golden_fixtures": ["ops-reference"],
    },
}


DOMAIN_PACK_BINDINGS = {
    "platform_foundation": "core.platform.foundation.v1",
    "auth_identity": "domain.auth_identity.v1",
    "org_rbac": "domain.org_rbac.v1",
    "projects_workflows": "domain.projects_workflows.v1",
    "tasks_execution": "domain.tasks_execution.v1",
    "communication_realtime": "domain.communication_realtime.v1",
    "notifications_integrations": "domain.notifications_integrations.v1",
    "analytics_reporting": "domain.analytics_reporting.v1",
    "admin_billing": "domain.admin_billing.v1",
    "experience_accessibility": "domain.experience_accessibility.v1",
}


ADAPTER_PACK_BINDINGS = {
    "oauth": "adapter.oauth.v1",
    "sso": "adapter.sso.v1",
    "stripe": "adapter.stripe.v1",
    "slack": "adapter.slack.v1",
    "teams": "adapter.teams.v1",
    "push": "adapter.push.v1",
    "s3": "adapter.s3.v1",
    "gcs": "adapter.gcs.v1",
    "redis": "adapter.redis.v1",
    "elasticsearch": "adapter.elasticsearch.v1",
    "graphql": "adapter.graphql.v1",
    "webrtc": "adapter.webrtc.v1",
    "openapi": "adapter.openapi.v1",
}


PROFILE_BASE_PACKS = {
    ProjectProfile.SOLO.value: ["core.platform.foundation.v1", "core.product.dsl.v1"],
    ProjectProfile.STARTUP.value: ["core.platform.foundation.v1", "core.product.dsl.v1", "ops.delivery.pipeline.v1"],
    ProjectProfile.ENTERPRISE.value: [
        "core.platform.foundation.v1",
        "core.product.dsl.v1",
        "ui.shell.enterprise.v1",
        "ops.delivery.pipeline.v1",
    ],
}


def _register_domain_packs() -> None:
    for domain_key, pack_id in DOMAIN_PACK_BINDINGS.items():
        CERTIFIED_MODULE_PACKS[pack_id] = {
            "category": "domain",
            "supported_profiles": ["startup", "enterprise"] if domain_key != "experience_accessibility" else ["solo", "startup", "enterprise"],
            "dependencies": ["core.product.dsl.v1"],
            "capabilities": [domain_key],
            "files": [f"planning/{domain_key}.modulepack.json"],
            "tests": [f"{domain_key}_pack_tests"],
            "signature": f"cert::{pack_id}::2026.03",
            "golden_fixtures": [f"{domain_key}-reference"],
        }

    CERTIFIED_MODULE_PACKS["domain.org_rbac.v1"]["dependencies"].append("domain.auth_identity.v1")
    CERTIFIED_MODULE_PACKS["domain.tasks_execution.v1"]["dependencies"].append("domain.projects_workflows.v1")
    CERTIFIED_MODULE_PACKS["domain.communication_realtime.v1"]["dependencies"].append("domain.projects_workflows.v1")
    CERTIFIED_MODULE_PACKS["domain.notifications_integrations.v1"]["dependencies"].append("domain.communication_realtime.v1")
    CERTIFIED_MODULE_PACKS["domain.analytics_reporting.v1"]["dependencies"].append("domain.projects_workflows.v1")
    CERTIFIED_MODULE_PACKS["domain.admin_billing.v1"]["dependencies"].append("domain.org_rbac.v1")


def _register_adapter_packs() -> None:
    for adapter_key, pack_id in ADAPTER_PACK_BINDINGS.items():
        CERTIFIED_MODULE_PACKS[pack_id] = {
            "category": "adapter",
            "supported_profiles": ["solo", "startup", "enterprise"],
            "dependencies": ["core.platform.foundation.v1"],
            "capabilities": [adapter_key],
            "files": [f"planning/adapters/{adapter_key}.json"],
            "tests": [f"{adapter_key}_adapter_tests"],
            "signature": f"cert::{pack_id}::2026.03",
            "golden_fixtures": [f"{adapter_key}-adapter-reference"],
        }

    CERTIFIED_MODULE_PACKS["adapter.sso.v1"]["supported_profiles"] = ["enterprise"]
    CERTIFIED_MODULE_PACKS["adapter.graphql.v1"]["supported_profiles"] = ["enterprise"]
    CERTIFIED_MODULE_PACKS["adapter.elasticsearch.v1"]["supported_profiles"] = ["startup", "enterprise"]
    CERTIFIED_MODULE_PACKS["adapter.webrtc.v1"]["supported_profiles"] = ["enterprise"]
    CERTIFIED_MODULE_PACKS["adapter.stripe.v1"]["dependencies"].append("domain.admin_billing.v1")
    CERTIFIED_MODULE_PACKS["adapter.push.v1"]["dependencies"].append("domain.notifications_integrations.v1")
    CERTIFIED_MODULE_PACKS["adapter.webrtc.v1"]["dependencies"].append("domain.communication_realtime.v1")
    CERTIFIED_MODULE_PACKS["adapter.elasticsearch.v1"]["dependencies"].append("domain.analytics_reporting.v1")
    CERTIFIED_MODULE_PACKS["adapter.redis.v1"]["dependencies"].append("domain.notifications_integrations.v1")
    CERTIFIED_MODULE_PACKS["adapter.graphql.v1"]["dependencies"].append("domain.projects_workflows.v1")
    CERTIFIED_MODULE_PACKS["adapter.s3.v1"]["conflict_group"] = "storage"
    CERTIFIED_MODULE_PACKS["adapter.gcs.v1"]["conflict_group"] = "storage"


_register_domain_packs()
_register_adapter_packs()
CERTIFIED_MODULE_PACKS["core.platform.foundation.v1"]["dependencies"] = []


def resolve_module_packs(app_spec: Dict[str, Any]) -> Dict[str, Any]:
    """Resolve the finite certified module set for the provided AppSpec."""
    profile = str(app_spec.get("project_profile", ProjectProfile.SOLO.value))
    selected_pack_ids: List[str] = list(PROFILE_BASE_PACKS.get(profile, PROFILE_BASE_PACKS[ProjectProfile.SOLO.value]))
    pack_bindings: List[Dict[str, Any]] = []
    missing_features: List[str] = []

    for domain_key in app_spec.get("required_domains", []):
        pack_id = DOMAIN_PACK_BINDINGS.get(domain_key)
        if not pack_id:
            missing_features.append(f"unsupported domain pack: {domain_key}")
            continue
        selected_pack_ids.append(pack_id)
        pack_bindings.append({"source": "domain", "name": domain_key, "pack_id": pack_id})

    for integration in app_spec.get("integrations", []):
        integration_name = str(integration.get("name", ""))
        pack_id = ADAPTER_PACK_BINDINGS.get(integration_name)
        if not pack_id:
            missing_features.append(f"unsupported adapter pack: {integration_name}")
            continue
        selected_pack_ids.append(pack_id)
        pack_bindings.append({"source": "integration", "name": integration_name, "pack_id": pack_id})

    deduped_pack_ids = sorted(set(selected_pack_ids))
    selected_packs = {
        pack_id: deepcopy(CERTIFIED_MODULE_PACKS[pack_id])
        for pack_id in deduped_pack_ids
        if pack_id in CERTIFIED_MODULE_PACKS
    }

    return {
        "project_profile": profile,
        "selected_pack_ids": deduped_pack_ids,
        "selected_packs": selected_packs,
        "pack_bindings": pack_bindings,
        "missing_features": missing_features,
        "supported_feature_universe": {
            "domains": sorted(DOMAIN_PACK_BINDINGS),
            "adapters": sorted(ADAPTER_PACK_BINDINGS),
        },
    }
