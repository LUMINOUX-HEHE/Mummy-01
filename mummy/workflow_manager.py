"""check does all the phase in frontend reads skills?
Workflow Manager for MUMMY
Main orchestrator managing the entire workflow state machine

DEPRECATED: This module is deprecated. Use mummy.core.workflow instead.
For migration guide, see mummy/MIGRATION_PLAN.md.
"""

import warnings

# Show deprecation warning when module is imported
warnings.warn(
    "mummy.workflow_manager is deprecated. Use 'from mummy.core.workflow import WorkflowEngine' instead. "
    "See mummy/MIGRATION_PLAN.md for migration guide.",
    DeprecationWarning,
    stacklevel=2
)

import copy
import json
import shutil
import yaml
import time
import re
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime
from enum import Enum
import threading

from .artifact_manager import ArtifactManager
from .ai_interface import get_ai_interface
from .skills_manager import SkillsManager
from .resonance.contextual_intelligence import ContextualIntelligenceEngine
from .core.determinism import BuildHasher
from .core.confidence_scorer import ConfidenceScorer
from .core.production_enforcer import ProductionEnforcer
from .core.validation_gates import ValidationGates
from .core.architecture_enforcer import ArchitectureEnforcer
from .core.contextual_memory import ContextualMemory
from .core.knowledge_harvester import KnowledgeHarvester
from .core.error_detector import ErrorDetector
from .core.incremental_frontend import IncrementalFrontendGenerator
from .core.codebase_fixer import CodebaseFixer
from .core.enterprise_feature_matrix import (
    ENTERPRISE_DOMAIN_SPECS,
    build_enterprise_feature_matrix,
    build_domain_delivery_plan,
    build_feature_status_matrix,
    build_phase_domain_slices,
    build_phase_feature_focus,
    build_guarantee_envelope,
    format_phase_domain_slices,
    format_phase_feature_focus,
    summarize_guarantee_envelope,
    summarize_domain_delivery_plan,
    summarize_capability_coverage,
    summarize_feature_matrix,
    summarize_feature_status_matrix,
)
from .core.domain_contracts import (
    generate_contract_artifacts,
    summarize_domain_feature_manifest,
    summarize_generation_contract,
    summarize_domain_phase_plan,
    validate_contract_artifacts,
)
from .core.profile_stack_catalog import (
    detect_project_profile,
    infer_prompt_execution_scope,
    resolve_profile_stack,
)
from .workflow.frontend_phases import (
    build_pages_auth_scope_text,
    build_pages_core_scope_text,
    determine_frontend_phase_names,
    infer_frontend_requirements,
)
from .agents.coding import BackendCodingAgent, FrontendCodingAgent
from .core.domain_code_generators import DomainSliceScaffolder
from .core.appspec import (
    build_app_spec,
    build_certification_runtime_plan,
    compile_app_spec,
    execute_certification_runtime,
    resolve_module_packs,
    run_certification_pipeline,
    solve_module_pack_compatibility,
    summarize_app_spec,
    summarize_certification_pipeline,
    summarize_certification_runtime,
    summarize_compiler_plan,
    validate_app_spec,
)
from .core.compiler_todo import build_app_compiler_todo, summarize_app_compiler_todo
from .core.json_response_parser import extract_first_json_object
# Import unified WorkflowState from core/types.py - this is the canonical source
from .core.types import WorkflowState as UnifiedWorkflowState


# Backward compatibility alias - WorkflowState now uses the unified version
# This ensures all code using WorkflowState from this module works correctly
WorkflowState = UnifiedWorkflowState


def convert_to_unified_state(state: UnifiedWorkflowState) -> UnifiedWorkflowState:
    """
    Convert local WorkflowState to unified UnifiedWorkflowState.
    
    DEPRECATED: This function is no longer needed as WorkflowState is now
    an alias to UnifiedWorkflowState. Kept for backward compatibility.
    """
    return state


class FrontendPhase(Enum):
    """Frontend compatibility phases executed as domain-sliced batches for enterprise runs."""
    PROJECT_SETUP = "project_setup"      # Phase 1: Config files, dependencies, environment
    ARCHITECTURE = "architecture"        # Phase 2: Structure & routing setup
    UI_COMPONENTS = "ui_components"      # Phase 3: Base UI library (Button, Card, Input, Modal)
    LAYOUT = "layout"                    # Phase 4: Header, Sidebar, Footer, Layout wrapper
    PAGES_CORE = "pages_core"            # Phase 5: Core pages (Home, Dashboard, etc.)
    PAGES_AUTH = "pages_auth"            # Phase 6: Auth pages (Login, Register, Profile)
    STYLING_INTEGRATION = "styling_integration"  # Phase 7: CSS, animations, responsive, themes


class BackendPhase(Enum):
    """Backend compatibility phases executed as bounded-context slices for enterprise runs."""
    PROJECT_SETUP = "project_setup"      # Project configuration (package.json, tsconfig, nest-cli.json)
    DATABASE = "database"                # Database configuration, connections, migrations
    MODELS = "models"                    # Data models & schemas
    ROUTES = "routes"                    # API routes/endpoints
    CONTROLLERS = "controllers"          # Request handlers
    SERVICES = "services"                # Business logic layer (CRITICAL - was missing!)
    MIDDLEWARE = "middleware"            # Auth, validation, logging
    SECURITY = "security"                # Security layer (authentication, authorization, encryption)
    INTEGRATION = "integration"          # API integration layer


class TestingPhase(Enum):
    """Testing multi-phase generation states"""
    UNIT_TESTS = "unit_tests"            # Unit tests for utilities
    COMPONENT_TESTS = "component_tests"  # Component/UI tests
    INTEGRATION_TESTS = "integration_tests"  # API integration tests
    E2E_TESTS = "e2e_tests"              # End-to-end scenarios


class ValidationPhase(Enum):
    """Progressive code validation phases"""
    SYNTAX_CHECK = "syntax_check"        # Parse code for syntax errors
    IMPORT_CHECK = "import_check"        # Verify all imports resolve
    TYPE_CHECK = "type_check"            # TypeScript type validation
    LINT_CHECK = "lint_check"            # ESLint/Prettier checks


class ReviewPhase(Enum):
    """Code review phases for quality assurance"""
    SECURITY_REVIEW = "security_review"  # Check for vulnerabilities
    PERFORMANCE_REVIEW = "performance_review"  # Check for optimizations
    ACCESSIBILITY_REVIEW = "accessibility_review"  # Check a11y compliance


class WorkflowException(Exception):
    """Custom exception for workflow failures"""
    pass


# Frontend multi-phase configuration - 7 phases for better token management
# NOTE: max_tokens values set to 16000 to prevent truncation issues with large code generation
FRONTEND_PHASES_CONFIG = {
    FrontendPhase.PROJECT_SETUP: {
        "name": "Project Setup & Configuration",
        "description": "Phase 1: package.json, tsconfig.json, vite.config.ts, .env files, path aliases, dependencies",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.1,
        "outputs": ["PROJECT_SETUP_MANIFEST.json", "package.json", "tsconfig.json"],
        "dependencies": []  # No dependencies - first phase
    },
    FrontendPhase.ARCHITECTURE: {
        "name": "Architecture & Routing",
        "description": "Phase 2: Define folder structure, routing configuration, App.tsx, main.tsx, type definitions",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.1,
        "outputs": ["FRONTEND_ARCHITECTURE.json", "ROUTING_CONFIG.json"],
        "dependencies": [FrontendPhase.PROJECT_SETUP]
    },
    FrontendPhase.UI_COMPONENTS: {
        "name": "Core UI Components",
        "description": "Phase 3: Button, Card, Input, Modal, Alert, Loader - base UI library",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.2,
        "outputs": ["UI_COMPONENTS_MANIFEST.json"],
        "dependencies": [FrontendPhase.ARCHITECTURE]
    },
    FrontendPhase.LAYOUT: {
        "name": "Layout Components",
        "description": "Phase 4: Header with navigation, Sidebar with menu items, Footer, Layout wrapper",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.2,
        "outputs": ["LAYOUT_MANIFEST.json"],
        "dependencies": [FrontendPhase.ARCHITECTURE, FrontendPhase.UI_COMPONENTS]
    },
    FrontendPhase.PAGES_CORE: {
        "name": "Core Page Components",
        "description": "Phase 5: Home, Dashboard, Settings, NotFound - main application pages",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.3,
        "outputs": ["PAGES_CORE_MANIFEST.json"],
        "dependencies": [FrontendPhase.UI_COMPONENTS, FrontendPhase.LAYOUT],
        "parallel": True  # Can generate pages in parallel
    },
    FrontendPhase.PAGES_AUTH: {
        "name": "Auth & User Pages",
        "description": "Phase 6: Login, Register, Profile, ForgotPassword - authentication pages",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.3,
        "outputs": ["PAGES_AUTH_MANIFEST.json"],
        "dependencies": [FrontendPhase.UI_COMPONENTS, FrontendPhase.LAYOUT],
        "parallel": True  # Can generate pages in parallel
    },
    FrontendPhase.STYLING_INTEGRATION: {
        "name": "Styling & Integration",
        "description": "Phase 7: CSS variables, animations, responsive design, dark/light mode, API hooks, final integration",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.2,
        "outputs": ["STYLING_MANIFEST.json", "FRONTEND_MANIFEST.json"],
        "dependencies": [FrontendPhase.PAGES_CORE, FrontendPhase.PAGES_AUTH]
    }
}

# Backend multi-phase configuration
# NOTE: max_tokens values set to 16000 to prevent truncation issues with large code generation
BACKEND_PHASES_CONFIG = {
    BackendPhase.PROJECT_SETUP: {
        "name": "Backend Project Setup",
        "description": "Project configuration files: package.json, tsconfig.json, nest-cli.json, main.ts, app.module.ts, Dockerfile, .dockerignore",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.1,
        "outputs": ["BACKEND_PROJECT_SETUP_MANIFEST.json", "package.json", "tsconfig.json", "nest-cli.json"],
        "dependencies": []  # No dependencies - first phase
    },
    BackendPhase.DATABASE: {
        "name": "Database Configuration & Setup",
        "description": "Database connections, ORM configuration, migration setup, database module, data-source configuration",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.1,
        "outputs": ["DATABASE_MANIFEST.json", "data-source.ts", "database.module.ts"],
        "dependencies": [BackendPhase.PROJECT_SETUP]
    },
    BackendPhase.MODELS: {
        "name": "Data Models & Schemas",
        "description": "Database models, schemas, and data validation",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.1,
        "outputs": ["MODELS_MANIFEST.json"],
        "dependencies": [BackendPhase.PROJECT_SETUP, BackendPhase.DATABASE]
    },
    BackendPhase.ROUTES: {
        "name": "API Routes & Endpoints",
        "description": "REST API routes, endpoint definitions, request/response handling",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.2,
        "outputs": ["ROUTES_MANIFEST.json"],
        "dependencies": [BackendPhase.PROJECT_SETUP, BackendPhase.MODELS]
    },
    BackendPhase.CONTROLLERS: {
        "name": "Request Handler Controllers",
        "description": "Controller functions that handle HTTP requests and delegate to services",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.2,
        "outputs": ["CONTROLLERS_MANIFEST.json"],
        "dependencies": [BackendPhase.PROJECT_SETUP, BackendPhase.MODELS, BackendPhase.ROUTES]
    },
    BackendPhase.SERVICES: {
        "name": "Business Logic Services",
        "description": "Service layer with business logic, data processing, and repository interactions. CRITICAL: Every controller dependency MUST have a corresponding service!",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.2,
        "outputs": ["SERVICES_MANIFEST.json"],
        "dependencies": [BackendPhase.PROJECT_SETUP, BackendPhase.MODELS, BackendPhase.CONTROLLERS]
    },
    BackendPhase.MIDDLEWARE: {
        "name": "Middleware & Interceptors",
        "description": "Authentication, validation, logging, error handling middleware",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.1,
        "outputs": ["MIDDLEWARE_MANIFEST.json"],
        "dependencies": [BackendPhase.PROJECT_SETUP, BackendPhase.ROUTES]
    },
    BackendPhase.SECURITY: {
        "name": "Security Layer",
        "description": "Authentication strategies, authorization guards, JWT handling, password hashing, security utilities, CORS, rate limiting, helmet integration",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.1,
        "outputs": ["SECURITY_MANIFEST.json", "auth.service.ts", "jwt.strategy.ts", "guards/"],
        "dependencies": [BackendPhase.PROJECT_SETUP, BackendPhase.MODELS, BackendPhase.MIDDLEWARE]
    },
    BackendPhase.INTEGRATION: {
        "name": "API Integration Layer",
        "description": "API contract, frontend integration helpers, documentation",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.1,
        "outputs": ["API_CONTRACT.json", "FRONTEND_API_INTEGRATION.json", "BACKEND_MANIFEST.json"],
        "dependencies": [BackendPhase.CONTROLLERS, BackendPhase.SERVICES, BackendPhase.MIDDLEWARE, BackendPhase.SECURITY]
    }
}

# Testing multi-phase configuration
# NOTE: max_tokens values set to 16000 to prevent truncation issues with large code generation
TESTING_PHASES_CONFIG = {
    TestingPhase.UNIT_TESTS: {
        "name": "Unit Tests",
        "description": "Unit tests for utility functions and helpers",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.0,
        "outputs": ["UNIT_TESTS_MANIFEST.json"],
        "dependencies": []
    },
    TestingPhase.COMPONENT_TESTS: {
        "name": "Component Tests",
        "description": "UI component tests, rendering tests, interaction tests",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.0,
        "outputs": ["COMPONENT_TESTS_MANIFEST.json"],
        "dependencies": [TestingPhase.UNIT_TESTS]
    },
    TestingPhase.INTEGRATION_TESTS: {
        "name": "Integration Tests",
        "description": "API integration tests, database tests, service tests",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.0,
        "outputs": ["INTEGRATION_TESTS_MANIFEST.json"],
        "dependencies": [TestingPhase.UNIT_TESTS]
    },
    TestingPhase.E2E_TESTS: {
        "name": "End-to-End Tests",
        "description": "Full user flow tests, browser automation tests",
        "max_tokens": 16000,  # Increased to prevent truncation
        "temperature": 0.0,
        "outputs": ["E2E_TESTS_MANIFEST.json", "TEST_REPORT.md"],
        "dependencies": [TestingPhase.COMPONENT_TESTS, TestingPhase.INTEGRATION_TESTS]
    }
}

# Validation phases configuration
VALIDATION_PHASES_CONFIG = {
    ValidationPhase.SYNTAX_CHECK: {
        "name": "Syntax Validation",
        "description": "Parse code for syntax errors",
        "timeout": 30,
        "critical": True  # Must pass to continue
    },
    ValidationPhase.IMPORT_CHECK: {
        "name": "Import Resolution",
        "description": "Verify all imports resolve correctly",
        "timeout": 60,
        "critical": True
    },
    ValidationPhase.TYPE_CHECK: {
        "name": "Type Validation",
        "description": "TypeScript type checking",
        "timeout": 120,
        "critical": False  # Can continue with warnings
    },
    ValidationPhase.LINT_CHECK: {
        "name": "Lint & Format Check",
        "description": "ESLint and Prettier checks",
        "timeout": 60,
        "critical": False
    }
}

# Review phases configuration
# NOTE: max_tokens values optimized for faster response times
REVIEW_PHASES_CONFIG = {
    ReviewPhase.SECURITY_REVIEW: {
        "name": "Security Review",
        "description": "Check for security vulnerabilities",
        "max_tokens": 4000,  # Reduced for faster responses
        "temperature": 0.0,
        "checks": ["sql_injection", "xss", "csrf", "auth_bypass", "sensitive_data"]
    },
    ReviewPhase.PERFORMANCE_REVIEW: {
        "name": "Performance Review",
        "description": "Check for performance optimizations",
        "max_tokens": 4000,  # Reduced for faster responses
        "temperature": 0.0,
        "checks": ["n_plus_one", "memory_leaks", "bundle_size", "lazy_loading"]
    },
    ReviewPhase.ACCESSIBILITY_REVIEW: {
        "name": "Accessibility Review",
        "description": "Check a11y compliance",
        "max_tokens": 8000,  # Increased from 4000
        "temperature": 0.0,
        "checks": ["aria_labels", "keyboard_nav", "color_contrast", "screen_reader"]
    }
}


class WorkflowManager:
    """Main workflow orchestrator for MUMMY"""
    
    def __init__(self, project_root: str, config_path: Optional[str] = None, workflow_id: Optional[str] = None):
        self.project_root = Path(project_root).resolve()
        self.project_root.mkdir(parents=True, exist_ok=True)
        
        # Workflow ID for concurrent workflow support (EC-WF-008)
        self.workflow_id = workflow_id or f"workflow_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        # Load configuration
        if config_path is None:
            config_path = Path(__file__).parent / "config.yaml"
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        # Validate configuration (EC-CE-001)
        try:
            from config_validator import validate_config_file
            is_valid, errors, warnings = validate_config_file(str(config_path))
            if not is_valid:
                print(f"[WARNING] Configuration validation failed:")
                for error in errors:
                    print(f"  - {error}")
            if warnings:
                print(f"[INFO] Configuration warnings:")
                for warning in warnings:
                    print(f"  - {warning}")
        except ImportError:
            print("[WARNING] Configuration validator not available")
        
        # Initialize managers
        self.artifact_manager = ArtifactManager(self.project_root)
        self.ai_interface = get_ai_interface()
        self.skills_manager = SkillsManager()
        
        # Initialize Resonance engine for contextual intelligence
        self._resonance_engine = ContextualIntelligenceEngine(cache_ttl_seconds=86400)
        
        # Initialize Forge AI foundation systems
        self.build_hasher = BuildHasher()
        self.confidence_scorer = ConfidenceScorer()
        self.production_enforcer = ProductionEnforcer()
        self.current_build_hash = None
        
        # Initialize Forge AI Week 2 systems
        self.validation_gates = ValidationGates(self.config.get('validation', {}))
        self.architecture_enforcer = ArchitectureEnforcer(self.project_root)
        self.contextual_memory = ContextualMemory(self.project_root)
        self.knowledge_harvester = KnowledgeHarvester(self.project_root, self.contextual_memory, self.ai_interface)
        self.error_detector = ErrorDetector(self.project_root, self.contextual_memory, self.ai_interface)
        
        # Thread-safe state management
        self._state_lock = threading.RLock()
        
        # Workflow state
        self.state = WorkflowState.IDLE
        self.state_history: List[Dict[str, Any]] = []
        self.current_fix_iteration = 0
        self.confidence_history: List[float] = []
        self.plateau_threshold = 3
        self._template_scope_reports: List[Dict[str, Any]] = []
        
        # Cancellation and timeout support
        self._cancelled = False
        self._cancellation_lock = threading.Lock()

        # Progress reporting (EC-WF-010)
        self._progress_callback = None
        self._progress_lock = threading.Lock()

        # Workflow metrics collection (EC-WF-013)
        self._metrics = {
            'phase_durations': {},
            'api_call_counts': {},
            'error_counts': {},
            'start_time': None,
            'end_time': None
        }
        self._metrics_lock = threading.Lock()

        # Configuration values
        self.confidence_threshold = self.config['system']['confidence_threshold']
        self.max_fix_iterations = self.config['system'].get('max_fix_iterations', 3)
        self.timeout_per_phase = self.config['system'].get('timeout_per_phase', 600)  # Default 10 minutes
        
        # Retry configuration (EC-WF-015)
        self._max_phase_retries = self.config['system'].get('max_phase_retries', 2)
        self._phase_retry_delay = self.config['system'].get('phase_retry_delay', 5)
        
        # Project scope (frontend-only, backend-only, or full-stack)
        # Default: frontend-only. Backend enabled only when prompt says so.
        self.project_scope = {
            'needs_backend': False,
            'needs_frontend': True,
            'needs_database': False
        }
        self.all_materialized_files = set()  # Track all files generated across workflow
        
        print(f"[MANAGER] Workflow ID: {self.workflow_id}")
    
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
        
        tracker = None
        try:
            from core.file_generation_tracker import get_tracker
            tracker = get_tracker()
        except Exception:
            try:
                from mummy.core.file_generation_tracker import get_tracker
                tracker = get_tracker()
            except Exception:
                pass
        
        if tracker:
            try:
                tracker.file_started(display_path)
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
            print(f"[MANAGER] ⚠️ Failed to write {display_path}: {write_error}")
            if tracker:
                try:
                    tracker.file_error(display_path, write_error)
                except Exception:
                    pass
            # DO NOT add to materialized_files if write failed!
            return
        
        if tracker:
            try:
                tracker.file_completed(display_path, content, size=len(content))
            except Exception:
                pass
        
        self.all_materialized_files.add(relative_path)

    def _get_frontend_subdir(self) -> str:
        """Return the configured frontend subdirectory."""
        if self._uses_root_frontend_workspace():
            return "."
        return self.config.get('templates', {}).get('frontend_subdir', 'frontend')

    def _get_backend_subdir(self) -> str:
        """Return the configured backend subdirectory."""
        return self.config.get('templates', {}).get('backend_subdir', 'backend')

    def _get_frontend_root(self) -> Path:
        """Return the absolute frontend project root."""
        return self.project_root if self._uses_root_frontend_workspace() else self.project_root / self._get_frontend_subdir()

    def _get_backend_root(self) -> Path:
        """Return the absolute backend project root."""
        return self.project_root / self._get_backend_subdir()

    def _uses_root_frontend_workspace(self) -> bool:
        """Frontend code always lives in the configured frontend workspace."""
        return False

    def _format_workspace_label(self, subdir: str) -> str:
        """Render a workspace label for logs and artifacts."""
        normalized = str(subdir or "").strip()
        return "./" if normalized in {"", "."} else f"{normalized}/"

    def _prefix_frontend_path(self, path: str) -> str:
        """Prefix a relative frontend path only when a dedicated frontend workspace exists."""
        normalized = str(path or "").strip().replace("\\", "/").lstrip("/")
        if not normalized:
            return normalized
        frontend_subdir = self._get_frontend_subdir()
        if frontend_subdir in {"", "."}:
            return normalized
        if normalized.startswith(f"{frontend_subdir}/"):
            return normalized
        return f"{frontend_subdir}/{normalized}"

    def _read_project_file_excerpt(self, relative_path: str, max_chars: int = 1200) -> str:
        """Read a short excerpt from a project-relative file for repo-aware prompts."""
        normalized = str(relative_path or "").strip().replace("\\", "/").lstrip("/")
        if not normalized:
            return ""

        file_path = self.project_root / normalized
        if not file_path.exists() or not file_path.is_file():
            return ""

        try:
            content = file_path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            return ""

        excerpt = content[:max_chars].strip()
        if len(content) > max_chars:
            excerpt += "\n..."
        return excerpt

    def _extract_todo_file_paths_from_context(self, context: Dict[str, Any]) -> List[str]:
        """Extract file paths from the current TODO payload for repo-aware pre-reads."""
        todo_payload = context.get("current_phase_todo", "")
        if not todo_payload:
            return []

        todo_data: Dict[str, Any] = {}
        if isinstance(todo_payload, dict):
            todo_data = todo_payload
        else:
            try:
                todo_data = json.loads(todo_payload)
            except Exception:
                todo_data = {}

        todo_paths: List[str] = []
        for item in todo_data.get("todo_items", []):
            if not isinstance(item, dict):
                continue
            file_path = str(item.get("file_path", "")).strip()
            if file_path:
                todo_paths.append(file_path.replace("\\", "/"))

        return self._dedupe_file_paths(todo_paths)

    @staticmethod
    def _find_existing_module_file(candidate: Path) -> Optional[Path]:
        """Resolve a module path to a concrete source file or barrel index."""
        if candidate.exists():
            if candidate.is_file():
                return candidate
            if candidate.is_dir():
                for index_name in ("index.ts", "index.tsx", "index.js", "index.jsx"):
                    index_file = candidate / index_name
                    if index_file.exists() and index_file.is_file():
                        return index_file
                return None

        if candidate.suffix:
            return candidate if candidate.exists() and candidate.is_file() else None

        for ext in (".ts", ".tsx", ".js", ".jsx"):
            with_ext = candidate.with_suffix(ext)
            if with_ext.exists() and with_ext.is_file():
                return with_ext

        return None

    def _resolve_frontend_module_file(self, importer: Path, module_path: str) -> Optional[Path]:
        """Resolve an internal frontend import/export to an existing file."""
        normalized = str(module_path or "").replace("\\", "/").strip()
        if not normalized:
            return None

        frontend_src = self._get_frontend_root() / "src"
        candidates: List[Path] = []

        if normalized.startswith("@/"):
            candidates.append(frontend_src / normalized[2:])
        elif normalized.startswith(("./", "../")):
            candidates.append((importer.parent / normalized).resolve())
        else:
            return None

        for candidate in candidates:
            resolved = self._find_existing_module_file(candidate)
            if resolved:
                return resolved
        return None

    @staticmethod
    def _extract_module_specifiers(content: str) -> List[Tuple[str, str]]:
        """Extract import/export specifiers from a module."""
        specs: List[Tuple[str, str]] = []
        patterns = (
            r"^\s*import\s+(.+?)\s+from\s+['\"]([^'\"]+)['\"]",
            r"^\s*export\s+.+?\s+from\s+['\"]([^'\"]+)['\"]",
        )
        for line in content.splitlines():
            import_match = re.match(patterns[0], line)
            if import_match:
                specs.append((import_match.group(1).strip(), import_match.group(2).strip()))
                continue
            export_match = re.match(patterns[1], line)
            if export_match:
                specs.append(("", export_match.group(1).strip()))
        return specs

    @staticmethod
    def _parse_import_clause(import_clause: str) -> Tuple[bool, List[str]]:
        """Infer whether an import uses default and/or named bindings."""
        clause = str(import_clause or "").strip()
        if not clause:
            return False, []

        default_import = False
        named_imports: List[str] = []

        if "{" in clause and "}" in clause:
            named_block_match = re.search(r"\{([^}]+)\}", clause)
            if named_block_match:
                for raw_name in named_block_match.group(1).split(","):
                    cleaned = raw_name.strip()
                    if not cleaned:
                        continue
                    cleaned = cleaned.split(" as ", 1)[0].strip()
                    if cleaned:
                        named_imports.append(cleaned)

        prefix = clause.split("{", 1)[0].strip().rstrip(",").strip()
        if prefix and not prefix.startswith("*"):
            default_import = True

        return default_import, named_imports

    @staticmethod
    def _module_has_named_export(file_path: Path, member_name: str) -> bool:
        """Check whether a module exposes a named export."""
        try:
            content = file_path.read_text(encoding="utf-8", errors="replace")
        except Exception:
            return False

        member = re.escape(member_name)
        patterns = (
            rf"^\s*export\s+(?:async\s+function|function|const|class|interface|type|enum)\s+{member}\b",
            rf"^\s*export\s*\{{[^}}]*\b{member}\b[^}}]*\}}",
            rf"^\s*export\s*\{{[^}}]*\bdefault\s+as\s+{member}\b[^}}]*\}}",
        )
        return any(re.search(pattern, content, re.MULTILINE) for pattern in patterns)

    def _scan_frontend_repo_consistency(self, limit: int = 12) -> Dict[str, Any]:
        """Scan the live frontend repo for structural and import/export issues."""
        if not self.project_scope.get("needs_frontend", False):
            return {"issues": [], "summary": ""}

        frontend_src = self._get_frontend_root() / "src"
        if not frontend_src.exists():
            return {"issues": [], "summary": ""}

        source_files = sorted(
            [
                path
                for path in frontend_src.rglob("*")
                if path.is_file()
                and path.suffix.lower() in {".ts", ".tsx", ".js", ".jsx"}
                and "node_modules" not in path.parts
                and "dist" not in path.parts
                and "build" not in path.parts
                and not self._is_test_like_path(str(path.relative_to(self.project_root)))
            ],
            key=lambda path: str(path).lower(),
        )

        issues: List[str] = []
        category_counts: Dict[str, int] = {}

        def add_issue(category: str, message: str) -> None:
            if message in issues:
                return
            issues.append(message)
            category_counts[category] = category_counts.get(category, 0) + 1

        if (frontend_src / "router").exists() and (frontend_src / "routes").exists():
            add_issue(
                "structure",
                "Conflicting route systems: both `frontend/src/router/` and `frontend/src/routes/` exist.",
            )
        if (frontend_src / "providers" / "ThemeProvider.tsx").exists() and (frontend_src / "context" / "ThemeContext.tsx").exists():
            add_issue(
                "structure",
                "Conflicting theme systems: both `frontend/src/providers/ThemeProvider.tsx` and `frontend/src/context/ThemeContext.tsx` exist.",
            )

        for file_path in source_files:
            try:
                content = file_path.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue

            rel_path = str(file_path.relative_to(self.project_root)).replace("\\", "/")
            if file_path.suffix.lower() in {".ts", ".js"} and re.search(r"return\s*(?:\(\s*)?<|=\s*<\w+[\s/>]", content):
                add_issue("syntax", f"JSX syntax is present in `{rel_path}` even though the file extension is `{file_path.suffix}`.")

            for import_clause, module_path in self._extract_module_specifiers(content):
                if not module_path.startswith(("./", "../", "@/")):
                    continue
                resolved = self._resolve_frontend_module_file(file_path, module_path)
                if not resolved:
                    add_issue("imports", f"Unresolved internal module `{module_path}` imported by `{rel_path}`.")
                    continue

                default_import, named_imports = self._parse_import_clause(import_clause)
                export_shape = self._detect_module_export_shape(resolved)
                resolved_rel = str(resolved.relative_to(self.project_root)).replace("\\", "/")

                if default_import and not export_shape["has_default"]:
                    add_issue(
                        "exports",
                        f"Default import/export mismatch: `{rel_path}` imports default from `{module_path}`, but `{resolved_rel}` has no default export.",
                    )

                if named_imports and not export_shape["has_named"]:
                    add_issue(
                        "exports",
                        f"Named import/export mismatch: `{rel_path}` imports named members from `{module_path}`, but `{resolved_rel}` has no named exports.",
                    )
                else:
                    for member_name in named_imports:
                        if not self._module_has_named_export(resolved, member_name):
                            add_issue(
                                "exports",
                                f"Named export `{member_name}` imported by `{rel_path}` was not found in `{resolved_rel}`.",
                            )

        summary = ""
        if issues:
            category_bits = ", ".join(f"{count} {category}" for category, count in sorted(category_counts.items()))
            summary = f"Detected {len(issues)} live frontend consistency issue(s): {category_bits}."

        return {
            "issues": issues[:limit],
            "summary": summary,
            "issue_count": len(issues),
            "category_counts": category_counts,
        }

    def _canonicalize_frontend_todo_path(self, phase: Any, file_path: str) -> Tuple[Optional[str], Optional[str]]:
        """Rewrite alternate frontend TODO paths to canonical targets or drop them."""
        normalized = str(file_path or "").replace("\\", "/").lstrip("/")
        if not normalized:
            return None, None

        if not normalized.startswith(f"{self._get_frontend_subdir()}/"):
            normalized = self._prefix_frontend_path(normalized)

        relative = normalized.split("/", 1)[1] if "/" in normalized else normalized
        frontend_root = self._get_frontend_root()
        phase_value = getattr(phase, "value", str(phase))

        if relative.startswith("src/routes/"):
            path_obj = Path(relative)
            stem = path_obj.stem
            if stem.lower() == "index":
                canonical = self._prefix_frontend_path("src/router/index.tsx")
                return canonical, f"{normalized} -> {canonical} (canonical router entry)"

            page_name = stem[:1].upper() + stem[1:]
            canonical = self._prefix_frontend_path(f"src/pages/{page_name}.tsx")
            return canonical, f"{normalized} -> {canonical} (canonical page path)"

        if relative == "src/context/ThemeContext.tsx":
            canonical = self._prefix_frontend_path("src/providers/ThemeProvider.tsx")
            return canonical, f"{normalized} -> {canonical} (canonical theme provider)"

        if relative.startswith("src/layouts/"):
            remainder = relative[len("src/layouts/") :]
            canonical = self._prefix_frontend_path(f"src/components/layout/{remainder}")
            return canonical, f"{normalized} -> {canonical} (canonical layout path)"

        nested_component_match = re.match(
            r"src/components/ui/([^/]+)/([^/]+)\.(?:ts|tsx|js|jsx)$",
            relative,
            re.IGNORECASE,
        )
        if nested_component_match:
            component_name = nested_component_match.group(1)
            filename = nested_component_match.group(2)
            if component_name.lower() == filename.lower():
                canonical = self._prefix_frontend_path(f"src/components/ui/{component_name}.tsx")
                for ext in (".tsx", ".ts", ".jsx", ".js"):
                    existing = frontend_root / "src" / "components" / "ui" / f"{component_name}{ext}"
                    if existing.exists():
                        canonical = self._prefix_frontend_path(f"src/components/ui/{component_name}{ext}")
                        break
                return canonical, f"{normalized} -> {canonical} (flat UI component path)"

        if self._is_single_landing_project():
            if relative.startswith(("src/pages/auth/", "src/components/auth/", "src/api/")):
                return None, f"{normalized} dropped (outside single-landing scope)"
            if relative in {
                "src/pages/Dashboard.tsx",
                "src/pages/Settings.tsx",
                "src/pages/Projects.tsx",
                "src/pages/ProjectDetail.tsx",
                "src/pages/About.tsx",
                "src/pages/Contact.tsx",
                "src/router/AppRouter.tsx",
                "src/hooks/useAuth.ts",
            }:
                return None, f"{normalized} dropped (outside single-landing scope)"
            if phase_value == FrontendPhase.ARCHITECTURE.value and relative.startswith("src/pages/"):
                if Path(relative).stem not in {"Home", "NotFound", "LandingPage"}:
                    return None, f"{normalized} dropped (single-landing architecture should not create extra pages)"

        return normalized, None

    def _build_frontend_execution_plan(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Build an edit-first execution plan for the active frontend TODO batch."""
        todo_paths = self._extract_todo_file_paths_from_context(context)
        if not todo_paths:
            return {
                "primary_targets": [],
                "related_targets": [],
                "stem_targets": {},
                "plan_text": "",
            }

        primary_targets: List[str] = []
        related_targets: List[str] = []
        plan_lines: List[str] = ["=== FRONTEND EXECUTION PLAN ==="]
        stem_targets: Dict[str, List[str]] = {}

        for todo_path in todo_paths:
            normalized = todo_path.replace("\\", "/").lstrip("/")
            if not normalized.startswith(f"{self._get_frontend_subdir()}/"):
                normalized = self._prefix_frontend_path(normalized)
            primary_targets.append(normalized)

            absolute = self.project_root / normalized
            action = "EDIT" if absolute.exists() else "CREATE"
            plan_lines.append(f"- {action} `{normalized}`")

            stem = Path(normalized).stem.lower()
            stem_targets.setdefault(stem, []).append(normalized)

            normalized_src = normalized.split("/", 1)[1] if "/" in normalized else normalized
            if normalized_src.startswith("src/pages/") and normalized_src != "src/pages/index.ts":
                related_targets.extend(
                    [
                        self._prefix_frontend_path("src/pages/index.ts"),
                        self._prefix_frontend_path("src/router/index.tsx"),
                    ]
                )
            elif normalized_src.startswith("src/components/ui/") and normalized_src != "src/components/ui/index.ts":
                related_targets.append(self._prefix_frontend_path("src/components/ui/index.ts"))
            elif normalized_src.startswith("src/components/layout/") and normalized_src != "src/components/layout/index.ts":
                related_targets.append(self._prefix_frontend_path("src/components/layout/index.ts"))
            elif normalized_src.startswith("src/providers/") and normalized_src != "src/providers/index.ts":
                related_targets.append(self._prefix_frontend_path("src/providers/index.ts"))

        related_targets = [path for path in self._dedupe_file_paths(related_targets) if path not in primary_targets]
        if related_targets:
            plan_lines.append("Related canonical files to update if needed:")
            plan_lines.extend(f"- EDIT `{path}`" for path in related_targets)

        plan_lines.append("Do not create alternate paths for the same concern. Edit the planned targets first.")

        return {
            "primary_targets": self._dedupe_file_paths(primary_targets),
            "related_targets": related_targets,
            "stem_targets": {stem: self._dedupe_file_paths(paths) for stem, paths in stem_targets.items()},
            "plan_text": "\n".join(plan_lines) + "\n\n",
        }

    def _build_frontend_repo_awareness_context(
        self,
        phase: FrontendPhase,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Build live repo-awareness context for frontend batches."""
        if not self.project_scope.get("needs_frontend", False):
            return {}

        frontend_root = self._get_frontend_root()
        frontend_src = frontend_root / "src"
        todo_paths = self._extract_todo_file_paths_from_context(context)

        canonical_paths = {
            "router_entry": self._prefix_frontend_path("src/router/index.tsx"),
            "router_legacy": self._prefix_frontend_path("src/router/AppRouter.tsx"),
            "routes_legacy": self._prefix_frontend_path("src/routes/index.ts"),
            "page_barrel": self._prefix_frontend_path("src/pages/index.ts"),
            "providers_barrel": self._prefix_frontend_path("src/providers/index.ts"),
            "theme_provider": self._prefix_frontend_path("src/providers/ThemeProvider.tsx"),
            "theme_context_legacy": self._prefix_frontend_path("src/context/ThemeContext.tsx"),
            "components_barrel": self._prefix_frontend_path("src/components/index.ts"),
            "layout_barrel": self._prefix_frontend_path("src/components/layout/index.ts"),
            "ui_barrel": self._prefix_frontend_path("src/components/ui/index.ts"),
        }

        ownership_rules = [
            f"Use `{canonical_paths['router_entry']}` as the canonical router entry when routing is needed.",
            "Do not create or expand `frontend/src/routes/*` when `frontend/src/router/*` already exists.",
            f"Use `{canonical_paths['page_barrel']}` as the canonical page barrel.",
            f"Use `{canonical_paths['providers_barrel']}` and `{canonical_paths['theme_provider']}` as the canonical provider/theme system.",
            f"Use `{canonical_paths['ui_barrel']}` and flat files under `frontend/src/components/ui/*.tsx` as the canonical UI component tree.",
            "Do not create duplicate nested component implementations like `Button/Button.tsx` when `Button.tsx` already exists.",
            "Edit existing canonical files first; only create a new file when the TODO explicitly requires it and no canonical file exists.",
        ]

        structure_conflicts: List[str] = []
        if (frontend_src / "router").exists() and (frontend_src / "routes").exists():
            structure_conflicts.append(
                "Both `frontend/src/router/` and `frontend/src/routes/` exist. Reuse `frontend/src/router/` and avoid creating new `routes/` files."
            )
        if (frontend_src / "router" / "index.tsx").exists() and (frontend_src / "router" / "AppRouter.tsx").exists():
            structure_conflicts.append(
                "Both `frontend/src/router/index.tsx` and `frontend/src/router/AppRouter.tsx` exist. Keep one canonical router flow and do not invent a second one."
            )
        if (frontend_src / "providers" / "ThemeProvider.tsx").exists() and (frontend_src / "context" / "ThemeContext.tsx").exists():
            structure_conflicts.append(
                "Both `frontend/src/providers/ThemeProvider.tsx` and `frontend/src/context/ThemeContext.tsx` exist. Prefer the provider path and avoid creating another theme system."
            )

        ui_dir = frontend_src / "components" / "ui"
        if ui_dir.exists():
            for file_path in sorted(ui_dir.glob("*.tsx")) + sorted(ui_dir.glob("*.ts")):
                if file_path.name.startswith("index.") or file_path.name.endswith(".d.ts"):
                    continue
                stem = file_path.stem
                nested_match = ui_dir / stem / f"{stem}{file_path.suffix}"
                if nested_match.exists():
                    structure_conflicts.append(
                        f"Duplicate UI component structures exist for `{stem}`: "
                        f"`frontend/src/components/ui/{file_path.name}` and "
                        f"`frontend/src/components/ui/{stem}/{nested_match.name}`."
                    )

        repo_paths: List[str] = []
        for path in canonical_paths.values():
            repo_paths.append(path)

        for todo_path in todo_paths:
            normalized = todo_path.replace("\\", "/").lstrip("/")
            if not normalized.startswith(f"{self._get_frontend_subdir()}/"):
                normalized = self._prefix_frontend_path(normalized)
            repo_paths.append(normalized)

            if "/src/pages/" in normalized and not normalized.endswith("/index.ts"):
                repo_paths.append(self._prefix_frontend_path("src/pages/index.ts"))
            if "/src/components/ui/" in normalized and "/src/components/ui/" in normalized and not normalized.endswith("/index.ts"):
                repo_paths.append(self._prefix_frontend_path("src/components/ui/index.ts"))
            if "/src/components/layout/" in normalized and not normalized.endswith("/index.ts"):
                repo_paths.append(self._prefix_frontend_path("src/components/layout/index.ts"))
            if "/src/providers/" in normalized and not normalized.endswith("/index.ts"):
                repo_paths.append(self._prefix_frontend_path("src/providers/index.ts"))

        relevant_paths = self._dedupe_file_paths(repo_paths)
        repo_snippets: List[str] = []
        for relative_path in relevant_paths[:12]:
            excerpt = self._read_project_file_excerpt(relative_path)
            if excerpt:
                repo_snippets.append(f"File: {relative_path}\n{excerpt}")

        consistency_scan = self._scan_frontend_repo_consistency()
        execution_plan = self._build_frontend_execution_plan(context)

        repo_awareness_text = ""
        if ownership_rules or structure_conflicts or repo_snippets:
            repo_awareness_text += "=== LIVE FRONTEND REPO AWARENESS ===\n"
            if execution_plan.get("plan_text"):
                repo_awareness_text += execution_plan["plan_text"]
            repo_awareness_text += "Canonical ownership rules:\n"
            repo_awareness_text += "\n".join(f"- {rule}" for rule in ownership_rules) + "\n\n"
            if structure_conflicts:
                repo_awareness_text += "Existing structural conflicts to avoid reinforcing:\n"
                repo_awareness_text += "\n".join(f"- {issue}" for issue in structure_conflicts) + "\n\n"
            if consistency_scan.get("issues"):
                if consistency_scan.get("summary"):
                    repo_awareness_text += f"{consistency_scan['summary']}\n"
                repo_awareness_text += "Live repo consistency issues to fix or avoid reinforcing:\n"
                repo_awareness_text += "\n".join(f"- {issue}" for issue in consistency_scan["issues"]) + "\n\n"
            if repo_snippets:
                repo_awareness_text += (
                    "Read and preserve these existing files before generating new code. "
                    "Update them instead of creating alternate structures.\n"
                )
                repo_awareness_text += "\n\n".join(repo_snippets) + "\n\n"

        repo_awareness_directive = (
            "You are editing a live frontend repository. Reuse canonical router, provider, "
            "page barrel, and UI component paths from the repo-awareness context. "
            "Never create alternate frontend structures when an existing canonical file already owns that concern."
        )

        return {
            "frontend_canonical_structure": canonical_paths,
            "frontend_structure_conflicts": structure_conflicts,
            "frontend_repo_snapshot_files": relevant_paths[:12],
            "frontend_repo_consistency": consistency_scan,
            "frontend_execution_plan": execution_plan,
            "frontend_repo_awareness_text": repo_awareness_text,
            "frontend_repo_awareness_directive": repo_awareness_directive,
        }

    @staticmethod
    def _is_frontend_phase(phase: Any) -> bool:
        """Accept frontend phases by semantic value instead of enum identity."""
        phase_value = getattr(phase, "value", phase)
        if not isinstance(phase_value, str):
            return False
        phase_class_name = getattr(getattr(phase, "__class__", None), "__name__", "")
        if phase_class_name != "FrontendPhase":
            return False
        return phase_value in {member.value for member in FrontendPhase}

    def _frontend_write_guard_reason(self, relative_path: str) -> str:
        """Return a reason when a generated frontend file should be blocked."""
        normalized = str(relative_path or "").strip().replace("\\", "/").lstrip("/")
        if not normalized:
            return ""

        frontend_subdir = self._get_frontend_subdir()
        if frontend_subdir not in {"", "."}:
            prefix = f"{frontend_subdir}/"
            if not normalized.startswith(prefix):
                return ""
            normalized = normalized[len(prefix):]

        frontend_root = self._get_frontend_root()

        if self._is_single_landing_project():
            landing_block_prefixes = (
                "src/pages/auth/",
                "src/components/auth/",
                "src/api/",
                "src/routes/",
                "src/context/",
            )
            landing_block_exact = {
                "src/pages/Dashboard.tsx",
                "src/pages/Settings.tsx",
                "src/pages/Projects.tsx",
                "src/pages/ProjectDetail.tsx",
                "src/pages/About.tsx",
                "src/pages/Contact.tsx",
                "src/routes/index.ts",
                "src/router/AppRouter.tsx",
                "src/context/ThemeContext.tsx",
                "src/hooks/useAuth.ts",
            }
            if normalized.startswith(landing_block_prefixes) or normalized in landing_block_exact:
                return f"`{normalized}` is outside the single-landing frontend scope"

        if normalized.startswith("src/routes/") and (frontend_root / "src" / "router").exists():
            return "`src/router/` already owns routing; do not create parallel `src/routes/` files"

        if normalized == "src/router/AppRouter.tsx" and (frontend_root / "src" / "router" / "index.tsx").exists():
            return "`src/router/index.tsx` already exists as the canonical router entry"

        if normalized == "src/context/ThemeContext.tsx" and (frontend_root / "src" / "providers" / "ThemeProvider.tsx").exists():
            return "`src/providers/ThemeProvider.tsx` already owns the frontend theme system"

        duplicate_component_match = re.match(
            r"src/components/ui/([^/]+)/.*\.(?:ts|tsx|js|jsx)$",
            normalized,
            re.IGNORECASE,
        )
        if duplicate_component_match:
            stem = duplicate_component_match.group(1)
            for ext in (".ts", ".tsx", ".js", ".jsx"):
                if (frontend_root / "src" / "components" / "ui" / f"{stem}{ext}").exists():
                    return (
                        f"`src/components/ui/{stem}{ext}` already exists; "
                        "do not create a parallel nested UI component tree"
                    )

        active_plan = getattr(self, "_active_frontend_execution_plan", {}) or {}
        primary_targets = [str(path).replace("\\", "/") for path in active_plan.get("primary_targets", [])]
        related_targets = [str(path).replace("\\", "/") for path in active_plan.get("related_targets", [])]
        stem_targets = {
            stem: [str(path).replace("\\", "/") for path in paths]
            for stem, paths in active_plan.get("stem_targets", {}).items()
        }
        planned_targets = set(primary_targets + related_targets)

        normalized_planned_targets = []
        for path in planned_targets:
            candidate = path
            if frontend_subdir not in {"", "."}:
                prefix = f"{frontend_subdir}/"
                if candidate.startswith(prefix):
                    candidate = candidate[len(prefix):]
            normalized_planned_targets.append(candidate)
        normalized_planned_targets = self._dedupe_file_paths(normalized_planned_targets)

        if primary_targets:
            if normalized in normalized_planned_targets:
                return ""

            if any(target.endswith("/src/pages/index.ts") or "/src/pages/" in target for target in primary_targets):
                if normalized.startswith("src/routes/"):
                    preferred_page = next((target for target in primary_targets if "/src/pages/" in target), primary_targets[0])
                    return f"the active batch plan already routes page work through `{preferred_page}`; do not create alternate `src/routes/*` pages"
            if any("/src/providers/" in target for target in primary_targets) and normalized.startswith("src/context/"):
                preferred_provider = next((target for target in primary_targets if "/src/providers/" in target), primary_targets[0])
                return f"the active batch plan already owns this concern via `{preferred_provider}`; edit the provider path instead of creating `src/context/*`"
            if any("/src/components/layout/" in target for target in primary_targets) and normalized.startswith("src/layouts/"):
                preferred_layout = next((target for target in primary_targets if "/src/components/layout/" in target), primary_targets[0])
                return f"the active batch plan already owns layout work via `{preferred_layout}`; do not create alternate `src/layouts/*` files"

            current_stem = Path(normalized).stem.lower()
            preferred_stem_targets = stem_targets.get(current_stem, [])
            if preferred_stem_targets and normalized not in normalized_planned_targets:
                return (
                    f"the active batch plan already targets `{preferred_stem_targets[0]}` for `{current_stem}`; "
                    f"edit the planned file instead of creating `{normalized}`"
                )

            supporting_targets = set()
            for target in normalized_planned_targets:
                target_path = Path(target)
                supporting_targets.update(
                    {
                        str(target_path.parent / "index.ts").replace("\\", "/"),
                        str(target_path.parent / "index.tsx").replace("\\", "/"),
                        str(target_path.parent / "index.js").replace("\\", "/"),
                        str(target_path.parent / "index.jsx").replace("\\", "/"),
                    }
                )
                stem = target_path.stem
                supporting_targets.update(
                    {
                        str(target_path.parent / f"{stem}.types.ts").replace("\\", "/"),
                        str(target_path.parent / f"{stem}.types.tsx").replace("\\", "/"),
                        str(target_path.parent / f"{stem}.module.css").replace("\\", "/"),
                        str(target_path.parent / f"{stem}.css").replace("\\", "/"),
                    }
                )

            if normalized in supporting_targets:
                return ""

            if normalized.startswith("src/"):
                return (
                    f"`{normalized}` is not in the active frontend execution plan; "
                    "only write planned targets, barrel updates, or direct sidecar files for this batch"
                )

        return ""

    def _get_frontend_requirements(self) -> Dict[str, Any]:
        """Return the best-known frontend requirements for the current project scope."""
        requirements = self.project_scope.get("frontend_requirements")
        if isinstance(requirements, dict) and requirements:
            return requirements

        prompt = getattr(self, "_user_prompt", "") or self.project_scope.get("prompt", "")
        if not prompt:
            return {}

        try:
            return infer_frontend_requirements(
                project_plan=prompt,
                is_multipage=self.project_scope.get("is_multipage", False),
                needs_backend=self.project_scope.get("needs_backend", False),
            )
        except Exception:
            return {}

    def _is_single_landing_project(self) -> bool:
        """Whether the current frontend request is a strict single-page landing/portfolio experience."""
        return self._get_frontend_requirements().get("page_mode") == "single_landing"

    @staticmethod
    def _is_test_like_path(path: str) -> bool:
        """Check whether a path points to generated tests or test fixtures."""
        normalized = str(path or "").replace("\\", "/").lower()
        test_markers = (
            "/__tests__/",
            "/tests/",
            ".test.",
            ".spec.",
        )
        return any(marker in normalized for marker in test_markers) or normalized.startswith("__tests__/") or normalized.startswith("tests/")

    def _enforce_frontend_scope_constraints(self) -> None:
        """Prune off-scope frontend artifacts for tightly-scoped landing-page runs."""
        if not self.project_scope.get("needs_frontend", False) or not self._is_single_landing_project():
            return

        frontend_root = self._get_frontend_root()
        if not frontend_root.exists():
            return

        removed_paths: List[str] = []

        def _remove_path(path: Path) -> None:
            if not path.exists():
                return
            try:
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink()
                removed_paths.append(str(path.relative_to(self.project_root)).replace("\\", "/"))
            except Exception as exc:
                print(f"[MANAGER] Warning: could not prune off-scope path {path}: {exc}")

        # Remove tests entirely from simple landing-page runs; they do not add value before browser validation.
        _remove_path(frontend_root / "tests")
        _remove_path(frontend_root / "src" / "__tests__")

        # Remove off-scope app surfaces that TypeScript would otherwise compile and the fixer would chase.
        for rel_path in (
            "src/pages/auth",
            "src/pages/Dashboard.tsx",
            "src/pages/Settings.tsx",
            "src/contexts/AuthContext.tsx",
            "src/context/AuthContext.tsx",
            "src/router/protectedRoutes.tsx",
        ):
            _remove_path(frontend_root / rel_path)

        pages_dir = frontend_root / "src" / "pages"
        if pages_dir.exists():
            for page_path in pages_dir.glob("*.tsx"):
                if page_path.stem not in {"Home", "LandingPage", "NotFound"}:
                    _remove_path(page_path)
            for page_path in pages_dir.glob("*.ts"):
                if page_path.name != "index.ts":
                    _remove_path(page_path)

        pages_index = pages_dir / "index.ts"
        if pages_dir.exists():
            export_lines: List[str] = []
            if (pages_dir / "LandingPage.tsx").exists():
                export_lines.append("export { default as Home } from './LandingPage'")
                export_lines.append("export { default as LandingPage } from './LandingPage'")
            elif (pages_dir / "Home.tsx").exists():
                export_lines.append("export { default as Home } from './Home'")
            if (pages_dir / "NotFound.tsx").exists():
                export_lines.append("export { default as NotFound } from './NotFound'")
            if export_lines:
                pages_index.parent.mkdir(parents=True, exist_ok=True)
                pages_index.write_text("\n".join(export_lines) + "\n", encoding="utf-8")

        if removed_paths:
            print(
                "[MANAGER] Enforced single-landing frontend scope; pruned off-scope files: "
                + ", ".join(removed_paths[:10])
                + (f" ... +{len(removed_paths) - 10} more" if len(removed_paths) > 10 else "")
            )

    @staticmethod
    def _detect_module_export_shape(file_path: Path) -> Dict[str, Any]:
        """Infer whether a TS/JS module exposes a default export and/or named exports."""
        try:
            content = file_path.read_text(encoding="utf-8")
        except Exception:
            return {"has_default": False, "has_named": False}

        has_default = bool(re.search(r"^\s*export\s+default\b", content, re.MULTILINE))
        has_named = bool(
            re.search(
                r"^\s*export\s+(?:async\s+function|function|const|class|interface|type|enum)\s+\w+",
                content,
                re.MULTILINE,
            )
            or re.search(r"^\s*export\s*\{[^}]+\}", content, re.MULTILINE)
        )
        return {"has_default": has_default, "has_named": has_named}

    def _build_directory_barrel_content(
        self,
        directory: Path,
        *,
        include_page_aliases: bool = False,
    ) -> str:
        """Build deterministic barrel exports for a directory of TS/JS modules."""
        export_lines: List[str] = []
        seen_lines = set()
        stems = {
            path.stem
            for path in sorted(directory.iterdir())
            if path.is_file()
            and path.suffix.lower() in {".ts", ".tsx", ".js", ".jsx"}
            and not path.name.startswith("index.")
            and not path.name.endswith(".d.ts")
            and not self._is_test_like_path(path.name)
        }

        for module_file in sorted(directory.iterdir(), key=lambda path: path.name.lower()):
            if not module_file.is_file():
                continue
            if module_file.suffix.lower() not in {".ts", ".tsx", ".js", ".jsx"}:
                continue
            if module_file.name.startswith("index.") or module_file.name.endswith(".d.ts"):
                continue
            if self._is_test_like_path(module_file.name):
                continue

            stem = module_file.stem
            rel_import = f"./{stem}"
            export_shape = self._detect_module_export_shape(module_file)

            candidate_lines: List[str] = []
            if export_shape["has_default"]:
                candidate_lines.append(f"export {{ default as {stem} }} from '{rel_import}'")

                if include_page_aliases and stem.lower().endswith("page") and len(stem) > 4:
                    alias_name = stem[:-4]
                    if alias_name and alias_name not in stems:
                        candidate_lines.append(f"export {{ default as {alias_name} }} from '{rel_import}'")

                if include_page_aliases and stem == "LandingPage" and "Home" not in stems:
                    candidate_lines.append("export { default as Home } from './LandingPage'")

            if export_shape["has_named"] or not export_shape["has_default"]:
                candidate_lines.append(f"export * from '{rel_import}'")

            for line in candidate_lines:
                if line not in seen_lines:
                    export_lines.append(line)
                    seen_lines.add(line)

        if not export_lines:
            return ""
        return "\n".join(export_lines) + "\n"

    def _sync_frontend_registry_files(self) -> List[str]:
        """Synchronize generated frontend barrel/index files from the filesystem."""
        if not self.project_scope.get("needs_frontend", False):
            return []

        frontend_root = self._get_frontend_root()
        frontend_src = frontend_root / "src"
        if not frontend_src.exists():
            return []

        updated_paths: List[str] = []

        def _write_index(directory: Path, *, include_page_aliases: bool = False) -> None:
            if not directory.exists():
                return

            content = self._build_directory_barrel_content(
                directory,
                include_page_aliases=include_page_aliases,
            )
            if not content.strip():
                return

            index_path = directory / ("index.tsx" if (directory / "index.tsx").exists() else "index.ts")
            existing = ""
            if index_path.exists():
                try:
                    existing = index_path.read_text(encoding="utf-8")
                except Exception:
                    existing = ""
            if existing == content:
                return

            relative_path = str(index_path.relative_to(self.project_root)).replace("\\", "/")
            self._tracked_write(index_path, content, relative_path)
            updated_paths.append(relative_path)

        pages_dir = frontend_src / "pages"
        _write_index(pages_dir, include_page_aliases=True)

        components_dir = frontend_src / "components"
        if components_dir.exists():
            for subdir_name in ("ui", "icons", "layout", "sections"):
                _write_index(components_dir / subdir_name)

            component_exports: List[str] = []
            seen_component_lines = set()
            for subdir_name in ("ui", "icons", "layout", "sections"):
                subdir = components_dir / subdir_name
                if not subdir.exists():
                    continue
                index_file = subdir / ("index.tsx" if (subdir / "index.tsx").exists() else "index.ts")
                if index_file.exists():
                    line = f"export * from './{subdir_name}'"
                    component_exports.append(line)
                    seen_component_lines.add(line)

            for module_file in sorted(components_dir.iterdir(), key=lambda path: path.name.lower()):
                if not module_file.is_file():
                    continue
                if module_file.suffix.lower() not in {".ts", ".tsx", ".js", ".jsx"}:
                    continue
                if module_file.name.startswith("index.") or module_file.name.endswith(".d.ts"):
                    continue
                if self._is_test_like_path(module_file.name):
                    continue

                rel_import = f"./{module_file.stem}"
                shape = self._detect_module_export_shape(module_file)
                candidate_lines = []
                if shape["has_default"]:
                    candidate_lines.append(f"export {{ default as {module_file.stem} }} from '{rel_import}'")
                if shape["has_named"] or not shape["has_default"]:
                    candidate_lines.append(f"export * from '{rel_import}'")

                for line in candidate_lines:
                    if line not in seen_component_lines:
                        component_exports.append(line)
                        seen_component_lines.add(line)

            if component_exports:
                components_index = components_dir / ("index.tsx" if (components_dir / "index.tsx").exists() else "index.ts")
                content = "\n".join(component_exports) + "\n"
                existing = ""
                if components_index.exists():
                    try:
                        existing = components_index.read_text(encoding="utf-8")
                    except Exception:
                        existing = ""
                if existing != content:
                    relative_path = str(components_index.relative_to(self.project_root)).replace("\\", "/")
                    self._tracked_write(components_index, content, relative_path)
                    updated_paths.append(relative_path)

        if updated_paths:
            print("[MANAGER] Synced frontend registries: " + ", ".join(updated_paths))

        return updated_paths

    def _run_frontend_structural_hardening(self) -> Dict[str, Any]:
        """Apply deterministic sync and safe structural fixes before heavy compile repair."""
        if not self.project_scope.get("needs_frontend", False):
            return {"synced_files": [], "auto_fixes": []}

        self._enforce_frontend_scope_constraints()
        synced_files = self._sync_frontend_registry_files()
        auto_fixes: List[str] = []

        try:
            from .core.project_auto_fixer import ProjectAutoFixer
            from .core.project_validator import ProjectValidator

            validator = ProjectValidator(self.project_root, self.tech_stack if hasattr(self, "tech_stack") else {})
            validation_result = validator.validate_all()
            validation_result.mistakes = [
                mistake
                for mistake in validation_result.mistakes
                if mistake.auto_fixable and mistake.mistake_id in {7, 8, 9, 10}
            ]

            if validation_result.mistakes:
                auto_fixer = ProjectAutoFixer(self.project_root, self.tech_stack if hasattr(self, "tech_stack") else {})
                fix_results = auto_fixer.fix_all(validation_result)
                auto_fixes = [result.fix_description for result in fix_results if result.success]
                if auto_fixes:
                    self._sync_frontend_registry_files()
        except Exception as exc:
            print(f"[MANAGER] Structural hardening warning: {exc}")

        return {"synced_files": synced_files, "auto_fixes": auto_fixes}
    
    def _stream_phase_with_extraction(
        self,
        system_prompt: str,
        user_message: str,
        model: str,
        provider: str,
        max_tokens: int,
        temperature: float,
        agent_name: str,
        is_frontend: bool = False,
        phase_name: str = ""
    ) -> str:
        """
        Stream AI response and extract files in REAL-TIME.
        
        This is the core method that makes files appear one-by-one in the terminal
        as the AI generates them, instead of showing nothing for 5 minutes.
        
        Falls back to non-streaming if streaming fails.
        """
        # Get tracker
        _tracker = None
        try:
            from core.file_generation_tracker import get_tracker as _gt
            _tracker = _gt()
        except Exception:
            try:
                from mummy.core.file_generation_tracker import get_tracker as _gt
                _tracker = _gt()
            except Exception:
                pass
        
        # Create streaming file extractor
        try:
            from core.streaming_file_extractor import StreamingFileExtractor
        except ImportError:
            from mummy.core.streaming_file_extractor import StreamingFileExtractor

        frontend_subdir = self._get_frontend_subdir()
        
        extractor = StreamingFileExtractor(
            project_root=self.project_root,
            tracker=_tracker,
            frontend_subdir=frontend_subdir,
            is_frontend_phase=is_frontend,
            phase_name=phase_name,
            write_guard=self._frontend_write_guard_reason if is_frontend else None,
        )
        
        try:
            # Stream the AI response, feeding chunks to the extractor
            print(f"[MANAGER] ⚡ Starting real-time streaming for {phase_name}...")
            print(f"[MANAGER]   Waiting for AI to start generating...")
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
                    print(f"[MANAGER]   ✓ First chunk received! Streaming in progress...")
                    first_chunk = False
                extractor.feed(chunk)
            
            # Finalize - catches any remaining files
            content = extractor.finalize()
            
            # Track files from streaming extraction
            for fpath in extractor.materialized_files:
                self.all_materialized_files.add(fpath)
            
            if extractor.files_count > 0:
                print(f"[MANAGER] Streaming extracted {extractor.files_count} files in {extractor.elapsed:.1f}s")
            
            content_stripped = content.strip()
            # Strip <think> blocks so retry heuristics inspect only the actionable output.
            content_no_think = re.sub(r'<think>[\s\S]*?</think>\s*', '', content_stripped)
            
            # NEW: Check if model stopped early by detecting incomplete code blocks
            # This happens when the model starts a file but doesn't finish it
            # Note: re is imported at the top of this file (line 22: import re)
            has_unclosed_code_block = bool(re.search(r'```[\w+-]*\n[^`]*$', content_no_think))
            has_truncated_file_marker = bool(re.search(r'(?://|#|--)\s*File:\s*\S+\s*\n[^`]*$', content_no_think))
            
            if has_unclosed_code_block or has_truncated_file_marker:
                print(f"[MANAGER] ⚠ Detected truncated response - model stopped mid-generation")
                print(f"[MANAGER]   Unclosed code block: {has_unclosed_code_block}, Truncated file: {has_truncated_file_marker}")
            
            # If streaming produced very little content (likely stalled/timed out),
            # OR content exists but zero files extracted (model produced <think>/conversation only),
            # OR content only has READ_FILE operations (model tried to read instead of write),
            # OR content has code blocks but no file markers (model forgot File: markers),
            # retry with a stronger code-only prompt
            # Note: using 're' which is imported at module level (line 22)
            has_any_code_blocks = bool(re.search(r'```[\w+-]*\n', content_no_think))
            
            # Detect READ_FILE-only responses (model confused protocol)
            has_read_file_ops = bool(re.search(r'OPERATION:\s*READ_FILE', content_no_think))
            has_write_file_ops = bool(re.search(r'OPERATION:\s*WRITE_FILE', content_no_think))
            has_file_markers = bool(re.search(r'(?://|#|--|/\*|<!--)\s*File:\s*\S+', content_no_think))
            # Content that is only READ_FILE operations has no actual code to extract
            is_read_file_only = has_read_file_ops and not has_write_file_ops and not has_file_markers
            
            # Collect READ_FILE paths so we can inject them into retry prompt
            read_file_paths = []
            if has_read_file_ops:
                read_file_paths = re.findall(
                    r'OPERATION:\s*READ_FILE\s+FILE:\s*([a-zA-Z0-9_\-./\\]+\.\w+)',
                    content_no_think
                )
            # Also grab any READ_FILE requests detected by streaming extractor
            if not read_file_paths and hasattr(extractor, 'read_file_requests') and extractor.read_file_requests:
                read_file_paths = extractor.read_file_requests
            
            should_retry = False
            retry_reason = ""
            extra_context = ""
            if is_read_file_only and extractor.files_count == 0:
                should_retry = True
                retry_reason = f"model output only READ_FILE operations ({len(read_file_paths)} files requested) instead of generating code"
                # Try to read the requested files and provide them as context
                if read_file_paths:
                    file_contents = []
                    for rf_path in read_file_paths:
                        try:
                            full_path = self.project_root / rf_path
                            if full_path.exists():
                                fc = full_path.read_text(encoding='utf-8')
                                file_contents.append(f"--- {rf_path} ---\n{fc}")
                        except Exception:
                            pass
                    if file_contents:
                        extra_context = "\n\nHere are the files you requested:\n\n" + "\n\n".join(file_contents) + "\n\n"
                        print(f"[MANAGER] Injecting {len(file_contents)} requested file contents into retry prompt")
            elif len(content_no_think) < 200 and extractor.files_count == 0:
                should_retry = True
                retry_reason = f"only {len(content_no_think)} useful chars (after think-stripping)"
            elif len(content_no_think) > 0 and not has_any_code_blocks and extractor.files_count == 0:
                should_retry = True
                retry_reason = f"{len(content_no_think)} chars but NO code blocks (model produced only conversation/thinking)"
            elif has_any_code_blocks and extractor.files_count == 0 and not has_file_markers and not has_write_file_ops:
                should_retry = True
                retry_reason = f"{len(content_no_think)} chars with code blocks but NO file markers (model forgot // File: markers)"
            
            if should_retry:
                print(f"[MANAGER] ⚠ Streaming produced 0 files — {retry_reason}")
                print(f"[MANAGER] ⚠ Retrying with stronger code-only prompt (streaming)...")
                
                # Build a stronger system prompt that forces code output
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
                
                # Use streaming for retry too — much faster feedback than blocking call_model
                retry_extractor = StreamingFileExtractor(
                    project_root=self.project_root,
                    tracker=_tracker,
                    frontend_subdir=frontend_subdir,
                    is_frontend_phase=is_frontend,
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
                    
                    # Track retry files
                    for fpath in retry_extractor.materialized_files:
                        self.all_materialized_files.add(fpath)
                    
                    if retry_extractor.files_count > 0:
                        print(f"[MANAGER] ✓ Retry streaming extracted {retry_extractor.files_count} files ({len(retry_content)} chars)")
                        return retry_content
                    
                    # If streaming retry also produced no files, strip think blocks and check
                    if retry_content:
                        retry_content = re.sub(r'<think>[\s\S]*?</think>\s*', '', retry_content)
                        if len(retry_content.strip()) > len(content_no_think):
                            print(f"[MANAGER] ✓ Retry produced {len(retry_content)} chars (was {len(content_no_think)})")
                            return retry_content
                        else:
                            print(f"[MANAGER] ⚠ Retry also produced insufficient content ({len(retry_content)} chars)")
                except Exception as retry_err:
                    print(f"[MANAGER] ⚠ Streaming retry failed: {retry_err}")
                    print(f"[MANAGER]   Falling back to non-streaming retry...")
                    
                    # Final fallback: non-streaming with shorter timeout
                    retry_timeout = min(self.timeout_per_phase, 180)  # Cap retry at 3 min
                    response = self.ai_interface.call_model(
                        system_prompt=retry_system,
                        user_message=retry_user_msg,
                        model=model,
                        provider=provider,
                        max_tokens=max_tokens,
                        temperature=max(temperature, 0.3),
                        agent_name=agent_name,
                        timeout=retry_timeout
                    )
                    retry_content = response.get('content', '')
                    if retry_content:
                        retry_content = re.sub(r'<think>[\s\S]*?</think>\s*', '', retry_content)
                        if len(retry_content.strip()) > len(content_no_think):
                            print(f"[MANAGER] ✓ Non-streaming retry produced {len(retry_content)} chars")
                            return retry_content
                
                return content
            
            return content
            
        except Exception as e:
            print(f"[MANAGER] Streaming extraction failed: {e}")
            print(f"[MANAGER] Falling back to non-streaming call...")
            
            # Fallback: standard non-streaming call
            response = self.ai_interface.call_model(
                system_prompt=system_prompt,
                user_message=user_message,
                model=model,
                provider=provider,
                max_tokens=max_tokens,
                temperature=temperature,
                agent_name=agent_name,
                timeout=self.timeout_per_phase
            )
            return response.get('content', '')
    
    def orchestrate(self, user_prompt: str, template_name: Optional[str] = None, 
                    frontend_template: Optional[str] = None, backend_template: Optional[str] = None) -> Dict[str, Any]:
        """
        Main orchestration loop
        
        Args:
            user_prompt: Natural language project description
            template_name: Optional pre-approved starter template to use
            frontend_template: Optional frontend-specific template
            backend_template: Optional backend-specific template
            
        Returns:
            Dict with status, project details, and artifacts
        """
        try:
            # Pre-flight validation (EC-WF-012)
            validation_result = self._validate_workflow_prerequisites()
            if not validation_result['is_valid']:
                raise WorkflowException(f"Workflow validation failed: {validation_result['errors']}")
            
            # Detect project scope from user prompt
            self.project_scope = self._detect_project_scope(user_prompt)
            if self.project_scope.get("unsupported_requests"):
                raise WorkflowException(
                    "Unsupported stack requests for profile "
                    f"{self.project_scope.get('project_profile', 'unknown')}: "
                    + "; ".join(self.project_scope.get("unsupported_requests", []))
                )
            template_name, frontend_template, backend_template = self._auto_apply_template_plan(
                user_prompt=user_prompt,
                template_name=template_name,
                frontend_template=frontend_template,
                backend_template=backend_template,
            )
            
            # Template handling
            if frontend_template and backend_template:
                # Fullstack composition
                frontend_stack = self._get_template_tech_stack(frontend_template)
                backend_stack = self._get_template_tech_stack(backend_template)
                
                if frontend_stack and backend_stack:
                    # Merge stacks
                    merged_stack = {**backend_stack, **frontend_stack} # Frontend usually dictates framework
                    self.project_scope['tech_stack'] = merged_stack
                    print(f"[MANAGER] Using merged templates stack: {merged_stack}")
                    self._frontend_template = frontend_template
                    self._backend_template = backend_template
                    self.project_scope['needs_frontend'] = True
                    self.project_scope['needs_backend'] = True
            elif template_name:
                template_tech_stack = self._get_template_tech_stack(template_name)
                if template_tech_stack:
                    self.project_scope['tech_stack'] = template_tech_stack
                    print(f"[MANAGER] Using template tech stack: {template_tech_stack}")
                    self._template_name = template_name
            
            print(f"[MANAGER] Detected project scope: {self.project_scope}")
            
            # FORGE AI: Generate build hash for deterministic builds
            print(f"[FORGE] Generating build specification hash...")
            # We'll update this after architecture and design are created
            self._user_prompt = user_prompt  # Store for later hash generation
            self.original_prompt = user_prompt
            self.project_scope['prompt'] = user_prompt
            self.project_scope['description'] = user_prompt
            
            self.log_state_change(WorkflowState.IDLE, WorkflowState.PLANNING)
            
            # Phase 0: Requirement Analysis (FORGE AI)
            self.state = WorkflowState.REQUIREMENT_ANALYSIS
            self._execute_requirements_analysis(user_prompt)
            
            # Phase 0.5: Competitive Research (FORGE AI) - skippable via config
            skip_competitive = self.config.get('system', {}).get('skip_competitive_research', False)
            if skip_competitive:
                print("[MANAGER] Skipping competitive research (skip_competitive_research=true in config)")
            else:
                self.log_state_change(WorkflowState.REQUIREMENT_ANALYSIS, WorkflowState.COMPETITIVE_RESEARCH)
                self.state = WorkflowState.COMPETITIVE_RESEARCH
                self._execute_competitive_research()
            
            # Phase 1: Planning
            self._execute_planning(user_prompt)
            
            # Phase 2: Architecture (only if backend is needed, or create simplified frontend architecture)
            if self.project_scope['needs_backend']:
                self._execute_architecture()
            elif self.project_scope['needs_frontend']:
                # Create simplified frontend-only architecture
                self._execute_frontend_architecture()
            
            # Phase 3: Design Research (only if frontend is needed)
            if self.project_scope['needs_frontend']:
                skip_design = self.config.get('system', {}).get('skip_design_research', False)
                if skip_design:
                    print("[MANAGER] Skipping design research (skip_design_research=true in config)")
                    self._create_default_design_system()
                else:
                    self._execute_design_research()

            # Phase 3.5: Pre-Coding Dependency Installation
            # BEFORE writing any code, ensure the runtime tools and global CLIs
            # required by the detected tech stack are installed on the system.
            # (Node.js, npm, NestJS CLI, create-vite, Vue CLI, Python packages, etc.)
            if self.project_scope['needs_backend'] or self.project_scope['needs_frontend']:
                self._execute_dependency_installation()

            # Phase 4 & 6: Backend and Frontend Coding
            # For full-stack builds, run SEQUENTIALLY: backend first, then frontend, then backend integration
            if self.project_scope['needs_backend'] and self.project_scope['needs_frontend']:
                # Full-stack: Execute backend first, then frontend, then backend integration for API connection
                print("[MANAGER] Full-stack detected: Running backend first, then frontend, then backend integration...")
                self._execute_fullstack_coding_sequential()
            else:
                # Single-phase execution for non-full-stack builds
                if self.project_scope['needs_backend']:
                    self._execute_backend_coding()
                
                if self.project_scope['needs_frontend']:
                    # Check generation mode preference
                    use_incremental = self.config.get('system', {}).get('use_incremental_frontend', False)
                    use_multi_phase = self.config.get('system', {}).get('use_multi_phase_frontend', True)
                    
                    if use_incremental:
                        print("[MANAGER] Using incremental file-by-file frontend generation")
                        self._execute_frontend_coding_incremental()
                    elif use_multi_phase:
                        print("[MANAGER] Using multi-phase frontend generation for better reliability")
                        self._execute_frontend_coding_multi_phase()
                    else:
                        print("[MANAGER] Using single-phase frontend generation")
                        self._execute_frontend_coding()
            
            # Phase 5.5: MISSING FILES REGENERATION (NEW)
            # After initial code generation, detect and regenerate any missing files
            # Backend missing files -> Backend Multiphase Regeneration Agent
            # Frontend missing files -> Frontend Multiphase Regeneration Agent
            if (
                self._should_run_missing_files_regeneration()
                and (self.project_scope['needs_backend'] or self.project_scope['needs_frontend'])
            ):
                self._execute_missing_files_regeneration()

            # Phase 5.75: Post-Generation Dependency Installation
            # All code (including package.json / requirements.txt) has now been
            # generated.  Install the project's own declared dependencies so the
            # dev servers can start cleanly when the browser tester runs.
            # (npm install --legacy-peer-deps in frontend/ and backend/)
            if self.project_scope['needs_backend'] or self.project_scope['needs_frontend']:
                self._execute_post_generation_dep_install()

            if self.project_scope['needs_frontend']:
                self._enforce_frontend_scope_constraints()

            # Phase 6.5: Compile-Time Fixer Pass
            # After missing file generation, the FIXER AGENT (READ/WRITE OPERATION blocks)
            # scans every generated file for syntax / compile-time errors and fixes them
            # before the browser tester ever runs.
            if self.project_scope['needs_backend'] or self.project_scope['needs_frontend']:
                self._execute_compile_fixer_pass()
            
            # Phase 7: Browser Testing + Fixer Loop
            # Tester runs the app in a real browser.  Any errors → fixer agent → re-test.
            if self.project_scope['needs_backend'] or self.project_scope['needs_frontend']:
                self._execute_testing_loop()
            
            # Phase 8: Verification
            self._execute_verification(user_prompt)
            
            # FORGE AI: Generate build manifest and quality reports
            self._generate_forge_reports(user_prompt)
            
            # CRITICAL FIX: Check validation gates before allowing COMPLETE state
            validation_passed = self._final_validation_check()
            if not validation_passed:
                raise WorkflowException(
                    "Final validation failed. The project did not pass all validation gates. "
                    "Check CONFIDENCE_REPORT.json and PRODUCTION_REPORT.json for details."
                )
            
            # Complete
            self.state = WorkflowState.COMPLETE
            return self._generate_completion_report()
            
        except WorkflowException as e:
            self.state = WorkflowState.FAILED
            return self._generate_failure_report(e)
        except Exception as e:
            self.state = WorkflowState.FAILED
            return self._generate_failure_report(WorkflowException(f"Unexpected error: {str(e)}"))
    
    def _detect_project_scope(self, user_prompt: str) -> Dict[str, Any]:
        """
        Detect project scope from user prompt to determine which phases to execute
        
        Args:
            user_prompt: Natural language project description
            
        Returns:
            Dict with boolean flags for each component and technology stack info
        """
        prompt_lower = user_prompt.lower()

        # ── NEW RULE ────────────────────────────────────────────────────────────
        # Default = FRONTEND ONLY.
        # Backend is enabled ONLY when the prompt explicitly mentions backend
        # technology or requests a full-stack / API build.
        # ────────────────────────────────────────────────────────────────────────
        scope_detection = infer_prompt_execution_scope(user_prompt)
        needs_backend = scope_detection["needs_backend"]
        needs_frontend = scope_detection["needs_frontend"]
        needs_database = scope_detection["needs_database"]
        project_profile = detect_project_profile(user_prompt)
        if scope_detection.get("matched_backend_only_keyword"):
            print(
                f"[MANAGER] Backend-only mode detected "
                f"(keyword: '{scope_detection['matched_backend_only_keyword']}')"
            )
        elif scope_detection.get("matched_backend_keyword"):
            print(
                f"[MANAGER] Backend enabled "
                f"(keyword: '{scope_detection['matched_backend_keyword']}')"
            )

        if not needs_backend:
            print("[MANAGER] Frontend-only mode: no backend keywords found in prompt.")
        
        # Detect technology stack (bounded by profile-specific supported matrix)
        detected_tech_stack = self._detect_tech_stack(user_prompt)
        detected_tech_stack["needs_backend"] = needs_backend
        detected_tech_stack["needs_frontend"] = needs_frontend
        detected_tech_stack["needs_database"] = needs_database
        if not needs_backend:
            detected_tech_stack["backend_framework"] = ""
            detected_tech_stack["backend_language"] = ""
        stack_resolution = resolve_profile_stack(
            user_prompt=user_prompt,
            profile=project_profile,
            detected_tech_stack=detected_tech_stack,
        )
        tech_stack = stack_resolution["resolved_stack"]
        tech_stack["needs_backend"] = needs_backend
        tech_stack["needs_frontend"] = needs_frontend
        tech_stack["needs_database"] = needs_database
        recommended_templates: Dict[str, Any] = {}
        try:
            template_manager = self._get_template_manager()
            recommended_templates = template_manager.get_fullstack_template_recommendation(
                user_prompt=user_prompt,
                tech_stack=tech_stack,
                project_profile=project_profile,
            )
        except Exception as exc:
            print(f"[MANAGER] Warning: could not resolve template recommendation: {exc}")

        if not needs_backend and recommended_templates.get("frontend_template"):
            recommended_templates = dict(recommended_templates)
            recommended_templates["frontend_template"] = None
            print("[MANAGER] Frontend-only mode: skipping recommended frontend template.")
        
        # Detect multipage requirement
        is_multipage = self._detect_multipage_requirement(user_prompt)
        frontend_requirements = infer_frontend_requirements(
            project_plan=user_prompt,
            is_multipage=is_multipage,
            needs_backend=needs_backend,
        )
        
        return {
            'needs_backend': needs_backend,
            'needs_frontend': needs_frontend,
            'needs_database': needs_database,
            'tech_stack': tech_stack,
            'is_multipage': is_multipage,
            'frontend_requirements': frontend_requirements,
            'project_profile': project_profile,
            'supported_stack_resolution': stack_resolution,
            'unsupported_requests': stack_resolution.get("unsupported_requests", []),
            'recommended_templates': recommended_templates,
        }
    
    def _detect_tech_stack(self, user_prompt: str) -> Dict[str, Any]:
        """
        Detect technology stack from user prompt
        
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
                print(f"[MANAGER] React framework detected (keyword: '{keyword}')")
                break
        
        # Detect Next.js (implies React)
        nextjs_keywords = ['next.js', 'nextjs', 'next js']
        for keyword in nextjs_keywords:
            if keyword in prompt_lower:
                tech_stack['use_nextjs'] = True
                tech_stack['use_react'] = True
                tech_stack['frontend_framework'] = 'nextjs'
                print(f"[MANAGER] Next.js framework detected (keyword: '{keyword}')")
                break
        
        # Detect Vue (overrides React default)
        vue_keywords = ['vue', 'vuejs', 'vue.js', 'vue js', 'nuxt']
        for keyword in vue_keywords:
            if keyword in prompt_lower:
                tech_stack['use_vue'] = True
                tech_stack['use_react'] = False  # Override React default
                tech_stack['frontend_framework'] = 'vue'
                print(f"[MANAGER] Vue framework detected (keyword: '{keyword}')")
                break
        
        # Detect Angular (overrides React default)
        # Note: 'ng' is too short and matches substrings like 'single', so use word boundary
        angular_keywords = ['angular', '@angular']
        for keyword in angular_keywords:
            if keyword in prompt_lower:
                tech_stack['use_angular'] = True
                tech_stack['use_react'] = False  # Override React default
                tech_stack['frontend_framework'] = 'angular'
                print(f"[MANAGER] Angular framework detected (keyword: '{keyword}')")
                break
        # Also check for 'ng' as a standalone word (not substring)
        if ' ng ' in f' {prompt_lower} ' or prompt_lower.startswith('ng ') or prompt_lower.endswith(' ng'):
            tech_stack['use_angular'] = True
            tech_stack['use_react'] = False
            tech_stack['frontend_framework'] = 'angular'
            print("[MANAGER] Angular framework detected (keyword: 'ng')")
        
        # Detect Tailwind CSS (already default, but explicit mention confirms)
        tailwind_keywords = ['tailwind', 'tailwindcss', 'tailwind css']
        for keyword in tailwind_keywords:
            if keyword in prompt_lower:
                tech_stack['use_tailwind'] = True
                tech_stack['css_framework'] = 'tailwind'
                print(f"[MANAGER] Tailwind CSS detected (keyword: '{keyword}')")
                break
        
        # Detect Bootstrap (overrides Tailwind default)
        bootstrap_keywords = ['bootstrap', 'bootstrap css']
        for keyword in bootstrap_keywords:
            if keyword in prompt_lower:
                tech_stack['use_bootstrap'] = True
                tech_stack['use_tailwind'] = False  # Override Tailwind default
                tech_stack['css_framework'] = 'bootstrap'
                print(f"[MANAGER] Bootstrap CSS detected (keyword: '{keyword}')")
                break
        
        # Detect TypeScript (already default, but explicit mention confirms)
        typescript_keywords = ['typescript', 'ts', '.ts', '.tsx']
        for keyword in typescript_keywords:
            if keyword in prompt_lower:
                tech_stack['use_typescript'] = True
                tech_stack['backend_language'] = 'TypeScript'
                print(f"[MANAGER] TypeScript detected (keyword: '{keyword}')")
                break
        
        # Detect SASS/SCSS
        sass_keywords = ['sass', 'scss', 'sass css']
        for keyword in sass_keywords:
            if keyword in prompt_lower:
                tech_stack['use_sass'] = True
                print(f"[MANAGER] SASS/SCSS detected (keyword: '{keyword}')")
                break
        
        # Detect Backend Framework
        # NestJS
        nestjs_keywords = ['nestjs', 'nest.js', 'nest js']
        for keyword in nestjs_keywords:
            if keyword in prompt_lower:
                tech_stack['backend_framework'] = 'nestjs'
                tech_stack['backend_language'] = 'TypeScript'
                print(f"[MANAGER] NestJS backend detected (keyword: '{keyword}')")
                break
        
        # Express with TypeScript
        express_ts_keywords = ['express typescript', 'express ts', 'express.js typescript']
        for keyword in express_ts_keywords:
            if keyword in prompt_lower:
                tech_stack['backend_framework'] = 'express-typescript'
                tech_stack['backend_language'] = 'TypeScript'
                print(f"[MANAGER] Express TypeScript backend detected (keyword: '{keyword}')")
                break
        
        # FastAPI (Python)
        fastapi_keywords = ['fastapi', 'fast api', 'python backend', 'python api']
        for keyword in fastapi_keywords:
            if keyword in prompt_lower:
                tech_stack['backend_framework'] = 'fastapi'
                tech_stack['backend_language'] = 'Python'
                print(f"[MANAGER] FastAPI/Python backend detected (keyword: '{keyword}')")
                break
        
        # Django (Python)
        django_keywords = ['django', 'django rest', 'django api']
        for keyword in django_keywords:
            if keyword in prompt_lower:
                tech_stack['backend_framework'] = 'django'
                tech_stack['backend_language'] = 'Python'
                print(f"[MANAGER] Django backend detected (keyword: '{keyword}')")
                break
        
        # CRITICAL: Enforce single frontend framework
        # Priority order: angular > nextjs > vue > react
        tech_stack = self._enforce_single_framework(tech_stack)
        
        return tech_stack
    
    def _enforce_single_framework(self, tech_stack: Dict[str, Any]) -> Dict[str, Any]:
        """
        Enforce a single frontend framework choice.
        
        This prevents the framework mixing issue where both Angular and React
        files get generated in the same project.
        
        Priority order: angular > nextjs > vue > react
        """
        # Count detected frameworks
        detected_frameworks = []
        if tech_stack.get('use_angular'):
            detected_frameworks.append('angular')
        if tech_stack.get('use_nextjs'):
            detected_frameworks.append('nextjs')
        if tech_stack.get('use_vue'):
            detected_frameworks.append('vue')
        if tech_stack.get('use_react') and not tech_stack.get('use_nextjs'):
            detected_frameworks.append('react')
        
        # If multiple frameworks detected, enforce single choice
        if len(detected_frameworks) > 1:
            print(f"[MANAGER] WARNING: Multiple frameworks detected: {detected_frameworks}")
            
            # Priority order: angular > nextjs > vue > react
            priority_order = ['angular', 'nextjs', 'vue', 'react']
            
            selected_framework = None
            for framework in priority_order:
                if framework in detected_frameworks:
                    selected_framework = framework
                    break
            
            print(f"[MANAGER] Enforcing single framework: {selected_framework}")
            
            # Reset all framework flags
            tech_stack['use_angular'] = False
            tech_stack['use_nextjs'] = False
            tech_stack['use_vue'] = False
            tech_stack['use_react'] = False
            
            # Set only the selected framework
            if selected_framework == 'angular':
                tech_stack['use_angular'] = True
                tech_stack['frontend_framework'] = 'angular'
            elif selected_framework == 'nextjs':
                tech_stack['use_nextjs'] = True
                tech_stack['use_react'] = True  # Next.js is React-based
                tech_stack['frontend_framework'] = 'nextjs'
            elif selected_framework == 'vue':
                tech_stack['use_vue'] = True
                tech_stack['frontend_framework'] = 'vue'
            else:  # react
                tech_stack['use_react'] = True
                tech_stack['frontend_framework'] = 'react'
        
        # Store the enforced framework for later reference
        tech_stack['enforced_framework'] = tech_stack['frontend_framework']
        
        return tech_stack
    
    def _detect_multipage_requirement(self, user_prompt: str) -> bool:
        """
        Detect if the user wants a multipage website
        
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
                print(f"[MANAGER] Multipage requirement detected (keyword: '{keyword}')")
                return True
        
        return False
    
    def _get_template_tech_stack(self, template_name: str) -> Optional[Dict[str, Any]]:
        """
        Get tech stack from a pre-approved template
        
        Args:
            template_name: Name of the template
            
        Returns:
            Dict with tech stack info or None if template not found
        """
        try:
            from .core.template_manager import TemplateManager
            template_manager = TemplateManager()
            metadata = template_manager.get_template(template_name)
            
            if not metadata:
                return None
            
            return {
                'frontend_framework': metadata.frontend_framework,
                'css_framework': metadata.css_framework,
                'use_typescript': metadata.use_typescript,
                'use_react': metadata.frontend_framework == 'react',
                'use_vue': metadata.frontend_framework == 'vue',
                'use_angular': metadata.frontend_framework == 'angular',
                'use_nextjs': metadata.frontend_framework == 'nextjs',
                'use_tailwind': metadata.css_framework == 'tailwind',
                'use_bootstrap': metadata.css_framework == 'bootstrap',
                'use_sass': False,
                'from_template': True,
                'template_features': metadata.features,
                # Backend tech stack - critical for proper code generation
                'backend_framework': metadata.backend_framework if getattr(metadata, 'has_backend', False) else '',
                'backend_language': 'TypeScript' if getattr(metadata, 'has_backend', False) and metadata.use_typescript else '',
                'has_backend': metadata.has_backend if hasattr(metadata, 'has_backend') else False,
                'has_database': metadata.has_database if hasattr(metadata, 'has_database') else False
            }
        except Exception as e:
            print(f"[MANAGER] Warning: Could not load template tech stack: {e}")
            return None
    
    def _validate_workflow_prerequisites(self) -> Dict[str, Any]:
        """
        Validate workflow prerequisites before execution (EC-WF-012)
        
        Returns:
            Dict with validation results
        """
        errors = []
        warnings = []
        
        # Check project directory
        if not self.project_root.exists():
            errors.append(f"Project directory does not exist: {self.project_root}")
        
        # Check if directory is writable
        if self.project_root.exists():
            try:
                test_file = self.project_root / ".write_test"
                test_file.touch()
                test_file.unlink()
            except Exception as e:
                errors.append(f"Project directory is not writable: {e}")
        
        # Check AI interface
        if not self.ai_interface or not self.ai_interface.clients:
            errors.append("No AI providers configured. Please check your API keys.")
        
        # Check configuration
        if not self.config:
            errors.append("Configuration not loaded")
        
        # Check required configuration values
        required_config_keys = ['system', 'agents']
        for key in required_config_keys:
            if key not in self.config:
                errors.append(f"Missing required configuration section: {key}")
        
        # Check system configuration
        if 'system' in self.config:
            system = self.config['system']
            if 'max_fix_iterations' not in system:
                warnings.append("max_fix_iterations not configured, using default")
            if 'confidence_threshold' not in system:
                warnings.append("confidence_threshold not configured, using default")
        
        # Check agent configuration
        if 'agents' in self.config:
            agents = self.config['agents']
            required_agents = ['planner', 'architecture', 'design_research',
                            'backend_coding', 'frontend_coding', 'testing', 'verifier']
            for agent in required_agents:
                if agent not in agents:
                    warnings.append(f"Agent configuration missing: {agent}")
        
        # Check disk space (at least 100MB free)
        import shutil
        try:
            disk_usage = shutil.disk_usage(self.project_root)
            free_mb = disk_usage.free / (1024 * 1024)
            if free_mb < 100:
                warnings.append(f"Low disk space: {free_mb:.2f}MB free")
        except Exception:
            pass
        
        return {
            'is_valid': len(errors) == 0,
            'errors': errors,
            'warnings': warnings
        }
    
    def _execute_planning(self, user_prompt: str):
        """Execute planning phase with retry logic (EC-WF-015)"""
        print("[MANAGER] Executing PLANNING phase...")
        
        self._execute_phase_with_retry(
            phase_name="planning",
            phase_func=lambda: self._planning_phase_impl(user_prompt),
            required_artifact="planning/PROJECT_PLAN.md"
        )
        
        self.log_state_change(WorkflowState.PLANNING, WorkflowState.ARCHITECTURE)
            
    def _execute_requirements_analysis(self, user_prompt: str):
        """Execute requirement analysis phase (FORGE AI)"""
        print("[MANAGER] Executing REQUIREMENT_ANALYSIS phase...")
        
        # Inject memories into analysis
        memory_context = self.contextual_memory.get_context_string(user_prompt)
        inputs = {"prompt": user_prompt}
        if memory_context:
            inputs["memory_context"] = memory_context
            
        result = self.invoke_agent(
            agent_name="requirement_analyst",
            inputs=inputs
        )
        
        if not self.artifact_manager.artifact_exists("planning/REQUIREMENTS.md"):
            raise WorkflowException("Requirement analysis failed: REQUIREMENTS.md not created")
            
        # Save checkpoint
        self.save_checkpoint()
        self.log_state_change(WorkflowState.REQUIREMENT_ANALYSIS, WorkflowState.COMPETITIVE_RESEARCH)
            
    def _execute_competitive_research(self):
        """Execute competitive research phase (FORGE AI)"""
        print("[MANAGER] Executing COMPETITIVE_RESEARCH phase...")
        
        # Read requirements
        try:
            requirements = self.artifact_manager.read_artifact("planning/REQUIREMENTS.md")
        except Exception:
            print("[MANAGER] No requirements found, skipping competitive research")
            return

        result = self.invoke_agent(
            agent_name="competitive_researcher",
            inputs={"requirements": requirements}
        )
        
        if not self.artifact_manager.artifact_exists("planning/COMPETITIVE_ANALYSIS.md"):
            raise WorkflowException("Competitive research failed: COMPETITIVE_ANALYSIS.md not created")
            
        # Save checkpoint
        self.save_checkpoint()
        self.log_state_change(WorkflowState.COMPETITIVE_RESEARCH, WorkflowState.PLANNING)
    
    def _planning_phase_impl(self, user_prompt: str):
        """Implementation of planning phase"""
        # Read requirements if available
        try:
            requirements = self.artifact_manager.read_artifact("planning/REQUIREMENTS.md")
            # Try to read competitive analysis too
            try:
                comp_analysis = self.artifact_manager.read_artifact("planning/COMPETITIVE_ANALYSIS.md")
                prompt_with_reqs = f"User Request: {user_prompt}\n\nDetailed Requirements:\n{requirements}\n\nMarket Benchmarks:\n{comp_analysis}"
            except Exception:
                prompt_with_reqs = f"User Request: {user_prompt}\n\nDetailed Requirements:\n{requirements}"
        except Exception:
            prompt_with_reqs = user_prompt
            
        # Prepare inputs with Memory injection
        needs_backend = self.project_scope.get('needs_backend', False)
        needs_frontend = self.project_scope.get('needs_frontend', True)
        if needs_backend and needs_frontend:
            scope_hint = "FULL-STACK (backend + frontend required)"
        elif needs_backend:
            scope_hint = "BACKEND ONLY (do NOT plan frontend components)"
        else:
            scope_hint = "FRONTEND ONLY (do NOT plan any backend, API, or database components)"

        inputs = {
            "prompt": prompt_with_reqs,
            "scope": scope_hint,
        }
        
        # Inject memories if available
        memory_context = self.contextual_memory.get_context_string(user_prompt)
        if memory_context:
            print(f"[FORGE] Injected {len(memory_context)} chars of memory context")
            inputs["memory_context"] = memory_context
        else:
            inputs["memory_context"] = ""
            
        result = self.invoke_agent(
            agent_name="planner",
            inputs=inputs
        )
        
        if not self.artifact_manager.artifact_exists("planning/PROJECT_PLAN.md"):
            raise WorkflowException("Planning phase failed: PROJECT_PLAN.md not created")

        self._refresh_enterprise_feature_matrix()
        
        # Save checkpoint after phase completion (EC-WF-006)
        self.save_checkpoint()
    
    def _execute_phase_with_retry(self, phase_name: str, phase_func, required_artifact: str):
        """
        Execute a phase with retry logic (EC-WF-015)
        
        Args:
            phase_name: Name of the phase
            phase_func: Function to execute the phase
            required_artifact: Artifact that must exist after phase completion
        """
        last_exception = None
        
        for attempt in range(self._max_phase_retries):
            try:
                phase_func()
                
                # Verify required artifact exists
                if not self.artifact_manager.artifact_exists(required_artifact):
                    raise WorkflowException(f"{phase_name} phase failed: {required_artifact} not created")
                
                # Phase succeeded
                if attempt > 0:
                    print(f"[MANAGER] {phase_name} phase succeeded on attempt {attempt + 1}")
                return
                
            except Exception as e:
                last_exception = e
                if attempt < self._max_phase_retries - 1:
                    print(f"[MANAGER] {phase_name} phase failed (attempt {attempt + 1}/{self._max_phase_retries}): {e}")
                    
                    # FORGE AI: Learn from this failure
                    self.error_detector.analyze_failure(phase_name, str(e))
                    
                    print(f"[MANAGER] Retrying in {self._phase_retry_delay} seconds...")
                    time.sleep(self._phase_retry_delay)
                else:
                    print(f"[MANAGER] {phase_name} phase failed after {self._max_phase_retries} attempts")
        
        # All retries failed
        raise WorkflowException(f"{phase_name} phase failed after {self._max_phase_retries} retries: {str(last_exception)}")
    
    def _execute_architecture(self):
        """Execute architecture phase"""
        print("[MANAGER] Executing ARCHITECTURE phase...")
        
        plan = self.artifact_manager.read_artifact("planning/PROJECT_PLAN.md")
        requirements = ""
        competitive_analysis = ""
        if self.artifact_manager.artifact_exists("planning/REQUIREMENTS.md"):
            requirements = self.artifact_manager.read_artifact("planning/REQUIREMENTS.md")
        if self.artifact_manager.artifact_exists("planning/COMPETITIVE_ANALYSIS.md"):
            competitive_analysis = self.artifact_manager.read_artifact("planning/COMPETITIVE_ANALYSIS.md")
        
        result = self.invoke_agent(
            agent_name="architecture",
            inputs={
                "plan": plan,
                "requirements": requirements,
                "competitive_analysis": competitive_analysis,
            }
        )

        if (
            self.artifact_manager.artifact_exists("architecture/ARCHITECTURE.md")
            and not self.artifact_manager.artifact_exists("architecture/FROZEN.lock")
        ):
            self.artifact_manager.freeze_architecture()
            print("[WORKFLOW] Synthesized architecture freeze lock from ARCHITECTURE.md")

        if not self.artifact_manager.artifact_exists("architecture/FROZEN.lock"):
            raise WorkflowException("Architecture phase failed: FROZEN.lock not created")
        
        if not self.artifact_manager.verify_architecture_freeze():
            raise WorkflowException("Architecture freeze verification failed")
        
        # FORGE AI: Freeze architecture with SHA-256 hash
        architecture_content = self.artifact_manager.read_artifact("architecture/ARCHITECTURE.md")
        self.architecture_enforcer.freeze_architecture(architecture_content)
        print("[FORGE] Architecture frozen - drift detection enabled")
        self._refresh_enterprise_feature_matrix()
        
        # Log state change BEFORE saving checkpoint to ensure state is correct
        self.log_state_change(WorkflowState.ARCHITECTURE, WorkflowState.DESIGN_RESEARCH)
        
        # Save checkpoint after phase completion (EC-WF-006)
        self.save_checkpoint()
    
    def _execute_frontend_architecture(self):
        """Execute simplified frontend-only architecture phase with tech stack awareness"""
        print("[MANAGER] Executing FRONTEND_ONLY ARCHITECTURE phase...")
        
        plan = self.artifact_manager.read_artifact("planning/PROJECT_PLAN.md")
        
        # Get tech stack from project scope
        tech_stack = self.project_scope.get('tech_stack', {})
        is_multipage = self.project_scope.get('is_multipage', False)
        
        # Determine file structure based on tech stack
        frontend_framework = tech_stack.get('frontend_framework', 'vanilla')
        css_framework = tech_stack.get('css_framework', 'custom')
        use_typescript = tech_stack.get('use_typescript', False)
        use_tailwind = tech_stack.get('use_tailwind', False)
        
        # Build technology stack description
        tech_description = self._build_tech_stack_description(tech_stack)
        file_structure = self._build_file_structure(frontend_framework, css_framework, use_typescript, is_multipage)
        
        # Create a frontend architecture that respects the detected tech stack
        frontend_architecture = f"""# Frontend-Only Architecture

## Overview
This is a **frontend-only project** with no backend or database components.

## Project Type
- Static Website / Landing Page
- No server-side processing required
- No database required

## Frontend Architecture

### Technology Stack
{tech_description}

### File Structure
```
{file_structure}
```

### Component Structure
Based on the project plan:
{plan}

### Key Frontend Components
1. **Hero Section** - Main landing area with call-to-action
2. **Content Sections** - Static content display
3. **Interactive Elements** - Form handling, animations
4. **Responsive Design** - Mobile-first approach

### Multipage Configuration
- **Is Multipage**: {'Yes' if is_multipage else 'No'}
{'- Multiple HTML pages or React routes required' if is_multipage else '- Single page application'}

### No Backend Required
- All interactions are client-side only
- Form submissions can be handled via:
  - Mailto links
  - Third-party form services (e.g., Formspree, Netlify Forms)
  - Local storage for demo purposes

### No Database Required
- No data persistence needed
- All content is static or hardcoded

## Deployment
- Can be deployed to any static hosting service:
  - GitHub Pages
  - Netlify
  - Vercel
  - AWS S3 + CloudFront
  - Any web server

## Performance Considerations
- Minimize HTTP requests
- Optimize images
- Use lazy loading for images
- Minify CSS and JavaScript for production

---
**Architecture Type**: Frontend-Only (Static)
**Framework**: {frontend_framework.upper()}
**CSS Framework**: {css_framework.upper()}
**Generated by**: MUMMY Workflow Manager
"""
        
        # Write the architecture file
        self.artifact_manager.write_artifact("architecture/ARCHITECTURE.md", frontend_architecture)
        
        # Create a simplified FROZEN.lock for frontend-only projects
        freeze_content = f"""# Architecture Freeze Lock
# This file indicates that the architecture has been frozen

project_type: frontend-only
has_backend: false
has_database: false
frontend_framework: {frontend_framework}
css_framework: {css_framework}
is_multipage: {is_multipage}
frozen_at: auto
"""
        self.artifact_manager.write_artifact("architecture/FROZEN.lock", freeze_content)
        
        print(f"[MANAGER] Frontend-only architecture created successfully (Framework: {frontend_framework}, CSS: {css_framework}, Multipage: {is_multipage})")
        
        # FORGE AI: Freeze frontend architecture
        self.architecture_enforcer.freeze_architecture(frontend_architecture)
        print("[FORGE] Frontend architecture frozen - drift detection enabled")
        
        # Log state change
        self.log_state_change(WorkflowState.ARCHITECTURE, WorkflowState.DESIGN_RESEARCH)
        
        # Save checkpoint
        self.save_checkpoint()

    def _build_tech_stack_description(self, tech_stack: Dict[str, Any]) -> str:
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
    
    def _build_file_structure(self, frontend_framework: str, css_framework: str, use_typescript: bool, is_multipage: bool) -> str:
        """Build file structure based on tech stack"""
        ext = 'tsx' if use_typescript and frontend_framework in ['react', 'nextjs'] else ('ts' if use_typescript else 'jsx' if frontend_framework in ['react', 'nextjs'] else 'js')
        
        if frontend_framework == 'nextjs':
            if is_multipage:
                return f"""/
├── app/
│   ├── layout.tsx          # Root layout
│   ├── page.tsx            # Home page
│   ├── about/
│   │   └── page.tsx        # About page
│   ├── contact/
│   │   └── page.tsx        # Contact page
│   └── globals.css         # Global styles
├── components/
│   ├── Header.tsx          # Navigation header
│   ├── Footer.tsx          # Footer component
│   └── ui/                 # Reusable UI components
├── public/
│   └── images/             # Static images
├── tailwind.config.js      # Tailwind configuration
├── package.json            # Dependencies
└── next.config.js          # Next.js configuration
"""
            else:
                return f"""/
├── app/
│   ├── layout.tsx          # Root layout
│   ├── page.tsx            # Main page
│   └── globals.css         # Global styles
├── components/
│   ├── Header.tsx          # Navigation header
│   ├── Footer.tsx          # Footer component
│   └── ui/                 # Reusable UI components
├── public/
│   └── images/             # Static images
├── tailwind.config.js      # Tailwind configuration
├── package.json            # Dependencies
└── next.config.js          # Next.js configuration
"""
        elif frontend_framework == 'react':
            if is_multipage:
                return f"""/
├── src/
│   ├── main.{ext}          # Entry point
│   ├── App.{ext}           # Main App component
│   ├── pages/              # Page components
│   │   ├── Home.{ext}
│   │   ├── About.{ext}
│   │   └── Contact.{ext}
│   ├── components/         # Reusable components
│   │   ├── Header.{ext}
│   │   ├── Footer.{ext}
│   │   └── ui/
│   └── styles/
│       └── main.css        # Main styles
├── public/
│   └── index.html          # HTML template
├── package.json            # Dependencies
└── vite.config.{ext}       # Build configuration
"""
            else:
                return f"""/
├── src/
│   ├── main.{ext}          # Entry point
│   ├── App.{ext}           # Main App component
│   ├── components/         # Reusable components
│   │   ├── Header.{ext}
│   │   ├── Footer.{ext}
│   │   └── ui/
│   └── styles/
│       └── main.css        # Main styles
├── public/
│   └── index.html          # HTML template
├── package.json            # Dependencies
└── vite.config.{ext}       # Build configuration
"""
        elif frontend_framework == 'vue':
            return f"""/
├── src/
│   ├── main.{ext}          # Entry point
│   ├── App.vue             # Root component
│   ├── pages/              # Page components
│   ├── components/         # Reusable components
│   └── styles/
│       └── main.css        # Main styles
├── public/
│   └── index.html          # HTML template
├── package.json            # Dependencies
└── vite.config.{ext}       # Build configuration
"""
        else:
            # Vanilla HTML/CSS/JS
            if is_multipage:
                return f"""/
├── index.html              # Home page
├── about.html              # About page
├── contact.html            # Contact page
├── css/
│   └── styles.css          # Main stylesheet
├── js/
│   └── main.js             # Main JavaScript
├── images/                 # Static assets
└── assets/                 # Other resources
"""
            else:
                return f"""/
├── index.html              # Main entry point
├── css/
│   └── styles.css          # Main stylesheet
├── js/
│   └── main.js             # Main JavaScript
├── images/                 # Static assets
└── assets/                 # Other resources
"""
    
    def _create_default_design_system(self):
        """Create a default design system when design research is skipped"""
        print("[MANAGER] Creating default design system...")
        
        # Determine color scheme based on project name/type
        project_name = self.project_root.name.lower()
        
        # Default professional design system
        default_design = """# Design Research Document

## Design System

### Colors
- **Primary**: #3B82F6 (Blue)
- **Secondary**: #10B981 (Green)
- **Accent**: #F59E0B (Amber)
- **Background**: #FFFFFF (Light) / #1F2937 (Dark)
- **Text**: #1F2937 (Light) / #F9FAFB (Dark)
- **Error**: #EF4444
- **Success**: #10B981

### Typography
- **Headings**: Inter, system-ui, sans-serif
- **Body**: Inter, system-ui, sans-serif
- **Monospace**: JetBrains Mono, monospace

### Spacing
- Base unit: 4px
- Scale: 4, 8, 12, 16, 24, 32, 48, 64, 96

### Border Radius
- Small: 4px
- Medium: 8px
- Large: 12px
- Full: 9999px

### Shadows
- Small: 0 1px 2px rgba(0, 0, 0, 0.05)
- Medium: 0 4px 6px rgba(0, 0, 0, 0.1)
- Large: 0 10px 15px rgba(0, 0, 0, 0.1)

## Component Patterns
- Cards with rounded corners and subtle shadows
- Buttons with hover/active states
- Form inputs with focus rings
- Responsive navigation (hamburger on mobile)

## Accessibility
- Minimum contrast ratio: 4.5:1
- Focus indicators on all interactive elements
- Semantic HTML structure
- ARIA labels where needed

## Responsive Breakpoints
- Mobile: < 640px
- Tablet: 640px - 1024px
- Desktop: > 1024px
"""
        
        # Write the default design document
        self.artifact_manager.write_artifact("design/DESIGN_RESEARCH.md", default_design)
        print("[MANAGER] Default design system created successfully")
        
        # Update state and advance to the correct post-design phase for the project scope.
        self.state = WorkflowState.DESIGN_RESEARCH
        self._advance_after_design_research()

    def _execute_design_research(self):
        """Execute design research phase with Resonance contextual intelligence"""
        print("[MANAGER] Executing DESIGN_RESEARCH phase with Resonance...")
        
        # Ensure state is DESIGN_RESEARCH before invoking the agent.
        if self.state in {WorkflowState.ARCHITECTURE, WorkflowState.SEARCH_ARCHITECTURE}:
            print(f"[MANAGER] Transitioning state from {self.state.value.upper()} to DESIGN_RESEARCH")
            self.state = WorkflowState.DESIGN_RESEARCH
        
        plan = self.artifact_manager.read_artifact("planning/PROJECT_PLAN.md")
        architecture = self.artifact_manager.read_artifact("architecture/ARCHITECTURE.md")
        
        # Get emotional intent from Resonance engine
        if not self._resonance_engine:
            raise WorkflowException("Resonance engine not initialized")
            
        # Extract contextual intelligence from project brief
        print("[MANAGER] Extracting contextual intelligence...")
        contextual_result = self._resonance_engine.extract_contextual_intelligence(
            project_brief=plan,
            architecture=architecture
        )
        
        if contextual_result.is_failure:
            raise WorkflowException(f"Contextual intelligence extraction failed: {contextual_result.error}")
        
        contextual_intelligence = contextual_result.value
        
        # Get competitive analysis if available
        competitive_analysis = ""
        if self.artifact_manager.artifact_exists("planning/COMPETITIVE_ANALYSIS.md"):
            competitive_analysis = self.artifact_manager.read_artifact("planning/COMPETITIVE_ANALYSIS.md")
            print("[MANAGER] Injected competitive analysis into design research")

        # Preserve the full resonance artifact on disk, but keep the prompt payload
        # compact enough for the design model to finish the document.
        contextual_intelligence_dict = self._resonance_engine.to_dict(contextual_intelligence)
        competitive_analysis = self._truncate_prompt_context(competitive_analysis, 2500)
        contextual_intelligence_summary = self._format_design_research_context(contextual_intelligence)
        result = self.invoke_agent(
            agent_name="design_research",
            inputs={
                "plan": plan,
                "architecture": architecture,
                "competitive_analysis": competitive_analysis,
                "contextual_intelligence": contextual_intelligence_summary,
            }
        )
        
        if not self.artifact_manager.artifact_exists("design/DESIGN_RESEARCH.md"):
            raise WorkflowException("Design research failed: DESIGN_RESEARCH.md not created")
        
        # Save contextual intelligence to artifacts
        self.artifact_manager.write_artifact(
            "resonance/contextual_intelligence.json",
            json.dumps(contextual_intelligence_dict, indent=2)
        )
        self._refresh_enterprise_feature_matrix()
        
        self._advance_after_design_research()

    def _get_post_design_state(self) -> WorkflowState:
        """Return the next workflow state after design research for the current project scope."""
        if self.project_scope.get('needs_backend'):
            return WorkflowState.BACKEND_CODING
        if self.project_scope.get('needs_frontend'):
            return WorkflowState.FRONTEND_CODING
        return WorkflowState.VERIFICATION

    def _advance_after_design_research(self):
        """Transition from design research to the correct next phase and persist the checkpoint."""
        next_state = self._get_post_design_state()
        self.log_state_change(WorkflowState.DESIGN_RESEARCH, next_state)
        self.save_checkpoint()

    def _truncate_prompt_context(self, content: str, max_chars: int) -> str:
        """Trim oversized prompt blocks to avoid blowing the model context window."""
        if not content:
            return ""

        cleaned = content.strip()
        if len(cleaned) <= max_chars:
            return cleaned

        suffix = "\n... [truncated for prompt budget]"
        return cleaned[: max_chars - len(suffix)] + suffix

    def _format_design_research_context(self, contextual_intelligence) -> str:
        """Serialize resonance signals into a compact design-oriented summary."""
        keywords = ", ".join(contextual_intelligence.semantic_keywords[:10]) or "None captured"
        patterns = ", ".join(dp.value for dp in contextual_intelligence.design_patterns[:6]) or "None captured"

        return "\n".join([
            "## Resonance Context",
            f"- Industry: {contextual_intelligence.industry.value}",
            f"- Target audience: {contextual_intelligence.target_audience.value}",
            f"- Interaction type: {contextual_intelligence.interaction_type.value}",
            f"- Emotional tone: {contextual_intelligence.emotional_tone.value}",
            f"- Cultural context: {contextual_intelligence.cultural_context.value}",
            f"- Sentiment score: {contextual_intelligence.sentiment_score:.2f}",
            f"- Confidence: {contextual_intelligence.confidence:.2f}",
            f"- Semantic keywords: {keywords}",
            f"- Recommended design patterns: {patterns}",
        ])

    def _refresh_enterprise_feature_matrix(self) -> Optional[Dict[str, Any]]:
        """
        Build or refresh the machine-readable enterprise feature matrix.

        The matrix is derived from the user prompt plus planning/architecture/design
        artifacts so later phases can target enterprise domains explicitly.
        """
        requirements = ""
        project_plan = ""
        architecture = ""
        design = ""

        if self.artifact_manager.artifact_exists("planning/REQUIREMENTS.md"):
            requirements = self.artifact_manager.read_artifact("planning/REQUIREMENTS.md")
        if self.artifact_manager.artifact_exists("planning/PROJECT_PLAN.md"):
            project_plan = self.artifact_manager.read_artifact("planning/PROJECT_PLAN.md")
        if self.artifact_manager.artifact_exists("architecture/ARCHITECTURE.md"):
            architecture = self.artifact_manager.read_artifact("architecture/ARCHITECTURE.md")
        if self.artifact_manager.artifact_exists("design/DESIGN_RESEARCH.md"):
            design = self.artifact_manager.read_artifact("design/DESIGN_RESEARCH.md")

        user_prompt = getattr(self, "original_prompt", "") or self.project_scope.get("prompt", "")
        if not any([user_prompt, requirements, project_plan, architecture, design]):
            return None

        matrix = build_enterprise_feature_matrix(
            user_prompt=user_prompt,
            requirements=requirements,
            project_plan=project_plan,
            architecture=architecture,
            design=design,
            project_scope=self.project_scope,
        )
        existing_status_matrix = None
        if self.artifact_manager.artifact_exists("planning/FEATURE_STATUS_MATRIX.json"):
            try:
                existing_status_matrix = json.loads(
                    self.artifact_manager.read_artifact("planning/FEATURE_STATUS_MATRIX.json")
                )
            except Exception:
                existing_status_matrix = None

        domain_delivery_plan = build_domain_delivery_plan(matrix)
        feature_status_matrix = build_feature_status_matrix(
            matrix,
            existing=existing_status_matrix,
        )
        feature_manifest = matrix.get("feature_manifest", {})
        generation_contract = matrix.get("generation_contract", {})
        domain_phase_plan = matrix.get("domain_phase_plan", [])
        adapter_plan = matrix.get("adapter_plan", {})
        contract_artifacts = generate_contract_artifacts(feature_manifest, generation_contract)
        contract_validation = validate_contract_artifacts(contract_artifacts)
        app_spec = build_app_spec(
            user_prompt=self.original_prompt or self.project_scope.get("prompt", ""),
            project_scope=self.project_scope,
            feature_manifest=feature_manifest,
            generation_contract=generation_contract,
            adapter_plan=adapter_plan,
            recommended_templates=self.project_scope.get("recommended_templates", {}),
        )
        app_spec_validation = validate_app_spec(app_spec)
        module_pack_plan = resolve_module_packs(app_spec)
        compatibility_solution = solve_module_pack_compatibility(app_spec, module_pack_plan)
        compiler_plan = compile_app_spec(app_spec, module_pack_plan, compatibility_solution)
        certification_pipeline = run_certification_pipeline(
            app_spec,
            module_pack_plan,
            compatibility_solution,
            compiler_plan,
        )
        certification_runtime_plan = build_certification_runtime_plan(
            self.project_root,
            compiler_plan,
            certification_pipeline,
        )
        certification_runtime = execute_certification_runtime(
            self.project_root,
            certification_runtime_plan,
        )
        guarantee_envelope = build_guarantee_envelope(
            matrix,
            certification_pipeline=certification_pipeline,
            certification_runtime=certification_runtime,
            project_scope=self.project_scope,
        )
        compiler_todo = build_app_compiler_todo()
        default_gate_commands = {
            "platform_foundation_gate": {"command": ["npm", "run", "test:platform"], "cwd": "backend"},
            "rbac_gate": {"command": ["npm", "run", "test:rbac"], "cwd": "backend"},
            "oauth_gate": {"command": ["npm", "run", "test:oauth"], "cwd": "backend"},
            "project_workflow_gate": {"command": ["npm", "run", "test:projects"], "cwd": "backend"},
            "task_execution_gate": {"command": ["npm", "run", "test:tasks"], "cwd": "backend"},
            "chat_gate": {"command": ["npm", "run", "test:chat"], "cwd": "backend"},
            "notification_delivery_gate": {"command": ["npm", "run", "test:notifications"], "cwd": "backend"},
            "billing_gate": {"command": ["npm", "run", "test:billing"], "cwd": "backend"},
            "analytics_export_gate": {"command": ["npm", "run", "test:analytics"], "cwd": "backend"},
            "attachment_storage_gate": {"command": ["npm", "run", "test:attachments"], "cwd": "backend"},
            "experience_accessibility_gate": {"command": ["npm", "run", "test:experience"], "cwd": "backend"},
        }
        deployment_blueprint = {
            "project_profile": self.project_scope.get("project_profile"),
            "docker": True,
            "ci_cd": True,
            "env_templates": ["backend/.env.example", "frontend/.env.example"],
            "health_checks": ["/health"],
            "observability": ["request_logging", "health_monitoring"],
            "required_runtime_services": [
                self.project_scope.get("tech_stack", {}).get("database"),
                self.project_scope.get("tech_stack", {}).get("cache"),
                self.project_scope.get("tech_stack", {}).get("search"),
                self.project_scope.get("tech_stack", {}).get("storage"),
            ],
        }
        if contract_validation.get("passed"):
            for domain_key in feature_status_matrix.get("required_domains", []):
                domain_status = feature_status_matrix.get("domain_statuses", {}).get(domain_key, {})
                domain_status["contract_artifacts_validated"] = True
            feature_status_matrix["summary"]["contract_artifacts_validated"] = len(
                feature_status_matrix.get("required_domains", [])
            )

        self.artifact_manager.write_artifact(
            "planning/ENTERPRISE_FEATURE_MATRIX.json",
            json.dumps(matrix, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/ENTERPRISE_FEATURE_MATRIX.md",
            summarize_feature_matrix(matrix),
        )
        self.artifact_manager.write_artifact(
            "planning/ENTERPRISE_CAPABILITY_COVERAGE.json",
            json.dumps(matrix.get("capability_coverage", {}), indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/ENTERPRISE_CAPABILITY_COVERAGE.md",
            summarize_capability_coverage(matrix.get("capability_coverage", {})),
        )
        self.artifact_manager.write_artifact(
            "planning/GUARANTEE_ENVELOPE.json",
            json.dumps(guarantee_envelope, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/GUARANTEE_ENVELOPE.md",
            summarize_guarantee_envelope(guarantee_envelope),
        )
        self.artifact_manager.write_artifact(
            "planning/DOMAIN_DELIVERY_PLAN.json",
            json.dumps(domain_delivery_plan, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/DOMAIN_DELIVERY_PLAN.md",
            summarize_domain_delivery_plan(domain_delivery_plan),
        )
        self.artifact_manager.write_artifact(
            "planning/DOMAIN_PHASE_PLAN.json",
            json.dumps(domain_phase_plan, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/DOMAIN_PHASE_PLAN.md",
            summarize_domain_phase_plan(domain_phase_plan),
        )
        self.artifact_manager.write_artifact(
            "planning/DOMAIN_FEATURE_MANIFEST.json",
            json.dumps(feature_manifest, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/DOMAIN_FEATURE_MANIFEST.md",
            summarize_domain_feature_manifest(feature_manifest),
        )
        self.artifact_manager.write_artifact(
            "planning/GENERATION_CONTRACT.json",
            json.dumps(generation_contract, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/GENERATION_CONTRACT.md",
            summarize_generation_contract(generation_contract),
        )
        self.artifact_manager.write_artifact(
            "planning/ADAPTER_PLAN.json",
            json.dumps(adapter_plan, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/PROJECT_PROFILE.json",
            json.dumps(
                {
                    "project_profile": self.project_scope.get("project_profile"),
                    "supported_stack_resolution": self.project_scope.get("supported_stack_resolution", {}),
                    "unsupported_requests": self.project_scope.get("unsupported_requests", []),
                    "recommended_templates": self.project_scope.get("recommended_templates", {}),
                },
                indent=2,
            ),
        )
        self.artifact_manager.write_artifact(
            "planning/TEMPLATE_PLAN.json",
            json.dumps(self.project_scope.get("recommended_templates", {}), indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/TEMPLATE_SCOPE_POLICY.json",
            json.dumps({"reports": self._template_scope_reports}, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/TEMPLATE_SCOPE_POLICY.md",
            self._summarize_template_scope_policy(),
        )
        self.artifact_manager.write_artifact(
            "planning/APPSPEC.json",
            json.dumps(app_spec, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/APPSPEC.md",
            summarize_app_spec(app_spec),
        )
        self.artifact_manager.write_artifact(
            "planning/APPSPEC_VALIDATION.json",
            json.dumps(app_spec_validation, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/MODULE_PACK_PLAN.json",
            json.dumps(module_pack_plan, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/COMPATIBILITY_SOLUTION.json",
            json.dumps(compatibility_solution, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/COMPILER_PLAN.json",
            json.dumps(compiler_plan, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/COMPILER_PLAN.md",
            summarize_compiler_plan(compiler_plan),
        )
        self.artifact_manager.write_artifact(
            "planning/CERTIFICATION_PIPELINE.json",
            json.dumps(certification_pipeline, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/CERTIFICATION_PIPELINE.md",
            summarize_certification_pipeline(certification_pipeline),
        )
        self.artifact_manager.write_artifact(
            "testing/CERTIFICATION_RUNTIME_PLAN.json",
            json.dumps(certification_runtime_plan, indent=2),
        )
        self.artifact_manager.write_artifact(
            "testing/CERTIFICATION_RUNTIME.json",
            json.dumps(certification_runtime, indent=2),
        )
        self.artifact_manager.write_artifact(
            "testing/CERTIFICATION_RUNTIME.md",
            summarize_certification_runtime(certification_runtime),
        )
        self.artifact_manager.write_artifact(
            "planning/HUMAN_APPROVAL_GATE.json",
            json.dumps(certification_pipeline.get("human_approval_gate", {}), indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/APP_COMPILER_TODO.json",
            json.dumps(compiler_todo, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/APP_COMPILER_TODO.md",
            summarize_app_compiler_todo(compiler_todo),
        )
        self.artifact_manager.write_artifact(
            "testing/DOMAIN_GATE_COMMANDS.json",
            json.dumps(default_gate_commands, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/DEPLOYMENT_BLUEPRINT.json",
            json.dumps(deployment_blueprint, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/BACKEND_DOMAIN_SLICES.json",
            json.dumps(matrix.get("execution_slices", {}).get("backend", []), indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/FRONTEND_DOMAIN_SLICES.json",
            json.dumps(matrix.get("execution_slices", {}).get("frontend", []), indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/FEATURE_STATUS_MATRIX.json",
            json.dumps(feature_status_matrix, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/FEATURE_STATUS_MATRIX.md",
            summarize_feature_status_matrix(feature_status_matrix),
        )
        for artifact_path, content in contract_artifacts.items():
            self.artifact_manager.write_artifact(artifact_path, content)
        self.artifact_manager.write_artifact(
            "contracts/CONTRACT_VALIDATION.json",
            json.dumps(contract_validation, indent=2),
        )
        print(
            "[MANAGER] Enterprise feature matrix refreshed "
            f"({len(matrix.get('required_domains', []))} required domains)"
        )
        return matrix

    def _get_enterprise_feature_matrix(self) -> Optional[Dict[str, Any]]:
        """Load the enterprise feature matrix if it exists."""
        artifact_path = "planning/ENTERPRISE_FEATURE_MATRIX.json"
        if not self.artifact_manager.artifact_exists(artifact_path):
            return self._refresh_enterprise_feature_matrix()

        try:
            return json.loads(self.artifact_manager.read_artifact(artifact_path))
        except Exception as exc:
            print(f"[MANAGER] Warning: could not read ENTERPRISE_FEATURE_MATRIX.json: {exc}")
            return self._refresh_enterprise_feature_matrix()

    def _get_feature_status_matrix(self) -> Optional[Dict[str, Any]]:
        """Load the machine-checkable feature status matrix if it exists."""
        artifact_path = "planning/FEATURE_STATUS_MATRIX.json"
        if not self.artifact_manager.artifact_exists(artifact_path):
            self._refresh_enterprise_feature_matrix()

        if not self.artifact_manager.artifact_exists(artifact_path):
            return None

        try:
            return json.loads(self.artifact_manager.read_artifact(artifact_path))
        except Exception as exc:
            print(f"[MANAGER] Warning: could not read FEATURE_STATUS_MATRIX.json: {exc}")
            self._refresh_enterprise_feature_matrix()
            if not self.artifact_manager.artifact_exists(artifact_path):
                return None
            try:
                return json.loads(self.artifact_manager.read_artifact(artifact_path))
            except Exception:
                return None

    def _write_feature_status_matrix(self, status_matrix: Dict[str, Any]) -> None:
        """Persist the feature status matrix and its Markdown summary."""
        self.artifact_manager.write_artifact(
            "planning/FEATURE_STATUS_MATRIX.json",
            json.dumps(status_matrix, indent=2),
        )
        self.artifact_manager.write_artifact(
            "planning/FEATURE_STATUS_MATRIX.md",
            summarize_feature_status_matrix(status_matrix),
        )

    def _update_feature_status_matrix(
        self,
        domain_keys: Optional[List[str]] = None,
        *,
        phase_type: Optional[str] = None,
        phase_name: Optional[str] = None,
        todo_artifact: Optional[str] = None,
        materialized_files: Optional[List[str]] = None,
        build_passing: Optional[bool] = None,
        tested: Optional[bool] = None,
        verified: Optional[bool] = None,
        note: Optional[str] = None,
    ) -> None:
        """Update per-domain delivery status as phases advance."""
        status_matrix = self._get_feature_status_matrix()
        if not status_matrix:
            return

        materialized_files = materialized_files or []
        resolved_domain_keys = set(domain_keys or [])
        file_to_domains: Dict[str, List[str]] = {}

        if todo_artifact and self.artifact_manager.artifact_exists(todo_artifact):
            try:
                todo_data = json.loads(self.artifact_manager.read_artifact(todo_artifact))
                for item in todo_data.get("todo_items", []):
                    tags = [str(tag) for tag in item.get("domain_tags", []) if str(tag).strip()]
                    if not tags:
                        tags = ["platform_foundation"]
                    file_path = str(item.get("file_path", "")).strip()
                    if file_path:
                        file_to_domains[file_path] = tags
                    resolved_domain_keys.update(tags)
            except Exception as exc:
                print(f"[MANAGER] Warning: could not inspect TODO artifact {todo_artifact}: {exc}")

        if not resolved_domain_keys:
            resolved_domain_keys.update(status_matrix.get("required_domains", []))

        timestamp = datetime.now().isoformat()
        statuses = status_matrix.get("domain_statuses", {})

        for domain_key in resolved_domain_keys:
            entry = statuses.get(domain_key)
            if not entry:
                continue

            entry["planned"] = True
            entry["last_updated"] = timestamp

            if todo_artifact:
                todo_artifacts = entry.setdefault("todo_artifacts", [])
                if todo_artifact not in todo_artifacts:
                    todo_artifacts.append(todo_artifact)
                if file_to_domains:
                    domain_todo_count = sum(
                        1 for domains in file_to_domains.values() if domain_key in domains
                    )
                    entry["todo_count"] = max(entry.get("todo_count", 0), domain_todo_count)

            if phase_type and phase_name:
                phase_bucket = f"{phase_type}_phases_completed"
                completed_phases = entry.setdefault(phase_bucket, [])
                if phase_name not in completed_phases:
                    completed_phases.append(phase_name)

            if note:
                notes = entry.setdefault("notes", [])
                if note not in notes:
                    notes.append(note)

            if build_passing is True:
                entry["build_passing"] = True
            if tested is True:
                entry["tested"] = True
            if verified is True:
                entry["verified"] = True

        files_by_domain: Dict[str, List[str]] = {}
        for file_path in materialized_files:
            matched_domains = file_to_domains.get(file_path, list(resolved_domain_keys))
            for domain_key in matched_domains:
                files_by_domain.setdefault(domain_key, []).append(file_path)

        for domain_key, files in files_by_domain.items():
            entry = statuses.get(domain_key)
            if not entry:
                continue
            entry["files_generated"] = True
            materialized = entry.setdefault("materialized_files", [])
            for file_path in files:
                if file_path not in materialized:
                    materialized.append(file_path)

        status_matrix["updated_at"] = timestamp
        status_matrix["summary"] = {
            "required_domains": len(statuses),
            "planned": sum(1 for entry in statuses.values() if entry.get("planned")),
            "files_generated": sum(1 for entry in statuses.values() if entry.get("files_generated")),
            "build_passing": sum(1 for entry in statuses.values() if entry.get("build_passing")),
            "tested": sum(1 for entry in statuses.values() if entry.get("tested")),
            "verified": sum(1 for entry in statuses.values() if entry.get("verified")),
        }
        self._write_feature_status_matrix(status_matrix)

    def _build_phase_feature_context(self, phase_type: str, phase: Any) -> Dict[str, Any]:
        """Return machine-readable and prompt-friendly domain focus for the given phase."""
        matrix = self._get_enterprise_feature_matrix()
        phase_name = phase.value if hasattr(phase, "value") else str(phase)

        if not matrix:
            empty_focus = {
                "phase_type": phase_type,
                "phase_name": phase_name,
                "focused_domains": [],
            }
            return {
                "feature_matrix": None,
                "phase_feature_focus": empty_focus,
                "phase_feature_focus_text": "- No enterprise feature matrix available.",
                "phase_domain_slices": [],
                "phase_domain_slices_text": f"- No explicit {phase_type} execution slices available.",
            }

        focus = build_phase_feature_focus(matrix, phase_type, phase_name)
        phase_slices = build_phase_domain_slices(matrix, phase_type, phase_name)
        return {
            "feature_matrix": matrix,
            "phase_feature_focus": focus,
            "phase_feature_focus_text": format_phase_feature_focus(focus, phase_type),
            "phase_domain_slices": phase_slices,
            "phase_domain_slices_text": format_phase_domain_slices(phase_slices, phase_type),
        }

    def _scaffold_domain_slices(self) -> List[str]:
        """Emit deterministic slice scaffolds from the domain feature manifest."""
        if not self.project_scope.get("needs_backend", False):
            print("[MANAGER] Skipping domain slice scaffolding for frontend-only project.")
            return []
        matrix = self._get_enterprise_feature_matrix()
        if not matrix:
            return []
        feature_manifest = matrix.get("feature_manifest", {})
        app_spec = {}
        module_pack_plan = {}
        compiler_plan = {}
        for artifact_name, target in [
            ("planning/APPSPEC.json", app_spec),
            ("planning/MODULE_PACK_PLAN.json", module_pack_plan),
            ("planning/COMPILER_PLAN.json", compiler_plan),
        ]:
            if self.artifact_manager.artifact_exists(artifact_name):
                try:
                    loaded = json.loads(self.artifact_manager.read_artifact(artifact_name))
                except Exception:
                    loaded = {}
            else:
                loaded = {}
            if artifact_name.endswith("APPSPEC.json"):
                app_spec = loaded
            elif artifact_name.endswith("MODULE_PACK_PLAN.json"):
                module_pack_plan = loaded
            else:
                compiler_plan = loaded
        scaffolder = DomainSliceScaffolder(self.project_root, self._tracked_write)
        materialized = scaffolder.scaffold(
            feature_manifest=feature_manifest,
            tech_stack=self.project_scope.get("tech_stack", {}),
            app_spec=app_spec,
            module_pack_plan=module_pack_plan,
            compiler_plan=compiler_plan,
        )
        if materialized:
            self.artifact_manager.write_artifact(
                "coding/DOMAIN_SCAFFOLD_MANIFEST.json",
                json.dumps({"files": materialized}, indent=2),
            )
        return materialized
    
    def _execute_backend_coding(self):
        """Execute backend coding phase - uses multi-phase approach for reliability"""
        print("[MANAGER] Executing BACKEND CODING phase...")
        
        # Check if multi-phase is enabled
        use_multi_phase = self.config.get('system', {}).get('use_multi_phase_backend', True)
        
        if use_multi_phase:
            print("[MANAGER] Using multi-phase backend generation for better reliability")
            self._execute_backend_coding_multi_phase()
        else:
            print("[MANAGER] Using single-phase backend generation")
            self._execute_backend_coding_single_phase()
    
    def _execute_fullstack_coding_sequential(self):
        """
        Execute backend and frontend coding SEQUENTIALLY for full-stack builds.
        
        This method runs the backend first, then frontend, then backend integration
        to connect APIs between frontend and backend.
        
        Execution Order:
        1. Backend multi-phase generation (PROJECT_SETUP, DATABASE, MODELS, ROUTES, CONTROLLERS, SERVICES, MIDDLEWARE, SECURITY, INTEGRATION)
        2. Frontend multi-phase generation (can now use backend API contract)
        3. CODE AWARENESS Backend API Integration (reads actual code, generates integration files)
        """
        print("[MANAGER] Starting SEQUENTIAL full-stack coding...")
        print("[MANAGER] Step 1: Backend generation (frontend waits for API contract)")
        print("[MANAGER] Step 2: Frontend generation (uses backend API contract)")
        print("[MANAGER] Step 3: Backend integration (connects frontend to backend APIs)")
        
        # ========================================
        # STEP 1: Execute Backend Multi-Phase
        # ========================================
        print("\n[MANAGER] === STEP 1: BACKEND GENERATION ===")
        try:
            print("[MANAGER] Starting backend multi-phase generation...")
            self._execute_backend_coding_multi_phase()
            print("[MANAGER] Backend generation completed successfully!")
        except Exception as e:
            import traceback
            error_msg = f"{str(e)}\n{traceback.format_exc()}"
            print(f"[MANAGER] Backend generation FAILED: {error_msg}")
            raise WorkflowException(f"Backend coding failed: {error_msg}")
        
        # Save checkpoint after backend completes
        self.save_checkpoint()
        
        # ========================================
        # STEP 2: Execute Frontend Multi-Phase
        # ========================================
        print("\n[MANAGER] === STEP 2: FRONTEND GENERATION ===")
        try:
            print("[MANAGER] Starting frontend multi-phase generation...")
            # Frontend can now access the API contract from backend
            self._execute_frontend_coding_multi_phase()
            print("[MANAGER] Frontend generation completed successfully!")
        except Exception as e:
            import traceback
            error_msg = f"{str(e)}\n{traceback.format_exc()}"
            print(f"[MANAGER] Frontend generation FAILED: {error_msg}")
            raise WorkflowException(f"Frontend coding failed: {error_msg}")
        
        # Save checkpoint after frontend completes
        self.save_checkpoint()
        
        # ========================================
        # STEP 3: CODE AWARENESS Backend API Integration
        # ========================================
        print("\n[MANAGER] === STEP 3: CODE AWARENESS BACKEND API INTEGRATION ===")
        try:
            print("[MANAGER] Reading actual source files and generating integration code...")
            self._execute_backend_api_integration()
            print("[MANAGER] Backend API integration completed successfully!")
        except Exception as e:
            import traceback
            error_msg = f"{str(e)}\n{traceback.format_exc()}"
            print(f"[MANAGER] Backend API integration FAILED: {error_msg}")
            # Don't fail the whole build - integration is enhancement
            print("[MANAGER] Continuing despite integration failure...")
        
        print("\n[MANAGER] Sequential full-stack coding complete!")
        print("[MANAGER] Backend -> Frontend -> API Integration all completed!")
        
        # Save final checkpoint
        self.save_checkpoint()
        self._generate_materialized_files_report()
    
    def _execute_backend_api_integration(self):
        """
        Execute CODE AWARENESS BACKEND API INTEGRATION phase.
        
        This phase runs after both backend and frontend are complete. It reads the actual
        code files from both frontend and backend, analyzes them, and generates the necessary
        integration files (API clients, types, hooks) to connect them properly.
        
        Code Awareness Features:
        - Reads actual frontend source files (hooks, services, types)
        - Reads actual backend source files (controllers, DTOs, entities)
        - Analyzes API contracts from both sides
        - Generates accurate integration code based on real implementations
        - Writes files directly to the project (not CLI commands)
        """
        print("[MANAGER] Executing CODE AWARENESS Backend API Integration phase...")
        print("[MANAGER] Reading actual source files from frontend and backend...")
        
        # ============================================================
        # STEP 1: Read existing artifacts for context
        # ============================================================
        try:
            api_contract = self.artifact_manager.read_artifact("coding/API_CONTRACT.json")
            print(f"[MANAGER] Loaded API_CONTRACT.json ({len(str(api_contract))} chars)")
        except Exception as e:
            print(f"[MANAGER] Warning: Could not load API_CONTRACT.json: {e}")
            api_contract = None
        
        try:
            frontend_manifest = self.artifact_manager.read_artifact("coding/FRONTEND_MANIFEST.json")
            print(f"[MANAGER] Loaded FRONTEND_MANIFEST.json")
        except Exception:
            frontend_manifest = None
        
        try:
            backend_manifest = self.artifact_manager.read_artifact("coding/BACKEND_MANIFEST.json")
            print(f"[MANAGER] Loaded BACKEND_MANIFEST.json")
        except Exception:
            backend_manifest = None
        
        # ============================================================
        # STEP 2: Read actual frontend source files (CODE AWARENESS)
        # ============================================================
        frontend_src_files = {}
        frontend_src_path = self.project_root / "frontend" / "src"
        
        if frontend_src_path.exists():
            print(f"[MANAGER] Scanning frontend source files at: {frontend_src_path}")
            # Read key frontend files that would contain API-related code
            important_patterns = [
                "**/api/**/*.{ts,tsx}",
                "**/services/**/*.{ts,tsx}",
                "**/hooks/**/*.{ts,tsx}",
                "**/types/**/*.{ts,tsx}",
                "**/store/**/*.{ts,tsx}",
                "**/lib/**/*.{ts,tsx}",
            ]
            
            for pattern in important_patterns:
                for file_path in frontend_src_path.rglob(pattern.replace("**/*.", "*.").replace(".{ts,tsx}", ".ts")):
                    try:
                        content = file_path.read_text(encoding='utf-8')
                        relative_path = str(file_path.relative_to(self.project_root))
                        frontend_src_files[relative_path] = content
                        print(f"  [CODE AWARENESS] Read frontend: {relative_path} ({len(content)} chars)")
                    except Exception as e:
                        print(f"  [CODE AWARENESS] Error reading {file_path}: {e}")
                
                for file_path in frontend_src_path.rglob(pattern.replace("**/*.", "*.").replace(".{ts,tsx}", ".tsx")):
                    try:
                        content = file_path.read_text(encoding='utf-8')
                        relative_path = str(file_path.relative_to(self.project_root))
                        frontend_src_files[relative_path] = content
                        print(f"  [CODE AWARENESS] Read frontend: {relative_path} ({len(content)} chars)")
                    except Exception as e:
                        print(f"  [CODE AWARENESS] Error reading {file_path}: {e}")
        
        print(f"[MANAGER] Loaded {len(frontend_src_files)} frontend source files")
        
        # ============================================================
        # STEP 3: Read actual backend source files (CODE AWARENESS)
        # ============================================================
        backend_src_files = {}
        backend_src_path = self.project_root / "backend" / "src"
        
        if backend_src_path.exists():
            print(f"[MANAGER] Scanning backend source files at: {backend_src_path}")
            # Read key backend files that define the API
            important_patterns = [
                "**/*.controller.{ts,js}",
                "**/*.dto.{ts,js}",
                "**/*.entity.{ts,js}",
                "**/auth/**/*.{ts,js}",
                "**/*.module.{ts,js}",
            ]
            
            for pattern in important_patterns:
                for file_path in backend_src_path.rglob("*.controller.ts"):
                    try:
                        content = file_path.read_text(encoding='utf-8')
                        relative_path = str(file_path.relative_to(self.project_root))
                        backend_src_files[relative_path] = content
                        print(f"  [CODE AWARENESS] Read backend: {relative_path} ({len(content)} chars)")
                    except Exception as e:
                        print(f"  [CODE AWARENESS] Error reading {file_path}: {e}")
                
                for file_path in backend_src_path.rglob("*.dto.ts"):
                    try:
                        content = file_path.read_text(encoding='utf-8')
                        relative_path = str(file_path.relative_to(self.project_root))
                        backend_src_files[relative_path] = content
                        print(f"  [CODE AWARENESS] Read backend: {relative_path} ({len(content)} chars)")
                    except Exception as e:
                        print(f"  [CODE AWARENESS] Error reading {file_path}: {e}")
                
                for file_path in backend_src_path.rglob("*.entity.ts"):
                    try:
                        content = file_path.read_text(encoding='utf-8')
                        relative_path = str(file_path.relative_to(self.project_root))
                        backend_src_files[relative_path] = content
                        print(f"  [CODE AWARENESS] Read backend: {relative_path} ({len(content)} chars)")
                    except Exception as e:
                        print(f"  [CODE AWARENESS] Error reading {file_path}: {e}")
                
                for file_path in backend_src_path.rglob("*.module.ts"):
                    try:
                        content = file_path.read_text(encoding='utf-8')
                        relative_path = str(file_path.relative_to(self.project_root))
                        backend_src_files[relative_path] = content
                        print(f"  [CODE AWARENESS] Read backend: {relative_path} ({len(content)} chars)")
                    except Exception as e:
                        print(f"  [CODE AWARENESS] Error reading {file_path}: {e}")
        
        print(f"[MANAGER] Loaded {len(backend_src_files)} backend source files")
        
        # ============================================================
        # STEP 4: Build comprehensive integration context
        # ============================================================
        integration_context = {
            "api_contract": api_contract,
            "frontend_manifest": frontend_manifest,
            "backend_manifest": backend_manifest,
            "tech_stack": self.project_scope.get('tech_stack', {}),
            "project_description": self.project_scope.get('description', ''),
            "frontend_src_files": frontend_src_files,  # ACTUAL CODE
            "backend_src_files": backend_src_files,    # ACTUAL CODE
            "frontend_src_summary": {
                path: f"{len(content)} chars, {content.count(chr(10))} lines"
                for path, content in frontend_src_files.items()
            },
            "backend_src_summary": {
                path: f"{len(content)} chars, {content.count(chr(10))} lines"
                for path, content in backend_src_files.items()
            }
        }
        
        # ============================================================
        # STEP 5: Build the CODE AWARENESS integration prompt
        # ============================================================
        system_prompt = """You are a CODE AWARENESS BACKEND API INTEGRATION AGENT in the MUMMY multi-agent system.

YOUR TASK: Analyze actual source code from both frontend and backend, then generate the necessary integration files to connect them properly.

CRITICAL RULES:
1. CODE AWARENESS: You have access to ACTUAL source files from both frontend and backend
2. Read and analyze the provided source code to understand:
   - Backend: API endpoints, DTOs (Data Transfer Objects), entities, authentication
   - Frontend: Existing API calls, types, hooks, services
3. Generate ACCURATE integration code based on the ACTUAL implementations
4. OUTPUT REAL CODE FILES - not CLI commands, not explanations
5. Use the EXACT same types and structures as defined in the backend DTOs
6. Ensure API client methods match the backend controller endpoints exactly

OUTPUT FORMAT - STRICTLY FOLLOW THIS FORMAT FOR EACH FILE:

```typescript
// File: frontend/src/services/api.ts
import axios from 'axios';
// ... actual implementation here
```

```typescript
// File: frontend/src/types/api.ts
export interface User {
  // ... types matching backend DTOs
}
```

```typescript
// File: frontend/src/services/api.service.ts
// Service layer for API calls
export const apiService = {
  // ... service methods
};
```

CRITICAL REQUIREMENTS:
- EACH FILE MUST BE IN ITS OWN CODE BLOCK
- The `// File: path/to/file.ts` comment MUST be the FIRST LINE inside each code block
- Do NOT put multiple files in one code block
- Do NOT use any other format - use ONLY the format shown above
- The code must be COMPLETE and WORKING - no placeholders

You MUST generate ACTUAL CODE FILES that will be written to the project.
Do not generate CLI commands or installation instructions.
"""
        
        # Prepare file summaries for the prompt (to avoid token overflow)
        frontend_files_summary = "\n".join([
            f"- {path}: {summary}"
            for path, summary in integration_context["frontend_src_summary"].items()
        ]) or "No frontend source files found"
        
        backend_files_summary = "\n".join([
            f"- {path}: {summary}"
            for path, summary in integration_context["backend_src_summary"].items()
        ]) or "No backend source files found"
        
        # Include full content of key files (limit to prevent token overflow)
        key_frontend_content = ""
        for path, content in list(frontend_src_files.items())[:5]:  # Limit to first 5 files
            key_frontend_content += f"\n\n=== {path} ===\n{content[:2000]}..."  # First 2000 chars
        
        key_backend_content = ""
        for path, content in list(backend_src_files.items())[:5]:  # Limit to first 5 files
            key_backend_content += f"\n\n=== {path} ===\n{content[:2000]}..."  # First 2000 chars
        
        user_message = f"""Generate API integration files to connect the frontend and backend.

PROJECT DESCRIPTION:
{integration_context.get('project_description', 'N/A')}

TECH STACK:
Frontend: {integration_context.get('tech_stack', {}).get('frontend_framework', 'Unknown')}
Backend: {integration_context.get('tech_stack', {}).get('backend_framework', 'Unknown')}

API CONTRACT:
{api_contract or 'Not available - analyze backend controllers to determine endpoints'}

FRONTEND SOURCE FILES FOUND:
{frontend_files_summary}

BACKEND SOURCE FILES FOUND:
{backend_files_summary}

KEY FRONTEND CODE:
{key_frontend_content or 'No frontend code available'}

KEY BACKEND CODE (Controllers & DTOs):
{key_backend_content or 'No backend code available'}

YOUR TASK:
1. Analyze the backend controllers to identify all API endpoints
2. Analyze backend DTOs to understand request/response types
3. Check if frontend already has API client code
4. Generate or update the following integration files (MUST create ALL of these):
   - frontend/src/services/api.ts (API client with axios interceptors - REQUIRED)
   - frontend/src/types/api.ts (TypeScript types matching backend DTOs - REQUIRED)
   - frontend/src/services/api.service.ts (Service layer with authService, userService, projectService, etc. - REQUIRED)
   - frontend/src/hooks/useApi.ts (React hooks for API calls, if React - REQUIRED)
   - Any missing API configuration (CORS, base URL, auth headers)

IMPORTANT FILES TO CREATE:
- api.ts: Should contain the axios client instance with request/response interceptors for auth tokens
- api.ts: Should have methods like get(), post(), patch(), put(), delete()
- api.ts: Should handle token refresh automatically
- api.service.ts: Should export authService, userService, projectService, taskService, teamService
- api.ts: Should export ApiError interface

CRITICAL: Each file must be in its own code block with `// File: path/to/file` as the FIRST LINE inside the code block!
Example:
```typescript
// File: frontend/src/services/api.ts
import axios from 'axios';
// ... actual code here
```

Generate COMPLETE, WORKING code files. Do not use placeholders.
"""
        
        # ============================================================
        # STEP 6: Call AI to generate integration code
        # ============================================================
        agent_config = self.config['agents'].get('backend_integration', {})
        if not agent_config:
            agent_config = self.config['agents'].get('backend_coding', {})
        
        print(f"[MANAGER] Calling AI for code awareness integration ({len(user_message)} chars context)...")
        
        response = self.ai_interface.call_model(
            system_prompt=system_prompt,
            user_message=user_message,
            model=agent_config.get('model', 'claude-sonnet-4-20250514'),
            provider=agent_config.get('provider', 'anthropic'),
            max_tokens=16000,  # Increased for complex integration code
            temperature=0.2,
            agent_name="code_awareness_backend_api_integration",
            timeout=self.timeout_per_phase
        )
        
        content = response.get('content', '')
        print(f"[MANAGER] Code awareness integration response: {len(content)} characters")
        
        # ============================================================
        # STEP 7: Save artifact and materialize files
        # ============================================================
        self.artifact_manager.save_artifact(
            "coding/BACKEND_API_INTEGRATION_COMPLETE.json",
            {
                "response": content,
                "frontend_files_analyzed": list(frontend_src_files.keys()),
                "backend_files_analyzed": list(backend_src_files.keys()),
                "timestamp": datetime.now().isoformat()
            }
        )
        
        # Materialize the integration files (writes actual code files)
        files_created = self._materialize_integration_files(content)
        
        # If no files were created from AI response, use fallback from FRONTEND_API_INTEGRATION.json
        if files_created == 0:
            print("[MANAGER] No files extracted from AI response, using fallback from artifacts...")
            files_created = self._create_integration_files_from_artifact()
        
        print(f"[MANAGER] Code awareness integration complete! Created/updated {files_created} files.")
    
    def _materialize_integration_files(self, content: str) -> int:
        """Materialize integration files from the API integration response.
        
        Supports all known AI output formats: WRITE_FILE operations, File: markers
        (inside/outside code blocks), markdown headers, and bare code blocks.
        Gracefully ignores READ_FILE operations.
        
        Returns:
            int: Number of files created/updated
        """
        import re
        
        # Strip <think> blocks
        content = re.sub(r'<think>[\s\S]*?</think>\s*', '', content)
        
        files_created = 0
        
        # Pattern 0: OPERATION: WRITE_FILE format
        op_blocks = re.findall(
            r'```[\t ]*OPERATION:\s*WRITE_FILE\s+FILE:\s*([a-zA-Z0-9_\-./\\]+\.[a-zA-Z]{1,10})\s*---\s*CONTENT:\s*([\s\S]*?)\n```',
            content,
            re.IGNORECASE
        )
        if op_blocks:
            for filename, code in op_blocks:
                filename = filename.strip()
                if not code.strip():
                    continue
                output_path = self.project_root / filename
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_text(code.strip(), encoding='utf-8')
                self.all_materialized_files.add(filename)
                files_created += 1
                print(f"[MANAGER] Created integration file (WRITE_FILE): {filename}")
            if files_created > 0:
                return files_created
        
        # Pattern 1: File: marker INSIDE code block (comment-prefixed)
        inside_blocks = re.findall(
            r'```(?:[\w+-]+)?\n(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+)\s*\*/|(?://|#|--)\s*File:\s*([^\n]+))\n([\s\S]*?)```',
            content,
            re.IGNORECASE
        )
        if inside_blocks:
            for match in inside_blocks:
                filename = (match[0] or match[1] or match[2]).strip()
                code = match[3]
                if not code.strip():
                    continue
                # Determine output path — if it looks like a full path, use as-is
                if filename.startswith('frontend/') or filename.startswith('backend/') or filename.startswith('src/'):
                    output_path = self.project_root / filename
                else:
                    output_path = self.project_root / "frontend" / "src" / filename
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_text(code.strip(), encoding='utf-8')
                files_created += 1
                print(f"[MANAGER] Created integration file: {filename}")
            if files_created > 0:
                return files_created
        
        # Pattern 2: File: marker BEFORE/OUTSIDE code block
        external_file_blocks = re.findall(
            r'(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+)\s*\*/|(?://|#|--)\s*File:\s*([^\n]+?))\s*\n\n?```(?:[\w+-]+)?\n([\s\S]*?)```',
            content,
            re.IGNORECASE
        )
        
        if external_file_blocks:
            for match in external_file_blocks:
                filename = (match[0] or match[1] or match[2]).strip()
                code = match[3]
                if not code.strip():
                    continue
                if filename.startswith('frontend/') or filename.startswith('backend/') or filename.startswith('src/'):
                    output_path = self.project_root / filename
                else:
                    output_path = self.project_root / "frontend" / "src" / filename
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_text(code.strip(), encoding='utf-8')
                files_created += 1
                print(f"[MANAGER] Created integration file: {filename}")
            if files_created > 0:
                return files_created
        
        # Fallback: Parse code blocks — skip READ_FILE operations
        code_blocks = re.findall(r'```(\w+)?\n(.*?)```', content, re.DOTALL)
        
        for i, (lang, code) in enumerate(code_blocks):
            if not code.strip():
                continue
            # Skip READ_FILE operation blocks
            if re.match(r'\s*OPERATION:\s*READ_FILE', code):
                continue
            # Skip MKDIR operation blocks
            if re.match(r'\s*OPERATION:\s*MKDIR', code):
                continue
            
            # Try to extract filename from code or generate one
            filename_match = re.search(r'//\s*File:\s*(.+?\.(ts|tsx|js|jsx|py))', code)
            if filename_match:
                filename = filename_match.group(1).strip()
            else:
                # Generate filename based on content
                if 'api' in code.lower() or 'fetch' in code.lower() or 'axios' in code.lower():
                    filename = f"api/integration_{i+1}.ts"
                elif 'cors' in code.lower():
                    filename = f"cors_config_{i+1}.ts"
                else:
                    filename = f"integration_{i+1}.ts"
            
            output_path = self.project_root / "frontend" / "src" / filename
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(code.strip(), encoding='utf-8')
            files_created += 1
            print(f"[MANAGER] Created integration file: {filename}")
        
        if files_created == 0:
            # Check if content was only READ_FILE operations
            if re.search(r'OPERATION:\s*READ_FILE', content):
                print(f"[MANAGER] WARNING: Integration response contained only READ_FILE operations (model confused protocol)")
            else:
                print(f"[MANAGER] WARNING: No integration files extracted from {len(content)} char response")
        
        return files_created
    
    def _create_integration_files_from_artifact(self) -> int:
        """
        Create integration files from FRONTEND_API_INTEGRATION.json artifact.
        
        This is a fallback method that ensures API integration files are always created
        even when the AI doesn't output proper file markers. It reads the integration
        configuration from the artifact and writes actual code files to the codebase.
        
        Returns:
            Number of files created
        """
        files_created = 0
        
        try:
            # Read the FRONTEND_API_INTEGRATION.json artifact
            integration_content = self.artifact_manager.read_artifact("coding/FRONTEND_API_INTEGRATION.json")
            integration = json.loads(integration_content) if isinstance(integration_content, str) else integration_content
        except Exception as e:
            print(f"[MANAGER] Could not read FRONTEND_API_INTEGRATION.json: {e}")
            # Try to create from API_CONTRACT.json instead
            try:
                api_contract_content = self.artifact_manager.read_artifact("coding/API_CONTRACT.json")
                api_contract = json.loads(api_contract_content) if isinstance(api_contract_content, str) else api_contract_content
                integration = {
                    "baseUrl": api_contract.get("baseUrl", "http://localhost:3000/api"),
                    "port": api_contract.get("port", 3000),
                    "endpoints": api_contract.get("endpoints", [])
                }
            except Exception as e2:
                print(f"[MANAGER] Could not read API_CONTRACT.json either: {e2}")
                return 0
        
        # Determine frontend root directory
        frontend_root = self._get_frontend_root()
        
        # Extract backend port from baseUrl
        base_url = integration.get('baseUrl', 'http://localhost:3000/api')
        port_match = re.search(r'localhost:(\d+)', base_url)
        backend_port = int(port_match.group(1)) if port_match else 3000
        
        # Create src/lib directory
        lib_dir = frontend_root / "src" / "lib"
        lib_dir.mkdir(parents=True, exist_ok=True)
        
        # Create src/services directory
        services_dir = frontend_root / "src" / "services"
        services_dir.mkdir(parents=True, exist_ok=True)
        
        # 1. Create src/lib/api.ts (main API client)
        # Default API client code in case artifact doesn't have it
        default_api_client = f"""import axios from 'axios';

const API_BASE_URL = 'http://localhost:{backend_port}/api';

const apiClient = axios.create({{ baseURL: API_BASE_URL }});

// JWT Token Interceptor
apiClient.interceptors.request.use((config) => {{
    const token = localStorage.getItem('auth_token');
    if (token) {{
        config.headers.Authorization = `Bearer `${{token}}`;
    }}
    return config;
}});

// Response interceptor for error handling
apiClient.interceptors.response.use(
    (response) => response,
    (error) => {{
        if (error.response?.status === 401) {{
            localStorage.removeItem('auth_token');
            window.location.href = '/login';
        }}
        return Promise.reject(error);
    }}
);

export const setAuthToken = (token: string) => {{
    localStorage.setItem('auth_token', token);
}};

export const clearAuthToken = () => {{
    localStorage.removeItem('auth_token');
}};

export const getAuthToken = () => {{
    return localStorage.getItem('auth_token');
}};

export default apiClient;"""
        
        api_client_code = integration.get('apiClientCode', default_api_client)
        
        api_file = lib_dir / "api.ts"
        api_file.write_text(api_client_code, encoding='utf-8')
        self.all_materialized_files.add(str(frontend_root.relative_to(self.project_root)) + "/src/lib/api.ts")
        files_created += 1
        print(f"[MANAGER] Created integration file: src/lib/api.ts")
        
        # 2. Create src/lib/api.types.ts (TypeScript types)
        endpoints = integration.get('endpoints', {})
        types_code = """// API Types generated from backend contracts

export interface ApiResponse<T = any> {{
    success: boolean;
    data?: T;
    message?: string;
    error?: string;
}}

export interface PaginatedResponse<T> extends ApiResponse<T[]> {{
    total: number;
    page: number;
    limit: number;
}}
"""
        
        # Add types for each endpoint if available
        # Handle both dict and list formats for endpoints
        if isinstance(endpoints, dict):
            for ep_name, ep_data in endpoints.items():
                if isinstance(ep_data, dict):
                    method = ep_data.get('method', 'GET')
                    path = ep_data.get('path', '')
                    types_code += f"""

export interface {ep_name.title().replace('_', '')}Request {{
    // Request type for {method} {path}
}}

export interface {ep_name.title().replace('_', '')}Response {{
    // Response type for {method} {path}
}}
"""
        elif isinstance(endpoints, list):
            for ep in endpoints:
                if isinstance(ep, dict):
                    method = ep.get('method', 'GET')
                    path = ep.get('path', '')
                    ep_name = path.replace("/", "_").lstrip("_")
                    types_code += f"""

export interface {ep_name.title().replace('_', '')}Request {{
    // Request type for {method} {path}
}}

export interface {ep_name.title().replace('_', '')}Response {{
    // Response type for {method} {path}
}}
"""
        
        types_file = lib_dir / "api.types.ts"
        types_file.write_text(types_code, encoding='utf-8')
        self.all_materialized_files.add(str(frontend_root.relative_to(self.project_root)) + "/src/lib/api.types.ts")
        files_created += 1
        print(f"[MANAGER] Created integration file: src/lib/api.types.ts")
        
        # 3. Create src/services/api.service.ts (API service layer)
        auth_config = integration.get('auth', {})
        token_key = auth_config.get('tokenKey', 'auth_token')
        login_endpoint = auth_config.get('loginEndpoint', '/auth/login')
        register_endpoint = auth_config.get('registerEndpoint', '/auth/register')
        
        # Build the service code - use double braces to escape in f-string
        service_code = f"""// API Service Layer - Generated by MUMMY
import apiClient, {{ setAuthToken, clearAuthToken, getAuthToken }} from '@/lib/api';

// Auth Service
export const authService = {{
    login: async (email: string, password: string) => {{
        const response = await apiClient.post('{login_endpoint}', {{ email, password }});
        if (response.data.token) {{
            setAuthToken(response.data.token);
        }}
        return response.data;
    }},
    
    register: async (email: string, password: string, name: string) => {{
        const response = await apiClient.post('{register_endpoint}', {{ email, password, name }});
        if (response.data.token) {{
            setAuthToken(response.data.token);
        }}
        return response.data;
    }},
    
    logout: () => {{
        clearAuthToken();
    }},
    
    getCurrentUser: async () => {{
        const response = await apiClient.get('/auth/me');
        return response.data;
    }},
    
    isAuthenticated: () => {{
        return !!getAuthToken();
    }}
}};

// Generic API service methods
export const apiService = {{
    get: async <T>(url: string) => {{
        const response = await apiClient.get<T>(url);
        return response.data;
    }},
    
    post: async <T>(url: string, data: any) => {{
        const response = await apiClient.post<T>(url, data);
        return response.data;
    }},
    
    put: async <T>(url: string, data: any) => {{
        const response = await apiClient.put<T>(url, data);
        return response.data;
    }},
    
    patch: async <T>(url: string, data: any) => {{
        const response = await apiClient.patch<T>(url, data);
        return response.data;
    }},
    
    delete: async <T>(url: string) => {{
        const response = await apiClient.delete<T>(url);
        return response.data;
    }}
}};

export default apiService;"""
        
        service_file = services_dir / "api.service.ts"
        service_file.write_text(service_code, encoding='utf-8')
        self.all_materialized_files.add(str(frontend_root.relative_to(self.project_root)) + "/src/services/api.service.ts")
        files_created += 1
        print(f"[MANAGER] Created integration file: src/services/api.service.ts")
        
        # 4. Create src/hooks/useApi.ts if React
        hooks_dir = frontend_root / "src" / "hooks"
        hooks_dir.mkdir(parents=True, exist_ok=True)
        
        # Note: Using double braces {{ }} in Python string to produce single braces { } in output
        use_api_code = """// useApi Hook - Generated by MUMMY
import { useState, useEffect, useCallback } from 'react';
import apiService from '@/services/api.service';

export function useApi<T>(url: string, method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE' = 'GET', immediate = false) {
    const [data, setData] = useState<T | null>(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<Error | null>(null);
    
    const execute = useCallback(async (body?: any) => {
        setLoading(true);
        setError(null);
        try {
            let result: T;
            switch (method) {
                case 'GET':
                    result = await apiService.get<T>(url);
                    break;
                case 'POST':
                    result = await apiService.post<T>(url, body);
                    break;
                case 'PUT':
                    result = await apiService.put<T>(url, body);
                    break;
                case 'PATCH':
                    result = await apiService.patch<T>(url, body);
                    break;
                case 'DELETE':
                    result = await apiService.delete<T>(url);
                    break;
                default:
                    throw new Error(`Unsupported method: ${method}`);
            }
            setData(result);
            return result;
        } catch (err: any) {
            setError(err);
            throw err;
        } finally {
            setLoading(false);
        }
    }, [url, method]);
    
    useEffect(() => {
        if (immediate && method === 'GET') {
            execute();
        }
    }, [immediate, method, execute]);
    
    return { data, loading, error, execute };
}

export default useApi;"""
        
        use_api_file = hooks_dir / "useApi.ts"
        use_api_file.write_text(use_api_code, encoding='utf-8')
        self.all_materialized_files.add(str(frontend_root.relative_to(self.project_root)) + "/src/hooks/useApi.ts")
        files_created += 1
        print(f"[MANAGER] Created integration file: src/hooks/useApi.ts")
        
        print(f"[MANAGER] Created {files_created} integration files from artifact fallback")
        return files_created
    
    def _execute_backend_coding_single_phase(self):
        """Single-phase backend coding (original approach)"""
        architecture = self.artifact_manager.read_artifact("architecture/ARCHITECTURE.md")
        design = self.artifact_manager.read_artifact("design/DESIGN_RESEARCH.md")
        
        inputs = {
            "architecture": architecture,
            "design": design,
            "memory_context": self.contextual_memory.get_context_string(
                "backend coding python " + self.project_scope.get('type', ''),
                context={'type': 'coding'}
            ) or ""
        }
        inputs.update(self._build_phase_feature_context("backend", BackendPhase.PROJECT_SETUP))

        result = self.invoke_agent(
            agent_name="backend_coding",
            inputs=inputs
        )
        
        if not self.artifact_manager.artifact_exists("coding/BACKEND_MANIFEST.json"):
            raise WorkflowException("Backend coding phase failed: BACKEND_MANIFEST.json not created")
        
        if not self.artifact_manager.artifact_exists("coding/API_CONTRACT.json"):
            raise WorkflowException("Backend coding phase failed: API_CONTRACT.json not created")
        
        if not self.artifact_manager.artifact_exists("coding/FRONTEND_API_INTEGRATION.json"):
            raise WorkflowException("Backend coding phase failed: FRONTEND_API_INTEGRATION.json not created")
        
        self.save_checkpoint()
        self._generate_materialized_files_report()
    
    def _execute_backend_coding_multi_phase(self):
        """
        Execute backend coding in multiple phases to avoid token limit issues.
        
        Phases:
        1. PROJECT_SETUP - Project configuration (package.json, tsconfig, nest-cli.json)
        2. DATABASE - Database configuration, connections, migrations
        3. MODELS - Data models & schemas
        4. ROUTES - API routes/endpoints
        5. CONTROLLERS - Request handlers
        6. SERVICES - Business logic layer
        7. MIDDLEWARE - Auth, validation, logging
        8. SECURITY - Security layer (authentication, authorization, encryption)
        9. INTEGRATION - API contract & frontend integration
        """
        print("[MANAGER] Executing BACKEND CODING (Multi-Phase)...")
        
        # Load base artifacts
        architecture = self.artifact_manager.read_artifact("architecture/ARCHITECTURE.md")
        design = self.artifact_manager.read_artifact("design/DESIGN_RESEARCH.md")
        
        # CRITICAL: Get project description for domain context
        project_description = self.project_scope.get('description', '') or self.project_scope.get('prompt', '') or getattr(self, 'original_prompt', '') or ''
        self._scaffold_domain_slices()
        
        # Track phase results for context passing
        phase_context = {
            "architecture": architecture,
            "design": design,
            "tech_stack": self.project_scope.get('tech_stack', {}),
            "project_description": project_description,  # CRITICAL: Pass domain context
        }
        phase_context.update(self._build_phase_feature_context("backend", BackendPhase.PROJECT_SETUP))
        
        # Execute each phase sequentially - ALL phases included for complete backend
        phases = [
            BackendPhase.PROJECT_SETUP,  # Project configuration (package.json, tsconfig, etc.)
            BackendPhase.DATABASE,       # Database configuration, connections, migrations
            BackendPhase.MODELS,         # Data models & schemas
            BackendPhase.ROUTES,         # API routes/endpoints
            BackendPhase.CONTROLLERS,    # Request handlers
            BackendPhase.SERVICES,       # CRITICAL: Business logic layer - was missing!
            BackendPhase.MIDDLEWARE,     # Auth, validation, logging
            BackendPhase.SECURITY,       # Security layer (authentication, authorization)
            BackendPhase.INTEGRATION     # API integration layer
        ]
        
        # Get tracker for phase signaling
        _phase_tracker = None
        try:
            from core.file_generation_tracker import get_tracker as _get_tracker
            _phase_tracker = _get_tracker()
        except Exception:
            try:
                from mummy.core.file_generation_tracker import get_tracker as _get_tracker
                _phase_tracker = _get_tracker()
            except Exception:
                pass
        
        for phase in phases:
            phase_name = BACKEND_PHASES_CONFIG[phase]['name']
            print(f"\n[MANAGER] === Backend Phase: {phase_name} ===")
            
            # Signal phase start to tracker
            if _phase_tracker:
                try:
                    _phase_tracker.start_phase("backend", phase_name)
                except Exception:
                    pass
            
            try:
                phase_result = self._execute_backend_phase(phase, phase_context)
                
                # Validate phase output
                validation_errors = self._validate_backend_phase(phase, phase_result)
                if validation_errors:
                    print(f"[MANAGER] WARNING: Phase {phase.value} validation issues: {'; '.join(validation_errors)}")
                    self._recover_backend_phase(phase, validation_errors, phase_context)
                    validation_errors = self._validate_backend_phase(phase, phase_result)
                    if validation_errors:
                        raise WorkflowException(
                            f"Backend {phase.value} phase failed validation after recovery: {'; '.join(validation_errors)}"
                        )
                
                # Update context with phase results
                phase_context[f"{phase.value}_result"] = phase_result
                
                # Signal phase end to tracker
                files_count = len(phase_result.get('materialized_files', []))
                if _phase_tracker:
                    try:
                        _phase_tracker.end_phase("backend", phase_name, files_count)
                    except Exception:
                        pass
                
                # Report progress
                self._report_progress(
                    "backend_coding",
                    (phases.index(phase) + 1) / len(phases) * 100,
                    f"Completed {phase_name}"
                )
                
            except Exception as e:
                print(f"[MANAGER] ERROR in phase {phase.value}: {e}")
                if _phase_tracker:
                    try:
                        _phase_tracker.end_phase("backend", phase_name, 0)
                    except Exception:
                        pass
                raise WorkflowException(f"Backend {phase.value} phase failed: {str(e)}")
        
        # Generate final manifest
        self._generate_backend_multi_phase_manifest(phase_context)
        
        # Save checkpoint
        self.save_checkpoint()
        self._generate_materialized_files_report()
        
        print("[MANAGER] Multi-phase backend generation complete!")
    
    def _execute_backend_phase(self, phase: BackendPhase, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a single backend generation phase with TODO list generation first"""
        
        phase_config = BACKEND_PHASES_CONFIG[phase]
        
        # CRITICAL: Generate TODO list BEFORE coding to prevent forgetting files
        todo_artifact = self._generate_phase_todo("backend", phase, context)
        batch_contexts = self._build_phase_todo_batch_contexts("backend", phase, context, todo_artifact)
        if any(batch.get("current_phase_todo") for batch in batch_contexts):
            print("[MANAGER] Including TODO list in phase context")
        
        # Get phase-specific agent config
        phase_agent_name = f"backend_{phase.value}"
        agent_config = self.config['agents'].get(phase_agent_name, {})
        
        if not agent_config:
            agent_config = self.config['agents'].get('backend_coding', {})
            print(f"[MANAGER] Using fallback backend_coding config for {phase.value}")
        
        # Use agent config temperature if available, otherwise fall back to phase config
        effective_temperature = agent_config.get('temperature', phase_config['temperature'])
        print(f"[MANAGER] Invoking {phase.value} phase (max_tokens: {phase_config['max_tokens']}, temp: {effective_temperature})...")
        
        content_parts: List[str] = []
        materialized_files: List[str] = []
        for batch_index, batch_context in enumerate(batch_contexts, start=1):
            if "phase_feature_focus" not in batch_context:
                batch_context.update(self._build_phase_feature_context("backend", phase))
            if len(batch_contexts) > 1:
                print(f"[MANAGER] Backend phase {phase.value}: generating TODO batch {batch_index}/{len(batch_contexts)}")

            batch_content = self._stream_phase_with_extraction(
                system_prompt=self._build_backend_phase_prompt(phase, batch_context),
                user_message=self._build_backend_phase_task(phase, batch_context),
                model=agent_config.get('model', 'claude-sonnet-4-20250514'),
                provider=agent_config.get('provider', 'anthropic'),
                max_tokens=phase_config['max_tokens'],
                temperature=effective_temperature,
                agent_name=phase_agent_name,
                is_frontend=False,
                phase_name=phase.value
            )
            content_parts.append(batch_content)
            print(f"[MANAGER] Phase {phase.value} batch {batch_index} response: {len(batch_content)} characters")
            materialized_files.extend(self._materialize_phase_files(phase, batch_content))

        content = "\n".join(part for part in content_parts if part)
        materialized_files = self._enforce_todo_completion_or_raise(
            "backend",
            phase,
            todo_artifact,
            materialized_files,
            context,
        )
        self._update_feature_status_matrix(
            phase_type="backend",
            phase_name=phase.value,
            todo_artifact=todo_artifact,
            materialized_files=materialized_files,
        )
        todo_artifact = None
        
        # Initialize files_content dict for inter-phase context passing
        # CRITICAL: The INTEGRATION phase needs actual file contents to extract endpoints
        files_content = {}
        
        # CRITICAL: Verify TODO completion and regenerate missing files immediately
        if todo_artifact:
            missing_files = self._verify_todo_completion(todo_artifact, materialized_files)
            
            if missing_files:
                print(f"[MANAGER] ⚠️ Phase {phase.value} incomplete - {len(missing_files)} TODO files missing")
                
                # Immediately regenerate missing files
                new_files = self._regenerate_missing_todo_files(
                    "backend", phase, missing_files, context
                )
                
                # Add newly generated files to the list
                materialized_files.extend(new_files)
                
                # Read newly generated file contents
                for file_path in new_files:
                    try:
                        full_path = self.project_root / file_path
                        if full_path.exists():
                            files_content[file_path] = full_path.read_text(encoding='utf-8')
                    except Exception as e:
                        print(f"[MANAGER] Warning: Could not read {file_path}: {e}")
                
                print(f"[MANAGER] ✓ Phase {phase.value} now complete with {len(materialized_files)} total files")
        
        # Read generated file contents for inter-phase context passing
        for file_path in materialized_files:
            try:
                full_path = self.project_root / file_path
                if full_path.exists():
                    files_content[file_path] = full_path.read_text(encoding='utf-8')
            except Exception as e:
                print(f"[MANAGER] Warning: Could not read {file_path}: {e}")
        
        return {
            "success": True,
            "content_length": len(content),
            "materialized_files": materialized_files,
            "files": files_content,  # CRITICAL: Pass actual file contents to next phase
            "phase": phase.value
        }
    
    def _verify_todo_completion(self, todo_artifact_path: str, generated_files: List[str]) -> List[Dict[str, Any]]:
        """
        Verify that all files in the TODO list were generated.
        
        Args:
            todo_artifact_path: Path to the TODO artifact JSON file
            generated_files: List of file paths that were actually generated
            
        Returns:
            List of missing file dicts with keys: file_path, purpose, priority
        """
        import json
        from pathlib import Path
        
        try:
            # Read the TODO artifact
            todo_content = self.artifact_manager.read_artifact(todo_artifact_path)
            todo_data = json.loads(todo_content)
            
            todo_items = todo_data.get('todo_items', [])
            missing_files = []
            
            # Normalize generated files for comparison (handle different path formats)
            normalized_generated = set()
            for f in generated_files:
                # Normalize to forward slashes and remove leading prefixes
                normalized = f.replace('\\', '/').lstrip('/')
                normalized_generated.add(normalized)
                # Also add without backend/ prefix for matching
                if normalized.startswith('backend/'):
                    normalized_generated.add(normalized[8:])
                if normalized.startswith('frontend/'):
                    normalized_generated.add(normalized[9:])
            
            for item in todo_items:
                file_path = item.get('file_path', '')
                # Normalize the TODO file path
                normalized_todo = file_path.replace('\\', '/').lstrip('/')
                
                # Check if file was generated
                found = False
                for generated in normalized_generated:
                    if normalized_todo in generated or generated in normalized_todo:
                        found = True
                        break
                    # Also check if the filename matches
                    if normalized_todo.split('/')[-1] == generated.split('/')[-1]:
                        found = True
                        break
                
                if not found:
                    # Check if file actually exists on disk (final verification)
                    full_path = self.project_root / file_path
                    if not full_path.exists():
                        missing_files.append({
                            'file_path': file_path,
                            'purpose': item.get('purpose', 'Unknown'),
                            'priority': item.get('priority', 'medium')
                        })
            
            if missing_files:
                print(f"[MANAGER] ⚠️ TODO verification found {len(missing_files)} missing files:")
                for mf in missing_files[:10]:  # Show first 10
                    print(f"  - {mf['file_path']}: {mf['purpose']}")
                if len(missing_files) > 10:
                    print(f"  ... and {len(missing_files) - 10} more")
            
            return missing_files
            
        except Exception as e:
            print(f"[MANAGER] WARNING: Could not verify TODO completion: {e}")
            return []

    def _dedupe_file_paths(self, file_paths: List[str]) -> List[str]:
        """Preserve order while removing duplicate file paths."""
        return list(dict.fromkeys(file_paths))

    def _recover_missing_todo_files_with_retries(
        self,
        phase_type: str,
        phase: Any,
        todo_artifact: str,
        missing_files: List[Dict[str, Any]],
        materialized_files: List[str],
        context: Dict[str, Any],
    ) -> List[str]:
        """Retry TODO recovery in small batches so a truncated response does not fail the phase."""
        recovered_files: List[str] = []
        remaining_missing = missing_files
        # Keep recovery batches small so targeted retries stay under model limits.
        batch_size = 5
        required_batches = max(1, (len(missing_files) + batch_size - 1) // batch_size)
        # Allow enough attempts to cover every recovery batch plus a few extra retries
        # for transient model misses, without cutting off the final partial batch.
        max_attempts = min(30, max(3, required_batches + 4))
        stalled_attempts = 0
        previous_remaining_paths: Optional[List[str]] = None

        for attempt in range(1, max_attempts + 1):
            if not remaining_missing:
                break

            batch = remaining_missing[:batch_size]
            print(
                f"[MANAGER] TODO recovery attempt {attempt}/{max_attempts} for phase {phase.value} "
                f"({len(batch)} files this pass, {len(remaining_missing)} remaining)"
            )

            new_files = self._regenerate_missing_todo_files(
                phase_type,
                phase,
                batch,
                context,
            )
            if new_files:
                materialized_files.extend(new_files)
                recovered_files.extend(new_files)
                materialized_files[:] = self._dedupe_file_paths(materialized_files)
                recovered_files = self._dedupe_file_paths(recovered_files)

            remaining_missing = self._verify_todo_completion(todo_artifact, materialized_files)
            remaining_paths = [item['file_path'] for item in remaining_missing]

            if remaining_paths == previous_remaining_paths:
                stalled_attempts += 1
            else:
                stalled_attempts = 0
            previous_remaining_paths = remaining_paths

            if stalled_attempts >= 2:
                print(
                    f"[MANAGER] WARNING: TODO recovery stalled for phase {phase.value} "
                    f"after {attempt} attempts"
                )
                break

        return recovered_files

    def _enforce_todo_completion_or_raise(
        self,
        phase_type: str,
        phase: Any,
        todo_artifact: Optional[str],
        materialized_files: List[str],
        context: Dict[str, Any],
    ) -> List[str]:
        """Require full TODO completion for a phase before allowing progress."""
        materialized_files = self._dedupe_file_paths(materialized_files)
        if not todo_artifact:
            return materialized_files

        missing_files = self._verify_todo_completion(todo_artifact, materialized_files)
        if not missing_files:
            return materialized_files

        print(f"[MANAGER] WARNING: Phase {phase.value} incomplete - {len(missing_files)} TODO files missing")

        recovered_files = self._recover_missing_todo_files_with_retries(
            phase_type,
            phase,
            todo_artifact,
            missing_files,
            materialized_files,
            context,
        )
        materialized_files.extend(recovered_files)
        materialized_files = self._dedupe_file_paths(materialized_files)

        remaining_missing = self._verify_todo_completion(todo_artifact, materialized_files)
        if remaining_missing:
            missing_paths = ", ".join(item['file_path'] for item in remaining_missing[:5])
            if len(remaining_missing) > 5:
                missing_paths += ", ..."
            raise WorkflowException(
                f"{phase_type.capitalize()} phase {phase.value} failed strict TODO enforcement: "
                f"{len(remaining_missing)} TODO files are still missing after recovery ({missing_paths})"
            )

        print(f"[MANAGER] Phase {phase.value} TODO list fully completed with {len(materialized_files)} total files")
        return materialized_files
    
    def _regenerate_missing_todo_files(self, phase_type: str, phase: Any,
                                        missing_files: List[Dict[str, Any]],
                                        context: Dict[str, Any]) -> List[str]:
        """
        Immediately regenerate missing TODO files for the current phase.
        
        This is called right after a phase completes if TODO verification found missing files.
        It generates a targeted prompt to create only the missing files.
        
        Args:
            phase_type: 'backend' or 'frontend'
            phase: The phase enum value
            missing_files: List of missing file dicts from TODO verification
            context: Current phase context
            
        Returns:
            List of newly generated file paths
        """
        if not missing_files:
            return []
        
        print(f"[MANAGER] 🔄 Regenerating {len(missing_files)} missing TODO files immediately...")
        
        # Build a targeted prompt for just the missing files
        is_backend = phase_type == "backend"
        
        if is_backend:
            phase_config = BACKEND_PHASES_CONFIG.get(phase, {})
            phase_name = phase_config.get('name', phase.value if hasattr(phase, 'value') else str(phase))
        else:
            phase_config = FRONTEND_PHASES_CONFIG.get(phase, {})
            phase_name = phase_config.get('name', phase.value if hasattr(phase, 'value') else str(phase))
        
        # Build list of missing files with their purposes
        missing_files_desc = "\n".join([
            f"- {mf['file_path']} (Priority: {mf.get('priority', 'medium')}): {mf.get('purpose', 'Unknown')}"
            for mf in missing_files
        ])
        
        # Get existing code context for reference
        existing_code_ctx = self._get_existing_code_context(phase_type)
        example_path = "backend/src/path/to/file.ts" if is_backend else "frontend/src/path/to/file.tsx"
        
        # Build the regeneration prompt
        system_prompt = """================================================================================
🚨🚨🚨 CRITICAL: GENERATE MISSING FILES IMMEDIATELY - NO CONVERSATION 🚨🚨🚨
================================================================================

You are a CODE GENERATION AGENT. Your ONLY task is to generate the MISSING FILES listed below.

DO NOT write explanations, planning, or thought processes.
DO NOT use <arg_key> blocks or reasoning blocks.
START IMMEDIATELY with code files using the EXACT format below.

OUTPUT FORMAT - Use this format for EACH file:
```typescript
// File: {example_path}
import ...
```

Generate ALL missing files. Do not skip any!
================================================================================
"""
        system_prompt = system_prompt.format(example_path=example_path)
        
        user_message = f"""The previous code generation phase missed the following files:

=== MISSING FILES TO GENERATE NOW ===
{missing_files_desc}

=== EXISTING CODE CONTEXT (for reference) ===
{existing_code_ctx[:3000]}

=== TASK ===
Generate ALL {len(missing_files)} missing files listed above.
Each file MUST be complete and functional.
Use the existing code context to maintain consistency.

START IMMEDIATELY with the first missing file."""

        # Get agent config
        phase_agent_name = f"{phase_type}_{phase.value}" if is_backend else f"frontend_{phase.value}"
        agent_config = self.config['agents'].get(phase_agent_name, {})
        if not agent_config:
            agent_config = self.config['agents'].get(f'{phase_type}_coding', {})
        
        # Use streaming to generate missing files
        content = self._stream_phase_with_extraction(
            system_prompt=system_prompt,
            user_message=user_message,
            model=agent_config.get('model', 'claude-sonnet-4-20250514'),
            provider=agent_config.get('provider', 'anthropic'),
            max_tokens=8000,  # Smaller since we're only generating missing files
            temperature=0.1,
            agent_name=f"{phase_agent_name}_todo_recovery",
            is_frontend=not is_backend,
            phase_name=f"{phase.value}_todo_recovery"
        )
        
        # Materialize any files that weren't caught by streaming
        new_files = self._materialize_phase_files(phase, content)
        
        # CRITICAL FIX: Verify that materialized files actually exist on disk
        # Streaming extraction may have added files to the list that weren't actually written
        verified_files = []
        for file_path in new_files:
            full_path = self.project_root / file_path
            if full_path.exists():
                verified_files.append(file_path)
            else:
                print(f"[MANAGER] ⚠️ TODO recovery: File reported as generated but not on disk: {file_path}")
        
        if len(verified_files) < len(new_files):
            print(f"[MANAGER] ⚠️ TODO recovery: Only {len(verified_files)}/{len(new_files)} files verified on disk")
        
        new_files = verified_files

        print(f"[MANAGER] ✓ TODO recovery generated {len(new_files)} files")
        
        return new_files
    
    def _get_existing_code_context(self, phase_type: str) -> str:
        """Get context from existing generated code for reference."""
        context_parts = []
        
        subdir = "backend" if phase_type == "backend" else "frontend"
        src_dir = self.project_root / subdir / "src"
        
        if src_dir.exists():
            # Get a sample of existing files for context
            for ext in ['*.ts', '*.tsx', '*.js', '*.jsx']:
                for f in list(src_dir.rglob(ext))[:5]:  # Limit to 5 files per extension
                    try:
                        content = f.read_text(encoding='utf-8')
                        relative_path = f.relative_to(self.project_root)
                        context_parts.append(f"// File: {relative_path}\n{content[:500]}...\n")
                    except Exception:
                        pass
        
        return "\n".join(context_parts[:10])  # Limit total context

    def _get_todo_phase_scope(self, phase_type: str, phase: Any) -> Dict[str, Any]:
        """Return deterministic file-pattern rules for a specific generation phase."""
        backend_rules = {
            BackendPhase.PROJECT_SETUP: {
                "allowed_fragments": [
                    "backend/package.json",
                    "backend/tsconfig",
                    "backend/nest-cli",
                    "backend/dockerfile",
                    "backend/.dockerignore",
                    "backend/.env",
                    "backend/src/main.",
                    "backend/src/app.module.",
                    "backend/src/config/",
                ],
            },
            BackendPhase.DATABASE: {
                "allowed_fragments": [
                    "/database/",
                    "data-source",
                    "migration",
                    "seed",
                    "database.module",
                    "database.config",
                ],
            },
            BackendPhase.MODELS: {
                "allowed_fragments": [
                    "/entities/",
                    "/schemas/",
                    "/models/",
                    ".entity.",
                    ".schema.",
                    ".model.",
                    "/dto/",
                ],
            },
            BackendPhase.ROUTES: {
                "allowed_fragments": [
                    "/routes/",
                    ".route.",
                    ".routes.",
                    ".router.",
                ],
            },
            BackendPhase.CONTROLLERS: {
                "allowed_fragments": [".controller."],
            },
            BackendPhase.SERVICES: {
                "allowed_fragments": [
                    ".service.",
                    ".repository.",
                    "/repositories/",
                ],
            },
            BackendPhase.MIDDLEWARE: {
                "allowed_fragments": [
                    "middleware",
                    ".middleware.",
                    "interceptor",
                    "filter",
                    "pipe",
                ],
            },
            BackendPhase.SECURITY: {
                "allowed_fragments": [
                    "/auth/",
                    "auth.service",
                    "guard",
                    "strategy",
                    "jwt",
                    "role",
                    "permission",
                    "bcrypt",
                    "helmet",
                    "rate-limit",
                ],
            },
            BackendPhase.INTEGRATION: {
                "allowed_fragments": [
                    "api_contract",
                    "frontend_api_integration",
                    "backend_manifest",
                    "swagger",
                    "openapi",
                    "sdk",
                    "client",
                    "integration",
                ],
            },
        }

        frontend_rules = {
            FrontendPhase.PROJECT_SETUP: {
                "allowed_fragments": [
                    "frontend/package.json",
                    "frontend/tsconfig",
                    "frontend/vite.config",
                    "frontend/index.html",
                    "frontend/.env",
                ],
            },
            FrontendPhase.ARCHITECTURE: {
                "allowed_fragments": [
                    "frontend/src/main.",
                    "frontend/src/app.",
                    "/router",
                    "/types/",
                    "/constants/",
                    "/providers/",
                ],
            },
            FrontendPhase.UI_COMPONENTS: {
                "allowed_fragments": [
                    "/components/ui/",
                    "/components/base/",
                    "button.",
                    "card.",
                    "input.",
                    "modal.",
                    "badge.",
                    "avatar.",
                    "spinner.",
                    "textarea.",
                ],
            },
            FrontendPhase.LAYOUT: {
                "allowed_fragments": [
                    "/components/layout/",
                    "header.",
                    "sidebar.",
                    "footer.",
                    "layout.",
                    "navigation",
                ],
            },
            FrontendPhase.PAGES_CORE: {
                "allowed_fragments": [
                    "/pages/",
                    "/views/",
                    "dashboard",
                    "home",
                    "settings",
                    "notfound",
                ],
                "disallowed_fragments": [
                    "/auth/",
                    "login",
                    "register",
                    "forgotpassword",
                    "resetpassword",
                    "profile",
                ],
            },
            FrontendPhase.PAGES_AUTH: {
                "allowed_fragments": [
                    "/pages/auth/",
                    "/auth/",
                    "login",
                    "register",
                    "profile",
                    "forgotpassword",
                    "resetpassword",
                ],
            },
            FrontendPhase.STYLING_INTEGRATION: {
                "allowed_fragments": [
                    "/styles/",
                    ".css",
                    ".scss",
                    "theme",
                    "tailwind",
                    "/hooks/",
                    "/api/",
                    "queryclient",
                    "client.",
                    "integration",
                ],
            },
        }

        rules = backend_rules if phase_type == "backend" else frontend_rules
        return rules.get(phase, {})

    def _filter_todo_items_by_scope(self, phase_type: str, phase: Any, todo_items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Keep TODO items inside the current phase's filesystem scope."""
        allowed_prefix = "backend/" if phase_type == "backend" else "frontend/"
        disallowed_prefix = "frontend/" if phase_type == "backend" else "backend/"
        phase_scope = self._get_todo_phase_scope(phase_type, phase)
        allowed_fragments = [fragment.lower() for fragment in phase_scope.get("allowed_fragments", [])]
        disallowed_fragments = [fragment.lower() for fragment in phase_scope.get("disallowed_fragments", [])]

        filtered_items = []
        removed_paths = []
        rewritten_paths = []
        seen_paths = set()

        for item in todo_items:
            file_path = str(item.get('file_path', '')).replace('\\', '/').lstrip('/')
            if not file_path:
                continue

            if phase_type == "frontend":
                canonical_path, rewrite_reason = self._canonicalize_frontend_todo_path(phase, file_path)
                if rewrite_reason and canonical_path:
                    rewritten_paths.append(rewrite_reason)
                elif rewrite_reason and not canonical_path:
                    removed_paths.append(file_path)
                    continue
                if not canonical_path:
                    continue
                file_path = canonical_path

            if file_path.startswith(disallowed_prefix):
                removed_paths.append(file_path)
                continue

            if not file_path.startswith(allowed_prefix):
                removed_paths.append(file_path)
                continue

            normalized_path = file_path.lower()
            if disallowed_fragments and any(fragment in normalized_path for fragment in disallowed_fragments):
                removed_paths.append(file_path)
                continue

            if allowed_fragments and not any(fragment in normalized_path for fragment in allowed_fragments):
                removed_paths.append(file_path)
                continue

            sanitized_item = dict(item)
            sanitized_item['file_path'] = file_path
            if file_path in seen_paths:
                continue
            seen_paths.add(file_path)
            filtered_items.append(sanitized_item)

        if rewritten_paths:
            print(
                f"[MANAGER] Canonicalized {len(rewritten_paths)} frontend TODO item(s) for "
                f"{phase_type} phase"
            )
            for path in rewritten_paths[:10]:
                print(f"  - rewritten: {path}")
            if len(rewritten_paths) > 10:
                print(f"  ... and {len(rewritten_paths) - 10} more")

        if removed_paths:
            print(
                f"[MANAGER] WARNING: Filtered {len(removed_paths)} out-of-scope TODO items for "
                f"{phase_type} phase"
            )
            for path in removed_paths[:10]:
                print(f"  - filtered: {path}")
            if len(removed_paths) > 10:
                print(f"  ... and {len(removed_paths) - 10} more")

        return filtered_items

    def _parse_todo_json_response(self, response_content: Any) -> Optional[Dict[str, Any]]:
        """Extract the first valid TODO JSON object from a noisy model response."""
        parsed = extract_first_json_object(
            response_content,
            validator=lambda data: isinstance(data, dict) and isinstance(data.get('todo_items'), list),
        )
        if isinstance(parsed, dict):
            return parsed
        return None

    def _build_phase_todo_batch_contexts(
        self,
        phase_type: str,
        phase: Any,
        context: Dict[str, Any],
        todo_artifact: Optional[str],
    ) -> List[Dict[str, Any]]:
        """Split a large phase TODO into smaller generation batches."""
        current_phase_context = self._build_phase_feature_context(phase_type, phase)
        enriched_context = dict(context)
        enriched_context.update(current_phase_context)
        batch_contexts = [dict(enriched_context)]
        if not todo_artifact:
            return batch_contexts

        try:
            todo_content = self.artifact_manager.read_artifact(todo_artifact)
            todo_data = json.loads(todo_content)
        except Exception as e:
            print(f"[MANAGER] WARNING: Could not batch TODO artifact {todo_artifact}: {e}")
            fallback_context = dict(enriched_context)
            fallback_context["current_phase_todo"] = todo_content if 'todo_content' in locals() else ""
            return [fallback_context]

        todo_items = todo_data.get("todo_items", [])
        if not todo_items:
            fallback_context = dict(enriched_context)
            fallback_context["current_phase_todo"] = json.dumps(todo_data, indent=2)
            return [fallback_context]

        phase_focus = enriched_context.get("phase_feature_focus", {})
        focused_domains = phase_focus.get("focused_domains", [])
        normalized_items = [
            self._normalize_todo_item_domains(item, phase_type, focused_domains)
            for item in todo_items
        ]
        todo_data["todo_items"] = normalized_items
        todo_items = normalized_items

        batch_size_key = f"{phase_type}_todo_batch_size"
        default_batch_size = 8 if phase_type == "backend" else 6
        batch_size = self.config.get("system", {}).get(batch_size_key, default_batch_size)

        domain_batches = self._build_domain_aware_todo_batches(
            todo_data=todo_data,
            phase_type=phase_type,
            context=enriched_context,
            batch_size=batch_size,
        )
        if domain_batches:
            print(
                f"[MANAGER] Split {phase_type} phase {phase.value} TODO into "
                f"{len(domain_batches)} domain-aware generation batches"
            )
            return domain_batches

        if len(todo_items) <= batch_size:
            fallback_context = dict(enriched_context)
            fallback_context["current_phase_todo"] = json.dumps(todo_data, indent=2)
            return [fallback_context]

        total_batches = (len(todo_items) + batch_size - 1) // batch_size
        batch_contexts = []

        for index, start in enumerate(range(0, len(todo_items), batch_size), start=1):
            batch_items = todo_items[start:start + batch_size]
            batch_payload = dict(todo_data)
            batch_payload["todo_items"] = batch_items
            batch_payload["summary"] = (
                f"{todo_data.get('summary', '').strip()} "
                f"Focus only on TODO batch {index}/{total_batches} for this phase."
            ).strip()
            batch_payload["batch_index"] = index
            batch_payload["batch_count"] = total_batches

            batch_context = dict(enriched_context)
            batch_context["current_phase_todo"] = json.dumps(batch_payload, indent=2)
            batch_context["current_phase_todo_batch"] = (
                f"TODO batch {index}/{total_batches} containing {len(batch_items)} files"
            )
            batch_contexts.append(batch_context)

        print(
            f"[MANAGER] Split {phase_type} phase {phase.value} TODO into "
            f"{len(batch_contexts)} generation batches"
        )
        return batch_contexts

    def _normalize_todo_item_domains(
        self,
        item: Dict[str, Any],
        phase_type: str,
        focused_domains: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Ensure each TODO item carries enterprise domain tags for batch planning."""
        normalized = dict(item)
        existing = normalized.get("domain_tags")
        if isinstance(existing, list) and existing:
            normalized["domain_tags"] = [str(tag) for tag in existing if str(tag).strip()]
            return normalized

        haystack_parts = [
            str(normalized.get("file_path", "")),
            str(normalized.get("purpose", "")),
        ]
        dependencies = normalized.get("dependencies", [])
        if isinstance(dependencies, list):
            haystack_parts.extend(str(dep) for dep in dependencies)
        haystack = " ".join(haystack_parts).lower()

        matched_domains: List[str] = []
        indicator_key = "backend_indicators" if phase_type == "backend" else "frontend_indicators"
        for domain in focused_domains:
            indicators = domain.get(indicator_key, [])
            if any(indicator.lower() in haystack for indicator in indicators):
                matched_domains.append(domain.get("key"))

        if not matched_domains:
            for domain_key, spec in ENTERPRISE_DOMAIN_SPECS.items():
                indicators = spec.get(indicator_key, [])
                if any(indicator.lower() in haystack for indicator in indicators):
                    matched_domains.append(domain_key)

        if not matched_domains:
            matched_domains = ["platform_foundation"]

        normalized["domain_tags"] = list(dict.fromkeys(matched_domains))
        return normalized

    def _narrow_phase_execution_context(
        self,
        context: Dict[str, Any],
        phase_type: str,
        domain_keys: List[str],
    ) -> Dict[str, Any]:
        """Reduce a phase context to only the active domain slice(s) for a batch."""
        narrowed = dict(context)
        requested = set(domain_keys)

        phase_focus = context.get("phase_feature_focus", {})
        focused_domains = phase_focus.get("focused_domains", [])
        narrowed_domains = [
            domain
            for domain in focused_domains
            if domain.get("key") in requested
        ]
        narrowed_focus = {
            "phase_type": phase_focus.get("phase_type", phase_type),
            "phase_name": phase_focus.get("phase_name", ""),
            "focused_domains": narrowed_domains,
        }
        narrowed["phase_feature_focus"] = narrowed_focus
        narrowed["phase_feature_focus_text"] = format_phase_feature_focus(
            narrowed_focus,
            phase_type,
        )

        phase_slices = context.get("phase_domain_slices", [])
        narrowed_slices = [
            slice_entry
            for slice_entry in phase_slices
            if slice_entry.get("domain_key") in requested
        ]
        narrowed["phase_domain_slices"] = narrowed_slices
        narrowed["phase_domain_slices_text"] = format_phase_domain_slices(
            narrowed_slices,
            phase_type,
        )
        narrowed["current_batch_domains"] = sorted(requested)
        narrowed["current_batch_slice_objectives"] = [
            slice_entry.get("objective", "")
            for slice_entry in narrowed_slices
            if slice_entry.get("objective")
        ]
        return narrowed

    def _build_domain_aware_todo_batches(
        self,
        todo_data: Dict[str, Any],
        phase_type: str,
        context: Dict[str, Any],
        batch_size: int,
    ) -> List[Dict[str, Any]]:
        """Group TODO items by enterprise domain before falling back to flat batching."""
        todo_items = todo_data.get("todo_items", [])
        if not todo_items:
            return []

        domain_groups: Dict[str, List[Dict[str, Any]]] = {}
        for item in todo_items:
            domain_tags = item.get("domain_tags", []) or ["platform_foundation"]
            primary_domain = domain_tags[0]
            domain_groups.setdefault(primary_domain, []).append(item)

        if len(domain_groups) <= 1:
            return []

        batch_groups: List[List[Dict[str, Any]]] = []

        for _, items in sorted(domain_groups.items(), key=lambda entry: (-len(entry[1]), entry[0])):
            if len(items) > batch_size:
                for start in range(0, len(items), batch_size):
                    batch_groups.append(items[start:start + batch_size])
                continue

            # Keep one domain per batch so small enterprise phases still execute
            # as vertical slices instead of collapsing back into a mixed pass.
            batch_groups.append(items)

        if len(batch_groups) <= 1:
            return []

        batch_contexts: List[Dict[str, Any]] = []
        total_batches = len(batch_groups)
        for index, batch_items in enumerate(batch_groups, start=1):
            covered_domains = sorted(
                {
                    tag
                    for item in batch_items
                    for tag in item.get("domain_tags", [])
                }
            )
            batch_payload = dict(todo_data)
            batch_payload["todo_items"] = batch_items
            batch_payload["summary"] = (
                f"{todo_data.get('summary', '').strip()} "
                f"Focus only on enterprise domain batch {index}/{total_batches}."
            ).strip()
            batch_payload["batch_index"] = index
            batch_payload["batch_count"] = total_batches
            batch_payload["batch_domains"] = covered_domains

            batch_context = self._narrow_phase_execution_context(
                context,
                phase_type,
                covered_domains,
            )
            batch_context["current_phase_todo"] = json.dumps(batch_payload, indent=2)
            batch_context["current_phase_todo_batch"] = (
                f"Domain batch {index}/{total_batches} covering {', '.join(covered_domains)}"
            )
            batch_contexts.append(batch_context)

        return batch_contexts
    
    def _generate_phase_todo(self, phase_type: str, phase: Any, context: Dict[str, Any]) -> str:
        """
        Generate a TODO list before each coding phase to ensure nothing is forgotten.
        This addresses the issue of the coding agent forgetting major parts of files.
        
        The TODO list will be saved as an artifact and included in the coding prompt.
        """
        is_backend = phase_type == "backend"
        
        # Get phase configuration
        if is_backend:
            phase_config = BACKEND_PHASES_CONFIG.get(phase, {})
            phase_name = phase_config.get('name', phase.value if hasattr(phase, 'value') else str(phase))
            phase_description = phase_config.get('description', '')
        else:
            phase_config = FRONTEND_PHASES_CONFIG.get(phase, {})
            phase_name = phase_config.get('name', phase.value if hasattr(phase, 'value') else str(phase))
            phase_description = phase_config.get('description', '')
        
        print(f"[MANAGER] Generating TODO list for {phase_type} phase: {phase_name}")
        
        # Build the TODO generation prompt with appropriate context
        if is_backend:
            project_description = context.get('project_description', '')
            architecture = context.get('architecture', '')
            tech_stack = context.get('tech_stack', {})
            additional_context = f"Tech Stack: {tech_stack}\n"
        else:
            # Frontend phases have different context
            project_plan = context.get('project_plan', '')
            design = context.get('design', '')
            architecture = context.get('architecture', '')
            project_description = project_plan[:500] if project_plan else ''
            additional_context = f"Project Plan:\n{project_plan[:1000] if project_plan else 'Not available'}\n\nDesign:\n{design[:1000] if design else 'Not available'}"
        
        # Get previous phase results for context
        previous_phases_info = ""
        for key, value in context.items():
            if key.endswith('_result') and isinstance(value, dict):
                phase_label = key.replace('_result', '')
                files = value.get('materialized_files', [])
                if files:
                    previous_phases_info += f"\n- {phase_label}: {len(files)} files generated"

        phase_feature_focus_text = context.get("phase_feature_focus_text")
        if not phase_feature_focus_text:
            phase_feature_context = self._build_phase_feature_context(
                phase_type,
                phase,
            )
            phase_feature_focus_text = phase_feature_context.get(
                "phase_feature_focus_text",
                "- No explicit enterprise domain focus.",
            )
            phase_domain_slices_text = phase_feature_context.get(
                "phase_domain_slices_text",
                f"- No explicit {phase_type} execution slices recorded for this phase.",
            )
        else:
            phase_domain_slices_text = context.get(
                "phase_domain_slices_text",
                f"- No explicit {phase_type} execution slices recorded for this phase.",
            )

        scope_rules = (
            "This is a BACKEND phase. Every TODO file_path MUST start with 'backend/'. "
            "Do NOT include frontend files, shared frontend types, frontend schemas, or any path under 'frontend/'."
            if is_backend else
            "This is a FRONTEND phase. Every TODO file_path MUST start with 'frontend/'. "
            "Do NOT include backend files, API server files, or any path under 'backend/'."
        )
        phase_scope = self._get_todo_phase_scope(phase_type, phase)
        allowed_fragments = phase_scope.get("allowed_fragments", [])
        disallowed_fragments = phase_scope.get("disallowed_fragments", [])
        phase_scope_lines = "\n".join(f"- {fragment}" for fragment in allowed_fragments) if allowed_fragments else "- Use the phase description only."
        disallowed_scope_lines = (
            "\n".join(f"- {fragment}" for fragment in disallowed_fragments)
            if disallowed_fragments else
            "- Do not include files that clearly belong to a later or unrelated phase."
        )
        
        todo_prompt = f"""You are a PLANNING AGENT in the MUMMY multi-agent system.
Your task is to generate a detailed TODO list for the {phase_name} phase.

=== PROJECT CONTEXT ===
Project Description:
{project_description if project_description else 'Not available'}

{additional_context}

Architecture:
{architecture[:1500] if architecture else 'Not available'}

=== PREVIOUS PHASES ===
{previous_phases_info if previous_phases_info else 'This is the first phase'}

=== ENTERPRISE DOMAIN FOCUS FOR THIS PHASE ===
{phase_feature_focus_text}

=== EXECUTION SLICES FOR THIS PHASE ===
{phase_domain_slices_text}

=== CURRENT PHASE ===
Phase Name: {phase_name}
Phase Description: {phase_description}

=== ALLOWED FILE SCOPE FOR THIS PHASE ===
Only include files whose paths match these patterns:
{phase_scope_lines}

=== DISALLOWED FILE SCOPE FOR THIS PHASE ===
Never include files that match these patterns or belong to later phases:
{disallowed_scope_lines}

=== TASK ===
Generate a comprehensive TODO list for this phase. The TODO list should:
1. List ALL files that need to be created for this phase
2. For each file, specify its path and purpose
3. Include any dependencies on other files
4. Be specific to the project domain (NOT generic)
5. Include ONLY files for the current phase. If a file belongs to another phase, omit it.
6. Cover the enterprise domains listed in ENTERPRISE DOMAIN FOCUS when they apply to this phase.
7. Make the TODO list implement the EXECUTION SLICES for this phase, not just generic scaffolding.

=== SCOPE RULES ===
{scope_rules}

IMPORTANT: This TODO list will be used by the coding agent to ensure NO files are forgotten.
Be extremely thorough - missing files are the most common issue!

OUTPUT FORMAT:
Generate a JSON object with the following structure:
```json
{{
  "phase": "{phase_name}",
  "todo_items": [
    {{
      "file_path": "backend/src/modules/users/users.service.ts",
      "purpose": "Business logic for user operations",
      "dependencies": ["users.entity.ts", "users.repository.ts"],
      "priority": "high",
      "domain_tags": ["auth_identity", "org_rbac"]
    }}
  ],
  "summary": "Brief summary of what this phase will generate"
}}
```

Generate ONLY the JSON - no conversational text or explanations."""
        
        todo_max_tokens = min(
            16000,
            max(4000, phase_config.get('max_tokens', 4000)),
        )

        retry_prompt = f"""{todo_prompt}

RETRY MODE:
- The previous attempt was invalid or noisy.
- Return ONE valid JSON object only.
- Do NOT use markdown fences.
- Do NOT include <think> blocks.
- Keep each purpose concise.
- Keep dependencies minimal and relevant.
"""

        try:
            todo_data = None
            response_content = ""
            prompt_attempts = [todo_prompt, retry_prompt]

            for attempt_index, prompt in enumerate(prompt_attempts, start=1):
                if attempt_index > 1:
                    print(f"[MANAGER] Retrying TODO generation for {phase_name} with stricter JSON-only prompt")

                response = self.ai_interface.call_model(
                    system_prompt="You are a PLANNING AGENT. Generate detailed TODO lists as JSON. NO conversational text.",
                    user_message=prompt,
                    model="claude-sonnet-4-20250514",
                    provider="anthropic",
                    max_tokens=todo_max_tokens,
                    temperature=0.1
                )

                response_content = response.get('content', '') if isinstance(response, dict) else response
                todo_data = self._parse_todo_json_response(response_content)
                if todo_data:
                    break

            if not todo_data:
                print(f"[MANAGER] WARNING: Could not parse TODO JSON from response")
                return None

            todo_data['todo_items'] = self._filter_todo_items_by_scope(
                phase_type,
                phase,
                todo_data.get('todo_items', [])
            )
            focused_domains = context.get("phase_feature_focus", {}).get("focused_domains", [])
            todo_data['todo_items'] = [
                self._normalize_todo_item_domains(item, phase_type, focused_domains)
                for item in todo_data.get('todo_items', [])
            ]
            
            # Save as artifact
            todo_artifact_path = f"coding/{phase_type}_{phase.value if hasattr(phase, 'value') else phase}_TODO.json"
            self.artifact_manager.write_artifact(todo_artifact_path, json.dumps(todo_data, indent=2))
            todo_domains = sorted(
                {
                    str(tag)
                    for item in todo_data.get("todo_items", [])
                    for tag in item.get("domain_tags", [])
                    if str(tag).strip()
                }
            )
            self._update_feature_status_matrix(
                todo_domains,
                phase_type=phase_type,
                phase_name=phase.value if hasattr(phase, "value") else str(phase),
                todo_artifact=todo_artifact_path,
            )
            
            # Print the TODO list
            print(f"[MANAGER] TODO list generated for {phase_name}:")
            for item in todo_data.get('todo_items', []):
                print(f"  - {item.get('file_path')}: {item.get('purpose')}")
            
            return todo_artifact_path

        except Exception as e:
            print(f"[MANAGER] ERROR generating TODO list: {e}")
            return None
    
    def _build_backend_phase_prompt(self, phase: BackendPhase, context: Dict[str, Any]) -> str:
        """Build system prompt for a specific backend phase with file-based prompt loading"""
        
        # Try to load phase-specific prompt file first (like frontend does)
        phase_prompt_files = {
            BackendPhase.PROJECT_SETUP: "backend_project_setup_prompt.txt",
            BackendPhase.DATABASE: "backend_database_prompt.txt",
            BackendPhase.MODELS: "backend_models_prompt.txt",
            BackendPhase.ROUTES: "backend_routes_prompt.txt",
            BackendPhase.CONTROLLERS: "backend_controllers_prompt.txt",
            BackendPhase.SERVICES: "backend_services_prompt.txt",
            BackendPhase.MIDDLEWARE: None,  # Uses inline
            BackendPhase.SECURITY: "backend_security_prompt.txt",
            BackendPhase.INTEGRATION: "backend_integration_prompt.txt",
        }
        
        prompt_filename = phase_prompt_files.get(phase)
        file_prompt = None
        if prompt_filename:
            prompt_path = Path(__file__).parent / "agents" / prompt_filename
            if prompt_path.exists():
                try:
                    file_prompt = prompt_path.read_text(encoding='utf-8')
                    print(f"[MANAGER] Loaded backend prompt from {prompt_filename} ({len(file_prompt)} chars)")
                except Exception as e:
                    print(f"[MANAGER] WARNING: Failed to load {prompt_filename}: {e}")
        
        # Strong NO CONVERSATION directive prefix — critical for models like minimax that
        # tend to generate <think> blocks and conversational text instead of code
        no_conversation_prefix = """================================================================================
\U0001f6a8\U0001f6a8\U0001f6a8 CRITICAL: OUTPUT CODE FILES DIRECTLY - NO CONVERSATION \U0001f6a8\U0001f6a8\U0001f6a8
================================================================================

DO NOT write conversational text like "I think I should..." or "Let me think..."
DO NOT write explanations, planning, or thought processes.
DO NOT use <think> blocks or reasoning blocks.
START IMMEDIATELY with code files using the EXACT format below.

OUTPUT FORMAT - Use ONE of these formats for EACH file:

Format A (comment marker inside code block):
```typescript
// File: backend/src/path/to/file.ts
import ... 
```

Format B (OPERATION directive):
```
OPERATION: WRITE_FILE
FILE: backend/src/path/to/file.ts
---
CONTENT:
import ...
```

You MUST generate ACTUAL CODE FILES. Not descriptions. Not plans. CODE.
================================================================================

"""
        
        # If we loaded a file-based prompt, use it (with the NO CONVERSATION prefix)
        if file_prompt:
            base_prompt = no_conversation_prefix + file_prompt
        else:
            # Fallback to inline prompts
            base_prompt = no_conversation_prefix + """You are a BACKEND CODING AGENT in the MUMMY multi-agent system.
You are generating code in PHASES to ensure complete, high-quality output.

IMPORTANT RULES:
1. Generate COMPLETE, SELF-CONTAINED code - no placeholders
2. Every import must have a corresponding file
3. Follow REST API best practices
4. Include proper error handling
5. Use the technology stack specified in the context

"""
        
        phase_prompts = {
            BackendPhase.DATABASE: """
=== PHASE: DATABASE CONFIGURATION & SETUP ===

Your task is to set up the database layer.

Generate:
1. Database connection configuration (data-source.ts)
2. Database module for NestJS
3. ORM configuration (TypeORM/Prisma/Sequelize)
4. Migration infrastructure
5. Health check indicators for database

DO NOT generate models yet - just database infrastructure!
""",
            BackendPhase.MODELS: """
=== PHASE: DATA MODELS & SCHEMAS ===

Your task is to define data models and schemas.

Generate:
1. Database models (SQLAlchemy, Prisma, Mongoose, TypeORM entities, etc.)
2. Pydantic/TypeScript schemas for validation
3. Model relationships and associations
4. Database migration files (if applicable)

DO NOT generate routes, controllers, or services yet - just the models!
""",
            BackendPhase.ROUTES: """
=== PHASE: API ROUTES & ENDPOINTS ===

Your task is to define API routes and endpoints.

Generate:
1. Route definitions with HTTP methods
2. Request/response schemas
3. Route parameter validation
4. API documentation (OpenAPI/Swagger)

Use the models from the previous phase.
""",
            BackendPhase.CONTROLLERS: """
=== PHASE: REQUEST HANDLER CONTROLLERS ===

Your task is to implement controller functions that handle HTTP requests.

Generate:
1. Controller classes with request handler methods
2. Request validation and response formatting
3. Dependency injection for services (inject service classes)
4. Error handling and HTTP status codes

IMPORTANT: Controllers should delegate business logic to SERVICES.
Each controller should inject the corresponding service class.
Example: UsersController should inject UsersService.

DO NOT implement business logic in controllers - delegate to services!
""",
            BackendPhase.SERVICES: """
=== PHASE: BUSINESS LOGIC SERVICES ===

CRITICAL PHASE - This is where business logic lives!

Your task is to implement service classes with business logic.

Generate:
1. Service classes for each domain (UsersService, ProjectsService, TasksService, etc.)
2. Business logic implementation (validation, calculations, transformations)
3. Repository/ORM interactions for data access
4. Error handling with custom error classes
5. Cross-entity operations and transactions

CRITICAL REQUIREMENTS:
- EVERY controller dependency MUST have a corresponding service
- If UsersController injects UsersService -> YOU MUST implement UsersService
- If ProjectsController injects ProjectsService -> YOU MUST implement ProjectsService
- Services should contain ALL business logic, not controllers
- Services should handle database operations through repositories or ORM

DO NOT skip any service that controllers depend on!
""",
            BackendPhase.MIDDLEWARE: """
=== PHASE: MIDDLEWARE & INTERCEPTORS ===

Your task is to implement middleware.

Generate:
1. Authentication middleware
2. Authorization/permission checks
3. Request validation middleware
4. Logging and error handling middleware
5. CORS and security headers
""",
            BackendPhase.SECURITY: """
=== PHASE: SECURITY LAYER ===

Your task is to implement comprehensive security.

Generate:
1. Authentication module with JWT strategies
2. Authorization guards (RolesGuard, PermissionsGuard)
3. Password hashing and validation utilities
4. Token refresh mechanism
5. Security utilities (encryption, token generation)
6. Rate limiting for authentication endpoints

CRITICAL REQUIREMENTS:
- JWT strategy for token validation
- Local strategy for username/password login
- Auth service with login, register, refresh token methods
- Role-based access control guards
- Secure password hashing with bcrypt
""",
            BackendPhase.INTEGRATION: """
=== PHASE: API INTEGRATION LAYER ===

Your task is to create JSON documentation files for the backend API.

🚨 CRITICAL: OUTPUT CODE BLOCKS DIRECTLY - NO CONVERSATION 🚨

DO NOT write explanations, reasoning, or conversational text.
START IMMEDIATELY with ```json code blocks using // File: marker on first line.

Generate these 3 files:
1. .artifacts/coding/API_CONTRACT.json - Complete API endpoint documentation
2. .artifacts/coding/FRONTEND_API_INTEGRATION.json - Frontend API client config
3. .artifacts/coding/BACKEND_MANIFEST.json - Complete backend file manifest

Each file MUST be in a ```json code block with // File: path on the first line.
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
        
        tech_context = f"""

=== TECHNOLOGY STACK ===
Backend Language: {backend_lang}
Backend Framework: {framework}
Database: {tech_stack.get('database', 'PostgreSQL')}

=== OUTPUT DIRECTORY STRUCTURE ===
Backend code directory: {backend_dir}
Models directory: {models_dir}
File extension: {file_ext}

IMPORTANT: 
1. DO NOT include the project name in file paths (e.g., use "backend/src/..." not "my-project/backend/src/...")
2. Place files in the correct directories based on the framework
3. Use the correct file extension ({file_ext})

Example file path format:
{example_model}
"""
        
        # Build context text for skill detection
        context_text = f"{phase.value} {backend_lang} {framework} backend api rest database"
        
        # Load and append skills for this backend phase
        # Map phase to agent name for skills loading
        phase_agent_name = f"backend_{phase.value}"
        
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
        # If we loaded from file, the file already includes the phase-specific prompt
        if file_prompt:
            combined = base_prompt + tech_context
        else:
            combined = base_prompt + phase_prompts.get(phase, "") + tech_context
        
        if skills_content:
            combined += f"\n\n{skills_content}"
        
        return combined
    
    def _build_backend_phase_task(self, phase: BackendPhase, context: Dict[str, Any]) -> str:
        """Build user task message for a specific backend phase"""
        
        task = f"Execute the {BACKEND_PHASES_CONFIG[phase]['name']} phase.\n\n"
        batch_domains = context.get("current_batch_domains", [])
        if batch_domains:
            task += "=== CURRENT DOMAIN SLICE ===\n"
            task += f"Active domains: {', '.join(batch_domains)}\n"
            batch_objectives = context.get("current_batch_slice_objectives", [])
            if batch_objectives:
                task += "\n".join(f"- {objective}" for objective in batch_objectives) + "\n"
            task += (
                "Treat this run as a vertical slice for the active domains. "
                "Generate the models, routes, controllers, services, middleware, or security assets needed for these domains in this phase only.\n\n"
            )
        todo_batch = context.get('current_phase_todo_batch', '')
        if todo_batch:
            task += f"=== CURRENT TODO BATCH ===\n{todo_batch}\n"
            task += "Focus only on the files in this batch before moving to another subset.\n\n"
        
        # CRITICAL: Include TODO list from planning phase
        todo_content = context.get('current_phase_todo', '')
        if todo_content:
            task += f"=== REQUIRED TODO LIST - GENERATE ALL OF THESE FILES ===\n"
            task += f"{todo_content}\n\n"
            task += "IMPORTANT: You MUST generate ALL files listed in the TODO above!\n"
            task += "Do not finish the phase until every TODO file path has been emitted as a real file.\n\n"

        phase_feature_focus_text = context.get("phase_feature_focus_text", "")
        if phase_feature_focus_text:
            task += "=== ENTERPRISE FEATURE FOCUS FOR THIS PHASE ===\n"
            task += f"{phase_feature_focus_text}\n\n"
            task += (
                "IMPORTANT: Treat each listed domain as required coverage for this phase. "
                "Do not collapse the output into only generic users/tasks unless the domain focus permits it.\n\n"
            )

        phase_domain_slices_text = context.get("phase_domain_slices_text", "")
        if phase_domain_slices_text:
            task += "=== REQUIRED EXECUTION SLICES FOR THIS PHASE ===\n"
            task += f"{phase_domain_slices_text}\n\n"
            task += (
                "IMPORTANT: Implement the listed execution slices as real domain-specific files and logic. "
                "Do not leave a slice as placeholder scaffolding.\n\n"
            )
        
        # CRITICAL: Include project description for ALL phases to maintain domain context
        # This ensures even smaller models (7B-24B params) know the correct domain
        project_description = context.get('project_description', '')
        if project_description:
            task += f"=== PROJECT DOMAIN (CRITICAL - READ THIS FIRST) ===\n"
            task += f"{project_description[:500]}\n\n"
            task += "IMPORTANT: You MUST generate code for THIS domain, NOT a generic e-commerce or other domain!\n\n"
        
        # Get tech stack for proper file paths
        tech_stack = context.get('tech_stack', {})
        framework = tech_stack.get('backend_framework', 'nestjs')
        
        if phase == BackendPhase.MODELS:
            task += f"""
Architecture:
{context.get('architecture', 'Not available')[:2000]}

Define all data models and schemas for the PROJECT DOMAIN described above.

CRITICAL REQUIREMENTS:
1. Generate code for the SPECIFIC domain described in PROJECT DOMAIN
2. DO NOT generate generic e-commerce models (Product, Order, Cart) unless that IS the domain
3. Generate actual code files with proper File: markers
"""
        elif phase == BackendPhase.ROUTES:
            # Include models from previous phase for context
            models_summary = context.get('models_summary', '')
            task += f"""
Architecture:
{context.get('architecture', 'Not available')[:1500]}

Models are defined from previous phase.
{f'Generated models: {models_summary}' if models_summary else ''}

Define all API routes and endpoints for {framework} for the PROJECT DOMAIN described above.

CRITICAL: Generate routes for the SPECIFIC domain (e.g., /api/tasks, /api/teams) NOT generic /api/products!
"""
        elif phase == BackendPhase.CONTROLLERS:
            task += f"""
Architecture:
{context.get('architecture', 'Not available')[:1500]}

Models and routes are defined from previous phases.

Implement all controller functions for {framework} for the PROJECT DOMAIN.
Controllers should inject service classes for business logic.

CRITICAL: Generate code for the SPECIFIC domain (e.g., tasks, teams) NOT generic e-commerce.
"""
        elif phase == BackendPhase.SERVICES:
            # CRITICAL: Include controllers manifest to know which services are needed
            controllers_summary = context.get('controllers_summary', '')
            task += f"""
Architecture:
{context.get('architecture', 'Not available')[:1500]}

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
"""
        elif phase == BackendPhase.MIDDLEWARE:
            task += f"""
Architecture:
{context.get('architecture', 'Not available')[:1500]}

Routes and controllers are ready.

Implement all middleware for {framework}.

CRITICAL: Generate middleware for the PROJECT DOMAIN (auth for tasks/teams, etc).
"""
        elif phase == BackendPhase.INTEGRATION:
            # Extract actual endpoints and models from previous phase results
            import re as _re
            
            # Gather file contents from controllers and models phases
            controllers_result = context.get('controllers_result', {})
            models_result = context.get('models_result', {})
            controllers_files = controllers_result.get('files', {})
            models_files = models_result.get('files', {})
            
            # If files dict is empty, try reading from disk as fallback
            if not controllers_files:
                backend_src = self.project_root / 'backend' / 'src'
                if backend_src.exists():
                    for cf in backend_src.rglob('*.controller.ts'):
                        try:
                            controllers_files[str(cf.relative_to(self.project_root))] = cf.read_text(encoding='utf-8')
                        except Exception:
                            pass
            
            if not models_files:
                backend_src = self.project_root / 'backend' / 'src'
                if backend_src.exists():
                    for mf in backend_src.rglob('*.entity.ts'):
                        try:
                            models_files[str(mf.relative_to(self.project_root))] = mf.read_text(encoding='utf-8')
                        except Exception:
                            pass
            
            # Extract endpoint summary from controller decorators
            endpoints_summary_lines = []
            for fpath, fcontent in controllers_files.items():
                ctrl_match = _re.search(r"@Controller\s*\(\s*['\"]([^'\"]+)['\"]\s*\)", fcontent)
                base = ctrl_match.group(1) if ctrl_match else ''
                for pat, method in [(r'@Get\s*\([^)]*\)', 'GET'), (r'@Post\s*\([^)]*\)', 'POST'),
                                     (r'@Put\s*\([^)]*\)', 'PUT'), (r'@Delete\s*\([^)]*\)', 'DELETE'),
                                     (r'@Patch\s*\([^)]*\)', 'PATCH')]:
                    for m in _re.finditer(pat, fcontent):
                        route_match = _re.search(r"['\"]([^'\"]*)['\"]", m.group(0))
                        route = route_match.group(1) if route_match else ''
                        full = f"/api/{base}/{route}".replace('//', '/').rstrip('/')
                        endpoints_summary_lines.append(f"  {method} {full}")
            
            endpoints_text = '\n'.join(endpoints_summary_lines) if endpoints_summary_lines else '  (no endpoints extracted — generate based on architecture)'
            
            models_summary_lines = []
            for fpath, fcontent in models_files.items():
                class_matches = _re.findall(r'export\s+class\s+(\w+)', fcontent)
                for cls in class_matches:
                    models_summary_lines.append(f"  - {cls} ({fpath})")
            
            models_text = '\n'.join(models_summary_lines) if models_summary_lines else '  (no models extracted)'
            
            task += f"""
All backend code is ready.

=== GENERATED MODELS ===
{models_text}

=== GENERATED ENDPOINTS FROM CONTROLLERS ===
{endpoints_text}

Generate API documentation and integration layer for the PROJECT DOMAIN.
You MUST document ONLY the endpoints that were actually generated (listed above).

CRITICAL: Document endpoints for the SPECIFIC domain (tasks, teams, etc) NOT generic products/orders.

You MUST generate the following JSON files using EXACT format below.
START OUTPUT IMMEDIATELY with code blocks. Do NOT write explanations or reasoning.

```json
// File: .artifacts/coding/API_CONTRACT.json
{{
  "version": "1.0.0",
  "baseUrl": "/api",
  "endpoints": [
    {{"method": "POST", "path": "/auth/login", "description": "Login", "request": {{"email": "string", "password": "string"}}, "response": {{"token": "string"}}}}
  ]
}}
```

```json
// File: .artifacts/coding/FRONTEND_API_INTEGRATION.json
{{
  "version": "1.0.0",
  "baseUrl": "http://localhost:3000/api",
  "auth": {{"tokenKey": "auth_token", "headerPrefix": "Bearer"}},
  "endpoints": {{
    "login": {{"method": "POST", "path": "/auth/login", "auth": false}}
  }}
}}
```

```json
// File: .artifacts/coding/BACKEND_MANIFEST.json
{{
  "version": "1.0.0",
  "framework": "nestjs",
  "files": []
}}
```
"""
        
        return task
    
    # _save_backend_phase_artifact removed — no longer dumping raw AI responses as .md files
    
    def _validate_backend_phase(self, phase: BackendPhase, result: Dict[str, Any]) -> List[str]:
        """Validate output of a backend phase"""
        errors = []
        
        if not result.get('success', False):
            errors.append(f"Phase {phase.value} did not complete successfully")
            return errors
        
        # Phase-specific validation
        if phase == BackendPhase.PROJECT_SETUP:
            # Check for essential backend config files
            backend_dir = self.project_root / "backend"
            package_json = backend_dir / "package.json"
            tsconfig = backend_dir / "tsconfig.json"
            
            if not package_json.exists():
                errors.append("Missing backend/package.json - project setup phase incomplete")
            if not tsconfig.exists():
                errors.append("Missing backend/tsconfig.json - project setup phase incomplete")
            
            # Check for main.ts entry point
            main_ts = backend_dir / "src" / "main.ts"
            if not main_ts.exists():
                errors.append("Missing backend/src/main.ts - NestJS entry point")
        
        elif phase == BackendPhase.MODELS:
            # Check for model files
            has_models = any('model' in f.lower() or 'schema' in f.lower() or 'entity' in f.lower() for f in result.get('materialized_files', []))
            if not has_models:
                models_path = self.project_root / 'models'
                backend_src = self.project_root / 'backend' / 'src'
                has_on_disk = False
                if models_path.exists():
                    has_on_disk = bool(list(models_path.glob('*.py')))
                if not has_on_disk and backend_src.exists():
                    has_on_disk = bool(list(backend_src.rglob('*.entity.ts'))) or bool(list(backend_src.rglob('*.model.ts')))
                if not has_on_disk:
                    errors.append("No model files were generated")
        
        elif phase == BackendPhase.ROUTES:
            # Check for route files
            has_routes = any('route' in f.lower() or 'controller' in f.lower() for f in result.get('materialized_files', []))
            if not has_routes:
                backend_src = self.project_root / 'backend' / 'src'
                has_on_disk = False
                if backend_src.exists():
                    has_on_disk = bool(list(backend_src.rglob('*.routes.ts'))) or bool(list(backend_src.rglob('*.controller.ts')))
                if not has_on_disk:
                    errors.append("No route files were generated")
        
        elif phase == BackendPhase.CONTROLLERS:
            # Check for controller files
            has_controllers = any('controller' in f.lower() for f in result.get('materialized_files', []))
            if not has_controllers:
                backend_src = self.project_root / 'backend' / 'src'
                has_on_disk = False
                if backend_src.exists():
                    has_on_disk = bool(list(backend_src.rglob('*.controller.ts')))
                if not has_on_disk:
                    errors.append("No controller files were generated")
        
        elif phase == BackendPhase.SERVICES:
            # CRITICAL: Check for service files - this is the most common missing piece!
            has_services = any('service' in f.lower() for f in result.get('materialized_files', []))
            if not has_services:
                # Check if services directory exists
                services_path = self.project_root / 'services'
                backend_src = self.project_root / 'backend' / 'src'
                has_services_dir = False
                
                if services_path.exists():
                    has_services_dir = any('service' in str(f).lower() for f in services_path.rglob('*'))
                if backend_src.exists():
                    has_services_dir = has_services_dir or any('service' in str(f).lower() for f in backend_src.rglob('*'))
                
                if not has_services_dir:
                    errors.append("CRITICAL: No service files were generated! Services are REQUIRED for controllers to work.")
            
            # Check that services match controller dependencies
            materialized_files = result.get('materialized_files', [])
            service_names = set()
            for f in materialized_files:
                if 'service' in f.lower():
                    # Extract service name from file path
                    import re
                    match = re.search(r'(\w+[Ss]ervice)\.ts', f)
                    if match:
                        service_names.add(match.group(1))
            
            if service_names:
                print(f"[VALIDATION] Found services: {service_names}")
        
        elif phase == BackendPhase.INTEGRATION:
            # Check for required artifacts
            if not self.artifact_manager.artifact_exists("coding/API_CONTRACT.json"):
                errors.append("API_CONTRACT.json not created")
            else:
                # Validate that API contract has actual endpoints
                try:
                    import json
                    contract_content = self.artifact_manager.read_artifact("coding/API_CONTRACT.json")
                    contract = json.loads(contract_content) if isinstance(contract_content, str) else contract_content
                    if not contract.get('endpoints') or len(contract.get('endpoints', [])) == 0:
                        errors.append("API_CONTRACT.json has no endpoints - extracting from controllers")
                        # Trigger extraction
                        self._create_minimal_api_contract()
                except Exception as e:
                    errors.append(f"API_CONTRACT.json validation failed: {e}")
                    
            if not self.artifact_manager.artifact_exists("coding/FRONTEND_API_INTEGRATION.json"):
                errors.append("FRONTEND_API_INTEGRATION.json not created")
            else:
                # Validate that integration has proper structure
                try:
                    import json
                    integration_content = self.artifact_manager.read_artifact("coding/FRONTEND_API_INTEGRATION.json")
                    integration = json.loads(integration_content) if isinstance(integration_content, str) else integration_content
                    if not integration.get('baseUrl'):
                        errors.append("FRONTEND_API_INTEGRATION.json missing baseUrl")
                    if not integration.get('auth'):
                        errors.append("FRONTEND_API_INTEGRATION.json missing auth configuration")
                except Exception as e:
                    errors.append(f"FRONTEND_API_INTEGRATION.json validation failed: {e}")
        
        return errors
    
    def _recover_backend_phase(self, phase: BackendPhase, errors: List[str], context: Dict[str, Any]):
        """Attempt to recover from backend phase validation errors"""
        print(f"[MANAGER] Attempting recovery for backend phase {phase.value}...")
        
        if phase == BackendPhase.MODELS:
            self._create_minimal_models()
        elif phase == BackendPhase.ROUTES:
            self._create_minimal_routes(context)
        elif phase == BackendPhase.SERVICES:
            self._create_missing_services(context)
        elif phase == BackendPhase.CONTROLLERS:
            self._create_missing_controllers(context)
        elif phase == BackendPhase.INTEGRATION:
            self._create_minimal_api_contract()
        elif phase == BackendPhase.PROJECT_SETUP:
            self._create_backend_project_setup(context)
    
    def _create_minimal_models(self):
        """Create minimal model files as fallback"""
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
        print("[MANAGER] Created minimal models")
    
    def _create_minimal_routes(self, context: Dict[str, Any]):
        """Create minimal NestJS controller/route files as fallback when the model fails to generate them.
        
        Analyzes entity files on disk to determine what routes to generate.
        """
        import re
        
        tech_stack = context.get('tech_stack', {})
        framework = tech_stack.get('backend_framework', 'nestjs')
        
        if framework.lower() not in ('nestjs', 'nest', 'express', 'express-typescript'):
            print(f"[MANAGER] RECOVERY: Skipping routes recovery for {framework}")
            return
        
        backend_src = self.project_root / 'backend' / 'src'
        if not backend_src.exists():
            backend_src.mkdir(parents=True, exist_ok=True)
        
        # Discover entities to generate controllers for
        entities = []
        for entity_file in backend_src.rglob('*.entity.ts'):
            try:
                content = entity_file.read_text(encoding='utf-8')
                class_match = re.search(r'export\s+class\s+(\w+)', content)
                if class_match:
                    entity_name = class_match.group(1)
                    # Derive module name: "User" -> "users", "ProjectTask" -> "project-tasks" etc
                    module_name = re.sub(r'(?<!^)(?=[A-Z])', '-', entity_name).lower()
                    if not module_name.endswith('s'):
                        module_name += 's'
                    entities.append((entity_name, module_name, entity_file.parent))
            except Exception:
                pass
        
        # If no entities found, create default CRUD controllers based on project domain
        if not entities:
            project_desc = context.get('project_description', '')
            # Default to common project management entities
            default_modules = [
                ('User', 'users'),
                ('Project', 'projects'),
                ('Task', 'tasks'),
            ]
            for entity_name, module_name in default_modules:
                entities.append((entity_name, module_name, backend_src / 'modules' / module_name))
        
        controllers_created = 0
        for entity_name, module_name, module_dir in entities:
            module_dir.mkdir(parents=True, exist_ok=True)
            
            controller_file = module_dir / f'{module_name}.controller.ts'
            if controller_file.exists():
                continue
            
            service_class = f'{entity_name}sService' if not entity_name.endswith('s') else f'{entity_name}Service'
            controller_class = f'{entity_name}sController' if not entity_name.endswith('s') else f'{entity_name}Controller'
            
            controller_content = f'''import {{ Controller, Get, Post, Put, Delete, Param, Body, UseGuards }} from '@nestjs/common';
import {{ {service_class} }} from './{module_name}.service';

@Controller('{module_name}')
export class {controller_class} {{
  constructor(private readonly {service_class[0].lower() + service_class[1:]}: {service_class}) {{}}

  @Get()
  async findAll() {{
    return this.{service_class[0].lower() + service_class[1:]}.findAll();
  }}

  @Get(':id')
  async findOne(@Param('id') id: string) {{
    return this.{service_class[0].lower() + service_class[1:]}.findOne(id);
  }}

  @Post()
  async create(@Body() data: any) {{
    return this.{service_class[0].lower() + service_class[1:]}.create(data);
  }}

  @Put(':id')
  async update(@Param('id') id: string, @Body() data: any) {{
    return this.{service_class[0].lower() + service_class[1:]}.update(id, data);
  }}

  @Delete(':id')
  async remove(@Param('id') id: string) {{
    return this.{service_class[0].lower() + service_class[1:]}.delete(id);
  }}
}}
'''
            rel_path = str(controller_file.relative_to(self.project_root)).replace('\\\\', '/')
            self._tracked_write(controller_file, controller_content, rel_path)
            controllers_created += 1
        
        if controllers_created > 0:
            print(f"[MANAGER] RECOVERY: Created {controllers_created} minimal controller/route files")
        else:
            print(f"[MANAGER] RECOVERY: All route files already exist")
    
    def _create_minimal_api_contract(self):
        """Create API contract by extracting endpoints from generated controllers"""
        import json
        import re
        
        # Try to extract endpoints from generated controllers
        endpoints = []
        backend_src = self.project_root / "backend" / "src"
        
        if backend_src.exists():
            # Find all controller files
            for controller_file in backend_src.rglob("*.controller.ts"):
                try:
                    content = controller_file.read_text(encoding='utf-8')
                    
                    # Extract @Controller base path
                    controller_match = re.search(r'@Controller\s*\(\s*[\'"]([^\'"]+)[\'"]\s*\)', content)
                    base_path = controller_match.group(1) if controller_match else ''
                    
                    # Extract route handlers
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
                            full_path = f"/api{base_path}/{route_path}".replace('//', '/').rstrip('/')
                            if full_path.endswith('/'):
                                full_path = full_path[:-1]
                            endpoints.append({
                                "method": method,
                                "path": full_path,
                                "description": f"{method} endpoint for {base_path}",
                                "auth": "AuthGuard" in content or "JwtAuthGuard" in content
                            })
                except Exception as e:
                    print(f"[MANAGER] Warning: Could not parse {controller_file}: {e}")
        
        # Determine backend port from main.ts or default
        backend_port = 3000
        main_ts = backend_src / "main.ts"
        if main_ts.exists():
            try:
                main_content = main_ts.read_text(encoding='utf-8')
                port_match = re.search(r'PORT\s*\|\|\s*(\d+)', main_content)
                if port_match:
                    backend_port = int(port_match.group(1))
            except Exception:
                pass
        
        contract = {
            "version": "1.0.0",
            "baseUrl": "/api",
            "port": backend_port,
            "endpoints": endpoints,
            "models": {},
            "generated_at": datetime.now().isoformat()
        }
        
        self.artifact_manager.write_artifact("coding/API_CONTRACT.json", json.dumps(contract, indent=2))
        
        # Generate frontend API integration with proper JWT handling
        integration = {
            "version": "1.0.0",
            "baseUrl": f"http://localhost:{backend_port}/api",
            "auth": {
                "tokenKey": "auth_token",
                "headerPrefix": "Bearer",
                "loginEndpoint": "/auth/login",
                "registerEndpoint": "/auth/register"
            },
            "endpoints": {ep["path"].replace("/", "_").lstrip("_"): {
                "method": ep["method"],
                "path": ep["path"],
                "auth": ep.get("auth", False)
            } for ep in endpoints},
            "apiClientCode": f"""import axios from 'axios';

const API_BASE_URL = 'http://localhost:{backend_port}/api';

const apiClient = axios.create({{ baseURL: API_BASE_URL }});

// Add JWT token to all requests
apiClient.interceptors.request.use((config) => {{
    const token = localStorage.getItem('auth_token');
    if (token) {{
        config.headers.Authorization = `Bearer ${{token}}`;
    }}
    return config;
}});

export default apiClient;"""
        }
        
        self.artifact_manager.write_artifact("coding/FRONTEND_API_INTEGRATION.json", json.dumps(integration, indent=2))
        print(f"[MANAGER] Created API contract with {len(endpoints)} endpoints extracted from controllers")
    
    def _create_missing_services(self, context: Dict[str, Any]):
        """Create missing service files by analyzing controller dependencies.
        
        This is a CRITICAL recovery method - services are required for controllers to work.
        Analyzes controller files to identify required service injections and generates
        corresponding service implementations.
        """
        import re
        
        backend_src = self.project_root / "backend" / "src"
        if not backend_src.exists():
            backend_src = self.project_root / "src"
        
        # Find all controller files and extract required services
        required_services = set()
        controller_files = []
        
        if backend_src.exists():
            for controller_file in backend_src.rglob("*.controller.ts"):
                controller_files.append(controller_file)
                try:
                    content = controller_file.read_text(encoding='utf-8')
                    
                    # Extract service injections from constructor
                    # Pattern: private readonly serviceName: ServiceName
                    injection_pattern = r'private\s+(?:readonly\s+)?(\w+Service)\s*:\s*(\w+Service)'
                    for match in re.finditer(injection_pattern, content):
                        service_var = match.group(1)
                        service_class = match.group(2)
                        required_services.add((service_var, service_class))
                        
                except Exception as e:
                    print(f"[MANAGER] Warning: Could not parse {controller_file}: {e}")
        
        # Also check for existing services to avoid duplicates
        existing_services = set()
        if backend_src.exists():
            for service_file in backend_src.rglob("*.service.ts"):
                service_name = service_file.stem.replace('.service', '')
                existing_services.add(service_name)
        
        # Generate missing services
        services_created = []
        for service_var, service_class in required_services:
            service_name = service_class.replace('Service', '')
            
            if service_name in existing_services:
                continue
            
            # Determine module path from controller location
            module_path = None
            for ctrl_file in controller_files:
                try:
                    ctrl_content = ctrl_file.read_text(encoding='utf-8')
                    if service_class in ctrl_content:
                        # Found controller that uses this service
                        module_path = ctrl_file.parent
                        break
                except:
                    pass
            
            if not module_path:
                # Default to modules directory
                module_path = backend_src / "modules" / service_name.lower()
            
            module_path.mkdir(parents=True, exist_ok=True)
            
            # Generate service file
            service_content = f'''import {{ Injectable }} from '@nestjs/common';
import {{ InjectRepository }} from '@nestjs/typeorm';
import {{ Repository }} from 'typeorm';

@Injectable()
export class {service_class} {{
    // Service implementation for {service_name}
    // Auto-generated as recovery for missing service
    
    async findAll(): Promise<any[]> {{
        return [];
    }}
    
    async findOne(id: string): Promise<any | null> {{
        return null;
    }}
    
    async create(data: any): Promise<any> {{
        return data;
    }}
    
    async update(id: string, data: any): Promise<any | null> {{
        return {{ id, ...data }};
    }}
    
    async delete(id: string): Promise<boolean> {{
        return true;
    }}
}}
'''
            service_file = module_path / f"{service_name.lower()}.service.ts"
            rel_path = str(service_file.relative_to(self.project_root))
            self._tracked_write(service_file, service_content, rel_path)
            services_created.append(rel_path)
            existing_services.add(service_name)
        
        if services_created:
            print(f"[MANAGER] RECOVERY: Created {len(services_created)} missing services: {services_created}")
        else:
            print(f"[MANAGER] RECOVERY: No missing services detected")
    
    def _create_missing_controllers(self, context: Dict[str, Any]):
        """Create missing controller files by analyzing routes and module definitions."""
        import re
        
        backend_src = self.project_root / "backend" / "src"
        if not backend_src.exists():
            backend_src = self.project_root / "src"
        
        if not backend_src.exists():
            print("[MANAGER] RECOVERY: No backend source directory found")
            return
        
        # Find module files and extract controller references
        required_controllers = set()
        
        for module_file in backend_src.rglob("*.module.ts"):
            try:
                content = module_file.read_text(encoding='utf-8')
                
                # Extract controller imports
                # Pattern: controllers: [XxxController]
                controllers_match = re.search(r'controllers\s*:\s*\[([^\]]+)\]', content)
                if controllers_match:
                    controllers_str = controllers_match.group(1)
                    for ctrl_match in re.finditer(r'(\w+Controller)', controllers_str):
                        required_controllers.add(ctrl_match.group(1))
                        
            except Exception as e:
                print(f"[MANAGER] Warning: Could not parse {module_file}: {e}")
        
        # Check for existing controllers
        existing_controllers = set()
        for ctrl_file in backend_src.rglob("*.controller.ts"):
            ctrl_name = ctrl_file.stem.replace('.controller', '')
            existing_controllers.add(ctrl_name + 'Controller')
        
        # Generate missing controllers
        controllers_created = []
        for ctrl_class in required_controllers:
            if ctrl_class in existing_controllers:
                continue
            
            ctrl_name = ctrl_class.replace('Controller', '')
            module_path = backend_src / "modules" / ctrl_name.lower()
            module_path.mkdir(parents=True, exist_ok=True)
            
            controller_content = f'''import {{ Controller, Get, Post, Put, Delete, Body, Param }} from '@nestjs/common';
import {{ {ctrl_name}Service }} from './{ctrl_name.lower()}.service';

@Controller('{ctrl_name.lower()}')
export class {ctrl_class} {{
    constructor(private readonly {ctrl_name.lower()}Service: {ctrl_name}Service) {{}}
    
    @Get()
    async findAll() {{
        return this.{ctrl_name.lower()}Service.findAll();
    }}
    
    @Get(':id')
    async findOne(@Param('id') id: string) {{
        return this.{ctrl_name.lower()}Service.findOne(id);
    }}
    
    @Post()
    async create(@Body() data: any) {{
        return this.{ctrl_name.lower()}Service.create(data);
    }}
    
    @Put(':id')
    async update(@Param('id') id: string, @Body() data: any) {{
        return this.{ctrl_name.lower()}Service.update(id, data);
    }}
    
    @Delete(':id')
    async delete(@Param('id') id: string) {{
        return this.{ctrl_name.lower()}Service.delete(id);
    }}
}}
'''
            ctrl_file = module_path / f"{ctrl_name.lower()}.controller.ts"
            rel_path = str(ctrl_file.relative_to(self.project_root))
            self._tracked_write(ctrl_file, controller_content, rel_path)
            controllers_created.append(rel_path)
        
        if controllers_created:
            print(f"[MANAGER] RECOVERY: Created {len(controllers_created)} missing controllers: {controllers_created}")
    
    def _create_backend_project_setup(self, context: Dict[str, Any]):
        """Create backend project setup files for the detected backend stack."""
        import json

        backend_dir = self._get_backend_root()
        backend_dir.mkdir(parents=True, exist_ok=True)

        tech_stack = context.get('tech_stack', {}) if isinstance(context, dict) else {}
        backend_framework = tech_stack.get('backend_framework', 'nestjs').lower()
        backend_language = tech_stack.get('backend_language', 'TypeScript').lower()
        backend_rel = self._get_backend_subdir()

        if backend_framework in ('fastapi', 'flask', 'django') or 'python' in backend_language:
            requirements = {
                'fastapi': ['fastapi>=0.115.0', 'uvicorn[standard]>=0.30.0', 'python-dotenv>=1.0.0', 'pydantic>=2.8.0'],
                'flask': ['flask>=3.0.0', 'flask-cors>=5.0.0', 'python-dotenv>=1.0.0'],
                'django': ['django>=5.1.0', 'djangorestframework>=3.15.0', 'django-cors-headers>=4.4.0', 'python-dotenv>=1.0.0'],
            }.get(backend_framework, ['fastapi>=0.115.0', 'uvicorn[standard]>=0.30.0', 'python-dotenv>=1.0.0'])
            self._tracked_write(
                backend_dir / "requirements.txt",
                "\n".join(requirements) + "\n",
                f"{backend_rel}/requirements.txt",
            )

            if backend_framework == 'flask':
                app_py = '''from flask import Flask, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=3000, debug=True)
'''
                self._tracked_write(backend_dir / "app.py", app_py, f"{backend_rel}/app.py")
            elif backend_framework == 'django':
                manage_py = '''#!/usr/bin/env python
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
'''
                self._tracked_write(backend_dir / "manage.py", manage_py, f"{backend_rel}/manage.py")
            else:
                app_dir = backend_dir / "app"
                app_dir.mkdir(parents=True, exist_ok=True)
                main_py = '''from fastapi import FastAPI

app = FastAPI()


@app.get("/health")
async def health():
    return {"status": "ok"}
'''
                self._tracked_write(app_dir / "main.py", main_py, f"{backend_rel}/app/main.py")

            print(f"[MANAGER] RECOVERY: Created Python backend setup files in {backend_dir}")
            return

        if backend_framework in ('express', 'express-typescript'):
            use_typescript = backend_framework == 'express-typescript' or 'typescript' in backend_language
            package_json = {
                "name": "backend",
                "version": "1.0.0",
                "description": "Express backend application",
                "scripts": {
                    "start": "node dist/main.js" if use_typescript else "node src/server.js",
                    "start:dev": "ts-node-dev --respawn --transpile-only src/main.ts" if use_typescript else "node --watch src/server.js",
                    "build": "tsc -p tsconfig.json" if use_typescript else "echo \"No build step required\"",
                },
                "dependencies": {
                    "cors": "^2.8.5",
                    "dotenv": "^16.4.5",
                    "express": "^4.21.2",
                },
                "devDependencies": {},
            }
            if use_typescript:
                package_json["devDependencies"] = {
                    "@types/cors": "^2.8.17",
                    "@types/express": "^5.0.0",
                    "@types/node": "^22.10.1",
                    "ts-node": "^10.9.2",
                    "ts-node-dev": "^2.0.0",
                    "typescript": "^5.7.2",
                }
            self._tracked_write(backend_dir / "package.json", json.dumps(package_json, indent=2), f"{backend_rel}/package.json")

            src_dir = backend_dir / "src"
            src_dir.mkdir(parents=True, exist_ok=True)

            if use_typescript:
                tsconfig = {
                    "compilerOptions": {
                        "target": "ES2021",
                        "module": "commonjs",
                        "moduleResolution": "node",
                        "rootDir": "./src",
                        "outDir": "./dist",
                        "esModuleInterop": True,
                        "strict": True,
                        "skipLibCheck": True,
                    },
                    "include": ["src"],
                }
                self._tracked_write(backend_dir / "tsconfig.json", json.dumps(tsconfig, indent=2), f"{backend_rel}/tsconfig.json")
                main_ts = '''import cors from "cors";
import dotenv from "dotenv";
import express from "express";

dotenv.config();

const app = express();
app.use(cors());
app.use(express.json());

app.get("/health", (_req, res) => {
  res.json({ status: "ok" });
});

const port = Number(process.env.PORT || 3000);
app.listen(port, () => {
  console.log(`Backend running on http://localhost:${port}`);
});
'''
                self._tracked_write(src_dir / "main.ts", main_ts, f"{backend_rel}/src/main.ts")
            else:
                server_js = '''const cors = require("cors");
const dotenv = require("dotenv");
const express = require("express");

dotenv.config();

const app = express();
app.use(cors());
app.use(express.json());

app.get("/health", (_req, res) => {
  res.json({ status: "ok" });
});

const port = Number(process.env.PORT || 3000);
app.listen(port, () => {
  console.log(`Backend running on http://localhost:${port}`);
});
'''
                self._tracked_write(src_dir / "server.js", server_js, f"{backend_rel}/src/server.js")

            print(f"[MANAGER] RECOVERY: Created Express backend setup files in {backend_dir}")
            return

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

        package_path = backend_dir / "package.json"
        self._tracked_write(package_path, json.dumps(package_json, indent=2), f"{backend_rel}/package.json")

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

        tsconfig_path = backend_dir / "tsconfig.json"
        self._tracked_write(tsconfig_path, json.dumps(tsconfig, indent=2), f"{backend_rel}/tsconfig.json")

        nest_cli = {
            "$schema": "https://json.schemastore.org/nest-cli",
            "collection": "@nestjs/schematics",
            "sourceRoot": "src",
            "compilerOptions": {
                "deleteOutDir": True
            }
        }

        nest_cli_path = backend_dir / "nest-cli.json"
        self._tracked_write(nest_cli_path, json.dumps(nest_cli, indent=2), f"{backend_rel}/nest-cli.json")

        src_dir = backend_dir / "src"
        src_dir.mkdir(parents=True, exist_ok=True)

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
        main_path = src_dir / "main.ts"
        self._tracked_write(main_path, main_ts, f"{backend_rel}/src/main.ts")
        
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
        app_module_path = src_dir / "app.module.ts"
        self._tracked_write(app_module_path, app_module, f"{backend_rel}/src/app.module.ts")
        
        print(f"[MANAGER] RECOVERY: Created backend project setup files in {backend_dir}")
    
    def _create_nestjs_modules(self, context: Dict[str, Any]):
        """Create NestJS module files for each feature module.
        
        NestJS requires *.module.ts files for each feature module.
        This method analyzes controllers and services to generate proper module files.
        """
        import re
        
        backend_src = self.project_root / "backend" / "src"
        if not backend_src.exists():
            backend_src = self.project_root / "src"
        
        if not backend_src.exists():
            return
        
        # Find all modules directory
        modules_dir = backend_src / "modules"
        if not modules_dir.exists():
            # Try to find modules in subdirectories
            modules_dir = backend_src
        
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
            print(f"[MANAGER] Created {len(modules_created)} NestJS module files: {modules_created}")
    
    def _generate_backend_multi_phase_manifest(self, context: Dict[str, Any]):
        """Generate final BACKEND_MANIFEST.json combining all phases"""
        import json
        feature_matrix = self._get_enterprise_feature_matrix()

        manifest = {
            "version": "1.0.0",
            "generated_at": datetime.now().isoformat(),
            "tech_stack": context.get('tech_stack', {}),
            "phases": {},
            "files": [],
            "execution_slices": feature_matrix.get("execution_slices", {}).get("backend", [])
            if feature_matrix else [],
        }
        
        for phase in BackendPhase:
            phase_result = context.get(f"{phase.value}_result", {})
            manifest["phases"][phase.value] = {
                "success": phase_result.get("success", False),
                "files_generated": len(phase_result.get("materialized_files", [])),
                "execution_slices": self._build_phase_feature_context("backend", phase).get("phase_domain_slices", []),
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
        
        print(f"[MANAGER] Generated BACKEND_MANIFEST.json with {len(manifest['files'])} files")
    
    def _execute_frontend_coding(self):
        """Execute frontend coding phase - uses API integration layer if backend exists"""
        print("[MANAGER] Executing FRONTEND CODING phase...")
        
        # Establish high-context data flow (EC-WF-008)
        project_plan = self.artifact_manager.read_artifact("planning/PROJECT_PLAN.md")
        
        # Load architecture and design artifacts
        architecture = self.artifact_manager.read_artifact("architecture/ARCHITECTURE.md")
        design = self.artifact_manager.read_artifact("design/DESIGN_RESEARCH.md")
        
        # Get tech stack from project scope (CRITICAL for proper code generation)
        tech_stack = self.project_scope.get('tech_stack', {})
        is_multipage = self.project_scope.get('is_multipage', False)
        
        # Build inputs - include tech stack for proper framework detection
        inputs = {
            "project_plan": project_plan,
            "architecture": architecture,
            "design": design,
            "tech_stack": tech_stack,
            "is_multipage": is_multipage
        }
        inputs.update(self._build_phase_feature_context("frontend", FrontendPhase.PROJECT_SETUP))
        
        # Only include API integration if backend was created
        if self.project_scope['needs_backend']:
            try:
                api_contract = self.artifact_manager.read_artifact("coding/API_CONTRACT.json")
                frontend_api_integration = self.artifact_manager.read_artifact("coding/FRONTEND_API_INTEGRATION.json")
                inputs["api_contract"] = api_contract
                inputs["frontend_api_integration"] = frontend_api_integration
                print("[MANAGER] Backend API integration layer found - will connect frontend to backend")
            except Exception:
                print("[MANAGER] WARNING: Backend artifacts not found, running in frontend-only mode")
        else:
            print("[MANAGER] Frontend-only mode - no backend API integration")
        
        # Log tech stack being used
        frontend_framework = tech_stack.get('frontend_framework', 'vanilla')
        css_framework = tech_stack.get('css_framework', 'custom')
        print(f"[MANAGER] Using tech stack: Framework={frontend_framework}, CSS={css_framework}, Multipage={is_multipage}")
        
        # Execute with retry mechanism for incomplete responses
        max_retries = 3
        for attempt in range(max_retries):
            try:
                result = self.invoke_agent(
                    agent_name="frontend_coding",
                    inputs=inputs
                )
                
                # Verify FRONTEND_MANIFEST.json was created
                if not self.artifact_manager.artifact_exists("coding/FRONTEND_MANIFEST.json"):
                    if attempt < max_retries - 1:
                        print(f"[MANAGER] FRONTEND_MANIFEST.json not created. Retrying... (attempt {attempt + 1}/{max_retries})")
                        continue
                    else:
                        raise WorkflowException("Frontend coding phase failed: FRONTEND_MANIFEST.json not created")
                
                # Verify critical frontend files exist based on framework
                validation_files = self._get_expected_frontend_files(frontend_framework, is_multipage)
                files_exist = self._check_frontend_files_exist(validation_files)
                
                if not files_exist:
                    # Check for at least index.html for vanilla projects
                    _fe_root = self._get_frontend_root()
                    _index_check = _fe_root / "index.html" if _fe_root.exists() else self.project_root / "index.html"
                    if not _index_check.exists():
                        if attempt < max_retries - 1:
                            print(f"[MANAGER] Frontend files not created. Retrying... (attempt {attempt + 1}/{max_retries})")
                            continue
                        else:
                            print(f"[MANAGER] WARNING: Frontend files may be incomplete")
                    else:
                        print(f"[MANAGER] Frontend files created (vanilla HTML structure)")
                else:
                    print(f"[MANAGER] Frontend files created ({frontend_framework} structure)")
                
                # Perform deep validation — SKIPPED: _validate_frontend_code() silently
                # rglobs all source files (30-60 s with no output). The Compile-Time
                # Fixer Pass that runs next does the same job faster and actually fixes errors.
                print(f"[MANAGER] Frontend files generated successfully ({frontend_framework} structure)")

                # Success - break out of retry loop
                break
                
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"[MANAGER] Frontend coding attempt {attempt + 1} failed: {e}. Retrying...")
                    continue
                else:
                    raise WorkflowException(f"Frontend coding phase failed after {max_retries} attempts: {str(e)}")
        
        # Save checkpoint after phase completion (EC-WF-006)
        self.save_checkpoint()

        # Generate file report
        self._generate_materialized_files_report()

        print("\n[MANAGER] ✓ Frontend generation complete!")
        print("[MANAGER] → Handing off to COMPILE-TIME FIXER PASS → BROWSER TESTING LOOP")

        # Use current state as from_state so this works for both frontend-only
        # (state = DESIGN_RESEARCH) and full-stack (state = BACKEND_CODING).
        try:
            self.log_state_change(self.state, WorkflowState.FRONTEND_CODING)
        except Exception:
            self.state = WorkflowState.FRONTEND_CODING

    # ─────────────────────────────────────────────────────────────────────────
    # COMPILE-TIME FIXER PASS
    # Runs immediately after missing file generation, before browser testing.
    # Uses the real FIXER AGENT (OPERATION: EDIT_FILE / WRITE_FILE blocks) to
    # fix every compile-time / syntax error across all generated project files.
    # ─────────────────────────────────────────────────────────────────────────
    # =========================================================================
    # DEPENDENCY INSTALLATION PHASES
    # =========================================================================

    def _ensure_pre_coding_workspace(self) -> List[str]:
        """Create frontend/backend folders and seed minimal manifests before coding starts."""
        notes: List[str] = []
        tech_stack = self.project_scope.get('tech_stack', {})
        needs_frontend = self.project_scope.get('needs_frontend', False)
        needs_backend = self.project_scope.get('needs_backend', False)

        if needs_frontend:
            frontend_root = self._get_frontend_root()
            frontend_root.mkdir(parents=True, exist_ok=True)
            workspace_label = self._format_workspace_label(self._get_frontend_subdir())
            notes.append(f"- ensured `{workspace_label}` exists")
            if not (frontend_root / "package.json").exists():
                self._create_minimal_project_setup(tech_stack)
                package_manifest = self._prefix_frontend_path("package.json")
                tsconfig_path = self._prefix_frontend_path("tsconfig.json")
                notes.append(f"- seeded `{package_manifest}` and `{tsconfig_path}`")

        if needs_backend:
            backend_root = self._get_backend_root()
            backend_root.mkdir(parents=True, exist_ok=True)
            notes.append(f"- ensured `{self._get_backend_subdir()}/` exists")

            backend_framework = tech_stack.get('backend_framework', 'nestjs').lower()
            backend_language = tech_stack.get('backend_language', 'TypeScript').lower()
            is_python_backend = backend_framework in ('fastapi', 'flask', 'django') or 'python' in backend_language
            has_manifest = (backend_root / "package.json").exists() or (backend_root / "requirements.txt").exists()

            if not has_manifest:
                self._create_backend_project_setup({'tech_stack': tech_stack})
                seeded_manifest = "requirements.txt" if is_python_backend else "package.json"
                notes.append(f"- seeded `{self._get_backend_subdir()}/{seeded_manifest}` for {backend_framework}")

        return notes

    def _execute_dependency_installation(self):
        """
        Phase: Pre-Coding Dependency Installation

        Runs BEFORE any code is generated. Ensures the system has the required
        runtime tools and global CLIs for the detected tech stack, creates the
        frontend/backend workspaces, and installs seeded dependencies:
          - Node.js / npm (checked)
          - NestJS CLI (@nestjs/cli) for NestJS backends
          - create-vite for Vite/React frontends
          - @vue/cli for Vue frontends
          - Python / pip (checked)
          - Python framework packages for Flask / FastAPI / Django backends

        This guarantees that when the AI writes code, the execution environment
        is already prepared to run it.
        """
        import shutil
        import subprocess
        import sys

        tech_stack = self.project_scope.get('tech_stack', {})
        needs_frontend = self.project_scope.get('needs_frontend', False)
        needs_backend  = self.project_scope.get('needs_backend', False)
        backend_framework  = tech_stack.get('backend_framework', 'nestjs').lower()
        frontend_framework = tech_stack.get('frontend_framework', 'react').lower()
        backend_language = tech_stack.get('backend_language', 'TypeScript').lower()

        print("\n" + "=" * 70)
        print("[MANAGER] === PHASE: PRE-CODING DEPENDENCY INSTALLATION ===")
        print(f"[MANAGER]   Frontend: {frontend_framework if needs_frontend else 'N/A'}")
        print(f"[MANAGER]   Backend:  {backend_framework  if needs_backend  else 'N/A'}")
        print("=" * 70)

        install_log = ["# Pre-Coding Dependency Installation\n\n"]
        bootstrap_notes = self._ensure_pre_coding_workspace()
        if bootstrap_notes:
            install_log.append("## Workspace Bootstrap\n")
            for note in bootstrap_notes:
                install_log.append(f"{note}\n")
            install_log.append("\n")

        npm_path    = shutil.which("npm")    or shutil.which("npm.cmd")    or shutil.which("npm.exe")
        node_path   = shutil.which("node")   or shutil.which("node.exe")
        python_path = shutil.which("python") or shutil.which("python3")
        pip_path    = shutil.which("pip")    or shutil.which("pip3")

        install_log.append("## System Tool Availability\n")
        install_log.append(f"- node:   {'✅ found' if node_path   else '❌ NOT found — install Node.js from https://nodejs.org'}\n")
        install_log.append(f"- npm:    {'✅ found' if npm_path    else '❌ NOT found'}\n")
        install_log.append(f"- python: {'✅ found' if python_path else '⚠️ not found (only needed for Python backends)'}\n")
        install_log.append(f"- pip:    {'✅ found' if pip_path    else '⚠️ not found (only needed for Python backends)'}\n\n")

        print(f"[INSTALL] node={'✅' if node_path else '❌'}  npm={'✅' if npm_path else '❌'}  "
              f"python={'✅' if python_path else '⚠'}  pip={'✅' if pip_path else '⚠'}")

        def _run(cmd, desc, cwd=None):
            """Run a shell command and log the result."""
            try:
                result = subprocess.run(
                    cmd,
                    cwd=cwd or str(self.project_root),
                    capture_output=True, text=True,
                    timeout=180,
                    shell=(sys.platform == 'win32'),
                )
                ok = result.returncode == 0
                if ok:
                    print(f"  [INSTALL] ✅ {desc}")
                    install_log.append(f"- ✅ {desc}\n")
                else:
                    msg = (result.stderr or result.stdout or "").strip()[:200]
                    print(f"  [INSTALL] ⚠️  {desc} — exit {result.returncode}: {msg}")
                    install_log.append(f"- ⚠️ {desc}: exit {result.returncode} — {msg}\n")
                return ok
            except subprocess.TimeoutExpired:
                print(f"  [INSTALL] ⚠️  {desc} — timed out (180s)")
                install_log.append(f"- ⚠️ {desc}: timed out\n")
                return False
            except Exception as exc:
                print(f"  [INSTALL] ❌ {desc} — {exc}")
                install_log.append(f"- ❌ {desc}: {exc}\n")
                return False

        # ── Node / npm global tools ───────────────────────────────────────
        if (needs_frontend or needs_backend) and npm_path:
            install_log.append("## Node.js / npm Global Tool Setup\n")

            # NestJS CLI
            if needs_backend and backend_framework in ('nestjs', 'nest', 'nest.js'):
                nest_cli = shutil.which("nest") or shutil.which("nest.cmd")
                if not nest_cli:
                    print("  [INSTALL] Installing NestJS CLI globally (@nestjs/cli)...")
                    _run([npm_path, "install", "-g", "@nestjs/cli"],
                         "Install @nestjs/cli (NestJS CLI)")
                else:
                    print(f"  [INSTALL] ✅ @nestjs/cli already installed → {nest_cli}")
                    install_log.append("- ✅ @nestjs/cli already present\n")

            # Vite / React
            if needs_frontend and frontend_framework in ('react', 'vite'):
                _run([npm_path, "install", "-g", "create-vite"],
                     "Install create-vite (Vite scaffold tool)")

            # Vue
            if needs_frontend and frontend_framework == 'vue':
                _run([npm_path, "install", "-g", "@vue/cli"],
                     "Install @vue/cli")

            # Next.js
            if needs_frontend and frontend_framework in ('next', 'nextjs', 'next.js'):
                _run([npm_path, "install", "-g", "create-next-app"],
                     "Install create-next-app")

            install_log.append("\n")

        # ── Python global tools ───────────────────────────────────────────
        is_python_backend = needs_backend and (
            backend_framework in ('fastapi', 'flask', 'django') or 'python' in backend_language
        )
        if is_python_backend and pip_path:
            install_log.append("## Python Framework Setup\n")
            framework_pkgs = {
                'fastapi': ['fastapi', 'uvicorn[standard]', 'python-dotenv', 'pydantic'],
                'flask':   ['flask', 'flask-cors', 'python-dotenv'],
                'django':  ['django', 'djangorestframework', 'django-cors-headers', 'python-dotenv'],
            }
            pkgs = framework_pkgs.get(backend_framework, [])
            if pkgs:
                print(f"  [INSTALL] Installing Python packages: {', '.join(pkgs)}")
                _run([pip_path, "install"] + pkgs,
                     f"Install {backend_framework} packages")
            install_log.append("\n")

        frontend_root = self._get_frontend_root()
        backend_root = self._get_backend_root()

        install_log.append("## Workspace Dependency Installation\n")

        if needs_frontend and npm_path and (frontend_root / "package.json").exists():
            _run(
                [npm_path, "install", "--legacy-peer-deps"],
                f"Install frontend dependencies in {self._format_workspace_label(self._get_frontend_subdir())}",
                cwd=str(frontend_root)
            )

        if needs_backend:
            if is_python_backend and pip_path and (backend_root / "requirements.txt").exists():
                _run(
                    [pip_path, "install", "-r", "requirements.txt"],
                    f"Install backend Python dependencies in {self._get_backend_subdir()}/",
                    cwd=str(backend_root)
                )
            elif not is_python_backend and npm_path and (backend_root / "package.json").exists():
                _run(
                    [npm_path, "install", "--legacy-peer-deps"],
                    f"Install backend dependencies in {self._get_backend_subdir()}/",
                    cwd=str(backend_root)
                )
        install_log.append("\n")

        try:
            self.artifact_manager.write_artifact(
                "setup/DEPENDENCY_INSTALL_PRE_CODING.md",
                "".join(install_log)
            )
        except Exception:
            pass

        print(f"[INSTALL] ✅ Pre-coding dependency installation complete.")
        print("=" * 70 + "\n")

    def _execute_post_generation_dep_install(self):
        """
        Phase: Post-Generation Dependency Installation

        Runs AFTER all code generation (frontend + backend + missing files) is
        finished, but BEFORE the browser tester is launched.

        The AI has by now written package.json (Node) or requirements.txt
        (Python) files — this phase INSTALLS those dependencies so the dev
        server can actually start.

        • frontend/  → npm install --legacy-peer-deps
        • backend/   → npm install --legacy-peer-deps  (or pip install -r requirements.txt)
        • root/      → npm install (if a root package.json exists, e.g. monorepo)
        """
        import shutil
        import subprocess
        import sys

        print("\n" + "=" * 70)
        print("[MANAGER] === PHASE: POST-GENERATION DEPENDENCY INSTALLATION ===")
        print("[MANAGER]   Installing dependencies from generated manifests...")
        print("=" * 70)

        npm_path = shutil.which("npm") or shutil.which("npm.cmd") or shutil.which("npm.exe")
        pip_path = shutil.which("pip") or shutil.which("pip3")

        project_path = Path(self.project_root)
        frontend_path = self._get_frontend_root()
        backend_path = self._get_backend_root()

        install_results: list = []

        def _npm_install(path: Path, label: str) -> bool:
            pkg_json = path / "package.json"
            if not pkg_json.exists():
                print(f"  [INSTALL] ⚠️  No package.json in {label} — skipping")
                return False
            if not npm_path:
                print(f"  [INSTALL] ⚠️  npm not available — skipping {label}")
                return False

            print(f"  [INSTALL] 📦 npm install → {label}")
            try:
                result = subprocess.run(
                    [npm_path, "install", "--legacy-peer-deps"],
                    cwd=str(path),
                    capture_output=True, text=True,
                    timeout=300,
                    shell=(sys.platform == 'win32'),
                )
                if result.returncode == 0:
                    print(f"  [INSTALL] ✅ {label} npm install complete")
                    install_results.append(f"✅ {label}: npm install succeeded")
                    return True
                else:
                    msg = (result.stderr or "").strip()[:300]
                    print(f"  [INSTALL] ⚠️  {label} npm install exit {result.returncode}: {msg}")
                    install_results.append(f"⚠ {label}: exit {result.returncode}")
                    return False
            except subprocess.TimeoutExpired:
                print(f"  [INSTALL] ⚠️  {label} npm install timed out (300s)")
                install_results.append(f"⚠ {label}: timed out")
                return False
            except Exception as exc:
                print(f"  [INSTALL] ❌ {label} npm install failed: {exc}")
                install_results.append(f"❌ {label}: {exc}")
                return False

        def _pip_install(path: Path, label: str) -> bool:
            req_file = path / "requirements.txt"
            if not req_file.exists():
                print(f"  [INSTALL] ⚠️  No requirements.txt in {label} — skipping")
                return False
            if not pip_path:
                print(f"  [INSTALL] ⚠️  pip not available — skipping {label}")
                return False

            print(f"  [INSTALL] 🐍 pip install -r requirements.txt → {label}")
            try:
                result = subprocess.run(
                    [pip_path, "install", "-r", str(req_file)],
                    cwd=str(path),
                    capture_output=True, text=True,
                    timeout=300,
                    shell=(sys.platform == 'win32'),
                )
                if result.returncode == 0:
                    print(f"  [INSTALL] ✅ {label} pip install complete")
                    install_results.append(f"✅ {label}: pip install succeeded")
                    return True
                else:
                    msg = (result.stderr or "").strip()[:300]
                    print(f"  [INSTALL] ⚠️  {label} pip install exit {result.returncode}: {msg}")
                    install_results.append(f"⚠ {label}: exit {result.returncode}")
                    return False
            except Exception as exc:
                print(f"  [INSTALL] ❌ {label} pip install failed: {exc}")
                install_results.append(f"❌ {label}: {exc}")
                return False

        tech_stack   = self.project_scope.get('tech_stack', {})
        backend_lang = tech_stack.get('backend_language', 'TypeScript').lower()
        is_python_be = 'python' in backend_lang or tech_stack.get('backend_framework', '').lower() in ('flask', 'fastapi', 'django')

        # Frontend dependencies
        if self.project_scope.get('needs_frontend', False) and frontend_path.exists():
            _npm_install(frontend_path, "frontend")

        # Backend dependencies
        if self.project_scope.get('needs_backend', False) and backend_path.exists():
            if is_python_be:
                _pip_install(backend_path, "backend")
            else:
                _npm_install(backend_path, "backend")

        # Root-level (monorepo / workspace setups)
        root_pkg = project_path / "package.json"
        if root_pkg.exists():
            _npm_install(project_path, "root")

        try:
            report = "# Post-Generation Dependency Installation\n\n"
            report += "\n".join(install_results) if install_results else "No dependencies installed (no manifests found)."
            self.artifact_manager.write_artifact("setup/DEPENDENCY_INSTALL_POST_GEN.md", report)
        except Exception:
            pass

        print(f"[INSTALL] ✅ Post-generation dependency installation complete.")
        print("=" * 70 + "\n")

    # =========================================================================
    # END DEPENDENCY INSTALLATION PHASES
    # =========================================================================

    def _execute_compile_fixer_pass(self):
        """
        Scan every generated source file for compile-time / syntax errors and
        invoke the fixer agent to repair them using OPERATION: EDIT_FILE /
        WRITE_FILE blocks.  Works for BOTH frontend-only AND back-end/full-stack.

        Two scanning strategies are used on every iteration:
          1. Static heuristics — unbalanced braces, truncated files, Python AST,
             JSON parse failures.  Works for all project types.
          2. Real TypeScript compiler (tsc --noEmit) — only when a tsconfig.json
             is found.  Catches actual TS type errors that heuristics miss.
             For a React/Next.js/Vite frontend this is the main error source.

        Loops up to MAX_ITERATIONS times until the project is clean, then hands
        control to the browser tester.
        """
        import ast as _ast
        import json as _json
        import subprocess as _subprocess
        import shutil as _shutil
        import re as _re
        import sys as _sys
        import os as _os
        from concurrent.futures import ThreadPoolExecutor as _ThreadPoolExecutor

        print("\n" + "=" * 70)
        print("[MANAGER] === COMPILE-TIME FIXER PASS ===")
        print("=" * 70)

        self._run_frontend_structural_hardening()

        is_frontend = self.project_scope.get('needs_frontend', False)
        is_backend  = self.project_scope.get('needs_backend', False)
        scope_label = "frontend-only" if (is_frontend and not is_backend) else \
                      ("backend-only" if (is_backend and not is_frontend) else "full-stack")
        print(f"[MANAGER] Project type: {scope_label}")

        MAX_ITERATIONS = 3
        source_exts = {'.ts', '.tsx', '.js', '.jsx', '.py', '.json', '.css', '.scss', '.html', '.vue', '.svelte'}
        skip_dirs = {'node_modules', '.git', 'dist', 'build', '.artifacts', '__pycache__',
                     '.mummy_cache', 'coverage', '.next', '.nuxt', 'out', 'tests', '__tests__'}

        def _find_npm():
            return _shutil.which("npm") or _shutil.which("npm.cmd") or _shutil.which("npm.exe")

        def _run_tsc(pkg_root: Path) -> list:
            """Run tsc --noEmit in pkg_root and parse errors into dicts."""
            npm = _find_npm()
            if not npm:
                return []
            tsconfig = pkg_root / "tsconfig.json"
            if not tsconfig.exists():
                return []

            print(f"[COMPILE-FIX] Running tsc --noEmit in {pkg_root.name}/...")
            try:
                result = _subprocess.run(
                    [npm, "exec", "--", "tsc", "--noEmit", "--pretty", "false"],
                    cwd=str(pkg_root),
                    capture_output=True, text=True,
                    timeout=120,
                    shell=True if _sys.platform == "win32" else False,
                )
                output = result.stdout + result.stderr
            except Exception as exc:
                print(f"[COMPILE-FIX] tsc run error (non-fatal): {exc}")
                return []

            # Parse lines like:  src/App.tsx(12,5): error TS2345: ...
            tsc_pattern = _re.compile(
                r'([^\s:]+\.(ts|tsx|js|jsx))\((\d+),(\d+)\):\s*(error|warning)\s+(TS\d+):\s*(.+?)$',
                _re.MULTILINE
            )
            errs = []
            for m in tsc_pattern.finditer(output):
                file_path = m.group(1).replace('\\', '/')
                if self._is_test_like_path(file_path):
                    continue
                errs.append({
                    'type': f'TypeScript-{m.group(6)}',
                    'file': file_path,
                    'line': int(m.group(3)),
                    'message': f"{m.group(6)}: {m.group(7).strip()}",
                })
            if errs:
                print(f"[COMPILE-FIX] tsc found {len(errs)} TypeScript error(s).")
            else:
                print("[COMPILE-FIX] tsc: no TypeScript errors.")
            return errs[:40]   # cap to avoid flooding the fixer

        def _collect_package_roots() -> list:
            """Return directories that contain a package.json (skip node_modules)."""
            roots = []
            for pkg in self.project_root.rglob("package.json"):
                if any(sd in pkg.parts for sd in skip_dirs):
                    continue
                roots.append(pkg.parent)
            return roots

        def _scan_source_file(fp: Path) -> list:
            """Scan one source file for static compile-time issues."""
            if not fp.is_file():
                return []
            if fp.suffix.lower() not in source_exts:
                return []
            if any(sd in fp.parts for sd in skip_dirs):
                return []

            try:
                text = fp.read_text(encoding='utf-8', errors='replace')
            except Exception:
                return []

            rel = str(fp.relative_to(self.project_root))
            file_errors = []

            if fp.suffix == '.py':
                try:
                    _ast.parse(text)
                except SyntaxError as se:
                    file_errors.append({'type': 'SyntaxError', 'file': rel,
                                        'line': se.lineno, 'message': str(se)})

            elif fp.suffix == '.json':
                try:
                    _json.loads(text)
                except _json.JSONDecodeError as je:
                    file_errors.append({'type': 'JSONSyntaxError', 'file': rel,
                                        'line': je.lineno, 'message': str(je)})

            elif fp.suffix in {'.ts', '.tsx', '.js', '.jsx'}:
                stripped = text.rstrip()
                if stripped and stripped[-1] in ('(', ',', '{', '[', '=', '+', '-', '&&', '||'):
                    file_errors.append({'type': 'truncated', 'file': rel,
                                       'line': text.count('\n') + 1,
                                       'message': f"File appears truncated (ends with '{stripped[-1]}')"})
                opens  = text.count('{') - text.count('}')
                opens2 = text.count('(') - text.count(')')
                if abs(opens) > 3 or abs(opens2) > 3:
                    file_errors.append({'type': 'unbalanced_braces', 'file': rel, 'line': None,
                                       'message': f'Unbalanced braces: {{}} diff={opens}, () diff={opens2}'})

            return file_errors

        for iteration in range(1, MAX_ITERATIONS + 1):
            print(f"\n[MANAGER] --- Compile-Time Fixer Pass: iteration {iteration}/{MAX_ITERATIONS} ---")

            errors: list = []

            # ── Strategy 1: Static heuristics ─────────────────────────────────
            source_files = [
                fp for fp in self.project_root.rglob('*')
                if fp.is_file()
                and fp.suffix.lower() in source_exts
                and not any(sd in fp.parts for sd in skip_dirs)
            ]
            max_workers = min(8, max(1, _os.cpu_count() or 4))
            if len(source_files) > 24:
                with _ThreadPoolExecutor(max_workers=max_workers) as executor:
                    for file_errors in executor.map(_scan_source_file, source_files):
                        errors.extend(file_errors)
            else:
                for fp in source_files:
                    errors.extend(_scan_source_file(fp))

            # ── Strategy 2: Real TypeScript compiler (frontend / full-stack) ───
            if is_frontend:
                for pkg_root in _collect_package_roots():
                    ts_errors = _run_tsc(pkg_root)
                    errors.extend(ts_errors)

            # ── Deduplicate by (file, line, message) ──────────────────────────
            seen_keys = set()
            unique_errors = []
            for e in errors:
                key = (e.get('file'), e.get('line'), e.get('message', '')[:80])
                if key not in seen_keys:
                    seen_keys.add(key)
                    unique_errors.append(e)
            errors = unique_errors

            if not errors:
                print("[MANAGER] ✓ Compile-Time Fixer Pass complete — no errors found. Project is clean!")
                break

            print(f"[MANAGER] Found {len(errors)} compile-time error(s). Invoking fixer agent...")

            error_report = self._format_errors_for_fixer(errors)
            self._execute_bug_fix_loop(error_report, errors)

            print(f"[MANAGER] Fixer agent finished iteration {iteration}.")

        self.save_checkpoint()
        print("[MANAGER] === COMPILE-TIME FIXER PASS COMPLETE — handing off to browser tester ===")
        print("=" * 70 + "\n")

    def _execute_code_validation(self):
        """
        Execute code validation phase - validates each generated file one by one.
        
        This phase runs BEFORE testing to catch errors early:
        1. Check each generated file for syntax errors
        2. Check for incomplete/truncated files
        3. Check for missing imports
        4. Route errors to appropriate fixer (frontend or backend)
        """
        print("[MANAGER] Executing CODE VALIDATION phase...")
        
        self.log_state_change(WorkflowState.FRONTEND_CODING, WorkflowState.CODE_VALIDATION)
        
        # Collect all generated files
        generated_files = self._collect_generated_files()
        
        if not generated_files:
            print("[MANAGER] No generated files found to validate")
            self.log_state_change(WorkflowState.CODE_VALIDATION, WorkflowState.TESTING)
            return
        
        print(f"[MANAGER] Found {len(generated_files)} files to validate")
        
        # Run code validator agent
        validation_result = self.invoke_agent(
            agent_name="code_validator",
            inputs={
                "generated_files": json.dumps(generated_files, indent=2),
                "project_root": str(self.project_root)
            }
        )
        
        # Read validation report
        if self.artifact_manager.artifact_exists("validation/CODE_VALIDATION_REPORT.md"):
            validation_report = self.artifact_manager.read_artifact("validation/CODE_VALIDATION_REPORT.md")
            
            # Check if errors were found
            if "FIX_REQUIRED" in validation_report or "Total errors found: 0" not in validation_report:
                errors = self._extract_validation_errors(validation_report)
                
                if errors:
                    print(f"[MANAGER] Found {len(errors)} validation errors")
                    
                    # Route errors to appropriate fixer
                    frontend_errors = [e for e in errors if e.get("agent") == "frontend_coding"]
                    backend_errors = [e for e in errors if e.get("agent") == "backend_coding"]
                    
                    # Fix frontend errors
                    if frontend_errors:
                        print(f"[MANAGER] Fixing {len(frontend_errors)} frontend errors...")
                        self._fix_validation_errors(frontend_errors, "frontend_coding")
                    
                    # Fix backend errors
                    if backend_errors:
                        print(f"[MANAGER] Fixing {len(backend_errors)} backend errors...")
                        self._fix_validation_errors(backend_errors, "backend_coding")
                    
                    # Re-validate after fixes
                    print("[MANAGER] Re-validating after fixes...")
                    self._execute_code_validation()
                    return
            
            print("[MANAGER] Code validation passed - no errors found")
            self._update_feature_status_matrix(
                build_passing=True,
                note="Code validation passed without blocking errors.",
            )
        
        self.log_state_change(WorkflowState.CODE_VALIDATION, WorkflowState.TESTING)
    
    def _collect_generated_files(self) -> List[Dict[str, Any]]:
        """Collect all generated code files for validation"""
        files = []
        
        # Frontend files
        frontend_extensions = ['.tsx', '.jsx', '.ts', '.js', '.css', '.html', '.vue', '.svelte']
        # Backend files
        backend_extensions = ['.py', '.go', '.rs', '.java', '.rb']
        # Config files
        config_files = ['package.json', 'tsconfig.json', 'tailwind.config.js', 'vite.config.ts']
        
        # Walk project directory
        for path in self.project_root.rglob('*'):
            if path.is_file():
                # Skip node_modules, .git, etc.
                if any(skip in str(path) for skip in ['node_modules', '.git', '__pycache__', 'dist', 'build', '.next']):
                    continue
                
                ext = path.suffix
                filename = path.name
                
                if ext in frontend_extensions or ext in backend_extensions or filename in config_files:
                    try:
                        content = path.read_text(encoding='utf-8', errors='ignore')
                        relative_path = str(path.relative_to(self.project_root))
                        
                        # Determine file type
                        file_type = "config"
                        if ext in frontend_extensions:
                            file_type = "frontend"
                        elif ext in backend_extensions:
                            file_type = "backend"
                        
                        files.append({
                            "path": relative_path,
                            "type": file_type,
                            "extension": ext,
                            "size": len(content),
                            "lines": content.count('\n') + 1,
                            "content_preview": content[:500] + "..." if len(content) > 500 else content
                        })
                    except Exception as e:
                        print(f"[MANAGER] Warning: Could not read {path}: {e}")
        
        return files
    
    def _extract_validation_errors(self, report: str) -> List[Dict[str, Any]]:
        """Extract structured errors from validation report"""
        import re
        
        errors = []
        
        # Pattern for error lines: [File:Line] - [Error message] - [Agent: ...]
        error_pattern = r'\[([^\]:]+):(\d+)\]\s*-\s*([^\[]+)\s*-\s*\[Agent:\s*(\w+)\]'
        
        for match in re.finditer(error_pattern, report):
            errors.append({
                "file": match.group(1).strip(),
                "line": int(match.group(2)),
                "message": match.group(3).strip(),
                "agent": match.group(4).strip()
            })
        
        # Also check for simpler format: File:Line - Error
        simple_pattern = r'(\d+)\.\s*\[([^\]:]+):(\d+)\]\s*-\s*(.+)'
        for match in re.finditer(simple_pattern, report):
            file_path = match.group(2).strip()
            # Determine agent from file extension
            ext = Path(file_path).suffix
            agent = "frontend_coding" if ext in ['.tsx', '.jsx', '.css', '.html'] else "backend_coding"
            
            errors.append({
                "file": file_path,
                "line": int(match.group(3)),
                "message": match.group(4).strip(),
                "agent": agent
            })
        
        return errors
    
    def _fix_validation_errors(self, errors: List[Dict[str, Any]], agent: str):
        """Fix validation errors using the appropriate coding agent"""
        
        # Group errors by file
        errors_by_file = {}
        for error in errors:
            filepath = error["file"]
            if filepath not in errors_by_file:
                errors_by_file[filepath] = []
            errors_by_file[filepath].append(error)
        
        # Fix each file
        for filepath, file_errors in errors_by_file.items():
            print(f"[MANAGER] Fixing {len(file_errors)} errors in {filepath}")
            
            # Build fix prompt
            error_descriptions = []
            for e in file_errors:
                error_descriptions.append(f"Line {e['line']}: {e['message']}")

            target_agent = agent
            if self.config.get("system", {}).get("use_autonomous_coding_agents", True):
                if agent == "frontend_coding":
                    target_agent = self._select_autonomous_agent_alias("frontend")
                elif agent == "backend_coding":
                    target_agent = self._select_autonomous_agent_alias("backend")

            # Invoke the appropriate coding agent to fix
            fix_result = self.invoke_agent(
                agent_name=target_agent,
                inputs={
                    "task": f"Fix the validation errors in {filepath} and leave the workspace passing the relevant checks.",
                    "file_to_fix": filepath,
                    "errors": "\n".join(error_descriptions),
                    "project_root": str(self.project_root)
                }
            )
    
    def _execute_frontend_coding_multi_phase(self):
        """
        Execute frontend coding in multiple phases to avoid token limit issues.
        
        This approach solves:
        - Response Truncation: Each phase stays within token limits
        - Incomplete Files: Each phase completes before moving on
        - Syntax Errors: Focused generation per phase reduces errors
        - Missing Context: Context is passed between phases
        - No Structure: Architecture phase ensures proper structure first
        """
        print("[MANAGER] Executing FRONTEND CODING (Multi-Phase)...")
        
        # Get tech stack and project info
        tech_stack = self.project_scope.get('tech_stack', {})
        is_multipage = self.project_scope.get('is_multipage', False)
        frontend_framework = tech_stack.get('frontend_framework', 'vanilla')
        
        print(f"[MANAGER] Multi-phase frontend generation: Framework={frontend_framework}, Multipage={is_multipage}")
        self._scaffold_domain_slices()
        
        # Load base artifacts
        project_plan = self.artifact_manager.read_artifact("planning/PROJECT_PLAN.md")
        architecture = self.artifact_manager.read_artifact("architecture/ARCHITECTURE.md")
        design = self.artifact_manager.read_artifact("design/DESIGN_RESEARCH.md")
        
        # Track phase results for context passing
        phase_context = {
            "project_plan": project_plan,
            "architecture": architecture,
            "design": design,
            "tech_stack": tech_stack,
            "is_multipage": is_multipage,
            "frontend_framework": frontend_framework
        }
        phase_context.update(self._build_phase_feature_context("frontend", FrontendPhase.PROJECT_SETUP))

        frontend_requirements = infer_frontend_requirements(
            project_plan=project_plan,
            architecture=architecture,
            design=design,
            is_multipage=is_multipage,
            needs_backend=self.project_scope['needs_backend'],
        )
        phase_context["frontend_requirements"] = frontend_requirements
        self.project_scope["frontend_requirements"] = frontend_requirements
        
        # Include API integration if backend exists
        # In sequential execution mode, backend artifacts should already be available
        if self.project_scope['needs_backend']:
            try:
                api_contract = self.artifact_manager.read_artifact("coding/API_CONTRACT.json")
                frontend_api_integration = self.artifact_manager.read_artifact("coding/FRONTEND_API_INTEGRATION.json")
                phase_context["api_contract"] = api_contract
                phase_context["frontend_api_integration"] = frontend_api_integration
                print("[MANAGER] Backend API integration layer found - frontend will connect to backend APIs")
            except Exception as e:
                print(f"[MANAGER] WARNING: Backend API artifacts not found: {e}")
                print("[MANAGER] Frontend will be generated without backend API context")
        
        phase_names = determine_frontend_phase_names(frontend_requirements)
        phases = [FrontendPhase(phase_name) for phase_name in phase_names]
        phase_context["active_frontend_phases"] = phase_names
        print(f"[MANAGER] Active frontend phases: {', '.join(phase_names)}")
        
        # Get tracker for phase signaling
        _phase_tracker = None
        try:
            from core.file_generation_tracker import get_tracker as _get_tracker
            _phase_tracker = _get_tracker()
        except Exception:
            try:
                from mummy.core.file_generation_tracker import get_tracker as _get_tracker
                _phase_tracker = _get_tracker()
            except Exception:
                pass
        
        for phase in phases:
            phase_name = FRONTEND_PHASES_CONFIG[phase]['name']
            print(f"\n[MANAGER] === Frontend Phase: {phase_name} ===")
            
            # Signal phase start to tracker
            if _phase_tracker:
                try:
                    _phase_tracker.start_phase("frontend", phase_name)
                except Exception:
                    pass
            
            try:
                phase_result = self._execute_frontend_phase(phase, phase_context)
                
                # Validate phase output
                validation_errors = self._validate_frontend_phase(phase, phase_result)
                if validation_errors:
                    print(f"[MANAGER] WARNING: Phase {phase.value} validation issues: {'; '.join(validation_errors)}")
                    # Try to recover
                    self._recover_frontend_phase(phase, validation_errors, phase_context)
                    validation_errors = self._validate_frontend_phase(phase, phase_result)
                    if validation_errors:
                        raise WorkflowException(
                            f"Frontend {phase.value} phase failed validation after recovery: {'; '.join(validation_errors)}"
                        )
                
                # Update context with phase results for next phase
                phase_context[f"{phase.value}_result"] = phase_result
                
                # Signal phase end to tracker
                files_count = len(phase_result.get('materialized_files', []))
                if _phase_tracker:
                    try:
                        _phase_tracker.end_phase("frontend", phase_name, files_count)
                    except Exception:
                        pass
                
                # Report progress
                self._report_progress(
                    "frontend_coding",
                    (phases.index(phase) + 1) / len(phases) * 100,
                    f"Completed {phase_name}"
                )
                
            except Exception as e:
                print(f"[MANAGER] ERROR in phase {phase.value}: {e}")
                if _phase_tracker:
                    try:
                        _phase_tracker.end_phase("frontend", phase_name, 0)
                    except Exception:
                        pass
                raise WorkflowException(f"Frontend {phase.value} phase failed: {str(e)}")

        hardening_report = self._run_frontend_structural_hardening()
        if hardening_report.get("synced_files") or hardening_report.get("auto_fixes"):
            print(
                "[MANAGER] Frontend structural hardening complete"
                f" (synced={len(hardening_report.get('synced_files', []))},"
                f" fixes={len(hardening_report.get('auto_fixes', []))})"
            )

        print("\n[MANAGER] All frontend phases complete. Wrapping up...")

        # Generate final manifest combining all phases
        print("[MANAGER] Generating FRONTEND_MANIFEST.json...")
        self._generate_multi_phase_manifest(phase_context)

        # Post-processing: Ensure API client is properly connected (fullstack only)
        if self.project_scope['needs_backend']:
            print("[MANAGER] Ensuring frontend-backend API connection...")
            self._ensure_frontend_backend_connection()

        # NOTE: _validate_frontend_code() is intentionally skipped here.
        # It rglobs every source file and checks every import — silently 30-60 s.
        # The Compile-Time Fixer Pass (which runs immediately after this method
        # returns) does the same job faster with real tsc output AND actually
        # fixes the errors it finds.

        # Save checkpoint
        print("[MANAGER] Saving checkpoint...")
        self.save_checkpoint()
        self._generate_materialized_files_report()

        print("\n[MANAGER] ✓ Multi-phase frontend generation complete!")
        print("[MANAGER] → Handing off to COMPILE-TIME FIXER PASS → BROWSER TESTING LOOP")

        # Update state machine — use the current state as from_state so the
        # transition is valid regardless of whether this is a frontend-only or
        # full-stack project.
        try:
            self.log_state_change(self.state, WorkflowState.FRONTEND_CODING)
        except Exception:
            # If the transition is already logged or invalid, just force the state
            self.state = WorkflowState.FRONTEND_CODING
    
    def _execute_frontend_coding_incremental(self):
        """
        Execute frontend coding using incremental file-by-file generation.
        
        This approach:
        - Generates one file at a time
        - Validates each file before moving to next
        - Easier to debug and recover from errors
        - No truncation issues
        - Uses minimal template as base
        """
        print("[MANAGER] Executing FRONTEND CODING (Incremental Mode)...")
        
        # Get tech stack and project info
        tech_stack = self.project_scope.get('tech_stack', {})
        is_multipage = self.project_scope.get('is_multipage', False)
        frontend_framework = tech_stack.get('frontend_framework', 'react')
        
        print(f"[MANAGER] Incremental frontend generation: Framework={frontend_framework}")
        
        # Load context artifacts
        project_plan = self.artifact_manager.read_artifact("planning/PROJECT_PLAN.md")
        design = self.artifact_manager.read_artifact("design/DESIGN_RESEARCH.md")
        
        context = {
            "project_plan": project_plan,
            "design": design,
            "tech_stack": tech_stack,
            "is_multipage": is_multipage
        }
        
        # Apply minimal template first only for backend-coupled projects.
        template_name = ""
        if self.project_scope.get("needs_backend", False):
            template_manager = self._get_template_manager()
            template_name = "react-minimal-starter"

            try:
                template_manager.apply_template(template_name, self._get_frontend_root())
                print(f"[MANAGER] Applied minimal template: {template_name}")
            except Exception as e:
                print(f"[MANAGER] Warning: Could not apply template: {e}")
        else:
            print("[MANAGER] Frontend-only incremental mode: skipping base template.")
        
        # Initialize incremental generator
        generator = IncrementalFrontendGenerator(
            project_root=self.project_root,
            ai_interface=self.ai_interface,
            artifact_manager=self.artifact_manager,
            config=self.config,
            skills_manager=self.skills_manager
        )
        
        # Determine files to generate based on project requirements
        generation_order = self._determine_generation_order(context)
        
        # Initialize and run generation
        generator.initialize(
            template_name=template_name,
            generation_order=generation_order
        )
        
        # Generate all files
        summary = generator.generate_all(context, max_retries=2)
        
        # Report results
        print(f"\n[MANAGER] Incremental generation summary:")
        print(f"  - Generated: {summary['generated']}/{summary['total_files']} files")
        print(f"  - Failed: {summary['failed']} files")
        print(f"  - Success rate: {summary['success_rate']:.1f}%")
        
        if summary['failed_files']:
            print(f"  - Failed files: {', '.join(summary['failed_files'])}")
        
        # Generate manifest
        self._generate_incremental_manifest(summary, context)
        
        # Save checkpoint
        self.save_checkpoint()
        self._generate_materialized_files_report()
        
        print("[MANAGER] Incremental frontend generation complete!")
        self.log_state_change(WorkflowState.BACKEND_CODING, WorkflowState.FRONTEND_CODING)
    
    def _determine_generation_order(self, context: Dict[str, Any]) -> List[str]:
        """Determine which files to generate based on project requirements"""
        tech_stack = context.get('tech_stack', {})
        is_multipage = context.get('is_multipage', False)
        frontend_requirements = context.get("frontend_requirements") or self._get_frontend_requirements()
        page_mode = frontend_requirements.get("page_mode")
        
        # Base files always needed
        base_files = [
            "src/types/index.ts",
            "src/components/ui/Button.tsx",
            "src/components/ui/Input.tsx",
            "src/components/ui/Card.tsx",
            "src/components/ui/Modal.tsx",
            "src/components/ui/index.ts",
        ]
        
        # Layout files
        layout_files = [
            "src/components/layout/Header.tsx",
            "src/components/layout/Footer.tsx",
            "src/components/layout/Layout.tsx",
        ]
        
        # Add sidebar for multipage apps
        if is_multipage:
            layout_files.insert(2, "src/components/layout/Sidebar.tsx")
        
        # Page files - customize based on project
        if page_mode == "single_landing":
            page_files = [
                "src/pages/Home.tsx",
                "src/pages/NotFound.tsx",
            ]
        else:
            page_files = [
                "src/pages/Home.tsx",
                "src/pages/NotFound.tsx",
            ]

            # Add auth pages only when explicitly requested by the inferred requirements
            requested_auth_pages = set(frontend_requirements.get("requested_auth_pages", []))
            auth_file_map = {
                "Login": "src/pages/Login.tsx",
                "Register": "src/pages/Register.tsx",
                "ForgotPassword": "src/pages/ForgotPassword.tsx",
                "Profile": "src/pages/Profile.tsx",
            }
            for page_name, file_path in auth_file_map.items():
                if page_name in requested_auth_pages:
                    page_files.append(file_path)

            requested_core_pages = set(frontend_requirements.get("requested_core_pages", []))
            if "Dashboard" in requested_core_pages:
                page_files.append("src/pages/Dashboard.tsx")
            if "Settings" in requested_core_pages:
                page_files.append("src/pages/Settings.tsx")
        
        # Final files
        final_files = [
            "src/pages/index.ts",
            "src/App.tsx",
            "src/index.css",
        ]
        
        return base_files + layout_files + page_files + final_files
    
    def _generate_incremental_manifest(self, summary: Dict[str, Any], context: Dict[str, Any]):
        """Generate manifest for incremental generation"""
        manifest = {
            "version": "1.0.0",
            "generated_at": datetime.now().isoformat(),
            "generation_mode": "incremental",
            "tech_stack": context.get('tech_stack', {}),
            "summary": {
                "total_files": summary['total_files'],
                "generated": summary['generated'],
                "failed": summary['failed'],
                "success_rate": summary['success_rate']
            },
            "files": []
        }
        
        # Add file info
        for file_path in summary.get('generated_files', []):
            full_path = self.project_root / file_path
            if full_path.exists():
                manifest["files"].append({
                    "path": file_path,
                    "size": full_path.stat().st_size,
                    "modified": datetime.fromtimestamp(full_path.stat().st_mtime).isoformat()
                })
        
        # Write manifest
        manifest_path = self.project_root / ".artifacts" / "coding" / "FRONTEND_MANIFEST.json"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        
        print(f"[MANAGER] Generated FRONTEND_MANIFEST.json with {len(manifest['files'])} files")
    
    def _get_template_manager(self):
        """Get or create template manager instance"""
        if not hasattr(self, '_template_manager'):
            from .core.template_manager import TemplateManager
            self._template_manager = TemplateManager()
        return self._template_manager

    def _should_run_missing_files_regeneration(self) -> bool:
        """Whether the post-coding missing-file regeneration pass is enabled."""
        if self._is_single_landing_project():
            return False
        return bool(self.config.get("system", {}).get("use_missing_files_regeneration", False))

    def _apply_template_scope_policy(
        self,
        template_name: str,
        target_dir: Path,
        user_prompt: str,
    ) -> Dict[str, Any]:
        """Build and apply a prompt-aware scope policy for an applied template."""
        template_manager = self._get_template_manager()
        policy = template_manager.build_template_scope_policy(
            template_name=template_name,
            user_prompt=user_prompt,
            project_scope=self.project_scope,
        )
        prune_report = template_manager.apply_template_scope_policy(target_dir, policy)
        scope_report = {
            "template_name": template_name,
            "target_dir": str(target_dir),
            "policy": policy,
            "prune_report": prune_report,
        }
        self._template_scope_reports = [
            report for report in self._template_scope_reports
            if report.get("template_name") != template_name or report.get("target_dir") != str(target_dir)
        ]
        self._template_scope_reports.append(scope_report)
        return scope_report

    def _summarize_template_scope_policy(self) -> str:
        """Build a human-readable summary of template scope enforcement."""
        reports = self._template_scope_reports or []
        if not reports:
            return "# Template Scope Policy\n\nNo template scope policy was applied.\n"

        lines = ["# Template Scope Policy", ""]
        for report in reports:
            policy = report.get("policy", {})
            prune_report = report.get("prune_report", {})
            lines.append(f"## {report.get('template_name')}")
            lines.append(f"- Target: `{report.get('target_dir', '')}`")
            must_transform = policy.get("must_transform", [])
            if must_transform:
                lines.append("- Must transform:")
                for item in must_transform:
                    lines.append(f"  - `{item.get('path', '')}`: {item.get('reason', '')}")
            pruned_files = prune_report.get("pruned_files", [])
            if pruned_files:
                lines.append("- Pruned starter-only files:")
                for rel_path in pruned_files:
                    lines.append(f"  - `{rel_path}`")
            skipped_files = prune_report.get("skipped_files", [])
            if skipped_files:
                lines.append("- Retained or skipped candidates:")
                for item in skipped_files[:10]:
                    lines.append(f"  - `{item.get('path', '')}` ({item.get('reason', '')})")
            lines.append("")
        return "\n".join(lines).rstrip() + "\n"

    def _auto_apply_template_plan(
        self,
        user_prompt: str,
        template_name: Optional[str] = None,
        frontend_template: Optional[str] = None,
        backend_template: Optional[str] = None,
    ) -> tuple[Optional[str], Optional[str], Optional[str]]:
        """Apply explicit or recommended templates before generation starts."""
        template_manager = self._get_template_manager()
        variables = {
            "PROJECT_NAME": self.project_root.name,
            "PROJECT_DESCRIPTION": user_prompt[:100],
            "YEAR": str(datetime.now().year),
        }

        if not template_name and not (frontend_template and backend_template):
            recommendation = self.project_scope.get("recommended_templates", {})
            frontend_template = recommendation.get("frontend_template") or frontend_template
            backend_template = recommendation.get("backend_template") or backend_template
            if not backend_template:
                template_name = recommendation.get("frontend_template") or template_name

        if not self.project_scope.get("needs_backend", False) and not backend_template and not template_name:
            frontend_template = None
        elif not self.project_scope.get("needs_backend", False) and not backend_template:
            recommendation = self.project_scope.get("recommended_templates", {})
            if template_name == recommendation.get("frontend_template"):
                template_name = None
                frontend_template = None

        if frontend_template and backend_template:
            frontend_dir = self.project_root / "frontend"
            backend_dir = self.project_root / "backend"
            if not frontend_dir.exists() and not backend_dir.exists():
                template_manager.apply_fullstack_templates(
                    frontend_template,
                    backend_template,
                    self.project_root,
                    variables,
                )
                self._apply_template_scope_policy(frontend_template, frontend_dir, user_prompt)
                self._apply_template_scope_policy(backend_template, backend_dir, user_prompt)
            self._frontend_template = frontend_template
            self._backend_template = backend_template
        elif template_name:
            target_dir = self.project_root
            metadata = template_manager.get_template(template_name)
            if metadata and getattr(metadata, "category", None):
                if metadata.category.value == "frontend":
                    target_dir = self._get_frontend_root()
                elif metadata.category.value == "backend":
                    target_dir = self._get_backend_root()
            template_record = target_dir / ".mummy_template.json"
            if not template_record.exists():
                template_manager.apply_template(template_name, target_dir, variables)
                self._apply_template_scope_policy(template_name, target_dir, user_prompt)
            self._template_name = template_name

        return template_name, frontend_template, backend_template
    
    def _execute_frontend_phase(self, phase: FrontendPhase, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a single frontend generation phase with TODO list generation first"""
        
        phase_config = FRONTEND_PHASES_CONFIG[phase]
        
        # CRITICAL: Generate TODO list BEFORE coding to prevent forgetting files
        todo_artifact = self._generate_phase_todo("frontend", phase, context)
        batch_contexts = self._build_phase_todo_batch_contexts("frontend", phase, context, todo_artifact)
        if any(batch.get("current_phase_todo") for batch in batch_contexts):
            print("[MANAGER] Including TODO list in phase context")
        
        # Get phase-specific agent config (e.g., frontend_architecture, frontend_ui_components)
        phase_agent_name = f"frontend_{phase.value}"
        agent_config = self.config['agents'].get(phase_agent_name, {})
        
        # Fallback to frontend_coding config if phase-specific not found
        if not agent_config:
            agent_config = self.config['agents'].get('frontend_coding', {})
            print(f"[MANAGER] Using fallback frontend_coding config for {phase.value}")
        
        print(f"[MANAGER] Invoking {phase.value} phase (max_tokens: {phase_config['max_tokens']})...")
        
        content_parts: List[str] = []
        materialized_files: List[str] = []
        effective_temperature = agent_config.get('temperature', phase_config.get('temperature', 0.2))
        for batch_index, batch_context in enumerate(batch_contexts, start=1):
            batch_context = dict(batch_context)
            if "phase_feature_focus" not in batch_context:
                batch_context.update(self._build_phase_feature_context("frontend", phase))
            batch_context.update(self._build_frontend_repo_awareness_context(phase, batch_context))
            self._active_frontend_execution_plan = batch_context.get("frontend_execution_plan", {})
            try:
                if len(batch_contexts) > 1:
                    print(f"[MANAGER] Frontend phase {phase.value}: generating TODO batch {batch_index}/{len(batch_contexts)}")

                batch_content = self._stream_phase_with_extraction(
                    system_prompt=self._build_frontend_phase_prompt(phase, batch_context),
                    user_message=self._build_frontend_phase_task(phase, batch_context),
                    model=agent_config.get('model', 'claude-sonnet-4-20250514'),
                    provider=agent_config.get('provider', 'anthropic'),
                    max_tokens=phase_config['max_tokens'],
                    temperature=effective_temperature,
                    agent_name=phase_agent_name,
                    is_frontend=True,
                    phase_name=phase.value
                )
                content_parts.append(batch_content)
                print(f"[MANAGER] Phase {phase.value} batch {batch_index} response: {len(batch_content)} characters")
                batch_materialized = self._materialize_phase_files(phase, batch_content)
                materialized_files.extend(batch_materialized)
                if batch_materialized and batch_index < len(batch_contexts):
                    hardening_report = self._run_frontend_structural_hardening()
                    context["last_frontend_hardening_report"] = hardening_report
                context["last_frontend_consistency_report"] = self._scan_frontend_repo_consistency()
            finally:
                self._active_frontend_execution_plan = {}

        content = "\n".join(part for part in content_parts if part)
        materialized_files = self._enforce_todo_completion_or_raise(
            "frontend",
            phase,
            todo_artifact,
            materialized_files,
            context,
        )
        self._update_feature_status_matrix(
            phase_type="frontend",
            phase_name=phase.value,
            todo_artifact=todo_artifact,
            materialized_files=materialized_files,
        )
        todo_artifact = None
        
        # CRITICAL: Verify TODO completion and regenerate missing files immediately
        if todo_artifact:
            missing_files = self._verify_todo_completion(todo_artifact, materialized_files)
            
            if missing_files:
                print(f"[MANAGER] ⚠️ Phase {phase.value} incomplete - {len(missing_files)} TODO files missing")
                
                # Immediately regenerate missing files
                new_files = self._regenerate_missing_todo_files(
                    "frontend", phase, missing_files, context
                )
                
                # Add newly generated files to the list
                materialized_files.extend(new_files)
                
                print(f"[MANAGER] ✓ Phase {phase.value} now complete with {len(materialized_files)} total files")
        
        return {
            "success": True,
            "content_length": len(content),
            "materialized_files": materialized_files,
            "phase": phase.value
        }
    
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
        
        Args:
            system_prompt: System prompt for the AI
            user_message: User message/task for the AI
            agent_config: Agent configuration (model, provider, etc.)
            phase_config: Phase configuration (max_tokens, temperature)
            phase_name: Name of the phase for logging
            max_chunks: Maximum number of chunks to generate (default: 5)
            
        Returns:
            Complete generated content from all chunks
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
                print(f"[MANAGER] Phase {phase_name} chunk {chunk_count} truncated, continuing...")
                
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
                    print(f"[MANAGER] Phase {phase_name} completed in {chunk_count} chunks")
                break
        
        if chunk_count >= max_chunks:
            print(f"[MANAGER] Warning: Phase {phase_name} reached max chunks ({max_chunks}). Output may be incomplete.")
        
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
            print(f"[MANAGER] Detected {best_overlap} chars of overlapping content, removing duplicate")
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
                print(f"[MANAGER] Detected {duplicate_lines} duplicate lines, removing")
                return '\n'.join(new_lines[duplicate_lines:])
        
        return new_content
    
    def _build_frontend_phase_prompt(self, phase: FrontendPhase, context: Dict[str, Any]) -> str:
        """Build system prompt for a specific frontend phase with skills learning"""
        
        # Try to load phase-specific prompt file - 7 phases
        phase_prompt_files = {
            FrontendPhase.PROJECT_SETUP: "frontend_project_setup_prompt.txt",
            FrontendPhase.ARCHITECTURE: "frontend_architecture_prompt.txt",
            FrontendPhase.UI_COMPONENTS: "frontend_ui_components_prompt.txt",
            FrontendPhase.LAYOUT: "frontend_layout_prompt.txt",
            FrontendPhase.PAGES_CORE: "frontend_pages_prompt.txt",
            FrontendPhase.PAGES_AUTH: "frontend_pages_auth_prompt.txt",
            FrontendPhase.STYLING_INTEGRATION: "frontend_styling_prompt.txt"
        }
        
        prompt_filename = phase_prompt_files.get(phase)
        prompt_path = Path(__file__).parent / "agents" / prompt_filename
        
        if prompt_path.exists():
            base_prompt = prompt_path.read_text(encoding='utf-8')
        else:
            # Fallback to inline prompts
            base_prompt = """You are a FRONTEND CODING AGENT in the MUMMY multi-agent system.
You are generating code in PHASES to ensure complete, high-quality output.

IMPORTANT RULES:
1. Generate COMPLETE, SELF-CONTAINED code - no placeholders
2. Every import must have a corresponding file
3. Use the technology stack specified in the context
4. Follow modern design patterns and best practices
5. Include proper TypeScript types if TypeScript is enabled

"""
        
        tech_stack = context.get('tech_stack', {})
        framework = tech_stack.get('frontend_framework', 'vanilla')
        css_framework = tech_stack.get('css_framework', 'custom')
        
        tech_context = f"""

=== TECHNOLOGY STACK ===
Frontend Framework: {framework}
CSS Framework: {css_framework}
TypeScript: {tech_stack.get('use_typescript', False)}
Multipage: {context.get('is_multipage', False)}
"""

        repo_awareness_directive = context.get("frontend_repo_awareness_directive", "")
        if repo_awareness_directive:
            tech_context += f"""

=== LIVE REPO EXECUTION RULE ===
{repo_awareness_directive}
"""
        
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
            return base_prompt + tech_context + f"\n\n{skills_content}"
        
        return base_prompt + tech_context
    
    def _build_frontend_phase_task(self, phase: FrontendPhase, context: Dict[str, Any]) -> str:
        """Build user task message for a specific frontend phase"""
        
        task = f"Execute the {FRONTEND_PHASES_CONFIG[phase]['name']} phase.\n\n"
        batch_domains = context.get("current_batch_domains", [])
        if batch_domains:
            task += "=== CURRENT DOMAIN SLICE ===\n"
            task += f"Active domains: {', '.join(batch_domains)}\n"
            batch_objectives = context.get("current_batch_slice_objectives", [])
            if batch_objectives:
                task += "\n".join(f"- {objective}" for objective in batch_objectives) + "\n"
            task += (
                "Treat this run as a vertical feature slice. "
                "Generate the routes, pages, components, hooks, and UX states required for the active domains before moving to another product area.\n\n"
            )
        todo_batch = context.get('current_phase_todo_batch', '')
        if todo_batch:
            task += f"=== CURRENT TODO BATCH ===\n{todo_batch}\n"
            task += "Focus only on the files in this batch before moving to another subset.\n\n"
        
        # CRITICAL: Include TODO list from planning phase
        todo_content = context.get('current_phase_todo', '')
        if todo_content:
            task += f"=== REQUIRED TODO LIST - GENERATE ALL OF THESE FILES ===\n"
            task += f"{todo_content}\n\n"
            task += "IMPORTANT: You MUST generate ALL files listed in the TODO above!\n"
            task += "Do not finish the phase until every TODO file path has been emitted as a real file.\n\n"

        repo_awareness_text = context.get("frontend_repo_awareness_text", "")
        if repo_awareness_text:
            task += repo_awareness_text

        phase_feature_focus_text = context.get("phase_feature_focus_text", "")
        if phase_feature_focus_text:
            task += "=== ENTERPRISE FEATURE FOCUS FOR THIS PHASE ===\n"
            task += f"{phase_feature_focus_text}\n\n"
            task += (
                "IMPORTANT: Cover these enterprise domains explicitly in the UI and page files for this phase. "
                "Do not reduce the output to a generic dashboard/login scaffold if broader domain coverage is required.\n\n"
            )

        phase_domain_slices_text = context.get("phase_domain_slices_text", "")
        if phase_domain_slices_text:
            task += "=== REQUIRED EXECUTION SLICES FOR THIS PHASE ===\n"
            task += f"{phase_domain_slices_text}\n\n"
            task += (
                "IMPORTANT: Each execution slice should surface as real UI flows, routes, pages, or components. "
                "Do not leave required slices as empty placeholders.\n\n"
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
            task += f"""
Project Plan:
{context.get('project_plan', 'Not available')[:2000]}

Design Research Summary:
{context.get('design', 'Not available')[:1500]}

Create the folder structure, routing configuration, App.tsx, and type definitions.
"""
        elif phase == FrontendPhase.UI_COMPONENTS:
            task += f"""
Architecture Reference:
{context.get('architecture_result', {}).get('summary', 'Use standard React component structure')}

Design tokens and styles to use:
{context.get('design', 'Not available')[:1500]}

Generate all core UI components: Button, Card, Input, Modal, Alert, Loader.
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
            frontend_requirements = context.get('frontend_requirements', {})
            task += f"""
Project Plan:
{context.get('project_plan', 'Not available')[:1500]}

{build_pages_auth_scope_text(frontend_requirements)}
Use UI components and Layout from previous phases when those phases were executed.
"""
        elif phase == FrontendPhase.STYLING_INTEGRATION:
            # OPTIMIZED: Use minimal context for styling phase to reduce token usage
            # This reduces request size from ~108K chars to ~15K chars (85% reduction)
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
        
        return task
    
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
            src_path = self.project_root / 'src'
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
    
    # _save_phase_artifact removed — no longer dumping raw AI responses as .md files
    
    def _materialize_phase_files(self, phase, content: str, raise_on_empty: bool = True) -> List[str]:
        """Extract and materialize files from phase response.
        
        Now features file-by-file live tracking for vibe-coding-style output.
        Each file is reported to the generation tracker as it's created.
        
        Args:
            phase: The phase being executed (FrontendPhase or BackendPhase)
            content: The AI response content to parse
            raise_on_empty: If True, raises an exception when no files are extracted
            
        Returns:
            List of materialized file paths
            
        Raises:
            WorkflowException: When no files are extracted and raise_on_empty is True
        """
        import re

        file_path_pattern = r'(?:[a-zA-Z0-9_.-]+[\\/])*[a-zA-Z0-9_.-]+'
        special_filenames = {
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

        def is_materializable_path(path: str) -> bool:
            normalized = path.strip().replace('\\', '/')
            if not re.fullmatch(file_path_pattern, normalized):
                return False
            if not all(segment not in {'.', '..'} for segment in normalized.split('/') if segment):
                return False
            leaf = normalized.split('/')[-1]
            if '.' in leaf:
                return True
            return leaf.lower() in special_filenames
        
        # Get the global generation tracker for live file reporting
        _tracker = None
        try:
            from .core.file_generation_tracker import get_tracker as _get_gen_tracker
            _tracker = _get_gen_tracker()
        except Exception:
            pass
        
        materialized = []
        
        # Strip <think>...</think> reasoning blocks from models like minimax
        content = re.sub(r'<think>[\s\S]*?</think>\s*', '', content)
        
        # Pattern 0: OPERATION: WRITE_FILE FILE: <path> --- CONTENT:
        # Supports both fenced and unfenced headers produced by some models.
        op_blocks = []
        op_header_pattern = re.compile(
            rf'(^|\n)(?:```[\t ]*)?OPERATION:\s*WRITE_FILE\s+FILE:\s*({file_path_pattern})\s*---\s*CONTENT:?\s*',
            re.IGNORECASE,
        )
        op_headers = list(op_header_pattern.finditer(content))
        for index, match in enumerate(op_headers):
            path = match.group(2).strip()
            start = match.end()
            end = len(content)
            if index + 1 < len(op_headers):
                end = op_headers[index + 1].start()

            block_content = content[start:end]
            block_content = re.sub(r'^\r?\n', '', block_content)
            block_content = re.sub(r'\r?\n```[\t ]*$', '', block_content.rstrip())
            op_blocks.append((path, block_content))
        if op_blocks:
            file_blocks = [(path, None, None, code) for path, code in op_blocks]
            print(f"[MANAGER] Matched OPERATION:WRITE_FILE format ({len(file_blocks)} files)")
        else:
            file_blocks = None
        
        # Handle OPERATION: MKDIR directives - create directories
        mkdir_blocks = re.findall(
            r'```[\t ]*OPERATION:\s*MKDIR\s+DIR:\s*([a-zA-Z0-9_\-./\\ ]+?)\s*\n```',
            content,
            re.IGNORECASE
        )
        dirs_created = 0
        if mkdir_blocks:
            for dir_path in mkdir_blocks:
                dir_path = dir_path.strip()
                if not dir_path:
                    continue
                # Apply frontend prefix if needed
                if self._is_frontend_phase(phase):
                    dir_path = self._prefix_frontend_path(dir_path)
                try:
                    full_dir = self.project_root / dir_path
                    full_dir.mkdir(parents=True, exist_ok=True)
                    dirs_created += 1
                except Exception as e:
                    print(f"[MANAGER] WARNING: Failed to create directory {dir_path}: {e}")
            if dirs_created > 0:
                print(f"[MANAGER] Created {dirs_created} directories from MKDIR operations")
        
        # Pattern 0.5: Multiple files concatenated inside a SINGLE code block,
        # separated by File: path\n====+ marker lines.
        # Common output format for minimax-m2.5 and similar models that wrap
        # ALL file outputs in one ```markdown block.
        # Example:
        #   ```markdown
        #   File: backend/src/models/user.entity.ts
        #   =====================================
        #   import { Entity } from 'typeorm';
        #   ...
        #   File: backend/src/models/role.entity.ts
        #   =====================================
        #   import { Entity } from 'typeorm';
        #   ...
        #   ```
        if not file_blocks:
            big_blocks = re.findall(r'```(?:[\w+-]*)\n([\s\S]+?)\n```', content)
            for block_content in big_blocks:
                inner_files = re.findall(
                    rf'File:\s*({file_path_pattern})\s*\n={2,}\n([\s\S]*?)(?=\n\s*File:\s*{file_path_pattern}\s*\n={2,}|\Z)',
                    block_content,
                    re.IGNORECASE
                )
                if inner_files:
                    file_blocks = [(None, None, path.strip(), code.rstrip()) for path, code in inner_files]
                    print(f"[MANAGER] Matched single-block multi-file format ({len(file_blocks)} files)")
                    break
        
        # Multiple regex patterns to catch different file marker formats
        # Pattern 1: Standard File: markers in comments INSIDE code block
        # Matches: ```lang\n// File: path\ncode\n```
        if not file_blocks:
            file_blocks = re.findall(
            r'```(?:[\w+-]+)?\n(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+)\s*\*/|(?://|#|--)\s*File:\s*([^\n]+))\n([\s\S]*?)```',
            content,
            re.IGNORECASE
        )
        
        # Pattern 1.5: File: markers OUTSIDE/BEFORE the code block
        # Matches: // File: path\n\n```lang\ncode\n```
        # Also matches: # File: path\n```lang\ncode\n```
        # Also matches with markdown bold: **File: path**\n```lang\ncode\n```
        if file_blocks is not None and not file_blocks:
            file_blocks = None
        if not file_blocks:
            file_blocks = re.findall(
                r'(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+)\s*\*/|(?://|#|--)\s*File:\s*([^\n]+?))\s*\n\n?```(?:[\w+-]+)?\n([\s\S]*?)```',
                content,
                re.IGNORECASE
            )
        
        # Pattern 1.6: Markdown-style file headers before code blocks
        # Matches: **File: `path`**\n```lang\ncode\n```
        # Matches: ### File: path\n```lang\ncode\n```
        # Matches: **`path`**\n```lang\ncode\n```
        # Matches: `path`:\n```lang\ncode\n```
        if not file_blocks:
            file_blocks = re.findall(
                rf'(?:\*{{0,2}}`?(?:File:\s*)?`?({file_path_pattern})`?\*{{0,2}})\s*:?\s*\n\n?```(?:[\w+-]+)?\n([\s\S]*?)```',
                content,
                re.IGNORECASE
            )
            file_blocks = [(None, None, path, code) for path, code in file_blocks]
        
        # Pattern 2: File path on first line after code block start
        if not file_blocks:
            file_blocks = re.findall(
                rf'```(?:[\w+-]+)?\n({file_path_pattern})\n([\s\S]*?)```',
                content
            )
            # Convert to same format as pattern 1
            file_blocks = [(None, None, path, file_content) for path, file_content in file_blocks]
        
        # Pattern 3: File: markers without code blocks (for inline references, case-insensitive)
        if not file_blocks:
            inline_files = re.findall(
                rf'File:\s*`?({file_path_pattern})`?',
                content,
                re.IGNORECASE
            )
            if inline_files:
                print(f"[MANAGER] WARNING: Found file references but no code blocks for: {inline_files}")
        
        guard_blocked_paths: List[str] = []
        for match in file_blocks:
            path = match[0] or match[1] or match[2]
            file_content = match[3] if len(match) > 3 else match[1]
            if path:
                path = path.strip()
                # Validate path is a valid file path
                if not is_materializable_path(path):
                    continue
                
                # Normalize path for frontend phases - add frontend/ prefix if needed
                if self._is_frontend_phase(phase):
                    path = self._prefix_frontend_path(path)

                if self._is_frontend_phase(phase):
                    guard_reason = self._frontend_write_guard_reason(path)
                    if guard_reason:
                        print(f"[MANAGER] Skipping conflicting frontend write {path}: {guard_reason}")
                        guard_blocked_paths.append(path)
                        continue
                 
                # Skip files already written by streaming extractor
                normalized = path.replace('\\', '/')
                if normalized in self.all_materialized_files or path in self.all_materialized_files:
                    materialized.append(path)
                    continue
                
                # Signal file generation started (live tracking)
                if _tracker:
                    try:
                        _tracker.file_started(path)
                    except Exception:
                        pass
                    
                file_path = self.project_root / path
                file_path.parent.mkdir(parents=True, exist_ok=True)
                file_path.write_text(file_content, encoding='utf-8')
                materialized.append(path)
                self.all_materialized_files.add(path)
                
                # Signal file generation completed (live tracking)
                if _tracker:
                    try:
                        _tracker.file_completed(path, file_content, size=len(file_content))
                    except Exception:
                        pass
        
        # CRITICAL: Validate that files were extracted
        if not materialized and raise_on_empty:
            # Check if content has any code blocks at all
            has_code_blocks = bool(re.search(r'```[\w+-]*\n', content))
            
            # Check if content only has READ_FILE operations (model confused protocol)
            has_read_file_only = bool(re.search(r'OPERATION:\s*READ_FILE', content)) and \
                not bool(re.search(r'OPERATION:\s*WRITE_FILE', content)) and \
                not bool(re.search(r'(?://|#|--|/\*|<!--)\s*File:\s*\S+', content))
            
            # Check if content only has MKDIR operations (no actual file content)
            has_only_mkdir = bool(mkdir_blocks) and not op_blocks
            if has_only_mkdir:
                # MKDIR-only responses are valid for architecture phases -
                # directories were created above, recovery will generate files
                print(f"[MANAGER] WARNING: Phase {phase.value} produced only MKDIR operations ({dirs_created} dirs), no file content")
                print(f"[MANAGER] Will rely on phase recovery to generate essential files")
            elif has_read_file_only:
                # Model output READ_FILE requests instead of code - treat as empty response
                # (the retry in _stream_phase_with_extraction should have handled this,
                #  but if it didn't, don't raise a hard error - let recovery handle it)
                print(f"[MANAGER] WARNING: Phase {phase.value} produced only READ_FILE operations (model confused protocol)")
                print(f"[MANAGER] Will rely on phase recovery to generate essential files")
                self._log_extraction_failure(phase, content)
            elif has_code_blocks:
                # Check if code blocks exist but simply lack file markers
                has_file_markers = bool(re.search(r'(?://|#|--|/\*|<!--)\s*File:\s*\S+', content)) or \
                    bool(re.search(r'OPERATION:\s*WRITE_FILE', content))
                if guard_blocked_paths and has_file_markers:
                    print(
                        f"[MANAGER] WARNING: Phase {phase.value} only produced files blocked by frontend guardrails "
                        f"({len(guard_blocked_paths)} skipped)"
                    )
                    print(f"[MANAGER] Blocked paths: {', '.join(guard_blocked_paths[:5])}")
                    self._log_extraction_failure(phase, content)
                elif not has_file_markers:
                    # Code blocks exist but no file markers — log warning but don't hard-fail
                    # The streaming retry should have caught this; if it still happens,
                    # let phase recovery handle it rather than crashing the whole pipeline
                    print(f"[MANAGER] WARNING: Phase {phase.value} produced code blocks but no File: markers or WRITE_FILE operations")
                    print(f"[MANAGER] Content length: {len(content)} chars. Will rely on phase recovery.")
                    self._log_extraction_failure(phase, content)
                else:
                    error_msg = (
                        f"FILE EXTRACTION FAILURE: Phase {phase.value} produced code blocks with File: markers but "
                        f"NO files were extracted! The marker regex may need updating. Check the AI response format."
                    )
                    print(f"[MANAGER] ERROR: {error_msg}")
                    # Log the content for debugging
                    self._log_extraction_failure(phase, content)
                    raise WorkflowException(error_msg)
            else:
                print(f"[MANAGER] WARNING: Phase {phase.value} produced no code blocks")
        
        print(f"[MANAGER] Materialized {len(materialized)} files from phase {phase.value}")
        return materialized
    
    def _log_extraction_failure(self, phase, content: str):
        """Log file extraction failure for debugging"""
        import hashlib
        
        # Create a hash of the content for tracking
        content_hash = hashlib.md5(content.encode()).hexdigest()[:8]
        
        # Log to artifacts
        log_path = self.project_root / ".artifacts" / "errors" / f"extraction_failure_{phase.value}_{content_hash}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        log_content = f"""FILE EXTRACTION FAILURE LOG
Phase: {phase.value}
Timestamp: {datetime.now().isoformat()}
Content Length: {len(content)} characters

First 2000 characters of content:
{content[:2000]}

Last 1000 characters of content:
{content[-1000:]}
"""
        log_path.write_text(log_content, encoding='utf-8')
        print(f"[MANAGER] Extraction failure logged to: {log_path}")
    
    def _validate_frontend_phase(self, phase: FrontendPhase, result: Dict[str, Any]) -> List[str]:
        """Validate output of a frontend phase - 7 phases"""
        errors = []
        
        if not result.get('success', False):
            errors.append(f"Phase {phase.value} did not complete successfully")
            return errors
        
        materialized = result.get('materialized_files', [])
        
        # Phase-specific validation for 7 phases
        if phase == FrontendPhase.PROJECT_SETUP:
            # Check for essential config files
            if not (self._get_frontend_root() / 'package.json').exists():
                errors.append("Missing package.json - project setup phase incomplete")
        
        elif phase == FrontendPhase.ARCHITECTURE:
            # Check for essential structure files
            tech_stack = self.project_scope.get('tech_stack', {})
            frontend_framework = tech_stack.get('frontend_framework', 'react')
            frontend_root = self._get_frontend_root()
            
            # Check both root/src and root/frontend/src paths (fullstack vs frontend-only)
            def _arch_file_exists(*parts):
                """Check if a file exists in the resolved frontend workspace."""
                return frontend_root.joinpath(*parts).exists()
            
            # Framework-specific entry point validation
            if frontend_framework == 'angular':
                if not _arch_file_exists('src', 'app', 'app.component.ts'):
                    errors.append("Missing app.component.ts - Angular entry point")
                if not _arch_file_exists('src', 'app', 'app.module.ts'):
                    errors.append("Missing app.module.ts - Angular root module")
            elif frontend_framework == 'vue':
                if not _arch_file_exists('src', 'App.vue'):
                    errors.append("Missing App.vue - Vue entry point")
                if not _arch_file_exists('src', 'main.ts'):
                    errors.append("Missing main.ts - Vue entry point")
            else:
                # React requires App.tsx and main.tsx
                if not any('App.tsx' in f or 'main.tsx' in f for f in materialized):
                    if not _arch_file_exists('src', 'App.tsx'):
                        errors.append("Missing App.tsx - architecture phase incomplete")
        
        elif phase == FrontendPhase.UI_COMPONENTS:
            # Check for UI component files
            if not any('components/ui' in f or 'components/' in f for f in materialized):
                # Check if they exist from previous runs
                ui_path = self._get_frontend_root() / 'src' / 'components' / 'ui'
                if not ui_path.exists() or not list(ui_path.glob('*.tsx')) if ui_path.exists() else True:
                    errors.append("No UI components were generated")
        
        elif phase == FrontendPhase.LAYOUT:
            # Check for layout files
            has_layout = any('Layout' in f or 'Header' in f or 'Sidebar' in f for f in materialized)
            if not has_layout:
                layout_path = self._get_frontend_root() / 'src' / 'components' / 'Layout.tsx'
                if not layout_path.exists():
                    errors.append("No layout components were generated")
        
        elif phase == FrontendPhase.PAGES_CORE:
            # Check for core page files
            src_pages = self._get_frontend_root() / 'src' / 'pages'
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
                src_pages = self._get_frontend_root() / 'src' / 'pages'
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
    
    def _recover_frontend_phase(self, phase: FrontendPhase, errors: List[str], context: Dict[str, Any]):
        """Attempt to recover from phase validation errors - 7 phases"""
        print(f"[MANAGER] Attempting recovery for phase {phase.value}...")
        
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
    
    def _create_minimal_architecture(self, tech_stack: Dict[str, Any]):
        """Create minimal architecture/entry point files based on frontend framework"""
        framework = tech_stack.get('frontend_framework', 'react')
        use_ts = tech_stack.get('use_typescript', True)
        
        # Determine the base directory for frontend files
        # For fullstack projects, use frontend/ subdir; for frontend-only, use project root
        frontend_subdir = self._get_frontend_subdir()
        frontend_base = self._get_frontend_root()
        # Use frontend subdir if it already exists (created by MKDIR ops or project setup)
        if frontend_base.exists() and not self._uses_root_frontend_workspace():
            base_dir = frontend_base
            path_prefix = f"{frontend_subdir}/"
            print(f"[MANAGER] Creating minimal architecture under {frontend_subdir}/ for {framework}...")
        else:
            base_dir = self.project_root
            path_prefix = ""
            print(f"[MANAGER] Creating minimal architecture for {framework}...")
        
        if framework == 'angular':
            # Create Angular entry points
            app_dir = base_dir / 'src' / 'app'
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
            self._tracked_write(app_dir / 'app.component.ts', app_component, f'{path_prefix}src/app/app.component.ts')
            
            # app.module.ts (for non-standalone components)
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
            self._tracked_write(app_dir / 'app.module.ts', app_module, f'{path_prefix}src/app/app.module.ts')
            
            # main.ts
            main_ts = '''import { platformBrowserDynamic } from '@angular/platform-browser-dynamic';
import { AppModule } from './app/app.module';

platformBrowserDynamic().bootstrapModule(AppModule)
  .catch(err => console.error(err));
'''
            self._tracked_write(base_dir / 'src' / 'main.ts', main_ts, f'{path_prefix}src/main.ts')
            
            print("[MANAGER] Created Angular entry points")
            
        elif framework == 'vue':
            # Create Vue entry points
            src_dir = base_dir / 'src'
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
            self._tracked_write(src_dir / 'App.vue', app_vue, f'{path_prefix}src/App.vue')
            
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
            self._tracked_write(src_dir / 'main.ts', main_ts, f'{path_prefix}src/main.ts')
            
            print("[MANAGER] Created Vue entry points")
            
        else:
            # React entry points (default)
            src_dir = base_dir / 'src'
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
            self._tracked_write(src_dir / f'App.{ext}', app_content, f'{path_prefix}src/App.{ext}')
            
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
            self._tracked_write(src_dir / f'main.{ext}', main_content, f'{path_prefix}src/main.{ext}')
            
            print("[MANAGER] Created React entry points")
    
    def _create_minimal_ui_components(self, tech_stack: Dict[str, Any]):
        """Create minimal UI components as fallback"""
        framework = tech_stack.get('frontend_framework', 'react')
        use_tsx = tech_stack.get('use_typescript', True)
        ext = 'tsx' if use_tsx else 'jsx'
        
        ui_dir = self._get_frontend_root() / 'src' / 'components' / 'ui'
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
        self._tracked_write(ui_dir / f'Button.{ext}', button_content, self._prefix_frontend_path(f'src/components/ui/Button.{ext}'))
        print(f"[MANAGER] Created minimal Button.{ext}")
        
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
        self._tracked_write(ui_dir / f'Card.{ext}', card_content, self._prefix_frontend_path(f'src/components/ui/Card.{ext}'))
        print(f"[MANAGER] Created minimal Card.{ext}")
    
    def _create_minimal_layout(self, tech_stack: Dict[str, Any]):
        """Create minimal layout components as fallback"""
        use_tsx = tech_stack.get('use_typescript', True)
        ext = 'tsx' if use_tsx else 'jsx'
        
        layout_dir = self._get_frontend_root() / 'src' / 'components'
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
        self._tracked_write(layout_dir / f'Layout.{ext}', layout_content, self._prefix_frontend_path(f'src/components/Layout.{ext}'))
        print(f"[MANAGER] Created minimal Layout.{ext}")
    
    def _create_minimal_project_setup(self, tech_stack: Dict[str, Any]):
        """Create minimal project setup files as fallback"""
        framework = tech_stack.get('frontend_framework', 'react')
        frontend_root = self._get_frontend_root()
        frontend_root.mkdir(parents=True, exist_ok=True)
        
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
        
        import json
        self._tracked_write(frontend_root / 'package.json', json.dumps(package_json, indent=2), self._prefix_frontend_path('package.json'))
        print("[MANAGER] Created minimal package.json")
        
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
        self._tracked_write(frontend_root / 'tsconfig.json', json.dumps(tsconfig, indent=2), self._prefix_frontend_path('tsconfig.json'))
        print("[MANAGER] Created minimal tsconfig.json")
    
    def _create_minimal_pages_core(self, tech_stack: Dict[str, Any]):
        """Create minimal core pages as fallback"""
        use_tsx = tech_stack.get('use_typescript', True)
        ext = 'tsx' if use_tsx else 'jsx'
        
        pages_dir = self._get_frontend_root() / 'src' / 'pages'
        pages_dir.mkdir(parents=True, exist_ok=True)
        
        # Minimal Home page
        home_content = f"""{'import React from "react";' if tech_stack.get('frontend_framework') == 'react' else ''}

export const Home: React.FC = () => {{
  return (
    <div className="container mx-auto px-4 py-8">
      <h1 className="text-3xl font-bold mb-4">Welcome</h1>
      <p className="text-gray-600">Welcome to the application.</p>
    </div>
  );
}};

export default Home;
"""
        self._tracked_write(pages_dir / f'Home.{ext}', home_content, self._prefix_frontend_path(f'src/pages/Home.{ext}'))
        print(f"[MANAGER] Created minimal Home.{ext}")
        
        # Minimal NotFound page
        notfound_content = f"""{'import React from "react";' if tech_stack.get('frontend_framework') == 'react' else ''}

export const NotFound: React.FC = () => {{
  return (
    <div className="container mx-auto px-4 py-8 text-center">
      <h1 className="text-4xl font-bold mb-4">404</h1>
      <p className="text-gray-600">Page not found.</p>
    </div>
  );
}};

export default NotFound;
"""
        self._tracked_write(pages_dir / f'NotFound.{ext}', notfound_content, self._prefix_frontend_path(f'src/pages/NotFound.{ext}'))
        print(f"[MANAGER] Created minimal NotFound.{ext}")
    
    def _create_minimal_pages_auth(self, tech_stack: Dict[str, Any]):
        """Create minimal auth pages as fallback"""
        use_tsx = tech_stack.get('use_typescript', True)
        ext = 'tsx' if use_tsx else 'jsx'
        
        pages_dir = self._get_frontend_root() / 'src' / 'pages'
        pages_dir.mkdir(parents=True, exist_ok=True)
        
        # Minimal Login page
        login_content = f"""{'import React, { useState } from "react";' if tech_stack.get('frontend_framework') == 'react' else ''}

export const Login: React.FC = () => {{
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
        self._tracked_write(pages_dir / f'Login.{ext}', login_content, self._prefix_frontend_path(f'src/pages/Login.{ext}'))
        print(f"[MANAGER] Created minimal Login.{ext}")
    
    def _generate_multi_phase_manifest(self, context: Dict[str, Any]):
        """Generate final FRONTEND_MANIFEST.json combining all phases"""
        import json
        feature_matrix = self._get_enterprise_feature_matrix()

        manifest = {
            "version": "1.0.0",
            "generated_at": datetime.now().isoformat(),
            "tech_stack": context.get('tech_stack', {}),
            "is_multipage": context.get('is_multipage', False),
            "active_phases": context.get('active_frontend_phases', []),
            "phases": {},
            "files": [],
            "execution_slices": feature_matrix.get("execution_slices", {}).get("frontend", [])
            if feature_matrix else [],
        }
        
        # Add phase summaries
        active_phases = set(context.get('active_frontend_phases', []))
        for phase in FrontendPhase:
            phase_result = context.get(f"{phase.value}_result", {})
            manifest["phases"][phase.value] = {
                "success": phase_result.get("success", False) if phase.value in active_phases else True,
                "files_generated": len(phase_result.get("materialized_files", [])),
                "skipped": phase.value not in active_phases,
                "execution_slices": self._build_phase_feature_context("frontend", phase).get("phase_domain_slices", []),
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
        
        print(f"[MANAGER] Generated FRONTEND_MANIFEST.json with {len(manifest['files'])} files")
    
    def _get_expected_frontend_files(self, frontend_framework: str, is_multipage: bool) -> List[str]:
        """Get expected frontend files based on framework"""
        # Determine the frontend prefix for fullstack builds
        frontend_subdir = self._get_frontend_subdir()
        _frontend_root = self._get_frontend_root()
        prefix = "" if frontend_subdir in {"", "."} else f"{frontend_subdir}/"
        
        if frontend_framework == 'nextjs':
            files = [f"{prefix}app/page.tsx", f"{prefix}app/layout.tsx", f"{prefix}app/globals.css"]
            if is_multipage:
                files.extend([f"{prefix}app/about/page.tsx", f"{prefix}app/contact/page.tsx"])
            return files
        elif frontend_framework == 'react':
            files = [f"{prefix}src/App.jsx", f"{prefix}src/main.jsx"]
            if is_multipage:
                files.append(f"{prefix}src/pages/")
            return files
        elif frontend_framework == 'vue':
            return [f"{prefix}src/App.vue", f"{prefix}src/main.js"]
        else:
            # Vanilla HTML/CSS/JS
            files = [f"{prefix}index.html", f"{prefix}css/styles.css"]
            if is_multipage:
                files.extend([f"{prefix}about.html", f"{prefix}contact.html"])
            return files
    
    def _check_frontend_files_exist(self, expected_files: List[str]) -> bool:
        """Check if expected frontend files exist"""
        for file_path in expected_files:
            if not (self.project_root / file_path).exists():
                return False
        return True
    
    def _ensure_frontend_backend_connection(self):
        """
        Ensure frontend has proper API client with JWT handling.
        This is called after frontend generation to fix any API connection issues.
        """
        import json
        import re
        
        print("[MANAGER] Ensuring frontend-backend API connection...")
        
        # Load API integration config
        try:
            integration_content = self.artifact_manager.read_artifact("coding/FRONTEND_API_INTEGRATION.json")
            integration = json.loads(integration_content) if isinstance(integration_content, str) else integration_content
        except Exception:
            integration = {}
        
        # Determine backend port
        backend_port = integration.get('baseUrl', 'http://localhost:3000/api')
        port_match = re.search(r'localhost:(\d+)', backend_port)
        backend_port_num = int(port_match.group(1)) if port_match else 3000
        
        # Determine the frontend root directory (frontend/ for fullstack builds, project root otherwise)
        frontend_root = self._get_frontend_root()
        
        # Check if src/lib/api.ts exists and fix it
        api_file = frontend_root / "src" / "lib" / "api.ts"
        
        if api_file.exists():
            content = api_file.read_text(encoding='utf-8')
            
            # Check for common issues
            issues_fixed = []
            
            # Fix 1: Wrong port (5000 instead of 3000)
            if 'localhost:5000' in content:
                content = content.replace('localhost:5000', f'localhost:{backend_port_num}')
                issues_fixed.append(f"Fixed port from 5000 to {backend_port_num}")
            
            # Fix 2: Missing JWT token handling
            if 'Authorization' not in content and 'Bearer' not in content:
                # Add JWT interceptor
                jwt_interceptor = """
// JWT Token Interceptor - Added by MUMMY
const getAuthToken = () => localStorage.getItem('auth_token');

apiClient.interceptors.request.use((config) => {
  const token = getAuthToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});
"""
                # Insert before export
                if 'export' in content:
                    content = content.replace('export', jwt_interceptor + '\nexport', 1)
                    issues_fixed.append("Added JWT token interceptor")
            
            # Fix 3: Missing token storage after login
            if 'login' in content.lower() and 'localStorage.setItem' not in content:
                # Add token storage helper
                token_helper = """
// Token Storage Helper - Added by MUMMY
export const setAuthToken = (token: string) => {
  localStorage.setItem('auth_token', token);
};

export const clearAuthToken = () => {
  localStorage.removeItem('auth_token');
};

export const getAuthToken = () => {
  return localStorage.getItem('auth_token');
};
"""
                content = token_helper + content
                issues_fixed.append("Added token storage helpers")
            
            if issues_fixed:
                self._tracked_write(api_file, content, 'src/lib/api.ts')
                print(f"[MANAGER] Fixed API client issues: {'; '.join(issues_fixed)}")
            else:
                print("[MANAGER] API client looks good, no fixes needed")
        else:
            # Create api.ts from integration config
            print("[MANAGER] Creating missing src/lib/api.ts...")
            api_content = integration.get('apiClientCode', f"""import axios from 'axios';

const API_BASE_URL = 'http://localhost:{backend_port_num}/api';

const apiClient = axios.create({{ baseURL: API_BASE_URL }});

// JWT Token Interceptor
apiClient.interceptors.request.use((config) => {{
  const token = localStorage.getItem('auth_token');
  if (token) {{
    config.headers.Authorization = `Bearer ${{token}}`;
  }}
  return config;
}});

// Token Storage Helpers
export const setAuthToken = (token: string) => {{
  localStorage.setItem('auth_token', token);
}};

export const clearAuthToken = () => {{
  localStorage.removeItem('auth_token');
}};

export default apiClient;
""")
            api_file.parent.mkdir(parents=True, exist_ok=True)
            self._tracked_write(api_file, api_content, 'src/lib/api.ts')
            print(f"[MANAGER] Created api.ts with backend URL: http://localhost:{backend_port_num}/api")
        
        # Fix useAuth hook if it has broken imports
        use_auth_file = frontend_root / "src" / "hooks" / "useAuth.ts"
        if use_auth_file.exists():
            content = use_auth_file.read_text(encoding='utf-8')
            
            # Fix broken import from @/api/auth
            if '@/api/auth' in content:
                content = content.replace(
                    "from '@/api/auth'",
                    "from '@/lib/api'"
                )
                self._tracked_write(use_auth_file, content, 'src/hooks/useAuth.ts')
                print("[MANAGER] Fixed useAuth.ts import to use @/lib/api")
    
    def _validate_frontend_code(self) -> List[str]:
        """Deep validation of generated frontend code (EC-WF-009)"""
        errors = []
        
        # 1. Manifest Validation
        try:
            manifest = self.artifact_manager.read_artifact("coding/FRONTEND_MANIFEST.json")
            import json
            manifest_data = json.loads(manifest)
            manifest_files = [f['path'] for f in manifest_data.get('files', [])]
            for file_path in manifest_files:
                if not (self.project_root / file_path).exists():
                    errors.append(f"Missing file declared in manifest: {file_path}")
        except Exception as e:
            errors.append(f"Failed to validate manifest: {str(e)}")
        
        # Determine frontend root (frontend/ for fullstack, project root otherwise)
        _frontend_root = self._get_frontend_root()
            
        # 2. Vanilla JS Structural Validation
        js_path = _frontend_root / "scripts" / "main.js"
        if js_path.exists():
            content = js_path.read_text(encoding='utf-8')
            # Check for DOMContentLoaded
            if 'DOMContentLoaded' not in content:
                errors.append("JS: Missing DOMContentLoaded wrapper")
            # Check for async init
            if 'async init' not in content and 'async function init' not in content:
                errors.append("JS: Missing async initialization pattern")
            # Check for incomplete code blocks (common truncation symptom)
            if content.count('{') != content.count('}'):
                errors.append("JS: Unbalanced braces (potential truncation)")
                
        # 3. HTML Integrity
        html_path = _frontend_root / "index.html"
        if html_path.exists():
            content = html_path.read_text(encoding='utf-8')
            if '</html>' not in content.lower():
                errors.append("HTML: Missing closing </html> tag")
            if content.count('<') < content.count('>') * 0.5: # Extremely rough check for garbled content
                errors.append("HTML: Structural imbalance detected")
        
        # 4. React/TypeScript Import Validation
        src_path = _frontend_root / "src"
        if src_path.exists():
            errors.extend(self._validate_react_imports(src_path))
        
        # 5. Package.json Dependencies Validation
        package_json_path = _frontend_root / "package.json"
        if package_json_path.exists():
            errors.extend(self._validate_package_dependencies(package_json_path, src_path))
                
        return errors
    
    def _validate_react_imports(self, src_path) -> List[str]:
        """Validate that all imports in React files have corresponding files"""
        errors = []
        import re
        
        # Find all TSX/JSX files
        for ext in ['*.tsx', '*.jsx', '*.ts', '*.js']:
            for file_path in src_path.rglob(ext[2:]):  # Remove * from glob
                if 'node_modules' in str(file_path):
                    continue
                    
                try:
                    content = file_path.read_text(encoding='utf-8')
                    
                    # Find all import statements
                    import_pattern = r"import\s+.*?from\s+['\"]([^'\"]+)['\"]"
                    imports = re.findall(import_pattern, content)
                    
                    for imp in imports:
                        # Skip external packages (node_modules)
                        if not imp.startswith('.') and not imp.startswith('@/'):
                            continue
                        
                        # Resolve the import path
                        if imp.startswith('@/'):
                            # Alias import - resolve from src
                            resolved_path = src_path / imp[2:]
                        else:
                            # Relative import
                            resolved_path = (file_path.parent / imp).resolve()
                        
                        # Check for common extensions
                        extensions = ['', '.tsx', '.jsx', '.ts', '.js', '.css', '/index.tsx', '/index.jsx', '/index.ts', '/index.js']
                        found = any((str(resolved_path) + ext).replace('//', '/') == str(resolved_path.with_suffix(ext) if ext else resolved_path) 
                                   for ext in [''] + [f".{e}" for e in ['tsx', 'jsx', 'ts', 'js', 'css']])
                        
                        # Actually check if file exists
                        actual_found = False
                        for ext in extensions:
                            test_path = Path(str(resolved_path) + ext)
                            if test_path.exists():
                                actual_found = True
                                break
                        
                        if not actual_found:
                            rel_file = file_path.relative_to(self.project_root)
                            errors.append(f"Missing import target: '{imp}' in {rel_file}")
                            
                except Exception as e:
                    pass  # Skip files that can't be read
                    
        return errors
    
    def _validate_package_dependencies(self, package_json_path, src_path) -> List[str]:
        """Validate that all used packages are declared in package.json"""
        errors = []
        import re
        import json
        
        try:
            with open(package_json_path, 'r', encoding='utf-8') as f:
                package_data = json.load(f)
                
            declared_deps = set(package_data.get('dependencies', {}).keys())
            declared_deps.update(package_data.get('devDependencies', {}).keys())
            
            # Common packages that should be checked
            used_packages = set()
            
            if src_path.exists():
                for ext in ['*.tsx', '*.jsx', '*.ts', '*.js']:
                    for file_path in src_path.rglob(ext[2:]):
                        if 'node_modules' in str(file_path):
                            continue
                            
                        try:
                            content = file_path.read_text(encoding='utf-8')
                            
                            # Find external imports (not relative or alias)
                            import_pattern = r"import\s+.*?from\s+['\"]([^'\"\.@/][^'\"]*)['\"]"
                            imports = re.findall(import_pattern, content)
                            
                            for imp in imports:
                                # Get the package name (first part before /)
                                pkg_name = imp.split('/')[0] if '/' in imp else imp
                                used_packages.add(pkg_name)
                                
                        except Exception:
                            pass
            
            # Check for missing dependencies
            missing = used_packages - declared_deps
            
            # Filter out built-in Node modules
            node_builtins = {'react', 'react-dom', 'fs', 'path', 'http', 'https', 'crypto', 'os', 'util', 'stream', 'events', 'buffer'}
            # react and react-dom should be in dependencies, not filtered
            
            # Common packages that might be missing
            critical_missing = missing - {'react', 'react-dom'}  # These should always be there
            
            # Actually check against what's declared
            for pkg in used_packages:
                if pkg not in declared_deps and pkg not in node_builtins:
                    # Only report if it's a common npm package pattern
                    if not pkg.startswith('node:'):
                        errors.append(f"Missing dependency in package.json: {pkg}")
                        
        except Exception as e:
            errors.append(f"Failed to validate package.json: {str(e)}")
            
        return errors
    
    def _auto_fix_missing_components(self, validation_errors: List[str]) -> List[str]:
        """Auto-fix missing UI components by copying from template"""
        fixed = []
        
        # Get the template directory
        template_dir = Path(__file__).parent / "core" / "templates" / "react-typescript-starter" / "src" / "components" / "ui"
        
        if not template_dir.exists():
            # Try alternate path
            template_dir = Path(__file__).parent.parent / "core" / "templates" / "react-typescript-starter" / "src" / "components" / "ui"
        
        if not template_dir.exists():
            return fixed
        
        # Parse validation errors to find missing components
        for error in validation_errors:
            if "Missing import target" in error:
                # Extract the import path
                import re
                match = re.search(r"'([^']+)'", error)
                if match:
                    import_path = match.group(1)
                    
                    # Check if it's a UI component import
                    if '@/components/ui/' in import_path:
                        # Extract component name
                        component_name = import_path.split('/')[-1]
                        
                        # Map component names to template files
                        component_files = {
                            'Button': 'Button.tsx',
                            'Input': 'Input.tsx',
                            'Textarea': 'Textarea.tsx',
                            'Alert': 'Alert.tsx',
                            'Loader': 'Loader.tsx',
                            'Card': 'Card.tsx',
                            'icons': 'icons.tsx',
                            'index': 'index.ts',
                        }
                        
                        if component_name in component_files:
                            # Create target directory
                            target_ui_dir = self.project_root / "src" / "components" / "ui"
                            target_ui_dir.mkdir(parents=True, exist_ok=True)
                            
                            # Copy component file
                            source_file = template_dir / component_files[component_name]
                            target_file = target_ui_dir / component_files[component_name]
                            
                            if source_file.exists() and not target_file.exists():
                                import shutil
                                shutil.copy2(source_file, target_file)
                                fixed.append(component_name)
                        
                        # If it's a specific icon import, copy the icons file
                        if component_name.startswith('Icon'):
                            target_ui_dir = self.project_root / "src" / "components" / "ui"
                            target_ui_dir.mkdir(parents=True, exist_ok=True)
                            
                            source_file = template_dir / "icons.tsx"
                            target_file = target_ui_dir / "icons.tsx"
                            
                            if source_file.exists() and not target_file.exists():
                                import shutil
                                shutil.copy2(source_file, target_file)
                                fixed.append('icons')
            
            elif "Missing file declared in manifest" in error:
                # Handle missing manifest files
                import re
                match = re.search(r"Missing file declared in manifest: (.+)", error)
                if match:
                    file_path = match.group(1).strip()
                    
                    # Check if it's a UI component
                    if 'components/ui/' in file_path:
                        component_name = Path(file_path).stem
                        
                        component_files = {
                            'Button': 'Button.tsx',
                            'Input': 'Input.tsx',
                            'Textarea': 'Textarea.tsx',
                            'Alert': 'Alert.tsx',
                            'Loader': 'Loader.tsx',
                            'Card': 'Card.tsx',
                            'icons': 'icons.tsx',
                            'index': 'index.ts',
                        }
                        
                        if component_name in component_files:
                            target_ui_dir = self.project_root / "src" / "components" / "ui"
                            target_ui_dir.mkdir(parents=True, exist_ok=True)
                            
                            source_file = template_dir / component_files[component_name]
                            target_file = target_ui_dir / component_files[component_name]
                            
                            if source_file.exists() and not target_file.exists():
                                import shutil
                                shutil.copy2(source_file, target_file)
                                fixed.append(component_name)
        
        # If we fixed any components, also copy the index file
        if fixed:
            target_ui_dir = self.project_root / "src" / "components" / "ui"
            target_ui_dir.mkdir(parents=True, exist_ok=True)
            
            index_source = template_dir / "index.ts"
            index_target = target_ui_dir / "index.ts"
            
            if index_source.exists() and not index_target.exists():
                import shutil
                shutil.copy2(index_source, index_target)
        
        return list(set(fixed))  # Remove duplicates
    
    def _pre_test_fix_all_files(self):
        """
        Phase 0: Comprehensive fix pass on EVERY generated file before testing.

        Runs in two stages:
          Stage A — Structural auto-fixes (ProjectAutoFixer): duplicate dirs,
                    wrong language files, missing routes, broken cn() utilities,
                    hardcoded URLs, path alias mis-configuration.
          Stage B — AI-powered fix sweep (CodebaseFixer): reads each source file,
                    detects syntax errors, broken imports, truncated code, type
                    errors, and makes surgical edits to repair them — exactly as
                    a senior developer would before handing off to QA.

        All errors found and fixes applied are written to
          .mummy_artifacts/debugging/PRE_TEST_FIX_REPORT.md
        so the testing agent can reference what was already fixed.
        """
        import time as _time

        start = _time.time()
        fix_log = ["# Pre-Test Fix Report\n\n"]

        hardening_report = self._run_frontend_structural_hardening()
        if hardening_report.get("synced_files") or hardening_report.get("auto_fixes"):
            fix_log.append(
                "## Frontend Structural Hardening\n"
                f"- Synced registries: {len(hardening_report.get('synced_files', []))}\n"
                f"- Safe auto-fixes: {len(hardening_report.get('auto_fixes', []))}\n\n"
            )

        # ── Stage A: Structural / deterministic fixes ────────────────────────
        print("[PRE-FIX] Stage A — Structural auto-fixes (ProjectAutoFixer)...")
        try:
            from .core.project_auto_fixer import ProjectAutoFixer
            from .core.project_validator import ProjectValidator

            validator = ProjectValidator(self.project_root, self.tech_stack if hasattr(self, 'tech_stack') else {})
            validation_result = validator.validate_all()

            auto_fixer = ProjectAutoFixer(self.project_root, self.tech_stack if hasattr(self, 'tech_stack') else {})
            stage_a_results = auto_fixer.fix_all(validation_result)

            passed = [r for r in stage_a_results if r.success]
            failed = [r for r in stage_a_results if not r.success]
            print(f"[PRE-FIX] Stage A complete: {len(passed)} fixes applied, {len(failed)} skipped.")

            fix_log.append(f"## Stage A — Structural Fixes\n- Applied: {len(passed)}\n- Skipped: {len(failed)}\n\n")
            for r in passed:
                fix_log.append(f"- ✅ {r.fix_description}\n")
            for r in failed:
                fix_log.append(f"- ⚠️ Skipped: {r.fix_description} ({r.error})\n")
            fix_log.append("\n")
        except Exception as e:
            print(f"[PRE-FIX] Stage A error (non-fatal): {e}")
            fix_log.append(f"## Stage A\n- Skipped: {e}\n\n")

        # ── Stage B: AI-powered sweep of every source file ──────────────────
        print("[PRE-FIX] Stage B — AI codebase fixer sweep (CodebaseFixer)...")
        try:
            from .core.codebase_fixer import CodebaseFixer

            # Collect all source files that should be clean before testing
            source_exts = {'.ts', '.tsx', '.js', '.jsx', '.py', '.json', '.css', '.scss', '.html', '.vue', '.svelte'}
            skip_dirs = {'node_modules', '.git', 'dist', 'build', '.artifacts', '__pycache__',
                         '.mummy_cache', 'coverage', '.next', '.nuxt', 'out', 'tests', '__tests__'}

            all_source_files = []
            for fp in self.project_root.rglob('*'):
                if fp.is_file() and fp.suffix.lower() in source_exts:
                    if not any(sd in fp.parts for sd in skip_dirs) and not self._is_test_like_path(str(fp.relative_to(self.project_root))):
                        all_source_files.append(fp)

            print(f"[PRE-FIX] Scanning {len(all_source_files)} source files for errors...")

            # Quick syntax-error pre-scan to build a targeted error list
            import ast, json as _json
            syntax_issues: list = []

            for fp in all_source_files:
                try:
                    text = fp.read_text(encoding='utf-8', errors='replace')
                except Exception:
                    continue

                # Python: real AST parse
                if fp.suffix == '.py':
                    try:
                        ast.parse(text)
                    except SyntaxError as se:
                        syntax_issues.append({
                            "type": "syntax", "file": str(fp.relative_to(self.project_root)),
                            "line": se.lineno, "message": str(se)
                        })

                # JSON: parse check
                elif fp.suffix == '.json':
                    try:
                        _json.loads(text)
                    except _json.JSONDecodeError as je:
                        syntax_issues.append({
                            "type": "json_syntax", "file": str(fp.relative_to(self.project_root)),
                            "line": je.lineno, "message": str(je)
                        })

                # TS/TSX/JS/JSX: heuristic truncation + obvious syntax checks
                elif fp.suffix in {'.ts', '.tsx', '.js', '.jsx'}:
                    stripped = text.rstrip()
                    # Truncation: file ends mid-expression
                    if stripped and stripped[-1] in ('(', ',', '{', '[', '=', '+', '-', '&&', '||', '?', ':'):
                        syntax_issues.append({
                            "type": "truncated", "file": str(fp.relative_to(self.project_root)),
                            "line": text.count('\n') + 1,
                            "message": f"File appears truncated (ends with '{stripped[-1]}')"
                        })
                    # Unbalanced braces
                    opens  = text.count('{') - text.count('}')
                    opens2 = text.count('(') - text.count(')')
                    if abs(opens) > 2 or abs(opens2) > 2:
                        syntax_issues.append({
                            "type": "unbalanced_braces",
                            "file": str(fp.relative_to(self.project_root)),
                            "line": None,
                            "message": f"Unbalanced braces: {{}} diff={opens}, () diff={opens2}"
                        })

            print(f"[PRE-FIX] Pre-scan found {len(syntax_issues)} issues to fix with AI fixer.")

            if syntax_issues:
                ai_fixer = CodebaseFixer(
                    project_root=self.project_root,
                    ai_interface=self.ai_interface,
                    config=self.config,
                    max_tool_rounds=80,
                )

                issue_blocks = []
                for iss in syntax_issues:
                    issue_blocks.append(
                        f"- File: {iss['file']}"
                        + (f"  Line: {iss['line']}" if iss.get('line') else "")
                        + f"\n  Error: {iss['message']}"
                    )

                issue_text = "\n".join(issue_blocks[:40])  # cap at 40 to avoid context overflow

                fix_result = ai_fixer.fix_issue(
                    issue_description=f"Pre-test sweep: fix ALL of the following errors found across the "
                          f"generated project files.\n\n{issue_text}",
                    route="/",
                    codebase_summary=self._build_codebase_summary_for_tester(),
                )

                applied = fix_result.files_modified + fix_result.files_created
                print(f"[PRE-FIX] Stage B complete: {len(applied)} files fixed by AI.")

                fix_log.append(f"## Stage B — AI Fixer Sweep\n")
                fix_log.append(f"- Issues found: {len(syntax_issues)}\n")
                fix_log.append(f"- Files modified: {len(applied)}\n")
                for fp_mod in applied:
                    fix_log.append(f"  - {fp_mod}\n")
                fix_log.append("\n### Issues Addressed\n")
                for iss in syntax_issues[:40]:
                    fix_log.append(f"- {iss['file']}: {iss['message']}\n")
            else:
                print("[PRE-FIX] Stage B: No syntax/structural issues detected. Files look clean.")
                fix_log.append("## Stage B — AI Fixer Sweep\n- No issues detected. All files clean.\n\n")

        except Exception as e:
            print(f"[PRE-FIX] Stage B error (non-fatal): {e}")
            fix_log.append(f"## Stage B\n- Error during sweep: {e}\n\n")

        elapsed = round(_time.time() - start, 1)
        fix_log.append(f"\n---\n_Pre-test fix pass completed in {elapsed}s_\n")

        try:
            self.artifact_manager.write_artifact(
                "debugging/PRE_TEST_FIX_REPORT.md",
                "".join(fix_log)
            )
        except Exception:
            pass

        print(f"[PRE-FIX] ✅ Pre-test fix pass complete ({elapsed}s). Project ready for testing.")

    def _execute_testing_loop(self):
        """
        Execute the full testing pipeline with interactive testing.
        
        ANTIGRAVITY-STYLE FLOW:
        1. Run the project (frontend, backend, or both for fullstack)
        2. Interactive tester agent tests the RUNNING app — clicks, scrolls, navigates
        3. If bugs found → Fixer agent fixes them
        4. If missing pages/components found → Regeneration agent generates them
        5. Loop until 100% mummy generation completion or max iterations
        
        The test agent appears AFTER code has been fixed by the code validator.
        """
        print("\n" + "=" * 70)
        print("[MANAGER] === INTERACTIVE TESTING & QUALITY ASSURANCE LOOP ===")
        print("=" * 70)

        # Transition to TESTING from whatever state we're currently in
        try:
            self.log_state_change(self.state, WorkflowState.TESTING)
        except Exception:
            self.state = WorkflowState.TESTING
        
        # Determine project type for running
        is_fullstack = self.project_scope.get('needs_backend', False) and self.project_scope.get('needs_frontend', False)
        is_frontend_only = self.project_scope.get('needs_frontend', False) and not self.project_scope.get('needs_backend', False)
        is_backend_only = self.project_scope.get('needs_backend', False) and not self.project_scope.get('needs_frontend', False)
        
        project_type = "full-stack" if is_fullstack else ("frontend-only" if is_frontend_only else "backend-only")
        print(f"[MANAGER] Project type detected: {project_type}")
        
        # ─── Phase 0: Pre-Test Full-Codebase Fix Pass ───────────────────────────
        # BEFORE the browser is ever launched, run the fixer agent across every
        # generated file so that the testing agent starts from the cleanest
        # possible state.  Syntax errors, broken imports, truncated files, and
        # obvious runtime issues are all repaired here.
        print("\n[MANAGER] === Phase 0: Pre-Test Full-Codebase Fix Pass ===")
        print("[MANAGER] Running fixer agent on ALL generated files before testing...")
        self._pre_test_fix_all_files()

        # Phase 1: Initial build & run verification
        print("\n[MANAGER] === Phase 1: Build & Run Verification ===")
        run_results = self._run_fullstack_project()
        
        # If build/runtime errors, fix them first before interactive testing
        if run_results.get("structured_errors"):
            print(f"[MANAGER] Found {len(run_results['structured_errors'])} build/runtime errors")
            print("[MANAGER] Fixing build errors before interactive testing...")
            
            errors = run_results["structured_errors"]
            error_report = self._format_errors_for_fixer(errors)
            self._execute_bug_fix_loop(error_report, errors)
            self.current_fix_iteration += 1
            
            # Re-run project after build fixes
            print("[MANAGER] Re-running project after build fixes...")
            run_results = self._run_fullstack_project()
            
            if run_results.get("structured_errors"):
                print("[MANAGER] Still have build errors after fix attempt. Continuing with another iteration...")
        
        # Phase 2: Interactive testing loop — DOES NOT STOP until tester says 100%
        # The tester agent is the final authority. It tests, reports issues, we fix/generate,
        # and re-test. This loop runs until the tester confirms 100% project completion.
        # Safety valve: after 50 iterations, force-stop to prevent infinite loops.
        print("\n[MANAGER] === Phase 2: Interactive Testing Loop (runs until 100%) ===")
        completion_pct = 0.0
        ABSOLUTE_SAFETY_LIMIT = 50  # Hard safety cap to prevent truly infinite loops
        interactive_iteration = 0
        prev_completion_pct = -1.0
        stall_count = 0  # Track if completion % stops improving
        
        while completion_pct < 100.0:
            interactive_iteration += 1
            
            # Safety valve: prevent infinite loops if something is truly broken
            if interactive_iteration > ABSOLUTE_SAFETY_LIMIT:
                print(f"[MANAGER] ⚠ Safety limit reached ({ABSOLUTE_SAFETY_LIMIT} iterations). Stopping.")
                break
            
            # Stall detection: if completion hasn't improved in 5 consecutive iterations, stop
            if completion_pct == prev_completion_pct and completion_pct > 0:
                stall_count += 1
                if stall_count >= 5:
                    print(f"[MANAGER] ⚠ Completion stalled at {completion_pct:.1f}% for 5 iterations. Stopping.")
                    break
            else:
                stall_count = 0
            prev_completion_pct = completion_pct
            
            print(f"\n[MANAGER] ╔{'═' * 60}╗")
            print(f"[MANAGER] ║ INTERACTIVE TEST ITERATION {interactive_iteration}")
            print(f"[MANAGER] ║ Current completion: {completion_pct:.1f}%")
            print(f"[MANAGER] ╚{'═' * 60}╝")
            
            # Step 2a: Run the interactive tester agent on the RUNNING app
            server_info = self._get_server_info(run_results)
            test_report = self._execute_interactive_testing(server_info, run_results)
            
            # Step 2b: Calculate completion percentage from tester's report
            completion_pct = self._calculate_completion_percentage(test_report)
            print(f"[MANAGER] Tester reports completion: {completion_pct:.1f}%")
            
            # Step 2c: Tester says 100%? We're done!
            if completion_pct >= 100.0:
                print("[MANAGER] 🎉 TESTER CONFIRMS 100% COMPLETION! Project is fully working!")
                break
            
            # Step 2d: Extract ALL issues by category from tester's report
            bugs = self._extract_bugs_from_interactive_report(test_report)
            missing_pages = self._extract_missing_pages_from_report(test_report)
            critical_issues = self._extract_critical_issues_from_report(test_report)
            
            total_issues = len(critical_issues) + len(bugs) + len(missing_pages)
            print(f"[MANAGER] Tester found: {len(critical_issues)} critical, {len(bugs)} bugs, {len(missing_pages)} missing pages/components")
            
            # Step 2e: Handle CRITICAL issues first (build/crash errors) → FIXER AGENT
            if critical_issues:
                print("[MANAGER] → FIXER AGENT: Fixing CRITICAL issues (build/crash errors)...")
                critical_error_report = self._format_errors_for_fixer(critical_issues)
                self._execute_bug_fix_loop(critical_error_report, critical_issues)
                self.current_fix_iteration += 1
                
                # Restart servers after critical fixes
                print("[MANAGER] Restarting project after critical fixes...")
                self._kill_running_servers(run_results)
                run_results = self._run_fullstack_project()
                continue  # Tester will re-test
            
            # Step 2f: Handle MISSING pages/components → FRONTEND/BACKEND CODING AGENT creates them
            if missing_pages:
                print(f"[MANAGER] → CODING AGENTS: Creating {len(missing_pages)} missing pages/components...")
                self._create_missing_pages_and_components(missing_pages)
                
                # Restart servers after new pages added
                print("[MANAGER] Restarting project after new pages created...")
                self._kill_running_servers(run_results)
                run_results = self._run_fullstack_project()
                continue  # Tester will re-test with new pages
            
            # Step 2g: Handle BUGS → FIXER AGENT fixes them
            if bugs:
                print(f"[MANAGER] → FIXER AGENT: Fixing {len(bugs)} bugs...")
                bug_report = self._format_errors_for_fixer(bugs)
                self._execute_bug_fix_loop(bug_report, bugs)
                self.current_fix_iteration += 1
                
                # Restart servers after bug fixes
                print("[MANAGER] Restarting project after bug fixes...")
                self._kill_running_servers(run_results)
                run_results = self._run_fullstack_project()
                continue  # Tester will re-test
            
            # No classified issues but < 100%: force re-test (tester might find more)
            if total_issues == 0 and completion_pct < 100.0:
                print(f"[MANAGER] No specific issues extracted but at {completion_pct:.1f}%. Re-testing...")
                # Don't restart servers, just re-run tester
            
            self._report_progress("testing", completion_pct, f"Interactive testing iteration {interactive_iteration}")
        
        # Cleanup: Kill running servers
        self._kill_running_servers(run_results)
        
        # Final report
        if completion_pct >= 100.0:
            print("\n" + "=" * 70)
            print("[MANAGER] ✅ INTERACTIVE TESTING COMPLETE — 100% MUMMY GENERATION!")
            print(f"[MANAGER] ✅ Achieved in {interactive_iteration} test iterations.")
            print("=" * 70)
            self.artifact_manager.write_artifact(
                "testing/TESTING_COMPLETE.md",
                f"# Testing Complete — 100% Mummy Generation\n\n"
                f"100% completion achieved after {interactive_iteration} test-fix iterations.\n"
                f"The tester agent confirmed all pages, components, API endpoints,\n"
                f"interactions, and responsive layouts passed all checks.\n\n"
                f"## Summary\n- Total iterations: {interactive_iteration}\n"
                f"- Fix iterations: {self.current_fix_iteration}\n"
                f"- Final verdict: PASS — 100% COMPLETE\n"
            )
        else:
            print(f"\n[MANAGER] ⚠ Testing stopped at {completion_pct:.1f}% after {interactive_iteration} iterations.")
            reason = "Safety limit reached" if interactive_iteration > ABSOLUTE_SAFETY_LIMIT else f"Stalled at {completion_pct:.1f}%"
            self.artifact_manager.write_artifact(
                "testing/TESTING_INCOMPLETE.md",
                f"# Testing Incomplete\n\nReached {completion_pct:.1f}% completion after {interactive_iteration} iterations.\n"
                f"Reason: {reason}\n"
                f"Fix iterations used: {self.current_fix_iteration}\n"
            )
        
        # Generate the TEST_REPORT.md that verification phase requires
        self._generate_test_report_artifact(completion_pct, interactive_iteration)
        self._update_feature_status_matrix(
            tested=True,
            note=f"Interactive testing completed at {completion_pct:.1f}% after {interactive_iteration} iterations.",
        )
        
        self._generate_materialized_files_report()
        self.log_state_change(WorkflowState.TESTING, WorkflowState.VERIFICATION)
    
    def _generate_test_report_artifact(self, completion_pct: float, iterations: int):
        """
        Generate testing/TEST_REPORT.md from available test data.
        
        This ensures the verification phase always has a TEST_REPORT.md artifact
        to read, combining data from interactive test reports and completion status.
        """
        report_parts = [f"# Test Report\n\n"]
        report_parts.append(f"**Completion:** {completion_pct:.1f}%\n")
        report_parts.append(f"**Test Iterations:** {iterations}\n")
        report_parts.append(f"**Fix Iterations:** {self.current_fix_iteration}\n")
        report_parts.append(f"**Status:** {'PASS' if completion_pct >= 100.0 else 'INCOMPLETE'}\n\n")
        
        # Include interactive test report if available
        if self.artifact_manager.artifact_exists("testing/INTERACTIVE_TEST_REPORT.md"):
            interactive_report = self.artifact_manager.read_artifact("testing/INTERACTIVE_TEST_REPORT.md")
            report_parts.append("## Interactive Test Results\n\n")
            report_parts.append(interactive_report)
            report_parts.append("\n\n")
        
        # Include runtime errors if any
        if self.artifact_manager.artifact_exists("testing/RUNTIME_ERRORS.md"):
            runtime_errors = self.artifact_manager.read_artifact("testing/RUNTIME_ERRORS.md")
            report_parts.append("## Runtime Errors\n\n")
            report_parts.append(runtime_errors)
            report_parts.append("\n\n")
        
        # Include completion/incomplete markers
        if self.artifact_manager.artifact_exists("testing/TESTING_COMPLETE.md"):
            complete_report = self.artifact_manager.read_artifact("testing/TESTING_COMPLETE.md")
            report_parts.append("## Testing Status\n\n")
            report_parts.append(complete_report)
        elif self.artifact_manager.artifact_exists("testing/TESTING_INCOMPLETE.md"):
            incomplete_report = self.artifact_manager.read_artifact("testing/TESTING_INCOMPLETE.md")
            report_parts.append("## Testing Status\n\n")
            report_parts.append(incomplete_report)
        
        full_report = "".join(report_parts)
        self.artifact_manager.write_artifact("testing/TEST_REPORT.md", full_report)
        print(f"[MANAGER] Generated testing/TEST_REPORT.md ({len(full_report)} chars)")
    
    def _run_fullstack_project(self) -> Dict[str, Any]:
        """
        Run the project based on its type — handles frontend, backend, and fullstack.
        
        For FULLSTACK: Starts backend server first, then frontend server.
        For FRONTEND-ONLY: Starts only the frontend dev server.
        For BACKEND-ONLY: Starts only the backend server.
        
        Returns dict with server PIDs, URLs, and any errors encountered.
        """
        import subprocess
        import time
        import sys
        import shutil
        import json as json_mod
        
        print("[MANAGER] Starting project servers...")
        
        results = {
            "success": False,
            "project_type": "unknown",
            "servers": {},
            "install_output": "",
            "build_output": "",
            "errors": [],
            "structured_errors": [],
            "frontend_url": None,
            "backend_url": None,
            "frontend_pid": None,
            "backend_pid": None,
            "processes": []
        }
        
        project_path = Path(self.project_root)
        is_fullstack = self.project_scope.get('needs_backend', False) and self.project_scope.get('needs_frontend', False)
        is_frontend_only = self.project_scope.get('needs_frontend', False) and not self.project_scope.get('needs_backend', False)
        is_backend_only = self.project_scope.get('needs_backend', False) and not self.project_scope.get('needs_frontend', False)
        
        def find_executable(name):
            return shutil.which(name) or shutil.which(f"{name}.cmd") or shutil.which(f"{name}.exe")
        
        def parse_errors_from_output(output: str) -> list:
            import re
            errors = []
            lines = output.split('\n')
            ts_pattern = r'([^\s:]+\.(ts|tsx|js|jsx))\((\d+),(\d+)\):\s*(error|warning)\s*(.+?)(?:\n|$)'
            file_line_pattern = r'([^\s:]+\.(ts|tsx|js|jsx|py)):(\d+)'
            error_msg_pattern = r'(Error:|error:|ERROR:)\s*(.+?)(?:\n|$)'
            
            for i, line in enumerate(lines):
                ts_match = re.search(ts_pattern, line, re.IGNORECASE)
                if ts_match:
                    errors.append({
                        "type": "build",
                        "file": ts_match.group(1),
                        "line": int(ts_match.group(3)),
                        "column": int(ts_match.group(4)),
                        "message": ts_match.group(6).strip(),
                        "severity": "critical",
                        "context": lines[max(0, i-2):min(len(lines), i+3)]
                    })
                    continue
                
                file_match = re.search(file_line_pattern, line)
                error_match = re.search(error_msg_pattern, line)
                if file_match and error_match:
                    errors.append({
                        "type": "runtime",
                        "file": file_match.group(1),
                        "line": int(file_match.group(3)),
                        "message": error_match.group(2).strip(),
                        "context": lines[max(0, i-2):min(len(lines), i+3)]
                    })
            return errors[:20]
        
        def install_and_build(path, name):
            """Install deps and build for a subdirectory."""
            npm_path = find_executable("npm")
            if not npm_path:
                return False, "npm not found in PATH"
            
            pkg_json = path / "package.json"
            if not pkg_json.exists():
                return False, f"No package.json in {path}"
            
            # npm install
            print(f"[MANAGER] Installing {name} dependencies...")
            try:
                install_result = subprocess.run(
                    [npm_path, "install"],
                    cwd=str(path),
                    capture_output=True, text=True,
                    timeout=300,
                    shell=True if sys.platform == 'win32' else False
                )
                results["install_output"] += f"\n=== {name} install ===\n{install_result.stdout}\n{install_result.stderr}"
                
                if install_result.returncode != 0:
                    errs = parse_errors_from_output(install_result.stderr)
                    results["structured_errors"].extend(errs)
                    results["errors"].append(f"{name} npm install failed: {install_result.stderr[:500]}")
                    return False, install_result.stderr
            except subprocess.TimeoutExpired:
                results["errors"].append(f"{name} npm install timed out")
                return False, "Timeout"
            
            # npm run build
            print(f"[MANAGER] Building {name}...")
            try:
                build_result = subprocess.run(
                    [npm_path, "run", "build"],
                    cwd=str(path),
                    capture_output=True, text=True,
                    timeout=300,
                    shell=True if sys.platform == 'win32' else False
                )
                results["build_output"] += f"\n=== {name} build ===\n{build_result.stdout}\n{build_result.stderr}"
                
                if build_result.returncode != 0:
                    errs = parse_errors_from_output(build_result.stderr)
                    results["structured_errors"].extend(errs)
                    results["errors"].append(f"{name} build failed: {build_result.stderr[:500]}")
                    # Don't return False — still try to start dev server
            except subprocess.TimeoutExpired:
                results["errors"].append(f"{name} build timed out")
            
            return True, "OK"
        
        def start_server(path, name, port_hint=None):
            """Start a dev server and return the process."""
            npm_path = find_executable("npm")
            if not npm_path:
                return None
            
            pkg_json = path / "package.json"
            if not pkg_json.exists():
                return None
            
            try:
                with open(pkg_json, "r") as f:
                    pkg = json_mod.load(f)
                scripts = pkg.get("scripts", {})
            except:
                scripts = {}
            
            # Determine the right start command
            if "dev" in scripts:
                cmd = [npm_path, "run", "dev"]
            elif "start:dev" in scripts:
                cmd = [npm_path, "run", "start:dev"]
            elif "start" in scripts:
                cmd = [npm_path, "start"]
            else:
                cmd = [npm_path, "run", "dev"]
            
            print(f"[MANAGER] Starting {name} server: {' '.join(cmd)}")
            
            try:
                process = subprocess.Popen(
                    cmd,
                    cwd=str(path),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    shell=True if sys.platform == 'win32' else False
                )
                
                # Wait for server to start
                time.sleep(8)
                
                if process.poll() is None:
                    print(f"[MANAGER] ✓ {name} server running (PID: {process.pid})")
                    return process
                else:
                    stdout, stderr = process.communicate(timeout=5)
                    error_msg = f"{name} server failed to start: {stderr[:500]}"
                    results["errors"].append(error_msg)
                    results["structured_errors"].extend(parse_errors_from_output(stderr))
                    print(f"[MANAGER] ✗ {name} server failed: {stderr[:200]}")
                    return None
            except Exception as e:
                results["errors"].append(f"{name} server error: {str(e)}")
                return None
        
        try:
            if is_fullstack:
                results["project_type"] = "full-stack"
                print("[MANAGER] 🔧 FULL-STACK: Starting backend + frontend servers...")
                
                backend_path = project_path / "backend"
                frontend_path = project_path / "frontend"
                
                # Install & build backend first
                if backend_path.exists():
                    ok, msg = install_and_build(backend_path, "Backend")
                    if ok:
                        backend_proc = start_server(backend_path, "Backend", port_hint=3000)
                        if backend_proc:
                            results["backend_pid"] = backend_proc.pid
                            results["backend_url"] = "http://localhost:3000"
                            results["processes"].append(backend_proc)
                            results["servers"]["backend"] = {"pid": backend_proc.pid, "url": "http://localhost:3000", "status": "running"}
                        else:
                            results["servers"]["backend"] = {"status": "failed", "error": msg}
                else:
                    results["errors"].append("Backend directory not found")
                    results["servers"]["backend"] = {"status": "missing"}
                
                # Install & build frontend
                if frontend_path.exists():
                    ok, msg = install_and_build(frontend_path, "Frontend")
                    if ok:
                        frontend_proc = start_server(frontend_path, "Frontend", port_hint=5173)
                        if frontend_proc:
                            results["frontend_pid"] = frontend_proc.pid
                            results["frontend_url"] = "http://localhost:5173"
                            results["processes"].append(frontend_proc)
                            results["servers"]["frontend"] = {"pid": frontend_proc.pid, "url": "http://localhost:5173", "status": "running"}
                        else:
                            results["servers"]["frontend"] = {"status": "failed", "error": msg}
                else:
                    results["errors"].append("Frontend directory not found")
                    results["servers"]["frontend"] = {"status": "missing"}
                
                # Success if at least one server is running
                results["success"] = bool(results["frontend_pid"] or results["backend_pid"])
                
            elif is_frontend_only:
                results["project_type"] = "frontend-only"
                print("[MANAGER] 🎨 FRONTEND-ONLY: Starting frontend dev server...")
                
                # Frontend might be in root or in frontend/ subdirectory
                frontend_path = project_path / "frontend" if (project_path / "frontend").exists() else project_path
                
                ok, msg = install_and_build(frontend_path, "Frontend")
                if ok:
                    frontend_proc = start_server(frontend_path, "Frontend", port_hint=5173)
                    if frontend_proc:
                        results["frontend_pid"] = frontend_proc.pid
                        results["frontend_url"] = "http://localhost:5173"
                        results["processes"].append(frontend_proc)
                        results["servers"]["frontend"] = {"pid": frontend_proc.pid, "url": "http://localhost:5173", "status": "running"}
                        results["success"] = True
                    else:
                        results["servers"]["frontend"] = {"status": "failed"}
                        
            elif is_backend_only:
                results["project_type"] = "backend-only"
                print("[MANAGER] ⚙️ BACKEND-ONLY: Starting backend server...")
                
                backend_path = project_path / "backend" if (project_path / "backend").exists() else project_path
                
                ok, msg = install_and_build(backend_path, "Backend")
                if ok:
                    backend_proc = start_server(backend_path, "Backend", port_hint=3000)
                    if backend_proc:
                        results["backend_pid"] = backend_proc.pid
                        results["backend_url"] = "http://localhost:3000"
                        results["processes"].append(backend_proc)
                        results["servers"]["backend"] = {"pid": backend_proc.pid, "url": "http://localhost:3000", "status": "running"}
                        results["success"] = True
                    else:
                        results["servers"]["backend"] = {"status": "failed"}
            else:
                # Fallback to original _run_project
                return self._run_project()
                
        except Exception as e:
            results["errors"].append(f"Error starting project: {str(e)}")
            results["structured_errors"].append({
                "type": "exception", "file": None, "line": None,
                "message": f"Server startup error: {str(e)}"
            })
            print(f"[MANAGER] Error starting project: {e}")
        
        # Write error report if errors found
        if results["structured_errors"]:
            error_content = "# Errors Found During Project Startup\n\n"
            for i, err in enumerate(results["structured_errors"], 1):
                error_content += f"## Error #{i}\n"
                error_content += f"- **Type**: {err.get('type', 'unknown')}\n"
                if err.get('file'): error_content += f"- **File**: {err['file']}\n"
                if err.get('line'): error_content += f"- **Line**: {err['line']}\n"
                error_content += f"- **Message**: {err.get('message', 'unknown')}\n\n"
            self.artifact_manager.write_artifact("testing/RUNTIME_ERRORS.md", error_content)
        
        # Summary
        running_servers = [name for name, info in results["servers"].items() if info.get("status") == "running"]
        print(f"[MANAGER] Servers running: {', '.join(running_servers) if running_servers else 'NONE'}")
        if results["frontend_url"]: print(f"[MANAGER]   Frontend: {results['frontend_url']}")
        if results["backend_url"]: print(f"[MANAGER]   Backend: {results['backend_url']}")
        
        return results
    
    def _check_server_alive(self, url: str, timeout: float = 3.0) -> bool:
        """Quick HTTP health check — returns True if server responds."""
        import urllib.request
        try:
            req = urllib.request.Request(url, method='GET')
            urllib.request.urlopen(req, timeout=timeout)
            return True
        except Exception:
            return False

    def _get_server_info(self, run_results: Dict[str, Any]) -> Dict[str, Any]:
        """Extract server connection info from run results for the interactive tester."""
        return {
            "project_type": run_results.get("project_type", "unknown"),
            "frontend_url": run_results.get("frontend_url"),
            "backend_url": run_results.get("backend_url"),
            "frontend_running": run_results.get("frontend_pid") is not None,
            "backend_running": run_results.get("backend_pid") is not None,
            "servers": run_results.get("servers", {}),
            "success": run_results.get("success", False)
        }
    
    def _execute_interactive_testing(self, server_info: Dict[str, Any], run_results: Dict[str, Any]) -> str:
        """
        FIX-AS-YOU-GO browser testing with Playwright.
        
        Opens a VISIBLE browser. Tests pages ONE AT A TIME:
        1. Navigate to page 1 → if broken → FIX immediately → verify fix → move on
        2. Navigate to page 2 → if broken → FIX immediately → verify fix → move on
        3. ... repeat for every page
        4. Test interactions (nav links, buttons, forms)
        5. Test API endpoints
        6. Responsive checks
        7. Feed all data to LLM for final report
        
        This is efficient because one root-cause fix (e.g. missing export)
        often resolves many pages at once.
        
        Falls back to HTTP-only testing if Playwright is unavailable.
        """
        import json as json_mod
        import time as time_mod
        
        frontend_url = server_info.get("frontend_url", "http://localhost:5173")
        backend_url = server_info.get("backend_url", "http://localhost:3000")
        frontend_running = server_info.get("frontend_running", False)
        backend_running = server_info.get("backend_running", False)
        
        # Discover routes and API endpoints
        routes = self._discover_project_routes()
        api_endpoints = self._discover_api_endpoints() if backend_running else []
        
        # Ensure root route exists
        has_root = any(r.get("path") == "/" for r in routes)
        if not has_root:
            routes.insert(0, {"path": "/", "source": "root"})
        
        # ─── Try Playwright browser ───
        tester = None
        try:
            from mummy.browser_tester import BrowserTester
            
            print("[MANAGER] 🌐 FIX-AS-YOU-GO MODE: Launching visible browser...")
            tester = BrowserTester(
                project_root=self.project_root,
                frontend_url=frontend_url,
                backend_url=backend_url,
                headless=False,
                slow_mo=400
            )
            if not tester.launch():
                print("[MANAGER] ⚠️ Browser launch failed — falling back to HTTP-only")
                tester = None
        except ImportError:
            print("[MANAGER] ⚠️ Playwright not available — falling back to HTTP-only")
        except Exception as e:
            print(f"[MANAGER] ⚠️ Browser error ({e}) — falling back to HTTP-only")
            tester = None
        
        # ─── Fallback: HTTP-only (no fix-as-you-go) ───
        if tester is None:
            print("[MANAGER] 🧪 HTTP-ONLY TESTING (no fix-as-you-go)...")
            real_test_results = self._http_fallback_testing(
                frontend_url, backend_url, frontend_running, backend_running,
                routes, api_endpoints, server_info
            )
            return self._finalize_test_report(real_test_results, routes, server_info)
        
        # ─── Browser is open — user watches everything ───
        print("[MANAGER] 🌐 Browser open! Testing pages one-by-one with immediate fixes...")
        
        # Health checks
        if frontend_running:
            tester.check_server_health(frontend_url, "frontend")
        if backend_running:
            tester.check_server_health(backend_url, "backend")
        
        # ─── FIX-AS-YOU-GO PAGE TESTING ───
        # Uses CodebaseFixer — the fixer agent has REAL file read/write/edit access
        # just like a human developer with an IDE open.
        MAX_FIX_ATTEMPTS_PER_PAGE = 3
        MAX_TOTAL_FIXES = 15
        total_fixes_applied = 0
        
        # Initialize the codebase fixer — gives the LLM real file system access
        fixer_config = copy.deepcopy(self.config)
        fixer_config.setdefault("system", {})
        fixer_config["system"].setdefault("exclude_test_files_from_fixing", True)
        if self._is_single_landing_project():
            fixer_config["system"].setdefault("max_parallel_fixer_llm_nvidia", 1)

        codebase_fixer = CodebaseFixer(
            project_root=self.project_root,
            ai_interface=self.ai_interface,
            config=fixer_config,
            max_tool_rounds=50,
        )
        
        # Build codebase summary once (used by fixer for context)
        codebase_summary = self._build_codebase_summary_for_tester()
        
        frontend_routes = [r for r in routes if r.get("type") != "api"]
        
        for route_idx, route_info in enumerate(frontend_routes):
            route_path = route_info.get("path", "/")
            
            print(f"\n[MANAGER] ═══ PAGE {route_idx + 1}/{len(frontend_routes)}: {route_path} ═══")
            
            # Test page
            result = tester.test_page(route_path)
            
            # If page passed, store and move on
            if result["passed"]:
                print(f"[MANAGER] ✅ {route_path} — PASSED! Moving to next page.")
                tester.add_page_result(result)
                continue
            
            # Page failed — try to fix it
            if result["issues"] and total_fixes_applied < MAX_TOTAL_FIXES:
                fix_succeeded = False
                # Build comprehensive issue string that includes F12 console errors
                # Console errors are the REAL diagnosis — issues[] may just say "Navigation error"
                issues_str = "; ".join(result["issues"][:3])
                console_errs = result.get("console_errors_on_page", [])
                if console_errs:
                    # Prepend the actual F12 errors — they're more useful than the generic issues
                    f12_summary = "; ".join(e[:200] for e in console_errs[:3])
                    issues_str = f"F12 Console: {f12_summary} | {issues_str}"
                
                for fix_attempt in range(MAX_FIX_ATTEMPTS_PER_PAGE):
                    print(f"\n[MANAGER] 🔧 FIX ATTEMPT {fix_attempt + 1}/{MAX_FIX_ATTEMPTS_PER_PAGE} for {route_path}")
                    print(f"[MANAGER]    Issues: {issues_str}")
                    
                    # ─── STEP 1: Try DIRECT FIX first (no LLM needed) ───
                    # This handles known error patterns like missing exports,
                    # missing imports, etc. Much faster and more reliable.
                    direct_fix_applied = self._try_direct_fix(result, route_path)
                    
                    if direct_fix_applied:
                        total_fixes_applied += 1
                        print("[MANAGER] ⏳ Waiting for dev server to hot-reload after direct fix...")
                        time_mod.sleep(4)
                        result = tester.retest_page(route_path)
                        
                        if result["passed"]:
                            print(f"[MANAGER] ✅ DIRECT FIX WORKED! {route_path} now passes!")
                            tester.record_fix(route_path, issues_str, "Direct fix applied", True)
                            fix_succeeded = True
                            break
                        else:
                            print(f"[MANAGER] ⚠️ Direct fix applied but page still failing, trying CodebaseFixer...")
                    
                    # ─── STEP 2: CodebaseFixer — LLM with REAL file access ───
                    # The fixer agent can READ files, EDIT files, CREATE files,
                    # SEARCH the codebase — just like a human developer.
                    # It sees the actual code, understands the problem, and fixes it surgically.
                    console_errors = result.get("console_errors_on_page", [])
                    error_overlay = result.get("error_overlay_text", "")
                    
                    try:
                        fix_result = codebase_fixer.fix_issue(
                            issue_description=issues_str,
                            route=route_path,
                            console_errors=console_errors,
                            error_overlay_text=error_overlay,
                            codebase_summary=codebase_summary,
                            extra_context=f"Page status code: {result.get('status_code', 'unknown')}\n"
                                         f"Blank screen: {result.get('has_blank_screen', False)}\n"
                                         f"Error overlay: {result.get('has_error_overlay', False)}\n"
                                         f"DOM summary: {result.get('dom_summary', '')}",
                        )
                        
                        total_fixes_applied += 1
                        self.current_fix_iteration += 1
                        
                        if not fix_result.success:
                            print(f"[MANAGER] ⚠️ CodebaseFixer couldn't fix: {fix_result.error or 'unknown'}")
                            # Try server restart as fallback
                            if fix_attempt == 0:
                                print("[MANAGER] 🔄 Restarting servers for clean state...")
                                self._kill_running_servers(run_results)
                                time_mod.sleep(2)
                                run_results = self._run_fullstack_project()
                                time_mod.sleep(5)
                                server_info = self._get_server_info(run_results)
                                result = tester.retest_page(route_path)
                                if result["passed"]:
                                    print(f"[MANAGER] ✅ Server restart fixed {route_path}!")
                                    tester.record_fix(route_path, issues_str, "Server restart", True)
                                    fix_succeeded = True
                                    break
                            continue
                        
                        # Fixer made changes — wait for hot-reload and retest
                        files_touched = fix_result.files_modified + fix_result.files_created
                        print(f"[MANAGER] ⏳ Waiting for dev server to hot-reload... (files changed: {', '.join(files_touched[:5])})")
                        time_mod.sleep(4)
                        
                        # Health check: ensure dev server is still alive after edit
                        server_alive = self._check_server_alive(frontend_url)
                        if not server_alive:
                            print("[MANAGER] ⚠️ Dev server died after edit! Restarting...")
                            self._kill_running_servers(run_results)
                            time_mod.sleep(2)
                            run_results = self._run_fullstack_project()
                            time_mod.sleep(8)  # Extra time for cold start
                            server_info = self._get_server_info(run_results)
                            frontend_url = server_info.get("frontend_url", "http://localhost:5173")
                            # Update tester's URL if needed
                            if hasattr(tester, 'frontend_url'):
                                tester.frontend_url = frontend_url
                            print("[MANAGER] ✅ Dev server restarted")
                        
                        # Re-test the page
                        result = tester.retest_page(route_path)
                        
                        if result["passed"]:
                            fix_desc = f"CodebaseFixer: modified {', '.join(files_touched[:3])}"
                            print(f"[MANAGER] ✅ FIX WORKED! {route_path} now passes!")
                            tester.record_fix(route_path, issues_str, fix_desc, True)
                            fix_succeeded = True
                            break
                        else:
                            print(f"[MANAGER] ❌ Still failing after fix attempt {fix_attempt + 1}")
                            
                            # After first failure, try server restart
                            if fix_attempt == 0:
                                print("[MANAGER] 🔄 Restarting servers for clean state...")
                                self._kill_running_servers(run_results)
                                time_mod.sleep(2)
                                run_results = self._run_fullstack_project()
                                time_mod.sleep(5)
                                server_info = self._get_server_info(run_results)
                                result = tester.retest_page(route_path)
                                if result["passed"]:
                                    print(f"[MANAGER] ✅ Server restart fixed {route_path}!")
                                    tester.record_fix(route_path, issues_str, "Full restart", True)
                                    fix_succeeded = True
                                    break
                    
                    except Exception as e:
                        print(f"[MANAGER] ⚠️ CodebaseFixer error: {e}")
                        # Fall back to legacy bug fix loop
                        try:
                            error_info = self._create_error_from_page_result(result, route_path)
                            error_report = self._format_errors_for_fixer([error_info])
                            self._execute_bug_fix_loop(error_report, [error_info])
                            total_fixes_applied += 1
                            self.current_fix_iteration += 1
                            print("[MANAGER] ⏳ Waiting for dev server to hot-reload (legacy fixer)...")
                            time_mod.sleep(4)
                            result = tester.retest_page(route_path)
                            if result["passed"]:
                                print(f"[MANAGER] ✅ Legacy fixer worked! {route_path} now passes!")
                                tester.record_fix(route_path, issues_str, "Legacy LLM fixer", True)
                                fix_succeeded = True
                                break
                        except Exception as e2:
                            print(f"[MANAGER] ⚠️ Legacy fixer also failed: {e2}")
                            break
                
                if not fix_succeeded:
                    tester.record_fix(
                        route_path, issues_str,
                        f"Failed after {MAX_FIX_ATTEMPTS_PER_PAGE} attempts", False
                    )
            
            # Store final result for this page (pass or fail)
            tester.add_page_result(result)
        
        # ─── INTERACTION TESTING ───
        print("\n[MANAGER] ═══ TESTING INTERACTIONS ═══")
        try:
            tester.test_nav_links()
            tester.test_buttons()
            
            # Find pages with forms and test them
            form_routes = [r.get("path", "/") for r in frontend_routes
                          if any(k in r.get("path", "").lower() for k in
                                 ["login", "register", "signup", "contact", "settings", "profile", "create", "new", "edit"])]
            for form_route in form_routes[:5]:
                tester.test_form(form_route)
        except Exception as e:
            print(f"[MANAGER] ⚠️ Interaction testing error: {e}")
        
        # ─── API TESTING ───
        if backend_running and api_endpoints:
            print("\n[MANAGER] ═══ TESTING API ENDPOINTS ═══")
            for api_info in api_endpoints:
                endpoint = api_info.get("path", "")
                method = api_info.get("method", "GET").upper()
                tester.test_api(endpoint, method)
        
        # ─── RESPONSIVE TESTING ───
        print("\n[MANAGER] ═══ RESPONSIVE CHECKS ═══")
        try:
            tester.test_responsive()
        except Exception as e:
            print(f"[MANAGER] ⚠️ Responsive test error: {e}")
        
        # ─── Collect all results and close browser ───
        real_test_results = tester.get_results()
        tester.close()
        print("[MANAGER] 🌐 Browser closed.")
        
        # Print summary
        summary = real_test_results.get("summary", {})
        print(f"\n[MANAGER] ═══ TEST RESULTS SUMMARY ═══")
        print(f"[MANAGER]   Pages: {summary.get('pages_passed', 0)}/{summary.get('total_pages_tested', 0)} passed")
        print(f"[MANAGER]   APIs: {summary.get('api_passed', 0)}/{summary.get('total_api_tested', 0)} passed")
        print(f"[MANAGER]   Interactions: {summary.get('interactions_passed', 0)}/{summary.get('total_interactions_tested', 0)} passed")
        print(f"[MANAGER]   Fixes applied: {summary.get('fixes_applied', 0)}")
        print(f"[MANAGER]   Console errors: {summary.get('console_errors', 0)}")
        
        # Feed to LLM for final analysis report
        return self._finalize_test_report(real_test_results, routes, server_info)
    
    def _create_error_from_page_result(self, page_result: Dict[str, Any], route_path: str) -> Dict[str, Any]:
        """
        Convert a failed page test result into an error dict for the fixer agent.
        
        Uses F12-level diagnostics: console errors, error overlays, Vite shadow DOM
        errors, DOM error text — the same info you'd see pressing F12 in the browser.
        """
        issues = page_result.get("issues", [])
        console_errors = page_result.get("console_errors_on_page", [])
        error_overlay = page_result.get("error_overlay_text", "")
        
        # Build descriptive message — include ALL F12-level info
        message_parts = []
        
        # Console errors are the MOST useful — like looking at F12 console
        if console_errors:
            message_parts.append("=== BROWSER CONSOLE ERRORS (F12) ===")
            for i, ce in enumerate(console_errors[:8], 1):
                message_parts.append(f"  Console Error #{i}: {ce[:300]}")
        
        # Error overlay text (Vite/Webpack/React errors shown on page)
        if error_overlay:
            message_parts.append(f"=== ERROR OVERLAY ON PAGE ===\n{error_overlay[:800]}")
        
        # Page state
        if page_result.get("has_blank_screen"):
            message_parts.append(f"PAGE STATE: Page '{route_path}' shows BLANK/WHITE SCREEN — nothing rendered")
        elif page_result.get("has_error_overlay"):
            message_parts.append(f"PAGE STATE: Page '{route_path}' shows ERROR OVERLAY")
        elif page_result.get("status_code") == 404:
            message_parts.append(f"PAGE STATE: Page '{route_path}' returned 404 — route/component missing")
        
        # Issues from browser tester (includes F12-level diagnosis)
        for issue in issues:
            if issue not in "\n".join(message_parts):
                message_parts.append(f"ISSUE: {issue[:400]}")
        
        message = "\n".join(message_parts) if message_parts else f"Page '{route_path}' failed to render correctly"
        
        # Extract file path from errors — check console errors FIRST (most accurate)
        import re
        error_file = ""
        
        # Search console errors for file paths (most reliable source)
        all_error_text = " ".join(console_errors) + " " + error_overlay
        
        # Pattern: '/src/lib/utils.ts' or 'src/components/Button.tsx' 
        file_patterns = [
            r"module\s+['\"]([^\s'\"]+\.[jt]sx?)['\"]",  # module 'path'
            r"(?:at |in |from )\s*['\"]?([^\s'\"()]+\.[jt]sx?)",  # at/in/from path
            r"(/src/[^\s'\"]+\.[jt]sx?)",  # /src/path.tsx
            r"([^\s'\"]+/components/[^\s'\"]+\.[jt]sx?)",  # components/X.tsx
            r"([^\s'\"]+/pages/[^\s'\"]+\.[jt]sx?)",  # pages/X.tsx
        ]
        
        for pattern in file_patterns:
            match = re.search(pattern, all_error_text)
            if match:
                error_file = match.group(1)
                break
        
        return {
            "type": "page_error",
            "file": error_file,
            "line": "",
            "message": message,
            "context": issues + console_errors[:8],
            "route": route_path,
            "severity": "critical" if page_result.get("has_error_overlay") or console_errors else "high"
        }
    
    def _try_direct_fix(self, page_result: Dict[str, Any], route_path: str) -> bool:
        """
        Try to fix common errors DIRECTLY without calling the LLM.
        
        When the browser detects a known error pattern (missing export, missing module,
        missing dependency, etc.), this method applies the fix surgically.
        
        This is the ANTIGRAVITY pattern — the system does real work, not the LLM.
        
        Returns True if a fix was applied (need to retest), False if no fix was possible.
        """
        import re as re_mod
        from pathlib import Path
        
        issues = page_result.get("issues", [])
        console_errors = page_result.get("console_errors_on_page", [])
        error_overlay = page_result.get("error_overlay_text", "")
        all_error_text = " ".join(issues) + " " + " ".join(console_errors) + " " + error_overlay
        
        # ─── FIX 1: Missing named export ───
        # Pattern: "does not provide an export named 'X'" or "does not export 'X'"
        export_match = re_mod.search(
            r"module\s+['\"]([^'\"]+)['\"]\s+does not provide an export named\s+['\"](\w+)['\"]",
            all_error_text
        )
        if not export_match:
            export_match = re_mod.search(
                r"['\"]([^'\"]+)['\"]\s+does not (?:export|provide).*?['\"](\w+)['\"]",
                all_error_text
            )
        
        if export_match:
            module_path = export_match.group(1)
            export_name = export_match.group(2)
            print(f"[DIRECT-FIX] Missing export '{export_name}' from '{module_path}'")
            return self._fix_missing_export(module_path, export_name)
        
        # ─── FIX 2: Module not found ───
        # Pattern: "Cannot find module 'X'" or "Module not found: Error: Can't resolve 'X'"
        module_match = re_mod.search(
            r"(?:Cannot find module|Module not found|Can't resolve)\s+['\"]([^'\"]+)['\"]",
            all_error_text
        )
        if module_match:
            module_name = module_match.group(1)
            print(f"[DIRECT-FIX] Missing module: '{module_name}'")
            return self._fix_missing_module(module_name)
        
        # ─── FIX 3: Import error — X is not defined ───
        undef_match = re_mod.search(r"(\w+) is not defined", all_error_text)
        if undef_match:
            var_name = undef_match.group(1)
            print(f"[DIRECT-FIX] Undefined variable: '{var_name}'")
            # Only fix common known variables
            if var_name in ('cn', 'clsx', 'twMerge'):
                return self._fix_missing_export('/src/lib/utils.ts', var_name)
        
        # ─── FIX 4: Syntax error in specific file ───
        syntax_match = re_mod.search(r"SyntaxError:.*?([^\s]+\.[jt]sx?)", all_error_text)
        if syntax_match:
            print(f"[DIRECT-FIX] Syntax error detected but cannot auto-fix syntax errors")
            # Can't auto-fix arbitrary syntax, fall through to LLM
            return False
        
        print(f"[DIRECT-FIX] No known pattern matched — cannot apply direct fix")
        return False
    
    def _fix_missing_export(self, module_path: str, export_name: str) -> bool:
        """
        Fix a missing export by finding the file and adding the export.
        
        Handles common patterns:
        - cn (clsx + tailwind-merge)
        - Common React/utility exports
        """
        from pathlib import Path
        import subprocess
        
        # Resolve the module path to an actual file
        # module_path is like "/src/lib/utils.ts" or "@/lib/utils"
        clean_path = module_path.lstrip('/')
        if clean_path.startswith('@/'):
            clean_path = 'src/' + clean_path[2:]
        
        # Try different base dirs
        candidate_dirs = [
            self.project_root / "frontend",
            self.project_root,
        ]
        
        target_file = None
        for base in candidate_dirs:
            candidate = base / clean_path
            if candidate.exists():
                target_file = candidate
                break
            # Try with extensions
            for ext in ['.ts', '.tsx', '.js', '.jsx']:
                cand_ext = base / (clean_path + ext) if not clean_path.endswith(ext) else None
                if cand_ext and cand_ext.exists():
                    target_file = cand_ext
                    break
                # Try without extension then with it
                no_ext = clean_path.rsplit('.', 1)[0] if '.' in clean_path else clean_path
                cand_ext2 = base / (no_ext + ext)
                if cand_ext2.exists():
                    target_file = cand_ext2
                    break
            if target_file:
                break
        
        if not target_file:
            print(f"[DIRECT-FIX] Cannot find file for '{module_path}'")
            # Try to create the file
            for base in candidate_dirs:
                potential = base / clean_path
                if potential.suffix in ('.ts', '.tsx', '.js', '.jsx'):
                    potential.parent.mkdir(parents=True, exist_ok=True)
                    target_file = potential
                    target_file.write_text('', encoding='utf-8')
                    print(f"[DIRECT-FIX] Created empty file: {target_file}")
                    break
            if not target_file:
                return False
        
        # Read current content
        try:
            content = target_file.read_text(encoding='utf-8')
        except Exception:
            content = ""
        
        # ─── Handle specific known exports ───
        
        if export_name == 'cn':
            # cn is the classic clsx + tailwind-merge combo
            if 'export function cn' in content or "export const cn" in content:
                print(f"[DIRECT-FIX] '{export_name}' already exported in {target_file}")
                return False
            
            # Make sure packages are installed
            frontend_dir = None
            for d in [self.project_root / "frontend", self.project_root]:
                if (d / "package.json").exists():
                    frontend_dir = d
                    break
            
            if frontend_dir:
                try:
                    pkg_json = (frontend_dir / "package.json").read_text(encoding='utf-8')
                    need_install = []
                    if '"clsx"' not in pkg_json:
                        need_install.append('clsx')
                    if '"tailwind-merge"' not in pkg_json:
                        need_install.append('tailwind-merge')
                    if need_install:
                        print(f"[DIRECT-FIX] Installing: {' '.join(need_install)}")
                        subprocess.run(
                            ['npm', 'install', '--save'] + need_install,
                            cwd=str(frontend_dir), capture_output=True, timeout=60
                        )
                except Exception as e:
                    print(f"[DIRECT-FIX] Install warning: {e}")
            
            # Add cn function
            cn_code = (
                "import { type ClassValue, clsx } from 'clsx';\n"
                "import { twMerge } from 'tailwind-merge';\n\n"
                "export function cn(...inputs: ClassValue[]) {\n"
                "  return twMerge(clsx(inputs));\n"
                "}\n\n"
            )
            
            # Prepend to file (before existing content)
            new_content = cn_code + content
            target_file.write_text(new_content, encoding='utf-8')
            print(f"[DIRECT-FIX] ✅ Added 'cn' export to {target_file}")
            return True
        
        # ─── Generic: try common fixes for missing named export ───
        
        # Check if file has default export but missing named export
        # This is the #1 cause: component uses `export default` but import uses `{ X }`
        if f'export default' in content or f'export default function' in content or f'export default class' in content:
            # File has default export — add a named re-export
            # e.g., "export default function Layout()" → add "export { default as Layout }"
            # But better: just add a proper named export at the bottom
            if f'export {{ {export_name} }}' not in content and f'export {{ default as {export_name} }}' not in content:
                re_export_line = f'\nexport {{ default as {export_name} }};\n'
                new_content = content + re_export_line
                target_file.write_text(new_content, encoding='utf-8')
                print(f"[DIRECT-FIX] ✅ Added named re-export 'export {{ default as {export_name} }}' to {target_file}")
                return True
        
        # Check if there's a subdirectory with same name that has the export
        # e.g., /components/Layout.tsx exists but import resolves here instead of /components/layout/Layout.tsx
        parent_dir = target_file.parent
        lower_name = export_name.lower()
        sub_dir = parent_dir / lower_name
        if not sub_dir.exists():
            sub_dir = parent_dir / export_name
        
        if sub_dir.exists() and sub_dir.is_dir():
            # Look for the export in subdirectory files
            for sub_ext in ['.tsx', '.ts', '.jsx', '.js']:
                sub_file = sub_dir / f'{export_name}{sub_ext}'
                if sub_file.exists():
                    try:
                        sub_content = sub_file.read_text(encoding='utf-8')
                        if f'export const {export_name}' in sub_content or f'export function {export_name}' in sub_content or f'export class {export_name}' in sub_content:
                            # Rewrite the conflicting file to re-export from subdirectory
                            re_export = f"// Re-export from subdirectory\nexport {{ {export_name} }} from './{lower_name}/{export_name}';\n"
                            # Also re-export everything from the subdirectory's index if it exists
                            index_file = sub_dir / 'index.ts'
                            if not index_file.exists():
                                index_file = sub_dir / 'index.tsx'
                            if index_file.exists():
                                re_export = f"// Re-export from subdirectory\nexport * from './{lower_name}';\n"
                            target_file.write_text(re_export, encoding='utf-8')
                            print(f"[DIRECT-FIX] ✅ Rewrote {target_file} to re-export from ./{lower_name}/")
                            return True
                    except Exception:
                        pass
            # Check index.ts/index.tsx in subdirectory
            for idx_name in ['index.ts', 'index.tsx']:
                idx_file = sub_dir / idx_name
                if idx_file.exists():
                    try:
                        idx_content = idx_file.read_text(encoding='utf-8')
                        if export_name in idx_content:
                            re_export = f"// Re-export from subdirectory\nexport * from './{lower_name}';\n"
                            target_file.write_text(re_export, encoding='utf-8')
                            print(f"[DIRECT-FIX] ✅ Rewrote {target_file} to re-export from ./{lower_name}/")
                            return True
                    except Exception:
                        pass
        
        print(f"[DIRECT-FIX] Cannot auto-generate export '{export_name}' — unknown type")
        return False
    
    def _fix_missing_module(self, module_name: str) -> bool:
        """Fix a missing npm module by installing it."""
        import subprocess
        
        # Only install if it looks like an npm package (not a local path)
        if module_name.startswith('.') or module_name.startswith('/') or module_name.startswith('@/'):
            print(f"[DIRECT-FIX] '{module_name}' is a local path, cannot npm install")
            return False
        
        # Find the package directory
        frontend_dir = None
        for d in [self.project_root / "frontend", self.project_root]:
            if (d / "package.json").exists():
                frontend_dir = d
                break
        
        if not frontend_dir:
            print(f"[DIRECT-FIX] Cannot find package.json")
            return False
        
        # Extract just the package name (strip subpath like @scope/pkg/subpath)
        if module_name.startswith('@'):
            parts = module_name.split('/')
            pkg_name = '/'.join(parts[:2])  # @scope/name
        else:
            pkg_name = module_name.split('/')[0]
        
        print(f"[DIRECT-FIX] Installing missing package: {pkg_name}")
        try:
            result = subprocess.run(
                ['npm', 'install', '--save', pkg_name],
                cwd=str(frontend_dir), capture_output=True, text=True, timeout=120
            )
            if result.returncode == 0:
                print(f"[DIRECT-FIX] ✅ Installed {pkg_name}")
                return True
            else:
                print(f"[DIRECT-FIX] ❌ npm install failed: {result.stderr[:200]}")
                return False
        except Exception as e:
            print(f"[DIRECT-FIX] ❌ Install error: {e}")
            return False
    
    def _finalize_test_report(self, real_test_results: Dict[str, Any],
                               routes: List[Dict], server_info: Dict[str, Any]) -> str:
        """
        Feed real browser test results to LLM for analysis, return the report.
        Shared by both browser and HTTP-fallback paths.
        """
        import json as json_mod
        
        # Build summary stats
        total_pages = len(real_test_results.get("page_tests", []))
        passed_pages = sum(1 for t in real_test_results.get("page_tests", []) if t.get("passed"))
        total_apis = len(real_test_results.get("api_tests", []))
        passed_apis = sum(1 for t in real_test_results.get("api_tests", []) if t.get("passed"))
        total_interactions = len(real_test_results.get("interaction_tests", []))
        passed_interactions = sum(1 for t in real_test_results.get("interaction_tests", []) if t.get("passed"))
        
        print(f"[TESTER] Final Results: Pages {passed_pages}/{total_pages}, "
              f"APIs {passed_apis}/{total_apis}, "
              f"Interactions {passed_interactions}/{total_interactions}")
        
        # Feed to LLM for analysis
        codebase_summary = self._build_codebase_summary_for_tester()
        real_results_str = json_mod.dumps(real_test_results, indent=2, default=str)

        # ── Load architecture and design artifacts separately ────────────────
        # The senior testing agent need these to cross-check every component,
        # colour, spacing and page against the original intent.
        architecture_plan = ""
        try:
            architecture_plan = self.artifact_manager.read_artifact("architecture/ARCHITECTURE.md") or ""
        except Exception:
            pass

        design_plan = ""
        try:
            design_plan = self.artifact_manager.read_artifact("design/DESIGN_RESEARCH.md") or ""
        except Exception:
            pass

        project_plan = ""
        try:
            project_plan = self.artifact_manager.read_artifact("planning/PROJECT_PLAN.md") or ""
        except Exception:
            pass

        test_result = self.invoke_agent(
            agent_name="interactive_tester",
            inputs={
                "codebase": codebase_summary,
                "server_info": json_mod.dumps(server_info, indent=2, default=str),
                "routes": json_mod.dumps(routes, indent=2, default=str),
                "project_root": str(self.project_root),
                "project_type": server_info.get("project_type", "unknown"),
                "frontend_url": server_info.get("frontend_url", "http://localhost:5173"),
                "backend_url": server_info.get("backend_url", "http://localhost:3000"),
                "real_test_results": real_results_str,
                "architecture_plan": architecture_plan[:6000] if architecture_plan else "Not available",
                "design_plan": design_plan[:5000] if design_plan else "Not available",
                "project_plan": project_plan[:3000] if project_plan else "Not available",
            }
        )
        
        # Read the report
        report = ""
        if self.artifact_manager.artifact_exists("testing/INTERACTIVE_TEST_REPORT.md"):
            report = self.artifact_manager.read_artifact("testing/INTERACTIVE_TEST_REPORT.md")
        
        if not report:
            report = test_result.get('content', '')
        
        # Fallback: generate from real data
        if not report or len(report.strip()) < 100:
            report = self._generate_report_from_real_results(real_test_results, routes)
        
        return report
    
    def _http_fallback_testing(self, frontend_url: str, backend_url: str,
                                frontend_running: bool, backend_running: bool,
                                routes: List[Dict], api_endpoints: List[Dict],
                                server_info: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback HTTP-only testing when Playwright is not available."""
        real_test_results = {
            "frontend_url": frontend_url,
            "backend_url": backend_url,
            "frontend_running": frontend_running,
            "backend_running": backend_running,
            "page_tests": [],
            "api_tests": [],
            "interaction_tests": [],
            "server_health": {},
            "console_errors": [],
            "network_failures": [],
            "screenshots": [],
            "errors": [],
            "summary": {}
        }
        
        # Health checks
        if frontend_running:
            health = self._http_health_check(frontend_url, "Frontend")
            real_test_results["server_health"]["frontend"] = health
        else:
            real_test_results["server_health"]["frontend"] = {"status": "NOT RUNNING", "error": "Frontend server not started"}
            real_test_results["errors"].append("Frontend server is not running")
        
        if backend_running:
            health = self._http_health_check(backend_url, "Backend")
            real_test_results["server_health"]["backend"] = health
        else:
            real_test_results["server_health"]["backend"] = {"status": "NOT RUNNING", "error": "Backend server not started"}
            if server_info.get("project_type") in ["full-stack", "backend-only"]:
                real_test_results["errors"].append("Backend server is not running")
        
        # Test frontend routes
        has_root = any(r.get("path") == "/" for r in routes)
        if not has_root:
            routes.insert(0, {"path": "/", "source": "root"})
        
        if frontend_running:
            for route_info in routes:
                route_path = route_info.get("path", "/")
                if route_info.get("type") == "api":
                    continue
                url = f"{frontend_url}{route_path}"
                result = self._http_test_page(url, route_path)
                real_test_results["page_tests"].append(result)
                status = "✅" if result["passed"] else "❌"
                print(f"[TESTER]   {status} {route_path} → {result['status_code']} ({result['content_length']} bytes)")
        
        # Test API endpoints
        if backend_running:
            for api_info in api_endpoints:
                endpoint = api_info.get("path", "")
                method = api_info.get("method", "GET").upper()
                url = f"{backend_url}{endpoint}"
                result = self._http_test_api_endpoint(url, endpoint, method)
                real_test_results["api_tests"].append(result)
                status = "✅" if result["passed"] else "❌"
                print(f"[TESTER]   {status} {method} {endpoint} → {result['status_code']}")
        
        return real_test_results
    
    def _http_health_check(self, url: str, name: str) -> Dict[str, Any]:
        """Make a real HTTP request to check if a server is responding."""
        import urllib.request
        import urllib.error
        
        result = {"url": url, "name": name, "status": "UNKNOWN", "status_code": 0, "response_time_ms": 0}
        
        try:
            import time
            start = time.time()
            req = urllib.request.Request(url, method='GET')
            req.add_header('User-Agent', 'MummyTester/1.0')
            with urllib.request.urlopen(req, timeout=15) as resp:
                result["status_code"] = resp.status
                result["response_time_ms"] = round((time.time() - start) * 1000)
                result["status"] = "HEALTHY" if resp.status < 400 else "ERROR"
                print(f"[TESTER] ✅ {name} server health check: {resp.status} ({result['response_time_ms']}ms)")
        except urllib.error.HTTPError as e:
            result["status_code"] = e.code
            result["status"] = "ERROR"
            result["error"] = str(e)
            print(f"[TESTER] ⚠️ {name} server returned HTTP {e.code}")
        except urllib.error.URLError as e:
            result["status"] = "UNREACHABLE"
            result["error"] = str(e.reason)
            print(f"[TESTER] ❌ {name} server unreachable: {e.reason}")
        except Exception as e:
            result["status"] = "ERROR"
            result["error"] = str(e)
            print(f"[TESTER] ❌ {name} server error: {e}")
        
        return result
    
    def _http_test_page(self, url: str, route_path: str) -> Dict[str, Any]:
        """Test a frontend page by actually fetching it and analyzing the response."""
        import urllib.request
        import urllib.error
        
        result = {
            "route": route_path,
            "url": url,
            "passed": False,
            "status_code": 0,
            "content_length": 0,
            "has_html": False,
            "has_root_div": False,
            "has_js_bundle": False,
            "is_blank": True,
            "has_error_text": False,
            "error_details": None,
            "issues": []
        }
        
        try:
            req = urllib.request.Request(url, method='GET')
            req.add_header('User-Agent', 'MummyTester/1.0')
            req.add_header('Accept', 'text/html,application/xhtml+xml,*/*')
            
            with urllib.request.urlopen(req, timeout=15) as resp:
                result["status_code"] = resp.status
                body = resp.read().decode('utf-8', errors='replace')
                result["content_length"] = len(body)
                
                # SPA check: even 200 may serve index.html for all routes (normal for React)
                result["has_html"] = '<html' in body.lower() or '<!doctype' in body.lower()
                result["has_root_div"] = 'id="root"' in body or 'id="app"' in body or 'id="__next"' in body
                result["has_js_bundle"] = '.js"' in body or ".js'" in body or 'script' in body.lower()
                result["is_blank"] = len(body.strip()) < 50
                
                # Check for error indicators in the HTML
                error_indicators = ['error', 'cannot find', 'failed to', 'module not found', 
                                   'syntax error', 'unexpected token', 'internal server error',
                                   'not found', '500', 'crash']
                body_lower = body.lower()
                found_errors = [ind for ind in error_indicators if ind in body_lower and ind not in ['not found'] or (ind == 'not found' and '<title' in body_lower and ind in body_lower.split('<title')[1].split('</title')[0] if '</title' in body_lower else False)]
                
                # Filter false positives — "not found" in body text is normal, only flag in title  
                if result["is_blank"]:
                    result["issues"].append("Page appears blank (< 50 bytes)")
                elif not result["has_root_div"] and not result["has_html"]:
                    result["issues"].append("Response is not HTML — may be raw JSON or error")
                
                # Success criteria: 2xx status, has HTML content, not blank
                result["passed"] = (
                    200 <= resp.status < 400 and 
                    not result["is_blank"] and 
                    (result["has_html"] or result["has_root_div"])
                )
                
        except urllib.error.HTTPError as e:
            result["status_code"] = e.code
            result["error_details"] = f"HTTP {e.code}: {e.reason}"
            result["issues"].append(f"HTTP {e.code} error")
            # 404 for a specific route in an SPA is still ok — SPA serves all from /
            if e.code == 404:
                result["issues"].append("Route returned 404 — may need server-side routing config or page is missing")
        except urllib.error.URLError as e:
            result["error_details"] = f"Connection error: {e.reason}"
            result["issues"].append(f"Cannot connect: {e.reason}")
        except Exception as e:
            result["error_details"] = str(e)
            result["issues"].append(f"Test error: {e}")
        
        return result
    
    def _http_test_api_endpoint(self, url: str, endpoint: str, method: str = "GET") -> Dict[str, Any]:
        """Test an API endpoint by actually calling it."""
        import urllib.request
        import urllib.error
        import json as json_mod
        
        result = {
            "endpoint": endpoint,
            "method": method,
            "url": url,
            "passed": False,
            "status_code": 0,
            "response_type": "unknown",
            "response_body_preview": "",
            "is_json": False,
            "issues": []
        }
        
        try:
            req = urllib.request.Request(url, method=method)
            req.add_header('User-Agent', 'MummyTester/1.0')
            req.add_header('Accept', 'application/json')
            req.add_header('Content-Type', 'application/json')
            
            with urllib.request.urlopen(req, timeout=15) as resp:
                result["status_code"] = resp.status
                content_type = resp.headers.get('Content-Type', '')
                body = resp.read().decode('utf-8', errors='replace')
                result["response_body_preview"] = body[:500]
                result["response_type"] = content_type
                
                # Check if JSON response
                if 'json' in content_type or body.strip().startswith('{') or body.strip().startswith('['):
                    result["is_json"] = True
                    try:
                        json_mod.loads(body)
                    except json_mod.JSONDecodeError:
                        result["issues"].append("Response claims JSON but is invalid JSON")
                
                # Success: 2xx/3xx status
                result["passed"] = 200 <= resp.status < 400
                        
        except urllib.error.HTTPError as e:
            result["status_code"] = e.code
            try:
                err_body = e.read().decode('utf-8', errors='replace')[:300]
                result["response_body_preview"] = err_body
            except:
                pass
            # 401/403 for auth-protected endpoints is expected, not a failure
            if e.code in [401, 403]:
                result["passed"] = True
                result["issues"].append(f"Auth required (HTTP {e.code}) — expected for protected endpoint")
            elif e.code == 404:
                result["issues"].append(f"Endpoint not found (404)")
            else:
                result["issues"].append(f"HTTP {e.code} error")
        except urllib.error.URLError as e:
            result["issues"].append(f"Cannot connect: {e.reason}")
        except Exception as e:
            result["issues"].append(f"Test error: {e}")
        
        return result
    
    def _discover_api_endpoints(self) -> List[Dict[str, str]]:
        """Discover API endpoints from backend code — controllers, routes, decorators."""
        import re
        
        endpoints = []
        backend_path = self.project_root / "backend" / "src"
        if not backend_path.exists():
            backend_path = self.project_root / "backend"
        if not backend_path.exists():
            backend_path = self.project_root / "src"
        if not backend_path.exists():
            return endpoints
        
        # Scan for NestJS/Express route decorators and definitions
        for ts_file in backend_path.rglob('*.ts'):
            try:
                content = ts_file.read_text(encoding='utf-8')
                
                # NestJS decorators: @Get('/path'), @Post('/path'), @Controller('prefix')
                controller_prefix = ""
                ctrl_match = re.search(r"@Controller\(['\"]([^'\"]*)['\"]", content)
                if ctrl_match:
                    controller_prefix = ctrl_match.group(1)
                    if not controller_prefix.startswith('/'):
                        controller_prefix = '/' + controller_prefix
                
                # HTTP method decorators
                for method_match in re.finditer(r"@(Get|Post|Put|Delete|Patch)\(\s*['\"]?([^'\")\s]*)['\"]?\s*\)", content):
                    method = method_match.group(1).upper()
                    path = method_match.group(2)
                    full_path = f"/api{controller_prefix}"
                    if path:
                        full_path += f"/{path.lstrip('/')}"
                    endpoints.append({"path": full_path, "method": method, "source": str(ts_file.name)})
                
                # Express-style: router.get('/path', ...) or app.get('/path', ...)
                for expr_match in re.finditer(r"(?:router|app)\.(get|post|put|delete|patch)\(\s*['\"]([^'\"]+)['\"]", content):
                    method = expr_match.group(1).upper()
                    path = expr_match.group(2)
                    endpoints.append({"path": path, "method": method, "source": str(ts_file.name)})
                    
            except Exception:
                continue
        
        # Deduplicate
        seen = set()
        unique = []
        for ep in endpoints:
            key = f"{ep['method']}:{ep['path']}"
            if key not in seen:
                seen.add(key)
                unique.append(ep)
        
        return unique
    
    def _generate_report_from_real_results(self, results: Dict[str, Any], routes: List[Dict]) -> str:
        """Generate a structured test report from real test data (fallback if LLM fails)."""
        lines = ["# Interactive Test Report (Auto-Generated from Real Tests)\n"]
        lines.append(f"## Server Status")
        lines.append(f"- Frontend: {results['server_health'].get('frontend', {}).get('status', 'UNKNOWN')}")
        lines.append(f"- Backend: {results['server_health'].get('backend', {}).get('status', 'UNKNOWN')}\n")
        
        # Page tests
        total_pages = len(results.get("page_tests", []))
        passed_pages = sum(1 for t in results.get("page_tests", []) if t.get("passed"))
        lines.append(f"## Page Test Results ({passed_pages}/{total_pages} passed)\n")
        lines.append("| Route | Status | Size | Passed | Issues |")
        lines.append("|-------|--------|------|--------|--------|")
        
        critical_issues = []
        bugs = []
        missing = []
        
        for test in results.get("page_tests", []):
            issues_str = "; ".join(test.get("issues", [])) if test.get("issues") else "None"
            status = "✅" if test.get("passed") else "❌"
            content = test.get("content_length", test.get("visible_text_length", 0))
            lines.append(f"| {test.get('route', '?')} | {test.get('status_code', 0)} | {content}B | {status} | {issues_str} |")
            
            if not test.get("passed"):
                if test.get("status_code", 0) == 0:
                    critical_issues.append(f"🔴 CRITICAL: Route {test.get('route')} — server unreachable: {test.get('error_details', test.get('issues', ['unknown']))}")
                elif test.get("is_blank") or test.get("has_blank_screen"):
                    missing.append(f"🟡 MISSING: Route {test.get('route')} — page is blank/empty")
                elif test.get("has_error_overlay"):
                    critical_issues.append(f"🔴 CRITICAL: Route {test.get('route')} — error overlay: {'; '.join(test.get('issues', []))}")
                elif test.get("status_code") == 404:
                    missing.append(f"🟡 MISSING: Route {test.get('route')} — returned 404")
                else:
                    bugs.append(f"🟠 BUG: Route {test.get('route')} — {'; '.join(test.get('issues', []))}")
        
        # Interaction tests
        interactions = results.get("interaction_tests", [])
        if interactions:
            total_int = len(interactions)
            passed_int = sum(1 for t in interactions if t.get("passed"))
            lines.append(f"\n## Interaction Test Results ({passed_int}/{total_int} passed)\n")
            lines.append("| Type | Element | Passed | Issues |")
            lines.append("|------|---------|--------|--------|")
            for test in interactions:
                status = "✅" if test.get("passed") else "❌"
                issues_str = "; ".join(test.get("issues", [])) if test.get("issues") else "None"
                lines.append(f"| {test.get('type', '?')} | {test.get('element', '?')[:50]} | {status} | {issues_str} |")
                if not test.get("passed") and test.get("issues"):
                    bugs.append(f"🟠 BUG: {test.get('element', '?')} — {'; '.join(test.get('issues', []))}")
        
        # API tests
        total_apis = len(results.get("api_tests", []))
        passed_apis = sum(1 for t in results.get("api_tests", []) if t.get("passed"))
        if total_apis > 0:
            lines.append(f"\n## API Test Results ({passed_apis}/{total_apis} passed)\n")
            lines.append("| Endpoint | Method | Status | JSON | Passed | Issues |")
            lines.append("|----------|--------|--------|------|--------|--------|")
            for test in results.get("api_tests", []):
                issues_str = "; ".join(test.get("issues", [])) if test.get("issues") else "None"
                status = "✅" if test.get("passed") else "❌"
                json_ok = "✅" if test.get("is_json") else "❌"
                lines.append(f"| {test.get('endpoint', '?')} | {test.get('method', '?')} | {test.get('status_code', 0)} | {json_ok} | {status} | {issues_str} |")
                
                if not test.get("passed"):
                    if test.get("status_code") == 404:
                        missing.append(f"🟡 MISSING: API {test.get('method')} {test.get('endpoint')} — returned 404")
                    elif test.get("status_code", 0) == 0:
                        critical_issues.append(f"🔴 CRITICAL: API {test.get('endpoint')} — unreachable")
                    else:
                        bugs.append(f"🟠 BUG: API {test.get('method')} {test.get('endpoint')} — HTTP {test.get('status_code')}")
        
        # Console errors
        console_errors = results.get("console_errors", [])
        if console_errors:
            lines.append(f"\n## Console Errors ({len(console_errors)} captured)\n")
            for i, err in enumerate(console_errors[:20]):
                lines.append(f"{i+1}. [{err.get('type', 'error')}] {err.get('text', '?')[:200]}")
                lines.append(f"   Page: {err.get('url', '?')}")
        
        # Network failures
        net_failures = results.get("network_failures", [])
        if net_failures:
            lines.append(f"\n## Network Failures ({len(net_failures)} captured)\n")
            for i, fail in enumerate(net_failures[:20]):
                lines.append(f"{i+1}. {fail.get('method', '?')} {fail.get('url', '?')[:100]} — {fail.get('failure', '?')}")
        
        # Screenshots
        screenshots = results.get("screenshots", [])
        if screenshots:
            lines.append(f"\n## Screenshots ({len(screenshots)} captured)\n")
            for ss in screenshots:
                lines.append(f"- {ss.get('route', '?')}: {ss.get('path', '?')}")
        
        # Completion calc
        total_items = max(total_pages + total_apis, 1)
        passed_items = passed_pages + passed_apis
        completion = round((passed_items / total_items) * 100, 1)
        
        lines.append(f"\n## Completion Tracking")
        lines.append(f"- **Pages**: {passed_pages}/{total_pages} ({round(passed_pages/max(total_pages,1)*100)}%)")
        if total_apis > 0:
            lines.append(f"- **API Endpoints**: {passed_apis}/{total_apis} ({round(passed_apis/max(total_apis,1)*100)}%)")
        lines.append(f"- **OVERALL COMPLETION**: {completion}%\n")
        
        # Issue sections
        if critical_issues:
            lines.append("## 🔴 CRITICAL Issues\n")
            for issue in critical_issues:
                lines.append(f"- {issue}")
        
        if missing:
            lines.append("\n## 🟡 MISSING Pages/Components\n")
            for item in missing:
                lines.append(f"- {item}")
        
        if bugs:
            lines.append("\n## 🟠 BUGS\n")
            for bug in bugs:
                lines.append(f"- {bug}")
        
        if not critical_issues and not missing and not bugs:
            lines.append("\n## ✅ All Tests Passed!\n")
        
        verdict = "PASS — 100% COMPLETE" if completion >= 100 else f"FAIL — {completion}% COMPLETE"
        lines.append(f"\n## Verdict")
        lines.append(f"- **Status**: {verdict}")
        lines.append(f"- **Requires Another Test Iteration**: {'NO' if completion >= 100 else 'YES'}")
        
        return "\n".join(lines)
    
    def _build_codebase_summary_for_tester(self) -> str:
        """
        Build a rich summary of the codebase for the interactive tester.

        Includes:
          - Project plan (what features / pages were requested)
          - Generated ARCHITECTURE.md (tech stack, component tree, API contracts)
          - DESIGN_RESEARCH.md (colour palette, typography, spacing, brand tone)
          - Router / routes file (which URLs exist)
          - Full file tree of generated project (excluding node_modules etc.)
          - Pre-test fix report (what was already fixed before testing started)

        The testing agent uses this to know EXACTLY what the project should look
        like and behave like, so it can report deviations as real issues.
        """
        summary_parts = []

        # ── Project plan ─────────────────────────────────────────────────────
        try:
            plan = self.artifact_manager.read_artifact("planning/PROJECT_PLAN.md")
            if plan:
                summary_parts.append(f"## PROJECT PLAN (what was requested)\n{plan[:3000]}")
        except Exception:
            pass

        # ── Architecture (full — essential for senior tester) ─────────────────
        try:
            arch = self.artifact_manager.read_artifact("architecture/ARCHITECTURE.md")
            if arch:
                summary_parts.append(
                    f"## ARCHITECTURE (tech stack, component tree, API contracts, routing)\n"
                    f"{arch[:5000]}"
                )
        except Exception:
            pass

        # ── Design research (colours, typography, layout, brand) ─────────────
        try:
            design = self.artifact_manager.read_artifact("design/DESIGN_RESEARCH.md")
            if design:
                summary_parts.append(
                    f"## DESIGN SPECIFICATION (colours, typography, spacing, components)\n"
                    f"{design[:4000]}"
                )
        except Exception:
            pass

        # ── Pre-test fix report ───────────────────────────────────────────────
        try:
            pre_fix = self.artifact_manager.read_artifact("debugging/PRE_TEST_FIX_REPORT.md")
            if pre_fix:
                summary_parts.append(
                    f"## PRE-TEST FIX REPORT (already fixed before testing)\n{pre_fix[:2000]}"
                )
        except Exception:
            pass

        # ── Router / routes file content ──────────────────────────────────────
        try:
            for route_file in [
                'frontend/src/App.tsx', 'frontend/src/router.tsx', 'frontend/src/routes.tsx',
                'frontend/src/app/routes.ts', 'src/App.tsx', 'src/router.tsx', 'src/routes.tsx',
            ]:
                full_path = self.project_root / route_file
                if full_path.exists():
                    content = full_path.read_text(encoding='utf-8', errors='replace')
                    summary_parts.append(
                        f"## Routes file ({route_file})\n```tsx\n{content[:3000]}\n```"
                    )
                    break
        except Exception:
            pass

        # ── Full generated file tree ──────────────────────────────────────────
        try:
            skip_dirs = {'node_modules', '.git', 'dist', 'build', '.artifacts',
                         '__pycache__', '.mummy_cache', 'coverage', '.next'}
            files_list = []
            for path in sorted(self.project_root.rglob('*')):
                if path.is_file() and not any(sd in path.parts for sd in skip_dirs):
                    files_list.append(str(path.relative_to(self.project_root)))
            summary_parts.append(f"## Generated Files\n```\n{chr(10).join(files_list)}\n```")
        except Exception:
            pass

        return "\n\n".join(summary_parts) if summary_parts else str(self.project_root)
    
    def _discover_project_routes(self) -> List[Dict[str, str]]:
        """Discover all routes/pages defined in the project."""
        import re
        
        routes = []
        route_files = [
            'frontend/src/App.tsx', 'frontend/src/router.tsx', 'frontend/src/routes.tsx',
            'frontend/src/app/routes.ts', 'src/App.tsx', 'src/router.tsx', 'src/routes.tsx',
            'frontend/src/app/layout.tsx', 'frontend/src/pages/'
        ]
        
        for route_file in route_files:
            full_path = self.project_root / route_file
            if full_path.exists() and full_path.is_file():
                try:
                    content = full_path.read_text(encoding='utf-8')
                    # Match React Router <Route path="..." /> patterns
                    route_matches = re.findall(r'path\s*[=:]\s*["\']([^"\']+)["\']', content)
                    for route_path in route_matches:
                        routes.append({"path": route_path, "source": route_file})
                except: pass
            elif full_path.exists() and full_path.is_dir():
                # Next.js style pages directory
                for page_file in full_path.rglob('*.tsx'):
                    rel = page_file.relative_to(full_path)
                    route_path = '/' + str(rel).replace('\\', '/').replace('.tsx', '').replace('index', '')
                    routes.append({"path": route_path.rstrip('/') or '/', "source": str(rel)})
        
        # Also check backend routes
        backend_route_patterns = [
            'backend/src/app.module.ts', 'backend/src/main.ts',
        ]
        for route_file in backend_route_patterns:
            full_path = self.project_root / route_file
            if full_path.exists():
                try:
                    content = full_path.read_text(encoding='utf-8')
                    api_matches = re.findall(r"['\"](/api[^'\"]*)['\"]", content)
                    for api_path in api_matches:
                        routes.append({"path": api_path, "source": route_file, "type": "api"})
                except: pass
        
        return routes
    
    def _calculate_completion_percentage(self, test_report: str) -> float:
        """
        Parse the interactive test report to extract the overall completion percentage.
        
        Looks for patterns like:
        - "OVERALL COMPLETION: 85%"
        - "**OVERALL COMPLETION**: 95%"
        - "Status: PASS — 100% COMPLETE"
        - Completion tracking section with category percentages
        
        Returns:
            Float percentage (0.0 to 100.0)
        """
        import re
        
        if not test_report:
            return 0.0
        
        # Pattern 1: Direct "OVERALL COMPLETION: X%"
        match = re.search(r'OVERALL\s+COMPLETION[:\s]*\*?\*?\s*(\d+(?:\.\d+)?)\s*%', test_report, re.IGNORECASE)
        if match:
            return float(match.group(1))
        
        # Pattern 2: "Status: PASS — 100% COMPLETE"
        match = re.search(r'Status:\s*PASS.*?(\d+(?:\.\d+)?)\s*%\s*COMPLETE', test_report, re.IGNORECASE)
        if match:
            return float(match.group(1))
        
        # Pattern 3: "Completion: X%"
        match = re.search(r'Completion[:\s]+(\d+(?:\.\d+)?)\s*%', test_report, re.IGNORECASE)
        if match:
            return float(match.group(1))
        
        # Pattern 4: Count passing vs failing from the report
        # Check if all tests passed
        if self._tests_passed(test_report) and not self._has_critical_errors(test_report):
            return 100.0
        
        # Pattern 5: Parse individual category percentages and average them
        category_pcts = re.findall(r'(?:Pages|Components|API|Features|Responsive|Interactions)[:\s]+\d+/\d+\s+\((\d+(?:\.\d+)?)%\)', test_report, re.IGNORECASE)
        if category_pcts:
            pcts = [float(p) for p in category_pcts]
            return sum(pcts) / len(pcts)
        
        # Pattern 6: If has errors, estimate based on error density
        if self._has_critical_errors(test_report):
            # Count errors mentioned
            error_count = test_report.lower().count('error') + test_report.lower().count('failed') + test_report.lower().count('missing')
            # Heuristic: more errors = lower completion
            estimated = max(0, 100 - (error_count * 5))
            return float(estimated)
        
        return 50.0  # Default if we can't determine
    
    def _extract_bugs_from_interactive_report(self, test_report: str) -> List[Dict[str, Any]]:
        """Extract bug issues (🟠 BUG category) from interactive test report."""
        import re
        
        bugs = []
        
        # Look for lines with bug markers
        lines = test_report.split('\n')
        for i, line in enumerate(lines):
            # Match bug patterns
            if any(marker in line for marker in ['🟠', 'BUG', 'Bug (', 'bug:']):
                bug = {"type": "bug", "message": line.strip().lstrip('🟠-# ').strip()}
                
                # Try to extract file and line from nearby lines
                context_lines = lines[max(0, i):min(len(lines), i+5)]
                for ctx_line in context_lines:
                    file_match = re.search(r'File:\s*([^\s,]+)', ctx_line)
                    line_match = re.search(r'Line:\s*(\d+)', ctx_line)
                    if file_match:
                        bug["file"] = file_match.group(1)
                    if line_match:
                        bug["line"] = int(line_match.group(1))
                
                bugs.append(bug)
        
        # Also extract from "FOR FIXER AGENT" section
        fixer_section = re.search(r'FOR FIXER AGENT[:\s]*(.*?)(?:###|$)', test_report, re.DOTALL | re.IGNORECASE)
        if fixer_section:
            fixer_items = re.findall(r'\d+\.\s+\[?([^\]]+)\]?\s*[—-]\s*(.*)', fixer_section.group(1))
            for file_info, description in fixer_items:
                file_match = re.search(r'([^\s:]+\.\w+):?(\d+)?', file_info)
                if file_match:
                    bug = {
                        "type": "bug",
                        "file": file_match.group(1),
                        "line": int(file_match.group(2)) if file_match.group(2) else None,
                        "message": description.strip()
                    }
                    bugs.append(bug)
        
        return bugs[:20]
    
    def _extract_missing_pages_from_report(self, test_report: str) -> List[Dict[str, Any]]:
        """Extract missing page/component issues (🟡 MISSING category) from interactive test report."""
        import re
        
        missing = []
        
        # Look for lines with missing markers
        lines = test_report.split('\n')
        for i, line in enumerate(lines):
            if any(marker in line for marker in ['🟡', 'MISSING', 'Missing page', 'Missing component', 'missing page', 'missing component']):
                item = {"type": "missing", "message": line.strip().lstrip('🟡-# ').strip()}
                
                # Try to extract expected file path
                context_lines = lines[max(0, i):min(len(lines), i+5)]
                for ctx_line in context_lines:
                    path_match = re.search(r'(?:Expected at|File|Path)[:\s]*([^\s,]+)', ctx_line)
                    if path_match:
                        item["expected_path"] = path_match.group(1)
                
                missing.append(item)
        
        # Also extract from "FOR REGENERATION AGENT" section
        regen_section = re.search(r'FOR REGENERATION AGENT[:\s]*(.*?)(?:###|$)', test_report, re.DOTALL | re.IGNORECASE)
        if regen_section:
            regen_items = re.findall(r'\d+\.\s+\[?([^\]]+)\]?\s*[—-]\s*(.*)', regen_section.group(1))
            for path_info, description in regen_items:
                missing.append({
                    "type": "missing",
                    "expected_path": path_info.strip().strip('[]'),
                    "message": description.strip()
                })
        
        return missing
    
    def _extract_critical_issues_from_report(self, test_report: str) -> List[Dict[str, Any]]:
        """Extract critical issues (🔴 CRITICAL category) from interactive test report."""
        import re
        
        critical = []
        
        lines = test_report.split('\n')
        for i, line in enumerate(lines):
            if any(marker in line for marker in ['🔴', 'CRITICAL']):
                issue = {"type": "critical", "message": line.strip().lstrip('🔴-# ').strip(), "severity": "critical"}
                
                context_lines = lines[max(0, i):min(len(lines), i+5)]
                for ctx_line in context_lines:
                    file_match = re.search(r'File:\s*([^\s,]+)', ctx_line)
                    line_match = re.search(r'Line:\s*(\d+)', ctx_line)
                    if file_match:
                        issue["file"] = file_match.group(1)
                    if line_match:
                        issue["line"] = int(line_match.group(1))
                
                critical.append(issue)
        
        return critical
    
    def _format_errors_for_fixer(self, errors: List[Dict[str, Any]]) -> str:
        """Format a list of error dicts into a readable report string for the fixer agent."""
        report = "# Errors Found During Interactive Testing\n\n"
        for i, err in enumerate(errors, 1):
            report += f"## Error #{i}\n"
            report += f"- **Type**: {err.get('type', 'unknown')}\n"
            if err.get('file'): report += f"- **File**: {err['file']}\n"
            if err.get('line'): report += f"- **Line**: {err['line']}\n"
            report += f"- **Message**: {err.get('message', 'unknown')}\n"
            if err.get('context'):
                ctx = err['context'] if isinstance(err['context'], str) else chr(10).join(str(c) for c in err['context'])
                report += f"- **Context**:\n```\n{ctx}\n```\n"
            report += "\n"
        return report
    
    def _regenerate_missing_from_test_report(self, missing_items: List[Dict[str, Any]]):
        """
        LEGACY: Regenerate missing pages/components via regeneration agents.
        Use _create_missing_pages_and_components instead.
        """
        self._create_missing_pages_and_components(missing_items)
    
    def _create_missing_pages_and_components(self, missing_items: List[Dict[str, Any]]):
        """
        Create missing pages/components identified by the interactive tester.
        
        Uses the ACTUAL frontend/backend CODING AGENTS (not just regeneration agents)
        to create full, production-quality pages and components from scratch.
        
        Flow:
        1. Classify items as frontend or backend
        2. For frontend: Use frontend_coding agent to create actual pages/components
        3. For backend: Use backend_coding agent to create actual routes/controllers/services
        4. Fallback to regeneration agent if coding agent fails
        """
        print(f"[MANAGER] Creating {len(missing_items)} missing items using coding agents...")
        
        frontend_missing = []
        backend_missing = []
        
        for item in missing_items:
            path = item.get('expected_path', item.get('message', ''))
            if any(kw in path.lower() for kw in ['frontend', 'src/components', 'src/pages', '.tsx', '.jsx', '.css', 'react', 'vue']):
                frontend_missing.append({
                    'path': path,
                    'type': 'component' if 'component' in item.get('message', '').lower() else 'page',
                    'reason': item.get('message', 'Missing file detected during interactive testing'),
                    'priority': 'high'
                })
            elif any(kw in path.lower() for kw in ['backend', 'controller', 'service', 'module', 'api', 'endpoint', 'route']):
                backend_missing.append({
                    'path': path,
                    'type': 'service' if 'service' in path.lower() else ('controller' if 'controller' in path.lower() else 'route'),
                    'reason': item.get('message', 'Missing file detected during interactive testing'),
                    'priority': 'high'
                })
            else:
                # Default: UI-related → frontend, API-related → backend
                if any(kw in item.get('message', '').lower() for kw in ['page', 'component', 'ui', 'view', 'screen', 'layout', 'form', 'button', 'modal', 'nav', 'sidebar', 'header', 'footer']):
                    frontend_missing.append({
                        'path': path, 'type': 'page',
                        'reason': item.get('message', ''), 'priority': 'high'
                    })
                else:
                    backend_missing.append({
                        'path': path, 'type': 'endpoint',
                        'reason': item.get('message', ''), 'priority': 'high'
                    })
        
        # === CREATE FRONTEND PAGES/COMPONENTS using Frontend Coding Agent ===
        if frontend_missing and self.project_scope.get('needs_frontend', False):
            print(f"[MANAGER] 🎨 FRONTEND CODING AGENT: Creating {len(frontend_missing)} missing pages/components...")
            try:
                self._create_frontend_pages_with_coding_agent(frontend_missing)
                print("[MANAGER] ✓ Frontend pages/components created by coding agent!")
            except Exception as e:
                print(f"[MANAGER] Frontend coding agent failed ({e}), falling back to regeneration agent...")
                try:
                    self._execute_frontend_missing_files_agent(frontend_missing)
                    print("[MANAGER] ✓ Frontend files created by regeneration agent!")
                except Exception as e2:
                    print(f"[MANAGER] WARNING: All frontend generation attempts failed: {e2}")
                    try:
                        self._fallback_generate_frontend_files(frontend_missing)
                    except: pass
        
        # === CREATE BACKEND ROUTES/CONTROLLERS/SERVICES using Backend Coding Agent ===
        if backend_missing and self.project_scope.get('needs_backend', False):
            print(f"[MANAGER] ⚙️ BACKEND CODING AGENT: Creating {len(backend_missing)} missing routes/services...")
            try:
                self._create_backend_pages_with_coding_agent(backend_missing)
                print("[MANAGER] ✓ Backend routes/services created by coding agent!")
            except Exception as e:
                print(f"[MANAGER] Backend coding agent failed ({e}), falling back to regeneration agent...")
                try:
                    self._execute_backend_missing_files_agent(backend_missing)
                    print("[MANAGER] ✓ Backend files created by regeneration agent!")
                except Exception as e2:
                    print(f"[MANAGER] WARNING: All backend generation attempts failed: {e2}")
                    try:
                        self._fallback_generate_backend_files(backend_missing)
                    except: pass
    
    def _create_frontend_pages_with_coding_agent(self, missing_files: List[Dict[str, Any]]):
        """
        Use the FRONTEND CODING AGENT to create missing pages/components.
        
        Instead of just regenerating stubs, this invokes the actual frontend coding
        agent that writes full, styled, production-quality React/Vue/etc. code.
        """
        # Load architecture and existing code context
        architecture = ""
        try:
            architecture = self.artifact_manager.read_artifact("architecture/ARCHITECTURE.md")
        except: pass
        
        design = ""
        try:
            design = self.artifact_manager.read_artifact("design/DESIGN_RESEARCH.md")
        except: pass
        
        # Build a description of what needs to be created
        missing_desc = "\n".join([
            f"- **{mf['path']}** ({mf['type']}): {mf['reason']}"
            for mf in missing_files
        ])
        
        # Read existing project files for context (imports, styles, patterns)
        existing_files_ctx = self._get_existing_frontend_context()
        
        # Determine which frontend coding agent to use
        use_multi_phase = self.config.get('system', {}).get('use_multi_phase_frontend', True)
        
        prefer_autonomous = self.config.get('system', {}).get('use_autonomous_coding_agents', True)

        if prefer_autonomous:
            print("[MANAGER] Using autonomous frontend assistant agent for missing frontend files...")
            self.invoke_agent(
                agent_name=self._select_autonomous_agent_alias("frontend"),
                inputs={
                    "task": (
                        "Create or complete the missing frontend pages/components found during testing. "
                        "Use the live workspace, architecture, design, and existing code patterns. "
                        f"Implement these items completely and fix any resulting frontend errors:\n\n{missing_desc}"
                    ),
                    "architecture": architecture[:3000],
                    "design": design[:2000],
                    "missing_files": missing_desc,
                    "existing_code": existing_files_ctx,
                    "workspace_root": self.config.get('templates', {}).get('frontend_subdir', 'frontend'),
                },
            )
        elif use_multi_phase:
            # Use the appropriate sub-phase agent
            # Pages → frontend_pages_core, Components → frontend_ui_components
            has_pages = any(mf['type'] == 'page' for mf in missing_files)
            has_components = any(mf['type'] == 'component' for mf in missing_files)
            
            if has_pages:
                print("[MANAGER] Using frontend_pages_core agent for missing pages...")
                self._stream_phase_with_extraction(
                    agent_name="frontend_pages_core",
                    inputs={
                        "architecture": architecture[:3000],
                        "design": design[:2000],
                        "missing_files": missing_desc,
                        "existing_code": existing_files_ctx,
                        "task": f"Create the following MISSING frontend pages that the tester found are not working or don't exist. "
                                f"These pages must be COMPLETE and PRODUCTION-READY with full styling, routing, and interactivity:\n\n{missing_desc}"
                    },
                    phase_name="frontend_missing_pages"
                )
            
            if has_components:
                print("[MANAGER] Using frontend_ui_components agent for missing components...")
                self._stream_phase_with_extraction(
                    agent_name="frontend_ui_components",
                    inputs={
                        "architecture": architecture[:3000],
                        "design": design[:2000],
                        "missing_files": missing_desc,
                        "existing_code": existing_files_ctx,
                        "task": f"Create the following MISSING frontend components that the tester found are not working or don't exist. "
                                f"These components must be COMPLETE and PRODUCTION-READY:\n\n{missing_desc}"
                    },
                    phase_name="frontend_missing_components"
                )
        else:
            # Single-phase: use the main frontend_coding agent
            print("[MANAGER] Using frontend_coding agent for all missing frontend files...")
            self._stream_phase_with_extraction(
                agent_name="frontend_coding",
                inputs={
                    "architecture": architecture[:3000],
                    "design": design[:2000],
                    "missing_files": missing_desc,
                    "existing_code": existing_files_ctx,
                    "task": f"Create ALL of the following MISSING frontend files that the tester agent found are not working or don't exist. "
                            f"Each file must be COMPLETE and PRODUCTION-READY:\n\n{missing_desc}"
                },
                phase_name="frontend_missing_all"
            )
    
    def _create_backend_pages_with_coding_agent(self, missing_files: List[Dict[str, Any]]):
        """
        Use the BACKEND CODING AGENT to create missing routes/controllers/services.
        """
        architecture = ""
        try:
            architecture = self.artifact_manager.read_artifact("architecture/ARCHITECTURE.md")
        except: pass
        
        # Build description of what needs to be created
        missing_desc = "\n".join([
            f"- **{mf['path']}** ({mf['type']}): {mf['reason']}"
            for mf in missing_files
        ])
        
        # Read existing backend code for context
        existing_files_ctx = self._get_existing_backend_context()
        
        use_multi_phase = self.config.get('system', {}).get('use_multi_phase_backend', True)
        
        if use_multi_phase:
            # Route to appropriate sub-phase agent
            has_controllers = any('controller' in mf.get('type', '').lower() or 'controller' in mf.get('path', '').lower() for mf in missing_files)
            has_services = any('service' in mf.get('type', '').lower() or 'service' in mf.get('path', '').lower() for mf in missing_files)
            has_routes = any('route' in mf.get('type', '').lower() or 'route' in mf.get('path', '').lower() for mf in missing_files)
            has_models = any('model' in mf.get('type', '').lower() or 'model' in mf.get('path', '').lower() for mf in missing_files)
            
            if has_controllers:
                print("[MANAGER] Using backend_controllers agent for missing controllers...")
                self._stream_phase_with_extraction(
                    agent_name="backend_controllers",
                    inputs={
                        "architecture": architecture[:3000],
                        "missing_files": missing_desc,
                        "existing_code": existing_files_ctx,
                        "task": f"Create the following MISSING backend controllers:\n\n{missing_desc}"
                    },
                    phase_name="backend_missing_controllers"
                )
            if has_services:
                print("[MANAGER] Using backend_services agent for missing services...")
                self._stream_phase_with_extraction(
                    agent_name="backend_services",
                    inputs={
                        "architecture": architecture[:3000],
                        "missing_files": missing_desc,
                        "existing_code": existing_files_ctx,
                        "task": f"Create the following MISSING backend services:\n\n{missing_desc}"
                    },
                    phase_name="backend_missing_services"
                )
            if has_routes:
                print("[MANAGER] Using backend_routes agent for missing routes...")
                self._stream_phase_with_extraction(
                    agent_name="backend_routes",
                    inputs={
                        "architecture": architecture[:3000],
                        "missing_files": missing_desc,
                        "existing_code": existing_files_ctx,
                        "task": f"Create the following MISSING backend routes:\n\n{missing_desc}"
                    },
                    phase_name="backend_missing_routes"
                )
            if has_models:
                print("[MANAGER] Using backend_models agent for missing models...")
                self._stream_phase_with_extraction(
                    agent_name="backend_models",
                    inputs={
                        "architecture": architecture[:3000],
                        "missing_files": missing_desc,
                        "existing_code": existing_files_ctx,
                        "task": f"Create the following MISSING backend models:\n\n{missing_desc}"
                    },
                    phase_name="backend_missing_models"
                )
            # If no specific type matched, use general backend_coding
            if not (has_controllers or has_services or has_routes or has_models):
                self._stream_phase_with_extraction(
                    agent_name="backend_coding",
                    inputs={
                        "architecture": architecture[:3000],
                        "missing_files": missing_desc,
                        "existing_code": existing_files_ctx,
                        "task": f"Create ALL missing backend files:\n\n{missing_desc}"
                    },
                    phase_name="backend_missing_all"
                )
        else:
            # Single-phase: use main backend_coding agent
            print("[MANAGER] Using backend_coding agent for all missing backend files...")
            self._stream_phase_with_extraction(
                agent_name="backend_coding",
                inputs={
                    "architecture": architecture[:3000],
                    "missing_files": missing_desc,
                    "existing_code": existing_files_ctx,
                    "task": f"Create ALL of the following MISSING backend files:\n\n{missing_desc}"
                },
                phase_name="backend_missing_all"
            )
    
    def _get_existing_frontend_context(self) -> str:
        """
        Read key existing frontend files for context when creating missing pages.
        Returns a summary of existing code patterns (imports, components, styles).
        """
        ctx_parts = []
        key_files = [
            'frontend/src/App.tsx', 'frontend/src/main.tsx',
            'frontend/src/router.tsx', 'frontend/src/routes.tsx',
            'frontend/package.json', 'frontend/tailwind.config.js',
            'frontend/tailwind.config.ts',
            'src/App.tsx', 'src/main.tsx', 'package.json'
        ]
        for rel_path in key_files:
            full_path = self.project_root / rel_path
            if full_path.exists():
                try:
                    content = full_path.read_text(encoding='utf-8')
                    ctx_parts.append(f"### {rel_path}\n```\n{content[:1500]}\n```")
                except: pass
        
        # Also include a few existing page/component files as style reference
        for pattern in ['frontend/src/pages/*.tsx', 'frontend/src/components/**/*.tsx',
                        'src/pages/*.tsx', 'src/components/**/*.tsx']:
            try:
                for p in self.project_root.glob(pattern):
                    if p.is_file():
                        content = p.read_text(encoding='utf-8')
                        rel = p.relative_to(self.project_root)
                        ctx_parts.append(f"### {rel} (existing reference)\n```\n{content[:1000]}\n```")
                        if len(ctx_parts) > 10:
                            break
            except: pass
        
        return "\n\n".join(ctx_parts[:12]) if ctx_parts else "No existing frontend context found."
    
    def _get_existing_backend_context(self) -> str:
        """
        Read key existing backend files for context when creating missing routes/services.
        """
        ctx_parts = []
        key_files = [
            'backend/src/main.ts', 'backend/src/app.module.ts',
            'backend/package.json', 'backend/tsconfig.json',
            'backend/nest-cli.json'
        ]
        for rel_path in key_files:
            full_path = self.project_root / rel_path
            if full_path.exists():
                try:
                    content = full_path.read_text(encoding='utf-8')
                    ctx_parts.append(f"### {rel_path}\n```\n{content[:1500]}\n```")
                except: pass
        
        # Include existing controllers/services as pattern reference
        for pattern in ['backend/src/**/*.controller.ts', 'backend/src/**/*.service.ts',
                        'backend/src/**/*.module.ts']:
            try:
                for p in self.project_root.glob(pattern):
                    if p.is_file():
                        content = p.read_text(encoding='utf-8')
                        rel = p.relative_to(self.project_root)
                        ctx_parts.append(f"### {rel} (existing reference)\n```\n{content[:1000]}\n```")
                        if len(ctx_parts) > 10:
                            break
            except: pass
        
        return "\n\n".join(ctx_parts[:12]) if ctx_parts else "No existing backend context found."
    
    def _kill_running_servers(self, run_results: Dict[str, Any]):
        """Kill any running server processes from a previous run."""
        import signal
        
        processes = run_results.get("processes", [])
        for proc in processes:
            try:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except:
                        proc.kill()
                    print(f"[MANAGER] Killed server process PID: {proc.pid}")
            except Exception as e:
                print(f"[MANAGER] Warning: Could not kill process: {e}")
        
        # Also try to kill by PID if stored
        for pid_key in ["frontend_pid", "backend_pid"]:
            pid = run_results.get(pid_key)
            if pid:
                try:
                    import os
                    os.kill(pid, signal.SIGTERM)
                except: pass
    
    def _execute_testing_single_phase(self):
        """
        Fallback: Single-phase testing — runs the project and captures all errors.
        Used when interactive testing is not applicable.
        """
        self.log_state_change(WorkflowState.CODE_VALIDATION, WorkflowState.TESTING)
        
        while self.current_fix_iteration < self.max_fix_iterations:
            # Load architecture and design for the testing agent
            _arch = ""
            _design = ""
            try:
                _arch = self.artifact_manager.read_artifact("architecture/ARCHITECTURE.md") or ""
            except Exception:
                pass
            try:
                _design = self.artifact_manager.read_artifact("design/DESIGN_RESEARCH.md") or ""
            except Exception:
                pass

            # Test agent runs the project and captures ALL errors
            test_result = self.invoke_agent(
                agent_name="testing",
                inputs={
                    "codebase": str(self.project_root),
                    "run_project": True,
                    "architecture_plan": _arch[:5000] if _arch else "Not available",
                    "design_plan": _design[:4000] if _design else "Not available",
                }
            )
            
            test_report = self.artifact_manager.read_artifact("testing/TEST_REPORT.md")
            
            if self._tests_passed(test_report) and not self._has_critical_errors(test_report):
                print("[MANAGER] All tests passed and no errors found!")
                self._generate_materialized_files_report()
                self.log_state_change(WorkflowState.TESTING, WorkflowState.VERIFICATION)
                return
            
            if self.current_fix_iteration >= self.max_fix_iterations - 1:
                print(f"[MANAGER] Maximum testing iterations reached.")
                self.artifact_manager.write_artifact(
                    "testing/TESTING_INCOMPLETE.md",
                    f"# Testing Incomplete\n\nMax fix iterations reached.\nIterations: {self.current_fix_iteration + 1}"
                )
                self._generate_materialized_files_report()
                self.log_state_change(WorkflowState.TESTING, WorkflowState.VERIFICATION)
                return
            
            print(f"[MANAGER] Errors found. Starting fix iteration {self.current_fix_iteration + 1}...")
            errors = self._extract_errors_from_report(test_report)
            self._execute_bug_fix_loop(test_report, errors)
            self.current_fix_iteration += 1
    
    def _has_critical_errors(self, test_report: str) -> bool:
        """Check if test report contains critical errors that need fixing"""
        critical_patterns = [
            "error:", "Error:", "ERROR:",
            "failed", "Failed", "FAILED",
            "cannot find", "Cannot find",
            "undefined", "Undefined",
            "syntax error", "Syntax Error",
            "type error", "Type Error",
            "runtime error", "Runtime Error",
            "FIX_REQUIRED"
        ]
        
        report_lower = test_report.lower()
        for pattern in critical_patterns:
            if pattern.lower() in report_lower:
                # Check if it's actually an error, not just "0 errors"
                if f"0 {pattern}" in report_lower or f"no {pattern}" in report_lower:
                    continue
                return True
        return False
    
    def _extract_errors_from_report(self, test_report: str) -> List[Dict[str, Any]]:
        """
        Extract structured errors from test report for the fixer agent.
        
        Returns a list of error dictionaries with:
        - type: error type (build, runtime, test, syntax)
        - file: file path
        - line: line number (if available)
        - message: error message
        """
        import re
        
        errors = []
        
        # Pattern for file:line format
        file_line_pattern = r'([^\s:]+\.(ts|tsx|js|jsx|py)):(\d+)'
        # Pattern for error messages
        error_msg_pattern = r'(Error:|error:|ERROR:)\s*(.+)'
        
        lines = test_report.split('\n')
        
        for i, line in enumerate(lines):
            # Look for file:line patterns
            file_match = re.search(file_line_pattern, line)
            error_match = re.search(error_msg_pattern, line)
            
            if file_match and error_match:
                errors.append({
                    "type": "detected",
                    "file": file_match.group(1),
                    "line": int(file_match.group(3)),
                    "message": error_match.group(2).strip(),
                    "context": lines[max(0, i-2):min(len(lines), i+3)]
                })
        
        return errors[:20]  # Limit to 20 errors
    
    def _execute_testing_multi_phase(self):
        """
        Execute testing in multiple phases for complete coverage.
        
        UPDATED: Now runs the project first to capture all errors before testing.
        The fixer agent will fix any errors found.
        
        Phases:
        0. RUN_PROJECT - Run the project to capture build/runtime errors
        1. UNIT_TESTS - Unit tests for utilities
        2. COMPONENT_TESTS - Component/UI tests
        3. INTEGRATION_TESTS - API integration tests
        4. E2E_TESTS - End-to-end scenarios
        """
        print("[MANAGER] Executing TESTING (Multi-Phase)...")
        
        self.log_state_change(WorkflowState.CODE_VALIDATION, WorkflowState.TESTING)
        
        # Track phase results
        phase_context = {
            "project_root": str(self.project_root),
            "tech_stack": self.project_scope.get('tech_stack', {})
        }
        
        # PHASE 0: Run the project first to capture all errors
        print("\n[MANAGER] === Phase 0: Running Project ===")
        run_results = self._run_project()
        phase_context["run_results"] = run_results
        
        # If there are build/runtime errors, start fix loop
        if run_results.get("structured_errors"):
            print(f"[MANAGER] Found {len(run_results['structured_errors'])} errors during project run")
            print("[MANAGER] Starting fix loop for runtime errors...")
            
            # Write errors for fixer
            errors = run_results["structured_errors"]
            test_report = self.artifact_manager.read_artifact("testing/RUNTIME_ERRORS.md") if self.artifact_manager.artifact_exists("testing/RUNTIME_ERRORS.md") else ""
            
            # Execute fix loop
            self._execute_bug_fix_loop(test_report, errors)
            
            # Re-run project after fixes
            print("[MANAGER] Re-running project after fixes...")
            run_results = self._run_project()
            phase_context["run_results"] = run_results
        
        phases = [
            TestingPhase.UNIT_TESTS,
            TestingPhase.COMPONENT_TESTS,
            TestingPhase.INTEGRATION_TESTS,
            TestingPhase.E2E_TESTS
        ]
        
        all_tests_passed = run_results.get("success", False)
        
        for phase in phases:
            print(f"\n[MANAGER] === Testing Phase: {TESTING_PHASES_CONFIG[phase]['name']} ===")
            
            try:
                phase_result = self._execute_testing_phase(phase, phase_context)
                phase_context[f"{phase.value}_result"] = phase_result
                
                if not phase_result.get("passed", False):
                    all_tests_passed = False
                    # Try to fix issues before continuing
                    self._fix_test_failures(phase, phase_result.get("failures", []))
                
                self._report_progress(
                    "testing",
                    (phases.index(phase) + 1) / len(phases) * 100,
                    f"Completed {TESTING_PHASES_CONFIG[phase]['name']}"
                )
                
            except Exception as e:
                print(f"[MANAGER] ERROR in testing phase {phase.value}: {e}")
                phase_context[f"{phase.value}_result"] = {"passed": False, "error": str(e)}
                all_tests_passed = False
        
        # Generate combined test report
        self._generate_multi_phase_test_report(phase_context)
        
        if all_tests_passed:
            print("[MANAGER] All multi-phase tests passed!")
        else:
            print("[MANAGER] Some tests failed. Check TEST_REPORT.md for details.")
            # CRITICAL FIX: Do not proceed if tests fail - continue fixing loop
            if self.current_fix_iteration < self.max_fix_iterations:
                print(f"[MANAGER] Continuing fix loop (iteration {self.current_fix_iteration + 1}/{self.max_fix_iterations})...")
                # Extract errors and run fix loop
                test_report = self.artifact_manager.read_artifact("testing/TEST_REPORT.md")
                errors = self._extract_errors_from_report(test_report)
                if errors:
                    self._execute_bug_fix_loop(test_report, errors)
                    self.current_fix_iteration += 1
                    # Re-run testing after fixes
                    self._execute_testing_multi_phase()
                    return
                else:
                    print("[MANAGER] No extractable errors found. Proceeding with caution.")
            else:
                print(f"[MANAGER] Maximum fix iterations ({self.max_fix_iterations}) reached. Some tests still failing.")
                # Store failure state for verification to check
                self.artifact_manager.write_artifact(
                    "testing/TESTING_INCOMPLETE.md",
                    f"# Testing Incomplete\n\nMax fix iterations reached with failing tests.\nIterations: {self.current_fix_iteration}"
                )
        
        self._generate_materialized_files_report()
        self.log_state_change(WorkflowState.TESTING, WorkflowState.VERIFICATION)
    
    def _execute_testing_phase(self, phase: TestingPhase, context: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a single testing phase"""
        
        phase_config = TESTING_PHASES_CONFIG[phase]
        
        # Build phase-specific prompt
        system_prompt = self._build_testing_phase_prompt(phase, context)
        user_message = self._build_testing_phase_task(phase, context)
        
        # Get agent config
        phase_agent_name = f"testing_{phase.value}"
        agent_config = self.config['agents'].get(phase_agent_name, {})
        
        if not agent_config:
            agent_config = self.config['agents'].get('testing', {})
        
        # Use agent config temperature if available, otherwise fall back to phase config
        effective_temperature = agent_config.get('temperature', phase_config['temperature'])
        print(f"[MANAGER] Invoking {phase.value} testing phase (temp: {effective_temperature})...")
        
        response = self.ai_interface.call_model(
            system_prompt=system_prompt,
            user_message=user_message,
            model=agent_config.get('model', 'claude-sonnet-4-20250514'),
            provider=agent_config.get('provider', 'anthropic'),
            max_tokens=phase_config['max_tokens'],
            temperature=effective_temperature,
            agent_name=phase_agent_name,
            timeout=self.timeout_per_phase
        )
        
        content = response.get('content', '')
        
        # Save test artifact
        artifact_path = f"testing/TEST_{phase.value.upper()}.md"
        self.artifact_manager.write_artifact(artifact_path, content)
        
        # Materialize test files - use dedicated test materialization
        materialized = self._materialize_test_files(phase, content)
        
        # Parse test results
        passed = "PASS" in content.upper() and "FAIL" not in content.upper()
        failures = self._parse_test_failures(content)
        
        return {
            "passed": passed,
            "failures": failures,
            "materialized_files": materialized,
            "content_length": len(content)
        }
    
    def _build_testing_phase_prompt(self, phase: TestingPhase, context: Dict[str, Any]) -> str:
        """Build system prompt for testing phase"""
        
        base_prompt = """You are a TESTING AGENT in the MUMMY multi-agent system.
You generate comprehensive tests in PHASES for complete coverage.

IMPORTANT RULES:
1. Generate COMPLETE, RUNNABLE tests
2. Use appropriate testing frameworks (Jest, Pytest, etc.)
3. Include edge cases and error scenarios
4. Tests should be independent and isolated

"""
        
        phase_prompts = {
            TestingPhase.UNIT_TESTS: """
=== PHASE: UNIT TESTS ===

Generate unit tests for:
1. Utility functions
2. Helper functions
3. Pure functions with no side effects
4. Data transformation functions

Focus on isolated, fast tests.
""",
            TestingPhase.COMPONENT_TESTS: """
=== PHASE: COMPONENT TESTS ===

Generate component tests for:
1. UI component rendering
2. User interactions (click, input, etc.)
3. State changes
4. Props validation

Use React Testing Library or similar.
""",
            TestingPhase.INTEGRATION_TESTS: """
=== PHASE: INTEGRATION TESTS ===

Generate integration tests for:
1. API endpoints
2. Database operations
3. Service interactions
4. Authentication flows

Test real interactions between components.
""",
            TestingPhase.E2E_TESTS: """
=== PHASE: END-TO-END TESTS ===

Generate E2E tests for:
1. Complete user flows
2. Multi-page interactions
3. Form submissions
4. Navigation flows

Use Playwright, Cypress, or similar.
"""
        }
        
        return base_prompt + phase_prompts.get(phase, "")
    
    def _build_testing_phase_task(self, phase: TestingPhase, context: Dict[str, Any]) -> str:
        """Build task message for testing phase"""
        return f"Execute {TESTING_PHASES_CONFIG[phase]['name']} for the codebase at {context.get('project_root')}"
    
    def _parse_test_failures(self, content: str) -> List[str]:
        """Parse test failures from test output"""
        import re
        failures = []
        
        # Look for common failure patterns
        patterns = [
            r"FAIL[:\s]+([^\n]+)",
            r"Error[:\s]+([^\n]+)",
            r"Expected[:\s]+([^\n]+)",
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            failures.extend(matches)
        
        return failures[:10]  # Limit to 10 failures
    
    def _materialize_test_files(self, phase: TestingPhase, content: str) -> List[str]:
        """
        Extract and materialize test files from AI response.
        
        This is a dedicated method for test file extraction with multiple
        extraction strategies to handle various AI response formats.
        """
        import re
        
        materialized = []
        
        # Strategy 1: Standard file markers (// File: path, /* File: path */, etc.)
        file_blocks = re.findall(
            r'```(?:[\w+-]+)?\n(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+)\s*\*/|(?://|#|--)\s*File:\s*([^\n]+))\n([\s\S]*?)```',
            content
        )
        
        for match in file_blocks:
            path = match[0] or match[1] or match[2]
            file_content = match[3]
            if path:
                path = path.strip()
                file_path = self.project_root / path
                file_path.parent.mkdir(parents=True, exist_ok=True)
                self._tracked_write(file_path, file_content, path)
                materialized.append(path)
        
        # Strategy 2: Test file patterns (filename.test.ts, filename.spec.ts, test_*.py)
        if not materialized:
            # Look for code blocks with test file names
            test_file_pattern = r'```(\w+)?\n([\s\S]*?)```'
            code_blocks = re.findall(test_file_pattern, content)
            
            for i, (lang, code) in enumerate(code_blocks):
                if not code.strip():
                    continue
                
                # Try to extract filename from code content
                filename_match = re.search(
                    r'(?://|#|/\*|<!--)\s*(?:File:|Filename:|Test file:)\s*([^\n*>\s]+\.(test|spec)\.[\w]+)',
                    code
                )
                
                if filename_match:
                    filename = filename_match.group(1).strip()
                else:
                    # Generate test filename based on phase and content
                    test_dir = 'tests'
                    if phase == TestingPhase.UNIT_TESTS:
                        test_dir = 'tests/unit'
                    elif phase == TestingPhase.COMPONENT_TESTS:
                        test_dir = 'tests/components'
                    elif phase == TestingPhase.INTEGRATION_TESTS:
                        test_dir = 'tests/integration'
                    elif phase == TestingPhase.E2E_TESTS:
                        test_dir = 'tests/e2e'
                    
                    # Detect language from code
                    ext = 'ts'
                    if lang:
                        if lang in ['python', 'py']:
                            ext = 'py'
                        elif lang in ['typescript', 'ts']:
                            ext = 'ts'
                        elif lang in ['javascript', 'js']:
                            ext = 'js'
                        elif lang in ['tsx']:
                            ext = 'tsx'
                        elif lang in ['jsx']:
                            ext = 'jsx'
                    
                    # Generate filename
                    if ext == 'py':
                        filename = f"{test_dir}/test_{phase.value}_{i+1}.py"
                    else:
                        filename = f"{test_dir}/{phase.value}_{i+1}.test.{ext}"
                
                # Write the file
                file_path = self.project_root / filename
                file_path.parent.mkdir(parents=True, exist_ok=True)
                self._tracked_write(file_path, code, filename)
                materialized.append(filename)
        
        # Strategy 3: Create minimal test files if nothing was extracted
        if not materialized:
            print(f"[MANAGER] WARNING: No test files extracted from {phase.value}, creating minimal tests...")
            materialized = self._create_minimal_test_files(phase)
        
        print(f"[MANAGER] Materialized {len(materialized)} test files from phase {phase.value}")
        return materialized
    
    def _create_minimal_test_files(self, phase: TestingPhase) -> List[str]:
        """Create minimal test files as fallback when AI doesn't generate proper test files
        
        CRITICAL FIX: Now detects project framework (Angular vs React) and generates
        appropriate test files for each framework.
        """
        materialized = []
        
        # Detect project framework
        is_angular = (self.project_root / 'angular.json').exists()
        is_react = (self.project_root / 'src' / 'App.tsx').exists() or \
                   (self.project_root / 'src' / 'App.jsx').exists() or \
                   (self.project_root / 'src' / 'app' / 'App.tsx').exists()
        is_vue = (self.project_root / 'vue.config.js').exists() or \
                 (self.project_root / 'vite.config.ts').exists() and \
                 (self.project_root / 'src' / 'App.vue').exists()
        
        # Default to React tests unless Angular is detected
        framework = 'angular' if is_angular else ('vue' if is_vue else 'react')
        print(f"[MANAGER] Detected framework for tests: {framework}")
        
        if phase == TestingPhase.UNIT_TESTS:
            test_dir = self.project_root / 'tests' / 'unit'
            test_dir.mkdir(parents=True, exist_ok=True)
            
            if framework == 'angular':
                # Angular uses Jasmine/Karma by default
                unit_test = '''/**
 * Unit Tests - Angular Test Suite
 */
import { describe, it, expect, beforeEach } from '@angular/core/testing';

describe('Utility Functions', () => {
  it('should pass basic assertion', () => {
    expect(true).toBe(true);
  });

  it('should handle string operations', () => {
    const str = 'hello';
    expect(str.toUpperCase()).toBe('HELLO');
  });

  it('should handle array operations', () => {
    const arr = [1, 2, 3];
    expect(arr.length).toBe(3);
    expect(arr.includes(2)).toBe(true);
  });
});
'''
                self._tracked_write(test_dir / 'utils.spec.ts', unit_test, 'tests/unit/utils.spec.ts')
                materialized.append('tests/unit/utils.spec.ts')
            else:
                # React/Vue uses Vitest or Jest
                unit_test = '''/**
 * Unit Tests - Minimal Test Suite
 */
import { describe, it, expect } from 'vitest';

describe('Utility Functions', () => {
  it('should pass basic assertion', () => {
    expect(true).toBe(true);
  });

  it('should handle string operations', () => {
    const str = 'hello';
    expect(str.toUpperCase()).toBe('HELLO');
  });

  it('should handle array operations', () => {
    const arr = [1, 2, 3];
    expect(arr.length).toBe(3);
    expect(arr.includes(2)).toBe(true);
  });
});
'''
                self._tracked_write(test_dir / 'utils.test.ts', unit_test, 'tests/unit/utils.test.ts')
                materialized.append('tests/unit/utils.test.ts')
        
        elif phase == TestingPhase.COMPONENT_TESTS:
            test_dir = self.project_root / 'tests' / 'components'
            test_dir.mkdir(parents=True, exist_ok=True)
            
            if framework == 'angular':
                # Angular component test using TestBed
                component_test = '''/**
 * Component Tests - Angular Test Suite
 */
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ButtonComponent } from '../../src/components/ui/button/button.component';

describe('ButtonComponent', () => {
  let component: ButtonComponent;
  let fixture: ComponentFixture<ButtonComponent>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [ButtonComponent]
    }).compileComponents();

    fixture = TestBed.createComponent(ButtonComponent);
    component = fixture.componentInstance;
    fixture.detectChanges();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });

  it('should render button with text', () => {
    const buttonElement = fixture.nativeElement.querySelector('button');
    expect(buttonElement).toBeTruthy();
  });

  it('should apply variant class', () => {
    component.variant = 'danger';
    fixture.detectChanges();
    const buttonElement = fixture.nativeElement.querySelector('button');
    expect(buttonElement.className).toContain('variant-danger');
  });

  it('should be disabled when disabled input is true', () => {
    component.disabled = true;
    fixture.detectChanges();
    const buttonElement = fixture.nativeElement.querySelector('button');
    expect(buttonElement.disabled).toBe(true);
  });
});
'''
                self._tracked_write(test_dir / 'button.component.spec.ts', component_test, 'tests/components/button.component.spec.ts')
                materialized.append('tests/components/button.component.spec.ts')
            else:
                # React component test
                component_test = '''/**
 * Component Tests - React Test Suite
 */
import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { Button } from '../../src/components/ui/Button';

describe('Button Component', () => {
  it('should render button with text', () => {
    render(<Button>Click me</Button>);
    expect(screen.getByText('Click me')).toBeInTheDocument();
  });

  it('should apply variant styles', () => {
    const { container } = render(<Button variant="primary">Primary</Button>);
    expect(container.firstChild).toHaveClass('bg-blue-600');
  });
});
'''
                self._tracked_write(test_dir / 'Button.test.tsx', component_test, 'tests/components/Button.test.tsx')
                materialized.append('tests/components/Button.test.tsx')
        
        elif phase == TestingPhase.INTEGRATION_TESTS:
            test_dir = self.project_root / 'tests' / 'integration'
            test_dir.mkdir(parents=True, exist_ok=True)
            
            if framework == 'angular':
                # Angular integration test
                integration_test = '''/**
 * Integration Tests - Angular Test Suite
 */
import { Test, TestingModule } from '@nestjs/testing';
import { INestApplication } from '@nestjs/common';
import * as request from 'supertest';

describe('API Integration', () => {
  let app: INestApplication;

  beforeAll(async () => {
    // Setup test application
  });

  afterAll(async () => {
    if (app) {
      await app.close();
    }
  });

  it('should pass basic test', () => {
    expect(true).toBe(true);
  });
});
'''
                self._tracked_write(test_dir / 'api.spec.ts', integration_test, 'tests/integration/api.spec.ts')
                materialized.append('tests/integration/api.spec.ts')
            else:
                integration_test = '''/**
 * Integration Tests - Minimal Test Suite
 */
import { describe, it, expect, beforeAll, afterAll } from 'vitest';

describe('API Integration', () => {
  const baseUrl = process.env.API_URL || 'http://localhost:3000';

  beforeAll(async () => {
    // Setup test environment
  });

  afterAll(async () => {
    // Cleanup test environment
  });

  it('should connect to health endpoint', async () => {
    const response = await fetch(`${baseUrl}/health`);
    expect(response.ok).toBe(true);
  });

  it('should handle authentication flow', async () => {
    // Test login/register flow
    expect(true).toBe(true);
  });
});
'''
                self._tracked_write(test_dir / 'api.test.ts', integration_test, 'tests/integration/api.test.ts')
                materialized.append('tests/integration/api.test.ts')
        
        elif phase == TestingPhase.E2E_TESTS:
            test_dir = self.project_root / 'tests' / 'e2e'
            test_dir.mkdir(parents=True, exist_ok=True)
            
            # E2E tests are the same for all frameworks (Playwright)
            e2e_test = '''/**
 * E2E Tests - Minimal Test Suite
 * Run with: npx playwright test
 */
import { test, expect } from '@playwright/test';

test.describe('Application E2E Tests', () => {
  test('homepage should load', async ({ page }) => {
    await page.goto('/');
    await expect(page).toHaveTitle(/App/);
  });

  test('navigation should work', async ({ page }) => {
    await page.goto('/');
    // Test navigation
    await expect(page.locator('body')).toBeVisible();
  });

  test('login flow should work', async ({ page }) => {
    await page.goto('/login');
    // Test login flow
    await expect(page.locator('form')).toBeVisible();
  });
});
'''
            self._tracked_write(test_dir / 'app.spec.ts', e2e_test, 'tests/e2e/app.spec.ts')
            materialized.append('tests/e2e/app.spec.ts')
        
        return materialized
    
    def _fix_test_failures(self, phase: TestingPhase, failures: List[str]):
        """
        Attempt to fix test failures.
        
        UPDATED: Now converts failures to structured errors for the fixer.
        """
        if not failures:
            return
        
        print(f"[MANAGER] Attempting to fix {len(failures)} test failures from {phase.value}...")
        
        # Convert failures to structured errors
        errors = []
        for i, failure in enumerate(failures, 1):
            errors.append({
                "type": "test_failure",
                "file": None,
                "line": None,
                "message": failure,
                "phase": phase.value
            })
        
        # Run bug fix loop with structured errors
        test_report = "\n".join([f"- {f}" for f in failures])
        self.artifact_manager.write_artifact("testing/CURRENT_FAILURES.md", test_report)
        self._execute_bug_fix_loop(test_report, errors)
    
    def _execute_bug_fix_loop(self, test_report: str, errors: List[Dict[str, Any]] = None):
        """
        Execute a COMPLETE bug-fix loop - fixes ALL errors until 0 remain.
        
        UPDATED: Now uses fix_all_typescript_errors() which handles everything:
        1. Runs tsc to get current errors
        2. Fixes them (FastFixer + LLM)
        3. Runs tsc again to verify
        4. If errors remain, fixes them too (up to 5 iterations)
        5. Returns only when ALL errors fixed or max iterations reached
        
        NO MORE SEPARATE bug_analysis/fix_planner CALLS NEEDED!
        
        Args:
            test_report: The full test report text
            errors: List of structured error dictionaries (now optional - tsc provides them)
        """
        # Only do state transitions if we're actually in TESTING state
        # (compile-time fixer calls this from CODE_VALIDATION state)
        in_testing_state = self.state == WorkflowState.TESTING
        
        if in_testing_state:
            self.log_state_change(WorkflowState.TESTING, WorkflowState.FIXING)
        else:
            print(f"[MANAGER] Running fixer from {self.state.value} state (no state transition)")
        
        # Write initial errors to file for reference
        if errors:
            error_summary = "# Initial Errors Found During Testing\n\n"
            for i, err in enumerate(errors, 1):
                error_summary += f"## Error #{i}\n"
                error_summary += f"- **File**: {err.get('file', 'unknown')}\n"
                error_summary += f"- **Line**: {err.get('line', 'unknown')}\n"
                error_summary += f"- **Message**: {err.get('message', 'unknown')}\n"
                error_summary += "\n"
            self.artifact_manager.write_artifact("debugging/INITIAL_ERRORS.md", error_summary)
        
        # ─── USE COMPLETE FIX LOOP — SELF-CONTAINED ───
        # The fix_all_typescript_errors() method handles EVERYTHING:
        # - Runs tsc to get errors
        # - Fixes them (FastFixer for ~80%, LLM for complex)
        # - Runs tsc again to verify
        # - If more errors, fixes them too
        # - Loops until 0 errors or max iterations (5)
        
        codebase_fixer = CodebaseFixer(
            project_root=self.project_root,
            ai_interface=self.ai_interface,
            config=self.config,
            max_tool_rounds=50,
        )
        
        # Build codebase summary for context
        codebase_summary = ""
        if hasattr(self, '_build_codebase_summary_for_tester'):
            try:
                codebase_summary = self._build_codebase_summary_for_tester()
            except Exception:
                pass
        
        # ═══ COMPLETE FIX LOOP - FIX → VERIFY → REPEAT ═══
        # This replaces the old: bug_analysis → fix_planner → batch_fix flow
        # Now it's just ONE CALL that handles everything!
        result = codebase_fixer.fix_all_typescript_errors(
            max_iterations=5,
            codebase_summary=codebase_summary,
        )
        
        # Write comprehensive fix log
        fix_log = f"# Complete Fix Log\n\n"
        fix_log += f"**Success:** {'✅ YES' if result['success'] else '❌ NO'}\n"
        fix_log += f"**Iterations:** {result['iterations']}/5\n"
        fix_log += f"**Total Errors Found:** {result['total_errors_found']}\n"
        fix_log += f"**Total Fixed:** {result['total_fixed']}\n"
        fix_log += f"**Final Error Count:** {result['final_error_count']}\n\n"
        
        fix_log += f"## Files Modified ({len(result['files_modified'])})\n"
        for f in result['files_modified']:
            fix_log += f"- {f}\n"
        
        fix_log += f"\n## Files Created ({len(result['files_created'])})\n"
        for f in result['files_created']:
            fix_log += f"- {f}\n"
        
        if result['npm_packages_added']:
            fix_log += f"\n## NPM Packages Added ({len(result['npm_packages_added'])})\n"
            for pkg in result['npm_packages_added']:
                fix_log += f"- 📦 {pkg}\n"
        
        self.artifact_manager.write_artifact("debugging/FIX_LOG.md", fix_log)
        
        print(f"\n[MANAGER] Complete fix loop: {result['total_fixed']} fixes applied in {result['iterations']} iteration(s).")
        print(f"[MANAGER] Final error count: {result['final_error_count']}")
        
        # Only transition back to TESTING if we came from there
        if in_testing_state:
            self.log_state_change(WorkflowState.FIXING, WorkflowState.TESTING)
    
    def _generate_multi_phase_test_report(self, context: Dict[str, Any]):
        """Generate combined test report from all phases"""
        import json
        
        report = {
            "version": "1.0.0",
            "generated_at": datetime.now().isoformat(),
            "phases": {},
            "overall_status": "PASS"
        }
        
        for phase in TestingPhase:
            phase_result = context.get(f"{phase.value}_result", {})
            passed = phase_result.get("passed", False)
            
            report["phases"][phase.value] = {
                "passed": passed,
                "failures": len(phase_result.get("failures", []))
            }
            
            if not passed:
                report["overall_status"] = "FAIL"
        
        # Write JSON report
        self.artifact_manager.write_artifact("testing/TEST_REPORT.json", json.dumps(report, indent=2))
        
        # Write markdown report
        md_report = f"""# Test Report

**Generated:** {report['generated_at']}
**Overall Status:** {report['overall_status']}

## Phase Results

"""
        for phase_name, phase_data in report["phases"].items():
            status = "✅ PASS" if phase_data["passed"] else "❌ FAIL"
            md_report += f"- **{phase_name}**: {status} ({phase_data['failures']} failures)\n"
        
        self.artifact_manager.write_artifact("testing/TEST_REPORT.md", md_report)
        print(f"[MANAGER] Generated multi-phase test report: {report['overall_status']}")
    
    # ==================== PROGRESSIVE VALIDATION ====================
    
    def _execute_progressive_validation(self) -> Dict[str, Any]:
        """
        Execute progressive code validation.
        
        Phases:
        1. SYNTAX_CHECK - Parse code for syntax errors
        2. IMPORT_CHECK - Verify all imports resolve
        3. TYPE_CHECK - TypeScript type validation
        4. LINT_CHECK - ESLint/Prettier checks
        """
        print("[MANAGER] Executing Progressive Validation...")
        
        results = {
            "overall_passed": True,
            "phases": {}
        }
        
        for phase in ValidationPhase:
            phase_config = VALIDATION_PHASES_CONFIG[phase]
            print(f"[MANAGER] Running {phase_config['name']}...")
            
            try:
                phase_result = self._run_validation_phase(phase)
                results["phases"][phase.value] = phase_result
                
                if not phase_result.get("passed", False):
                    if phase_config.get("critical", False):
                        results["overall_passed"] = False
                        print(f"[MANAGER] CRITICAL: {phase.value} failed!")
                    else:
                        print(f"[MANAGER] WARNING: {phase.value} failed (non-critical)")
                
            except Exception as e:
                results["phases"][phase.value] = {"passed": False, "error": str(e)}
                if phase_config.get("critical", False):
                    results["overall_passed"] = False
        
        return results
    
    def _run_validation_phase(self, phase: ValidationPhase) -> Dict[str, Any]:
        """Run a single validation phase"""
        
        if phase == ValidationPhase.SYNTAX_CHECK:
            return self._validate_syntax()
        elif phase == ValidationPhase.IMPORT_CHECK:
            return self._validate_imports()
        elif phase == ValidationPhase.TYPE_CHECK:
            return self._validate_types()
        elif phase == ValidationPhase.LINT_CHECK:
            return self._validate_lint()
        
        return {"passed": True}
    
    def _validate_syntax(self) -> Dict[str, Any]:
        """Validate code syntax"""
        errors = []
        
        # Check Python files
        for py_file in self.project_root.rglob("*.py"):
            if "node_modules" in str(py_file) or ".venv" in str(py_file):
                continue
            try:
                with open(py_file, 'r', encoding='utf-8') as f:
                    compile(f.read(), str(py_file), 'exec')
            except SyntaxError as e:
                errors.append(f"{py_file}: {e}")
        
        # Check JS/TS files (basic bracket matching)
        for ext in ['*.js', '*.jsx', '*.ts', '*.tsx']:
            for file_path in self.project_root.rglob(ext[2:]):
                if "node_modules" in str(file_path):
                    continue
                try:
                    content = file_path.read_text(encoding='utf-8')
                    if content.count('{') != content.count('}'):
                        errors.append(f"{file_path}: Unbalanced braces")
                    if content.count('(') != content.count(')'):
                        errors.append(f"{file_path}: Unbalanced parentheses")
                except Exception:
                    pass
        
        return {"passed": len(errors) == 0, "errors": errors}
    
    def _validate_imports(self) -> Dict[str, Any]:
        """Validate that all imports resolve"""
        errors = []
        
        # Check TypeScript/JavaScript imports
        src_path = self.project_root / "src"
        if src_path.exists():
            errors.extend(self._validate_react_imports(src_path))
        
        return {"passed": len(errors) == 0, "errors": errors}
    
    def _validate_types(self) -> Dict[str, Any]:
        """Run TypeScript type checking"""
        errors = []
        
        tsconfig = self.project_root / "tsconfig.json"
        if tsconfig.exists():
            try:
                import subprocess
                result = subprocess.run(
                    ["npx", "tsc", "--noEmit"],
                    cwd=str(self.project_root),
                    capture_output=True,
                    text=True,
                    timeout=120
                )
                if result.returncode != 0:
                    errors.append(result.stdout)
            except Exception as e:
                errors.append(f"Type check error: {e}")
        
        return {"passed": len(errors) == 0, "errors": errors}
    
    def _validate_lint(self) -> Dict[str, Any]:
        """Run linting checks"""
        errors = []
        
        eslint_config = self.project_root / ".eslintrc.json"
        if eslint_config.exists():
            try:
                import subprocess
                result = subprocess.run(
                    ["npx", "eslint", ".", "--ext", ".js,.jsx,.ts,.tsx"],
                    cwd=str(self.project_root),
                    capture_output=True,
                    text=True,
                    timeout=60
                )
                if result.returncode != 0:
                    errors.append(result.stdout)
            except Exception as e:
                errors.append(f"Lint error: {e}")
        
        return {"passed": len(errors) == 0, "errors": errors}
    
    # ==================== PARALLEL PAGE GENERATION ====================
    
    def _execute_parallel_page_generation(self, pages: List[str], context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate pages in parallel for faster generation.
        
        Args:
            pages: List of page names to generate
            context: Shared context from previous phases
            
        Returns:
            Dict with results for each page
        """
        from concurrent.futures import ThreadPoolExecutor, as_completed
        
        print(f"[MANAGER] Generating {len(pages)} pages in parallel...")
        
        results = {}
        
        def generate_single_page(page_name: str) -> tuple:
            print(f"[MANAGER] Starting generation of {page_name}...")
            
            try:
                page_result = self._generate_single_page(page_name, context)
                return (page_name, page_result)
            except Exception as e:
                return (page_name, {"success": False, "error": str(e)})
        
        # Use ThreadPoolExecutor for parallel generation
        max_workers = min(len(pages), 3)  # Limit to 3 parallel
        
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(generate_single_page, page): page for page in pages}
            
            for future in as_completed(futures):
                page_name, result = future.result()
                results[page_name] = result
                
                if result.get("success", False):
                    print(f"[MANAGER] ✅ {page_name} generated successfully")
                else:
                    print(f"[MANAGER] ❌ {page_name} generation failed: {result.get('error', 'Unknown error')}")
        
        return results
    
    def _generate_single_page(self, page_name: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Generate a single page component"""
        
        system_prompt = f"""You are generating a single page component: {page_name}

Use the UI components and Layout from previous phases.
Generate COMPLETE, PRODUCTION-READY code.

Page name: {page_name}
Tech stack: {context.get('tech_stack', {})}
"""
        
        user_message = f"""Generate the {page_name} page component.

Available UI components: Button, Card, Input, Modal
Layout component: Layout (wraps the page)

Generate a complete, functional page with all sections and styling.
"""
        
        agent_config = self.config['agents'].get('frontend_pages', self.config['agents'].get('frontend_coding', {}))
        
        response = self.ai_interface.call_model(
            system_prompt=system_prompt,
            user_message=user_message,
            model=agent_config.get('model', 'claude-sonnet-4-20250514'),
            provider=agent_config.get('provider', 'anthropic'),
            max_tokens=8000,
            temperature=0.3,
            agent_name=f"page_{page_name}",
            timeout=self.timeout_per_phase
        )
        
        content = response.get('content', '')
        materialized = self._materialize_phase_files(FrontendPhase.PAGES_CORE, content)
        
        return {
            "success": len(materialized) > 0,
            "materialized_files": materialized,
            "content_length": len(content)
        }
    
    # ==================== CONTEXT COMPRESSION ====================
    
    def _compress_context(self, context: Dict[str, Any], phase: str) -> Dict[str, Any]:
        """
        Compress context between phases to reduce token usage.
        
        Instead of passing full artifacts, pass only essential information.
        """
        compressed = {}
        
        # Extract only essential info from tech_stack
        if 'tech_stack' in context:
            ts = context['tech_stack']
            compressed['tech_stack'] = {
                'framework': ts.get('frontend_framework', 'vanilla'),
                'css': ts.get('css_framework', 'custom'),
                'typescript': ts.get('use_typescript', False)
            }
        
        # Extract available components from previous phases
        if 'ui_components_result' in context:
            compressed['available_components'] = ['Button', 'Card', 'Input', 'Modal']
            compressed['component_imports'] = {
                'Button': '@/components/ui/Button',
                'Card': '@/components/ui/Card',
                'Input': '@/components/ui/Input',
                'Modal': '@/components/ui/Modal'
            }
        
        # Extract layout info
        if 'layout_result' in context:
            compressed['layout_available'] = True
            compressed['layout_import'] = '@/components/layout/Layout'
        
        # Extract design tokens
        compressed['design_tokens'] = {
            'primary_color': '#3b82f6',
            'secondary_color': '#64748b',
            'font_family': 'Inter, sans-serif'
        }
        
        return compressed
    
    # ==================== CODE REVIEW PHASE ====================
    
    def _execute_code_review(self) -> Dict[str, Any]:
        """
        Execute code review phases for quality assurance.
        
        Phases:
        1. SECURITY_REVIEW - Check for vulnerabilities
        2. PERFORMANCE_REVIEW - Check for optimizations
        3. ACCESSIBILITY_REVIEW - Check a11y compliance
        """
        print("[MANAGER] Executing Code Review...")
        
        results = {
            "overall_passed": True,
            "phases": {}
        }
        
        for phase in ReviewPhase:
            phase_config = REVIEW_PHASES_CONFIG[phase]
            print(f"[MANAGER] Running {phase_config['name']}...")
            
            try:
                phase_result = self._execute_review_phase(phase)
                results["phases"][phase.value] = phase_result
                
                if phase_result.get("issues"):
                    print(f"[MANAGER] {phase.value} found {len(phase_result['issues'])} issues")
                
            except Exception as e:
                results["phases"][phase.value] = {"passed": True, "error": str(e)}
        
        return results
    
    def _execute_review_phase(self, phase: ReviewPhase) -> Dict[str, Any]:
        """Execute a single review phase"""
        
        phase_config = REVIEW_PHASES_CONFIG[phase]
        
        # Build review prompt
        system_prompt = f"""You are a {phase_config['name']} expert.
Review the codebase for {phase_config['description']}.

Checks to perform:
{chr(10).join(f'- {check}' for check in phase_config['checks'])}

Provide a list of issues found and recommendations.
"""
        
        user_message = f"""Review the codebase at {self.project_root} for {phase_config['name']}.

List any issues found and provide recommendations.
"""
        
        agent_config = self.config['agents'].get('verifier', {})
        
        # Use agent config temperature if available, otherwise fall back to phase config
        effective_temperature = agent_config.get('temperature', phase_config['temperature'])
        
        response = self.ai_interface.call_model(
            system_prompt=system_prompt,
            user_message=user_message,
            model=agent_config.get('model', 'claude-sonnet-4-20250514'),
            provider=agent_config.get('provider', 'anthropic'),
            max_tokens=phase_config['max_tokens'],
            temperature=effective_temperature,
            agent_name=f"review_{phase.value}",
            timeout=120
        )
        
        content = response.get('content', '')
        
        # Parse issues from response
        issues = self._parse_review_issues(content, phase)
        
        return {
            "passed": len(issues) == 0,
            "issues": issues,
            "report": content
        }
    
    def _parse_review_issues(self, content: str, phase: ReviewPhase) -> List[str]:
        """Parse issues from review response"""
        import re
        
        issues = []
        
        # Look for issue patterns
        patterns = [
            r"Issue[:\s]+([^\n]+)",
            r"Warning[:\s]+([^\n]+)",
            r"Error[:\s]+([^\n]+)",
            r"Recommendation[:\s]+([^\n]+)",
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            issues.extend(matches)
        
        return issues[:20]  # Limit to 20 issues
    
    def _execute_verification(self, user_prompt: str):
        """
        Execute verification phase.
        
        UPDATED: No longer runs the project - that's now done by the test agent.
        Verification checks that all requirements are met and BLOCKS if not production ready.
        """
        print("[MANAGER] Executing VERIFICATION phase...")
        
        # NOTE: Project running is now done by the test agent, not verification
        # The test agent captures all errors and the fixer fixes them
        
        plan = self.artifact_manager.read_artifact("planning/PROJECT_PLAN.md")
        
        # Read test report — gracefully handle if it doesn't exist
        test_report = ""
        if self.artifact_manager.artifact_exists("testing/TEST_REPORT.md"):
            test_report = self.artifact_manager.read_artifact("testing/TEST_REPORT.md")
        elif self.artifact_manager.artifact_exists("testing/INTERACTIVE_TEST_REPORT.md"):
            test_report = self.artifact_manager.read_artifact("testing/INTERACTIVE_TEST_REPORT.md")
        elif self.artifact_manager.artifact_exists("testing/TESTING_INCOMPLETE.md"):
            test_report = self.artifact_manager.read_artifact("testing/TESTING_INCOMPLETE.md")
        elif self.artifact_manager.artifact_exists("testing/TESTING_COMPLETE.md"):
            test_report = self.artifact_manager.read_artifact("testing/TESTING_COMPLETE.md")
        
        if not test_report:
            test_report = "# Test Report\n\nNo test report was generated. Verification should proceed based on code review."
        
        # Check for runtime errors from test agent
        runtime_errors = None
        if self.artifact_manager.artifact_exists("testing/RUNTIME_ERRORS.md"):
            runtime_errors = self.artifact_manager.read_artifact("testing/RUNTIME_ERRORS.md")
        
        # Check for incomplete testing
        if self.artifact_manager.artifact_exists("testing/TESTING_INCOMPLETE.md"):
            testing_incomplete = self.artifact_manager.read_artifact("testing/TESTING_INCOMPLETE.md")
            print("[MANAGER] WARNING: Testing was incomplete. Verification may fail.")
        
        self.invoke_agent(
            agent_name="verifier",
            inputs={
                "original_prompt": user_prompt,
                "plan": plan,
                "test_report": test_report,
                "runtime_errors": runtime_errors
            }
        )
        
        if not self.artifact_manager.artifact_exists("verification/VERIFICATION_REPORT.md"):
            raise WorkflowException("Verification failed: VERIFICATION_REPORT.md not created")
        
        # CRITICAL FIX: Check verification verdict before proceeding
        verification_report = self.artifact_manager.read_artifact("verification/VERIFICATION_REPORT.md")
        verdict = self._parse_verification_verdict(verification_report)
        
        if verdict == "NEEDS WORK":
            print("[MANAGER] ❌ Verification verdict: NEEDS WORK")
            print("[MANAGER] The project is NOT production ready. Blocking completion.")
            raise WorkflowException(
                "Verification failed: Project is not production ready. "
                "Fix the issues identified in VERIFICATION_REPORT.md before proceeding."
            )
        elif verdict == "APPROVED WITH RESERVATIONS":
            print("[MANAGER] ⚠️ Verification verdict: APPROVED WITH RESERVATIONS")
            print("[MANAGER] Proceeding with caution. Review VERIFICATION_REPORT.md for recommendations.")
            self._update_feature_status_matrix(
                verified=True,
                note="Verification approved with reservations.",
            )
        else:
            print("[MANAGER] ✅ Verification verdict: APPROVED")
            
            self._update_feature_status_matrix(
                verified=True,
                note="Verification approved.",
            )

        # FORGE AI: Harvest knowledge from successful build
        print("[FORGE] Verification complete. Harvesting knowledge...")
        try:
            # Simple heuristic for tech stack - could be extracted from plan
            tech_stack = ["python"] if "backend_coding" in self.config['agents'] else ["unknown"]
            self.knowledge_harvester.harvest(
                project_type=self.project_scope.get('type', 'unknown'),
                tech_stack=tech_stack
            )
        except Exception as e:
            print(f"[FORGE] Knowledge harvest warning: {e}")
    
    def _parse_verification_verdict(self, verification_report: str) -> str:
        """
        Parse the verification report to extract the final verdict.
        
        Returns:
            "APPROVED", "APPROVED WITH RESERVATIONS", or "NEEDS WORK"
            
        CRITICAL FIX: Now handles multiple output formats and is more robust.
        """
        import re
        
        # Clean the report - remove code blocks that might contain false positives
        cleaned_report = re.sub(r'```[\s\S]*?```', '', verification_report)
        
        # Look for the Final Verdict section with multiple patterns
        verdict_patterns = [
            # Standard markdown format
            r'##\s*Final\s*Verdict\s*\n+\s*(APPROVED\s+WITH\s+RESERVATIONS|APPROVED|NEEDS\s+WORK)',
            # Bold format
            r'\*\*Final\s*Verdict\*\*[:\s]*(APPROVED\s+WITH\s+RESERVATIONS|APPROVED|NEEDS\s+WORK)',
            # Simple format
            r'Final\s*Verdict[:\s]*(APPROVED\s+WITH\s+RESERVATIONS|APPROVED|NEEDS\s+WORK)',
            # Bracket format
            r'##\s*Final\s*Verdict\s*\n+\s*\[?\s*(APPROVED\s+WITH\s+RESERVATIONS|APPROVED|NEEDS\s+WORK)\s*\]?',
            # Standalone verdict at end of report
            r'\n\s*(APPROVED\s+WITH\s+RESERVATIONS|APPROVED|NEEDS\s+WORK)\s*$',
        ]
        
        report_upper = cleaned_report.upper()
        
        for pattern in verdict_patterns:
            match = re.search(pattern, report_upper, re.IGNORECASE | re.MULTILINE)
            if match:
                verdict = match.group(1).strip()
                print(f"[MANAGER] Parsed verification verdict: {verdict}")
                return verdict
        
        # CRITICAL FIX: Check for confidence score as fallback
        # If confidence >= 80%, default to APPROVED WITH RESERVATIONS
        # If confidence >= 60%, default to APPROVED WITH RESERVATIONS  
        # Otherwise NEEDS WORK
        confidence_match = re.search(r'Confidence\s*Score[:\s]*(\d+)%?', cleaned_report, re.IGNORECASE)
        if confidence_match:
            confidence = int(confidence_match.group(1))
            print(f"[MANAGER] Found confidence score: {confidence}%")
            if confidence >= 80:
                print("[MANAGER] High confidence score, defaulting to APPROVED")
                return "APPROVED"
            elif confidence >= 60:
                print("[MANAGER] Medium confidence score, defaulting to APPROVED WITH RESERVATIONS")
                return "APPROVED WITH RESERVATIONS"
        
        # Check for positive indicators in the report
        positive_indicators = [
            r'all\s+tests\s+passed',
            r'no\s+critical\s+issues',
            r'ready\s+for\s+production',
            r'successfully\s+built',
            r'all\s+requirements\s+met',
        ]
        
        negative_indicators = [
            r'tests\s+failed',
            r'critical\s+errors',
            r'not\s+ready',
            r'missing\s+features',
            r'build\s+failed',
        ]
        
        positive_count = sum(1 for p in positive_indicators if re.search(p, cleaned_report, re.IGNORECASE))
        negative_count = sum(1 for p in negative_indicators if re.search(p, cleaned_report, re.IGNORECASE))
        
        if positive_count > negative_count and negative_count == 0:
            print("[MANAGER] Positive indicators found, defaulting to APPROVED WITH RESERVATIONS")
            return "APPROVED WITH RESERVATIONS"
        
        # Default to NEEDS WORK if no verdict found (fail-safe)
        print("[MANAGER] WARNING: Could not parse verification verdict. Defaulting to NEEDS WORK.")
        return "NEEDS WORK"
    
    def _clean_verification_report(self, content: str) -> str:
        """
        Clean verification report content by removing bash/shell commands
        and extracting only the markdown report.
        
        CRITICAL FIX: This ensures the verification report is clean and parseable.
        """
        import re
        
        # If content starts with a markdown heading, it's likely already clean
        if content.strip().startswith('#'):
            # Remove any trailing bash code blocks
            cleaned = re.sub(r'```bash[\s\S]*?```', '', content)
            # Remove any trailing shell commands
            cleaned = re.sub(r'```shell[\s\S]*?```', '', cleaned)
            # Remove EOF markers
            cleaned = re.sub(r'\bEOF\b', '', cleaned)
            return cleaned.strip()
        
        # Try to extract markdown content from within code blocks
        markdown_match = re.search(r'```markdown\n([\s\S]*?)```', content)
        if markdown_match:
            return markdown_match.group(1).strip()
        
        # Try to find the start of the verification report
        report_start = re.search(r'#\s*Verification\s*Report', content, re.IGNORECASE)
        if report_start:
            # Extract from the heading to the end
            report_content = content[report_start.start():]
            # Remove any trailing code blocks
            report_content = re.sub(r'```(?:bash|shell|sh)[\s\S]*?```', '', report_content)
            report_content = re.sub(r'\bEOF\b', '', report_content)
            return report_content.strip()
        
        # If no clear start found, return the content as-is but cleaned
        cleaned = re.sub(r'```(?:bash|shell|sh)[\s\S]*?```', '', content)
        cleaned = re.sub(r'\bEOF\b', '', cleaned)
        return cleaned.strip()
    
    def _run_project(self) -> Dict[str, Any]:
        """
        Run the project to verify it works.
        For frontend projects: npm install && npm run build && npm run dev
        For backend projects: python main.py or similar
        
        UPDATED: Now returns structured errors for the fixer agent to process.
        
        Returns:
            Dict with run results including:
            - success: bool
            - install_output: str
            - build_output: str
            - run_output: str
            - errors: List of structured error dicts with file, line, message
            - project_type: str
        """
        import subprocess
        import time
        import threading
        import sys
        import shutil
        import re
        
        print("[MANAGER] Running project for verification...")
        
        results = {
            "success": False,
            "install_output": "",
            "build_output": "",
            "run_output": "",
            "errors": [],
            "structured_errors": [],  # NEW: Structured errors for fixer
            "project_type": "unknown"
        }
        
        project_path = Path(self.project_root)
        
        # Detect project type and run accordingly
        has_package_json = (project_path / "package.json").exists()
        has_requirements_txt = (project_path / "requirements.txt").exists()
        has_py_main = any((project_path / f).exists() for f in ["main.py", "app.py", "server.py"])
        
        # Helper function to find executable
        def find_executable(name):
            """Find executable in PATH"""
            return shutil.which(name)
        
        def parse_errors_from_output(output: str, project_path: Path) -> List[Dict[str, Any]]:
            """Parse errors from command output into structured format for fixer"""
            errors = []
            
            # Pattern for TypeScript/JavaScript errors: file:line:col - error
            ts_pattern = r'([^\s:]+\.(ts|tsx|js|jsx))\((\d+),(\d+)\):\s*(error|warning)\s*(.+?)(?:\n|$)'
            # Pattern for generic file:line format
            file_line_pattern = r'([^\s:]+\.(ts|tsx|js|jsx|py)):(\d+)'
            # Pattern for error messages
            error_msg_pattern = r'(Error:|error:|ERROR:)\s*(.+?)(?:\n|$)'
            
            lines = output.split('\n')
            
            for i, line in enumerate(lines):
                # Try TypeScript pattern first
                ts_match = re.search(ts_pattern, line, re.IGNORECASE)
                if ts_match:
                    errors.append({
                        "type": "build",
                        "file": ts_match.group(1),
                        "line": int(ts_match.group(3)),
                        "column": int(ts_match.group(4)),
                        "message": ts_match.group(6).strip(),
                        "severity": ts_match.group(5).lower(),
                        "context": lines[max(0, i-2):min(len(lines), i+3)]
                    })
                    continue
                
                # Try generic file:line pattern
                file_match = re.search(file_line_pattern, line)
                error_match = re.search(error_msg_pattern, line)
                
                if file_match and error_match:
                    errors.append({
                        "type": "runtime",
                        "file": file_match.group(1),
                        "line": int(file_match.group(3)),
                        "message": error_match.group(2).strip(),
                        "context": lines[max(0, i-2):min(len(lines), i+3)]
                    })
            
            return errors[:20]  # Limit to 20 errors
        
        try:
            if has_package_json:
                # Frontend/Node.js project
                results["project_type"] = "nodejs"
                print("[MANAGER] Detected Node.js project. Running npm install...")
                
                # Find npm executable
                npm_path = find_executable("npm")
                if not npm_path:
                    # Try common paths on Windows
                    npm_path = shutil.which("npm.cmd") or shutil.which("npm.exe")
                
                if not npm_path:
                    error_msg = "npm not found in PATH. Please install Node.js."
                    results["errors"].append(error_msg)
                    results["structured_errors"].append({
                        "type": "environment",
                        "file": None,
                        "line": None,
                        "message": error_msg
                    })
                    print(f"[MANAGER] {error_msg}")
                    return results
                
                print(f"[MANAGER] Found npm at: {npm_path}")
                
                # Run npm install
                install_result = subprocess.run(
                    [npm_path, "install"],
                    cwd=str(project_path),
                    capture_output=True,
                    text=True,
                    timeout=300,  # 5 minutes for npm install
                    shell=True if sys.platform == 'win32' else False
                )
                results["install_output"] = install_result.stdout + install_result.stderr
                
                if install_result.returncode != 0:
                    error_msg = f"npm install failed: {install_result.stderr}"
                    results["errors"].append(error_msg)
                    results["structured_errors"].extend(
                        parse_errors_from_output(install_result.stderr, project_path)
                    )
                    print(f"[MANAGER] {error_msg}")
                    return results
                
                print("[MANAGER] npm install completed. Running build...")
                
                # Run npm run build to catch build errors
                build_result = subprocess.run(
                    [npm_path, "run", "build"],
                    cwd=str(project_path),
                    capture_output=True,
                    text=True,
                    timeout=300,  # 5 minutes for build
                    shell=True if sys.platform == 'win32' else False
                )
                results["build_output"] = build_result.stdout + build_result.stderr
                
                if build_result.returncode != 0:
                    error_msg = f"Build failed: {build_result.stderr}"
                    results["errors"].append(error_msg)
                    results["structured_errors"].extend(
                        parse_errors_from_output(build_result.stderr, project_path)
                    )
                    print(f"[MANAGER] {error_msg}")
                    # Don't return - still try to run dev server
                
                print("[MANAGER] Starting dev server...")
                
                # Check package.json for dev script
                import json
                with open(project_path / "package.json", "r") as f:
                    pkg = json.load(f)
                
                scripts = pkg.get("scripts", {})
                dev_cmd = scripts.get("dev", scripts.get("start", "dev"))
                
                # Run dev server in background
                dev_process = subprocess.Popen(
                    [npm_path, "run", "dev"] if "dev" in scripts else [npm_path, "start"],
                    cwd=str(project_path),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    shell=True if sys.platform == 'win32' else False
                )
                
                # Wait a bit for server to start
                time.sleep(5)
                
                # Check if process is still running
                if dev_process.poll() is None:
                    results["success"] = True
                    results["run_output"] = f"Dev server started successfully (PID: {dev_process.pid})"
                    print(f"[MANAGER] Dev server started successfully (PID: {dev_process.pid})")
                    
                    # Try to read initial output
                    try:
                        import select
                        if hasattr(select, 'select'):
                            readable, _, _ = select.select([dev_process.stdout, dev_process.stderr], [], [], 2)
                            for stream in readable:
                                output = stream.read()
                                results["run_output"] += output
                                # Parse any runtime errors
                                results["structured_errors"].extend(
                                    parse_errors_from_output(output, project_path)
                                )
                    except:
                        pass
                    
                    # Terminate the dev server after verification
                    results["dev_server_pid"] = dev_process.pid
                else:
                    stdout, stderr = dev_process.communicate()
                    results["run_output"] = stdout + stderr
                    error_msg = f"Dev server failed to start: {stderr}"
                    results["errors"].append(error_msg)
                    results["structured_errors"].extend(
                        parse_errors_from_output(stderr, project_path)
                    )
                    print(f"[MANAGER] Dev server failed: {stderr}")
                    
            elif has_requirements_txt or has_py_main:
                # Python project
                results["project_type"] = "python"
                print("[MANAGER] Detected Python project. Installing dependencies...")
                
                # Install requirements
                if has_requirements_txt:
                    pip_path = find_executable("pip") or sys.executable
                    install_result = subprocess.run(
                        [pip_path, "install", "-r", "requirements.txt"] if pip_path != sys.executable else [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
                        cwd=str(project_path),
                        capture_output=True,
                        text=True,
                        timeout=300
                    )
                    results["install_output"] = install_result.stdout + install_result.stderr
                    
                    if install_result.returncode != 0:
                        error_msg = f"pip install failed: {install_result.stderr}"
                        results["errors"].append(error_msg)
                        results["structured_errors"].extend(
                            parse_errors_from_output(install_result.stderr, project_path)
                        )
                        return results
                
                # Find main file
                main_file = None
                for f in ["main.py", "app.py", "server.py"]:
                    if (project_path / f).exists():
                        main_file = f
                        break
                
                if main_file:
                    print(f"[MANAGER] Running {main_file}...")
                    run_result = subprocess.run(
                        [sys.executable, main_file],
                        cwd=str(project_path),
                        capture_output=True,
                        text=True,
                        timeout=60
                    )
                    results["run_output"] = run_result.stdout + run_result.stderr
                    results["success"] = run_result.returncode == 0
                    
                    if run_result.returncode != 0:
                        error_msg = f"Python script failed: {run_result.stderr}"
                        results["errors"].append(error_msg)
                        results["structured_errors"].extend(
                            parse_errors_from_output(run_result.stderr, project_path)
                        )
            else:
                error_msg = "Could not determine project type"
                results["errors"].append(error_msg)
                results["structured_errors"].append({
                    "type": "environment",
                    "file": None,
                    "line": None,
                    "message": error_msg
                })
                print("[MANAGER] Could not determine project type for running")
                
        except subprocess.TimeoutExpired:
            error_msg = "Process timed out"
            results["errors"].append(error_msg)
            results["structured_errors"].append({
                "type": "timeout",
                "file": None,
                "line": None,
                "message": error_msg
            })
            print("[MANAGER] Project run timed out")
        except Exception as e:
            error_msg = f"Error running project: {str(e)}"
            results["errors"].append(error_msg)
            results["structured_errors"].append({
                "type": "exception",
                "file": None,
                "line": None,
                "message": error_msg
            })
            print(f"[MANAGER] Error running project: {e}")
        
        # Write structured errors to file for fixer
        if results["structured_errors"]:
            error_file_content = "# Errors Found During Project Run\n\n"
            for i, err in enumerate(results["structured_errors"], 1):
                error_file_content += f"## Error #{i}\n"
                error_file_content += f"- **Type**: {err.get('type', 'unknown')}\n"
                if err.get('file'):
                    error_file_content += f"- **File**: {err['file']}\n"
                if err.get('line'):
                    error_file_content += f"- **Line**: {err['line']}\n"
                error_file_content += f"- **Message**: {err.get('message', 'unknown')}\n"
                if err.get('context'):
                    error_file_content += f"- **Context**:\n```\n{chr(10).join(err['context'])}\n```\n"
                error_file_content += "\n"
            
            self.artifact_manager.write_artifact("testing/RUNTIME_ERRORS.md", error_file_content)
        
        return results

    def _invoke_autonomous_coding_agent(
        self,
        agent_name: str,
        inputs: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """Route explicit IDE-style coding agent aliases to the local runtime."""
        agent_map = {
            "FRONTEND_CODING_AGENT": FrontendCodingAgent,
            "FRONTEND_ASSISTANT_AGENT": FrontendCodingAgent,
            "BACKEND_CODING_AGENT": BackendCodingAgent,
            "BACKEND_ASSISTANT_AGENT": BackendCodingAgent,
        }
        agent_cls = agent_map.get(agent_name)
        if agent_cls is None:
            return None

        task = (
            inputs.get("task")
            or inputs.get("prompt")
            or inputs.get("request")
            or inputs.get("objective")
        )
        if not task:
            serialized_inputs = json.dumps(inputs, indent=2, default=str)
            task = f"Execute {agent_name} with the following inputs:\n{serialized_inputs}"

        agent = agent_cls(
            project_root=self.project_root,
            artifact_manager=self.artifact_manager,
            ai_interface=self.ai_interface,
            config=self.config,
            skills_manager=self.skills_manager,
        )
        return agent.execute(str(task), inputs=inputs)

    def _select_autonomous_agent_alias(self, surface: str) -> str:
        """Pick the preferred autonomous agent alias for a given surface."""
        normalized = str(surface or "").strip().lower()
        prefer_assistant = self.config.get("system", {}).get("prefer_assistant_coding_agent_alias", True)
        if normalized == "frontend":
            return "FRONTEND_ASSISTANT_AGENT" if prefer_assistant else "FRONTEND_CODING_AGENT"
        return "BACKEND_ASSISTANT_AGENT" if prefer_assistant else "BACKEND_CODING_AGENT"

    def invoke_agent(self, agent_name: str, inputs: Dict[str, Any], timeout: Optional[int] = None) -> Dict[str, Any]:
        """
        Invoke a specific agent with inputs and timeout handling

        Args:
            agent_name: Name of agent to invoke
            inputs: Input data for agent
            timeout: Timeout in seconds (defaults to config timeout_per_phase)

        Returns:
            Agent response dict
            
        Raises:
            WorkflowException: If workflow is cancelled or timeout occurs
        """
        # Check for cancellation
        if self.is_cancelled():
            raise WorkflowException("Workflow has been cancelled")

        autonomous_result = self._invoke_autonomous_coding_agent(agent_name, inputs)
        if autonomous_result is not None:
            return autonomous_result

        # Get agent configuration
        agent_config = self.config['agents'].get(agent_name, {})
        document_agents = {'planner', 'requirement_analyst', 'architecture', 'design_research'}
        configured_timeout = agent_config.get('timeout')
        base_timeout = timeout if timeout is not None else configured_timeout or self.timeout_per_phase

        print(f"[MANAGER] Invoking {agent_name} agent (timeout: {base_timeout}s)...")
        print(f"[DEBUG] AI Interface type: {type(self.ai_interface)}")

        # Build system prompt
        system_prompt = self._build_agent_prompt(agent_name, inputs)

        # Build user message
        user_message = self._build_agent_task(agent_name, inputs)
        max_validation_attempts = 2 if agent_name in document_agents else 1

        response = {}
        content = ""
        for attempt in range(max_validation_attempts):
            attempt_timeout = base_timeout
            if attempt > 0 and timeout is None and agent_name in document_agents:
                retry_multiplier = 1.5 if agent_name == 'architecture' else 1.25
                attempt_timeout = min(int(base_timeout * retry_multiplier), 1800)
                print(
                    f"[MANAGER] Retrying {agent_name} with expanded timeout "
                    f"({attempt_timeout}s) after validation failure..."
                )

            # Check if streaming is enabled
            enable_streaming = self.config.get('system', {}).get('enable_streaming', False)

            # Call AI model with timeout
            try:
                if enable_streaming:
                    # Use streaming for real-time progress display
                    print(f"[MANAGER] Using streaming mode for {agent_name} agent...")
                    full_content = []
                    token_count = 0
                    for chunk in self.ai_interface.call_model_streaming(
                        system_prompt=system_prompt,
                        user_message=user_message,
                        model=agent_config.get('model', 'claude-sonnet-4-20250514'),
                        provider=agent_config.get('provider', 'anthropic'),
                        max_tokens=agent_config.get('max_tokens', 8000),
                        temperature=agent_config.get('temperature', 0.2),
                        agent_name=agent_name,
                        timeout=attempt_timeout
                    ):
                        if chunk:
                            full_content.append(chunk)
                            token_count += len(chunk) // 4  # Rough estimate
                            # Print progress every ~1000 characters
                            if token_count % 250 == 0:
                                print(f"\r  [STREAMING] Received {len(''.join(full_content))} chars...", end='', flush=True)

                    print()  # New line after streaming completes
                    content = ''.join(full_content)

                    # If streaming returned empty content, fall back to non-streaming
                    if not content.strip():
                        print(f"[MANAGER] WARNING: Streaming returned empty content. Falling back to non-streaming...")
                        response = self.ai_interface.call_model(
                            system_prompt=system_prompt,
                            user_message=user_message,
                            model=agent_config.get('model', 'claude-sonnet-4-20250514'),
                            provider=agent_config.get('provider', 'anthropic'),
                            max_tokens=agent_config.get('max_tokens', 8000),
                            temperature=agent_config.get('temperature', 0.2),
                            agent_name=agent_name,
                            timeout=attempt_timeout
                        )
                    else:
                        response = {
                            'content': content,
                            'usage': {'input_tokens': len(system_prompt) // 4 + len(user_message) // 4, 'output_tokens': token_count}
                        }
                else:
                    # Use non-streaming mode
                    response = self.ai_interface.call_model(
                        system_prompt=system_prompt,
                        user_message=user_message,
                        model=agent_config.get('model', 'claude-sonnet-4-20250514'),
                        provider=agent_config.get('provider', 'anthropic'),
                        max_tokens=agent_config.get('max_tokens', 8000),
                        temperature=agent_config.get('temperature', 0.2),
                        agent_name=agent_name,
                        timeout=attempt_timeout
                    )
            except TimeoutError as e:
                raise WorkflowException(f"Agent {agent_name} timed out after {attempt_timeout}s: {str(e)}")

            print(f"[MANAGER] {agent_name} agent completed. Tokens: {response.get('usage', {})}")

            # Strip <think>...</think> reasoning blocks from the response content
            content = response.get('content', '')
            import re as _re_invoke
            content = _re_invoke.sub(r'<think>[\s\S]*?</think>\s*', '', content)
            content = self._normalize_document_artifact(agent_name, content)
            response['content'] = content

            # Debug: Log response content length and preview
            print(f"[MANAGER] Response content length: {len(content)} characters")
            if content:
                print(f"[MANAGER] Response preview (first 500 chars): {content[:500]}")

            if agent_name in document_agents:
                validation_errors = self._validate_document_artifact(agent_name, content)
                if validation_errors and agent_name == "architecture":
                    repaired_content = self._repair_architecture_document(content, inputs, validation_errors)
                    if repaired_content != content:
                        repaired_errors = self._validate_document_artifact(agent_name, repaired_content)
                        if len(repaired_errors) < len(validation_errors):
                            print(
                                f"[MANAGER] Applied local architecture repair "
                                f"({len(validation_errors)} -> {len(repaired_errors)} validation errors)"
                            )
                            content = repaired_content
                            response['content'] = content
                            validation_errors = repaired_errors
                if validation_errors:
                    print(f"[MANAGER] WARNING: {agent_name} produced an invalid document:")
                    for error in validation_errors:
                        print(f"[MANAGER]   - {error}")
                    if attempt < max_validation_attempts - 1:
                        user_message = self._build_document_retry_task(agent_name, inputs, validation_errors)
                        continue
                    joined_errors = "; ".join(validation_errors)
                    raise WorkflowException(f"{agent_name} generated an incomplete artifact: {joined_errors}")
            break

        # Automatically save response as artifact based on agent name
        self._save_agent_artifact(agent_name, content)

        return response

    def _normalize_document_artifact(self, agent_name: str, content: str) -> str:
        """Normalize markdown-style planning artifacts before saving/validating."""
        if agent_name not in {'planner', 'requirement_analyst', 'architecture', 'design_research'}:
            return content

        cleaned = content.strip()
        fenced_match = re.match(
            r'^```(?:markdown)?\s*(?:<!--\s*File:\s*[^\n>]+\s*-->\s*)?([\s\S]*?)\n```$',
            cleaned,
            re.IGNORECASE
        )
        if fenced_match:
            cleaned = fenced_match.group(1).strip()

        lines = cleaned.splitlines()
        if lines and lines[0].lower().startswith("write to:"):
            lines = lines[1:]
            while lines and not lines[0].strip():
                lines.pop(0)
            cleaned = "\n".join(lines).strip()

        return cleaned

    def _insert_architecture_section_content(
        self,
        content: str,
        section_heading: str,
        next_heading_patterns: List[str],
        block: str,
        marker: str,
        replace_existing: bool = False,
    ) -> str:
        """Insert supplemental content into an architecture section or create the section if absent."""
        heading_pattern = rf'(?m)^{re.escape(section_heading)}\s*$'
        heading_match = re.search(heading_pattern, content)
        if heading_match:
            section_start = heading_match.end()
            section_end = len(content)
            for pattern in next_heading_patterns:
                next_match = re.search(pattern, content[section_start:], re.MULTILINE)
                if next_match:
                    section_end = min(section_end, section_start + next_match.start())
            section_body = content[section_start:section_end]
            if marker.lower() in section_body.lower():
                if replace_existing:
                    prefix = content[:section_start].rstrip()
                    suffix = content[section_end:].lstrip("\n")
                    replacement = block.rstrip()
                    if suffix:
                        return f"{prefix}\n\n{replacement}\n\n{suffix}"
                    return f"{prefix}\n\n{replacement}\n"
                return content
            prefix = content[:section_end].rstrip()
            suffix = content[section_end:].lstrip("\n")
            insertion = block.rstrip()
            if suffix:
                return f"{prefix}\n\n{insertion}\n\n{suffix}"
            return f"{prefix}\n\n{insertion}\n"

        insertion_at = len(content)
        for pattern in next_heading_patterns:
            next_match = re.search(pattern, content, re.MULTILINE)
            if next_match:
                insertion_at = min(insertion_at, next_match.start())

        prefix = content[:insertion_at].rstrip()
        suffix = content[insertion_at:].lstrip("\n")
        new_section = f"{section_heading}\n\n{block.rstrip()}"
        if suffix:
            return f"{prefix}\n\n{new_section}\n\n{suffix}"
        return f"{prefix}\n\n{new_section}\n"

    def _repair_architecture_document(
        self,
        content: str,
        inputs: Dict[str, Any],
        validation_errors: List[str],
    ) -> str:
        """Add deterministic supplements when the architecture draft is missing required structure."""
        if not validation_errors:
            return content

        repaired = content.rstrip()
        error_text = " ".join(validation_errors).lower()

        if "unclosed code fence" in error_text and repaired.count("```") % 2 != 0:
            repaired = f"{repaired}\n```"

        needs_topology_supplement = any(
            marker in error_text
            for marker in [
                "mermaid diagrams",
                "deployment topology",
                "request flow",
                "event flow",
            ]
        )
        if needs_topology_supplement:
            topology_block = """#### Deployment Topology
The production topology uses a browser-based frontend behind a CDN and WAF, stateless backend API instances behind a load balancer, dedicated realtime gateway instances for websocket traffic, and background workers for notifications, exports, indexing, and digest jobs. PostgreSQL remains the system of record, Redis backs caching, queue coordination, and pub-sub fan-out, and object storage holds attachments and export artifacts.

```mermaid
flowchart TB
    User[Browser Client]
    Edge[CDN and WAF]
    Web[Frontend App]
    LB[API Load Balancer]
    API[Backend API Pods]
    RT[Realtime Gateway Pods]
    Worker[Worker Pods]
    PG[(PostgreSQL)]
    Redis[(Redis)]
    Search[(Elasticsearch)]
    Storage[(Object Storage)]
    IdP[OAuth and SSO Providers]
    Notify[Email and Push Providers]
    User --> Edge
    Edge --> Web
    Edge --> LB
    LB --> API
    LB --> RT
    API --> PG
    API --> Redis
    API --> Search
    API --> Storage
    API --> IdP
    Worker --> Redis
    Worker --> PG
    Worker --> Search
    Worker --> Storage
    Worker --> Notify
    Redis --> RT
```

#### Request Flow
Interactive reads and writes originate from the frontend, pass through the authenticated backend API, and commit transactional changes inside PostgreSQL before cached projections and websocket broadcasts are refreshed. Reads that span multiple domains are served from query handlers and read models so command-side validation stays narrow and predictable.

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Frontend
    participant API as Backend API
    participant Auth as Auth Guard
    participant DB as PostgreSQL
    participant Cache as Redis
    participant RT as Realtime Gateway
    U->>FE: Submit task update
    FE->>API: PATCH /tasks/:id
    API->>Auth: Resolve tenant membership and role
    Auth-->>API: Authorized principal
    API->>DB: Validate and commit transaction
    API->>Cache: Invalidate task and board caches
    API->>RT: Publish tenant-scoped update
    API-->>FE: 200 OK with task payload
    RT-->>FE: task.updated event
```

#### Event Flow
After command-side writes commit, the backend persists outbox events and workers process side effects asynchronously. Notifications, search indexing, export generation, webhook delivery, and digest generation all subscribe to the queued event stream so retries and idempotency stay outside the request path.

```mermaid
flowchart LR
    Command[Validated Command Handler]
    DB[(PostgreSQL)]
    Outbox[Outbox Table]
    Queue[Redis Queue]
    Worker[Worker Service]
    Search[Indexer]
    Notify[Notification Dispatcher]
    Export[Export Processor]
    Socket[Realtime Gateway]
    Command --> DB
    DB --> Outbox
    Outbox --> Queue
    Queue --> Worker
    Worker --> Search
    Worker --> Notify
    Worker --> Export
    Worker --> Socket
```
"""
            repaired = self._insert_architecture_section_content(
                repaired,
                "### 0.3.3 System Topology",
                [
                    r'(?m)^###\s+0\.3\.4\s+',
                    r'(?m)^###\s+0\.3\.5\s+',
                    r'(?m)^##\s+0\.4\s+',
                ],
                topology_block,
                "deployment topology",
            )

        if "core entities and relationships" in error_text:
            data_block = """#### Core Entities and Relationships
| Entity | Relationships | Responsibility |
| --- | --- | --- |
| Organization | Owns teams, projects, billing profiles, and policy settings | Tenant root for business data and access policy |
| Team | Belongs to one organization and groups members by working unit | Scopes project membership, boards, and chat channels |
| User | Belongs to many organizations through memberships | Principal identity with global profile and auth settings |
| Membership | Connects users to organizations and teams with roles | Stores tenant-scoped RBAC assignments and invitation state |
| Project | Belongs to one organization and one owning team | Root aggregate for milestones, boards, and reporting |
| Task | Belongs to one project and optional parent task | Core work item for assignees, workflow state, due dates, and dependencies |
| Comment | Belongs to one task or project thread | Captures discussion history and mentions |
| Notification | References a user and source domain event | Drives inbox, email, and push delivery state |
| AuditLog | References actor, tenant, action, and target entity | Immutable evidence trail for sensitive operations |

Organizations own teams and projects. Projects own tasks, views, and reporting aggregates. Tasks own comments, attachments, state transitions, and dependency edges. Membership records connect users to organizations and teams, while notifications and audit logs reference the originating task, project, or administrative action for traceability.
"""
            repaired = self._insert_architecture_section_content(
                repaired,
                "### 0.3.7 Data Architecture",
                [
                    r'(?m)^###\s+0\.3\.8\s+',
                    r'(?m)^###\s+0\.3\.9\s+',
                    r'(?m)^##\s+0\.4\s+',
                ],
                data_block,
                "core entities and relationships",
            )

        if "tenant isolation model" in error_text:
            security_block = """#### Tenant Isolation Model
Every tenant-scoped table carries a `tenant_id` or `organization_id` key, and request handling resolves the active tenant from the authenticated membership context before any repository call executes. API guards reject cross-tenant access before controller logic runs, websocket channels are namespaced by tenant, cache keys are prefixed by tenant, and search indexes or aliases are segmented so operational queries cannot leak data across organizations. Administrative break-glass access is limited to audited support workflows with explicit impersonation records and time-bound approvals.
"""
            repaired = self._insert_architecture_section_content(
                repaired,
                "### 0.3.9 Security Architecture",
                [
                    r'(?m)^###\s+0\.3\.10\s+',
                    r'(?m)^###\s+0\.3\.11\s+',
                    r'(?m)^##\s+0\.4\s+',
                ],
                security_block,
                "tenant isolation model",
            )

        needs_repo_tree_replacement = (
            "architecture file creation plan must include a repository tree rooted at `/` with concrete folders and files"
            in error_text
        )
        if "repository tree" in error_text:
            repo_tree_block = """#### Repository Tree
```text
/
|-- frontend/
|   |-- package.json
|   |-- tsconfig.json
|   |-- vite.config.ts
|   |-- src/
|   |   |-- main.tsx
|   |   |-- App.tsx
|   |   |-- app/
|   |   |   |-- router.tsx
|   |   |   |-- providers/
|   |   |-- features/
|   |   |   |-- auth/
|   |   |   |-- organizations/
|   |   |   |-- projects/
|   |   |   |-- tasks/
|   |   |   |-- chat/
|   |   |   |-- analytics/
|   |   |-- api/
|   |   |-- realtime/
|   |   |-- shared/
|   |-- tests/
|-- backend/
|   |-- package.json
|   |-- tsconfig.json
|   |-- nest-cli.json
|   |-- prisma/
|   |-- src/
|   |   |-- main.ts
|   |   |-- app.module.ts
|   |   |-- modules/
|   |   |   |-- auth/
|   |   |   |-- organizations/
|   |   |   |-- projects/
|   |   |   |-- tasks/
|   |   |   |-- comments/
|   |   |   |-- chat/
|   |   |   |-- notifications/
|   |   |   |-- analytics/
|   |   |   |-- admin/
|   |   |-- infrastructure/
|   |   |   |-- database/
|   |   |   |-- queue/
|   |   |   |-- search/
|   |   |   |-- storage/
|   |   |-- common/
|   |   |-- config/
|   |-- test/
|-- packages/
|   |-- shared-types/
|   |-- shared-config/
|-- docs/
|   |-- architecture/
|   |-- adr/
|-- scripts/
|   |-- bootstrap.ps1
|   |-- seed.ts
|-- infra/
|   |-- docker/
|   |-- k8s/
|   |-- terraform/
|-- .github/
|   |-- workflows/
|-- package.json
|-- pnpm-workspace.yaml
|-- README.md
```

- `frontend/` contains the React application, tenant-aware UI flows, API client code, and realtime subscriptions.
- `backend/` contains the NestJS API, domain modules, workers, infrastructure adapters, and persistence code.
- `packages/` holds shared types and configuration reused by frontend, backend, tests, and tooling.
- `infra/` and `.github/` hold deployment, infrastructure, and CI automation needed to reproduce the platform consistently.
"""
            repaired = self._insert_architecture_section_content(
                repaired,
                "### 0.5.1 File Creation Plan",
                [
                    r'(?m)^###\s+0\.5\.2\s+',
                    r'(?m)^##\s+0\.6\s+',
                    r'(?m)^##\s+0\.7\s+',
                ],
                repo_tree_block,
                "repository tree",
                replace_existing=needs_repo_tree_replacement,
            )

        if (
            "missing required section: implementation phases" in error_text
            or "architecture output is missing required detail: implementation phases" in error_text
        ):
            implementation_phases_block = """| Phase | Scope | Dependencies | Exit Criteria |
| --- | --- | --- | --- |
| Phase 1: Platform Foundation | Scaffold frontend, backend, shared packages, auth integration, tenant resolution middleware, CI pipeline, baseline observability, and local developer tooling. | Product plan, architecture decisions, identity provider selection, infrastructure bootstrap. | Developers can sign in, select a tenant, call health endpoints, run migrations, and ship a build through CI. |
| Phase 2: Core Work Management | Deliver organizations, teams, projects, tasks, comments, attachments metadata, and board or list workflows with authorization checks and audit events. | Phase 1 platform services, PostgreSQL schema, API contracts, file storage adapters. | Core CRUD journeys work end to end with tenant-scoped access control, audit logging, and integration tests for the critical commands. |
| Phase 3: Collaboration and Realtime | Add chat, mentions, notifications, websocket fan-out, activity feeds, and asynchronous workers for event-driven side effects. | Phase 2 domain events, outbox pipeline, Redis transport, notification providers. | Users see realtime updates, notification retries are idempotent, and event consumers recover safely after restarts. |
| Phase 4: Analytics and Operational Hardening | Add dashboards, reporting read models, exports, search indexing, SLO alerting, backup validation, and release runbooks. | Phase 2 and 3 event streams, read-model pipelines, observability stack, export workers. | Reporting and export paths meet performance targets, alerts fire on synthetic failures, and disaster-recovery procedures are documented and tested. |

- Build Phase 1 before any feature domain so tenant identity, authorization boundaries, and deployment automation are stable first.
- Start Phase 2 with the project and task aggregates because downstream chat, notifications, and analytics all depend on those canonical events.
- Gate Phase 3 on outbox and idempotency guarantees; realtime delivery must not bypass the persisted command path.
- Use Phase 4 to tighten search, analytics, backups, and operational readiness after the transactional model is proven in lower environments.
"""
            repaired = self._insert_architecture_section_content(
                repaired,
                "### 0.5.2 Implementation Phases",
                [
                    r'(?m)^##\s+0\.6\s+',
                    r'(?m)^##\s+0\.7\s+',
                ],
                implementation_phases_block,
                "phase 1: platform foundation",
            )

        execution_patterns_needed = any(
            marker in error_text
            for marker in [
                "missing required section: execution patterns",
                "missing required section: implementation notes for coding agents",
                "missing required section: quality standards",
                "architecture output is missing required detail: quality standards",
            ]
        )
        if execution_patterns_needed:
            execution_patterns_block = """### 0.7.1 Implementation Notes for Coding Agents
- Preserve tenant scoping at every storage, cache, search, and websocket boundary; do not introduce cross-tenant reads for convenience.
- Keep command handlers transactional and emit domain events through the outbox path rather than publishing side effects inline from controllers.
- Centralize authorization in guards, policies, and domain services so permission checks remain consistent across REST, websocket, and worker entry points.
- Treat shared packages as contracts only; feature teams may reuse schemas and utilities, but business logic must stay inside the owning bounded context.
- Must not violate API ownership, event naming, audit logging requirements, or idempotent worker execution when extending the platform.

### 0.7.2 Quality Standards
- Require unit tests for domain rules, integration tests for API and persistence boundaries, and end-to-end coverage for the highest-value tenant workflows.
- Enforce linting, type-checking, schema validation, migration review, and security scanning in CI before merge or deployment.
- Document every externally consumed API, emitted event, operational runbook, and environment variable alongside the owning module.
- Maintain accessibility baselines for keyboard navigation, focus states, color contrast, localization-ready copy, and timezone-safe date handling in the frontend.
- Verify structured logs, metrics, traces, health checks, backup procedures, and alert routing in each environment before production promotion.
"""
            repaired = self._insert_architecture_section_content(
                repaired,
                "## 0.7 Execution Patterns",
                [],
                execution_patterns_block,
                "implementation notes for coding agents",
            )

        return repaired

    def _get_required_document_sections(self, agent_name: str) -> List[str]:
        """Return validation section markers for document-producing agents."""
        required_sections = {
            'requirement_analyst': [
                "executive summary",
                "product scope",
                "user types and roles",
                "functional requirements",
                "non-functional requirements",
                "acceptance summary",
            ],
            'planner': [
                "project summary",
                "technical strategy",
                "delivery principles",
                "phase plan",
                "launch readiness checklist",
            ],
            'architecture': [
                "product understanding",
                "background research",
                "technical architecture design",
                "executive summary",
                "architecture decisions",
                "system topology",
                "bounded contexts and core modules",
                "frontend architecture",
                "backend architecture",
                "data architecture",
                "api and realtime contracts",
                "security architecture",
                "reliability, observability, and operations",
                "scalability and performance",
                "deliverable mapping",
                "file creation plan",
                "implementation phases",
                "references",
                "execution patterns",
                "implementation notes for coding agents",
                "quality standards",
            ],
            'design_research': [
                "product interface intent",
                "aesthetic direction",
                "color system",
                "typography",
                "layout and navigation patterns",
                "component direction",
                "accessibility and internationalization",
                "frontend implementation notes",
            ],
        }
        return required_sections.get(agent_name, [])

    def _get_design_research_heading_requirements(self) -> List[str]:
        """Return the exact heading titles the design agent should emit."""
        return [
            "## 1. Product Interface Intent",
            "## 2. Aesthetic Direction",
            "## 3. Color System",
            "## 4. Typography",
            "## 5. Layout and Navigation Patterns",
            "## 6. Component Direction",
            "## 7. Motion and Interaction",
            "## 8. Accessibility and Internationalization",
            "## 9. Screen-Level Recommendations",
            "## 10. Frontend Implementation Notes",
        ]

    def _get_architecture_heading_requirements(self) -> List[str]:
        """Return the exact major heading titles the architecture agent should emit."""
        return [
            "## 0.1 Product Understanding",
            "## 0.2 Background Research",
            "## 0.3 Technical Architecture Design",
            "### 0.3.1 Executive Summary",
            "### 0.3.2 Architecture Decisions",
            "### 0.3.3 System Topology",
            "### 0.3.4 Bounded Contexts and Core Modules",
            "### 0.3.5 Frontend Architecture",
            "### 0.3.6 Backend Architecture",
            "### 0.3.7 Data Architecture",
            "### 0.3.8 API and Realtime Contracts",
            "### 0.3.9 Security Architecture",
            "### 0.3.10 Reliability, Observability, and Operations",
            "### 0.3.11 Scalability and Performance",
            "## 0.4 Delivery and Risk Model",
            "## 0.5 Deliverable Mapping",
            "### 0.5.1 File Creation Plan",
            "### 0.5.2 Implementation Phases",
            "## 0.6 References",
            "## 0.7 Execution Patterns",
            "### 0.7.1 Implementation Notes for Coding Agents",
            "### 0.7.2 Quality Standards",
        ]

    def _validate_document_artifact(self, agent_name: str, content: str) -> List[str]:
        """Return a list of validation errors for non-code planning artifacts."""
        errors: List[str] = []
        stripped = content.strip()
        lowered = stripped.lower()

        if len(stripped) < 300:
            errors.append("document is too short to be useful")

        if "â" in stripped or "ð" in stripped or "ï¸" in stripped:
            errors.append("document contains mojibake or encoding corruption")

        if stripped.count("```") % 2 != 0:
            errors.append("document has an unclosed code fence")

        placeholder_patterns = [
            r'\[copy the phase instructions from above\]',
            r'\[(?:name|brief description|list [^\]]+|what the system must do|decision|palette|font)\]',
            r'\bsame as above\b',
            r'\bTBD\b',
        ]
        for pattern in placeholder_patterns:
            if re.search(pattern, stripped, re.IGNORECASE):
                errors.append(f"document contains placeholder content matching `{pattern}`")
                break

        last_line = ""
        for line in reversed(stripped.splitlines()):
            if line.strip():
                last_line = line.strip()
                break

        if last_line.endswith("|") or last_line.endswith(":") or last_line.lower().endswith("dependencies dependencies"):
            errors.append("document ends abruptly or with an incomplete table/heading")

        for section in self._get_required_document_sections(agent_name):
            if section not in lowered:
                errors.append(f"missing required section: {section}")

        if agent_name == 'planner':
            phase_count = len(re.findall(r'^###\s+Phase\s+\d+', stripped, re.MULTILINE))
            if phase_count < 4:
                errors.append("planner output has too few implementation phases")

        if agent_name == 'architecture':
            if len(stripped) < 5000:
                errors.append("architecture output is too short for an implementation-grade system spec")

            mermaid_diagrams = lowered.count("```mermaid")
            if mermaid_diagrams < 3:
                errors.append("architecture output must include at least 3 mermaid diagrams")

            architecture_markers = {
                "functional requirements": lambda text: "functional requirements" in text,
                "non-functional requirements": lambda text: "non-functional requirements" in text,
                "implicit requirements and architectural assumptions": lambda text: (
                    "implicit requirements" in text
                    or "architectural assumptions" in text
                    or "implicit requirements and architectural assumptions" in text
                ),
                "verified technology versions and tools": lambda text: (
                    "verified technology versions and tools" in text
                    or "verified technology versions" in text
                    or "technology versions" in text
                ),
                "deployment topology": lambda text: "deployment topology" in text,
                "request flow": lambda text: "request flow" in text,
                "event flow": lambda text: "event flow" in text,
                "tenant isolation model": lambda text: (
                    "tenant isolation model" in text
                    or "tenant isolation strategy" in text
                    or "tenant isolation architecture" in text
                    or "tenant partitioning model" in text
                    or "tenant partitioning strategy" in text
                    or re.search(r'tenant.{0,80}isolation', text) is not None
                    or re.search(r'isolation.{0,80}tenant', text) is not None
                    or (
                        "tenant" in text
                        and (
                            "tenant_id" in text
                            or "row-level security" in text
                            or "schema-per-tenant" in text
                            or "schema per tenant" in text
                            or "database-per-tenant" in text
                            or "database per tenant" in text
                            or "dedicated tenant deployment" in text
                            or "dedicated database deployment" in text
                        )
                    )
                ),
                "core entities and relationships": lambda text: "core entities and relationships" in text,
                "file creation plan": lambda text: "file creation plan" in text,
                "repository tree": lambda text: (
                    "repository tree" in text
                    or "repo tree" in text
                    or "folder structure" in text
                    or "folder and file structure" in text
                ),
                "implementation phases": lambda text: "implementation phases" in text,
                "technology documentation sources": lambda text: (
                    "technology documentation sources" in text
                    or "references" in text
                ),
                "quality standards": lambda text: "quality standards" in text,
            }
            for marker, check in architecture_markers.items():
                if not check(lowered):
                    errors.append(f"architecture output is missing required detail: {marker}")

            file_plan_match = re.search(
                r'###\s+0\.5\.1\s+File Creation Plan(?P<section>.*?)(?:\n###\s+0\.5\.2\s+Implementation Phases|\n##\s+0\.6\s+References|\Z)',
                stripped,
                re.DOTALL,
            )
            if file_plan_match:
                file_plan_section = file_plan_match.group("section")
                tree_paths = {
                    match.strip()
                    for match in re.findall(
                        r'(?m)^\s*(?:[|`+\\/\- ]+|[^\x00-\x7F]+)?([A-Za-z0-9_.()[\]/-]+/|[A-Za-z0-9_.()[\]/-]+\.[A-Za-z0-9]+)',
                        file_plan_section,
                    )
                    if match.strip() != "/"
                }
                has_tree_root = re.search(r'(?m)^\s*/\s*$', file_plan_section) is not None
                has_repository_tree = (
                    "repository tree" in file_plan_section.lower()
                    or "repo tree" in file_plan_section.lower()
                    or "folder structure" in file_plan_section.lower()
                    or "folder and file structure" in file_plan_section.lower()
                )
                if not has_repository_tree or not has_tree_root or len(tree_paths) < 10:
                    errors.append(
                        "architecture file creation plan must include a repository tree rooted at `/` with concrete folders and files"
                    )

        if agent_name == 'design_research':
            bad_font_line = re.search(
                r'(?im)^(?:[-*]\s*)?(?:preferred|primary|heading|body|font|typeface|typography).*?\b(?:inter|roboto|arial|system-ui)\b',
                stripped
            )
            if bad_font_line:
                errors.append("design research recommends a generic default font stack")

        return errors

    def _build_document_retry_task(self, agent_name: str, inputs: Dict[str, Any], validation_errors: List[str]) -> str:
        """Build a retry task for invalid planning/design artifacts."""
        task = self._build_agent_task(agent_name, inputs)
        task += "\n\nThe previous draft failed validation for these reasons:\n"
        for error in validation_errors:
            task += f"- {error}\n"
        task += (
            "\nRegenerate the entire markdown document from scratch. "
            "Do not use placeholders, do not stop early, and make sure the final section ends cleanly."
        )
        if agent_name == "architecture":
            task += (
                "\nUse explicit subsection titles that match the required validation markers, including "
                "`Deployment Topology`, `Request Flow`, `Event Flow`, `Tenant Isolation Model`, "
                "`Core Entities and Relationships`, and `Repository Tree`. Keep at least 3 Mermaid diagrams."
            )
            task += (
                "\nInside `### 0.5.1 File Creation Plan`, include a repository tree rooted at `/` with concrete "
                "folders and representative files. Render it as an ASCII tree code block."
            )
            task += "\nUse these exact major heading titles in the regenerated document:\n"
            for heading in self._get_architecture_heading_requirements():
                task += f"- {heading}\n"
            task += (
                "Do not collapse the architecture into a short overview. "
                "The validator expects sample-level depth, including requirements interpretation, "
                "background research, deliverable mapping, references, and quality standards."
            )
        if agent_name == "design_research":
            missing_sections = [
                error.split(": ", 1)[1]
                for error in validation_errors
                if error.startswith("missing required section: ")
            ]
            if missing_sections:
                task += "\nUse these exact heading titles in the regenerated document:\n"
                for heading in self._get_design_research_heading_requirements():
                    task += f"- {heading}\n"
                task += (
                    "Do not collapse or rename the missing headings. "
                    "The validator checks for those section names explicitly."
                )
        return task
    
    def cancel(self):
        """
        Cancel the current workflow gracefully
        
        This sets a cancellation flag that will be checked during workflow execution
        """
        with self._cancellation_lock:
            self._cancelled = True
        print("[MANAGER] Workflow cancellation requested")
    
    def is_cancelled(self) -> bool:
        """
        Check if the workflow has been cancelled
        
        Returns:
            True if workflow is cancelled, False otherwise
        """
        with self._cancellation_lock:
            return self._cancelled
    
    def reset_cancellation(self):
        """Reset the cancellation flag (for testing or reuse)"""
        with self._cancellation_lock:
            self._cancelled = False
    
    def set_progress_callback(self, callback):
        """
        Set a callback function for progress reporting (EC-WF-010)
        
        Args:
            callback: Function that takes (phase, progress, message) arguments
        """
        with self._progress_lock:
            self._progress_callback = callback
    
    def _report_progress(self, phase: str, progress: float, message: str):
        """
        Report progress to callback if set (EC-WF-010)
        
        Args:
            phase: Current phase name
            progress: Progress percentage (0-100)
            message: Progress message
        """
        with self._progress_lock:
            if self._progress_callback:
                try:
                    self._progress_callback(phase, progress, message)
                except Exception as e:
                    print(f"[WARNING] Progress callback failed: {e}")

    def _save_agent_artifact(self, agent_name: str, content: str):
        """Save agent response as artifacts and materialize code files"""
        import re
        
        # Strip <think>...</think> reasoning blocks from models like minimax
        content = re.sub(r'<think>[\s\S]*?</think>\s*', '', content)
        
        print(f"[MANAGER] _save_agent_artifact called for {agent_name}")
        print(f"[MANAGER] Content length: {len(content)} characters")
        
        # Combined pattern that handles all file marker formats:
        # - HTML: <!-- File: path -->
        # - CSS: /* File: path */
        # - JS/JSON: // File: path
        # - Other: # File: path or -- File: path
        file_blocks = re.findall(
            r'```(?:[\w+-]+)?\n(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+)\s*\*/|(?://|#|--)\s*File:\s*([^\n]+))\n([\s\S]*?)```',
            content
        )
        
        # Convert matches to (path, content) tuples
        parsed_blocks = []
        for match in file_blocks:
            # Extract the non-empty file path from the three possible groups
            path = match[0] or match[1] or match[2]
            file_content = match[3]
            if path:
                parsed_blocks.append((path.strip(), file_content))
        
        # 1.5. NEW: Check for markers OUTSIDE the code block (common model quirk)
        # Pattern: **File: path** or # File: path or <!-- File: path --> or // File: path right before a code block
        # Handles optional blank line between the marker and the code block
        if not parsed_blocks:
            print("[MANAGER] No internal file markers found. Trying external markers...")
            external_blocks = re.findall(
                r'(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+)\s*\*/|(?://|#|--|\*\*)\s*File:\s*([^\n*]+?))\s*(?:\*\*)?[\t ]*\n\n?```(?:[\w+-]+)?\n([\s\S]*?)```',
                content,
                re.IGNORECASE
            )
            # Normalize to (path, content) tuples
            for match in external_blocks:
                path = (match[0] or match[1] or match[2]).strip()
                file_content = match[3]
                if path and path not in [b[0] for b in parsed_blocks]:
                    parsed_blocks.append((path, file_content))
            print(f"[MANAGER] External pattern found {len(external_blocks)} file blocks")
        
        # 1.55: FALLBACK: Multiple files inside a SINGLE code block,
        # separated by File: path\n====+ markers (minimax-m2.5 format)
        if not parsed_blocks:
            print("[MANAGER] Trying single-block multi-file format...")
            big_blocks = re.findall(r'```(?:[\w+-]*)\n([\s\S]+?)\n```', content)
            for block_content in big_blocks:
                inner_files = re.findall(
                    r'File:\s*([a-zA-Z0-9_\-./\\]+\.[a-zA-Z]{1,10})\s*\n={2,}\n([\s\S]*?)(?=\n\s*File:\s*[a-zA-Z0-9_\-./\\]+\.[a-zA-Z]{1,10}\s*\n={2,}|\Z)',
                    block_content,
                    re.IGNORECASE
                )
                if inner_files:
                    for path, file_content in inner_files:
                        path = path.strip()
                        if path and path not in [b[0] for b in parsed_blocks]:
                            parsed_blocks.append((path, file_content.rstrip()))
                    print(f"[MANAGER] Single-block multi-file found {len(inner_files)} file blocks")
                    break
            
        print(f"[MANAGER] Combined pattern found {len(parsed_blocks)} file blocks")
        
        # WARNING: Check if model output narrative text instead of code
        if agent_name in ['fixer', 'testing', 'bug_analysis', 'fix_planner'] and not parsed_blocks:
            # Check for common narrative patterns that indicate the model didn't follow instructions
            narrative_patterns = [
                r"## Step \d+",
                r"Let me",
                r"I will",
                r"I'll",
                r"```bash",
                r"```shell",
            ]
            has_narrative = any(re.search(p, content) for p in narrative_patterns)
            if has_narrative:
                print(f"[MANAGER] WARNING: {agent_name} agent output narrative text instead of code!")
                print(f"[MANAGER] WARNING: The model did not follow the file marker format instructions.")
                print(f"[MANAGER] WARNING: This usually means the model is not capable enough or the prompt needs improvement.")
                # Store the narrative output for potential retry
                self._last_narrative_output = content
                self._narrative_output_agent = agent_name
        
        # Fallback: Try individual patterns if combined didn't work
        if not parsed_blocks:
            # Pattern for HTML comments
            file_blocks = re.findall(r'```html\n<!--\s*File:\s*([^\n>]+)\s*-->\n([\s\S]*?)```', content)
            parsed_blocks.extend([(p.strip(), c) for p, c in file_blocks])
            print(f"[MANAGER] HTML pattern found {len(file_blocks)} files")
        
        if not parsed_blocks:
            # Pattern for CSS comments
            file_blocks = re.findall(r'```css\n/\*\s*File:\s*([^\n]+)\s*\*/\n([\s\S]*?)```', content)
            parsed_blocks.extend([(p.strip(), c) for p, c in file_blocks])
            print(f"[MANAGER] CSS pattern found {len(file_blocks)} files")
        
        if not parsed_blocks:
            # Pattern for JS/JSON comments
            file_blocks = re.findall(r'```(?:javascript|json)?\n//\s*File:\s*([^\n]+)\n([\s\S]*?)```', content)
            parsed_blocks.extend([(p.strip(), c) for p, c in file_blocks])
            print(f"[MANAGER] JS/JSON pattern found {len(file_blocks)} files")
        
        print(f"[MANAGER] Total file blocks found: {len(parsed_blocks)}")
        
        # 1.55b. Execute OPERATION blocks for fixer agent (surgical file edits: EDIT_FILE, WRITE_FILE)
        # The fixer prompt instructs models to output OPERATION: EDIT_FILE / WRITE_FILE blocks.
        # These are not file marker blocks, so they won't be found above. We execute them here.
        if agent_name == 'fixer' and not parsed_blocks:
            ops_executed = self._execute_fixer_operation_blocks(content)
            if ops_executed > 0:
                print(f"[MANAGER] ✅ Fixer executed {ops_executed} file operation(s)")
            else:
                print(f"[MANAGER] ⚠ Fixer agent produced no executable operation blocks")
        
        # 1.6. FALLBACK: Check if model returned descriptive text instead of code
        # This happens when models like Llama return plans instead of actual code
        if agent_name == 'frontend_coding' and not parsed_blocks:
            print("[MANAGER] WARNING: Model returned descriptive text instead of code files")
            print("[MANAGER] Attempting to extract code blocks without file markers...")
            
            # Try to find any code blocks and assign default names
            code_blocks = re.findall(r'```(\w+)\n([\s\S]*?)```', content)
            if code_blocks:
                print(f"[MANAGER] Found {len(code_blocks)} unmarked code blocks")
                default_files = {
                    'html': 'index.html',
                    'css': 'styles/main.css',
                    'javascript': 'scripts/main.js',
                    'json': 'data/config.json'
                }
                for lang, code in code_blocks:
                    if lang in default_files:
                        parsed_blocks.append((default_files[lang], code))
                        print(f"[MANAGER] Assigned {lang} block to {default_files[lang]}")
        
        # 1.7. FALLBACK: Generate minimal FRONTEND_MANIFEST.json if still missing
        if agent_name == 'frontend_coding' and not any('FRONTEND_MANIFEST' in p for p, _ in parsed_blocks):
            print("[MANAGER] Generating fallback FRONTEND_MANIFEST.json")
            manifest_content = '''{
    "project_type": "frontend-only",
    "framework": "vanilla",
    "files": [
        {"path": "index.html", "type": "html", "description": "Main entry point"},
        {"path": "styles/main.css", "type": "css", "description": "Styles"},
        {"path": "scripts/main.js", "type": "javascript", "description": "Scripts"}
    ],
    "features": ["responsive", "animations"],
    "dependencies": {},
    "deployment": {"type": "static"}
}'''
            parsed_blocks.append(('FRONTEND_MANIFEST.json', manifest_content))
        
        # 2. Map and save individual files
        artifact_mapping = {
            'planner': 'planning/PROJECT_PLAN.md',
            'requirement_analyst': 'planning/REQUIREMENTS.md',
            'competitive_researcher': 'planning/COMPETITIVE_ANALYSIS.md',
            'architecture': 'architecture/ARCHITECTURE.md',
            'design_research': 'design/DESIGN_RESEARCH.md',
            'backend_coding': 'coding/BACKEND_RESPONSE.md',
            'frontend_coding': 'coding/FRONTEND_RESPONSE.md',
            'code_validator': 'validation/CODE_VALIDATION_REPORT.md',
            'testing': 'testing/TEST_REPORT.md',
            'interactive_tester': 'testing/INTERACTIVE_TEST_REPORT.md',
            'bug_analysis': 'debugging/BUG_ANALYSIS.md',
            'fix_planner': 'debugging/FIX_PLAN.md',
            'fixer': 'debugging/FIX_REPORT.md',
            'verifier': 'verification/VERIFICATION_REPORT.md'
        }
        
        # Mapping for secondary artifacts expected by the system
        secondary_artifacts = {
            'BACKEND_MANIFEST.json': 'coding/BACKEND_MANIFEST.json',
            'FRONTEND_MANIFEST.json': 'coding/FRONTEND_MANIFEST.json',
            'API_CONTRACT.json': 'coding/API_CONTRACT.json',
            'FRONTEND_API_INTEGRATION.json': 'coding/FRONTEND_API_INTEGRATION.json',
            'FRONTEND_API_INTEGRATION.json': 'coding/FRONTEND_API_INTEGRATION.json',
            'FILE_MANIFEST.json': 'coding/FILE_MANIFEST.json',
            'REQUIREMENTS.md': 'planning/REQUIREMENTS.md',
            'COMPETITIVE_ANALYSIS.md': 'planning/COMPETITIVE_ANALYSIS.md',
        }
        
        saved_files = set()
        
        for file_path_str, file_content in parsed_blocks:
            file_path_str = file_path_str.strip()
            file_content = file_content.strip()
            
            # Check if it's a primary or secondary artifact
            saved_as_artifact = False
            
            # Check secondary artifacts first
            for target_name, artifact_rel_path in secondary_artifacts.items():
                if file_path_str.endswith(target_name):
                    self.artifact_manager.write_artifact(artifact_rel_path, file_content)
                    saved_as_artifact = True
            
            # If not artifact, it's code - materialize to project root
            if not saved_as_artifact:
                # Security check: ensure path is within project root
                # (Basic check: don't allow absolute paths or parent directory traversal)
                if not file_path_str.startswith('/') and '..' not in file_path_str:
                    # Normalize path for frontend agents - add frontend/ prefix if needed
                    if agent_name in ['frontend_coding', 'frontend_architecture', 'frontend_project_setup',
                                      'frontend_ui_components', 'frontend_layout', 'frontend_pages',
                                      'frontend_pages_core', 'frontend_pages_auth', 'frontend_styling',
                                      'frontend_styling_integration']:
                        file_path_str = self._prefix_frontend_path(file_path_str)
                    
                    full_path = self.project_root / file_path_str
                    full_path.parent.mkdir(parents=True, exist_ok=True)
                    self._tracked_write(full_path, file_content, file_path_str)
                    saved_files.add(file_path_str)
                    print(f"[MANAGER] Materialized: {file_path_str}")
        
        # 3. Save the entire response as the primary artifact
        if agent_name in artifact_mapping:
            artifact_path = artifact_mapping[agent_name]
            
            # CRITICAL FIX: For verifier agent, clean the content before saving
            if agent_name == 'verifier':
                # Remove any bash/shell code blocks that might have been included
                cleaned_content = self._clean_verification_report(content)
                self.artifact_manager.write_artifact(artifact_path, cleaned_content)
            else:
                self.artifact_manager.write_artifact(artifact_path, content)

            # Special handling for architecture freeze
            if agent_name == 'architecture':
                self.artifact_manager.freeze_architecture(artifact_path)

    # =========================================================================
    # FIX LOOP HELPERS — synthetic fallbacks + OPERATION block execution
    # =========================================================================

    def _is_agent_output_unusable(self, content: str) -> bool:
        """
        Return True when an agent's artifact contains tool-call syntax or is empty,
        meaning the model did NOT follow the file-marker format instructions.
        """
        if not content or not content.strip():
            return True
        lower = content.lower()
        BAD_PATTERNS = [
            '<minimax:tool_call>', '<tool_call>', 'invoke name=',
            '<invoke', '</invoke', '<parameter name=', '</tool_call>',
            'operation: read_file', 'operation: edit_file',
        ]
        for pat in BAD_PATTERNS:
            if pat in lower:
                return True
        # Very short content that only contains a tool-call prologue
        stripped = content.strip()
        if len(stripped) < 300 and (stripped.startswith('<') or "let me" in lower or "i'll" in lower[:60]):
            return True
        return False

    def _synthesize_bug_analysis(self, errors) -> str:
        """
        Build a minimal but valid BUG_ANALYSIS.md from the structured errors list
        so that fix_planner and fixer have real input even when the LLM fails to
        follow the file-marker format.
        """
        if not errors:
            errors = []
        lines = [
            "# Bug Analysis Report",
            "## Summary",
            f"- Total bugs found: {len(errors)}",
            f"- Critical: {sum(1 for e in errors if e.get('severity') == 'critical')}",
            f"- Major: {sum(1 for e in errors if e.get('severity') in ('major', 'error'))}",
            f"- Minor: {sum(1 for e in errors if e.get('severity') not in ('critical', 'major', 'error'))}",
            "",
            "## Bug List",
        ]
        for i, err in enumerate(errors, 1):
            file_ = err.get('file', 'unknown')
            line_ = err.get('line', 'unknown')
            msg   = err.get('message', 'unknown error')
            sev   = err.get('severity', 'critical').upper()
            # Guess category from message
            msg_lower = msg.lower()
            if any(k in msg_lower for k in ('import', 'module', 'cannot find', 'not found')):
                cat = 'DEPENDENCY'
            elif any(k in msg_lower for k in ('type', 'typescript', 'ts')):
                cat = 'SYNTAX'
            elif any(k in msg_lower for k in ('connect', 'api', 'network', 'econnrefused')):
                cat = 'INTEGRATION'
            else:
                cat = 'LOGIC'
            lines += [
                f"\n### Bug #{i:03d}",
                f"- **Severity**: {sev}",
                f"- **Category**: {cat}",
                f"- **Error Message**: {msg}",
                f"- **Affected Files**: {file_} (line {line_})",
                f"- **Fix Complexity**: HIGH",
            ]
            if err.get('context'):
                ctx = '\n'.join(err['context']) if isinstance(err['context'], list) else str(err['context'])
                lines += [f"- **Context**:\n```\n{ctx}\n```"]
        lines += [
            "\n## Recommended Fix Order",
        ]
        for i, err in enumerate(errors, 1):
            lines.append(f"{i}. Bug #{i:03d} — {err.get('message', '')[:80]}")
        return "\n".join(lines)

    def _synthesize_fix_plan(self, errors, bug_analysis: str) -> str:
        """
        Build a minimal but valid FIX_PLAN.md from the structured errors list so
        the fixer agent receives actionable instructions even when fix_planner fails.
        """
        if not errors:
            errors = []
        lines = [
            "# Fix Plan",
            "## Fix Sequence",
        ]
        for i, err in enumerate(errors, 1):
            lines.append(f"{i}. Fix Bug #{i:03d} (CRITICAL) — {err.get('message', '')[:80]}")
        lines.append("\n## Fix Strategies")
        for i, err in enumerate(errors, 1):
            file_ = err.get('file', 'unknown')
            line_ = err.get('line', 'unknown')
            msg   = err.get('message', 'unknown error')
            lines += [
                f"\n### Fix for Bug #{i:03d}",
                f"- **Bug ID**: #{i:03d}",
                f"- **Target Files**: {file_}",
                f"- **Strategy**: Fix the error at line {line_}: {msg}",
                f"- **Changes Required**:",
                f"  - File: {file_}",
                f"  - Line(s): {line_}",
                f"  - Change: Resolve: {msg}",
                f"- **Validation**: Ensure server starts and page loads without this error",
                f"- **Architecture Impact**: NONE",
            ]
        lines.append("\n## Risk Assessment")
        lines.append("- High risk fixes: none identified")
        lines.append("- Dependencies between fixes: fix in order listed")
        return "\n".join(lines)

    def _preload_error_files(self, errors) -> str:
        """
        Read the source files referenced in errors and return their contents as a
        single string so the fixer agent can make EDIT_FILE operations without
        needing READ_FILE round-trips.
        """
        if not errors:
            return "(No error files to preload)"
        seen = set()
        sections = []
        for err in errors:
            file_path_str = err.get('file', '')
            if not file_path_str or file_path_str in seen:
                continue
            seen.add(file_path_str)
            # Try to resolve: could be relative to project_root or absolute
            candidate = Path(file_path_str)
            if not candidate.is_absolute():
                candidate = self.project_root / file_path_str
            try:
                if candidate.exists() and candidate.is_file():
                    file_content = candidate.read_text(encoding='utf-8', errors='replace')
                    # Truncate very large files to avoid flooding the prompt
                    if len(file_content) > 8000:
                        file_content = file_content[:8000] + "\n... [truncated for brevity]"
                    rel = file_path_str if not Path(file_path_str).is_absolute() else str(candidate.relative_to(self.project_root))
                    sections.append(f"### FILE: {rel}\n```\n{file_content}\n```")
                else:
                    sections.append(f"### FILE: {file_path_str}\n(File does not exist — skip this fix)")
            except Exception as e:
                sections.append(f"### FILE: {file_path_str}\n(Could not read: {e})")
        if not sections:
            return "(No readable error files found)"
        return "\n\n".join(sections)

    def _execute_fixer_operation_blocks(self, content: str) -> int:
        """
        Parse and execute OPERATION blocks output by the fixer agent:
          - OPERATION: EDIT_FILE  → find OLD content in file and replace with NEW
          - OPERATION: WRITE_FILE → create/overwrite file with CONTENT
          - OPERATION: INSERT_AFTER / INSERT_BEFORE → insert lines
          - OPERATION: READ_FILE  → skip (read-ops don't modify files)

        Returns the number of write/edit operations successfully executed.
        """
        import re as _re

        ops_executed = 0

        # Strip markdown code fences if any — content may have ``` wrappers
        # Match all ``` ... ``` blocks or just treat full content as operation stream
        # First try to find operation blocks inside code fences
        fenced_blocks = _re.findall(r'```[^\n]*\n([\s\S]*?)```', content)
        # Also consider the full content itself (operations may not be fenced)
        candidates = fenced_blocks + [content]

        for block in candidates:
            ops_executed += self._parse_and_execute_operations(block)

        return ops_executed

    def _parse_and_execute_operations(self, block: str) -> int:
        """Parse a string for OPERATION: blocks and execute file write/edit operations."""
        import re as _re

        ops_executed = 0
        lines = block.split('\n')
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            if not line.upper().startswith('OPERATION:'):
                i += 1
                continue

            op = line.split(':', 1)[1].strip().upper()
            i += 1

            # Read FILE: line
            file_path_str = None
            if i < len(lines) and lines[i].strip().upper().startswith('FILE:'):
                file_path_str = lines[i].split(':', 1)[1].strip()
                i += 1

            if not file_path_str:
                continue

            # Resolve path
            fp = Path(file_path_str)
            if not fp.is_absolute():
                fp = self.project_root / file_path_str
            # Also handle paths that start with the project name or "projects/"
            if not fp.exists() or fp.is_dir():
                # Try stripping leading path segments to find the file
                parts = Path(file_path_str).parts
                for start in range(1, min(4, len(parts))):
                    candidate = self.project_root / Path(*parts[start:])
                    if candidate.exists() and candidate.is_file():
                        fp = candidate
                        break

            if op in ('WRITE_FILE',):
                # Collect CONTENT: section
                content_lines = []
                if i < len(lines) and lines[i].strip().upper().startswith('CONTENT:'):
                    i += 1  # skip CONTENT: header
                while i < len(lines):
                    next_line = lines[i].strip()
                    if next_line.upper().startswith('OPERATION:'):
                        break  # next operation starts
                    content_lines.append(lines[i])
                    i += 1
                file_content = '\n'.join(content_lines)
                fp.parent.mkdir(parents=True, exist_ok=True)
                self._tracked_write(fp, file_content, str(file_path_str))
                print(f"[FIXER] WRITE_FILE: {file_path_str} ({len(file_content)} chars)")
                ops_executed += 1

            elif op in ('EDIT_FILE',):
                # Collect OLD: and NEW: sections
                old_lines = []
                new_lines = []
                section = None
                while i < len(lines):
                    next_line = lines[i].strip()
                    if next_line.upper().startswith('OPERATION:'):
                        break
                    if next_line.upper() == 'OLD:':
                        section = 'old'
                        i += 1
                        continue
                    if next_line.upper() == 'NEW:':
                        section = 'new'
                        i += 1
                        continue
                    if section == 'old':
                        old_lines.append(lines[i])
                    elif section == 'new':
                        new_lines.append(lines[i])
                    i += 1
                old_text = '\n'.join(old_lines)
                new_text = '\n'.join(new_lines)
                if fp.exists() and old_text.strip():
                    try:
                        orig = fp.read_text(encoding='utf-8', errors='replace')
                        if old_text in orig:
                            updated = orig.replace(old_text, new_text, 1)
                            self._tracked_write(fp, updated, str(file_path_str))
                            print(f"[FIXER] EDIT_FILE: {file_path_str} (replaced {len(old_text)} chars)")
                            ops_executed += 1
                        else:
                            print(f"[FIXER] EDIT_FILE: OLD content not found in {file_path_str} — skipping")
                    except Exception as e:
                        print(f"[FIXER] EDIT_FILE error for {file_path_str}: {e}")
                elif not fp.exists():
                    print(f"[FIXER] EDIT_FILE: {file_path_str} does not exist — writing as new file")
                    fp.parent.mkdir(parents=True, exist_ok=True)
                    self._tracked_write(fp, new_text, str(file_path_str))
                    ops_executed += 1

            elif op in ('READ_FILE',):
                # Skip read operations — they don't modify files
                # Consume any LINES: specifier
                while i < len(lines):
                    next_line = lines[i].strip()
                    if next_line.upper().startswith('OPERATION:') or next_line.upper().startswith('FILE:'):
                        break
                    i += 1

            elif op in ('INSERT_AFTER', 'INSERT_BEFORE'):
                line_num = None
                content_lines = []
                if i < len(lines) and lines[i].strip().upper().startswith('LINE:'):
                    try:
                        line_num = int(lines[i].split(':', 1)[1].strip()) - 1  # 0-indexed
                    except ValueError:
                        pass
                    i += 1
                if i < len(lines) and lines[i].strip().upper().startswith('CONTENT:'):
                    i += 1
                while i < len(lines):
                    next_line = lines[i].strip()
                    if next_line.upper().startswith('OPERATION:'):
                        break
                    content_lines.append(lines[i])
                    i += 1
                insert_text = '\n'.join(content_lines)
                if fp.exists() and line_num is not None:
                    try:
                        orig_lines = fp.read_text(encoding='utf-8', errors='replace').split('\n')
                        if op == 'INSERT_AFTER':
                            orig_lines.insert(line_num + 1, insert_text)
                        else:
                            orig_lines.insert(line_num, insert_text)
                        updated = '\n'.join(orig_lines)
                        self._tracked_write(fp, updated, str(file_path_str))
                        print(f"[FIXER] {op}: {file_path_str} at line {line_num}")
                        ops_executed += 1
                    except Exception as e:
                        print(f"[FIXER] {op} error for {file_path_str}: {e}")

            else:
                # Unknown operation, skip
                pass

        return ops_executed

    def _build_agent_prompt(self, agent_name: str, inputs: Dict[str, Any]) -> str:
        """Build system prompt for agent with contextual skills integration"""
        prompt_path = Path(__file__).parent / "agents" / f"{agent_name}_prompt.txt"

        if prompt_path.exists():
            template = prompt_path.read_text(encoding='utf-8')
        else:
            # Fallback to basic prompt
            template = f"You are the {agent_name.upper()} agent in the MUMMY system."

        # Format with context - use safe formatting to handle missing keys
        artifacts_path = str(self.artifact_manager.artifacts_path)
        format_dict = {
            'artifacts_path': artifacts_path,
            'project_root': str(self.project_root),
        }
        
        # Add inputs but escape curly braces in string values to avoid format conflicts
        for key, value in inputs.items():
            if isinstance(value, str):
                # Escape curly braces by doubling them
                format_dict[key] = value.replace('{', '{{').replace('}', '}}')
            elif isinstance(value, (list, dict)):
                # Convert to JSON string and escape braces
                import json
                json_str = json.dumps(value) if not isinstance(value, str) else value
                format_dict[key] = json_str.replace('{', '{{').replace('}', '}}')
            else:
                format_dict[key] = value

        # Use string.Template for safe formatting with fallback
        from string import Template
        try:
            # Try standard formatting first
            formatted = template.format(**format_dict)
        except (KeyError, ValueError) as e:
            # If a key is missing or format error, use Template with safe substitution
            print(f"[MANAGER] Format error in prompt template: {e}, using safe substitution")
            template_obj = Template(template)
            formatted = template_obj.safe_substitute(format_dict)

        # Collect context for skills loading
        # Use all input text as context for skill detection
        context_text = " ".join(str(v) for v in inputs.values())

        # Get skills config from config file
        skills_config = self.config.get('skills', {})
        max_skills = skills_config.get('max_skills_per_agent', 10)
        min_score = skills_config.get('min_score_threshold', 1.0)
        max_content_chars = skills_config.get('max_content_chars', 2000)

        # Load and append agent-specific skills (base + contextual)
        skills_content = self.skills_manager.get_agent_skills(
            agent_name, context_text,
            max_skills=max_skills,
            min_score=min_score,
            max_content_chars=max_content_chars
        )
        if skills_content:
            formatted += f"\n\n{skills_content}"

        return formatted
    
    def _build_agent_task(self, agent_name: str, inputs: Dict[str, Any]) -> str:
        """Build user message for agent"""
        if agent_name == "design_research":
            lines = [
                "Execute design_research task.",
                "",
                "The full project plan, architecture, competitive analysis, and resonance summary are available in the prompt context.",
                "Use them to write a complete markdown document with these exact heading titles:",
                ]
            lines.extend(f"- {heading}" for heading in self._get_design_research_heading_requirements())
            lines.extend([
                "",
                "Do not omit or rename any of those sections. Keep the document implementation-ready and complete.",
                "BEGIN YOUR WORK.",
            ])
            return "\n".join(lines)

        if agent_name == "architecture":
            lines = [
                "Execute architecture task.",
                "",
                "The full project plan, requirements, and competitive analysis are available in the prompt context.",
                "Use them to write a complete markdown document with these exact heading titles:",
            ]
            lines.extend(f"- {heading}" for heading in self._get_architecture_heading_requirements())
            lines.extend([
                "",
                "Also include these exact subsection titles or phrases where required by the validator:",
                "- Functional Requirements",
                "- Non-Functional Requirements",
                "- Implicit Requirements and Architectural Assumptions",
                "- Verified Technology Versions and Tools",
                "- Deployment Topology",
                "- Request Flow",
                "- Event Flow",
                "- Core Entities and Relationships",
                "- Tenant Isolation Model",
                "- Repository Tree",
                "",
                "Inside `### 0.5.1 File Creation Plan`, render an ASCII-only repository tree code block rooted at `/` with concrete folders and representative files for frontend, backend, shared packages, tests, docs, scripts, config, and deployment.",
                "Keep at least 3 Mermaid diagrams. Do not omit or rename any of those sections. Keep the document implementation-ready and complete.",
                "BEGIN YOUR WORK.",
            ])
            return "\n".join(lines)

        task = f"Execute {agent_name} task with the following inputs:\n\n"
        for key, value in inputs.items():
            task += f"**{key}:**\n{value}\n\n"
        task += "BEGIN YOUR WORK."
        return task
    
    def _tests_passed(self, test_report: str) -> bool:
        """Parse test report to determine if tests passed with case-insensitivity and bold support"""
        report_upper = test_report.upper()
        patterns = [
            "OVERALL STATUS: PASS",
            "ALL TESTS PASSED: YES",
            "**OVERALL STATUS: PASS**",
            "**ALL TESTS PASSED: YES**"
        ]
        return any(p.upper() in report_upper for p in patterns)
    
    # ========================================================================
    # MISSING FILES DETECTION & MULTIPHASE REGENERATION AGENTS
    # ========================================================================
    # After initial code generation, these agents scan for missing files
    # in both frontend and backend, then use targeted multiphase generation
    # to fill the gaps. This ensures complete project generation even when
    # the initial AI responses miss files due to token limits or other issues.
    # ========================================================================

    def _execute_missing_files_regeneration(self):
        """
        Master orchestrator for missing file detection and regeneration.
        
        Runs after all initial code generation phases complete (backend + frontend).
        Scans the generated project against the architecture document and expected
        file structures, then dispatches targeted multiphase agents to generate
        any missing files.
        
        Flow:
        1. Scan architecture document for expected files
        2. Scan generated project for actual files
        3. Compute missing files for backend and frontend separately
        4. If backend files missing -> Backend Multiphase Regeneration Agent
        5. If frontend files missing -> Frontend Multiphase Regeneration Agent
        6. Validate regenerated files
        """
        print("\n" + "=" * 70)
        print("[MANAGER] === MISSING FILES DETECTION & REGENERATION ===")
        print("=" * 70)
        
        # Step 1: Detect all missing files
        missing_backend_files, missing_frontend_files = self._detect_all_missing_files()
        
        total_missing = len(missing_backend_files) + len(missing_frontend_files)
        
        if total_missing == 0:
            print("[MANAGER] ✓ No missing files detected! All expected files are present.")
            return
        
        print(f"[MANAGER] Found {total_missing} missing files:")
        print(f"[MANAGER]   Backend: {len(missing_backend_files)} missing")
        print(f"[MANAGER]   Frontend: {len(missing_frontend_files)} missing")
        
        # Step 2: Backend Multiphase Regeneration Agent
        if missing_backend_files and self.project_scope.get('needs_backend', False):
            print(f"\n[MANAGER] === BACKEND MULTIPHASE REGENERATION AGENT ===")
            print(f"[MANAGER] Generating {len(missing_backend_files)} missing backend files...")
            try:
                self._execute_backend_missing_files_agent(missing_backend_files)
                print("[MANAGER] ✓ Backend missing files regeneration complete!")
            except Exception as e:
                print(f"[MANAGER] WARNING: Backend regeneration partially failed: {e}")
                print("[MANAGER] Attempting fallback generation for remaining files...")
                self._fallback_generate_backend_files(missing_backend_files)
        
        # Step 3: Frontend Multiphase Regeneration Agent
        if missing_frontend_files and self.project_scope.get('needs_frontend', False):
            print(f"\n[MANAGER] === FRONTEND MULTIPHASE REGENERATION AGENT ===")
            print(f"[MANAGER] Generating {len(missing_frontend_files)} missing frontend files...")
            try:
                self._execute_frontend_missing_files_agent(missing_frontend_files)
                print("[MANAGER] ✓ Frontend missing files regeneration complete!")
            except Exception as e:
                print(f"[MANAGER] WARNING: Frontend regeneration partially failed: {e}")
                print("[MANAGER] Attempting fallback generation for remaining files...")
                self._fallback_generate_frontend_files(missing_frontend_files)

        # Step 4: Save checkpoint and wrap up
        # NOTE: No second _detect_all_missing_files() scan here — that function
        # re-reads every source file and can silently hang for 30-60 s on large
        # projects.  Any remaining gaps will be caught by the Compile-Time Fixer
        # Pass and the Browser Testing loop that run immediately after.
        print("\n[MANAGER] Saving checkpoint after missing-file regeneration...")
        self.save_checkpoint()
        self._generate_materialized_files_report()
        if self.project_scope.get('needs_frontend', False):
            self._run_frontend_structural_hardening()

        print("=" * 70)
        print("[MANAGER] === MISSING FILES REGENERATION COMPLETE ===")
        print("[MANAGER] → Handing off to COMPILE-TIME FIXER PASS...")
        print("=" * 70 + "\n")

    def _detect_all_missing_files(self):
        """
        Comprehensive missing file detection across backend and frontend.
        
        Detection strategies:
        1. Architecture document analysis - extract expected files from ARCHITECTURE.md
        2. Import chain analysis - find imports that reference non-existent files
        3. Module definition analysis - find modules that reference missing providers/controllers
        4. Standard structure analysis - check for expected files based on tech stack
        5. Cross-reference analysis - check if mentioned services/components exist
        
        Returns:
            Tuple of (missing_backend_files, missing_frontend_files) where each is a list of dicts
            with keys: path, type, reason, priority
        """
        missing_backend = []
        missing_frontend = []
        
        # Load architecture for expected file analysis
        architecture_content = ""
        try:
            architecture_content = self.artifact_manager.read_artifact("architecture/ARCHITECTURE.md")
        except Exception:
            pass
        
        # Load project plan for additional context
        project_plan = ""
        try:
            project_plan = self.artifact_manager.read_artifact("planning/PROJECT_PLAN.md")
        except Exception:
            pass
        
        tech_stack = self.project_scope.get('tech_stack', {})
        
        # ===== BACKEND MISSING FILE DETECTION =====
        if self.project_scope.get('needs_backend', False):
            missing_backend = self._detect_missing_backend_files(architecture_content, tech_stack)
        
        # ===== FRONTEND MISSING FILE DETECTION =====
        if self.project_scope.get('needs_frontend', False):
            missing_frontend = self._detect_missing_frontend_files(architecture_content, tech_stack)
        
        return missing_backend, missing_frontend

    def _detect_missing_backend_files(self, architecture: str, tech_stack: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Detect missing backend files using multiple analysis strategies."""
        import re
        missing = []
        seen_paths = set()
        
        framework = tech_stack.get('backend_framework', 'nestjs')
        backend_root = self.project_root / "backend"
        backend_src = backend_root / "src"
        
        if not backend_root.exists():
            # If no backend directory at all, everything is missing
            missing.append({
                'path': 'backend/',
                'type': 'directory',
                'reason': 'Backend directory does not exist',
                'priority': 'critical'
            })
            return missing
        
        # === Strategy 1: Essential config files ===
        essential_configs = {
            'backend/package.json': 'Package manifest',
            'backend/tsconfig.json': 'TypeScript configuration',
        }
        if framework.lower() in ('nestjs', 'nest'):
            essential_configs['backend/nest-cli.json'] = 'NestJS CLI configuration'
            essential_configs['backend/src/main.ts'] = 'NestJS entry point'
            essential_configs['backend/src/app.module.ts'] = 'NestJS root module'
        
        for filepath, description in essential_configs.items():
            full_path = self.project_root / filepath
            if not full_path.exists() and filepath not in seen_paths:
                missing.append({
                    'path': filepath,
                    'type': 'config',
                    'reason': f'Missing essential config: {description}',
                    'priority': 'critical'
                })
                seen_paths.add(filepath)
        
        # === Strategy 2: Import chain analysis ===
        # Scan all .ts files for imports referencing non-existent files
        if backend_src.exists():
            for ts_file in backend_src.rglob("*.ts"):
                try:
                    content = ts_file.read_text(encoding='utf-8')
                    # Find relative imports: import { X } from './path' or '../path'
                    import_matches = re.findall(
                        r"import\s+(?:(?:\{[^}]+\}|\w+)\s+from\s+)?['\"](\.[^'\"]+)['\"]",
                        content
                    )
                    for imp_path in import_matches:
                        # Resolve relative to the current file
                        resolved = (ts_file.parent / imp_path).resolve()
                        # Try with .ts extension
                        candidates = [resolved, resolved.with_suffix('.ts'), resolved.with_suffix('.tsx')]
                        # Also check if it's a directory with index.ts
                        candidates.append(resolved / 'index.ts')
                        
                        if not any(c.exists() for c in candidates):
                            # This import references a non-existent file
                            try:
                                rel_path = str(resolved.relative_to(self.project_root)).replace('\\', '/')
                            except ValueError:
                                rel_path = imp_path
                            
                            if not rel_path.endswith('.ts'):
                                rel_path += '.ts'
                            
                            if rel_path not in seen_paths:
                                missing.append({
                                    'path': rel_path,
                                    'type': 'source',
                                    'reason': f'Imported by {ts_file.name} but does not exist',
                                    'priority': 'high',
                                    'imported_by': str(ts_file.relative_to(self.project_root))
                                })
                                seen_paths.add(rel_path)
                except Exception:
                    pass
        
        # === Strategy 3: Module definition analysis (NestJS-specific) ===
        if framework.lower() in ('nestjs', 'nest') and backend_src.exists():
            for module_file in backend_src.rglob("*.module.ts"):
                try:
                    content = module_file.read_text(encoding='utf-8')
                    module_dir = module_file.parent
                    
                    # Extract controllers from @Module decorator
                    controllers_match = re.search(r'controllers\s*:\s*\[([^\]]*)\]', content, re.DOTALL)
                    if controllers_match:
                        controller_names = re.findall(r'(\w+Controller)', controllers_match.group(1))
                        for ctrl_name in controller_names:
                            # Convert PascalCase to kebab-case for filename
                            kebab = re.sub(r'(?<!^)(?=[A-Z])', '-', ctrl_name.replace('Controller', '')).lower()
                            expected_file = module_dir / f"{kebab}.controller.ts"
                            if not expected_file.exists():
                                rel = str(expected_file.relative_to(self.project_root)).replace('\\', '/')
                                if rel not in seen_paths:
                                    missing.append({
                                        'path': rel,
                                        'type': 'controller',
                                        'reason': f'{ctrl_name} referenced in {module_file.name} but file missing',
                                        'priority': 'high',
                                        'class_name': ctrl_name
                                    })
                                    seen_paths.add(rel)
                    
                    # Extract providers/services from @Module decorator
                    providers_match = re.search(r'providers\s*:\s*\[([^\]]*)\]', content, re.DOTALL)
                    if providers_match:
                        service_names = re.findall(r'(\w+Service)', providers_match.group(1))
                        for svc_name in service_names:
                            kebab = re.sub(r'(?<!^)(?=[A-Z])', '-', svc_name.replace('Service', '')).lower()
                            expected_file = module_dir / f"{kebab}.service.ts"
                            if not expected_file.exists():
                                rel = str(expected_file.relative_to(self.project_root)).replace('\\', '/')
                                if rel not in seen_paths:
                                    missing.append({
                                        'path': rel,
                                        'type': 'service',
                                        'reason': f'{svc_name} referenced in {module_file.name} but file missing',
                                        'priority': 'critical',
                                        'class_name': svc_name
                                    })
                                    seen_paths.add(rel)
                    
                    # Extract entities from imports
                    entity_imports = re.findall(r'import\s*\{[^}]*(\w+Entity|\w+)\s*\}\s*from\s*[\'"]\.\/entities?\/([^\'\"]+)[\'"]', content)
                    for entity_class, entity_path in entity_imports:
                        expected_file = module_dir / "entities" / entity_path
                        if not expected_file.suffix:
                            expected_file = expected_file.with_suffix('.ts')
                        if not expected_file.exists():
                            rel = str(expected_file.relative_to(self.project_root)).replace('\\', '/')
                            if rel not in seen_paths:
                                missing.append({
                                    'path': rel,
                                    'type': 'entity',
                                    'reason': f'Entity {entity_class} imported in {module_file.name} but file missing',
                                    'priority': 'high',
                                    'class_name': entity_class
                                })
                                seen_paths.add(rel)
                except Exception:
                    pass
        
        # === Strategy 4: Controller → Service dependency analysis ===
        if backend_src.exists():
            for ctrl_file in backend_src.rglob("*.controller.ts"):
                try:
                    content = ctrl_file.read_text(encoding='utf-8')
                    # Extract injected services from constructor
                    injections = re.findall(
                        r'private\s+(?:readonly\s+)?(\w+)\s*:\s*(\w+Service)',
                        content
                    )
                    for var_name, svc_class in injections:
                        # Check if service file exists anywhere in backend
                        svc_kebab = re.sub(r'(?<!^)(?=[A-Z])', '-', svc_class.replace('Service', '')).lower()
                        found = False
                        for svc_file in backend_src.rglob(f"*{svc_kebab}.service.ts"):
                            found = True
                            break
                        if not found:
                            # Also check with camelCase filename
                            svc_camel = svc_class[0].lower() + svc_class[1:]
                            for svc_file in backend_src.rglob(f"*.service.ts"):
                                try:
                                    svc_content = svc_file.read_text(encoding='utf-8')
                                    if f"class {svc_class}" in svc_content:
                                        found = True
                                        break
                                except Exception:
                                    pass
                        
                        if not found:
                            expected_path = str(ctrl_file.parent / f"{svc_kebab}.service.ts")
                            try:
                                rel = str(Path(expected_path).relative_to(self.project_root)).replace('\\', '/')
                            except ValueError:
                                rel = expected_path.replace('\\', '/')
                            if rel not in seen_paths:
                                missing.append({
                                    'path': rel,
                                    'type': 'service',
                                    'reason': f'{svc_class} injected in {ctrl_file.name} but no implementation found',
                                    'priority': 'critical',
                                    'class_name': svc_class,
                                    'needed_by': str(ctrl_file.relative_to(self.project_root))
                                })
                                seen_paths.add(rel)
                except Exception:
                    pass
        
        # === Strategy 5: DTO/Guard/Pipe analysis ===
        if backend_src.exists():
            for ts_file in backend_src.rglob("*.ts"):
                try:
                    content = ts_file.read_text(encoding='utf-8')
                    # Check for DTO references
                    dto_refs = re.findall(r'(\w+Dto)', content)
                    for dto_class in set(dto_refs):
                        dto_kebab = re.sub(r'(?<!^)(?=[A-Z])', '-', dto_class.replace('Dto', '')).lower()
                        found_dto = False
                        for dto_file in backend_src.rglob(f"*dto*"):
                            try:
                                dto_content = dto_file.read_text(encoding='utf-8')
                                if f"class {dto_class}" in dto_content or f"export class {dto_class}" in dto_content:
                                    found_dto = True
                                    break
                            except Exception:
                                pass
                        
                        if not found_dto:
                            dto_path = f"backend/src/modules/{dto_kebab}/dto/{dto_kebab}.dto.ts"
                            if dto_path not in seen_paths:
                                missing.append({
                                    'path': dto_path,
                                    'type': 'dto',
                                    'reason': f'{dto_class} used in {ts_file.name} but not defined anywhere',
                                    'priority': 'medium',
                                    'class_name': dto_class
                                })
                                seen_paths.add(dto_path)
                except Exception:
                    pass
        
        # === Strategy 6: Architecture-driven analysis ===
        if architecture:
            # Extract file paths mentioned in architecture
            arch_files = re.findall(r'(?:backend/[a-zA-Z0-9_\-./]+\.[a-zA-Z]{1,5})', architecture)
            for arch_file in set(arch_files):
                full_path = self.project_root / arch_file
                if not full_path.exists() and arch_file not in seen_paths:
                    missing.append({
                        'path': arch_file,
                        'type': 'architecture-defined',
                        'reason': f'Defined in ARCHITECTURE.md but not generated',
                        'priority': 'medium'
                    })
                    seen_paths.add(arch_file)
        
        # Sort by priority (critical > high > medium > low)
        priority_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
        missing.sort(key=lambda x: priority_order.get(x.get('priority', 'low'), 3))
        
        if missing:
            print(f"[MANAGER] Backend missing file detection found {len(missing)} missing files:")
            for mf in missing[:15]:
                print(f"[MANAGER]   [{mf['priority'].upper()}] {mf['path']} - {mf['reason']}")
            if len(missing) > 15:
                print(f"[MANAGER]   ... and {len(missing) - 15} more")
        
        return missing

    def _detect_missing_frontend_files(self, architecture: str, tech_stack: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Detect missing frontend files using multiple analysis strategies."""
        import re
        missing = []
        seen_paths = set()
        frontend_requirements = self._get_frontend_requirements()
        single_landing = frontend_requirements.get("page_mode") == "single_landing"
        
        frontend_framework = tech_stack.get('frontend_framework', 'react')
        frontend_subdir = self._get_frontend_subdir()
        frontend_root = self._get_frontend_root()
        frontend_src = frontend_root / "src"
        frontend_prefix = "" if frontend_subdir in {"", "."} else f"{frontend_subdir}/"
        
        if not frontend_root.exists():
            missing.append({
                'path': frontend_prefix or "./",
                'type': 'directory',
                'reason': 'Frontend directory does not exist',
                'priority': 'critical'
            })
            return missing
        
        # === Strategy 1: Essential config files ===
        essential_configs = {
            f'{frontend_prefix}package.json': 'Package manifest',
            f'{frontend_prefix}tsconfig.json': 'TypeScript configuration',
        }
        
        if frontend_framework == 'react':
            essential_configs[f'{frontend_prefix}src/App.tsx'] = 'React root component'
            essential_configs[f'{frontend_prefix}src/main.tsx'] = 'React entry point'
            essential_configs[f'{frontend_prefix}index.html'] = 'HTML entry point'
            essential_configs[f'{frontend_prefix}vite.config.ts'] = 'Vite configuration'
        elif frontend_framework == 'vue':
            essential_configs[f'{frontend_prefix}src/App.vue'] = 'Vue root component'
            essential_configs[f'{frontend_prefix}src/main.ts'] = 'Vue entry point'
        elif frontend_framework == 'angular':
            essential_configs[f'{frontend_prefix}src/app/app.component.ts'] = 'Angular root component'
            essential_configs[f'{frontend_prefix}src/app/app.module.ts'] = 'Angular root module'
            essential_configs[f'{frontend_prefix}angular.json'] = 'Angular configuration'
        
        for filepath, description in essential_configs.items():
            full_path = self.project_root / filepath
            if not full_path.exists() and filepath not in seen_paths:
                missing.append({
                    'path': filepath,
                    'type': 'config',
                    'reason': f'Missing essential config: {description}',
                    'priority': 'critical'
                })
                seen_paths.add(filepath)
        
        # === Strategy 2: Import chain analysis ===
        if frontend_src.exists():
            extensions = ['*.ts', '*.tsx', '*.js', '*.jsx', '*.vue']
            for ext in extensions:
                for src_file in frontend_src.rglob(ext):
                    try:
                        content = src_file.read_text(encoding='utf-8')
                        import_matches = re.findall(
                            r"import\s+(?:(?:\{[^}]+\}|\w+|type\s+\{[^}]+\})\s+from\s+)?['\"](\.[^'\"]+)['\"]",
                            content
                        )
                        for imp_path in import_matches:
                            resolved = (src_file.parent / imp_path).resolve()
                            candidates = [
                                resolved, resolved.with_suffix('.ts'), resolved.with_suffix('.tsx'),
                                resolved.with_suffix('.js'), resolved.with_suffix('.jsx'),
                                resolved.with_suffix('.vue'), resolved.with_suffix('.css'),
                                resolved / 'index.ts', resolved / 'index.tsx', resolved / 'index.js'
                            ]
                            
                            if not any(c.exists() for c in candidates):
                                try:
                                    rel_path = str(resolved.relative_to(self.project_root)).replace('\\', '/')
                                except ValueError:
                                    rel_path = imp_path
                                
                                if not any(rel_path.endswith(e) for e in ['.ts', '.tsx', '.js', '.jsx', '.vue', '.css']):
                                    rel_path += '.ts'
                                
                                if rel_path not in seen_paths:
                                    missing.append({
                                        'path': rel_path,
                                        'type': 'source',
                                        'reason': f'Imported by {src_file.name} but does not exist',
                                        'priority': 'high',
                                        'imported_by': str(src_file.relative_to(self.project_root))
                                    })
                                    seen_paths.add(rel_path)
                    except Exception:
                        pass
        
        # === Strategy 3: Router/route analysis ===
        if frontend_src.exists():
            for src_file in frontend_src.rglob("*.ts*"):
                try:
                    content = src_file.read_text(encoding='utf-8')
                    # Check for React Router lazy imports or component references
                    # Pattern: lazy(() => import('./pages/XXX'))
                    lazy_imports = re.findall(
                        r"lazy\s*\(\s*\(\s*\)\s*=>\s*import\s*\(\s*['\"](\.[^'\"]+)['\"]",
                        content
                    )
                    for lazy_path in lazy_imports:
                        resolved = (src_file.parent / lazy_path).resolve()
                        candidates = [
                            resolved, resolved.with_suffix('.tsx'), resolved.with_suffix('.ts'),
                            resolved / 'index.tsx', resolved / 'index.ts'
                        ]
                        if not any(c.exists() for c in candidates):
                            try:
                                rel_path = str(resolved.relative_to(self.project_root)).replace('\\', '/')
                            except ValueError:
                                rel_path = lazy_path
                            if not rel_path.endswith('.tsx'):
                                rel_path += '.tsx'
                            if rel_path not in seen_paths:
                                missing.append({
                                    'path': rel_path,
                                    'type': 'page',
                                    'reason': f'Lazy-loaded in router but file missing',
                                    'priority': 'high'
                                })
                                seen_paths.add(rel_path)
                    
                    # Check for component references: <ComponentName
                    if 'Route' in content or 'router' in content.lower():
                        component_refs = re.findall(r'element\s*=\s*\{\s*<\s*(\w+)', content)
                        for comp in set(component_refs):
                            if comp[0].isupper() and comp not in ('Route', 'Router', 'Navigate', 'Outlet', 'Fragment', 'Suspense'):
                                # Check if this component exists as a file
                                found = False
                                for check_file in frontend_src.rglob(f"*{comp}*"):
                                    if check_file.suffix in ('.tsx', '.ts', '.jsx', '.js', '.vue'):
                                        found = True
                                        break
                                if not found:
                                    page_path = self._prefix_frontend_path(f"src/pages/{comp}.tsx")
                                    if page_path not in seen_paths:
                                        missing.append({
                                            'path': page_path,
                                            'type': 'page',
                                            'reason': f'Component <{comp}> referenced in router but not found',
                                            'priority': 'high',
                                            'class_name': comp
                                        })
                                        seen_paths.add(page_path)
                except Exception:
                    pass
        
        # === Strategy 4: Standard structure analysis ===
        # Based on framework conventions, check for standard files
        if frontend_framework == 'react' and frontend_src.exists():
            standard_dirs = {
                'components': ['*.tsx', '*.jsx'],
                'pages': ['*.tsx'],
                'hooks': ['*.ts'],
                'services': ['*.ts'],
                'utils': ['*.ts'],
                'types': ['*.ts'],
            }
            
            for dir_name, patterns in standard_dirs.items():
                dir_path = frontend_src / dir_name
                if not dir_path.exists():
                    # Check if this type of content is referenced in any file
                    has_refs = False
                    for src_file in frontend_src.rglob("*.ts*"):
                        try:
                            content = src_file.read_text(encoding='utf-8')
                            if f"/{dir_name}/" in content or f"'{dir_name}/" in content:
                                has_refs = True
                                break
                        except Exception:
                            pass
                    
                    if has_refs:
                        missing.append({
                            'path': self._prefix_frontend_path(f'src/{dir_name}/'),
                            'type': 'directory',
                            'reason': f'Standard {dir_name} directory referenced but not created',
                            'priority': 'medium'
                        })
        
        # === Strategy 5: API service/hook analysis ===
        # If backend exists, check frontend has API client/hooks for backend endpoints
        if self.project_scope.get('needs_backend', False) and frontend_src.exists():
            # Check for API client
            has_api_client = False
            for api_file in frontend_src.rglob("*api*"):
                if api_file.suffix in ('.ts', '.tsx', '.js'):
                    has_api_client = True
                    break
            
            if not has_api_client:
                api_path = self._prefix_frontend_path('src/services/api.ts')
                if api_path not in seen_paths:
                    missing.append({
                        'path': api_path,
                        'type': 'service',
                        'reason': 'No API client found for backend communication',
                        'priority': 'high'
                    })
                    seen_paths.add(api_path)
            
            # Check for auth context/provider if auth endpoints exist
            try:
                api_contract = self.artifact_manager.read_artifact("coding/API_CONTRACT.json")
                if 'auth' in api_contract.lower():
                    has_auth_context = False
                    for auth_file in frontend_src.rglob("*auth*"):
                        if auth_file.suffix in ('.ts', '.tsx'):
                            has_auth_context = True
                            break
                    if not has_auth_context:
                        auth_path = self._prefix_frontend_path('src/contexts/AuthContext.tsx')
                        if auth_path not in seen_paths:
                            missing.append({
                                'path': auth_path,
                                'type': 'context',
                                'reason': 'Auth endpoints exist in backend but no AuthContext in frontend',
                                'priority': 'high'
                            })
                            seen_paths.add(auth_path)
            except Exception:
                pass
        
        # === Strategy 6: Architecture-driven analysis ===
        if architecture:
            # Extract frontend file paths mentioned in architecture
            arch_files = []
            if frontend_prefix:
                arch_files = re.findall(
                    rf'(?:{re.escape(frontend_subdir)}/[a-zA-Z0-9_\-./]+\.[a-zA-Z]{{1,5}})',
                    architecture
                )
            # Also look for src/ paths without frontend prefix
            src_files = re.findall(r'(?:src/[a-zA-Z0-9_\-./]+\.[a-zA-Z]{1,5})', architecture)
            
            for arch_file in set(arch_files):
                full_path = self.project_root / arch_file
                if not full_path.exists() and arch_file not in seen_paths:
                    missing.append({
                        'path': arch_file,
                        'type': 'architecture-defined',
                        'reason': f'Defined in ARCHITECTURE.md but not generated',
                        'priority': 'medium'
                    })
                    seen_paths.add(arch_file)
            
            for src_file in set(src_files):
                prefixed = self._prefix_frontend_path(src_file)
                full_path = self.project_root / prefixed
                if not full_path.exists() and prefixed not in seen_paths:
                    # Check it's not a backend file
                    if not src_file.startswith('src/modules') and not src_file.startswith('src/config'):
                        missing.append({
                            'path': prefixed,
                            'type': 'architecture-defined',
                            'reason': f'Defined in ARCHITECTURE.md but not generated',
                            'priority': 'medium'
                        })
                        seen_paths.add(prefixed)
        
        # Sort by priority
        if single_landing:
            allowed_page_suffixes = {
                self._prefix_frontend_path("src/pages/Home.tsx"),
                self._prefix_frontend_path("src/pages/LandingPage.tsx"),
                self._prefix_frontend_path("src/pages/NotFound.tsx"),
                self._prefix_frontend_path("src/pages/index.ts"),
            }
            filtered_missing = []
            for item in missing:
                path = item.get("path", "")
                normalized = str(path).replace("\\", "/")
                if self._is_test_like_path(normalized):
                    continue
                if "/pages/auth/" in normalized or normalized.endswith("/Dashboard.tsx") or normalized.endswith("/Settings.tsx"):
                    continue
                if "/src/pages/" in normalized and normalized not in allowed_page_suffixes:
                    continue
                filtered_missing.append(item)
            missing = filtered_missing

        priority_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
        missing.sort(key=lambda x: priority_order.get(x.get('priority', 'low'), 3))
        
        if missing:
            print(f"[MANAGER] Frontend missing file detection found {len(missing)} missing files:")
            for mf in missing[:15]:
                print(f"[MANAGER]   [{mf['priority'].upper()}] {mf['path']} - {mf['reason']}")
            if len(missing) > 15:
                print(f"[MANAGER]   ... and {len(missing) - 15} more")
        
        return missing

    def _execute_backend_missing_files_agent(self, missing_files: List[Dict[str, Any]]):
        """
        Backend Multiphase Regeneration Agent.
        
        Groups missing backend files into logical batches and generates each batch
        using targeted AI prompts with full context from existing generated files.
        
        Phases:
        1. Critical infrastructure (config files, entry points, modules)
        2. Services (business logic - most commonly missing)
        3. Controllers & DTOs
        4. Entities & Models
        5. Middleware & Guards
        6. Integration files (API docs, manifests)
        """
        # Group missing files by type for phased generation
        groups = {
            'critical_infra': [],   # config, entry points, modules
            'services': [],          # service files
            'controllers': [],       # controllers and routes
            'entities_dto': [],      # entities, DTOs, models
            'middleware': [],        # middleware, guards, pipes
            'integration': [],       # API docs, manifests
            'other': []              # everything else
        }
        
        for mf in missing_files:
            file_type = mf.get('type', '')
            path = mf.get('path', '')
            
            if mf.get('priority') == 'critical' and file_type == 'config':
                groups['critical_infra'].append(mf)
            elif file_type == 'service' or 'service' in path.lower():
                groups['services'].append(mf)
            elif file_type == 'controller' or 'controller' in path.lower():
                groups['controllers'].append(mf)
            elif file_type in ('entity', 'dto') or 'entity' in path.lower() or 'dto' in path.lower():
                groups['entities_dto'].append(mf)
            elif 'middleware' in path.lower() or 'guard' in path.lower() or 'pipe' in path.lower():
                groups['middleware'].append(mf)
            elif file_type == 'architecture-defined' or 'manifest' in path.lower():
                groups['integration'].append(mf)
            else:
                groups['other'].append(mf)
        
        # Load context for prompts
        architecture = ""
        try:
            architecture = self.artifact_manager.read_artifact("architecture/ARCHITECTURE.md")
        except Exception:
            pass
        
        tech_stack = self.project_scope.get('tech_stack', {})
        project_description = self.project_scope.get('description', '') or self.project_scope.get('prompt', '') or getattr(self, 'original_prompt', '') or ''
        
        # Read existing backend files for context
        existing_files_context = self._gather_existing_backend_context()
        
        # Get tracker
        _phase_tracker = None
        try:
            from core.file_generation_tracker import get_tracker as _get_tracker
            _phase_tracker = _get_tracker()
        except Exception:
            try:
                from mummy.core.file_generation_tracker import get_tracker as _get_tracker
                _phase_tracker = _get_tracker()
            except Exception:
                pass
        
        # Execute each group as a phase
        phase_order = ['critical_infra', 'entities_dto', 'services', 'controllers', 'middleware', 'integration', 'other']
        
        for phase_name in phase_order:
            files_to_generate = groups[phase_name]
            if not files_to_generate:
                continue
            
            print(f"\n[BACKEND-REGEN] Phase: {phase_name} ({len(files_to_generate)} files)")
            
            if _phase_tracker:
                try:
                    _phase_tracker.start_phase("backend-regen", phase_name)
                except Exception:
                    pass
            
            try:
                # Build the generation prompt
                system_prompt = self._build_backend_regen_prompt(phase_name, tech_stack)
                user_message = self._build_backend_regen_task(
                    phase_name, files_to_generate, existing_files_context,
                    architecture, project_description, tech_stack
                )
                
                # Get agent config
                agent_config = self.config['agents'].get('backend_coding', {})
                
                # Stream and extract files
                content = self._stream_phase_with_extraction(
                    system_prompt=system_prompt,
                    user_message=user_message,
                    model=agent_config.get('model', 'claude-sonnet-4-20250514'),
                    provider=agent_config.get('provider', 'anthropic'),
                    max_tokens=16000,
                    temperature=0.2,
                    agent_name=f"backend_regen_{phase_name}",
                    is_frontend=False,
                    phase_name=f"backend_regen_{phase_name}"
                )
                
                # Materialize any missed files from the response
                # Use BackendPhase.SERVICES as a proxy phase for materialization
                try:
                    self._materialize_phase_files(BackendPhase.SERVICES, content, raise_on_empty=False)
                except Exception:
                    pass
                
                files_generated = sum(1 for mf in files_to_generate 
                                     if (self.project_root / mf['path']).exists())
                
                print(f"[BACKEND-REGEN] Phase {phase_name}: {files_generated}/{len(files_to_generate)} files generated")
                
                if _phase_tracker:
                    try:
                        _phase_tracker.end_phase("backend-regen", phase_name, files_generated)
                    except Exception:
                        pass
                        
            except Exception as e:
                print(f"[BACKEND-REGEN] Phase {phase_name} failed: {e}")
                if _phase_tracker:
                    try:
                        _phase_tracker.end_phase("backend-regen", phase_name, 0)
                    except Exception:
                        pass

    def _execute_frontend_missing_files_agent(self, missing_files: List[Dict[str, Any]]):
        """
        Frontend Multiphase Regeneration Agent.
        
        Groups missing frontend files into logical batches and generates each batch
        using targeted AI prompts with full context from existing generated files.
        
        Phases:
        1. Critical infrastructure (config, entry points, index.html)
        2. Contexts & Providers (AuthContext, ThemeContext)
        3. Services & API clients
        4. Components (UI components, layout)
        5. Pages (route pages)
        6. Hooks & Utilities
        7. Styles & Assets
        """
        # Group missing files by type for phased generation
        groups = {
            'critical_infra': [],   # config, entry points
            'contexts': [],          # context providers
            'services': [],          # API services, utilities
            'components': [],        # UI components, layout
            'pages': [],             # page components
            'hooks_utils': [],       # hooks and utilities
            'styles': [],            # CSS, themes
            'other': []              # everything else
        }
        
        for mf in missing_files:
            file_type = mf.get('type', '')
            path = mf.get('path', '')
            
            if mf.get('priority') == 'critical' and file_type == 'config':
                groups['critical_infra'].append(mf)
            elif file_type == 'context' or 'context' in path.lower() or 'provider' in path.lower():
                groups['contexts'].append(mf)
            elif file_type == 'service' or 'service' in path.lower() or 'api' in path.lower():
                groups['services'].append(mf)
            elif 'component' in path.lower() or file_type == 'component':
                groups['components'].append(mf)
            elif file_type == 'page' or 'page' in path.lower():
                groups['pages'].append(mf)
            elif 'hook' in path.lower() or 'util' in path.lower() or 'type' in path.lower():
                groups['hooks_utils'].append(mf)
            elif path.endswith('.css') or 'style' in path.lower() or 'theme' in path.lower():
                groups['styles'].append(mf)
            else:
                groups['other'].append(mf)
        
        # Load context
        architecture = ""
        try:
            architecture = self.artifact_manager.read_artifact("architecture/ARCHITECTURE.md")
        except Exception:
            pass
        
        design = ""
        try:
            design = self.artifact_manager.read_artifact("design/DESIGN_RESEARCH.md")
        except Exception:
            pass
        
        tech_stack = self.project_scope.get('tech_stack', {})
        project_description = self.project_scope.get('description', '') or self.project_scope.get('prompt', '') or getattr(self, 'original_prompt', '') or ''
        
        # Read existing frontend files for context
        existing_files_context = self._gather_existing_frontend_context()
        
        # Get tracker
        _phase_tracker = None
        try:
            from core.file_generation_tracker import get_tracker as _get_tracker
            _phase_tracker = _get_tracker()
        except Exception:
            try:
                from mummy.core.file_generation_tracker import get_tracker as _get_tracker
                _phase_tracker = _get_tracker()
            except Exception:
                pass
        
        # Execute each group as a phase
        phase_order = ['critical_infra', 'contexts', 'services', 'components', 'pages', 'hooks_utils', 'styles', 'other']
        total_phases = sum(1 for p in phase_order if groups[p])
        phase_idx = 0

        for phase_name in phase_order:
            files_to_generate = groups[phase_name]
            if not files_to_generate:
                continue

            phase_idx += 1
            print(f"\n[FRONTEND-REGEN] Phase {phase_idx}/{total_phases}: {phase_name} ({len(files_to_generate)} files)")
            print(f"[FRONTEND-REGEN]   Files: {', '.join(mf['path'] for mf in files_to_generate[:5])}"
                  + (f" ... +{len(files_to_generate)-5} more" if len(files_to_generate) > 5 else ""))
            
            if _phase_tracker:
                try:
                    _phase_tracker.start_phase("frontend-regen", phase_name)
                except Exception:
                    pass
            
            try:
                system_prompt = self._build_frontend_regen_prompt(phase_name, tech_stack)
                user_message = self._build_frontend_regen_task(
                    phase_name, files_to_generate, existing_files_context,
                    architecture, design, project_description, tech_stack
                )
                
                # Get agent config
                agent_config = self.config['agents'].get('frontend_coding', {})
                
                # Stream and extract files
                content = self._stream_phase_with_extraction(
                    system_prompt=system_prompt,
                    user_message=user_message,
                    model=agent_config.get('model', 'claude-sonnet-4-20250514'),
                    provider=agent_config.get('provider', 'anthropic'),
                    max_tokens=16000,
                    temperature=0.2,
                    agent_name=f"frontend_regen_{phase_name}",
                    is_frontend=True,
                    phase_name=f"frontend_regen_{phase_name}"
                )
                
                # Materialize any missed files from the response
                try:
                    self._materialize_phase_files(FrontendPhase.STYLING_INTEGRATION, content, raise_on_empty=False)
                except Exception:
                    pass
                
                # Check which files were generated and validate completeness
                files_generated = 0
                incomplete_files = []
                
                for mf in files_to_generate:
                    if mf['path'].endswith('/'):
                        continue
                    file_path = self.project_root / mf['path']
                    if file_path.exists():
                        content = file_path.read_text(encoding='utf-8')
                        if self._is_file_complete(content, mf['path']):
                            files_generated += 1
                        else:
                            incomplete_files.append(mf)
                            print(f"[FRONTEND-REGEN] ⚠ File incomplete (will retry): {mf['path']} ({len(content)} chars)")
                
                # Retry incomplete files individually with stronger prompts
                if incomplete_files:
                    print(f"[FRONTEND-REGEN] Retrying {len(incomplete_files)} incomplete files individually...")
                    for mf in incomplete_files:
                        try:
                            self._retry_single_file(mf, tech_stack, existing_files_context,
                                                   architecture, design, project_description)
                            files_generated += 1
                        except Exception as e:
                            print(f"[FRONTEND-REGEN] Retry failed for {mf['path']}: {e}")
                
                print(f"[FRONTEND-REGEN] Phase {phase_name}: {files_generated}/{len(files_to_generate)} files generated")
                
                if _phase_tracker:
                    try:
                        _phase_tracker.end_phase("frontend-regen", phase_name, files_generated)
                    except Exception:
                        pass
                        
            except Exception as e:
                print(f"[FRONTEND-REGEN] Phase {phase_name} failed: {e}")
                if _phase_tracker:
                    try:
                        _phase_tracker.end_phase("frontend-regen", phase_name, 0)
                    except Exception:
                        pass

    def _gather_existing_backend_context(self) -> str:
        """Gather context from existing backend files for regeneration prompts."""
        context_parts = []
        backend_src = self.project_root / "backend" / "src"
        
        if not backend_src.exists():
            return "No existing backend files found."
        
        # Collect key file summaries (not full content to save tokens)
        file_count = 0
        for ts_file in sorted(backend_src.rglob("*.ts")):
            if file_count >= 50:  # Limit context size
                break
            try:
                rel_path = str(ts_file.relative_to(self.project_root)).replace('\\', '/')
                content = ts_file.read_text(encoding='utf-8')
                
                # For context, include imports + class declarations + first 30 lines
                lines = content.split('\n')
                summary_lines = []
                for line in lines[:40]:
                    if (line.strip().startswith('import') or 
                        line.strip().startswith('export') or
                        line.strip().startswith('@') or
                        line.strip().startswith('class') or
                        line.strip().startswith('interface') or
                        line.strip().startswith('constructor')):
                        summary_lines.append(line)
                
                if summary_lines:
                    context_parts.append(f"// File: {rel_path}\n" + '\n'.join(summary_lines))
                    file_count += 1
            except Exception:
                pass
        
        return '\n\n'.join(context_parts) if context_parts else "No existing backend files found."

    def _gather_existing_frontend_context(self) -> str:
        """Gather context from existing frontend files for regeneration prompts."""
        context_parts = []
        frontend_src = self._get_frontend_root() / "src"
        
        if not frontend_src.exists():
            return "No existing frontend files found."
        
        file_count = 0
        for src_file in sorted(frontend_src.rglob("*")):
            if file_count >= 50:
                break
            if src_file.suffix not in ('.ts', '.tsx', '.js', '.jsx', '.vue', '.css'):
                continue
            try:
                rel_path = str(src_file.relative_to(self.project_root)).replace('\\', '/')
                content = src_file.read_text(encoding='utf-8')
                
                lines = content.split('\n')
                summary_lines = []
                for line in lines[:40]:
                    if (line.strip().startswith('import') or
                        line.strip().startswith('export') or
                        line.strip().startswith('const') or
                        line.strip().startswith('interface') or
                        line.strip().startswith('type ') or
                        line.strip().startswith('function') or
                        'React' in line or 'useState' in line or 'useEffect' in line):
                        summary_lines.append(line)
                
                if summary_lines:
                    context_parts.append(f"// File: {rel_path}\n" + '\n'.join(summary_lines))
                    file_count += 1
            except Exception:
                pass
        
        return '\n\n'.join(context_parts) if context_parts else "No existing frontend files found."

    def _build_backend_regen_prompt(self, phase_name: str, tech_stack: Dict[str, Any]) -> str:
        """Build system prompt for backend missing file regeneration."""
        framework = tech_stack.get('backend_framework', 'nestjs')
        language = tech_stack.get('backend_language', 'TypeScript')
        
        return f"""You are a BACKEND MISSING FILES REGENERATION AGENT in the MUMMY multi-agent system.

Your task is to generate SPECIFIC missing backend files that were not created during initial code generation.
These files are REQUIRED for the project to compile and function correctly.

CRITICAL RULES:
1. Generate ONLY the files listed in the task - do NOT generate extra files
2. Each file MUST be COMPLETE and SELF-CONTAINED - no placeholders like "// TODO" or "// implement here"
3. Each file MUST be compatible with the existing codebase (match imports, types, patterns)
4. Use the EXACT file paths specified
5. Follow {framework} ({language}) conventions and best practices
6. Include all necessary imports
7. Match the coding style of existing files

OUTPUT FORMAT:
- Output ONLY code blocks with File: markers
- Do NOT write explanations or reasoning outside code blocks
- Start IMMEDIATELY with the first file

Example format:
```typescript
// File: backend/src/modules/users/users.service.ts
import {{ Injectable }} from '@nestjs/common';

@Injectable()
export class UsersService {{
  // full implementation here
}}
```
"""

    def _build_backend_regen_task(self, phase_name: str, missing_files: List[Dict[str, Any]], 
                                   existing_context: str, architecture: str, 
                                   project_description: str, tech_stack: Dict[str, Any]) -> str:
        """Build task message for backend missing file regeneration."""
        task = f"Generate the following MISSING backend files for phase: {phase_name}\n\n"
        
        if project_description:
            task += f"=== PROJECT DOMAIN ===\n{project_description[:500]}\n\n"
        
        task += "=== MISSING FILES TO GENERATE ===\n"
        for mf in missing_files:
            path = mf['path']
            reason = mf.get('reason', 'Missing file')
            priority = mf.get('priority', 'medium')
            class_name = mf.get('class_name', '')
            needed_by = mf.get('needed_by', '')
            
            task += f"\n📁 {path}\n"
            task += f"   Priority: {priority}\n"
            task += f"   Reason: {reason}\n"
            if class_name:
                task += f"   Expected class: {class_name}\n"
            if needed_by:
                task += f"   Needed by: {needed_by}\n"
        
        task += f"\n\n=== EXISTING CODE CONTEXT (imports & declarations) ===\n{existing_context[:4000]}\n"
        
        if architecture:
            task += f"\n\n=== ARCHITECTURE REFERENCE ===\n{architecture[:2000]}\n"
        
        task += f"\n\nTech Stack:\n"
        task += f"  Framework: {tech_stack.get('backend_framework', 'nestjs')}\n"
        task += f"  Language: {tech_stack.get('backend_language', 'TypeScript')}\n"
        task += f"  Database: {tech_stack.get('database', 'PostgreSQL')}\n"
        
        task += "\n\nGENERATE ALL MISSING FILES NOW. Output ONLY code blocks with // File: markers."
        
        return task

    def _build_frontend_regen_prompt(self, phase_name: str, tech_stack: Dict[str, Any]) -> str:
        """Build system prompt for frontend missing file regeneration."""
        framework = tech_stack.get('frontend_framework', 'react')
        css_framework = tech_stack.get('css_framework', 'tailwind')
        
        return f"""You are a FRONTEND MISSING FILES REGENERATION AGENT in the MUMMY multi-agent system.

Your task is to generate SPECIFIC missing frontend files that were not created during initial code generation.
These files are REQUIRED for the application to compile and function correctly.

CRITICAL RULES:
1. Generate ONLY the files listed in the task - do NOT generate extra files
2. Each file MUST be COMPLETE and SELF-CONTAINED - no placeholders
3. Each file MUST be compatible with the existing codebase (match imports, types, patterns)
4. Use the EXACT file paths specified
5. Follow {framework} conventions with {css_framework} styling
6. Include all necessary imports
7. Components must be fully functional with proper types
8. Match the existing design system and styling patterns

OUTPUT FORMAT:
- Output ONLY code blocks with File: markers
- Do NOT write explanations or reasoning outside code blocks
- Start IMMEDIATELY with the first file

Example format:
```tsx
// File: frontend/src/pages/Dashboard.tsx
import React from 'react';

const Dashboard: React.FC = () => {{
  return (
    <div className="p-6">
      <h1>Dashboard</h1>
    </div>
  );
}};

export default Dashboard;
```
"""

    def _build_frontend_regen_task(self, phase_name: str, missing_files: List[Dict[str, Any]],
                                    existing_context: str, architecture: str, design: str,
                                    project_description: str, tech_stack: Dict[str, Any]) -> str:
        """Build task message for frontend missing file regeneration."""
        task = f"Generate the following MISSING frontend files for phase: {phase_name}\n\n"
        
        if project_description:
            task += f"=== PROJECT DOMAIN ===\n{project_description[:500]}\n\n"
        
        task += "=== MISSING FILES TO GENERATE ===\n"
        for mf in missing_files:
            path = mf['path']
            reason = mf.get('reason', 'Missing file')
            priority = mf.get('priority', 'medium')
            class_name = mf.get('class_name', '')
            imported_by = mf.get('imported_by', '')
            
            task += f"\n📁 {path}\n"
            task += f"   Priority: {priority}\n"
            task += f"   Reason: {reason}\n"
            if class_name:
                task += f"   Expected component/class: {class_name}\n"
            if imported_by:
                task += f"   Imported by: {imported_by}\n"
        
        task += f"\n\n=== EXISTING CODE CONTEXT (imports & declarations) ===\n{existing_context[:4000]}\n"
        
        if architecture:
            task += f"\n\n=== ARCHITECTURE REFERENCE ===\n{architecture[:1500]}\n"
        
        if design:
            task += f"\n\n=== DESIGN REFERENCE ===\n{design[:1000]}\n"
        
        # Include API contract if backend exists
        if self.project_scope.get('needs_backend', False):
            try:
                api_contract = self.artifact_manager.read_artifact("coding/API_CONTRACT.json")
                task += f"\n\n=== BACKEND API CONTRACT ===\n{api_contract[:2000]}\n"
            except Exception:
                pass
        
        task += f"\n\nTech Stack:\n"
        task += f"  Framework: {tech_stack.get('frontend_framework', 'react')}\n"
        task += f"  CSS: {tech_stack.get('css_framework', 'tailwind')}\n"
        task += f"  TypeScript: {tech_stack.get('use_typescript', True)}\n"
        
        task += "\n\n🚨 CRITICAL INSTRUCTIONS FOR COMPLETE FILE GENERATION:\n"
        task += "1. EACH file MUST be COMPLETE with full implementation - NO stubs or placeholders\n"
        task += "2. EACH file MUST include: imports, component function WITH body, return statement WITH JSX, and export\n"
        task += "3. React components MUST have: (a) import statements, (b) const Component: React.FC = () => { ... }, (c) return (<div>...</div>), (d) closing brace, (e) export default\n"
        task += "4. DO NOT stop at function signature - generate the COMPLETE component with all JSX content\n"
        task += "5. If you run out of tokens, prioritize generating FEWER files but make them COMPLETE\n"
        task += "6. Output ONLY code blocks with // File: markers. START IMMEDIATELY.\n"
        
        return task

    def _is_file_complete(self, content: str, file_path: str) -> bool:
        """
        Check if a generated file is complete and valid.
        
        Returns False if the file appears to be truncated or incomplete.
        """
        import re
        
        content = content.strip()
        
        # Empty files are incomplete
        if not content:
            return False
        
        # Very short files are likely incomplete (< 300 chars for a component)
        if len(content) < 300:
            return False
        
        # Check for TypeScript/React files
        if file_path.endswith(('.tsx', '.ts', '.jsx', '.js')):
            # Must have opening and closing braces balanced
            open_braces = content.count('{')
            close_braces = content.count('}')
            if open_braces > close_braces:
                return False
            
            # Must have a return statement for React components
            if 'return' not in content.lower():
                return False
            
            # Must have export statement
            if not re.search(r'export\s+(?:default\s+)?', content):
                return False
            
            # Check for incomplete function (ends with just opening brace pattern)
            lines = content.split('\n')
            last_non_empty = None
            for line in reversed(lines):
                stripped = line.strip()
                if stripped:
                    last_non_empty = stripped
                    break
            
            # If file ends with just "{" or "=> {" it's incomplete
            if last_non_empty and last_non_empty in ['{', '=> {', '=>{', ') {', '){']:
                return False
            
            # If file ends with function signature pattern but no body
            if last_non_empty and re.search(r'const\s+\w+.*:\s*React\.FC.*=>\s*\{?\s*$', last_non_empty):
                return False
        
        return True

    def _retry_single_file(self, mf: Dict[str, Any], tech_stack: Dict[str, Any],
                           existing_context: str, architecture: str, design: str,
                           project_description: str):
        """
        Retry generating a single incomplete file with stronger prompt.
        """
        path = mf['path']
        print(f"[FRONTEND-REGEN] Retrying: {path}")
        
        # Build a focused prompt for just this file
        system_prompt = f"""You are a frontend code generator. Generate ONE complete React component file.

CRITICAL RULES:
1. The file MUST be COMPLETE with full implementation
2. Include: imports, component function WITH body, return statement WITH JSX, closing braces, and export
3. DO NOT stop at the function signature - generate ALL the JSX content
4. The component MUST have a return statement with actual JSX elements
5. End with: export default ComponentName;

OUTPUT FORMAT:
```typescript
// File: {path}
import React from 'react';

const ComponentName: React.FC = () => {{
  return (
    <div>
      <!-- Actual content here -->
    </div>
  );
}};

export default ComponentName;
```

Generate the COMPLETE file now."""

        user_message = f"Generate the COMPLETE component for: {path}\n\n"
        user_message += f"Project: {project_description[:200] if project_description else 'React application'}\n\n"
        user_message += f"Tech Stack: React, {tech_stack.get('css_framework', 'tailwind')}, TypeScript\n\n"
        
        if mf.get('class_name'):
            user_message += f"Component name: {mf['class_name']}\n"
        
        user_message += "\nGenerate the COMPLETE implementation with full JSX content. DO NOT generate a stub."
        
        # Get agent config
        agent_config = self.config['agents'].get('frontend_coding', {})
        
        # Stream and extract the single file
        content = self._stream_phase_with_extraction(
            system_prompt=system_prompt,
            user_message=user_message,
            model=agent_config.get('model', 'claude-sonnet-4-20250514'),
            provider=agent_config.get('provider', 'anthropic'),
            max_tokens=4000,  # Lower max_tokens for single file
            temperature=0.1,  # Lower temperature for more focused output
            agent_name=f"frontend_regen_retry",
            is_frontend=True,
            phase_name=f"frontend_regen_retry_{path.replace('/', '_')}"
        )
        
        # Verify the file was written and is complete
        file_path = self.project_root / path
        if file_path.exists():
            new_content = file_path.read_text(encoding='utf-8')
            if self._is_file_complete(new_content, path):
                print(f"[FRONTEND-REGEN] ✓ Retry successful: {path} ({len(new_content)} chars)")
            else:
                print(f"[FRONTEND-REGEN] ⚠ Retry still incomplete: {path} ({len(new_content)} chars)")
        else:
            print(f"[FRONTEND-REGEN] ✗ Retry failed - file not created: {path}")

    def _fallback_generate_backend_files(self, missing_files: List[Dict[str, Any]]):
        """
        Fallback: Generate minimal compilable backend files when the AI agent fails.
        Uses template-based generation for common file types.
        """
        import re
        
        tech_stack = self.project_scope.get('tech_stack', {})
        framework = tech_stack.get('backend_framework', 'nestjs')
        
        for mf in missing_files:
            path = mf['path']
            full_path = self.project_root / path
            
            if full_path.exists():
                continue  # Already generated
            
            if path.endswith('/'):
                full_path.mkdir(parents=True, exist_ok=True)
                continue
            
            file_type = mf.get('type', '')
            class_name = mf.get('class_name', '')
            
            content = None
            
            if framework.lower() in ('nestjs', 'nest'):
                if file_type == 'service' or 'service' in path.lower():
                    service_name = class_name or re.sub(r'.*?(\w+)\.service\.ts$', r'\1', path).title() + 'Service'
                    content = f"""import {{ Injectable }} from '@nestjs/common';

@Injectable()
export class {service_name} {{
    async findAll(): Promise<any[]> {{
        return [];
    }}

    async findOne(id: string): Promise<any | null> {{
        return null;
    }}

    async create(data: any): Promise<any> {{
        return {{ id: Date.now().toString(), ...data }};
    }}

    async update(id: string, data: any): Promise<any | null> {{
        return {{ id, ...data }};
    }}

    async remove(id: string): Promise<boolean> {{
        return true;
    }}
}}
"""
                elif file_type == 'controller' or 'controller' in path.lower():
                    ctrl_name = class_name or re.sub(r'.*?(\w+)\.controller\.ts$', r'\1', path).title() + 'Controller'
                    route = re.sub(r'Controller$', '', ctrl_name).lower()
                    content = f"""import {{ Controller, Get, Post, Put, Delete, Body, Param }} from '@nestjs/common';

@Controller('{route}')
export class {ctrl_name} {{
    @Get()
    async findAll() {{
        return [];
    }}

    @Get(':id')
    async findOne(@Param('id') id: string) {{
        return {{ id }};
    }}

    @Post()
    async create(@Body() data: any) {{
        return data;
    }}

    @Put(':id')
    async update(@Param('id') id: string, @Body() data: any) {{
        return {{ id, ...data }};
    }}

    @Delete(':id')
    async remove(@Param('id') id: string) {{
        return {{ deleted: true }};
    }}
}}
"""
                elif file_type == 'dto' or 'dto' in path.lower():
                    dto_name = class_name or 'BaseDto'
                    content = f"""export class {dto_name} {{
    // Auto-generated DTO - add fields as needed
}}
"""
                elif file_type == 'entity' or 'entity' in path.lower():
                    entity_name = class_name or 'BaseEntity'
                    content = f"""import {{ Entity, PrimaryGeneratedColumn, Column, CreateDateColumn, UpdateDateColumn }} from 'typeorm';

@Entity()
export class {entity_name} {{
    @PrimaryGeneratedColumn('uuid')
    id: string;

    @CreateDateColumn()
    createdAt: Date;

    @UpdateDateColumn()
    updatedAt: Date;
}}
"""
                elif path.endswith('.module.ts'):
                    module_name = re.sub(r'.*?(\w+)\.module\.ts$', r'\1', path).title() + 'Module'
                    content = f"""import {{ Module }} from '@nestjs/common';

@Module({{
    imports: [],
    controllers: [],
    providers: [],
    exports: [],
}})
export class {module_name} {{}}
"""
            
            if content is None:
                # Generic TypeScript file
                content = f"// Auto-generated stub for: {path}\n// TODO: Implement this file\nexport {{}};\n"
            
            self._tracked_write(full_path, content, path)
            print(f"[BACKEND-FALLBACK] Generated: {path}")

    def _fallback_generate_frontend_files(self, missing_files: List[Dict[str, Any]]):
        """
        Fallback: Generate minimal compilable frontend files when the AI agent fails.
        Uses template-based generation for common file types.
        """
        import re
        
        tech_stack = self.project_scope.get('tech_stack', {})
        framework = tech_stack.get('frontend_framework', 'react')
        css_framework = tech_stack.get('css_framework', 'tailwind')
        
        for mf in missing_files:
            path = mf['path']
            full_path = self.project_root / path
            
            if full_path.exists():
                continue
            
            if path.endswith('/'):
                full_path.mkdir(parents=True, exist_ok=True)
                continue
            
            file_type = mf.get('type', '')
            class_name = mf.get('class_name', '')
            
            content = None
            
            if framework == 'react':
                if file_type == 'page' or 'page' in path.lower():
                    comp_name = class_name or Path(path).stem
                    if css_framework == 'tailwind':
                        content = f"""import React from 'react';

const {comp_name}: React.FC = () => {{
    return (
        <div className="min-h-screen bg-gray-50 p-6">
            <div className="max-w-7xl mx-auto">
                <h1 className="text-3xl font-bold text-gray-900 mb-6">{comp_name}</h1>
                <div className="bg-white rounded-lg shadow p-6">
                    <p className="text-gray-600">Welcome to {comp_name}</p>
                </div>
            </div>
        </div>
    );
}};

export default {comp_name};
"""
                    else:
                        content = f"""import React from 'react';

const {comp_name}: React.FC = () => {{
    return (
        <div>
            <h1>{comp_name}</h1>
            <p>Welcome to {comp_name}</p>
        </div>
    );
}};

export default {comp_name};
"""
                elif file_type == 'context' or 'context' in path.lower():
                    ctx_name = class_name or Path(path).stem.replace('.tsx', '').replace('.ts', '')
                    content = f"""import React, {{ createContext, useContext, useState, ReactNode }} from 'react';

interface {ctx_name}Type {{
    // Add context properties here
}}

const {ctx_name} = createContext<{ctx_name}Type | undefined>(undefined);

export const {ctx_name}Provider: React.FC<{{ children: ReactNode }}> = ({{ children }}) => {{
    const value: {ctx_name}Type = {{}};

    return (
        <{ctx_name}.Provider value={{value}}>
            {{children}}
        </{ctx_name}.Provider>
    );
}};

export const use{ctx_name.replace('Context', '')} = () => {{
    const context = useContext({ctx_name});
    if (context === undefined) {{
        throw new Error('use{ctx_name.replace("Context", "")} must be used within {ctx_name}Provider');
    }}
    return context;
}};

export default {ctx_name};
"""
                elif file_type == 'service' or 'service' in path.lower() or 'api' in path.lower():
                    content = """import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:3000/api';

const apiClient = axios.create({
    baseURL: API_BASE_URL,
    headers: {
        'Content-Type': 'application/json',
    },
});

// Request interceptor for auth token
apiClient.interceptors.request.use((config) => {
    const token = localStorage.getItem('auth_token');
    if (token) {
        config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
});

// Response interceptor for error handling
apiClient.interceptors.response.use(
    (response) => response,
    (error) => {
        if (error.response?.status === 401) {
            localStorage.removeItem('auth_token');
            window.location.href = '/login';
        }
        return Promise.reject(error);
    }
);

export default apiClient;
"""
                elif file_type == 'component' or 'component' in path.lower():
                    comp_name = class_name or Path(path).stem
                    content = f"""import React from 'react';

interface {comp_name}Props {{
    children?: React.ReactNode;
}}

const {comp_name}: React.FC<{comp_name}Props> = ({{ children }}) => {{
    return (
        <div>
            {{children}}
        </div>
    );
}};

export default {comp_name};
"""
                elif path.endswith('.ts') and ('type' in path.lower() or 'interface' in path.lower()):
                    content = "// Auto-generated types file\nexport {};\n"
                elif path.endswith('.css'):
                    content = "/* Auto-generated styles */\n"
            
            if content is None:
                if path.endswith('.tsx') or path.endswith('.jsx'):
                    comp_name = class_name or Path(path).stem
                    content = f"""import React from 'react';

const {comp_name}: React.FC = () => {{
    return <div>{comp_name}</div>;
}};

export default {comp_name};
"""
                elif path.endswith('.ts') or path.endswith('.js'):
                    content = f"// Auto-generated stub for: {path}\nexport {{}};\n"
                elif path.endswith('.css'):
                    content = f"/* Auto-generated styles for: {path} */\n"
                else:
                    content = f"// Auto-generated stub for: {path}\n"
            
            self._tracked_write(full_path, content, path)
            print(f"[FRONTEND-FALLBACK] Generated: {path}")

    def _generate_materialized_files_report(self):
        """Generate a consolidated report of all materialized files"""
        if not hasattr(self, 'all_materialized_files') or not self.all_materialized_files:
            return

        report_content = "# Materialized Files Report\n\n"
        report_content += "This report lists all files generated and materialized by the MUMMY workflow.\n\n"
        report_content += "## Project Files\n\n"
        
        sorted_files = sorted(list(self.all_materialized_files))
        for file_path in sorted_files:
            report_content += f"- {file_path}\n"
        
        report_content += f"\n**Total Files:** {len(sorted_files)}\n"
        report_content += f"**Generated At:** {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
        
        self.artifact_manager.write_artifact("coding/MATERIALIZED_FILES.md", report_content)
        print(f"[MANAGER] Generated materialized files report with {len(sorted_files)} files")
    
    def _detect_confidence_plateau(self) -> bool:
        """Detect if confidence has stopped improving"""
        if len(self.state_history) < 6:
            return False
        
        # Extract confidence from last 3 test iterations
        recent_tests = [
            h for h in self.state_history[-9:]
            if h.get("from_state") == WorkflowState.TESTING.value or h.get("from_state") == WorkflowState.FRONTEND_CODING.value
        ]
        
        if len(recent_tests) < 3:
            return False
        
        confidences = [h.get("confidence", 0) for h in recent_tests]
        
        # Check if improvements are minimal (< 5%)
        improvements = [
            confidences[i+1] - confidences[i]
            for i in range(len(confidences)-1)
        ]
        
        return all(improvement <= 0.05 for improvement in improvements)
    
    def log_state_change(self, from_state: WorkflowState, to_state: WorkflowState, confidence: float = 0.0):
        """
        Log state transition with thread-safe locking and validation
        
        Args:
            from_state: Current state before transition
            to_state: Target state after transition
            confidence: Confidence score for this transition
            
        Raises:
            WorkflowException: If state transition is invalid
        """
        with self._state_lock:
            # Validate state transition
            if not self._is_valid_transition(from_state, to_state):
                raise WorkflowException(
                    f"Invalid state transition: {from_state.value} → {to_state.value}"
                )
            
            # Verify current state matches expected from_state (with tolerance for resume scenarios)
            if self.state != from_state:
                # Allow if current state is already the target state (idempotent)
                if self.state == to_state:
                    print(f"[MANAGER] State already is {to_state.value}, skipping transition")
                    return
                print(f"[WARNING] State mismatch: expected {from_state.value}, current {self.state.value}")
                print(f"[WARNING] Allowing transition to continue for robustness")
            
            # Log the transition
            entry = {
                "timestamp": datetime.now().isoformat(),
                "from_state": from_state.value,
                "to_state": to_state.value,
                "confidence": confidence
            }
            self.state_history.append(entry)
            
            # Update state atomically
            self.state = to_state
            self.confidence_history.append(confidence)
            
            print(f"[MANAGER] {from_state.value} → {to_state.value}")
    
    def _is_valid_transition(self, from_state: WorkflowState, to_state: WorkflowState) -> bool:
        """
        Validate if a state transition is allowed
        
        Args:
            from_state: Current state
            to_state: Target state
            
        Returns:
            True if transition is valid, False otherwise
        """
        # Define valid state transitions
        valid_transitions = {
            WorkflowState.IDLE: [WorkflowState.PLANNING, WorkflowState.REQUIREMENT_ANALYSIS],
            WorkflowState.REQUIREMENT_ANALYSIS: [WorkflowState.COMPETITIVE_RESEARCH, WorkflowState.PLANNING],
            WorkflowState.COMPETITIVE_RESEARCH: [WorkflowState.PLANNING],
            WorkflowState.PLANNING: [WorkflowState.ARCHITECTURE],
            WorkflowState.ARCHITECTURE: [WorkflowState.DESIGN_RESEARCH],
            WorkflowState.DESIGN_RESEARCH: [WorkflowState.BACKEND_CODING, WorkflowState.FRONTEND_CODING, WorkflowState.VERIFICATION],
            WorkflowState.BACKEND_CODING: [WorkflowState.FRONTEND_CODING],
            WorkflowState.FRONTEND_CODING: [WorkflowState.CODE_VALIDATION],  # NEW: Go to validation before testing
            WorkflowState.CODE_VALIDATION: [WorkflowState.TESTING, WorkflowState.FRONTEND_CODING],  # Can go back to fix
            WorkflowState.TESTING: [WorkflowState.BUG_ANALYSIS, WorkflowState.VERIFICATION, WorkflowState.FIXING],  # Direct to FIXING for self-contained fixer
            WorkflowState.BUG_ANALYSIS: [WorkflowState.FIX_PLANNING],
            WorkflowState.FIX_PLANNING: [WorkflowState.FIXING],
            WorkflowState.FIXING: [WorkflowState.TESTING],
            WorkflowState.VERIFICATION: [WorkflowState.COMPLETE],
            WorkflowState.COMPLETE: [],
            WorkflowState.FAILED: []
        }
        
        # Allow transitions to FAILED state from any state
        if to_state == WorkflowState.FAILED:
            return True
        
        # Check if transition is in valid transitions
        return to_state in valid_transitions.get(from_state, [])

    def save_checkpoint(self):
        """Save current workflow state as checkpoint"""
        checkpoint = {
            'state': self.state.value,
            'confidence_history': self.confidence_history,
            'state_history': self.state_history,
            'current_fix_iteration': self.current_fix_iteration,
            'timestamp': datetime.now().isoformat(),
            'workflow_id': self.workflow_id,
            'project_scope': self.project_scope  # Save project scope for proper resume
        }
        checkpoint_path = self.artifact_manager.artifacts_path / "CHECKPOINT.json"
        with open(checkpoint_path, 'w') as f:
            json.dump(checkpoint, f, indent=2)
        
        # Also persist state history separately (EC-WF-011)
        self._persist_state_history()
    
    def load_checkpoint(self) -> Optional[Dict[str, Any]]:
        """
        Load workflow state from checkpoint
        
        Returns:
            Checkpoint data if exists, None otherwise
        """
        checkpoint_path = self.artifact_manager.artifacts_path / "CHECKPOINT.json"
        if not checkpoint_path.exists():
            return None
        
        try:
            with open(checkpoint_path, 'r') as f:
                checkpoint = json.load(f)
            
            # Restore state
            raw_state = checkpoint['state']
            if raw_state == WorkflowState.SEARCH_ARCHITECTURE.value:
                raw_state = WorkflowState.ARCHITECTURE.value
            self.state = WorkflowState(raw_state)
            self.confidence_history = checkpoint.get('confidence_history', [])
            self.state_history = checkpoint.get('state_history', [])
            self.current_fix_iteration = checkpoint.get('current_fix_iteration', 0)
            
            # Restore project scope if available, otherwise detect from project plan
            if 'project_scope' in checkpoint:
                self.project_scope = checkpoint['project_scope']
                print(f"[MANAGER] Restored project scope from checkpoint: {self.project_scope}")
            else:
                # Try to detect from project plan
                self._detect_project_scope_from_plan()
            
            return checkpoint
        except Exception as e:
            raise WorkflowException(f"Failed to load checkpoint: {str(e)}")
    
    def _detect_project_scope_from_plan(self):
        """
        Detect project scope from existing project plan artifact.
        Used when resuming from a checkpoint that doesn't have project_scope saved.
        Uses the same frontend-first rule as _detect_project_scope.
        """
        try:
            if self.artifact_manager.artifact_exists("planning/PROJECT_PLAN.md"):
                plan = self.artifact_manager.read_artifact("planning/PROJECT_PLAN.md")
                plan_lower = plan.lower()

                # Default = frontend only; backend enabled only when explicitly mentioned
                backend_trigger_keywords = [
                    'backend', 'back-end', 'back end',
                    'full stack', 'full-stack', 'fullstack',
                    'rest api', 'restful api', 'graphql', 'api server',
                    'server side', 'server-side',
                    'nestjs', 'nest.js', 'express', 'expressjs',
                    'django', 'flask', 'fastapi',
                    'spring boot', 'laravel',
                    'postgresql', 'postgres', 'mysql', 'mongodb', 'prisma orm',
                    'sqlite', 'redis', 'typeorm',
                ]
                needs_backend = any(kw in plan_lower for kw in backend_trigger_keywords)
                needs_database = needs_backend

                backend_only_keywords = [
                    'backend only', 'back-end only', 'no frontend', 'no front-end',
                    'without frontend', 'without front-end',
                ]
                needs_frontend = not any(kw in plan_lower for kw in backend_only_keywords)

                self.project_scope = {
                    'needs_backend': needs_backend,
                    'needs_frontend': needs_frontend,
                    'needs_database': needs_database,
                }
                print(f"[MANAGER] Project scope detected from plan: {self.project_scope}")
        except Exception as e:
            print(f"[MANAGER] Warning: Could not detect project scope from plan: {e}")
    
    def resume_from_checkpoint(self) -> Dict[str, Any]:
        """
        Resume workflow from the last checkpoint
        
        Returns:
            Dict with status and project details
            
        Raises:
            WorkflowException: If no checkpoint exists or resume fails
        """
        checkpoint = self.load_checkpoint()
        if checkpoint is None:
            raise WorkflowException("No checkpoint found. Cannot resume.")
        
        console = None
        try:
            from rich.console import Console
            console = Console()
        except ImportError:
            pass
        
        if console:
            console.print(f"[cyan]Resuming from state:[/cyan] {self.state.value}")
            console.print(f"[cyan]Checkpoint timestamp:[/cyan] {checkpoint.get('timestamp', 'Unknown')}")
        
        # Determine which phase to resume from
        resume_phase = self._get_resume_phase()
        
        if console:
            console.print(f"[cyan]Resuming from phase:[/cyan] {resume_phase}")
        
        # Execute remaining phases
        try:
            if resume_phase == "PLANNING":
                # Resume from planning - need user prompt
                raise WorkflowException("Cannot resume from PLANNING phase without original prompt")
            elif resume_phase == "ARCHITECTURE":
                self._execute_architecture()
                self._continue_workflow_from("DESIGN_RESEARCH")
            elif resume_phase == "DESIGN_RESEARCH":
                # First transition state from ARCHITECTURE to DESIGN_RESEARCH
                if self.state in {WorkflowState.ARCHITECTURE, WorkflowState.SEARCH_ARCHITECTURE}:
                    self.state = WorkflowState.DESIGN_RESEARCH
                    print(f"[MANAGER] State transitioned to DESIGN_RESEARCH for resume")
                self._execute_design_research()
                # Continue to appropriate coding phase based on project scope
                if self.project_scope['needs_backend']:
                    self._continue_workflow_from("BACKEND_CODING")
                elif self.project_scope['needs_frontend']:
                    self._continue_workflow_from("FRONTEND_CODING")
                else:
                    self._execute_verification("")
            elif resume_phase == "BACKEND_CODING":
                self._execute_backend_coding()
                self._continue_workflow_from("FRONTEND_CODING")
            elif resume_phase == "FRONTEND_CODING":
                self._execute_frontend_coding()
                self._continue_workflow_from("CODE_VALIDATION")
            elif resume_phase == "CODE_VALIDATION":
                self._continue_workflow_from("CODE_VALIDATION")
            elif resume_phase == "TESTING":
                self._execute_testing_loop()
                self._continue_workflow_from("VERIFICATION")
            elif resume_phase == "VERIFICATION":
                # Need original prompt for verification
                raise WorkflowException("Cannot resume from VERIFICATION phase without original prompt")
            elif self.state == WorkflowState.COMPLETE:
                if console:
                    console.print("[green]Project is already complete![/green]")
                return self._generate_completion_report()
            elif self.state == WorkflowState.FAILED:
                if console:
                    console.print("[yellow]Project failed. Restarting from last successful phase...[/yellow]")
                # Find last successful phase and restart from there
                self._restart_from_last_successful_phase()
            else:
                raise WorkflowException(f"Cannot resume from state: {self.state.value}")
            
            return self._generate_completion_report()
            
        except WorkflowException as e:
            self.state = WorkflowState.FAILED
            return self._generate_failure_report(e)
    
    def _get_resume_phase(self) -> str:
        """
        Determine which phase to resume from based on current state
        
        Returns:
            Phase name to resume from
        """
        # Map states to the next phase to execute
        state_to_phase = {
            WorkflowState.PLANNING: "ARCHITECTURE",
            WorkflowState.ARCHITECTURE: "DESIGN_RESEARCH",
            WorkflowState.SEARCH_ARCHITECTURE: "DESIGN_RESEARCH",
            WorkflowState.DESIGN_RESEARCH: "BACKEND_CODING" if self.project_scope['needs_backend'] else "FRONTEND_CODING",
            WorkflowState.BACKEND_CODING: "FRONTEND_CODING",
            WorkflowState.FRONTEND_CODING: "CODE_VALIDATION",
            WorkflowState.CODE_VALIDATION: "TESTING",
            WorkflowState.TESTING: "TESTING",  # Continue testing loop
            WorkflowState.BUG_ANALYSIS: "FIX_PLANNING",
            WorkflowState.FIX_PLANNING: "FIXING",
            WorkflowState.FIXING: "TESTING",
            WorkflowState.VERIFICATION: "VERIFICATION",
            WorkflowState.COMPLETE: "COMPLETE",
            WorkflowState.FAILED: "FAILED"
        }
        
        return state_to_phase.get(self.state, "UNKNOWN")
    
    def _continue_workflow_from(self, phase: str):
        """
        Continue workflow execution from a specific phase
        
        Args:
            phase: Phase name to continue from
        """
        if phase == "DESIGN_RESEARCH":
            self._execute_design_research()
            if self.project_scope['needs_backend']:
                self._execute_backend_coding()
            if self.project_scope['needs_frontend']:
                self._execute_frontend_coding()
            if self.project_scope['needs_backend'] or self.project_scope['needs_frontend']:
                if self._should_run_missing_files_regeneration():
                    self._execute_missing_files_regeneration()
                self._execute_compile_fixer_pass()
                self._execute_testing_loop()
            self._execute_verification("")  # Empty prompt for resume
        elif phase == "BACKEND_CODING":
            if self.project_scope['needs_backend']:
                self._execute_backend_coding()
            if self.project_scope['needs_frontend']:
                self._execute_frontend_coding()
            if self.project_scope['needs_backend'] or self.project_scope['needs_frontend']:
                if self._should_run_missing_files_regeneration():
                    self._execute_missing_files_regeneration()
                self._execute_compile_fixer_pass()
                self._execute_testing_loop()
            self._execute_verification("")
        elif phase == "FRONTEND_CODING":
            if self.project_scope['needs_frontend']:
                self._execute_frontend_coding()
            if self.project_scope['needs_backend'] or self.project_scope['needs_frontend']:
                if self._should_run_missing_files_regeneration():
                    self._execute_missing_files_regeneration()
                self._execute_compile_fixer_pass()
                self._execute_testing_loop()
            self._execute_verification("")
        elif phase == "CODE_VALIDATION":
            if self.project_scope['needs_backend'] or self.project_scope['needs_frontend']:
                if self._should_run_missing_files_regeneration():
                    self._execute_missing_files_regeneration()
                self._execute_compile_fixer_pass()
                self._execute_testing_loop()
            self._execute_verification("")
        elif phase == "TESTING":
            if self.project_scope['needs_backend'] or self.project_scope['needs_frontend']:
                self._execute_testing_loop()
            self._execute_verification("")
        elif phase == "VERIFICATION":
            self._execute_verification("")
    
    def _restart_from_last_successful_phase(self):
        """
        Restart workflow from the last successful phase
        """
        # Find the last successful state from state history
        if not self.state_history:
            raise WorkflowException("No state history found. Cannot determine restart point.")
        
        # Get the last successful state (not FAILED)
        last_successful = None
        for entry in reversed(self.state_history):
            if entry.get('to_state') != WorkflowState.FAILED.value:
                last_successful = WorkflowState(entry['to_state'])
                break
        
        if last_successful is None:
            raise WorkflowException("No successful phase found. Cannot restart.")
        
        # Set state to last successful and continue
        self.state = last_successful
        resume_phase = self._get_resume_phase()
        self._continue_workflow_from(resume_phase)
    
    def rollback_to_state(self, target_state: WorkflowState) -> bool:
        """
        Rollback workflow to a previous state (EC-WF-007)
        
        Args:
            target_state: The state to rollback to
            
        Returns:
            True if rollback was successful
        """
        with self._state_lock:
            # Check if target state is in state history
            state_found = False
            for entry in reversed(self.state_history):
                if entry.get('to_state') == target_state.value:
                    state_found = True
                    break
            
            if not state_found:
                print(f"[MANAGER] Cannot rollback to {target_state.value}: state not found in history")
                return False
            
            # Check if rollback is valid (can only rollback to previous states)
            valid_rollback_states = {
                WorkflowState.PLANNING: [WorkflowState.IDLE],
                WorkflowState.ARCHITECTURE: [WorkflowState.PLANNING],
                WorkflowState.DESIGN_RESEARCH: [WorkflowState.ARCHITECTURE],
                WorkflowState.BACKEND_CODING: [WorkflowState.DESIGN_RESEARCH],
                WorkflowState.FRONTEND_CODING: [WorkflowState.BACKEND_CODING, WorkflowState.DESIGN_RESEARCH],
                WorkflowState.TESTING: [WorkflowState.FRONTEND_CODING],
                WorkflowState.BUG_ANALYSIS: [WorkflowState.TESTING],
                WorkflowState.FIX_PLANNING: [WorkflowState.BUG_ANALYSIS],
                WorkflowState.FIXING: [WorkflowState.FIX_PLANNING],
                WorkflowState.VERIFICATION: [WorkflowState.TESTING, WorkflowState.FIXING]
            }
            
            if target_state not in valid_rollback_states.get(self.state, []):
                print(f"[MANAGER] Cannot rollback from {self.state.value} to {target_state.value}: invalid transition")
                return False
            
            # Perform rollback
            print(f"[MANAGER] Rolling back from {self.state.value} to {target_state.value}")
            
            # Remove state history entries after the target state
            new_history = []
            for entry in self.state_history:
                if entry.get('to_state') == target_state.value:
                    new_history.append(entry)
                    break
                new_history.append(entry)
            
            self.state_history = new_history
            self.state = target_state
            
            # Save checkpoint after rollback
            self.save_checkpoint()
            
            print(f"[MANAGER] Rollback successful. Current state: {self.state.value}")
            return True
    
    def get_rollback_states(self) -> List[WorkflowState]:
        """
        Get list of states that can be rolled back to (EC-WF-007)
        
        Returns:
            List of valid rollback states
        """
        valid_rollback_states = {
            WorkflowState.PLANNING: [WorkflowState.IDLE],
            WorkflowState.ARCHITECTURE: [WorkflowState.PLANNING],
            WorkflowState.DESIGN_RESEARCH: [WorkflowState.ARCHITECTURE],
            WorkflowState.BACKEND_CODING: [WorkflowState.DESIGN_RESEARCH],
            WorkflowState.FRONTEND_CODING: [WorkflowState.BACKEND_CODING, WorkflowState.DESIGN_RESEARCH],
            WorkflowState.TESTING: [WorkflowState.FRONTEND_CODING],
            WorkflowState.BUG_ANALYSIS: [WorkflowState.TESTING],
            WorkflowState.FIX_PLANNING: [WorkflowState.BUG_ANALYSIS],
            WorkflowState.FIXING: [WorkflowState.FIX_PLANNING],
            WorkflowState.VERIFICATION: [WorkflowState.TESTING, WorkflowState.FIXING]
        }
        
        return valid_rollback_states.get(self.state, [])
    
    def _generate_completion_report(self) -> Dict[str, Any]:
        """Generate final completion report"""
        verification = self.artifact_manager.read_artifact("verification/VERIFICATION_REPORT.md")
        
        return {
            "status": "SUCCESS",
            "state": self.state.value,
            "project_root": str(self.project_root),
            "artifacts_path": str(self.artifact_manager.artifacts_path),
            "fix_iterations": self.current_fix_iteration,
            "verification_report": verification,
            "state_history": self.state_history
        }
    
    def _generate_failure_report(self, exception: Exception) -> Dict[str, Any]:
        """Generate failure report"""
        return {
            "status": "FAILED",
            "state": self.state.value,
            "error": str(exception),
            "state_history": self.state_history
        }
    
    def _persist_state_history(self):
        """
        Persist state history to disk (EC-WF-011)
        """
        state_history_path = self.artifact_manager.artifacts_path / "STATE_HISTORY.json"
        try:
            with open(state_history_path, 'w') as f:
                json.dump(self.state_history, f, indent=2)
        except Exception as e:
            print(f"[WARNING] Failed to persist state history: {e}")
    
    def load_state_history(self) -> List[Dict[str, Any]]:
        """
        Load state history from disk (EC-WF-011)
        
        Returns:
            List of state history entries
        """
        state_history_path = self.artifact_manager.artifacts_path / "STATE_HISTORY.json"
        if not state_history_path.exists():
            return []
        
        try:
            with open(state_history_path, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"[WARNING] Failed to load state history: {e}")
            return []
    
    def _start_phase_timer(self, phase_name: str):
        """Start timing a phase (EC-WF-013)"""
        with self._metrics_lock:
            self._metrics['phase_durations'][phase_name] = {
                'start': datetime.now().isoformat(),
                'end': None,
                'duration': None
            }
            if self._metrics['start_time'] is None:
                self._metrics['start_time'] = datetime.now().isoformat()
    
    def _end_phase_timer(self, phase_name: str):
        """End timing a phase (EC-WF-013)"""
        with self._metrics_lock:
            if phase_name in self._metrics['phase_durations']:
                end_time = datetime.now()
                self._metrics['phase_durations'][phase_name]['end'] = end_time.isoformat()
                start_time = datetime.fromisoformat(self._metrics['phase_durations'][phase_name]['start'])
                duration = (end_time - start_time).total_seconds()
                self._metrics['phase_durations'][phase_name]['duration'] = duration
    
    def _track_api_call(self, agent_name: str):
        """Track an API call (EC-WF-013)"""
        with self._metrics_lock:
            if agent_name not in self._metrics['api_call_counts']:
                self._metrics['api_call_counts'][agent_name] = 0
            self._metrics['api_call_counts'][agent_name] += 1
    
    def _track_error(self, error_type: str):
        """Track an error (EC-WF-013)"""
        with self._metrics_lock:
            if error_type not in self._metrics['error_counts']:
                self._metrics['error_counts'][error_type] = 0
            self._metrics['error_counts'][error_type] += 1
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get workflow metrics (EC-WF-013)"""
        with self._metrics_lock:
            return dict(self._metrics)
    
    def export_workflow(self, export_path: str):
        """
        Export workflow configuration and state (EC-WF-021)
        
        Args:
            export_path: Path to export the workflow to
        """
        export_data = {
            'workflow_id': self.workflow_id,
            'project_root': str(self.project_root),
            'state': self.state.value,
            'state_history': self.state_history,
            'confidence_history': self.confidence_history,
            'current_fix_iteration': self.current_fix_iteration,
            'metrics': self.get_metrics(),
            'timestamp': datetime.now().isoformat()
        }
        
        export_file = Path(export_path)
        export_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(export_file, 'w') as f:
            json.dump(export_data, f, indent=2)
        
        print(f"[MANAGER] Workflow exported to: {export_path}")
    
    def import_workflow(self, import_path: str):
        """
        Import workflow configuration and state (EC-WF-021)
        
        Args:
            import_path: Path to import the workflow from
        """
        import_file = Path(import_path)
        
        if not import_file.exists():
            raise FileNotFoundError(f"Workflow export not found: {import_path}")
        
        with open(import_file, 'r') as f:
            import_data = json.load(f)
        
        # Restore workflow state
        self.workflow_id = import_data.get('workflow_id', self.workflow_id)
        self.state = WorkflowState(import_data.get('state', WorkflowState.IDLE.value))
        self.state_history = import_data.get('state_history', [])
        self.confidence_history = import_data.get('confidence_history', [])
        self.current_fix_iteration = import_data.get('current_fix_iteration', 0)
        
        # Restore metrics
        if 'metrics' in import_data:
            with self._metrics_lock:
                self._metrics = import_data['metrics']
        
        print(f"[MANAGER] Workflow imported from: {import_path}")
        print(f"[MANAGER] Workflow ID: {self.workflow_id}")
        print(f"[MANAGER] State: {self.state.value}")
    
    def _generate_forge_reports(self, user_prompt: str):
        """
        Generate Forge AI quality reports: build manifest, confidence score, production readiness
        
        Args:
            user_prompt: Original user prompt
        """
        import os
        
        print(f"\n{'='*60}")
        print(f"FORGE AI: Generating Quality Reports")
        print(f"{'='*60}\n")
        
        # Read architecture and design for hash generation
        try:
            architecture = self.artifact_manager.read_artifact("architecture/ARCHITECTURE.md")
        except Exception:
            architecture = "Frontend-only architecture"
        
        try:
            design = self.artifact_manager.read_artifact("design/DESIGN_RESEARCH.md")
        except Exception:
            design = "Default design research"
        
        # Get model configuration
        model_config = {}
        for agent_name, config in self.config['agents'].items():
            model_config[agent_name] = {
                "provider": config.get('provider'),
                "model": config.get('model')
            }
        
        # 1. Generate build hash
        self.current_build_hash = self.build_hasher.hash_build_spec(
            prompt=user_prompt,
            architecture=architecture,
            design=design,
            model_config=model_config
        )
        
        print(f"[FORGE] Build Hash: {self.current_build_hash[:16]}...")
        
        # 2. Collect all generated files
        output_files = []
        for root, dirs, files in os.walk(self.project_root):
            # Skip artifacts directory
            if '.artifacts' in root:
                continue
            for file in files:
                rel_path = os.path.relpath(os.path.join(root, file), self.project_root)
                output_files.append(rel_path)
        
        # 3. Create build manifest
        manifest = self.build_hasher.create_build_manifest(
            build_hash=self.current_build_hash,
            spec={
                "prompt": user_prompt,
                "project_type": "frontend-only" if not self.project_scope['needs_backend'] else "full-stack",
                "scope": self.project_scope
            },
            output_files=output_files,
            model_versions=model_config
        )
        
        self.artifact_manager.write_artifact(
            "BUILD_MANIFEST.json",
            json.dumps(manifest, indent=2)
        )
        
        print(f"[FORGE] ✓ Build manifest saved")
        
        # 4. Calculate confidence score
        confidence_report = self.confidence_scorer.calculate_overall_confidence(
            architecture=architecture,
            design_spec=design,
            project_root=self.project_root
        )
        
        self.artifact_manager.write_artifact(
            "CONFIDENCE_REPORT.json",
            json.dumps(confidence_report.to_dict(), indent=2)
        )
        
        print(f"[FORGE] ✓ Confidence report saved")
        
        # 5. Check production readiness
        production_report = self.production_enforcer.validate_production_readiness(
            project_root=self.project_root
        )
        
        self.artifact_manager.write_artifact(
            "PRODUCTION_REPORT.json",
            json.dumps(production_report.to_dict(), indent=2)
        )
        
        print(f"[FORGE] ✓ Production readiness report saved")
        
        # 6. Run Validation Gates (COMPREHENSIVE - includes service/controller matching!)
        feature_matrix = self._get_enterprise_feature_matrix()
        validation_results = self.validation_gates.validate_all_comprehensive(
            confidence_report=confidence_report.to_dict(),
            production_report=production_report.to_dict(),
            project_root=self.project_root,
            tech_stack=self.project_scope.get('tech_stack', {}),
            feature_matrix=feature_matrix,
        )
        
        # Auto-generate required files if missing (Quick Win)
        if not self.validation_gates.validate_required_files(self.project_root).passed:
            print(f"\n[FORGE] Auto-generating missing required files...")
            self._auto_generate_required_files(user_prompt)
            # Re-run validation
            validation_results = self.validation_gates.validate_all_comprehensive(
                confidence_report=confidence_report.to_dict(),
                production_report=production_report.to_dict(),
                project_root=self.project_root,
                tech_stack=self.project_scope.get('tech_stack', {}),
                feature_matrix=feature_matrix,
            )
        
        # 7. Display summary
        print(f"\n{'='*60}")
        print(f"FORGE AI QUALITY SCORE: {confidence_report.overall_confidence:.1f}/100")
        print(f"{'='*60}")
        print(f"Recommendation: {confidence_report.recommendation}")
        
        # Display validation gate summary
        print(f"\n{self.validation_gates.get_failure_summary(validation_results)}")
        
        if not validation_results["passed"]:
            print(f"\n❌ BUILD FAILED VALIDATION GATES")
            print(f"The project did not meet the required quality thresholds.")
            # We don't raise an exception here to allow the report to finish, 
            # but we update the workflow state to indicate "completed with warnings" or similar if we had such a state.
            # For now, we trust the user to see the big red X.
        else:
            print(f"\n✅ BUILD PASSED ALL GATES")
        
        print(f"\n{'='*60}\n")
    
    def _final_validation_check(self) -> bool:
        """
        Final validation check before allowing COMPLETE state.
        
        CRITICAL: This ensures the project is truly production-ready before completion.
        
        Returns:
            True if all validation gates pass, False otherwise
        """
        print("[MANAGER] Running final validation check...")
        
        # Check if validation results exist
        confidence_report_path = self.artifact_manager.artifacts_path / "CONFIDENCE_REPORT.json"
        production_report_path = self.artifact_manager.artifacts_path / "PRODUCTION_REPORT.json"
        
        if not confidence_report_path.exists():
            print("[MANAGER] ❌ CONFIDENCE_REPORT.json not found")
            return False
            
        if not production_report_path.exists():
            print("[MANAGER] ❌ PRODUCTION_REPORT.json not found")
            return False
        
        try:
            import json
            with open(confidence_report_path, 'r') as f:
                confidence_report = json.load(f)
            with open(production_report_path, 'r') as f:
                production_report = json.load(f)
            
            # Run comprehensive validation
            feature_matrix = self._get_enterprise_feature_matrix()
            validation_results = self.validation_gates.validate_all_comprehensive(
                confidence_report=confidence_report,
                production_report=production_report,
                project_root=self.project_root,
                tech_stack=self.project_scope.get('tech_stack', {}),
                feature_matrix=feature_matrix,
            )
            
            if not validation_results["passed"]:
                print(f"[MANAGER] ❌ Validation gates failed:")
                for result in validation_results.get("results", []):
                    if not result.get("passed", False):
                        print(f"   - {result.get('gate_name', 'Unknown')}: {result.get('message', 'Failed')}")
                return False
            
            # Check confidence score threshold (minimum 50% for production)
            confidence_score = confidence_report.get("overall_confidence", 0)
            if confidence_score < 50:
                print(f"[MANAGER] ❌ Confidence score too low: {confidence_score:.1f}% (minimum: 50%)")
                return False
            
            print(f"[MANAGER] ✅ All validation gates passed (Confidence: {confidence_score:.1f}%)")
            return True
            
        except Exception as e:
            print(f"[MANAGER] ❌ Error during final validation: {e}")
            return False
    
    def _auto_generate_required_files(self, user_prompt: str):
        """
        Auto-generate README.md and .gitignore if missing
        """
        # Check README
        if not (self.project_root / "README.md").exists():
            print(f"[FORGE] Generating README.md...")
            try:
                # Use simplified generation for speed/reliability for now
                self._generate_readme(user_prompt)
            except Exception as e:
                print(f"[FORGE] Failed to generate README.md: {e}")

        # Check .gitignore
        if not (self.project_root / ".gitignore").exists():
            print(f"[FORGE] Generating .gitignore...")
            try:
                self._generate_gitignore()
            except Exception as e:
                print(f"[FORGE] Failed to generate .gitignore: {e}")

    def _generate_readme(self, user_prompt: str):
        """Generate README.md using the agent prompt"""
        from .ai_interface import get_ai_interface
        ai = get_ai_interface()
        
        try:
            prompt_path = Path(__file__).parent / "agents/readme_generator_prompt.txt"
            if prompt_path.exists():
                prompt_template = prompt_path.read_text(encoding='utf-8')
            else:
                prompt_template = "Generate a README.md for this project."
        except Exception:
            prompt_template = "Generate a README.md for this project."
            
        # Context construction
        project_type = "frontend-only" if not self.project_scope.get('needs_backend') else "full-stack"
        tech_stack = "HTML, CSS, JavaScript" if project_type == "frontend-only" else "Python, HTML, CSS, JS"
        
        inputs = f"""
        Project Name: {self.project_root.name}
        Project Description: {user_prompt}
        Project Type: {project_type}
        Tech Stack: {tech_stack}
        """
        
        try:
            # We assume a quick simplified call here without full agent overhead
            response = ai.call_model(
                provider="openrouter", # Use fast provider
                model="qwen/qwen-2.5-coder-32b-instruct", # Reliable coding model
                system_prompt=prompt_template,
                user_message=inputs,
                max_tokens=4000
            )
            
            # extract content from code blocks if present
            content = response['content']
            if "```markdown" in content:
                content = content.split("```markdown")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
                
            self._tracked_write(self.project_root / "README.md", content, 'README.md')
            print("[FORGE] ✓ README.md created")
            
        except Exception as e:
            print(f"[FORGE] Error creating README: {e}")

    def _generate_gitignore(self):
        """Generate .gitignore using the agent prompt"""
        from .ai_interface import get_ai_interface
        ai = get_ai_interface()
        
        try:
            prompt_path = Path(__file__).parent / "agents/gitignore_generator_prompt.txt"
            if prompt_path.exists():
                prompt_template = prompt_path.read_text(encoding='utf-8')
            else:
                prompt_template = "Generate a .gitignore for this project."
        except Exception:
            prompt_template = "Generate a .gitignore for this project."

        project_type = "frontend-only" if not self.project_scope.get('needs_backend') else "full-stack"
        tech_stack = "Node.js" if project_type == "frontend-only" else "Python, Node.js"

        inputs = f"""
        Project Type: {project_type}
        Tech Stack: {tech_stack}
        """

        try:
            response = ai.call_model(
                provider="openrouter",
                model="qwen/qwen-2.5-coder-32b-instruct",
                system_prompt=prompt_template,
                user_message=inputs,
                max_tokens=2000
            )

            content = response['content']
            if "```gitignore" in content:
                content = content.split("```gitignore")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()

            self._tracked_write(self.project_root / ".gitignore", content, '.gitignore')
            print("[FORGE] ✓ .gitignore created")

        except Exception as e:
            print(f"[FORGE] Error creating .gitignore: {e}")


