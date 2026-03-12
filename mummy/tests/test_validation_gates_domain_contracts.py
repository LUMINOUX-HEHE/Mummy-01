import json
import sys

from mummy.core.domain_contracts import (
    build_domain_feature_manifest,
    build_generation_contract,
    generate_contract_artifacts,
    validate_contract_artifacts,
)
from mummy.core.template_manager import TemplateManager
from mummy.core.validation_gates import ValidationGates


def _write_artifact(project_root, relative_path, content):
    artifact_path = project_root / ".artifacts" / relative_path
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    artifact_path.write_text(content, encoding="utf-8")


def test_validate_generation_contract_artifacts_passes_with_generated_bundle(temp_project_root):
    manifest = build_domain_feature_manifest(
        ["platform_foundation", "auth_identity"],
        project_scope={"needs_backend": True, "needs_frontend": True, "needs_database": True},
        requested_subsystems=["oauth", "graphql"],
    )
    contract = build_generation_contract(
        manifest,
        project_scope={"needs_backend": True, "needs_frontend": True, "needs_database": True},
    )
    artifacts = generate_contract_artifacts(manifest, contract)
    validation_report = validate_contract_artifacts(artifacts)

    _write_artifact(
        temp_project_root,
        "planning/DOMAIN_FEATURE_MANIFEST.json",
        json.dumps(manifest, indent=2),
    )
    _write_artifact(
        temp_project_root,
        "planning/GENERATION_CONTRACT.json",
        json.dumps(contract, indent=2),
    )
    for artifact_path, content in artifacts.items():
        _write_artifact(temp_project_root, artifact_path, content)
    _write_artifact(
        temp_project_root,
        "contracts/CONTRACT_VALIDATION.json",
        json.dumps(validation_report, indent=2),
    )

    gates = ValidationGates()
    result = gates.validate_generation_contract_artifacts(temp_project_root)

    assert result.passed is True


def test_validate_required_subsystem_evidence_fails_without_adapter_files(temp_project_root):
    manifest = build_domain_feature_manifest(
        ["auth_identity"],
        project_scope={"needs_backend": True, "needs_frontend": True, "needs_database": True},
        requested_subsystems=["oauth"],
    )
    contract = build_generation_contract(
        manifest,
        project_scope={"needs_backend": True, "needs_frontend": True, "needs_database": True},
    )

    _write_artifact(
        temp_project_root,
        "planning/DOMAIN_FEATURE_MANIFEST.json",
        json.dumps(manifest, indent=2),
    )
    _write_artifact(
        temp_project_root,
        "planning/GENERATION_CONTRACT.json",
        json.dumps(contract, indent=2),
    )

    gates = ValidationGates()
    result = gates.validate_required_subsystem_evidence(temp_project_root)

    assert result.passed is False
    assert "oauth" in result.message


def test_validate_rbac_gate_runs_override_command(temp_project_root):
    override_payload = {
        "rbac_gate": {
            "command": [sys.executable, "-c", "import sys; sys.exit(0)"],
            "cwd": ".",
        }
    }
    _write_artifact(
        temp_project_root,
        "testing/DOMAIN_GATE_COMMANDS.json",
        json.dumps(override_payload, indent=2),
    )

    gates = ValidationGates()
    result = gates.validate_rbac_gate(temp_project_root)

    assert result.passed is True


def test_validate_rbac_gate_fails_without_command(temp_project_root):
    gates = ValidationGates()
    result = gates.validate_rbac_gate(temp_project_root)

    assert result.passed is False
    assert "No executable command" in result.message


def test_validate_enterprise_capability_coverage_fails_for_unsupported_capabilities(temp_project_root):
    _write_artifact(
        temp_project_root,
        "planning/ENTERPRISE_CAPABILITY_COVERAGE.json",
        json.dumps(
            {
                "requested": [
                    {
                        "key": "native_mobile_app_shell",
                        "name": "Native Mobile App Delivery",
                        "support_level": "unsupported",
                        "matched_keywords": ["ios app"],
                    }
                ],
                "ready_requested": [],
                "partial_requested": [],
                "unsupported_requested": ["native_mobile_app_shell"],
                "summary": {"requested": 1, "ready": 0, "partial": 0, "unsupported": 1},
            },
            indent=2,
        ),
    )

    gates = ValidationGates()
    result = gates.validate_enterprise_capability_coverage(temp_project_root, None)

    assert result.passed is False
    assert "native_mobile_app_shell" in result.message


def test_validate_template_scope_alignment_fails_for_unchanged_starter_surfaces(temp_project_root):
    manager = TemplateManager()
    target_dir = temp_project_root / "frontend"
    policy = manager.build_template_scope_policy(
        "react-enterprise-shell",
        "Build a comprehensive enterprise collaboration platform with auth and analytics.",
        {"project_profile": "enterprise"},
    )
    manager.apply_template("react-enterprise-shell", target_dir)
    _write_artifact(
        temp_project_root,
        "planning/TEMPLATE_SCOPE_POLICY.json",
        json.dumps(
            {
                "reports": [
                    {
                        "template_name": "react-enterprise-shell",
                        "target_dir": str(target_dir),
                        "policy": policy,
                    }
                ]
            },
            indent=2,
        ),
    )

    gates = ValidationGates()
    result = gates.validate_template_scope_alignment(temp_project_root)

    assert result.passed is False
    assert "react-enterprise-shell:src/App.tsx" in result.message


def test_validate_template_scope_alignment_passes_after_transforming_required_surfaces(temp_project_root):
    manager = TemplateManager()
    target_dir = temp_project_root / "frontend"
    policy = manager.build_template_scope_policy(
        "react-enterprise-shell",
        "Build a comprehensive enterprise collaboration platform with auth and analytics.",
        {"project_profile": "enterprise"},
    )
    manager.apply_template("react-enterprise-shell", target_dir)
    (target_dir / "src" / "App.tsx").write_text(
        "export default function App() { return <main>Custom enterprise app</main>; }\n",
        encoding="utf-8",
    )
    (target_dir / "src" / "screens" / "dashboard" / "EnterpriseDashboard.tsx").write_text(
        "export default function EnterpriseDashboard() { return <section>Custom dashboard</section>; }\n",
        encoding="utf-8",
    )
    _write_artifact(
        temp_project_root,
        "planning/TEMPLATE_SCOPE_POLICY.json",
        json.dumps(
            {
                "reports": [
                    {
                        "template_name": "react-enterprise-shell",
                        "target_dir": str(target_dir),
                        "policy": policy,
                    }
                ]
            },
            indent=2,
        ),
    )

    gates = ValidationGates()
    result = gates.validate_template_scope_alignment(temp_project_root)

    assert result.passed is True
