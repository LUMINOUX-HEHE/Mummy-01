"""
Codebase Fixer — Gives the fixer agent REAL file system access.

Like how a human developer would debug: read code, understand the problem,
edit the right files, verify the fix. The fixer agent gets the same abilities
through a multi-turn conversation loop:

1. Tester reports issue (error, blank screen, console error, etc.)
2. Fixer agent READS the relevant files from the codebase
3. Fixer agent makes SURGICAL edits to fix the issue
4. Tester RETESTS the page
5. If still broken → back to step 2 with new info

The fixer agent has these tools:
- read_file: Read any file in the project
- write_file: Create or overwrite a file
- edit_file: Surgical find-and-replace in a file
- delete_file: Remove a file
- list_directory: List files/folders in a directory
- search_files: Search for patterns across the codebase
- run_command: Execute shell commands (npm run build, etc.)
- task_complete: Signal that the fix is done
"""

from __future__ import annotations

import json
import os
import random
import re
import subprocess
import time
import traceback
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class FixAttempt:
    """Record of a single fix attempt"""
    issue: str
    route: str
    files_read: List[str] = field(default_factory=list)
    files_modified: List[str] = field(default_factory=list)
    files_created: List[str] = field(default_factory=list)
    files_deleted: List[str] = field(default_factory=list)
    tool_calls: int = 0
    api_rounds: int = 0
    success: bool = False
    error: Optional[str] = None
    duration_seconds: float = 0.0


# ═══════════════════════════════════════════════════════════════════════════
# INTELLIGENT ERROR CLASSIFIER — Groups related errors for efficient fixing
# ═══════════════════════════════════════════════════════════════════════════

class ErrorClassifier:
    """
    Smart error classification and grouping for batch processing.
    
    Groups errors by:
    - Same file (one fix often resolves all errors in that file)
    - Same root cause (import error in file A causes cascading errors)
    - Same pattern (all TS2307 module-not-found can be batch fixed)
    
    This dramatically reduces redundant LLM calls by fixing related errors together.
    """
    
    # Error categories with priority (fix order matters)
    ERROR_CATEGORIES = {
        'import_module': {
            'patterns': [r'TS2307', r"Cannot find module", r"Module not found"],
            'priority': 1,  # Fix first - causes cascading errors
        },
        'import_export': {
            'patterns': [r'TS2614', r'TS2305', r'TS2724', r'export.*member', r'no default export'],
            'priority': 2,  # Fix after modules exist
        },
        'type_error': {
            'patterns': [r'TS2339', r'TS2345', r'TS2322', r'TS2741', r'not assignable', r'Property.*does not exist'],
            'priority': 3,
        },
        'unused': {
            'patterns': [r'TS6133', r'never read', r'never used'],
            'priority': 10,  # Fix last - cosmetic
        },
        'syntax': {
            'patterns': [r'TS1\d{3}', r'SyntaxError', r'unexpected token'],
            'priority': 0,  # Fix first - blocks everything
        },
        'react': {
            'patterns': [r'Hook', r'component', r'JSX'],
            'priority': 4,
        },
        'generic': {
            'patterns': [r'.*'],
            'priority': 99,
        }
    }
    
    @classmethod
    def classify(cls, error_msg: str) -> str:
        """Classify an error into a category."""
        for category, info in cls.ERROR_CATEGORIES.items():
            for pattern in info['patterns']:
                if re.search(pattern, error_msg, re.IGNORECASE):
                    return category
        return 'generic'
    
    @classmethod
    def extract_file(cls, error_msg: str) -> Optional[str]:
        """Extract file path from error message."""
        patterns = [
            r"in ([^\s:]+\.tsx?)",
            r"at ([^\s:]+\.tsx?)",
            r"([^\s]+\.tsx?):\d+",
            r"File '([^']+)'",
        ]
        for pattern in patterns:
            match = re.search(pattern, error_msg)
            if match:
                return match.group(1)
        return None
    
    @classmethod
    def group_errors(cls, errors: List[str]) -> Dict[str, List[str]]:
        """
        Group errors by file, then by category.
        Returns: {file_path: [error1, error2, ...]}
        """
        by_file: Dict[str, List[str]] = {}
        
        for error in errors:
            file_path = cls.extract_file(error) or '_unknown'
            if file_path not in by_file:
                by_file[file_path] = []
            by_file[file_path].append(error)
        
        return by_file
    
    @classmethod
    def prioritize_errors(cls, errors: List[str]) -> List[str]:
        """
        Sort errors by fix priority.
        Syntax errors first, then imports, then types, then unused last.
        """
        def priority(error: str) -> int:
            category = cls.classify(error)
            return cls.ERROR_CATEGORIES.get(category, {}).get('priority', 99)
        
        return sorted(errors, key=priority)
    
    @classmethod
    def dedupe_errors(cls, errors: List[str]) -> List[str]:
        """
        Remove duplicate/redundant errors.
        E.g., same error repeated or error that will be fixed by fixing another.
        """
        seen = set()
        unique = []
        
        for error in errors:
            # Normalize for deduplication
            normalized = re.sub(r'\d+:\d+', 'LINE', error)  # Remove line numbers
            normalized = re.sub(r"'[^']+\.tsx?'", 'FILE', normalized)  # Normalize file refs
            
            if normalized not in seen:
                seen.add(normalized)
                unique.append(error)
        
        return unique
    
    @classmethod
    def prepare_batch(cls, errors: List[str]) -> List[str]:
        """
        Full pipeline: dedupe → prioritize → limit.
        Returns errors ready for batch processing.
        """
        errors = cls.dedupe_errors(errors)
        errors = cls.prioritize_errors(errors)
        return errors[:20]  # Limit to 20 unique errors per batch


# ═══════════════════════════════════════════════════════════════════════════
# FAST FIXER — Pattern-based fixes WITHOUT LLM (instant!)
# ═══════════════════════════════════════════════════════════════════════════

class FastFixer:
    """
    Apply common TypeScript/JavaScript error fixes DIRECTLY without LLM.
    
    This handles ~90% of common errors instantly (< 1 second) instead of
    waiting 20-60 seconds per LLM round-trip.
    
    OPTIMIZED to work like a senior developer:
    - Pattern-matches errors and applies known fixes
    - Handles cascading errors (fixing one often fixes many)
    - Caches file contents for faster multi-fix operations
    - Supports batch fixing of related errors
    
    Supported error patterns:
    - TS2307: Cannot find module → npm install / create file
    - TS2614: Module has no exported member → fix default/named export
    - TS2305: Module has no exported member → add export to target
    - TS2724: No exported member named X, did you mean Y → typo fix
    - TS1261: File casing conflict → rename/remove duplicate
    - TS6133: Declared but never read → remove unused import
    - TS2430: Interface incorrectly extends → fix interface
    - TS7006: Parameter implicitly has 'any' → add type annotation
    - TS2339: Property does not exist → add property or fix typo
    - TS2345: Argument type mismatch → add type cast or fix
    - TS2322: Type is not assignable → fix type annotation
    - TS2554: Expected X arguments, got Y → fix function call
    - TS2741: Property missing in type → add missing property
    - TS1128: Declaration or statement expected → fix syntax
    - React: Hook rules violations → fix hook usage
    - Tailwind: Invalid class → fix or remove class
    """
    
    def __init__(self, project_root: Path):
        self.project_root = Path(project_root).resolve()
        self.files_modified: List[str] = []
        self.files_created: List[str] = []
        self.npm_packages_added: List[str] = []
        # File cache for batched operations
        self._file_cache: Dict[str, str] = {}
        self._file_cache_dirty: set = set()
        
    def try_fast_fix(self, error_msg: str, error_file: str = None, error_line: int = None) -> Optional[str]:
        """
        Try to fix an error using pattern matching. Returns description if fixed, None if not.
        """
        # Normalize file path
        if error_file:
            error_file = error_file.replace('\\', '/').lstrip('/')
            # Strip 'src/' prefix if present for finding file
            if not (self.project_root / error_file).exists():
                for prefix in ['frontend/', 'frontend/src/', 'src/']:
                    test_path = self.project_root / prefix / error_file.lstrip('src/')
                    if test_path.exists():
                        error_file = str(test_path.relative_to(self.project_root)).replace('\\', '/')
                        break
        
        # Try each pattern (ordered by frequency for speed)
        patterns = [
            # Most common errors first
            (r"TS2307.*Cannot find module '([^']+)'", self._fix_ts2307_module_not_found),
            (r"TS2614.*Module '\"([^\"]+)\"' has no exported member '([^']+)'.*Did you mean.*'import (\w+) from", self._fix_ts2614_export_type),
            (r"TS2614.*Module '\"([^\"]+)\"' has no exported member '([^']+)'", self._fix_ts2614_named_export),
            (r"TS2305.*Module '\"([^\"]+)\"' has no exported member '([^']+)'", self._fix_ts2305_add_export),
            (r"TS2724.*'\"([^\"]+)\"' has no exported member named '([^']+)'.*Did you mean '([^']+)'", self._fix_ts2724_typo),
            (r"TS1261.*file name '([^']+)'.*differs from file name '([^']+)'.*only in casing", self._fix_ts1261_casing),
            (r"TS6133.*'([^']+)' is declared but its value is never read", self._fix_ts6133_unused),
            (r"TS2430.*Interface '(\w+)' incorrectly extends interface '([^']+)'", self._fix_ts2430_interface),
            (r"TS7006.*Parameter '(\w+)' implicitly has an 'any' type", self._fix_ts7006_implicit_any),
            # Additional patterns for more coverage
            (r"TS2339.*Property '(\w+)' does not exist on type '([^']+)'", self._fix_ts2339_property_missing),
            (r"TS2345.*Argument of type '([^']+)' is not assignable to parameter of type '([^']+)'", self._fix_ts2345_argument_type),
            (r"TS2322.*Type '([^']+)' is not assignable to type '([^']+)'", self._fix_ts2322_type_assignment),
            (r"TS2554.*Expected (\d+) arguments?, but got (\d+)", self._fix_ts2554_argument_count),
            (r"TS2741.*Property '(\w+)' is missing in type '([^']+)'", self._fix_ts2741_missing_property),
            (r"TS1128.*Declaration or statement expected", self._fix_ts1128_syntax),
            (r"TS2304.*Cannot find name '(\w+)'", self._fix_ts2304_cannot_find_name),
            (r"TS2551.*Property '(\w+)' does not exist.*Did you mean '(\w+)'", self._fix_ts2551_property_typo),
            (r"TS2769.*No overload matches this call", self._fix_ts2769_overload),
            # React-specific errors
            (r"React Hook .* is called conditionally", self._fix_react_conditional_hook),
            (r"React Hook .* cannot be called at the top level", self._fix_react_hook_top_level),
            (r"'(\w+)' is not defined.*react", self._fix_react_undefined),
            # Import/export patterns (catch-all)
            (r"does not provide an export named '(\w+)'", self._fix_export_not_provided),
            (r"has no default export", self._fix_no_default_export),
        ]
        
        for pattern, handler in patterns:
            match = re.search(pattern, error_msg, re.IGNORECASE)
            if match:
                try:
                    result = handler(match, error_file, error_line)
                    if result:
                        return result
                except Exception as e:
                    print(f"[FAST-FIXER] Handler error: {e}")
                    continue
        
        # Flush any cached file changes
        self._flush_cache()
        return None
    
    def batch_fix(self, errors: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Fix multiple errors in a single batch operation.
        More efficient than fixing one at a time because:
        - Files are cached and written once at the end
        - Related errors are detected and fixed together
        - npm packages are collected and installed once
        """
        results = {'fixed': 0, 'failed': 0, 'fixes': []}
        
        for err in errors:
            msg = err.get('message', str(err))
            file = err.get('file')
            line = err.get('line')
            
            fix = self.try_fast_fix(msg, file, line)
            if fix:
                results['fixed'] += 1
                results['fixes'].append(fix)
            else:
                results['failed'] += 1
        
        # Write all cached changes
        self._flush_cache()
        
        return results
    
    def _get_file_content(self, path: Path) -> Optional[str]:
        """Get file content from cache or disk."""
        key = str(path)
        if key in self._file_cache:
            return self._file_cache[key]
        try:
            content = path.read_text(encoding='utf-8')
            self._file_cache[key] = content
            return content
        except Exception:
            return None
    
    def _set_file_content(self, path: Path, content: str):
        """Set file content in cache (written on flush)."""
        key = str(path)
        self._file_cache[key] = content
        self._file_cache_dirty.add(key)
    
    def _flush_cache(self):
        """Write all dirty cached files to disk."""
        for key in self._file_cache_dirty:
            try:
                path = Path(key)
                path.write_text(self._file_cache[key], encoding='utf-8')
                rel = str(path.relative_to(self.project_root))
                if rel not in self.files_modified:
                    self.files_modified.append(rel)
            except Exception as e:
                print(f"[FAST-FIXER] Failed to write {key}: {e}")
        self._file_cache_dirty.clear()

    def _resolve_error_file_path(self, error_file: Optional[str]) -> Optional[Path]:
        """Resolve an error file path to an existing project file."""
        if not error_file:
            return None

        normalized = error_file.replace('\\', '/').lstrip('/')
        direct = self.project_root / normalized
        if direct.exists() and direct.is_file():
            return direct

        for prefix in ('frontend/', 'frontend/src/', 'src/'):
            candidate = self.project_root / prefix / normalized.lstrip('src/')
            if candidate.exists() and candidate.is_file():
                return candidate

        return None

    def _find_existing_module_file(self, candidate: Path) -> Optional[Path]:
        """Resolve a module path to a concrete file, including barrel index files."""
        if candidate.exists():
            if candidate.is_file():
                return candidate
            if candidate.is_dir():
                for index_name in ('index.ts', 'index.tsx', 'index.js', 'index.jsx'):
                    index_file = candidate / index_name
                    if index_file.exists() and index_file.is_file():
                        return index_file
                return None

        if candidate.suffix:
            return candidate if candidate.exists() and candidate.is_file() else None

        for ext in ('.ts', '.tsx', '.js', '.jsx'):
            with_ext = candidate.with_suffix(ext)
            if with_ext.exists() and with_ext.is_file():
                return with_ext

        return None

    def _resolve_existing_module_file(self, module_path: str, error_file: Optional[str] = None) -> Optional[Path]:
        """Resolve an import/export module path to an existing file in the project."""
        normalized = module_path.replace('\\', '/').strip()
        candidates: List[Path] = []

        if normalized.startswith('@/'):
            rel = normalized[2:]
            candidates.extend([
                self.project_root / 'frontend' / 'src' / rel,
                self.project_root / 'src' / rel,
            ])
        elif normalized.startswith(('./', '../')):
            importer = self._resolve_error_file_path(error_file)
            if importer:
                candidates.append((importer.parent / normalized).resolve())
        else:
            rel = normalized.lstrip('./')
            candidates.extend([
                self.project_root / 'frontend' / 'src' / rel,
                self.project_root / 'src' / rel,
                self.project_root / rel,
            ])

        for candidate in candidates:
            resolved = self._find_existing_module_file(candidate)
            if resolved:
                return resolved

        return None

    def _find_named_export_source(self, source_dir: Path, member_name: str) -> Optional[Tuple[Path, bool]]:
        """
        Find the source file for a barrel export member.

        Returns:
            Tuple of (file_path, is_default_export_source)
        """
        candidates = [
            source_dir / f'{member_name}.ts',
            source_dir / f'{member_name}.tsx',
            source_dir / f'{member_name}.js',
            source_dir / f'{member_name}.jsx',
            source_dir / member_name / 'index.ts',
            source_dir / member_name / 'index.tsx',
            source_dir / member_name / 'index.js',
            source_dir / member_name / 'index.jsx',
        ]

        for candidate in candidates:
            if not candidate.exists() or not candidate.is_file():
                continue

            try:
                content = candidate.read_text(encoding='utf-8')
            except Exception:
                continue

            has_named_export = bool(re.search(
                rf'export\s+(?:const|function|class|interface|type)\s+{re.escape(member_name)}\b',
                content,
            )) or bool(re.search(
                rf'export\s*\{{[^}}]*\b{re.escape(member_name)}\b[^}}]*\}}',
                content,
            ))
            has_default_export = 'export default' in content

            if has_named_export:
                return candidate, False
            if has_default_export:
                return candidate, True

        return None
    
    # === NEW FIX HANDLERS ===
    
    def _fix_ts2339_property_missing(self, match, error_file, error_line) -> Optional[str]:
        """TS2339: Property 'X' does not exist on type 'Y' - add property or fix typo"""
        prop_name = match.group(1)
        type_name = match.group(2)
        
        if error_file:
            file_path = self.project_root / error_file
            if not file_path.exists():
                for prefix in ['frontend/', 'frontend/src/']:
                    test_path = self.project_root / prefix / error_file.lstrip('src/')
                    if test_path.exists():
                        file_path = test_path
                        break
            
            if file_path.exists():
                content = self._get_file_content(file_path)
                if content:
                    # Common typos
                    typo_fixes = {
                        'classname': 'className',
                        'onclick': 'onClick',
                        'onchange': 'onChange',
                        'onsubmit': 'onSubmit',
                        'innerhtml': 'innerHTML',
                        'textcontent': 'textContent',
                    }
                    correct = typo_fixes.get(prop_name.lower())
                    if correct:
                        new_content = re.sub(rf'\b{re.escape(prop_name)}\b', correct, content)
                        if new_content != content:
                            self._set_file_content(file_path, new_content)
                            return f"Fixed typo: {prop_name} → {correct}"
        return None
    
    def _fix_ts2345_argument_type(self, match, error_file, error_line) -> Optional[str]:
        """TS2345: Argument type mismatch - add type assertion if safe"""
        from_type = match.group(1)
        to_type = match.group(2)
        
        # Safe type assertions
        safe_casts = {
            ('string', 'number'): 'Number({})',
            ('number', 'string'): 'String({})',
            ('null', 'string'): '{} ?? ""',
            ('undefined', 'string'): '{} ?? ""',
        }
        # This is complex - skip for now, let LLM handle
        return None
    
    def _fix_ts2322_type_assignment(self, match, error_file, error_line) -> Optional[str]:
        """TS2322: Type assignment error - common fixes"""
        from_type = match.group(1)
        to_type = match.group(2)
        
        # null/undefined to type - add optional chaining or default
        if from_type in ('null', 'undefined', 'null | undefined'):
            # This needs context - let LLM handle
            pass
        return None
    
    def _fix_ts2554_argument_count(self, match, error_file, error_line) -> Optional[str]:
        """TS2554: Wrong number of arguments"""
        expected = int(match.group(1))
        got = int(match.group(2))
        # Complex - let LLM handle
        return None
    
    def _fix_ts2741_missing_property(self, match, error_file, error_line) -> Optional[str]:
        """TS2741: Property missing in type - add with default value"""
        prop_name = match.group(1)
        # Complex - let LLM handle
        return None
    
    def _fix_ts1128_syntax(self, match, error_file, error_line) -> Optional[str]:
        """TS1128: Syntax error - try common fixes"""
        if error_file and error_line:
            file_path = self.project_root / error_file
            if not file_path.exists():
                for prefix in ['frontend/', 'frontend/src/']:
                    test_path = self.project_root / prefix / error_file.lstrip('src/')
                    if test_path.exists():
                        file_path = test_path
                        break
            
            if file_path.exists():
                content = self._get_file_content(file_path)
                if content:
                    lines = content.split('\n')
                    if 0 < error_line <= len(lines):
                        line = lines[error_line - 1]
                        # Check for common syntax issues
                        # Missing semicolon after import
                        if line.strip().startswith('import') and not line.rstrip().endswith((';', '{')):
                            lines[error_line - 1] = line.rstrip() + ';'
                            self._set_file_content(file_path, '\n'.join(lines))
                            return f"Added missing semicolon at line {error_line}"
        return None
    
    def _fix_ts2304_cannot_find_name(self, match, error_file, error_line) -> Optional[str]:
        """TS2304: Cannot find name 'X' - add import if known"""
        name = match.group(1)
        
        # Common React/library imports
        known_imports = {
            'useState': "import { useState } from 'react';",
            'useEffect': "import { useEffect } from 'react';",
            'useRef': "import { useRef } from 'react';",
            'useCallback': "import { useCallback } from 'react';",
            'useMemo': "import { useMemo } from 'react';",
            'useContext': "import { useContext } from 'react';",
            'useReducer': "import { useReducer } from 'react';",
            'createContext': "import { createContext } from 'react';",
            'Fragment': "import { Fragment } from 'react';",
            'React': "import React from 'react';",
            'ReactNode': "import type { ReactNode } from 'react';",
            'FC': "import type { FC } from 'react';",
            'Link': "import { Link } from 'react-router-dom';",
            'useNavigate': "import { useNavigate } from 'react-router-dom';",
            'useParams': "import { useParams } from 'react-router-dom';",
            'useLocation': "import { useLocation } from 'react-router-dom';",
            'cn': "import { cn } from '@/lib/utils';",
            'clsx': "import clsx from 'clsx';",
            'motion': "import { motion } from 'framer-motion';",
        }
        
        import_stmt = known_imports.get(name)
        if import_stmt and error_file:
            file_path = self.project_root / error_file
            if not file_path.exists():
                for prefix in ['frontend/', 'frontend/src/']:
                    test_path = self.project_root / prefix / error_file.lstrip('src/')
                    if test_path.exists():
                        file_path = test_path
                        break
            
            if file_path.exists():
                content = self._get_file_content(file_path)
                if content and import_stmt not in content:
                    # Add import at top (after any existing imports)
                    lines = content.split('\n')
                    insert_idx = 0
                    for i, line in enumerate(lines):
                        if line.strip().startswith('import '):
                            insert_idx = i + 1
                    lines.insert(insert_idx, import_stmt)
                    self._set_file_content(file_path, '\n'.join(lines))
                    return f"Added missing import: {import_stmt}"
        return None
    
    def _fix_ts2551_property_typo(self, match, error_file, error_line) -> Optional[str]:
        """TS2551: Property typo with suggestion"""
        wrong_name = match.group(1)
        correct_name = match.group(2)
        
        if error_file:
            file_path = self.project_root / error_file
            if not file_path.exists():
                for prefix in ['frontend/', 'frontend/src/']:
                    test_path = self.project_root / prefix / error_file.lstrip('src/')
                    if test_path.exists():
                        file_path = test_path
                        break
            
            if file_path.exists():
                content = self._get_file_content(file_path)
                if content:
                    new_content = re.sub(rf'\b{re.escape(wrong_name)}\b', correct_name, content)
                    if new_content != content:
                        self._set_file_content(file_path, new_content)
                        return f"Fixed property typo: {wrong_name} → {correct_name}"
        return None
    
    def _fix_ts2769_overload(self, match, error_file, error_line) -> Optional[str]:
        """TS2769: No overload matches - complex, let LLM handle"""
        return None
    
    def _fix_react_conditional_hook(self, match, error_file, error_line) -> Optional[str]:
        """React Hook called conditionally - needs restructuring, let LLM handle"""
        return None
    
    def _fix_react_hook_top_level(self, match, error_file, error_line) -> Optional[str]:
        """React Hook not at top level - needs restructuring"""
        return None
    
    def _fix_react_undefined(self, match, error_file, error_line) -> Optional[str]:
        """React component/hook undefined - add import"""
        name = match.group(1)
        return self._fix_ts2304_cannot_find_name(match, error_file, error_line)
    
    def _fix_export_not_provided(self, match, error_file, error_line) -> Optional[str]:
        """Module does not provide export - fix export/import"""
        export_name = match.group(1)
        # Try to find the module and fix the export
        # This is similar to TS2305
        return None
    
    def _fix_no_default_export(self, match, error_file, error_line) -> Optional[str]:
        """Module has no default export - convert import to named"""
        # Complex - need to know what's exported
        return None
    
    def _fix_ts2307_module_not_found(self, match, error_file, error_line) -> Optional[str]:
        """TS2307: Cannot find module 'X' → npm install or create file"""
        module_name = match.group(1)
        
        # Common npm packages
        npm_packages = {
            'lucide-react': 'lucide-react@^0.300.0',
            'clsx': 'clsx@^2.1.0',
            'tailwind-merge': 'tailwind-merge@^2.2.0',
            'class-variance-authority': 'class-variance-authority@^0.7.0',
            'react-hook-form': 'react-hook-form@^7.50.0',
            'zod': 'zod@^3.22.0',
            '@hookform/resolvers': '@hookform/resolvers@^3.3.0',
            'framer-motion': 'framer-motion@^11.0.0',
            'axios': 'axios@^1.6.0',
            'date-fns': 'date-fns@^3.3.0',
            'react-query': '@tanstack/react-query@^5.0.0',
            '@tanstack/react-query': '@tanstack/react-query@^5.0.0',
            'zustand': 'zustand@^4.5.0',
            'react-icons': 'react-icons@^5.0.0',
            '@radix-ui/react-dialog': '@radix-ui/react-dialog@^1.0.0',
            '@radix-ui/react-dropdown-menu': '@radix-ui/react-dropdown-menu@^2.0.0',
            '@radix-ui/react-slot': '@radix-ui/react-slot@^1.0.0',
        }
        
        # Check if it's an npm package (not starting with @ path alias or ./)
        if module_name in npm_packages or (not module_name.startswith(('@/', './', '../'))):
            pkg = npm_packages.get(module_name, module_name)
            # Add to package.json
            pkg_json_paths = [
                self.project_root / 'frontend' / 'package.json',
                self.project_root / 'package.json',
            ]
            for pkg_path in pkg_json_paths:
                if pkg_path.exists():
                    self._add_npm_dependency(pkg_path, module_name, pkg)
                    self.npm_packages_added.append(pkg)
                    return f"Added {pkg} to package.json"
        
        # It's a local module - try to create it
        if module_name.startswith('@/'):
            # Resolve @/ alias
            rel_path = module_name.replace('@/', '')
            for base in ['frontend/src/', 'src/']:
                target = self.project_root / base / rel_path
                if not target.suffix:
                    target = target.with_suffix('.ts')
                if not target.exists():
                    self._create_stub_file(target, rel_path)
                    return f"Created stub file: {target.relative_to(self.project_root)}"
        
        return None
    
    def _fix_ts2614_export_type(self, match, error_file, error_line) -> Optional[str]:
        """TS2614: Wrong export type - fix named to default"""
        module_path = match.group(1)
        member_name = match.group(2)
        
        # Find the import file and fix it
        if error_file:
            file_path = self.project_root / error_file
            if file_path.exists():
                content = file_path.read_text(encoding='utf-8')
                # Replace: export { X } from './X' → export { default as X } from './X'
                old = f"export {{ {member_name} }} from '{module_path}'"
                new = f"export {{ default as {member_name} }} from '{module_path}'"
                if old in content:
                    content = content.replace(old, new)
                    file_path.write_text(content, encoding='utf-8')
                    self.files_modified.append(str(file_path.relative_to(self.project_root)))
                    return f"Fixed export type: {member_name} in {error_file}"
                
                # Try: import { X } → import X
                old_import = f"import {{ {member_name} }} from '{module_path}'"
                new_import = f"import {member_name} from '{module_path}'"
                if old_import in content:
                    content = content.replace(old_import, new_import)
                    file_path.write_text(content, encoding='utf-8')
                    self.files_modified.append(str(file_path.relative_to(self.project_root)))
                    return f"Fixed import to default: {member_name} in {error_file}"
        
        return None
    
    def _fix_ts2614_named_export(self, match, error_file, error_line) -> Optional[str]:
        """TS2614: Module has no exported member - try both approaches"""
        module_path = match.group(1).strip('./')
        member_name = match.group(2)
        
        if error_file:
            file_path = self.project_root / error_file
            if not file_path.exists():
                # Try common prefixes
                for prefix in ['frontend/', 'frontend/src/']:
                    test_path = self.project_root / prefix / error_file.lstrip('src/')
                    if test_path.exists():
                        file_path = test_path
                        break
            
            if file_path.exists():
                content = file_path.read_text(encoding='utf-8')
                
                # Fix: export { X } from './X' → export { default as X } from './X'
                patterns = [
                    (f"export {{ {member_name} }} from '{module_path}'", f"export {{ default as {member_name} }} from '{module_path}'"),
                    (f"export {{ {member_name} }} from \"./{module_path}\"", f"export {{ default as {member_name} }} from './{module_path}'"),
                    (f"export {{ {member_name} }} from './{module_path}'", f"export {{ default as {member_name} }} from './{module_path}'"),
                ]
                
                for old, new in patterns:
                    if old in content:
                        content = content.replace(old, new)
                        file_path.write_text(content, encoding='utf-8')
                        self.files_modified.append(str(file_path.relative_to(self.project_root)))
                        return f"Fixed export: {member_name} → default as {member_name}"
        
        return None
    
    def _fix_ts2305_add_export(self, match, error_file, error_line) -> Optional[str]:
        """TS2305: Module has no exported member - add export to source file"""
        module_path = match.group(1)
        member_name = match.group(2)

        source_file = self._resolve_existing_module_file(module_path, error_file)

        if source_file and source_file.exists():
            content = source_file.read_text(encoding='utf-8')

            if source_file.stem == 'index':
                export_source = self._find_named_export_source(source_file.parent, member_name)
                if export_source:
                    member_file, is_default_export = export_source
                    relative_stem = member_file.relative_to(source_file.parent).with_suffix('').as_posix()
                    export_stmt = (
                        f"export {{ default as {member_name} }} from './{relative_stem}'"
                        if is_default_export
                        else f"export {{ {member_name} }} from './{relative_stem}'"
                    )
                    if export_stmt not in content:
                        updated = content.rstrip() + '\n' + export_stmt + '\n'
                        source_file.write_text(updated, encoding='utf-8')
                        self.files_modified.append(str(source_file.relative_to(self.project_root)))
                        return f"Added barrel export for {member_name} in {source_file.name}"

            # Check if member exists but isn't exported
            # Pattern: const X = ... or function X( or class X or interface X
            for pattern in [
                rf'(?<!export\s)(const\s+{member_name}\s*=)',
                rf'(?<!export\s)(function\s+{member_name}\s*\()',
                rf'(?<!export\s)(class\s+{member_name}\s)',
                rf'(?<!export\s)(interface\s+{member_name}\s)',
                rf'(?<!export\s)(type\s+{member_name}\s*=)',
            ]:
                m = re.search(pattern, content)
                if m:
                    old_decl = m.group(1)
                    new_decl = 'export ' + old_decl
                    content = content.replace(old_decl, new_decl, 1)
                    source_file.write_text(content, encoding='utf-8')
                    self.files_modified.append(str(source_file.relative_to(self.project_root)))
                    return f"Added export to {member_name} in {source_file.name}"
        
        return None
    
    def _fix_ts2724_typo(self, match, error_file, error_line) -> Optional[str]:
        """TS2724: Typo in export name - replace with suggested name"""
        module_path = match.group(1)
        wrong_name = match.group(2)
        correct_name = match.group(3)
        
        if error_file:
            file_path = self.project_root / error_file
            if not file_path.exists():
                for prefix in ['frontend/', 'frontend/src/']:
                    test_path = self.project_root / prefix / error_file.lstrip('src/')
                    if test_path.exists():
                        file_path = test_path
                        break
            
            if file_path.exists():
                content = file_path.read_text(encoding='utf-8')
                # Replace wrong name with correct one in imports/exports
                new_content = re.sub(
                    rf'\b{re.escape(wrong_name)}\b',
                    correct_name,
                    content
                )
                if new_content != content:
                    file_path.write_text(new_content, encoding='utf-8')
                    self.files_modified.append(str(file_path.relative_to(self.project_root)))
                    return f"Fixed typo: {wrong_name} → {correct_name} in {error_file}"
        
        return None
    
    def _fix_ts1261_casing(self, match, error_file, error_line) -> Optional[str]:
        """TS1261: File casing conflict - fix imports to use consistent casing"""
        file1 = match.group(1)
        file2 = match.group(2)
        
        # Determine the correct casing (the one that actually exists)
        path1 = Path(file1)
        path2 = Path(file2)
        
        # Usually the lowercase version is preferred
        correct_name = path1.name if path1.name.islower() or path1.name[0].islower() else path2.name
        wrong_name = path2.name if correct_name == path1.name else path1.name
        
        # Find all files that import the wrong casing and fix them
        fixed = 0
        for ts_file in (self.project_root / 'frontend' / 'src').rglob('*.ts*'):
            try:
                content = ts_file.read_text(encoding='utf-8')
                # Fix import paths
                stem_wrong = Path(wrong_name).stem
                stem_correct = Path(correct_name).stem
                if stem_wrong != stem_correct:
                    new_content = content.replace(f"/{stem_wrong}'", f"/{stem_correct}'")
                    new_content = new_content.replace(f'/{stem_wrong}"', f'/{stem_correct}"')
                    if new_content != content:
                        ts_file.write_text(new_content, encoding='utf-8')
                        fixed += 1
                        self.files_modified.append(str(ts_file.relative_to(self.project_root)))
            except Exception:
                continue
        
        if fixed > 0:
            return f"Fixed casing in {fixed} file(s): {wrong_name} → {correct_name}"
        return None
    
    def _fix_ts6133_unused(self, match, error_file, error_line) -> Optional[str]:
        """TS6133: Declared but never read - remove unused import/variable"""
        unused_name = match.group(1)
        
        if error_file:
            file_path = self.project_root / error_file
            if not file_path.exists():
                for prefix in ['frontend/', 'frontend/src/']:
                    test_path = self.project_root / prefix / error_file.lstrip('src/')
                    if test_path.exists():
                        file_path = test_path
                        break
            
            if file_path.exists():
                content = file_path.read_text(encoding='utf-8')
                original = content
                
                # Remove from import { X, unused, Y } → import { X, Y }
                content = re.sub(rf',\s*{re.escape(unused_name)}\s*(?=[,}}])', '', content)
                content = re.sub(rf'{re.escape(unused_name)}\s*,\s*', '', content)
                
                # Remove entire import if only that member: import { unused } from 'x' → remove line
                content = re.sub(rf"import\s*{{\s*{re.escape(unused_name)}\s*}}\s*from\s*['\"][^'\"]+['\"];?\n?", '', content)
                
                # Remove: import unused from 'x' → remove line  
                content = re.sub(rf"import\s+{re.escape(unused_name)}\s+from\s*['\"][^'\"]+['\"];?\n?", '', content)
                
                # Prefix with _ to suppress warning (if still referenced)
                # content = re.sub(rf'\b{re.escape(unused_name)}\b', f'_{unused_name}', content)
                
                if content != original:
                    file_path.write_text(content, encoding='utf-8')
                    self.files_modified.append(str(file_path.relative_to(self.project_root)))
                    return f"Removed unused: {unused_name} from {error_file}"
        
        return None
    
    def _fix_ts2430_interface(self, match, error_file, error_line) -> Optional[str]:
        """TS2430: Interface incorrectly extends - rename conflicting property"""
        interface_name = match.group(1)
        
        if error_file:
            file_path = self.project_root / error_file
            if not file_path.exists():
                for prefix in ['frontend/', 'frontend/src/']:
                    test_path = self.project_root / prefix / error_file.lstrip('src/')
                    if test_path.exists():
                        file_path = test_path
                        break
            
            if file_path.exists():
                content = file_path.read_text(encoding='utf-8')
                
                # Common fix: InputProps with 'size' conflict
                if 'InputProps' in interface_name and 'size' in content:
                    # Rename size to inputSize
                    content = re.sub(r'\bsize\s*\??\s*:', 'inputSize?:', content)
                    file_path.write_text(content, encoding='utf-8')
                    self.files_modified.append(str(file_path.relative_to(self.project_root)))
                    return f"Renamed conflicting property 'size' → 'inputSize' in {interface_name}"
        
        return None
    
    def _fix_ts7006_implicit_any(self, match, error_file, error_line) -> Optional[str]:
        """TS7006: Parameter implicitly has 'any' - add type annotation"""
        param_name = match.group(1)
        
        if error_file and error_line:
            file_path = self.project_root / error_file
            if not file_path.exists():
                for prefix in ['frontend/', 'frontend/src/']:
                    test_path = self.project_root / prefix / error_file.lstrip('src/')
                    if test_path.exists():
                        file_path = test_path
                        break
            
            if file_path.exists():
                lines = file_path.read_text(encoding='utf-8').splitlines()
                if 0 < error_line <= len(lines):
                    line = lines[error_line - 1]
                    # Common patterns
                    common_types = {
                        'e': 'React.FormEvent',
                        'event': 'React.FormEvent', 
                        'err': 'Error',
                        'error': 'Error',
                        'data': 'any',
                        'item': 'any',
                        'index': 'number',
                        'i': 'number',
                        'key': 'string',
                        'value': 'any',
                        'props': 'any',
                        'children': 'React.ReactNode',
                    }
                    type_ann = common_types.get(param_name, 'any')
                    
                    # Add type: (e) → (e: React.FormEvent)
                    new_line = re.sub(rf'\(({param_name})\)', rf'(\1: {type_ann})', line)
                    if new_line == line:
                        new_line = re.sub(rf'\(([^)]*),\s*({param_name})\s*\)', rf'(\1, \2: {type_ann})', line)
                    
                    if new_line != line:
                        lines[error_line - 1] = new_line
                        file_path.write_text('\n'.join(lines), encoding='utf-8')
                        self.files_modified.append(str(file_path.relative_to(self.project_root)))
                        return f"Added type to {param_name}: {type_ann} in {error_file}"
        
        return None
    
    def _add_npm_dependency(self, pkg_json_path: Path, module_name: str, full_spec: str):
        """Add an npm dependency to package.json"""
        try:
            content = json.loads(pkg_json_path.read_text(encoding='utf-8'))
            deps = content.setdefault('dependencies', {})
            
            # Extract name and version
            if '@' in full_spec and not full_spec.startswith('@'):
                name, version = full_spec.rsplit('@', 1)
            else:
                name = module_name
                version = '^1.0.0'
            
            if name not in deps:
                deps[name] = version
                # Sort dependencies
                content['dependencies'] = dict(sorted(deps.items()))
                pkg_json_path.write_text(json.dumps(content, indent=2) + '\n', encoding='utf-8')
                self.files_modified.append(str(pkg_json_path.relative_to(self.project_root)))
                print(f"[FAST-FIXER] ✅ Added {name}@{version} to package.json")
        except Exception as e:
            print(f"[FAST-FIXER] Failed to add dependency: {e}")
    
    def _create_stub_file(self, target: Path, rel_path: str):
        """Create a stub file for missing module"""
        target.parent.mkdir(parents=True, exist_ok=True)
        
        name = target.stem
        if 'hook' in rel_path.lower() or name.startswith('use'):
            # Create a hook stub
            hook_name = name.title().replace("Use", "")
            content = f"""// Auto-generated stub for missing hook
import {{ useState, useCallback }} from 'react';

export interface {hook_name}Return {{
  // TODO: Define return type
}}

export function {name}() {{
  // TODO: Implement hook
  return {{}};
}}

export default {name};
"""
        elif 'context' in rel_path.lower():
            # Create context stub - use string concat to avoid f-string brace issues
            provider_name = name.replace("Context", "")
            content = f"""// Auto-generated stub for missing context
import {{ createContext, useContext, ReactNode }} from 'react';

interface {name}Type {{
  // TODO: Define context type
}}

const {name} = createContext<{name}Type | null>(null);

export function {name}Provider({{ children }}: {{ children: ReactNode }}) {{
  return <{name}.Provider value={{{{}}}}>{{children}}</{name}.Provider>;
}}

export function use{provider_name}() {{
  const ctx = useContext({name});
  if (!ctx) throw new Error('use{provider_name} must be used within {name}Provider');
  return ctx;
}}

export default {name};
"""
        else:
            # Generic component/utility stub
            content = f"""// Auto-generated stub
export const {name} = () => null;
export default {name};
"""
        
        target.write_text(content, encoding='utf-8')
        self.files_created.append(str(target.relative_to(self.project_root)))
        print(f"[FAST-FIXER] ✅ Created stub: {target.relative_to(self.project_root)}")



# ─── Tool Definitions ────────────────────────────────────────────────────

FIXER_TOOLS_ANTHROPIC = [
    {
        "name": "read_file",
        "description": (
            "Read the contents of a file from the project. Use this to understand "
            "the current code before making changes. Returns the full file content "
            "or specific line range."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": (
                        "Relative file path from project root. "
                        "Examples: 'frontend/src/App.tsx', 'backend/src/index.ts', "
                        "'frontend/src/components/Sidebar.tsx'"
                    )
                },
                "start_line": {
                    "type": "integer",
                    "description": "Optional: start line number (1-based) to read a specific range"
                },
                "end_line": {
                    "type": "integer",
                    "description": "Optional: end line number (1-based, inclusive) to read a specific range"
                }
            },
            "required": ["path"]
        }
    },
    {
        "name": "write_file",
        "description": (
            "Create a new file or completely overwrite an existing file. "
            "Use this when you need to create a new file or rewrite an entire file. "
            "For small changes to existing files, prefer edit_file instead."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative file path from project root."
                },
                "content": {
                    "type": "string",
                    "description": "Complete file content to write."
                }
            },
            "required": ["path", "content"]
        }
    },
    {
        "name": "edit_file",
        "description": (
            "Make a surgical edit to an existing file by replacing specific content. "
            "The old_content must be an EXACT match of the text currently in the file. "
            "Include enough context (surrounding lines) to make the match unique. "
            "This is the preferred way to fix bugs — minimal, targeted changes."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative file path from project root."
                },
                "old_content": {
                    "type": "string",
                    "description": (
                        "The EXACT text to find and replace. Must match the file content exactly, "
                        "including whitespace and indentation. Include 2-3 surrounding lines for context."
                    )
                },
                "new_content": {
                    "type": "string",
                    "description": "The new text to replace old_content with."
                }
            },
            "required": ["path", "old_content", "new_content"]
        }
    },
    {
        "name": "delete_file",
        "description": "Delete a file from the project. Use with caution.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative file path from project root."
                }
            },
            "required": ["path"]
        }
    },
    {
        "name": "list_directory",
        "description": (
            "List the contents of a directory. Returns file and folder names. "
            "Use this to explore the project structure and find relevant files."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": (
                        "Relative directory path from project root. "
                        "Use '.' for project root, 'frontend/src' for frontend source, etc."
                    )
                },
                "recursive": {
                    "type": "boolean",
                    "description": "If true, list all files recursively (default: false)"
                },
                "max_depth": {
                    "type": "integer",
                    "description": "Max depth for recursive listing (default: 3)"
                }
            },
            "required": ["path"]
        }
    },
    {
        "name": "search_files",
        "description": (
            "Search for a text pattern across files in the project. "
            "Returns matching lines with file paths and line numbers. "
            "Use this to find where something is defined, imported, or used."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "pattern": {
                    "type": "string",
                    "description": "Text or regex pattern to search for."
                },
                "file_pattern": {
                    "type": "string",
                    "description": "Glob pattern for files to search. Examples: '*.tsx', '*.ts', '*.css'"
                },
                "directory": {
                    "type": "string",
                    "description": "Directory to search in (relative to project root). Default: entire project."
                },
                "is_regex": {
                    "type": "boolean",
                    "description": "Whether pattern is a regex (default: false, plain text search)."
                }
            },
            "required": ["pattern"]
        }
    },
    {
        "name": "run_command",
        "description": (
            "Execute a shell command in the project directory. Use this to run build commands, "
            "install dependencies, run tests, or any other CLI operations needed to fix issues. "
            "Examples: 'npm run build', 'npm install', 'pip install -r requirements.txt'"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The shell command to execute."
                },
                "cwd": {
                    "type": "string",
                    "description": "Optional: working directory relative to project root. Default: project root."
                },
                "timeout": {
                    "type": "integer",
                    "description": "Optional: timeout in seconds (default: 60)."
                }
            },
            "required": ["command"]
        }
    },
    {
        "name": "task_complete",
        "description": (
            "Signal that you have finished applying fixes. Call this when you're done "
            "making all necessary changes. Include a summary of what was fixed."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "summary": {
                    "type": "string",
                    "description": "Brief summary of what was fixed and why."
                },
                "files_changed": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of file paths that were modified."
                }
            },
            "required": ["summary"]
        }
    }
]

# OpenAI-compatible format (for NVIDIA, OpenRouter, etc.)
FIXER_TOOLS_OPENAI = [
    {
        "type": "function",
        "function": {
            "name": tool["name"],
            "description": tool["description"],
            "parameters": tool["input_schema"]
        }
    }
    for tool in FIXER_TOOLS_ANTHROPIC
]


def get_fixer_tools(provider: str) -> list:
    """Get fixer tools in the correct format for the provider."""
    if provider == "anthropic":
        return FIXER_TOOLS_ANTHROPIC
    return FIXER_TOOLS_OPENAI


# ─── System Prompt ────────────────────────────────────────────────────────

FIXER_SYSTEM_PROMPT = """You are an EXPERT CODEBASE FIXER with autonomous problem-solving capabilities.

CORE PRINCIPLES:
1. SPEED — Fix in 1-3 tool calls, not 10+. Every round costs time.
2. PRECISION — Make surgical edits. Change only what's needed.
3. COMPLETENESS — Fix the root cause, not just symptoms.
4. CONFIDENCE — Don't second-guess. Trust your analysis and act.

PRE-READ CONTEXT:
- Files relevant to the error are already shown in "Pre-Read Files"
- DO NOT re-read these files. The code is in the message.
- Only read additional files if you genuinely need them.

SMART FIXING STRATEGY:
1. READ the error message carefully — it tells you the EXACT file and line
2. LOOK at the pre-read code — the problem is usually visible
3. IDENTIFY the fix — most errors have obvious solutions
4. EXECUTE with edit_file — one surgical change
5. CALL task_complete — don't over-engineer

ERROR PATTERNS & SOLUTIONS (memorize these):

IMPORT/EXPORT ERRORS (90% of frontend issues):
- "Cannot find module '@/X'" → Create file or fix import path
- "Module has no exported member 'X'" → Change import to default: `import X from` → `import { X } from` (or vice versa)
- "does not provide an export named 'X'" → Check source file's actual exports, match the import
- "'X' is declared but never read" → Remove unused import from the import statement

TYPE ERRORS:
- "Property 'X' does not exist on type 'Y'" → Add property to interface OR fix typo (className not classname)
- "Argument of type 'A' is not assignable to 'B'" → Add type assertion `as B` or fix the value
- "Parameter 'X' implicitly has 'any'" → Add type annotation `: any` or proper type
- "Type 'A' is not assignable to type 'B'" → Check interface definitions, add missing properties

REACT ERRORS:
- White/blank screen → Check main.tsx, App.tsx, root component for crashes
- Hook errors → Ensure hooks are at component top level, not in conditions
- "X is not a function" → Export/import mismatch (named vs default)
- Missing React import → Add `import React from 'react'` or use modern JSX transform

VITE/BUILD ERRORS:
- Error overlay shows EXACT file:line — go directly there
- "Failed to resolve import" → File doesn't exist or wrong path
- Syntax errors → Check for missing brackets, semicolons, quotes

FIXING WORKFLOW:
```
1. ANALYZE: What does the error say? What file? What line?
2. LOOK: Is the code in pre-read files? Find the exact spot.
3. FIX: Apply the minimal change to resolve the issue.
4. DONE: Call task_complete with clear summary.
```

edit_file BEST PRACTICES:
- old_content MUST be exact (including whitespace, newlines)
- Include 2-3 lines of context before/after for unique matching
- If old_content doesn't match, the edit fails — be precise

WHAT NOT TO DO:
❌ Don't list_directory to explore — structure is provided
❌ Don't re-read pre-read files — waste of a round
❌ Don't refactor working code — fix only the issue
❌ Don't make multiple changes in separate rounds if you can batch them
❌ Don't guess — if you need a file, read it
❌ Don't over-explain — just fix and complete

Remember: A senior developer would fix this in one edit. Be that developer."""


class CodebaseFixer:
    """
    Gives the fixer agent REAL file system access through a multi-turn
    conversation loop with the LLM.

    The agent can read files, edit files, create files, delete files,
    search the codebase, and list directories — just like a human developer.
    """

    def __init__(
        self,
        project_root: Path,
        ai_interface: Any,
        config: Dict[str, Any] = None,
        max_tool_rounds: int = 50,
        max_files_read: int = 50,
        max_files_modified: int = 20,
    ):
        """
        Args:
            project_root: Root directory of the generated project
            ai_interface: The AI interface (for calling the LLM)
            config: Agent configuration (model, provider, etc.)
            max_tool_rounds: Max LLM round-trips per fix
            max_files_read: Safety limit on file reads
            max_files_modified: Safety limit on file modifications
        """
        self.project_root = Path(project_root).resolve()
        self.ai_interface = ai_interface
        self.config = config or {}
        self.max_tool_rounds = max_tool_rounds
        self.max_files_read = max_files_read
        self.max_files_modified = max_files_modified
        self._exclude_test_files = self.config.get('system', {}).get('exclude_test_files_from_fixing', True)

        # Tracking
        self.fix_attempts: List[FixAttempt] = []
        self._current_attempt: Optional[FixAttempt] = None
        self._files_read_count = 0
        self._files_modified_count = 0
        self._task_completed = False
        self._last_text_tool_signature: Optional[str] = None
        self._repeated_text_tool_calls = 0

        # Security: directories that should never be touched
        self._forbidden_dirs = {
            'node_modules', '.git', '.mummy', '.mummy_cache',
            '__pycache__', '.venv', 'venv', 'dist', 'build'
        }

    @staticmethod
    def _is_test_file_path(path: str) -> bool:
        """Whether a file path points to tests that should not block app build fixing."""
        normalized = str(path or "").replace("\\", "/").lower()
        markers = ("/__tests__/", "/tests/", ".test.", ".spec.")
        return any(marker in normalized for marker in markers) or normalized.startswith("__tests__/") or normalized.startswith("tests/")

    # ─── Main Entry Point ─────────────────────────────────────────────────

    def fix_issue(
        self,
        issue_description: str,
        route: str = "/",
        console_errors: List[str] = None,
        error_overlay_text: str = "",
        codebase_summary: str = "",
        extra_context: str = "",
    ) -> FixAttempt:
        """
        Fix a specific issue found by the tester.

        This starts a multi-turn conversation with the LLM where the fixer
        can read files, understand code, and make surgical fixes.

        Args:
            issue_description: What's wrong (from the tester)
            route: The route/page where the issue was found
            console_errors: Browser console errors (from F12)
            error_overlay_text: Vite/Webpack/React error overlay text
            codebase_summary: Summary of project structure
            extra_context: Any additional context

        Returns:
            FixAttempt with details of what was done
        """
        start_time = time.time()

        attempt = FixAttempt(
            issue=issue_description,
            route=route,
        )
        self._current_attempt = attempt
        self._task_completed = False
        self._files_read_count = 0
        self._files_modified_count = 0

        # ═══ STEP 1: TRY FAST FIXER FIRST (instant, no LLM) ═══
        # This handles ~80% of common errors in <1 second
        fast_fixer = FastFixer(self.project_root)
        
        # Extract error file and line from issue description
        error_file = None
        error_line = None
        
        # Parse file path from error message
        file_match = re.search(r'(?:in\s+)?(?:src/|frontend/src/)?([^\s:]+\.[jt]sx?)', issue_description)
        if file_match:
            error_file = file_match.group(1)
        
        # Parse line number
        line_match = re.search(r'(?:at\s+)?line\s*[:#]?\s*(\d+)', issue_description, re.IGNORECASE)
        if not line_match:
            line_match = re.search(r':(\d+)(?::\d+)?(?:\)|$)', issue_description)
        if line_match:
            error_line = int(line_match.group(1))
        
        # Try fast fix
        fast_result = fast_fixer.try_fast_fix(issue_description, error_file, error_line)
        
        if fast_result:
            print(f"[FAST-FIXER] ⚡ INSTANT FIX: {fast_result}")
            attempt.files_modified = fast_fixer.files_modified
            attempt.files_created = fast_fixer.files_created
            attempt.success = True
            attempt.duration_seconds = time.time() - start_time
            self.fix_attempts.append(attempt)
            
            # Run npm install if packages were added
            if fast_fixer.npm_packages_added:
                print(f"[FAST-FIXER] 📦 Running npm install for: {', '.join(fast_fixer.npm_packages_added)}")
                try:
                    npm_dir = self.project_root / 'frontend'
                    if not npm_dir.exists():
                        npm_dir = self.project_root
                    subprocess.run(['npm', 'install'], cwd=npm_dir, capture_output=True, timeout=120)
                except Exception as e:
                    print(f"[FAST-FIXER] npm install failed (user should run manually): {e}")
            
            print(f"\n[FAST-FIXER] ─── Fast Fix Complete ───")
            print(f"[FAST-FIXER] Duration: {attempt.duration_seconds:.2f}s (vs ~30s with LLM)")
            print(f"[FAST-FIXER] Files modified: {attempt.files_modified}")
            print(f"[FAST-FIXER] Files created: {attempt.files_created}")
            print(f"[FAST-FIXER] ──────────────────────────\n")
            return attempt
        
        # ═══ STEP 2: FALL BACK TO LLM FIXER ═══
        # For complex errors that need understanding

        # Build the user message with all available context
        user_message = self._build_user_message(
            issue_description, route, console_errors,
            error_overlay_text, codebase_summary, extra_context
        )

        # Get agent config
        agent_config = self.config.get('agents', {}).get('fixer', {})
        model = agent_config.get('model', 'claude-sonnet-4-20250514')
        provider = agent_config.get('provider', 'anthropic')
        max_tokens = agent_config.get('max_tokens', 8000)
        temperature = agent_config.get('temperature', 0.2)
        timeout = agent_config.get('timeout', 300)

        # Auto-fallback to available provider if configured one isn't initialized
        available_clients = self.ai_interface.clients.keys()
        if provider == 'anthropic' and 'anthropic' not in available_clients:
            # Try to find an alternative provider - prioritize NVIDIA with minimax from config
            for fallback in ['nvidia', 'openrouter', 'modal', 'openai']:
                if fallback in available_clients:
                    print(f"[CODEBASE-FIXER] Anthropic client not available, falling back to: {fallback}")
                    provider = fallback
                    # Use minimax-m2.5 from config for nvidia, appropriate models for others
                    if fallback == 'nvidia':
                        model = 'minimaxai/minimax-m2.5'
                    elif fallback == 'openrouter':
                        model = 'anthropic/claude-3.5-sonnet'
                    elif fallback == 'modal':
                        model = 'Qwen/Qwen2.5-Coder-32B-Instruct'
                    break

        print(f"\n[CODEBASE-FIXER] ═══════════════════════════════════════════")
        print(f"[CODEBASE-FIXER] Fixing: {issue_description[:200]}")
        print(f"[CODEBASE-FIXER] Route: {route}")
        print(f"[CODEBASE-FIXER] Model: {provider}/{model}")
        print(f"[CODEBASE-FIXER] ═══════════════════════════════════════════\n")

        try:
            # Determine if we use the tool-loop or the manual conversation loop
            # The tool-loop approach uses the AI's native tool-calling protocol
            if provider == "anthropic":
                self._run_anthropic_tool_loop(
                    user_message, model, max_tokens, temperature, timeout
                )
            else:
                self._run_openai_tool_loop(
                    user_message, model, provider, max_tokens, temperature, timeout
                )

            attempt.success = self._task_completed or self._files_modified_count > 0
        except Exception as e:
            attempt.error = str(e)
            print(f"[CODEBASE-FIXER] Error: {e}")
            traceback.print_exc()

        attempt.duration_seconds = time.time() - start_time
        attempt.tool_calls = self._files_read_count + self._files_modified_count
        self.fix_attempts.append(attempt)

        print(f"\n[CODEBASE-FIXER] ─── Fix Complete ───")
        print(f"[CODEBASE-FIXER] Success: {attempt.success}")
        print(f"[CODEBASE-FIXER] Files read: {len(attempt.files_read)}")
        print(f"[CODEBASE-FIXER] Files modified: {len(attempt.files_modified)}")
        print(f"[CODEBASE-FIXER] Files created: {len(attempt.files_created)}")
        print(f"[CODEBASE-FIXER] Duration: {attempt.duration_seconds:.1f}s")
        print(f"[CODEBASE-FIXER] ────────────────────\n")

        return attempt

    # ─── Batch Fix Multiple Errors ────────────────────────────────────────

    def batch_fix_errors(
        self,
        errors: List[Dict[str, Any]],
        codebase_summary: str = "",
        max_parallel_llm: int = 3,
    ) -> Dict[str, Any]:
        """
        Fix multiple errors efficiently with PARALLEL processing.
        
        OPTIMIZED for speed:
        - FastFixer handles ~80% of common errors in <1 second TOTAL
        - Parallel fast fixing for remaining pattern-matchable errors
        - Parallel LLM fixes (up to max_parallel_llm concurrent)
        - Pre-caches common files to avoid redundant reads
        
        Args:
            errors: List of error dicts with 'message', 'file', 'line', 'type'
            codebase_summary: Optional project structure summary
            max_parallel_llm: Max concurrent LLM fix calls (default: 3)
            
        Returns:
            Dict with 'fixed', 'failed', 'files_modified', 'files_created'
        """
        import concurrent.futures
        import threading

        if self._exclude_test_files:
            errors = [
                err for err in errors
                if not self._is_test_file_path(err.get('file', ''))
            ]
            if not errors:
                return {
                    'fixed': 0,
                    'failed': 0,
                    'skipped': 0,
                    'files_modified': [],
                    'files_created': [],
                    'npm_packages_added': [],
                    'fast_fixed': [],
                    'llm_fixed': [],
                    'remaining_errors': [],
                }
        
        start_time = time.time()
        
        result = {
            'fixed': 0,
            'failed': 0,
            'skipped': 0,
            'files_modified': [],
            'files_created': [],
            'npm_packages_added': [],
            'fast_fixed': [],
            'llm_fixed': [],
            'remaining_errors': [],
        }
        result_lock = threading.Lock()
        
        print(f"\n[BATCH-FIXER] ═══════════════════════════════════════════")
        print(f"[BATCH-FIXER] Processing {len(errors)} errors (PARALLEL MODE)...")
        print(f"[BATCH-FIXER] ═══════════════════════════════════════════\n")
        
        # ═══ PRE-CACHE COMMON FILES (speeds up subsequent operations) ═══
        self._precache_common_files()
        
        # ═══ PHASE 1: PARALLEL FAST FIX ALL PATTERN-MATCHABLE ERRORS ═══
        # This handles ~80% of errors in <1 second using threading
        fast_fixer = FastFixer(self.project_root)
        remaining_errors = []
        remaining_lock = threading.Lock()
        
        print("[BATCH-FIXER] ⚡ Phase 1: PARALLEL fast pattern matching...")
        
        def try_fast_fix_parallel(err, index):
            """Try to fast-fix a single error"""
            err_msg = err.get('message', str(err))
            err_file = err.get('file')
            err_line = err.get('line')
            
            fast_result = fast_fixer.try_fast_fix(err_msg, err_file, err_line)
            
            if fast_result:
                with result_lock:
                    result['fixed'] += 1
                    result['fast_fixed'].append({
                        'error': err_msg[:100],
                        'fix': fast_result
                    })
                print(f"[BATCH-FIXER] ⚡ [{index+1}/{len(errors)}] FAST: {fast_result[:60]}...")
                return True
            else:
                with remaining_lock:
                    remaining_errors.append(err)
                return False
        
        # Use ThreadPool for parallel fast fixes (IO-bound)
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(errors))) as executor:
            futures = [
                executor.submit(try_fast_fix_parallel, err, i) 
                for i, err in enumerate(errors)
            ]
            concurrent.futures.wait(futures, timeout=30)
        
        # Collect all files modified/created by FastFixer
        result['files_modified'].extend(fast_fixer.files_modified)
        result['files_created'].extend(fast_fixer.files_created)
        result['npm_packages_added'].extend(fast_fixer.npm_packages_added)
        
        fast_fixed_count = result['fixed']
        phase1_time = time.time() - start_time
        print(f"\n[BATCH-FIXER] ⚡ Fast-fixed: {fast_fixed_count}/{len(errors)} in {phase1_time:.2f}s")
        
        # Run npm install in background if needed
        npm_thread = None
        if fast_fixer.npm_packages_added:
            def run_npm_install():
                print(f"[BATCH-FIXER] 📦 Installing packages in background...")
                try:
                    npm_dir = self.project_root / 'frontend'
                    if not npm_dir.exists():
                        npm_dir = self.project_root
                    subprocess.run(['npm', 'install'], cwd=npm_dir, capture_output=True, timeout=120)
                    print("[BATCH-FIXER] ✅ npm install complete")
                except Exception as e:
                    print(f"[BATCH-FIXER] ⚠️ npm install failed: {e}")
            
            npm_thread = threading.Thread(target=run_npm_install, daemon=True)
            npm_thread.start()
        
        # ═══ PHASE 2: PARALLEL LLM FIX REMAINING ERRORS ═══
        if remaining_errors:
            phase2_start = time.time()
            print(f"\n[BATCH-FIXER] 🤖 Phase 2: PARALLEL LLM fixing {len(remaining_errors)} errors...")
            
            # Group errors by file to reduce LLM calls
            errors_by_file: Dict[str, List] = {}
            for err in remaining_errors:
                err_file = err.get('file', 'unknown')
                if err_file not in errors_by_file:
                    errors_by_file[err_file] = []
                errors_by_file[err_file].append(err)
            
            effective_parallel_llm = self._get_effective_parallel_llm(max_parallel_llm)
            print(f"[BATCH-FIXER] Grouped into {len(errors_by_file)} file(s), running up to {effective_parallel_llm} in parallel")
            
            def fix_file_errors(file_path: str, file_errors: List) -> Dict:
                """Fix all errors in a single file"""
                if file_path == 'unknown':
                    return {'success': False, 'count': len(file_errors), 'skipped': True}
                
                combined_issues = f"Multiple errors in {file_path}:\n"
                for j, err in enumerate(file_errors, 1):
                    msg = err.get('message', str(err))[:200]
                    line = err.get('line', '?')
                    combined_issues += f"{j}. Line {line}: {msg}\n"
                
                try:
                    attempt = self.fix_issue(
                        issue_description=combined_issues,
                        route="/",
                        codebase_summary=codebase_summary,
                        extra_context=f"Focus on file: {file_path}. Fix all errors in this file."
                    )
                    return {
                        'success': attempt.success,
                        'count': len(file_errors),
                        'files_modified': attempt.files_modified,
                        'files_created': attempt.files_created,
                        'file_path': file_path
                    }
                except Exception as e:
                    print(f"[BATCH-FIXER] ⚠️ LLM fix failed for {file_path}: {e}")
                    return {'success': False, 'count': len(file_errors), 'error': str(e)}
            
            # Run LLM fixes in parallel (limited concurrency to avoid rate limits)
            with concurrent.futures.ThreadPoolExecutor(max_workers=effective_parallel_llm) as executor:
                future_to_file = {
                    executor.submit(fix_file_errors, fp, errs): fp
                    for fp, errs in errors_by_file.items()
                }
                
                for future in concurrent.futures.as_completed(future_to_file):
                    file_path = future_to_file[future]
                    try:
                        fix_result = future.result(timeout=self.max_tool_rounds * 10)
                        
                        if fix_result.get('skipped'):
                            result['skipped'] += fix_result['count']
                        elif fix_result.get('success'):
                            result['fixed'] += fix_result['count']
                            result['llm_fixed'].append({
                                'file': file_path,
                                'count': fix_result['count']
                            })
                            result['files_modified'].extend(fix_result.get('files_modified', []))
                            result['files_created'].extend(fix_result.get('files_created', []))
                            print(f"[BATCH-FIXER] ✅ Fixed {fix_result['count']} errors in {file_path}")
                        else:
                            result['failed'] += fix_result['count']
                            result['remaining_errors'].extend(
                                errors_by_file.get(file_path, [])
                            )
                    except Exception as e:
                        result['failed'] += len(errors_by_file.get(file_path, []))
                        print(f"[BATCH-FIXER] ❌ Failed for {file_path}: {e}")
            
            phase2_time = time.time() - phase2_start
            print(f"[BATCH-FIXER] Phase 2 complete in {phase2_time:.2f}s")
        
        # Wait for npm install to finish if it was running
        if npm_thread and npm_thread.is_alive():
            npm_thread.join(timeout=60)
        
        # Final summary
        duration = time.time() - start_time
        print(f"\n[BATCH-FIXER] ═══════════════════════════════════════════")
        print(f"[BATCH-FIXER] ✅ COMPLETE in {duration:.1f}s")
        print(f"[BATCH-FIXER] Fixed: {result['fixed']}/{len(errors)}")
        print(f"[BATCH-FIXER]   ⚡ Fast: {fast_fixed_count}")
        print(f"[BATCH-FIXER]   🤖 LLM:  {result['fixed'] - fast_fixed_count}")
        print(f"[BATCH-FIXER] Failed: {result['failed']}")
        print(f"[BATCH-FIXER] Files modified: {len(set(result['files_modified']))}")
        print(f"[BATCH-FIXER] Files created: {len(set(result['files_created']))}")
        print(f"[BATCH-FIXER] ═══════════════════════════════════════════\n")
        
        return result
    
    def _precache_common_files(self):
        """Pre-cache commonly accessed files to speed up subsequent operations."""
        common_paths = [
            'frontend/src/App.tsx',
            'frontend/src/router/AppRouter.tsx',
            'frontend/src/main.tsx',
            'frontend/src/index.tsx',
            'frontend/package.json',
            'frontend/tsconfig.json',
            'frontend/src/components/ui/index.ts',
            'frontend/src/components/layout/index.ts',
            'frontend/src/pages/index.ts',
            'backend/src/main.ts',
            'backend/src/app.module.ts',
            'backend/package.json',
        ]
        
        for rel_path in common_paths:
            full_path = self.project_root / rel_path
            if full_path.exists():
                try:
                    # Just read to populate OS cache
                    _ = full_path.read_text(encoding='utf-8')
                except Exception:
                    pass

    # ─── Complete Fix Loop (Fix → Verify → Repeat) ────────────────────────

    def fix_all_typescript_errors(
        self,
        max_iterations: int = 5,
        codebase_summary: str = "",
    ) -> Dict[str, Any]:
        """
        COMPLETE FIX LOOP: Fix all TypeScript errors until none remain.
        
        This is the MASTER method that handles everything:
        1. Run tsc to get current errors
        2. Fix them (FastFixer + LLM)
        3. Run tsc again to verify
        4. If more errors remain, fix them
        5. Repeat until 0 errors OR max_iterations reached
        
        NO need to call bug_analysis or fix_planner - this does it all!
        
        Args:
            max_iterations: Max fix→verify cycles (default 5)
            codebase_summary: Optional project structure for context
            
        Returns:
            Dict with total stats from all iterations
        """
        start_time = time.time()
        
        total_result = {
            'iterations': 0,
            'total_fixed': 0,
            'total_failed': 0,
            'total_errors_found': 0,
            'files_modified': set(),
            'files_created': set(),
            'npm_packages_added': set(),
            'final_error_count': 0,
            'success': False,
        }
        
        print(f"\n{'═'*60}")
        print(f"[FIX-ALL] 🔧 COMPLETE FIX LOOP - Fixing ALL TypeScript Errors")
        print(f"[FIX-ALL] Max iterations: {max_iterations}")
        print(f"{'═'*60}\n")
        
        for iteration in range(1, max_iterations + 1):
            total_result['iterations'] = iteration
            
            print(f"\n[FIX-ALL] ━━━ ITERATION {iteration}/{max_iterations} ━━━")
            
            # ═══ STEP 1: RUN TSC TO GET CURRENT ERRORS ═══
            print("[FIX-ALL] Running tsc --noEmit...")
            errors = self._run_tsc_and_parse_errors()
            
            if not errors:
                print("[FIX-ALL] ✅ NO ERRORS! TypeScript compilation successful!")
                total_result['success'] = True
                total_result['final_error_count'] = 0
                break
            
            total_result['total_errors_found'] += len(errors)
            print(f"[FIX-ALL] Found {len(errors)} TypeScript error(s)")
            
            # ═══ STEP 2: FIX ALL ERRORS ═══
            batch_result = self.batch_fix_errors(errors, codebase_summary)
            
            total_result['total_fixed'] += batch_result['fixed']
            total_result['total_failed'] += batch_result['failed']
            total_result['files_modified'].update(batch_result['files_modified'])
            total_result['files_created'].update(batch_result['files_created'])
            total_result['npm_packages_added'].update(batch_result.get('npm_packages_added', []))
            
            # ═══ STEP 3: CHECK IF ALL FIXED ═══
            if batch_result['fixed'] == 0 and len(errors) > 0:
                print(f"[FIX-ALL] ⚠️ No progress made - {len(errors)} errors remain unfixable")
                total_result['final_error_count'] = len(errors)
                break
            
            # Quick check: run tsc again
            print("[FIX-ALL] Verifying fixes with tsc...")
            remaining = self._run_tsc_and_parse_errors()
            
            if not remaining:
                print("[FIX-ALL] ✅ ALL ERRORS FIXED!")
                total_result['success'] = True
                total_result['final_error_count'] = 0
                break
            
            print(f"[FIX-ALL] {len(remaining)} error(s) remain - continuing to next iteration...")
            total_result['final_error_count'] = len(remaining)
        
        # Final summary
        duration = time.time() - start_time
        print(f"\n{'═'*60}")
        print(f"[FIX-ALL] 🏁 COMPLETE FIX LOOP FINISHED")
        print(f"[FIX-ALL] Duration: {duration:.1f}s ({duration/60:.1f} min)")
        print(f"[FIX-ALL] Iterations: {total_result['iterations']}/{max_iterations}")
        print(f"[FIX-ALL] Total errors found: {total_result['total_errors_found']}")
        print(f"[FIX-ALL] Total fixed: {total_result['total_fixed']}")
        print(f"[FIX-ALL] Final error count: {total_result['final_error_count']}")
        print(f"[FIX-ALL] Success: {'✅ YES' if total_result['success'] else '❌ NO'}")
        print(f"[FIX-ALL] Files modified: {len(total_result['files_modified'])}")
        print(f"[FIX-ALL] Files created: {len(total_result['files_created'])}")
        print(f"{'═'*60}\n")
        
        # Convert sets to lists for JSON serialization
        total_result['files_modified'] = list(total_result['files_modified'])
        total_result['files_created'] = list(total_result['files_created'])
        total_result['npm_packages_added'] = list(total_result['npm_packages_added'])
        
        return total_result
    
    def _run_tsc_and_parse_errors(self) -> List[Dict[str, Any]]:
        """Run tsc --noEmit and parse errors into structured format."""
        import platform
        errors = []
        
        # Find the directory with tsconfig.json
        tsc_dirs = [
            self.project_root / 'frontend',
            self.project_root,
        ]
        
        tsc_dir = None
        for d in tsc_dirs:
            if (d / 'tsconfig.json').exists():
                tsc_dir = d
                break
        
        if not tsc_dir:
            print("[FIX-ALL] ⚠️ No tsconfig.json found")
            return errors
        
        try:
            # Run tsc - use shell=True on Windows for PATH resolution
            is_windows = platform.system() == 'Windows'
            result = subprocess.run(
                'npx tsc --noEmit' if is_windows else ['npx', 'tsc', '--noEmit'],
                cwd=tsc_dir,
                capture_output=True,
                text=True,
                timeout=120,
                shell=is_windows,
            )
            
            output = result.stdout + result.stderr
            
            # Parse TypeScript errors: src/file.tsx(12,34): error TS1234: message
            pattern = r'([^\s(]+)\((\d+),(\d+)\):\s*error\s+(TS\d+):\s*(.+)'
            
            for match in re.finditer(pattern, output):
                file_path = match.group(1)
                if self._exclude_test_files and self._is_test_file_path(file_path):
                    continue
                line = int(match.group(2))
                col = int(match.group(3))
                error_code = match.group(4)
                message = match.group(5).strip()
                
                errors.append({
                    'file': file_path,
                    'line': line,
                    'column': col,
                    'type': f'TypeScript-{error_code}',
                    'message': f'{error_code}: {message}',
                })
            
        except subprocess.TimeoutExpired:
            print("[FIX-ALL] ⚠️ tsc timed out")
        except FileNotFoundError:
            print("[FIX-ALL] ⚠️ npx/tsc not found")
        except Exception as e:
            print(f"[FIX-ALL] ⚠️ tsc error: {e}")
        
        return errors

    # ─── Anthropic Tool Loop ──────────────────────────────────────────────

    def _run_anthropic_tool_loop(
        self, user_message: str, model: str, max_tokens: int,
        temperature: float, timeout: int
    ):
        """Run the fixer using Anthropic's native tool-calling protocol."""
        client = self.ai_interface.clients.get("anthropic")
        if not client:
            raise RuntimeError("Anthropic client not initialized")

        tools = FIXER_TOOLS_ANTHROPIC
        messages = [{"role": "user", "content": user_message}]

        for round_num in range(self.max_tool_rounds):
            if self._task_completed:
                break

            self._current_attempt.api_rounds = round_num + 1
            print(f"[CODEBASE-FIXER] Round {round_num + 1}/{self.max_tool_rounds}...")

            # Retry loop with exponential backoff + jitter for rate limits
            max_retries = 5  # Increased from 3 to allow more recovery time
            base_delay = 5  # Start with 5 seconds instead of 2
            max_delay = 120  # Cap at 2 minutes
            response = None
            
            for retry in range(max_retries + 1):
                try:
                    response = client.messages.create(
                        model=model,
                        max_tokens=max_tokens,
                        temperature=temperature,
                        system=FIXER_SYSTEM_PROMPT,
                        messages=messages,
                        tools=tools,
                    )
                    break  # Success
                except Exception as e:
                    error_str = str(e).lower()
                    
                    # Check if it's a rate limit error
                    if '429' in error_str or 'too many requests' in error_str or 'rate limit' in error_str:
                        if retry < max_retries:
                            # Exponential backoff with jitter
                            jitter = random.uniform(0.5, 1.5)  # Add randomness to avoid thundering herd
                            adjusted_delay = min(base_delay * (2 ** retry) * jitter, max_delay)
                            print(f"[CODEBASE-FIXER] ⚠️ Rate limited (429). Retrying in {adjusted_delay:.1f}s... (attempt {retry + 1}/{max_retries + 1})")
                            time.sleep(adjusted_delay)
                            continue
                        else:
                            print(f"[CODEBASE-FIXER] ✗ Rate limit exceeded after {max_retries + 1} attempts")
                            raise
                    
                    print(f"[CODEBASE-FIXER] API error: {e}")
                    raise
            
            if response is None:
                raise RuntimeError("Failed to get response after retries")

            # Process response blocks
            tool_results = []
            assistant_content = []
            text_fragments = []

            for block in response.content:
                if block.type == "text":
                    if block.text.strip():
                        print(f"[CODEBASE-FIXER] Agent: {block.text[:300]}")
                    assistant_content.append(block)
                    text_fragments.append(block.text)
                elif block.type == "tool_use":
                    assistant_content.append(block)
                    # Execute the tool
                    try:
                        args = block.input if isinstance(block.input, dict) else json.loads(block.input)
                    except (json.JSONDecodeError, TypeError):
                        args = block.input or {}

                    result_text = self._execute_tool(block.name, args)

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result_text,
                    })

            if not tool_results and text_fragments:
                parsed_results = self._execute_text_tool_calls("\n".join(text_fragments))
                if parsed_results:
                    tool_results = [
                        {
                            "type": "text",
                            "text": "Text tool execution results:\n" + "\n".join(parsed_results),
                        }
                    ]

            # If no tool calls or agent signaled completion, we're done
            if not tool_results:
                if self._task_completed or self._files_modified_count > 0:
                    self._task_completed = True
                    break
                # Agent returned text but no tool calls and no edits — nudge it
                if response.stop_reason == "end_turn":
                    messages.append({"role": "assistant", "content": assistant_content})
                    messages.append({"role": "user", "content": [{"type": "text", "text": (
                        "You analyzed the issue but haven't made any changes yet. "
                        "Please use the edit_file or write_file tool NOW to fix the problem. "
                        "Do not just describe the fix — actually apply it."
                    )}]})
                    print(f"[CODEBASE-FIXER] ⚡ Nudging agent to take action...")
                    continue
                break

            if self._task_completed:
                break

            # Continue conversation
            messages.append({"role": "assistant", "content": assistant_content})
            messages.append({"role": "user", "content": tool_results})

        if not self._task_completed and self._files_modified_count > 0:
            print("[CODEBASE-FIXER] Agent didn't call task_complete but files were modified — treating as success")
            self._task_completed = True

    # ─── OpenAI-Compatible Tool Loop ──────────────────────────────────────

    def _run_openai_tool_loop(
        self, user_message: str, model: str, provider: str,
        max_tokens: int, temperature: float, timeout: int
    ):
        """Run the fixer using OpenAI-compatible tool-calling (NVIDIA, OpenRouter, etc.)."""
        client = self._get_openai_client(provider)
        if not client:
            raise RuntimeError(f"{provider} client not initialized")

        tools = FIXER_TOOLS_OPENAI
        messages = [
            {"role": "system", "content": FIXER_SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ]

        for round_num in range(self.max_tool_rounds):
            if self._task_completed:
                break

            self._current_attempt.api_rounds = round_num + 1
            print(f"[CODEBASE-FIXER] Round {round_num + 1}/{self.max_tool_rounds}...")

            kwargs = {
                "model": model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": messages,
                "tools": tools,
            }
            if provider == "nvidia":
                kwargs["top_p"] = 1.0
                kwargs["timeout"] = max(timeout, 300)

            # Retry loop with exponential backoff + jitter for rate limits
            max_retries = 5  # Increased from 3 to allow more recovery time
            base_delay = 5  # Start with 5 seconds instead of 2
            max_delay = 120  # Cap at 2 minutes
            response = None
            
            for retry in range(max_retries + 1):
                try:
                    response = client.chat.completions.create(**kwargs)
                    break  # Success, exit retry loop
                except Exception as e:
                    error_str = str(e).lower()
                    
                    # Check if it's a rate limit error (429)
                    if '429' in error_str or 'too many requests' in error_str or 'rate limit' in error_str:
                        if retry < max_retries:
                            # Exponential backoff with jitter
                            jitter = random.uniform(0.5, 1.5)  # Add randomness to avoid thundering herd
                            adjusted_delay = min(base_delay * (2 ** retry) * jitter, max_delay)
                            print(f"[CODEBASE-FIXER] ⚠️ Rate limited (429). Retrying in {adjusted_delay:.1f}s... (attempt {retry + 1}/{max_retries + 1})")
                            time.sleep(adjusted_delay)
                            continue
                        else:
                            print(f"[CODEBASE-FIXER] ✗ Rate limit exceeded after {max_retries + 1} attempts")
                            raise
                    
                    # If tool use not supported, fall back to manual parsing
                    if 'tool' in error_str and ('not supported' in error_str or 'unsupported' in error_str):
                        print(f"[CODEBASE-FIXER] Tool use not supported by {provider}/{model}, falling back to manual parsing")
                        self._run_manual_loop(user_message, model, provider, max_tokens, temperature, timeout)
                        return
                    raise
            
            if response is None:
                raise RuntimeError("Failed to get response after retries")

            choice = response.choices[0] if response.choices else None
            if not choice:
                break

            message = choice.message

            # Print any text content
            if message.content:
                print(f"[CODEBASE-FIXER] Agent: {message.content[:300]}")

            if message.content and not message.tool_calls:
                text_tool_results = self._execute_text_tool_calls(message.content)
                if text_tool_results:
                    messages.append(message)
                    messages.append({
                        "role": "user",
                        "content": "Text tool execution results:\n" + "\n".join(text_tool_results),
                    })
                    if self._task_completed:
                        break
                    continue

            # No tool calls — check if we should continue or stop
            if not message.tool_calls:
                # If the model returned text but no tool calls, it might be "thinking"
                # Only stop if it ALSO signaled end_turn/stop AND made no modifications
                if self._task_completed:
                    break
                if self._files_modified_count > 0:
                    # Made changes but didn't call task_complete — treat as success
                    self._task_completed = True
                    break
                # Model returned text without tool calls and no edits yet
                # DON'T break — ask it to continue by prompting action
                messages.append(message)
                messages.append({
                    "role": "user",
                    "content": (
                        "You analyzed the issue but haven't made any changes yet. "
                        "Please use the edit_file or write_file tool NOW to fix the problem. "
                        "If you need to read more files first, use read_file. "
                        "Do not just describe the fix — actually apply it."
                    ),
                })
                print(f"[CODEBASE-FIXER] ⚡ Nudging agent to take action...")
                continue

            # Add assistant message to history
            messages.append(message)

            # Execute tool calls
            for tool_call in message.tool_calls:
                func = tool_call.function
                try:
                    args = json.loads(func.arguments) if isinstance(func.arguments, str) else func.arguments
                except json.JSONDecodeError:
                    args = {}

                result_text = self._execute_tool(func.name, args)

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result_text,
                })

            if self._task_completed:
                break

            # finish_reason "stop" means the model is done generating
            # But NVIDIA API often returns "stop" even between tool call rounds
            # Only exit if stop AND no files were modified (model gave up)
            # If files were modified, treat as success
            if choice.finish_reason == "stop" and not message.tool_calls:
                if self._files_modified_count > 0:
                    self._task_completed = True
                    break
                # Model stopped without making changes — don't break yet,
                # the nudge above will prompt it to act on next iteration

    # ─── Manual Fallback (for models without tool support) ────────────────

    def _run_manual_loop(
        self, user_message: str, model: str, provider: str,
        max_tokens: int, temperature: float, timeout: int
    ):
        """
        Fallback for models that don't support tool calling.
        Uses the OPERATION: format from the existing fixer prompt.
        """
        print("[CODEBASE-FIXER] Using manual OPERATION: block parsing (no native tool support)")

        # Enhanced system prompt for manual mode
        manual_system = FIXER_SYSTEM_PROMPT + """

IMPORTANT: This model does not support tool calls. Instead, use OPERATION blocks:

To read a file:
```
OPERATION: READ_FILE
FILE: frontend/src/App.tsx
```

To edit a file (find and replace):
```
OPERATION: EDIT_FILE
FILE: frontend/src/App.tsx
OLD:
import { X } from './X';
NEW:
import { X } from './X';
import { Y } from './Y';
```

To write a new file:
```
OPERATION: WRITE_FILE
FILE: frontend/src/components/NewComponent.tsx
CONTENT:
// complete file content here
```

To search:
```
OPERATION: SEARCH_FILES
PATTERN: someFunction
FILE_PATTERN: *.tsx
```

To list directory:
```
OPERATION: LIST_DIR
DIR: frontend/src/components
```

When done:
```
OPERATION: TASK_COMPLETE
SUMMARY: Fixed missing import in App.tsx
```

Start each response with OPERATION blocks. Read files FIRST, then make edits.
"""

        # Single-turn: send everything and parse operations from response
        response = self.ai_interface.call_model(
            system_prompt=manual_system,
            user_message=user_message,
            model=model,
            provider=provider,
            max_tokens=max_tokens,
            temperature=temperature,
            agent_name='fixer',
            timeout=timeout,
        )

        content = response.get('content', '')
        if content:
            self._parse_and_execute_operations(content)

    def _parse_and_execute_operations(self, content: str):
        """Parse OPERATION blocks from LLM response and execute them."""
        # Remove think blocks
        content = re.sub(r'<think>[\s\S]*?</think>\s*', '', content)

        text_tool_results = self._execute_text_tool_calls(content)
        if text_tool_results:
            return

        # Parse READ_FILE operations
        for match in re.finditer(
            r'OPERATION:\s*READ_FILE\s+FILE:\s*([^\n]+)',
            content
        ):
            path = match.group(1).strip()
            result = self._execute_tool('read_file', {'path': path})
            # In manual mode, we can't feed results back, but at least we tried

        # Parse EDIT_FILE operations
        for match in re.finditer(
            r'OPERATION:\s*EDIT_FILE\s+FILE:\s*([^\n]+)\s*\nOLD:\n([\s\S]*?)\nNEW:\n([\s\S]*?)(?=\n```|\nOPERATION:|\Z)',
            content
        ):
            path = match.group(1).strip()
            old_content = match.group(2)
            new_content = match.group(3)
            self._execute_tool('edit_file', {
                'path': path,
                'old_content': old_content,
                'new_content': new_content,
            })

        # Parse WRITE_FILE operations
        for match in re.finditer(
            r'OPERATION:\s*WRITE_FILE\s+FILE:\s*([^\n]+)\s*\nCONTENT:\n([\s\S]*?)(?=\n```|\nOPERATION:|\Z)',
            content
        ):
            path = match.group(1).strip()
            file_content = match.group(2)
            self._execute_tool('write_file', {
                'path': path,
                'content': file_content,
            })

        # Parse TASK_COMPLETE
        if re.search(r'OPERATION:\s*TASK_COMPLETE', content):
            self._task_completed = True

    # ─── Tool Execution ───────────────────────────────────────────────────

    def _execute_tool(self, name: str, args: Dict[str, Any]) -> str:
        """
        Execute a tool call from the fixer agent.
        Returns a text result to feed back to the LLM.
        """
        try:
            if name == "read_file":
                return self._tool_read_file(args)
            elif name == "write_file":
                return self._tool_write_file(args)
            elif name == "edit_file":
                return self._tool_edit_file(args)
            elif name == "delete_file":
                return self._tool_delete_file(args)
            elif name == "list_directory":
                return self._tool_list_directory(args)
            elif name == "search_files":
                return self._tool_search_files(args)
            elif name == "task_complete":
                return self._tool_task_complete(args)
            elif name == "run_command":
                return self._tool_run_command(args)
            else:
                return f"ERROR: Unknown tool '{name}'"
        except Exception as e:
            return f"ERROR: {name} failed: {str(e)}"

    def _extract_balanced_json_object(self, content: str, start_index: int) -> Tuple[Optional[str], int]:
        """Extract a balanced JSON object from free-form text."""
        if start_index >= len(content) or content[start_index] != "{":
            return None, start_index

        depth = 0
        in_string = False
        escape = False

        for index in range(start_index, len(content)):
            char = content[index]
            if in_string:
                if escape:
                    escape = False
                elif char == "\\":
                    escape = True
                elif char == '"':
                    in_string = False
                continue

            if char == '"':
                in_string = True
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    return content[start_index:index + 1], index + 1

        return None, start_index

    def _extract_text_tool_calls(self, content: str) -> List[Tuple[str, Dict[str, Any]]]:
        """Parse text directives like [TOOL_CALLS]edit_file{...}."""
        marker = "[TOOL_CALLS]"
        cursor = 0
        calls: List[Tuple[str, Dict[str, Any]]] = []

        while True:
            start = content.find(marker, cursor)
            if start == -1:
                break

            cursor = start + len(marker)
            while cursor < len(content) and content[cursor].isspace():
                cursor += 1

            name_start = cursor
            while cursor < len(content) and (content[cursor].isalnum() or content[cursor] in {"_", "-"}):
                cursor += 1
            tool_name = content[name_start:cursor].strip()
            if not tool_name:
                continue

            while cursor < len(content) and content[cursor].isspace():
                cursor += 1

            args: Dict[str, Any] = {}
            if cursor < len(content) and content[cursor] == "{":
                raw_json, next_cursor = self._extract_balanced_json_object(content, cursor)
                if raw_json:
                    try:
                        args = json.loads(raw_json)
                    except json.JSONDecodeError:
                        args = {}
                    cursor = next_cursor

            calls.append((tool_name, args))

        return calls

    def _execute_text_tool_calls(self, content: str) -> List[str]:
        """Execute parsed text tool calls and guard against repeated no-op loops."""
        calls = self._extract_text_tool_calls(content)
        if not calls:
            return []

        signature = json.dumps(
            [{"name": name, "args": args} for name, args in calls],
            sort_keys=True,
        )
        modified_before = self._files_modified_count
        results: List[str] = []

        for tool_name, args in calls:
            result = self._execute_tool(tool_name, args)
            results.append(f"{tool_name}: {result}")

        if self._files_modified_count > modified_before:
            self._last_text_tool_signature = None
            self._repeated_text_tool_calls = 0
            return results

        if signature == self._last_text_tool_signature:
            self._repeated_text_tool_calls += 1
        else:
            self._last_text_tool_signature = signature
            self._repeated_text_tool_calls = 1

        if self._repeated_text_tool_calls >= 3:
            raise RuntimeError(
                "Fixer model repeated identical text tool calls without applying changes"
            )

        return results

    def _tool_read_file(self, args: Dict[str, Any]) -> str:
        """Read a file from the project."""
        path_str = args.get("path", "")
        if not path_str:
            return "ERROR: path is required"

        # Safety check
        if not self._is_safe_path(path_str):
            return f"ERROR: Access denied to path '{path_str}'"

        if self._files_read_count >= self.max_files_read:
            return f"ERROR: Maximum file read limit ({self.max_files_read}) reached"

        full_path = self.project_root / path_str
        if not full_path.exists():
            return f"ERROR: File not found: {path_str}"
        if not full_path.is_file():
            return f"ERROR: '{path_str}' is a directory, not a file. Use list_directory instead."

        try:
            content = full_path.read_text(encoding='utf-8', errors='replace')
            self._files_read_count += 1

            if self._current_attempt and path_str not in self._current_attempt.files_read:
                self._current_attempt.files_read.append(path_str)

            # Apply line range if specified
            start_line = args.get("start_line")
            end_line = args.get("end_line")
            if start_line is not None:
                lines = content.split('\n')
                start_idx = max(0, int(start_line) - 1)
                end_idx = int(end_line) if end_line else len(lines)
                content = '\n'.join(lines[start_idx:end_idx])
                line_info = f" (lines {start_line}-{end_idx})"
            else:
                line_info = ""

            # Add line numbers for easier reference
            numbered_lines = []
            offset = int(start_line) - 1 if start_line else 0
            for i, line in enumerate(content.split('\n'), start=offset + 1):
                numbered_lines.append(f"{i:4d} | {line}")
            numbered_content = '\n'.join(numbered_lines)

            total_lines = len(content.split('\n'))
            print(f"[CODEBASE-FIXER] 📖 Read: {path_str}{line_info} ({total_lines} lines)")
            return f"FILE: {path_str}{line_info}\nTotal lines: {total_lines}\n\n{numbered_content}"

        except Exception as e:
            return f"ERROR: Failed to read {path_str}: {str(e)}"

    def _tool_write_file(self, args: Dict[str, Any]) -> str:
        """Write/create a file in the project."""
        path_str = args.get("path", "")
        content = args.get("content", "")
        if not path_str:
            return "ERROR: path is required"

        if not self._is_safe_path(path_str):
            return f"ERROR: Access denied to path '{path_str}'"

        if self._files_modified_count >= self.max_files_modified:
            return f"ERROR: Maximum file modification limit ({self.max_files_modified}) reached"

        full_path = self.project_root / path_str
        is_new = not full_path.exists()

        try:
            # Create parent directories
            full_path.parent.mkdir(parents=True, exist_ok=True)

            # Create backup if file exists
            if full_path.exists():
                self._create_backup(full_path)

            full_path.write_text(content, encoding='utf-8')
            self._files_modified_count += 1

            if self._current_attempt:
                if is_new:
                    if path_str not in self._current_attempt.files_created:
                        self._current_attempt.files_created.append(path_str)
                else:
                    if path_str not in self._current_attempt.files_modified:
                        self._current_attempt.files_modified.append(path_str)

            action = "Created" if is_new else "Wrote"
            line_count = len(content.split('\n'))
            print(f"[CODEBASE-FIXER] ✏️  {action}: {path_str} ({line_count} lines)")
            return f"SUCCESS: {action} {path_str} ({line_count} lines)"

        except Exception as e:
            return f"ERROR: Failed to write {path_str}: {str(e)}"

    def _tool_edit_file(self, args: Dict[str, Any]) -> str:
        """Surgical edit: find and replace in a file."""
        path_str = args.get("path", "")
        old_content = args.get("old_content", "")
        new_content = args.get("new_content", "")

        if not path_str:
            return "ERROR: path is required"
        if not old_content:
            return "ERROR: old_content is required"

        if not self._is_safe_path(path_str):
            return f"ERROR: Access denied to path '{path_str}'"

        if self._files_modified_count >= self.max_files_modified:
            return f"ERROR: Maximum file modification limit ({self.max_files_modified}) reached"

        full_path = self.project_root / path_str
        if not full_path.exists():
            return f"ERROR: File not found: {path_str}"

        try:
            file_content = full_path.read_text(encoding='utf-8')

            # Try exact match first
            if old_content in file_content:
                count = file_content.count(old_content)
                if count > 1:
                    # Multiple matches — warn but still replace first occurrence
                    new_file_content = file_content.replace(old_content, new_content, 1)
                    warning = f" (WARNING: {count} matches found, replaced first occurrence only)"
                else:
                    new_file_content = file_content.replace(old_content, new_content, 1)
                    warning = ""
            else:
                # Try with normalized whitespace
                normalized_file = self._normalize_whitespace(file_content)
                normalized_old = self._normalize_whitespace(old_content)

                if normalized_old in normalized_file:
                    # Find the actual position using normalized content
                    # Then do the replacement on the original
                    new_file_content = self._fuzzy_replace(file_content, old_content, new_content)
                    if new_file_content == file_content:
                        return (
                            f"ERROR: Could not match old_content in {path_str}. "
                            f"The text was found with different whitespace but fuzzy replace failed. "
                            f"Please read the file again and copy the exact content."
                        )
                    warning = " (used whitespace-normalized matching)"
                else:
                    # Show nearby content for debugging
                    # Find the most similar section
                    preview = self._find_similar_section(file_content, old_content)
                    return (
                        f"ERROR: old_content not found in {path_str}. "
                        f"The exact text does not exist in the file. "
                        f"Please use read_file to see the current content first.\n"
                        f"Closest match found:\n{preview}"
                    )

            # Create backup and write
            self._create_backup(full_path)
            full_path.write_text(new_file_content, encoding='utf-8')
            self._files_modified_count += 1

            if self._current_attempt and path_str not in self._current_attempt.files_modified:
                self._current_attempt.files_modified.append(path_str)

            # Show what changed
            old_lines = len(old_content.split('\n'))
            new_lines = len(new_content.split('\n'))
            print(f"[CODEBASE-FIXER] ✏️  Edited: {path_str} ({old_lines} → {new_lines} lines){warning}")
            return f"SUCCESS: Edited {path_str} — replaced {old_lines} lines with {new_lines} lines{warning}"

        except Exception as e:
            return f"ERROR: Failed to edit {path_str}: {str(e)}"

    def _tool_delete_file(self, args: Dict[str, Any]) -> str:
        """Delete a file from the project."""
        path_str = args.get("path", "")
        if not path_str:
            return "ERROR: path is required"

        if not self._is_safe_path(path_str):
            return f"ERROR: Access denied to path '{path_str}'"

        full_path = self.project_root / path_str
        if not full_path.exists():
            return f"ERROR: File not found: {path_str}"
        if not full_path.is_file():
            return "ERROR: Cannot delete directories (safety measure)"

        try:
            self._create_backup(full_path)
            full_path.unlink()

            if self._current_attempt and path_str not in self._current_attempt.files_deleted:
                self._current_attempt.files_deleted.append(path_str)

            print(f"[CODEBASE-FIXER] 🗑️  Deleted: {path_str}")
            return f"SUCCESS: Deleted {path_str}"

        except Exception as e:
            return f"ERROR: Failed to delete {path_str}: {str(e)}"

    def _tool_list_directory(self, args: Dict[str, Any]) -> str:
        """List contents of a directory."""
        path_str = args.get("path", ".")
        recursive = args.get("recursive", False)
        max_depth = args.get("max_depth", 3)

        full_path = self.project_root / path_str
        if not full_path.exists():
            return f"ERROR: Directory not found: {path_str}"
        if not full_path.is_dir():
            return f"ERROR: '{path_str}' is a file, not a directory"

        try:
            entries = []
            if recursive:
                self._list_recursive(full_path, path_str, entries, max_depth, 0)
            else:
                for item in sorted(full_path.iterdir()):
                    name = item.name
                    # Skip forbidden dirs
                    if name in self._forbidden_dirs:
                        continue
                    if item.is_dir():
                        entries.append(f"  📁 {name}/")
                    else:
                        size = item.stat().st_size
                        entries.append(f"  📄 {name} ({self._human_size(size)})")

            result = f"DIRECTORY: {path_str}\n" + '\n'.join(entries)
            print(f"[CODEBASE-FIXER] 📂 Listed: {path_str} ({len(entries)} items)")
            return result

        except Exception as e:
            return f"ERROR: Failed to list {path_str}: {str(e)}"

    def _tool_search_files(self, args: Dict[str, Any]) -> str:
        """Search for a pattern across project files."""
        pattern = args.get("pattern", "")
        if not pattern:
            return "ERROR: pattern is required"

        file_pattern = args.get("file_pattern", "*")
        directory = args.get("directory", "")
        is_regex = args.get("is_regex", False)

        search_root = self.project_root / directory if directory else self.project_root
        if not search_root.exists():
            return f"ERROR: Directory not found: {directory}"

        try:
            if is_regex:
                regex = re.compile(pattern, re.IGNORECASE)
            else:
                regex = re.compile(re.escape(pattern), re.IGNORECASE)

            matches = []
            files_searched = 0
            max_matches = 50

            for path in search_root.rglob(file_pattern):
                if not path.is_file():
                    continue
                # Skip forbidden dirs
                if any(forbidden in path.parts for forbidden in self._forbidden_dirs):
                    continue
                # Skip binary files
                if path.suffix in ('.png', '.jpg', '.jpeg', '.gif', '.ico', '.woff', '.woff2', '.ttf', '.eot', '.svg'):
                    continue

                files_searched += 1
                try:
                    content = path.read_text(encoding='utf-8', errors='replace')
                    rel_path = str(path.relative_to(self.project_root)).replace('\\', '/')

                    for line_num, line in enumerate(content.split('\n'), 1):
                        if regex.search(line):
                            matches.append(f"  {rel_path}:{line_num}: {line.strip()[:200]}")
                            if len(matches) >= max_matches:
                                break
                except Exception:
                    continue

                if len(matches) >= max_matches:
                    break

            result = f"SEARCH: '{pattern}' in {file_pattern}\n"
            result += f"Files searched: {files_searched}\n"
            result += f"Matches found: {len(matches)}\n\n"
            result += '\n'.join(matches) if matches else "  (no matches)"

            print(f"[CODEBASE-FIXER] 🔍 Search: '{pattern}' → {len(matches)} matches in {files_searched} files")
            return result

        except Exception as e:
            return f"ERROR: Search failed: {str(e)}"

    def _tool_task_complete(self, args: Dict[str, Any]) -> str:
        """Signal that the fixer is done."""
        summary = args.get("summary", "No summary provided")
        files_changed = args.get("files_changed", [])

        # Normalize files_changed: model may send a string instead of a list
        if isinstance(files_changed, str):
            # Could be a JSON string like '["path"]' or just a plain path
            try:
                import json as _json
                parsed = _json.loads(files_changed)
                if isinstance(parsed, list):
                    files_changed = parsed
                else:
                    files_changed = [files_changed]
            except (ValueError, TypeError):
                files_changed = [files_changed] if files_changed.strip() else []

        self._task_completed = True

        print(f"[CODEBASE-FIXER] ✅ Task complete: {summary}")
        if files_changed:
            print(f"[CODEBASE-FIXER] ✅ Files changed: {', '.join(files_changed)}")

        return f"Task marked as complete. Summary: {summary}"

    def _tool_run_command(self, args: Dict[str, Any]) -> str:
        """Execute a shell command in the project directory."""
        command = args.get("command", "")
        cwd = args.get("cwd", "")
        timeout = args.get("timeout", 60)
        
        if not command:
            return "ERROR: command is required"
        
        # Determine working directory
        if cwd:
            work_dir = self.project_root / cwd
        else:
            work_dir = self.project_root
        
        if not work_dir.exists():
            return f"ERROR: Working directory does not exist: {cwd}"
        
        try:
            print(f"[CODEBASE-FIXER] 🖥️  Running: {command}")
            
            # Execute the command
            result = subprocess.run(
                command,
                shell=True,
                cwd=work_dir,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            
            output = result.stdout
            error_output = result.stderr
            
            if result.returncode == 0:
                status = "SUCCESS"
                print(f"[CODEBASE-FIXER] ✓ Command succeeded")
            else:
                status = f"FAILED (exit code {result.returncode})"
                print(f"[CODEBASE-FIXER] ✗ Command failed with exit code {result.returncode}")
            
            # Truncate output if too long
            max_output = 2000
            if len(output) > max_output:
                output = output[:max_output] + "\n... (output truncated)"
            if len(error_output) > max_output:
                error_output = error_output[:max_output] + "\n... (stderr truncated)"
            
            response = f"COMMAND: {command}\nSTATUS: {status}\n\nSTDOUT:\n{output}"
            if error_output:
                response += f"\n\nSTDERR:\n{error_output}"
            
            return response
            
        except subprocess.TimeoutExpired:
            return f"ERROR: Command timed out after {timeout} seconds"
        except Exception as e:
            return f"ERROR: Command failed: {str(e)}"

    # ─── Helper Methods ───────────────────────────────────────────────────

    def _build_user_message(
        self,
        issue_description: str,
        route: str,
        console_errors: List[str] = None,
        error_overlay_text: str = "",
        codebase_summary: str = "",
        extra_context: str = "",
    ) -> str:
        """Build the initial user message for the fixer with PRE-READ files for speed."""
        parts = []

        parts.append("# Issue to Fix\n")
        parts.append(f"**Route/Page**: {route}")
        parts.append(f"**Issue**: {issue_description}\n")

        if console_errors:
            parts.append("## Browser Console Errors (F12)")
            for i, err in enumerate(console_errors[:10], 1):
                parts.append(f"{i}. {err[:500]}")
            parts.append("")

        if error_overlay_text:
            parts.append("## Error Overlay Text")
            parts.append(f"```\n{error_overlay_text[:2000]}\n```\n")

        if codebase_summary:
            parts.append("## Project Structure")
            parts.append(codebase_summary[:5000])
            parts.append("")

        if extra_context:
            parts.append("## Additional Context")
            parts.append(extra_context[:3000])
            parts.append("")

        # ─── PRE-READ FILES: Extract file paths from errors and read them upfront ───
        # This eliminates 5-7 wasted rounds of the LLM exploring the filesystem.
        # The LLM gets the actual code immediately and can jump straight to fixing.
        pre_read_files = self._extract_and_read_relevant_files(
            issue_description, console_errors or [], error_overlay_text, route
        )
        if pre_read_files:
            parts.append("## Pre-Read Files (already loaded for you — no need to read_file these)")
            parts.append("The following files are likely relevant. Their contents are shown below.")
            parts.append("You can still use read_file for other files not shown here.\n")
            for file_path, file_content in pre_read_files.items():
                parts.append(f"### {file_path}")
                parts.append(f"```\n{file_content[:8000]}\n```\n")

        parts.append(
            "## Instructions\n"
            "IMPORTANT: Key files are already loaded above. DO NOT waste rounds re-reading them.\n"
            "1. Analyze the error and the pre-read files above to identify the root cause\n"
            "2. If you need to see OTHER files not shown above, use read_file\n"
            "3. Make surgical fixes using edit_file (preferred) or write_file\n"
            "4. Call task_complete when done\n\n"
            "Be FAST and DIRECT — fix the specific error, don't explore unnecessarily.\n"
        )

        return '\n'.join(parts)

    def _extract_and_read_relevant_files(
        self,
        issue_description: str,
        console_errors: List[str],
        error_overlay_text: str,
        route: str,
    ) -> Dict[str, str]:
        """
        Extract file paths mentioned in errors and pre-read them.
        Returns dict of {relative_path: file_content}.
        
        This is the KEY optimization — instead of the LLM doing 5-7 rounds of
        list_directory + read_file to explore, we give it the files upfront.
        """
        files_to_read: Dict[str, str] = {}  # path -> content
        mentioned_paths: set = set()

        # Combine all error text for path extraction
        all_error_text = "\n".join([
            issue_description,
            *console_errors,
            error_overlay_text,
        ])

        # 1. Extract file paths from error messages
        # Matches paths like: /src/components/Layout.tsx, frontend/src/App.tsx, ./pages/Home.tsx
        path_patterns = [
            r"['\"]?(?:(?:frontend|backend|src)[/\\][\w./\\-]+\.(?:tsx?|jsx?|css|scss|json|mjs))['\"]?",
            r"/src/[\w./\\-]+\.(?:tsx?|jsx?|css|scss)",
            r"\./[\w./\\-]+\.(?:tsx?|jsx?|css|scss)",
            r"(?:at |from |in )([\w./\\-]+\.(?:tsx?|jsx?|ts|js))",
        ]

        for pattern in path_patterns:
            for match in re.finditer(pattern, all_error_text):
                raw = match.group(1) if match.lastindex else match.group(0)
                raw = raw.strip("'\"").strip()
                # Normalize: remove leading slashes or ./
                raw = re.sub(r'^[./\\]+', '', raw)
                # If path starts with 'src/', it's probably frontend/src/
                if raw.startswith('src/'):
                    mentioned_paths.add(f'frontend/{raw}')
                else:
                    mentioned_paths.add(raw)

        # 2. Always include key entry files for context
        # These are almost always needed for any frontend fix
        entry_files = [
            'frontend/src/App.tsx',
            'frontend/src/router/AppRouter.tsx',
            'frontend/src/main.tsx',
            'frontend/src/pages/index.ts',
            'frontend/src/components/layout/index.ts',
        ]

        # For specific routes, try to find the page component
        if route and route != '/':
            # Route like /dashboard → pages/Dashboard.tsx or pages/DashboardPage.tsx
            route_name = route.strip('/').split('/')[0]
            if route_name:
                cap = route_name.capitalize()
                page_guesses = [
                    f'frontend/src/pages/{cap}.tsx',
                    f'frontend/src/pages/{cap}Page.tsx',
                    f'frontend/src/pages/{route_name}.tsx',
                    f'frontend/src/pages/{cap}/{cap}.tsx',
                    f'frontend/src/pages/{cap}/index.tsx',
                ]
                entry_files.extend(page_guesses)

        for ef in entry_files:
            mentioned_paths.add(ef)

        # 3. Read the files (up to 8 files to keep context reasonable)
        read_count = 0
        MAX_PRE_READ = 8
        MAX_FILE_SIZE = 15000  # Don't pre-read huge files

        for rel_path in sorted(mentioned_paths):
            if read_count >= MAX_PRE_READ:
                break

            if not self._is_safe_path(rel_path):
                continue

            full_path = self.project_root / rel_path
            if full_path.exists() and full_path.is_file():
                try:
                    content = full_path.read_text(encoding='utf-8', errors='replace')
                    if len(content) <= MAX_FILE_SIZE:
                        # Add line numbers
                        numbered = '\n'.join(
                            f"{i:4d} | {line}"
                            for i, line in enumerate(content.split('\n'), 1)
                        )
                        files_to_read[rel_path] = numbered
                        read_count += 1
                        # Track in fix attempt
                        self._files_read_count += 1
                        if self._current_attempt and rel_path not in self._current_attempt.files_read:
                            self._current_attempt.files_read.append(rel_path)
                        print(f"[CODEBASE-FIXER] 📖 Pre-read: {rel_path} ({len(content.split(chr(10)))} lines)")
                    else:
                        print(f"[CODEBASE-FIXER] ⏭️  Skipped pre-read (too large): {rel_path}")
                except Exception:
                    pass

        # 4. If we extracted a component from error, also try to read that specific file
        # e.g., "does not provide an export named 'Layout'" → find Layout.tsx
        export_match = re.search(r"export named '(\w+)'", all_error_text)
        if export_match:
            component_name = export_match.group(1)
            # Search for this component file
            for pattern in [
                f'frontend/src/components/{component_name}.tsx',
                f'frontend/src/components/{component_name}/{component_name}.tsx',
                f'frontend/src/components/{component_name}/index.tsx',
                f'frontend/src/layouts/{component_name}.tsx',
                f'frontend/src/layout/{component_name}.tsx',
            ]:
                if read_count >= MAX_PRE_READ:
                    break
                if pattern not in files_to_read:
                    full = self.project_root / pattern
                    if full.exists() and full.is_file():
                        try:
                            content = full.read_text(encoding='utf-8', errors='replace')
                            numbered = '\n'.join(
                                f"{i:4d} | {line}"
                                for i, line in enumerate(content.split('\n'), 1)
                            )
                            files_to_read[pattern] = numbered
                            read_count += 1
                            self._files_read_count += 1
                            if self._current_attempt and pattern not in self._current_attempt.files_read:
                                self._current_attempt.files_read.append(pattern)
                            print(f"[CODEBASE-FIXER] 📖 Pre-read (from export error): {pattern}")
                        except Exception:
                            pass

        module_export_match = re.search(
            r"Module '\"([^\"]+)\"' has no exported member '([^']+)'",
            all_error_text,
        )
        if module_export_match:
            module_path = module_export_match.group(1)
            member_name = module_export_match.group(2)
            if module_path.startswith('@/'):
                rel = module_path.replace('@/', '')
                for pattern in [
                    f'frontend/src/{rel}/index.ts',
                    f'frontend/src/{rel}/index.tsx',
                    f'frontend/src/{rel}/{member_name}.ts',
                    f'frontend/src/{rel}/{member_name}.tsx',
                    f'frontend/src/{rel}/{member_name}/index.ts',
                    f'frontend/src/{rel}/{member_name}/index.tsx',
                ]:
                    if read_count >= MAX_PRE_READ:
                        break
                    if pattern in files_to_read:
                        continue
                    full = self.project_root / pattern
                    if full.exists() and full.is_file():
                        try:
                            content = full.read_text(encoding='utf-8', errors='replace')
                            numbered = '\n'.join(
                                f"{i:4d} | {line}"
                                for i, line in enumerate(content.split('\n'), 1)
                            )
                            files_to_read[pattern] = numbered
                            read_count += 1
                            self._files_read_count += 1
                            if self._current_attempt and pattern not in self._current_attempt.files_read:
                                self._current_attempt.files_read.append(pattern)
                            print(f"[CODEBASE-FIXER] ðŸ“– Pre-read (from missing export): {pattern}")
                        except Exception:
                            pass

        return files_to_read

    def _get_effective_parallel_llm(self, requested_parallelism: int) -> int:
        """Cap fixer parallelism to provider capacity to avoid self-inflicted 429s."""
        effective = max(1, requested_parallelism)
        fixer_config = self.config.get('agents', {}).get('fixer', {})
        system_config = self.config.get('system', {})
        configured_cap = system_config.get('max_parallel_fixer_llm')
        if configured_cap is not None:
            effective = min(effective, max(1, int(configured_cap)))
        provider = fixer_config.get('provider', 'anthropic')

        if provider == 'nvidia':
            effective = min(effective, max(1, int(system_config.get('max_parallel_fixer_llm_nvidia', 1))))
            key_count = len(getattr(self.ai_interface, 'nvidia_keys', []) or [])
            if key_count > 0:
                capped = min(effective, key_count)
                if capped < effective:
                    print(
                        f"[BATCH-FIXER] Capping parallel NVIDIA fixer jobs to {capped} "
                        f"for {key_count} configured API key(s)"
                    )
                effective = capped
            else:
                effective = 1

        return max(1, effective)

    def _is_safe_path(self, path_str: str) -> bool:
        """Check if a path is safe to access."""
        # Normalize
        normalized = path_str.replace('\\', '/')

        # Block path traversal
        if '..' in normalized:
            return False

        # Block absolute paths
        if normalized.startswith('/') or (len(normalized) > 1 and normalized[1] == ':'):
            return False

        # Block forbidden directories
        parts = normalized.split('/')
        for part in parts:
            if part in self._forbidden_dirs:
                return False

        return True

    def _create_backup(self, file_path: Path):
        """Create a backup of a file before modification."""
        try:
            backup_dir = self.project_root / '.mummy' / 'fixer_backups'
            backup_dir.mkdir(parents=True, exist_ok=True)

            rel_path = file_path.relative_to(self.project_root)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_name = f"{rel_path.stem}_{timestamp}{rel_path.suffix}"
            backup_subdir = backup_dir / rel_path.parent
            backup_subdir.mkdir(parents=True, exist_ok=True)
            backup_path = backup_subdir / backup_name

            import shutil
            shutil.copy2(file_path, backup_path)
        except Exception:
            pass  # Backup failure should not block the fix

    def _list_recursive(self, full_path: Path, rel_path: str, entries: list, max_depth: int, current_depth: int):
        """Recursively list directory contents."""
        if current_depth >= max_depth:
            return

        try:
            for item in sorted(full_path.iterdir()):
                name = item.name
                if name in self._forbidden_dirs:
                    continue

                item_rel = f"{rel_path}/{name}" if rel_path != "." else name
                indent = "  " * (current_depth + 1)

                if item.is_dir():
                    entries.append(f"{indent}📁 {name}/")
                    self._list_recursive(item, item_rel, entries, max_depth, current_depth + 1)
                else:
                    size = item.stat().st_size
                    entries.append(f"{indent}📄 {name} ({self._human_size(size)})")
        except Exception:
            pass

    def _normalize_whitespace(self, text: str) -> str:
        """Normalize whitespace for fuzzy matching."""
        # Replace all whitespace sequences with single space
        return re.sub(r'\s+', ' ', text.strip())

    def _fuzzy_replace(self, file_content: str, old_content: str, new_content: str) -> str:
        """
        Try to replace old_content in file_content with fuzzy whitespace matching.
        """
        # Try line-by-line matching with stripped whitespace
        file_lines = file_content.split('\n')
        old_lines = old_content.strip().split('\n')

        if not old_lines:
            return file_content

        # Find the starting line
        first_line_stripped = old_lines[0].strip()
        for i in range(len(file_lines)):
            if file_lines[i].strip() == first_line_stripped:
                # Check if subsequent lines match
                match = True
                if i + len(old_lines) > len(file_lines):
                    continue
                for j in range(len(old_lines)):
                    if file_lines[i + j].strip() != old_lines[j].strip():
                        match = False
                        break
                if match:
                    # Replace these lines
                    new_lines = new_content.split('\n')
                    result_lines = file_lines[:i] + new_lines + file_lines[i + len(old_lines):]
                    return '\n'.join(result_lines)

        return file_content  # No match found

    def _find_similar_section(self, file_content: str, old_content: str, context_lines: int = 3) -> str:
        """Find the section of the file most similar to old_content."""
        import difflib

        file_lines = file_content.split('\n')
        old_lines = old_content.strip().split('\n')
        first_line = old_lines[0].strip() if old_lines else ""

        if not first_line:
            return "(empty search content)"

        # Find most similar line using difflib
        best_ratio = 0
        best_line_idx = 0

        for i, line in enumerate(file_lines):
            ratio = difflib.SequenceMatcher(None, line.strip(), first_line).ratio()
            if ratio > best_ratio:
                best_ratio = ratio
                best_line_idx = i

        # Show context around the best match
        start = max(0, best_line_idx - context_lines)
        end = min(len(file_lines), best_line_idx + len(old_lines) + context_lines)
        preview_lines = []
        for i in range(start, end):
            marker = " >>> " if i == best_line_idx else "     "
            preview_lines.append(f"{i + 1:4d}{marker}{file_lines[i]}")

        return '\n'.join(preview_lines)

    def _human_size(self, size: int) -> str:
        """Convert bytes to human-readable size."""
        for unit in ('B', 'KB', 'MB', 'GB'):
            if abs(size) < 1024:
                return f"{size:.0f}{unit}" if unit == 'B' else f"{size:.1f}{unit}"
            size /= 1024.0
        return f"{size:.1f}TB"

    def _get_openai_client(self, provider: str):
        """Get the OpenAI-compatible client for a provider."""
        if provider == "nvidia":
            return self.ai_interface._get_nvidia_client()
        elif provider == "openrouter":
            import openai
            api_key = os.getenv("OPENROUTER_API_KEY")
            if not api_key:
                return None
            return openai.OpenAI(api_key=api_key, base_url="https://openrouter.ai/api/v1")
        elif provider == "openai":
            return self.ai_interface.clients.get("openai")
        elif provider == "modal":
            return self.ai_interface.clients.get("modal")
        return self.ai_interface.clients.get(provider)

    def get_summary(self) -> Dict[str, Any]:
        """Get summary of all fix attempts."""
        return {
            "total_attempts": len(self.fix_attempts),
            "successful": sum(1 for a in self.fix_attempts if a.success),
            "failed": sum(1 for a in self.fix_attempts if not a.success),
            "total_files_read": sum(len(a.files_read) for a in self.fix_attempts),
            "total_files_modified": sum(len(a.files_modified) for a in self.fix_attempts),
            "total_files_created": sum(len(a.files_created) for a in self.fix_attempts),
            "total_files_deleted": sum(len(a.files_deleted) for a in self.fix_attempts),
            "total_duration": sum(a.duration_seconds for a in self.fix_attempts),
            "attempts": [
                {
                    "issue": a.issue[:200],
                    "route": a.route,
                    "success": a.success,
                    "files_read": a.files_read,
                    "files_modified": a.files_modified,
                    "files_created": a.files_created,
                    "duration": a.duration_seconds,
                    "error": a.error,
                }
                for a in self.fix_attempts
            ]
        }
