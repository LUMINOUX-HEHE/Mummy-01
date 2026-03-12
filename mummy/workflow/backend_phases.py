"""
Backend Phases Module for MUMMY Workflow

Contains all backend generation phase logic including:
- Multi-phase backend generation
- Backend validation and recovery
- API contract generation
- Parallel execution for independent phases
- Context caching for repeated content

Extracted from workflow_manager.py for single responsibility principle.
"""

import json
import concurrent.futures
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
import threading

from .state_machine import (
    BackendPhase,
    BACKEND_PHASES_CONFIG,
    WorkflowException,
)
from .agent_operating_contract import (
    build_agent_operating_contract,
    build_workspace_snapshot,
)
from .phase_execution_brief import build_backend_execution_brief
from .phase_dossier import write_phase_dossier
from .phase_todo_batches import build_backend_phase_todo_batches
from .phase_iteration import (
    build_iteration_feedback,
    evaluate_todo_progress,
    format_todo_targets,
    inspect_todo_targets,
    rebuild_todo_batch_payload,
)
from .repo_intelligence import build_repo_intelligence, inspect_repository_files
from ..core.json_response_parser import extract_json_objects
from ..core.validation_gates import ValidationGates

FILE_PATH_PATTERN = r'(?:[a-zA-Z0-9_.-]+[\\/])*[a-zA-Z0-9_.-]+'


class BackendPhaseExecutor:
    """
    Handles execution of backend generation phases.
    
    This class encapsulates all logic for multi-phase backend generation,
    including phase execution, validation, and recovery.
    
    Now features vibe-coding-style file-by-file generation display,
    showing each file being created in real-time like modern AI coding platforms.
    """
    
    # Class-level cache for context summaries (shared across instances)
    _context_cache: Dict[str, str] = {}
    _context_cache_lock = threading.Lock()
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
        config: Dict[str, Any],
        timeout_per_phase: int = 600,
        backend_subdir: str = "backend",
        generation_tracker=None
    ):
        self.project_root = project_root
        self.backend_subdir = backend_subdir
        self.artifact_manager = artifact_manager
        self.ai_interface = ai_interface
        self.config = config
        self.timeout_per_phase = timeout_per_phase
        self.all_materialized_files: set = set()
        self.validation_gates = ValidationGates(config)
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
        display_path = relative_path.replace('\\', '/')
        
        if self.tracker:
            try:
                self.tracker.file_started(display_path)
            except Exception:
                pass
        
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding='utf-8')
        
        if self.tracker:
            try:
                self.tracker.file_completed(display_path, content, size=len(content))
            except Exception:
                pass
        
        self.all_materialized_files.add(relative_path)

    def _build_contract_context_cache_key(self) -> Optional[str]:
        """Build a stable fingerprint for contract artifacts to avoid redundant reads."""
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
        """Load optimized prompt templates once per process."""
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
        """Read generated or requested project files concurrently."""
        unique_paths = list(dict.fromkeys(relative_paths))
        if not unique_paths:
            return {}

        def _read_one(relative_path: str) -> Optional[Tuple[str, str]]:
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
        """Load contract-first planning artifacts for backend generation phases."""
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
            "Generate code from these artifacts, not directly from prose.\n"
            "Do not invent critical-path behavior outside APPSPEC, module-pack, and compiler constraints.\n\n"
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
        model: str,
        provider: str,
        max_tokens: int,
        temperature: float,
        agent_name: str,
        phase_name: str = ""
    ) -> str:
        """
        Stream AI response and extract files in REAL-TIME.
        
        Files appear one-by-one in the terminal as the AI generates them,
        instead of showing nothing for minutes. Falls back to non-streaming
        call_model if streaming fails.
        """
        try:
            from ..core.streaming_file_extractor import StreamingFileExtractor
        except ImportError:
            from mummy.core.streaming_file_extractor import StreamingFileExtractor

        extractor = StreamingFileExtractor(
            project_root=self.project_root,
            tracker=self.tracker,
            frontend_subdir="",
            is_frontend_phase=False,
            phase_name=phase_name,
        )

        try:
            print(f"[BACKEND] ⚡ Starting real-time streaming for {phase_name}...")
            print(f"[BACKEND]   Waiting for AI to start generating...")
            stream = self.ai_interface.call_model_streaming(
                system_prompt=system_prompt,
                user_message=user_message,
                model=model,
                provider=provider,
                max_tokens=max_tokens,
                temperature=temperature,
                agent_name=agent_name,
            )

            first_chunk = True
            for chunk in stream:
                if first_chunk and chunk:
                    print(f"[BACKEND]   ✓ First chunk received! Streaming in progress...")
                    first_chunk = False
                extractor.feed(chunk)

            content = extractor.finalize()

            for fpath in extractor.materialized_files:
                self.all_materialized_files.add(fpath)

            if extractor.files_count > 0:
                print(f"[BACKEND] Streaming extracted {extractor.files_count} files for {phase_name} in {extractor.elapsed:.1f}s")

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
                        print(f"[BACKEND] Injecting {len(file_contents)} requested file contents into retry prompt")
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
                print(f"[BACKEND] ⚠ Streaming produced 0 files — {retry_reason}")
                print(f"[BACKEND] ⚠ Retrying with stronger code-only prompt...")
                
                retry_system = (
                    "🚨 CRITICAL: You MUST output ONLY code files. NO conversation, NO explanations, NO <think> blocks.\n"
                    "🚨 DO NOT use OPERATION: READ_FILE. You CANNOT read files. You must GENERATE all code yourself.\n"
                    "START your response IMMEDIATELY with a code block.\n"
                    "EVERY file MUST have a // File: marker on the FIRST LINE inside the code block.\n"
                    "Use this EXACT format for EVERY file:\n\n"
                    "```typescript\n// File: backend/src/path/to/file.ts\nimport ... // actual code here\n```\n\n"
                    "Or:\n```\nOPERATION: WRITE_FILE\nFILE: backend/src/path/to/file.ts\n---\nCONTENT:\n// actual code\n```\n\n"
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
                    frontend_subdir="",
                    is_frontend_phase=False,
                    phase_name=phase_name,
                )
                try:
                    retry_stream = self.ai_interface.call_model_streaming(
                        system_prompt=retry_system,
                        user_message=retry_user_msg,
                        model=model,
                        provider=provider,
                        max_tokens=max_tokens,
                        temperature=max(temperature, 0.3),
                        agent_name=agent_name,
                    )
                    for chunk in retry_stream:
                        retry_extractor.feed(chunk)
                    retry_content = retry_extractor.finalize()
                    for fpath in retry_extractor.materialized_files:
                        self.all_materialized_files.add(fpath)
                    if retry_extractor.files_count > 0:
                        print(f"[BACKEND] ✓ Retry extracted {retry_extractor.files_count} files ({len(retry_content)} chars)")
                        return retry_content
                    # If streaming retry failed to extract files, try stripping think blocks
                    if retry_content:
                        retry_content = re.sub(r'<think>[\s\S]*?</think>\s*', '', retry_content)
                        if len(retry_content.strip()) > len(content_no_think):
                            print(f"[BACKEND] ✓ Retry produced {len(retry_content)} chars (was {len(content_no_think)})")
                            return retry_content
                except Exception as retry_err:
                    print(f"[BACKEND] ⚠ Streaming retry failed: {retry_err}")
                
                # Final fallback: non-streaming call
                print(f"[BACKEND] Falling back to non-streaming retry...")
                try:
                    response = self.ai_interface.call_model(
                        system_prompt=retry_system,
                        user_message=retry_user_msg,
                        model=model,
                        provider=provider,
                        max_tokens=max_tokens,
                        temperature=max(temperature, 0.3),
                        agent_name=agent_name,
                        timeout=self.timeout_per_phase,
                    )
                    fallback_content = response.get('content', '')
                    if fallback_content:
                        fallback_content = re.sub(r'<think>[\s\S]*?</think>\s*', '', fallback_content)
                        if len(fallback_content.strip()) > len(content_no_think):
                            print(f"[BACKEND] ✓ Non-streaming retry produced {len(fallback_content)} chars")
                            return fallback_content
                except Exception as fb_err:
                    print(f"[BACKEND] ⚠ Non-streaming retry also failed: {fb_err}")

            return content

        except Exception as e:
            print(f"[BACKEND] Streaming failed for {phase_name}: {e}")
            print(f"[BACKEND] Falling back to non-streaming call...")

            response = self.ai_interface.call_model(
                system_prompt=system_prompt,
                user_message=user_message,
                model=model,
                provider=provider,
                max_tokens=max_tokens,
                temperature=temperature,
                agent_name=agent_name,
                timeout=self.timeout_per_phase,
            )
            return response.get('content', '')

    @property
    def backend_root(self) -> Path:
        """Get the backend root directory (project_root/backend_subdir)"""
        return self.project_root / self.backend_subdir
    
    @property
    def backend_src(self) -> Path:
        """Get the backend src directory (project_root/backend_subdir/src)"""
        return self.backend_root / 'src'
    
    def _get_cached_context(self, content: str, max_length: int = 2000) -> str:
        """
        Get cached context summary to avoid re-processing.
        Truncates long content and caches the result.
        """
        if not content:
            return ""
        
        # Create hash key from content
        content_hash = hashlib.md5(content.encode()).hexdigest()
        cache_key = f"{content_hash}_{max_length}"
        
        with self._context_cache_lock:
            if cache_key in self._context_cache:
                return self._context_cache[cache_key]
        
        # Truncate if needed
        result = content[:max_length] if len(content) > max_length else content
        
        # Cache the result
        with self._context_cache_lock:
            self._context_cache[cache_key] = result
        
        return result
    
    def _validate_domain_match(
        self,
        project_description: str,
        generated_files: Dict[str, str]
    ) -> Dict[str, Any]:
        """
        Validate that generated code matches the project domain.
        
        Args:
            project_description: Original project description
            generated_files: Dict of file_path -> file_content
            
        Returns:
            Dict with 'passed', 'score', 'message' keys
        """
        try:
            result = self.validation_gates.validate_domain_match(
                project_description=project_description,
                generated_files=generated_files,
                tech_stack=None
            )
            return {
                "passed": result.passed,
                "score": result.score,
                "message": result.message
            }
        except Exception as e:
            print(f"[BACKEND] Domain validation error: {e}")
            return {
                "passed": True,  # Don't block on validation errors
                "score": 0,
                "message": f"Validation error: {str(e)}"
            }
    
    def _log_domain_mismatch(
        self,
        phase_name: str,
        project_description: str,
        generated_files: Dict[str, str]
    ) -> None:
        """
        Log domain mismatch details for debugging.
        
        Args:
            phase_name: Name of the phase where mismatch occurred
            project_description: Original project description
            generated_files: Dict of file_path -> file_content
        """
        try:
            # Extract key terms from project description
            desc_lower = project_description.lower()
            
            # Extract entity names from generated files
            entities_found = set()
            for file_path, content in generated_files.items():
                # Look for common entity patterns
                import re
                # Match class definitions
                classes = re.findall(r'class\s+(\w+)', content)
                entities_found.update(classes)
                # Match entity decorators
                entities = re.findall(r'@Entity\s*\(\s*[\'"](\w+)[\'"]', content)
                entities_found.update(entities)
            
            print(f"[BACKEND] Domain Mismatch Details for {phase_name}:")
            print(f"  - Project description keywords: {desc_lower[:100]}...")
            print(f"  - Entities found in generated code: {entities_found}")
            
            # Save to artifact for debugging
            mismatch_log = {
                "phase": phase_name,
                "project_description_preview": project_description[:200],
                "entities_found": list(entities_found),
                "timestamp": datetime.now().isoformat()
            }
            self.artifact_manager.write_artifact(
                f"coding/DOMAIN_MISMATCH_{phase_name}.json",
                json.dumps(mismatch_log, indent=2)
            )
        except Exception as e:
            print(f"[BACKEND] Error logging domain mismatch: {e}")
    
    def _extract_models_summary(self, models_files: Dict[str, str]) -> str:
        """
        Extract a summary of models from generated files for inter-phase context.
        
        This is CRITICAL for smaller models (7B-24B params) to understand what
        models exist and generate matching routes/controllers.
        
        Args:
            models_files: Dict of file_path -> file_content
            
        Returns:
            Summary string listing all models and their key properties
        """
        if not models_files:
            return "No models generated yet."
        
        import re
        summary_parts = []
        
        for file_path, content in models_files.items():
            # Skip non-model files
            if 'model' not in file_path.lower() and 'entity' not in file_path.lower() and 'schema' not in file_path.lower():
                continue
            
            # Extract class names
            classes = re.findall(r'(?:export\s+)?class\s+(\w+)', content)
            
            # Extract entity names from decorators
            entities = re.findall(r'@Entity\s*\(\s*[\'"](\w+)[\'"]', content)
            
            # Extract schema names
            schemas = re.findall(r'schema\s*[:=]\s*[\'"]?(\w+)[\'"]?', content, re.IGNORECASE)
            
            # Extract key properties/fields
            properties = re.findall(r'@Column\s*\([^)]*\)\s*\n\s*(?:public\s+)?(\w+)\s*:', content)
            if not properties:
                properties = re.findall(r'@Prop\s*\([^)]*\)\s*\n\s*(?:public\s+)?(\w+)\s*[:=]', content)
            
            if classes or entities:
                model_name = classes[0] if classes else entities[0]
                props_str = f" with properties: {', '.join(properties[:5])}" if properties else ""
                summary_parts.append(f"- {model_name} (from {file_path}){props_str}")
        
        if not summary_parts:
            # Fallback: just list the files
            return f"Model files: {', '.join(models_files.keys())}"
        
        return "Generated Models:\n" + "\n".join(summary_parts)
    
    def _extract_endpoints_summary(self, controllers_files: Dict[str, str]) -> str:
        """
        Extract a summary of API endpoints from generated controller files.
        
        This is CRITICAL for the INTEGRATION phase to generate proper API documentation.
        
        Args:
            controllers_files: Dict of file_path -> file_content
            
        Returns:
            Summary string listing all endpoints with their methods and paths
        """
        if not controllers_files:
            return "No controllers generated yet."
        
        import re
        endpoints = []
        
        for file_path, content in controllers_files.items():
            # Skip non-controller files
            if 'controller' not in file_path.lower() and 'route' not in file_path.lower():
                continue
            
            # Extract @Controller base path
            controller_match = re.search(r'@Controller\s*\(\s*[\'"]([^\'"]+)[\'"]\s*\)', content)
            base_path = controller_match.group(1) if controller_match else ''
            
            # Extract route handlers
            # NestJS style: @Get(), @Post(), @Put(), @Delete(), @Patch()
            route_patterns = [
                (r'@Get\s*\(\s*[\'"]([^\'"]*)[\'"]?\s*\)', 'GET'),
                (r'@Post\s*\(\s*[\'"]([^\'"]*)[\'"]?\s*\)', 'POST'),
                (r'@Put\s*\(\s*[\'"]([^\'"]*)[\'"]?\s*\)', 'PUT'),
                (r'@Delete\s*\(\s*[\'"]([^\'"]*)[\'"]?\s*\)', 'DELETE'),
                (r'@Patch\s*\(\s*[\'"]([^\'"]*)[\'"]?\s*\)', 'PATCH'),
            ]
            
            for pattern, method in route_patterns:
                for match in re.finditer(pattern, content):
                    route_path = match.group(1) if match.group(1) else ''
                    full_path = f"{base_path}/{route_path}".replace('//', '/').rstrip('/')
                    if not full_path.startswith('/'):
                        full_path = '/' + full_path
                    endpoints.append(f"- {method} {full_path} (from {file_path})")
            
            # Express style: router.get('/path', ...), router.post('/path', ...)
            express_patterns = [
                (r'router\.(get)\s*\(\s*[\'"]([^\'"]+)[\'"]', 'GET'),
                (r'router\.(post)\s*\(\s*[\'"]([^\'"]+)[\'"]', 'POST'),
                (r'router\.(put)\s*\(\s*[\'"]([^\'"]+)[\'"]', 'PUT'),
                (r'router\.(delete)\s*\(\s*[\'"]([^\'"]+)[\'"]', 'DELETE'),
                (r'router\.(patch)\s*\(\s*[\'"]([^\'"]+)[\'"]', 'PATCH'),
            ]
            
            for pattern, method in express_patterns:
                for match in re.finditer(pattern, content):
                    route_path = match.group(2)
                    full_path = route_path if route_path.startswith('/') else '/' + route_path
                    endpoints.append(f"- {method} {full_path} (from {file_path})")
        
        if not endpoints:
            return f"Controller files: {', '.join(controllers_files.keys())}"
        
        return "Generated Endpoints:\n" + "\n".join(endpoints)
    
    def _extract_controllers_summary(self, controllers_files: Dict[str, str]) -> str:
        """
        Extract a summary of controllers and their service dependencies.
        
        CRITICAL for the SERVICES phase to know which services to implement!
        
        Args:
            controllers_files: Dict of file_path -> file_content
            
        Returns:
            Summary string listing all controllers and their service dependencies
        """
        if not controllers_files:
            return "No controllers generated yet."
        
        import re
        controllers = []
        
        for file_path, content in controllers_files.items():
            # Skip non-controller files
            if 'controller' not in file_path.lower():
                continue
            
            # Extract controller class name
            controller_match = re.search(r'export\s+class\s+(\w+Controller)', content)
            controller_name = controller_match.group(1) if controller_match else 'UnknownController'
            
            # Extract injected services from constructor
            # Pattern: constructor(private readonly serviceName: ServiceType)
            service_pattern = r'(?:private|protected|public)?\s*(?:readonly\s+)?(\w+Service)\s*[,:]'
            services = re.findall(service_pattern, content)
            
            if services:
                controllers.append(f"- {controller_name} requires: {', '.join(services)}")
            else:
                controllers.append(f"- {controller_name} (no services injected)")
        
        if not controllers:
            return f"Controller files: {', '.join(controllers_files.keys())}"
        
        return "Controllers and their service dependencies:\n" + "\n".join(controllers)
    
    def _extract_services_summary(self, services_files: Dict[str, str]) -> str:
        """
        Extract a summary of services and their methods for integration context.
        
        CRITICAL for the INTEGRATION phase to understand available business logic!
        
        Args:
            services_files: Dict of file_path -> file_content
            
        Returns:
            Summary string listing all services and their key methods
        """
        if not services_files:
            return "No services generated yet."
        
        import re
        services = []
        
        for file_path, content in services_files.items():
            # Skip non-service files
            if 'service' not in file_path.lower():
                continue
            
            # Extract service class name
            service_match = re.search(r'export\s+class\s+(\w+Service)', content)
            service_name = service_match.group(1) if service_match else 'UnknownService'
            
            # Extract public methods
            # Pattern: async methodName(...args): Promise<Type>
            methods = re.findall(r'async\s+(\w+)\s*\([^)]*\)\s*(?::\s*Promise<[^>]+>)?', content)
            
            # Also look for regular methods
            if not methods:
                methods = re.findall(r'(?:public\s+)?(\w+)\s*\([^)]*\)\s*(?::\s*\w+)?', content)
                # Filter out constructor and lifecycle hooks
                methods = [m for m in methods if m not in ['constructor', 'ngOnInit', 'ngOnDestroy', 'ngOnChanges']]
            
            if methods:
                services.append(f"- {service_name}: {', '.join(methods[:8])}")
            else:
                services.append(f"- {service_name} (no methods found)")
        
        if not services:
            return f"Service files: {', '.join(services_files.keys())}"
        
        return "Generated Services:\n" + "\n".join(services)
    
    def _extract_security_summary(self, security_files: Dict[str, str]) -> str:
        """
        Extract a summary of security components for integration context.
        
        CRITICAL for the INTEGRATION phase to understand authentication/authorization!
        
        Args:
            security_files: Dict of file_path -> file_content
            
        Returns:
            Summary string listing all security components
        """
        if not security_files:
            return "No security components generated yet."
        
        import re
        components = []
        
        for file_path, content in security_files.items():
            file_lower = file_path.lower()
            
            # Extract guards
            if 'guard' in file_lower:
                guard_match = re.search(r'export\s+class\s+(\w+Guard)', content)
                if guard_match:
                    components.append(f"- Guard: {guard_match.group(1)}")
            
            # Extract strategies (JWT, Local, etc.)
            if 'strategy' in file_lower:
                strategy_match = re.search(r'export\s+class\s+(\w+Strategy)', content)
                if strategy_match:
                    components.append(f"- Strategy: {strategy_match.group(1)}")
            
            # Extract auth service methods
            if 'auth' in file_lower and 'service' in file_lower:
                auth_match = re.search(r'export\s+class\s+(\w+AuthService)', content)
                if auth_match:
                    methods = re.findall(r'async\s+(\w+)\s*\([^)]*\)', content)
                    methods_str = ', '.join(methods[:5]) if methods else 'no methods'
                    components.append(f"- Auth Service: {auth_match.group(1)} ({methods_str})")
            
            # Extract decorators
            decorators = re.findall(r'@(\w+)\s*\(', content)
            custom_decorators = [d for d in set(decorators) if d not in ['Get', 'Post', 'Put', 'Delete', 'Patch', 'Body', 'Param', 'Query', 'Headers', 'Req', 'Res', 'Next', 'UseGuards', 'UseInterceptors']]
            if custom_decorators:
                components.append(f"- Custom decorators in {file_path}: {', '.join(custom_decorators[:5])}")
        
        if not components:
            return f"Security files: {', '.join(security_files.keys())}"
        
        return "Security Components:\n" + "\n".join(components)
    
    def _extract_entity_types(self, models_files: Dict[str, str]) -> str:
        """
        Extract TypeScript interface definitions from entity/model files.
        
        CRITICAL for generating shared types for frontend consumption!
        
        Args:
            models_files: Dict of file_path -> file_content
            
        Returns:
            TypeScript interfaces extracted from entities
        """
        if not models_files:
            return "No entity types generated yet."
        
        import re
        interfaces = []
        
        for file_path, content in models_files.items():
            # Skip non-model/entity files
            if 'model' not in file_path.lower() and 'entity' not in file_path.lower() and 'schema' not in file_path.lower():
                continue
            
            # Extract class name
            class_match = re.search(r'export\s+class\s+(\w+)', content)
            if not class_match:
                continue
            
            class_name = class_match.group(1)
            
            # Extract properties with types
            # Pattern: propertyName: Type or @Column() propertyName: Type
            properties = []
            
            # TypeORM style properties
            typeorm_props = re.findall(
                r'@Column\s*\([^)]*\)\s*\n\s*(?:public\s+)?(\w+)\s*:\s*(\w+(?:<[^>]+>)?)',
                content
            )
            
            # Mongoose/Schema style properties
            mongoose_props = re.findall(
                r'@Prop\s*\([^)]*\)\s*\n\s*(?:public\s+)?(\w+)\s*:\s*(\w+(?:<[^>]+>)?)',
                content
            )
            
            # Generic TypeScript properties
            generic_props = re.findall(
                r'(?:public\s+)?(\w+)\s*:\s*(string|number|boolean|Date|any|\w+(?:<[^>]+>)?)\s*[;=\n]',
                content
            )
            
            # Combine all found properties
            all_props = list(typeorm_props) + list(mongoose_props) + list(generic_props)
            seen = set()
            for prop_name, prop_type in all_props:
                if prop_name not in seen and prop_name not in ['constructor', 'id', '_id']:
                    seen.add(prop_name)
                    properties.append(f"  {prop_name}: {prop_type};")
            
            if properties:
                interfaces.append(f"export interface {class_name} {{\n" + "\n".join(properties[:15]) + "\n}")
            else:
                interfaces.append(f"// {class_name} - properties not extracted")
        
        if not interfaces:
            return f"Model files: {', '.join(models_files.keys())}"
        
        return "\n\n".join(interfaces)
    
    def _extract_all_api_endpoints(self, controllers_files: Dict[str, str], routes_files: Dict[str, str]) -> str:
        """
        Extract complete API endpoint information with full details.
        
        CRITICAL for generating API documentation and typed clients!
        
        Args:
            controllers_files: Dict of file_path -> file_content
            routes_files: Dict of file_path -> file_content
            
        Returns:
            Detailed endpoint information including methods, paths, and parameters
        """
        import re
        endpoints = []
        
        # Process controllers
        for file_path, content in controllers_files.items():
            if 'controller' not in file_path.lower():
                continue
            
            # Extract @Controller base path
            controller_match = re.search(r'@Controller\s*\(\s*[\'"]([^\'"]+)[\'"]\s*\)', content)
            base_path = controller_match.group(1) if controller_match else ''
            
            # Extract controller class name
            class_match = re.search(r'export\s+class\s+(\w+Controller)', content)
            controller_name = class_match.group(1) if class_match else 'UnknownController'
            
            # Extract route handlers with their methods
            route_patterns = [
                (r'@Get\s*\(\s*[\'"]([^\'"]*)[\'"]?\s*\)', 'GET'),
                (r'@Post\s*\(\s*[\'"]([^\'"]*)[\'"]?\s*\)', 'POST'),
                (r'@Put\s*\(\s*[\'"]([^\'"]*)[\'"]?\s*\)', 'PUT'),
                (r'@Delete\s*\(\s*[\'"]([^\'"]*)[\'"]?\s*\)', 'DELETE'),
                (r'@Patch\s*\(\s*[\'"]([^\'"]*)[\'"]?\s*\)', 'PATCH'),
            ]
            
            for pattern, method in route_patterns:
                for match in re.finditer(pattern, content):
                    route_path = match.group(1) if match.group(1) else ''
                    full_path = f"{base_path}/{route_path}".replace('//', '/').rstrip('/')
                    if not full_path.startswith('/'):
                        full_path = '/' + full_path
                    
                    # Try to find the handler method name
                    remaining_content = content[match.end():]
                    handler_match = re.search(r'async\s+(\w+)\s*\(', remaining_content)
                    handler_name = handler_match.group(1) if handler_match else 'unknown'
                    
                    endpoints.append(f"- {method} {full_path} -> {controller_name}.{handler_name}()")
        
        # Process routes (Express style)
        for file_path, content in routes_files.items():
            if 'route' not in file_path.lower():
                continue
            
            express_patterns = [
                (r'router\.(get)\s*\(\s*[\'"]([^\'"]+)[\'"]', 'GET'),
                (r'router\.(post)\s*\(\s*[\'"]([^\'"]+)[\'"]', 'POST'),
                (r'router\.(put)\s*\(\s*[\'"]([^\'"]+)[\'"]', 'PUT'),
                (r'router\.(delete)\s*\(\s*[\'"]([^\'"]+)[\'"]', 'DELETE'),
                (r'router\.(patch)\s*\(\s*[\'"]([^\'"]+)[\'"]', 'PATCH'),
            ]
            
            for pattern, method in express_patterns:
                for match in re.finditer(pattern, content):
                    route_path = match.group(2)
                    full_path = route_path if route_path.startswith('/') else '/' + route_path
                    endpoints.append(f"- {method} {full_path} (from {file_path})")
        
        if not endpoints:
            return "No API endpoints found."
        
        return "API Endpoints:\n" + "\n".join(endpoints)
    
    def execute_multi_phase(
        self,
        architecture: str,
        design: str,
        tech_stack: Dict[str, Any],
        memory_context: str = "",
        progress_callback=None,
        enable_parallel: bool = True,
        project_description: str = ""
    ) -> Dict[str, Any]:
        """
        Execute backend coding in multiple phases with parallel execution support.
        
        Phases:
        1. MODELS - Data models & schemas (must run first)
        2. ROUTES - API routes/endpoints (depends on MODELS)
        3. CONTROLLERS + MIDDLEWARE - Can run in parallel after ROUTES
        4. INTEGRATION - API contract & frontend integration (depends on all)
        
        Args:
            architecture: Architecture content
            design: Design research content
            tech_stack: Technology stack configuration
            memory_context: Optional memory context for AI
            progress_callback: Optional callback for progress reporting
            enable_parallel: Enable parallel execution for independent phases
            project_description: CRITICAL - The original project description for domain context
            
        Returns:
            Dict with phase results and manifest
        """
        print("[BACKEND] Executing BACKEND CODING (Multi-Phase with Parallel Optimization)...")
        print(f"[BACKEND] DEBUG: enable_parallel={enable_parallel}")
        print(f"[BACKEND] DEBUG: tech_stack={tech_stack}")
        print(f"[BACKEND] DEBUG: project_description={project_description[:100] if project_description else 'None'}...")
        
        # Signal backend generation start via tracker
        if self.tracker:
            try:
                self.tracker.start_generation("Backend API")
            except Exception:
                pass
        
        # Track phase results for context passing
        phase_context = {
            "architecture": architecture,
            "design": design,
            "tech_stack": tech_stack,
            "project_description": project_description,  # CRITICAL: Pass domain context
        }
        ordered_phases = [
            BackendPhase.PROJECT_SETUP,
            BackendPhase.DATABASE,
            BackendPhase.MODELS,
            BackendPhase.ROUTES,
            BackendPhase.CONTROLLERS,
            BackendPhase.SERVICES,
            BackendPhase.MIDDLEWARE,
            BackendPhase.SECURITY,
            BackendPhase.INTEGRATION,
        ]
        
        # Phase 0: PROJECT_SETUP (must run first - creates backend structure)
        print(f"\n[BACKEND] === Backend Phase: {BACKEND_PHASES_CONFIG[BackendPhase.PROJECT_SETUP]['name']} ===")
        phase_context["_phase_progress_callback"] = progress_callback
        phase_context["_active_phase_index"] = ordered_phases.index(BackendPhase.PROJECT_SETUP)
        phase_context["_active_phase_count"] = len(ordered_phases)
        self._record_phase_plan(BackendPhase.PROJECT_SETUP, phase_context)
        if self.tracker:
            try:
                self.tracker.start_phase("backend", "Project Setup")
            except Exception:
                pass
        try:
            project_setup_result = self._execute_phase(BackendPhase.PROJECT_SETUP, phase_context)
            project_setup_result = self._refresh_phase_result_from_disk(BackendPhase.PROJECT_SETUP, project_setup_result)
            phase_context["project_setup_result"] = project_setup_result
            self._validate_phase_or_raise(BackendPhase.PROJECT_SETUP, project_setup_result, phase_context)
            self._record_phase_review(BackendPhase.PROJECT_SETUP, project_setup_result, [])
            if self.tracker:
                try:
                    self.tracker.end_phase("backend", "Project Setup", len(project_setup_result.get('materialized_files', [])))
                except Exception:
                    pass
            if progress_callback:
                progress_callback("backend_coding", 5, "Completed Backend Project Setup")
        except Exception as e:
            print(f"[BACKEND] ERROR in project setup phase: {e}")
            if self.tracker:
                try:
                    self.tracker.end_phase("backend", "Project Setup", 0)
                except Exception:
                    pass
            raise WorkflowException(f"Backend project_setup phase failed: {str(e)}")
        
        # Phase 1: DATABASE (depends on PROJECT_SETUP)
        print(f"\n[BACKEND] === Backend Phase: {BACKEND_PHASES_CONFIG[BackendPhase.DATABASE]['name']} ===")
        phase_context["_phase_progress_callback"] = progress_callback
        phase_context["_active_phase_index"] = ordered_phases.index(BackendPhase.DATABASE)
        phase_context["_active_phase_count"] = len(ordered_phases)
        self._record_phase_plan(BackendPhase.DATABASE, phase_context)
        if self.tracker:
            try:
                self.tracker.start_phase("backend", "Database Configuration & Setup")
            except Exception:
                pass
        try:
            database_result = self._execute_phase(BackendPhase.DATABASE, phase_context)
            database_result = self._refresh_phase_result_from_disk(BackendPhase.DATABASE, database_result)
            phase_context["database_result"] = database_result
            self._validate_phase_or_raise(BackendPhase.DATABASE, database_result, phase_context)
            self._record_phase_review(BackendPhase.DATABASE, database_result, [])
            if self.tracker:
                try:
                    self.tracker.end_phase("backend", "Database Configuration & Setup", len(database_result.get('materialized_files', [])))
                except Exception:
                    pass
            if progress_callback:
                progress_callback("backend_coding", 10, "Completed Database Configuration & Setup")
        except Exception as e:
            print(f"[BACKEND] ERROR in database phase: {e}")
            if self.tracker:
                try:
                    self.tracker.end_phase("backend", "Database Configuration & Setup", 0)
                except Exception:
                    pass
            raise WorkflowException(f"Backend database phase failed: {str(e)}")
        
        # Phase 2: MODELS (depends on PROJECT_SETUP and DATABASE)
        print(f"\n[BACKEND] === Backend Phase: {BACKEND_PHASES_CONFIG[BackendPhase.MODELS]['name']} ===")
        print(f"[BACKEND] DEBUG: Starting MODELS phase execution...")
        phase_context["_phase_progress_callback"] = progress_callback
        phase_context["_active_phase_index"] = ordered_phases.index(BackendPhase.MODELS)
        phase_context["_active_phase_count"] = len(ordered_phases)
        self._record_phase_plan(BackendPhase.MODELS, phase_context)
        if self.tracker:
            try:
                self.tracker.start_phase("backend", "Data Models & Schemas")
            except Exception:
                pass
        try:
            models_result = self._execute_phase(BackendPhase.MODELS, phase_context)
            models_result = self._refresh_phase_result_from_disk(BackendPhase.MODELS, models_result)
            phase_context["models_result"] = models_result
            self._validate_phase_or_raise(BackendPhase.MODELS, models_result, phase_context)
            self._record_phase_review(BackendPhase.MODELS, models_result, [])
            print(f"[BACKEND] DEBUG: MODELS phase completed. success={models_result.get('success')}")
            print(f"[BACKEND] DEBUG: MODELS phase files count={len(models_result.get('materialized_files', []))}")
            
            if self.tracker:
                try:
                    self.tracker.end_phase("backend", "Data Models & Schemas", len(models_result.get('materialized_files', [])))
                except Exception:
                    pass
            
            # CRITICAL: Validate domain match after models phase
            if project_description and models_result.get("files"):
                domain_validation = self._validate_domain_match(
                    project_description,
                    models_result.get("files", {})
                )
                if not domain_validation["passed"]:
                    print(f"[BACKEND] ⚠️ DOMAIN VALIDATION WARNING: {domain_validation['message']}")
                    print(f"[BACKEND] The generated models may not match the project domain!")
            
            if progress_callback:
                progress_callback("backend_coding", 20, "Completed Data Models & Schemas")
        except Exception as e:
            print(f"[BACKEND] DEBUG: MODELS phase EXCEPTION: {type(e).__name__}: {e}")
            print(f"[BACKEND] DEBUG: This will halt all subsequent backend phases!")
            raise WorkflowException(f"Backend models phase failed: {str(e)}")
        
        # Phase 3: ROUTES (depends on MODELS)
        print(f"\n[BACKEND] === Backend Phase: {BACKEND_PHASES_CONFIG[BackendPhase.ROUTES]['name']} ===")
        phase_context["_phase_progress_callback"] = progress_callback
        phase_context["_active_phase_index"] = ordered_phases.index(BackendPhase.ROUTES)
        phase_context["_active_phase_count"] = len(ordered_phases)
        self._record_phase_plan(BackendPhase.ROUTES, phase_context)
        if self.tracker:
            try:
                self.tracker.start_phase("backend", "API Routes & Endpoints")
            except Exception:
                pass
        try:
            routes_result = self._execute_phase(BackendPhase.ROUTES, phase_context)
            routes_result = self._refresh_phase_result_from_disk(BackendPhase.ROUTES, routes_result)
            phase_context["routes_result"] = routes_result
            self._validate_phase_or_raise(BackendPhase.ROUTES, routes_result, phase_context)
            self._record_phase_review(BackendPhase.ROUTES, routes_result, [])
            
            # CRITICAL: Validate domain match after routes phase
            # This catches domain drift where routes don't match the project domain
            if project_description and routes_result.get("files"):
                domain_validation = self._validate_domain_match(
                    project_description, 
                    routes_result.get("files", {})
                )
                if not domain_validation["passed"]:
                    print(f"[BACKEND] ⚠️ DOMAIN VALIDATION WARNING: {domain_validation['message']}")
                    print(f"[BACKEND] The generated routes may not match the project domain!")
                    # Log the domain mismatch for debugging
                    self._log_domain_mismatch("ROUTES", project_description, routes_result.get("files", {}))
            
            if progress_callback:
                progress_callback("backend_coding", 35, "Completed API Routes & Endpoints")
        except Exception as e:
            print(f"[BACKEND] ERROR in routes phase: {e}")
            raise WorkflowException(f"Backend routes phase failed: {str(e)}")
        
        if self.tracker:
            try:
                routes_files = phase_context.get("routes_result", {}).get('materialized_files', [])
                self.tracker.end_phase("backend", "API Routes & Endpoints", len(routes_files))
            except Exception:
                pass
        
        # Phase 4: CONTROLLERS (depends on MODELS and ROUTES)
        print(f"\n[BACKEND] === Backend Phase: {BACKEND_PHASES_CONFIG[BackendPhase.CONTROLLERS]['name']} ===")
        phase_context["_phase_progress_callback"] = progress_callback
        phase_context["_active_phase_index"] = ordered_phases.index(BackendPhase.CONTROLLERS)
        phase_context["_active_phase_count"] = len(ordered_phases)
        self._record_phase_plan(BackendPhase.CONTROLLERS, phase_context)
        if self.tracker:
            try:
                self.tracker.start_phase("backend", "Request Handler Controllers")
            except Exception:
                pass
        try:
            controllers_result = self._execute_phase(BackendPhase.CONTROLLERS, phase_context)
            controllers_result = self._refresh_phase_result_from_disk(BackendPhase.CONTROLLERS, controllers_result)
            phase_context["controllers_result"] = controllers_result
            self._validate_phase_or_raise(BackendPhase.CONTROLLERS, controllers_result, phase_context)
            self._record_phase_review(BackendPhase.CONTROLLERS, controllers_result, [])
            if self.tracker:
                try:
                    self.tracker.end_phase("backend", "Request Handler Controllers", len(controllers_result.get('materialized_files', [])))
                except Exception:
                    pass
            if progress_callback:
                progress_callback("backend_coding", 50, "Completed Request Handler Controllers")
        except Exception as e:
            print(f"[BACKEND] ERROR in controllers phase: {e}")
            if self.tracker:
                try:
                    self.tracker.end_phase("backend", "Request Handler Controllers", 0)
                except Exception:
                    pass
            raise WorkflowException(f"Backend controllers phase failed: {str(e)}")
        
        # Phase 5: SERVICES (CRITICAL - depends on CONTROLLERS to know what services are needed!)
        print(f"\n[BACKEND] === Backend Phase: {BACKEND_PHASES_CONFIG[BackendPhase.SERVICES]['name']} ===")
        print(f"[BACKEND] CRITICAL: Generating services that controllers depend on...")
        phase_context["_phase_progress_callback"] = progress_callback
        phase_context["_active_phase_index"] = ordered_phases.index(BackendPhase.SERVICES)
        phase_context["_active_phase_count"] = len(ordered_phases)
        self._record_phase_plan(BackendPhase.SERVICES, phase_context)
        if self.tracker:
            try:
                self.tracker.start_phase("backend", "Business Logic Services")
            except Exception:
                pass
        try:
            services_result = self._execute_phase(BackendPhase.SERVICES, phase_context)
            services_result = self._refresh_phase_result_from_disk(BackendPhase.SERVICES, services_result)
            phase_context["services_result"] = services_result
            self._validate_phase_or_raise(BackendPhase.SERVICES, services_result, phase_context)
            self._record_phase_review(BackendPhase.SERVICES, services_result, [])
            
            # Validate that services match controller dependencies
            if services_result.get("success"):
                print(f"[BACKEND] ✓ Services generated successfully")
            
            if self.tracker:
                try:
                    self.tracker.end_phase("backend", "Business Logic Services", len(services_result.get('materialized_files', [])))
                except Exception:
                    pass
            if progress_callback:
                progress_callback("backend_coding", 65, "Completed Business Logic Services")
        except Exception as e:
            print(f"[BACKEND] ERROR in services phase: {e}")
            if self.tracker:
                try:
                    self.tracker.end_phase("backend", "Business Logic Services", 0)
                except Exception:
                    pass
            raise WorkflowException(f"Backend services phase failed: {str(e)}")
        
        # Phase 6: MIDDLEWARE (depends on ROUTES)
        print(f"\n[BACKEND] === Backend Phase: {BACKEND_PHASES_CONFIG[BackendPhase.MIDDLEWARE]['name']} ===")
        phase_context["_phase_progress_callback"] = progress_callback
        phase_context["_active_phase_index"] = ordered_phases.index(BackendPhase.MIDDLEWARE)
        phase_context["_active_phase_count"] = len(ordered_phases)
        self._record_phase_plan(BackendPhase.MIDDLEWARE, phase_context)
        if self.tracker:
            try:
                self.tracker.start_phase("backend", "Middleware & Interceptors")
            except Exception:
                pass
        try:
            middleware_result = self._execute_phase(BackendPhase.MIDDLEWARE, phase_context)
            middleware_result = self._refresh_phase_result_from_disk(BackendPhase.MIDDLEWARE, middleware_result)
            phase_context["middleware_result"] = middleware_result
            self._validate_phase_or_raise(BackendPhase.MIDDLEWARE, middleware_result, phase_context)
            self._record_phase_review(BackendPhase.MIDDLEWARE, middleware_result, [])
            if self.tracker:
                try:
                    self.tracker.end_phase("backend", "Middleware & Interceptors", len(middleware_result.get('materialized_files', [])))
                except Exception:
                    pass
            if progress_callback:
                progress_callback("backend_coding", 75, "Completed Middleware & Interceptors")
        except Exception as e:
            print(f"[BACKEND] ERROR in middleware phase: {e}")
            if self.tracker:
                try:
                    self.tracker.end_phase("backend", "Middleware & Interceptors", 0)
                except Exception:
                    pass
            raise WorkflowException(f"Backend middleware phase failed: {str(e)}")
        
        # Phase 7: SECURITY (depends on MODELS and MIDDLEWARE)
        print(f"\n[BACKEND] === Backend Phase: {BACKEND_PHASES_CONFIG[BackendPhase.SECURITY]['name']} ===")
        phase_context["_phase_progress_callback"] = progress_callback
        phase_context["_active_phase_index"] = ordered_phases.index(BackendPhase.SECURITY)
        phase_context["_active_phase_count"] = len(ordered_phases)
        self._record_phase_plan(BackendPhase.SECURITY, phase_context)
        if self.tracker:
            try:
                self.tracker.start_phase("backend", "Security Layer")
            except Exception:
                pass
        try:
            security_result = self._execute_phase(BackendPhase.SECURITY, phase_context)
            security_result = self._refresh_phase_result_from_disk(BackendPhase.SECURITY, security_result)
            phase_context["security_result"] = security_result
            self._validate_phase_or_raise(BackendPhase.SECURITY, security_result, phase_context)
            self._record_phase_review(BackendPhase.SECURITY, security_result, [])
            if self.tracker:
                try:
                    self.tracker.end_phase("backend", "Security Layer", len(security_result.get('materialized_files', [])))
                except Exception:
                    pass
            if progress_callback:
                progress_callback("backend_coding", 85, "Completed Security Layer")
        except Exception as e:
            print(f"[BACKEND] ERROR in security phase: {e}")
            if self.tracker:
                try:
                    self.tracker.end_phase("backend", "Security Layer", 0)
                except Exception:
                    pass
            raise WorkflowException(f"Backend security phase failed: {str(e)}")
        
        # Phase 8: INTEGRATION (depends on all previous phases)
        print(f"\n[BACKEND] === Backend Phase: {BACKEND_PHASES_CONFIG[BackendPhase.INTEGRATION]['name']} ===")
        phase_context["_phase_progress_callback"] = progress_callback
        phase_context["_active_phase_index"] = ordered_phases.index(BackendPhase.INTEGRATION)
        phase_context["_active_phase_count"] = len(ordered_phases)
        self._record_phase_plan(BackendPhase.INTEGRATION, phase_context)
        if self.tracker:
            try:
                self.tracker.start_phase("backend", "API Integration Layer")
            except Exception:
                pass
        try:
            integration_result = self._execute_phase(BackendPhase.INTEGRATION, phase_context)
            integration_result = self._refresh_phase_result_from_disk(BackendPhase.INTEGRATION, integration_result)
            phase_context["integration_result"] = integration_result
            self._validate_phase_or_raise(BackendPhase.INTEGRATION, integration_result, phase_context)
            self._record_phase_review(BackendPhase.INTEGRATION, integration_result, [])
            if self.tracker:
                try:
                    self.tracker.end_phase("backend", "API Integration Layer", len(integration_result.get('materialized_files', [])))
                except Exception:
                    pass
            if progress_callback:
                progress_callback("backend_coding", 100, "Completed API Integration Layer")
        except Exception as e:
            print(f"[BACKEND] ERROR in integration phase: {e}")
            if self.tracker:
                try:
                    self.tracker.end_phase("backend", "API Integration Layer", 0)
                except Exception:
                    pass
            raise WorkflowException(f"Backend integration phase failed: {str(e)}")
        
        # Generate NestJS modules for each feature
        self._create_nestjs_modules(phase_context)
        
        # Generate final manifest
        manifest = self._generate_manifest(phase_context)
        
        print("[BACKEND] Multi-phase backend generation complete!")
        
        phases = [
            BackendPhase.PROJECT_SETUP,
            BackendPhase.DATABASE,
            BackendPhase.MODELS,
            BackendPhase.ROUTES,
            BackendPhase.CONTROLLERS,
            BackendPhase.SERVICES,      # CRITICAL: Business logic layer - was missing!
            BackendPhase.MIDDLEWARE,
            BackendPhase.SECURITY,
            BackendPhase.INTEGRATION
        ]
        
        return {
            "success": True,
            "manifest": manifest,
            "phases": {phase.value: phase_context.get(f"{phase.value}_result", {}) for phase in phases}
        }
    
    def _execute_parallel_phases(
        self,
        phases: List[BackendPhase],
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute multiple independent phases in parallel using ThreadPoolExecutor.
        
        Args:
            phases: List of phases to execute in parallel
            context: Shared context for all phases
            
        Returns:
            Dict mapping phase names to their results
        """
        results = {}
        max_workers = len(phases)
        
        # Thread-safe context copy for each phase
        context_lock = threading.Lock()
        
        def execute_single_phase(phase: BackendPhase) -> Tuple[str, Dict[str, Any]]:
            """Execute a single phase and return (phase_name, result)"""
            print(f"\n[BACKEND] === Backend Phase: {BACKEND_PHASES_CONFIG[phase]['name']} (parallel) ===")
            try:
                result = self._execute_phase(phase, context)
                return (phase.value, result)
            except Exception as e:
                print(f"[BACKEND] ERROR in parallel phase {phase.value}: {e}")
                return (phase.value, {"success": False, "error": str(e)})
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all phases for parallel execution
            future_to_phase = {
                executor.submit(execute_single_phase, phase): phase 
                for phase in phases
            }
            
            # Collect results as they complete
            for future in concurrent.futures.as_completed(future_to_phase):
                phase_name, result = future.result()
                results[phase_name] = result
                print(f"[BACKEND] Completed parallel phase: {phase_name}")
        
        return results
    
    def execute_single_phase(
        self,
        architecture: str,
        design: str,
        tech_stack: Dict[str, Any],
        memory_context: str = ""
    ) -> Dict[str, Any]:
        """
        Single-phase backend coding (original approach).
        
        Args:
            architecture: Architecture content
            design: Design research content
            tech_stack: Technology stack configuration
            memory_context: Optional memory context for AI
            
        Returns:
            Dict with result status
        """
        print("[BACKEND] Executing BACKEND CODING (Single-Phase)...")
        
        inputs = {
            "architecture": architecture,
            "design": design,
            "memory_context": memory_context
        }
        
        # Get agent config
        agent_config = self.config.get('agents', {}).get('backend_coding', {})
        
        # Build prompts
        system_prompt = self._build_backend_prompt()
        user_message = self._build_backend_task(architecture, design)
        
        content = self._stream_phase_with_extraction(
            system_prompt=system_prompt,
            user_message=user_message,
            model=agent_config.get('model', 'claude-sonnet-4-20250514'),
            provider=agent_config.get('provider', 'anthropic'),
            max_tokens=agent_config.get('max_tokens', 16000),
            temperature=agent_config.get('temperature', 0.2),
            agent_name="backend_coding",
            phase_name="single_phase"
        )
        
        # Materialize files
        materialized = self._materialize_files(content)
        
        # Check for required artifacts
        if not self.artifact_manager.artifact_exists("coding/BACKEND_MANIFEST.json"):
            raise WorkflowException("Backend coding phase failed: BACKEND_MANIFEST.json not created")
        
        if not self.artifact_manager.artifact_exists("coding/API_CONTRACT.json"):
            raise WorkflowException("Backend coding phase failed: API_CONTRACT.json not created")
        
        if not self.artifact_manager.artifact_exists("coding/FRONTEND_API_INTEGRATION.json"):
            raise WorkflowException("Backend coding phase failed: FRONTEND_API_INTEGRATION.json not created")
        
        return {
            "success": True,
            "materialized_files": materialized
        }
    
    def _execute_phase(
        self,
        phase: BackendPhase,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute a backend phase across explicit TODO batches."""
        batch_size = self.config.get("system", {}).get("backend_todo_batch_size", 5)
        batch_contexts = self._build_phase_todo_batch_contexts(phase, context, batch_size=batch_size)

        materialized_files: List[str] = []
        files: Dict[str, str] = {}
        total_content_length = 0
        generation_modes: List[str] = []
        iteration_reports: List[Dict[str, Any]] = []
        max_iterations = self.config.get("system", {}).get("backend_phase_iteration_limit", 2)

        for batch_index, batch_context in enumerate(batch_contexts, start=1):
            merged_context = dict(context)
            merged_context.update(batch_context)
            pending_items = list(batch_context.get("todo_items", []))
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
                    print(f"[BACKEND] {phase.value}: executing TODO batch {batch_index}/{len(batch_contexts)}")
                print(
                    f"[BACKEND] {phase.value}: inspect -> choose targets -> patch "
                    f"(iteration {iteration}/{max_iterations})"
                )
                if pending_items:
                    print(
                        f"[BACKEND] {phase.value}: chosen targets -> "
                        f"{', '.join(item['file_path'] for item in pending_items[:5])}"
                    )
                inspected_files = inspection.get("inspected_files", [])
                if inspected_files:
                    print(
                        f"[BACKEND] Repo-aware preflight for {phase.value}: "
                        f"inspected {len(inspected_files)} files -> {', '.join(inspected_files[:4])}"
                    )

                before_state = inspect_todo_targets(self.project_root, pending_items)
                batch_result = self._execute_phase_batch(phase, iteration_context)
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
                print(f"[BACKEND] {phase.value}: validate -> {validation['summary']}")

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
                        f"[BACKEND] {phase.value}: re-read -> continue with "
                        f"{len(pending_items)} remaining targets"
                    )
                    continue

                if validation["stalled"]:
                    print(
                        f"[BACKEND] {phase.value}: max iterations reached with no target patches; "
                        "keeping latest result."
                    )
                break

        unique_materialized = list(dict.fromkeys(materialized_files))
        optional_phases = {BackendPhase.MIDDLEWARE, BackendPhase.PROJECT_SETUP, BackendPhase.DATABASE, BackendPhase.SECURITY}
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
        phase: BackendPhase,
        context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute a single backend generation phase.

        Tries tool-based generation first (direct file writes via tool calls).
        Falls back to legacy markdown extraction if tools aren't supported.
        """

        phase_config = BACKEND_PHASES_CONFIG[phase]

        print(f"[BACKEND] DEBUG: Starting _execute_phase for {phase.value}")
        print(f"[BACKEND] DEBUG: phase_config={phase_config}")

        # Build phase-specific prompt with previous phase context
        system_prompt = self._build_phase_prompt(phase, context)
        user_message = self._build_phase_task(phase, context)

        print(f"[BACKEND] DEBUG: system_prompt length={len(system_prompt) if system_prompt else 0}")
        print(f"[BACKEND] DEBUG: user_message length={len(user_message) if user_message else 0}")

        # Get phase-specific agent config
        phase_agent_name = f"backend_{phase.value}"
        agent_config = self.config.get('agents', {}).get(phase_agent_name, {})

        print(f"[BACKEND] DEBUG: phase_agent_name={phase_agent_name}")
        print(f"[BACKEND] DEBUG: agent_config found={bool(agent_config)}")

        if not agent_config:
            agent_config = self.config.get('agents', {}).get('backend_coding', {})
            print(f"[BACKEND] Using fallback backend_coding config for {phase.value}")

        # Use agent config temperature if available, otherwise fall back to phase config
        effective_temperature = agent_config.get('temperature', phase_config['temperature'])
        model = agent_config.get('model', 'claude-sonnet-4-20250514')
        provider = agent_config.get('provider', 'anthropic')

        print(f"[BACKEND] Invoking {phase.value} phase (max_tokens: {phase_config['max_tokens']}, temp: {effective_temperature})...")
        print(f"[BACKEND] DEBUG: model={model}, provider={provider}")

        # Check if tool-based generation is enabled
        use_tools = self.config.get('system', {}).get('use_tool_based_generation', False)

        if use_tools:
            result = self._execute_phase_with_tools(
                phase, system_prompt, user_message, model, provider,
                phase_config, effective_temperature, phase_agent_name, context
            )
            if result is not None:
                return result
            # If _execute_phase_with_tools returned None, fall through to legacy

        # Legacy path: streaming extraction (real-time file display)
        content = self._stream_phase_with_extraction(
            system_prompt=system_prompt,
            user_message=user_message,
            model=model,
            provider=provider,
            max_tokens=phase_config['max_tokens'],
            temperature=effective_temperature,
            agent_name=phase_agent_name,
            phase_name=phase.value
        )

        print(f"[BACKEND] Phase {phase.value} response: {len(content)} characters")
        if not content:
            print(f"[BACKEND] DEBUG: EMPTY RESPONSE for phase {phase.value}!")

        # Materialize files using the fallback method (more reliable than streaming extraction)
        materialized_files = self._materialize_files(content)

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
            print(f"[BACKEND] Warning: {len(missing_files)} files in materialized list but not on disk: {missing_files[:5]}...")
        
        # Use only verified files
        materialized_files = verified_files

        # Read generated file contents for inter-phase context passing
        files_content = self._read_project_files(materialized_files)

        # FIX 5: Determine success based on files generated
        # Some phases are "optional" and can succeed with 0 files
        optional_phases = {BackendPhase.MIDDLEWARE, BackendPhase.PROJECT_SETUP, BackendPhase.DATABASE, BackendPhase.SECURITY}
        phase_success = len(materialized_files) > 0 or phase in optional_phases

        if not phase_success:
            print(f"[BACKEND] WARNING: Phase {phase.value} generated 0 files")
            print(f"[BACKEND] First 500 chars of response: {content[:500]}")

        return {
            "success": phase_success,
            "content_length": len(content),
            "materialized_files": materialized_files,
            "files": files_content,  # CRITICAL: Pass actual file contents to next phase
            "phase": phase.value,
            "error": None if phase_success else "No files were generated from AI response"
        }

    def _execute_phase_with_tools(
        self,
        phase: BackendPhase,
        system_prompt: str,
        user_message: str,
        model: str,
        provider: str,
        phase_config: Dict[str, Any],
        temperature: float,
        phase_agent_name: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Execute a backend phase using tool-based generation (direct file writes).

        Returns the phase result dict on success, or None if tool use isn't
        supported (triggers fallback to legacy markdown extraction).
        """
        from ..core.tool_handler import ToolHandler, create_backend_path_normalizer

        normalizer = create_backend_path_normalizer(self.backend_subdir)
        handler = ToolHandler(
            project_root=self.project_root,
            path_normalizer=normalizer,
            generation_tracker=self.tracker,
        )

        print(f"[BACKEND] Attempting tool-based generation for {phase.value}...")

        try:
            response = self.ai_interface.call_model_with_tools(
                system_prompt=system_prompt,
                user_message=user_message,
                model=model,
                provider=provider,
                max_tokens=phase_config['max_tokens'],
                temperature=temperature,
                tool_handler=handler,
                agent_name=phase_agent_name,
                timeout=self.timeout_per_phase
            )
        except RuntimeError as e:
            if "TOOL_USE_NOT_SUPPORTED" in str(e):
                print(f"[BACKEND] Tool use not supported by {model}. Falling back to markdown extraction.")
                return None
            raise

        touched_files = response.get('touched_files') or response.get('files_written', [])
        print(
            f"[BACKEND] Tool-based generation: {len(touched_files)} touched files "
            f"for {phase.value} (written={len(response.get('files_written', []))}, "
            f"patched={len(response.get('files_patched', []))}, read={len(response.get('files_read', []))})"
        )

        # Track materialized files
        for fp in touched_files:
            self.all_materialized_files.add(fp)

        # Read generated file contents for inter-phase context passing
        files_content = self._read_project_files(touched_files)

        optional_phases = {BackendPhase.MIDDLEWARE, BackendPhase.PROJECT_SETUP, BackendPhase.DATABASE, BackendPhase.SECURITY}
        phase_success = len(touched_files) > 0 or phase in optional_phases

        if not phase_success:
            print(f"[BACKEND] WARNING: Tool-based generation produced 0 files for {phase.value}")
            # Fall back to legacy
            return None

        return {
            "success": phase_success,
            "content_length": response.get('usage', {}).get('output_tokens', 0),
            "materialized_files": touched_files,
            "files": files_content,
            "phase": phase.value,
            "error": None if phase_success else "No files generated",
            "generation_mode": "tool_based"
        }
    
    def _build_phase_prompt(
        self,
        phase: BackendPhase,
        context: Dict[str, Any]
    ) -> str:
        """Build a Codex-style system prompt for a specific backend phase."""

        phase_prompts = {
            BackendPhase.PROJECT_SETUP: """
=== PHASE: BACKEND PROJECT SETUP ===
Generate the backend foundation: package/config files, app entry points, environment templates,
and the smallest production-grade scaffold needed by all later phases.
Do not invent feature modules here unless the setup requires registration stubs.
""",
            BackendPhase.DATABASE: """
=== PHASE: DATABASE CONFIGURATION & SETUP ===
Generate: Database connections, ORM configuration, migration setup, data-source files.
Output DATABASE_MANIFEST.json listing all database configuration.
DO NOT generate models - just database infrastructure!
""",
            BackendPhase.MODELS: """
=== PHASE: DATA MODELS & SCHEMAS ===
Generate: Database models, schemas, relationships, migrations.
Output MODELS_MANIFEST.json listing all models.
DO NOT generate routes, controllers, or services - just models!
""",
            BackendPhase.ROUTES: """
=== PHASE: API ROUTES & ENDPOINTS ===
Generate: Route definitions, request/response schemas, validation.
Output ROUTES_MANIFEST.json listing all routes.
Use models from previous phase.
""",
            BackendPhase.CONTROLLERS: """
=== PHASE: REQUEST HANDLER CONTROLLERS ===
Generate: Controller classes with request handler methods.
Controllers should inject service classes for business logic.
Output CONTROLLERS_MANIFEST.json listing all controllers.

IMPORTANT: Controllers should delegate to SERVICES, not contain business logic!
Each controller should inject the corresponding service class.
""",
            BackendPhase.SERVICES: """
=== PHASE: BUSINESS LOGIC SERVICES ===
CRITICAL PHASE - This is where business logic lives!

Generate: Service classes for each domain (UsersService, ProjectsService, TasksService, etc.)
Include: Business logic, data processing, repository/ORM interactions, error handling
Output SERVICES_MANIFEST.json listing all services.

CRITICAL REQUIREMENTS:
- EVERY controller dependency MUST have a corresponding service
- If UsersController injects UsersService -> YOU MUST implement UsersService
- If ProjectsController injects ProjectsService -> YOU MUST implement ProjectsService
- Services should contain ALL business logic, not controllers

DO NOT skip any service that controllers depend on!
""",
            BackendPhase.MIDDLEWARE: """
=== PHASE: MIDDLEWARE & INTERCEPTORS ===
Generate: Auth middleware, validation, logging, CORS, security.
Output MIDDLEWARE_MANIFEST.json listing all middleware.
""",
            BackendPhase.SECURITY: """
=== PHASE: SECURITY LAYER ===
Generate: Authentication strategies, authorization guards, JWT handling, password hashing.
Output SECURITY_MANIFEST.json listing all security components.

CRITICAL REQUIREMENTS:
- JWT strategy for token validation
- Role-based and permission-based guards
- Secure password hashing utilities
- Token refresh mechanism
- Rate limiting for auth endpoints
""",
            BackendPhase.INTEGRATION: """
=== PHASE: API INTEGRATION LAYER ===
Generate: Main app, database config, API_CONTRACT.json, FRONTEND_API_INTEGRATION.json, BACKEND_MANIFEST.json.

Generate:
1. API_CONTRACT.json - Complete API documentation
2. FRONTEND_API_INTEGRATION.json - Frontend helper functions
3. BACKEND_MANIFEST.json - Complete backend manifest

Ensure all endpoints are documented and frontend can integrate easily.
"""
        }
        
        tech_stack = context.get('tech_stack', {})
        # Use tech_stack from template/architecture instead of hardcoded defaults
        backend_lang = tech_stack.get('backend_language', 'TypeScript')
        framework = tech_stack.get('backend_framework', 'nestjs')
        
        # Determine output directory structure based on framework
        if framework.lower() in ('nestjs', 'nest', 'express-typescript', 'express'):
            backend_dir = "backend/src"
            models_dir = "backend/src/modules"
            file_ext = ".ts"
            example_model = """// File: backend/src/modules/users/entities/user.entity.ts
import { Entity, PrimaryGeneratedColumn, Column } from 'typeorm';

@Entity('users')
export class User {
  @PrimaryGeneratedColumn('uuid')
  id: string;
  
  @Column()
  email: string;
}"""
        else:
            # Python/FastAPI defaults
            backend_dir = "backend"
            models_dir = "backend/models"
            file_ext = ".py"
            example_model = """# File: backend/models/user.py
from pydantic import BaseModel
from typing import Optional

class User(BaseModel):
    id: str
    email: str"""
        
        tech_context = (
            f"Backend Language: {backend_lang}\n"
            f"Backend Framework: {framework}\n"
            f"Database: {tech_stack.get('database', 'PostgreSQL')}\n"
            f"Backend code directory: {backend_dir}\n"
            f"Models directory: {models_dir}\n"
            f"File extension: {file_ext}\n"
            "Do not prefix paths with the project name.\n"
            f"Reference path format:\n{example_model}"
        )
        phase_objective = phase_prompts.get(
            phase,
            "Generate the requested backend implementation for this phase without breaking previous phases.",
        ).strip()
        repo_snapshot = self._build_phase_workspace_snapshot(phase)
        repo_intelligence = self._build_phase_repo_intelligence(phase)
        allowed_roots = [self.backend_subdir]
        if phase == BackendPhase.INTEGRATION:
            allowed_roots.extend(["frontend", "shared-types"])

        return build_agent_operating_contract(
            surface="backend",
            phase_name=phase.value,
            allowed_roots=allowed_roots,
            phase_objective=phase_objective,
            tech_summary=tech_context,
            repo_intelligence=repo_intelligence,
            repo_snapshot=repo_snapshot,
        )
    
    def _build_phase_task(
        self,
        phase: BackendPhase,
        context: Dict[str, Any]
    ) -> str:
        """Build user task message for a specific backend phase - uses cached context"""
        
        task = f"Execute the {BACKEND_PHASES_CONFIG[phase]['name']} phase.\n\n"
        
        # Use cached context for architecture to avoid re-processing
        arch_context = self._get_cached_context(context.get('architecture', ''), 1500)
        
        # CRITICAL: Include project description for domain context
        project_description = context.get('project_description', '')
        if project_description:
            # Extract key domain terms from description
            task += f"=== PROJECT DOMAIN (CRITICAL - READ THIS FIRST) ===\n"
            task += f"{project_description[:500]}\n\n"
            task += "IMPORTANT: You MUST generate code for THIS domain, NOT a generic e-commerce or other domain!\n\n"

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

        repo_intelligence = self._build_phase_repo_intelligence(phase)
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

        workspace_snapshot = self._build_phase_workspace_snapshot(phase)
        if workspace_snapshot:
            task += (
                "=== LIVE BACKEND WORKSPACE ===\n"
                f"{workspace_snapshot}\n\n"
                "=== EXECUTION DISCIPLINE ===\n"
                "1. Reuse existing modules, DTOs, entities, and config when they already fit the phase.\n"
                "2. If you add imports or registrations, update the corresponding module/index/app wiring in the same response.\n"
                "3. Do not create duplicate backend structures or alternate framework layouts.\n"
                "4. Stay inside backend-owned files unless this is the integration phase.\n\n"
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
        
        # Get tech stack for proper file paths
        tech_stack = context.get('tech_stack', {})
        backend_lang = tech_stack.get('backend_language', 'TypeScript')
        framework = tech_stack.get('backend_framework', 'nestjs')
        
        if phase == BackendPhase.DATABASE:
            task += f"""
Architecture:
{arch_context}

Set up the database configuration for {framework}.

CRITICAL REQUIREMENTS:
1. Generate database connection configuration
2. Set up ORM configuration (TypeORM/Prisma/Sequelize)
3. Create data-source files for migrations
4. Configure connection pooling and environment variables

IMPORTANT: Generate actual code files with proper File: markers.
Example format:
```typescript
// File: backend/src/data-source.ts
import {{ DataSource }} from 'typeorm';
...

// File: backend/src/database/database.module.ts
import {{ Module }} from '@nestjs/common';
...
```
"""
        elif phase == BackendPhase.MODELS:
            task += f"""
Architecture:
{arch_context}

Define all data models and schemas for the PROJECT DOMAIN described above.

CRITICAL REQUIREMENTS:
1. Generate code for the SPECIFIC domain described in PROJECT DOMAIN
2. DO NOT generate generic e-commerce models (Product, Order, Cart) unless that IS the domain
3. Generate actual code files with proper File: markers
4. Each file MUST start with: // File: <path> or # File: <path>

Example format:
```typescript
// File: backend/src/modules/tasks/entities/task.entity.ts
import {{ Entity, PrimaryGeneratedColumn, Column }} from 'typeorm';

@Entity('tasks')
export class Task {{
  @PrimaryGeneratedColumn('uuid')
  id: string;
  
  @Column()
  title: string;
}}
```
"""
        elif phase == BackendPhase.ROUTES:
            # CRITICAL: Include actual generated models from previous phase
            models_result = context.get('models_result', {})
            models_files = models_result.get('files', {})
            
            # Extract model names and key entities for context
            models_summary = self._extract_models_summary(models_files)
            
            task += f"""
Architecture:
{arch_context}

=== GENERATED MODELS FROM PREVIOUS PHASE ===
{models_summary}

The models above are defined from previous phase. You MUST create routes for THESE models.

Define all API routes and endpoints for {framework} for the PROJECT DOMAIN.

CRITICAL REQUIREMENTS:
1. Generate routes for the EXACT models listed above (e.g., if Task model exists, create /api/tasks routes)
2. DO NOT invent new models or entities not in the generated models
3. Match the domain from PROJECT DOMAIN and generated models
4. Generate actual code files with proper File: markers

Example format:
```typescript
// File: backend/src/modules/tasks/tasks.controller.ts
import {{ Controller, Get, Post }} from '@nestjs/common';
...
```
"""
        elif phase == BackendPhase.CONTROLLERS:
            task += f"""
Architecture:
{arch_context}

Models and routes are defined from previous phases.

Implement all controller functions for {framework} for the PROJECT DOMAIN.
Controllers should inject service classes for business logic.

CRITICAL: Generate code for the SPECIFIC domain (e.g., tasks, teams) NOT generic e-commerce.

IMPORTANT: Generate actual code files with proper File: markers.
Example format:
```typescript
// File: backend/src/modules/tasks/tasks.controller.ts
import {{ Controller, Get, Post }} from '@nestjs/common';
import {{ TasksService }} from './tasks.service';

@Controller('tasks')
export class TasksController {{
  constructor(private readonly tasksService: TasksService) {{}}
  
  @Get()
  findAll() {{
    return this.tasksService.findAll();
  }}
}}
```
"""
        elif phase == BackendPhase.SERVICES:
            # CRITICAL: Include controllers manifest to know which services are needed
            controllers_result = context.get('controllers_result', {})
            controllers_files = controllers_result.get('files', {})
            controllers_summary = self._extract_controllers_summary(controllers_files)
            
            task += f"""
Architecture:
{arch_context}

Controllers are defined from previous phase.
{f'Controller dependencies: {controllers_summary}' if controllers_summary else ''}

CRITICAL PHASE: Implement ALL service classes that controllers depend on!

For {framework}, generate:
1. Service classes for each domain entity (UsersService, ProjectsService, TasksService, etc.)
2. Business logic methods matching controller needs
3. Database/ORM interactions
4. Error handling with proper exceptions

MANDATORY: Every controller that injects a service MUST have that service implemented!
- If UsersController injects UsersService -> Implement UsersService
- If ProjectsController injects ProjectsService -> Implement ProjectsService
- If TasksController injects TasksService -> Implement TasksService

DO NOT skip any service - this is the MOST CRITICAL phase for functionality!

IMPORTANT: Generate actual code files with proper File: markers.
Example format:
```typescript
// File: backend/src/modules/tasks/tasks.service.ts
import {{ Injectable }} from '@nestjs/common';
import {{ InjectRepository }} from '@nestjs/typeorm';
import {{ Repository }} from 'typeorm';
import {{ Task }} from './entities/task.entity';

@Injectable()
export class TasksService {{
  constructor(
    @InjectRepository(Task)
    private tasksRepository: Repository<Task>,
  ) {{}}

  async findAll(): Promise<Task[]> {{
    return this.tasksRepository.find();
  }}

  async findOne(id: string): Promise<Task> {{
    return this.tasksRepository.findOne({{ where: {{ id }} }});
  }}

  async create(createTaskDto: CreateTaskDto): Promise<Task> {{
    const task = this.tasksRepository.create(createTaskDto);
    return this.tasksRepository.save(task);
  }}
}}
```
"""
        elif phase == BackendPhase.MIDDLEWARE:
            task += f"""
Architecture:
{arch_context}

Routes and controllers are ready.

Implement all middleware for {framework}.

CRITICAL: Generate middleware for the PROJECT DOMAIN (auth for tasks/teams, etc).

IMPORTANT: Generate actual code files with proper File: markers.
Example format:
```typescript
// File: backend/src/common/guards/auth.guard.ts
import {{ Injectable, CanActivate }} from '@nestjs/common';
...
```
"""
        elif phase == BackendPhase.SECURITY:
            # Include models and middleware context for security implementation
            models_result = context.get('models_result', {})
            middleware_result = context.get('middleware_result', {})
            
            models_files = models_result.get('files', {})
            models_summary = self._extract_models_summary(models_files)
            
            task += f"""
Architecture:
{arch_context}

=== GENERATED MODELS FROM PREVIOUS PHASE ===
{models_summary}

Models and middleware are ready. Now implement the SECURITY layer.

CRITICAL PHASE: Implement comprehensive security for {framework}!

Generate:
1. Authentication module with JWT strategies
2. Authorization guards (RolesGuard, PermissionsGuard)
3. Password hashing and validation utilities
4. Token refresh mechanism
5. Security utilities (encryption, token generation)

MANDATORY SECURITY COMPONENTS:
- JWT strategy for token validation
- Local strategy for username/password login
- Auth service with login, register, refresh token methods
- Role-based access control guards
- Secure password hashing with bcrypt

IMPORTANT: Generate actual code files with proper File: markers.
Example format:
```typescript
// File: backend/src/auth/auth.module.ts
import {{ Module }} from '@nestjs/common';
...

// File: backend/src/auth/auth.service.ts
import {{ Injectable }} from '@nestjs/common';
import * as bcrypt from 'bcrypt';
...

// File: backend/src/auth/strategies/jwt.strategy.ts
import {{ Injectable }} from '@nestjs/common';
import {{ PassportStrategy }} from '@nestjs/passport';
...

// File: backend/src/auth/guards/roles.guard.ts
import {{ Injectable, CanActivate }} from '@nestjs/common';
...
```
"""
        elif phase == BackendPhase.INTEGRATION:
            # CRITICAL: TOTAL CODE AWARENESS - Include ALL generated code from ALL previous phases
            # This gives the integration phase complete visibility into the backend codebase
            
            # Collect all phase results
            project_setup_result = context.get('project_setup_result', {})
            database_result = context.get('database_result', {})
            models_result = context.get('models_result', {})
            routes_result = context.get('routes_result', {})
            controllers_result = context.get('controllers_result', {})
            services_result = context.get('services_result', {})
            middleware_result = context.get('middleware_result', {})
            security_result = context.get('security_result', {})
            
            # Extract file contents from each phase
            project_setup_files = project_setup_result.get('files', {})
            database_files = database_result.get('files', {})
            models_files = models_result.get('files', {})
            routes_files = routes_result.get('files', {})
            controllers_files = controllers_result.get('files', {})
            services_files = services_result.get('files', {})
            middleware_files = middleware_result.get('files', {})
            security_files = security_result.get('files', {})
            
            # Build comprehensive summaries
            models_summary = self._extract_models_summary(models_files)
            endpoints_summary = self._extract_endpoints_summary(controllers_files)
            services_summary = self._extract_services_summary(services_files)
            security_summary = self._extract_security_summary(security_files)
            
            # Extract entity types for TypeScript generation
            entity_types = self._extract_entity_types(models_files)
            
            # Extract all API endpoints with full details
            api_endpoints = self._extract_all_api_endpoints(controllers_files, routes_files)
            
            task += f"""
===============================================================================
TOTAL CODE AWARENESS - INTEGRATION PHASE
===============================================================================

You have COMPLETE VISIBILITY into all generated backend code. Use this to create
PERFECT integration between frontend and backend.

=== PROJECT SETUP FILES ===
Files: {list(project_setup_files.keys())}

=== DATABASE CONFIGURATION ===
Files: {list(database_files.keys())}

=== DATA MODELS (ENTITIES) ===
{models_summary}

ENTITY TYPES EXTRACTED:
{entity_types}

=== API ROUTES ===
Files: {list(routes_files.keys())}

=== API ENDPOINTS (FROM CONTROLLERS) ===
{endpoints_summary}

FULL ENDPOINT DETAILS:
{api_endpoints}

=== SERVICES (BUSINESS LOGIC) ===
{services_summary}

=== MIDDLEWARE ===
Files: {list(middleware_files.keys())}

=== SECURITY CONFIGURATION ===
{security_summary}

===============================================================================
YOUR TASK: GENERATE COMPLETE INTEGRATION LAYER
===============================================================================

Based on ALL the code above, generate:

1. **shared-types/index.ts** - TypeScript types extracted from entities
   - Export interfaces for each entity
   - Export request/response types for each endpoint
   - Export union types for enums (status, roles, etc.)

2. **API_CONTRACT.json** - Complete API documentation
   - Every endpoint from controllers
   - Request/response schemas based on models
   - Authentication requirements
   - Error codes

3. **FRONTEND_API_INTEGRATION.json** - Frontend integration config
   - Base URL configuration
   - Authentication setup
   - Endpoint mappings
   - React hook configurations

4. **frontend/src/lib/api-client.ts** - Ready-to-use API client
   - Axios instance with interceptors
   - Token management
   - Typed methods for each endpoint
   - Error handling

5. **frontend/src/hooks/useAuth.ts** - Authentication hooks
6. **frontend/src/hooks/useApi.ts** - Data fetching hooks

7. **BACKEND_MANIFEST.json** - Complete project manifest

CRITICAL REQUIREMENTS:
1. Types MUST match the entity definitions exactly
2. Endpoints MUST match the controller routes exactly
3. API client MUST handle all endpoints from controllers
4. Include proper TypeScript types for everything

OUTPUT FORMAT - Use File: markers:
```typescript
// File: shared-types/index.ts
export interface User {{
  id: string;
  // ... properties from User entity
}}
```

```json
// File: .artifacts/coding/API_CONTRACT.json
{{
  "version": "1.0.0",
  "endpoints": [...]
}}
```
"""
        
        return task

    def _build_phase_workspace_snapshot(self, phase: BackendPhase) -> str:
        """Summarize the relevant live workspace for a backend phase."""
        roots = [self.backend_subdir]
        if phase == BackendPhase.INTEGRATION:
            roots.extend(["frontend", "shared-types"])
        return build_workspace_snapshot(self.project_root, roots)

    def _build_phase_repo_intelligence(self, phase: BackendPhase) -> str:
        """Build a repo-wide intelligence dossier for a backend phase."""
        roots = [self.backend_subdir]
        if (self.project_root / "frontend").exists():
            roots.append("frontend")
        if (self.project_root / "shared-types").exists() or phase == BackendPhase.INTEGRATION:
            roots.append("shared-types")

        preferred_files = [
            f"{self.backend_subdir}/package.json",
            f"{self.backend_subdir}/tsconfig.json",
            f"{self.backend_subdir}/src/main.ts",
            f"{self.backend_subdir}/src/app.module.ts",
            f"{self.backend_subdir}/src/data-source.ts",
            f"{self.backend_subdir}/src/auth/auth.module.ts",
            f"{self.backend_subdir}/src/auth/auth.service.ts",
            "frontend/package.json",
            "frontend/src/lib/api.ts",
            "frontend/src/lib/api-client.ts",
            "frontend/src/hooks/useAuth.ts",
            "shared-types/src/index.ts",
            "shared-types/index.ts",
        ]

        if phase in {
            BackendPhase.ROUTES,
            BackendPhase.CONTROLLERS,
            BackendPhase.SERVICES,
            BackendPhase.INTEGRATION,
        }:
            preferred_files.extend(
                [
                    f"{self.backend_subdir}/src/modules/tasks/tasks.controller.ts",
                    f"{self.backend_subdir}/src/modules/tasks/tasks.service.ts",
                    f"{self.backend_subdir}/src/modules/tasks/entities/task.entity.ts",
                ]
            )

        return build_repo_intelligence(
            self.project_root,
            focus_roots=roots,
            preferred_files=preferred_files,
        )

    def _build_phase_repo_inspection(self, phase: BackendPhase, context: Dict[str, Any]) -> Dict[str, Any]:
        """Inspect concrete repo files before generating a backend batch."""
        roots = [self.backend_subdir]
        if (self.project_root / "frontend").exists():
            roots.append("frontend")
        if (self.project_root / "shared-types").exists() or phase == BackendPhase.INTEGRATION:
            roots.append("shared-types")

        preferred_files = [
            f"{self.backend_subdir}/package.json",
            f"{self.backend_subdir}/src/main.ts",
            f"{self.backend_subdir}/src/app.module.ts",
            f"{self.backend_subdir}/src/data-source.ts",
            f"{self.backend_subdir}/src/auth/auth.module.ts",
            f"{self.backend_subdir}/src/auth/auth.service.ts",
            "frontend/src/lib/api.ts",
            "frontend/src/lib/api-client.ts",
            "frontend/src/hooks/useAuth.ts",
            "shared-types/src/index.ts",
            "shared-types/index.ts",
        ]

        if phase in {
            BackendPhase.ROUTES,
            BackendPhase.CONTROLLERS,
            BackendPhase.SERVICES,
            BackendPhase.INTEGRATION,
        }:
            preferred_files.extend(
                [
                    f"{self.backend_subdir}/src/modules/tasks/tasks.controller.ts",
                    f"{self.backend_subdir}/src/modules/tasks/tasks.service.ts",
                    f"{self.backend_subdir}/src/modules/tasks/entities/task.entity.ts",
                ]
            )

        return inspect_repository_files(
            self.project_root,
            focus_roots=roots,
            preferred_files=preferred_files,
        )

    def _build_phase_execution_brief(
        self,
        phase: BackendPhase,
        context: Dict[str, Any],
    ) -> str:
        """Build a concise execution plan with preferred edit targets."""
        return build_backend_execution_brief(
            self.project_root,
            self.backend_subdir,
            phase.value,
            context,
        )

    def _build_phase_todo_batch_contexts(
        self,
        phase: BackendPhase,
        context: Dict[str, Any],
        *,
        batch_size: int,
    ) -> List[Dict[str, Any]]:
        """Build explicit TODO batches for the current backend phase."""
        return build_backend_phase_todo_batches(
            self.project_root,
            self.backend_subdir,
            phase.value,
            context,
            batch_size=batch_size,
        )

    def _record_phase_plan(self, phase: BackendPhase, context: Dict[str, Any]) -> None:
        """Persist the plan artifact for a backend phase."""
        payload = {
            "phase": phase.value,
            "phase_name": BACKEND_PHASES_CONFIG[phase]["name"],
            "execution_brief": self._build_phase_execution_brief(phase, context).strip(),
            "repo_intelligence": self._build_phase_repo_intelligence(phase).strip(),
            "repo_inspection": self._build_phase_repo_inspection(phase, context),
            "workspace_snapshot": self._build_phase_workspace_snapshot(phase).strip(),
            "todo_batches": self._build_phase_todo_batch_contexts(
                phase,
                context,
                batch_size=self.config.get("system", {}).get("backend_todo_batch_size", 5),
            ),
        }
        write_phase_dossier(
            self.artifact_manager,
            surface="backend",
            phase_name=phase.value,
            kind="plan",
            payload=payload,
        )

    def _emit_batch_progress(
        self,
        phase: BackendPhase,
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
            "backend_coding",
            round(overall_progress, 2),
            f"Backend {phase.value}: {batch_label} {stage}",
        )

    def _record_phase_review(
        self,
        phase: BackendPhase,
        result: Dict[str, Any],
        validation_errors: List[str],
    ) -> None:
        """Persist the review artifact for a backend phase."""
        payload = {
            "phase": phase.value,
            "phase_name": BACKEND_PHASES_CONFIG[phase]["name"],
            "success": result.get("success", False) and not validation_errors,
            "files_generated": len(result.get("materialized_files", [])),
            "materialized_files": result.get("materialized_files", []),
            "validation_errors": validation_errors,
        }
        write_phase_dossier(
            self.artifact_manager,
            surface="backend",
            phase_name=phase.value,
            kind="review",
            payload=payload,
        )

    def _record_phase_repair(
        self,
        phase: BackendPhase,
        errors: List[str],
        context: Dict[str, Any],
    ) -> None:
        """Persist the repair artifact for a backend phase."""
        payload = {
            "phase": phase.value,
            "phase_name": BACKEND_PHASES_CONFIG[phase]["name"],
            "errors": errors,
            "execution_brief": self._build_phase_execution_brief(phase, context).strip(),
            "repo_intelligence": self._build_phase_repo_intelligence(phase).strip(),
            "repo_inspection": self._build_phase_repo_inspection(phase, context),
            "workspace_snapshot": self._build_phase_workspace_snapshot(phase).strip(),
        }
        write_phase_dossier(
            self.artifact_manager,
            surface="backend",
            phase_name=phase.value,
            kind="repair",
            payload=payload,
        )

    def _refresh_phase_result_from_disk(
        self,
        phase: BackendPhase,
        result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Refresh phase result after recovery so downstream phases see repaired files."""
        disk_files = self._collect_phase_files_from_disk(phase)
        merged = sorted(set(result.get("materialized_files", [])) | set(disk_files))
        optional_phases = {BackendPhase.MIDDLEWARE, BackendPhase.PROJECT_SETUP, BackendPhase.DATABASE, BackendPhase.SECURITY}
        success = result.get("success", False) or bool(merged) or phase in optional_phases
        refreshed = dict(result)
        refreshed["materialized_files"] = merged
        refreshed["files"] = self._read_project_files(merged)
        refreshed["success"] = success
        return refreshed

    def _collect_phase_files_from_disk(self, phase: BackendPhase) -> List[str]:
        """Collect canonical files from disk for a backend phase."""
        pattern_map = {
            BackendPhase.PROJECT_SETUP: [
                f"{self.backend_subdir}/package.json",
                f"{self.backend_subdir}/tsconfig*.json",
                f"{self.backend_subdir}/src/main.*",
                f"{self.backend_subdir}/src/app.module.*",
            ],
            BackendPhase.DATABASE: [
                f"{self.backend_subdir}/src/**/*data-source*",
                f"{self.backend_subdir}/src/**/*database*",
            ],
            BackendPhase.MODELS: [
                f"{self.backend_subdir}/src/modules/**/*.entity.ts",
                f"{self.backend_subdir}/src/modules/**/*.dto.ts",
                f"{self.backend_subdir}/models/**/*.py",
            ],
            BackendPhase.ROUTES: [
                f"{self.backend_subdir}/src/modules/**/*controller.ts",
                f"{self.backend_subdir}/src/modules/**/*routes.ts",
            ],
            BackendPhase.CONTROLLERS: [
                f"{self.backend_subdir}/src/modules/**/*controller.ts",
            ],
            BackendPhase.SERVICES: [
                f"{self.backend_subdir}/src/modules/**/*service.ts",
                f"{self.backend_subdir}/src/modules/**/*repository.ts",
            ],
            BackendPhase.MIDDLEWARE: [
                f"{self.backend_subdir}/src/common/**/*",
                f"{self.backend_subdir}/src/auth/**/*",
            ],
            BackendPhase.SECURITY: [
                f"{self.backend_subdir}/src/auth/**/*",
                f"{self.backend_subdir}/src/common/guards/**/*",
            ],
            BackendPhase.INTEGRATION: [
                f"{self.backend_subdir}/src/**/*",
                "frontend/src/lib/**/*",
                "frontend/src/hooks/**/*",
                "shared-types/**/*",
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
    
    def _build_backend_prompt(self) -> str:
        """Build system prompt for single-phase backend coding"""
        return """You are a BACKEND CODING AGENT in the MUMMY multi-agent system.

IMPORTANT RULES:
1. Generate COMPLETE, SELF-CONTAINED code - no placeholders
2. Every import must have a corresponding file
3. Follow REST API best practices
4. Include proper error handling
5. Use the technology stack specified in the context

Generate all backend code including:
1. Data models and schemas
2. API routes and endpoints
3. Business logic controllers
4. Authentication middleware
5. API documentation

Also generate:
- BACKEND_MANIFEST.json - Complete backend manifest
- API_CONTRACT.json - Complete API documentation
- FRONTEND_API_INTEGRATION.json - Frontend helper functions
"""
    
    def _build_backend_task(self, architecture: str, design: str) -> str:
        """Build user task message for single-phase backend coding"""
        return f"""
Architecture:
{architecture[:2000]}

Design:
{design[:1500]}

Generate all backend code and required manifests.
"""
    
    def _materialize_files(self, content: str) -> List[str]:
        """Extract and materialize files from response - enhanced version with comprehensive pattern support.
        
        Supports all known AI output formats and includes validation/diagnostics.
        """
        import re

        def looks_like_file_path(path: str) -> bool:
            normalized = path.strip().replace('\\', '/')
            if not re.fullmatch(FILE_PATH_PATTERN, normalized):
                return False
            return all(segment not in {'.', '..'} for segment in normalized.split('/') if segment)
        
        materialized = []
        
        # Strip <think>...</think> reasoning blocks from models like minimax
        content = re.sub(r'<think>[\s\S]*?</think>\s*', '', content)
        
        # Handle OPERATION: MKDIR directives — create directories
        mkdir_blocks = re.findall(
            r'```[\t ]*OPERATION:\s*MKDIR\s+DIR:\s*([a-zA-Z0-9_\-./\\ ]+?)\s*\n```',
            content,
            re.IGNORECASE
        )
        for dir_path in mkdir_blocks:
            dir_path = dir_path.strip()
            if dir_path:
                try:
                    (self.project_root / dir_path).mkdir(parents=True, exist_ok=True)
                except Exception:
                    pass
        
        # Pattern 0: OPERATION: WRITE_FILE FILE: <path> --- CONTENT:
        op_blocks = re.findall(
            rf'```[\t ]*OPERATION:\s*WRITE_FILE\s+FILE:\s*({FILE_PATH_PATTERN})\s*---\s*CONTENT:\s*([\s\S]*?)\n```',
            content,
            re.IGNORECASE
        )
        
        def _track_and_write(path: str, file_content: str) -> None:
            """Write a file and track it via the generation tracker"""
            # Skip files already written by streaming extraction
            if path in self.all_materialized_files:
                materialized.append(path)
                return
            
            # CRITICAL FIX: Clean trailing markdown artifacts from file content
            file_content = file_content.strip()
            # Remove trailing markdown artifacts that corrupt code files
            file_content = re.sub(r'\n\s*```\s*$', '', file_content)  # Remove trailing ```
            file_content = re.sub(r'\n\s*---\s*$', '', file_content)  # Remove trailing ---
            file_content = re.sub(r'\n\s*```\s*\n\s*---\s*$', '', file_content)  # Remove trailing ``` followed by ---
            file_content = re.sub(r'\n\s*```\s*[\w\-]*\s*$', '', file_content)  # Remove trailing ``` with language specifier
            file_content = file_content.rstrip()  # Final cleanup of whitespace
            
            # Signal file start
            if self.tracker:
                try:
                    self.tracker.file_started(path)
                except Exception:
                    pass
            
            file_path = self.project_root / path
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(file_content, encoding='utf-8')
            materialized.append(path)
            self.all_materialized_files.add(path)
            
            # Signal file complete
            if self.tracker:
                try:
                    self.tracker.file_completed(path, file_content, size=len(file_content))
                except Exception:
                    pass
        
        # Pattern 0 (OPERATION:WRITE_FILE) - handle first
        if op_blocks:
            print(f"[BACKEND] Matched OPERATION:WRITE_FILE format ({len(op_blocks)} files)")
            for path, file_content in op_blocks:
                path = path.strip()
                _track_and_write(path, file_content)
        
        # Pattern 0.5: Single-block multi-file format (File: path\n====+\ncode)
        if not materialized:
            multifile_blocks = re.findall(
                rf'File:\s*({FILE_PATH_PATTERN})\s*\n={{2,}}\n([\s\S]*?)(?=\n\s*File:\s*{FILE_PATH_PATTERN}\s*\n={{2,}}|\n```|$)',
                content,
                re.IGNORECASE
            )
            if multifile_blocks:
                print(f"[BACKEND] Matched multi-file single-block format ({len(multifile_blocks)} files)")
                for path, file_content in multifile_blocks:
                    path = path.strip()
                    _track_and_write(path, file_content)
        
        # Pattern 1: Standard file markers INSIDE code block (// File:, # File:, etc.)
        file_blocks = re.findall(
            r'```(?:[\w+-]+)?\n(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+)\s*\*/|(?://|#|--)\s*File:\s*([^\n]+))\n([\s\S]*?)```',
            content,
            re.IGNORECASE
        )
        
        for match in file_blocks:
            path = match[0] or match[1] or match[2]
            file_content = match[3]
            if path:
                path = path.strip()
                _track_and_write(path, file_content)
        
        # Pattern 1.5: File: marker BEFORE/OUTSIDE code block (any comment style)
        # Allows optional blank line between marker and code fence
        if not materialized:
            outside_blocks = re.findall(
                r'(?:^|\n)(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+?)\s*\*/|(?://|#|--)\s*File:\s*([^\n]+?))\s*\n\n?```(?:[\w+-]+)?\n([\s\S]*?)```',
                content,
                re.IGNORECASE
            )
            for match in outside_blocks:
                path = match[0] or match[1] or match[2]
                file_content = match[3]
                if path:
                    path = path.strip()
                    _track_and_write(path, file_content)
                    print(f"[BACKEND] Extracted file from outside-marker pattern: {path}")
        
        # Pattern 1.6: Markdown headers — **File: path**, **`path`**, ### File: path
        if not materialized:
            markdown_blocks = re.findall(
                rf'(?:^|\n)(?:\*{{1,2}}`?(?:File:\s*)?({FILE_PATH_PATTERN})`?\*{{1,2}}|###?\s+(?:File:\s*)?({FILE_PATH_PATTERN}))\s*:?\s*\n\n?```(?:[\w+-]+)?\n([\s\S]*?)```',
                content,
                re.IGNORECASE
            )
            for match in markdown_blocks:
                path = match[0] or match[1]
                file_content = match[2]
                if path:
                    path = path.strip()
                    _track_and_write(path, file_content)
                    print(f"[BACKEND] Extracted file from markdown header pattern: {path}")
        
        # Pattern 1c: File: marker without comment prefix BEFORE code block
        if not materialized:
            bare_blocks = re.findall(
                rf'(?:^|\n)File:\s*({FILE_PATH_PATTERN})\s*\n```(?:[\w+-]+)?\n([\s\S]*?)```',
                content,
                re.IGNORECASE
            )
            for path, file_content in bare_blocks:
                path = path.strip()
                _track_and_write(path, file_content)
                print(f"[BACKEND] Extracted file from bare File: marker: {path}")
        
        # Pattern 5: File path in first comment line
        if not materialized:
            first_comment_pattern = r'```[\w]*\n//\s*([^\n]+\.(ts|js|json|py))\n([\s\S]*?)```'
            first_comment_matches = re.findall(first_comment_pattern, content, re.IGNORECASE)
            for match in first_comment_matches:
                path = match[0].strip()
                file_content = match[2]
                _track_and_write(path, file_content)
                print(f"[BACKEND] Extracted file from first comment pattern: {path}")
        
        # Pattern 6: File path on first line inside code block (no comment prefix)
        if not materialized:
            path_first_line = re.findall(
                rf'```(?:[\w+-]+)?\n({FILE_PATH_PATTERN})\n([\s\S]*?)```',
                content
            )
            for path, file_content in path_first_line:
                path = path.strip()
                if ('/' in path or '\\' in path) and looks_like_file_path(path):
                    _track_and_write(path, file_content)
                    print(f"[BACKEND] Extracted file from path-on-first-line pattern: {path}")
        
        # Pattern 2: Infer file path from TypeScript class/function definitions
        # Last resort — handles cases where AI outputs code without any File: markers
        if not materialized:
            entity_pattern = r'```(?:typescript|ts|javascript|js)?\n(@Entity|export (class|interface|enum) (\w+)(?:Entity|DTO|Dto|Controller|Service|Module|Guard|Middleware)[\s\S]*?)```'
            entity_matches = re.findall(entity_pattern, content, re.IGNORECASE)
            
            for match in entity_matches:
                code_content = match[1] if len(match) > 1 else match[0]
                class_name = match[2] if len(match) > 2 else "Unknown"
                
                # Infer file path from class name
                if 'Entity' in class_name or 'entity' in code_content.lower():
                    module_name = class_name.replace('Entity', '').lower()
                    path = f"backend/src/modules/{module_name}s/entities/{class_name.lower()}.entity.ts"
                elif 'Controller' in class_name:
                    module_name = class_name.replace('Controller', '').lower()
                    path = f"backend/src/modules/{module_name}s/{class_name.lower()}.controller.ts"
                elif 'Service' in class_name:
                    module_name = class_name.replace('Service', '').lower()
                    path = f"backend/src/modules/{module_name}s/{class_name.lower()}.service.ts"
                elif 'DTO' in class_name or 'Dto' in class_name:
                    path = f"backend/src/modules/common/dto/{class_name.lower()}.dto.ts"
                else:
                    continue
                
                _track_and_write(path, code_content)
                print(f"[BACKEND] Inferred file path from class: {path}")
        
        # Pattern 3: JSON artifacts such as API contracts and manifests
        for data in extract_json_objects(content, validator=lambda item: isinstance(item, dict)):
            json_content = json.dumps(data, indent=2)
            if 'endpoints' in data or 'api' in json_content.lower():
                path = ".artifacts/coding/API_CONTRACT.json"
            elif 'manifest' in json_content.lower():
                path = ".artifacts/coding/BACKEND_MANIFEST.json"
            else:
                continue

            _track_and_write(path, json_content)
        
        # Validation and diagnostics
        if not materialized:
            has_code_blocks = bool(re.search(r'```[\w+-]*\n', content))
            has_read_file_only = bool(re.search(r'OPERATION:\s*READ_FILE', content)) and \
                not bool(re.search(r'OPERATION:\s*WRITE_FILE', content)) and \
                not bool(re.search(r'(?://|#|--|/\*|<!--)\s*File:\s*\S+', content))
            if has_read_file_only:
                print(f"[BACKEND] WARNING: Response contained only READ_FILE operations (model confused protocol)")
            elif has_code_blocks:
                has_markers = bool(re.search(r'(?://|#|--|/\*|<!--)\s*File:\s*\S+', content)) or \
                    bool(re.search(r'OPERATION:\s*WRITE_FILE', content))
                if has_markers:
                    print(f"[BACKEND] WARNING: Has File: markers but 0 files extracted — possible regex gap")
                else:
                    print(f"[BACKEND] WARNING: Has code blocks but no File: markers ({len(content)} chars)")
            else:
                print(f"[BACKEND] WARNING: No code blocks found ({len(content)} chars)")
            print(f"[BACKEND] First 500 chars: {content[:500]}")
        
        print(f"[BACKEND] Materialized {len(materialized)} files")
        return materialized
    
    def _validate_phase(
        self,
        phase: BackendPhase,
        result: Dict[str, Any],
        tech_stack: Dict[str, Any] = None,
        context: Dict[str, Any] = None,
    ) -> List[str]:
        """Validate output of a backend phase"""
        errors = []
        
        if not result.get('success', False):
            errors.append(f"Phase {phase.value} did not complete successfully")
            return errors
        
        tech_stack = tech_stack or {}
        context = context or {}
        backend_lang = tech_stack.get('backend_language', 'TypeScript')
        backend_framework = tech_stack.get('backend_framework', 'nestjs')
        is_typescript = backend_lang.lower() in ('typescript', 'ts', 'javascript', 'js')
        
        # Phase-specific validation
        if phase == BackendPhase.MODELS:
            # Check for model files - support both Python and TypeScript
            has_models = any('model' in f.lower() or 'schema' in f.lower() or 'entity' in f.lower() for f in result.get('materialized_files', []))
            if not has_models:
                if is_typescript:
                    # Check for TypeScript/NestJS entities
                    entities_path = self.backend_src / 'modules'
                    if not entities_path.exists() or not list(entities_path.glob('**/*.entity.ts')) if entities_path.exists() else True:
                        # Also check for DTOs
                        dto_path = self.backend_src / 'modules'
                        if not dto_path.exists() or not list(dto_path.glob('**/*.dto.ts')) if dto_path.exists() else True:
                            errors.append("No model/entity files were generated")
                else:
                    # Check for Python models
                    models_path = self.backend_root / 'models'
                    if not models_path.exists() or not list(models_path.glob('*.py')) if models_path.exists() else True:
                        errors.append("No model files were generated")
            
            # CRITICAL: Check for backend entry points
            if backend_framework == 'nestjs' or is_typescript:
                main_ts = self.backend_src / 'main.ts'
                app_module = self.backend_src / 'app.module.ts'
                if not main_ts.exists():
                    errors.append("Missing backend/src/main.ts - NestJS entry point")
                if not app_module.exists():
                    errors.append("Missing backend/src/app.module.ts - NestJS root module")
            elif backend_framework == 'fastapi':
                main_py = self.backend_root / 'main.py'
                if not main_py.exists():
                    errors.append("Missing backend/main.py - FastAPI entry point")
        
        elif phase == BackendPhase.INTEGRATION:
            # Check for required artifacts
            if not self.artifact_manager.artifact_exists("coding/API_CONTRACT.json"):
                errors.append("API_CONTRACT.json not created")
            if not self.artifact_manager.artifact_exists("coding/FRONTEND_API_INTEGRATION.json"):
                errors.append("FRONTEND_API_INTEGRATION.json not created")
        
        elif phase == BackendPhase.SERVICES:
            # CRITICAL: Check that services were actually generated
            materialized_files = result.get('materialized_files', [])
            has_services = any('service' in f.lower() for f in materialized_files)
            if not has_services:
                errors.append("No service files were generated - controllers will fail!")
            
            # Check that services match controller dependencies
            controllers_result = context.get('controllers_result', {}) if context else {}
            controllers_files = controllers_result.get('files', {})
            
            if controllers_files:
                # Extract service names from controllers
                import re
                required_services = set()
                for controller_path, controller_content in controllers_files.items():
                    # Find service imports like: import { TasksService } from './tasks.service'
                    service_matches = re.findall(r'import\s+\{\s*(\w+Service)\s*\}', controller_content)
                    required_services.update(service_matches)
                
                # Check if required services were generated
                for service_name in required_services:
                    service_file = service_name.replace('Service', '').lower() + '.service.ts'
                    if not any(service_file in f.lower() for f in materialized_files):
                        errors.append(f"Missing service file for {service_name} (expected: {service_file})")
        
        elif phase == BackendPhase.CONTROLLERS:
            # Check that controllers were generated
            materialized_files = result.get('materialized_files', [])
            has_controllers = any('controller' in f.lower() for f in materialized_files)
            if not has_controllers:
                errors.append("No controller files were generated")
        
        return errors

    def _validate_phase_or_raise(
        self,
        phase: BackendPhase,
        result: Dict[str, Any],
        context: Dict[str, Any]
    ) -> None:
        """Recover once, then fail closed if the phase is still incomplete."""
        validation_errors = self._validate_phase(
            phase,
            result,
            context.get('tech_stack', {}) if context else None,
            context,
        )
        if not validation_errors:
            return

        print(f"[BACKEND] WARNING: Phase {phase.value} validation issues: {'; '.join(validation_errors)}")
        self._record_phase_review(phase, result, validation_errors)
        self._record_phase_repair(phase, validation_errors, context)
        self._recover_phase(phase, validation_errors, context)
        result = self._refresh_phase_result_from_disk(phase, result)
        if context is not None:
            context[f"{phase.value}_result"] = result

        validation_errors = self._validate_phase(
            phase,
            result,
            context.get('tech_stack', {}) if context else None,
            context,
        )
        if validation_errors:
            self._record_phase_review(phase, result, validation_errors)
            raise WorkflowException(
                f"Backend {phase.value} phase failed validation after recovery: {'; '.join(validation_errors)}"
            )
    
    def _recover_phase(
        self,
        phase: BackendPhase,
        errors: List[str],
        context: Dict[str, Any]
    ):
        """Attempt to recover from backend phase validation errors"""
        print(f"[BACKEND] Attempting recovery for backend phase {phase.value}...")
        
        tech_stack = context.get('tech_stack', {})
        
        if phase == BackendPhase.MODELS:
            self._create_minimal_models(tech_stack)
        elif phase == BackendPhase.INTEGRATION:
            self._create_minimal_api_contract()
        elif phase == BackendPhase.SERVICES:
            # CRITICAL: Recover missing services based on controllers
            self._create_minimal_services(tech_stack, context)
        elif phase == BackendPhase.CONTROLLERS:
            self._create_minimal_controllers(tech_stack)
        elif phase == BackendPhase.MODELS:
            # Also create entry points if missing
            self._create_minimal_backend_entry_points(tech_stack)
    
    def _create_minimal_backend_entry_points(self, tech_stack: Dict[str, Any]):
        """Create minimal backend entry points (main.ts, app.module.ts) if missing"""
        tech_stack = tech_stack or {}
        backend_lang = tech_stack.get('backend_language', 'TypeScript')
        backend_framework = tech_stack.get('backend_framework', 'nestjs')
        is_typescript = backend_lang.lower() in ('typescript', 'ts', 'javascript', 'js')
        
        if backend_framework == 'nestjs' or is_typescript:
            src_dir = self.backend_src
            src_dir.mkdir(parents=True, exist_ok=True)
            
            # Create main.ts if missing
            main_ts = src_dir / 'main.ts'
            if not main_ts.exists():
                main_ts_content = '''/**
 * NestJS Application Entry Point
 */
import { NestFactory } from '@nestjs/core';
import { ValidationPipe } from '@nestjs/common';
import { AppModule } from './app.module';

async function bootstrap() {
  const app = await NestFactory.create(AppModule);
  
  // Enable validation globally
  app.useGlobalPipes(new ValidationPipe({
    whitelist: true,
    forbidNonWhitelisted: true,
    transform: true,
  }));
  
  // Enable CORS
  app.enableCors();
  
  const port = process.env.PORT || 3000;
  await app.listen(port);
  console.log(`Application is running on: http://localhost:${port}`);
}

bootstrap();
'''
                self._tracked_write(main_ts, main_ts_content, 'src/main.ts')
                print("[BACKEND] Created minimal main.ts entry point")
            
            # Create app.module.ts if missing
            app_module = src_dir / 'app.module.ts'
            if not app_module.exists():
                app_module_content = '''/**
 * Root Application Module
 */
import { Module } from '@nestjs/common';
import { TypeOrmModule } from '@nestjs/typeorm';
import { ConfigModule, ConfigService } from '@nestjs/config';

@Module({
  imports: [
    // Configuration
    ConfigModule.forRoot({
      isGlobal: true,
      envFilePath: ['.env.local', '.env'],
    }),
    
    // Database - will be configured based on environment
    TypeOrmModule.forRootAsync({
      imports: [ConfigModule],
      useFactory: (configService: ConfigService) => ({
        type: 'postgres',
        host: configService.get('DB_HOST', 'localhost'),
        port: configService.get('DB_PORT', 5432),
        username: configService.get('DB_USERNAME', 'postgres'),
        password: configService.get('DB_PASSWORD', 'postgres'),
        database: configService.get('DB_NAME', 'app_db'),
        entities: [__dirname + '/**/*.entity{.ts,.js}'],
        synchronize: configService.get('NODE_ENV') !== 'production',
      }),
      inject: [ConfigService],
    }),
  ],
  controllers: [],
  providers: [],
})
export class AppModule {}
'''
                self._tracked_write(app_module, app_module_content, 'src/app.module.ts')
                print("[BACKEND] Created minimal app.module.ts")
        
        elif backend_framework == 'fastapi':
            main_py = self.project_root / 'main.py'
            if not main_py.exists():
                main_py_content = '''"""
FastAPI Application Entry Point
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="API",
    description="API Documentation",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {"message": "Welcome to the API"}


@app.get("/health")
async def health():
    return {"status": "healthy"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
'''
                self._tracked_write(main_py, main_py_content, 'main.py')
                print("[BACKEND] Created minimal main.py entry point")
    
    def _create_minimal_services(self, tech_stack: Dict[str, Any], context: Dict[str, Any]):
        """Create minimal service files based on controller dependencies"""
        print("[BACKEND] Creating minimal services as recovery...")
        
        tech_stack = tech_stack or {}
        backend_lang = tech_stack.get('backend_language', 'TypeScript')
        is_typescript = backend_lang.lower() in ('typescript', 'ts', 'javascript', 'js')
        
        # Get controllers to determine which services are needed
        controllers_result = context.get('controllers_result', {}) if context else {}
        controllers_files = controllers_result.get('files', {})
        
        # Extract service names from controllers
        import re
        required_services = set()
        for controller_path, controller_content in controllers_files.items():
            service_matches = re.findall(r'import\s+\{\s*(\w+Service)\s*\}', controller_content)
            required_services.update(service_matches)
        
        if is_typescript:
            # Create services for each required service
            for service_name in required_services:
                entity_name = service_name.replace('Service', '').lower()
                service_dir = self.project_root / "src" / "modules" / entity_name
                service_dir.mkdir(parents=True, exist_ok=True)
                
                minimal_service = f'''/**
 * {service_name} - Business Logic Service
 */
import {{ Injectable }} from '@nestjs/common';
import {{ InjectRepository }} from '@nestjs/typeorm';
import {{ Repository }} from 'typeorm';

@Injectable()
export class {service_name} {{
  // Add repository injection when entity is available
  
  async findAll() {{
    return [];
  }}
  
  async findOne(id: string) {{
    return null;
  }}
  
  async create(data: any) {{
    return data;
  }}
  
  async update(id: string, data: any) {{
    return data;
  }}
  
  async remove(id: string) {{
    return true;
  }}
}}
'''
                service_file = service_dir / f"{entity_name}.service.ts"
                self._tracked_write(service_file, minimal_service, f"src/modules/{entity_name}/{entity_name}.service.ts")
                print(f"[BACKEND] Created minimal service: {service_name}")
            
            # If no services were detected, create a default UsersService
            if not required_services:
                service_dir = self.project_root / "src" / "modules" / "users"
                service_dir.mkdir(parents=True, exist_ok=True)
                
                minimal_service = '''/**
 * UsersService - Business Logic Service
 */
import { Injectable } from '@nestjs/common';

@Injectable()
export class UsersService {
  async findAll() {
    return [];
  }
  
  async findOne(id: string) {
    return null;
  }
  
  async create(data: any) {
    return data;
  }
  
  async update(id: string, data: any) {
    return data;
  }
  
  async remove(id: string) {
    return true;
  }
}
'''
                self._tracked_write(service_dir / "users.service.ts", minimal_service, "src/modules/users/users.service.ts")
                print("[BACKEND] Created default UsersService")
    
    def _create_minimal_controllers(self, tech_stack: Dict[str, Any]):
        """Create minimal controller files as fallback"""
        print("[BACKEND] Creating minimal controllers as recovery...")
        
        tech_stack = tech_stack or {}
        backend_lang = tech_stack.get('backend_language', 'TypeScript')
        is_typescript = backend_lang.lower() in ('typescript', 'ts', 'javascript', 'js')
        
        if is_typescript:
            controller_dir = self.project_root / "src" / "modules" / "users"
            controller_dir.mkdir(parents=True, exist_ok=True)
            
            minimal_controller = '''/**
 * Users Controller
 */
import { Controller, Get, Post, Put, Delete, Body, Param } from '@nestjs/common';
import { UsersService } from './users.service';

@Controller('users')
export class UsersController {
  constructor(private readonly usersService: UsersService) {}

  @Get()
  findAll() {
    return this.usersService.findAll();
  }

  @Get(':id')
  findOne(@Param('id') id: string) {
    return this.usersService.findOne(id);
  }

  @Post()
  create(@Body() data: any) {
    return this.usersService.create(data);
  }

  @Put(':id')
  update(@Param('id') id: string, @Body() data: any) {
    return this.usersService.update(id, data);
  }

  @Delete(':id')
  remove(@Param('id') id: string) {
    return this.usersService.remove(id);
  }
}
'''
            self._tracked_write(controller_dir / "users.controller.ts", minimal_controller, "src/modules/users/users.controller.ts")
            print("[BACKEND] Created minimal UsersController")
    
    def _create_minimal_models(self, tech_stack: Dict[str, Any] = None):
        """Create minimal model files as fallback - supports both Python and TypeScript"""
        tech_stack = tech_stack or {}
        backend_lang = tech_stack.get('backend_language', 'TypeScript')
        is_typescript = backend_lang.lower() in ('typescript', 'ts', 'javascript', 'js')
        
        if is_typescript:
            # Create NestJS/TypeScript entities and DTOs
            modules_dir = self.project_root / "src" / "modules" / "users" / "entities"
            modules_dir.mkdir(parents=True, exist_ok=True)
            
            minimal_entity = '''/**
 * User Entity - TypeORM Entity
 */
import { Entity, PrimaryGeneratedColumn, Column, CreateDateColumn, UpdateDateColumn } from 'typeorm';

@Entity('users')
export class User {
  @PrimaryGeneratedColumn('uuid')
  id: string;

  @Column({ unique: true })
  email: string;

  @Column()
  password: string;

  @Column({ nullable: true })
  name: string;

  @CreateDateColumn()
  createdAt: Date;

  @UpdateDateColumn()
  updatedAt: Date;
}
'''
            self._tracked_write(modules_dir / "user.entity.ts", minimal_entity, "src/modules/users/entities/user.entity.ts")
            
            # Create DTOs directory
            dto_dir = self.project_root / "src" / "modules" / "users" / "dto"
            dto_dir.mkdir(parents=True, exist_ok=True)
            
            minimal_dto = '''/**
 * User DTOs
 */
import { IsEmail, IsString, IsOptional, MinLength } from 'class-validator';

export class CreateUserDto {
  @IsEmail()
  email: string;

  @IsString()
  @MinLength(8)
  password: string;

  @IsString()
  @IsOptional()
  name?: string;
}

export class UpdateUserDto {
  @IsString()
  @IsOptional()
  name?: string;

  @IsEmail()
  @IsOptional()
  email?: string;
}

export class UserResponseDto {
  id: string;
  email: string;
  name: string;
  createdAt: Date;
  updatedAt: Date;
}
'''
            self._tracked_write(dto_dir / "user.dto.ts", minimal_dto, "src/modules/users/dto/user.dto.ts")
            print("[BACKEND] Created minimal TypeScript entities and DTOs")
        else:
            # Create Python/Pydantic models
            models_dir = self.project_root / "models"
            models_dir.mkdir(parents=True, exist_ok=True)
            
            minimal_model = '''"""
Minimal model definitions
"""
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime

class BaseResponse(BaseModel):
    success: bool = True
    message: str = ""

class ErrorResponse(BaseModel):
    success: bool = False
    error: str
    detail: Optional[str] = None
'''
            self._tracked_write(models_dir / "__init__.py", minimal_model, "models/__init__.py")
            print("[BACKEND] Created minimal Python models")
    
    def _create_minimal_api_contract(self):
        """Create minimal API contract as fallback"""
        
        contract = {
            "version": "1.0.0",
            "endpoints": [],
            "models": {},
            "generated_at": datetime.now().isoformat()
        }
        
        self.artifact_manager.write_artifact("coding/API_CONTRACT.json", json.dumps(contract, indent=2))
        
        integration = {
            "version": "1.0.0",
            "base_url": "/api",
            "endpoints": [],
            "helpers": {}
        }
        
        self.artifact_manager.write_artifact("coding/FRONTEND_API_INTEGRATION.json", json.dumps(integration, indent=2))
        print("[BACKEND] Created minimal API contract")
    
    def _create_backend_project_setup(self, tech_stack: Dict[str, Any]):
        """Create backend project setup files (package.json, tsconfig.json, nest-cli.json).
        
        This is called as a fallback when the PROJECT_SETUP phase fails.
        """
        backend_framework = tech_stack.get('backend_framework', 'nestjs')
        
        # package.json for NestJS
        package_json = {
            "name": "backend",
            "version": "1.0.0",
            "description": "NestJS backend application",
            "scripts": {
                "build": "nest build",
                "format": "prettier --write \"src/**/*.ts\" \"test/**/*.ts\"",
                "start": "nest start",
                "start:dev": "nest start --watch",
                "start:debug": "nest start --debug --watch",
                "start:prod": "node dist/main",
                "lint": "eslint \"{src,apps,libs,test}/**/*.ts\" --fix",
                "test": "jest",
                "test:watch": "jest --watch",
                "test:cov": "jest --coverage",
                "test:debug": "node --inspect-brk -r tsconfig-paths/register -r ts-node/register node_modules/.bin/jest --runInBand",
                "test:e2e": "jest --config ./test/jest-e2e.json"
            },
            "dependencies": {
                "@nestjs/common": "^10.0.0",
                "@nestjs/core": "^10.0.0",
                "@nestjs/platform-express": "^10.0.0",
                "@nestjs/typeorm": "^10.0.0",
                "@nestjs/config": "^3.0.0",
                "@nestjs/jwt": "^10.0.0",
                "@nestjs/passport": "^10.0.0",
                "passport": "^0.6.0",
                "passport-jwt": "^4.0.1",
                "passport-local": "^1.0.0",
                "typeorm": "^0.3.17",
                "reflect-metadata": "^0.1.13",
                "rxjs": "^7.8.1",
                "class-validator": "^0.14.0",
                "class-transformer": "^0.5.1",
                "bcrypt": "^5.1.1",
                "sqlite3": "^5.1.6"
            },
            "devDependencies": {
                "@nestjs/cli": "^10.0.0",
                "@nestjs/schematics": "^10.0.0",
                "@nestjs/testing": "^10.0.0",
                "@types/express": "^4.17.17",
                "@types/jest": "^29.5.2",
                "@types/node": "^20.3.1",
                "@types/passport-jwt": "^3.0.8",
                "@types/passport-local": "^1.0.35",
                "@types/bcrypt": "^5.0.0",
                "@typescript-eslint/eslint-plugin": "^6.0.0",
                "@typescript-eslint/parser": "^6.0.0",
                "eslint": "^8.42.0",
                "eslint-config-prettier": "^9.0.0",
                "eslint-plugin-prettier": "^5.0.0",
                "jest": "^29.5.0",
                "prettier": "^3.0.0",
                "source-map-support": "^0.5.21",
                "ts-jest": "^29.1.0",
                "ts-loader": "^9.4.3",
                "ts-node": "^10.9.1",
                "tsconfig-paths": "^4.2.0",
                "typescript": "^5.1.3"
            }
        }
        
        package_path = self.backend_root / "package.json"
        package_path.parent.mkdir(parents=True, exist_ok=True)
        self._tracked_write(package_path, json.dumps(package_json, indent=2), "backend/package.json")
        
        # tsconfig.json
        tsconfig = {
            "compilerOptions": {
                "module": "commonjs",
                "declaration": True,
                "removeComments": True,
                "emitDecoratorMetadata": True,
                "experimentalDecorators": True,
                "allowSyntheticDefaultImports": True,
                "target": "ES2021",
                "sourceMap": True,
                "outDir": "./dist",
                "baseUrl": "./",
                "incremental": True,
                "skipLibCheck": True,
                "strictNullChecks": True,
                "noImplicitAny": True,
                "strictBindCallApply": True,
                "forceConsistentCasingInFileNames": True,
                "noFallthroughCasesInSwitch": True,
                "paths": {
                    "@/*": ["src/*"]
                }
            }
        }
        
        tsconfig_path = self.backend_root / "tsconfig.json"
        self._tracked_write(tsconfig_path, json.dumps(tsconfig, indent=2), "backend/tsconfig.json")
        
        # nest-cli.json
        nest_cli = {
            "$schema": "https://json.schemastore.org/nest-cli",
            "collection": "@nestjs/schematics",
            "sourceRoot": "src",
            "compilerOptions": {
                "deleteOutDir": True
            }
        }
        
        nest_cli_path = self.backend_root / "nest-cli.json"
        self._tracked_write(nest_cli_path, json.dumps(nest_cli, indent=2), "backend/nest-cli.json")
        
        # Create main.ts entry point
        self.backend_src.mkdir(parents=True, exist_ok=True)
        
        main_ts = '''import { NestFactory } from '@nestjs/core';
import { ValidationPipe } from '@nestjs/common';
import { AppModule } from './app.module';

async function bootstrap() {
    const app = await NestFactory.create(AppModule);
    
    // Enable CORS for frontend
    app.enableCors({
        origin: ['http://localhost:5173', 'http://localhost:3000'],
        credentials: true
    });
    
    // Enable validation globally
    app.useGlobalPipes(new ValidationPipe({
        whitelist: true,
        transform: true
    }));
    
    // Set global prefix
    app.setGlobalPrefix('api');
    
    const port = process.env.PORT || 3000;
    await app.listen(port);
    console.log(`Backend running on http://localhost:${port}`);
}
bootstrap();
'''
        main_path = self.backend_src / "main.ts"
        self._tracked_write(main_path, main_ts, "backend/src/main.ts")
        
        # Create app.module.ts
        app_module = '''import { Module } from '@nestjs/common';
import { TypeOrmModule } from '@nestjs/typeorm';
import { ConfigModule } from '@nestjs/config';

@Module({
    imports: [
        ConfigModule.forRoot({ isGlobal: true }),
        TypeOrmModule.forRoot({
            type: 'sqlite',
            database: 'database.sqlite',
            entities: [],
            synchronize: true,
            autoLoadEntities: true
        })
    ],
    controllers: [],
    providers: []
})
export class AppModule {}
'''
        app_module_path = self.backend_src / "app.module.ts"
        self._tracked_write(app_module_path, app_module, "backend/src/app.module.ts")
        
        print(f"[BACKEND] Created backend project setup files in {self.backend_root}")
    
    def _create_nestjs_modules(self, context: Dict[str, Any]):
        """Create NestJS module files for each feature module.
        
        NestJS requires *.module.ts files for each feature module.
        This method analyzes controllers and services to generate proper module files.
        """
        import re
        
        if not self.backend_src.exists():
            return
        
        # Find all modules directory
        modules_dir = self.backend_src / "modules"
        if not modules_dir.exists():
            # Try to find modules in subdirectories
            modules_dir = self.backend_src
        
        modules_created = []
        
        # Process each subdirectory that has controllers or services
        for feature_dir in modules_dir.iterdir():
            if not feature_dir.is_dir():
                continue
            
            feature_name = feature_dir.name
            module_file = feature_dir / f"{feature_name}.module.ts"
            
            if module_file.exists():
                continue
            
            # Find controllers in this directory
            controllers = []
            for ctrl_file in feature_dir.glob("*.controller.ts"):
                ctrl_name = ctrl_file.stem
                controllers.append(ctrl_name)
            
            # Find services in this directory
            services = []
            for svc_file in feature_dir.glob("*.service.ts"):
                svc_name = svc_file.stem
                services.append(svc_name)
            
            # Find entities in this directory
            entities = []
            for entity_file in feature_dir.glob("*.entity.ts"):
                entity_name = entity_file.stem
                entities.append(entity_name)
            
            if not controllers and not services:
                continue
            
            # Generate module file
            imports = []
            imports_str = ""
            
            if entities:
                imports.append("import { TypeOrmModule } from '@nestjs/typeorm';")
                for entity in entities:
                    imports.append(f"import {{ {entity} }} from './{entity}.entity';")
                imports_str = "\n".join(imports) + "\n"
            
            for ctrl in controllers:
                imports.append(f"import {{ {ctrl} }} from './{ctrl}.ts';")
            for svc in services:
                imports.append(f"import {{ {svc} }} from './{svc}.ts';")
            
            imports_str = "\n".join(set(imports)) + "\n"
            
            controllers_str = ", ".join([c.split('.')[0] for c in controllers]) if controllers else ""
            providers_str = ", ".join([s.split('.')[0] for s in services]) if services else ""
            entities_str = ", ".join([e.split('.')[0] for e in entities]) if entities else ""
            
            module_content = f'''{imports_str}
import {{ Module }} from '@nestjs/common';

@Module({{
    imports: [
        TypeOrmModule.forFeature([{entities_str}])
    ],
    controllers: [{controllers_str}],
    providers: [{providers_str}],
    exports: [{providers_str}]
}})
export class {feature_name.capitalize()}Module {{}}
'''
            
            rel_path = str(module_file.relative_to(self.project_root))
            self._tracked_write(module_file, module_content, rel_path)
            modules_created.append(rel_path)
        
        if modules_created:
            print(f"[BACKEND] Created {len(modules_created)} NestJS module files: {modules_created}")
    
    def _generate_manifest(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Generate final BACKEND_MANIFEST.json combining all phases"""
        
        manifest = {
            "version": "1.0.0",
            "generated_at": datetime.now().isoformat(),
            "tech_stack": context.get('tech_stack', {}),
            "phases": {},
            "files": []
        }
        
        for phase in BackendPhase:
            phase_result = context.get(f"{phase.value}_result", {})
            manifest["phases"][phase.value] = {
                "success": phase_result.get("success", False),
                "files_generated": len(phase_result.get("materialized_files", []))
            }
        
        for file_path in self.all_materialized_files:
            file_full_path = self.project_root / file_path
            if file_full_path.exists():
                manifest["files"].append({
                    "path": file_path,
                    "size": file_full_path.stat().st_size
                })
        
        manifest_path = self.project_root / ".artifacts" / "coding" / "BACKEND_MANIFEST.json"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        
        print(f"[BACKEND] Generated BACKEND_MANIFEST.json with {len(manifest['files'])} files")
        
        return manifest


def detect_backend_scope(user_prompt: str) -> Dict[str, bool]:
    """
    Detect if backend is needed from user prompt.
    
    Args:
        user_prompt: Natural language project description
        
    Returns:
        Dict with needs_backend, needs_database flags
    """
    prompt_lower = user_prompt.lower()

    # ── NEW RULE ────────────────────────────────────────────────────────────
    # Default = frontend-only. Backend enabled only when the prompt explicitly
    # mentions backend technology or requests a full-stack / API build.
    # ────────────────────────────────────────────────────────────────────────
    needs_backend = False
    needs_database = False

    frontend_only_keywords = [
        'frontend-only', 'frontend only', 'no backend', 'without backend',
        'just frontend', 'only frontend', 'static website', 'static site',
        'html and css',
    ]
    if any(keyword in prompt_lower for keyword in frontend_only_keywords):
        print("[BACKEND] Frontend-only mode: no backend keywords found in prompt.")
        return {
            "needs_backend": False,
            "needs_database": False,
        }

    # Keywords that signal a backend is required
    backend_trigger_keywords = [
        # Explicit intent
        'backend', 'back-end', 'back end',
        'full stack', 'full-stack', 'fullstack',
        # API / server-side
        'rest api', 'restful api', 'graphql', 'api server', 'api backend',
        'server side', 'server-side', 'serverside',
        'api', 'apis', 'secure api', 'api integration',
        # Backend frameworks
        'nestjs', 'nest.js', 'nest js',
        'express', 'expressjs', 'express.js',
        'django', 'flask', 'fastapi', 'fast api',
        'spring boot', 'springboot', 'spring framework',
        'ruby on rails', 'rails api',
        'laravel', 'symfony',
        # Database (implies a backend is needed)
        'postgresql', 'postgres', 'mysql', 'mongodb', 'prisma orm',
        'sqlite', 'redis', 'typeorm',
        'database', 'databases', 'data storage',
        # Authentication & Authorization (implies backend)
        'authentication', 'authorization', 'auth', 'login system',
        'user authentication', 'role-based', 'role based',
        'jwt', 'oauth', 'session management',
        # Data processing & storage
        'data processing', 'data storage', 'data management',
        'crud', 'create read update delete',
        'user management', 'user data', 'user accounts',
        # Security features (implies backend)
        'data security', 'audit logging', 'audit log',
        'encryption', 'secure storage', 'access control',
        # Integration features
        'integrate with', 'integration with', 'third-party',
        'external api', 'external service',
        # AI/ML with data persistence
        'machine learning', 'ml model', 'ai model', 'nlp',
        'natural language processing', 'predictive model',
        'model training', 'model inference',
        # Enterprise features
        'enterprise', 'enterprise-grade', 'scalable',
        'multi-tenant', 'multi user', 'workflow',
        'document processing', 'file upload', 'file storage',
        # Platform/System indicators
        'platform', 'system', 'service', 'microservice',
        'web application', 'web app', 'application',
    ]

    for keyword in backend_trigger_keywords:
        if keyword in prompt_lower:
            needs_backend = True
            needs_database = True
            print(f"[BACKEND] Backend enabled (keyword: '{keyword}')")
            break

    # Override: backend-only (no frontend)
    backend_only_keywords = [
        'backend only', 'back-end only', 'api only', 'server only',
        'just backend', 'just back-end', 'only backend', 'only back-end',
        'no frontend', 'no front-end', 'without frontend', 'without front-end',
    ]
    for keyword in backend_only_keywords:
        if keyword in prompt_lower:
            needs_backend = True
            needs_database = True
            print(f"[BACKEND] Backend-only mode detected (keyword: '{keyword}')")
            break

    if not needs_backend:
        print("[BACKEND] Frontend-only mode: no backend keywords found in prompt.")

    return {
        'needs_backend': needs_backend,
        'needs_database': needs_database
    }
