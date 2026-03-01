"""
Artifact Manager for MUMMY (Refactored)
Handles artifact creation, validation, and persistence with enhanced performance
"""

from __future__ import annotations

import hashlib
import json
import shutil
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

from core.types import (
    Artifact, ArtifactMetadata, Result, ArtifactException,
    Validator, WorkflowState
)
from core.logging import get_logger, LogCategory
from core.cache import get_cache, generate_cache_key


@dataclass
class ArtifactIndex:
    """Index of all artifacts for fast lookup"""
    artifacts: Dict[str, ArtifactMetadata] = field(default_factory=dict)
    by_type: Dict[str, Set[str]] = field(default_factory=dict)
    by_tag: Dict[str, Set[str]] = field(default_factory=dict)
    last_updated: Optional[datetime] = None
    
    def add(self, metadata: ArtifactMetadata) -> None:
        """Add artifact to index"""
        self.artifacts[metadata.path] = metadata
        
        # Index by type
        if metadata.type not in self.by_type:
            self.by_type[metadata.type] = set()
        self.by_type[metadata.type].add(metadata.path)
        
        # Index by tags
        for tag in metadata.tags:
            if tag not in self.by_tag:
                self.by_tag[tag] = set()
            self.by_tag[tag].add(metadata.path)
        
        self.last_updated = datetime.now()
    
    def remove(self, path: str) -> None:
        """Remove artifact from index"""
        if path not in self.artifacts:
            return
        
        metadata = self.artifacts[path]
        
        # Remove from type index
        if metadata.type in self.by_type:
            self.by_type[metadata.type].discard(path)
        
        # Remove from tag index
        for tag in metadata.tags:
            if tag in self.by_tag:
                self.by_tag[tag].discard(path)
        
        del self.artifacts[path]
        self.last_updated = datetime.now()
    
    def get_by_type(self, artifact_type: str) -> List[ArtifactMetadata]:
        """Get all artifacts of a specific type"""
        paths = self.by_type.get(artifact_type, set())
        return [self.artifacts[p] for p in paths if p in self.artifacts]
    
    def get_by_tag(self, tag: str) -> List[ArtifactMetadata]:
        """Get all artifacts with a specific tag"""
        paths = self.by_tag.get(tag, set())
        return [self.artifacts[p] for p in paths if p in self.artifacts]
    
    def search(self, query: str) -> List[ArtifactMetadata]:
        """Search artifacts by path or tags"""
        query_lower = query.lower()
        results = []
        
        for metadata in self.artifacts.values():
            if query_lower in metadata.path.lower():
                results.append(metadata)
                continue
            
            for tag in metadata.tags:
                if query_lower in tag.lower():
                    results.append(metadata)
                    break
        
        return results


class ArtifactManagerV2:
    """
    Enhanced artifact manager with indexing, compression, and validation
    """
    
    ARTIFACT_SUBDIRS = [
        "planning",
        "architecture",
        "design",
        "coding",
        "testing",
        "debugging",
        "verification"
    ]
    
    def __init__(self, project_root: Path, enable_compression: bool = True):
        """
        Initialize artifact manager
        
        Args:
            project_root: Root directory for the project
            enable_compression: Whether to enable compression for large artifacts
        """
        self.project_root = Path(project_root)
        self.artifacts_path = self.project_root / ".artifacts"
        self.backup_path = self.project_root / ".artifacts_backup"
        
        self._logger = get_logger()
        self._cache = get_cache()
        self._enable_compression = enable_compression
        self._compression_threshold = 10240  # 10KB
        
        # Thread safety
        self._file_locks: Dict[str, threading.Lock] = {}
        self._lock_manager_lock = threading.Lock()
        
        # Validators
        self._validators: Dict[str, Validator] = {}
        self._register_default_validators()
        
        # Index
        self._index = ArtifactIndex()
        self._index_path = self.artifacts_path / "ARTIFACT_INDEX.json"
        self._index_lock = threading.RLock()
        
        # Metadata
        self._metadata_path = self.artifacts_path / "ARTIFACT_METADATA.json"
        self._metadata_lock = threading.RLock()
        
        self._initialize_structure()
        self._load_index()
    
    def _initialize_structure(self) -> None:
        """Create standardized artifact directory structure"""
        self.artifacts_path.mkdir(parents=True, exist_ok=True)
        self.backup_path.mkdir(parents=True, exist_ok=True)
        
        for subdir in self.ARTIFACT_SUBDIRS:
            (self.artifacts_path / subdir).mkdir(exist_ok=True)
    
    def _get_file_lock(self, file_path: str) -> threading.Lock:
        """Get or create a lock for a specific file"""
        with self._lock_manager_lock:
            if file_path not in self._file_locks:
                self._file_locks[file_path] = threading.Lock()
            return self._file_locks[file_path]
    
    def _register_default_validators(self) -> None:
        """Register default artifact validators"""
        # JSON validator
        self._validators['json'] = self._validate_json
        # Markdown validator
        self._validators['md'] = self._validate_markdown
        # Text validator (default)
        self._validators['txt'] = self._validate_text
    
    def _validate_json(self, content: str) -> Result[bool]:
        """Validate JSON content"""
        try:
            json.loads(content)
            return Result.success(True)
        except json.JSONDecodeError as e:
            return Result.failure(f"Invalid JSON: {e}")
    
    def _validate_markdown(self, content: str) -> Result[bool]:
        """Validate markdown content"""
        if not content or not content.strip():
            return Result.failure("Content is empty")
        return Result.success(True)
    
    def _validate_text(self, content: str) -> Result[bool]:
        """Validate text content"""
        if content is None or len(content) == 0:
            return Result.failure("Content is empty")
        return Result.success(True)
    
    def _calculate_checksum(self, content: str) -> str:
        """Calculate checksum for content"""
        return hashlib.sha256(content.encode('utf-8')).hexdigest()
    
    def _get_artifact_path(self, relative_path: str) -> Path:
        """Get full path for an artifact"""
        return self.artifacts_path / relative_path
    
    def _load_index(self) -> None:
        """Load artifact index from disk"""
        if not self._index_path.exists():
            return
        
        try:
            with open(self._index_path, 'r', encoding='utf-8') as f:
                index_data = json.load(f)
            
            for path_str, metadata_dict in index_data.get('artifacts', {}).items():
                metadata = ArtifactMetadata(
                    path=metadata_dict['path'],
                    type=metadata_dict['type'],
                    size=metadata_dict['size'],
                    created_at=datetime.fromisoformat(metadata_dict['created_at']),
                    updated_at=datetime.fromisoformat(metadata_dict['updated_at']),
                    checksum=metadata_dict['checksum'],
                    tags=set(metadata_dict.get('tags', []))
                )
                self._index.add(metadata)
            
            self._logger.info(
                LogCategory.ARTIFACT,
                f"Loaded {len(self._index.artifacts)} artifacts from index"
            )
        except Exception as e:
            self._logger.error(
                LogCategory.ARTIFACT,
                f"Failed to load index: {e}"
            )
    
    def _save_index(self) -> None:
        """Save artifact index to disk"""
        try:
            index_data = {
                'last_updated': self._index.last_updated.isoformat() if self._index.last_updated else None,
                'artifacts': {
                    path: {
                        'path': m.path,
                        'type': m.type,
                        'size': m.size,
                        'created_at': m.created_at.isoformat(),
                        'updated_at': m.updated_at.isoformat(),
                        'checksum': m.checksum,
                        'tags': list(m.tags)
                    }
                    for path, m in self._index.artifacts.items()
                }
            }
            
            with open(self._index_path, 'w', encoding='utf-8') as f:
                json.dump(index_data, f, indent=2)
        except Exception as e:
            self._logger.error(
                LogCategory.ARTIFACT,
                f"Failed to save index: {e}"
            )
    
    def write_artifact(
        self,
        relative_path: str,
        content: str,
        tags: Optional[Set[str]] = None,
        validate: bool = True
    ) -> Result[Artifact]:
        """
        Write an artifact to disk
        
        Args:
            relative_path: Relative path within artifacts directory
            content: Content to write
            tags: Optional tags for indexing
            validate: Whether to validate content
            
        Returns:
            Result with artifact or error
        """
        artifact_path = self._get_artifact_path(relative_path)
        extension = artifact_path.suffix.lstrip('.')
        
        # Validate content if requested
        if validate and extension in self._validators:
            validation_result = self._validators[extension](content)
            if validation_result.is_failure:
                return Result.failure(f"Validation failed: {validation_result.error}")
        
        # Get file lock
        file_lock = self._get_file_lock(relative_path)
        
        with file_lock:
            try:
                # Create parent directories
                artifact_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Write content
                with open(artifact_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                
                # Create metadata
                now = datetime.now()
                checksum = self._calculate_checksum(content)
                size = len(content.encode('utf-8'))
                
                metadata = ArtifactMetadata(
                    path=relative_path,
                    type=relative_path.split('/')[0],
                    size=size,
                    created_at=now,
                    updated_at=now,
                    checksum=checksum,
                    tags=tags or set()
                )
                
                # Update index
                with self._index_lock:
                    self._index.add(metadata)
                    self._save_index()
                
                # Cache content
                cache_key = generate_cache_key(relative_path, checksum)
                self._cache.set(cache_key, content, ttl=3600)
                
                self._logger.debug(
                    LogCategory.ARTIFACT,
                    f"Wrote artifact: {relative_path}",
                    path=relative_path,
                    size=size
                )
                
                return Result.success(Artifact(
                    path=relative_path,
                    content=content,
                    metadata=metadata
                ))
            
            except Exception as e:
                return Result.failure(f"Failed to write artifact: {e}")
    
    def read_artifact(self, relative_path: str, use_cache: bool = True) -> Result[str]:
        """
        Read an artifact from disk
        
        Args:
            relative_path: Relative path within artifacts directory
            use_cache: Whether to use cache
            
        Returns:
            Result with content or error
        """
        artifact_path = self._get_artifact_path(relative_path)
        
        if not artifact_path.exists():
            return Result.failure(f"Artifact not found: {relative_path}")
        
        # Try cache first
        if use_cache:
            metadata = self._index.artifacts.get(relative_path)
            if metadata:
                cache_key = generate_cache_key(relative_path, metadata.checksum)
                cached = self._cache.get(cache_key)
                if cached:
                    return Result.success(cached)
        
        # Read from disk
        try:
            with open(artifact_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            return Result.success(content)
        except Exception as e:
            return Result.failure(f"Failed to read artifact: {e}")
    
    def artifact_exists(self, relative_path: str) -> bool:
        """Check if an artifact exists"""
        return relative_path in self._index.artifacts
    
    def delete_artifact(self, relative_path: str) -> Result[bool]:
        """
        Delete an artifact
        
        Args:
            relative_path: Relative path within artifacts directory
            
        Returns:
            Result indicating success
        """
        artifact_path = self._get_artifact_path(relative_path)
        
        if not artifact_path.exists():
            return Result.failure(f"Artifact not found: {relative_path}")
        
        file_lock = self._get_file_lock(relative_path)
        
        with file_lock:
            try:
                # Create backup
                self._backup_artifact(relative_path)
                
                # Delete file
                artifact_path.unlink()
                
                # Update index
                with self._index_lock:
                    self._index.remove(relative_path)
                    self._save_index()
                
                self._logger.info(
                    LogCategory.ARTIFACT,
                    f"Deleted artifact: {relative_path}"
                )
                
                return Result.success(True)
            except Exception as e:
                return Result.failure(f"Failed to delete artifact: {e}")
    
    def _backup_artifact(self, relative_path: str) -> None:
        """Create a backup of an artifact"""
        artifact_path = self._get_artifact_path(relative_path)
        if not artifact_path.exists():
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"{artifact_path.name}.{timestamp}.bak"
        backup_path = self.backup_path / backup_filename
        
        shutil.copy2(artifact_path, backup_path)
    
    def get_artifacts_by_type(self, artifact_type: str) -> List[ArtifactMetadata]:
        """Get all artifacts of a specific type"""
        with self._index_lock:
            return self._index.get_by_type(artifact_type)
    
    def search_artifacts(self, query: str) -> List[ArtifactMetadata]:
        """Search artifacts by query"""
        with self._index_lock:
            return self._index.search(query)
    
    def get_artifact_metadata(self, relative_path: str) -> Optional[ArtifactMetadata]:
        """Get metadata for an artifact"""
        with self._index_lock:
            return self._index.artifacts.get(relative_path)
    
    def register_validator(self, extension: str, validator: Validator) -> None:
        """Register a custom validator for a file extension"""
        self._validators[extension.lower()] = validator
    
    def rebuild_index(self) -> Result[int]:
        """
        Rebuild the artifact index from scratch
        
        Returns:
            Result with number of indexed artifacts
        """
        try:
            with self._index_lock:
                self._index = ArtifactIndex()
                
                for artifact_file in self.artifacts_path.rglob("*"):
                    if artifact_file.is_file() and artifact_file.name not in [
                        "ARTIFACT_INDEX.json", "ARTIFACT_METADATA.json"
                    ]:
                        relative_path = str(artifact_file.relative_to(self.artifacts_path)).replace('\\', '/')
                        
                        stat = artifact_file.stat()
                        parts = relative_path.split('/')
                        artifact_type = parts[0] if parts else 'unknown'
                        
                        try:
                            with open(artifact_file, 'r', encoding='utf-8') as f:
                                content = f.read()
                            checksum = self._calculate_checksum(content)
                        except Exception:
                            checksum = ''
                        
                        metadata = ArtifactMetadata(
                            path=relative_path,
                            type=artifact_type,
                            size=stat.st_size,
                            created_at=datetime.fromtimestamp(stat.st_ctime),
                            updated_at=datetime.fromtimestamp(stat.st_mtime),
                            checksum=checksum,
                            tags=set()
                        )
                        
                        self._index.add(metadata)
                
                self._save_index()
            
            self._logger.info(
                LogCategory.ARTIFACT,
                f"Rebuilt index with {len(self._index.artifacts)} entries"
            )
            
            return Result.success(len(self._index.artifacts))
        
        except Exception as e:
            return Result.failure(f"Failed to rebuild index: {e}")
    
    def freeze_architecture(self) -> Result[bool]:
        """Create architecture freeze lock file"""
        return self.write_artifact(
            "architecture/FROZEN.lock",
            f"Architecture frozen at {datetime.now().isoformat()}",
            tags={"freeze", "architecture"}
        ).map(lambda _: True)
    
    def verify_architecture_freeze(self) -> bool:
        """Verify that architecture is frozen"""
        return self.artifact_exists("architecture/FROZEN.lock")
    
    def validate_file_manifest(self) -> Result[bool]:
        """Validate that all files in manifest exist"""
        manifest_result = self.read_artifact("coding/FILE_MANIFEST.json")
        
        if manifest_result.is_failure:
            return Result.failure("FILE_MANIFEST.json not found")
        
        try:
            manifest = json.loads(manifest_result.value)
            missing_files = []
            
            for file_info in manifest.get('files', []):
                file_path = self.project_root / file_info['path']
                if not file_path.exists():
                    missing_files.append(file_info['path'])
            
            if missing_files:
                return Result.failure(f"Missing files: {', '.join(missing_files)}")
            
            return Result.success(True)
        
        except json.JSONDecodeError:
            return Result.failure("Invalid JSON in FILE_MANIFEST.json")
    
    def validate_color_palette_consistency(
        self,
        research: str,
        spec: str
    ) -> Dict[str, Any]:
        """
        Validate color palette consistency between research and spec
        
        Returns:
            Dictionary with validation results
        """
        import re
        
        # Extract colors from research
        research_colors = set(re.findall(r'#[0-9A-Fa-f]{6}', research))
        
        # Extract colors from spec
        spec_colors = set(re.findall(r'#[0-9A-Fa-f]{6}', spec))
        
        # Find deviations
        deviations = research_colors - spec_colors
        
        return {
            'is_valid': len(deviations) == 0,
            'research_colors': list(research_colors),
            'spec_colors': list(spec_colors),
            'deviations': list(deviations),
            'recommended_palette': list(research_colors) if research_colors else []
        }
