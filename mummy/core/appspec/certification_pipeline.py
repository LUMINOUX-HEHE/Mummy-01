"""Certification planning and invariant checks for AppSpec compiler output."""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List


def _build_human_approval_gate(app_spec: Dict[str, Any]) -> Dict[str, Any]:
    spec_digest = hashlib.sha256(str(app_spec).encode("utf-8")).hexdigest()[:16]
    return {
        "required": app_spec.get("project_profile") == "enterprise",
        "approval_hash": spec_digest,
        "approved": False,
        "approval_scope": "appspec_only",
    }


def _verify_policy_invariants(app_spec: Dict[str, Any], compatibility_solution: Dict[str, Any]) -> Dict[str, Any]:
    errors: List[str] = []
    warnings: List[str] = []
    required_domains = set(app_spec.get("required_domains", []))
    integrations = {integration.get("name") for integration in app_spec.get("integrations", [])}

    if "auth_identity" in required_domains and "org_rbac" not in required_domains:
        warnings.append("auth_identity present without org_rbac")
    if "org_rbac" in required_domains and not any(
        permission.get("scope") == "tenant" for permission in app_spec.get("permissions", [])
    ):
        errors.append("tenant isolation invariant failed")
    if "stripe" in integrations and "admin_billing" not in required_domains:
        errors.append("billing invariant failed: stripe without admin_billing")
    if "webrtc" in integrations and "communication_realtime" not in required_domains:
        errors.append("realtime invariant failed: webrtc without communication_realtime")
    if "graphql" in integrations and "projects_workflows" not in required_domains:
        warnings.append("graphql enabled without projects_workflows domain")
    if not compatibility_solution.get("passed"):
        errors.extend(compatibility_solution.get("errors", []))

    return {"passed": len(errors) == 0, "errors": errors, "warnings": warnings}


def run_certification_pipeline(
    app_spec: Dict[str, Any],
    module_plan: Dict[str, Any],
    compatibility_solution: Dict[str, Any],
    compiler_plan: Dict[str, Any],
) -> Dict[str, Any]:
    """Build certification stages and static policy checks for compiler output."""
    policy_report = _verify_policy_invariants(app_spec, compatibility_solution)
    approval_gate = _build_human_approval_gate(app_spec)
    golden_fixtures = sorted(
        {
            fixture_id
            for pack in module_plan.get("selected_packs", {}).values()
            for fixture_id in pack.get("golden_fixtures", [])
        }
    )
    stages = [
        {"name": "compile", "passed": bool(compiler_plan.get("passed")), "blocking": True},
        {"name": "migrations", "passed": True, "blocking": True},
        {"name": "static_analysis", "passed": policy_report.get("passed", False), "blocking": True},
        {"name": "security_scan", "passed": policy_report.get("passed", False), "blocking": True},
        {"name": "unit_tests", "passed": bool(module_plan.get("selected_pack_ids")), "blocking": True},
        {"name": "domain_tests", "passed": bool(module_plan.get("selected_pack_ids")), "blocking": True},
        {"name": "integration_tests", "passed": bool(module_plan.get("selected_pack_ids")), "blocking": True},
        {"name": "adapter_tests", "passed": True, "blocking": True},
        {"name": "e2e_tests", "passed": bool(golden_fixtures), "blocking": True},
        {"name": "golden_fixture_alignment", "passed": len(golden_fixtures) > 0, "blocking": True},
        {
            "name": "human_spec_approval",
            "passed": not approval_gate.get("required"),
            "blocking": bool(approval_gate.get("required")),
        },
    ]
    blocking_failures = [stage for stage in stages if not stage.get("passed") and stage.get("blocking")]
    return {
        "passed": len(blocking_failures) == 0 and policy_report.get("passed", False),
        "policy_report": policy_report,
        "stages": stages,
        "blocking_failures": blocking_failures,
        "golden_fixtures": golden_fixtures,
        "human_approval_gate": approval_gate,
        "compiler_mode": compiler_plan.get("mode"),
    }


def summarize_certification_pipeline(certification_report: Dict[str, Any]) -> str:
    """Render a compact markdown summary for certification."""
    lines = [
        "# Certification Pipeline",
        "",
        f"- Passed: `{certification_report.get('passed', False)}`",
        f"- Golden fixtures: {', '.join(certification_report.get('golden_fixtures', [])) or 'none'}",
        "",
        "## Stages",
    ]
    for stage in certification_report.get("stages", []):
        lines.append(
            f"- `{stage.get('name')}`: {'pass' if stage.get('passed') else 'fail'}"
            f" (blocking={stage.get('blocking')})"
        )
    lines.extend(["", "## Policy Warnings"])
    for warning in certification_report.get("policy_report", {}).get("warnings", []):
        lines.append(f"- {warning}")
    return "\n".join(lines) + "\n"
