"""
Frontend Phases Module for MUMMY Workflow

Contains all frontend generation phase logic including:
- Multi-phase frontend generation
- Incremental frontend generation
- Frontend validation and recovery
- Tech stack detection for frontend

Extracted from workflow_manager.py for single responsibility principle.
"""

import concurrent.futures
import hashlib
import json
import re
import threading
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

from .state_machine import (
    FrontendPhase,
    FRONTEND_PHASES_CONFIG,
    WorkflowException,
)
from .agent_operating_contract import (
    build_agent_operating_contract,
    build_workspace_snapshot,
)
from .phase_execution_brief import build_frontend_execution_brief
from .phase_dossier import write_phase_dossier
from .phase_todo_batches import build_frontend_phase_todo_batches
from .phase_iteration import (
    build_iteration_feedback,
    evaluate_todo_progress,
    format_todo_targets,
    inspect_todo_targets,
    rebuild_todo_batch_payload,
)
from .repo_intelligence import build_repo_intelligence, inspect_repository_files


_MARKETING_PATTERNS = [
    r"\blanding page\b",
    r"\bmarketing site\b",
    r"\bportfolio\b",
    r"\bbrochure\b",
    r"\bagency site\b",
    r"\bpersonal website\b",
    r"\bshowcase\b",
]

_PRODUCT_PATTERNS = [
    r"\bdashboard\b",
    r"\bworkspace\b",
    r"\bportal\b",
    r"\badmin panel\b",
    r"\bkanban\b",
    r"\bsaas\b",
    r"\banalytics\b",
    r"\bsettings\b",
]

_PAGE_PATTERNS = [
    r"\bpage\b",
    r"\bpages\b",
    r"\bwebsite\b",
    r"\bsite\b",
    r"\bscreen\b",
    r"\bscreens\b",
    r"\broute\b",
    r"\broutes\b",
    r"\bhome\b",
]

_COMPONENT_ONLY_PATTERNS = [
    r"\bcomponent library\b",
    r"\bui kit\b",
    r"\bdesign system\b",
]

_LAYOUT_PATTERNS = [
    r"\blayout\b",
    r"\bnavigation\b",
    r"\bnavbar\b",
    r"\bheader\b",
    r"\bfooter\b",
    r"\bsidebar\b",
]

_AUTH_PATTERNS = [
    r"\bauth(?:entication)?\b",
    r"\blogin\b",
    r"\bsign[ -]?in\b",
    r"\bregister\b",
    r"\bsign[ -]?up\b",
    r"\boauth\b",
    r"\bsso\b",
    r"\bforgot password\b",
    r"\breset password\b",
    r"\baccount\b",
    r"\buser profile\b",
    r"\bprotected route\b",
    r"\bsession\b",
]

_MARKETING_PAGE_HINTS = {
    "About": [r"\babout\b"],
    "Projects": [r"\bprojects?\b", r"\bwork\b", r"\bcase stud(?:y|ies)\b"],
    "Services": [r"\bservices?\b"],
    "Testimonials": [r"\btestimonials?\b", r"\breviews?\b"],
    "Pricing": [r"\bpricing\b"],
    "Contact": [r"\bcontact\b"],
    "Blog": [r"\bblog\b"],
    "FAQ": [r"\bfaq\b"],
}


def _matches_any(text: str, patterns: List[str]) -> bool:
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in patterns)


def infer_frontend_requirements(
    project_plan: str,
    architecture: str = "",
    design: str = "",
    is_multipage: bool = False,
    needs_backend: bool = False,
) -> Dict[str, Any]:
    """Infer which frontend phases and page classes are actually required."""
    combined_text = "\n".join(part for part in [project_plan, architecture, design] if part)
    normalized = combined_text.lower()

    component_only = _matches_any(normalized, _COMPONENT_ONLY_PATTERNS) and not _matches_any(
        normalized,
        _PAGE_PATTERNS + _MARKETING_PATTERNS + _PRODUCT_PATTERNS,
    )
    is_marketing = _matches_any(normalized, _MARKETING_PATTERNS) and not _matches_any(
        normalized,
        _PRODUCT_PATTERNS,
    )
    needs_auth_pages = _matches_any(normalized, _AUTH_PATTERNS)

    requested_auth_pages: List[str] = []
    if re.search(r"\blogin\b|\bsign[ -]?in\b", normalized, re.IGNORECASE):
        requested_auth_pages.append("Login")
    if re.search(r"\bregister\b|\bsign[ -]?up\b", normalized, re.IGNORECASE):
        requested_auth_pages.append("Register")
    if re.search(r"\bforgot password\b|\breset password\b", normalized, re.IGNORECASE):
        requested_auth_pages.append("ForgotPassword")
    if re.search(r"\bprofile\b|\buser profile\b|\baccount\b", normalized, re.IGNORECASE):
        requested_auth_pages.append("Profile")
    if needs_auth_pages and not requested_auth_pages:
        requested_auth_pages = ["Login", "Register", "Profile", "ForgotPassword"]

    needs_pages_core = not component_only
    needs_layout = needs_pages_core or _matches_any(normalized, _LAYOUT_PATTERNS)
    needs_ui_components = needs_pages_core or component_only or _matches_any(normalized, [r"\bcomponent\b", r"\bui\b"])

    marketing_pages: List[str] = []
    for page_name, patterns in _MARKETING_PAGE_HINTS.items():
        if _matches_any(normalized, patterns):
            marketing_pages.append(page_name)

    if is_marketing and not is_multipage:
        requested_core_pages = ["LandingPage"]
        page_mode = "single_landing"
    elif is_marketing and is_multipage:
        requested_core_pages = marketing_pages or ["Home", "About", "Projects", "Contact"]
        page_mode = "marketing_multi_page"
    elif _matches_any(normalized, _PRODUCT_PATTERNS):
        requested_core_pages = ["Home"]
        if re.search(r"\bdashboard\b|\banalytics\b|\bworkspace\b|\bportal\b", normalized, re.IGNORECASE):
            requested_core_pages.append("Dashboard")
        if re.search(r"\bsettings\b", normalized, re.IGNORECASE):
            requested_core_pages.append("Settings")
        if "NotFound" not in requested_core_pages:
            requested_core_pages.append("NotFound")
        page_mode = "product_app"
    elif is_multipage:
        requested_core_pages = marketing_pages or ["Home", "About", "Contact"]
        page_mode = "generic_multi_page"
    else:
        requested_core_pages = ["Home", "NotFound"]
        page_mode = "generic_single_page"

    return {
        "needs_backend": needs_backend,
        "needs_ui_components": needs_ui_components,
        "needs_layout": needs_layout,
        "needs_pages_core": needs_pages_core,
        "needs_auth_pages": needs_auth_pages,
        "requested_core_pages": requested_core_pages,
        "requested_auth_pages": requested_auth_pages,
        "page_mode": page_mode,
        "is_marketing_experience": is_marketing,
    }


def determine_frontend_phase_names(requirements: Dict[str, Any]) -> List[str]:
    """Return the minimal frontend phase list for the inferred requirements."""
    phase_names = [
        FrontendPhase.PROJECT_SETUP.value,
        FrontendPhase.ARCHITECTURE.value,
    ]
    if requirements.get("needs_ui_components", True):
        phase_names.append(FrontendPhase.UI_COMPONENTS.value)
    if requirements.get("needs_layout", True):
        phase_names.append(FrontendPhase.LAYOUT.value)
    if requirements.get("needs_pages_core", True):
        phase_names.append(FrontendPhase.PAGES_CORE.value)
    if requirements.get("needs_auth_pages", False):
        phase_names.append(FrontendPhase.PAGES_AUTH.value)
    phase_names.append(FrontendPhase.STYLING_INTEGRATION.value)
    return phase_names


def build_pages_core_scope_text(requirements: Dict[str, Any]) -> str:
    """Build a focused page-generation brief for the core pages phase."""
    requested_core_pages = requirements.get("requested_core_pages", ["Home", "NotFound"])
    page_mode = requirements.get("page_mode", "generic_single_page")

    if page_mode == "single_landing":
        return (
            "Generate a single standout landing page or portfolio page as the primary surface. "
            "Do not invent dashboard, settings, admin, login, register, or profile pages unless the prompt explicitly requests them. "
            "You may include a minimal fallback route only if the routing setup requires it."
        )

    if page_mode == "marketing_multi_page":
        pages = ", ".join(requested_core_pages)
        return (
            f"Generate only the requested marketing pages: {pages}. "
            "Do not invent dashboard, settings, admin, or auth pages."
        )

    pages = ", ".join(requested_core_pages)
    return f"Generate the requested core pages only: {pages}."


def build_pages_auth_scope_text(requirements: Dict[str, Any]) -> str:
    """Build a focused auth-generation brief for the auth pages phase."""
    requested_auth_pages = requirements.get("requested_auth_pages", ["Login", "Register", "Profile", "ForgotPassword"])
    pages = ", ".join(requested_auth_pages)
    return (
        f"Generate only the explicitly requested authentication pages: {pages}. "
        "Do not add extra auth screens that were not requested."
    )


class FrontendPhaseExecutor:
    """
    Handles execution of frontend generation phases.
    
    This class encapsulates all logic for multi-phase frontend generation,
    including phase execution, validation, and recovery.
    
    Now features vibe-coding-style file-by-file generation display,
    showing each file being created in real-time like modern AI coding platforms.
    """
    _CONTRACT_ARTIFACT_PATHS = (
        "planning/APPSPEC.json",
        "planning/COMPILER_PLAN.json",
        "testing/CERTIFICATION_RUNTIME_PLAN.json",
        "planning/LLM_RESTRICTIONS.json",
        "planning/GENERATION_CONTRACT.json",
        "planning/TEMPLATE_SCOPE_POLICY.json",
        "planning/DOMAIN_FEATURE_MANIFEST.json",
        "contracts/OPENAPI.json",
        "contracts/GRAPHQL_SCHEMA.graphql",
        "contracts/PERMISSION_MATRIX.json",
        "contracts/ENTITY_RELATIONSHIPS.json",
        "contracts/EVENT_CATALOG.json",
        "contracts/STORAGE_INTEGRATIONS.json",
    )
    _PROMPT_CACHE: Dict[str, str] = {}
    _PROMPT_CACHE_LOCK = threading.Lock()
    
    def __init__(
        self,
        project_root: Path,
        artifact_manager,
        ai_interface,
        skills_manager,
        config: Dict[str, Any],
        timeout_per_phase: int = 600,
        frontend_subdir: str = "frontend",
        generation_tracker=None
    ):
        self.project_root = project_root
        self.frontend_subdir = frontend_subdir
        self.artifact_manager = artifact_manager
        self.ai_interface = ai_interface
        self.skills_manager = skills_manager
        self.config = config
        self.timeout_per_phase = timeout_per_phase
        self.all_materialized_files: set = set()
        self._agents_dir = Path(__file__).parent.parent / "agents"
        self._contract_context_cache_key: Optional[str] = None
        self._contract_context_cache_value = ""
        
        # File generation tracker for vibe-coding-style live output
        self.tracker = generation_tracker
        if self.tracker is None:
            try:
                from ..core.file_generation_tracker import get_tracker
                self.tracker = get_tracker()
            except Exception:
                self.tracker = None
    
    def _tracked_write(self, file_path: Path, content: str, relative_path: str = None):
        """Write a file to disk with live tracker integration.
        
        Args:
            file_path: Absolute Path to write to
            content: File content
            relative_path: Relative path for display (auto-derived if not provided)
        """
        if relative_path is None:
            try:
                relative_path = str(file_path.relative_to(self.project_root))
            except ValueError:
                relative_path = str(file_path)
        # Normalize to forward slash for display
        display_path = relative_path.replace('\\', '/')
        
        # Signal file creation started
        if self.tracker:
            try:
                self.tracker.file_started(display_path)
            except Exception:
                pass
        
        # Write file with error handling and verification
        write_error = None
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(content, encoding='utf-8')
            
            # VERIFICATION: Confirm file was actually written to disk
            if not file_path.exists():
                write_error = f"File write reported success but file does not exist at {file_path}"
        except Exception as e:
            write_error = str(e)
        
        if write_error:
            print(f"[FRONTEND] ⚠️ Failed to write {display_path}: {write_error}")
            if self.tracker:
                try:
                    self.tracker.file_error(display_path, write_error)
                except Exception:
                    pass
            # DO NOT add to materialized_files if write failed!
            return
        
        # Signal file creation completed
        if self.tracker:
            try:
                self.tracker.file_completed(display_path, content, size=len(content))
            except Exception:
                pass
        
        # Track in materialized files set
        self.all_materialized_files.add(relative_path)

    def _build_contract_context_cache_key(self) -> Optional[str]:
        """Build a stable fingerprint for contract artifacts to avoid re-reading unchanged files."""
        artifacts_root = getattr(self.artifact_manager, "artifacts_path", None)
        if not artifacts_root:
            return None

        fingerprint_parts: List[str] = []
        for artifact_path in self._CONTRACT_ARTIFACT_PATHS:
            artifact_file = Path(artifacts_root) / artifact_path
            if artifact_file.exists():
                stat = artifact_file.stat()
                fingerprint_parts.append(
                    f"{artifact_path}:{stat.st_mtime_ns}:{stat.st_size}"
                )
            else:
                fingerprint_parts.append(f"{artifact_path}:missing")
        return hashlib.sha256("|".join(fingerprint_parts).encode("utf-8")).hexdigest()

    def _load_prompt_template(self, prompt_filename: str, fallback_prompt: str) -> str:
        """Load prompt templates once per process to reduce per-phase disk I/O."""
        prompt_path = self._agents_dir / prompt_filename
        cache_key = str(prompt_path.resolve())

        with self._PROMPT_CACHE_LOCK:
            cached_prompt = self._PROMPT_CACHE.get(cache_key)
        if cached_prompt is not None:
            return cached_prompt

        if prompt_path.exists():
            prompt_text = prompt_path.read_text(encoding='utf-8')
        else:
            prompt_text = fallback_prompt

        with self._PROMPT_CACHE_LOCK:
            self._PROMPT_CACHE[cache_key] = prompt_text
        return prompt_text

    def _read_project_files(self, relative_paths: List[str]) -> Dict[str, str]:
        """Read project files concurrently for retry prompts and inter-phase handoff."""
        unique_paths = list(dict.fromkeys(relative_paths))
        if not unique_paths:
            return {}

        def _read_one(relative_path: str) -> Optional[tuple[str, str]]:
            try:
                full_path = self.project_root / relative_path
                if not full_path.exists():
                    return None
                return relative_path, full_path.read_text(encoding='utf-8')
            except Exception:
                return None

        max_workers = min(8, len(unique_paths))
        if max_workers <= 1:
            loaded = (_read_one(path) for path in unique_paths)
        else:
            with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
                loaded = executor.map(_read_one, unique_paths)

        results: Dict[str, str] = {}
        for item in loaded:
            if item is not None:
                rel_path, content = item
                results[rel_path] = content
        return results

    def _build_contract_context(self) -> str:
        """Load contract-first planning artifacts for frontend generation phases."""
        cache_key = self._build_contract_context_cache_key()
        if (
            cache_key is not None
            and cache_key == self._contract_context_cache_key
        ):
            return self._contract_context_cache_value

        sections: List[str] = []
        for artifact_path in self._CONTRACT_ARTIFACT_PATHS:
            if not self.artifact_manager.artifact_exists(artifact_path):
                continue
            try:
                content = self.artifact_manager.read_artifact(artifact_path)
            except Exception:
                continue
            sections.append(f"=== {artifact_path} ===\n{content[:2500]}")
        if not sections:
            self._contract_context_cache_key = cache_key
            self._contract_context_cache_value = ""
            return ""

        contract_context = (
            "=== CONTRACT-FIRST ARTIFACTS (AUTHORITATIVE) ===\n"
            "Build UI routes, clients, and screens from these artifacts rather than prose.\n"
            "Do not invent critical-path UX behavior outside APPSPEC, compiler, and LLM restriction artifacts.\n\n"
            + "\n\n".join(sections)
            + "\n\n"
        )
        self._contract_context_cache_key = cache_key
        self._contract_context_cache_value = contract_context
        return contract_context
    
    def _stream_phase_with_extraction(
        self,
        system_prompt: str,
        user_message: str,
        agent_config: Dict[str, Any],
        phase_config: Dict[str, Any],
        phase_name: str
    ) -> str:
        """
        Stream AI response and extract files in REAL-TIME.
        
        Files appear one-by-one in the terminal as the AI generates them,
        instead of showing nothing for minutes. Falls back to non-streaming
        chunked call if streaming fails.
        """
        try:
            from ..core.streaming_file_extractor import StreamingFileExtractor
        except ImportError:
            from mummy.core.streaming_file_extractor import StreamingFileExtractor

        extractor = StreamingFileExtractor(
            project_root=self.project_root,
            tracker=self.tracker,
            frontend_subdir=self.frontend_subdir,
            is_frontend_phase=True,
            phase_name=phase_name,
        )

        effective_temperature = agent_config.get('temperature', phase_config['temperature'])
        model = agent_config.get('model', 'claude-sonnet-4-20250514')
        provider = agent_config.get('provider', 'anthropic')

        try:
            print(f"[FRONTEND] ⚡ Starting real-time streaming for {phase_name}...")
            print(f"[FRONTEND]   Waiting for AI to start generating...")
            stream = self.ai_interface.call_model_streaming(
                system_prompt=system_prompt,
                user_message=user_message,
                model=model,
                provider=provider,
                max_tokens=phase_config['max_tokens'],
                temperature=effective_temperature,
                agent_name=f"frontend_{phase_name}",
            )

            first_chunk = True
            for chunk in stream:
                if first_chunk and chunk:
                    print(f"[FRONTEND]   ✓ First chunk received! Streaming in progress...")
                    first_chunk = False
                extractor.feed(chunk)

            content = extractor.finalize()

            for fpath in extractor.materialized_files:
                self.all_materialized_files.add(fpath)

            if extractor.files_count > 0:
                print(f"[FRONTEND] Streaming extracted {extractor.files_count} files for phase {phase_name} in {extractor.elapsed:.1f}s")

            # Comprehensive retry logic — detect all failure modes
            import re as re
            content_stripped = content.strip()
            content_no_think = re.sub(r'<think>[\s\S]*?</think>\s*', '', content_stripped)
            has_any_code_blocks = bool(re.search(r'```[\w+-]*\n', content_no_think))
            
            # Detect READ_FILE-only responses (model confused protocol)
            has_read_file_ops = bool(re.search(r'OPERATION:\s*READ_FILE', content_no_think))
            has_write_file_ops = bool(re.search(r'OPERATION:\s*WRITE_FILE', content_no_think))
            has_file_markers = bool(re.search(r'(?://|#|--|/\*|<!--)\s*File:\s*\S+', content_no_think))
            is_read_file_only = has_read_file_ops and not has_write_file_ops and not has_file_markers
            
            # Collect READ_FILE paths for context injection
            read_file_paths = []
            if has_read_file_ops:
                read_file_paths = re.findall(
                    r'OPERATION:\s*READ_FILE\s+FILE:\s*([a-zA-Z0-9_\-./\\]+\.\w+)',
                    content_no_think
                )
            if not read_file_paths and hasattr(extractor, 'read_file_requests') and extractor.read_file_requests:
                read_file_paths = extractor.read_file_requests
            
            should_retry = False
            retry_reason = ""
            extra_context = ""
            if is_read_file_only and extractor.files_count == 0:
                should_retry = True
                retry_reason = f"model output only READ_FILE operations ({len(read_file_paths)} files) instead of generating code"
                if read_file_paths:
                    file_contents = []
                    for rf_path, fc in self._read_project_files(read_file_paths).items():
                        file_contents.append(f"--- {rf_path} ---\n{fc}")
                    if file_contents:
                        extra_context = "\n\nHere are the files you requested:\n\n" + "\n\n".join(file_contents) + "\n\n"
                        print(f"[FRONTEND] Injecting {len(file_contents)} requested file contents into retry prompt")
            elif len(content_no_think) < 200 and extractor.files_count == 0:
                should_retry = True
                retry_reason = f"only {len(content_no_think)} useful chars"
            elif len(content_no_think) > 0 and not has_any_code_blocks and extractor.files_count == 0:
                should_retry = True
                retry_reason = f"{len(content_no_think)} chars but NO code blocks"
            elif has_any_code_blocks and extractor.files_count == 0 and not has_file_markers and not has_write_file_ops:
                should_retry = True
                retry_reason = f"{len(content_no_think)} chars with code blocks but NO file markers"
            
            if should_retry:
                print(f"[FRONTEND] ⚠ Streaming produced 0 files — {retry_reason}")
                print(f"[FRONTEND] ⚠ Retrying with stronger code-only prompt...")
                
                retry_system = (
                    "🚨 CRITICAL: You MUST output ONLY code files. NO conversation, NO explanations, NO <think> blocks.\n"
                    "🚨 DO NOT use OPERATION: READ_FILE. You CANNOT read files. You must GENERATE all code yourself.\n"
                    "START your response IMMEDIATELY with a code block.\n"
                    "EVERY file MUST have a // File: marker on the FIRST LINE inside the code block.\n"
                    "Use this EXACT format for EVERY file:\n\n"
                    "```typescript\n// File: frontend/src/path/to/file.tsx\nimport ... // actual code here\n```\n\n"
                    "IMPORTANT: Each separate file MUST be its own code block with its own // File: marker.\n"
                    + system_prompt
                )
                retry_user_msg = (
                    "RESPOND WITH CODE FILES ONLY. NO TEXT. NO THINKING. NO READ_FILE OPERATIONS.\n"
                    "Each file must start with: // File: path/to/file.ts\n\n"
                    + extra_context
                    + user_message
                )
                
                retry_extractor = StreamingFileExtractor(
                    project_root=self.project_root,
                    tracker=self.tracker,
                    frontend_subdir=self.frontend_subdir,
                    is_frontend_phase=True,
                    phase_name=phase_name,
                )
                try:
                    retry_stream = self.ai_interface.call_model_streaming(
                        system_prompt=retry_system,
                        user_message=retry_user_msg,
                        model=model,
                        provider=provider,
                        max_tokens=phase_config['max_tokens'],
                        temperature=max(effective_temperature, 0.3),
                        agent_name=f"frontend_{phase_name}",
                    )
                    for chunk in retry_stream:
                        retry_extractor.feed(chunk)
                    retry_content = retry_extractor.finalize()
                    for fpath in retry_extractor.materialized_files:
                        self.all_materialized_files.add(fpath)
                    if retry_extractor.files_count > 0:
                        print(f"[FRONTEND] ✓ Retry extracted {retry_extractor.files_count} files ({len(retry_content)} chars)")
                        return retry_content
                except Exception as retry_err:
                    print(f"[FRONTEND] ⚠ Streaming retry failed: {retry_err}")
                
                # Final fallback: chunked non-streaming call
                print(f"[FRONTEND] Falling back to chunked call...")
                return self._call_model_with_chunking(
                    system_prompt=retry_system,
                    user_message=retry_user_msg,
                    agent_config=agent_config,
                    phase_config=phase_config,
                    phase_name=phase_name,
                )

            return content

        except Exception as e:
            print(f"[FRONTEND] Streaming failed for {phase_name}: {e}")
            print(f"[FRONTEND] Falling back to chunked call...")
            return self._call_model_with_chunking(
                system_prompt=system_prompt,
                user_message=user_message,
                agent_config=agent_config,
                phase_config=phase_config,
                phase_name=phase_name,
            )

    @property
    def frontend_root(self) -> Path:
        """Get the frontend root directory (project_root/frontend_subdir)"""
        return self.project_root / self.frontend_subdir
    
    @property
    def frontend_src(self) -> Path:
        """Get the frontend src directory (project_root/frontend_subdir/src)"""
        return self.frontend_root / 'src'
    
    def execute_multi_phase(
        self,
        project_plan: str,
        architecture: str,
        design: str,
        tech_stack: Dict[str, Any],
        is_multipage: bool,
        needs_backend: bool,
        api_contract: Optional[str] = None,
        frontend_api_integration: Optional[str] = None,
        progress_callback=None
    ) -> Dict[str, Any]:
        """
        Execute frontend coding in multiple phases to avoid token limit issues.
        
        This approach solves:
        - Response Truncation: Each phase stays within token limits
        - Incomplete Files: Each phase completes before moving on
        - Syntax Errors: Focused generation per phase reduces errors
        - Missing Context: Context is passed between phases
        - No Structure: Architecture phase ensures proper structure first
        
        Args:
            project_plan: Project plan content
            architecture: Architecture content
            design: Design research content
            tech_stack: Technology stack configuration
            is_multipage: Whether project has multiple pages
            needs_backend: Whether project needs backend
            api_contract: Optional API contract JSON
            frontend_api_integration: Optional frontend API integration JSON
            progress_callback: Optional callback for progress reporting
            
        Returns:
            Dict with phase results and manifest
        """
        frontend_framework = tech_stack.get('frontend_framework', 'vanilla')
        
        print(f"[FRONTEND] Multi-phase generation: Framework={frontend_framework}, Multipage={is_multipage}")
        
        # Signal generation start via tracker
        if self.tracker:
            try:
                self.tracker.start_generation(f"Frontend ({frontend_framework})")
            except Exception:
                pass
        
        # Track phase results for context passing
        phase_context = {
            "project_plan": project_plan,
            "architecture": architecture,
            "design": design,
            "tech_stack": tech_stack,
            "is_multipage": is_multipage,
            "frontend_framework": frontend_framework
        }
        
        # Include API integration if backend exists
        if needs_backend:
            if api_contract:
                phase_context["api_contract"] = api_contract
                print("[FRONTEND] Backend API integration layer found")
            if frontend_api_integration:
                phase_context["frontend_api_integration"] = frontend_api_integration
        
        frontend_requirements = infer_frontend_requirements(
            project_plan=project_plan,
            architecture=architecture,
            design=design,
            is_multipage=is_multipage,
            needs_backend=needs_backend,
        )
        phase_context["frontend_requirements"] = frontend_requirements

        phase_names = determine_frontend_phase_names(frontend_requirements)
        phases = [FrontendPhase(phase_name) for phase_name in phase_names]
        phase_context["active_frontend_phases"] = phase_names
        print(f"[FRONTEND] Active frontend phases: {', '.join(phase_names)}")
        
        for phase in phases:
            phase_display_name = FRONTEND_PHASES_CONFIG[phase]['name']
            print(f"\n[FRONTEND] === Phase: {phase_display_name} ===")
            phase_context["_phase_progress_callback"] = progress_callback
            phase_context["_active_phase_index"] = phases.index(phase)
            phase_context["_active_phase_count"] = len(phases)
            self._record_phase_plan(phase, phase_context)
            
            # Signal phase start to tracker
            if self.tracker:
                try:
                    self.tracker.start_phase("frontend", phase_display_name)
                except Exception:
                    pass
            
            try:
                phase_result = self._execute_phase(phase, phase_context)
                phase_result = self._refresh_phase_result_from_disk(phase, phase_result)
                
                # Signal phase end to tracker
                files_count = len(phase_result.get('materialized_files', []))
                if self.tracker:
                    try:
                        self.tracker.end_phase("frontend", phase_display_name, files_count)
                    except Exception:
                        pass
                
                # Validate phase output
                validation_errors = self._validate_phase(phase, phase_result)
                if validation_errors:
                    print(f"[FRONTEND] WARNING: Phase {phase.value} validation issues: {'; '.join(validation_errors)}")
                    self._record_phase_review(phase, phase_result, validation_errors, repaired=False)
                    self._record_phase_repair(phase, validation_errors, phase_context)
                    self._recover_phase(phase, validation_errors, phase_context)
                    phase_result = self._refresh_phase_result_from_disk(phase, phase_result)
                    validation_errors = self._validate_phase(phase, phase_result)
                    if validation_errors:
                        self._record_phase_review(phase, phase_result, validation_errors, repaired=True)
                        raise WorkflowException(
                            f"Frontend {phase.value} phase failed validation after recovery: {'; '.join(validation_errors)}"
                        )
                self._record_phase_review(phase, phase_result, validation_errors, repaired=bool(validation_errors))
                
                # Update context with phase results for next phase
                phase_context[f"{phase.value}_result"] = phase_result
                
                # Report progress
                if progress_callback:
                    progress_callback(
                        "frontend_coding",
                        (phases.index(phase) + 1) / len(phases) * 100,
                        f"Completed {FRONTEND_PHASES_CONFIG[phase]['name']}"
                    )
                
            except Exception as e:
                print(f"[FRONTEND] ERROR in phase {phase.value}: {e}")
                raise WorkflowException(f"Frontend {phase.value} phase failed: {str(e)}")
        
        # Generate final manifest combining all phases
        manifest = self._generate_manifest(phase_context)
        
        print("[FRONTEND] Multi-phase generation complete!")
        
        return {
            "success": True,
            "manifest": manifest,
            "phases": {phase.value: phase_context.get(f"{phase.value}_result", {}) for phase in phases}
        }
    
    def _execute_phase(
        self,
        phase: FrontendPhase,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute a frontend phase across explicit TODO batches."""
        batch_size = self.config.get("system", {}).get("frontend_todo_batch_size", 6)
        batch_contexts = self._build_phase_todo_batch_contexts(phase, context, batch_size=batch_size)

        materialized_files: List[str] = []
        files: Dict[str, str] = {}
        total_content_length = 0
        generation_modes: List[str] = []
        iteration_reports: List[Dict[str, Any]] = []
        max_iterations = self.config.get("system", {}).get("frontend_phase_iteration_limit", 2)

        for batch_index, batch_context in enumerate(batch_contexts, start=1):
            merged_context = dict(context)
            merged_context.update(batch_context)
            pending_items = list(batch_context.get("todo_items", []))
            latest_batch_result: Dict[str, Any] = {
                "materialized_files": [],
                "files": {},
                "content_length": 0,
            }
            iteration_feedback = ""

            for iteration in range(1, max_iterations + 1):
                iteration_context = dict(merged_context)
                iteration_context["phase_iteration"] = {
                    "current": iteration,
                    "max": max_iterations,
                }
                if pending_items:
                    iteration_context["todo_items"] = pending_items
                    iteration_context.update(rebuild_todo_batch_payload(batch_context, pending_items))
                if iteration_feedback:
                    iteration_context["iteration_feedback"] = iteration_feedback

                inspection = self._build_phase_repo_inspection(phase, iteration_context)
                iteration_context["repo_inspection"] = inspection

                self._emit_batch_progress(
                    phase,
                    iteration_context,
                    batch_index=batch_index,
                    batch_count=len(batch_contexts),
                    stage="started",
                )
                if len(batch_contexts) > 1:
                    print(f"[FRONTEND] {phase.value}: executing TODO batch {batch_index}/{len(batch_contexts)}")
                print(
                    f"[FRONTEND] {phase.value}: inspect -> choose targets -> patch "
                    f"(iteration {iteration}/{max_iterations})"
                )
                if pending_items:
                    print(
                        f"[FRONTEND] {phase.value}: chosen targets -> "
                        f"{', '.join(item['file_path'] for item in pending_items[:5])}"
                    )
                inspected_files = inspection.get("inspected_files", [])
                if inspected_files:
                    print(
                        f"[FRONTEND] Repo-aware preflight for {phase.value}: "
                        f"inspected {len(inspected_files)} files -> {', '.join(inspected_files[:4])}"
                    )

                before_state = inspect_todo_targets(self.project_root, pending_items)
                batch_result = self._execute_phase_batch(phase, iteration_context)
                latest_batch_result = batch_result
                materialized_files.extend(batch_result.get("materialized_files", []))
                files.update(batch_result.get("files", {}))
                total_content_length += batch_result.get("content_length", 0)
                if batch_result.get("generation_mode"):
                    generation_modes.append(batch_result["generation_mode"])

                validation = evaluate_todo_progress(
                    self.project_root,
                    pending_items,
                    batch_result.get("materialized_files", []),
                    before_state,
                )
                validation["iteration"] = iteration
                validation["batch_index"] = batch_index
                iteration_reports.append(validation)
                print(f"[FRONTEND] {phase.value}: validate -> {validation['summary']}")

                self._emit_batch_progress(
                    phase,
                    iteration_context,
                    batch_index=batch_index,
                    batch_count=len(batch_contexts),
                    stage="completed",
                )

                if validation["complete"] or not pending_items:
                    break

                if iteration < max_iterations:
                    pending_items = validation.get("remaining_items", []) or pending_items
                    iteration_feedback = build_iteration_feedback(
                        iteration=iteration,
                        max_iterations=max_iterations,
                        validation=validation,
                    )
                    print(
                        f"[FRONTEND] {phase.value}: re-read -> continue with "
                        f"{len(pending_items)} remaining targets"
                    )
                    continue

                if validation["stalled"]:
                    print(
                        f"[FRONTEND] {phase.value}: max iterations reached with no target patches; "
                        "keeping latest result."
                    )
                break

        unique_materialized = list(dict.fromkeys(materialized_files))
        optional_phases = {FrontendPhase.STYLING_INTEGRATION}
        phase_success = bool(unique_materialized) or phase in optional_phases
        return {
            "success": phase_success,
            "content_length": total_content_length,
            "materialized_files": unique_materialized,
            "files": files,
            "phase": phase.value,
            "generation_mode": ",".join(dict.fromkeys(generation_modes)) if generation_modes else None,
            "iteration_reports": iteration_reports,
            "error": None if phase_success else "No files were generated from AI response",
        }

    def _execute_phase_batch(
        self,
        phase: FrontendPhase,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute a single frontend generation phase.

        Tries tool-based generation first (direct file writes via tool calls).
        Falls back to legacy markdown extraction if tools aren't supported.
        """

        phase_config = FRONTEND_PHASES_CONFIG[phase]

        # Build phase-specific prompt
        system_prompt = self._build_phase_prompt(phase, context)
        user_message = self._build_phase_task(phase, context)

        # Get phase-specific agent config (e.g., frontend_architecture, frontend_ui_components)
        phase_agent_name = f"frontend_{phase.value}"
        agent_config = self.config.get('agents', {}).get(phase_agent_name, {})

        # Fallback to frontend_coding config if phase-specific not found
        if not agent_config:
            agent_config = self.config.get('agents', {}).get('frontend_coding', {})
            print(f"[FRONTEND] Using fallback frontend_coding config for {phase.value}")

        print(f"[FRONTEND] Invoking {phase.value} phase (max_tokens: {phase_config['max_tokens']})...")

        # Check if tool-based generation is enabled
        use_tools = self.config.get('system', {}).get('use_tool_based_generation', False)
        tech_stack = context.get('tech_stack', {})

        if use_tools:
            result = self._execute_phase_with_tools(
                phase, system_prompt, user_message, agent_config,
                phase_config, phase_agent_name, tech_stack, context
            )
            if result is not None:
                return result
            # If tool-based returned None, fall through to legacy

        # Legacy path: streaming extraction (real-time file display)
        content = self._stream_phase_with_extraction(
            system_prompt=system_prompt,
            user_message=user_message,
            agent_config=agent_config,
            phase_config=phase_config,
            phase_name=phase.value
        )

        print(f"[FRONTEND] Phase {phase.value} response: {len(content)} characters")

        # Materialize files from response with tech_stack for extension enforcement
        materialized_files = self._materialize_phase_files(phase, content, tech_stack)

        # CRITICAL FIX: Verify that materialized files actually exist on disk
        # Streaming extraction may have added files to the list that weren't actually written
        verified_files = []
        missing_files = []
        for file_path in materialized_files:
            full_path = self.project_root / file_path
            if full_path.exists():
                verified_files.append(file_path)
            else:
                missing_files.append(file_path)
        
        if missing_files:
            print(f"[FRONTEND] Warning: {len(missing_files)} files in materialized list but not on disk: {missing_files[:5]}...")
        
        # Use only verified files
        materialized_files = verified_files

        # FIX 5: Determine success based on files generated
        # Some phases are "optional" and can succeed with 0 files
        optional_phases = {FrontendPhase.STYLING_INTEGRATION}
        phase_success = len(materialized_files) > 0 or phase in optional_phases

        if not phase_success:
            print(f"[FRONTEND] WARNING: Phase {phase.value} generated 0 files")
            print(f"[FRONTEND] First 500 chars of response: {content[:500]}")

        return {
            "success": phase_success,
            "content_length": len(content),
            "materialized_files": materialized_files,
            "files": self._read_project_files(materialized_files),
            "phase": phase.value,
            "error": None if phase_success else "No files were generated from AI response"
        }

    def _execute_phase_with_tools(
        self,
        phase: FrontendPhase,
        system_prompt: str,
        user_message: str,
        agent_config: Dict[str, Any],
        phase_config: Dict[str, Any],
        phase_agent_name: str,
        tech_stack: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Execute a frontend phase using tool-based generation (direct file writes).

        Returns the phase result dict on success, or None if tool use isn't
        supported (triggers fallback to legacy markdown extraction).
        """
        from ..core.tool_handler import ToolHandler, create_frontend_path_normalizer

        use_typescript = tech_stack.get('use_typescript', True)
        normalizer = create_frontend_path_normalizer(
            frontend_subdir=self.frontend_subdir,
            use_typescript=use_typescript
        )
        handler = ToolHandler(
            project_root=self.project_root,
            path_normalizer=normalizer,
            generation_tracker=self.tracker,
        )

        model = agent_config.get('model', 'claude-sonnet-4-20250514')
        provider = agent_config.get('provider', 'anthropic')
        effective_temperature = agent_config.get('temperature', phase_config.get('temperature', 0.2))

        print(f"[FRONTEND] Attempting tool-based generation for {phase.value}...")

        try:
            response = self.ai_interface.call_model_with_tools(
                system_prompt=system_prompt,
                user_message=user_message,
                model=model,
                provider=provider,
                max_tokens=phase_config['max_tokens'],
                temperature=effective_temperature,
                tool_handler=handler,
                agent_name=phase_agent_name,
                timeout=self.timeout_per_phase
            )
        except RuntimeError as e:
            if "TOOL_USE_NOT_SUPPORTED" in str(e):
                print(f"[FRONTEND] Tool use not supported by {model}. Falling back to markdown extraction.")
                return None
            raise

        touched_files = response.get('touched_files') or response.get('files_written', [])
        print(
            f"[FRONTEND] Tool-based generation: {len(touched_files)} touched files "
            f"for {phase.value} (written={len(response.get('files_written', []))}, "
            f"patched={len(response.get('files_patched', []))}, read={len(response.get('files_read', []))})"
        )

        # Track materialized files
        for fp in touched_files:
            self.all_materialized_files.add(fp)

        optional_phases = {FrontendPhase.STYLING_INTEGRATION}
        phase_success = len(touched_files) > 0 or phase in optional_phases

        if not phase_success:
            print(f"[FRONTEND] WARNING: Tool-based generation produced 0 files for {phase.value}")
            return None

        return {
            "success": phase_success,
            "content_length": response.get('usage', {}).get('output_tokens', 0),
            "materialized_files": touched_files,
            "files": self._read_project_files(touched_files),
            "phase": phase.value,
            "error": None if phase_success else "No files generated",
            "generation_mode": "tool_based"
        }
    
    def _build_phase_prompt(
        self,
        phase: FrontendPhase,
        context: Dict[str, Any]
    ) -> str:
        """Build a Codex-style system prompt for a specific frontend phase."""

        tech_stack = context.get('tech_stack', {})
        framework = tech_stack.get('frontend_framework', 'vanilla')
        css_framework = tech_stack.get('css_framework', 'custom')

        phase_objectives = {
            FrontendPhase.PROJECT_SETUP: (
                "Create the minimal project foundation for the chosen frontend stack: "
                "package management, build config, root entry files, env templates, "
                "and only the scaffolding needed by later phases."
            ),
            FrontendPhase.ARCHITECTURE: (
                "Define the app shell, route structure, provider boundaries, and "
                "shared type/layout foundations without inventing final page details."
            ),
            FrontendPhase.UI_COMPONENTS: (
                "Implement the reusable UI primitives and utilities that later phases "
                "will import, with consistent exports and no orphaned dependencies."
            ),
            FrontendPhase.LAYOUT: (
                "Implement layout primitives such as shell, header, sidebar, footer, "
                "and navigation so page phases can compose them directly."
            ),
            FrontendPhase.PAGES_CORE: (
                "Build only the requested core pages and wire them into the existing "
                "router and layout system without creating speculative extra screens."
            ),
            FrontendPhase.PAGES_AUTH: (
                "Build only the explicitly requested auth/account surfaces and connect "
                "them to the existing API/client contracts when they exist."
            ),
            FrontendPhase.STYLING_INTEGRATION: (
                "Finalize cross-app styling, tokens, responsive behavior, and surface "
                "integration so the generated frontend feels coherent and shippable."
            ),
        }
        tech_context = (
            f"Frontend Framework: {framework}\n"
            f"CSS Framework: {css_framework}\n"
            f"TypeScript: {tech_stack.get('use_typescript', False)}\n"
            f"Multipage: {context.get('is_multipage', False)}"
        )
        repo_snapshot = self._build_phase_workspace_snapshot(phase, context)
        repo_intelligence = self._build_phase_repo_intelligence(phase, context)
        base_prompt = build_agent_operating_contract(
            surface="frontend",
            phase_name=phase.value,
            allowed_roots=[self.frontend_subdir],
            phase_objective=phase_objectives.get(
                phase,
                "Implement the requested frontend work without breaking existing structure.",
            ),
            tech_summary=tech_context,
            repo_intelligence=repo_intelligence,
            repo_snapshot=repo_snapshot,
        )
        
        # Build context text for skill detection
        context_text = f"{phase.value} {framework} {css_framework} frontend react typescript"
        
        # Load and append skills for this frontend phase
        # Map phase to agent name for skills loading
        phase_agent_name = f"frontend_{phase.value}"
        
        # Get skills config from config file
        skills_config = self.config.get('skills', {})
        max_skills = skills_config.get('max_skills_per_agent', 10)
        min_score = skills_config.get('min_score_threshold', 1.0)
        max_content_chars = skills_config.get('max_content_chars', 2000)
        
        skills_content = self.skills_manager.get_agent_skills(
            phase_agent_name, context_text,
            max_skills=max_skills,
            min_score=min_score,
            max_content_chars=max_content_chars
        )
        if skills_content:
            return base_prompt + "\nLEARNED SKILLS:\n" + skills_content

        return base_prompt
    
    def _build_phase_task(
        self,
        phase: FrontendPhase,
        context: Dict[str, Any]
    ) -> str:
        """Build user task message for a specific frontend phase"""
        
        task = f"Execute the {FRONTEND_PHASES_CONFIG[phase]['name']} phase.\n\n"
        contract_context = self._build_contract_context()
        if contract_context:
            task += contract_context

        phase_iteration = context.get("phase_iteration", {})
        if phase_iteration:
            task += (
                "=== PHASE ITERATION MODE ===\n"
                "Follow this loop strictly: inspect -> choose targets -> patch -> validate -> re-read -> continue.\n"
                f"Current iteration: {phase_iteration.get('current', 1)}/{phase_iteration.get('max', 1)}\n\n"
            )

        repo_intelligence = self._build_phase_repo_intelligence(phase, context)
        if repo_intelligence:
            task += repo_intelligence + "\n"

        repo_inspection = context.get("repo_inspection") or self._build_phase_repo_inspection(phase, context)
        inspection_text = repo_inspection.get("inspection_text", "")
        if inspection_text:
            task += inspection_text + "\n"

        todo_items = context.get("todo_items", [])
        if todo_items:
            task += "=== CURRENT EDIT TARGETS ===\n"
            task += format_todo_targets(todo_items) + "\n\n"

        iteration_feedback = context.get("iteration_feedback", "")
        if iteration_feedback:
            task += iteration_feedback.strip() + "\n\n"

        workspace_snapshot = self._build_phase_workspace_snapshot(phase, context)
        if workspace_snapshot:
            task += (
                "=== LIVE FRONTEND WORKSPACE ===\n"
                f"{workspace_snapshot}\n\n"
                "=== EXECUTION DISCIPLINE ===\n"
                "1. Reuse existing files when they already match the required responsibility.\n"
                "2. Update barrel exports, router registrations, and providers in the same response when affected.\n"
                "3. Do not create a second app structure (for example both `src/` and `frontend/src/`).\n"
                "4. Only create files that this phase clearly owns.\n\n"
            )
        task += self._build_phase_execution_brief(phase, context)
        current_phase_todo_batch = context.get("current_phase_todo_batch", "")
        current_phase_todo = context.get("current_phase_todo", "")
        if current_phase_todo_batch or current_phase_todo:
            task += "=== PHASE TODO BATCH ===\n"
            if current_phase_todo_batch:
                task += f"{current_phase_todo_batch}\n"
            if current_phase_todo:
                task += f"{current_phase_todo}\n\n"
            task += (
                "Complete every TODO item in this batch before moving on. "
                "Do not skip listed targets or create alternate file paths for them.\n\n"
            )
        
        # Add relevant context for 7 phases
        if phase == FrontendPhase.PROJECT_SETUP:
            task += f"""
Project Plan:
{context.get('project_plan', 'Not available')[:1500]}

Create package.json, tsconfig.json, vite.config.ts, and .env files.
Set up path aliases and core dependencies.
"""
        elif phase == FrontendPhase.ARCHITECTURE:
            frontend_requirements = context.get('frontend_requirements', {})
            task += f"""
Project Plan:
{context.get('project_plan', 'Not available')[:2000]}

Design Research Summary:
{context.get('design', 'Not available')[:1500]}

Create the folder structure, routing configuration, App.tsx, and type definitions.
{build_pages_core_scope_text(frontend_requirements)}
Only wire the explicitly requested core pages above. Do not invent extra route screens beyond that list.
"""
        elif phase == FrontendPhase.UI_COMPONENTS:
            # Include API integration context if available
            api_contract = context.get('api_contract', '')
            
            task += f"""
Architecture Reference:
{context.get('architecture_result', {}).get('summary', 'Use standard React component structure')}

Design tokens and styles to use:
{context.get('design', 'Not available')[:1500]}

Generate all core UI components: Button, Card, Input, Modal, Alert, Loader.
Also generate utility files: src/utils/cn.ts, src/lib/api.ts, src/lib/utils.ts.
"""
            
            if api_contract:
                task += f"""

=== API CONTRACT (for src/lib/api.ts) ===
{api_contract[:2000]}

CRITICAL: Generate src/lib/api.ts with:
1. Base URL: http://localhost:3000/api (matching backend port)
2. JWT token handling: Get token from localStorage and add to Authorization header
3. All endpoints from the API contract above
4. Proper TypeScript types for requests/responses
"""
        elif phase == FrontendPhase.LAYOUT:
            task += """
UI Components Available: Button, Card, Input, Modal, Alert, Loader (from previous phase)

Generate layout components: Header, Sidebar, Footer, Layout wrapper.
"""
        elif phase == FrontendPhase.PAGES_CORE:
            frontend_requirements = context.get('frontend_requirements', {})
            task += f"""
Project Plan:
{context.get('project_plan', 'Not available')[:2000]}

{build_pages_core_scope_text(frontend_requirements)}
Use UI components and Layout from previous phases when those phases were executed.
"""
        elif phase == FrontendPhase.PAGES_AUTH:
            # CRITICAL: Include API integration for auth pages
            api_contract = context.get('api_contract', '')
            frontend_api_integration = context.get('frontend_api_integration', '')
            frontend_requirements = context.get('frontend_requirements', {})
            
            task += f"""
Project Plan:
{context.get('project_plan', 'Not available')[:1500]}

{build_pages_auth_scope_text(frontend_requirements)}
Use UI components and Layout from previous phases when those phases were executed.
"""
            
            # Include API endpoints for auth if available
            if api_contract:
                task += f"""

=== API ENDPOINTS FOR AUTH (USE THESE) ===
{api_contract[:2000]}

CRITICAL: Use the exact endpoints above for login/register API calls.
"""
            
            if frontend_api_integration:
                task += f"""

=== FRONTEND API INTEGRATION HELPERS ===
{frontend_api_integration[:1500]}

Use these helpers for API calls in auth pages.
"""
            
        elif phase == FrontendPhase.STYLING_INTEGRATION:
            # OPTIMIZED: Use minimal context for styling phase to reduce token usage
            # This reduces request size from ~108K chars to ~15K chars (85% reduction)
            
            # Build minimal styling context - only style-relevant information
            styling_context = self._build_minimal_styling_context(context)
            
            task += """
Finalize all styling, generate CSS variables, animations, responsive design.
Generate the complete FRONTEND_MANIFEST.json.
Ensure dark/light mode works and API hooks are integrated.
"""
            
            # Add minimal styling context instead of full phase results
            if styling_context:
                task += f"""

=== STYLING CONTEXT (Optimized) ===
{styling_context}
"""
            
            # Include minimal API info only if backend exists
            api_contract = context.get('api_contract', '')
            if api_contract:
                task += f"""

=== API BASE URL (for API client) ===
Base URL: http://localhost:3000/api
"""
        
        return task

    def _build_phase_workspace_snapshot(
        self,
        phase: FrontendPhase,
        context: Dict[str, Any],
    ) -> str:
        """Summarize the relevant live workspace for a frontend phase."""
        roots = [self.frontend_subdir]
        if context.get("api_contract") or context.get("frontend_api_integration"):
            roots.append("shared-types")
        return build_workspace_snapshot(self.project_root, roots)

    def _build_phase_repo_intelligence(
        self,
        phase: FrontendPhase,
        context: Dict[str, Any],
    ) -> str:
        """Build a repo-wide intelligence dossier for a frontend phase."""
        roots = [self.frontend_subdir]
        if (self.project_root / "backend").exists():
            roots.append("backend")
        if (
            (self.project_root / "shared-types").exists()
            or context.get("api_contract")
            or context.get("frontend_api_integration")
        ):
            roots.append("shared-types")

        preferred_files = [
            f"{self.frontend_subdir}/package.json",
            f"{self.frontend_subdir}/tsconfig.json",
            f"{self.frontend_subdir}/src/main.tsx",
            f"{self.frontend_subdir}/src/main.ts",
            f"{self.frontend_subdir}/src/App.tsx",
            f"{self.frontend_subdir}/src/router/index.tsx",
            f"{self.frontend_subdir}/src/lib/api.ts",
            f"{self.frontend_subdir}/src/lib/api-client.ts",
            f"{self.frontend_subdir}/src/hooks/useAuth.ts",
            "backend/package.json",
            "backend/src/main.ts",
            "backend/src/app.module.ts",
            "shared-types/src/index.ts",
            "shared-types/index.ts",
        ]

        if phase in {
            FrontendPhase.PAGES_CORE,
            FrontendPhase.PAGES_AUTH,
            FrontendPhase.STYLING_INTEGRATION,
        }:
            preferred_files.extend(
                [
                    f"{self.frontend_subdir}/src/components/layout/Layout.tsx",
                    f"{self.frontend_subdir}/src/components/ui/index.ts",
                    f"{self.frontend_subdir}/src/pages/Home.tsx",
                ]
            )

        return build_repo_intelligence(
            self.project_root,
            focus_roots=roots,
            preferred_files=preferred_files,
        )

    def _build_phase_repo_inspection(
        self,
        phase: FrontendPhase,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Inspect concrete repo files before generating a frontend batch."""
        roots = [self.frontend_subdir]
        if (self.project_root / "backend").exists():
            roots.append("backend")
        if (
            (self.project_root / "shared-types").exists()
            or context.get("api_contract")
            or context.get("frontend_api_integration")
        ):
            roots.append("shared-types")

        preferred_files = [
            f"{self.frontend_subdir}/package.json",
            f"{self.frontend_subdir}/src/App.tsx",
            f"{self.frontend_subdir}/src/main.tsx",
            f"{self.frontend_subdir}/src/router/index.tsx",
            f"{self.frontend_subdir}/src/lib/api.ts",
            f"{self.frontend_subdir}/src/hooks/useAuth.ts",
            "backend/src/app.module.ts",
            "backend/src/main.ts",
            "shared-types/src/index.ts",
            "shared-types/index.ts",
        ]

        if phase in {FrontendPhase.PAGES_CORE, FrontendPhase.PAGES_AUTH, FrontendPhase.STYLING_INTEGRATION}:
            preferred_files.extend(
                [
                    f"{self.frontend_subdir}/src/pages/Home.tsx",
                    f"{self.frontend_subdir}/src/components/layout/Layout.tsx",
                    f"{self.frontend_subdir}/src/components/ui/index.ts",
                ]
            )

        return inspect_repository_files(
            self.project_root,
            focus_roots=roots,
            preferred_files=preferred_files,
        )

    def _build_phase_execution_brief(
        self,
        phase: FrontendPhase,
        context: Dict[str, Any],
    ) -> str:
        """Build a concise execution plan with preferred edit targets."""
        return build_frontend_execution_brief(
            self.project_root,
            self.frontend_subdir,
            phase.value,
            context,
        )

    def _build_phase_todo_batch_contexts(
        self,
        phase: FrontendPhase,
        context: Dict[str, Any],
        *,
        batch_size: int,
    ) -> List[Dict[str, Any]]:
        """Build explicit TODO batches for the current frontend phase."""
        return build_frontend_phase_todo_batches(
            self.project_root,
            self.frontend_subdir,
            phase.value,
            context,
            batch_size=batch_size,
        )

    def _record_phase_plan(self, phase: FrontendPhase, context: Dict[str, Any]) -> None:
        """Persist the plan artifact for a frontend phase."""
        payload = {
            "phase": phase.value,
            "phase_name": FRONTEND_PHASES_CONFIG[phase]["name"],
            "execution_brief": self._build_phase_execution_brief(phase, context).strip(),
            "repo_intelligence": self._build_phase_repo_intelligence(phase, context).strip(),
            "repo_inspection": self._build_phase_repo_inspection(phase, context),
            "workspace_snapshot": self._build_phase_workspace_snapshot(phase, context).strip(),
            "active_frontend_phases": context.get("active_frontend_phases", []),
            "todo_batches": self._build_phase_todo_batch_contexts(
                phase,
                context,
                batch_size=self.config.get("system", {}).get("frontend_todo_batch_size", 6),
            ),
        }
        write_phase_dossier(
            self.artifact_manager,
            surface="frontend",
            phase_name=phase.value,
            kind="plan",
            payload=payload,
        )

    def _emit_batch_progress(
        self,
        phase: FrontendPhase,
        context: Dict[str, Any],
        *,
        batch_index: int,
        batch_count: int,
        stage: str,
    ) -> None:
        """Emit workflow progress events for TODO-batch execution."""
        callback = context.get("_phase_progress_callback")
        if not callback:
            return

        phase_index = int(context.get("_active_phase_index", 0))
        phase_count = max(1, int(context.get("_active_phase_count", 1)))
        batch_ratio = batch_index / max(1, batch_count)
        overall_progress = ((phase_index + batch_ratio) / phase_count) * 100
        batch_label = context.get(
            "current_phase_todo_batch",
            f"TODO batch {batch_index}/{batch_count} containing 0 files",
        )
        callback(
            "frontend_coding",
            round(overall_progress, 2),
            f"Frontend {phase.value}: {batch_label} {stage}",
        )

    def _record_phase_review(
        self,
        phase: FrontendPhase,
        result: Dict[str, Any],
        validation_errors: List[str],
        *,
        repaired: bool,
    ) -> None:
        """Persist the review artifact for a frontend phase."""
        payload = {
            "phase": phase.value,
            "phase_name": FRONTEND_PHASES_CONFIG[phase]["name"],
            "success": result.get("success", False) and not validation_errors,
            "repaired": repaired,
            "files_generated": len(result.get("materialized_files", [])),
            "materialized_files": result.get("materialized_files", []),
            "validation_errors": validation_errors,
        }
        write_phase_dossier(
            self.artifact_manager,
            surface="frontend",
            phase_name=phase.value,
            kind="review",
            payload=payload,
        )

    def _record_phase_repair(
        self,
        phase: FrontendPhase,
        errors: List[str],
        context: Dict[str, Any],
    ) -> None:
        """Persist the repair artifact for a frontend phase."""
        payload = {
            "phase": phase.value,
            "phase_name": FRONTEND_PHASES_CONFIG[phase]["name"],
            "errors": errors,
            "execution_brief": self._build_phase_execution_brief(phase, context).strip(),
            "repo_intelligence": self._build_phase_repo_intelligence(phase, context).strip(),
            "repo_inspection": self._build_phase_repo_inspection(phase, context),
            "workspace_snapshot": self._build_phase_workspace_snapshot(phase, context).strip(),
        }
        write_phase_dossier(
            self.artifact_manager,
            surface="frontend",
            phase_name=phase.value,
            kind="repair",
            payload=payload,
        )

    def _refresh_phase_result_from_disk(
        self,
        phase: FrontendPhase,
        result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Refresh phase result after recovery so downstream phases see repaired files."""
        disk_files = self._collect_phase_files_from_disk(phase)
        merged = sorted(set(result.get("materialized_files", [])) | set(disk_files))
        optional_phases = {FrontendPhase.STYLING_INTEGRATION}
        success = result.get("success", False) or bool(merged) or phase in optional_phases
        refreshed = dict(result)
        refreshed["materialized_files"] = merged
        refreshed["files"] = self._read_project_files(merged)
        refreshed["success"] = success
        return refreshed

    def _collect_phase_files_from_disk(self, phase: FrontendPhase) -> List[str]:
        """Collect canonical files from disk for a frontend phase."""
        pattern_map = {
            FrontendPhase.PROJECT_SETUP: [
                f"{self.frontend_subdir}/package.json",
                f"{self.frontend_subdir}/tsconfig*.json",
                f"{self.frontend_subdir}/vite.config.*",
                f"{self.frontend_subdir}/index.html",
                f"{self.frontend_subdir}/src/main.*",
            ],
            FrontendPhase.ARCHITECTURE: [
                f"{self.frontend_subdir}/src/App.*",
                f"{self.frontend_subdir}/src/router/**/*",
                f"{self.frontend_subdir}/src/providers/**/*",
            ],
            FrontendPhase.UI_COMPONENTS: [
                f"{self.frontend_subdir}/src/components/ui/**/*",
                f"{self.frontend_subdir}/src/lib/**/*",
                f"{self.frontend_subdir}/src/utils/**/*",
            ],
            FrontendPhase.LAYOUT: [
                f"{self.frontend_subdir}/src/components/layout/**/*",
            ],
            FrontendPhase.PAGES_CORE: [
                f"{self.frontend_subdir}/src/pages/**/*",
            ],
            FrontendPhase.PAGES_AUTH: [
                f"{self.frontend_subdir}/src/pages/**/*",
                f"{self.frontend_subdir}/src/hooks/**/*",
                f"{self.frontend_subdir}/src/contexts/**/*",
            ],
            FrontendPhase.STYLING_INTEGRATION: [
                f"{self.frontend_subdir}/src/styles/**/*",
                f"{self.frontend_subdir}/src/**/*.css",
            ],
        }
        collected: List[str] = []
        seen = set()
        for pattern in pattern_map.get(phase, []):
            for path in sorted(self.project_root.glob(pattern)):
                if path.is_dir():
                    continue
                normalized = path.relative_to(self.project_root).as_posix()
                if normalized in seen:
                    continue
                seen.add(normalized)
                collected.append(normalized)
        return collected
    
    def _build_minimal_styling_context(self, context: Dict[str, Any]) -> str:
        """
        Build minimal context for styling phase to reduce token usage.
        
        This method extracts only style-relevant information from the accumulated
        context, reducing request size from ~108K chars to ~15K chars (85% reduction).
        
        Args:
            context: Full phase context with all previous phase results
            
        Returns:
            Minimal styling-relevant context string
        """
        styling_context = []
        
        # 1. Extract color palette and theme from design research (if available)
        design = context.get('design', '')
        if design:
            # Extract only color-related sections
            color_patterns = [
                r'(Color[s]?\s*[:\-][^\n]+(?:\n[^\n]+)*?)(?=\n\n|\n[A-Z]|$)',
                r'(Theme[s]?\s*[:\-][^\n]+(?:\n[^\n]+)*?)(?=\n\n|\n[A-Z]|$)',
                r'(Palette[s]?\s*[:\-][^\n]+(?:\n[^\n]+)*?)(?=\n\n|\n[A-Z]|$)',
            ]
            for pattern in color_patterns:
                import re
                matches = re.findall(pattern, design, re.IGNORECASE)
                for match in matches[:2]:  # Limit to 2 matches per pattern
                    styling_context.append(f"Design {match.strip()[:500]}")
        
        # 2. Extract architecture summary (folder structure, not full content)
        architecture_result = context.get('architecture_result', {})
        if isinstance(architecture_result, dict):
            # Just list the files that were created, not their content
            materialized = architecture_result.get('materialized_files', [])
            if materialized:
                styling_context.append(f"Architecture files: {', '.join(materialized[:10])}")
        
        # 3. Extract UI component list (not implementations)
        ui_components_result = context.get('ui_components_result', {})
        if isinstance(ui_components_result, dict):
            materialized = ui_components_result.get('materialized_files', [])
            # Filter to only style-relevant files
            style_files = [f for f in materialized if f.endswith(('.css', '.scss', '.less'))]
            component_files = [f for f in materialized if f.endswith(('.tsx', '.jsx'))]
            if style_files:
                styling_context.append(f"Style files: {', '.join(style_files)}")
            if component_files:
                styling_context.append(f"UI Components: {', '.join(component_files[:10])}")
        
        # 4. Extract layout component list (not implementations)
        layout_result = context.get('layout_result', {})
        if isinstance(layout_result, dict):
            materialized = layout_result.get('materialized_files', [])
            if materialized:
                styling_context.append(f"Layout components: {', '.join(materialized[:10])}")
        
        # 5. Extract pages list (not implementations)
        pages_core_result = context.get('pages_core_result', {})
        pages_auth_result = context.get('pages_auth_result', {})
        all_pages = []
        for result in [pages_core_result, pages_auth_result]:
            if isinstance(result, dict):
                materialized = result.get('materialized_files', [])
                all_pages.extend(materialized)
        if all_pages:
            styling_context.append(f"Pages: {', '.join(all_pages[:15])}")
        
        # 6. Include tech stack info (already minimal)
        tech_stack = context.get('tech_stack', {})
        if tech_stack:
            css_framework = tech_stack.get('css_framework', 'custom')
            styling_context.append(f"CSS Framework: {css_framework}")
        
        # 7. Read existing CSS/style files from disk (if any)
        try:
            src_path = self.frontend_src
            if src_path.exists():
                # Find existing style files
                style_files = []
                for ext in ['*.css', '*.scss', '*.less']:
                    style_files.extend(src_path.rglob(ext))
                
                # Read tailwind config if exists
                tailwind_path = self.project_root / 'tailwind.config.js'
                if tailwind_path.exists():
                    content = tailwind_path.read_text(encoding='utf-8')[:1000]
                    styling_context.append(f"Tailwind config:\n```javascript\n{content}\n```")
                
                # Read existing CSS files (limited)
                for style_file in style_files[:3]:  # Limit to 3 files
                    content = style_file.read_text(encoding='utf-8')[:500]
                    rel_path = style_file.relative_to(self.project_root)
                    styling_context.append(f"Existing style ({rel_path}):\n```css\n{content}\n```")
        except Exception as e:
            pass  # Ignore errors reading files
        
        # Combine all context with clear separators
        if styling_context:
            return "\n\n".join(styling_context)
        return ""
    
    def _call_model_with_chunking(
        self,
        system_prompt: str,
        user_message: str,
        agent_config: Dict[str, Any],
        phase_config: Dict[str, Any],
        phase_name: str,
        max_chunks: int = 5
    ) -> str:
        """
        Call AI model with automatic chunking for large content.
        
        If the response is truncated due to token limits, this method will:
        1. Detect truncation via finish_reason
        2. Continue generation with a continuation prompt
        3. Combine all chunks into a complete response
        """
        full_content = ""
        current_message = user_message
        chunk_count = 0
        
        # Use agent config temperature if available, otherwise fall back to phase config
        effective_temperature = agent_config.get('temperature', phase_config['temperature'])
        
        while chunk_count < max_chunks:
            chunk_count += 1
            
            response = self.ai_interface.call_model(
                system_prompt=system_prompt,
                user_message=current_message,
                model=agent_config.get('model', 'claude-sonnet-4-20250514'),
                provider=agent_config.get('provider', 'anthropic'),
                max_tokens=phase_config['max_tokens'],
                temperature=effective_temperature,
                agent_name=f"frontend_{phase_name}",
                timeout=self.timeout_per_phase
            )
            
            chunk_content = response.get('content', '')
            full_content += chunk_content
            
            # Check if response was truncated
            finish_reason = response.get('finish_reason')
            
            if finish_reason in ['length', 'max_tokens']:
                print(f"[FRONTEND] Phase {phase_name} chunk {chunk_count} truncated, continuing...")
                
                # Deduplicate: Check for overlapping content
                if full_content and chunk_content:
                    chunk_content = self._deduplicate_chunk_content(full_content, chunk_content)
                
                # Prepare continuation message with better context
                current_message = f"""CONTINUE from where you left off.

CRITICAL INSTRUCTIONS:
1. DO NOT repeat any content that was already generated
2. Start EXACTLY where the previous response ended
3. Continue with the SAME file if it was incomplete
4. Move to the next file/component if the previous one was complete
5. Maintain the SAME format and style

Last portion of previous content:
```
{full_content[-800:] if len(full_content) > 800 else full_content}
```

Continue NOW with the remaining content (DO NOT repeat the above):"""
            else:
                # Response was complete
                if chunk_count > 1:
                    print(f"[FRONTEND] Phase {phase_name} completed in {chunk_count} chunks")
                break
        
        if chunk_count >= max_chunks:
            print(f"[FRONTEND] Warning: Phase {phase_name} reached max chunks ({max_chunks}). Output may be incomplete.")
        
        return full_content
    
    def _deduplicate_chunk_content(self, previous_content: str, new_content: str) -> str:
        """
        Remove duplicated content between chunks during continuation.
        
        This method detects and removes overlapping text that may occur when
        the AI model repeats content from the previous chunk.
        
        Args:
            previous_content: The content from previous chunks
            new_content: The new content from the current chunk
            
        Returns:
            Deduplicated new content with overlapping portions removed
        """
        if not previous_content or not new_content:
            return new_content
        
        # Get the last portion of previous content to check for overlap
        check_length = min(len(previous_content), 1000)  # Check up to 1000 chars
        last_portion = previous_content[-check_length:]
        
        # Find the longest common suffix/prefix overlap
        best_overlap = 0
        min_overlap_check = min(50, len(last_portion), len(new_content))  # Minimum 50 chars to consider
        
        # Check for overlaps of different lengths
        for overlap_len in range(min_overlap_check, min(len(last_portion), len(new_content)) + 1):
            # Check if the end of previous matches the start of new
            if last_portion[-overlap_len:] == new_content[:overlap_len]:
                best_overlap = overlap_len
        
        if best_overlap > 0:
            print(f"[FRONTEND] Detected {best_overlap} chars of overlapping content, removing duplicate")
            return new_content[best_overlap:]
        
        # Also check for partial sentence/line duplication
        # Split into lines and check if first few lines of new_content match last few of previous
        prev_lines = previous_content.split('\n')
        new_lines = new_content.split('\n')
        
        if len(prev_lines) > 0 and len(new_lines) > 0:
            # Check for duplicate lines
            duplicate_lines = 0
            for i in range(min(5, len(prev_lines), len(new_lines))):
                if prev_lines[-(i+1)] == new_lines[i]:
                    duplicate_lines = i + 1
                else:
                    break
            
            if duplicate_lines > 0:
                print(f"[FRONTEND] Detected {duplicate_lines} duplicate lines, removing")
                return '\n'.join(new_lines[duplicate_lines:])
        
        return new_content
    
    def _materialize_phase_files(
        self,
        phase: FrontendPhase,
        content: str,
        tech_stack: Dict[str, Any] = None
    ) -> List[str]:
        """Extract and materialize files from phase response.
        
        This function supports multiple file marker formats to handle different AI output styles.
        See workflow_manager._materialize_phase_files for detailed documentation of supported patterns.
        
        Args:
            phase: The frontend phase being executed
            content: The AI response content to parse
            tech_stack: Optional tech stack dict for extension enforcement
            
        Returns:
            List of materialized file paths
        """
        
        materialized = []
        
        # Strip <think>...</think> reasoning blocks from models like minimax
        content = re.sub(r'<think>[\s\S]*?</think>\s*', '', content)
        
        # Get TypeScript setting for extension enforcement
        # Default to True for modern React projects
        use_typescript = True
        if tech_stack:
            use_typescript = tech_stack.get('use_typescript', True)
        
        # Pattern 0: OPERATION: WRITE_FILE FILE: <path> --- CONTENT:
        # Used by models like minimax-m2.5
        op_blocks = re.findall(
            r'```[\t ]*OPERATION:\s*WRITE_FILE\s+FILE:\s*([a-zA-Z0-9_\-./\\]+\.[a-zA-Z]{1,10})\s*---\s*CONTENT:\s*([\s\S]*?)\n```',
            content,
            re.IGNORECASE
        )
        if op_blocks:
            file_blocks = [(path, None, None, code) for path, code in op_blocks]
            print(f"[FRONTEND] Matched OPERATION:WRITE_FILE format ({len(file_blocks)} files)")
        else:
            file_blocks = None
        
        # Handle OPERATION: MKDIR directives
        mkdir_blocks = re.findall(
            r'```[\t ]*OPERATION:\s*MKDIR\s+DIR:\s*([a-zA-Z0-9_\-./\\ ]+?)\s*\n```',
            content,
            re.IGNORECASE
        )
        for dir_path in mkdir_blocks:
            dir_path = dir_path.strip()
            if dir_path:
                if not (dir_path.startswith(f'{self.frontend_subdir}/') or dir_path.startswith(f'{self.frontend_subdir}\\')):
                    dir_path = f"{self.frontend_subdir}/{dir_path}"
                try:
                    (self.project_root / dir_path).mkdir(parents=True, exist_ok=True)
                except Exception:
                    pass
        
        # Pattern 0.5: Single-block multi-file format (File: path\n====+\ncode)
        if not file_blocks:
            multifile_blocks = re.findall(
                r'File:\s*([a-zA-Z0-9_\-./\\]+\.[a-zA-Z]{1,10})\s*\n={2,}\n([\s\S]*?)(?=\n\s*File:\s*[a-zA-Z0-9_\-./\\]+\.[a-zA-Z]{1,10}\s*\n={2,}|\n```|$)',
                content,
                re.IGNORECASE
            )
            if multifile_blocks:
                file_blocks = [(path, None, None, code) for path, code in multifile_blocks]
                print(f"[FRONTEND] Matched multi-file single-block format ({len(file_blocks)} files)")
        
        # Multiple regex patterns to catch different file marker formats
        # Pattern 1: Standard File: markers in comments INSIDE code block
        if not file_blocks:
            file_blocks = re.findall(
            r'```(?:[\w+-]+)?\n(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+)\s*\*/|(?://|#|--)\s*File:\s*([^\n]+))\n([\s\S]*?)```',
            content,
            re.IGNORECASE
        )
        
        # Pattern 1.5: File: marker BEFORE code block with any comment prefix
        # Allows optional blank line between marker and code fence
        if file_blocks is not None and not file_blocks:
            file_blocks = None
        if not file_blocks:
            file_blocks = re.findall(
                r'(?:^|\n)(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+?)\s*\*/|(?://|#|--)\s*File:\s*([^\n]+?))\s*\n\n?```(?:[\w+-]+)?\n([\s\S]*?)```',
                content,
                re.IGNORECASE
            )
        
        # Pattern 1.6: Markdown-style headers: **File: path** or **`path`** or ### File: path
        if not file_blocks:
            file_blocks = re.findall(
                r'(?:^|\n)(?:\*{1,2}`?(?:File:\s*)?([a-zA-Z0-9_\-./\\]+\.[a-zA-Z]{1,5})`?\*{1,2}|###?\s+(?:File:\s*)?([a-zA-Z0-9_\-./\\]+\.[a-zA-Z]{1,5}))\s*:?\s*\n\n?```(?:[\w+-]+)?\n([\s\S]*?)```',
                content,
                re.IGNORECASE
            )
            if file_blocks:
                file_blocks = [(p1 or p2, None, None, code) for p1, p2, code in file_blocks]
        
        # Pattern 1c: File: marker BEFORE code block without comment prefix
        if not file_blocks:
            file_blocks = re.findall(
                r'(?:^|\n)File:\s*([a-zA-Z0-9_\-/\\\.]+\.[a-zA-Z]+)\s*\n```(?:[\w+-]+)?\n([\s\S]*?)```',
                content,
                re.IGNORECASE
            )
            if file_blocks:
                file_blocks = [(path, None, None, file_content) for path, file_content in file_blocks]
        
        # Pattern 2: File path on first line after code block start
        if not file_blocks:
            file_blocks = re.findall(
                r'```(?:[\w+-]+)?\n([a-zA-Z0-9_\-/\\\.]+\.[a-zA-Z]+)\n([\s\S]*?)```',
                content
            )
            # Convert to same format as pattern 1
            file_blocks = [(None, None, path, file_content) for path, file_content in file_blocks]
        
        for match in file_blocks:
            path = match[0] or match[1] or match[2]
            file_content = match[3]
            if path:
                path = path.strip()
                
                # CRITICAL FIX: Clean trailing markdown artifacts from file content
                file_content = file_content.strip()
                # Remove trailing markdown artifacts that corrupt code files
                file_content = re.sub(r'\n\s*```\s*$', '', file_content)  # Remove trailing ```
                file_content = re.sub(r'\n\s*---\s*$', '', file_content)  # Remove trailing ---
                file_content = re.sub(r'\n\s*```\s*\n\s*---\s*$', '', file_content)  # Remove trailing ``` followed by ---
                file_content = re.sub(r'\n\s*```\s*[\w\-]*\s*$', '', file_content)  # Remove trailing ``` with language specifier
                file_content = file_content.rstrip()  # Final cleanup of whitespace
                
                # FIX: Enforce TypeScript extensions when use_typescript is True
                # Convert .js -> .ts and .jsx -> .tsx for React/TypeScript projects
                if use_typescript:
                    # Skip config files that should remain .js (tailwind.config.js, etc.)
                    config_js_files = ['tailwind.config.js', 'postcss.config.js', 'vite.config.js',
                                       'next.config.js', '.eslintrc.js', 'jest.config.js']
                    is_config_file = any(config_name in path for config_name in config_js_files)
                    
                    if not is_config_file:
                        # Convert .jsx to .tsx for React components
                        if path.endswith('.jsx'):
                            path = path[:-4] + '.tsx'
                            print(f"[FRONTEND] Converted .jsx to .tsx: {path}")
                        # Convert .js to .ts for TypeScript files (but not config files)
                        elif path.endswith('.js') and not path.endswith('.d.ts'):
                            # Check if it's a React component (has JSX-like content)
                            if 'React' in file_content or 'jsx' in file_content.lower() or 'tsx' in file_content.lower():
                                path = path[:-3] + '.tsx'
                            else:
                                path = path[:-3] + '.ts'
                            print(f"[FRONTEND] Converted .js to TypeScript: {path}")
                
                # Normalize path to use frontend subdir
                # If path already starts with frontend_subdir, use as-is
                if path.startswith(f'{self.frontend_subdir}/') or path.startswith(f'{self.frontend_subdir}\\'):
                    normalized_path = path
                # If path starts with 'src/', prepend frontend subdir
                elif path.startswith('src/') or path.startswith('src\\'):
                    normalized_path = f"{self.frontend_subdir}/{path}"
                else:
                    # For other paths (like package.json at root), prepend frontend subdir
                    normalized_path = f"{self.frontend_subdir}/{path}"
                
                # Skip files already written by streaming extraction
                if normalized_path in self.all_materialized_files:
                    materialized.append(normalized_path)
                    continue
                
                # Signal file start to tracker (vibe-coding style)
                if self.tracker:
                    try:
                        self.tracker.file_started(normalized_path)
                    except Exception:
                        pass
                
                file_path = self.project_root / normalized_path
                file_path.parent.mkdir(parents=True, exist_ok=True)
                file_path.write_text(file_content, encoding='utf-8')
                materialized.append(normalized_path)
                self.all_materialized_files.add(normalized_path)
                
                # Signal file complete to tracker (vibe-coding style)
                if self.tracker:
                    try:
                        self.tracker.file_completed(normalized_path, file_content, size=len(file_content))
                    except Exception:
                        pass
        
        # Validation: log warnings when extraction produces 0 files (don't hard-fail here;
        # _validate_phase + _recover_phase handle that downstream)
        if not materialized:
            has_code_blocks = bool(re.search(r'```[\w+-]*\n', content))
            has_read_file_only = bool(re.search(r'OPERATION:\s*READ_FILE', content)) and \
                not bool(re.search(r'OPERATION:\s*WRITE_FILE', content)) and \
                not bool(re.search(r'(?://|#|--|/\*|<!--)\s*File:\s*\S+', content))
            if has_read_file_only:
                print(f"[FRONTEND] WARNING: Phase {phase.value} produced only READ_FILE operations (model confused protocol)")
            elif has_code_blocks:
                has_markers = bool(re.search(r'(?://|#|--|/\*|<!--)\s*File:\s*\S+', content)) or \
                    bool(re.search(r'OPERATION:\s*WRITE_FILE', content))
                if has_markers:
                    print(f"[FRONTEND] WARNING: Phase {phase.value} has File: markers but 0 files extracted — possible regex issue")
                    print(f"[FRONTEND] Content length: {len(content)} chars. First 300: {content[:300]}")
                else:
                    print(f"[FRONTEND] WARNING: Phase {phase.value} has code blocks but no File: markers ({len(content)} chars)")
            else:
                print(f"[FRONTEND] WARNING: Phase {phase.value} produced no code blocks ({len(content)} chars)")
        
        print(f"[FRONTEND] Materialized {len(materialized)} files from phase {phase.value}")
        return materialized
    
    def _validate_phase(
        self,
        phase: FrontendPhase,
        result: Dict[str, Any]
    ) -> List[str]:
        """Validate output of a frontend phase - 7 phases"""
        errors = []
        
        if not result.get('success', False):
            errors.append(f"Phase {phase.value} did not complete successfully")
            return errors
        
        materialized = result.get('materialized_files', [])
        
        # Phase-specific validation for 7 phases
        if phase == FrontendPhase.PROJECT_SETUP:
            # Check for essential config files in frontend directory
            if not (self.frontend_root / 'package.json').exists():
                errors.append("Missing package.json - project setup phase incomplete")
        
        elif phase == FrontendPhase.ARCHITECTURE:
            # Check for essential structure files
            if not any('App.tsx' in f or 'main.tsx' in f for f in materialized):
                app_path = self.frontend_src / 'App.tsx'
                if not app_path.exists():
                    errors.append("Missing App.tsx - architecture phase incomplete")
        
        elif phase == FrontendPhase.UI_COMPONENTS:
            # Check for UI component files
            if not any('components/ui' in f or 'components/' in f for f in materialized):
                # Check if they exist from previous runs
                ui_path = self.frontend_src / 'components' / 'ui'
                if not ui_path.exists() or not list(ui_path.glob('*.tsx')) if ui_path.exists() else True:
                    errors.append("No UI components were generated")
        
        elif phase == FrontendPhase.LAYOUT:
            # Check for layout files
            has_layout = any('Layout' in f or 'Header' in f or 'Sidebar' in f for f in materialized)
            if not has_layout:
                layout_path = self.frontend_src / 'components' / 'Layout.tsx'
                if not layout_path.exists():
                    errors.append("No layout components were generated")
        
        elif phase == FrontendPhase.PAGES_CORE:
            # Check for core page files
            src_pages = self.frontend_src / 'pages'
            has_pages = any('pages/' in f for f in materialized)
            if not has_pages:
                if src_pages.exists() and list(src_pages.glob('**/*.tsx')):
                    pass  # Pages exist from previous run
                else:
                    errors.append("No core page components were generated")
        
        elif phase == FrontendPhase.PAGES_AUTH:
            # Check for auth page files
            has_auth = any(
                token in f
                for f in materialized
                for token in ('Login', 'Register', 'Profile', 'Forgot', 'Reset')
            )
            if not has_auth:
                src_pages = self.frontend_src / 'pages'
                auth_page_exists = False
                if src_pages.exists():
                    auth_page_exists = any(
                        (src_pages / candidate).exists()
                        for candidate in (
                            'Login.tsx',
                            'Register.tsx',
                            'Profile.tsx',
                            'ForgotPassword.tsx',
                            'ResetPassword.tsx',
                        )
                    )
                if not auth_page_exists:
                    errors.append("No auth page components were generated")
        
        elif phase == FrontendPhase.STYLING_INTEGRATION:
            # Check for styling files
            has_styling = any('.css' in f or 'STYLING_MANIFEST' in f or 'FRONTEND_MANIFEST' in f for f in materialized)
            if not has_styling:
                errors.append("No styling files were generated")
        
        return errors
    
    def _recover_phase(
        self,
        phase: FrontendPhase,
        errors: List[str],
        context: Dict[str, Any]
    ):
        """Attempt to recover from phase validation errors - 7 phases"""
        print(f"[FRONTEND] Attempting recovery for phase {phase.value}...")
        
        # For project setup, create minimal configs
        if phase == FrontendPhase.PROJECT_SETUP:
            self._create_minimal_project_setup(context.get('tech_stack', {}))
        # For architecture, create entry points based on framework
        elif phase == FrontendPhase.ARCHITECTURE:
            self._create_minimal_architecture(context.get('tech_stack', {}))
        # For UI components, create minimal fallbacks
        elif phase == FrontendPhase.UI_COMPONENTS:
            self._create_minimal_ui_components(context.get('tech_stack', {}))
        # For layout, create minimal layout
        elif phase == FrontendPhase.LAYOUT:
            self._create_minimal_layout(context.get('tech_stack', {}))
        # For core pages, create minimal pages
        elif phase == FrontendPhase.PAGES_CORE:
            self._create_minimal_pages_core(context.get('tech_stack', {}))
        # For auth pages, create minimal auth pages
        elif phase == FrontendPhase.PAGES_AUTH:
            self._create_minimal_pages_auth(context.get('tech_stack', {}))
        # For styling, create minimal styles
        elif phase == FrontendPhase.STYLING_INTEGRATION:
            self._create_minimal_styling(context.get('tech_stack', {}))
    
    def _create_minimal_architecture(self, tech_stack: Dict[str, Any]):
        """Create minimal architecture/entry point files based on frontend framework"""
        framework = tech_stack.get('frontend_framework', 'react')
        use_ts = tech_stack.get('use_typescript', True)
        
        print(f"[FRONTEND] Creating minimal architecture for {framework}...")
        
        if framework == 'angular':
            # Create Angular entry points
            app_dir = self.frontend_src / 'app'
            app_dir.mkdir(parents=True, exist_ok=True)
            
            # app.component.ts
            app_component = '''import { Component } from '@angular/core';
import { RouterOutlet } from '@angular/router';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [RouterOutlet],
  template: `<router-outlet></router-outlet>`
})
export class AppComponent {
  title = 'app';
}
'''
            self._tracked_write(app_dir / 'app.component.ts', app_component, f'{self.frontend_subdir}/src/app/app.component.ts')
            
            # app.module.ts
            app_module = '''import { NgModule } from '@angular/core';
import { BrowserModule } from '@angular/platform-browser';
import { RouterModule } from '@angular/router';
import { AppComponent } from './app.component';

@NgModule({
  declarations: [],
  imports: [
    BrowserModule,
    RouterModule.forRoot([])
  ],
  providers: [],
  bootstrap: [AppComponent]
})
export class AppModule { }
'''
            self._tracked_write(app_dir / 'app.module.ts', app_module, f'{self.frontend_subdir}/src/app/app.module.ts')
            
            # main.ts
            main_ts = '''import { platformBrowserDynamic } from '@angular/platform-browser-dynamic';
import { AppModule } from './app/app.module';

platformBrowserDynamic().bootstrapModule(AppModule)
  .catch(err => console.error(err));
'''
            self._tracked_write(self.frontend_src / 'main.ts', main_ts, f'{self.frontend_subdir}/src/main.ts')
            
            print("[FRONTEND] Created Angular entry points")
            
        elif framework == 'vue':
            # Create Vue entry points
            src_dir = self.frontend_src
            src_dir.mkdir(parents=True, exist_ok=True)
            
            # App.vue
            app_vue = '''<template>
  <div id="app">
    <router-view />
  </div>
</template>

<script setup lang="ts">
// App root component
</script>

<style>
#app {
  font-family: Avenir, Helvetica, Arial, sans-serif;
}
</style>
'''
            self._tracked_write(src_dir / 'App.vue', app_vue, f'{self.frontend_subdir}/src/App.vue')
            
            # main.ts
            main_ts = '''import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: []
})

const app = createApp(App)
app.use(router)
app.mount('#app')
'''
            self._tracked_write(src_dir / 'main.ts', main_ts, f'{self.frontend_subdir}/src/main.ts')
            
            print("[FRONTEND] Created Vue entry points")
            
        else:
            # React entry points (default)
            src_dir = self.frontend_src
            src_dir.mkdir(parents=True, exist_ok=True)
            
            ext = 'tsx' if use_ts else 'jsx'
            
            # App.tsx/App.jsx
            app_content = f'''{'import React from "react";' if framework == 'react' else ''}

export function App() {{
  return (
    <div className="app">
      <h1>Welcome to the App</h1>
    </div>
  );
}}

export default App;
'''
            self._tracked_write(src_dir / f'App.{ext}', app_content, f'{self.frontend_subdir}/src/App.{ext}')
            
            # main.tsx/main.jsx
            main_content = f'''{'import React from "react";' if framework == 'react' else ''}
import ReactDOM from "react-dom/client";
import App from "./App";
import "./index.css";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
'''
            self._tracked_write(src_dir / f'main.{ext}', main_content, f'{self.frontend_subdir}/src/main.{ext}')
            
            print("[FRONTEND] Created React entry points")
    
    def _create_minimal_styling(self, tech_stack: Dict[str, Any]):
        """Create minimal styling files as fallback"""
        src_dir = self.frontend_src
        src_dir.mkdir(parents=True, exist_ok=True)
        
        # Create index.css
        index_css = '''/* Global Styles */
@tailwind base;
@tailwind components;
@tailwind utilities;

:root {
  --primary-color: #3b82f6;
  --secondary-color: #64748b;
  --background: #ffffff;
  --foreground: #0f172a;
}

body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen,
    Ubuntu, Cantarell, 'Open Sans', 'Helvetica Neue', sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

* {
  box-sizing: border-box;
}

.container {
  max-width: 1200px;
  margin: 0 auto;
  padding: 0 1rem;
}
'''
        self._tracked_write(src_dir / 'index.css', index_css, f'{self.frontend_subdir}/src/index.css')
        print("[FRONTEND] Created minimal index.css")
    
    def _create_minimal_project_setup(self, tech_stack: Dict[str, Any]):
        """Create minimal project setup files as fallback"""
        framework = tech_stack.get('frontend_framework', 'react')
        
        # Minimal package.json
        package_json = {
            "name": "app",
            "version": "1.0.0",
            "type": "module",
            "scripts": {
                "dev": "vite",
                "build": "tsc && vite build",
                "preview": "vite preview"
            },
            "dependencies": {
                "react": "^18.2.0",
                "react-dom": "^18.2.0"
            },
            "devDependencies": {
                "@types/react": "^18.2.0",
                "@types/react-dom": "^18.2.0",
                "typescript": "^5.8.0",
                "vite": "^5.0.0",
                "@vitejs/plugin-react": "^4.0.0"
            }
        }
        
        self.frontend_root.mkdir(parents=True, exist_ok=True)
        self._tracked_write(self.frontend_root / 'package.json', json.dumps(package_json, indent=2), f'{self.frontend_subdir}/package.json')
        print("[FRONTEND] Created minimal package.json")
        
        # Minimal tsconfig.json
        tsconfig = {
            "compilerOptions": {
                "target": "ES2020",
                "useDefineForClassFields": True,
                "lib": ["ES2020", "DOM", "DOM.Iterable"],
                "module": "ESNext",
                "skipLibCheck": True,
                "moduleResolution": "bundler",
                "allowImportingTsExtensions": True,
                "resolveJsonModule": True,
                "isolatedModules": True,
                "noEmit": True,
                "jsx": "react-jsx",
                "strict": True,
                "noUnusedLocals": True,
                "noUnusedParameters": True,
                "noFallthroughCasesInSwitch": True,
                "baseUrl": ".",
                "paths": {
                    "@/*": ["src/*"]
                }
            },
            "include": ["src"],
            "references": [{"path": "./tsconfig.node.json"}]
        }
        self._tracked_write(self.frontend_root / 'tsconfig.json', json.dumps(tsconfig, indent=2), f'{self.frontend_subdir}/tsconfig.json')
        print("[FRONTEND] Created minimal tsconfig.json")
    
    def _create_minimal_ui_components(self, tech_stack: Dict[str, Any]):
        """Create minimal UI components as fallback"""
        framework = tech_stack.get('frontend_framework', 'react')
        use_tsx = tech_stack.get('use_typescript', True)
        ext = 'tsx' if use_tsx else 'jsx'
        
        ui_dir = self.frontend_src / 'components' / 'ui'
        ui_dir.mkdir(parents=True, exist_ok=True)
        
        # Minimal Button
        button_content = f"""{'import React from "react";' if framework == 'react' else ''}

interface ButtonProps{'' if not use_tsx else ''} {{
  children: React.ReactNode;
  variant?: 'primary' | 'secondary' | 'outline';
  onClick?: () => void;
  className?: string;
}}

export const Button: React.FC<ButtonProps> = ({{
  children,
  variant = 'primary',
  onClick,
  className = ''
}}) => {{
  const baseStyles = "px-4 py-2 rounded-lg font-medium transition-all duration-200";
  const variants = {{
    primary: "bg-blue-600 text-white hover:bg-blue-700",
    secondary: "bg-gray-200 text-gray-800 hover:bg-gray-300",
    outline: "border-2 border-blue-600 text-blue-600 hover:bg-blue-50"
  }};
  
  return (
    <button
      onClick={{onClick}}
      className={{`${{baseStyles}} ${{variants[variant]}} ${{className}}`}}
    >
      {{children}}
    </button>
  );
}};
"""
        self._tracked_write(ui_dir / f'Button.{ext}', button_content, f'{self.frontend_subdir}/src/components/ui/Button.{ext}')
        print(f"[FRONTEND] Created minimal Button.{ext}")
        
        # Minimal Card
        card_content = f"""{'import React from "react";' if framework == 'react' else ''}

interface CardProps{'' if not use_tsx else ''} {{
  children: React.ReactNode;
  className?: string;
}}

export const Card: React.FC<CardProps> = ({{
  children,
  className = ''
}}) => {{
  return (
    <div className={{`bg-white rounded-xl shadow-lg p-6 ${{className}}`}}>
      {{children}}
    </div>
  );
}};
"""
        self._tracked_write(ui_dir / f'Card.{ext}', card_content, f'{self.frontend_subdir}/src/components/ui/Card.{ext}')
        print(f"[FRONTEND] Created minimal Card.{ext}")
    
    def _create_minimal_layout(self, tech_stack: Dict[str, Any]):
        """Create minimal layout components as fallback"""
        use_tsx = tech_stack.get('use_typescript', True)
        ext = 'tsx' if use_tsx else 'jsx'
        
        layout_dir = self.frontend_src / 'components'
        layout_dir.mkdir(parents=True, exist_ok=True)
        
        # Minimal Layout
        layout_content = f"""{'import React from "react";' if tech_stack.get('frontend_framework') == 'react' else ''}

interface LayoutProps{'' if not use_tsx else ''} {{
  children: React.ReactNode;
}}

export const Layout: React.FC<LayoutProps> = ({{
  children
}}) => {{
  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white shadow-sm">
        <nav className="max-w-7xl mx-auto px-4 py-4">
          <h1 className="text-xl font-bold">App</h1>
        </nav>
      </header>
      <main className="max-w-7xl mx-auto px-4 py-8">
        {{children}}
      </main>
      <footer className="bg-white border-t mt-auto">
        <div className="max-w-7xl mx-auto px-4 py-4 text-center text-gray-600">
          © 2024 App. All rights reserved.
        </div>
      </footer>
    </div>
  );
}};
"""
        self._tracked_write(layout_dir / f'Layout.{ext}', layout_content, f'{self.frontend_subdir}/src/components/Layout.{ext}')
        print(f"[FRONTEND] Created minimal Layout.{ext}")
    
    def _create_minimal_pages_core(self, tech_stack: Dict[str, Any]):
        """Create minimal core pages as fallback"""
        use_tsx = tech_stack.get('use_typescript', True)
        ext = 'tsx' if use_tsx else 'jsx'
        
        pages_dir = self.frontend_src / 'pages'
        pages_dir.mkdir(parents=True, exist_ok=True)
        
        # Minimal Home page - MUST use default export for React Router compatibility
        home_content = f"""{'import React from "react";' if tech_stack.get('frontend_framework') == 'react' else ''}

const Home: React.FC = () => {{
  return (
    <div className="container mx-auto px-4 py-8">
      <h1 className="text-3xl font-bold mb-4">Welcome</h1>
      <p className="text-gray-600">Welcome to the application.</p>
    </div>
  );
}};

export default Home;
"""
        self._tracked_write(pages_dir / f'Home.{ext}', home_content, f'{self.frontend_subdir}/src/pages/Home.{ext}')
        print(f"[FRONTEND] Created minimal Home.{ext}")
        
        # Minimal NotFound page - MUST use default export
        notfound_content = f"""{'import React from "react";' if tech_stack.get('frontend_framework') == 'react' else ''}

const NotFound: React.FC = () => {{
  return (
    <div className="container mx-auto px-4 py-8 text-center">
      <h1 className="text-4xl font-bold mb-4">404</h1>
      <p className="text-gray-600">Page not found.</p>
    </div>
  );
}};

export default NotFound;
"""
        self._tracked_write(pages_dir / f'NotFound.{ext}', notfound_content, f'{self.frontend_subdir}/src/pages/NotFound.{ext}')
        print(f"[FRONTEND] Created minimal NotFound.{ext}")
    
    def _create_minimal_pages_auth(self, tech_stack: Dict[str, Any]):
        """Create minimal auth pages as fallback"""
        use_tsx = tech_stack.get('use_typescript', True)
        ext = 'tsx' if use_tsx else 'jsx'
        
        pages_dir = self.frontend_src / 'pages'
        pages_dir.mkdir(parents=True, exist_ok=True)
        
        # Minimal Login page - MUST use default export for React Router compatibility
        login_content = f"""{'import React, {{ useState }} from "react";' if tech_stack.get('frontend_framework') == 'react' else ''}

const Login: React.FC = () => {{
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');

  const handleSubmit = (e: React.FormEvent) => {{
    e.preventDefault();
    console.log('Login:', {{ email }});
  }};

  return (
    <div className="container mx-auto px-4 py-8 max-w-md">
      <h1 className="text-2xl font-bold mb-6">Login</h1>
      <form onSubmit={{handleSubmit}} className="space-y-4">
        <input
          type="email"
          value={{email}}
          onChange={{(e) => setEmail(e.target.value)}}
          placeholder="Email"
          className="w-full px-4 py-2 border rounded-lg"
        />
        <input
          type="password"
          value={{password}}
          onChange={{(e) => setPassword(e.target.value)}}
          placeholder="Password"
          className="w-full px-4 py-2 border rounded-lg"
        />
        <button type="submit" className="w-full bg-blue-600 text-white py-2 rounded-lg">
          Login
        </button>
      </form>
    </div>
  );
}};

export default Login;
"""
        self._tracked_write(pages_dir / f'Login.{ext}', login_content, f'{self.frontend_subdir}/src/pages/Login.{ext}')
        print(f"[FRONTEND] Created minimal Login.{ext}")
    
    def _generate_manifest(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Generate final FRONTEND_MANIFEST.json combining all phases"""
        
        manifest = {
            "version": "1.0.0",
            "generated_at": datetime.now().isoformat(),
            "tech_stack": context.get('tech_stack', {}),
            "is_multipage": context.get('is_multipage', False),
            "active_phases": context.get('active_frontend_phases', []),
            "phases": {},
            "files": []
        }
        
        # Add phase summaries
        active_phases = set(context.get('active_frontend_phases', []))
        for phase in FrontendPhase:
            phase_result = context.get(f"{phase.value}_result", {})
            manifest["phases"][phase.value] = {
                "success": phase_result.get("success", False) if phase.value in active_phases else True,
                "files_generated": len(phase_result.get("materialized_files", [])),
                "skipped": phase.value not in active_phases,
            }
        
        # Collect all materialized files
        for file_path in self.all_materialized_files:
            file_full_path = self.project_root / file_path
            if file_full_path.exists():
                manifest["files"].append({
                    "path": file_path,
                    "size": file_full_path.stat().st_size,
                    "modified": datetime.fromtimestamp(file_full_path.stat().st_mtime).isoformat()
                })
        
        # Write manifest
        manifest_path = self.project_root / ".artifacts" / "coding" / "FRONTEND_MANIFEST.json"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        
        print(f"[FRONTEND] Generated FRONTEND_MANIFEST.json with {len(manifest['files'])} files")
        
        return manifest


def detect_tech_stack(user_prompt: str) -> Dict[str, Any]:
    """
    Detect technology stack from user prompt.
    
    Args:
    user_prompt: Natural language project description
    
    Returns:
        Dict with frontend_framework, css_framework, backend_framework, and other tech details
    """
    prompt_lower = user_prompt.lower()
    
    tech_stack = {
        'frontend_framework': 'react',  # DEFAULT to React for modern full-stack apps
        'css_framework': 'tailwind',  # DEFAULT to Tailwind for modern apps
        'backend_framework': 'nestjs',  # Default to NestJS for fullstack
        'backend_language': 'TypeScript',  # Default backend language
        'use_typescript': True,  # DEFAULT to TypeScript for modern apps
        'use_react': True,  # DEFAULT to React for modern apps
        'use_vue': False,
        'use_angular': False,
        'use_nextjs': False,
        'use_tailwind': True,  # DEFAULT to Tailwind
        'use_bootstrap': False,
        'use_sass': False
    }
    
    # Detect React (explicit mention keeps it as React)
    react_keywords = ['react', 'reactjs', 'react.js', 'react js', 'jsx', 'tsx']
    for keyword in react_keywords:
        if keyword in prompt_lower:
            tech_stack['use_react'] = True
            tech_stack['frontend_framework'] = 'react'
            print(f"[FRONTEND] React framework detected (keyword: '{keyword}')")
            break
    
    # Detect Next.js (implies React)
    nextjs_keywords = ['next.js', 'nextjs', 'next js']
    for keyword in nextjs_keywords:
        if keyword in prompt_lower:
            tech_stack['use_nextjs'] = True
            tech_stack['use_react'] = True
            tech_stack['frontend_framework'] = 'nextjs'
            print(f"[FRONTEND] Next.js framework detected (keyword: '{keyword}')")
            break
    
    # Detect Vue (overrides React default)
    vue_keywords = ['vue', 'vuejs', 'vue.js', 'vue js', 'nuxt']
    for keyword in vue_keywords:
        if keyword in prompt_lower:
            tech_stack['use_vue'] = True
            tech_stack['use_react'] = False  # Override React default
            tech_stack['frontend_framework'] = 'vue'
            print(f"[FRONTEND] Vue framework detected (keyword: '{keyword}')")
            break
    
    # Detect Angular (overrides React default)
    # Note: 'ng' is too short and matches substrings like 'single', so use word boundary
    angular_keywords = ['angular', '@angular']
    for keyword in angular_keywords:
        if keyword in prompt_lower:
            tech_stack['use_angular'] = True
            tech_stack['use_react'] = False  # Override React default
            tech_stack['frontend_framework'] = 'angular'
            print(f"[FRONTEND] Angular framework detected (keyword: '{keyword}')")
            break
    # Also check for 'ng' as a standalone word (not substring)
    if ' ng ' in f' {prompt_lower} ' or prompt_lower.startswith('ng ') or prompt_lower.endswith(' ng'):
        tech_stack['use_angular'] = True
        tech_stack['use_react'] = False
        tech_stack['frontend_framework'] = 'angular'
        print("[FRONTEND] Angular framework detected (keyword: 'ng')")
    
    # Detect Tailwind CSS (already default, but explicit mention confirms)
    tailwind_keywords = ['tailwind', 'tailwindcss', 'tailwind css']
    for keyword in tailwind_keywords:
        if keyword in prompt_lower:
            tech_stack['use_tailwind'] = True
            tech_stack['css_framework'] = 'tailwind'
            print(f"[FRONTEND] Tailwind CSS detected (keyword: '{keyword}')")
            break
    
    # Detect Bootstrap (overrides Tailwind default)
    bootstrap_keywords = ['bootstrap', 'bootstrap css']
    for keyword in bootstrap_keywords:
        if keyword in prompt_lower:
            tech_stack['use_bootstrap'] = True
            tech_stack['use_tailwind'] = False  # Override Tailwind default
            tech_stack['css_framework'] = 'bootstrap'
            print(f"[FRONTEND] Bootstrap CSS detected (keyword: '{keyword}')")
            break
    
    # Detect TypeScript (already default, but explicit mention confirms)
    typescript_keywords = ['typescript', 'ts', '.ts', '.tsx']
    for keyword in typescript_keywords:
        if keyword in prompt_lower:
            tech_stack['use_typescript'] = True
            tech_stack['backend_language'] = 'TypeScript'
            print(f"[FRONTEND] TypeScript detected (keyword: '{keyword}')")
            break
    
    # Detect SASS/SCSS
    sass_keywords = ['sass', 'scss', 'sass css']
    for keyword in sass_keywords:
        if keyword in prompt_lower:
            tech_stack['use_sass'] = True
            print(f"[FRONTEND] SASS/SCSS detected (keyword: '{keyword}')")
            break
    
    # Detect Backend Framework
    # NestJS
    nestjs_keywords = ['nestjs', 'nest.js', 'nest js']
    for keyword in nestjs_keywords:
        if keyword in prompt_lower:
            tech_stack['backend_framework'] = 'nestjs'
            tech_stack['backend_language'] = 'TypeScript'
            print(f"[FRONTEND] NestJS backend detected (keyword: '{keyword}')")
            break
    
    # Express with TypeScript
    express_ts_keywords = ['express typescript', 'express ts', 'express.js typescript']
    for keyword in express_ts_keywords:
        if keyword in prompt_lower:
            tech_stack['backend_framework'] = 'express-typescript'
            tech_stack['backend_language'] = 'TypeScript'
            print(f"[FRONTEND] Express TypeScript backend detected (keyword: '{keyword}')")
            break
    
    # FastAPI (Python)
    fastapi_keywords = ['fastapi', 'fast api', 'python backend', 'python api']
    for keyword in fastapi_keywords:
        if keyword in prompt_lower:
            tech_stack['backend_framework'] = 'fastapi'
            tech_stack['backend_language'] = 'Python'
            print(f"[FRONTEND] FastAPI/Python backend detected (keyword: '{keyword}')")
            break
    
    # Django (Python)
    django_keywords = ['django', 'django rest', 'django api']
    for keyword in django_keywords:
        if keyword in prompt_lower:
            tech_stack['backend_framework'] = 'django'
            tech_stack['backend_language'] = 'Python'
            print(f"[FRONTEND] Django backend detected (keyword: '{keyword}')")
            break
    
    return tech_stack


def detect_multipage_requirement(user_prompt: str) -> bool:
    """
    Detect if the user wants a multipage website.
    
    Args:
        user_prompt: Natural language project description
        
    Returns:
        Boolean indicating if multipage is required
    """
    prompt_lower = user_prompt.lower()
    
    multipage_keywords = [
        'multipage', 'multi-page', 'multi page', 'multiple pages',
        'multiple page', 'several pages', 'many pages',
        'pages:', 'pages include', 'different pages'
    ]
    
    for keyword in multipage_keywords:
        if keyword in prompt_lower:
            print(f"[FRONTEND] Multipage requirement detected (keyword: '{keyword}')")
            return True
    
    return False


def build_tech_stack_description(tech_stack: Dict[str, Any]) -> str:
    """Build a human-readable technology stack description"""
    lines = []
    
    frontend_framework = tech_stack.get('frontend_framework', 'vanilla')
    css_framework = tech_stack.get('css_framework', 'custom')
    
    # Frontend framework
    if frontend_framework == 'react':
        lines.append("- **Frontend Framework**: React (with JSX)")
        if tech_stack.get('use_nextjs'):
            lines.append("- **Meta Framework**: Next.js (React with SSR/SSG)")
    elif frontend_framework == 'vue':
        lines.append("- **Frontend Framework**: Vue.js")
    elif frontend_framework == 'angular':
        lines.append("- **Frontend Framework**: Angular")
    else:
        lines.append("- **Frontend Framework**: Vanilla JavaScript (no framework)")
    
    # CSS framework
    if css_framework == 'tailwind':
        lines.append("- **CSS Framework**: Tailwind CSS (utility-first)")
    elif css_framework == 'bootstrap':
        lines.append("- **CSS Framework**: Bootstrap")
    else:
        lines.append("- **CSS Framework**: Custom CSS (with CSS variables)")
    
    # TypeScript
    if tech_stack.get('use_typescript'):
        lines.append("- **Language**: TypeScript")
    else:
        lines.append("- **Language**: JavaScript")
    
    # SASS
    if tech_stack.get('use_sass'):
        lines.append("- **CSS Preprocessor**: SASS/SCSS")
    
    return "\n".join(lines)


def build_file_structure(
    frontend_framework: str,
    css_framework: str,
    use_typescript: bool,
    is_multipage: bool
) -> str:
    """Build file structure based on tech stack"""
    ext = 'tsx' if use_typescript and frontend_framework in ['react', 'nextjs'] else ('ts' if use_typescript else 'jsx' if frontend_framework in ['react', 'nextjs'] else 'js')
    
    if frontend_framework == 'nextjs':
        if is_multipage:
            return f"""/
    app/
    layout.tsx          # Root layout
    page.tsx            # Home page
    about/
        page.tsx        # About page
    contact/
        page.tsx        # Contact page
    globals.css         # Global styles
    components/
    Header.tsx          # Navigation header
    Footer.tsx          # Footer component
    ui/                 # Reusable UI components
    public/
    images/             # Static images
    tailwind.config.js      # Tailwind configuration
    package.json            # Dependencies
    next.config.js          # Next.js configuration
"""
        else:
            return f"""/
    app/
    layout.tsx          # Root layout
    page.tsx            # Main page
    globals.css         # Global styles
    components/
    Header.tsx          # Navigation header
    Footer.tsx          # Footer component
    ui/                 # Reusable UI components
    public/
    images/             # Static images
    tailwind.config.js      # Tailwind configuration
    package.json            # Dependencies
    next.config.js          # Next.js configuration
"""
    elif frontend_framework == 'react':
        if is_multipage:
            return f"""/
    src/
    main.{ext}          # Entry point
    App.{ext}           # Main App component
    pages/              # Page components
        Home.{ext}
        About.{ext}
        Contact.{ext}
    components/         # Reusable components
        Header.{ext}
        Footer.{ext}
        ui/
    styles/
        main.css        # Main styles
    public/
    index.html          # HTML template
    package.json            # Dependencies
    vite.config.{ext}       # Build configuration
"""
        else:
            return f"""/
    src/
    main.{ext}          # Entry point
    App.{ext}           # Main App component
    components/         # Reusable components
        Header.{ext}
        Footer.{ext}
        ui/
    styles/
        main.css        # Main styles
    public/
    index.html          # HTML template
    package.json            # Dependencies
    vite.config.{ext}       # Build configuration
"""
    elif frontend_framework == 'vue':
        return f"""/
    src/
    main.{ext}          # Entry point
    App.vue             # Root component
    pages/              # Page components
    components/         # Reusable components
    styles/
        main.css        # Main styles
    public/
    index.html          # HTML template
    package.json            # Dependencies
    vite.config.{ext}       # Build configuration
"""
    else:
        # Vanilla HTML/CSS/JS
        if is_multipage:
            return f"""/
    index.html              # Home page
    about.html              # About page
    contact.html            # Contact page
    css/
        styles.css          # Main stylesheet
    js/
        main.js             # Main JavaScript
    images/                 # Static assets
    assets/                 # Other resources
"""
        else:
            return f"""/
    index.html              # Main entry point
    css/
        styles.css          # Main stylesheet
    js/
        main.js             # Main JavaScript
    images/                 # Static assets
    assets/                 # Other resources
"""
