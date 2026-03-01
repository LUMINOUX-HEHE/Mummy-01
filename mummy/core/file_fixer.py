"""
File Fixer Utility for MUMMY
Provides direct file read, write, and edit capabilities for the fixer agent.

This module enables the fixer agent to directly manipulate files instead of
outputting code blocks that need to be parsed and materialized.
"""

from __future__ import annotations

import difflib
import hashlib
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from enum import Enum

from .types import Result, MummyException
from .logging import get_logger, LogCategory


class FileFixerException(MummyException):
    """Raised when file fixer operations fail"""
    pass


class EditType(Enum):
    """Types of file edits"""
    REPLACE = "replace"
    INSERT_BEFORE = "insert_before"
    INSERT_AFTER = "insert_after"
    DELETE_LINES = "delete_lines"
    REPLACE_LINES = "replace_lines"
    APPEND = "append"
    PREPEND = "prepend"


@dataclass
class FileEdit:
    """Represents a single file edit operation"""
    file_path: str
    edit_type: EditType
    old_content: Optional[str] = None
    new_content: Optional[str] = None
    start_line: Optional[int] = None
    end_line: Optional[int] = None
    line_content: Optional[str] = None  # For context matching
    context_before: Optional[List[str]] = None  # Lines before the edit
    context_after: Optional[List[str]] = None  # Lines after the edit
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "file_path": self.file_path,
            "edit_type": self.edit_type.value,
            "old_content": self.old_content,
            "new_content": self.new_content,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "line_content": self.line_content,
            "context_before": self.context_before,
            "context_after": self.context_after
        }


@dataclass
class FileBackup:
    """Represents a backup of a file"""
    original_path: str
    backup_path: str
    timestamp: datetime
    checksum: str
    size: int


@dataclass
class FixResult:
    """Result of a fix operation"""
    success: bool
    file_path: str
    edits_applied: int
    backup_path: Optional[str] = None
    error: Optional[str] = None
    diff: Optional[str] = None
    warnings: List[str] = field(default_factory=list)


class FileFixer:
    """
    File Fixer - Direct file manipulation for the fixer agent.
    
    Provides capabilities to:
    - Read files with context
    - Write new files
    - Edit existing files surgically
    - Create backups before modifications
    - Generate diffs for changes
    - Search for patterns in files
    
    Usage:
        fixer = FileFixer(project_root="/path/to/project")
        
        # Read a file
        content = fixer.read_file("src/main.ts")
        
        # Edit a file surgically
        fixer.edit_file(
            file_path="src/main.ts",
            old_content="const x = 1;",
            new_content="const x = 2;"
        )
        
        # Write a new file
        fixer.write_file("src/new_file.ts", "export const y = 3;")
    """
    
    def __init__(
        self,
        project_root: Union[str, Path],
        backup_dir: Optional[Union[str, Path]] = None,
        max_backups: int = 10,
        create_backups: bool = True,
        dry_run: bool = False,
        frontend_subdir: str = "frontend",
        backend_subdir: str = "backend"
    ):
        """
        Initialize the FileFixer.
        
        Args:
            project_root: Root directory of the project
            backup_dir: Directory to store backups (default: .mummy/backups)
            max_backups: Maximum number of backups per file
            create_backups: Whether to create backups before modifications
            dry_run: If True, no actual changes are made (for preview)
            frontend_subdir: Name of the frontend subdirectory (default: "frontend")
            backend_subdir: Name of the backend subdirectory (default: "backend")
        """
        self.project_root = Path(project_root).resolve()
        self.backup_dir = Path(backup_dir) if backup_dir else self.project_root / ".mummy" / "backups"
        self.max_backups = max_backups
        self.create_backups = create_backups
        self.dry_run = dry_run
        self.frontend_subdir = frontend_subdir
        self.backend_subdir = backend_subdir
        
        self._backups: Dict[str, List[FileBackup]] = {}
        self._edit_history: List[FileEdit] = []
        self._logger = get_logger(LogCategory.SYSTEM)
        
        # Ensure backup directory exists
        if not self.dry_run:
            self.backup_dir.mkdir(parents=True, exist_ok=True)
    
    def _resolve_path(self, file_path: Union[str, Path]) -> Path:
        """Resolve a file path relative to project root"""
        path = Path(file_path)
        if path.is_absolute():
            return path
        return self.project_root / path
    
    def _normalize_frontend_path(self, file_path: str) -> str:
        """
        Normalize frontend file paths to include frontend_subdir.
        
        This ensures that paths like 'src/components/ui/Button.tsx' are
        correctly resolved to 'frontend/src/components/ui/Button.tsx'.
        
        Args:
            file_path: The file path to normalize
            
        Returns:
            Normalized path with frontend_subdir prefix if applicable
        """
        # Convert to forward slashes for consistent handling
        normalized = file_path.replace('\\', '/')
        
        # If already has frontend/ prefix, use as-is
        if normalized.startswith(f'{self.frontend_subdir}/'):
            return file_path
        
        # If starts with src/, prepend frontend/
        if normalized.startswith('src/'):
            return f"{self.frontend_subdir}/{normalized}"
        
        # For common frontend config files at root, prepend frontend/
        frontend_config_files = [
            'package.json', 'tsconfig.json', 'vite.config.ts', 'vite.config.js',
            'tailwind.config.js', 'tailwind.config.cjs', 'tailwind.config.ts',
            'postcss.config.js', 'postcss.config.cjs', 'index.html', '.env',
            '.env.local', '.env.development', '.env.production'
        ]
        if normalized in frontend_config_files:
            return f"{self.frontend_subdir}/{normalized}"
        
        # For paths starting with public/, prepend frontend/
        if normalized.startswith('public/'):
            return f"{self.frontend_subdir}/{normalized}"
        
        return file_path
    
    def _is_frontend_file(self, file_path: str) -> bool:
        """
        Determine if a file path is likely a frontend file.
        
        FIX 3: Enhanced detection with more comprehensive patterns.
        
        Args:
            file_path: The file path to check
            
        Returns:
            True if the file appears to be a frontend file
        """
        normalized = file_path.replace('\\', '/').lower()
        
        # Already has frontend/ prefix
        if normalized.startswith(f'{self.frontend_subdir}/'):
            return True
        
        # Check for common frontend patterns
        frontend_patterns = [
            'src/components/', 'src/pages/', 'src/hooks/', 'src/lib/',
            'src/styles/', 'src/utils/', 'src/types/', 'src/assets/',
            'src/app/', 'src/routes/', 'public/',
            'components/', 'pages/', 'hooks/', 'styles/'
        ]
        
        for pattern in frontend_patterns:
            if normalized.startswith(pattern):
                return True
        
        # FIX 3: Add React component patterns
        if re.search(r'\.(tsx|jsx)$', normalized):
            if not normalized.startswith(f'{self.backend_subdir}/'):
                return True
        
        # FIX 3: Add common frontend directories
        if any(dir in normalized for dir in ['components/', 'pages/', 'hooks/', 'styles/']):
            if not normalized.startswith(f'{self.backend_subdir}/'):
                return True
        
        # Check for frontend file extensions
        frontend_extensions = ['.tsx', '.jsx', '.vue', '.svelte', '.css', '.scss', '.sass']
        for ext in frontend_extensions:
            if normalized.endswith(ext):
                # But not if it's in the backend directory
                if not normalized.startswith(f'{self.backend_subdir}/'):
                    return True
        
        # Check for frontend config files
        frontend_config_files = [
            'package.json', 'tsconfig.json', 'vite.config.ts', 'vite.config.js',
            'tailwind.config.js', 'tailwind.config.cjs', 'index.html'
        ]
        filename = normalized.split('/')[-1]
        if filename in frontend_config_files:
            # Check if there's no backend prefix
            if not normalized.startswith(f'{self.backend_subdir}/'):
                return True
        
        return False
    
    def _is_within_project(self, file_path: Path) -> bool:
        """Check if a path is within the project root"""
        try:
            file_path.resolve().relative_to(self.project_root.resolve())
            return True
        except ValueError:
            return False
    
    def _compute_checksum(self, content: str) -> str:
        """Compute SHA256 checksum of content"""
        return hashlib.sha256(content.encode('utf-8')).hexdigest()
    
    def _create_backup(self, file_path: Path) -> Optional[FileBackup]:
        """Create a backup of a file before modification"""
        if not self.create_backups or self.dry_run:
            return None
        
        if not file_path.exists():
            return None
        
        content = file_path.read_text(encoding='utf-8')
        checksum = self._compute_checksum(content)
        timestamp = datetime.now()
        
        # Create backup filename with timestamp
        backup_name = f"{file_path.name}.{timestamp.strftime('%Y%m%d_%H%M%S')}.bak"
        relative_path = file_path.relative_to(self.project_root)
        backup_subdir = self.backup_dir / relative_path.parent
        backup_subdir.mkdir(parents=True, exist_ok=True)
        backup_path = backup_subdir / backup_name
        
        # Copy the file
        shutil.copy2(file_path, backup_path)
        
        backup = FileBackup(
            original_path=str(file_path),
            backup_path=str(backup_path),
            timestamp=timestamp,
            checksum=checksum,
            size=len(content)
        )
        
        # Track backup
        path_key = str(file_path)
        if path_key not in self._backups:
            self._backups[path_key] = []
        self._backups[path_key].append(backup)
        
        # Clean up old backups
        self._cleanup_old_backups(path_key)
        
        self._logger.info(f"Created backup: {backup_path}")
        return backup
    
    def _cleanup_old_backups(self, path_key: str):
        """Remove old backups beyond the max_backups limit"""
        if path_key not in self._backups:
            return
        
        backups = self._backups[path_key]
        if len(backups) > self.max_backups:
            # Remove oldest backups
            to_remove = backups[:-self.max_backups]
            for backup in to_remove:
                try:
                    Path(backup.backup_path).unlink(missing_ok=True)
                    self._logger.debug(f"Removed old backup: {backup.backup_path}")
                except Exception as e:
                    self._logger.warning(f"Failed to remove backup {backup.backup_path}: {e}")
            self._backups[path_key] = backups[-self.max_backups:]
    
    # =========================================================================
    # READ OPERATIONS
    # =========================================================================
    
    def read_file(
        self,
        file_path: Union[str, Path],
        start_line: Optional[int] = None,
        end_line: Optional[int] = None
    ) -> Result[str]:
        """
        Read a file's content.
        
        Args:
            file_path: Path to the file (relative to project root)
            start_line: Optional start line (1-based)
            end_line: Optional end line (1-based, inclusive)
        
        Returns:
            Result containing the file content or error
        """
        path = self._resolve_path(file_path)
        
        if not self._is_within_project(path):
            return Result.error(FileFixerException(
                f"Path '{file_path}' is outside project root"
            ))
        
        if not path.exists():
            return Result.error(FileFixerException(
                f"File not found: {file_path}"
            ))
        
        if not path.is_file():
            return Result.error(FileFixerException(
                f"Path is not a file: {file_path}"
            ))
        
        try:
            content = path.read_text(encoding='utf-8')
            
            # Extract specific lines if requested
            if start_line is not None or end_line is not None:
                lines = content.splitlines(keepends=True)
                start = (start_line or 1) - 1  # Convert to 0-based
                end = end_line or len(lines)
                content = ''.join(lines[start:end])
            
            return Result.success(content)
        except Exception as e:
            return Result.error(FileFixerException(
                f"Failed to read file '{file_path}': {e}"
            ))
    
    def read_file_with_context(
        self,
        file_path: Union[str, Path],
        line_number: int,
        context_lines: int = 5
    ) -> Result[Dict[str, Any]]:
        """
        Read a file with context around a specific line.
        
        Args:
            file_path: Path to the file
            line_number: The line number to focus on (1-based)
            context_lines: Number of lines before and after
        
        Returns:
            Result containing dict with 'content', 'focused_line', 'context_before', 'context_after'
        """
        path = self._resolve_path(file_path)
        
        if not path.exists():
            return Result.error(FileFixerException(f"File not found: {file_path}"))
        
        try:
            content = path.read_text(encoding='utf-8')
            lines = content.splitlines()
            
            # Calculate context range
            start = max(0, line_number - context_lines - 1)
            end = min(len(lines), line_number + context_lines)
            
            return Result.success({
                "file_path": str(file_path),
                "content": content,
                "total_lines": len(lines),
                "focused_line": line_number,
                "focused_line_content": lines[line_number - 1] if 0 < line_number <= len(lines) else None,
                "context_before": lines[start:line_number - 1] if line_number > 0 else [],
                "context_after": lines[line_number:end] if line_number < len(lines) else [],
                "start_line": start + 1,
                "end_line": end
            })
        except Exception as e:
            return Result.error(FileFixerException(f"Failed to read file: {e}"))
    
    def read_multiple_files(
        self,
        file_paths: List[Union[str, Path]]
    ) -> Result[Dict[str, str]]:
        """
        Read multiple files at once.
        
        Args:
            file_paths: List of file paths
        
        Returns:
            Result containing dict mapping file paths to their content
        """
        results = {}
        errors = []
        
        for file_path in file_paths:
            result = self.read_file(file_path)
            if result.is_success:
                results[str(file_path)] = result.value
            else:
                errors.append(f"{file_path}: {result.error}")
        
        if errors:
            return Result.error(FileFixerException(
                f"Failed to read some files: {'; '.join(errors)}"
            ))
        
        return Result.success(results)
    
    # =========================================================================
    # WRITE OPERATIONS
    # =========================================================================
    
    def write_file(
        self,
        file_path: Union[str, Path],
        content: str,
        create_dirs: bool = True,
        overwrite: bool = True,
        normalize_path: bool = True
    ) -> FixResult:
        """
        Write content to a file.
        
        Args:
            file_path: Path to the file (relative to project root)
            content: Content to write
            create_dirs: Whether to create parent directories
            overwrite: Whether to overwrite existing files
            normalize_path: Whether to normalize frontend paths (default: True)
        
        Returns:
            FixResult with operation details
        """
        # Normalize frontend paths if enabled
        if normalize_path:
            file_path_str = str(file_path)
            if self._is_frontend_file(file_path_str):
                file_path_str = self._normalize_frontend_path(file_path_str)
                file_path = file_path_str
        
        path = self._resolve_path(file_path)
        
        if not self._is_within_project(path):
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error=f"Path '{file_path}' is outside project root"
            )
        
        if path.exists() and not overwrite:
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error=f"File already exists: {file_path}"
            )
        
        if self.dry_run:
            return FixResult(
                success=True,
                file_path=str(file_path),
                edits_applied=1,
                warnings=["Dry run - no actual changes made"]
            )
        
        try:
            # Create backup if file exists
            backup = None
            if path.exists():
                backup = self._create_backup(path)
            
            # Create parent directories
            if create_dirs:
                path.parent.mkdir(parents=True, exist_ok=True)
            
            # Write the file
            path.write_text(content, encoding='utf-8')
            
            # Generate diff if we had previous content
            diff = None
            if backup:
                old_content = Path(backup.backup_path).read_text(encoding='utf-8')
                diff = self._generate_diff(old_content, content, str(file_path))
            
            self._logger.info(f"Wrote file: {file_path}")
            
            return FixResult(
                success=True,
                file_path=str(file_path),
                edits_applied=1,
                backup_path=backup.backup_path if backup else None,
                diff=diff
            )
        except Exception as e:
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error=f"Failed to write file: {e}"
            )
    
    # =========================================================================
    # EDIT OPERATIONS
    # =========================================================================
    
    def edit_file(
        self,
        file_path: Union[str, Path],
        old_content: str,
        new_content: str,
        expected_occurrences: int = 1,
        match_case: bool = True,
        match_whitespace: bool = True,
        normalize_path: bool = True
    ) -> FixResult:
        """
        Edit a file by replacing old content with new content.
        
        Args:
            file_path: Path to the file
            old_content: Content to find and replace
            new_content: Content to replace with
            expected_occurrences: Expected number of occurrences (0 = any number)
            match_case: Whether to match case
            match_whitespace: Whether to match whitespace exactly
            normalize_path: Whether to normalize frontend paths (default: True)
        
        Returns:
            FixResult with operation details
        """
        # Normalize frontend paths if enabled
        if normalize_path:
            file_path_str = str(file_path)
            if self._is_frontend_file(file_path_str):
                file_path_str = self._normalize_frontend_path(file_path_str)
                file_path = file_path_str
        
        path = self._resolve_path(file_path)
        
        if not path.exists():
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error=f"File not found: {file_path}"
            )
        
        try:
            content = path.read_text(encoding='utf-8')
            
            # Find occurrences
            search_content = old_content if match_case else old_content.lower()
            search_in = content if match_case else content.lower()
            
            if not match_whitespace:
                # Normalize whitespace for matching
                search_content = re.sub(r'\s+', ' ', search_content)
                search_in = re.sub(r'\s+', ' ', search_in)
            
            occurrences = search_in.count(search_content)
            
            if occurrences == 0:
                return FixResult(
                    success=False,
                    file_path=str(file_path),
                    edits_applied=0,
                    error="Content not found in file",
                    warnings=[f"Searched for: {old_content[:100]}..."]
                )
            
            if expected_occurrences > 0 and occurrences != expected_occurrences:
                return FixResult(
                    success=False,
                    file_path=str(file_path),
                    edits_applied=0,
                    error=f"Expected {expected_occurrences} occurrences, found {occurrences}"
                )
            
            if self.dry_run:
                return FixResult(
                    success=True,
                    file_path=str(file_path),
                    edits_applied=occurrences,
                    warnings=["Dry run - no actual changes made"]
                )
            
            # Create backup
            backup = self._create_backup(path)
            
            # Perform replacement
            if match_case and match_whitespace:
                new_file_content = content.replace(old_content, new_content)
            else:
                # Use regex for flexible matching
                pattern = re.escape(old_content)
                if not match_whitespace:
                    pattern = re.sub(r'\\s+', r'\\s+', pattern)
                flags = 0 if match_case else re.IGNORECASE
                new_file_content = re.sub(pattern, new_content, content, flags=flags)
            
            # Write the file
            path.write_text(new_file_content, encoding='utf-8')
            
            # Record edit
            edit = FileEdit(
                file_path=str(file_path),
                edit_type=EditType.REPLACE,
                old_content=old_content,
                new_content=new_content
            )
            self._edit_history.append(edit)
            
            # Generate diff
            diff = self._generate_diff(content, new_file_content, str(file_path))
            
            self._logger.info(f"Edited file: {file_path} ({occurrences} replacement(s))")
            
            return FixResult(
                success=True,
                file_path=str(file_path),
                edits_applied=occurrences,
                backup_path=backup.backup_path if backup else None,
                diff=diff
            )
        except Exception as e:
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error=f"Failed to edit file: {e}"
            )
    
    def edit_lines(
        self,
        file_path: Union[str, Path],
        start_line: int,
        end_line: int,
        new_content: str,
        preserve_newlines: bool = True
    ) -> FixResult:
        """
        Edit specific lines in a file.
        
        Args:
            file_path: Path to the file
            start_line: Start line number (1-based)
            end_line: End line number (1-based, inclusive)
            new_content: New content for those lines
            preserve_newlines: Whether to preserve line endings
        
        Returns:
            FixResult with operation details
        """
        path = self._resolve_path(file_path)
        
        if not path.exists():
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error=f"File not found: {file_path}"
            )
        
        try:
            content = path.read_text(encoding='utf-8')
            lines = content.splitlines(keepends=True)
            
            if start_line < 1 or end_line > len(lines) or start_line > end_line:
                return FixResult(
                    success=False,
                    file_path=str(file_path),
                    edits_applied=0,
                    error=f"Invalid line range: {start_line}-{end_line} (file has {len(lines)} lines)"
                )
            
            if self.dry_run:
                return FixResult(
                    success=True,
                    file_path=str(file_path),
                    edits_applied=1,
                    warnings=["Dry run - no actual changes made"]
                )
            
            # Create backup
            backup = self._create_backup(path)
            
            # Replace lines
            old_lines = lines[start_line - 1:end_line]
            new_lines = new_content.splitlines(keepends=True)
            if preserve_newlines and new_lines and not new_lines[-1].endswith('\n'):
                new_lines[-1] += '\n'
            
            lines[start_line - 1:end_line] = new_lines
            new_file_content = ''.join(lines)
            
            # Write the file
            path.write_text(new_file_content, encoding='utf-8')
            
            # Record edit
            edit = FileEdit(
                file_path=str(file_path),
                edit_type=EditType.REPLACE_LINES,
                start_line=start_line,
                end_line=end_line,
                old_content=''.join(old_lines),
                new_content=new_content
            )
            self._edit_history.append(edit)
            
            # Generate diff
            diff = self._generate_diff(content, new_file_content, str(file_path))
            
            self._logger.info(f"Edited lines {start_line}-{end_line} in: {file_path}")
            
            return FixResult(
                success=True,
                file_path=str(file_path),
                edits_applied=1,
                backup_path=backup.backup_path if backup else None,
                diff=diff
            )
        except Exception as e:
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error=f"Failed to edit lines: {e}"
            )
    
    def insert_after_line(
        self,
        file_path: Union[str, Path],
        after_line: int,
        content: str
    ) -> FixResult:
        """
        Insert content after a specific line.
        
        Args:
            file_path: Path to the file
            after_line: Line number to insert after (1-based)
            content: Content to insert
        
        Returns:
            FixResult with operation details
        """
        path = self._resolve_path(file_path)
        
        if not path.exists():
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error=f"File not found: {file_path}"
            )
        
        try:
            file_content = path.read_text(encoding='utf-8')
            lines = file_content.splitlines(keepends=True)
            
            if after_line < 0 or after_line > len(lines):
                return FixResult(
                    success=False,
                    file_path=str(file_path),
                    edits_applied=0,
                    error=f"Invalid line number: {after_line} (file has {len(lines)} lines)"
                )
            
            if self.dry_run:
                return FixResult(
                    success=True,
                    file_path=str(file_path),
                    edits_applied=1,
                    warnings=["Dry run - no actual changes made"]
                )
            
            # Create backup
            backup = self._create_backup(path)
            
            # Insert content
            insert_lines = content.splitlines(keepends=True)
            if insert_lines and not insert_lines[-1].endswith('\n'):
                insert_lines[-1] += '\n'
            
            lines[after_line:after_line] = insert_lines
            new_content = ''.join(lines)
            
            # Write the file
            path.write_text(new_content, encoding='utf-8')
            
            # Record edit
            edit = FileEdit(
                file_path=str(file_path),
                edit_type=EditType.INSERT_AFTER,
                start_line=after_line + 1,
                new_content=content
            )
            self._edit_history.append(edit)
            
            # Generate diff
            diff = self._generate_diff(file_content, new_content, str(file_path))
            
            self._logger.info(f"Inserted content after line {after_line} in: {file_path}")
            
            return FixResult(
                success=True,
                file_path=str(file_path),
                edits_applied=1,
                backup_path=backup.backup_path if backup else None,
                diff=diff
            )
        except Exception as e:
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error=f"Failed to insert content: {e}"
            )
    
    def insert_before_line(
        self,
        file_path: Union[str, Path],
        before_line: int,
        content: str
    ) -> FixResult:
        """
        Insert content before a specific line.
        
        Args:
            file_path: Path to the file
            before_line: Line number to insert before (1-based)
            content: Content to insert
        
        Returns:
            FixResult with operation details
        """
        path = self._resolve_path(file_path)
        
        if not path.exists():
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error=f"File not found: {file_path}"
            )
        
        try:
            file_content = path.read_text(encoding='utf-8')
            lines = file_content.splitlines(keepends=True)
            
            if before_line < 1 or before_line > len(lines) + 1:
                return FixResult(
                    success=False,
                    file_path=str(file_path),
                    edits_applied=0,
                    error=f"Invalid line number: {before_line} (file has {len(lines)} lines)"
                )
            
            if self.dry_run:
                return FixResult(
                    success=True,
                    file_path=str(file_path),
                    edits_applied=1,
                    warnings=["Dry run - no actual changes made"]
                )
            
            # Create backup
            backup = self._create_backup(path)
            
            # Insert content
            insert_lines = content.splitlines(keepends=True)
            if insert_lines and not insert_lines[-1].endswith('\n'):
                insert_lines[-1] += '\n'
            
            lines[before_line - 1:before_line - 1] = insert_lines
            new_content = ''.join(lines)
            
            # Write the file
            path.write_text(new_content, encoding='utf-8')
            
            # Record edit
            edit = FileEdit(
                file_path=str(file_path),
                edit_type=EditType.INSERT_BEFORE,
                start_line=before_line,
                new_content=content
            )
            self._edit_history.append(edit)
            
            # Generate diff
            diff = self._generate_diff(file_content, new_content, str(file_path))
            
            self._logger.info(f"Inserted content before line {before_line} in: {file_path}")
            
            return FixResult(
                success=True,
                file_path=str(file_path),
                edits_applied=1,
                backup_path=backup.backup_path if backup else None,
                diff=diff
            )
        except Exception as e:
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error=f"Failed to insert content: {e}"
            )
    
    def delete_lines(
        self,
        file_path: Union[str, Path],
        start_line: int,
        end_line: int
    ) -> FixResult:
        """
        Delete specific lines from a file.
        
        Args:
            file_path: Path to the file
            start_line: Start line number (1-based)
            end_line: End line number (1-based, inclusive)
        
        Returns:
            FixResult with operation details
        """
        path = self._resolve_path(file_path)
        
        if not path.exists():
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error=f"File not found: {file_path}"
            )
        
        try:
            content = path.read_text(encoding='utf-8')
            lines = content.splitlines(keepends=True)
            
            if start_line < 1 or end_line > len(lines) or start_line > end_line:
                return FixResult(
                    success=False,
                    file_path=str(file_path),
                    edits_applied=0,
                    error=f"Invalid line range: {start_line}-{end_line} (file has {len(lines)} lines)"
                )
            
            if self.dry_run:
                return FixResult(
                    success=True,
                    file_path=str(file_path),
                    edits_applied=1,
                    warnings=["Dry run - no actual changes made"]
                )
            
            # Create backup
            backup = self._create_backup(path)
            
            # Delete lines
            deleted_lines = lines[start_line - 1:end_line]
            del lines[start_line - 1:end_line]
            new_content = ''.join(lines)
            
            # Write the file
            path.write_text(new_content, encoding='utf-8')
            
            # Record edit
            edit = FileEdit(
                file_path=str(file_path),
                edit_type=EditType.DELETE_LINES,
                start_line=start_line,
                end_line=end_line,
                old_content=''.join(deleted_lines)
            )
            self._edit_history.append(edit)
            
            # Generate diff
            diff = self._generate_diff(content, new_content, str(file_path))
            
            self._logger.info(f"Deleted lines {start_line}-{end_line} from: {file_path}")
            
            return FixResult(
                success=True,
                file_path=str(file_path),
                edits_applied=1,
                backup_path=backup.backup_path if backup else None,
                diff=diff
            )
        except Exception as e:
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error=f"Failed to delete lines: {e}"
            )
    
    def append_to_file(
        self,
        file_path: Union[str, Path],
        content: str
    ) -> FixResult:
        """
        Append content to the end of a file.
        
        Args:
            file_path: Path to the file
            content: Content to append
        
        Returns:
            FixResult with operation details
        """
        path = self._resolve_path(file_path)
        
        if not path.exists():
            # If file doesn't exist, create it
            return self.write_file(file_path, content)
        
        try:
            file_content = path.read_text(encoding='utf-8')
            
            if self.dry_run:
                return FixResult(
                    success=True,
                    file_path=str(file_path),
                    edits_applied=1,
                    warnings=["Dry run - no actual changes made"]
                )
            
            # Create backup
            backup = self._create_backup(path)
            
            # Append content
            new_content = file_content
            if not new_content.endswith('\n') and new_content:
                new_content += '\n'
            new_content += content
            
            # Write the file
            path.write_text(new_content, encoding='utf-8')
            
            # Record edit
            edit = FileEdit(
                file_path=str(file_path),
                edit_type=EditType.APPEND,
                new_content=content
            )
            self._edit_history.append(edit)
            
            # Generate diff
            diff = self._generate_diff(file_content, new_content, str(file_path))
            
            self._logger.info(f"Appended content to: {file_path}")
            
            return FixResult(
                success=True,
                file_path=str(file_path),
                edits_applied=1,
                backup_path=backup.backup_path if backup else None,
                diff=diff
            )
        except Exception as e:
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error=f"Failed to append content: {e}"
            )
    
    # =========================================================================
    # SEARCH OPERATIONS
    # =========================================================================
    
    def search_in_file(
        self,
        file_path: Union[str, Path],
        pattern: str,
        is_regex: bool = False,
        context_lines: int = 2
    ) -> Result[List[Dict[str, Any]]]:
        """
        Search for a pattern in a file.
        
        Args:
            file_path: Path to the file
            pattern: Pattern to search for
            is_regex: Whether the pattern is a regex
            context_lines: Number of context lines to include
        
        Returns:
            Result containing list of matches with context
        """
        path = self._resolve_path(file_path)
        
        if not path.exists():
            return Result.error(FileFixerException(f"File not found: {file_path}"))
        
        try:
            content = path.read_text(encoding='utf-8')
            lines = content.splitlines()
            
            matches = []
            
            for i, line in enumerate(lines):
                if is_regex:
                    if re.search(pattern, line):
                        start = max(0, i - context_lines)
                        end = min(len(lines), i + context_lines + 1)
                        matches.append({
                            "line_number": i + 1,
                            "line_content": line,
                            "context_before": lines[start:i],
                            "context_after": lines[i + 1:end]
                        })
                else:
                    if pattern in line:
                        start = max(0, i - context_lines)
                        end = min(len(lines), i + context_lines + 1)
                        matches.append({
                            "line_number": i + 1,
                            "line_content": line,
                            "context_before": lines[start:i],
                            "context_after": lines[i + 1:end]
                        })
            
            return Result.success(matches)
        except Exception as e:
            return Result.error(FileFixerException(f"Search failed: {e}"))
    
    def search_in_project(
        self,
        pattern: str,
        file_pattern: str = "*",
        is_regex: bool = False,
        max_results: int = 100
    ) -> Result[List[Dict[str, Any]]]:
        """
        Search for a pattern across all files in the project.
        
        Args:
            pattern: Pattern to search for
            file_pattern: Glob pattern for files to search
            is_regex: Whether the pattern is a regex
            max_results: Maximum number of results to return
        
        Returns:
            Result containing list of matches
        """
        matches = []
        
        try:
            for path in self.project_root.rglob(file_pattern):
                if path.is_file() and self._is_within_project(path):
                    result = self.search_in_file(path, pattern, is_regex, context_lines=1)
                    if result.is_success:
                        for match in result.value:
                            match["file_path"] = str(path.relative_to(self.project_root))
                            matches.append(match)
                            
                            if len(matches) >= max_results:
                                return Result.success(matches)
            
            return Result.success(matches)
        except Exception as e:
            return Result.error(FileFixerException(f"Search failed: {e}"))
    
    # =========================================================================
    # UTILITY OPERATIONS
    # =========================================================================
    
    def _generate_diff(
        self,
        old_content: str,
        new_content: str,
        file_path: str
    ) -> str:
        """Generate a unified diff between old and new content"""
        old_lines = old_content.splitlines(keepends=True)
        new_lines = new_content.splitlines(keepends=True)
        
        diff = difflib.unified_diff(
            old_lines,
            new_lines,
            fromfile=f"a/{file_path}",
            tofile=f"b/{file_path}",
            lineterm=''
        )
        
        return ''.join(diff)
    
    def restore_backup(
        self,
        file_path: Union[str, Path],
        backup_index: int = -1
    ) -> FixResult:
        """
        Restore a file from a backup.
        
        Args:
            file_path: Path to the file to restore
            backup_index: Index of backup to restore (-1 = most recent)
        
        Returns:
            FixResult with operation details
        """
        path = self._resolve_path(file_path)
        path_key = str(path)
        
        if path_key not in self._backups or not self._backups[path_key]:
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error="No backups available for this file"
            )
        
        backups = self._backups[path_key]
        if backup_index < -len(backups) or backup_index >= len(backups):
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error=f"Invalid backup index: {backup_index}"
            )
        
        backup = backups[backup_index]
        
        try:
            backup_path = Path(backup.backup_path)
            if not backup_path.exists():
                return FixResult(
                    success=False,
                    file_path=str(file_path),
                    edits_applied=0,
                    error=f"Backup file not found: {backup.backup_path}"
                )
            
            # Restore the file
            content = backup_path.read_text(encoding='utf-8')
            path.write_text(content, encoding='utf-8')
            
            self._logger.info(f"Restored {file_path} from backup: {backup.backup_path}")
            
            return FixResult(
                success=True,
                file_path=str(file_path),
                edits_applied=1,
                backup_path=backup.backup_path
            )
        except Exception as e:
            return FixResult(
                success=False,
                file_path=str(file_path),
                edits_applied=0,
                error=f"Failed to restore backup: {e}"
            )
    
    def get_edit_history(self) -> List[FileEdit]:
        """Get the history of all edits made"""
        return self._edit_history.copy()
    
    def get_backups(self, file_path: Optional[Union[str, Path]] = None) -> List[FileBackup]:
        """
        Get backups for a file or all backups.
        
        Args:
            file_path: Optional specific file to get backups for
        
        Returns:
            List of FileBackup objects
        """
        if file_path:
            path = self._resolve_path(file_path)
            return self._backups.get(str(path), [])
        
        all_backups = []
        for backups in self._backups.values():
            all_backups.extend(backups)
        return all_backups
    
    def apply_fix_plan(
        self,
        fix_plan: Dict[str, Any]
    ) -> List[FixResult]:
        """
        Apply a structured fix plan.
        
        The fix plan should have the following structure:
        {
            "files": [
                {
                    "path": "src/file.ts",
                    "edits": [
                        {
                            "type": "replace",
                            "old": "old content",
                            "new": "new content"
                        },
                        {
                            "type": "insert_after_line",
                            "line": 10,
                            "content": "new line"
                        }
                    ]
                }
            ]
        }
        
        Args:
            fix_plan: Structured fix plan
        
        Returns:
            List of FixResult objects for each edit
        """
        results = []
        
        for file_fix in fix_plan.get("files", []):
            file_path = file_fix.get("path")
            if not file_path:
                results.append(FixResult(
                    success=False,
                    file_path="unknown",
                    edits_applied=0,
                    error="Missing file path in fix plan"
                ))
                continue
            
            for edit in file_fix.get("edits", []):
                edit_type = edit.get("type", "replace")
                
                if edit_type == "replace":
                    result = self.edit_file(
                        file_path=file_path,
                        old_content=edit.get("old", ""),
                        new_content=edit.get("new", "")
                    )
                elif edit_type == "insert_after_line":
                    result = self.insert_after_line(
                        file_path=file_path,
                        after_line=edit.get("line", 0),
                        content=edit.get("content", "")
                    )
                elif edit_type == "insert_before_line":
                    result = self.insert_before_line(
                        file_path=file_path,
                        before_line=edit.get("line", 1),
                        content=edit.get("content", "")
                    )
                elif edit_type == "delete_lines":
                    result = self.delete_lines(
                        file_path=file_path,
                        start_line=edit.get("start", 1),
                        end_line=edit.get("end", 1)
                    )
                elif edit_type == "replace_lines":
                    result = self.edit_lines(
                        file_path=file_path,
                        start_line=edit.get("start", 1),
                        end_line=edit.get("end", 1),
                        new_content=edit.get("content", "")
                    )
                elif edit_type == "append":
                    result = self.append_to_file(
                        file_path=file_path,
                        content=edit.get("content", "")
                    )
                elif edit_type == "write":
                    result = self.write_file(
                        file_path=file_path,
                        content=edit.get("content", "")
                    )
                else:
                    result = FixResult(
                        success=False,
                        file_path=file_path,
                        edits_applied=0,
                        error=f"Unknown edit type: {edit_type}"
                    )
                
                results.append(result)
        
        return results
    
    def create_fix_report(self, results: List[FixResult]) -> str:
        """
        Create a human-readable fix report.
        
        Args:
            results: List of FixResult objects
        
        Returns:
            Markdown formatted report
        """
        report = "# Fix Report\n\n"
        report += f"**Generated**: {datetime.now().isoformat()}\n"
        report += f"**Total Operations**: {len(results)}\n"
        report += f"**Successful**: {sum(1 for r in results if r.success)}\n"
        report += f"**Failed**: {sum(1 for r in results if not r.success)}\n\n"
        
        # Group by file
        by_file: Dict[str, List[FixResult]] = {}
        for result in results:
            if result.file_path not in by_file:
                by_file[result.file_path] = []
            by_file[result.file_path].append(result)
        
        for file_path, file_results in by_file.items():
            report += f"## {file_path}\n\n"
            
            for i, result in enumerate(file_results, 1):
                status = "SUCCESS" if result.success else "FAILED"
                report += f"### Edit #{i}: {status}\n\n"
                
                if result.error:
                    report += f"**Error**: {result.error}\n\n"
                
                if result.edits_applied:
                    report += f"**Edits Applied**: {result.edits_applied}\n\n"
                
                if result.backup_path:
                    report += f"**Backup**: {result.backup_path}\n\n"
                
                if result.warnings:
                    report += "**Warnings**:\n"
                    for warning in result.warnings:
                        report += f"- {warning}\n"
                    report += "\n"
                
                if result.diff:
                    report += "**Diff**:\n```diff\n"
                    report += result.diff
                    report += "\n```\n\n"
        
        return report


# Convenience function for quick access
def create_fixer(
    project_root: Union[str, Path],
    **kwargs
) -> FileFixer:
    """
    Create a FileFixer instance.
    
    Args:
        project_root: Root directory of the project
        **kwargs: Additional arguments for FileFixer
    
    Returns:
        FileFixer instance
    """
    return FileFixer(project_root, **kwargs)