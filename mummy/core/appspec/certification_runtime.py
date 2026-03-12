"""Executable certification runtime for AppSpec compiler outputs."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence, Tuple


DOMAIN_STAGE_SCRIPT_MAP = {
    "platform_foundation": "test:platform",
    "auth_identity": "test:oauth",
    "org_rbac": "test:rbac",
    "projects_workflows": "test:projects",
    "tasks_execution": "test:tasks",
    "communication_realtime": "test:chat",
    "notifications_integrations": "test:notifications",
    "analytics_reporting": "test:analytics",
    "admin_billing": "test:billing",
    "experience_accessibility": "test:experience",
}


ADAPTER_STAGE_SCRIPT_MAP = {
    "oauth": "test:oauth",
    "sso": "test:sso",
    "stripe": "test:billing",
    "slack": "test:notifications",
    "teams": "test:notifications",
    "push": "test:push",
    "s3": "test:attachments",
    "gcs": "test:attachments",
    "redis": "test:redis",
    "elasticsearch": "test:search",
    "graphql": "test:graphql",
    "openapi": "test:openapi",
    "webrtc": "test:webrtc",
}


def _package_candidates(project_root: Path) -> List[Tuple[str, Path]]:
    return [
        ("root", project_root / "package.json"),
        ("backend", project_root / "backend" / "package.json"),
        ("frontend", project_root / "frontend" / "package.json"),
    ]


def _resolve_cwd(project_root: Path, cwd_value: Any) -> str:
    if not cwd_value:
        return str(project_root)
    cwd_path = Path(str(cwd_value))
    if cwd_path.is_absolute():
        return str(cwd_path)
    return str(project_root / cwd_path)


def _load_package_scripts(package_json_path: Path) -> Dict[str, str]:
    if not package_json_path.exists():
        return {}
    try:
        payload = json.loads(package_json_path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return payload.get("scripts", {}) or {}


def _find_script_command(
    project_root: Path,
    script_name: str,
    preferred_locations: Sequence[str] | None = None,
    exact_locations: bool = False,
) -> Dict[str, Any] | None:
    candidates = _package_candidates(project_root)
    if preferred_locations:
        if exact_locations:
            candidates = [item for item in candidates if item[0] in preferred_locations]
        else:
            order = {location: index for index, location in enumerate(preferred_locations)}
            candidates = sorted(candidates, key=lambda item: order.get(item[0], len(order)))

    for location, package_path in candidates:
        scripts = _load_package_scripts(package_path)
        if script_name in scripts:
            return {
                "command": ["npm", "run", script_name],
                "cwd": str(package_path.parent),
                "script": script_name,
                "location": location,
            }
    return None


def _resolve_script_bundle(
    project_root: Path,
    bundle: Sequence[Tuple[str, str]],
) -> List[Dict[str, Any]] | None:
    specs: List[Dict[str, Any]] = []
    for location, script_name in bundle:
        spec = _find_script_command(
            project_root,
            script_name,
            preferred_locations=[location],
            exact_locations=True,
        )
        if not spec:
            return None
        specs.append(spec)
    return specs


def _collect_script_commands(
    project_root: Path,
    script_names: Iterable[str],
    preferred_locations: Sequence[str] | None = None,
) -> List[Dict[str, Any]]:
    specs: List[Dict[str, Any]] = []
    seen = set()
    for script_name in script_names:
        spec = _find_script_command(project_root, script_name, preferred_locations=preferred_locations)
        if not spec:
            continue
        dedupe_key = (tuple(spec.get("command", [])), spec.get("cwd"))
        if dedupe_key in seen:
            continue
        seen.add(dedupe_key)
        specs.append(spec)
    return specs


def _unique(items: Iterable[str]) -> List[str]:
    ordered: List[str] = []
    seen = set()
    for item in items:
        if not item or item in seen:
            continue
        seen.add(item)
        ordered.append(item)
    return ordered


def _extract_pack_targets(compiler_plan: Dict[str, Any]) -> tuple[List[str], List[str]]:
    domains: List[str] = []
    adapters: List[str] = []
    for pack_id in compiler_plan.get("ordered_packs", []):
        parts = str(pack_id).split(".")
        if len(parts) < 3:
            continue
        if parts[0] == "domain":
            domains.append(parts[1])
        elif parts[0] == "adapter":
            adapters.append(parts[1])

    if not domains:
        domains.extend(
            str(unit.get("domain"))
            for unit in compiler_plan.get("backend_units", [])
            if unit.get("domain")
        )
    if not adapters:
        adapters.extend(
            str(unit.get("name"))
            for unit in compiler_plan.get("adapter_units", [])
            if unit.get("name")
        )

    return _unique(domains), _unique(adapters)


def _discover_stage_commands(
    project_root: Path,
    stage_name: str,
    compiler_plan: Dict[str, Any],
) -> List[Dict[str, Any]]:
    if stage_name == "compile":
        for bundle in [
            [("root", "build")],
            [("root", "build:backend"), ("root", "build:frontend")],
            [("backend", "build"), ("frontend", "build")],
        ]:
            specs = _resolve_script_bundle(project_root, bundle)
            if specs:
                return specs
        return _collect_script_commands(
            project_root,
            ["build", "build:backend", "build:frontend"],
            preferred_locations=["root", "backend", "frontend"],
        )

    if stage_name == "migrations":
        for bundle in [
            [("root", "migration:run")],
            [("backend", "migration:run")],
            [("root", "migrate")],
            [("backend", "migrate")],
            [("root", "db:migrate")],
            [("backend", "db:migrate")],
            [("root", "prisma:migrate:deploy")],
            [("backend", "prisma:migrate:deploy")],
        ]:
            specs = _resolve_script_bundle(project_root, bundle)
            if specs:
                return specs
        return []

    if stage_name == "static_analysis":
        for bundle in [
            [("root", "lint")],
            [("root", "lint:backend"), ("root", "lint:frontend")],
            [("backend", "lint"), ("frontend", "lint")],
            [("root", "typecheck")],
            [("backend", "typecheck"), ("frontend", "typecheck")],
        ]:
            specs = _resolve_script_bundle(project_root, bundle)
            if specs:
                return specs
        return _collect_script_commands(
            project_root,
            ["lint", "lint:backend", "lint:frontend", "typecheck", "check"],
            preferred_locations=["root", "backend", "frontend"],
        )

    if stage_name == "security_scan":
        for bundle in [
            [("root", "security:scan")],
            [("backend", "security:scan")],
            [("frontend", "security:scan")],
            [("root", "lint")],
            [("backend", "lint"), ("frontend", "lint")],
        ]:
            specs = _resolve_script_bundle(project_root, bundle)
            if specs:
                return specs
        return _collect_script_commands(
            project_root,
            ["security:scan", "lint"],
            preferred_locations=["root", "backend", "frontend"],
        )

    if stage_name == "unit_tests":
        for bundle in [
            [("backend", "test:unit")],
            [("root", "test:unit")],
            [("root", "test")],
            [("backend", "test")],
        ]:
            specs = _resolve_script_bundle(project_root, bundle)
            if specs:
                return specs
        return _collect_script_commands(
            project_root,
            ["test:unit", "test"],
            preferred_locations=["backend", "root", "frontend"],
        )

    if stage_name == "domain_tests":
        domains, _ = _extract_pack_targets(compiler_plan)
        scripts = _unique(
            DOMAIN_STAGE_SCRIPT_MAP[domain_key]
            for domain_key in domains
            if domain_key in DOMAIN_STAGE_SCRIPT_MAP
        )
        specs = _collect_script_commands(
            project_root,
            scripts,
            preferred_locations=["backend", "root", "frontend"],
        )
        if specs:
            return specs
        for bundle in [
            [("root", "test")],
            [("backend", "test"), ("frontend", "test")],
            [("backend", "test")],
            [("frontend", "test")],
        ]:
            specs = _resolve_script_bundle(project_root, bundle)
            if specs:
                return specs
        return []

    if stage_name == "integration_tests":
        for bundle in [
            [("backend", "test:integration")],
            [("root", "test:integration")],
        ]:
            specs = _resolve_script_bundle(project_root, bundle)
            if specs:
                return specs
        return _collect_script_commands(
            project_root,
            ["test:integration", "test:adapter"],
            preferred_locations=["backend", "root", "frontend"],
        )

    if stage_name == "e2e_tests":
        for bundle in [
            [("backend", "test:e2e")],
            [("root", "test:e2e")],
        ]:
            specs = _resolve_script_bundle(project_root, bundle)
            if specs:
                return specs
        return _collect_script_commands(
            project_root,
            ["test:e2e"],
            preferred_locations=["backend", "root", "frontend"],
        )

    if stage_name == "adapter_tests":
        _, adapters = _extract_pack_targets(compiler_plan)
        scripts = _unique(
            ADAPTER_STAGE_SCRIPT_MAP[adapter_key]
            for adapter_key in adapters
            if adapter_key in ADAPTER_STAGE_SCRIPT_MAP
        )
        specs = _collect_script_commands(
            project_root,
            scripts,
            preferred_locations=["backend", "root", "frontend"],
        )
        if specs:
            return specs
        return _collect_script_commands(
            project_root,
            ["test:adapter", "test:integration"],
            preferred_locations=["backend", "root", "frontend"],
        )

    return []


def _load_runtime_overrides(project_root: Path) -> Dict[str, Any]:
    for rel_path in [
        project_root / ".artifacts" / "testing" / "CERTIFICATION_RUNTIME_COMMANDS.json",
        project_root / "testing" / "CERTIFICATION_RUNTIME_COMMANDS.json",
    ]:
        if not rel_path.exists():
            continue
        try:
            return json.loads(rel_path.read_text(encoding="utf-8"))
        except Exception:
            continue
    return {}


def build_certification_runtime_plan(
    project_root: Path,
    compiler_plan: Dict[str, Any],
    certification_pipeline: Dict[str, Any],
) -> Dict[str, Any]:
    """Infer executable runtime commands for compiler certification stages."""
    overrides = _load_runtime_overrides(project_root)
    runtime_stages: List[Dict[str, Any]] = []

    for stage in certification_pipeline.get("stages", []):
        stage_name = str(stage.get("name"))
        stage_entry: Dict[str, Any] = {
            "name": stage_name,
            "blocking": bool(stage.get("blocking")),
        }
        override = overrides.get(stage_name)
        if override:
            commands = []
            for command_spec in override.get("commands", []):
                command = command_spec.get("command")
                if not command:
                    continue
                commands.append(
                    {
                        "command": command,
                        "cwd": _resolve_cwd(project_root, command_spec.get("cwd") or override.get("cwd")),
                        "label": command_spec.get("label"),
                    }
                )
            if commands:
                stage_entry["commands"] = commands
            elif override.get("command"):
                stage_entry["command"] = override.get("command")
                stage_entry["cwd"] = _resolve_cwd(project_root, override.get("cwd"))
            stage_entry["source"] = "override"
            runtime_stages.append(stage_entry)
            continue

        discovered_commands = _discover_stage_commands(project_root, stage_name, compiler_plan)
        if len(discovered_commands) == 1:
            stage_entry.update(discovered_commands[0])
        elif discovered_commands:
            stage_entry["commands"] = discovered_commands
        stage_entry["source"] = (
            "package_script_bundle"
            if len(discovered_commands) > 1
            else "package_script"
            if discovered_commands
            else "manual_gate"
            if stage_name in {"golden_fixture_alignment", "human_spec_approval"}
            else "unconfigured"
        )
        runtime_stages.append(stage_entry)

    return {
        "compiler_mode": compiler_plan.get("mode"),
        "runtime_stages": runtime_stages,
    }


def _run_command(command: Any, cwd: str) -> Dict[str, Any]:
    completed = subprocess.run(
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
        shell=isinstance(command, str),
    )
    return {
        "status": "passed" if completed.returncode == 0 else "failed",
        "message": f"exit={completed.returncode}",
        "stdout": (completed.stdout or "")[:200],
        "stderr": (completed.stderr or "")[:200],
    }


def execute_certification_runtime(
    project_root: Path,
    runtime_plan: Dict[str, Any],
) -> Dict[str, Any]:
    """Execute configured certification runtime stages."""
    results: List[Dict[str, Any]] = []
    blocking_failures: List[Dict[str, Any]] = []

    for stage in runtime_plan.get("runtime_stages", []):
        command_specs = list(stage.get("commands", []))
        if not command_specs and stage.get("command"):
            command_specs = [
                {
                    "command": stage.get("command"),
                    "cwd": stage.get("cwd") or str(project_root),
                    "label": stage.get("script"),
                }
            ]
        if not command_specs:
            results.append(
                {
                    "name": stage.get("name"),
                    "blocking": stage.get("blocking"),
                    "status": "skipped",
                    "message": "No executable command configured",
                    "source": stage.get("source"),
                }
            )
            continue

        command_results: List[Dict[str, Any]] = []
        stage_failed = False
        for command_spec in command_specs:
            command = command_spec.get("command")
            cwd = _resolve_cwd(project_root, command_spec.get("cwd") or stage.get("cwd"))
            try:
                command_result = _run_command(command, cwd)
            except Exception as exc:
                command_result = {
                    "status": "failed",
                    "message": str(exc),
                    "stdout": "",
                    "stderr": "",
                }
            command_results.append(
                {
                    "command": command,
                    "cwd": cwd,
                    "label": command_spec.get("label") or command_spec.get("script"),
                    **command_result,
                }
            )
            if command_result["status"] == "failed":
                stage_failed = True
                break

        passed_count = sum(1 for item in command_results if item.get("status") == "passed")
        result = {
            "name": stage.get("name"),
            "blocking": stage.get("blocking"),
            "status": "failed" if stage_failed else "passed",
            "message": (
                f"{passed_count}/{len(command_specs)} commands passed"
                if len(command_specs) > 1
                else command_results[0].get("message", "completed")
            ),
            "stdout": "\n".join(
                item.get("stdout", "")
                for item in command_results
                if item.get("stdout")
            )[:200],
            "stderr": "\n".join(
                item.get("stderr", "")
                for item in command_results
                if item.get("stderr")
            )[:200],
            "command_results": command_results,
            "source": stage.get("source"),
        }
        results.append(result)
        if result["status"] == "failed" and stage.get("blocking"):
            blocking_failures.append(result)

    return {
        "passed": len(blocking_failures) == 0,
        "results": results,
        "blocking_failures": blocking_failures,
    }


def summarize_certification_runtime(runtime_report: Dict[str, Any]) -> str:
    lines = [
        "# Certification Runtime",
        "",
        f"- Passed: `{runtime_report.get('passed', False)}`",
        "",
        "## Stage Results",
    ]
    for result in runtime_report.get("results", []):
        lines.append(
            f"- `{result.get('name')}`: {result.get('status')} "
            f"(blocking={result.get('blocking')})"
        )
    return "\n".join(lines) + "\n"
