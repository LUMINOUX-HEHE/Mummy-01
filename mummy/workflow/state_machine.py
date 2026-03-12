"""
State Machine Module for MUMMY Workflow

Contains all state-related enums, configurations, and transition logic.
This module handles the state machine aspects of the workflow.

Extracted from workflow_manager.py for single responsibility principle.
"""

from enum import Enum
from typing import Dict, List, Optional, Set

# Import unified WorkflowState from core/types.py - this is the canonical source
from mummy.core.types import WorkflowState
from mummy.core.domain_contracts import (
    DOMAIN_PHASE_DEPENDENCIES,
    DOMAIN_PHASE_ORDER,
    DomainPhase,
)


# Backward compatibility - re-export WorkflowState
__all__ = [
    'WorkflowState',
    'DomainPhase',
    'DOMAIN_PHASES_CONFIG',
    'DOMAIN_PHASE_DEPENDENCIES',
    'get_domain_phase_sequence',
    'VALID_STATE_TRANSITIONS',
    'VALID_ROLLBACK_STATES',
]


class WorkflowStateLocal(Enum):
    """Local workflow states enum - DEPRECATED, use WorkflowState from core.types"""
    IDLE = "idle"
    REQUIREMENT_ANALYSIS = "requirement_analysis"
    COMPETITIVE_RESEARCH = "competitive_research"
    PLANNING = "planning"
    ARCHITECTURE = "architecture"
    DESIGN_RESEARCH = "design_research"
    BACKEND_CODING = "backend_coding"
    FRONTEND_CODING = "frontend_coding"
    CODE_VALIDATION = "code_validation"
    TESTING = "testing"
    BUG_ANALYSIS = "bug_analysis"
    FIX_PLANNING = "fix_planning"
    FIXING = "fixing"
    VERIFICATION = "verification"
    COMPLETE = "complete"
    FAILED = "failed"


class FrontendPhase(Enum):
    """Frontend phase containers.

    The enum remains layer-oriented for compatibility, but enterprise execution now
    slices these phases into bounded-context batches (auth, workspace, projects,
    tasks, chat, analytics, admin, accessibility) after the initial foundation.
    """
    PROJECT_SETUP = "project_setup"      # Phase 1: Config files, dependencies, environment
    ARCHITECTURE = "architecture"        # Phase 2: Structure & routing setup
    UI_COMPONENTS = "ui_components"      # Phase 3: Base UI library (Button, Card, Input, Modal)
    LAYOUT = "layout"                    # Phase 4: Header, Sidebar, Footer, Layout wrapper
    PAGES_CORE = "pages_core"            # Phase 5: Core pages (Home, Dashboard, etc.)
    PAGES_AUTH = "pages_auth"            # Phase 6: Auth pages (Login, Register, Profile)
    STYLING_INTEGRATION = "styling_integration"  # Phase 7: CSS, animations, responsive, themes


class BackendPhase(Enum):
    """Backend phase containers.

    The enum remains layer-oriented for compatibility, but enterprise execution now
    runs these phases as bounded-context vertical slices instead of one broad pass
    across every domain at once.
    """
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


# Frontend multi-phase configuration - 7 compatibility phases with domain-sliced execution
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

# Backend multi-phase configuration - legacy layers executed via domain slices when available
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

# Domain-first orchestration configuration.
# The legacy backend/frontend phases remain available as implementation detail,
# but the workflow now has an explicit domain dependency graph to execute against.
DOMAIN_PHASES_CONFIG = {
    DomainPhase.PLATFORM_FOUNDATION: {
        "name": "Platform Foundation",
        "description": "Foundation, contracts, storage, search, queues, and runtime shell.",
        "dependencies": [],
        "legacy_backend_phases": ["project_setup", "database", "integration"],
        "legacy_frontend_phases": ["project_setup", "architecture", "ui_components", "layout"],
    },
    DomainPhase.AUTH_IDENTITY: {
        "name": "Auth & Identity",
        "description": "Authentication, profile, credential lifecycle, and OAuth adapters.",
        "dependencies": [DomainPhase.PLATFORM_FOUNDATION],
        "legacy_backend_phases": ["models", "routes", "controllers", "services", "security", "integration"],
        "legacy_frontend_phases": ["pages_auth", "styling_integration"],
    },
    DomainPhase.ORG_RBAC: {
        "name": "Organizations & RBAC",
        "description": "Organizations, memberships, team topology, roles, and permissions.",
        "dependencies": [DomainPhase.AUTH_IDENTITY],
        "legacy_backend_phases": ["models", "routes", "controllers", "services", "security"],
        "legacy_frontend_phases": ["architecture", "layout", "pages_auth", "pages_core"],
    },
    DomainPhase.PROJECTS_WORKFLOWS: {
        "name": "Projects & Workflows",
        "description": "Projects, boards, workflows, sprints, and planning lifecycle.",
        "dependencies": [DomainPhase.ORG_RBAC],
        "legacy_backend_phases": ["models", "routes", "controllers", "services", "integration"],
        "legacy_frontend_phases": ["pages_core", "styling_integration"],
    },
    DomainPhase.TASKS_EXECUTION: {
        "name": "Tasks & Execution",
        "description": "Tasks, dependencies, attachments, comments, and time tracking.",
        "dependencies": [DomainPhase.PROJECTS_WORKFLOWS],
        "legacy_backend_phases": ["models", "routes", "controllers", "services", "integration"],
        "legacy_frontend_phases": ["pages_core", "styling_integration"],
    },
    DomainPhase.COMMUNICATION_REALTIME: {
        "name": "Communication & Realtime",
        "description": "Chat, presence, websocket delivery, and WebRTC signaling.",
        "dependencies": [DomainPhase.AUTH_IDENTITY, DomainPhase.ORG_RBAC, DomainPhase.TASKS_EXECUTION],
        "legacy_backend_phases": ["routes", "controllers", "services", "integration"],
        "legacy_frontend_phases": ["pages_core", "styling_integration"],
    },
    DomainPhase.NOTIFICATIONS_INTEGRATIONS: {
        "name": "Notifications & Integrations",
        "description": "Notification delivery pipelines and third-party integration adapters.",
        "dependencies": [DomainPhase.TASKS_EXECUTION, DomainPhase.COMMUNICATION_REALTIME],
        "legacy_backend_phases": ["routes", "controllers", "services", "middleware", "integration"],
        "legacy_frontend_phases": ["pages_core", "styling_integration"],
    },
    DomainPhase.ANALYTICS_REPORTING: {
        "name": "Analytics & Reporting",
        "description": "Analytics aggregates, reporting APIs, and export surfaces.",
        "dependencies": [DomainPhase.PROJECTS_WORKFLOWS, DomainPhase.TASKS_EXECUTION],
        "legacy_backend_phases": ["routes", "controllers", "services", "integration"],
        "legacy_frontend_phases": ["pages_core", "styling_integration"],
    },
    DomainPhase.ADMIN_BILLING: {
        "name": "Admin & Billing",
        "description": "Admin controls, audit logging, subscriptions, and Stripe integration.",
        "dependencies": [DomainPhase.ORG_RBAC, DomainPhase.ANALYTICS_REPORTING],
        "legacy_backend_phases": ["routes", "controllers", "services", "security", "integration"],
        "legacy_frontend_phases": ["pages_core", "styling_integration"],
    },
    DomainPhase.EXPERIENCE_ACCESSIBILITY: {
        "name": "Experience & Accessibility",
        "description": "Theming, preferences, i18n, shortcuts, and accessibility polish.",
        "dependencies": [DomainPhase.PLATFORM_FOUNDATION, DomainPhase.AUTH_IDENTITY],
        "legacy_backend_phases": ["integration"],
        "legacy_frontend_phases": ["ui_components", "layout", "styling_integration"],
    },
}

# Testing multi-phase configuration
# NOTE: max_tokens values set to 16000 to prevent truncation issues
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
# NOTE: max_tokens values increased for thinking models (e.g., GLM-5)
REVIEW_PHASES_CONFIG = {
    ReviewPhase.SECURITY_REVIEW: {
        "name": "Security Review",
        "description": "Check for security vulnerabilities",
        "max_tokens": 8000,  # Increased from 4000
        "temperature": 0.0,
        "checks": ["sql_injection", "xss", "csrf", "auth_bypass", "sensitive_data"]
    },
    ReviewPhase.PERFORMANCE_REVIEW: {
        "name": "Performance Review",
        "description": "Check for performance optimizations",
        "max_tokens": 8000,  # Increased from 4000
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


def get_domain_phase_sequence(required_domains: Optional[List[str]] = None) -> List[DomainPhase]:
    """Return the dependency-ordered domain phase sequence."""
    if not required_domains:
        return [DomainPhase(domain_key) for domain_key in DOMAIN_PHASE_ORDER]
    required_set = set(required_domains)
    return [DomainPhase(domain_key) for domain_key in DOMAIN_PHASE_ORDER if domain_key in required_set]


# Define valid state transitions for the workflow state machine
VALID_STATE_TRANSITIONS: Dict[WorkflowState, List[WorkflowState]] = {
    WorkflowState.IDLE: [WorkflowState.PLANNING, WorkflowState.REQUIREMENT_ANALYSIS],
    WorkflowState.REQUIREMENT_ANALYSIS: [WorkflowState.COMPETITIVE_RESEARCH, WorkflowState.PLANNING],
    WorkflowState.COMPETITIVE_RESEARCH: [WorkflowState.PLANNING],
    WorkflowState.PLANNING: [WorkflowState.ARCHITECTURE],
    WorkflowState.ARCHITECTURE: [WorkflowState.DESIGN_RESEARCH],
    WorkflowState.DESIGN_RESEARCH: [WorkflowState.BACKEND_CODING],
    WorkflowState.BACKEND_CODING: [WorkflowState.FRONTEND_CODING],
    WorkflowState.FRONTEND_CODING: [WorkflowState.CODE_VALIDATION],  # NEW: Go to validation before testing
    WorkflowState.CODE_VALIDATION: [WorkflowState.TESTING, WorkflowState.FRONTEND_CODING],  # Can go back to fix
    WorkflowState.TESTING: [WorkflowState.BUG_ANALYSIS, WorkflowState.VERIFICATION],
    WorkflowState.BUG_ANALYSIS: [WorkflowState.FIX_PLANNING],
    WorkflowState.FIX_PLANNING: [WorkflowState.FIXING],
    WorkflowState.FIXING: [WorkflowState.TESTING],
    WorkflowState.VERIFICATION: [WorkflowState.COMPLETE],
    WorkflowState.COMPLETE: [],
    WorkflowState.FAILED: []
}

# Define valid rollback states for each state
VALID_ROLLBACK_STATES: Dict[WorkflowState, List[WorkflowState]] = {
    WorkflowState.PLANNING: [WorkflowState.IDLE],
    WorkflowState.ARCHITECTURE: [WorkflowState.PLANNING],
    WorkflowState.DESIGN_RESEARCH: [WorkflowState.ARCHITECTURE],
    WorkflowState.BACKEND_CODING: [WorkflowState.DESIGN_RESEARCH],
    WorkflowState.FRONTEND_CODING: [WorkflowState.BACKEND_CODING],
    WorkflowState.CODE_VALIDATION: [WorkflowState.FRONTEND_CODING],
    WorkflowState.TESTING: [WorkflowState.CODE_VALIDATION],
    WorkflowState.BUG_ANALYSIS: [WorkflowState.TESTING],
    WorkflowState.FIX_PLANNING: [WorkflowState.BUG_ANALYSIS],
    WorkflowState.FIXING: [WorkflowState.FIX_PLANNING],
    WorkflowState.VERIFICATION: [WorkflowState.TESTING, WorkflowState.FIXING]
}


def is_valid_transition(from_state: WorkflowState, to_state: WorkflowState) -> bool:
    """
    Validate if a state transition is allowed
    
    Args:
        from_state: Current state
        to_state: Target state
        
    Returns:
        True if transition is valid, False otherwise
    """
    # Allow transitions to FAILED state from any state
    if to_state == WorkflowState.FAILED:
        return True
    
    # Check if transition is in valid transitions
    return to_state in VALID_STATE_TRANSITIONS.get(from_state, [])


def get_valid_transitions(from_state: WorkflowState) -> List[WorkflowState]:
    """
    Get list of valid target states from a given state
    
    Args:
        from_state: Current state
        
    Returns:
        List of valid target states
    """
    return VALID_STATE_TRANSITIONS.get(from_state, [])


def get_valid_rollback_states(current_state: WorkflowState) -> List[WorkflowState]:
    """
    Get list of states that can be rolled back to from current state
    
    Args:
        current_state: Current workflow state
        
    Returns:
        List of valid rollback target states
    """
    return VALID_ROLLBACK_STATES.get(current_state, [])


def get_resume_phase(state: WorkflowState, project_scope: Dict) -> str:
    """
    Determine which phase to resume from based on current state
    
    Args:
        state: Current workflow state
        project_scope: Project scope dict with needs_backend, needs_frontend keys
        
    Returns:
        Phase name to resume from
    """
    # Map states to the next phase to execute
    state_to_phase = {
        WorkflowState.PLANNING: "ARCHITECTURE",
        WorkflowState.ARCHITECTURE: "DESIGN_RESEARCH",
        WorkflowState.SEARCH_ARCHITECTURE: "DESIGN_RESEARCH",
        WorkflowState.DESIGN_RESEARCH: "BACKEND_CODING" if project_scope.get('needs_backend') else "FRONTEND_CODING",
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
    
    return state_to_phase.get(state, "UNKNOWN")


class StateHistoryEntry:
    """Represents a single state transition in the workflow history"""
    
    def __init__(
        self,
        from_state: WorkflowState,
        to_state: WorkflowState,
        confidence: float = 0.0,
        timestamp: Optional[str] = None
    ):
        self.from_state = from_state
        self.to_state = to_state
        self.confidence = confidence
        self.timestamp = timestamp or self._get_timestamp()
    
    def _get_timestamp(self) -> str:
        """Get current timestamp in ISO format"""
        from datetime import datetime
        return datetime.now().isoformat()
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for serialization"""
        return {
            "timestamp": self.timestamp,
            "from_state": self.from_state.value,
            "to_state": self.to_state.value,
            "confidence": self.confidence
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'StateHistoryEntry':
        """Create from dictionary"""
        return cls(
            from_state=WorkflowState(data["from_state"]),
            to_state=WorkflowState(data["to_state"]),
            confidence=data.get("confidence", 0.0),
            timestamp=data.get("timestamp")
        )


class WorkflowStateMachine:
    """
    Manages workflow state transitions with validation and history tracking.
    
    This class encapsulates all state machine logic for the workflow,
    providing thread-safe state management and transition validation.
    """
    
    def __init__(self, initial_state: WorkflowState = WorkflowState.IDLE):
        self._state = initial_state
        self._state_history: List[StateHistoryEntry] = []
        self._confidence_history: List[float] = []
        
        # Thread safety
        import threading
        self._lock = threading.RLock()
    
    @property
    def state(self) -> WorkflowState:
        """Get current state (thread-safe)"""
        with self._lock:
            return self._state
    
    @state.setter
    def state(self, value: WorkflowState):
        """Set state directly (use transition_for for validated transitions)"""
        with self._lock:
            self._state = value
    
    @property
    def state_history(self) -> List[Dict]:
        """Get state history as list of dicts"""
        with self._lock:
            return [entry.to_dict() for entry in self._state_history]
    
    @property
    def confidence_history(self) -> List[float]:
        """Get confidence history"""
        with self._lock:
            return list(self._confidence_history)
    
    def transition_to(
        self,
        to_state: WorkflowState,
        confidence: float = 0.0,
        validate: bool = True
    ) -> bool:
        """
        Transition to a new state with optional validation.
        
        Args:
            to_state: Target state
            confidence: Confidence score for this transition
            validate: Whether to validate the transition
            
        Returns:
            True if transition succeeded, False otherwise
            
        Raises:
            WorkflowException: If validate=True and transition is invalid
        """
        with self._lock:
            from_state = self._state
            
            if validate:
                if not is_valid_transition(from_state, to_state):
                    raise WorkflowException(
                        f"Invalid state transition: {from_state.value} -> {to_state.value}"
                    )
            
            # Create history entry
            entry = StateHistoryEntry(from_state, to_state, confidence)
            self._state_history.append(entry)
            self._confidence_history.append(confidence)
            
            # Update state
            self._state = to_state
            
            return True
    
    def can_transition_to(self, to_state: WorkflowState) -> bool:
        """Check if transition to target state is valid"""
        with self._lock:
            return is_valid_transition(self._state, to_state)
    
    def get_valid_transitions(self) -> List[WorkflowState]:
        """Get list of valid target states from current state"""
        with self._lock:
            return get_valid_transitions(self._state)
    
    def can_rollback_to(self, target_state: WorkflowState) -> bool:
        """Check if rollback to target state is valid"""
        with self._lock:
            # Check if target state is in state history
            state_found = any(
                entry.to_state == target_state 
                for entry in self._state_history
            )
            
            if not state_found:
                return False
            
            return target_state in get_valid_rollback_states(self._state)
    
    def rollback_to(self, target_state: WorkflowState) -> bool:
        """
        Rollback workflow to a previous state.
        
        Args:
            target_state: The state to rollback to
            
        Returns:
            True if rollback was successful
        """
        with self._lock:
            if not self.can_rollback_to(target_state):
                return False
            
            # Remove state history entries after the target state
            new_history = []
            for entry in self._state_history:
                new_history.append(entry)
                if entry.to_state == target_state:
                    break
            
            self._state_history = new_history
            self._state = target_state
            
            return True
    
    def get_rollback_states(self) -> List[WorkflowState]:
        """Get list of states that can be rolled back to"""
        with self._lock:
            return get_valid_rollback_states(self._state)
    
    def detect_confidence_plateau(self, threshold: int = 3) -> bool:
        """
        Detect if confidence has stopped improving.
        
        Args:
            threshold: Number of recent tests to check
            
        Returns:
            True if confidence has plateaued
        """
        with self._lock:
            if len(self._confidence_history) < threshold:
                return False
            
            recent = self._confidence_history[-threshold:]
            
            # Check if improvements are minimal (< 5%)
            improvements = [
                recent[i+1] - recent[i]
                for i in range(len(recent)-1)
            ]
            
            return all(imp <= 0.05 for imp in improvements)
    
    def to_checkpoint(self) -> Dict:
        """Export state for checkpointing"""
        with self._lock:
            return {
                "state": self._state.value,
                "state_history": self.state_history,
                "confidence_history": self._confidence_history,
            }
    
    def from_checkpoint(self, data: Dict):
        """Restore state from checkpoint"""
        with self._lock:
            self._state = WorkflowState(data["state"])
            self._state_history = [
                StateHistoryEntry.from_dict(entry) 
                for entry in data.get("state_history", [])
            ]
            self._confidence_history = data.get("confidence_history", [])
