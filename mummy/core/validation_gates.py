"""
Validation Gates System
Enforces quality thresholds before allowing workflow completion
"""

import json
import subprocess
import hashlib
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from pathlib import Path
import re

from .enterprise_feature_matrix import ENTERPRISE_DOMAIN_SPECS
from .domain_contracts import ADAPTER_PACKS, EXECUTABLE_GATES
from .profile_stack_catalog import PROFILE_STACK_CATALOG


# Common domain keywords to detect wrong domain generation
WRONG_DOMAIN_PATTERNS = {
    'e-commerce': ['product', 'order', 'cart', 'checkout', 'payment', 'inventory', 'shop', 'store', 'customer'],
    'blog': ['post', 'comment', 'author', 'category', 'tag', 'article'],
    'social': ['friend', 'message', 'chat', 'feed', 'like', 'share', 'follow'],
    'generic': ['item', 'thing', 'object', 'data', 'record']
}

# Domain-specific keywords that should be present
DOMAIN_KEYWORDS = {
    'task-management': ['task', 'todo', 'project', 'team', 'assign', 'priority', 'status', 'due', 'deadline', 'workflow'],
    'user-auth': ['user', 'auth', 'login', 'register', 'password', 'token', 'session', 'role', 'permission'],
    'dashboard': ['dashboard', 'analytics', 'chart', 'metric', 'report', 'overview', 'statistic'],
    'calendar': ['event', 'calendar', 'schedule', 'appointment', 'meeting', 'date', 'time'],
    'chat': ['message', 'conversation', 'chat', 'room', 'channel', 'participant'],
}

# Critical backend files that must exist for a complete application
CRITICAL_BACKEND_FILES = {
    'nestjs': [
        'src/app.module.ts',
        'src/main.ts',
    ],
    'express': [
        'src/index.ts',
        'src/app.ts',
    ],
    'fastapi': [
        'main.py',
    ]
}

# Critical frontend files that must exist
CRITICAL_FRONTEND_FILES = {
    'react': [
        'src/App.tsx',
        'src/main.tsx',
    ],
    'angular': [
        'src/app/app.component.ts',
        'src/app/app.module.ts',
    ],
    'vue': [
        'src/App.vue',
        'src/main.ts',
    ]
}


@dataclass
class ValidationResult:
    """Result of validation check"""
    passed: bool
    gate_name: str
    score: float
    threshold: float
    message: str
    blocking: bool


class ValidationGates:
    """Enforce quality gates throughout the workflow"""
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        Initialize validation gates
        
        Args:
            config: Optional configuration for thresholds
        """
        self.config = config or {}
        
        # Default thresholds (can be overridden)
        self.thresholds = {
            "min_confidence_score": self.config.get("min_confidence_score", 70.0),
            "min_architecture_compliance": self.config.get("min_architecture_compliance", 80.0),
            "min_code_quality": self.config.get("min_code_quality", 75.0),
            "min_design_adherence": self.config.get("min_design_adherence", 70.0),
            "max_secrets_found": self.config.get("max_secrets_found", 0),
            "require_tests": self.config.get("require_tests", False),
            "require_readme": self.config.get("require_readme", True),
            "require_gitignore": self.config.get("require_gitignore", True),
            "min_domain_match": self.config.get("min_domain_match", 50.0),
        }
    
    def validate_domain_match(
        self, 
        project_description: str, 
        generated_files: Dict[str, str],
        tech_stack: Dict[str, Any] = None
    ) -> ValidationResult:
        """
        Validate that generated code matches the project domain.
        
        CRITICAL: This prevents generating e-commerce code for task management projects.
        
        Args:
            project_description: Original project description/prompt
            generated_files: Dict of file_path -> file_content
            tech_stack: Optional tech stack info
            
        Returns:
            ValidationResult
        """
        if not project_description or not generated_files:
            return ValidationResult(
                passed=True,  # Skip if no data to validate
                gate_name="Domain Match",
                score=100.0,
                threshold=self.thresholds["min_domain_match"],
                message="Insufficient data for domain validation",
                blocking=False
            )
        
        # Extract keywords from project description
        desc_lower = project_description.lower()
        desc_words = set(re.findall(r'\b[a-z]{3,}\b', desc_lower))
        
        # Detect expected domain from description
        expected_domain = self._detect_domain_from_description(desc_lower)
        
        # Extract keywords from generated code
        code_content = "\n".join(generated_files.values()).lower()
        code_words = set(re.findall(r'\b[a-z]{3,}\b', code_content))
        
        # Check for wrong domain patterns
        wrong_domain_score = 0.0
        detected_wrong_domains = []
        
        for domain, patterns in WRONG_DOMAIN_PATTERNS.items():
            matches = sum(1 for p in patterns if p in code_content)
            if matches > 3:  # Multiple matches suggest wrong domain
                wrong_domain_score += matches * 10
                detected_wrong_domains.append(domain)
        
        # Check for expected domain patterns
        expected_patterns = DOMAIN_KEYWORDS.get(expected_domain, [])
        expected_matches = sum(1 for p in expected_patterns if p in code_content)
        
        # Calculate domain match score
        if expected_patterns:
            domain_match_score = min(100.0, (expected_matches / len(expected_patterns)) * 100)
        else:
            domain_match_score = 50.0  # Neutral if domain not detected
        
        # Penalize wrong domain detection
        if detected_wrong_domains and expected_domain and expected_domain not in detected_wrong_domains:
            domain_match_score = max(0, domain_match_score - wrong_domain_score)
        
        passed = domain_match_score >= self.thresholds["min_domain_match"]
        
        message = f"Domain match score: {domain_match_score:.1f}%"
        if detected_wrong_domains and expected_domain:
            message += f" (WARNING: Detected {detected_wrong_domains} patterns but expected {expected_domain})"
        
        return ValidationResult(
            passed=passed,
            gate_name="Domain Match",
            score=domain_match_score,
            threshold=self.thresholds["min_domain_match"],
            message=message,
            blocking=True  # Block if wrong domain detected
        )
    
    def _detect_domain_from_description(self, description: str) -> str:
        """Detect the expected domain from project description"""
        desc_lower = description.lower()
        
        # Check for task management keywords
        if any(kw in desc_lower for kw in ['task', 'todo', 'project management', 'workflow', 'assign']):
            return 'task-management'
        
        # Check for auth/user management keywords
        if any(kw in desc_lower for kw in ['authentication', 'user management', 'login', 'auth']):
            return 'user-auth'
        
        # Check for dashboard keywords
        if any(kw in desc_lower for kw in ['dashboard', 'analytics', 'metrics', 'report']):
            return 'dashboard'
        
        # Check for calendar keywords
        if any(kw in desc_lower for kw in ['calendar', 'schedule', 'event', 'appointment']):
            return 'calendar'
        
        # Check for chat keywords
        if any(kw in desc_lower for kw in ['chat', 'messaging', 'conversation']):
            return 'chat'
        
        return ''  # Unknown domain
    
    def validate_confidence_score(self, confidence_report: Dict[str, Any]) -> ValidationResult:
        """
        Validate overall confidence score meets threshold
        
        Args:
            confidence_report: Confidence report dict
            
        Returns:
            ValidationResult
        """
        # Type validation - handle None or invalid input gracefully
        if confidence_report is None:
            return ValidationResult(
                passed=False,
                gate_name="Confidence Score",
                score=0.0,
                threshold=self.thresholds["min_confidence_score"],
                message="Confidence report is None - cannot validate",
                blocking=True
            )
        
        if not isinstance(confidence_report, dict):
            return ValidationResult(
                passed=False,
                gate_name="Confidence Score",
                score=0.0,
                threshold=self.thresholds["min_confidence_score"],
                message=f"Confidence report must be a dict, got {type(confidence_report).__name__}",
                blocking=True
            )
        
        # Safely get the score with type checking
        score_value = confidence_report.get("overall_confidence", 0.0)
        
        # Ensure score is a valid number
        if not isinstance(score_value, (int, float)):
            try:
                score = float(score_value) if score_value is not None else 0.0
            except (TypeError, ValueError):
                score = 0.0
        else:
            score = float(score_value)
        
        # Clamp score to valid range [0, 100]
        score = max(0.0, min(100.0, score))
        
        threshold = self.thresholds["min_confidence_score"]
        passed = score >= threshold
        
        return ValidationResult(
            passed=passed,
            gate_name="Confidence Score",
            score=score,
            threshold=threshold,
            message=f"Confidence score {score:.1f}/100 {'meets' if passed else 'below'} threshold {threshold:.1f}",
            blocking=True
        )
    
    def validate_architecture_compliance(self, confidence_report: Dict[str, Any]) -> ValidationResult:
        """
        Validate architecture compliance meets threshold
        
        Args:
            confidence_report: Confidence report dict
            
        Returns:
            ValidationResult
        """
        # Type validation - handle None or invalid input gracefully
        if confidence_report is None:
            return ValidationResult(
                passed=False,
                gate_name="Architecture Compliance",
                score=0.0,
                threshold=self.thresholds["min_architecture_compliance"],
                message="Confidence report is None - cannot validate",
                blocking=True
            )
        
        if not isinstance(confidence_report, dict):
            return ValidationResult(
                passed=False,
                gate_name="Architecture Compliance",
                score=0.0,
                threshold=self.thresholds["min_architecture_compliance"],
                message=f"Confidence report must be a dict, got {type(confidence_report).__name__}",
                blocking=True
            )
        
        # Safely get nested value
        breakdown = confidence_report.get("breakdown", {})
        if not isinstance(breakdown, dict):
            breakdown = {}
        
        score_value = breakdown.get("architecture_compliance", 0.0)
        
        # Ensure score is a valid number
        if not isinstance(score_value, (int, float)):
            try:
                score = float(score_value) if score_value is not None else 0.0
            except (TypeError, ValueError):
                score = 0.0
        else:
            score = float(score_value)
        
        # Clamp score to valid range [0, 100]
        score = max(0.0, min(100.0, score))
        
        threshold = self.thresholds["min_architecture_compliance"]
        passed = score >= threshold
        
        return ValidationResult(
            passed=passed,
            gate_name="Architecture Compliance",
            score=score,
            threshold=threshold,
            message=f"Architecture compliance {score:.1f}/100 {'meets' if passed else 'below'} threshold {threshold:.1f}",
            blocking=True
        )
    
    def validate_code_quality(self, confidence_report: Dict[str, Any]) -> ValidationResult:
        """
        Validate code quality meets threshold
        
        Args:
            confidence_report: Confidence report dict
            
        Returns:
            ValidationResult
        """
        # Type validation - handle None or invalid input gracefully
        if confidence_report is None:
            return ValidationResult(
                passed=False,
                gate_name="Code Quality",
                score=0.0,
                threshold=self.thresholds["min_code_quality"],
                message="Confidence report is None - cannot validate",
                blocking=True
            )
        
        if not isinstance(confidence_report, dict):
            return ValidationResult(
                passed=False,
                gate_name="Code Quality",
                score=0.0,
                threshold=self.thresholds["min_code_quality"],
                message=f"Confidence report must be a dict, got {type(confidence_report).__name__}",
                blocking=True
            )
        
        # Safely get nested value
        breakdown = confidence_report.get("breakdown", {})
        if not isinstance(breakdown, dict):
            breakdown = {}
        
        score_value = breakdown.get("code_quality", 0.0)
        
        # Ensure score is a valid number
        if not isinstance(score_value, (int, float)):
            try:
                score = float(score_value) if score_value is not None else 0.0
            except (TypeError, ValueError):
                score = 0.0
        else:
            score = float(score_value)
        
        # Clamp score to valid range [0, 100]
        score = max(0.0, min(100.0, score))
        
        threshold = self.thresholds["min_code_quality"]
        passed = score >= threshold
        
        return ValidationResult(
            passed=passed,
            gate_name="Code Quality",
            score=score,
            threshold=threshold,
            message=f"Code quality {score:.1f}/100 {'meets' if passed else 'below'} threshold {threshold:.1f}",
            blocking=True
        )
    
    def validate_production_readiness(self, production_report: Dict[str, Any]) -> ValidationResult:
        """
        Validate production readiness
        
        Args:
            production_report: Production report dict
            
        Returns:
            ValidationResult
        """
        secrets_found = len(production_report.get("secrets_found", []))
        max_allowed = self.thresholds["max_secrets_found"]
        passed = secrets_found <= max_allowed
        
        return ValidationResult(
            passed=passed,
            gate_name="Production Readiness",
            score=100.0 if passed else 0.0,
            threshold=100.0,
            message=f"Found {secrets_found} hardcoded secrets (max allowed: {max_allowed})",
            blocking=True
        )
    
    def validate_required_files(self, project_root: Path) -> ValidationResult:
        """
        Validate required files exist
        
        Args:
            project_root: Project root directory
            
        Returns:
            ValidationResult
        """
        missing_files = []
        
        if self.thresholds["require_readme"] and not (project_root / "README.md").exists():
            missing_files.append("README.md")
        
        if self.thresholds["require_gitignore"] and not (project_root / ".gitignore").exists():
            missing_files.append(".gitignore")
        
        passed = len(missing_files) == 0
        
        return ValidationResult(
            passed=passed,
            gate_name="Required Files",
            score=100.0 if passed else 0.0,
            threshold=100.0,
            message=f"Missing required files: {', '.join(missing_files)}" if missing_files else "All required files present",
            blocking=False  # Non-blocking, can auto-generate
        )
    
    def validate_all(
        self,
        confidence_report: Dict[str, Any],
        production_report: Dict[str, Any],
        project_root: Path
    ) -> Dict[str, Any]:
        """
        Run all validation gates
        
        Args:
            confidence_report: Confidence report dict
            production_report: Production report dict
            project_root: Project root directory
            
        Returns:
            Dict with validation results
        """
        results = [
            self.validate_confidence_score(confidence_report),
            self.validate_architecture_compliance(confidence_report),
            self.validate_code_quality(confidence_report),
            self.validate_production_readiness(production_report),
            self.validate_required_files(project_root)
        ]
        
        blocking_failures = [r for r in results if not r.passed and r.blocking]
        non_blocking_failures = [r for r in results if not r.passed and not r.blocking]
        
        all_passed = len(blocking_failures) == 0
        
        return {
            "passed": all_passed,
            "results": [
                {
                    "gate_name": r.gate_name,
                    "passed": r.passed,
                    "score": r.score,
                    "threshold": r.threshold,
                    "message": r.message,
                    "blocking": r.blocking
                }
                for r in results
            ],
            "blocking_failures": len(blocking_failures),
            "non_blocking_failures": len(non_blocking_failures),
            "total_gates": len(results)
        }
    
    def validate_backend_completeness(
        self, 
        project_root: Path, 
        tech_stack: Dict[str, Any] = None
    ) -> ValidationResult:
        """
        Validate that backend has all required components (services, controllers, modules).
        
        CRITICAL: This catches the common issue of missing service implementations!
        
        Args:
            project_root: Project root directory
            tech_stack: Tech stack configuration
            
        Returns:
            ValidationResult
        """
        tech_stack = tech_stack or {}
        backend_framework = tech_stack.get('backend_framework', 'nestjs')
        
        missing_components = []
        found_components = []
        
        # Check for backend directory
        backend_dir = project_root / 'backend'
        if not backend_dir.exists():
            backend_dir = project_root  # Maybe backend is at root
        
        # Check for controllers
        controller_files = list(backend_dir.rglob('*controller*.ts')) + \
                          list(backend_dir.rglob('*controller*.py'))
        if not controller_files:
            missing_components.append("No controller files found")
        else:
            found_components.append(f"Controllers: {len(controller_files)}")
        
        # CRITICAL: Check for services - this is the most common missing piece!
        service_files = list(backend_dir.rglob('*service*.ts')) + \
                       list(backend_dir.rglob('*service*.py'))
        if not service_files:
            missing_components.append("CRITICAL: No service files found - services are REQUIRED!")
        else:
            found_components.append(f"Services: {len(service_files)}")
        
        # Check for modules (NestJS)
        if backend_framework == 'nestjs':
            module_files = list(backend_dir.rglob('*module*.ts'))
            if not module_files:
                missing_components.append("No NestJS module files found")
            else:
                found_components.append(f"Modules: {len(module_files)}")
        
        # Check for entities/models
        entity_files = list(backend_dir.rglob('*entity*.ts')) + \
                      list(backend_dir.rglob('*model*.ts')) + \
                      list(backend_dir.rglob('models/*.py')) + \
                      list(backend_dir.rglob('entities/*.py'))
        if not entity_files:
            missing_components.append("No entity/model files found")
        else:
            found_components.append(f"Entities: {len(entity_files)}")
        
        # Check for DTOs
        dto_files = list(backend_dir.rglob('*dto*.ts')) + \
                   list(backend_dir.rglob('dto/*.ts')) + \
                   list(backend_dir.rglob('schemas/*.py'))
        if not dto_files:
            missing_components.append("No DTO/schema files found")
        else:
            found_components.append(f"DTOs: {len(dto_files)}")
        
        # Calculate score
        total_checks = 5
        passed_checks = total_checks - len(missing_components)
        score = (passed_checks / total_checks) * 100
        
        passed = len(missing_components) == 0
        
        message = f"Backend completeness: {passed_checks}/{total_checks} components found"
        if missing_components:
            message += f" | Missing: {'; '.join(missing_components)}"
        
        return ValidationResult(
            passed=passed,
            gate_name="Backend Completeness",
            score=score,
            threshold=100.0,
            message=message,
            blocking=True  # Block if services are missing!
        )
    
    def validate_circular_imports(self, project_root: Path) -> ValidationResult:
        """
        Detect potential circular imports in TypeScript/Python code.
        
        Args:
            project_root: Project root directory
            
        Returns:
            ValidationResult
        """
        circular_imports = []
        
        # Find all TypeScript files
        ts_files = list(project_root.rglob('*.ts'))
        py_files = list(project_root.rglob('*.py'))
        
        # Build import graph for TypeScript
        import_graph = {}
        
        for file_path in ts_files:
            try:
                content = file_path.read_text(encoding='utf-8', errors='ignore')
                imports = self._extract_ts_imports(content, file_path, project_root)
                import_graph[str(file_path.relative_to(project_root))] = imports
            except Exception:
                pass
        
        # Check for cycles using DFS
        visited = set()
        rec_stack = set()
        
        def has_cycle(node: str, path: List[str]) -> bool:
            visited.add(node)
            rec_stack.add(node)
            
            for neighbor in import_graph.get(node, []):
                if neighbor not in visited:
                    if has_cycle(neighbor, path + [node]):
                        return True
                elif neighbor in rec_stack:
                    cycle_path = path + [node, neighbor]
                    circular_imports.append(" -> ".join(cycle_path))
                    return True
            
            rec_stack.remove(node)
            return False
        
        for node in import_graph:
            if node not in visited:
                has_cycle(node, [])
        
        passed = len(circular_imports) == 0
        score = 100.0 if passed else 0.0
        
        message = "No circular imports detected" if passed else \
                  f"Found {len(circular_imports)} circular import(s): {'; '.join(circular_imports[:3])}"
        
        return ValidationResult(
            passed=passed,
            gate_name="Circular Imports",
            score=score,
            threshold=100.0,
            message=message,
            blocking=True
        )
    
    def _extract_ts_imports(self, content: str, file_path: Path, project_root: Path) -> List[str]:
        """Extract import paths from TypeScript content"""
        imports = []
        
        # Match import statements
        import_pattern = r"import\s+.*?from\s+['\"]([^'\"]+)['\"]"
        for match in re.finditer(import_pattern, content):
            import_path = match.group(1)
            
            # Resolve relative imports
            if import_path.startswith('.'):
                resolved = (file_path.parent / import_path).resolve()
                if resolved.suffix != '.ts':
                    resolved = resolved.with_suffix('.ts')
                try:
                    imports.append(str(resolved.relative_to(project_root)))
                except ValueError:
                    pass
        
        return imports
    
    def validate_module_registration(self, project_root: Path, tech_stack: Dict[str, Any] = None) -> ValidationResult:
        """
        Validate that all modules are properly registered in the main app module.
        
        Args:
            project_root: Project root directory
            tech_stack: Tech stack configuration
            
        Returns:
            ValidationResult
        """
        tech_stack = tech_stack or {}
        backend_framework = tech_stack.get('backend_framework', 'nestjs')
        
        if backend_framework != 'nestjs':
            return ValidationResult(
                passed=True,
                gate_name="Module Registration",
                score=100.0,
                threshold=100.0,
                message="Module registration check only applies to NestJS",
                blocking=False
            )
        
        # Find app.module.ts
        backend_dir = project_root / 'backend'
        if not backend_dir.exists():
            backend_dir = project_root
        
        app_module_path = backend_dir / 'src' / 'app.module.ts'
        if not app_module_path.exists():
            app_module_path = backend_dir / 'app.module.ts'
        
        if not app_module_path.exists():
            return ValidationResult(
                passed=False,
                gate_name="Module Registration",
                score=0.0,
                threshold=100.0,
                message="app.module.ts not found",
                blocking=True
            )
        
        try:
            app_module_content = app_module_path.read_text(encoding='utf-8')
        except Exception as e:
            return ValidationResult(
                passed=False,
                gate_name="Module Registration",
                score=0.0,
                threshold=100.0,
                message=f"Could not read app.module.ts: {e}",
                blocking=True
            )
        
        # Find all module files
        module_files = list(backend_dir.rglob('*module*.ts'))
        module_files = [f for f in module_files if 'node_modules' not in str(f)]
        
        # Extract module names from files
        defined_modules = set()
        for module_file in module_files:
            try:
                content = module_file.read_text(encoding='utf-8')
                # Find module class names
                module_match = re.search(r'export\s+class\s+(\w+Module)', content)
                if module_match:
                    defined_modules.add(module_match.group(1))
            except Exception:
                pass
        
        # Check which modules are imported in app.module.ts
        registered_modules = set()
        for module_name in defined_modules:
            if module_name in app_module_content:
                registered_modules.add(module_name)
        
        # Check for commented out modules
        commented_modules = set()
        commented_pattern = r"//\s*(\w+Module)"
        for match in re.finditer(commented_pattern, app_module_content):
            commented_modules.add(match.group(1))
        
        unregistered = defined_modules - registered_modules
        score = (len(registered_modules) / len(defined_modules) * 100) if defined_modules else 100
        
        passed = len(unregistered) == 0 and len(commented_modules) == 0
        
        message = f"Modules: {len(registered_modules)}/{len(defined_modules)} registered"
        if unregistered:
            message += f" | Unregistered: {', '.join(unregistered)}"
        if commented_modules:
            message += f" | Commented out: {', '.join(commented_modules)}"
        
        return ValidationResult(
            passed=passed,
            gate_name="Module Registration",
            score=score,
            threshold=100.0,
            message=message,
            blocking=True
        )
    
    def validate_frontend_components(
        self, 
        project_root: Path, 
        tech_stack: Dict[str, Any] = None
    ) -> ValidationResult:
        """
        Validate that frontend has all required components.
        
        Args:
            project_root: Project root directory
            tech_stack: Tech stack configuration
            
        Returns:
            ValidationResult
        """
        tech_stack = tech_stack or {}
        frontend_framework = tech_stack.get('frontend_framework', 'react')
        
        missing_components = []
        found_components = []
        
        # Check for frontend directory
        frontend_dir = project_root / 'frontend'
        if not frontend_dir.exists():
            frontend_dir = project_root  # Maybe frontend is at root
        
        # Check for critical files based on framework
        critical_files = CRITICAL_FRONTEND_FILES.get(frontend_framework, [])
        for critical_file in critical_files:
            if not (frontend_dir / critical_file).exists():
                missing_components.append(critical_file)
            else:
                found_components.append(critical_file)
        
        # Check for UI components
        component_dirs = ['components', 'src/components']
        component_files = []
        for comp_dir in component_dirs:
            comp_path = frontend_dir / comp_dir
            if comp_path.exists():
                component_files.extend(list(comp_path.rglob('*.tsx')) + list(comp_path.rglob('*.ts')))
        
        if component_files:
            found_components.append(f"UI Components: {len(component_files)}")
        else:
            missing_components.append("No UI components found")
        
        # Check for pages
        page_dirs = ['pages', 'src/pages', 'src/app']
        page_files = []
        for page_dir in page_dirs:
            page_path = frontend_dir / page_dir
            if page_path.exists():
                page_files.extend(list(page_path.rglob('*.tsx')) + list(page_path.rglob('*.ts')))
        
        if page_files:
            found_components.append(f"Pages: {len(page_files)}")
        else:
            missing_components.append("No page components found")
        
        # Check for routing
        routing_files = list(frontend_dir.rglob('*route*')) + \
                       list(frontend_dir.rglob('*router*'))
        if routing_files:
            found_components.append("Routing configured")
        else:
            missing_components.append("No routing configuration found")
        
        # Calculate score
        total_checks = len(critical_files) + 3  # critical files + components + pages + routing
        passed_checks = len(found_components)
        score = (passed_checks / total_checks) * 100
        
        passed = len(missing_components) <= 1  # Allow one missing component
        
        message = f"Frontend completeness: {passed_checks}/{total_checks} checks passed"
        if missing_components:
            message += f" | Missing: {'; '.join(missing_components)}"
        
        return ValidationResult(
            passed=passed,
            gate_name="Frontend Components",
            score=score,
            threshold=75.0,  # 75% threshold for frontend
            message=message,
            blocking=False  # Non-blocking but important
        )
    
    def validate_service_controller_match(self, project_root: Path) -> ValidationResult:
        """
        CRITICAL: Validate that every controller has a corresponding service.
        
        This catches the #1 issue: controllers that inject non-existent services!
        
        Args:
            project_root: Project root directory
            
        Returns:
            ValidationResult
        """
        backend_dir = project_root / 'backend'
        if not backend_dir.exists():
            backend_dir = project_root
        
        # Find all controllers
        controller_files = list(backend_dir.rglob('*controller*.ts'))
        
        # Find all services
        service_files = list(backend_dir.rglob('*service*.ts'))
        
        # Extract service names
        service_names = set()
        for service_file in service_files:
            try:
                content = service_file.read_text(encoding='utf-8')
                service_match = re.search(r'export\s+class\s+(\w+Service)', content)
                if service_match:
                    service_names.add(service_match.group(1))
            except Exception:
                pass
        
        # Check each controller for service dependencies
        missing_services = []
        matched_services = []
        
        for controller_file in controller_files:
            try:
                content = controller_file.read_text(encoding='utf-8')
                
                # Find controller class name
                controller_match = re.search(r'export\s+class\s+(\w+Controller)', content)
                if not controller_match:
                    continue
                controller_name = controller_match.group(1)
                
                # Find injected services in constructor
                constructor_pattern = r"constructor\s*\([^)]*\)\s*\{[^}]*\}"
                constructor_match = re.search(constructor_pattern, content, re.DOTALL)
                
                if constructor_match:
                    constructor_content = constructor_match.group(0)
                    
                    # Find service injections
                    injection_pattern = r"(?:private|protected|public)?\s*(?:readonly\s+)?(\w+Service)\s*[,:]"
                    for match in re.finditer(injection_pattern, constructor_content):
                        service_name = match.group(1)
                        if service_name in service_names:
                            matched_services.append(f"{controller_name} -> {service_name}")
                        else:
                            missing_services.append(f"{controller_name} needs {service_name} (NOT FOUND!)")
                
            except Exception:
                pass
        
        passed = len(missing_services) == 0
        score = 100.0 if passed else (len(matched_services) / (len(matched_services) + len(missing_services)) * 100) if (matched_services or missing_services) else 100
        
        message = f"Service-Controller match: {len(matched_services)} matched"
        if missing_services:
            message += f" | MISSING: {'; '.join(missing_services[:5])}"
            if len(missing_services) > 5:
                message += f" ... and {len(missing_services) - 5} more"
        
        return ValidationResult(
            passed=passed,
            gate_name="Service-Controller Match",
            score=score,
            threshold=100.0,
            message=message,
            blocking=True  # CRITICAL: Block if services are missing!
        )

    def validate_enterprise_feature_coverage(
        self,
        project_root: Path,
        feature_matrix: Optional[Dict[str, Any]],
        tech_stack: Dict[str, Any] = None,
    ) -> ValidationResult:
        """
        Validate that required enterprise domains have implementation signals.

        This catches the common failure mode where broad technical phases finish
        but entire product areas like notifications, analytics, or billing are
        absent from the generated codebase.
        """
        if not feature_matrix:
            return ValidationResult(
                passed=True,
                gate_name="Enterprise Feature Coverage",
                score=100.0,
                threshold=75.0,
                message="No enterprise feature matrix available - skipping coverage gate",
                blocking=False,
            )

        tech_stack = tech_stack or {}
        needs_backend = bool(tech_stack.get("backend_framework")) or (project_root / "backend").exists()
        needs_frontend = bool(tech_stack.get("frontend_framework")) or (project_root / "frontend").exists()

        file_index = self._build_project_file_index(project_root)
        artifact_text = self._read_artifact_text(project_root)

        required_domains = feature_matrix.get("required_domains", [])
        if not required_domains:
            return ValidationResult(
                passed=True,
                gate_name="Enterprise Feature Coverage",
                score=100.0,
                threshold=75.0,
                message="No required enterprise domains declared",
                blocking=False,
            )

        domain_failures = []
        domain_passes = 0

        for domain_key in required_domains:
            spec = ENTERPRISE_DOMAIN_SPECS.get(domain_key, {})
            backend_hit = True
            frontend_hit = True

            if needs_backend and spec.get("backend_indicators"):
                backend_hit = self._has_indicator_match(
                    search_space=file_index["backend_paths"] + artifact_text,
                    indicators=spec["backend_indicators"],
                )
            if needs_frontend and spec.get("frontend_indicators"):
                frontend_hit = self._has_indicator_match(
                    search_space=file_index["frontend_paths"] + artifact_text,
                    indicators=spec["frontend_indicators"],
                )

            if backend_hit and frontend_hit:
                domain_passes += 1
                continue

            missing_parts = []
            if not backend_hit:
                missing_parts.append("backend")
            if not frontend_hit:
                missing_parts.append("frontend")
            domain_failures.append(f"{spec.get('name', domain_key)} missing {', '.join(missing_parts)} coverage")

        score = (domain_passes / len(required_domains)) * 100 if required_domains else 100.0
        passed = score >= 75.0 and not domain_failures
        message = f"Enterprise domains covered: {domain_passes}/{len(required_domains)}"
        if domain_failures:
            message += f" | Missing: {'; '.join(domain_failures[:6])}"
            if len(domain_failures) > 6:
                message += f" ... and {len(domain_failures) - 6} more"

        return ValidationResult(
            passed=passed,
            gate_name="Enterprise Feature Coverage",
            score=score,
            threshold=75.0,
            message=message,
            blocking=True,
        )

    def validate_enterprise_capability_coverage(
        self,
        project_root: Path,
        feature_matrix: Optional[Dict[str, Any]],
    ) -> ValidationResult:
        """Fail when the prompt requests unsupported enterprise capability classes."""
        capability_coverage = None
        if feature_matrix:
            capability_coverage = feature_matrix.get("capability_coverage")
        if not capability_coverage:
            capability_coverage = self._read_json_artifact(project_root, "planning/ENTERPRISE_CAPABILITY_COVERAGE.json")
        if not capability_coverage:
            return ValidationResult(
                passed=True,
                gate_name="Enterprise Capability Coverage",
                score=100.0,
                threshold=100.0,
                message="No capability coverage artifact available - skipping capability gate",
                blocking=False,
            )

        unsupported_requested = capability_coverage.get("unsupported_requested", [])
        partial_requested = capability_coverage.get("partial_requested", [])
        passed = len(unsupported_requested) == 0
        score = 0.0 if unsupported_requested else 100.0
        message = "Requested enterprise capabilities are inside the supported envelope"
        if unsupported_requested:
            message = "Unsupported enterprise capabilities requested: " + ", ".join(unsupported_requested[:8])
        elif partial_requested:
            message = "Capability coverage has partial areas: " + ", ".join(partial_requested[:8])

        return ValidationResult(
            passed=passed,
            gate_name="Enterprise Capability Coverage",
            score=score,
            threshold=100.0,
            message=message,
            blocking=bool(unsupported_requested),
        )

    def validate_execution_slice_planning(
        self,
        feature_matrix: Optional[Dict[str, Any]],
        tech_stack: Dict[str, Any] = None,
    ) -> ValidationResult:
        """
        Validate that required enterprise domains are explicitly scheduled as
        backend/frontend execution slices.

        This catches planning gaps where a domain is required by the product
        scope but never assigned to any workflow phases.
        """
        if not feature_matrix:
            return ValidationResult(
                passed=True,
                gate_name="Execution Slice Planning",
                score=100.0,
                threshold=100.0,
                message="No enterprise feature matrix available - skipping slice planning gate",
                blocking=False,
            )

        tech_stack = tech_stack or {}
        project_scope = feature_matrix.get("project_scope", {})
        needs_backend = bool(
            project_scope.get("needs_backend")
            or tech_stack.get("backend_framework")
        )
        needs_frontend = bool(
            project_scope.get("needs_frontend")
            or tech_stack.get("frontend_framework")
        )

        required_domains = feature_matrix.get("required_domains", [])
        execution_slices = feature_matrix.get("execution_slices", {})
        backend_slices = {
            slice_entry.get("domain_key")
            for slice_entry in execution_slices.get("backend", [])
        }
        frontend_slices = {
            slice_entry.get("domain_key")
            for slice_entry in execution_slices.get("frontend", [])
        }

        missing: List[str] = []
        covered = 0
        total_expected = 0

        for domain_key in required_domains:
            spec = ENTERPRISE_DOMAIN_SPECS.get(domain_key, {})
            if needs_backend:
                total_expected += 1
                if domain_key in backend_slices:
                    covered += 1
                else:
                    missing.append(f"{spec.get('name', domain_key)} missing backend slice")

            if needs_frontend:
                total_expected += 1
                if domain_key in frontend_slices:
                    covered += 1
                else:
                    missing.append(f"{spec.get('name', domain_key)} missing frontend slice")

        score = (covered / total_expected) * 100 if total_expected else 100.0
        passed = len(missing) == 0
        message = f"Execution slices planned: {covered}/{total_expected}"
        if missing:
            message += f" | Missing: {'; '.join(missing[:6])}"
            if len(missing) > 6:
                message += f" ... and {len(missing) - 6} more"

        return ValidationResult(
            passed=passed,
            gate_name="Execution Slice Planning",
            score=score,
            threshold=100.0,
            message=message,
            blocking=True,
        )

    def validate_generation_contract_artifacts(
        self,
        project_root: Path,
        feature_matrix: Optional[Dict[str, Any]] = None,
    ) -> ValidationResult:
        """Require and parse the contract-first artifact bundle before code is accepted."""
        feature_manifest, generation_contract = self._load_generation_manifests(project_root, feature_matrix)
        if not feature_manifest or not generation_contract:
            return ValidationResult(
                passed=False,
                gate_name="Generation Contract",
                score=0.0,
                threshold=100.0,
                message="Missing DOMAIN_FEATURE_MANIFEST.json or GENERATION_CONTRACT.json",
                blocking=True,
            )

        missing_paths: List[str] = []
        invalid_paths: List[str] = []
        for artifact in generation_contract.get("contract_artifacts", []):
            rel_path = artifact.get("path", "")
            artifact_path = self._artifact_path(project_root, rel_path)
            if not artifact_path.exists():
                missing_paths.append(rel_path)
                continue
            try:
                content = artifact_path.read_text(encoding="utf-8")
                if rel_path.endswith(".json"):
                    json.loads(content)
                elif rel_path.endswith(".graphql"):
                    if "type Query" not in content or "type Mutation" not in content:
                        raise ValueError("missing GraphQL roots")
            except Exception as exc:
                invalid_paths.append(f"{rel_path}: {exc}")

        validation_report_path = self._artifact_path(project_root, "contracts/CONTRACT_VALIDATION.json")
        validation_report = {}
        if validation_report_path.exists():
            try:
                validation_report = json.loads(validation_report_path.read_text(encoding="utf-8"))
            except Exception as exc:
                invalid_paths.append(f"contracts/CONTRACT_VALIDATION.json: {exc}")
        else:
            missing_paths.append("contracts/CONTRACT_VALIDATION.json")

        passed = not missing_paths and not invalid_paths and bool(validation_report.get("passed", True))
        score = 100.0 if passed else 0.0
        message = "Contract artifacts validated"
        if missing_paths or invalid_paths:
            details = missing_paths + invalid_paths
            message = "Missing/invalid contract artifacts: " + "; ".join(details[:8])

        return ValidationResult(
            passed=passed,
            gate_name="Generation Contract",
            score=score,
            threshold=100.0,
            message=message,
            blocking=True,
        )

    def validate_domain_feature_manifest(
        self,
        project_root: Path,
        feature_matrix: Optional[Dict[str, Any]] = None,
    ) -> ValidationResult:
        """Fail when a required domain lacks manifest data or implementation evidence."""
        feature_manifest, generation_contract = self._load_generation_manifests(project_root, feature_matrix)
        if not feature_manifest:
            return ValidationResult(
                passed=False,
                gate_name="Domain Feature Manifest",
                score=0.0,
                threshold=100.0,
                message="DOMAIN_FEATURE_MANIFEST.json not found",
                blocking=True,
            )

        file_index = self._build_project_file_index(project_root)
        searchable_paths = f"{file_index['backend_paths']}\n{file_index['frontend_paths']}"
        domain_failures: List[str] = []

        for domain_key in feature_manifest.get("required_domains", []):
            domain = feature_manifest.get("domains", {}).get(domain_key, {})
            required_sections = [
                "required_endpoints",
                "required_entities",
                "required_ui_routes",
                "required_tests",
                "required_integrations",
            ]
            missing_sections = [section for section in required_sections if section not in domain]
            if missing_sections:
                domain_failures.append(f"{domain_key} missing manifest sections: {', '.join(missing_sections)}")
                continue

            backend_patterns = domain.get("required_file_patterns", {}).get("backend", [])
            frontend_patterns = domain.get("required_file_patterns", {}).get("frontend", [])
            missing_patterns = [
                pattern for pattern in backend_patterns + frontend_patterns
                if pattern.lower() not in searchable_paths.lower()
            ]
            if missing_patterns:
                domain_failures.append(
                    f"{domain_key} missing implementation files: {', '.join(missing_patterns[:4])}"
                )

            missing_tests = [
                test_name for test_name in domain.get("required_tests", [])
                if not self._has_indicator_match(searchable_paths, self._expand_test_indicators(test_name))
            ]
            if missing_tests:
                domain_failures.append(f"{domain_key} missing tests: {', '.join(missing_tests[:3])}")

        passed = not domain_failures
        score = 100.0 if passed else max(
            0.0,
            100.0 - (len(domain_failures) * 10.0),
        )
        message = "Domain feature manifest satisfied"
        if domain_failures:
            message = "; ".join(domain_failures[:8])

        return ValidationResult(
            passed=passed,
            gate_name="Domain Feature Manifest",
            score=score,
            threshold=100.0,
            message=message,
            blocking=True,
        )

    def validate_required_subsystem_evidence(
        self,
        project_root: Path,
        feature_matrix: Optional[Dict[str, Any]] = None,
    ) -> ValidationResult:
        """Fail when explicitly requested subsystems lack files, config, or tests."""
        feature_manifest, generation_contract = self._load_generation_manifests(project_root, feature_matrix)
        adapter_plan = (generation_contract or {}).get("adapter_plan", {}).get("adapters", {})

        if not feature_manifest and not adapter_plan:
            return ValidationResult(
                passed=True,
                gate_name="Subsystem Evidence",
                score=100.0,
                threshold=100.0,
                message="No subsystem manifest available - skipping subsystem evidence gate",
                blocking=False,
            )

        file_index = self._build_project_file_index(project_root)
        searchable_paths = f"{file_index['backend_paths']}\n{file_index['frontend_paths']}".lower()
        failures: List[str] = []
        unsupported_subsystems = list(
            ((generation_contract or {}).get("adapter_plan", {}) or {}).get("unsupported_subsystems", [])
        )

        if unsupported_subsystems:
            failures.append(
                "unsupported requested subsystems: " + ", ".join(sorted(str(item) for item in unsupported_subsystems))
            )

        for subsystem_key in sorted(adapter_plan):
            adapter = ADAPTER_PACKS.get(subsystem_key, {})
            missing_files = [
                file_path
                for file_path in adapter.get("required_files", [])
                if file_path.lower() not in searchable_paths
            ]
            missing_config = [
                file_path
                for file_path in adapter.get("required_config", [])
                if file_path.lower() not in searchable_paths
            ]
            missing_tests = [
                test_name
                for test_name in adapter.get("required_tests", [])
                if not self._has_indicator_match(searchable_paths, self._expand_test_indicators(test_name))
            ]
            if missing_files or missing_config or missing_tests:
                details = []
                if missing_files:
                    details.append(f"files={', '.join(missing_files[:3])}")
                if missing_config:
                    details.append(f"config={', '.join(missing_config[:2])}")
                if missing_tests:
                    details.append(f"tests={', '.join(missing_tests[:2])}")
                failures.append(f"{subsystem_key}: " + " | ".join(details))

        passed = not failures
        return ValidationResult(
            passed=passed,
            gate_name="Subsystem Evidence",
            score=100.0 if passed else 0.0,
            threshold=100.0,
            message="All requested subsystems have evidence" if passed else "; ".join(failures[:8]),
            blocking=True,
        )

    def validate_rbac_gate(self, project_root: Path, required: bool = True) -> ValidationResult:
        return self._execute_named_gate("rbac_gate", project_root, required=required)

    def validate_oauth_gate(self, project_root: Path, required: bool = True) -> ValidationResult:
        return self._execute_named_gate("oauth_gate", project_root, required=required)

    def validate_chat_gate(self, project_root: Path, required: bool = True) -> ValidationResult:
        return self._execute_named_gate("chat_gate", project_root, required=required)

    def validate_notification_delivery_gate(self, project_root: Path, required: bool = True) -> ValidationResult:
        return self._execute_named_gate("notification_delivery_gate", project_root, required=required)

    def validate_billing_gate(self, project_root: Path, required: bool = True) -> ValidationResult:
        return self._execute_named_gate("billing_gate", project_root, required=required)

    def validate_analytics_export_gate(self, project_root: Path, required: bool = True) -> ValidationResult:
        return self._execute_named_gate("analytics_export_gate", project_root, required=required)

    def validate_attachment_storage_gate(self, project_root: Path, required: bool = True) -> ValidationResult:
        return self._execute_named_gate("attachment_storage_gate", project_root, required=required)

    def validate_executable_domain_gates(
        self,
        project_root: Path,
        feature_matrix: Optional[Dict[str, Any]] = None,
    ) -> List[ValidationResult]:
        """Run all required executable gates defined by the generation contract."""
        _, generation_contract = self._load_generation_manifests(project_root, feature_matrix)
        required_gates = set((generation_contract or {}).get("required_gates", []))
        if not required_gates:
            return [
                ValidationResult(
                    passed=True,
                    gate_name="Executable Domain Gates",
                    score=100.0,
                    threshold=100.0,
                    message="No executable gates required by generation contract",
                    blocking=False,
                )
            ]

        results: List[ValidationResult] = []
        for gate_key in sorted(required_gates):
            if gate_key == "rbac_gate":
                results.append(self.validate_rbac_gate(project_root))
            elif gate_key == "oauth_gate":
                results.append(self.validate_oauth_gate(project_root))
            elif gate_key == "chat_gate":
                results.append(self.validate_chat_gate(project_root))
            elif gate_key == "notification_delivery_gate":
                results.append(self.validate_notification_delivery_gate(project_root))
            elif gate_key == "billing_gate":
                results.append(self.validate_billing_gate(project_root))
            elif gate_key == "analytics_export_gate":
                results.append(self.validate_analytics_export_gate(project_root))
            elif gate_key == "attachment_storage_gate":
                results.append(self.validate_attachment_storage_gate(project_root))
        return results

    def validate_supported_stack_resolution(self, project_root: Path) -> ValidationResult:
        """Fail if the prompt resolved to unsupported stack requests."""
        profile_artifact = self._read_json_artifact(project_root, "planning/PROJECT_PROFILE.json")
        if not profile_artifact:
            return ValidationResult(
                passed=True,
                gate_name="Supported Stack Resolution",
                score=100.0,
                threshold=100.0,
                message="No project profile artifact available - skipping supported stack gate",
                blocking=False,
            )

        unsupported_requests = profile_artifact.get("unsupported_requests", [])
        profile = profile_artifact.get("project_profile")
        profile_name = PROFILE_STACK_CATALOG.get(profile, {}).get("name", profile)
        passed = len(unsupported_requests) == 0
        return ValidationResult(
            passed=passed,
            gate_name="Supported Stack Resolution",
            score=100.0 if passed else 0.0,
            threshold=100.0,
            message=(
                f"Profile '{profile_name}' resolved within supported stack catalog"
                if passed
                else "; ".join(unsupported_requests)
            ),
            blocking=True,
        )

    def validate_openapi_controller_alignment(self, project_root: Path) -> ValidationResult:
        openapi = self._read_json_artifact(project_root, "contracts/OPENAPI.json")
        if not openapi:
            return ValidationResult(True, "OpenAPI Controller Alignment", 100.0, 100.0, "No OpenAPI artifact available", False)
        paths = list((openapi.get("paths") or {}).keys())
        controller_text = self._read_matching_files(project_root, ["*controller*.ts"])
        missing = [
            path for path in paths
            if path.strip("/").split("/")[0] and path.strip("/").split("/")[0].lower() not in controller_text.lower()
        ]
        passed = len(missing) == 0
        return ValidationResult(
            passed=passed,
            gate_name="OpenAPI Controller Alignment",
            score=100.0 if passed else 0.0,
            threshold=100.0,
            message="All OpenAPI path segments appear in controllers" if passed else "; ".join(missing[:8]),
            blocking=True,
        )

    def validate_graphql_resolver_alignment(self, project_root: Path) -> ValidationResult:
        schema_path = self._artifact_path(project_root, "contracts/GRAPHQL_SCHEMA.graphql")
        if not schema_path.exists():
            return ValidationResult(True, "GraphQL Resolver Alignment", 100.0, 100.0, "No GraphQL schema artifact available", False)
        schema_text = schema_path.read_text(encoding="utf-8")
        resolver_text = self._read_matching_files(project_root, ["*resolver*.ts", "*graphql*.ts"])
        query_names = re.findall(r'^\s+([A-Za-z0-9_]+):', schema_text, re.MULTILINE)
        missing = [query_name for query_name in query_names[:20] if query_name and query_name not in resolver_text]
        passed = len(missing) == 0
        return ValidationResult(
            passed=passed,
            gate_name="GraphQL Resolver Alignment",
            score=100.0 if passed else 0.0,
            threshold=100.0,
            message="GraphQL schema symbols appear in resolver files" if passed else "; ".join(missing[:8]),
            blocking=True,
        )

    def validate_permission_matrix_guard_alignment(self, project_root: Path) -> ValidationResult:
        permission_matrix = self._read_json_artifact(project_root, "contracts/PERMISSION_MATRIX.json")
        if not permission_matrix:
            return ValidationResult(True, "Permission Matrix Guard Alignment", 100.0, 100.0, "No permission matrix artifact available", False)
        guard_text = self._read_matching_files(project_root, ["*guard*.ts", "*decorator*.ts"])
        rows = permission_matrix.get("rows", [])
        missing_roles = [
            row.get("role") for row in rows[:30]
            if row.get("role") and row.get("role") not in guard_text
        ]
        passed = len(missing_roles) == 0
        return ValidationResult(
            passed=passed,
            gate_name="Permission Matrix Guard Alignment",
            score=100.0 if passed else 0.0,
            threshold=100.0,
            message="Permission roles appear in guard/decorator code" if passed else "; ".join(missing_roles[:8]),
            blocking=True,
        )

    def validate_entity_relationship_alignment(self, project_root: Path) -> ValidationResult:
        relationships = self._read_json_artifact(project_root, "contracts/ENTITY_RELATIONSHIPS.json")
        if not relationships:
            return ValidationResult(True, "Entity Relationship Alignment", 100.0, 100.0, "No entity relationship artifact available", False)
        entity_text = self._read_matching_files(project_root, ["*entity*.ts", "*model*.ts"])
        entities = [entry.get("entity") for entry in relationships.get("entities", [])]
        missing_entities = [entity for entity in entities if entity and entity not in entity_text]
        passed = len(missing_entities) == 0
        return ValidationResult(
            passed=passed,
            gate_name="Entity Relationship Alignment",
            score=100.0 if passed else 0.0,
            threshold=100.0,
            message="All manifest entities appear in code" if passed else "; ".join(missing_entities[:8]),
            blocking=True,
        )

    def validate_event_catalog_alignment(self, project_root: Path) -> ValidationResult:
        event_catalog = self._read_json_artifact(project_root, "contracts/EVENT_CATALOG.json")
        if not event_catalog:
            return ValidationResult(True, "Event Catalog Alignment", 100.0, 100.0, "No event catalog artifact available", False)
        event_text = self._read_matching_files(project_root, ["*service*.ts", "*gateway*.ts", "*event*.ts"])
        events = [entry.get("event") for entry in event_catalog.get("events", [])]
        missing_events = [
            event for event in events[:30]
            if event and event.split(".")[-1] not in event_text and event not in event_text
        ]
        passed = len(missing_events) == 0
        return ValidationResult(
            passed=passed,
            gate_name="Event Catalog Alignment",
            score=100.0 if passed else 0.0,
            threshold=100.0,
            message="All catalog events appear in code" if passed else "; ".join(missing_events[:8]),
            blocking=True,
        )

    def validate_app_spec_artifacts(self, project_root: Path) -> ValidationResult:
        """Fail when the AppSpec compiler artifacts are missing or invalid."""
        app_spec = self._read_json_artifact(project_root, "planning/APPSPEC.json")
        validation_report = self._read_json_artifact(project_root, "planning/APPSPEC_VALIDATION.json")
        if not app_spec or not validation_report:
            return ValidationResult(
                passed=False,
                gate_name="AppSpec Artifacts",
                score=0.0,
                threshold=100.0,
                message="Missing APPSPEC.json or APPSPEC_VALIDATION.json",
                blocking=True,
            )
        passed = bool(validation_report.get("passed"))
        return ValidationResult(
            passed=passed,
            gate_name="AppSpec Artifacts",
            score=100.0 if passed else 0.0,
            threshold=100.0,
            message="AppSpec artifacts validated" if passed else "; ".join(validation_report.get("errors", [])[:8]),
            blocking=True,
        )

    def validate_module_pack_compatibility(self, project_root: Path) -> ValidationResult:
        """Fail when certified module packs do not resolve cleanly."""
        module_pack_plan = self._read_json_artifact(project_root, "planning/MODULE_PACK_PLAN.json")
        compatibility_solution = self._read_json_artifact(project_root, "planning/COMPATIBILITY_SOLUTION.json")
        if not module_pack_plan or not compatibility_solution:
            return ValidationResult(
                passed=False,
                gate_name="Module Pack Compatibility",
                score=0.0,
                threshold=100.0,
                message="Missing module pack or compatibility artifacts",
                blocking=True,
            )
        passed = bool(compatibility_solution.get("passed"))
        return ValidationResult(
            passed=passed,
            gate_name="Module Pack Compatibility",
            score=100.0 if passed else 0.0,
            threshold=100.0,
            message="Certified module packs resolved successfully" if passed else "; ".join(compatibility_solution.get("errors", [])[:8]),
            blocking=True,
        )

    def validate_compiler_certification(self, project_root: Path) -> ValidationResult:
        """Fail when compiler planning or certification policy checks are invalid."""
        compiler_plan = self._read_json_artifact(project_root, "planning/COMPILER_PLAN.json")
        certification_pipeline = self._read_json_artifact(project_root, "planning/CERTIFICATION_PIPELINE.json")
        if not compiler_plan or not certification_pipeline:
            return ValidationResult(
                passed=False,
                gate_name="Compiler Certification",
                score=0.0,
                threshold=100.0,
                message="Missing compiler or certification artifacts",
                blocking=True,
            )
        policy_report = certification_pipeline.get("policy_report", {})
        passed = bool(compiler_plan.get("passed")) and bool(policy_report.get("passed"))
        errors = list(policy_report.get("errors", []))
        return ValidationResult(
            passed=passed,
            gate_name="Compiler Certification",
            score=100.0 if passed else 0.0,
            threshold=100.0,
            message="Compiler certification policy checks passed" if passed else "; ".join(errors[:8]) or "compiler policy checks failed",
            blocking=True,
        )

    def validate_certification_runtime(self, project_root: Path) -> ValidationResult:
        """Fail when executed certification runtime stages report blocking failures."""
        runtime_report = self._read_json_artifact(project_root, "testing/CERTIFICATION_RUNTIME.json")
        if not runtime_report:
            return ValidationResult(
                passed=True,
                gate_name="Certification Runtime",
                score=100.0,
                threshold=100.0,
                message="No certification runtime report available",
                blocking=False,
            )
        blocking_failures = runtime_report.get("blocking_failures", [])
        passed = len(blocking_failures) == 0
        return ValidationResult(
            passed=passed,
            gate_name="Certification Runtime",
            score=100.0 if passed else 0.0,
            threshold=100.0,
            message="Certification runtime passed or skipped" if passed else "; ".join(failure.get("name", "") for failure in blocking_failures[:8]),
            blocking=True,
        )

    def validate_template_scope_alignment(self, project_root: Path) -> ValidationResult:
        """Fail when mandatory template surfaces remain unchanged from starter scaffolding."""
        scope_policy = self._read_json_artifact(project_root, "planning/TEMPLATE_SCOPE_POLICY.json")
        if not scope_policy:
            return ValidationResult(
                passed=True,
                gate_name="Template Scope Alignment",
                score=100.0,
                threshold=100.0,
                message="No template scope policy available",
                blocking=False,
            )

        unchanged_paths: List[str] = []
        missing_records: List[str] = []
        for report in scope_policy.get("reports", []):
            target_dir = Path(report.get("target_dir", ""))
            if not target_dir.exists():
                continue

            record_path = target_dir / ".mummy_template.json"
            if not record_path.exists():
                missing_records.append(str(target_dir))
                continue

            try:
                record = json.loads(record_path.read_text(encoding="utf-8"))
            except Exception:
                missing_records.append(str(target_dir))
                continue

            file_hashes = self._normalize_file_hashes(target_dir, record.get("file_hashes", {}))
            policy = report.get("policy", {})
            template_name = report.get("template_name", "template")
            for item in policy.get("must_transform", []):
                rel_path = item.get("path")
                if not rel_path:
                    continue
                current_path = target_dir / rel_path
                if not current_path.exists() or not current_path.is_file():
                    continue
                template_hash = file_hashes.get(rel_path)
                if not template_hash:
                    continue
                if self._calculate_file_checksum(current_path) == template_hash:
                    unchanged_paths.append(f"{template_name}:{rel_path}")

        if missing_records:
            return ValidationResult(
                passed=False,
                gate_name="Template Scope Alignment",
                score=0.0,
                threshold=100.0,
                message="Missing template record for " + "; ".join(missing_records[:5]),
                blocking=True,
            )

        passed = len(unchanged_paths) == 0
        return ValidationResult(
            passed=passed,
            gate_name="Template Scope Alignment",
            score=100.0 if passed else 0.0,
            threshold=100.0,
            message=(
                "Critical template surfaces were transformed"
                if passed
                else "Unchanged starter surfaces: " + "; ".join(unchanged_paths[:8])
            ),
            blocking=True,
        )

    def _build_project_file_index(self, project_root: Path) -> Dict[str, str]:
        """Build a searchable string index of backend and frontend file paths."""
        backend_paths: List[str] = []
        frontend_paths: List[str] = []
        skip_parts = {"node_modules", ".git", ".artifacts", "dist", "build", "__pycache__"}

        for file_path in project_root.rglob("*"):
            if not file_path.is_file():
                continue
            if any(part in skip_parts for part in file_path.parts):
                continue

            rel_path = str(file_path.relative_to(project_root)).replace("\\", "/").lower()
            if rel_path.startswith("backend/"):
                backend_paths.append(rel_path)
            elif rel_path.startswith("frontend/"):
                frontend_paths.append(rel_path)
            else:
                backend_paths.append(rel_path)
                frontend_paths.append(rel_path)

        return {
            "backend_paths": "\n".join(backend_paths),
            "frontend_paths": "\n".join(frontend_paths),
        }

    def _artifact_path(self, project_root: Path, artifact_rel_path: str) -> Path:
        return project_root / ".artifacts" / artifact_rel_path

    def _calculate_file_checksum(self, file_path: Path) -> str:
        hasher = hashlib.sha256()
        with open(file_path, "rb") as handle:
            while True:
                chunk = handle.read(8192)
                if not chunk:
                    break
                hasher.update(chunk)
        return hasher.hexdigest()

    def _normalize_file_hashes(self, target_dir: Path, file_hashes: Dict[str, str]) -> Dict[str, str]:
        normalized: Dict[str, str] = {}
        for raw_path, checksum in (file_hashes or {}).items():
            path_obj = Path(raw_path)
            if path_obj.is_absolute():
                try:
                    normalized_path = str(path_obj.relative_to(target_dir)).replace("\\", "/")
                except ValueError:
                    normalized_path = str(path_obj).replace("\\", "/")
            else:
                normalized_path = str(path_obj).replace("\\", "/")
            normalized[normalized_path] = checksum
        return normalized

    def _read_matching_files(self, project_root: Path, patterns: List[str]) -> str:
        chunks: List[str] = []
        for pattern in patterns:
            for file_path in project_root.rglob(pattern):
                if not file_path.is_file():
                    continue
                if any(part in {"node_modules", ".git", ".artifacts", "dist", "build", "__pycache__"} for part in file_path.parts):
                    continue
                try:
                    chunks.append(file_path.read_text(encoding="utf-8", errors="ignore")[:4000])
                except Exception:
                    continue
        return "\n".join(chunks)

    def _load_generation_manifests(
        self,
        project_root: Path,
        feature_matrix: Optional[Dict[str, Any]] = None,
    ) -> tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        feature_manifest = None
        generation_contract = None

        if feature_matrix:
            feature_manifest = feature_matrix.get("feature_manifest")
            generation_contract = feature_matrix.get("generation_contract")

        if not feature_manifest:
            feature_manifest = self._read_json_artifact(project_root, "planning/DOMAIN_FEATURE_MANIFEST.json")
        if not generation_contract:
            generation_contract = self._read_json_artifact(project_root, "planning/GENERATION_CONTRACT.json")

        return feature_manifest, generation_contract

    def _read_json_artifact(self, project_root: Path, artifact_rel_path: str) -> Optional[Dict[str, Any]]:
        artifact_path = self._artifact_path(project_root, artifact_rel_path)
        if not artifact_path.exists():
            return None
        try:
            return json.loads(artifact_path.read_text(encoding="utf-8"))
        except Exception:
            return None

    def _expand_test_indicators(self, test_name: str) -> List[str]:
        lowered = str(test_name).lower()
        normalized = lowered.replace("/", " ").replace("-", " ")
        indicators = [lowered, normalized, normalized.replace(" ", "_")]
        if lowered.endswith("tests"):
            indicators.append(lowered[:-1])
        if "gate" in lowered:
            indicators.append(lowered.replace(" gate", ""))
        return indicators

    def _load_gate_command_overrides(self, project_root: Path) -> Dict[str, Any]:
        for rel_path in [
            "testing/DOMAIN_GATE_COMMANDS.json",
            "testing/domain_gate_commands.json",
        ]:
            override = self._read_json_artifact(project_root, rel_path)
            if override:
                return override
        return {}

    def _resolve_command_cwd(self, project_root: Path, cwd_value: Any) -> str:
        if not cwd_value:
            return str(project_root)
        cwd_path = Path(str(cwd_value))
        if cwd_path.is_absolute():
            return str(cwd_path)
        return str(project_root / cwd_path)

    def _infer_gate_command(self, gate_key: str, project_root: Path) -> Optional[Dict[str, Any]]:
        overrides = self._load_gate_command_overrides(project_root)
        if gate_key in overrides:
            gate_override = overrides[gate_key]
            return {
                "command": gate_override.get("command"),
                "cwd": self._resolve_command_cwd(project_root, gate_override.get("cwd")),
            }

        gate_spec = EXECUTABLE_GATES.get(gate_key, {})
        package_json_paths = [
            project_root / "package.json",
            project_root / "backend" / "package.json",
            project_root / "frontend" / "package.json",
        ]
        for package_json_path in package_json_paths:
            if not package_json_path.exists():
                continue
            try:
                package_data = json.loads(package_json_path.read_text(encoding="utf-8"))
            except Exception:
                continue
            scripts = package_data.get("scripts", {})
            for script_name in gate_spec.get("script_aliases", []):
                if script_name in scripts:
                    return {
                        "command": ["npm", "run", script_name],
                        "cwd": str(package_json_path.parent),
                    }
        return None

    def _execute_named_gate(self, gate_key: str, project_root: Path, required: bool = True) -> ValidationResult:
        gate_spec = EXECUTABLE_GATES.get(gate_key, {})
        command_spec = self._infer_gate_command(gate_key, project_root)
        gate_name = gate_spec.get("name", gate_key)

        if not command_spec:
            return ValidationResult(
                passed=not required,
                gate_name=gate_name,
                score=100.0 if not required else 0.0,
                threshold=100.0,
                message="No executable command configured for required gate",
                blocking=required,
            )

        command = command_spec.get("command")
        cwd = self._resolve_command_cwd(project_root, command_spec.get("cwd"))
        try:
            completed = subprocess.run(
                command,
                cwd=cwd,
                capture_output=True,
                text=True,
                shell=isinstance(command, str),
                timeout=120,
                check=False,
            )
        except Exception as exc:
            return ValidationResult(
                passed=False,
                gate_name=gate_name,
                score=0.0,
                threshold=100.0,
                message=f"Gate execution error: {exc}",
                blocking=True,
            )

        stdout = (completed.stdout or "").strip()
        stderr = (completed.stderr or "").strip()
        passed = completed.returncode == 0
        message = f"command exited {completed.returncode}"
        if stdout:
            message += f" | stdout: {stdout[:120]}"
        if stderr:
            message += f" | stderr: {stderr[:120]}"

        return ValidationResult(
            passed=passed,
            gate_name=gate_name,
            score=100.0 if passed else 0.0,
            threshold=100.0,
            message=message,
            blocking=True,
        )

    def _read_artifact_text(self, project_root: Path) -> str:
        """Read small planning/coding artifacts to enrich feature coverage detection."""
        artifact_root = project_root / ".artifacts"
        if not artifact_root.exists():
            return ""

        snippets: List[str] = []
        for artifact_file in artifact_root.rglob("*"):
            if not artifact_file.is_file():
                continue
            if artifact_file.suffix.lower() not in {".json", ".md", ".txt"}:
                continue
            try:
                content = artifact_file.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            snippets.append(content[:4000].lower())

        return "\n".join(snippets)

    def _has_indicator_match(self, search_space: str, indicators: List[str]) -> bool:
        """Return True when enough indicator fragments appear in the search space."""
        lowered = search_space.lower()
        hits = sum(1 for indicator in indicators if indicator.lower() in lowered)
        return hits >= max(1, min(2, len(indicators)))
    
    def validate_all_comprehensive(
        self,
        confidence_report: Dict[str, Any],
        production_report: Dict[str, Any],
        project_root: Path,
        tech_stack: Dict[str, Any] = None,
        feature_matrix: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Run all validation gates including comprehensive backend/frontend checks.
        
        Args:
            confidence_report: Confidence report dict
            production_report: Production report dict
            project_root: Project root directory
            tech_stack: Tech stack configuration
            
        Returns:
            Dict with validation results
        """
        results = [
            self.validate_confidence_score(confidence_report),
            self.validate_architecture_compliance(confidence_report),
            self.validate_code_quality(confidence_report),
            self.validate_production_readiness(production_report),
            self.validate_required_files(project_root),
            self.validate_supported_stack_resolution(project_root),
            # NEW COMPREHENSIVE CHECKS:
            self.validate_backend_completeness(project_root, tech_stack),
            self.validate_circular_imports(project_root),
            self.validate_module_registration(project_root, tech_stack),
            self.validate_frontend_components(project_root, tech_stack),
            self.validate_service_controller_match(project_root),
            self.validate_execution_slice_planning(feature_matrix, tech_stack),
            self.validate_enterprise_feature_coverage(project_root, feature_matrix, tech_stack),
            self.validate_enterprise_capability_coverage(project_root, feature_matrix),
            self.validate_generation_contract_artifacts(project_root, feature_matrix),
            self.validate_domain_feature_manifest(project_root, feature_matrix),
            self.validate_required_subsystem_evidence(project_root, feature_matrix),
            self.validate_template_scope_alignment(project_root),
            self.validate_app_spec_artifacts(project_root),
            self.validate_module_pack_compatibility(project_root),
            self.validate_compiler_certification(project_root),
            self.validate_certification_runtime(project_root),
            self.validate_openapi_controller_alignment(project_root),
            self.validate_graphql_resolver_alignment(project_root),
            self.validate_permission_matrix_guard_alignment(project_root),
            self.validate_entity_relationship_alignment(project_root),
            self.validate_event_catalog_alignment(project_root),
        ]
        results.extend(self.validate_executable_domain_gates(project_root, feature_matrix))
        
        blocking_failures = [r for r in results if not r.passed and r.blocking]
        non_blocking_failures = [r for r in results if not r.passed and not r.blocking]
        
        all_passed = len(blocking_failures) == 0
        
        return {
            "passed": all_passed,
            "results": [
                {
                    "gate_name": r.gate_name,
                    "passed": r.passed,
                    "score": r.score,
                    "threshold": r.threshold,
                    "message": r.message,
                    "blocking": r.blocking
                }
                for r in results
            ],
            "blocking_failures": len(blocking_failures),
            "non_blocking_failures": len(non_blocking_failures),
            "total_gates": len(results)
        }
    
    def get_failure_summary(self, validation_results: Dict[str, Any]) -> str:
        """
        Get human-readable failure summary
        
        Args:
            validation_results: Results from validate_all()
            
        Returns:
            Formatted failure summary
        """
        if validation_results["passed"]:
            return "✅ All validation gates passed!"
        
        summary = []
        summary.append(f"❌ Validation failed: {validation_results['blocking_failures']} blocking issues")
        summary.append("")
        
        for result in validation_results["results"]:
            if not result["passed"] and result["blocking"]:
                summary.append(f"  ❌ {result['gate_name']}: {result['message']}")
        
        if validation_results["non_blocking_failures"] > 0:
            summary.append("")
            summary.append(f"⚠️  {validation_results['non_blocking_failures']} non-blocking issues:")
            for result in validation_results["results"]:
                if not result["passed"] and not result["blocking"]:
                    summary.append(f"  ⚠️  {result['gate_name']}: {result['message']}")
        
        return "\n".join(summary)
