"""
Tool-based file generation handler for MUMMY.

Replaces the regex-based markdown extraction approach with direct
tool calls (write_file, create_directory) that AI models can invoke
during code generation.

This eliminates the fragile regex parsing pipeline and gives atomic,
per-file generation with real-time progress tracking.
"""

import json
import logging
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
    }
]


# ============================================================
# Tool Definitions - OpenAI-compatible format (NVIDIA, OpenRouter, etc.)
# ============================================================
MUMMY_TOOLS_OPENAI = [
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
    }
]


# ============================================================
# System prompt prefix for tool-based generation
# ============================================================
TOOL_USE_PROMPT_PREFIX = """
=== FILE GENERATION MODE: TOOL-BASED ===
You MUST use the write_file tool to create each code file directly.
Do NOT output code inside markdown code blocks with File: markers.
Instead, call write_file(path, content) for every file you generate.

Rules:
1. Call write_file once per file with the COMPLETE file content
2. Use correct relative paths (e.g., 'frontend/src/App.tsx', 'backend/src/main.ts')
3. Generate ALL required files for this phase - do not skip any
4. Each write_file call should contain the ENTIRE file, not partial content
5. You may call create_directory first if you want, but write_file creates parent dirs automatically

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
    directories_created: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    total_tool_calls: int = 0
    total_api_rounds: int = 0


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
        generation_tracker=None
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

    def reset(self):
        """Reset the execution summary for a new generation session"""
        self.summary = ToolExecutionSummary()

    def execute_tool(self, name: str, arguments: Dict[str, Any], tool_use_id: str = "") -> ToolResult:
        """
        Execute a single tool call.

        Args:
            name: Tool name ('write_file' or 'create_directory')
            arguments: Tool arguments dict
            tool_use_id: Unique ID for this tool call (from the API response)

        Returns:
            ToolResult with execution outcome
        """
        self.summary.total_tool_calls += 1

        try:
            if name == "write_file":
                return self._execute_write_file(arguments, tool_use_id)
            elif name == "create_directory":
                return self._execute_create_directory(arguments, tool_use_id)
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

        # Normalize path if normalizer is provided
        if self.path_normalizer:
            path = self.path_normalizer(path)

        # Signal file generation started (live tracking)
        if self.tracker:
            try:
                self.tracker.file_started(path)
            except Exception:
                pass

        # Resolve full path and write
        file_path = self.project_root / path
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

        if self.path_normalizer:
            path = self.path_normalizer(path)

        dir_path = self.project_root / path
        dir_path.mkdir(parents=True, exist_ok=True)

        self.summary.directories_created.append(path)
        print(f"[TOOL] create_directory: {path}")

        return ToolResult(
            tool_use_id=tool_use_id,
            name="create_directory",
            success=True,
            result=f"Directory created: {path}"
        )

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
