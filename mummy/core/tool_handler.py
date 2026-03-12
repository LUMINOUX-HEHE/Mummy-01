"""
Tool-based file generation handler for MUMMY.

Replaces the regex-based markdown extraction approach with direct
tool calls (read_file, patch_file, write_file, create_directory) that AI models can invoke
during code generation.

This eliminates the fragile regex parsing pipeline and gives atomic,
per-file generation with real-time progress tracking.
"""

import json
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field

logger = logging.getLogger('mummy.tool_handler')

# Lazy import to avoid circular
_tracker = None

def _get_tracker():
    """Lazy-load the global file generation tracker"""
    global _tracker
    if _tracker is None:
        try:
            from .file_generation_tracker import get_tracker
            _tracker = get_tracker()
        except Exception:
            _tracker = None
    return _tracker


# ============================================================
# Tool Definitions - Anthropic format
# ============================================================
MUMMY_TOOLS_ANTHROPIC = [
    {
        "name": "read_file",
        "description": (
            "Read an existing file from the project before editing it. "
            "Use this to inspect the current implementation, imports, and surrounding code."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative file path from project root."
                },
                "start_line": {
                    "type": "integer",
                    "description": "1-based start line number to read from. Defaults to 1."
                },
                "end_line": {
                    "type": "integer",
                    "description": "1-based end line number to read to. Defaults to 200."
                }
            },
            "required": ["path"]
        }
    },
    {
        "name": "list_directory",
        "description": (
            "List files and folders in a workspace directory. "
            "Use this before inventing paths or when you need to inspect structure."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative directory path from project root. Use '.' for the project root."
                },
                "recursive": {
                    "type": "boolean",
                    "description": "Whether to list recursively. Defaults to false."
                },
                "max_depth": {
                    "type": "integer",
                    "description": "Maximum recursion depth when recursive is true. Defaults to 2."
                }
            },
            "required": ["path"]
        }
    },
    {
        "name": "patch_file",
        "description": (
            "Apply a targeted in-place edit to an existing file. "
            "Prefer this over rewriting the entire file when only a focused change is needed."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative file path from project root."
                },
                "search": {
                    "type": "string",
                    "description": "Exact text to find in the file."
                },
                "replace": {
                    "type": "string",
                    "description": "Replacement text."
                },
                "replace_all": {
                    "type": "boolean",
                    "description": "Set true to replace all matches. Defaults to false."
                }
            },
            "required": ["path", "search", "replace"]
        }
    },
    {
        "name": "edit_file",
        "description": (
            "Make a surgical edit to an existing file by replacing exact old_content with new_content. "
            "Use this when you already know the exact block to change."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative file path from project root."
                },
                "old_content": {
                    "type": "string",
                    "description": "Exact text to replace. Include enough surrounding context to make it unique."
                },
                "new_content": {
                    "type": "string",
                    "description": "Replacement text."
                }
            },
            "required": ["path", "old_content", "new_content"]
        }
    },
    {
        "name": "write_file",
        "description": (
            "Create or overwrite a file in the project. Use this for ALL code files, "
            "config files, JSON manifests, and any other project files. "
            "Parent directories are created automatically."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": (
                        "Relative file path from project root. "
                        "Examples: 'frontend/src/App.tsx', 'backend/src/main.ts', "
                        "'.artifacts/coding/API_CONTRACT.json'"
                    )
                },
                "content": {
                    "type": "string",
                    "description": "Complete file content to write. Must be the full file, not a partial snippet."
                }
            },
            "required": ["path", "content"]
        }
    },
    {
        "name": "create_directory",
        "description": "Create a directory structure in the project. Parent directories are created automatically.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative directory path from project root. Example: 'frontend/src/components/ui'"
                }
            },
            "required": ["path"]
        }
    },
    {
        "name": "delete_path",
        "description": "Delete a file or directory inside the project workspace when a conflicting or obsolete path must be removed.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative file or directory path from project root."
                }
            },
            "required": ["path"]
        }
    },
    {
        "name": "search_repo",
        "description": "Search the repository for a text pattern and return matching files and line snippets.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Text or regex-like search pattern."
                },
                "path": {
                    "type": "string",
                    "description": "Optional relative subdirectory to constrain the search."
                },
                "max_results": {
                    "type": "integer",
                    "description": "Maximum number of matches to return. Defaults to 20."
                }
            },
            "required": ["query"]
        }
    },
    {
        "name": "run_command",
        "description": "Run a CLI command inside the workspace for validation, builds, tests, installs, or migrations.",
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "Shell command to execute."
                },
                "cwd": {
                    "type": "string",
                    "description": "Optional relative working directory inside the project."
                },
                "timeout": {
                    "type": "integer",
                    "description": "Timeout in seconds. Defaults to 300."
                }
            },
            "required": ["command"]
        }
    },
    {
        "name": "task_complete",
        "description": (
            "Signal that the current coding batch or validation-fix task is complete. "
            "Include a short summary of what changed."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "summary": {
                    "type": "string",
                    "description": "Short summary of the completed work."
                }
            },
            "required": ["summary"]
        }
    }
]


# ============================================================
# Tool Definitions - OpenAI-compatible format (NVIDIA, OpenRouter, etc.)
# ============================================================
MUMMY_TOOLS_OPENAI = [
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": (
                "Read an existing file from the project before editing it. "
                "Use this to inspect the current implementation, imports, and surrounding code."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative file path from project root."
                    },
                    "start_line": {
                        "type": "integer",
                        "description": "1-based start line number to read from. Defaults to 1."
                    },
                    "end_line": {
                        "type": "integer",
                        "description": "1-based end line number to read to. Defaults to 200."
                    }
                },
                "required": ["path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_directory",
            "description": (
                "List files and folders in a workspace directory. "
                "Use this before inventing paths or when you need to inspect structure."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative directory path from project root. Use '.' for the project root."
                    },
                    "recursive": {
                        "type": "boolean",
                        "description": "Whether to list recursively. Defaults to false."
                    },
                    "max_depth": {
                        "type": "integer",
                        "description": "Maximum recursion depth when recursive is true. Defaults to 2."
                    }
                },
                "required": ["path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "patch_file",
            "description": (
                "Apply a targeted in-place edit to an existing file. "
                "Prefer this over rewriting the entire file when only a focused change is needed."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative file path from project root."
                    },
                    "search": {
                        "type": "string",
                        "description": "Exact text to find in the file."
                    },
                    "replace": {
                        "type": "string",
                        "description": "Replacement text."
                    },
                    "replace_all": {
                        "type": "boolean",
                        "description": "Set true to replace all matches. Defaults to false."
                    }
                },
                "required": ["path", "search", "replace"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "edit_file",
            "description": (
                "Make a surgical edit to an existing file by replacing exact old_content with new_content. "
                "Use this when you already know the exact block to change."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative file path from project root."
                    },
                    "old_content": {
                        "type": "string",
                        "description": "Exact text to replace. Include enough surrounding context to make it unique."
                    },
                    "new_content": {
                        "type": "string",
                        "description": "Replacement text."
                    }
                },
                "required": ["path", "old_content", "new_content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "task_complete",
            "description": (
                "Signal that the current coding batch or validation-fix task is complete. "
                "Include a short summary of what changed."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "summary": {
                        "type": "string",
                        "description": "Short summary of the completed work."
                    }
                },
                "required": ["summary"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": (
                "Create or overwrite a file in the project. Use this for ALL code files, "
                "config files, JSON manifests, and any other project files. "
                "Parent directories are created automatically."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": (
                            "Relative file path from project root. "
                            "Examples: 'frontend/src/App.tsx', 'backend/src/main.ts', "
                            "'.artifacts/coding/API_CONTRACT.json'"
                        )
                    },
                    "content": {
                        "type": "string",
                        "description": "Complete file content to write. Must be the full file, not a partial snippet."
                    }
                },
                "required": ["path", "content"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_directory",
            "description": "Create a directory structure in the project. Parent directories are created automatically.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative directory path from project root. Example: 'frontend/src/components/ui'"
                    }
                },
                "required": ["path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "delete_path",
            "description": "Delete a file or directory inside the project workspace when a conflicting or obsolete path must be removed.",
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative file or directory path from project root."
                    }
                },
                "required": ["path"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_repo",
            "description": "Search the repository for a text pattern and return matching files and line snippets.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Text or regex-like search pattern."
                    },
                    "path": {
                        "type": "string",
                        "description": "Optional relative subdirectory to constrain the search."
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Maximum number of matches to return. Defaults to 20."
                    }
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "run_command",
            "description": "Run a CLI command inside the workspace for validation, builds, tests, installs, or migrations.",
            "parameters": {
                "type": "object",
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "Shell command to execute."
                    },
                    "cwd": {
                        "type": "string",
                        "description": "Optional relative working directory inside the project."
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "Timeout in seconds. Defaults to 300."
                    }
                },
                "required": ["command"]
            }
        }
    }
]


# ============================================================
# System prompt prefix for tool-based generation
# ============================================================
TOOL_USE_PROMPT_PREFIX = """
=== FILE GENERATION MODE: TOOL-BASED ===
You must work like a coding agent using tools.
Use list_directory and search_repo to inspect structure, read_file to inspect existing files,
patch_file or edit_file to make focused edits, write_file to create new files or replace a file completely,
create_directory when needed, delete_path to remove obsolete files, run_command for validation,
and task_complete when the current batch is finished.
Do NOT output code inside markdown code blocks with File: markers.

Rules:
1. Inspect existing files with read_file before editing them
2. Prefer patch_file or edit_file for existing files when the change is focused
3. Use write_file once per new file or full replacement
4. Use correct relative paths (e.g., 'frontend/src/App.tsx', 'backend/src/main.ts')
5. Use list_directory or search_repo before inventing imports, routes, DTOs, components, or services
6. Generate ALL required files for this phase - do not skip any
7. Each write_file call should contain the ENTIRE file, not partial content
8. If a patch fails, read the file again and retry with a more exact search string
9. Use run_command for builds, lint, tests, installs, and migrations when verification is required
10. Stay inside the workspace. Do not modify .git, node_modules, dist, build, or other protected paths.
11. Call task_complete with a short summary when you finish the current batch.

"""


@dataclass
class ToolResult:
    """Result from executing a single tool call"""
    tool_use_id: str
    name: str
    success: bool
    result: str
    file_path: Optional[str] = None


@dataclass
class ToolExecutionSummary:
    """Summary of all tool executions in a generation session"""
    files_written: List[str] = field(default_factory=list)
    files_patched: List[str] = field(default_factory=list)
    files_read: List[str] = field(default_factory=list)
    directories_created: List[str] = field(default_factory=list)
    paths_deleted: List[str] = field(default_factory=list)
    directories_listed: List[str] = field(default_factory=list)
    search_queries: List[str] = field(default_factory=list)
    commands_run: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    total_tool_calls: int = 0
    total_api_rounds: int = 0
    task_completed: bool = False
    completion_summary: str = ""


class ToolHandler:
    """
    Handles tool execution for MUMMY's code generation.

    Replaces regex-based markdown extraction with direct file operations
    via structured tool calls from the AI model.
    
    Now integrates with FileGenerationTracker for real-time vibe-coding-style
    output showing each file being generated one by one.
    """

    def __init__(
        self,
        project_root: Path,
        path_normalizer: Optional[Callable[[str], str]] = None,
        generation_tracker=None,
    ):
        """
        Args:
            project_root: Root directory for the generated project
            path_normalizer: Optional function to normalize/fix file paths
                           (e.g., enforce TypeScript extensions, prepend 'frontend/')
            generation_tracker: Optional FileGenerationTracker for live progress
        """
        self.project_root = project_root
        self.path_normalizer = path_normalizer
        self.summary = ToolExecutionSummary()
        self.tracker = generation_tracker or _get_tracker()
        self._protected_parts = {
            ".git",
            "node_modules",
            "dist",
            "build",
            "__pycache__",
            ".pytest_cache",
            ".next",
            ".nuxt",
            ".venv",
            "venv",
        }
        self._dangerous_command_markers = [
            "git reset --hard",
            "git clean -fd",
            "git checkout --",
            "rm -rf /",
            "rmdir /s /q",
            "del /f /s /q",
            "format ",
            "shutdown ",
            "reboot ",
            "mkfs",
        ]

    def reset(self):
        """Reset the execution summary for a new generation session"""
        self.summary = ToolExecutionSummary()

    def _normalize_tool_path(self, path: str) -> str:
        normalized = str(path or "").replace("\\", "/").strip()
        if self.path_normalizer and normalized:
            normalized = self.path_normalizer(normalized)
        return normalized

    def _resolve_workspace_path(self, path: str) -> tuple[str, Path]:
        normalized = self._normalize_tool_path(path).lstrip("/")
        resolved = (self.project_root / normalized).resolve()
        resolved.relative_to(self.project_root.resolve())
        return normalized, resolved

    def _is_protected_path(self, target_path: Path) -> bool:
        return any(part in self._protected_parts for part in target_path.parts)

    def _ensure_mutable_path(self, target_path: Path, path_label: str) -> Optional[ToolResult]:
        if self._is_protected_path(target_path):
            return ToolResult(
                tool_use_id="",
                name="path_guard",
                success=False,
                result=f"Error: refusing to modify protected path: {path_label}",
                file_path=path_label,
            )
        return None

    def execute_tool(self, name: str, arguments: Dict[str, Any], tool_use_id: str = "") -> ToolResult:
        """
        Execute a single tool call.

        Args:
            name: Tool name ('read_file', 'patch_file', 'write_file' or 'create_directory')
            arguments: Tool arguments dict
            tool_use_id: Unique ID for this tool call (from the API response)

        Returns:
            ToolResult with execution outcome
        """
        self.summary.total_tool_calls += 1

        try:
            if name == "write_file":
                return self._execute_write_file(arguments, tool_use_id)
            elif name == "list_directory":
                return self._execute_list_directory(arguments, tool_use_id)
            elif name == "read_file":
                return self._execute_read_file(arguments, tool_use_id)
            elif name == "patch_file":
                return self._execute_patch_file(arguments, tool_use_id)
            elif name == "edit_file":
                return self._execute_edit_file(arguments, tool_use_id)
            elif name == "create_directory":
                return self._execute_create_directory(arguments, tool_use_id)
            elif name == "delete_path":
                return self._execute_delete_path(arguments, tool_use_id)
            elif name == "search_repo":
                return self._execute_search_repo(arguments, tool_use_id)
            elif name == "run_command":
                return self._execute_run_command(arguments, tool_use_id)
            elif name == "task_complete":
                return self._execute_task_complete(arguments, tool_use_id)
            else:
                error_msg = f"Unknown tool: {name}"
                self.summary.errors.append(error_msg)
                return ToolResult(
                    tool_use_id=tool_use_id,
                    name=name,
                    success=False,
                    result=error_msg
                )
        except Exception as e:
            error_msg = f"Tool execution error ({name}): {str(e)}"
            self.summary.errors.append(error_msg)
            logger.error(error_msg)
            return ToolResult(
                tool_use_id=tool_use_id,
                name=name,
                success=False,
                result=error_msg
            )

    def _execute_write_file(self, arguments: Dict[str, Any], tool_use_id: str) -> ToolResult:
        """Execute write_file tool - creates/overwrites a file with live tracking"""
        path = arguments.get("path", "")
        content = arguments.get("content", "")

        if not path:
            return ToolResult(
                tool_use_id=tool_use_id,
                name="write_file",
                success=False,
                result="Error: 'path' parameter is required"
            )

        path, file_path = self._resolve_workspace_path(path)
        guard = self._ensure_mutable_path(file_path, path)
        if guard:
            guard.tool_use_id = tool_use_id
            guard.name = "write_file"
            return guard

        # Signal file generation started (live tracking)
        if self.tracker:
            try:
                self.tracker.file_started(path)
            except Exception:
                pass

        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding='utf-8')

        self.summary.files_written.append(path)

        # Signal file generation completed (live tracking)
        if self.tracker:
            try:
                self.tracker.file_completed(path, content, size=len(content))
            except Exception:
                pass
        else:
            # Fallback to simple print if no tracker
            print(f"[TOOL] write_file: {path} ({len(content)} chars)")

        return ToolResult(
            tool_use_id=tool_use_id,
            name="write_file",
            success=True,
            result=f"File written: {path} ({len(content)} chars)",
            file_path=path
        )

    def _execute_read_file(self, arguments: Dict[str, Any], tool_use_id: str) -> ToolResult:
        """Execute read_file tool and return numbered file content."""
        path = arguments.get("path", "")
        start_line = max(1, int(arguments.get("start_line", 1) or 1))
        end_line = arguments.get("end_line", 200)
        end_line = max(start_line, int(end_line or 200))

        if not path:
            return ToolResult(
                tool_use_id=tool_use_id,
                name="read_file",
                success=False,
                result="Error: 'path' parameter is required"
            )

        path, file_path = self._resolve_workspace_path(path)
        if not file_path.exists() or file_path.is_dir():
            return ToolResult(
                tool_use_id=tool_use_id,
                name="read_file",
                success=False,
                result=f"Error: file not found: {path}",
                file_path=path
            )

        content = file_path.read_text(encoding='utf-8')
        lines = content.splitlines()
        selected = lines[start_line - 1:end_line]
        numbered = "\n".join(
            f"{line_no:5}: {line}"
            for line_no, line in enumerate(selected, start=start_line)
        )
        result_text = (
            f"FILE: {path}\n"
            f"LINES: {start_line}-{min(end_line, len(lines))}\n"
            f"{numbered}"
        ).rstrip()

        self.summary.files_read.append(path)
        return ToolResult(
            tool_use_id=tool_use_id,
            name="read_file",
            success=True,
            result=result_text,
            file_path=path
        )

    def _execute_list_directory(self, arguments: Dict[str, Any], tool_use_id: str) -> ToolResult:
        """Execute list_directory tool."""
        path = arguments.get("path", "")
        recursive = bool(arguments.get("recursive", False))
        max_depth = max(1, int(arguments.get("max_depth", 2) or 2))

        if path == "":
            return ToolResult(
                tool_use_id=tool_use_id,
                name="list_directory",
                success=False,
                result="Error: 'path' parameter is required",
            )

        path, dir_path = self._resolve_workspace_path(path)
        if not dir_path.exists() or not dir_path.is_dir():
            return ToolResult(
                tool_use_id=tool_use_id,
                name="list_directory",
                success=False,
                result=f"Error: directory not found: {path}",
            )

        entries: List[str] = []
        if recursive:
            base_depth = len(dir_path.parts)
            for candidate in sorted(dir_path.rglob("*")):
                rel_depth = len(candidate.parts) - base_depth
                if rel_depth > max_depth or self._is_protected_path(candidate):
                    continue
                rel = candidate.relative_to(self.project_root).as_posix()
                suffix = "/" if candidate.is_dir() else ""
                entries.append(f"{rel}{suffix}")
        else:
            for candidate in sorted(dir_path.iterdir()):
                if self._is_protected_path(candidate):
                    continue
                rel = candidate.relative_to(self.project_root).as_posix()
                suffix = "/" if candidate.is_dir() else ""
                entries.append(f"{rel}{suffix}")

        self.summary.directories_listed.append(path)
        rendered = "\n".join(entries[:200]) if entries else "(empty)"
        return ToolResult(
            tool_use_id=tool_use_id,
            name="list_directory",
            success=True,
            result=f"DIRECTORY: {path}\n{rendered}",
        )

    def _execute_patch_file(self, arguments: Dict[str, Any], tool_use_id: str) -> ToolResult:
        """Execute patch_file tool with exact search/replace editing."""
        path = arguments.get("path", "")
        search = arguments.get("search", "")
        replace = arguments.get("replace", "")
        replace_all = bool(arguments.get("replace_all", False))

        if not path:
            return ToolResult(
                tool_use_id=tool_use_id,
                name="patch_file",
                success=False,
                result="Error: 'path' parameter is required"
            )
        if search == "":
            return ToolResult(
                tool_use_id=tool_use_id,
                name="patch_file",
                success=False,
                result="Error: 'search' parameter must be non-empty",
                file_path=path
            )

        path, file_path = self._resolve_workspace_path(path)
        if not file_path.exists() or file_path.is_dir():
            return ToolResult(
                tool_use_id=tool_use_id,
                name="patch_file",
                success=False,
                result=f"Error: file not found: {path}",
                file_path=path
            )

        original = file_path.read_text(encoding='utf-8')
        occurrences = original.count(search)
        if occurrences == 0:
            return ToolResult(
                tool_use_id=tool_use_id,
                name="patch_file",
                success=False,
                result=f"Error: search text not found in {path}",
                file_path=path
            )

        guard = self._ensure_mutable_path(file_path, path)
        if guard:
            guard.tool_use_id = tool_use_id
            guard.name = "patch_file"
            return guard

        if self.tracker:
            try:
                self.tracker.file_started(path)
            except Exception:
                pass

        if replace_all:
            updated = original.replace(search, replace)
            replaced_count = occurrences
        else:
            updated = original.replace(search, replace, 1)
            replaced_count = 1

        file_path.write_text(updated, encoding='utf-8')
        self.summary.files_patched.append(path)

        if self.tracker:
            try:
                self.tracker.file_completed(path, updated, size=len(updated))
            except Exception:
                pass

        return ToolResult(
            tool_use_id=tool_use_id,
            name="patch_file",
            success=True,
            result=f"Patched {path}: replaced {replaced_count} occurrence(s)",
            file_path=path
        )

    def _execute_edit_file(self, arguments: Dict[str, Any], tool_use_id: str) -> ToolResult:
        """Execute edit_file with exact old/new replacement plus whitespace fallback."""
        path = arguments.get("path", "")
        old_content = arguments.get("old_content", "")
        new_content = arguments.get("new_content", "")

        if not path:
            return ToolResult(
                tool_use_id=tool_use_id,
                name="edit_file",
                success=False,
                result="Error: 'path' parameter is required",
            )
        if old_content == "":
            return ToolResult(
                tool_use_id=tool_use_id,
                name="edit_file",
                success=False,
                result="Error: 'old_content' parameter must be non-empty",
                file_path=path,
            )

        path, file_path = self._resolve_workspace_path(path)
        if not file_path.exists() or file_path.is_dir():
            return ToolResult(
                tool_use_id=tool_use_id,
                name="edit_file",
                success=False,
                result=f"Error: file not found: {path}",
                file_path=path,
            )

        guard = self._ensure_mutable_path(file_path, path)
        if guard:
            guard.tool_use_id = tool_use_id
            guard.name = "edit_file"
            return guard

        original = file_path.read_text(encoding="utf-8")
        if old_content in original:
            updated = original.replace(old_content, new_content, 1)
        else:
            normalized_original = " ".join(original.split())
            normalized_old = " ".join(str(old_content).split())
            if normalized_old not in normalized_original:
                return ToolResult(
                    tool_use_id=tool_use_id,
                    name="edit_file",
                    success=False,
                    result=f"Error: old_content not found in {path}",
                    file_path=path,
                )
            updated = self._whitespace_fuzzy_replace(original, old_content, new_content)
            if updated == original:
                return ToolResult(
                    tool_use_id=tool_use_id,
                    name="edit_file",
                    success=False,
                    result=f"Error: whitespace-normalized match found but edit failed in {path}",
                    file_path=path,
                )

        if self.tracker:
            try:
                self.tracker.file_started(path)
            except Exception:
                pass

        file_path.write_text(updated, encoding="utf-8")
        self.summary.files_patched.append(path)

        if self.tracker:
            try:
                self.tracker.file_completed(path, updated, size=len(updated))
            except Exception:
                pass

        return ToolResult(
            tool_use_id=tool_use_id,
            name="edit_file",
            success=True,
            result=f"Edited {path}",
            file_path=path,
        )

    def _execute_create_directory(self, arguments: Dict[str, Any], tool_use_id: str) -> ToolResult:
        """Execute create_directory tool"""
        path = arguments.get("path", "")

        if not path:
            return ToolResult(
                tool_use_id=tool_use_id,
                name="create_directory",
                success=False,
                result="Error: 'path' parameter is required"
            )

        path, dir_path = self._resolve_workspace_path(path)
        guard = self._ensure_mutable_path(dir_path, path)
        if guard:
            guard.tool_use_id = tool_use_id
            guard.name = "create_directory"
            return guard
        dir_path.mkdir(parents=True, exist_ok=True)

        self.summary.directories_created.append(path)
        print(f"[TOOL] create_directory: {path}")

        return ToolResult(
            tool_use_id=tool_use_id,
            name="create_directory",
            success=True,
            result=f"Directory created: {path}"
        )

    def _execute_delete_path(self, arguments: Dict[str, Any], tool_use_id: str) -> ToolResult:
        """Execute delete_path tool for files or directories."""
        path = arguments.get("path", "")

        if not path:
            return ToolResult(
                tool_use_id=tool_use_id,
                name="delete_path",
                success=False,
                result="Error: 'path' parameter is required",
            )

        path, target_path = self._resolve_workspace_path(path)
        protected_names = {".git", ".artifacts"}
        if target_path == self.project_root or any(part in protected_names for part in target_path.parts):
            return ToolResult(
                tool_use_id=tool_use_id,
                name="delete_path",
                success=False,
                result=f"Error: refusing to delete protected path: {path}",
                file_path=path,
            )

        guard = self._ensure_mutable_path(target_path, path)
        if guard:
            guard.tool_use_id = tool_use_id
            guard.name = "delete_path"
            return guard

        if not target_path.exists():
            return ToolResult(
                tool_use_id=tool_use_id,
                name="delete_path",
                success=False,
                result=f"Error: path not found: {path}",
                file_path=path,
            )

        if target_path.is_dir():
            shutil.rmtree(target_path)
        else:
            target_path.unlink()

        self.summary.paths_deleted.append(path)
        print(f"[TOOL] delete_path: {path}")
        return ToolResult(
            tool_use_id=tool_use_id,
            name="delete_path",
            success=True,
            result=f"Deleted: {path}",
            file_path=path,
        )

    def _execute_search_repo(self, arguments: Dict[str, Any], tool_use_id: str) -> ToolResult:
        """Execute search_repo tool."""
        query = str(arguments.get("query", "") or "").strip()
        path = str(arguments.get("path", "") or "").strip()
        max_results = max(1, int(arguments.get("max_results", 20) or 20))

        if not query:
            return ToolResult(
                tool_use_id=tool_use_id,
                name="search_repo",
                success=False,
                result="Error: 'query' parameter is required",
            )

        search_root = self.project_root
        if path:
            _, search_root = self._resolve_workspace_path(path)

        rg_path = shutil.which("rg")
        matches: list[str] = []
        if rg_path:
            completed = subprocess.run(
                [
                    rg_path,
                    "--line-number",
                    "--color",
                    "never",
                    "--hidden",
                    "--glob",
                    "!.git",
                    "--glob",
                    "!node_modules",
                    query,
                    str(search_root),
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
            matches = [line for line in (completed.stdout or "").splitlines() if line.strip()]
        else:
            pattern = query.lower()
            for candidate in search_root.rglob("*"):
                if len(matches) >= max_results:
                    break
                if not candidate.is_file():
                    continue
                try:
                    content = candidate.read_text(encoding="utf-8")
                except Exception:
                    continue
                for line_no, line in enumerate(content.splitlines(), start=1):
                    if pattern in line.lower():
                        matches.append(f"{candidate}:{line_no}:0:{line.strip()}")
                        break

        rendered = "\n".join(matches[:max_results]) or "(no matches)"
        self.summary.search_queries.append(query)
        return ToolResult(
            tool_use_id=tool_use_id,
            name="search_repo",
            success=True,
            result=rendered,
        )

    def _execute_run_command(self, arguments: Dict[str, Any], tool_use_id: str) -> ToolResult:
        """Execute run_command tool."""
        command = str(arguments.get("command", "") or "").strip()
        cwd = str(arguments.get("cwd", "") or "").strip()
        timeout = max(1, int(arguments.get("timeout", 300) or 300))

        if not command:
            return ToolResult(
                tool_use_id=tool_use_id,
                name="run_command",
                success=False,
                result="Error: 'command' parameter is required",
            )

        workdir = self.project_root
        if cwd:
            _, workdir = self._resolve_workspace_path(cwd)
        lower_command = command.lower()
        if any(marker in lower_command for marker in self._dangerous_command_markers):
            return ToolResult(
                tool_use_id=tool_use_id,
                name="run_command",
                success=False,
                result=f"Error: blocked dangerous command: {command}",
            )
        completed = subprocess.run(
            command,
            cwd=str(workdir),
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=True,
        )
        output = ((completed.stdout or "") + (completed.stderr or "")).strip()
        output = output[-12000:] if output else "(no output)"
        self.summary.commands_run.append(command if not cwd else f"{cwd}: {command}")
        return ToolResult(
            tool_use_id=tool_use_id,
            name="run_command",
            success=completed.returncode == 0,
            result=f"EXIT_CODE: {completed.returncode}\n{output}",
        )

    def _execute_task_complete(self, arguments: Dict[str, Any], tool_use_id: str) -> ToolResult:
        """Mark the current tool-driven task as complete."""
        summary = str(arguments.get("summary", "") or "").strip() or "Task complete"
        self.summary.task_completed = True
        self.summary.completion_summary = summary
        return ToolResult(
            tool_use_id=tool_use_id,
            name="task_complete",
            success=True,
            result=f"TASK_COMPLETE: {summary}",
        )

    @staticmethod
    def _whitespace_fuzzy_replace(original: str, search: str, replace: str) -> str:
        """Replace a block using stripped line matching when exact whitespace differs."""
        original_lines = original.split("\n")
        search_lines = str(search).split("\n")
        if not search_lines:
            return original

        stripped_search = [line.strip() for line in search_lines]
        for index in range(0, len(original_lines) - len(search_lines) + 1):
            candidate = [line.strip() for line in original_lines[index:index + len(search_lines)]]
            if candidate == stripped_search:
                new_lines = str(replace).split("\n")
                merged = original_lines[:index] + new_lines + original_lines[index + len(search_lines):]
                return "\n".join(merged)
        return original

    @staticmethod
    def get_tools_for_provider(provider: str) -> list:
        """
        Get tool definitions in the correct format for the given provider.

        Args:
            provider: 'anthropic', 'openai', 'nvidia', 'openrouter', 'modal'

        Returns:
            List of tool definitions
        """
        if provider == "anthropic":
            return MUMMY_TOOLS_ANTHROPIC
        else:
            return MUMMY_TOOLS_OPENAI

    @staticmethod
    def get_tool_prompt_prefix() -> str:
        """Get the system prompt prefix that instructs the model to use tools"""
        return TOOL_USE_PROMPT_PREFIX


def create_frontend_path_normalizer(frontend_subdir: str = "frontend", use_typescript: bool = True):
    """
    Create a path normalizer for frontend file generation.

    Handles:
    - Prepending frontend subdir if missing
    - Enforcing TypeScript extensions (.jsx -> .tsx, .js -> .ts)
    - Skipping config files that should remain .js

    Args:
        frontend_subdir: Frontend subdirectory name (default: 'frontend')
        use_typescript: Whether to enforce TypeScript extensions

    Returns:
        Path normalizer function
    """
    config_js_files = [
        'tailwind.config.js', 'postcss.config.js', 'vite.config.js',
        'next.config.js', '.eslintrc.js', 'jest.config.js'
    ]

    def normalizer(path: str) -> str:
        # Enforce TypeScript extensions
        if use_typescript:
            is_config_file = any(cfg in path for cfg in config_js_files)
            if not is_config_file:
                if path.endswith('.jsx'):
                    path = path[:-4] + '.tsx'
                elif path.endswith('.js') and not path.endswith('.d.ts'):
                    path = path[:-3] + '.ts'

        # Normalize path to use frontend subdir
        if path.startswith(f'{frontend_subdir}/') or path.startswith(f'{frontend_subdir}\\'):
            return path
        elif path.startswith('src/') or path.startswith('src\\'):
            return f"{frontend_subdir}/{path}"
        elif path.startswith('.artifacts/'):
            return path  # Keep artifact paths as-is
        else:
            return f"{frontend_subdir}/{path}"

    return normalizer


def create_backend_path_normalizer(backend_subdir: str = "backend"):
    """
    Create a path normalizer for backend file generation.

    Handles:
    - Keeping .artifacts/ paths as-is
    - Prepending backend subdir if missing

    Args:
        backend_subdir: Backend subdirectory name (default: 'backend')

    Returns:
        Path normalizer function
    """
    def normalizer(path: str) -> str:
        # Keep artifact paths as-is
        if path.startswith('.artifacts/'):
            return path

        # Already has backend prefix
        if path.startswith(f'{backend_subdir}/') or path.startswith(f'{backend_subdir}\\'):
            return path

        # Paths starting with src/ need backend prefix
        if path.startswith('src/') or path.startswith('src\\'):
            return f"{backend_subdir}/{path}"

        return path

    return normalizer
