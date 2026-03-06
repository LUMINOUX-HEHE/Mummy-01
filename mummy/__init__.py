"""
MUMMY Package Initialization

This module provides backward-compatible imports while preferring V2 implementations.
For new code, import directly from mummy.core modules.
"""

import warnings

__version__ = "0.1.0"
__author__ = "MUMMY Team"

# ============================================================================
# Primary imports from V2 (core) modules
# ============================================================================

# Import unified WorkflowState from core/types.py (canonical source)
from .core.types import (
    WorkflowState,
    WorkflowException,
    AgentName,
    ProviderName,
    Result,
    PhaseResult,
    WorkflowMetrics,
    WorkflowResult,
    ProgressUpdate,
    ProgressCallback,
    MummyException,
)

# Import V2 implementations
from .core.cache import get_cache, CacheEntry
from .core.logging import get_logger, LogCategory

# Optimized workflow orchestrator (replaces deprecated WorkflowManager)
from .core.workflow_orchestrator import (
    WorkflowOrchestrator,
    WorkflowConfig,
    PhaseExecutor,
    PhaseConfig,
    PhaseContext,
    PhasePriority,
    ExecutionMode,
    get_orchestrator,
    reset_orchestrator,
)

# Optimized skills caching
from .core.skills_cache import (
    LRUCache,
    SkillsCache,
    get_skills_cache,
    reset_skills_cache,
)

# ============================================================================
# V1 imports for backward compatibility (with deprecation warnings)
# ============================================================================

def __getattr__(name: str):
    """
    Lazy loading with deprecation warnings for V1 modules.
    
    This allows backward compatibility while alerting users to migrate to V2.
    """
    v1_mapping = {
        # Redirect WorkflowManager to new orchestrator with deprecation warning
        "WorkflowManager": (".core.workflow_orchestrator", "WorkflowOrchestrator"),
        "ArtifactManager": (".artifact_manager", "ArtifactManager"),
        "AIInterface": (".ai_interface", "AIInterface"),
        "get_ai_interface": (".ai_interface", "get_ai_interface"),
        "SkillsManager": (".skills_manager", "SkillsManager"),
    }
    
    if name in v1_mapping:
        import importlib
        module_path, class_name = v1_mapping[name]
        warnings.warn(
            f"Importing {name} from mummy is deprecated. "
            f"Use 'from mummy.core.{module_path[1:].replace('.', '_v2' if 'manager' in module_path else '')}' "
            f"for V2 implementations.",
            DeprecationWarning,
            stacklevel=2
        )
        module = importlib.import_module(module_path, package="mummy")
        return getattr(module, class_name)
    
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


# ============================================================================
# Direct exports (for backward compatibility - prefer V2 imports)
# ============================================================================

# These are imported directly for backward compatibility
# but users should migrate to V2 modules
from .workflow_manager import WorkflowManager
from .artifact_manager import ArtifactManager
from .ai_interface import AIInterface, get_ai_interface

__all__ = [
    # V2 Types (preferred)
    "WorkflowState",
    "WorkflowException",
    "AgentName",
    "ProviderName",
    "Result",
    "PhaseResult",
    "WorkflowMetrics",
    "WorkflowResult",
    "ProgressUpdate",
    "ProgressCallback",
    "MummyException",
    # V2 Utilities (preferred)
    "get_cache",
    "CacheEntry",
    "get_logger",
    "LogCategory",
    # Optimized Workflow Orchestrator (NEW - replaces WorkflowManager)
    "WorkflowOrchestrator",
    "WorkflowConfig",
    "PhaseExecutor",
    "PhaseConfig",
    "PhaseContext",
    "PhasePriority",
    "ExecutionMode",
    "get_orchestrator",
    "reset_orchestrator",
    # Optimized Skills Caching (NEW)
    "LRUCache",
    "SkillsCache",
    "get_skills_cache",
    "reset_skills_cache",
    # V1 (deprecated but maintained for backward compatibility)
    "WorkflowManager",
    "ArtifactManager",
    "AIInterface",
    "get_ai_interface",
]
