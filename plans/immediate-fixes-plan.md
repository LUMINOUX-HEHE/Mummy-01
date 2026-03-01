# Mummy Immediate Fixes Plan

**Created:** 2026-02-25  
**Purpose:** Detailed implementation plan for 5 critical fixes

---

## Overview

Based on analysis of the codebase and the generation analysis report, there are 5 critical issues that need immediate fixing:

1. Backend phase execution generates 0 files
2. Frontend agent prompts have inconsistent path prefixes
3. FileFixer path normalization needs frontend_subdir awareness
4. Fixer agent targets non-existent files
5. Phase success reporting incorrectly marks empty phases as successful

---

## Fix 1: Backend Phase Execution

### Problem

The backend phases (models, routes, controllers) report `success: true` but generate 0 files. Looking at the manifest:

| Phase | Success | Files Generated |
|-------|---------|-----------------|
| models | true | 0 |
| routes | true | 0 |
| controllers | true | 0 |
| services | true | 3 |

### Root Cause Analysis

Looking at [`mummy/workflow/backend_phases.py`](mummy/workflow/backend_phases.py:618) - the `_execute_phase` method:

1. The method calls the AI model and gets a response
2. It calls `_materialize_files(content)` to extract and write files
3. The `_materialize_files` method uses regex patterns to find file blocks

The issue is in the regex pattern matching. The AI may be outputting code in a format that doesn't match the expected patterns:

```python
# Pattern 1: Standard file markers
file_blocks = re.findall(
    r'```(?:[\w+-]+)?\n(?:<!--\s*File:\s*([^\n>]+)\s*-->|/\*\s*File:\s*([^\n]+)\s*\*/|(?://|#|--)\s*File:\s*([^\n]+))\n([\s\S]*?)```',
    content,
    re.IGNORECASE
)
```

### Solution

**File:** [`mummy/workflow/backend_phases.py`](mummy/workflow/backend_phases.py:1113)

1. **Add more robust file extraction patterns:**
   - Add support for `### File:` markdown headers
   - Add support for `filepath:` or `path:` labels
   - Add fallback to infer file paths from class/interface names

2. **Add debug logging:**
   - Log the raw AI response when no files are extracted
   - Log which patterns matched and which didn't

3. **Add validation after materialization:**
   - If `len(materialized) == 0`, log warning with first 500 chars of content
   - Attempt alternative extraction methods

### Implementation Steps

1. In `_materialize_files()` method, add additional regex patterns:
   ```python
   # Pattern 4: Markdown headers with file paths
   header_pattern = r'###\s+File:\s*([^\n]+)\n```[\w]*\n([\s\S]*?)```'
   
   # Pattern 5: File path in first comment line
   first_comment_pattern = r'```[\w]*\n//\s*([^\n]+\.(ts|js|json))\n([\s\S]*?)```'
   ```

2. Add debug logging when no files found:
   ```python
   if not materialized:
       print(f"[BACKEND] WARNING: No files extracted from {len(content)} char response")
       print(f"[BACKEND] First 500 chars: {content[:500]}")
   ```

3. Add validation in `_execute_phase()`:
   ```python
   if not materialized_files:
       return {
           "success": False,  # Changed from True
           "error": "No files were materialized from AI response",
           "content_length": len(content),
           "materialized_files": [],
           "phase": phase.value
       }
   ```

---

## Fix 2: Path Prefixes in Frontend Agent Prompts

### Problem

Some frontend agent prompts use `src/` prefix while others use `frontend/src/` prefix. This causes files to be created in wrong locations:

- Correct: `// File: frontend/src/App.tsx`
- Incorrect: `// File: src/App.jsx`

Files found at wrong location:
- [`projects/fullstack-app/src/lib/api.ts`](projects/fullstack-app/src/lib/api.ts) - should be in `frontend/src/lib/api.ts`
- [`projects/fullstack-app/src/pages/Login.tsx`](projects/fullstack-app/src/pages/Login.tsx) - should be in `frontend/src/pages/Login.tsx`

### Files to Update

| File | Lines to Fix |
|------|--------------|
| [`mummy/agents/frontend_pages_auth_prompt.txt`](mummy/agents/frontend_pages_auth_prompt.txt:150) | Line 150: `// File: src/hooks/useAuth.ts` → `// File: frontend/src/hooks/useAuth.ts` |
| [`mummy/agents/frontend_incremental_prompt.txt`](mummy/agents/frontend_incremental_prompt.txt:83) | Line 83: `// File: src/components/ui/Button.tsx` → `// File: frontend/src/components/ui/Button.tsx` |
| [`mummy/agents/frontend_coding_prompt.txt`](mummy/agents/frontend_coding_prompt.txt:1198) | Line 1198: `// File: src/App.jsx` → `// File: frontend/src/App.jsx` |

### Solution

Update all frontend agent prompts to consistently use `frontend/` prefix following the pattern established in other prompts like `frontend_architecture_prompt.txt` and `frontend_ui_components_prompt.txt`.

### Implementation Steps

1. Search for all occurrences of `// File: src/` in frontend prompt files
2. Replace with `// File: frontend/src/`
3. Also check for `# File: src/` and `/* File: src/` patterns

---

## Fix 3: FileFixer Path Normalization

### Problem

The FileFixer class has `_normalize_frontend_path()` method but it may not be applied consistently in all operations. The fixer might write files to wrong paths.

### Current Implementation

Looking at [`mummy/core/file_fixer.py`](mummy/core/file_fixer.py:166):

```python
def _normalize_frontend_path(self, file_path: str) -> str:
    # If already has frontend/ prefix, use as-is
    if normalized.startswith(f'{self.frontend_subdir}/'):
        return file_path
    
    # If starts with src/, prepend frontend subdir
    if normalized.startswith('src/'):
        return f"{self.frontend_subdir}/{normalized}"
```

### Issues Found

1. The normalization is only applied when `normalize_path=True` parameter is passed
2. Some methods may not pass this parameter
3. The `_is_frontend_file()` detection might miss some files

### Solution

1. **Make normalization the default** - All file operations should normalize by default
2. **Enhance `_is_frontend_file()` detection** - Add more patterns:
   ```python
   def _is_frontend_file(self, file_path: str) -> bool:
       # ... existing patterns ...
       
       # Add: React component patterns
       if re.search(r'\.(tsx|jsx)$', normalized):
           if not normalized.startswith(f'{self.backend_subdir}/'):
               return True
       
       # Add: Common frontend directories
       if any(dir in normalized for dir in ['components/', 'pages/', 'hooks/', 'styles/']):
           if not normalized.startswith(f'{self.backend_subdir}/'):
               return True
   ```

3. **Apply normalization in all write operations** - Ensure `write_file()`, `edit_file()`, and `apply_edit()` all normalize paths

### Implementation Steps

1. Update `_is_frontend_file()` to be more comprehensive
2. Ensure all public methods apply normalization by default
3. Add logging to show when paths are normalized

---

## Fix 4: Fixer Agent Validation

### Problem

The fixer agent attempted to fix files that don't exist:

| Target File | Problem |
|-------------|---------|
| `e2e_tests/auth_spec.ts` | File doesn't exist |
| `e2e_tests/project_spec.ts` | File doesn't exist |
| `e2e_tests/task_spec.ts` | File doesn't exist |

The actual test files are in `tests/e2e/` directory, not `e2e_tests/`.

### Root Cause

Looking at [`mummy/agents/fixer_prompt.txt`](mummy/agents/fixer_prompt.txt:1):

The fixer prompt doesn't instruct the agent to:
1. Validate file existence before attempting fixes
2. Use actual file paths from the error report
3. Distinguish between actual files and hallucinated paths

### Solution

Update the fixer prompt to add validation requirements:

```text
 =============================================================================
 PRE-FLIGHT VALIDATION - CRITICAL
 =============================================================================

 BEFORE attempting any fix, you MUST:

 1. **Verify file existence** - Use READ_FILE to confirm the file exists
 2. **Use exact paths from error report** - Do not invent or guess file paths
 3. **If file doesn't exist** - Skip the fix and log a warning

 Example validation flow:
 ```
 OPERATION: READ_FILE
 FILE: path/to/file.ts
 ```
 
 If the file doesn't exist, the system will return an error.
 Do NOT proceed with edits to non-existent files.
```

### Implementation Steps

1. Add pre-flight validation section to [`mummy/agents/fixer_prompt.txt`](mummy/agents/fixer_prompt.txt)
2. Update the error format to include verified file paths
3. Add instruction to skip fixes for non-existent files

---

## Fix 5: Phase Success Reporting

### Problem

Phases are marked `success: true` even when `files_generated: 0`:

```json
{
  "phases": {
    "models": {
      "success": true,
      "files_generated": 0
    }
  }
}
```

This is logically inconsistent - a phase that generates no files should not be considered successful.

### Root Cause

Looking at [`mummy/workflow/backend_phases.py`](mummy/workflow/backend_phases.py:670):

```python
return {
    "success": True,  # Always returns True!
    "content_length": len(content),
    "materialized_files": materialized_files,
    "files": files_content,
    "phase": phase.value
}
```

The success field is hardcoded to `True` regardless of whether files were generated.

### Solution

Update the return logic to check if files were actually generated:

```python
# Determine success based on files generated
phase_success = len(materialized_files) > 0

# For some phases, success might be acceptable with 0 files
# (e.g., middleware might be optional)
optional_phases = {BackendPhase.MIDDLEWARE}

if not phase_success and phase not in optional_phases:
    print(f"[BACKEND] WARNING: Phase {phase.value} generated 0 files")

return {
    "success": phase_success or phase in optional_phases,
    "content_length": len(content),
    "materialized_files": materialized_files,
    "files": files_content,
    "phase": phase.value,
    "error": None if phase_success else "No files were generated"
}
```

### Implementation Steps

1. Update `_execute_phase()` in [`mummy/workflow/backend_phases.py`](mummy/workflow/backend_phases.py:618)
2. Update `_execute_phase()` in [`mummy/workflow/frontend_phases.py`](mummy/workflow/frontend_phases.py:176)
3. Add logic to determine if phase is "optional" (can succeed with 0 files)
4. Update manifest generation to reflect actual success status

---

## Implementation Order

The fixes should be implemented in this order:

1. **Fix 5** (Phase success reporting) - This will help diagnose other issues by showing correct status
2. **Fix 1** (Backend phase execution) - This is the most critical functionality issue
3. **Fix 2** (Path prefixes) - This will prevent future file location issues
4. **Fix 3** (FileFixer normalization) - This ensures fixer writes to correct locations
5. **Fix 4** (Fixer validation) - This prevents fixer from wasting effort on non-existent files

---

## Testing Plan

After implementing fixes:

1. Run a fresh generation with a simple project
2. Verify backend files are generated in correct locations
3. Verify frontend files are in `frontend/` directory
4. Verify manifest shows correct success/failure status
5. Run fixer and verify it targets actual files

---

## Files to Modify

| File | Changes |
|------|---------|
| `mummy/workflow/backend_phases.py` | Fix 1, Fix 5 |
| `mummy/workflow/frontend_phases.py` | Fix 5 |
| `mummy/agents/frontend_pages_auth_prompt.txt` | Fix 2 |
| `mummy/agents/frontend_incremental_prompt.txt` | Fix 2 |
| `mummy/agents/frontend_coding_prompt.txt` | Fix 2 |
| `mummy/core/file_fixer.py` | Fix 3 |
| `mummy/agents/fixer_prompt.txt` | Fix 4 |
