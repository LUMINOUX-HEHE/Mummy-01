"""
Project Validator Module for MUMMY
Catches all identified mistake categories before workflow completion.

This module provides comprehensive validation to prevent:
1. Duplicate project structures
2. Inconsistent dependencies
3. Invalid test files (shell commands instead of tests)
4. Wrong language files in projects
5. Missing implementations
6. Undefined component imports
7. Missing routes
8. Hardcoded URLs
9. Utility bugs
10. Path alias issues
11. Empty placeholder pages
12. Missing backend implementations
13. Cross frontend/backend imports
"""

import re
import json
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from enum import Enum


class MistakeSeverity(Enum):
    CRITICAL = "critical"      # Blocks project from running
    HIGH = "high"             # Major functionality broken
    MEDIUM = "medium"         # Quality issues
    LOW = "low"              # Minor improvements


@dataclass
class MistakeReport:
    """Report of a detected mistake"""
    mistake_id: int
    name: str
    severity: MistakeSeverity
    category: str
    description: str
    affected_files: List[str]
    fix_suggestion: str
    auto_fixable: bool = False


@dataclass
class ProjectValidationResult:
    """Result of comprehensive project validation"""
    is_valid: bool
    mistakes: List[MistakeReport] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    stats: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def critical_count(self) -> int:
        return sum(1 for m in self.mistakes if m.severity == MistakeSeverity.CRITICAL)
    
    @property
    def high_count(self) -> int:
        return sum(1 for m in self.mistakes if m.severity == MistakeSeverity.HIGH)
    
    @property
    def medium_count(self) -> int:
        return sum(1 for m in self.mistakes if m.severity == MistakeSeverity.MEDIUM)


class ProjectValidator:
    """
    Comprehensive project validator that catches all known mistake categories.
    
    This validator runs after code generation to ensure:
    - Single source of truth for project structure
    - Consistent dependencies
    - Valid test files
    - Correct language files
    - Complete implementations
    - Valid imports and routes
    """
    
    # Shell command patterns that indicate invalid test files
    SHELL_COMMAND_PATTERNS = [
        r'^npm\s+',
        r'^yarn\s+',
        r'^pnpm\s+',
        r'^npx\s+',
        r'^cd\s+',
        r'^rm\s+',
        r'^mkdir\s+',
        r'^ls\s+',
        r'^cat\s+',
        r'^echo\s+',
        r'^touch\s+',
        r'^chmod\s+',
        r'^git\s+',
        r'^docker\s+',
        r'^#\s*!/bin/',
        r'^\$\s+',  # Shell prompt
    ]
    
    # Test file patterns that should contain actual test code
    TEST_FILE_PATTERNS = [
        r'describe\s*\(',
        r'it\s*\(',
        r'test\s*\(',
        r'expect\s*\(',
        r'beforeEach\s*\(',
        r'afterEach\s*\(',
        r'@test',
        r'@Test',
        r'def\s+test_',
        r'assert\s+',
        r'assertThat\s*\(',
    ]
    
    # Python file patterns
    PYTHON_PATTERNS = [
        r'^import\s+\w+',
        r'^from\s+\w+\s+import',
        r'^def\s+\w+\s*\(',
        r'^class\s+\w+.*:',
        r'if\s+__name__\s*==\s*[\'"]__main__[\'"]',
    ]
    
    # TypeScript/JavaScript patterns
    TS_JS_PATTERNS = [
        r'^import\s+',
        r'^export\s+',
        r'^const\s+\w+\s*=',
        r'^function\s+\w+',
        r'^class\s+\w+',
        r'interface\s+\w+',
        r'type\s+\w+',
    ]
    
    def __init__(self, project_root: Path, tech_stack: Dict[str, Any] = None):
        self.project_root = Path(project_root)
        self.tech_stack = tech_stack or {}
        self.mistakes: List[MistakeReport] = []
        self.warnings: List[str] = []
        
    def validate_all(self) -> ProjectValidationResult:
        """
        Run all validation checks and return comprehensive result.
        
        Returns:
            ProjectValidationResult with all detected mistakes
        """
        self.mistakes = []
        self.warnings = []
        
        # Run all mistake checks
        self._check_duplicate_structure()
        self._check_inconsistent_dependencies()
        self._check_invalid_test_files()
        self._check_wrong_language_files()
        self._check_missing_implementations()
        self._check_undefined_imports()
        self._check_missing_routes()
        self._check_hardcoded_urls()
        self._check_utility_bugs()
        self._check_path_aliases()
        self._check_empty_pages()
        self._check_cross_boundary_imports()
        self._check_backend_completeness()
        
        # Determine overall validity
        is_valid = all(
            m.severity not in [MistakeSeverity.CRITICAL, MistakeSeverity.HIGH]
            for m in self.mistakes
        )
        
        return ProjectValidationResult(
            is_valid=is_valid,
            mistakes=self.mistakes,
            warnings=self.warnings,
            stats=self._generate_stats()
        )
    
    def _generate_stats(self) -> Dict[str, Any]:
        """Generate statistics about the project"""
        stats = {
            'total_files': 0,
            'ts_files': 0,
            'tsx_files': 0,
            'py_files': 0,
            'json_files': 0,
            'test_files': 0,
        }
        
        for file_path in self.project_root.rglob('*'):
            if file_path.is_file() and 'node_modules' not in str(file_path):
                stats['total_files'] += 1
                ext = file_path.suffix.lower()
                if ext == '.ts':
                    stats['ts_files'] += 1
                elif ext == '.tsx':
                    stats['tsx_files'] += 1
                elif ext == '.py':
                    stats['py_files'] += 1
                elif ext == '.json':
                    stats['json_files'] += 1
                elif '.test.' in file_path.name or '.spec.' in file_path.name:
                    stats['test_files'] += 1
        
        return stats
    
    # =========================================================================
    # MISTAKE #1: Duplicate Project Structure
    # =========================================================================
    
    def _check_duplicate_structure(self):
        """
        Check for duplicate project structures (frontend/src vs src/).
        
        This catches when Mummy generates code in both:
        - frontend/src/ (expected location)
        - src/ (incorrect root location)
        """
        frontend_src = self.project_root / 'frontend' / 'src'
        root_src = self.project_root / 'src'
        
        if not frontend_src.exists() or not root_src.exists():
            return
        
        # Check for conflicting files
        conflicting_files = []
        
        # Check for App.tsx in both locations
        if (frontend_src / 'App.tsx').exists() and (root_src / 'App.tsx').exists():
            conflicting_files.append('App.tsx')
        
        # Check for pages in both locations
        frontend_pages = frontend_src / 'pages'
        root_pages = root_src / 'pages'
        
        if frontend_pages.exists() and root_pages.exists():
            frontend_page_names = {f.name for f in frontend_pages.glob('*.tsx')}
            root_page_names = {f.name for f in root_pages.glob('*.tsx')}
            common_pages = frontend_page_names & root_page_names
            if common_pages:
                conflicting_files.extend([f'pages/{p}' for p in common_pages])
        
        # Check for components in both locations
        frontend_components = frontend_src / 'components'
        root_components = root_src / 'components'
        
        if frontend_components.exists() and root_components.exists():
            # Check for Layout.tsx specifically
            if (frontend_components / 'layout' / 'Layout.tsx').exists() and \
               (root_components / 'layout' / 'Layout.tsx').exists():
                conflicting_files.append('components/layout/Layout.tsx')
        
        if conflicting_files:
            self.mistakes.append(MistakeReport(
                mistake_id=1,
                name="Duplicate Project Structure",
                severity=MistakeSeverity.CRITICAL,
                category="Architecture",
                description=f"Two conflicting frontend implementations exist: frontend/src/ and src/. "
                           f"Conflicting files: {', '.join(conflicting_files[:5])}",
                affected_files=[str(self.project_root / 'frontend' / 'src'), 
                               str(self.project_root / 'src')],
                fix_suggestion="Consolidate to a single source structure. Use frontend/src/ for fullstack projects "
                              "or src/ for frontend-only projects. Remove the duplicate directory.",
                auto_fixable=True
            ))
        
        # =========================================================================
        # MISTAKE #1b: Backend Inside Frontend (NEW CHECK)
        # =========================================================================
        # Check for backend code incorrectly placed inside frontend folder
        frontend_dir = self.project_root / 'frontend'
        backend_inside_frontend = frontend_dir / 'backend'
        
        if backend_inside_frontend.exists() and backend_inside_frontend.is_dir():
            # Count files in frontend/backend/
            backend_files = list(backend_inside_frontend.rglob('*'))
            backend_file_count = len([f for f in backend_files if f.is_file()])
            
            # Also check for proper backend location
            proper_backend = self.project_root / 'backend'
            has_proper_backend = proper_backend.exists() and proper_backend.is_dir()
            
            if backend_file_count > 0:
                self.mistakes.append(MistakeReport(
                    mistake_id=1,
                    name="Backend Code Inside Frontend Folder",
                    severity=MistakeSeverity.CRITICAL,
                    category="Architecture",
                    description=f"Backend code found in frontend/backend/ ({backend_file_count} files). "
                               f"This should be in the root backend/ folder instead.",
                    affected_files=[str(backend_inside_frontend)],
                    fix_suggestion="Move frontend/backend/ contents to backend/ folder, then delete frontend/backend/",
                    auto_fixable=True
                ))
    
    # =========================================================================
    # MISTAKE #2: Inconsistent Dependencies
    # =========================================================================
    
    def _check_inconsistent_dependencies(self):
        """
        Check for inconsistent dependencies across package.json files.
        
        This catches when:
        - Root package.json has react-router-dom but missing axios
        - Frontend package.json has axios but missing react-router-dom
        """
        root_package = self.project_root / 'package.json'
        frontend_package = self.project_root / 'frontend' / 'package.json'
        
        if not root_package.exists() and not frontend_package.exists():
            return
        
        # Common required dependencies for React + TypeScript projects
        REQUIRED_DEPS = {
            'react': 'React library',
            'react-dom': 'React DOM',
            'react-router-dom': 'Routing',
            'axios': 'HTTP client',
        }
        
        # Optional but commonly used
        OPTIONAL_DEPS = {
            'clsx': 'Conditional classes',
            'tailwind-merge': 'Tailwind class merging',
        }
        
        root_deps = {}
        frontend_deps = {}
        
        if root_package.exists():
            try:
                with open(root_package, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    root_deps = data.get('dependencies', {})
            except Exception:
                pass
        
        if frontend_package.exists():
            try:
                with open(frontend_package, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    frontend_deps = data.get('dependencies', {})
            except Exception:
                pass
        
        # Check for missing required dependencies
        missing_in_root = []
        missing_in_frontend = []
        
        for dep, description in REQUIRED_DEPS.items():
            in_root = dep in root_deps
            in_frontend = dep in frontend_deps
            
            if not in_root and not in_frontend:
                # Missing in both
                missing_in_root.append(f"{dep} ({description})")
            elif root_package.exists() and frontend_package.exists():
                # Both package.json exist - check consistency
                if not in_root and in_frontend:
                    missing_in_root.append(f"{dep} (only in frontend/)")
                elif in_root and not in_frontend:
                    missing_in_frontend.append(f"{dep} (only in root)")
        
        if missing_in_root or missing_in_frontend:
            affected = []
            if root_package.exists():
                affected.append(str(root_package))
            if frontend_package.exists():
                affected.append(str(frontend_package))
            
            description_parts = []
            if missing_in_root:
                description_parts.append(f"Root package.json missing: {', '.join(missing_in_root[:3])}")
            if missing_in_frontend:
                description_parts.append(f"Frontend package.json missing: {', '.join(missing_in_frontend[:3])}")
            
            self.mistakes.append(MistakeReport(
                mistake_id=2,
                name="Inconsistent Dependencies",
                severity=MistakeSeverity.CRITICAL,
                category="Configuration",
                description="; ".join(description_parts),
                affected_files=affected,
                fix_suggestion="Merge dependencies into a single package.json. For fullstack projects, "
                              "keep dependencies in frontend/package.json. Ensure all required packages "
                              f"are present: {', '.join(REQUIRED_DEPS.keys())}",
                auto_fixable=True
            ))
    
    # =========================================================================
    # MISTAKE #3: Test Files Are Not Tests
    # =========================================================================
    
    def _check_invalid_test_files(self):
        """
        Check that test files contain actual test code, not shell commands.
        
        This catches files like:
        - tests/unit/unit_tests_12.test.ts containing "npm test"
        - tests/e2e/e2e_tests_14.test.ts containing "rm -rf"
        """
        test_dirs = ['tests', 'test', '__tests__', 'src/__tests__']
        test_files = []
        
        for test_dir in test_dirs:
            test_path = self.project_root / test_dir
            if test_path.exists():
                test_files.extend(test_path.rglob('*.test.ts'))
                test_files.extend(test_path.rglob('*.test.tsx'))
                test_files.extend(test_path.rglob('*.spec.ts'))
                test_files.extend(test_path.rglob('*.spec.tsx'))
        
        invalid_test_files = []
        
        for test_file in test_files:
            try:
                content = test_file.read_text(encoding='utf-8')
                
                # Check if file contains shell commands
                has_shell_commands = False
                for pattern in self.SHELL_COMMAND_PATTERNS:
                    if re.search(pattern, content, re.MULTILINE):
                        has_shell_commands = True
                        break
                
                # Check if file lacks actual test patterns
                has_test_code = False
                for pattern in self.TEST_FILE_PATTERNS:
                    if re.search(pattern, content):
                        has_test_code = True
                        break
                
                if has_shell_commands and not has_test_code:
                    invalid_test_files.append(str(test_file.relative_to(self.project_root)))
                    
            except Exception:
                pass
        
        if invalid_test_files:
            self.mistakes.append(MistakeReport(
                mistake_id=3,
                name="Invalid Test Files",
                severity=MistakeSeverity.CRITICAL,
                category="Testing",
                description=f"Test files contain shell commands or documentation instead of actual test code. "
                           f"Invalid files: {', '.join(invalid_test_files[:5])}",
                affected_files=invalid_test_files,
                fix_suggestion="Replace shell command content with actual test code using Jest/Vitest patterns. "
                              "Each test file should contain describe(), it()/test(), and expect() calls.",
                auto_fixable=False
            ))
    
    # =========================================================================
    # MISTAKE #4: Python File in TypeScript Project
    # =========================================================================
    
    def _check_wrong_language_files(self):
        """
        Check for wrong language files in the project.
        
        This catches:
        - Python files (.py) in TypeScript/JavaScript projects
        - TypeScript files in Python projects
        """
        backend_framework = self.tech_stack.get('backend_framework', '')
        backend_language = self.tech_stack.get('backend_language', 'TypeScript')
        
        is_typescript_project = backend_language == 'TypeScript' or \
                               backend_framework in ['nestjs', 'express-typescript']
        is_python_project = backend_language == 'Python' or \
                           backend_framework in ['fastapi', 'django', 'flask']
        
        wrong_files = []
        
        # Check for Python files in TypeScript project
        if is_typescript_project:
            for py_file in self.project_root.rglob('*.py'):
                # Skip common allowed locations
                rel_path = str(py_file.relative_to(self.project_root))
                if any(skip in rel_path for skip in ['node_modules', '.venv', 'venv', '__pycache__', 
                                                      'scripts/', 'tools/', '.mummy/']):
                    continue
                
                # Check if it's actually Python code
                try:
                    content = py_file.read_text(encoding='utf-8')
                    is_python = any(re.search(p, content, re.MULTILINE) for p in self.PYTHON_PATTERNS)
                    if is_python:
                        wrong_files.append(rel_path)
                except Exception:
                    pass
        
        # Check for TypeScript in Python project
        if is_python_project:
            for ts_file in self.project_root.rglob('*.ts'):
                rel_path = str(ts_file.relative_to(self.project_root))
                if any(skip in rel_path for skip in ['node_modules', '.mummy/']):
                    continue
                wrong_files.append(rel_path)
        
        if wrong_files:
            self.mistakes.append(MistakeReport(
                mistake_id=4,
                name="Wrong Language Files",
                severity=MistakeSeverity.CRITICAL,
                category="Architecture",
                description=f"Found files in wrong language for this project type. "
                           f"Files: {', '.join(wrong_files[:5])}",
                affected_files=wrong_files,
                fix_suggestion=f"Remove {'Python' if is_typescript_project else 'TypeScript'} files "
                              f"or convert them to {'TypeScript' if is_typescript_project else 'Python'}. "
                              "Ensure project tech stack is consistent.",
                auto_fixable=True
            ))
    
    # =========================================================================
    # MISTAKE #5: Missing Backend Implementation
    # =========================================================================
    
    def _check_missing_implementations(self):
        """
        Check for missing implementations referenced in manifest files.
        
        This catches when:
        - backend/src/modules/manifest.json references files that don't exist
        - Controllers reference services that don't exist
        """
        backend_dir = self.project_root / 'backend'
        if not backend_dir.exists():
            backend_dir = self.project_root
        
        # Check for manifest files
        manifest_files = list(backend_dir.rglob('manifest.json'))
        
        missing_files = []
        
        for manifest_file in manifest_files:
            try:
                with open(manifest_file, 'r', encoding='utf-8') as f:
                    manifest = json.load(f)
                
                # Check if manifest references files
                if isinstance(manifest, dict):
                    files_list = manifest.get('files', [])
                    if isinstance(files_list, list):
                        for file_ref in files_list:
                            if isinstance(file_ref, dict):
                                file_path = file_ref.get('path', '')
                            else:
                                file_path = str(file_ref)
                            
                            if file_path:
                                full_path = manifest_file.parent / file_path
                                if not full_path.exists():
                                    missing_files.append(str(full_path.relative_to(self.project_root)))
                                    
            except Exception:
                pass
        
        # Also check for empty module directories
        modules_dir = backend_dir / 'src' / 'modules'
        if modules_dir.exists():
            for module_dir in modules_dir.iterdir():
                if module_dir.is_dir():
                    # Check if directory has any .ts files
                    ts_files = list(module_dir.rglob('*.ts'))
                    if not ts_files:
                        self.warnings.append(f"Empty module directory: {module_dir.relative_to(self.project_root)}")
        
        if missing_files:
            self.mistakes.append(MistakeReport(
                mistake_id=5,
                name="Missing Backend Implementation",
                severity=MistakeSeverity.CRITICAL,
                category="Backend",
                description=f"Manifest files reference implementations that don't exist. "
                           f"Missing: {', '.join(missing_files[:5])}",
                affected_files=missing_files,
                fix_suggestion="Generate the missing implementation files or remove them from the manifest. "
                              "Each module should have controller, service, and module files.",
                auto_fixable=False
            ))
    
    # =========================================================================
    # MISTAKE #6: Undefined Component Imports
    # =========================================================================
    
    def _check_undefined_imports(self):
        """
        Check for undefined component references.
        
        This catches when:
        - Layout.tsx uses Button without importing it
        - Components use Icon without import
        """
        frontend_src = self._get_frontend_src()
        if not frontend_src:
            return
        
        undefined_imports = []
        
        # Check Layout.tsx specifically
        layout_file = frontend_src / 'components' / 'layout' / 'Layout.tsx'
        if layout_file.exists():
            try:
                content = layout_file.read_text(encoding='utf-8')
                
                # Check for Button usage without import
                if re.search(r'<Button', content):
                    if not re.search(r"import.*Button.*from", content):
                        undefined_imports.append(f"{layout_file.relative_to(self.project_root)}: Button")
                
                # Check for Icon usage without import
                if re.search(r'<Icon', content):
                    if not re.search(r"import.*Icon.*from", content):
                        undefined_imports.append(f"{layout_file.relative_to(self.project_root)}: Icon")
                        
            except Exception:
                pass
        
        # Check all TSX files for common undefined imports
        for tsx_file in frontend_src.rglob('*.tsx'):
            try:
                content = tsx_file.read_text(encoding='utf-8')
                
                # Extract imports
                imports = re.findall(r"import\s+(?:\{([^}]+)\}|(\w+))\s+from", content)
                imported_names = set()
                for imp in imports:
                    if imp[0]:  # Destructured import
                        imported_names.update(name.strip() for name in imp[0].split(','))
                    if imp[1]:  # Default import
                        imported_names.add(imp[1])
                
                # Find JSX component usage
                jsx_components = set(re.findall(r'<(\w+)(?:\s|>|/)', content))
                
                # Common built-in elements to exclude
                builtin_elements = {
                    'div', 'span', 'p', 'a', 'button', 'input', 'form', 'img',
                    'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'li',
                    'header', 'footer', 'nav', 'main', 'section', 'article',
                    'aside', 'table', 'tr', 'td', 'th', 'thead', 'tbody',
                    'label', 'select', 'option', 'textarea', 'br', 'hr',
                    'strong', 'em', 'code', 'pre', 'blockquote',
                }
                
                # Find undefined components
                undefined = jsx_components - imported_names - builtin_elements
                for comp in undefined:
                    if comp[0].isupper():  # React components start with uppercase
                        undefined_imports.append(f"{tsx_file.relative_to(self.project_root)}: {comp}")
                        
            except Exception:
                pass
        
        if undefined_imports:
            self.mistakes.append(MistakeReport(
                mistake_id=6,
                name="Undefined Component Imports",
                severity=MistakeSeverity.HIGH,
                category="Code Quality",
                description=f"Components used without proper imports. "
                           f"Issues: {', '.join(undefined_imports[:5])}",
                affected_files=list(set(f.split(':')[0] for f in undefined_imports)),
                fix_suggestion="Add missing import statements at the top of each file. "
                              "Ensure all components are either imported from their definition files "
                              "or exported from an index file.",
                auto_fixable=True
            ))
    
    # =========================================================================
    # MISTAKE #7: Missing Routes
    # =========================================================================
    
    def _check_missing_routes(self):
        """
        Check for pages that exist but aren't routed.
        
        This catches when:
        - Login.tsx exists but no /login route in App.tsx
        """
        frontend_src = self._get_frontend_src()
        if not frontend_src:
            return
        
        # Find all page files
        pages_dir = frontend_src / 'pages'
        if not pages_dir.exists():
            return
        
        page_files = [
            f for f in list(pages_dir.rglob('*.tsx')) + list(pages_dir.rglob('*.ts'))
            if f.is_file() and not f.name.startswith('_') and f.name != 'index.ts'
        ]
        if not page_files:
            return

        route_file = None
        for candidate in [
            frontend_src / 'router' / 'AppRouter.tsx',
            frontend_src / 'router' / 'AppRouter.ts',
            frontend_src / 'router' / 'index.tsx',
            frontend_src / 'router' / 'index.ts',
            frontend_src / 'App.tsx',
            frontend_src / 'App.jsx',
        ]:
            if candidate.exists():
                route_file = candidate
                break

        if not route_file:
            return
        
        app_content = ""
        try:
            app_content = route_file.read_text(encoding='utf-8')
            
            # Find defined routes
            routes = set()
            
            # Check for Route components
            route_paths = re.findall(r"path\s*=\s*['\"]([^'\"]+)['\"]", app_content)
            routes.update(route_paths)
            
            # Check for route definitions
            for page_file in page_files:
                relative_page = page_file.relative_to(pages_dir).with_suffix('')
                page_name = relative_page.stem
                page_lower = page_name.lower()
                page_base = re.sub(r'page$', '', page_name, flags=re.IGNORECASE).lower()
                route_prefix = [part.lower() for part in relative_page.parts[:-1]]
                candidate_routes = set()
                if page_base not in ['home', 'index', 'landing', 'notfound', 'not_found']:
                    if page_base:
                        candidate_routes.add('/' + '/'.join(route_prefix + [page_base]))
                    if page_lower != page_base and page_lower not in ['index']:
                        candidate_routes.add('/' + '/'.join(route_prefix + [page_lower]))
                
                # Check if page is routed
                is_routed = (
                    any(candidate in routes for candidate in candidate_routes) or
                    any(candidate in app_content for candidate in candidate_routes) or
                    page_lower in ['home', 'index', 'landing', 'notfound', 'not_found'] or
                    page_name in app_content or
                    page_base in app_content
                )
                
                if not is_routed:
                    self.warnings.append(
                        f"Page {relative_page.as_posix()}.tsx may not be routed in {route_file.name}"
                    )
                     
        except Exception:
            pass
        
        # Check specifically for Login page
        login_pages = [
            page_file for page_file in page_files
            if re.sub(r'page$', '', page_file.stem, flags=re.IGNORECASE).lower() == 'login'
        ]
        if login_pages:
            app_content_lower = app_content.lower()
            if '/login' not in app_content_lower and '/auth/login' not in app_content_lower:
                self.mistakes.append(MistakeReport(
                    mistake_id=7,
                    name="Missing Login Route",
                    severity=MistakeSeverity.HIGH,
                    category="Routing",
                    description=f"Login page exists but is not routed in {route_file.relative_to(self.project_root)}",
                    affected_files=[
                        *(str(login_page.relative_to(self.project_root)) for login_page in login_pages),
                        str(route_file.relative_to(self.project_root)),
                    ],
                    fix_suggestion="Add a route for Login page: <Route path=\"/login\" element={<Login />} />",
                    auto_fixable=True
                ))
    
    # =========================================================================
    # MISTAKE #8: Hardcoded API URLs
    # =========================================================================
    
    def _check_hardcoded_urls(self):
        """
        Check for hardcoded API URLs.
        
        This catches when:
        - api.ts uses 'http://localhost:3000' directly
        """
        frontend_src = self._get_frontend_src()
        if not frontend_src:
            return
        
        hardcoded_urls = []
        
        for ts_file in frontend_src.rglob('*.ts'):
            try:
                content = ts_file.read_text(encoding='utf-8')
                
                # Check for hardcoded localhost URLs
                localhost_pattern = r"['\"]https?://localhost:\d+[^'\"]*['\"]"
                matches = re.findall(localhost_pattern, content)
                
                if matches:
                    # Check if it's in a variable that should use env
                    if 'API_BASE_URL' in content or 'api' in content.lower():
                        # Check if .env file exists
                        env_file = self.project_root / '.env'
                        env_local = self.project_root / '.env.local'
                        
                        if not env_file.exists() and not env_local.exists():
                            hardcoded_urls.append(str(ts_file.relative_to(self.project_root)))
                            
            except Exception:
                pass
        
        if hardcoded_urls:
            self.mistakes.append(MistakeReport(
                mistake_id=8,
                name="Hardcoded API URL",
                severity=MistakeSeverity.HIGH,
                category="Configuration",
                description=f"API URLs are hardcoded instead of using environment variables. "
                           f"Files: {', '.join(hardcoded_urls)}",
                affected_files=hardcoded_urls,
                fix_suggestion="Use environment variables: const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:3000/api'. "
                              "Create .env and .env.example files with VITE_API_URL variable.",
                auto_fixable=True
            ))
    
    # =========================================================================
    # MISTAKE #9: cn Utility Bug
    # =========================================================================
    
    def _check_utility_bugs(self):
        """
        Check for bugs in utility functions.
        
        This catches when:
        - cn() function doesn't handle conditionals properly
        """
        frontend_src = self._get_frontend_src()
        if not frontend_src:
            return
        
        cn_file = frontend_src / 'utils' / 'cn.ts'
        if not cn_file.exists():
            cn_file = frontend_src / 'lib' / 'utils.ts'
        
        if cn_file.exists():
            try:
                content = cn_file.read_text(encoding='utf-8')
                
                # Check for buggy cn implementation
                buggy_patterns = [
                    r"filter\s*\(\s*Boolean\s*\)",  # Doesn't handle objects/conditionals
                    r"filter\s*\(\s*Boolean\s*\)\s*\.join",  # Missing tailwind-merge
                ]
                
                has_bug = any(re.search(p, content) for p in buggy_patterns)
                
                # Check if it uses clsx + tailwind-merge
                uses_clsx = 'clsx' in content
                uses_tw_merge = 'tailwind-merge' in content or 'twMerge' in content
                
                if has_bug and not (uses_clsx and uses_tw_merge):
                    self.mistakes.append(MistakeReport(
                        mistake_id=9,
                        name="cn Utility Bug",
                        severity=MistakeSeverity.MEDIUM,
                        category="Code Quality",
                        description="cn() utility doesn't handle conditionals properly. "
                                   "Using filter(Boolean) doesn't work with object notation.",
                        affected_files=[str(cn_file.relative_to(self.project_root))],
                        fix_suggestion="Use clsx + tailwind-merge pattern:\n"
                                      "import { clsx, type ClassValue } from 'clsx'\n"
                                      "import { twMerge } from 'tailwind-merge'\n"
                                      "export function cn(...inputs: ClassValue[]) { return twMerge(clsx(inputs)) }",
                        auto_fixable=True
                    ))
                    
            except Exception:
                pass
    
    # =========================================================================
    # MISTAKE #10: Path Alias Configuration
    # =========================================================================
    
    def _check_path_aliases(self):
        """
        Check that path aliases are properly configured.
        
        This catches when:
        - tsconfig.json has @/* alias but vite.config.ts doesn't
        """
        frontend_dir = self._get_frontend_dir()
        if not frontend_dir:
            return
        
        tsconfig = frontend_dir / 'tsconfig.json'
        vite_config = frontend_dir / 'vite.config.ts'
        
        if not tsconfig.exists():
            return
        
        try:
            with open(tsconfig, 'r', encoding='utf-8') as f:
                tsconfig_data = json.load(f)
            
            # Check for path aliases in tsconfig
            compiler_options = tsconfig_data.get('compilerOptions', {})
            paths = compiler_options.get('paths', {})
            
            has_aliases = '@/*' in paths or any(k.startswith('@') for k in paths.keys())
            
            if has_aliases and vite_config.exists():
                vite_content = vite_config.read_text(encoding='utf-8')
                
                # Check if vite config has alias resolution
                has_vite_alias = 'alias' in vite_content and '@' in vite_content
                
                if not has_vite_alias:
                    self.mistakes.append(MistakeReport(
                        mistake_id=10,
                        name="Path Alias Configuration",
                        severity=MistakeSeverity.MEDIUM,
                        category="Configuration",
                        description="tsconfig.json has @/* path alias but vite.config.ts doesn't configure it",
                        affected_files=[str(tsconfig.relative_to(self.project_root)),
                                       str(vite_config.relative_to(self.project_root))],
                        fix_suggestion="Add alias configuration to vite.config.ts:\n"
                                      "resolve: { alias: { '@': path.resolve(__dirname, './src') } }",
                        auto_fixable=True
                    ))
                    
        except Exception:
            pass
    
    # =========================================================================
    # MISTAKE #11: Empty Placeholder Pages
    # =========================================================================
    
    def _check_empty_pages(self):
        """
        Check for empty/placeholder pages.
        
        This catches when:
        - Home.tsx only has "<div>Home Page</div>"
        """
        frontend_src = self._get_frontend_src()
        if not frontend_src:
            return
        
        pages_dir = frontend_src / 'pages'
        if not pages_dir.exists():
            return
        
        empty_pages = []
        
        for page_file in pages_dir.glob('*.tsx'):
            try:
                content = page_file.read_text(encoding='utf-8')
                
                # Remove imports and whitespace
                code_content = re.sub(r"import\s+.*?from\s+['\"].*?['\"];?\s*", '', content)
                code_content = re.sub(r"export\s+default\s+function\s+\w+\s*\(\s*\)\s*\{?\s*", '', code_content)
                code_content = re.sub(r"return\s*\(\s*", '', code_content)
                code_content = re.sub(r"\)\s*;?\s*\}?\s*$", '', code_content)
                code_content = code_content.strip()
                
                # Check for minimal content
                minimal_patterns = [
                    r"^<div>\s*\w+\s+Page\s*</div>$",
                    r"^<div\s*>\s*\w+\s*</div>$",
                    r"^<h1>\s*\w+\s*</h1>$",
                ]
                
                is_minimal = any(re.match(p, code_content, re.IGNORECASE) for p in minimal_patterns)
                
                # Also check by line count
                non_empty_lines = [l for l in content.split('\n') if l.strip() and not l.strip().startswith(('import', 'export', '//'))]
                
                if is_minimal or len(non_empty_lines) < 5:
                    empty_pages.append(str(page_file.relative_to(self.project_root)))
                    
            except Exception:
                pass
        
        if empty_pages:
            self.mistakes.append(MistakeReport(
                mistake_id=11,
                name="Empty Placeholder Pages",
                severity=MistakeSeverity.MEDIUM,
                category="Features",
                description=f"Pages have minimal/placeholder content. "
                           f"Files: {', '.join(empty_pages[:5])}",
                affected_files=empty_pages,
                fix_suggestion="Implement actual page functionality with components, state, and user interactions. "
                              "Each page should have meaningful content and behavior.",
                auto_fixable=False
            ))
    
    # =========================================================================
    # MISTAKE #13: Cross Frontend/Backend Imports
    # =========================================================================

    def _check_cross_boundary_imports(self):
        """
        Check for direct imports across frontend/backend boundaries.

        Frontend code should talk to the backend through HTTP clients or shared
        contracts, not by importing backend implementation files directly.
        Backend code should not import frontend components/pages.
        """
        frontend_src = self._get_frontend_src()
        backend_dir = self.project_root / 'backend'
        if not backend_dir.exists():
            backend_dir = None

        issues: List[str] = []
        affected_files: List[str] = []

        def extract_specifiers(content: str) -> List[str]:
            patterns = [
                r"import\s+[^'\"]*\s+from\s+['\"]([^'\"]+)['\"]",
                r"export\s+[^'\"]*\s+from\s+['\"]([^'\"]+)['\"]",
                r"import\s*\(\s*['\"]([^'\"]+)['\"]\s*\)",
                r"require\(\s*['\"]([^'\"]+)['\"]\s*\)",
            ]
            specifiers: List[str] = []
            for pattern in patterns:
                specifiers.extend(re.findall(pattern, content))
            return specifiers

        def is_within(path: Path, root: Optional[Path]) -> bool:
            if not root:
                return False
            try:
                path.relative_to(root)
                return True
            except ValueError:
                return False

        def is_allowed_shared_import(specifier: str) -> bool:
            normalized = specifier.replace('\\', '/')
            return 'shared-types' in normalized or '/shared/' in normalized or normalized.startswith('@shared/')

        def check_file(file_path: Path, source_boundary: str, target_root: Optional[Path], target_name: str):
            if not target_root or not file_path.exists():
                return

            try:
                content = file_path.read_text(encoding='utf-8')
            except Exception:
                return

            for specifier in extract_specifiers(content):
                if is_allowed_shared_import(specifier):
                    continue

                normalized = specifier.replace('\\', '/')
                crosses_boundary = False

                if specifier.startswith('.'):
                    resolved = (file_path.parent / specifier).resolve()
                    crosses_boundary = is_within(resolved, target_root.resolve())
                else:
                    crosses_boundary = (
                        normalized.startswith(f'{target_name}/') or
                        f'/{target_name}/' in normalized or
                        normalized.startswith(f'@/{target_name}/') or
                        normalized.startswith(f'@{target_name}/')
                    )

                if crosses_boundary:
                    rel_file = str(file_path.relative_to(self.project_root))
                    issues.append(f"{rel_file} imports {target_name} module '{specifier}'")
                    if rel_file not in affected_files:
                        affected_files.append(rel_file)

        if frontend_src and backend_dir:
            for frontend_file in list(frontend_src.rglob('*.ts')) + list(frontend_src.rglob('*.tsx')) + list(frontend_src.rglob('*.js')) + list(frontend_src.rglob('*.jsx')):
                if any(part in {'node_modules', 'dist', 'build'} for part in frontend_file.parts):
                    continue
                check_file(frontend_file, 'frontend', backend_dir, 'backend')

        if backend_dir:
            for backend_file in list(backend_dir.rglob('*.ts')) + list(backend_dir.rglob('*.js')):
                if any(part in {'node_modules', 'dist', 'build'} for part in backend_file.parts):
                    continue
                check_file(backend_file, 'backend', frontend_src.parent if frontend_src else None, 'frontend')

        if issues:
            self.mistakes.append(MistakeReport(
                mistake_id=13,
                name="Cross Frontend/Backend Imports",
                severity=MistakeSeverity.HIGH,
                category="Architecture",
                description=(
                    "Frontend and backend layers are importing each other's implementation files directly. "
                    f"Issues: {', '.join(issues[:5])}"
                ),
                affected_files=affected_files,
                fix_suggestion=(
                    "Remove direct frontend↔backend imports. Frontend must call backend through the API client "
                    "and may only share contracts through shared types/packages."
                ),
                auto_fixable=False
            ))

    # =========================================================================
    # MISTAKE #12: Backend Completeness
    # =========================================================================
    
    def _check_backend_completeness(self):
        """
        Check that backend has all required components.
        
        This catches when:
        - Controllers exist but services don't
        - Modules are not registered in app.module.ts
        """
        backend_dir = self.project_root / 'backend'
        if not backend_dir.exists():
            return
        
        # Find all controllers
        controller_files = list(backend_dir.rglob('*controller*.ts'))
        controller_files = [f for f in controller_files if 'node_modules' not in str(f)]
        
        # Find all services
        service_files = list(backend_dir.rglob('*service*.ts'))
        service_files = [f for f in service_files if 'node_modules' not in str(f)]
        
        # Extract service names
        service_names = set()
        for service_file in service_files:
            try:
                content = service_file.read_text(encoding='utf-8')
                match = re.search(r'export\s+class\s+(\w+Service)', content)
                if match:
                    service_names.add(match.group(1))
            except Exception:
                pass
        
        # Check each controller for service dependencies
        missing_services = []
        
        for controller_file in controller_files:
            try:
                content = controller_file.read_text(encoding='utf-8')
                
                # Find injected services
                injected_services = re.findall(r"private\s+(?:readonly\s+)?(\w+Service)\s*:", content)
                
                for service_name in injected_services:
                    if service_name not in service_names:
                        missing_services.append(f"{controller_file.stem} needs {service_name}")
                        
            except Exception:
                pass
        
        if missing_services:
            self.mistakes.append(MistakeReport(
                mistake_id=12,
                name="Missing Backend Services",
                severity=MistakeSeverity.HIGH,
                category="Backend",
                description=f"Controllers inject services that don't exist. "
                           f"Issues: {', '.join(missing_services[:5])}",
                affected_files=[str(f.relative_to(self.project_root)) for f in controller_files],
                fix_suggestion="Create the missing service files. Each controller should have a corresponding "
                              "service with the business logic. Use 'nest g service' to generate.",
                auto_fixable=False
            ))
    
    # =========================================================================
    # Helper Methods
    # =========================================================================
    
    def _get_frontend_dir(self) -> Optional[Path]:
        """Get the frontend directory (either frontend/ or project root)"""
        frontend_dir = self.project_root / 'frontend'
        if frontend_dir.exists():
            return frontend_dir
        # Check if this is a frontend-only project
        if (self.project_root / 'src').exists() and (self.project_root / 'package.json').exists():
            return self.project_root
        return None
    
    def _get_frontend_src(self) -> Optional[Path]:
        """Get the frontend src directory"""
        frontend_dir = self._get_frontend_dir()
        if frontend_dir:
            src_dir = frontend_dir / 'src'
            if src_dir.exists():
                return src_dir
        return None
    
    # =========================================================================
    # Auto-Fix Methods
    # =========================================================================
    
    def fix_duplicate_src_structure(self, dry_run: bool = False) -> Dict[str, Any]:
        """
        Move files from root src/ to frontend/src/ to fix duplicate structure.
        
        This method consolidates the duplicate frontend structure by:
        1. Moving all files from root src/ to frontend/src/
        2. Removing the empty root src/ directory
        3. Moving root-level frontend config files to frontend/
        
        Args:
            dry_run: If True, only report what would be done without making changes
            
        Returns:
            Dict with 'moved_files', 'removed_dirs', 'errors' lists
        """
        import shutil
        
        result = {
            'moved_files': [],
            'removed_dirs': [],
            'errors': [],
            'dry_run': dry_run
        }
        
        root_src = self.project_root / 'src'
        frontend_src = self.project_root / 'frontend' / 'src'
        frontend_dir = self.project_root / 'frontend'
        
        # Check if both src directories exist
        if not root_src.exists():
            result['errors'].append("Root src/ directory does not exist - nothing to fix")
            return result
        
        if not frontend_src.exists():
            # Create frontend/src if it doesn't exist
            if not dry_run:
                frontend_src.mkdir(parents=True, exist_ok=True)
                result['removed_dirs'].append("Created frontend/src/")
        
        # Move files from root src/ to frontend/src/
        if root_src.exists():
            for file_path in root_src.rglob('*'):
                if file_path.is_file():
                    relative = file_path.relative_to(root_src)
                    target = frontend_src / relative
                    
                    # Check if target already exists
                    if target.exists():
                        # Compare file contents
                        try:
                            src_content = file_path.read_text(encoding='utf-8')
                            target_content = target.read_text(encoding='utf-8')
                            if src_content == target_content:
                                # Files are identical, just note it
                                result['moved_files'].append(f"Skipped (identical): {relative}")
                                continue
                            else:
                                # Files differ - prefer the one in frontend/src
                                result['errors'].append(f"Conflict: {relative} exists in both locations with different content")
                                continue
                        except Exception as e:
                            result['errors'].append(f"Error comparing {relative}: {e}")
                            continue
                    
                    # Move the file
                    if not dry_run:
                        target.parent.mkdir(parents=True, exist_ok=True)
                        shutil.move(str(file_path), str(target))
                    result['moved_files'].append(f"Moved: src/{relative} -> frontend/src/{relative}")
        
        # Move root-level frontend config files to frontend/
        frontend_config_files = [
            'package.json', 'package-lock.json', 'tsconfig.json', 'vite.config.ts',
            'vite.config.js', 'tailwind.config.js', 'tailwind.config.cjs',
            'tailwind.config.ts', 'postcss.config.js', 'postcss.config.cjs',
            'index.html', '.env', '.env.local', '.env.development', '.env.production'
        ]
        
        for config_file in frontend_config_files:
            root_config = self.project_root / config_file
            frontend_config = frontend_dir / config_file
            
            if root_config.exists() and not frontend_config.exists():
                if not dry_run:
                    shutil.move(str(root_config), str(frontend_config))
                result['moved_files'].append(f"Moved: {config_file} -> frontend/{config_file}")
            elif root_config.exists() and frontend_config.exists():
                # Both exist - check if they're different
                try:
                    root_content = root_config.read_text(encoding='utf-8')
                    frontend_content = frontend_config.read_text(encoding='utf-8')
                    if root_content != frontend_content:
                        result['errors'].append(f"Conflict: {config_file} exists in both locations with different content")
                except Exception as e:
                    result['errors'].append(f"Error comparing {config_file}: {e}")
        
        # Remove empty root src/ directory
        if root_src.exists() and not dry_run:
            try:
                # Check if directory is empty or only contains empty directories
                has_files = any(f.is_file() for f in root_src.rglob('*'))
                if not has_files:
                    shutil.rmtree(root_src)
                    result['removed_dirs'].append("Removed: src/")
                else:
                    result['errors'].append("Root src/ still contains files - not removed")
            except Exception as e:
                result['errors'].append(f"Error removing root src/: {e}")
        
        return result
    
    def auto_fix_all(self, dry_run: bool = False) -> Dict[str, Any]:
        """
        Automatically fix all auto-fixable issues.
        
        Args:
            dry_run: If True, only report what would be done without making changes
            
        Returns:
            Dict with results for each fix operation
        """
        results = {
            'dry_run': dry_run,
            'fixes_applied': [],
            'errors': []
        }
        
        # Run validation first to identify issues
        validation = self.validate_all()
        
        for mistake in validation.mistakes:
            if mistake.auto_fixable:
                if mistake.mistake_id == 1:  # Duplicate structure
                    fix_result = self.fix_duplicate_src_structure(dry_run)
                    results['fixes_applied'].append({
                        'mistake_id': mistake.mistake_id,
                        'name': mistake.name,
                        'result': fix_result
                    })
                    if fix_result['errors']:
                        results['errors'].extend(fix_result['errors'])
                # Add more auto-fix cases here as they are implemented
        
        return results


def validate_project(project_root: Path, tech_stack: Dict[str, Any] = None) -> ProjectValidationResult:
    """
    Convenience function to validate a project.
    
    Args:
        project_root: Path to the project root
        tech_stack: Optional tech stack configuration
        
    Returns:
        ProjectValidationResult with all detected mistakes
    """
    validator = ProjectValidator(project_root, tech_stack)
    return validator.validate_all()
