"""
Validation Gates System
Enforces quality thresholds before allowing workflow completion
"""

from typing import Dict, Any, List
from dataclasses import dataclass
from pathlib import Path
import re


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
    
    def validate_all_comprehensive(
        self,
        confidence_report: Dict[str, Any],
        production_report: Dict[str, Any],
        project_root: Path,
        tech_stack: Dict[str, Any] = None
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
            # NEW COMPREHENSIVE CHECKS:
            self.validate_backend_completeness(project_root, tech_stack),
            self.validate_circular_imports(project_root),
            self.validate_module_registration(project_root, tech_stack),
            self.validate_frontend_components(project_root, tech_stack),
            self.validate_service_controller_match(project_root),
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
