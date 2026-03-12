"""
Project Auto-Fixer Module for MUMMY
Automatically fixes common issues detected by ProjectValidator.

This module provides automatic fixes for:
1. Duplicate project structures
2. Inconsistent dependencies
4. Wrong language files
6. Undefined component imports
7. Missing routes
8. Hardcoded API URLs
9. cn utility bugs
10. Path alias configuration
"""

import os
import re
import json
import shutil
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime

from .project_validator import (
    ProjectValidator, 
    MistakeReport,
    ProjectValidationResult
)


@dataclass
class FixResult:
    """Result of an auto-fix operation"""
    success: bool
    mistake_id: int
    fix_description: str
    files_modified: List[str]
    files_deleted: List[str]
    error: Optional[str] = None


class ProjectAutoFixer:
    """
    Automatically fixes common project issues.
    
    This class works with ProjectValidator to automatically resolve
    issues that can be fixed without human intervention.
    """
    
    def __init__(self, project_root: Path, tech_stack: Dict[str, Any] = None):
        self.project_root = Path(project_root)
        self.tech_stack = tech_stack or {}
        self.fixes_applied: List[FixResult] = []
        self.backup_dir = self.project_root / '.mummy_fix_backups'
        
    def fix_all(
        self,
        validation_result: ProjectValidationResult = None,
        mistake_ids: Optional[set[int]] = None,
    ) -> List[FixResult]:
        """
        Fix all auto-fixable issues.
        
        Args:
            validation_result: Optional pre-computed validation result
            
        Returns:
            List of FixResult for each fix attempted
        """
        self.fixes_applied = []
        
        # Get validation result if not provided
        if validation_result is None:
            validator = ProjectValidator(self.project_root, self.tech_stack)
            validation_result = validator.validate_all()
        
        # Create backup directory
        self._create_backup_dir()
        
        # Fix each auto-fixable mistake
        for mistake in validation_result.mistakes:
            if mistake.auto_fixable and (mistake_ids is None or mistake.mistake_id in mistake_ids):
                result = self._fix_mistake(mistake)
                self.fixes_applied.append(result)
                
                if result.success:
                    print(f"[FIXER] Fixed: {mistake.name}")
                else:
                    print(f"[FIXER] Failed to fix {mistake.name}: {result.error}")
        
        return self.fixes_applied
    
    def _fix_mistake(self, mistake: MistakeReport) -> FixResult:
        """
        Fix a specific mistake.
        
        Args:
            mistake: The mistake to fix
            
        Returns:
            FixResult indicating success or failure
        """
        fix_handlers = {
            1: self._fix_duplicate_structure,
            2: self._fix_inconsistent_dependencies,
            4: self._fix_wrong_language_files,
            6: self._fix_undefined_imports,
            7: self._fix_missing_routes,
            8: self._fix_hardcoded_urls,
            9: self._fix_cn_utility,
            10: self._fix_path_aliases,
        }
        
        handler = fix_handlers.get(mistake.mistake_id)
        if handler:
            return handler(mistake)
        
        return FixResult(
            success=False,
            mistake_id=mistake.mistake_id,
            fix_description="No auto-fix handler available",
            files_modified=[],
            files_deleted=[],
            error="Auto-fix not implemented for this issue"
        )
    
    # =========================================================================
    # FIX #1: Duplicate Project Structure
    # =========================================================================
    
    def _fix_duplicate_structure(self, mistake: MistakeReport) -> FixResult:
        """
        Fix duplicate project structure by consolidating to frontend/src/.
        
        Strategy:
        - For fullstack projects: Keep frontend/src/, remove root src/
        - For frontend-only projects: Keep root src/, remove frontend/
        """
        frontend_src = self.project_root / 'frontend' / 'src'
        root_src = self.project_root / 'src'
        
        files_deleted = []
        files_modified = []
        
        try:
            # Determine if this is a fullstack project
            has_backend = (self.project_root / 'backend').exists()
            
            if has_backend:
                # Fullstack: Keep frontend/src/, remove root src/
                if root_src.exists():
                    # Backup before deletion
                    self._backup_directory(root_src)
                    
                    # Remove duplicate src/ directory
                    shutil.rmtree(root_src)
                    files_deleted.append(str(root_src.relative_to(self.project_root)))
                    
            else:
                # Frontend-only: Keep root src/, remove frontend/
                frontend_dir = self.project_root / 'frontend'
                if frontend_dir.exists():
                    # Move contents from frontend/src to root src
                    if frontend_src.exists() and not root_src.exists():
                        shutil.move(str(frontend_src), str(root_src))
                        files_modified.append(str(root_src.relative_to(self.project_root)))
                    
                    # Remove empty frontend directory
                    if frontend_dir.exists():
                        shutil.rmtree(frontend_dir)
                        files_deleted.append(str(frontend_dir.relative_to(self.project_root)))
            
            return FixResult(
                success=True,
                mistake_id=1,
                fix_description="Consolidated project structure to single source",
                files_modified=files_modified,
                files_deleted=files_deleted
            )
            
        except Exception as e:
            return FixResult(
                success=False,
                mistake_id=1,
                fix_description="Failed to consolidate structure",
                files_modified=files_modified,
                files_deleted=files_deleted,
                error=str(e)
            )
    
    # =========================================================================
    # FIX #2: Inconsistent Dependencies
    # =========================================================================
    
    def _fix_inconsistent_dependencies(self, mistake: MistakeReport) -> FixResult:
        """
        Fix inconsistent dependencies by merging package.json files.
        """
        root_package = self.project_root / 'package.json'
        frontend_package = self.project_root / 'frontend' / 'package.json'
        
        files_modified = []
        
        try:
            # Read both package.json files
            root_deps = {}
            frontend_deps = {}
            root_dev_deps = {}
            frontend_dev_deps = {}
            
            if root_package.exists():
                with open(root_package, 'r', encoding='utf-8') as f:
                    root_data = json.load(f)
                    root_deps = root_data.get('dependencies', {})
                    root_dev_deps = root_data.get('devDependencies', {})
            
            if frontend_package.exists():
                with open(frontend_package, 'r', encoding='utf-8') as f:
                    frontend_data = json.load(f)
                    frontend_deps = frontend_data.get('dependencies', {})
                    frontend_dev_deps = frontend_data.get('devDependencies', {})
            
            # Merge dependencies
            merged_deps = {**root_deps, **frontend_deps}
            merged_dev_deps = {**root_dev_deps, **frontend_dev_deps}
            
            # Ensure required dependencies
            required_deps = {
                'react': '^18.3.0',
                'react-dom': '^18.3.0',
                'react-router-dom': '^6.23.0',
                'axios': '^1.7.2',
            }
            
            for dep, version in required_deps.items():
                if dep not in merged_deps:
                    merged_deps[dep] = version
            
            # Ensure utility dependencies
            utility_deps = {
                'clsx': '^2.1.0',
                'tailwind-merge': '^2.3.0',
            }
            
            for dep, version in utility_deps.items():
                if dep not in merged_deps:
                    merged_deps[dep] = version
            
            # Determine target package.json
            has_backend = (self.project_root / 'backend').exists()
            
            if has_backend and frontend_package.exists():
                target_package = frontend_package
            else:
                target_package = root_package
            
            # Create merged package.json
            package_data = {}
            if target_package.exists():
                with open(target_package, 'r', encoding='utf-8') as f:
                    package_data = json.load(f)
            
            package_data['dependencies'] = merged_deps
            if merged_dev_deps:
                package_data['devDependencies'] = merged_dev_deps
            
            # Backup and write
            self._backup_file(target_package)
            
            with open(target_package, 'w', encoding='utf-8') as f:
                json.dump(package_data, f, indent=2)
            
            files_modified.append(str(target_package.relative_to(self.project_root)))
            
            # Remove root package.json if frontend exists (fullstack)
            if has_backend and root_package.exists() and target_package == frontend_package:
                self._backup_file(root_package)
                root_package.unlink()
                files_modified.append(f"Removed: {root_package.relative_to(self.project_root)}")
            
            return FixResult(
                success=True,
                mistake_id=2,
                fix_description="Merged and consolidated dependencies",
                files_modified=files_modified,
                files_deleted=[]
            )
            
        except Exception as e:
            return FixResult(
                success=False,
                mistake_id=2,
                fix_description="Failed to merge dependencies",
                files_modified=files_modified,
                files_deleted=[],
                error=str(e)
            )
    
    # =========================================================================
    # FIX #4: Wrong Language Files
    # =========================================================================
    
    def _fix_wrong_language_files(self, mistake: MistakeReport) -> FixResult:
        """
        Remove wrong language files from the project.
        """
        files_deleted = []
        
        try:
            for file_path in mistake.affected_files:
                full_path = self.project_root / file_path
                if full_path.exists():
                    self._backup_file(full_path)
                    full_path.unlink()
                    files_deleted.append(file_path)
            
            return FixResult(
                success=True,
                mistake_id=4,
                fix_description=f"Removed {len(files_deleted)} wrong language files",
                files_modified=[],
                files_deleted=files_deleted
            )
            
        except Exception as e:
            return FixResult(
                success=False,
                mistake_id=4,
                fix_description="Failed to remove wrong language files",
                files_modified=[],
                files_deleted=files_deleted,
                error=str(e)
            )
    
    # =========================================================================
    # FIX #6: Undefined Component Imports
    # =========================================================================
    
    def _fix_undefined_imports(self, mistake: MistakeReport) -> FixResult:
        """
        Add missing import statements to files.
        """
        files_modified = []
        
        try:
            frontend_src = self._get_frontend_src()
            if not frontend_src:
                return FixResult(
                    success=False,
                    mistake_id=6,
                    fix_description="Could not find frontend src directory",
                    files_modified=[],
                    files_deleted=[],
                    error="Frontend src not found"
                )
            
            # Fix Layout.tsx specifically
            layout_file = frontend_src / 'components' / 'layout' / 'Layout.tsx'
            if layout_file.exists():
                content = layout_file.read_text(encoding='utf-8')
                original_content = content
                
                # Check for Button usage without import
                if '<Button' in content and "import.*Button" not in content:
                    # Add Button import
                    button_import = "import { Button } from '../ui/Button';\n"
                    # Find the last import statement
                    import_match = re.search(r"(import.*?from.*?;\n)(?!import)", content)
                    if import_match:
                        insert_pos = import_match.end()
                        content = content[:insert_pos] + button_import + content[insert_pos:]
                
                # Check for Icon usage without import
                if '<Icon' in content and "import.*Icon" not in content:
                    # Add Icon import
                    icon_import = "import { Icon } from '../icons';\n"
                    import_match = re.search(r"(import.*?from.*?;\n)(?!import)", content)
                    if import_match:
                        insert_pos = import_match.end()
                        content = content[:insert_pos] + icon_import + content[insert_pos:]
                
                if content != original_content:
                    self._backup_file(layout_file)
                    layout_file.write_text(content, encoding='utf-8')
                    files_modified.append(str(layout_file.relative_to(self.project_root)))
            
            return FixResult(
                success=True,
                mistake_id=6,
                fix_description="Added missing import statements",
                files_modified=files_modified,
                files_deleted=[]
            )
            
        except Exception as e:
            return FixResult(
                success=False,
                mistake_id=6,
                fix_description="Failed to add missing imports",
                files_modified=files_modified,
                files_deleted=[],
                error=str(e)
            )
    
    # =========================================================================
    # FIX #7: Missing Routes
    # =========================================================================
    
    def _fix_missing_routes(self, mistake: MistakeReport) -> FixResult:
        """
        Add missing routes for generated pages to the main router file.
        """
        files_modified = []
        
        try:
            frontend_src = self._get_frontend_src()
            if not frontend_src:
                return FixResult(
                    success=False,
                    mistake_id=7,
                    fix_description="Could not find frontend src directory",
                    files_modified=[],
                    files_deleted=[],
                    error="Frontend src not found"
                )
            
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

            if route_file is None:
                return FixResult(
                    success=False,
                    mistake_id=7,
                    fix_description="No router entry file found",
                    files_modified=[],
                    files_deleted=[],
                    error="Router entry file not found"
                )

            pages_dir = frontend_src / 'pages'
            if not pages_dir.exists():
                return FixResult(
                    success=False,
                    mistake_id=7,
                    fix_description="Pages directory not found",
                    files_modified=[],
                    files_deleted=[],
                    error="Pages directory not found"
                )

            content = route_file.read_text(encoding='utf-8')
            original_content = content

            page_files = [
                page_file for page_file in sorted(pages_dir.rglob('*.tsx')) + sorted(pages_dir.rglob('*.ts'))
                if page_file.is_file()
                and page_file.name != 'index.ts'
                and not page_file.name.startswith('_')
                and '.test.' not in page_file.name
                and '.spec.' not in page_file.name
            ]
            if not page_files:
                return FixResult(
                    success=True,
                    mistake_id=7,
                    fix_description="No page files required route fixes",
                    files_modified=[],
                    files_deleted=[],
                )

            pages_import_path = self._relative_module_import(route_file.parent, pages_dir)
            if not pages_import_path.startswith('.'):
                pages_import_path = './' + pages_import_path

            route_entries: List[str] = []
            import_symbols: List[str] = []
            existing_routes = set(re.findall(r'path\s*=\s*["\']([^"\']+)["\']', content))
            existing_imported_symbols = set(
                re.findall(r'^\s*import\s+(?:\{([^}]+)\}|(\w+)).*from', content, re.MULTILINE)
            )
            flattened_imports = set()
            for named_group, default_group in existing_imported_symbols:
                if named_group:
                    flattened_imports.update(part.strip() for part in named_group.split(',') if part.strip())
                if default_group:
                    flattened_imports.add(default_group.strip())

            for page_file in page_files:
                component_name, route_path = self._derive_route_target(page_file, pages_dir)
                if not component_name or not route_path:
                    continue

                if route_path not in existing_routes and f'path="{route_path}"' not in content and f"path='{route_path}'" not in content:
                    route_entries.append(f'          <Route path="{route_path}" element={{<{component_name} />}} />')
                if component_name not in flattened_imports:
                    import_symbols.append(component_name)

            if import_symbols:
                unique_symbols = []
                seen_symbols = set()
                for symbol in import_symbols:
                    if symbol not in seen_symbols:
                        unique_symbols.append(symbol)
                        seen_symbols.add(symbol)
                import_line = f"import {{ {', '.join(unique_symbols)} }} from '{pages_import_path}';\n"
                last_import = None
                for match in re.finditer(r'^\s*import .+?;\s*$', content, re.MULTILINE):
                    last_import = match
                if last_import:
                    insert_pos = last_import.end()
                    content = content[:insert_pos] + "\n" + import_line + content[insert_pos:]
                else:
                    content = import_line + "\n" + content

            if route_entries and '</Routes>' in content:
                insertion = "\n" + "\n".join(route_entries)
                content = content.replace('</Routes>', insertion + "\n        </Routes>", 1)

            if content != original_content:
                self._backup_file(route_file)
                route_file.write_text(content, encoding='utf-8')
                files_modified.append(str(route_file.relative_to(self.project_root)))
             
            return FixResult(
                success=True,
                mistake_id=7,
                fix_description="Added missing routes for generated pages",
                files_modified=files_modified,
                files_deleted=[]
            )
            
        except Exception as e:
            return FixResult(
                success=False,
                mistake_id=7,
                fix_description="Failed to add missing routes",
                files_modified=files_modified,
                files_deleted=[],
                error=str(e)
            )

    @staticmethod
    def _relative_module_import(from_dir: Path, target_dir: Path) -> str:
        """Build a relative import path without file extension."""
        rel_path = target_dir.relative_to(from_dir) if target_dir.is_relative_to(from_dir) else None
        if rel_path is not None:
            normalized = str(rel_path).replace('\\', '/')
            return normalized or '.'

        relative = os.path.relpath(target_dir, from_dir).replace('\\', '/')
        return relative

    @staticmethod
    def _derive_route_target(page_file: Path, pages_dir: Path) -> Tuple[Optional[str], Optional[str]]:
        """Infer the component import name and desired route path for a page file."""
        relative_page = page_file.relative_to(pages_dir).with_suffix('')
        stem = relative_page.stem
        base_name = re.sub(r'Page$', '', stem)
        route_parts = [part.lower() for part in relative_page.parts[:-1]]
        normalized_base = base_name.lower()

        if normalized_base in {'notfound', 'not_found'}:
            route_path = '*'
        elif normalized_base in {'home', 'landing'}:
            route_path = '/'
        else:
            route_path = '/' + '/'.join(route_parts + [normalized_base]).strip('/')

        component_name = base_name if stem.endswith('Page') and base_name else stem
        return component_name, route_path
    
    # =========================================================================
    # FIX #8: Hardcoded API URLs
    # =========================================================================
    
    def _fix_hardcoded_urls(self, mistake: MistakeReport) -> FixResult:
        """
        Replace hardcoded API URLs with environment variables.
        """
        files_modified = []
        
        try:
            frontend_src = self._get_frontend_src()
            if not frontend_src:
                return FixResult(
                    success=False,
                    mistake_id=8,
                    fix_description="Could not find frontend src directory",
                    files_modified=[],
                    files_deleted=[],
                    error="Frontend src not found"
                )
            
            # Create .env.example if not exists
            env_example = self._get_frontend_dir() / '.env.example'
            if not env_example.exists():
                env_example_content = """# API Configuration
VITE_API_URL=http://localhost:3000/api

# Add your environment variables below
# VITE_APP_NAME=MyApp
"""
                env_example.write_text(env_example_content, encoding='utf-8')
                files_modified.append(str(env_example.relative_to(self.project_root)))
            
            # Create .env if not exists
            env_file = self._get_frontend_dir() / '.env'
            if not env_file.exists():
                env_file.write_text("VITE_API_URL=http://localhost:3000/api\n", encoding='utf-8')
                files_modified.append(str(env_file.relative_to(self.project_root)))
            
            # Fix API files
            for file_path in mistake.affected_files:
                full_path = self.project_root / file_path
                if full_path.exists():
                    content = full_path.read_text(encoding='utf-8')
                    original_content = content
                    
                    # Replace hardcoded URLs with env variable
                    content = re.sub(
                        r"const\s+API_BASE_URL\s*=\s*['\"]https?://localhost:\d+[^'\"]*['\"]",
                        "const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:3000/api'",
                        content
                    )
                    
                    if content != original_content:
                        self._backup_file(full_path)
                        full_path.write_text(content, encoding='utf-8')
                        files_modified.append(file_path)
            
            return FixResult(
                success=True,
                mistake_id=8,
                fix_description="Replaced hardcoded URLs with environment variables",
                files_modified=files_modified,
                files_deleted=[]
            )
            
        except Exception as e:
            return FixResult(
                success=False,
                mistake_id=8,
                fix_description="Failed to fix hardcoded URLs",
                files_modified=files_modified,
                files_deleted=[],
                error=str(e)
            )
    
    # =========================================================================
    # FIX #9: cn Utility Bug
    # =========================================================================
    
    def _fix_cn_utility(self, mistake: MistakeReport) -> FixResult:
        """
        Fix cn utility to use clsx + tailwind-merge pattern.
        """
        files_modified = []
        
        try:
            frontend_src = self._get_frontend_src()
            if not frontend_src:
                return FixResult(
                    success=False,
                    mistake_id=9,
                    fix_description="Could not find frontend src directory",
                    files_modified=[],
                    files_deleted=[],
                    error="Frontend src not found"
                )
            
            # Find cn.ts or utils.ts
            cn_file = frontend_src / 'utils' / 'cn.ts'
            if not cn_file.exists():
                cn_file = frontend_src / 'lib' / 'utils.ts'
            
            if not cn_file.exists():
                # Create the file
                cn_file.parent.mkdir(parents=True, exist_ok=True)
                cn_file.write_text("", encoding='utf-8')
            
            # Write correct implementation
            correct_implementation = """import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

/**
 * Utility function to merge Tailwind CSS classes with proper handling
 * of conditional classes and conflicts.
 * 
 * @example
 * cn('px-4 py-2', isActive && 'bg-blue-500', className)
 */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
"""
            self._backup_file(cn_file)
            cn_file.write_text(correct_implementation, encoding='utf-8')
            files_modified.append(str(cn_file.relative_to(self.project_root)))
            
            return FixResult(
                success=True,
                mistake_id=9,
                fix_description="Fixed cn utility to use clsx + tailwind-merge",
                files_modified=files_modified,
                files_deleted=[]
            )
            
        except Exception as e:
            return FixResult(
                success=False,
                mistake_id=9,
                fix_description="Failed to fix cn utility",
                files_modified=files_modified,
                files_deleted=[],
                error=str(e)
            )
    
    # =========================================================================
    # FIX #10: Path Aliases
    # =========================================================================
    
    def _fix_path_aliases(self, mistake: MistakeReport) -> FixResult:
        """
        Add path alias configuration to vite.config.ts.
        """
        files_modified = []
        
        try:
            frontend_dir = self._get_frontend_dir()
            if not frontend_dir:
                return FixResult(
                    success=False,
                    mistake_id=10,
                    fix_description="Could not find frontend directory",
                    files_modified=[],
                    files_deleted=[],
                    error="Frontend directory not found"
                )
            
            vite_config = frontend_dir / 'vite.config.ts'
            if not vite_config.exists():
                return FixResult(
                    success=False,
                    mistake_id=10,
                    fix_description="vite.config.ts not found",
                    files_modified=[],
                    files_deleted=[],
                    error="vite.config.ts not found"
                )
            
            content = vite_config.read_text(encoding='utf-8')
            original_content = content
            
            # Check if resolve alias already exists
            if 'resolve:' not in content:
                # Add resolve configuration
                # Find the defineConfig call
                if 'defineConfig({' in content:
                    # Find position after plugins
                    plugins_match = re.search(r"plugins:\s*\[[^\]]*\],?\s*", content)
                    if plugins_match:
                        insert_pos = plugins_match.end()
                        alias_config = """
    resolve: {
      alias: {
        '@': path.resolve(__dirname, './src'),
      },
    },
"""
                        content = content[:insert_pos] + alias_config + content[insert_pos:]
                        
                        # Add path import if not present
                        if "import path from 'path'" not in content and 'import * as path' not in content:
                            path_import = "import path from 'path';\n"
                            content = path_import + content
            
            if content != original_content:
                self._backup_file(vite_config)
                vite_config.write_text(content, encoding='utf-8')
                files_modified.append(str(vite_config.relative_to(self.project_root)))
            
            return FixResult(
                success=True,
                mistake_id=10,
                fix_description="Added path alias configuration to vite.config.ts",
                files_modified=files_modified,
                files_deleted=[]
            )
            
        except Exception as e:
            return FixResult(
                success=False,
                mistake_id=10,
                fix_description="Failed to add path alias configuration",
                files_modified=files_modified,
                files_deleted=[],
                error=str(e)
            )
    
    # =========================================================================
    # Helper Methods
    # =========================================================================
    
    def _get_frontend_dir(self) -> Optional[Path]:
        """Get the frontend directory"""
        frontend_dir = self.project_root / 'frontend'
        if frontend_dir.exists():
            return frontend_dir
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
    
    def _create_backup_dir(self):
        """Create backup directory for fixes"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_path = self.backup_dir / timestamp
        backup_path.mkdir(parents=True, exist_ok=True)
        self._current_backup = backup_path
    
    def _backup_file(self, file_path: Path):
        """Backup a file before modifying"""
        if not hasattr(self, '_current_backup'):
            self._create_backup_dir()
        
        if file_path.exists():
            rel_path = file_path.relative_to(self.project_root)
            backup_path = self._current_backup / rel_path
            backup_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(file_path, backup_path)
    
    def _backup_directory(self, dir_path: Path):
        """Backup a directory before modifying"""
        if not hasattr(self, '_current_backup'):
            self._create_backup_dir()
        
        if dir_path.exists():
            rel_path = dir_path.relative_to(self.project_root)
            backup_path = self._current_backup / rel_path
            shutil.copytree(dir_path, backup_path)


def auto_fix_project(project_root: Path, tech_stack: Dict[str, Any] = None) -> Tuple[ProjectValidationResult, List[FixResult]]:
    """
    Convenience function to validate and auto-fix a project.
    
    Args:
        project_root: Path to the project root
        tech_stack: Optional tech stack configuration
        
    Returns:
        Tuple of (validation_result, fix_results)
    """
    validator = ProjectValidator(project_root, tech_stack)
    validation_result = validator.validate_all()
    
    fixer = ProjectAutoFixer(project_root, tech_stack)
    fix_results = fixer.fix_all(validation_result)
    
    return validation_result, fix_results
