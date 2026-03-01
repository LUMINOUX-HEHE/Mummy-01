"""
File Generation Tracker for MUMMY

Provides real-time, vibe-coding-style file generation display.
Shows each file being created one-by-one with:
- Live file tree building
- Code preview snippets
- Progress bars per phase
- Colorized output with Rich
- Streaming "typing" effect for file creation

This makes MUMMY's output look like modern AI coding platforms
(Cursor, Bolt, v0, etc.) where you see files being generated live.
"""

import time
import threading
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class FileStatus(Enum):
    """Status of a file being generated"""
    PENDING = "pending"
    GENERATING = "generating"
    WRITING = "writing"
    COMPLETE = "complete"
    ERROR = "error"


@dataclass
class GeneratedFile:
    """Represents a single file being generated"""
    path: str
    status: FileStatus = FileStatus.PENDING
    size_chars: int = 0
    size_lines: int = 0
    language: str = ""
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    preview_lines: List[str] = field(default_factory=list)
    error: Optional[str] = None

    @property
    def duration_ms(self) -> int:
        if self.started_at and self.completed_at:
            return int((self.completed_at - self.started_at) * 1000)
        return 0

    @property
    def extension(self) -> str:
        return Path(self.path).suffix


@dataclass
class PhaseProgress:
    """Tracks progress of a generation phase"""
    phase_name: str
    agent_type: str  # "frontend" or "backend"
    total_files_expected: int = 0
    files_completed: int = 0
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    status: str = "pending"


# Language detection from file extension
EXTENSION_LANGUAGES = {
    '.ts': 'TypeScript',
    '.tsx': 'TypeScript React',
    '.js': 'JavaScript',
    '.jsx': 'JavaScript React',
    '.css': 'CSS',
    '.scss': 'SCSS',
    '.less': 'LESS',
    '.json': 'JSON',
    '.yaml': 'YAML',
    '.yml': 'YAML',
    '.html': 'HTML',
    '.md': 'Markdown',
    '.py': 'Python',
    '.env': 'Environment',
    '.sql': 'SQL',
    '.graphql': 'GraphQL',
    '.prisma': 'Prisma',
    '.toml': 'TOML',
    '.xml': 'XML',
    '.svg': 'SVG',
}

# Icons for different file types
EXTENSION_ICONS = {
    '.ts': '📘',
    '.tsx': '⚛️',
    '.js': '📒',
    '.jsx': '⚛️',
    '.css': '🎨',
    '.scss': '🎨',
    '.less': '🎨',
    '.json': '📋',
    '.yaml': '⚙️',
    '.yml': '⚙️',
    '.html': '🌐',
    '.md': '📝',
    '.py': '🐍',
    '.env': '🔒',
    '.sql': '🗄️',
    '.graphql': '◈',
    '.prisma': '💎',
}


class FileGenerationTracker:
    """
    Real-time file generation tracker with rich terminal output.
    
    Provides vibe-coding-style live display of files being generated,
    similar to Cursor, Bolt, v0, and other AI coding platforms.
    
    Usage:
        tracker = FileGenerationTracker()
        tracker.start_phase("frontend", "Project Setup")
        tracker.file_started("frontend/package.json")
        tracker.file_completed("frontend/package.json", content, size=1234)
        tracker.end_phase("frontend", "Project Setup")
    """

    def __init__(
        self,
        use_rich: bool = True,
        show_preview: bool = True,
        preview_lines: int = 3,
        show_tree: bool = True,
        callback: Optional[Callable] = None
    ):
        self.use_rich = use_rich
        self.show_preview = show_preview
        self.preview_lines = preview_lines
        self.show_tree = show_tree
        self.callback = callback  # External callback for UI updates
        
        # State
        self.files: Dict[str, GeneratedFile] = {}
        self.phases: Dict[str, PhaseProgress] = {}
        self.current_phase: Optional[str] = None
        self.total_files_generated: int = 0
        self.total_chars_written: int = 0
        self.generation_start_time: Optional[float] = None
        
        # Thread safety
        self._lock = threading.Lock()
        
        # Rich console (lazy init)
        self._console = None
        
    @property
    def console(self):
        if self._console is None:
            try:
                from rich.console import Console
                self._console = Console(force_terminal=True, legacy_windows=False)
            except ImportError:
                self._console = None
        return self._console

    def start_generation(self, project_name: str = ""):
        """Called when overall generation starts"""
        self.generation_start_time = time.time()
        self._print_header(project_name)

    def end_generation(self):
        """Called when overall generation completes"""
        duration = time.time() - (self.generation_start_time or time.time())
        self._print_summary(duration)

    def start_phase(self, agent_type: str, phase_name: str):
        """Called when a new phase begins"""
        with self._lock:
            key = f"{agent_type}:{phase_name}"
            self.phases[key] = PhaseProgress(
                phase_name=phase_name,
                agent_type=agent_type,
                started_at=time.time(),
                status="running"
            )
            self.current_phase = key
        self._print_phase_start(agent_type, phase_name)

    def end_phase(self, agent_type: str, phase_name: str, files_count: int = 0):
        """Called when a phase completes"""
        with self._lock:
            key = f"{agent_type}:{phase_name}"
            if key in self.phases:
                self.phases[key].completed_at = time.time()
                self.phases[key].status = "complete"
                self.phases[key].files_completed = files_count
        self._print_phase_end(agent_type, phase_name, files_count)

    def file_started(self, file_path: str):
        """Called when a file starts being generated"""
        with self._lock:
            ext = Path(file_path).suffix
            self.files[file_path] = GeneratedFile(
                path=file_path,
                status=FileStatus.GENERATING,
                language=EXTENSION_LANGUAGES.get(ext, 'Text'),
                started_at=time.time()
            )
        self._print_file_start(file_path)

    def file_completed(
        self,
        file_path: str,
        content: str = "",
        size: int = 0
    ):
        """Called when a file has been written to disk"""
        with self._lock:
            if file_path not in self.files:
                ext = Path(file_path).suffix
                self.files[file_path] = GeneratedFile(
                    path=file_path,
                    language=EXTENSION_LANGUAGES.get(ext, 'Text'),
                    started_at=time.time()
                )
            
            gf = self.files[file_path]
            gf.status = FileStatus.COMPLETE
            gf.completed_at = time.time()
            gf.size_chars = size or len(content)
            gf.size_lines = content.count('\n') + 1 if content else 0
            
            # Store preview
            if content and self.show_preview:
                lines = content.strip().split('\n')
                gf.preview_lines = lines[:self.preview_lines]
            
            self.total_files_generated += 1
            self.total_chars_written += gf.size_chars
        
        self._print_file_complete(file_path, content)
        
        # External callback
        if self.callback:
            try:
                self.callback("file_complete", {
                    "path": file_path,
                    "size": size or len(content),
                    "lines": content.count('\n') + 1 if content else 0,
                    "total_files": self.total_files_generated
                })
            except Exception:
                pass

    def file_error(self, file_path: str, error: str):
        """Called when a file generation fails"""
        with self._lock:
            if file_path in self.files:
                self.files[file_path].status = FileStatus.ERROR
                self.files[file_path].error = error
        self._print_file_error(file_path, error)

    # ====================================================
    # Rich Terminal Output Methods
    # ====================================================

    def _print_header(self, project_name: str):
        """Print generation header"""
        if self.console:
            try:
                from rich.panel import Panel
                self.console.print()
                self.console.print(Panel.fit(
                    f"[bold cyan]MUMMY Code Generation[/bold cyan]\n"
                    f"[dim]Generating files one by one...[/dim]"
                    + (f"\n[bold]Project:[/bold] {project_name}" if project_name else ""),
                    border_style="cyan",
                    title="[bold white]>>> LIVE CODE GENERATION <<<[/bold white]"
                ))
                self.console.print()
            except ImportError:
                print(f"\n{'='*60}")
                print(f"  MUMMY Code Generation - {project_name}")
                print(f"  Generating files one by one...")
                print(f"{'='*60}\n")
        else:
            print(f"\n{'='*60}")
            print(f"  MUMMY Code Generation")
            print(f"{'='*60}\n")

    def _print_phase_start(self, agent_type: str, phase_name: str):
        """Print phase start with visual separator"""
        agent_color = "cyan" if agent_type == "frontend" else "green"
        agent_icon = "🎨" if agent_type == "frontend" else "⚙️"
        agent_label = agent_type.upper()
        
        if self.console:
            try:
                from rich.rule import Rule
                self.console.print()
                self.console.print(Rule(
                    f"[bold {agent_color}]{agent_icon} {agent_label} - {phase_name}[/bold {agent_color}]",
                    style=agent_color
                ))
                self.console.print(f"  [{agent_color}]Generating files...[/{agent_color}]")
                self.console.print()
            except ImportError:
                print(f"\n{'─'*60}")
                print(f"  {agent_icon} {agent_label} - {phase_name}")
                print(f"  Generating files...")
                print(f"{'─'*60}")
        else:
            print(f"\n{'─'*60}")
            print(f"  {agent_icon} {agent_label} - {phase_name}")
            print(f"{'─'*60}")

    def _print_phase_end(self, agent_type: str, phase_name: str, files_count: int):
        """Print phase completion"""
        agent_color = "cyan" if agent_type == "frontend" else "green"
        
        key = f"{agent_type}:{phase_name}"
        duration = ""
        if key in self.phases and self.phases[key].started_at:
            elapsed = time.time() - self.phases[key].started_at
            duration = f" in {elapsed:.1f}s"
        
        if self.console:
            self.console.print(
                f"  [{agent_color}]✓ {phase_name} complete:[/{agent_color}] "
                f"[bold]{files_count}[/bold] files generated{duration}"
            )
        else:
            print(f"  ✓ {phase_name} complete: {files_count} files generated{duration}")

    def _print_file_start(self, file_path: str):
        """Print file generation start - the 'typing' indicator"""
        ext = Path(file_path).suffix
        icon = EXTENSION_ICONS.get(ext, '📄')
        lang = EXTENSION_LANGUAGES.get(ext, '')
        lang_str = f" ({lang})" if lang else ""
        
        if self.console:
            self.console.print(
                f"  [dim]├─[/dim] {icon} [bold yellow]Creating[/bold yellow] "
                f"[white]{file_path}[/white][dim]{lang_str}[/dim] [dim]...[/dim]"
            )
        else:
            print(f"  ├─ {icon} Creating {file_path}{lang_str} ...")

    def _print_file_complete(self, file_path: str, content: str = ""):
        """Print file completion with optional code preview"""
        gf = self.files.get(file_path)
        if not gf:
            return
        
        ext = Path(file_path).suffix
        icon = EXTENSION_ICONS.get(ext, '📄')
        size_str = self._format_size(gf.size_chars)
        lines_str = f"{gf.size_lines} lines"
        duration_str = f" ({gf.duration_ms}ms)" if gf.duration_ms > 0 else ""
        
        if self.console:
            self.console.print(
                f"  [dim]│  [/dim] {icon} [bold green]✓ Written[/bold green] "
                f"[white]{file_path}[/white] "
                f"[dim]({size_str}, {lines_str}{duration_str})[/dim]"
            )
            
            # Show code preview
            if self.show_preview and content and gf.preview_lines:
                self._print_code_preview(file_path, gf.preview_lines, ext)
        else:
            print(f"  │   {icon} ✓ Written {file_path} ({size_str}, {lines_str}{duration_str})")

    def _print_code_preview(self, file_path: str, preview_lines: List[str], ext: str):
        """Print a small code preview snippet"""
        if not self.console or not preview_lines:
            return
        
        try:
            from rich.syntax import Syntax
            from rich.padding import Padding
            
            # Map extension to lexer
            lexer_map = {
                '.ts': 'typescript', '.tsx': 'tsx', '.js': 'javascript',
                '.jsx': 'jsx', '.css': 'css', '.scss': 'scss',
                '.json': 'json', '.yaml': 'yaml', '.yml': 'yaml',
                '.html': 'html', '.md': 'markdown', '.py': 'python',
                '.sql': 'sql', '.graphql': 'graphql', '.env': 'bash',
            }
            lexer = lexer_map.get(ext, 'text')
            
            code = '\n'.join(preview_lines)
            syntax = Syntax(
                code, lexer,
                theme="monokai",
                line_numbers=False,
                padding=(0, 2)
            )
            self.console.print(Padding(syntax, (0, 0, 0, 7)))
        except (ImportError, Exception):
            # Fallback: plain text preview
            for line in preview_lines[:3]:
                self.console.print(f"  [dim]│     {line[:80]}[/dim]")

    def _print_file_error(self, file_path: str, error: str):
        """Print file generation error"""
        if self.console:
            self.console.print(
                f"  [dim]│  [/dim] [bold red]✗ Error[/bold red] "
                f"[white]{file_path}[/white]: [red]{error}[/red]"
            )
        else:
            print(f"  │   ✗ Error {file_path}: {error}")

    def _print_summary(self, duration: float):
        """Print generation summary"""
        if self.console:
            try:
                from rich.panel import Panel
                from rich.table import Table
                
                # Build file tree
                tree_str = self._build_file_tree()
                
                size_str = self._format_size(self.total_chars_written)
                
                summary_text = (
                    f"[bold green]Generation Complete![/bold green]\n\n"
                    f"[bold]Files Generated:[/bold] {self.total_files_generated}\n"
                    f"[bold]Total Size:[/bold] {size_str}\n"
                    f"[bold]Duration:[/bold] {duration:.1f}s\n"
                    f"[bold]Phases:[/bold] {len([p for p in self.phases.values() if p.status == 'complete'])}"
                )
                
                if tree_str:
                    summary_text += f"\n\n[bold]File Tree:[/bold]\n{tree_str}"
                
                self.console.print()
                self.console.print(Panel(
                    summary_text,
                    border_style="green",
                    title="[bold white]Generation Summary[/bold white]"
                ))
            except ImportError:
                self._print_summary_plain(duration)
        else:
            self._print_summary_plain(duration)

    def _print_summary_plain(self, duration: float):
        """Plain text summary fallback"""
        print(f"\n{'='*60}")
        print(f"  Generation Complete!")
        print(f"  Files: {self.total_files_generated}")
        print(f"  Size: {self._format_size(self.total_chars_written)}")
        print(f"  Duration: {duration:.1f}s")
        print(f"{'='*60}\n")

    def _build_file_tree(self) -> str:
        """Build a visual file tree from generated files"""
        if not self.files:
            return ""
        
        # Organize files by directory
        tree: Dict[str, list] = {}
        for file_path in sorted(self.files.keys()):
            # Normalize to forward slashes for clean display
            normalized = file_path.replace('\\', '/')
            parts = normalized.split('/')
            if len(parts) > 1:
                directory = '/'.join(parts[:-1])
            else:
                directory = "."
            
            filename = parts[-1]
            if directory not in tree:
                tree[directory] = []
            tree[directory].append(filename)
        
        # Build tree string
        lines = []
        sorted_dirs = sorted(tree.keys())
        for i, directory in enumerate(sorted_dirs):
            is_last_dir = (i == len(sorted_dirs) - 1)
            dir_prefix = "└── " if is_last_dir else "├── "
            lines.append(f"{dir_prefix}[bold]{directory}/[/bold]")
            
            files = tree[directory]
            for j, filename in enumerate(files):
                is_last_file = (j == len(files) - 1)
                child_prefix = "    " if is_last_dir else "│   "
                file_prefix = "└── " if is_last_file else "├── "
                ext = Path(filename).suffix
                icon = EXTENSION_ICONS.get(ext, '📄')
                lines.append(f"{child_prefix}{file_prefix}{icon} {filename}")
        
        return '\n'.join(lines)

    @staticmethod
    def _format_size(chars: int) -> str:
        """Format character count as human-readable size"""
        if chars < 1024:
            return f"{chars} chars"
        elif chars < 1024 * 1024:
            return f"{chars / 1024:.1f} KB"
        else:
            return f"{chars / (1024 * 1024):.1f} MB"

    def get_stats(self) -> Dict[str, Any]:
        """Get current generation statistics"""
        return {
            "total_files": self.total_files_generated,
            "total_chars": self.total_chars_written,
            "phases_completed": len([p for p in self.phases.values() if p.status == 'complete']),
            "files_by_status": {
                status.value: len([f for f in self.files.values() if f.status == status])
                for status in FileStatus
            },
            "generation_time": time.time() - (self.generation_start_time or time.time())
        }


# ====================================================
# Global tracker instance (singleton for CLI access)
# ====================================================
_global_tracker: Optional[FileGenerationTracker] = None


def get_tracker(
    use_rich: bool = True,
    show_preview: bool = True,
    preview_lines: int = 3,
    callback: Optional[Callable] = None
) -> FileGenerationTracker:
    """Get or create the global file generation tracker"""
    global _global_tracker
    if _global_tracker is None:
        _global_tracker = FileGenerationTracker(
            use_rich=use_rich,
            show_preview=show_preview,
            preview_lines=preview_lines,
            callback=callback
        )
    return _global_tracker


def reset_tracker():
    """Reset the global tracker"""
    global _global_tracker
    _global_tracker = None
