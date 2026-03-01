# MUMMY Improvement Recommendations

**Analysis Date:** 2026-02-21  
**Analyzed Version:** Current workspace state

## Executive Summary

This document outlines improvements identified during a comprehensive scan of the MUMMY (Multi-Agent Autonomous Software Factory) codebase. The analysis revealed several areas requiring attention, ranging from critical bug fixes to architectural improvements.

---

## 🔴 Critical Issues

### 1. Invalid Fallback Model Configuration

**Location:** [`mummy/ai_interface.py:509-547`](mummy/ai_interface.py:509)

**Problem:** The fallback candidates list contains models that are no longer available or return 404 errors:
- `qwen/qwen-2.5-7b-instruct:free` - Returns 404 "No endpoints found"
- `google/gemma-3-27b-it:free` - Rate limited upstream
- `meta-llama/llama-3.2-3b-instruct:free` - Rate limited upstream

**Evidence from terminal:**
```
[AI] ERROR - OpenRouter API call failed for model qwen/qwen-2.5-7b-instruct:free:
[AI] ERROR - Error code: 404 - {'error': {'message': 'No endpoints found for qwen/qwen-2.5-7b-instruct:free.'
```

**Recommendation:**
```python
def _get_fallback_candidates(self, current_provider: str, current_model: str) -> List[Dict[str, str]]:
    candidates = []
    
    # Updated working OpenRouter models (Feb 2026)
    if "openrouter" in self.clients:
        # Use verified working models only
        candidates.append({"provider": "openrouter", "model": "meta-llama/llama-3.3-70b-instruct:free"})
        candidates.append({"provider": "openrouter", "model": "nousresearch/hermes-3-405b-instruct:free"})
        candidates.append({"provider": "openrouter", "model": "microsoft/phi-3-mini-128k-instruct:free"})
    
    # NVIDIA fallbacks (more reliable)
    if current_provider == "openrouter":
        candidates.append({"provider": "nvidia", "model": "meta/llama-3.1-405b-instruct"})
        candidates.append({"provider": "nvidia", "model": "z-ai/glm4.7"})
    
    return candidates
```

**Priority:** P0 - Immediate fix required

---

### 2. NVIDIA API 504 Gateway Timeout Handling

**Location:** [`mummy/ai_interface.py:968-1061`](mummy/ai_interface.py:968)

**Problem:** NVIDIA API calls are timing out with 504 errors, and the retry logic doesn't have adequate backoff for gateway timeouts.

**Evidence from terminal:**
```
[AI] NVIDIA API ERROR: Error code: 504
```

**Recommendation:**
1. Increase timeout for large token requests
2. Implement circuit breaker pattern for NVIDIA API
3. Add specific 504 handling with longer retry delays

```python
# Add to _call_with_retry method
if '504' in error_str:
    base_delay = max(base_delay, 10.0)  # At least 10 seconds for gateway timeouts
    # Consider switching to a different provider after 2 consecutive 504s
```

**Priority:** P0 - Immediate fix required

---

## 🟠 High Priority Issues

### 3. Incomplete V1 to V2 Migration

**Location:** Multiple files - see [`mummy/MIGRATION_PLAN.md`](mummy/MIGRATION_PLAN.md)

**Problem:** The codebase maintains parallel V1 and V2 implementations, causing:
- ~350KB of duplicate code
- Maintenance burden
- Potential inconsistency between versions
- Confusion for users

**Status:**
- ✅ Phase 1: WorkflowState Unification - COMPLETED
- ⏳ Phase 2: Module Deprecation Warnings - IN PROGRESS (warnings added)
- ❌ Phase 3: Internal Migration - NOT STARTED
- ❌ Phase 4: V1 Module Deprecation - NOT STARTED
- ❌ Phase 5: V1 Removal - NOT STARTED

**Recommendation:** Accelerate migration to V2 modules:
1. Prioritize migrating `workflow_manager.py` to use `core/workflow.py`
2. Update all internal imports to use V2 modules
3. Set a target date for V1 removal

**Priority:** P1 - Address within 2 weeks

---

### 4. Large File Sizes Impacting Maintainability

**Location:** [`mummy/workflow_manager.py`](mummy/workflow_manager.py) (277,769 chars / ~7,800 lines)

**Problem:** The workflow_manager.py file is extremely large, making it:
- Difficult to navigate and understand
- Slow to load in IDEs
- Prone to merge conflicts
- Hard to test in isolation

**Recommendation:** Split into smaller, focused modules:
```
mummy/core/
├── workflow/
│   ├── __init__.py
│   ├── engine.py          # Core workflow engine
│   ├── phases.py          # Phase definitions and configs
│   ├── frontend_phases.py # Frontend-specific phases
│   ├── backend_phases.py  # Backend-specific phases
│   ├── testing_phases.py  # Testing phases
│   └── recovery.py        # Checkpoint/recovery logic
```

**Priority:** P1 - Address within 2 weeks

---

### 5. Rate Limiting Coordination Issues

**Location:** [`mummy/ai_interface.py:377-395`](mummy/ai_interface.py:377)

**Problem:** Rate limiting is implemented per-provider but doesn't account for:
- Shared rate limits across models on the same provider
- Different rate limits for different tiers
- Upstream rate limits (OpenRouter providers)

**Evidence from terminal:**
```
[AI] ERROR - Error code: 429 - {'error': {'message': 'Provider returned error', 'code': 429, 
'metadata': {'raw': 'google/gemma-3-27b-it:free is temporarily rate-limited upstream...
```

**Recommendation:**
1. Implement provider-aware rate limiting
2. Add rate limit headers parsing for dynamic adjustment
3. Implement proactive backoff when approaching limits

**Priority:** P1 - Address within 2 weeks

---

## 🟡 Medium Priority Issues

### 6. Context Window Management

**Location:** [`mummy/ai_interface.py:624-682`](mummy/ai_interface.py:624)

**Problem:** Context window truncation is rudimentary:
- Uses character-based estimation (1 token ≈ 4 chars)
- Doesn't account for model-specific tokenizers
- Truncation may cut important context

**Recommendation:**
1. Use tiktoken for accurate token counting where available
2. Implement smart truncation that preserves structure
3. Add model-specific context limits configuration

```python
# Use tiktoken for accurate counting
try:
    import tiktoken
    encoding = tiktoken.encoding_for_model(model)
    actual_tokens = len(encoding.encode(text))
except ImportError:
    # Fallback to estimation
    actual_tokens = len(text) // 4
```

**Priority:** P2 - Address within 1 month

---

### 7. Skills Manager Caching Efficiency

**Location:** [`mummy/skills_manager.py:287-368`](mummy/skills_manager.py:287)

**Problem:** Skills are cached in memory but:
- No LRU eviction policy
- No size limit on cache
- Cache invalidation is manual only

**Recommendation:**
1. Implement LRU cache with size limit
2. Add TTL-based automatic invalidation
3. Consider disk-based caching for large skills

```python
from functools import lru_cache
from cachetools import TTLCache

class SkillsManager:
    def __init__(self, ...):
        # LRU cache with 100 items max, 1 hour TTL
        self._learned_skills_cache = TTLCache(maxsize=100, ttl=3600)
```

**Priority:** P2 - Address within 1 month

---

### 8. Configuration Validation Gaps

**Location:** [`mummy/config.yaml`](mummy/config.yaml) and [`mummy/config_validator.py`](mummy/config_validator.py)

**Problem:** Configuration validation doesn't check:
- Model availability on providers
- API key validity
- Deprecated model names

**Recommendation:**
1. Add startup validation for model availability
2. Implement API key validation check
3. Add deprecation warnings for outdated model names

**Priority:** P2 - Address within 1 month

---

## 🟢 Low Priority Issues

### 9. Logging Improvements

**Location:** Throughout codebase

**Problem:** Logging uses print statements instead of proper logging framework:
- No log levels
- No structured logging
- Difficult to filter and analyze

**Recommendation:**
1. Migrate to Python logging module
2. Add structured JSON logging option
3. Implement log level configuration

**Priority:** P3 - Address when convenient

---

### 10. Test Coverage Gaps

**Location:** [`mummy/test_*.py`](mummy/) files

**Problem:** Test files exist but coverage appears incomplete:
- No clear test coverage metrics
- Some test files are verification scripts rather than unit tests
- Missing integration tests for error scenarios

**Recommendation:**
1. Add pytest-cov for coverage tracking
2. Convert verification scripts to proper pytest tests
3. Add tests for error handling paths

**Priority:** P3 - Address when convenient

---

## 📊 Metrics Summary

| Category | Count | Priority |
|----------|-------|----------|
| Critical Issues | 2 | P0 |
| High Priority | 3 | P1 |
| Medium Priority | 3 | P2 |
| Low Priority | 2 | P3 |
| **Total** | **10** | - |

---

## 🔧 Quick Wins (Can be done immediately)

1. **Update fallback models** - Remove invalid model references
2. **Increase NVIDIA timeout** - Change from 600s to 900s for large requests
3. **Add model availability check** - Validate models at startup

---

## 📋 Recommended Action Plan

### Week 1
- [ ] Fix invalid fallback model configuration (Issue #1)
- [ ] Improve 504 timeout handling (Issue #2)
- [ ] Add startup model availability validation

### Week 2
- [ ] Begin V1 to V2 migration Phase 3 (Issue #3)
- [ ] Plan workflow_manager.py refactoring (Issue #4)

### Week 3-4
- [ ] Implement improved rate limiting (Issue #5)
- [ ] Continue V1 to V2 migration

### Month 2
- [ ] Implement accurate token counting (Issue #6)
- [ ] Improve skills caching (Issue #7)
- [ ] Add configuration validation (Issue #8)

---

## 📝 Notes

- The terminal output shows the system is actively running a fullstack-app generation
- Multiple API failures are occurring due to rate limits and invalid models
- The V2 core modules appear well-designed and production-ready
- The architecture is sound but needs the migration completed

---

*Generated by MUMMY Code Analysis*
