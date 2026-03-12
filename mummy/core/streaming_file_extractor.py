"""
Streaming File Extractor for MUMMY

Extracts and writes files IN REAL-TIME as AI model streams its response.
This is what makes MUMMY show files appearing one-by-one like Cursor/Bolt/v0.

Instead of:
  1. Wait 5 min for full AI response
  2. Extract all files at once
  3. Write all files at once

Now:
  1. AI streams text chunk by chunk
  2. As each code block completes, immediately detect the file
  3. Write it to disk and show it in the tracker WHILE AI is still generating

Architecture:
  - StreamBuffer accumulates text chunks
  - On each chunk, scans for completed ```...``` code blocks with File: markers
  - When a complete block is found, extracts path + content, writes to disk, signals tracker
  - Returns the full accumulated content at the end (for artifact saving)
"""

import re
import sys
import time
from pathlib import Path
from typing import Optional, List, Tuple, Set, Callable, Generator

FILE_PATH_PATTERN = r'(?:[a-zA-Z0-9_.-]+[\\/])*[a-zA-Z0-9_.-]+'
SPECIAL_FILENAMES = {
    "dockerfile",
    "makefile",
    "procfile",
    "jenkinsfile",
    "license",
    "readme",
    ".dockerignore",
    ".gitignore",
    ".npmrc",
    ".nvmrc",
    ".prettierrc",
    ".editorconfig",
    ".env",
    ".env.example",
    ".env.local",
    ".env.development",
    ".env.production",
    ".env.test",
}


class StreamingFileExtractor:
    """
    Real-time file extractor that processes streaming AI responses.
    
    Detects file blocks as they complete in the stream and immediately
    writes them to disk + signals the generation tracker.
    
    Usage:
        extractor = StreamingFileExtractor(
            project_root=Path("/path/to/project"),
            tracker=get_tracker(),
            frontend_subdir="frontend"
        )
        
        for chunk in ai_stream:
            extractor.feed(chunk)
        
        full_content = extractor.finalize()
        materialized = extractor.materialized_files
    """
    
    def __init__(
        self,
        project_root: Path,
        tracker=None,
        frontend_subdir: str = "frontend",
        is_frontend_phase: bool = False,
        phase_name: str = "",
        write_guard: Optional[Callable[[str], str]] = None,
    ):
        self.project_root = Path(project_root)
        self.tracker = tracker
        self.frontend_subdir = str(frontend_subdir or "").strip()
        self.is_frontend_phase = is_frontend_phase
        self.phase_name = phase_name
        self.write_guard = write_guard
        
        # Accumulated content
        self._buffer = ""
        self._processed_up_to = 0  # Index up to which we've already extracted files
        
        # Results
        self.materialized_files: List[str] = []
        self._written_paths: Set[str] = set()  # Avoid duplicates
        self._pending_files: Set[str] = set()  # Files detected but not yet complete
        self._started_files: Set[str] = set()  # Files that have shown "Creating..."
        
        # Stats
        self.chunks_received = 0
        self.total_chars = 0
        self.start_time = time.time()
        self._last_progress_time = time.time()
        self._progress_printed = False
        self._creating_printed = False  # Track if we printed a "Creating..." message recently

    def _uses_root_frontend_workspace(self) -> bool:
        return self.frontend_subdir in {"", "."}

    def _prefix_frontend_path(self, path: str) -> str:
        normalized = str(path or "").strip().replace("\\", "/").lstrip("/")
        if not self.is_frontend_phase or self._uses_root_frontend_workspace():
            return normalized
        prefix = f"{self.frontend_subdir}/"
        return normalized if normalized.startswith(prefix) else f"{prefix}{normalized}"

    @staticmethod
    def _strip_think_blocks(text: str) -> str:
        """Remove  latency...  reasoning blocks that some models emit."""
        return re.sub(r' latency[\s\S]*?  \s*', '', text)

    @staticmethod
    def _looks_like_file_path(path: str) -> bool:
        normalized = path.strip().replace('\\', '/')
        if not re.fullmatch(FILE_PATH_PATTERN, normalized):
            return False
        if not all(segment not in {'.', '..'} for segment in normalized.split('/') if segment):
            return False

        leaf = normalized.split('/')[-1]
        if '.' in leaf:
            return True
        return leaf.lower() in SPECIAL_FILENAMES

    def feed(self, chunk: str):
        """
        Feed a new text chunk from the AI stream.
        Scans for any newly completed file blocks and writes them immediately.
        """
        if not chunk:
            return
        
        self._buffer += chunk
        self.chunks_received += 1
        
        # Strip  blocks once we have the closing tag
        if ' ' in self._buffer:
            self._buffer = self._strip_think_blocks(self._buffer)
        self.total_chars += len(chunk)
        
        # Detect file starts early (before content is complete) to show "Creating..." first
        self._detect_file_starts()
        
        # Try to extract any newly completed file blocks
        self._extract_completed_blocks()
        
        # Show real-time streaming progress to user (AFTER creating messages)
        now = time.time()
        if now - self._last_progress_time >= 3.0:
            elapsed = now - self.start_time
            files_so_far = len(self.materialized_files)
            status = f"  ⚡ Streaming: {self.total_chars:,} chars"
            if files_so_far > 0:
                status += f" | {files_so_far} files extracted"
            status += f" | {elapsed:.0f}s elapsed"
            try:
                if self.tracker and self.tracker.console:
                    self.tracker.console.print(f"[dim]{status}[/dim]", end="\r")
                else:
                    print(f"\r{status}", end="", flush=True)
            except Exception:
                pass
            self._last_progress_time = now
            self._progress_printed = True

    def _detect_file_starts(self):
        """
        Detect file path markers early in the stream to show 'Creating...' 
        BEFORE the streaming content appears.
        
        This scans for File: markers that haven't been announced yet and
        calls file_started() to display 'Creating...' immediately.
        """
        # Pattern to detect File: markers in various formats
        file_start_patterns = [
            # HTML comment format: <!-- File: path -->
            re.compile(rf'<!--\s*File:\s*({FILE_PATH_PATTERN})\s*-->', re.IGNORECASE),
            # Block comment format: /* File: path */
            re.compile(rf'/\*\s*File:\s*({FILE_PATH_PATTERN})\s*\*/', re.IGNORECASE),
            # Line comment format: // File: path or # File: path
            re.compile(rf'(?://|#)\s*File:\s*({FILE_PATH_PATTERN})', re.IGNORECASE),
            # Markdown format: **File: path** or just the path before code block
            re.compile(rf'(?:\*\s*)?(?:File:\s*)?`?({FILE_PATH_PATTERN})`?\s*\n\s*```', re.IGNORECASE),
            # OPERATION format: OPERATION: WRITE_FILE FILE: path
            re.compile(rf'OPERATION:\s*WRITE_FILE\s+FILE:\s*({FILE_PATH_PATTERN})', re.IGNORECASE),
            # Multi-file format: File: path\n====
            re.compile(rf'File:\s*({FILE_PATH_PATTERN})\s*\n={{2,}}', re.IGNORECASE),
        ]
        
        for pattern in file_start_patterns:
            for match in pattern.finditer(self._buffer):
                path = match.group(1).strip()
                
                # Apply frontend prefix if needed
                if self.is_frontend_phase:
                    path = self._prefix_frontend_path(path)
                    if self.write_guard:
                        guard_reason = self.write_guard(path)
                        if guard_reason:
                            continue
                
                # FIX: Prevent backend files from being placed inside frontend folder
                # This prevents the bug where backend code ends up in frontend/backend/
                normalized_path = path.replace('\\', '/')
                frontend_prefix = self.frontend_subdir + '/'
                if frontend_prefix.strip("/") and normalized_path.startswith(frontend_prefix):
                    # Check if this looks like backend code inside frontend
                    path_after_frontend = normalized_path[len(frontend_prefix):]
                    # Common backend indicators
                    backend_indicators = ['backend/', 'nestjs/', 'express/', 'modules/auth', 
                                          'modules/users', 'modules/*/controllers', 'modules/*/services',
                                          'database/', 'migrations/', '.entity.ts', '.service.ts', 
                                          '.controller.ts', '.module.ts', 'dto/', 'guards/', 'strategies/']
                    is_backend_code = any(indicator in path_after_frontend.lower() for indicator in backend_indicators)
                    if is_backend_code:
                        # Redirect to proper backend location instead
                        path = f"backend/{path_after_frontend}"
                        print(f"[FIXER] Redirected backend file from frontend/{path_after_frontend} to {path}")
                
                # FIX 2: Also prevent frontend files from being placed in root src/ 
                # when there's a frontend/ folder (fullstack project)
                normalized_path = path.replace('\\', '/')
                if normalized_path.startswith('src/') or normalized_path.startswith('src\\'):
                    # Check if frontend folder exists - if so, redirect to frontend/src/
                    frontend_folder = self.project_root / self.frontend_subdir
                    if not self._uses_root_frontend_workspace() and frontend_folder.exists():
                        # This is a fullstack project - redirect to frontend/src/
                        path = f"{self.frontend_subdir}/{normalized_path}"
                        print(f"[FIXER] Redirected frontend file from src/ to {path}")
                
                display_path = path.replace('\\', '/')
                
                # Skip if already started or written
                if display_path in self._started_files or path in self._written_paths:
                    continue
                
                # Check if this file is in a complete block (if so, skip early announcement)
                # We'll let _extract_completed_blocks handle it
                if self._is_file_complete_in_buffer(path):
                    continue
                
                # Signal tracker: file started
                if self.tracker:
                    try:
                        # Clear any streaming progress line first
                        if self._progress_printed:
                            try:
                                print("\r" + " " * 80 + "\r", end="", flush=True)
                            except Exception:
                                pass
                            self._progress_printed = False
                        
                        self.tracker.file_started(display_path)
                        self._started_files.add(display_path)
                        self._creating_printed = True
                    except Exception:
                        pass
    
    def _is_file_complete_in_buffer(self, path: str) -> bool:
        """Check if a file's code block is complete (has closing ```)."""
        # Simple check: find the file marker and see if there's a closing ``` after it
        path_pattern = re.escape(path.replace('\\', '/'))
        # Look for file marker followed by content and closing ```
        complete_pattern = re.compile(
            rf'(?:File:\s*{path_pattern}|{path_pattern}).*?```.*?```',
            re.IGNORECASE | re.DOTALL
        )
        return bool(complete_pattern.search(self._buffer))

    def _extract_completed_blocks(self):
        """
        Scan the buffer for completed code blocks (``` ... ```) that contain
        file markers, and write them immediately.
        
        We only scan from _processed_up_to onwards to avoid re-processing.
        But we need to look back a bit to find the start of a code block
        that may have started before the last processed point.
        """
        # Look back from processed_up_to to find potential block starts
        # We search from a safe lookback position
        lookback = max(0, self._processed_up_to - 200)
        search_region = self._buffer[lookback:]
        
        # Handle OPERATION: MKDIR directives - create directories immediately
        mkdir_pattern = re.compile(
            r'```[\t ]*OPERATION:\s*MKDIR\s+DIR:\s*([a-zA-Z0-9_\-./\\ ]+?)\s*\n```',
            re.IGNORECASE
        )
        for match in mkdir_pattern.finditer(search_region):
            match_end = lookback + match.end()
            if match_end <= self._processed_up_to:
                continue
            dir_path = match.group(1).strip()
            if dir_path:
                # Apply frontend prefix if needed
                if self.is_frontend_phase:
                    dir_path = self._prefix_frontend_path(dir_path)
                try:
                    full_dir = self.project_root / dir_path
                    full_dir.mkdir(parents=True, exist_ok=True)
                    if not hasattr(self, '_created_dirs'):
                        self._created_dirs = set()
                    if dir_path not in self._created_dirs:
                        self._created_dirs.add(dir_path)
                        display = dir_path.replace('\\', '/')
                        print(f"  ├─ 📂 Created directory: {display}")
                except Exception as e:
                    print(f"  ├─ ⚠ Failed to create directory {dir_path}: {e}")
        
        # Skip/log OPERATION: READ_FILE blocks (model confused protocol)
        readfile_pattern = re.compile(
            r'```[\t ]*OPERATION:\s*READ_FILE\s+FILE:\s*([a-zA-Z0-9_\-./\\ ]+?)\s*\n?```',
            re.IGNORECASE
        )
        for match in readfile_pattern.finditer(search_region):
            match_end = lookback + match.end()
            if match_end <= self._processed_up_to:
                continue
            rf_path = match.group(1).strip()
            if not hasattr(self, '_read_file_requests'):
                self._read_file_requests = []
            if rf_path not in self._read_file_requests:
                self._read_file_requests.append(rf_path)
                print(f"  ├─ ⚠ Model requested READ_FILE: {rf_path} (ignored - model should WRITE code, not read)")

        # Find all complete code blocks in the search region
        # Pattern: ``` optionally with language, then content, then closing ```
        # We need the File: marker either inside or just before the block
        
        # Strategy 1: File: marker INSIDE code block
        pattern_inside = re.compile(
            r'```(?:[\w+-]*)?\n'
            r'(?:<!--\s*File:\s*([^\n>]+)\s*-->|'
            r'/\*\s*File:\s*([^\n]+)\s*\*/|'
            r'(?://|#|--)\s*File:\s*([^\n]+))\n'
            r'([\s\S]*?)'
            r'\n```',
            re.IGNORECASE
        )
        
        # Strategy 2: File: marker OUTSIDE/BEFORE code block
        pattern_outside = re.compile(
            r'(?:<!--\s*File:\s*([^\n>]+)\s*-->|'
            r'/\*\s*File:\s*([^\n]+)\s*\*/|'
            r'(?://|#|--)\s*File:\s*([^\n]+?))\s*\n\n?'
            r'```(?:[\w+-]*)?\n'
            r'([\s\S]*?)'
            r'\n```',
            re.IGNORECASE
        )
        
        # Strategy 3: Markdown-style headers: **`path`** or **File: path**
        pattern_markdown = re.compile(
            r'(?:\*{0,2}`?(?:File:\s*)?`?'
            rf'({FILE_PATH_PATTERN})'
            r'`?\*{0,2})\s*:?\s*\n\n?'
            r'```(?:[\w+-]*)?\n'
            r'([\s\S]*?)'
            r'\n```',
            re.IGNORECASE
        )
        
        # Strategy 4: OPERATION: WRITE_FILE FILE: <path> --- CONTENT:
        # Used by models like minimax-m2.5.
        # Supports both fenced and unfenced headers, but only extracts when
        # the block is complete (next operation header or closing ``` present).
        operation_header = re.compile(
            r'(?:^|\n)(?:```[\t ]*)?OPERATION:\s*WRITE_FILE\s+FILE:\s*'
            rf'({FILE_PATH_PATTERN})'
            r'\s*---\s*CONTENT:?\s*',
            re.IGNORECASE
        )
        
        # Strategy 5: Multiple files concatenated inside a SINGLE code block,
        # separated by File: path\n====+ markers (minimax-m2.5 format).
        # During streaming: matches completed files (followed by next File: marker).
        # On finalize: also matches last file (followed by closing ```).
        pattern_multifile = re.compile(
            rf'File:\s*({FILE_PATH_PATTERN})\s*\n={{2,}}\n'
            r'([\s\S]*?)'
            rf'(?=\n\s*File:\s*{FILE_PATH_PATTERN}\s*\n={{2,}}|\n```)',
            re.IGNORECASE
        )
        
        new_end = lookback  # Track how far we've processed
        
        for pattern in [pattern_inside, pattern_outside, pattern_markdown, pattern_multifile]:
            for match in pattern.finditer(search_region):
                match_end = lookback + match.end()
                
                # Skip if we already processed past this match
                if match_end <= self._processed_up_to:
                    continue
                
                # Extract path and content
                groups = match.groups()
                if len(groups) == 4:
                    path = groups[0] or groups[1] or groups[2]
                    content = groups[3]
                elif len(groups) == 2:
                    path = groups[0]
                    content = groups[1]
                else:
                    continue
                
                if not path or not content:
                    continue
                
                path = path.strip()
                
                # Validate it looks like a file path
                if len(path) < 3 or not self._looks_like_file_path(path):
                    continue
                
                # Apply frontend prefix if needed
                if self.is_frontend_phase:
                    path = self._prefix_frontend_path(path)
                
                # Skip if already written (check AFTER prefix normalization)
                if path in self._written_paths:
                    continue
                
                # Write the file immediately
                self._write_file(path, content)
                
                new_end = max(new_end, match_end)

        operation_matches = list(operation_header.finditer(search_region))
        for index, match in enumerate(operation_matches):
            next_start = operation_matches[index + 1].start() if index + 1 < len(operation_matches) else None
            if next_start is None:
                trailer = search_region[match.end():]
                closing_index = trailer.find("\n```")
                if closing_index == -1:
                    continue
                block_end = match.end() + closing_index + len("\n```")
            else:
                block_end = next_start

            match_end = lookback + block_end
            if match_end <= self._processed_up_to:
                continue

            path = match.group(1)
            content = search_region[match.end():block_end]
            content = re.sub(r'^\r?\n', '', content)
            content = re.sub(r'\r?\n```[\t ]*$', '', content.rstrip())

            if not path or not content:
                continue

            path = path.strip()
            if len(path) < 3 or not self._looks_like_file_path(path):
                continue

            if self.is_frontend_phase:
                path = self._prefix_frontend_path(path)

            if path in self._written_paths:
                continue

            self._write_file(path, content)
            new_end = max(new_end, match_end)
        
        # Update processed position
        if new_end > self._processed_up_to:
            self._processed_up_to = new_end

    def _write_file(self, rel_path: str, content: str):
        """Write a single file to disk and signal the tracker."""
        
        # CRITICAL FIX: Clean trailing markdown artifacts from file content
        content = content.strip()
        # Remove trailing markdown artifacts that corrupt code files
        content = re.sub(r'\n\s*```\s*$', '', content)  # Remove trailing ```
        content = re.sub(r'\n\s*---\s*$', '', content)  # Remove trailing ---
        content = re.sub(r'\n\s*```\s*\n\s*---\s*$', '', content)  # Remove trailing ``` followed by ---
        content = re.sub(r'\n\s*```\s*[\w\-]*\s*$', '', content)  # Remove trailing ``` with language specifier
        content = content.rstrip()  # Final cleanup of whitespace
        
        display_path = rel_path.replace('\\', '/')
        if self.write_guard:
            guard_reason = self.write_guard(display_path)
            if guard_reason:
                print(f"  ├─ ⚠ Skipped conflicting frontend write {display_path}: {guard_reason}")
                return
        
        # Clear streaming progress line before file output
        if self._progress_printed:
            try:
                print("\r" + " " * 80 + "\r", end="", flush=True)
            except Exception:
                pass
            self._progress_printed = False
        
        # Signal tracker: file started (if not already signaled early)
        if self.tracker and display_path not in self._started_files:
            try:
                self.tracker.file_started(display_path)
                self._started_files.add(display_path)
            except Exception:
                pass
        
        # Write to disk - with VERIFICATION that file actually exists after writing
        write_error = None
        try:
            full_path = self.project_root / rel_path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text(content, encoding='utf-8')
            
            # VERIFICATION: Confirm file was actually written to disk
            if not full_path.exists():
                write_error = f"File write reported success but file does not exist at {full_path}"
                print(f"  ├─ ⚠ VERIFICATION FAILED: {display_path} - {write_error}")
        except Exception as e:
            write_error = str(e)
            print(f"  ├─ ⚠ Failed to write {display_path}: {write_error}")
        
        if write_error:
            if self.tracker:
                try:
                    self.tracker.file_error(display_path, write_error)
                except Exception:
                    pass
            # DO NOT add to materialized_files if write failed - this is the key fix!
            return
        
        # Signal tracker: file completed
        if self.tracker:
            try:
                self.tracker.file_completed(display_path, content, size=len(content))
            except Exception:
                pass
        
        # Track the file - ONLY if write was successful
        self.materialized_files.append(display_path)
        self._written_paths.add(rel_path)

    def finalize(self) -> str:
        """
        Called when the stream ends. Does a final extraction pass
        on any remaining content, then returns the full accumulated text.
        """
        # Clear any streaming progress line
        if self._progress_printed:
            try:
                print("\r" + " " * 80 + "\r", end="", flush=True)
            except Exception:
                pass
            self._progress_printed = False
        
        # Final extraction pass on the full buffer
        self._processed_up_to = 0
        self._extract_completed_blocks()
        
        return self._buffer

    def get_full_content(self) -> str:
        """Get the full accumulated content without finalizing."""
        return self._buffer

    @property
    def files_count(self) -> int:
        return len(self.materialized_files)

    @property
    def elapsed(self) -> float:
        return time.time() - self.start_time

    @property
    def read_file_requests(self) -> list:
        """Files the model tried to READ instead of WRITE."""
        return getattr(self, '_read_file_requests', [])
