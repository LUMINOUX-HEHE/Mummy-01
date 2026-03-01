"""
Codebase Fixer — Gives the fixer agent REAL file system access.

Like how a human developer would debug: read code, understand the problem,
edit the right files, verify the fix. The fixer agent gets the same abilities
through a multi-turn conversation loop:

1. Tester reports issue (error, blank screen, console error, etc.)
2. Fixer agent READS the relevant files from the codebase
3. Fixer agent makes SURGICAL edits to fix the issue
4. Tester RETESTS the page
5. If still broken → back to step 2 with new info

The fixer agent has these tools:
- read_file: Read any file in the project
- write_file: Create or overwrite a file
- edit_file: Surgical find-and-replace in a file
- delete_file: Remove a file
- list_directory: List files/folders in a directory
- search_files: Search for patterns across the codebase
- task_complete: Signal that the fix is done
"""

from __future__ import annotations

import json
import os
import re
import time
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class FixAttempt:
    """Record of a single fix attempt"""
    issue: str
    route: str
    files_read: List[str] = field(default_factory=list)
    files_modified: List[str] = field(default_factory=list)
    files_created: List[str] = field(default_factory=list)
    files_deleted: List[str] = field(default_factory=list)
    tool_calls: int = 0
    api_rounds: int = 0
    success: bool = False
    error: Optional[str] = None
    duration_seconds: float = 0.0


# ─── Tool Definitions ────────────────────────────────────────────────────

FIXER_TOOLS_ANTHROPIC = [
    {
        "name": "read_file",
        "description": (
            "Read the contents of a file from the project. Use this to understand "
            "the current code before making changes. Returns the full file content "
            "or specific line range."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": (
                        "Relative file path from project root. "
                        "Examples: 'frontend/src/App.tsx', 'backend/src/index.ts', "
                        "'frontend/src/components/Sidebar.tsx'"
                    )
                },
                "start_line": {
                    "type": "integer",
                    "description": "Optional: start line number (1-based) to read a specific range"
                },
                "end_line": {
                    "type": "integer",
                    "description": "Optional: end line number (1-based, inclusive) to read a specific range"
                }
            },
            "required": ["path"]
        }
    },
    {
        "name": "write_file",
        "description": (
            "Create a new file or completely overwrite an existing file. "
            "Use this when you need to create a new file or rewrite an entire file. "
            "For small changes to existing files, prefer edit_file instead."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative file path from project root."
                },
                "content": {
                    "type": "string",
                    "description": "Complete file content to write."
                }
            },
            "required": ["path", "content"]
        }
    },
    {
        "name": "edit_file",
        "description": (
            "Make a surgical edit to an existing file by replacing specific content. "
            "The old_content must be an EXACT match of the text currently in the file. "
            "Include enough context (surrounding lines) to make the match unique. "
            "This is the preferred way to fix bugs — minimal, targeted changes."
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
                    "description": (
                        "The EXACT text to find and replace. Must match the file content exactly, "
                        "including whitespace and indentation. Include 2-3 surrounding lines for context."
                    )
                },
                "new_content": {
                    "type": "string",
                    "description": "The new text to replace old_content with."
                }
            },
            "required": ["path", "old_content", "new_content"]
        }
    },
    {
        "name": "delete_file",
        "description": "Delete a file from the project. Use with caution.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative file path from project root."
                }
            },
            "required": ["path"]
        }
    },
    {
        "name": "list_directory",
        "description": (
            "List the contents of a directory. Returns file and folder names. "
            "Use this to explore the project structure and find relevant files."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": (
                        "Relative directory path from project root. "
                        "Use '.' for project root, 'frontend/src' for frontend source, etc."
                    )
                },
                "recursive": {
                    "type": "boolean",
                    "description": "If true, list all files recursively (default: false)"
                },
                "max_depth": {
                    "type": "integer",
                    "description": "Max depth for recursive listing (default: 3)"
                }
            },
            "required": ["path"]
        }
    },
    {
        "name": "search_files",
        "description": (
            "Search for a text pattern across files in the project. "
            "Returns matching lines with file paths and line numbers. "
            "Use this to find where something is defined, imported, or used."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "pattern": {
                    "type": "string",
                    "description": "Text or regex pattern to search for."
                },
                "file_pattern": {
                    "type": "string",
                    "description": "Glob pattern for files to search. Examples: '*.tsx', '*.ts', '*.css'"
                },
                "directory": {
                    "type": "string",
                    "description": "Directory to search in (relative to project root). Default: entire project."
                },
                "is_regex": {
                    "type": "boolean",
                    "description": "Whether pattern is a regex (default: false, plain text search)."
                }
            },
            "required": ["pattern"]
        }
    },
    {
        "name": "task_complete",
        "description": (
            "Signal that you have finished applying fixes. Call this when you're done "
            "making all necessary changes. Include a summary of what was fixed."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "summary": {
                    "type": "string",
                    "description": "Brief summary of what was fixed and why."
                },
                "files_changed": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of file paths that were modified."
                }
            },
            "required": ["summary"]
        }
    }
]

# OpenAI-compatible format (for NVIDIA, OpenRouter, etc.)
FIXER_TOOLS_OPENAI = [
    {
        "type": "function",
        "function": {
            "name": tool["name"],
            "description": tool["description"],
            "parameters": tool["input_schema"]
        }
    }
    for tool in FIXER_TOOLS_ANTHROPIC
]


def get_fixer_tools(provider: str) -> list:
    """Get fixer tools in the correct format for the provider."""
    if provider == "anthropic":
        return FIXER_TOOLS_ANTHROPIC
    return FIXER_TOOLS_OPENAI


# ─── System Prompt ────────────────────────────────────────────────────────

FIXER_SYSTEM_PROMPT = """You are the FIXER AGENT in the MUMMY automated software production system.

You have DIRECT ACCESS to the project's file system through tools. You can read any file,
edit any file, create new files, delete files, search the codebase, and list directories.

SPEED IS CRITICAL — relevant files are PRE-READ and included in the issue report.
Do NOT re-read files that are already shown in the "Pre-Read Files" section.
Do NOT waste rounds exploring directories when you already have the code.

YOUR WORKFLOW:
1. ANALYZE the error/issue AND the pre-read files (already in the message)
2. IDENTIFY the root cause immediately from the code shown
3. If you need OTHER files not shown, use read_file (but only what's necessary)
4. MAKE SURGICAL FIXES using edit_file (preferred) or write_file
5. Call task_complete when done

TARGET: Fix the issue in 2-4 tool calls, not 10+.

CRITICAL RULES:
- DO NOT list_directory to explore — the project structure is already provided
- DO NOT re-read files shown in "Pre-Read Files" — use the code already in the message
- Use edit_file for surgical changes (find-and-replace). Preferred over write_file
- The old_content in edit_file must be an EXACT match (including whitespace)
- Include 2-3 surrounding lines in old_content to ensure unique matching
- Make MINIMAL changes — fix the bug, don't refactor or rewrite
- Fix the SPECIFIC issue reported — don't go on a fixing spree

COMMON FIX PATTERNS:
- "does not provide an export named 'X'" → Read the source file, add: export { X } or fix the export
- "Module not found" → Check if file exists, fix import path or create the file
- "X is not a function/component" → Check the export type (default vs named)
- Missing import → Add the import at the top of the file
- Blank screen → Usually App.tsx or main.tsx crash, check those first
- Vite error overlay → The overlay text tells you the exact file and line

FRONTEND-SPECIFIC:
- Vite errors show the exact file and line — look at the pre-read code
- Import/export mismatches are #1 cause of white screens
- Default export vs named export confusion is very common

BACKEND-SPECIFIC:
- Missing route handler — read the routes file, add the handler
- Database connection errors — check config files
"""


class CodebaseFixer:
    """
    Gives the fixer agent REAL file system access through a multi-turn
    conversation loop with the LLM.

    The agent can read files, edit files, create files, delete files,
    search the codebase, and list directories — just like a human developer.
    """

    def __init__(
        self,
        project_root: Path,
        ai_interface: Any,
        config: Dict[str, Any] = None,
        max_tool_rounds: int = 50,
        max_files_read: int = 50,
        max_files_modified: int = 20,
    ):
        """
        Args:
            project_root: Root directory of the generated project
            ai_interface: The AI interface (for calling the LLM)
            config: Agent configuration (model, provider, etc.)
            max_tool_rounds: Max LLM round-trips per fix
            max_files_read: Safety limit on file reads
            max_files_modified: Safety limit on file modifications
        """
        self.project_root = Path(project_root).resolve()
        self.ai_interface = ai_interface
        self.config = config or {}
        self.max_tool_rounds = max_tool_rounds
        self.max_files_read = max_files_read
        self.max_files_modified = max_files_modified

        # Tracking
        self.fix_attempts: List[FixAttempt] = []
        self._current_attempt: Optional[FixAttempt] = None
        self._files_read_count = 0
        self._files_modified_count = 0
        self._task_completed = False

        # Security: directories that should never be touched
        self._forbidden_dirs = {
            'node_modules', '.git', '.mummy', '.mummy_cache',
            '__pycache__', '.venv', 'venv', 'dist', 'build'
        }

    # ─── Main Entry Point ─────────────────────────────────────────────────

    def fix_issue(
        self,
        issue_description: str,
        route: str = "/",
        console_errors: List[str] = None,
        error_overlay_text: str = "",
        codebase_summary: str = "",
        extra_context: str = "",
    ) -> FixAttempt:
        """
        Fix a specific issue found by the tester.

        This starts a multi-turn conversation with the LLM where the fixer
        can read files, understand code, and make surgical fixes.

        Args:
            issue_description: What's wrong (from the tester)
            route: The route/page where the issue was found
            console_errors: Browser console errors (from F12)
            error_overlay_text: Vite/Webpack/React error overlay text
            codebase_summary: Summary of project structure
            extra_context: Any additional context

        Returns:
            FixAttempt with details of what was done
        """
        start_time = time.time()

        attempt = FixAttempt(
            issue=issue_description,
            route=route,
        )
        self._current_attempt = attempt
        self._task_completed = False
        self._files_read_count = 0
        self._files_modified_count = 0

        # Build the user message with all available context
        user_message = self._build_user_message(
            issue_description, route, console_errors,
            error_overlay_text, codebase_summary, extra_context
        )

        # Get agent config
        agent_config = self.config.get('agents', {}).get('fixer', {})
        model = agent_config.get('model', 'claude-sonnet-4-20250514')
        provider = agent_config.get('provider', 'anthropic')
        max_tokens = agent_config.get('max_tokens', 8000)
        temperature = agent_config.get('temperature', 0.2)
        timeout = agent_config.get('timeout', 300)

        print(f"\n[CODEBASE-FIXER] ═══════════════════════════════════════════")
        print(f"[CODEBASE-FIXER] Fixing: {issue_description[:200]}")
        print(f"[CODEBASE-FIXER] Route: {route}")
        print(f"[CODEBASE-FIXER] Model: {provider}/{model}")
        print(f"[CODEBASE-FIXER] ═══════════════════════════════════════════\n")

        try:
            # Determine if we use the tool-loop or the manual conversation loop
            # The tool-loop approach uses the AI's native tool-calling protocol
            if provider == "anthropic":
                self._run_anthropic_tool_loop(
                    user_message, model, max_tokens, temperature, timeout
                )
            else:
                self._run_openai_tool_loop(
                    user_message, model, provider, max_tokens, temperature, timeout
                )

            attempt.success = self._task_completed or self._files_modified_count > 0
        except Exception as e:
            attempt.error = str(e)
            print(f"[CODEBASE-FIXER] Error: {e}")
            traceback.print_exc()

        attempt.duration_seconds = time.time() - start_time
        attempt.tool_calls = self._files_read_count + self._files_modified_count
        self.fix_attempts.append(attempt)

        print(f"\n[CODEBASE-FIXER] ─── Fix Complete ───")
        print(f"[CODEBASE-FIXER] Success: {attempt.success}")
        print(f"[CODEBASE-FIXER] Files read: {len(attempt.files_read)}")
        print(f"[CODEBASE-FIXER] Files modified: {len(attempt.files_modified)}")
        print(f"[CODEBASE-FIXER] Files created: {len(attempt.files_created)}")
        print(f"[CODEBASE-FIXER] Duration: {attempt.duration_seconds:.1f}s")
        print(f"[CODEBASE-FIXER] ────────────────────\n")

        return attempt

    # ─── Anthropic Tool Loop ──────────────────────────────────────────────

    def _run_anthropic_tool_loop(
        self, user_message: str, model: str, max_tokens: int,
        temperature: float, timeout: int
    ):
        """Run the fixer using Anthropic's native tool-calling protocol."""
        client = self.ai_interface.clients.get("anthropic")
        if not client:
            raise RuntimeError("Anthropic client not initialized")

        tools = FIXER_TOOLS_ANTHROPIC
        messages = [{"role": "user", "content": user_message}]

        for round_num in range(self.max_tool_rounds):
            if self._task_completed:
                break

            self._current_attempt.api_rounds = round_num + 1
            print(f"[CODEBASE-FIXER] Round {round_num + 1}/{self.max_tool_rounds}...")

            try:
                response = client.messages.create(
                    model=model,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    system=FIXER_SYSTEM_PROMPT,
                    messages=messages,
                    tools=tools,
                )
            except Exception as e:
                print(f"[CODEBASE-FIXER] API error: {e}")
                raise

            # Process response blocks
            tool_results = []
            assistant_content = []

            for block in response.content:
                if block.type == "text":
                    if block.text.strip():
                        print(f"[CODEBASE-FIXER] Agent: {block.text[:300]}")
                    assistant_content.append(block)
                elif block.type == "tool_use":
                    assistant_content.append(block)
                    # Execute the tool
                    try:
                        args = block.input if isinstance(block.input, dict) else json.loads(block.input)
                    except (json.JSONDecodeError, TypeError):
                        args = block.input or {}

                    result_text = self._execute_tool(block.name, args)

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result_text,
                    })

            # If no tool calls or agent signaled completion, we're done
            if not tool_results:
                if self._task_completed or self._files_modified_count > 0:
                    self._task_completed = True
                    break
                # Agent returned text but no tool calls and no edits — nudge it
                if response.stop_reason == "end_turn":
                    messages.append({"role": "assistant", "content": assistant_content})
                    messages.append({"role": "user", "content": [{"type": "text", "text": (
                        "You analyzed the issue but haven't made any changes yet. "
                        "Please use the edit_file or write_file tool NOW to fix the problem. "
                        "Do not just describe the fix — actually apply it."
                    )}]})
                    print(f"[CODEBASE-FIXER] ⚡ Nudging agent to take action...")
                    continue
                break

            if self._task_completed:
                break

            # Continue conversation
            messages.append({"role": "assistant", "content": assistant_content})
            messages.append({"role": "user", "content": tool_results})

        if not self._task_completed and self._files_modified_count > 0:
            print("[CODEBASE-FIXER] Agent didn't call task_complete but files were modified — treating as success")
            self._task_completed = True

    # ─── OpenAI-Compatible Tool Loop ──────────────────────────────────────

    def _run_openai_tool_loop(
        self, user_message: str, model: str, provider: str,
        max_tokens: int, temperature: float, timeout: int
    ):
        """Run the fixer using OpenAI-compatible tool-calling (NVIDIA, OpenRouter, etc.)."""
        client = self._get_openai_client(provider)
        if not client:
            raise RuntimeError(f"{provider} client not initialized")

        tools = FIXER_TOOLS_OPENAI
        messages = [
            {"role": "system", "content": FIXER_SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ]

        for round_num in range(self.max_tool_rounds):
            if self._task_completed:
                break

            self._current_attempt.api_rounds = round_num + 1
            print(f"[CODEBASE-FIXER] Round {round_num + 1}/{self.max_tool_rounds}...")

            kwargs = {
                "model": model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": messages,
                "tools": tools,
            }
            if provider == "nvidia":
                kwargs["top_p"] = 1.0
                kwargs["timeout"] = max(timeout, 300)

            try:
                response = client.chat.completions.create(**kwargs)
            except Exception as e:
                # If tool use not supported, fall back to manual parsing
                error_str = str(e).lower()
                if 'tool' in error_str and ('not supported' in error_str or 'unsupported' in error_str):
                    print(f"[CODEBASE-FIXER] Tool use not supported by {provider}/{model}, falling back to manual parsing")
                    self._run_manual_loop(user_message, model, provider, max_tokens, temperature, timeout)
                    return
                raise

            choice = response.choices[0] if response.choices else None
            if not choice:
                break

            message = choice.message

            # Print any text content
            if message.content:
                print(f"[CODEBASE-FIXER] Agent: {message.content[:300]}")

            # No tool calls — check if we should continue or stop
            if not message.tool_calls:
                # If the model returned text but no tool calls, it might be "thinking"
                # Only stop if it ALSO signaled end_turn/stop AND made no modifications
                if self._task_completed:
                    break
                if self._files_modified_count > 0:
                    # Made changes but didn't call task_complete — treat as success
                    self._task_completed = True
                    break
                # Model returned text without tool calls and no edits yet
                # DON'T break — ask it to continue by prompting action
                messages.append(message)
                messages.append({
                    "role": "user",
                    "content": (
                        "You analyzed the issue but haven't made any changes yet. "
                        "Please use the edit_file or write_file tool NOW to fix the problem. "
                        "If you need to read more files first, use read_file. "
                        "Do not just describe the fix — actually apply it."
                    ),
                })
                print(f"[CODEBASE-FIXER] ⚡ Nudging agent to take action...")
                continue

            # Add assistant message to history
            messages.append(message)

            # Execute tool calls
            for tool_call in message.tool_calls:
                func = tool_call.function
                try:
                    args = json.loads(func.arguments) if isinstance(func.arguments, str) else func.arguments
                except json.JSONDecodeError:
                    args = {}

                result_text = self._execute_tool(func.name, args)

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result_text,
                })

            if self._task_completed:
                break

            # finish_reason "stop" means the model is done generating
            # But NVIDIA API often returns "stop" even between tool call rounds
            # Only exit if stop AND no files were modified (model gave up)
            # If files were modified, treat as success
            if choice.finish_reason == "stop" and not message.tool_calls:
                if self._files_modified_count > 0:
                    self._task_completed = True
                    break
                # Model stopped without making changes — don't break yet,
                # the nudge above will prompt it to act on next iteration

    # ─── Manual Fallback (for models without tool support) ────────────────

    def _run_manual_loop(
        self, user_message: str, model: str, provider: str,
        max_tokens: int, temperature: float, timeout: int
    ):
        """
        Fallback for models that don't support tool calling.
        Uses the OPERATION: format from the existing fixer prompt.
        """
        print("[CODEBASE-FIXER] Using manual OPERATION: block parsing (no native tool support)")

        # Enhanced system prompt for manual mode
        manual_system = FIXER_SYSTEM_PROMPT + """

IMPORTANT: This model does not support tool calls. Instead, use OPERATION blocks:

To read a file:
```
OPERATION: READ_FILE
FILE: frontend/src/App.tsx
```

To edit a file (find and replace):
```
OPERATION: EDIT_FILE
FILE: frontend/src/App.tsx
OLD:
import { X } from './X';
NEW:
import { X } from './X';
import { Y } from './Y';
```

To write a new file:
```
OPERATION: WRITE_FILE
FILE: frontend/src/components/NewComponent.tsx
CONTENT:
// complete file content here
```

To search:
```
OPERATION: SEARCH_FILES
PATTERN: someFunction
FILE_PATTERN: *.tsx
```

To list directory:
```
OPERATION: LIST_DIR
DIR: frontend/src/components
```

When done:
```
OPERATION: TASK_COMPLETE
SUMMARY: Fixed missing import in App.tsx
```

Start each response with OPERATION blocks. Read files FIRST, then make edits.
"""

        # Single-turn: send everything and parse operations from response
        response = self.ai_interface.call_model(
            system_prompt=manual_system,
            user_message=user_message,
            model=model,
            provider=provider,
            max_tokens=max_tokens,
            temperature=temperature,
            agent_name='fixer',
            timeout=timeout,
        )

        content = response.get('content', '')
        if content:
            self._parse_and_execute_operations(content)

    def _parse_and_execute_operations(self, content: str):
        """Parse OPERATION blocks from LLM response and execute them."""
        # Remove think blocks
        content = re.sub(r'<think>[\s\S]*?</think>\s*', '', content)

        # Parse READ_FILE operations
        for match in re.finditer(
            r'OPERATION:\s*READ_FILE\s+FILE:\s*([^\n]+)',
            content
        ):
            path = match.group(1).strip()
            result = self._execute_tool('read_file', {'path': path})
            # In manual mode, we can't feed results back, but at least we tried

        # Parse EDIT_FILE operations
        for match in re.finditer(
            r'OPERATION:\s*EDIT_FILE\s+FILE:\s*([^\n]+)\s*\nOLD:\n([\s\S]*?)\nNEW:\n([\s\S]*?)(?=\n```|\nOPERATION:|\Z)',
            content
        ):
            path = match.group(1).strip()
            old_content = match.group(2)
            new_content = match.group(3)
            self._execute_tool('edit_file', {
                'path': path,
                'old_content': old_content,
                'new_content': new_content,
            })

        # Parse WRITE_FILE operations
        for match in re.finditer(
            r'OPERATION:\s*WRITE_FILE\s+FILE:\s*([^\n]+)\s*\nCONTENT:\n([\s\S]*?)(?=\n```|\nOPERATION:|\Z)',
            content
        ):
            path = match.group(1).strip()
            file_content = match.group(2)
            self._execute_tool('write_file', {
                'path': path,
                'content': file_content,
            })

        # Parse TASK_COMPLETE
        if re.search(r'OPERATION:\s*TASK_COMPLETE', content):
            self._task_completed = True

    # ─── Tool Execution ───────────────────────────────────────────────────

    def _execute_tool(self, name: str, args: Dict[str, Any]) -> str:
        """
        Execute a tool call from the fixer agent.
        Returns a text result to feed back to the LLM.
        """
        try:
            if name == "read_file":
                return self._tool_read_file(args)
            elif name == "write_file":
                return self._tool_write_file(args)
            elif name == "edit_file":
                return self._tool_edit_file(args)
            elif name == "delete_file":
                return self._tool_delete_file(args)
            elif name == "list_directory":
                return self._tool_list_directory(args)
            elif name == "search_files":
                return self._tool_search_files(args)
            elif name == "task_complete":
                return self._tool_task_complete(args)
            else:
                return f"ERROR: Unknown tool '{name}'"
        except Exception as e:
            return f"ERROR: {name} failed: {str(e)}"

    def _tool_read_file(self, args: Dict[str, Any]) -> str:
        """Read a file from the project."""
        path_str = args.get("path", "")
        if not path_str:
            return "ERROR: path is required"

        # Safety check
        if not self._is_safe_path(path_str):
            return f"ERROR: Access denied to path '{path_str}'"

        if self._files_read_count >= self.max_files_read:
            return f"ERROR: Maximum file read limit ({self.max_files_read}) reached"

        full_path = self.project_root / path_str
        if not full_path.exists():
            return f"ERROR: File not found: {path_str}"
        if not full_path.is_file():
            return f"ERROR: '{path_str}' is a directory, not a file. Use list_directory instead."

        try:
            content = full_path.read_text(encoding='utf-8', errors='replace')
            self._files_read_count += 1

            if self._current_attempt and path_str not in self._current_attempt.files_read:
                self._current_attempt.files_read.append(path_str)

            # Apply line range if specified
            start_line = args.get("start_line")
            end_line = args.get("end_line")
            if start_line is not None:
                lines = content.split('\n')
                start_idx = max(0, int(start_line) - 1)
                end_idx = int(end_line) if end_line else len(lines)
                content = '\n'.join(lines[start_idx:end_idx])
                line_info = f" (lines {start_line}-{end_idx})"
            else:
                line_info = ""

            # Add line numbers for easier reference
            numbered_lines = []
            offset = int(start_line) - 1 if start_line else 0
            for i, line in enumerate(content.split('\n'), start=offset + 1):
                numbered_lines.append(f"{i:4d} | {line}")
            numbered_content = '\n'.join(numbered_lines)

            total_lines = len(content.split('\n'))
            print(f"[CODEBASE-FIXER] 📖 Read: {path_str}{line_info} ({total_lines} lines)")
            return f"FILE: {path_str}{line_info}\nTotal lines: {total_lines}\n\n{numbered_content}"

        except Exception as e:
            return f"ERROR: Failed to read {path_str}: {str(e)}"

    def _tool_write_file(self, args: Dict[str, Any]) -> str:
        """Write/create a file in the project."""
        path_str = args.get("path", "")
        content = args.get("content", "")
        if not path_str:
            return "ERROR: path is required"

        if not self._is_safe_path(path_str):
            return f"ERROR: Access denied to path '{path_str}'"

        if self._files_modified_count >= self.max_files_modified:
            return f"ERROR: Maximum file modification limit ({self.max_files_modified}) reached"

        full_path = self.project_root / path_str
        is_new = not full_path.exists()

        try:
            # Create parent directories
            full_path.parent.mkdir(parents=True, exist_ok=True)

            # Create backup if file exists
            if full_path.exists():
                self._create_backup(full_path)

            full_path.write_text(content, encoding='utf-8')
            self._files_modified_count += 1

            if self._current_attempt:
                if is_new:
                    if path_str not in self._current_attempt.files_created:
                        self._current_attempt.files_created.append(path_str)
                else:
                    if path_str not in self._current_attempt.files_modified:
                        self._current_attempt.files_modified.append(path_str)

            action = "Created" if is_new else "Wrote"
            line_count = len(content.split('\n'))
            print(f"[CODEBASE-FIXER] ✏️  {action}: {path_str} ({line_count} lines)")
            return f"SUCCESS: {action} {path_str} ({line_count} lines)"

        except Exception as e:
            return f"ERROR: Failed to write {path_str}: {str(e)}"

    def _tool_edit_file(self, args: Dict[str, Any]) -> str:
        """Surgical edit: find and replace in a file."""
        path_str = args.get("path", "")
        old_content = args.get("old_content", "")
        new_content = args.get("new_content", "")

        if not path_str:
            return "ERROR: path is required"
        if not old_content:
            return "ERROR: old_content is required"

        if not self._is_safe_path(path_str):
            return f"ERROR: Access denied to path '{path_str}'"

        if self._files_modified_count >= self.max_files_modified:
            return f"ERROR: Maximum file modification limit ({self.max_files_modified}) reached"

        full_path = self.project_root / path_str
        if not full_path.exists():
            return f"ERROR: File not found: {path_str}"

        try:
            file_content = full_path.read_text(encoding='utf-8')

            # Try exact match first
            if old_content in file_content:
                count = file_content.count(old_content)
                if count > 1:
                    # Multiple matches — warn but still replace first occurrence
                    new_file_content = file_content.replace(old_content, new_content, 1)
                    warning = f" (WARNING: {count} matches found, replaced first occurrence only)"
                else:
                    new_file_content = file_content.replace(old_content, new_content, 1)
                    warning = ""
            else:
                # Try with normalized whitespace
                normalized_file = self._normalize_whitespace(file_content)
                normalized_old = self._normalize_whitespace(old_content)

                if normalized_old in normalized_file:
                    # Find the actual position using normalized content
                    # Then do the replacement on the original
                    new_file_content = self._fuzzy_replace(file_content, old_content, new_content)
                    if new_file_content == file_content:
                        return (
                            f"ERROR: Could not match old_content in {path_str}. "
                            f"The text was found with different whitespace but fuzzy replace failed. "
                            f"Please read the file again and copy the exact content."
                        )
                    warning = " (used whitespace-normalized matching)"
                else:
                    # Show nearby content for debugging
                    # Find the most similar section
                    preview = self._find_similar_section(file_content, old_content)
                    return (
                        f"ERROR: old_content not found in {path_str}. "
                        f"The exact text does not exist in the file. "
                        f"Please use read_file to see the current content first.\n"
                        f"Closest match found:\n{preview}"
                    )

            # Create backup and write
            self._create_backup(full_path)
            full_path.write_text(new_file_content, encoding='utf-8')
            self._files_modified_count += 1

            if self._current_attempt and path_str not in self._current_attempt.files_modified:
                self._current_attempt.files_modified.append(path_str)

            # Show what changed
            old_lines = len(old_content.split('\n'))
            new_lines = len(new_content.split('\n'))
            print(f"[CODEBASE-FIXER] ✏️  Edited: {path_str} ({old_lines} → {new_lines} lines){warning}")
            return f"SUCCESS: Edited {path_str} — replaced {old_lines} lines with {new_lines} lines{warning}"

        except Exception as e:
            return f"ERROR: Failed to edit {path_str}: {str(e)}"

    def _tool_delete_file(self, args: Dict[str, Any]) -> str:
        """Delete a file from the project."""
        path_str = args.get("path", "")
        if not path_str:
            return "ERROR: path is required"

        if not self._is_safe_path(path_str):
            return f"ERROR: Access denied to path '{path_str}'"

        full_path = self.project_root / path_str
        if not full_path.exists():
            return f"ERROR: File not found: {path_str}"
        if not full_path.is_file():
            return "ERROR: Cannot delete directories (safety measure)"

        try:
            self._create_backup(full_path)
            full_path.unlink()

            if self._current_attempt and path_str not in self._current_attempt.files_deleted:
                self._current_attempt.files_deleted.append(path_str)

            print(f"[CODEBASE-FIXER] 🗑️  Deleted: {path_str}")
            return f"SUCCESS: Deleted {path_str}"

        except Exception as e:
            return f"ERROR: Failed to delete {path_str}: {str(e)}"

    def _tool_list_directory(self, args: Dict[str, Any]) -> str:
        """List contents of a directory."""
        path_str = args.get("path", ".")
        recursive = args.get("recursive", False)
        max_depth = args.get("max_depth", 3)

        full_path = self.project_root / path_str
        if not full_path.exists():
            return f"ERROR: Directory not found: {path_str}"
        if not full_path.is_dir():
            return f"ERROR: '{path_str}' is a file, not a directory"

        try:
            entries = []
            if recursive:
                self._list_recursive(full_path, path_str, entries, max_depth, 0)
            else:
                for item in sorted(full_path.iterdir()):
                    name = item.name
                    # Skip forbidden dirs
                    if name in self._forbidden_dirs:
                        continue
                    if item.is_dir():
                        entries.append(f"  📁 {name}/")
                    else:
                        size = item.stat().st_size
                        entries.append(f"  📄 {name} ({self._human_size(size)})")

            result = f"DIRECTORY: {path_str}\n" + '\n'.join(entries)
            print(f"[CODEBASE-FIXER] 📂 Listed: {path_str} ({len(entries)} items)")
            return result

        except Exception as e:
            return f"ERROR: Failed to list {path_str}: {str(e)}"

    def _tool_search_files(self, args: Dict[str, Any]) -> str:
        """Search for a pattern across project files."""
        pattern = args.get("pattern", "")
        if not pattern:
            return "ERROR: pattern is required"

        file_pattern = args.get("file_pattern", "*")
        directory = args.get("directory", "")
        is_regex = args.get("is_regex", False)

        search_root = self.project_root / directory if directory else self.project_root
        if not search_root.exists():
            return f"ERROR: Directory not found: {directory}"

        try:
            if is_regex:
                regex = re.compile(pattern, re.IGNORECASE)
            else:
                regex = re.compile(re.escape(pattern), re.IGNORECASE)

            matches = []
            files_searched = 0
            max_matches = 50

            for path in search_root.rglob(file_pattern):
                if not path.is_file():
                    continue
                # Skip forbidden dirs
                if any(forbidden in path.parts for forbidden in self._forbidden_dirs):
                    continue
                # Skip binary files
                if path.suffix in ('.png', '.jpg', '.jpeg', '.gif', '.ico', '.woff', '.woff2', '.ttf', '.eot', '.svg'):
                    continue

                files_searched += 1
                try:
                    content = path.read_text(encoding='utf-8', errors='replace')
                    rel_path = str(path.relative_to(self.project_root)).replace('\\', '/')

                    for line_num, line in enumerate(content.split('\n'), 1):
                        if regex.search(line):
                            matches.append(f"  {rel_path}:{line_num}: {line.strip()[:200]}")
                            if len(matches) >= max_matches:
                                break
                except Exception:
                    continue

                if len(matches) >= max_matches:
                    break

            result = f"SEARCH: '{pattern}' in {file_pattern}\n"
            result += f"Files searched: {files_searched}\n"
            result += f"Matches found: {len(matches)}\n\n"
            result += '\n'.join(matches) if matches else "  (no matches)"

            print(f"[CODEBASE-FIXER] 🔍 Search: '{pattern}' → {len(matches)} matches in {files_searched} files")
            return result

        except Exception as e:
            return f"ERROR: Search failed: {str(e)}"

    def _tool_task_complete(self, args: Dict[str, Any]) -> str:
        """Signal that the fixer is done."""
        summary = args.get("summary", "No summary provided")
        files_changed = args.get("files_changed", [])

        # Normalize files_changed: model may send a string instead of a list
        if isinstance(files_changed, str):
            # Could be a JSON string like '["path"]' or just a plain path
            try:
                import json as _json
                parsed = _json.loads(files_changed)
                if isinstance(parsed, list):
                    files_changed = parsed
                else:
                    files_changed = [files_changed]
            except (ValueError, TypeError):
                files_changed = [files_changed] if files_changed.strip() else []

        self._task_completed = True

        print(f"[CODEBASE-FIXER] ✅ Task complete: {summary}")
        if files_changed:
            print(f"[CODEBASE-FIXER] ✅ Files changed: {', '.join(files_changed)}")

        return f"Task marked as complete. Summary: {summary}"

    # ─── Helper Methods ───────────────────────────────────────────────────

    def _build_user_message(
        self,
        issue_description: str,
        route: str,
        console_errors: List[str] = None,
        error_overlay_text: str = "",
        codebase_summary: str = "",
        extra_context: str = "",
    ) -> str:
        """Build the initial user message for the fixer with PRE-READ files for speed."""
        parts = []

        parts.append("# Issue to Fix\n")
        parts.append(f"**Route/Page**: {route}")
        parts.append(f"**Issue**: {issue_description}\n")

        if console_errors:
            parts.append("## Browser Console Errors (F12)")
            for i, err in enumerate(console_errors[:10], 1):
                parts.append(f"{i}. {err[:500]}")
            parts.append("")

        if error_overlay_text:
            parts.append("## Error Overlay Text")
            parts.append(f"```\n{error_overlay_text[:2000]}\n```\n")

        if codebase_summary:
            parts.append("## Project Structure")
            parts.append(codebase_summary[:5000])
            parts.append("")

        if extra_context:
            parts.append("## Additional Context")
            parts.append(extra_context[:3000])
            parts.append("")

        # ─── PRE-READ FILES: Extract file paths from errors and read them upfront ───
        # This eliminates 5-7 wasted rounds of the LLM exploring the filesystem.
        # The LLM gets the actual code immediately and can jump straight to fixing.
        pre_read_files = self._extract_and_read_relevant_files(
            issue_description, console_errors or [], error_overlay_text, route
        )
        if pre_read_files:
            parts.append("## Pre-Read Files (already loaded for you — no need to read_file these)")
            parts.append("The following files are likely relevant. Their contents are shown below.")
            parts.append("You can still use read_file for other files not shown here.\n")
            for file_path, file_content in pre_read_files.items():
                parts.append(f"### {file_path}")
                parts.append(f"```\n{file_content[:8000]}\n```\n")

        parts.append(
            "## Instructions\n"
            "IMPORTANT: Key files are already loaded above. DO NOT waste rounds re-reading them.\n"
            "1. Analyze the error and the pre-read files above to identify the root cause\n"
            "2. If you need to see OTHER files not shown above, use read_file\n"
            "3. Make surgical fixes using edit_file (preferred) or write_file\n"
            "4. Call task_complete when done\n\n"
            "Be FAST and DIRECT — fix the specific error, don't explore unnecessarily.\n"
        )

        return '\n'.join(parts)

    def _extract_and_read_relevant_files(
        self,
        issue_description: str,
        console_errors: List[str],
        error_overlay_text: str,
        route: str,
    ) -> Dict[str, str]:
        """
        Extract file paths mentioned in errors and pre-read them.
        Returns dict of {relative_path: file_content}.
        
        This is the KEY optimization — instead of the LLM doing 5-7 rounds of
        list_directory + read_file to explore, we give it the files upfront.
        """
        files_to_read: Dict[str, str] = {}  # path -> content
        mentioned_paths: set = set()

        # Combine all error text for path extraction
        all_error_text = "\n".join([
            issue_description,
            *console_errors,
            error_overlay_text,
        ])

        # 1. Extract file paths from error messages
        # Matches paths like: /src/components/Layout.tsx, frontend/src/App.tsx, ./pages/Home.tsx
        path_patterns = [
            r"['\"]?(?:(?:frontend|backend|src)[/\\][\w./\\-]+\.(?:tsx?|jsx?|css|scss|json|mjs))['\"]?",
            r"/src/[\w./\\-]+\.(?:tsx?|jsx?|css|scss)",
            r"\./[\w./\\-]+\.(?:tsx?|jsx?|css|scss)",
            r"(?:at |from |in )([\w./\\-]+\.(?:tsx?|jsx?|ts|js))",
        ]

        for pattern in path_patterns:
            for match in re.finditer(pattern, all_error_text):
                raw = match.group(1) if match.lastindex else match.group(0)
                raw = raw.strip("'\"").strip()
                # Normalize: remove leading slashes or ./
                raw = re.sub(r'^[./\\]+', '', raw)
                # If path starts with 'src/', it's probably frontend/src/
                if raw.startswith('src/'):
                    mentioned_paths.add(f'frontend/{raw}')
                else:
                    mentioned_paths.add(raw)

        # 2. Always include key entry files for context
        # These are almost always needed for any frontend fix
        entry_files = [
            'frontend/src/App.tsx',
            'frontend/src/main.tsx',
        ]

        # For specific routes, try to find the page component
        if route and route != '/':
            # Route like /dashboard → pages/Dashboard.tsx or pages/DashboardPage.tsx
            route_name = route.strip('/').split('/')[0]
            if route_name:
                cap = route_name.capitalize()
                page_guesses = [
                    f'frontend/src/pages/{cap}.tsx',
                    f'frontend/src/pages/{cap}Page.tsx',
                    f'frontend/src/pages/{route_name}.tsx',
                    f'frontend/src/pages/{cap}/{cap}.tsx',
                    f'frontend/src/pages/{cap}/index.tsx',
                ]
                entry_files.extend(page_guesses)

        for ef in entry_files:
            mentioned_paths.add(ef)

        # 3. Read the files (up to 8 files to keep context reasonable)
        read_count = 0
        MAX_PRE_READ = 8
        MAX_FILE_SIZE = 15000  # Don't pre-read huge files

        for rel_path in sorted(mentioned_paths):
            if read_count >= MAX_PRE_READ:
                break

            if not self._is_safe_path(rel_path):
                continue

            full_path = self.project_root / rel_path
            if full_path.exists() and full_path.is_file():
                try:
                    content = full_path.read_text(encoding='utf-8', errors='replace')
                    if len(content) <= MAX_FILE_SIZE:
                        # Add line numbers
                        numbered = '\n'.join(
                            f"{i:4d} | {line}"
                            for i, line in enumerate(content.split('\n'), 1)
                        )
                        files_to_read[rel_path] = numbered
                        read_count += 1
                        # Track in fix attempt
                        self._files_read_count += 1
                        if self._current_attempt and rel_path not in self._current_attempt.files_read:
                            self._current_attempt.files_read.append(rel_path)
                        print(f"[CODEBASE-FIXER] 📖 Pre-read: {rel_path} ({len(content.split(chr(10)))} lines)")
                    else:
                        print(f"[CODEBASE-FIXER] ⏭️  Skipped pre-read (too large): {rel_path}")
                except Exception:
                    pass

        # 4. If we extracted a component from error, also try to read that specific file
        # e.g., "does not provide an export named 'Layout'" → find Layout.tsx
        export_match = re.search(r"export named '(\w+)'", all_error_text)
        if export_match:
            component_name = export_match.group(1)
            # Search for this component file
            for pattern in [
                f'frontend/src/components/{component_name}.tsx',
                f'frontend/src/components/{component_name}/{component_name}.tsx',
                f'frontend/src/components/{component_name}/index.tsx',
                f'frontend/src/layouts/{component_name}.tsx',
                f'frontend/src/layout/{component_name}.tsx',
            ]:
                if read_count >= MAX_PRE_READ:
                    break
                if pattern not in files_to_read:
                    full = self.project_root / pattern
                    if full.exists() and full.is_file():
                        try:
                            content = full.read_text(encoding='utf-8', errors='replace')
                            numbered = '\n'.join(
                                f"{i:4d} | {line}"
                                for i, line in enumerate(content.split('\n'), 1)
                            )
                            files_to_read[pattern] = numbered
                            read_count += 1
                            self._files_read_count += 1
                            if self._current_attempt and pattern not in self._current_attempt.files_read:
                                self._current_attempt.files_read.append(pattern)
                            print(f"[CODEBASE-FIXER] 📖 Pre-read (from export error): {pattern}")
                        except Exception:
                            pass

        return files_to_read

    def _is_safe_path(self, path_str: str) -> bool:
        """Check if a path is safe to access."""
        # Normalize
        normalized = path_str.replace('\\', '/')

        # Block path traversal
        if '..' in normalized:
            return False

        # Block absolute paths
        if normalized.startswith('/') or (len(normalized) > 1 and normalized[1] == ':'):
            return False

        # Block forbidden directories
        parts = normalized.split('/')
        for part in parts:
            if part in self._forbidden_dirs:
                return False

        return True

    def _create_backup(self, file_path: Path):
        """Create a backup of a file before modification."""
        try:
            backup_dir = self.project_root / '.mummy' / 'fixer_backups'
            backup_dir.mkdir(parents=True, exist_ok=True)

            rel_path = file_path.relative_to(self.project_root)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_name = f"{rel_path.stem}_{timestamp}{rel_path.suffix}"
            backup_subdir = backup_dir / rel_path.parent
            backup_subdir.mkdir(parents=True, exist_ok=True)
            backup_path = backup_subdir / backup_name

            import shutil
            shutil.copy2(file_path, backup_path)
        except Exception:
            pass  # Backup failure should not block the fix

    def _list_recursive(self, full_path: Path, rel_path: str, entries: list, max_depth: int, current_depth: int):
        """Recursively list directory contents."""
        if current_depth >= max_depth:
            return

        try:
            for item in sorted(full_path.iterdir()):
                name = item.name
                if name in self._forbidden_dirs:
                    continue

                item_rel = f"{rel_path}/{name}" if rel_path != "." else name
                indent = "  " * (current_depth + 1)

                if item.is_dir():
                    entries.append(f"{indent}📁 {name}/")
                    self._list_recursive(item, item_rel, entries, max_depth, current_depth + 1)
                else:
                    size = item.stat().st_size
                    entries.append(f"{indent}📄 {name} ({self._human_size(size)})")
        except Exception:
            pass

    def _normalize_whitespace(self, text: str) -> str:
        """Normalize whitespace for fuzzy matching."""
        # Replace all whitespace sequences with single space
        return re.sub(r'\s+', ' ', text.strip())

    def _fuzzy_replace(self, file_content: str, old_content: str, new_content: str) -> str:
        """
        Try to replace old_content in file_content with fuzzy whitespace matching.
        """
        # Try line-by-line matching with stripped whitespace
        file_lines = file_content.split('\n')
        old_lines = old_content.strip().split('\n')

        if not old_lines:
            return file_content

        # Find the starting line
        first_line_stripped = old_lines[0].strip()
        for i in range(len(file_lines)):
            if file_lines[i].strip() == first_line_stripped:
                # Check if subsequent lines match
                match = True
                if i + len(old_lines) > len(file_lines):
                    continue
                for j in range(len(old_lines)):
                    if file_lines[i + j].strip() != old_lines[j].strip():
                        match = False
                        break
                if match:
                    # Replace these lines
                    new_lines = new_content.split('\n')
                    result_lines = file_lines[:i] + new_lines + file_lines[i + len(old_lines):]
                    return '\n'.join(result_lines)

        return file_content  # No match found

    def _find_similar_section(self, file_content: str, old_content: str, context_lines: int = 3) -> str:
        """Find the section of the file most similar to old_content."""
        import difflib

        file_lines = file_content.split('\n')
        old_lines = old_content.strip().split('\n')
        first_line = old_lines[0].strip() if old_lines else ""

        if not first_line:
            return "(empty search content)"

        # Find most similar line using difflib
        best_ratio = 0
        best_line_idx = 0

        for i, line in enumerate(file_lines):
            ratio = difflib.SequenceMatcher(None, line.strip(), first_line).ratio()
            if ratio > best_ratio:
                best_ratio = ratio
                best_line_idx = i

        # Show context around the best match
        start = max(0, best_line_idx - context_lines)
        end = min(len(file_lines), best_line_idx + len(old_lines) + context_lines)
        preview_lines = []
        for i in range(start, end):
            marker = " >>> " if i == best_line_idx else "     "
            preview_lines.append(f"{i + 1:4d}{marker}{file_lines[i]}")

        return '\n'.join(preview_lines)

    def _human_size(self, size: int) -> str:
        """Convert bytes to human-readable size."""
        for unit in ('B', 'KB', 'MB', 'GB'):
            if abs(size) < 1024:
                return f"{size:.0f}{unit}" if unit == 'B' else f"{size:.1f}{unit}"
            size /= 1024.0
        return f"{size:.1f}TB"

    def _get_openai_client(self, provider: str):
        """Get the OpenAI-compatible client for a provider."""
        if provider == "nvidia":
            return self.ai_interface._get_nvidia_client()
        elif provider == "openrouter":
            import openai
            api_key = os.getenv("OPENROUTER_API_KEY")
            if not api_key:
                return None
            return openai.OpenAI(api_key=api_key, base_url="https://openrouter.ai/api/v1")
        elif provider == "openai":
            return self.ai_interface.clients.get("openai")
        elif provider == "modal":
            return self.ai_interface.clients.get("modal")
        return self.ai_interface.clients.get(provider)

    def get_summary(self) -> Dict[str, Any]:
        """Get summary of all fix attempts."""
        return {
            "total_attempts": len(self.fix_attempts),
            "successful": sum(1 for a in self.fix_attempts if a.success),
            "failed": sum(1 for a in self.fix_attempts if not a.success),
            "total_files_read": sum(len(a.files_read) for a in self.fix_attempts),
            "total_files_modified": sum(len(a.files_modified) for a in self.fix_attempts),
            "total_files_created": sum(len(a.files_created) for a in self.fix_attempts),
            "total_files_deleted": sum(len(a.files_deleted) for a in self.fix_attempts),
            "total_duration": sum(a.duration_seconds for a in self.fix_attempts),
            "attempts": [
                {
                    "issue": a.issue[:200],
                    "route": a.route,
                    "success": a.success,
                    "files_read": a.files_read,
                    "files_modified": a.files_modified,
                    "files_created": a.files_created,
                    "duration": a.duration_seconds,
                    "error": a.error,
                }
                for a in self.fix_attempts
            ]
        }
