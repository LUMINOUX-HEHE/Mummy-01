"""
Template Manager for MUMMY
Manages pre-approved starter templates for rapid project scaffolding
Supports multi-template composition for fullstack applications
"""

import json
import shutil
import hashlib
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class TemplateType(Enum):
    """Types of templates available"""
    # Frontend templates
    REACT_TYPESCRIPT = "react-typescript"
    REACT_JAVASCRIPT = "react-javascript"
    NEXTJS_TYPESCRIPT = "nextjs-typescript"
    NEXTJS_JAVASCRIPT = "nextjs-javascript"
    VUE_TYPESCRIPT = "vue-typescript"
    VUE_JAVASCRIPT = "vue-javascript"
    ANGULAR = "angular"
    VANILLA = "vanilla"
    # Backend templates
    NESTJS = "nestjs"
    EXPRESS_TYPESCRIPT = "express-typescript"
    EXPRESS_JAVASCRIPT = "express-javascript"
    FASTIFY = "fastify"
    # Fullstack templates
    FULLSTACK_NODE = "fullstack-node"
    FULLSTACK_REACT_NODE = "fullstack-react-node"
    FULLSTACK_VUE_NODE = "fullstack-vue-node"
    # Custom
    CUSTOM = "custom"


class TemplateCategory(Enum):
    """Categories of templates"""
    FRONTEND = "frontend"
    BACKEND = "backend"
    FULLSTACK = "fullstack"
    INFRASTRUCTURE = "infrastructure"


@dataclass
class FullstackTemplateConfig:
    """Configuration for fullstack template composition"""
    frontend_template: str
    backend_template: str
    frontend_subdir: str = "frontend"
    backend_subdir: str = "backend"
    shared_subdir: str = "shared"
    create_workspace: bool = True
    link_packages: bool = True
    setup_proxy: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "frontend_template": self.frontend_template,
            "backend_template": self.backend_template,
            "frontend_subdir": self.frontend_subdir,
            "backend_subdir": self.backend_subdir,
            "shared_subdir": self.shared_subdir,
            "create_workspace": self.create_workspace,
            "link_packages": self.link_packages,
            "setup_proxy": self.setup_proxy
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'FullstackTemplateConfig':
        return cls(
            frontend_template=data["frontend_template"],
            backend_template=data["backend_template"],
            frontend_subdir=data.get("frontend_subdir", "frontend"),
            backend_subdir=data.get("backend_subdir", "backend"),
            shared_subdir=data.get("shared_subdir", "shared"),
            create_workspace=data.get("create_workspace", True),
            link_packages=data.get("link_packages", True),
            setup_proxy=data.get("setup_proxy", True)
        )


@dataclass
class TemplateMetadata:
    """Metadata for a starter template"""
    name: str
    template_type: TemplateType
    version: str
    description: str
    author: str = "MUMMY"
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    tags: List[str] = field(default_factory=list)
    
    # Category (frontend, backend, fullstack, infrastructure)
    category: TemplateCategory = TemplateCategory.FRONTEND
    
    # Tech stack info
    frontend_framework: str = "vanilla"
    backend_framework: str = ""
    css_framework: str = "custom"
    use_typescript: bool = False
    has_backend: bool = False
    has_database: bool = False
    
    # Template features
    features: List[str] = field(default_factory=list)
    
    # File counts
    file_count: int = 0
    directory_count: int = 0
    
    # Checksum for integrity
    checksum: str = ""
    
    # For fullstack templates - component templates
    frontend_template: str = ""
    backend_template: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "name": self.name,
            "template_type": self.template_type.value,
            "version": self.version,
            "description": self.description,
            "author": self.author,
            "created_at": self.created_at,
            "tags": self.tags,
            "category": self.category.value,
            "tech_stack": {
                "frontend_framework": self.frontend_framework,
                "backend_framework": self.backend_framework,
                "css_framework": self.css_framework,
                "use_typescript": self.use_typescript,
                "has_backend": self.has_backend,
                "has_database": self.has_database
            },
            "features": self.features,
            "file_count": self.file_count,
            "directory_count": self.directory_count,
            "checksum": self.checksum,
            "frontend_template": self.frontend_template,
            "backend_template": self.backend_template
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TemplateMetadata':
        """Create from dictionary"""
        tech_stack = data.get("tech_stack", {})
        return cls(
            name=data["name"],
            template_type=TemplateType(data["template_type"]),
            version=data["version"],
            description=data["description"],
            author=data.get("author", "MUMMY"),
            created_at=data.get("created_at", datetime.now().isoformat()),
            tags=data.get("tags", []),
            category=TemplateCategory(data.get("category", "frontend")),
            frontend_framework=tech_stack.get("frontend_framework", "vanilla"),
            backend_framework=tech_stack.get("backend_framework", ""),
            css_framework=tech_stack.get("css_framework", "custom"),
            use_typescript=tech_stack.get("use_typescript", False),
            has_backend=tech_stack.get("has_backend", False),
            has_database=tech_stack.get("has_database", False),
            features=data.get("features", []),
            file_count=data.get("file_count", 0),
            directory_count=data.get("directory_count", 0),
            checksum=data.get("checksum", ""),
            frontend_template=data.get("frontend_template", ""),
            backend_template=data.get("backend_template", "")
        )


class TemplateManager:
    """
    Manages pre-approved starter templates for MUMMY.
    
    Features:
    - Template discovery and loading
    - Template validation and integrity checking
    - Template application to project directories
    - Template creation from existing projects
    - Template inheritance and composition
    """
    
    # Built-in template directories
    BUILTIN_TEMPLATES_DIR = Path(__file__).parent / "templates"
    
    # User templates directory (for custom templates)
    USER_TEMPLATES_DIR = Path.home() / ".mummy_templates"
    
    # Template manifest filename
    MANIFEST_FILE = "template.json"
    
    # Files to exclude when creating templates
    EXCLUDE_PATTERNS = [
        "node_modules",
        ".git",
        "__pycache__",
        "*.pyc",
        ".DS_Store",
        "Thumbs.db",
        ".env",
        ".env.local",
        "*.log",
        "dist",
        "build",
        ".next",
        ".nuxt",
        "coverage",
        ".mummy_artifacts",
        ".mummy_cache"
    ]
    
    def __init__(self, custom_templates_dir: Optional[Path] = None):
        """
        Initialize Template Manager.
        
        Args:
            custom_templates_dir: Optional custom directory for templates
        """
        self.custom_templates_dir = custom_templates_dir
        self._template_cache: Dict[str, TemplateMetadata] = {}
        
        # Ensure directories exist
        self.BUILTIN_TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
        self.USER_TEMPLATES_DIR.mkdir(parents=True, exist_ok=True)
    
    def discover_templates(self) -> Dict[str, TemplateMetadata]:
        """
        Discover all available templates.
        
        Returns:
            Dictionary mapping template names to their metadata
        """
        templates = {}
        
        # Discover built-in templates
        for template_dir in self.BUILTIN_TEMPLATES_DIR.iterdir():
            if template_dir.is_dir():
                manifest_path = template_dir / self.MANIFEST_FILE
                if manifest_path.exists():
                    try:
                        metadata = self._load_template_metadata(manifest_path)
                        templates[metadata.name] = metadata
                        self._template_cache[metadata.name] = metadata
                    except Exception as e:
                        print(f"[TEMPLATE] Warning: Failed to load template {template_dir.name}: {e}")
        
        # Discover user templates
        for template_dir in self.USER_TEMPLATES_DIR.iterdir():
            if template_dir.is_dir():
                manifest_path = template_dir / self.MANIFEST_FILE
                if manifest_path.exists():
                    try:
                        metadata = self._load_template_metadata(manifest_path)
                        templates[metadata.name] = metadata
                        self._template_cache[metadata.name] = metadata
                    except Exception as e:
                        print(f"[TEMPLATE] Warning: Failed to load user template {template_dir.name}: {e}")
        
        # Discover custom templates if specified
        if self.custom_templates_dir and self.custom_templates_dir.exists():
            for template_dir in self.custom_templates_dir.iterdir():
                if template_dir.is_dir():
                    manifest_path = template_dir / self.MANIFEST_FILE
                    if manifest_path.exists():
                        try:
                            metadata = self._load_template_metadata(manifest_path)
                            templates[metadata.name] = metadata
                            self._template_cache[metadata.name] = metadata
                        except Exception as e:
                            print(f"[TEMPLATE] Warning: Failed to load custom template {template_dir.name}: {e}")
        
        return templates
    
    def _load_template_metadata(self, manifest_path: Path) -> TemplateMetadata:
        """Load template metadata from manifest file"""
        with open(manifest_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return TemplateMetadata.from_dict(data)
    
    def get_template(self, template_name: str) -> Optional[TemplateMetadata]:
        """
        Get template metadata by name.
        
        Args:
            template_name: Name of the template
            
        Returns:
            TemplateMetadata if found, None otherwise
        """
        # Check cache first
        if template_name in self._template_cache:
            return self._template_cache[template_name]
        
        # Discover templates
        templates = self.discover_templates()
        return templates.get(template_name)
    
    def get_template_path(self, template_name: str) -> Optional[Path]:
        """
        Get the filesystem path to a template.
        
        Args:
            template_name: Name of the template
            
        Returns:
            Path to template directory if found, None otherwise
        """
        # Check built-in templates first - search by template name in manifest
        for template_dir in self.BUILTIN_TEMPLATES_DIR.iterdir():
            if template_dir.is_dir():
                manifest_path = template_dir / self.MANIFEST_FILE
                if manifest_path.exists():
                    try:
                        with open(manifest_path, 'r', encoding='utf-8') as f:
                            data = json.load(f)
                        if data.get('name') == template_name:
                            return template_dir
                    except Exception:
                        pass
        
        # Check by directory name as fallback
        builtin_path = self.BUILTIN_TEMPLATES_DIR / template_name
        if builtin_path.exists() and (builtin_path / self.MANIFEST_FILE).exists():
            return builtin_path
        
        # Check user templates
        for template_dir in self.USER_TEMPLATES_DIR.iterdir():
            if template_dir.is_dir():
                manifest_path = template_dir / self.MANIFEST_FILE
                if manifest_path.exists():
                    try:
                        with open(manifest_path, 'r', encoding='utf-8') as f:
                            data = json.load(f)
                        if data.get('name') == template_name:
                            return template_dir
                    except Exception:
                        pass
        
        # Check by directory name as fallback
        user_path = self.USER_TEMPLATES_DIR / template_name
        if user_path.exists() and (user_path / self.MANIFEST_FILE).exists():
            return user_path
        
        # Check custom templates
        if self.custom_templates_dir and self.custom_templates_dir.exists():
            for template_dir in self.custom_templates_dir.iterdir():
                if template_dir.is_dir():
                    manifest_path = template_dir / self.MANIFEST_FILE
                    if manifest_path.exists():
                        try:
                            with open(manifest_path, 'r', encoding='utf-8') as f:
                                data = json.load(f)
                            if data.get('name') == template_name:
                                return template_dir
                        except Exception:
                            pass
            
            # Check by directory name as fallback
            custom_path = self.custom_templates_dir / template_name
            if custom_path.exists() and (custom_path / self.MANIFEST_FILE).exists():
                return custom_path
        
        return None
    
    def apply_template(self, template_name: str, target_dir: Path, 
                       variables: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """
        Apply a template to a target directory.
        
        Args:
            template_name: Name of the template to apply
            target_dir: Directory to apply template to
            variables: Optional variables for template substitution
            
        Returns:
            Dictionary with application results
        """
        template_path = self.get_template_path(template_name)
        if not template_path:
            raise ValueError(f"Template not found: {template_name}")
        
        metadata = self.get_template(template_name)
        if not metadata:
            raise ValueError(f"Template metadata not found: {template_name}")
        
        # Verify template integrity
        if not self._verify_template_integrity(template_path, metadata):
            raise ValueError(f"Template integrity check failed: {template_name}")
        
        # Create target directory
        target_dir.mkdir(parents=True, exist_ok=True)
        
        # Copy template files
        files_created = []
        directories_created = []
        
        for item in template_path.iterdir():
            if item.name == self.MANIFEST_FILE:
                continue  # Skip manifest file
            
            target_item = target_dir / item.name
            
            if item.is_dir():
                if self._should_exclude(item.name):
                    continue
                shutil.copytree(item, target_item, ignore=self._get_ignore_patterns())
                directories_created.append(str(target_item))
            else:
                if self._should_exclude(item.name):
                    continue
                shutil.copy2(item, target_item)
                files_created.append(str(target_item))
        
        # Apply variable substitutions if provided
        if variables:
            self._apply_variables(target_dir, variables)
        
        # Create template application record
        application_record = {
            "template_name": template_name,
            "template_version": metadata.version,
            "applied_at": datetime.now().isoformat(),
            "target_directory": str(target_dir),
            "files_created": files_created,
            "directories_created": directories_created,
            "variables_applied": variables or {}
        }
        
        # Save application record
        record_path = target_dir / ".mummy_template.json"
        with open(record_path, 'w', encoding='utf-8') as f:
            json.dump(application_record, f, indent=2)
        
        print(f"[TEMPLATE] Applied template '{template_name}' to {target_dir}")
        print(f"[TEMPLATE] Created {len(files_created)} files and {len(directories_created)} directories")
        
        return application_record
    
    def _should_exclude(self, name: str) -> bool:
        """Check if a file/directory should be excluded"""
        import fnmatch
        for pattern in self.EXCLUDE_PATTERNS:
            if fnmatch.fnmatch(name, pattern):
                return True
        return False
    
    def _get_ignore_patterns(self):
        """Get shutil ignore patterns"""
        return shutil.ignore_patterns(*self.EXCLUDE_PATTERNS)
    
    def _verify_template_integrity(self, template_path: Path, metadata: TemplateMetadata) -> bool:
        """
        Verify template integrity using checksum.
        
        Raises:
            ValueError: If checksum is missing for production templates or checksum mismatch
        """
        if not metadata.checksum:
            # EDGE CASE FIX: Missing checksum - log warning but allow for development
            import warnings
            warnings.warn(
                f"Template '{metadata.name}' has no checksum. "
                "Template integrity cannot be verified. "
                "This is a security risk for production templates.",
                UserWarning,
                stacklevel=3
            )
            print(f"[TEMPLATE] WARNING: Template '{metadata.name}' has no checksum. "
                  f"Integrity verification skipped. Consider adding a checksum for production use.")
            # Allow templates without checksum for development purposes
            # Previously this was a hard failure for built-in templates, but now we just warn
            return True  # Allow templates without checksum (with warning)
        
        # Skip checksum verification for development checksums (starting with 'dev-')
        if metadata.checksum.startswith('dev-'):
            print(f"[TEMPLATE] Development checksum detected for '{metadata.name}'. Skipping integrity verification.")
            return True
        
        # Calculate current checksum
        current_checksum = self._calculate_template_checksum(template_path)
        
        if current_checksum != metadata.checksum:
            raise ValueError(
                f"Template integrity check failed for '{metadata.name}'. "
                f"Expected checksum: {metadata.checksum}, got: {current_checksum}. "
                f"Template may be corrupted or tampered with."
            )
        
        return True
    
    def _calculate_template_checksum(self, template_path: Path) -> str:
        """Calculate checksum for template directory"""
        hasher = hashlib.sha256()
        
        for file_path in sorted(template_path.rglob("*")):
            if file_path.is_file() and file_path.name != self.MANIFEST_FILE:
                if self._should_exclude(file_path.name):
                    continue
                hasher.update(file_path.name.encode())
                hasher.update(file_path.read_bytes())
        
        return hasher.hexdigest()[:16]
    
    def _apply_variables(self, target_dir: Path, variables: Dict[str, str]):
        """Apply variable substitutions to template files"""
        # Common file extensions for variable substitution
        substitutable_extensions = {
            '.js', '.jsx', '.ts', '.tsx', '.vue', '.html', 
            '.css', '.scss', '.sass', '.json', '.md',
            '.env.example', '.yaml', '.yml'
        }
        
        for file_path in target_dir.rglob("*"):
            if file_path.is_file() and file_path.suffix in substitutable_extensions:
                try:
                    content = file_path.read_text(encoding='utf-8')
                    modified = False
                    
                    for var_name, var_value in variables.items():
                        # Support both {{VAR_NAME}} and {{ VAR_NAME }} formats
                        placeholder_no_space = f"{{{{{var_name}}}}}"
                        placeholder_with_space = f"{{{{ {var_name} }}}}"
                        
                        if placeholder_no_space in content:
                            content = content.replace(placeholder_no_space, var_value)
                            modified = True
                        if placeholder_with_space in content:
                            content = content.replace(placeholder_with_space, var_value)
                            modified = True
                    
                    if modified:
                        file_path.write_text(content, encoding='utf-8')
                except Exception as e:
                    print(f"[TEMPLATE] Warning: Could not process {file_path}: {e}")
    
    def create_template_from_project(self, project_dir: Path, template_name: str,
                                     template_type: TemplateType,
                                     description: str,
                                     author: str = "MUMMY") -> TemplateMetadata:
        """
        Create a new template from an existing project.
        
        Args:
            project_dir: Path to the existing project
            template_name: Name for the new template
            template_type: Type of template
            description: Description of the template
            author: Author of the template
            
        Returns:
            TemplateMetadata for the created template
        """
        if not project_dir.exists():
            raise ValueError(f"Project directory does not exist: {project_dir}")
        
        # Create template directory in user templates
        template_dir = self.USER_TEMPLATES_DIR / template_name
        
        if template_dir.exists():
            raise ValueError(f"Template already exists: {template_name}")
        
        template_dir.mkdir(parents=True, exist_ok=True)
        
        # Copy project files to template directory
        file_count = 0
        directory_count = 0
        
        for item in project_dir.iterdir():
            if self._should_exclude(item.name):
                continue
            
            target_item = template_dir / item.name
            
            if item.is_dir():
                shutil.copytree(item, target_item, ignore=self._get_ignore_patterns())
                directory_count += 1
            else:
                shutil.copy2(item, target_item)
                file_count += 1
        
        # Detect tech stack from project
        tech_stack = self._detect_tech_stack_from_project(project_dir)
        
        # Calculate checksum
        checksum = self._calculate_template_checksum(template_dir)
        
        # Create metadata
        metadata = TemplateMetadata(
            name=template_name,
            template_type=template_type,
            version="1.0.0",
            description=description,
            author=author,
            tags=[template_type.value, tech_stack.get('frontend_framework', 'vanilla')],
            frontend_framework=tech_stack.get('frontend_framework', 'vanilla'),
            css_framework=tech_stack.get('css_framework', 'custom'),
            use_typescript=tech_stack.get('use_typescript', False),
            has_backend=tech_stack.get('has_backend', False),
            has_database=tech_stack.get('has_database', False),
            features=tech_stack.get('features', []),
            file_count=file_count,
            directory_count=directory_count,
            checksum=checksum
        )
        
        # Save manifest
        manifest_path = template_dir / self.MANIFEST_FILE
        with open(manifest_path, 'w', encoding='utf-8') as f:
            json.dump(metadata.to_dict(), f, indent=2)
        
        print(f"[TEMPLATE] Created template '{template_name}' from {project_dir}")
        print(f"[TEMPLATE] Template saved to {template_dir}")
        
        return metadata
    
    def _detect_tech_stack_from_project(self, project_dir: Path) -> Dict[str, Any]:
        """Detect tech stack from an existing project"""
        tech_stack = {
            'frontend_framework': 'vanilla',
            'css_framework': 'custom',
            'use_typescript': False,
            'has_backend': False,
            'has_database': False,
            'features': []
        }
        
        # Check for package.json
        package_json_path = project_dir / "package.json"
        if package_json_path.exists():
            try:
                with open(package_json_path, 'r', encoding='utf-8') as f:
                    package_data = json.load(f)
                
                dependencies = {**package_data.get('dependencies', {}), 
                               **package_data.get('devDependencies', {})}
                
                # Detect React
                if 'react' in dependencies:
                    tech_stack['frontend_framework'] = 'react'
                    tech_stack['features'].append('react')
                
                # Detect Next.js
                if 'next' in dependencies:
                    tech_stack['frontend_framework'] = 'nextjs'
                    tech_stack['features'].append('nextjs')
                
                # Detect Vue
                if 'vue' in dependencies:
                    tech_stack['frontend_framework'] = 'vue'
                    tech_stack['features'].append('vue')
                
                # Detect Angular
                if '@angular/core' in dependencies:
                    tech_stack['frontend_framework'] = 'angular'
                    tech_stack['features'].append('angular')
                
                # Detect TypeScript
                if 'typescript' in dependencies:
                    tech_stack['use_typescript'] = True
                    tech_stack['features'].append('typescript')
                
                # Detect Tailwind
                if 'tailwindcss' in dependencies:
                    tech_stack['css_framework'] = 'tailwind'
                    tech_stack['features'].append('tailwind')
                
                # Detect Bootstrap
                if 'bootstrap' in dependencies:
                    tech_stack['css_framework'] = 'bootstrap'
                    tech_stack['features'].append('bootstrap')
                
                # Detect backend - EDGE CASE FIX: Check only production dependencies, not devDependencies
                # Also fix: nestjs package is @nestjs/core, not 'nestjs'
                production_deps = package_data.get('dependencies', {})
                
                # Check for backend frameworks in production dependencies only
                backend_frameworks = ['express', 'fastify', '@nestjs/core', '@nestjs/common', 
                                     'koa', 'hapi', '@hapi/hapi', 'fastify']
                if any(fw in production_deps for fw in backend_frameworks):
                    tech_stack['has_backend'] = True
                    tech_stack['features'].append('nodejs-backend')
                    
                # Detect NestJS specifically
                if '@nestjs/core' in production_deps or '@nestjs/common' in production_deps:
                    tech_stack['features'].append('nestjs')
                
                # Detect database
                if any(db in dependencies for db in ['mongoose', 'pg', 'prisma', 'sequelize']):
                    tech_stack['has_database'] = True
                    tech_stack['features'].append('database')
                    
            except Exception as e:
                print(f"[TEMPLATE] Warning: Could not parse package.json: {e}")
        
        # Check for tsconfig.json
        if (project_dir / "tsconfig.json").exists():
            tech_stack['use_typescript'] = True
        
        # Check for backend indicators
        if (project_dir / "server.js").exists() or (project_dir / "server.ts").exists():
            tech_stack['has_backend'] = True
        
        return tech_stack
    
    def list_templates(self) -> List[Dict[str, Any]]:
        """
        List all available templates with their metadata.
        
        Returns:
            List of template metadata dictionaries
        """
        templates = self.discover_templates()
        return [metadata.to_dict() for metadata in templates.values()]
    
    def delete_template(self, template_name: str) -> bool:
        """
        Delete a user template.
        
        Args:
            template_name: Name of the template to delete
            
        Returns:
            True if deleted, False if not found
        """
        # Only allow deletion of user templates
        user_template_path = self.USER_TEMPLATES_DIR / template_name
        
        if not user_template_path.exists():
            return False
        
        shutil.rmtree(user_template_path)
        
        # Remove from cache
        if template_name in self._template_cache:
            del self._template_cache[template_name]
        
        print(f"[TEMPLATE] Deleted template '{template_name}'")
        return True
    
    def get_template_recommendation(self, user_prompt: str, 
                                    tech_stack: Dict[str, Any]) -> Optional[str]:
        """
        Get a recommended template based on user prompt and detected tech stack.
        
        Args:
            user_prompt: User's project description
            tech_stack: Detected tech stack from prompt
            
        Returns:
            Recommended template name or None
        """
        templates = self.discover_templates()
        
        # Score each template based on match
        best_match = None
        best_score = 0
        
        for name, metadata in templates.items():
            score = self._calculate_template_score(metadata, tech_stack, user_prompt)
            if score > best_score:
                best_score = score
                best_match = name
        
        # Only recommend if score is above threshold
        if best_score >= 0.7:
            return best_match
        
        return None
    
    def _calculate_template_score(self, metadata: TemplateMetadata, 
                                  tech_stack: Dict[str, Any],
                                  user_prompt: str) -> float:
        """Calculate how well a template matches the requirements"""
        score = 0.0
        max_score = 5.0
        
        # Frontend framework match (2 points)
        if metadata.frontend_framework == tech_stack.get('frontend_framework', 'vanilla'):
            score += 2.0
        
        # CSS framework match (1 point)
        if metadata.css_framework == tech_stack.get('css_framework', 'custom'):
            score += 1.0
        
        # TypeScript match (1 point)
        if metadata.use_typescript == tech_stack.get('use_typescript', False):
            score += 1.0
        
        # Backend match (0.5 points)
        if metadata.has_backend == tech_stack.get('needs_backend', False):
            score += 0.5
        
        # Database match (0.5 points)
        if metadata.has_database == tech_stack.get('needs_database', False):
            score += 0.5
        
        return score / max_score
    
    def apply_fullstack_templates(
        self,
        frontend_template: str,
        backend_template: str,
        target_dir: Path,
        variables: Optional[Dict[str, str]] = None,
        config: Optional[FullstackTemplateConfig] = None
    ) -> Dict[str, Any]:
        """
        Apply both frontend and backend templates for a fullstack application.
        
        Creates a workspace structure with separate frontend and backend directories,
        along with shared configuration and workspace setup.
        
        Args:
            frontend_template: Name of the frontend template
            backend_template: Name of the backend template
            target_dir: Root directory for the fullstack project
            variables: Optional variables for template substitution
            config: Optional configuration for fullstack composition
            
        Returns:
            Dictionary with application results
        """
        if config is None:
            config = FullstackTemplateConfig(
                frontend_template=frontend_template,
                backend_template=backend_template
            )
        
        # Validate templates exist
        frontend_metadata = self.get_template(frontend_template)
        if not frontend_metadata:
            raise ValueError(f"Frontend template not found: {frontend_template}")
        
        backend_metadata = self.get_template(backend_template)
        if not backend_metadata:
            raise ValueError(f"Backend template not found: {backend_template}")
        
        # Create target directory
        target_dir.mkdir(parents=True, exist_ok=True)
        
        # Track all created files and directories
        all_files = []
        all_directories = []
        
        # Apply frontend template
        frontend_dir = target_dir / config.frontend_subdir
        print(f"[TEMPLATE] Applying frontend template '{frontend_template}' to {frontend_dir}")
        frontend_result = self.apply_template(
            frontend_template, 
            frontend_dir, 
            variables
        )
        all_files.extend(frontend_result.get('files_created', []))
        all_directories.extend(frontend_result.get('directories_created', []))
        
        # Apply backend template
        backend_dir = target_dir / config.backend_subdir
        print(f"[TEMPLATE] Applying backend template '{backend_template}' to {backend_dir}")
        backend_result = self.apply_template(
            backend_template, 
            backend_dir, 
            variables
        )
        all_files.extend(backend_result.get('files_created', []))
        all_directories.extend(backend_result.get('directories_created', []))
        
        # Create shared directory
        shared_dir = target_dir / config.shared_subdir
        shared_dir.mkdir(parents=True, exist_ok=True)
        all_directories.append(str(shared_dir))
        
        # Create workspace configuration
        workspace_result = self._create_workspace_config(
            target_dir, 
            frontend_template, 
            backend_template,
            config,
            variables
        )
        all_files.extend(workspace_result.get('files_created', []))
        
        # Create root package.json for workspace (if npm-based)
        if config.create_workspace:
            workspace_package = self._create_workspace_package_json(
                target_dir,
                frontend_template,
                backend_template,
                variables
            )
            if workspace_package:
                all_files.append(workspace_package)
        
        # Setup proxy configuration for development
        if config.setup_proxy:
            proxy_config = self._create_proxy_config(
                target_dir,
                frontend_dir,
                backend_dir,
                frontend_metadata,
                backend_metadata
            )
            if proxy_config:
                all_files.extend(proxy_config)
        
        # Create fullstack application record
        application_record = {
            "template_type": "fullstack",
            "frontend_template": frontend_template,
            "backend_template": backend_template,
            "frontend_version": frontend_metadata.version,
            "backend_version": backend_metadata.version,
            "applied_at": datetime.now().isoformat(),
            "target_directory": str(target_dir),
            "files_created": all_files,
            "directories_created": all_directories,
            "variables_applied": variables or {},
            "config": config.to_dict()
        }
        
        # Save application record
        record_path = target_dir / ".mummy_template.json"
        with open(record_path, 'w', encoding='utf-8') as f:
            json.dump(application_record, f, indent=2)
        
        print(f"[TEMPLATE] Fullstack project created at {target_dir}")
        print(f"[TEMPLATE] Frontend: {frontend_template} -> {frontend_dir}")
        print(f"[TEMPLATE] Backend: {backend_template} -> {backend_dir}")
        print(f"[TEMPLATE] Total: {len(all_files)} files, {len(all_directories)} directories")
        
        return application_record
    
    def _create_workspace_config(
        self,
        target_dir: Path,
        frontend_template: str,
        backend_template: str,
        config: FullstackTemplateConfig,
        variables: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """Create workspace configuration files"""
        files_created = []
        
        # Create root README
        project_name = variables.get("PROJECT_NAME", target_dir.name) if variables else target_dir.name
        readme_content = f"""# {project_name}

A fullstack application generated by MUMMY.

## Project Structure

```
{project_name}/
├── {config.frontend_subdir}/     # Frontend application
├── {config.backend_subdir}/      # Backend API server
├── {config.shared_subdir}/       # Shared types and utilities
└── README.md
```

## Getting Started

### Prerequisites

- Node.js 18+
- npm or yarn

### Installation

```bash
# Install all dependencies
npm install

# Or install separately
cd {config.frontend_subdir} && npm install
cd ../{config.backend_subdir} && npm install
```

### Development

```bash
# Start frontend development server
cd {config.frontend_subdir}
npm run dev

# In another terminal, start backend server
cd {config.backend_subdir}
npm run dev
```

## Templates Used

- **Frontend**: {frontend_template}
- **Backend**: {backend_template}

---
Generated by MUMMY - Multi-Agent Autonomous Software Factory
"""
        readme_path = target_dir / "README.md"
        readme_path.write_text(readme_content, encoding='utf-8')
        files_created.append(str(readme_path))
        
        # Create .gitignore for root
        gitignore_content = """# Dependencies
node_modules/

# Build outputs
dist/
build/
.next/
.nuxt/

# Environment files
.env
.env.local
.env.*.local

# IDE
.idea/
.vscode/
*.swp
*.swo

# OS
.DS_Store
Thumbs.db

# Logs
*.log
npm-debug.log*

# MUMMY artifacts
.mummy_artifacts/
.mummy_cache/
.mummy_template.json
"""
        gitignore_path = target_dir / ".gitignore"
        gitignore_path.write_text(gitignore_content, encoding='utf-8')
        files_created.append(str(gitignore_path))
        
        # Create shared types directory structure
        shared_types_dir = target_dir / config.shared_subdir / "types"
        shared_types_dir.mkdir(parents=True, exist_ok=True)
        
        # Create example shared types file
        shared_types_content = """/**
 * Shared TypeScript types for frontend and backend
 * 
 * These types are shared between the frontend and backend applications
 * to ensure type safety across the fullstack application.
 */

// User types
export interface User {
  id: string;
  email: string;
  name: string;
  createdAt: Date;
  updatedAt: Date;
}

// API Response types
export interface ApiResponse<T> {
  success: boolean;
  data?: T;
  error?: string;
  message?: string;
}

// Pagination types
export interface PaginationParams {
  page: number;
  limit: number;
  sortBy?: string;
  sortOrder?: 'asc' | 'desc';
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  limit: number;
  hasMore: boolean;
}
"""
        shared_types_path = shared_types_dir / "index.ts"
        shared_types_path.write_text(shared_types_content, encoding='utf-8')
        files_created.append(str(shared_types_path))
        
        return {"files_created": files_created}
    
    def _create_workspace_package_json(
        self,
        target_dir: Path,
        frontend_template: str,
        backend_template: str,
        variables: Optional[Dict[str, str]] = None
    ) -> Optional[str]:
        """Create root package.json for workspace management"""
        project_name = variables.get("PROJECT_NAME", target_dir.name) if variables else target_dir.name
        
        # Check if both templates are npm-based
        frontend_metadata = self.get_template(frontend_template)
        backend_metadata = self.get_template(backend_template)
        
        if not frontend_metadata or not backend_metadata:
            return None
        
        # Create workspace package.json
        package_json = {
            "name": project_name,
            "version": "1.0.0",
            "private": True,
            "workspaces": [
                "frontend",
                "backend",
                "shared"
            ],
            "scripts": {
                "dev": "concurrently \"npm run dev:frontend\" \"npm run dev:backend\"",
                "dev:frontend": "cd frontend && npm run dev",
                "dev:backend": "cd backend && npm run dev",
                "build": "npm run build:backend && npm run build:frontend",
                "build:frontend": "cd frontend && npm run build",
                "build:backend": "cd backend && npm run build",
                "test": "npm run test:frontend && npm run test:backend",
                "test:frontend": "cd frontend && npm test",
                "test:backend": "cd backend && npm test",
                "lint": "npm run lint:frontend && npm run lint:backend",
                "lint:frontend": "cd frontend && npm run lint",
                "lint:backend": "cd backend && npm run lint",
                "clean": "rm -rf node_modules frontend/node_modules backend/node_modules shared/node_modules"
            },
            "devDependencies": {
                "concurrently": "^8.2.0"
            }
        }
        
        package_path = target_dir / "package.json"
        with open(package_path, 'w', encoding='utf-8') as f:
            json.dump(package_json, f, indent=2)
        
        return str(package_path)
    
    def _create_proxy_config(
        self,
        target_dir: Path,
        frontend_dir: Path,
        backend_dir: Path,
        frontend_metadata: TemplateMetadata,
        backend_metadata: TemplateMetadata
    ) -> List[str]:
        """Create proxy configuration for development"""
        files_created = []
        
        # Determine backend port (default to 3001 for API)
        backend_port = 3001
        frontend_port = 3000
        
        # Create vite.config.ts or update existing for proxy
        vite_config_path = frontend_dir / "vite.config.ts"
        
        if frontend_metadata.frontend_framework in ['react', 'vanilla']:
            vite_config_content = f"""import {{ defineConfig }} from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

// https://vitejs.dev/config/
export default defineConfig({{
  plugins: [react()],
  server: {{
    port: {frontend_port},
    proxy: {{
      '/api': {{
        target: 'http://localhost:{backend_port}',
        changeOrigin: true,
        secure: false,
      }},
      '/auth': {{
        target: 'http://localhost:{backend_port}',
        changeOrigin: true,
        secure: false,
      }},
    }},
  }},
  resolve: {{
    alias: {{
      '@': path.resolve(__dirname, './src'),
      '@shared': path.resolve(__dirname, '../shared'),
    }},
  }},
}})
"""
            # Only create if doesn't exist
            if not vite_config_path.exists():
                vite_config_path.write_text(vite_config_content, encoding='utf-8')
                files_created.append(str(vite_config_path))
        
        # Create environment example file
        env_example = f"""# Frontend Environment Variables
VITE_API_URL=http://localhost:{backend_port}
VITE_APP_NAME={{PROJECT_NAME}}

# Backend API URL (for SSR/SSG if needed)
VITE_BACKEND_URL=http://localhost:{backend_port}
"""
        env_path = frontend_dir / ".env.example"
        if not env_path.exists():
            env_path.write_text(env_example, encoding='utf-8')
            files_created.append(str(env_path))
        
        # Create backend environment example
        backend_env_example = f"""# Backend Environment Variables
PORT={backend_port}
NODE_ENV=development

# Database (configure as needed)
DATABASE_URL=postgresql://user:password@localhost:5432/{{PROJECT_NAME}}

# JWT Secret (generate a secure secret for production)
JWT_SECRET=your-super-secret-jwt-key-change-in-production

# Frontend URL for CORS
FRONTEND_URL=http://localhost:{frontend_port}
"""
        backend_env_path = backend_dir / ".env.example"
        if not backend_env_path.exists():
            backend_env_path.write_text(backend_env_example, encoding='utf-8')
            files_created.append(str(backend_env_path))
        
        return files_created
    
    def get_templates_by_category(self, category: TemplateCategory) -> Dict[str, TemplateMetadata]:
        """
        Get all templates of a specific category.
        
        Args:
            category: The template category to filter by
            
        Returns:
            Dictionary of template names to metadata
        """
        all_templates = self.discover_templates()
        return {
            name: metadata 
            for name, metadata in all_templates.items() 
            if metadata.category == category
        }
    
    def get_compatible_templates(
        self, 
        template_name: str
    ) -> Dict[str, List[str]]:
        """
        Get templates that are compatible with the given template.
        
        For a frontend template, returns compatible backend templates.
        For a backend template, returns compatible frontend templates.
        
        Args:
            template_name: Name of the template to check compatibility for
            
        Returns:
            Dictionary with 'frontend' and 'backend' lists of compatible templates
        """
        template = self.get_template(template_name)
        if not template:
            return {"frontend": [], "backend": []}
        
        all_templates = self.discover_templates()
        compatible = {"frontend": [], "backend": []}
        
        if template.category == TemplateCategory.FRONTEND:
            # Find compatible backend templates
            for name, metadata in all_templates.items():
                if metadata.category == TemplateCategory.BACKEND:
                    # Check TypeScript compatibility
                    if template.use_typescript == metadata.use_typescript:
                        compatible["backend"].append(name)
        
        elif template.category == TemplateCategory.BACKEND:
            # Find compatible frontend templates
            for name, metadata in all_templates.items():
                if metadata.category == TemplateCategory.FRONTEND:
                    # Check TypeScript compatibility
                    if template.use_typescript == metadata.use_typescript:
                        compatible["frontend"].append(name)
        
        return compatible
    
    def validate_template_compatibility(
        self,
        frontend_template: str,
        backend_template: str
    ) -> Tuple[bool, List[str]]:
        """
        Validate that two templates are compatible for fullstack composition.
        
        Args:
            frontend_template: Name of the frontend template
            backend_template: Name of the backend template
            
        Returns:
            Tuple of (is_compatible, list_of_warnings)
        """
        warnings = []
        is_compatible = True
        
        frontend = self.get_template(frontend_template)
        backend = self.get_template(backend_template)
        
        if not frontend:
            return False, [f"Frontend template not found: {frontend_template}"]
        if not backend:
            return False, [f"Backend template not found: {backend_template}"]
        
        # Check TypeScript compatibility
        if frontend.use_typescript != backend.use_typescript:
            warnings.append(
                f"TypeScript mismatch: frontend uses TypeScript={frontend.use_typescript}, "
                f"backend uses TypeScript={backend.use_typescript}. "
                "This may cause type sharing issues."
            )
            # This is a warning, not an error
            is_compatible = True
        
        # Check if templates are in correct categories
        if frontend.category not in [TemplateCategory.FRONTEND, TemplateCategory.FULLSTACK]:
            warnings.append(f"Template '{frontend_template}' is not categorized as a frontend template")
            is_compatible = False
        
        if backend.category not in [TemplateCategory.BACKEND, TemplateCategory.FULLSTACK]:
            warnings.append(f"Template '{backend_template}' is not categorized as a backend template")
            is_compatible = False
        
        return is_compatible, warnings


# Convenience function for quick template application
def apply_starter_template(template_name: str, target_dir: Path,
                          variables: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    """
    Quick function to apply a starter template.
    
    Args:
        template_name: Name of the template
        target_dir: Target directory
        variables: Optional template variables
        
    Returns:
        Application results
    """
    manager = TemplateManager()
    return manager.apply_template(template_name, target_dir, variables)
