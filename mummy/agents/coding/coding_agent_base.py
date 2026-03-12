"""Shared autonomous coding agent runtime for MUMMY."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

from ...core.json_response_parser import extract_first_json_object
from ...core.project_validator import ProjectValidator
from ...core.tool_handler import ToolHandler


_STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "if",
    "in",
    "into",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "this",
    "to",
    "update",
    "with",
}


@dataclass
class ValidationRecord:
    """Single validation command result."""

    name: str
    command: str
    cwd: str
    passed: bool
    exit_code: int
    output: str


@dataclass
class CodingPhasePlan:
    """Structured execution phase for assistant-style coding agents."""

    name: str
    goal: str
    todo: List[str] = field(default_factory=list)
    validation: List[str] = field(default_factory=list)

    def to_payload(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "goal": self.goal,
            "todo": list(self.todo),
            "validation": list(self.validation),
        }


@dataclass
class CodingAgentRunResult:
    """Structured autonomous coding agent result."""

    task_status: str
    workspace_root: str
    task: str
    phase_plan: List[Dict[str, Any]] = field(default_factory=list)
    phase_summaries: List[Dict[str, Any]] = field(default_factory=list)
    todo_list: List[str] = field(default_factory=list)
    files_changed: List[str] = field(default_factory=list)
    validation_results: List[ValidationRecord] = field(default_factory=list)
    files_read: List[str] = field(default_factory=list)
    directories_created: List[str] = field(default_factory=list)
    directories_listed: List[str] = field(default_factory=list)
    deleted_paths: List[str] = field(default_factory=list)
    search_queries: List[str] = field(default_factory=list)
    command_history: List[str] = field(default_factory=list)
    completion_summary: str = ""
    errors: List[str] = field(default_factory=list)
    usage: Dict[str, int] = field(default_factory=lambda: {"input_tokens": 0, "output_tokens": 0})

    def to_text(self) -> str:
        lines = [f"TASK_STATUS: {self.task_status}"]
        if self.completion_summary:
            lines.extend(["", f"COMPLETION_SUMMARY: {self.completion_summary}"])

        lines.extend(["", "PHASE_PLAN:"])
        if self.phase_plan:
            for phase in self.phase_plan:
                lines.append(f"* {phase.get('name', 'Phase')}: {phase.get('goal', '')}")
                todo_items = phase.get("todo") or []
                if todo_items:
                    lines.extend(f"  - {item}" for item in todo_items)
        else:
            lines.append("* No phases generated")

        if self.phase_summaries:
            lines.extend(["", "PHASE_SUMMARIES:"])
            for phase in self.phase_summaries:
                status = phase.get("status", "unknown")
                name = phase.get("name", "Phase")
                summary = phase.get("summary", "")
                lines.append(f"* {name}: {status} {summary}".rstrip())

        lines.extend(["", "TODO_LIST:"])
        if self.todo_list:
            lines.extend(f"* {item}" for item in self.todo_list)
        else:
            lines.append("* No TODO items generated")

        lines.extend(["", "FILES_CHANGED:"])
        if self.files_changed:
            lines.extend(f"* {path}" for path in self.files_changed)
        else:
            lines.append("* No files changed")

        lines.extend(["", "VALIDATION_RESULTS:"])
        if self.validation_results:
            for record in self.validation_results:
                status = "PASS" if record.passed else "FAIL"
                lines.append(f"* {record.name}: {status} ({record.command})")
        else:
            lines.append("* No validation commands were run")

        if self.errors:
            lines.extend(["", "ERRORS:"])
            lines.extend(f"* {error}" for error in self.errors)

        return "\n".join(lines).strip() + "\n"

    def to_payload(self) -> Dict[str, Any]:
        return {
            "task_status": self.task_status,
            "workspace_root": self.workspace_root,
            "task": self.task,
            "phase_plan": list(self.phase_plan),
            "phase_summaries": list(self.phase_summaries),
            "todo_list": list(self.todo_list),
            "files_changed": list(self.files_changed),
            "validation_results": [asdict(item) for item in self.validation_results],
            "files_read": list(self.files_read),
            "directories_created": list(self.directories_created),
            "directories_listed": list(self.directories_listed),
            "deleted_paths": list(self.deleted_paths),
            "search_queries": list(self.search_queries),
            "command_history": list(self.command_history),
            "completion_summary": self.completion_summary,
            "errors": list(self.errors),
            "usage": dict(self.usage),
        }


class CodingAgentBase:
    """Shared runtime for IDE-style autonomous coding agents."""

    agent_interface_name = "CODING_AGENT"
    config_key = "coding"
    surface_name = "workspace"
    default_workspace_dir = "workspace"
    run_artifact_basename = "coding_agent_run"

    def __init__(
        self,
        *,
        project_root: Path,
        artifact_manager,
        ai_interface,
        config: Dict[str, Any],
        skills_manager=None,
        generation_tracker=None,
    ) -> None:
        self.project_root = Path(project_root).resolve()
        self.artifact_manager = artifact_manager
        self.ai_interface = ai_interface
        self.config = config or {}
        self.skills_manager = skills_manager
        self.generation_tracker = generation_tracker

    def execute(self, task: str, inputs: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Run the full autonomous coding workflow."""
        inputs = dict(inputs or {})
        workspace_root = self.resolve_workspace_root(inputs)
        artifact_context = self._load_artifact_context()
        workspace_scan = self.scan_workspace(workspace_root)
        relevant_files = self.collect_relevant_files(task, workspace_root)
        relevant_context = self.read_file_context(relevant_files)
        phase_plan = self.plan_execution_phases(
            task=task,
            workspace_root=workspace_root,
            artifact_context=artifact_context,
            workspace_scan=workspace_scan,
            relevant_context=relevant_context,
            inputs=inputs,
        )
        todo_items = self.flatten_phase_todos(phase_plan)

        batch_result = self.execute_phase_plan(
            task=task,
            phase_plan=phase_plan,
            workspace_root=workspace_root,
            artifact_context=artifact_context,
            workspace_scan=workspace_scan,
            relevant_context=relevant_context,
            inputs=inputs,
        )
        validation_results, validation_errors = self.run_validation_loop(
            task=task,
            workspace_root=workspace_root,
            touched_files=batch_result.get("touched_files", []),
            todo_items=todo_items,
            artifact_context=artifact_context,
            inputs=inputs,
        )

        task_status = "SUCCESS" if not validation_errors and not batch_result.get("errors") else "FAILED"
        result = CodingAgentRunResult(
            task_status=task_status,
            workspace_root=self._relpath(workspace_root),
            task=task,
            phase_plan=[phase.to_payload() for phase in phase_plan],
            phase_summaries=batch_result.get("phase_summaries", []),
            todo_list=todo_items,
            files_changed=batch_result.get("touched_files", []),
            validation_results=validation_results,
            files_read=batch_result.get("files_read", []),
            directories_created=batch_result.get("directories_created", []),
            directories_listed=batch_result.get("directories_listed", []),
            deleted_paths=batch_result.get("deleted_paths", []),
            search_queries=batch_result.get("search_queries", []),
            command_history=batch_result.get("command_history", []),
            completion_summary=batch_result.get("completion_summary", ""),
            errors=list(batch_result.get("errors", [])) + validation_errors,
            usage=batch_result.get("usage", {"input_tokens": 0, "output_tokens": 0}),
        )
        self.write_run_artifacts(result, todo_items)
        return {
            "content": result.to_text(),
            "task_status": result.task_status,
            "todo_list": list(result.todo_list),
            "phase_plan": list(result.phase_plan),
            "phase_summaries": list(result.phase_summaries),
            "files_changed": list(result.files_changed),
            "validation_results": [asdict(item) for item in result.validation_results],
            "workspace_root": result.workspace_root,
            "completion_summary": result.completion_summary,
            "usage": dict(result.usage),
            "handled_by": "autonomous_coding_agent",
            "result": result.to_payload(),
        }

    def resolve_workspace_root(self, inputs: Dict[str, Any]) -> Path:
        """Resolve the active frontend/backend workspace root."""
        candidates: List[Path] = []

        explicit_root = str(inputs.get("workspace_root", "") or "").strip()
        if explicit_root:
            candidates.append(self.project_root / explicit_root)

        project_name = str(inputs.get("project_name", "") or "").strip()
        if project_name:
            candidates.append(self.project_root / "projects" / project_name / self.default_workspace_dir)

        configured_subdir = self.config.get("templates", {}).get(
            f"{self.surface_name}_subdir",
            self.default_workspace_dir,
        )
        candidates.append(self.project_root / configured_subdir)

        projects_root = self.project_root / "projects"
        if projects_root.exists():
            for project_dir in sorted(projects_root.iterdir()):
                candidate = project_dir / self.default_workspace_dir
                if candidate.exists():
                    candidates.append(candidate)

        for candidate in candidates:
            if candidate.exists():
                return candidate.resolve()

        return candidates[0].resolve() if candidates else (self.project_root / self.default_workspace_dir).resolve()

    def build_path_normalizer(self, workspace_root: Path):
        """Return a path normalizer for tool-based generation."""
        raise NotImplementedError

    def scan_workspace(self, workspace_root: Path, max_files: int = 80) -> Dict[str, Any]:
        """Capture a shallow workspace snapshot for the current surface."""
        entries: List[str] = []
        if workspace_root.exists():
            for path in sorted(workspace_root.rglob("*")):
                if len(entries) >= max_files:
                    break
                if self._is_ignored_path(path):
                    continue
                if path.is_file():
                    entries.append(self._relpath(path))
        return {
            "workspace_root": self._relpath(workspace_root),
            "exists": workspace_root.exists(),
            "files": entries,
        }

    def collect_relevant_files(self, task: str, workspace_root: Path, max_files: int = 12) -> List[str]:
        """Find relevant files using conventions plus keyword search."""
        files: List[str] = []
        conventional = [
            workspace_root / "package.json",
            workspace_root / "pyproject.toml",
            workspace_root / "requirements.txt",
            workspace_root / "tsconfig.json",
            workspace_root / "vite.config.ts",
            workspace_root / "src" / "main.ts",
            workspace_root / "src" / "main.tsx",
            workspace_root / "src" / "App.tsx",
            workspace_root / "src" / "app.module.ts",
            workspace_root / "src" / "main.py",
        ]
        for candidate in conventional:
            if candidate.exists():
                files.append(self._relpath(candidate))

        for keyword in self._extract_keywords(task):
            matches = self.search_repository(keyword, path=self._relpath(workspace_root), max_results=6)
            for match in matches:
                file_path = match.get("path")
                if file_path:
                    files.append(file_path)
            if len(files) >= max_files:
                break

        ordered: List[str] = []
        for file_path in files:
            normalized = self._normalize_rel_path(file_path)
            if normalized and normalized not in ordered:
                ordered.append(normalized)
        return ordered[:max_files]

    def read_file_context(self, relative_paths: Sequence[str], max_chars_per_file: int = 1800) -> Dict[str, str]:
        """Read small file excerpts for the prompt bootstrap."""
        snippets: Dict[str, str] = {}
        for rel_path in relative_paths:
            try:
                content = self.read_file(rel_path)
            except FileNotFoundError:
                continue
            snippet = content[:max_chars_per_file].strip()
            if snippet:
                snippets[rel_path] = snippet
        return snippets

    def plan_execution_phases(
        self,
        *,
        task: str,
        workspace_root: Path,
        artifact_context: Dict[str, str],
        workspace_scan: Dict[str, Any],
        relevant_context: Dict[str, str],
        inputs: Dict[str, Any],
    ) -> List[CodingPhasePlan]:
        """Generate a phased execution plan with AI and heuristic fallback."""
        agent_config = self._get_agent_config()
        prompt = (
            "Generate a phased implementation plan as strict JSON for an autonomous coding agent.\n"
            "Return only JSON with shape "
            "{\"phases\": [{\"name\": \"Phase name\", \"goal\": \"goal\", \"todo\": [\"step\"], \"validation\": [\"check\"]}]}.\n"
            f"Surface: {self.surface_name}\n"
            f"Workspace root: {self._relpath(workspace_root)}\n"
            f"Task: {task}\n"
            f"Workspace files: {workspace_scan.get('files', [])[:30]}\n"
            f"Relevant files: {list(relevant_context.keys())}\n"
            f"Available artifacts: {list(artifact_context.keys())}\n"
            "Prefer 2-5 phases with 2-6 concrete TODO items per phase.\n"
            "The agent has real workspace tools and will implement, validate, and self-fix."
        )
        try:
            response = self.ai_interface.call_model(
                system_prompt="You are a planning sub-agent that returns strict JSON only.",
                user_message=prompt,
                model=agent_config.get("model", "claude-sonnet-4-20250514"),
                provider=agent_config.get("provider", "anthropic"),
                max_tokens=min(2000, int(agent_config.get("max_tokens", 8000))),
                temperature=0.1,
                agent_name=self.config_key,
                timeout=min(120, int(self.config.get("system", {}).get("timeout_per_phase", 600))),
            )
            parsed = extract_first_json_object(
                response.get("content", ""),
                validator=lambda payload: isinstance(payload, dict) and isinstance(payload.get("phases"), list),
            )
            if parsed:
                phase_plan = self._parse_phase_plan(parsed.get("phases", []))
                if phase_plan:
                    return phase_plan
        except Exception:
            pass
        return self._fallback_phase_plan(task)

    def flatten_phase_todos(self, phase_plan: Sequence[CodingPhasePlan]) -> List[str]:
        """Flatten phase TODO items into a single ordered list."""
        flattened: List[str] = []
        for phase in phase_plan:
            for item in phase.todo:
                flattened.append(f"{phase.name}: {item}")
        return self._unique_list(flattened)

    def execute_phase_plan(
        self,
        *,
        task: str,
        phase_plan: Sequence[CodingPhasePlan],
        workspace_root: Path,
        artifact_context: Dict[str, str],
        workspace_scan: Dict[str, Any],
        relevant_context: Dict[str, str],
        inputs: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Execute the phased coding plan with tool-driven batches."""
        touched_files: List[str] = []
        files_read: List[str] = list(relevant_context.keys())
        directories_created: List[str] = []
        directories_listed: List[str] = []
        deleted_paths: List[str] = []
        search_queries: List[str] = []
        command_history: List[str] = []
        phase_summaries: List[Dict[str, Any]] = []
        completion_summaries: List[str] = []
        usage = {"input_tokens": 0, "output_tokens": 0}
        errors: List[str] = []

        if not phase_plan:
            return {
                "touched_files": [],
                "files_read": files_read,
                "directories_created": directories_created,
                "directories_listed": directories_listed,
                "deleted_paths": deleted_paths,
                "search_queries": search_queries,
                "command_history": command_history,
                "phase_summaries": phase_summaries,
                "completion_summary": "",
                "usage": usage,
                "errors": [],
            }

        path_normalizer = self.build_path_normalizer(workspace_root)
        agent_config = self._get_agent_config()
        total_phases = len(phase_plan)

        for phase_index, phase in enumerate(phase_plan, start=1):
            phase_status = {"name": phase.name, "status": "SUCCESS", "summary": ""}
            phase_touched_before = len(touched_files)
            phase_batches = self._chunk(list(phase.todo), 8)
            if not phase_batches:
                phase_batches = [[]]

            for batch_index, batch in enumerate(phase_batches, start=1):
                handler = ToolHandler(
                    project_root=self.project_root,
                    path_normalizer=path_normalizer,
                    generation_tracker=self.generation_tracker,
                )
                system_prompt = self._build_batch_system_prompt(
                    workspace_root=workspace_root,
                    artifact_context=artifact_context,
                    workspace_scan=workspace_scan,
                    relevant_context=relevant_context,
                    phase=phase,
                    phase_index=phase_index,
                    phase_count=total_phases,
                    batch=batch,
                    batch_index=batch_index,
                    batch_count=len(phase_batches),
                )
                user_message = self._build_batch_user_message(task=task, phase=phase, batch=batch, inputs=inputs)
                try:
                    response = self.ai_interface.call_model_with_tools(
                        system_prompt=system_prompt,
                        user_message=user_message,
                        model=agent_config.get("model", "claude-sonnet-4-20250514"),
                        provider=agent_config.get("provider", "anthropic"),
                        max_tokens=agent_config.get("max_tokens", 8000),
                        temperature=agent_config.get("temperature", 0.2),
                        tool_handler=handler,
                        agent_name=self.config_key,
                        timeout=self.config.get("system", {}).get("timeout_per_phase", 600),
                        max_tool_rounds=self.config.get("system", {}).get("coding_agent_max_tool_rounds", 40),
                    )
                    usage["input_tokens"] += int(response.get("usage", {}).get("input_tokens", 0))
                    usage["output_tokens"] += int(response.get("usage", {}).get("output_tokens", 0))
                except Exception as exc:
                    phase_status["status"] = "FAILED"
                    phase_status["summary"] = f"batch {batch_index} failed: {exc}"
                    errors.append(f"Phase {phase.name} batch {batch_index} failed: {exc}")
                    break

                summary = handler.summary
                touched_files.extend(response.get("touched_files", []))
                files_read.extend(summary.files_read)
                directories_created.extend(summary.directories_created)
                directories_listed.extend(getattr(summary, "directories_listed", []))
                errors.extend(summary.errors)
                deleted_paths.extend(getattr(summary, "paths_deleted", []))
                search_queries.extend(getattr(summary, "search_queries", []))
                command_history.extend(getattr(summary, "commands_run", []))

                if response.get("completion_summary"):
                    completion_summaries.append(str(response.get("completion_summary")))

            if phase_status["status"] == "SUCCESS":
                phase_touch_count = len(self._unique_list(touched_files)) - len(self._unique_list(touched_files[:phase_touched_before]))
                phase_status["summary"] = f"{phase_touch_count} file(s) touched"
            phase_summaries.append(phase_status)

        return {
            "touched_files": self._unique_list(touched_files),
            "files_read": self._unique_list(files_read),
            "directories_created": self._unique_list(directories_created),
            "directories_listed": self._unique_list(directories_listed),
            "deleted_paths": self._unique_list(deleted_paths),
            "search_queries": self._unique_list(search_queries),
            "command_history": self._unique_list(command_history),
            "phase_summaries": phase_summaries,
            "completion_summary": " | ".join(self._unique_list(completion_summaries)),
            "usage": usage,
            "errors": errors,
        }

    def run_validation_loop(
        self,
        *,
        task: str,
        workspace_root: Path,
        touched_files: Sequence[str],
        todo_items: Sequence[str],
        artifact_context: Dict[str, str],
        inputs: Dict[str, Any],
    ) -> tuple[List[ValidationRecord], List[str]]:
        """Run build/lint/test validation and attempt targeted fixes."""
        validation_records: List[ValidationRecord] = []
        errors: List[str] = []
        commands = self.build_validation_commands(workspace_root)
        if not commands:
            return validation_records, errors

        max_rounds = max(1, int(self.config.get("system", {}).get("coding_agent_validation_iterations", 2)))
        for round_index in range(1, max_rounds + 1):
            validation_records = []
            failing_records: List[ValidationRecord] = []
            for command in commands:
                record = self.run_cli_command(
                    command=command["command"],
                    cwd=command["cwd"],
                    timeout=command.get("timeout", 300),
                    name=command["name"],
                )
                validation_records.append(record)
                if not record.passed:
                    failing_records.append(record)

            project_check = self._run_project_validator()
            if project_check:
                validation_records.append(project_check)
                if not project_check.passed:
                    failing_records.append(project_check)

            if not failing_records:
                return validation_records, errors

            if round_index >= max_rounds:
                errors.extend(f"{record.name} failed" for record in failing_records)
                return validation_records, errors

            try:
                self._attempt_validation_fix(
                    task=task,
                    workspace_root=workspace_root,
                    touched_files=touched_files,
                    todo_items=todo_items,
                    artifact_context=artifact_context,
                    failing_records=failing_records,
                    inputs=inputs,
                )
            except Exception as exc:
                errors.append(f"Validation fix loop failed: {exc}")
                return validation_records, errors

        return validation_records, errors

    def build_validation_commands(self, workspace_root: Path) -> List[Dict[str, Any]]:
        """Infer build/lint/test commands for the current workspace."""
        commands: List[Dict[str, Any]] = []
        package_json = workspace_root / "package.json"
        if package_json.exists():
            try:
                package = json.loads(package_json.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                package = {}
            scripts = package.get("scripts", {}) if isinstance(package, dict) else {}
            if "typecheck" in scripts:
                commands.append({"name": "typecheck", "command": "npm run typecheck", "cwd": workspace_root, "timeout": 600})
            elif (workspace_root / "tsconfig.json").exists():
                commands.append({"name": "typecheck", "command": "npx tsc --noEmit", "cwd": workspace_root, "timeout": 600})
            if "build" in scripts:
                commands.append({"name": "build", "command": "npm run build", "cwd": workspace_root, "timeout": 600})
            if "lint" in scripts:
                commands.append({"name": "lint", "command": "npm run lint", "cwd": workspace_root, "timeout": 600})
            if "test" in scripts:
                commands.append({"name": "tests", "command": "npm test -- --runInBand", "cwd": workspace_root, "timeout": 600})

        has_pyproject = (workspace_root / "pyproject.toml").exists()
        has_requirements = (workspace_root / "requirements.txt").exists()
        if has_pyproject or has_requirements:
            if (workspace_root / "tests").exists():
                commands.append({"name": "tests", "command": "pytest", "cwd": workspace_root, "timeout": 600})
            if has_pyproject:
                commands.append(
                    {"name": "lint", "command": "python -m compileall .", "cwd": workspace_root, "timeout": 300}
                )

        deduped: List[Dict[str, Any]] = []
        seen = set()
        for item in commands:
            key = (item["name"], str(item["cwd"]), item["command"])
            if key in seen:
                continue
            seen.add(key)
            deduped.append(item)
        return deduped

    def run_cli_command(
        self,
        *,
        command: str,
        cwd: Path,
        timeout: int,
        name: str,
    ) -> ValidationRecord:
        """Run a CLI command inside the workspace."""
        result = self.execute_command(command=command, cwd=cwd, timeout=timeout)
        return ValidationRecord(
            name=name,
            command=command,
            cwd=self._relpath(cwd),
            passed=result["exit_code"] == 0,
            exit_code=result["exit_code"],
            output=result["output"],
        )

    def execute_command(self, *, command: str, cwd: Path, timeout: int = 300) -> Dict[str, Any]:
        """Safe local CLI execution wrapper."""
        resolved_cwd = cwd.resolve()
        resolved_cwd.relative_to(self.project_root)
        completed = subprocess.run(
            command,
            cwd=str(resolved_cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=True,
        )
        output = (completed.stdout or "") + (completed.stderr or "")
        return {
            "exit_code": int(completed.returncode),
            "output": output[-12000:],
        }

    def search_repository(self, query: str, *, path: Optional[str] = None, max_results: int = 20) -> List[Dict[str, Any]]:
        """Search the repository for a keyword."""
        query = str(query or "").strip()
        if not query:
            return []
        search_root = self.project_root / path if path else self.project_root
        search_root = search_root.resolve()
        search_root.relative_to(self.project_root)

        rg_path = shutil.which("rg")
        if rg_path:
            completed = subprocess.run(
                [rg_path, "--line-number", "--color", "never", "--hidden", "--glob", "!.git", "--glob", "!node_modules", query, str(search_root)],
                capture_output=True,
                text=True,
                timeout=60,
            )
            lines = [line for line in (completed.stdout or "").splitlines() if line.strip()]
            results: List[Dict[str, Any]] = []
            for line in lines[:max_results]:
                parts = line.split(":", 3)
                if len(parts) < 4:
                    continue
                file_path, line_number, _, snippet = parts
                results.append(
                    {
                        "path": self._relpath(Path(file_path)),
                        "line": int(line_number),
                        "snippet": snippet.strip(),
                    }
                )
            return results

        results = []
        pattern = re.compile(re.escape(query), re.IGNORECASE)
        for candidate in search_root.rglob("*"):
            if len(results) >= max_results:
                break
            if self._is_ignored_path(candidate) or not candidate.is_file():
                continue
            try:
                content = candidate.read_text(encoding="utf-8")
            except Exception:
                continue
            for line_number, line in enumerate(content.splitlines(), start=1):
                if pattern.search(line):
                    results.append(
                        {
                            "path": self._relpath(candidate),
                            "line": line_number,
                            "snippet": line.strip(),
                        }
                    )
                    break
        return results

    def read_file(self, relative_path: str) -> str:
        """Read a file from the workspace."""
        path = self._resolve_project_path(relative_path)
        if not path.exists():
            raise FileNotFoundError(relative_path)
        return path.read_text(encoding="utf-8")

    def write_file(self, relative_path: str, content: str) -> None:
        """Write a file in the workspace."""
        path = self._resolve_project_path(relative_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def create_directory(self, relative_path: str) -> None:
        """Create a directory in the workspace."""
        path = self._resolve_project_path(relative_path)
        path.mkdir(parents=True, exist_ok=True)

    def delete_path(self, relative_path: str) -> None:
        """Delete a file or directory inside the workspace."""
        path = self._resolve_project_path(relative_path)
        if path == self.project_root:
            raise ValueError("Refusing to delete project root")
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()

    def write_run_artifacts(self, result: CodingAgentRunResult, todo_items: Sequence[str]) -> None:
        """Persist structured run artifacts."""
        json_artifact = f"coding/{self.run_artifact_basename}.json"
        text_artifact = f"coding/{self.run_artifact_basename}.md"
        todo_artifact = f"coding/{self.run_artifact_basename}_todo.json"
        phase_artifact = f"coding/{self.run_artifact_basename}_phases.json"
        self.artifact_manager.write_artifact(text_artifact, result.to_text())
        self.artifact_manager.write_artifact(json_artifact, json.dumps(result.to_payload(), indent=2))
        self.artifact_manager.write_artifact(todo_artifact, json.dumps({"todo": list(todo_items)}, indent=2))
        self.artifact_manager.write_artifact(
            phase_artifact,
            json.dumps({"phases": list(result.phase_plan), "phase_summaries": list(result.phase_summaries)}, indent=2),
        )

    def _attempt_validation_fix(
        self,
        *,
        task: str,
        workspace_root: Path,
        touched_files: Sequence[str],
        todo_items: Sequence[str],
        artifact_context: Dict[str, str],
        failing_records: Sequence[ValidationRecord],
        inputs: Dict[str, Any],
    ) -> None:
        """Use the coding agent itself to address failing validation."""
        path_normalizer = self.build_path_normalizer(workspace_root)
        agent_config = self._get_agent_config()
        handler = ToolHandler(
            project_root=self.project_root,
            path_normalizer=path_normalizer,
            generation_tracker=self.generation_tracker,
        )
        failing_files = self._collect_validation_target_files(touched_files)
        failing_file_context = self.read_file_context(failing_files)
        failure_report = "\n".join(
            f"- {record.name}: {record.command}\n{record.output[-3000:]}"
            for record in failing_records
        )
        system_prompt = (
            f"You are the {self.agent_interface_name} validation-fix loop inside MUMMY.\n"
            f"Workspace root: {self._relpath(workspace_root)}\n"
            "Fix the failing validations using the available tools.\n"
            "Read files before editing them. Apply minimal changes. Re-run commands when needed."
        )
        user_message = (
            f"Original task:\n{task}\n\n"
            f"Current TODO list:\n{json.dumps(list(todo_items), indent=2)}\n\n"
            f"Validation failures:\n{failure_report}\n\n"
            f"Relevant files:\n{json.dumps(failing_file_context, indent=2)}\n\n"
            f"Available artifacts:\n{json.dumps(artifact_context, indent=2)}\n\n"
            f"Manager inputs:\n{json.dumps(inputs, indent=2, default=str)}"
        )
        self.ai_interface.call_model_with_tools(
            system_prompt=system_prompt,
            user_message=user_message,
            model=agent_config.get("model", "claude-sonnet-4-20250514"),
            provider=agent_config.get("provider", "anthropic"),
            max_tokens=agent_config.get("max_tokens", 8000),
            temperature=0.1,
            tool_handler=handler,
            agent_name=self.config_key,
            timeout=self.config.get("system", {}).get("timeout_per_phase", 600),
            max_tool_rounds=self.config.get("system", {}).get("coding_agent_max_tool_rounds", 30),
        )

    def _run_project_validator(self) -> Optional[ValidationRecord]:
        """Run the coarse project validator when a generated app exists."""
        if not ((self.project_root / "frontend").exists() or (self.project_root / "backend").exists()):
            return None
        try:
            validator = ProjectValidator(self.project_root)
            validation = validator.validate_all()
        except Exception as exc:
            return ValidationRecord(
                name="project_validator",
                command="internal ProjectValidator",
                cwd=".",
                passed=False,
                exit_code=1,
                output=str(exc),
            )

        output = f"warnings={len(validation.warnings)} mistakes={len(validation.mistakes)}"
        if validation.mistakes:
            output += "\n" + "\n".join(
                f"- {mistake.severity.value}: {mistake.name} ({', '.join(mistake.affected_files[:4])})"
                for mistake in validation.mistakes[:8]
            )
        return ValidationRecord(
            name="project_validator",
            command="internal ProjectValidator",
            cwd=".",
            passed=validation.is_valid,
            exit_code=0 if validation.is_valid else 1,
            output=output,
        )

    def _build_batch_system_prompt(
        self,
        *,
        workspace_root: Path,
        artifact_context: Dict[str, str],
        workspace_scan: Dict[str, Any],
        relevant_context: Dict[str, str],
        phase: CodingPhasePlan,
        phase_index: int,
        phase_count: int,
        batch: Sequence[str],
        batch_index: int,
        batch_count: int,
    ) -> str:
        return (
            f"You are the {self.agent_interface_name} autonomous coding assistant in the MUMMY system.\n"
            f"Surface: {self.surface_name}\n"
            f"Workspace root: {self._relpath(workspace_root)}\n"
            f"Current phase: {phase_index}/{phase_count} - {phase.name}\n"
            f"Current batch: {batch_index}/{batch_count}\n"
            "Workflow:\n"
            "1. Understand the task, current phase goal, and current TODO batch.\n"
            "2. Inspect the live workspace first using list_directory, search_repo, and read_file.\n"
            "3. Modify only the files needed for the current phase.\n"
            "4. Use list_directory, search_repo, read_file, patch_file, edit_file, write_file, create_directory, delete_path, run_command, and task_complete when needed.\n"
            "5. Always read an existing file before editing it.\n"
            "6. Prefer minimal edits over full rewrites.\n"
            "7. Run validation commands during the phase when useful, and fix errors before finishing.\n"
            "8. Stay inside the workspace and do not touch protected paths.\n"
            "9. Call task_complete with a short summary when this batch is done.\n"
            f"Workspace scan: {json.dumps(workspace_scan, indent=2)}\n"
            f"Available artifacts: {json.dumps(artifact_context, indent=2)}\n"
            f"Bootstrap file excerpts: {json.dumps(relevant_context, indent=2)}\n"
            f"Phase goal: {phase.goal}\n"
            f"Phase validation targets: {json.dumps(list(phase.validation), indent=2)}\n"
            f"TODO batch: {json.dumps(list(batch), indent=2)}\n"
        )

    def _build_batch_user_message(
        self,
        *,
        task: str,
        phase: CodingPhasePlan,
        batch: Sequence[str],
        inputs: Dict[str, Any],
    ) -> str:
        return (
            f"Task:\n{task}\n\n"
            f"Current phase:\n{json.dumps(phase.to_payload(), indent=2)}\n\n"
            f"Execute only this TODO batch:\n{json.dumps(list(batch), indent=2)}\n\n"
            f"Manager inputs:\n{json.dumps(inputs, indent=2, default=str)}"
        )

    def _load_artifact_context(self) -> Dict[str, str]:
        context: Dict[str, str] = {}
        artifact_names = [
            "planning/PROJECT_PLAN.md",
            "planning/REQUIREMENTS.md",
            "architecture/ARCHITECTURE.md",
            "design/DESIGN_RESEARCH.md",
            "coding/API_CONTRACT.json",
            "coding/FRONTEND_API_INTEGRATION.json",
            "coding/BACKEND_MANIFEST.json",
            "coding/FRONTEND_MANIFEST.json",
        ]
        for artifact_name in artifact_names:
            if self.artifact_manager.artifact_exists(artifact_name):
                try:
                    context[artifact_name] = self.artifact_manager.read_artifact(artifact_name)[:4000]
                except Exception:
                    continue
        return context

    def _get_agent_config(self) -> Dict[str, Any]:
        return self.config.get("agents", {}).get(self.config_key, {})

    def _fallback_phase_plan(self, task: str) -> List[CodingPhasePlan]:
        steps = [
            f"scan the {self.surface_name} workspace for existing files and integration points",
            f"read the relevant {self.surface_name} files before modifying them",
        ]
        keywords = self._extract_keywords(task)
        if any(keyword in {"api", "endpoint", "route", "controller"} for keyword in keywords):
            steps.append("implement or update the API surface and its connected logic")
        if any(keyword in {"component", "page", "layout", "ui"} for keyword in keywords):
            steps.append("implement or update the UI surface and its local dependencies")
        if any(keyword in {"model", "schema", "entity", "database"} for keyword in keywords):
            steps.append("update the data model or persistence layer required by the task")
        steps = self._unique_list(steps)
        return [
            CodingPhasePlan(
                name="Discovery",
                goal=f"Understand the current {self.surface_name} workspace and locate the right integration points.",
                todo=steps[:2] or [f"inspect the {self.surface_name} workspace"],
                validation=["Confirm the targeted files and folders exist before editing."],
            ),
            CodingPhasePlan(
                name="Implementation",
                goal=f"Implement the requested {self.surface_name} changes with minimal, correct edits.",
                todo=steps[2:] or [f"implement the requested {self.surface_name} changes"],
                validation=["Use local reasoning and targeted commands to catch obvious integration mistakes."],
            ),
            CodingPhasePlan(
                name="Validation",
                goal="Run the strongest available checks, fix failures, and leave the workspace in a passing state.",
                todo=[
                    "run build, lint, and relevant tests",
                    "fix any validation failures and rerun the affected checks",
                ],
                validation=["The final workspace should pass build/lint/tests when those commands exist."],
            ),
        ]

    def _parse_phase_plan(self, phases: Sequence[Any]) -> List[CodingPhasePlan]:
        """Normalize an AI-produced phase plan."""
        normalized: List[CodingPhasePlan] = []
        for raw in phases:
            if not isinstance(raw, dict):
                continue
            name = str(raw.get("name", "") or "").strip()
            goal = str(raw.get("goal", "") or "").strip()
            todo = [str(item).strip() for item in raw.get("todo", []) if str(item).strip()]
            validation = [str(item).strip() for item in raw.get("validation", []) if str(item).strip()]
            if not name:
                name = f"Phase {len(normalized) + 1}"
            if not goal:
                goal = f"Complete {name.lower()} for the current {self.surface_name} task."
            if not todo:
                continue
            normalized.append(
                CodingPhasePlan(
                    name=name,
                    goal=goal,
                    todo=todo[:10],
                    validation=validation[:6],
                )
            )
        return normalized[:6]

    def _collect_validation_target_files(self, touched_files: Sequence[str]) -> List[str]:
        targets = [path for path in touched_files if path]
        conventional = [
            f"{self.default_workspace_dir}/package.json",
            f"{self.default_workspace_dir}/tsconfig.json",
        ]
        return self._unique_list(targets + conventional)[:10]

    def _resolve_project_path(self, relative_path: str) -> Path:
        normalized = self._normalize_rel_path(relative_path)
        resolved = (self.project_root / normalized).resolve()
        resolved.relative_to(self.project_root)
        return resolved

    def _relpath(self, path: Path) -> str:
        try:
            return path.resolve().relative_to(self.project_root).as_posix()
        except Exception:
            return path.as_posix()

    def _normalize_rel_path(self, path: str) -> str:
        normalized = str(path or "").replace("\\", "/").strip().lstrip("/")
        if normalized.startswith("./"):
            normalized = normalized[2:]
        return normalized

    def _is_ignored_path(self, path: Path) -> bool:
        ignored = {".git", ".artifacts", "node_modules", "dist", "build", "__pycache__", ".pytest_cache"}
        return any(part in ignored for part in path.parts)

    def _extract_keywords(self, task: str) -> List[str]:
        words = re.findall(r"[A-Za-z][A-Za-z0-9_-]{2,}", str(task or "").lower())
        keywords = [word for word in words if word not in _STOP_WORDS]
        return self._unique_list(keywords)[:8]

    def _chunk(self, items: Sequence[str], size: int) -> List[List[str]]:
        return [list(items[index:index + size]) for index in range(0, len(items), size)] or [[]]

    def _unique_list(self, values: Iterable[str]) -> List[str]:
        ordered: List[str] = []
        seen = set()
        for value in values:
            normalized = str(value or "").strip()
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            ordered.append(normalized)
        return ordered
