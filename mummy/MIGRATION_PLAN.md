# MUMMY V1 to V2 Migration Plan

## Executive Summary

The MUMMY codebase currently maintains parallel implementations (V1 and V2) of core modules, creating significant maintenance burden and potential for inconsistency. This document outlines a phased migration strategy to consolidate to V2 modules while maintaining backward compatibility.

## ✅ Completed: Phase 1 - WorkflowState Unification

**Status:** COMPLETED (2026-02-17)

**Changes Made:**
1. ✅ Updated [`mummy/__init__.py`](mummy/__init__.py) to import `WorkflowState` from `core.types`
2. ✅ Added deprecation warnings to all V1 modules:
   - [`mummy/workflow_manager.py`](mummy/workflow_manager.py)
   - [`mummy/ai_interface.py`](mummy/ai_interface.py)
   - [`mummy/artifact_manager.py`](mummy/artifact_manager.py)
   - [`mummy/skills_manager.py`](mummy/skills_manager.py)
3. ✅ Converted `WorkflowState` in `workflow_manager.py` to an alias of `UnifiedWorkflowState`
4. ✅ Updated test files to use canonical imports from `core.types`

**Result:** Single source of truth for `WorkflowState` enum in [`mummy/core/types.py`](mummy/core/types.py:22)

---

## Current State Analysis

### Duplicate Modules

| V1 Module | Size | V2 Module | Size | Status |
|-----------|------|-----------|------|--------|
| `workflow_manager.py` | 245,866 chars | `core/workflow.py` | 28,600 chars | V2 is production-ready |
| `ai_interface.py` | 46,162 chars | `core/ai_interface_v2.py` | 44,032 chars | V2 is production-ready |
| `artifact_manager.py` | 42,202 chars | `core/artifact_manager_v2.py` | 37,102 chars | V2 is production-ready |
| `skills_manager.py` | 25,128 chars | `core/skills_manager_v2.py` | 34,748 chars | V2 is production-ready |

### Duplicate WorkflowState Enum

**Location 1:** [`mummy/workflow_manager.py:32-59`](mummy/workflow_manager.py:32)
- Marked as DEPRECATED in docstring
- Contains all states (synchronized with V2)

**Location 2:** [`mummy/core/types.py:22-55`](mummy/core/types.py:22)
- The unified/canonical version
- Used by V2 modules

**Current Bridge:**
- Converter function [`convert_to_unified_state()`](mummy/workflow_manager.py:62) exists
- V1 imports V2's `WorkflowState as UnifiedWorkflowState`

## Migration Strategy

### Phase 1: WorkflowState Unification (Immediate)

**Objective:** Eliminate the duplicate WorkflowState enum

**Actions:**
1. Update `mummy/__init__.py` to re-export WorkflowState from `core.types`
2. Add deprecation warning when importing WorkflowState from `workflow_manager`
3. Update all internal usages in `workflow_manager.py` to use `UnifiedWorkflowState`
4. Keep the local enum as an alias for backward compatibility

**Code Changes:**

```python
# mummy/__init__.py - Updated exports
from .core.types import WorkflowState  # Primary import
from .workflow_manager import WorkflowManager, WorkflowException

# Deprecated - will show warning
def __getattr__(name):
    if name == "WorkflowState":
        import warnings
        warnings.warn(
            "Importing WorkflowState from mummy is deprecated. "
            "Use 'from mummy.core.types import WorkflowState' instead.",
            DeprecationWarning,
            stacklevel=2
        )
        from .core.types import WorkflowState
        return WorkflowState
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
```

### Phase 2: Module Deprecation Warnings (Week 1-2)

**Objective:** Alert users of upcoming changes

**Actions:**
1. Add deprecation warnings to V1 module imports
2. Update documentation to recommend V2 imports
3. Create migration guide for external users

**Files to Update:**
- `mummy/ai_interface.py`
- `mummy/artifact_manager.py`
- `mummy/skills_manager.py`

### Phase 3: Internal Migration (Week 2-4)

**Objective:** Migrate internal code to use V2 modules

**Actions:**
1. Update `workflow_manager.py` to use V2 components internally
2. Create adapter classes if needed for compatibility
3. Ensure all tests pass with V2 implementations

**Key Integration Points:**
- `workflow_manager.py` imports from `ai_interface.py` - migrate to `core.ai_interface_v2`
- `workflow_manager.py` imports from `artifact_manager.py` - migrate to `core.artifact_manager_v2`
- `workflow_manager.py` imports from `skills_manager.py` - migrate to `core.skills_manager_v2`

### Phase 4: V1 Module Deprecation (Month 2-3)

**Objective:** Mark V1 modules as deprecated but functional

**Actions:**
1. Add `@deprecated` decorators to V1 classes
2. Update `mummy/__init__.py` to prefer V2 exports
3. Maintain backward compatibility layer

### Phase 5: V1 Removal (Month 4+)

**Objective:** Remove V1 modules entirely

**Actions:**
1. Remove V1 module files
2. Update all imports throughout codebase
3. Update documentation
4. Release as major version bump (2.0.0)

## Backward Compatibility Strategy

### Import Compatibility Layer

```python
# mummy/__init__.py
from .core.types import (
    WorkflowState,
    WorkflowException,
    # ... other types
)

# V1 compatibility - deprecated but functional
def __getattr__(name: str):
    """Lazy loading with deprecation warnings for V1 modules."""
    v1_mapping = {
        "WorkflowManager": (".workflow_manager", "WorkflowManager"),
        "ArtifactManager": (".artifact_manager", "ArtifactManager"),
        "AIInterface": (".ai_interface", "AIInterface"),
        "get_ai_interface": (".ai_interface", "get_ai_interface"),
    }
    
    if name in v1_mapping:
        import warnings
        import importlib
        module_path, class_name = v1_mapping[name]
        warnings.warn(
            f"{name} is deprecated. Use core module V2 implementations.",
            DeprecationWarning,
            stacklevel=2
        )
        module = importlib.import_module(module_path, package="mummy")
        return getattr(module, class_name)
    
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
```

## Risk Assessment

### High Risk Areas
1. **WorkflowManager** - 245KB of logic, central orchestrator
   - Mitigation: Extensive testing, phased migration
   
2. **External API consumers** - May depend on V1 imports
   - Mitigation: Deprecation warnings, migration guide

### Low Risk Areas
1. **WorkflowState enum** - Already synchronized
2. **V2 modules** - Already production-ready with tests

## Testing Strategy

### Pre-Migration Tests
- [ ] All existing tests pass
- [ ] V2 module tests pass independently
- [ ] Integration tests for V2 modules

### Migration Tests
- [ ] Import compatibility tests
- [ ] Deprecation warning tests
- [ ] Functionality parity tests

### Post-Migration Tests
- [ ] Full test suite passes
- [ ] Performance benchmarks match or exceed V1
- [ ] No regression in generated code quality

## Timeline

| Phase | Duration | Start | End |
|-------|----------|-------|-----|
| Phase 1: WorkflowState Unification | 1 day | Week 1 | Week 1 |
| Phase 2: Deprecation Warnings | 2 weeks | Week 1 | Week 2 |
| Phase 3: Internal Migration | 2 weeks | Week 2 | Week 4 |
| Phase 4: V1 Deprecation | 4 weeks | Week 5 | Week 8 |
| Phase 5: V1 Removal | 2 weeks | Week 9 | Week 10 |

## Success Criteria

1. **Code Reduction:** Eliminate ~350KB of duplicate code
2. **Maintenance:** Single source of truth for each component
3. **Performance:** V2 modules show improved performance
4. **Compatibility:** All existing workflows continue to function
5. **Documentation:** Complete migration guide available

## Appendix: File Reference

### Files to Modify
- `mummy/__init__.py` - Update exports
- `mummy/workflow_manager.py` - Migrate to V2 components
- `mummy/ai_interface.py` - Add deprecation
- `mummy/artifact_manager.py` - Add deprecation
- `mummy/skills_manager.py` - Add deprecation

### Files to Remove (Phase 5)
- `mummy/ai_interface.py` (after migration)
- `mummy/artifact_manager.py` (after migration)
- `mummy/skills_manager.py` (after migration)
- `mummy/workflow_manager.py` (after full V2 migration)

### Files to Keep
- `mummy/core/types.py` - Canonical type definitions
- `mummy/core/workflow.py` - V2 workflow engine
- `mummy/core/ai_interface_v2.py` - V2 AI interface
- `mummy/core/artifact_manager_v2.py` - V2 artifact manager
- `mummy/core/skills_manager_v2.py` - V2 skills manager