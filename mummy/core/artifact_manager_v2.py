"""
Artifact Manager V2 for MUMMY
Production-grade artifact management with compression, encryption, and advanced indexing
"""

from __future__ import annotations

import gzip
import hashlib
import json
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import (
    Any, Dict, List, Optional, Protocol,
    Set, TypeVar
)

from .types import (
    Result, MummyException
)
from .logging import get_logger, LogCategory
from .cache import get_cache


T = TypeVar('T')


class CompressionType(Enum):
    """Compression algorithms"""
    NONE = "none"
    GZIP = "gzip"
    ZSTD = "zstd"


class EncryptionType(Enum):
    """Encryption algorithms"""
    NONE = "none"
    AES256 = "aes256"
    FERNET = "fernet"


@dataclass
class ArtifactConfig:
    """Configuration for artifact manager"""
    enable_compression: bool = True
    compression_threshold: int = 10240  # 10KB
    compression_type: CompressionType = CompressionType.GZIP
    
    enable_encryption: bool = False
    encryption_type: EncryptionType = EncryptionType.FERNET
    encryption_key: Optional[str] = None
    
    enable_backups: bool = True
    max_backups: int = 5
    
    enable_indexing: bool = True
    index_update_interval: int = 60  # seconds
    
    # Security limits to prevent compression bombs and disk exhaustion
    max_file_size: int = 100 * 1024 * 1024  # 100MB default max file size
    max_compressed_ratio: float = 10.0  # Max ratio of decompressed/compressed size
    max_total_artifact_size: int = 1024 * 1024 * 1024  # 1GB total artifact storage limit


class ArtifactSizeExceededException(MummyException):
    """Raised when artifact size exceeds configured limits"""
    pass


class CompressionBombException(MummyException):
    """Raised when a potential compression bomb is detected"""
    pass


@dataclass
class ArtifactIndexEntry:
    """Entry in the artifact index"""
    path: str
    type: str
    size: int
    checksum: str
    created_at: datetime
    updated_at: datetime
    tags: Set[str] = field(default_factory=set)
    metadata: Dict[str, Any] = field(default_factory=dict)


class ArtifactValidator(Protocol):
    """Protocol for artifact validators"""
    def validate(self, content: str, artifact_type: str) -> Result[bool]:
        """Validate artifact content"""
        ...


class DefaultValidators:
    """Default validators for common artifact types"""
    
    @staticmethod
    def validate_json(content: str) -> Result[bool]:
        """Validate JSON content"""
        try:
            json.loads(content)
            return Result.success(True)
        except json.JSONDecodeError as e:
            return Result.failure(f"Invalid JSON: {e}")
    
    @staticmethod
    def validate_markdown(content: str) -> Result[bool]:
        """Validate markdown content"""
        if not content or not content.strip():
            return Result.failure("Empty markdown content")
        return Result.success(True)
    
    @staticmethod
    def validate_code(content: str, language: str) -> Result[bool]:
        """Validate code content"""
        if not content or not content.strip():
            return Result.failure("Empty code content")
        # Basic validation - could be extended with language-specific checks
        return Result.success(True)
    
    @staticmethod
    def validate_yaml(content: str) -> Result[bool]:
        """Validate YAML content"""
        try:
            import yaml
            yaml.safe_load(content)
            return Result.success(True)
        except yaml.YAMLError as e:
            return Result.failure(f"Invalid YAML: {e}")


class ArtifactStorage(ABC):
    """Abstract storage backend for artifacts"""
    
    @abstractmethod
    async def write(self, path: str, content: bytes) -> Result[None]:
        """Write artifact content"""
        pass
    
    @abstractmethod
    async def read(self, path: str) -> Result[bytes]:
        """Read artifact content"""
        pass
    
    @abstractmethod
    async def exists(self, path: str) -> bool:
        """Check if artifact exists"""
        pass
    
    @abstractmethod
    async def delete(self, path: str) -> Result[None]:
        """Delete artifact"""
        pass
    
    @abstractmethod
    async def list(self, prefix: str = "") -> List[str]:
        """List artifacts with given prefix"""
        pass


class FileSystemStorage(ArtifactStorage):
    """File system based artifact storage"""
    
    def __init__(self, base_path: Path):
        self.base_path = Path(base_path)
        self._logger = get_logger()
        self._lock = threading.RLock()
    
    async def write(self, path: str, content: bytes) -> Result[None]:
        """Write artifact to file system"""
        try:
            file_path = self.base_path / path
            file_path.parent.mkdir(parents=True, exist_ok=True)
            
            with self._lock:
                with open(file_path, 'wb') as f:
                    f.write(content)
            
            self._logger.debug(
                LogCategory.ARTIFACT,
                f"Wrote artifact: {path} ({len(content)} bytes)",
                path=path,
                size=len(content)
            )
            
            return Result.success(None)
            
        except Exception as e:
            return Result.failure(f"Failed to write artifact {path}: {e}")
    
    async def read(self, path: str) -> Result[bytes]:
        """Read artifact from file system"""
        try:
            file_path = self.base_path / path
            
            if not file_path.exists():
                return Result.failure(f"Artifact not found: {path}")
            
            with self._lock:
                content = file_path.read_bytes()
            
            self._logger.debug(
                LogCategory.ARTIFACT,
                f"Read artifact: {path} ({len(content)} bytes)",
                path=path,
                size=len(content)
            )
            
            return Result.success(content)
            
        except Exception as e:
            return Result.failure(f"Failed to read artifact {path}: {e}")
    
    async def exists(self, path: str) -> bool:
        """Check if artifact exists"""
        file_path = self.base_path / path
        return file_path.exists()
    
    async def delete(self, path: str) -> Result[None]:
        """Delete artifact from file system"""
        try:
            file_path = self.base_path / path
            
            if file_path.exists():
                file_path.unlink()
                
                self._logger.debug(
                    LogCategory.ARTIFACT,
                    f"Deleted artifact: {path}",
                    path=path
                )
            
            return Result.success(None)
            
        except Exception as e:
            return Result.failure(f"Failed to delete artifact {path}: {e}")
    
    async def list(self, prefix: str = "") -> List[str]:
        """List artifacts with given prefix"""
        try:
            if prefix:
                search_path = self.base_path / prefix
                if not search_path.exists():
                    return []
                return [
                    str(p.relative_to(self.base_path))
                    for p in search_path.rglob("*")
                    if p.is_file()
                ]
            else:
                return [
                    str(p.relative_to(self.base_path))
                    for p in self.base_path.rglob("*")
                    if p.is_file()
                ]
        except Exception:
            return []


class ArtifactIndex:
    """High-performance artifact index with search capabilities"""
    
    def __init__(self, storage: ArtifactStorage):
        self.storage = storage
        self._index: Dict[str, ArtifactIndexEntry] = {}
        self._lock = threading.RLock()
        self._logger = get_logger()
        self._cache = get_cache()
    
    async def initialize(self) -> Result[None]:
        """Initialize index by scanning existing artifacts"""
        try:
            # Scan all artifacts
            all_paths = await self.storage.list()
            
            for path in all_paths:
                # Skip index files
                if path.endswith('.json') or path.endswith('.idx'):
                    continue
                
                # Read file to get metadata
                result = await self.storage.read(path)
                if result.is_success:
                    content = result.value
                    checksum = hashlib.sha256(content).hexdigest()
                    
                    # Determine type from path
                    artifact_type = path.split('/')[0] if '/' in path else 'unknown'
                    
                    # Get file stats
                    file_path = self.storage.base_path / path
                    if file_path.exists():
                        stat = file_path.stat()
                        created_at = datetime.fromtimestamp(stat.st_ctime)
                        updated_at = datetime.fromtimestamp(stat.st_mtime)
                    else:
                        created_at = datetime.now()
                        updated_at = datetime.now()
                    
                    entry = ArtifactIndexEntry(
                        path=path,
                        type=artifact_type,
                        size=len(content),
                        checksum=checksum,
                        created_at=created_at,
                        updated_at=updated_at
                    )
                    
                    self._index[path] = entry
            
            self._logger.info(
                LogCategory.ARTIFACT,
                f"Artifact index initialized with {len(self._index)} entries"
            )
            
            return Result.success(None)
            
        except Exception as e:
            return Result.failure(f"Failed to initialize artifact index: {e}")
    
    async def add(self, path: str, content: bytes, artifact_type: str, tags: Set[str] = None) -> None:
        """Add artifact to index"""
        checksum = hashlib.sha256(content).hexdigest()
        now = datetime.now()
        
        entry = ArtifactIndexEntry(
            path=path,
            type=artifact_type,
            size=len(content),
            checksum=checksum,
            created_at=now,
            updated_at=now,
            tags=tags or set()
        )
        
        with self._lock:
            self._index[path] = entry
        
        self._logger.debug(
            LogCategory.ARTIFACT,
            f"Indexed artifact: {path}",
            path=path
        )
    
    async def update(self, path: str) -> None:
        """Update artifact in index"""
        with self._lock:
            if path in self._index:
                entry = self._index[path]
                entry.updated_at = datetime.now()
                
                # Re-read file to get updated checksum
                result = await self.storage.read(path)
                if result.is_success:
                    entry.checksum = hashlib.sha256(result.value).hexdigest()
                    entry.size = len(result.value)
    
    async def remove(self, path: str) -> None:
        """Remove artifact from index"""
        with self._lock:
            if path in self._index:
                del self._index[path]
    
    async def search(self, query: str, fields: Optional[List[str]] = None) -> List[ArtifactIndexEntry]:
        """
        Search artifacts by content or metadata
        
        Args:
            query: Search query
            fields: Fields to search in (default: all)
            
        Returns:
            List of matching artifacts
        """
        query_lower = query.lower()
        results = []
        
        with self._lock:
            for entry in self._index.values():
                # Search in specified fields
                if fields:
                    for field_name in fields:
                        value = getattr(entry, field_name, None)
                        if value and query_lower in str(value).lower():
                            results.append(entry)
                            break
                else:
                    # Search all fields
                    for value in [entry.path, entry.type, *entry.tags]:
                        if query_lower in str(value).lower():
                            results.append(entry)
                            break
        
        return results
    
    async def get_by_type(self, artifact_type: str) -> List[ArtifactIndexEntry]:
        """Get all artifacts of a specific type"""
        with self._lock:
            return [
                entry for entry in self._index.values()
                if entry.type == artifact_type
            ]
    
    async def get_by_tags(self, tags: Set[str]) -> List[ArtifactIndexEntry]:
        """Get artifacts with all specified tags"""
        with self._lock:
            return [
                entry for entry in self._index.values()
                if tags.issubset(entry.tags)
            ]


class ArtifactManagerV2:
    """
    Production-grade artifact manager with:
    - Compression support
    - Encryption support
    - Advanced indexing
    - Backup management
    - Validation
    """
    
    def __init__(
        self,
        project_root: Path,
        config: Optional[ArtifactConfig] = None
    ):
        """
        Initialize artifact manager
        
        Args:
            project_root: Root directory for project
            config: Artifact manager configuration
        """
        self.project_root = Path(project_root)
        self.config = config or ArtifactConfig()
        
        # Paths
        self.artifacts_path = self.project_root / ".artifacts"
        self.backup_path = self.project_root / ".artifacts_backup"
        self.index_path = self.artifacts_path / "ARTIFACT_INDEX.json"
        
        # Initialize components
        self._logger = get_logger()
        self._cache = get_cache()
        self._storage = FileSystemStorage(self.artifacts_path)
        self._index = ArtifactIndex(self._storage)
        self._validators: Dict[str, ArtifactValidator] = {}
        
        # Register default validators
        self._register_default_validators()
        
        # Thread safety
        self._lock = threading.RLock()
        
        # Initialize structure
        self._initialize_structure()
    
    def _initialize_structure(self) -> None:
        """Create standardized artifact directory structure"""
        subdirs = [
            "planning",
            "architecture",
            "design",
            "coding",
            "testing",
            "debugging",
            "verification"
        ]
        
        self.artifacts_path.mkdir(parents=True, exist_ok=True)
        for subdir in subdirs:
            (self.artifacts_path / subdir).mkdir(exist_ok=True)
        
        # Create backup directory
        self.backup_path.mkdir(parents=True, exist_ok=True)
    
    def _register_default_validators(self) -> None:
        """Register default artifact validators"""
        self._validators['json'] = DefaultValidators.validate_json
        self._validators['md'] = DefaultValidators.validate_markdown
        self._validators['yaml'] = DefaultValidators.validate_yaml
        self._validators['py'] = lambda c, t: DefaultValidators.validate_code(c, 'python')
        self._validators['js'] = lambda c, t: DefaultValidators.validate_code(c, 'javascript')
        self._validators['ts'] = lambda c, t: DefaultValidators.validate_code(c, 'typescript')
        self._validators['tsx'] = lambda c, t: DefaultValidators.validate_code(c, 'typescript')
        self._validators['jsx'] = lambda c, t: DefaultValidators.validate_code(c, 'javascript')
    
    def register_validator(self, extension: str, validator: ArtifactValidator) -> None:
        """Register a custom validator for a file extension"""
        self._validators[extension.lower()] = validator
    
    async def initialize(self) -> Result[None]:
        """Initialize artifact manager"""
        try:
            # Initialize index
            result = await self._index.initialize()
            if result.is_failure:
                return result
            
            self._logger.info(
                LogCategory.ARTIFACT,
                f"Artifact Manager V2 initialized at {self.artifacts_path}"
            )
            
            return Result.success(None)
            
        except Exception as e:
            return Result.failure(f"Failed to initialize artifact manager: {e}")
    
    async def write_artifact(
        self,
        path: str,
        content: str,
        artifact_type: str = "unknown",
        tags: Optional[Set[str]] = None,
        validate: bool = True
    ) -> Result[None]:
        """
        Write artifact with optional compression and encryption
        
        Args:
            path: Relative path to artifact
            content: Artifact content
            artifact_type: Type of artifact
            tags: Optional tags for indexing
            validate: Whether to validate content
            
        Returns:
            Result indicating success or failure
            
        Raises:
            ArtifactSizeExceededException: If content exceeds max_file_size
            CompressionBombException: If compressed content ratio is suspicious
        """
        try:
            # Validate content if requested
            if validate:
                extension = path.split('.')[-1] if '.' in path else ''
                validator = self._validators.get(extension)
                if validator:
                    result = validator(content, artifact_type)
                    if result.is_failure:
                        return Result.failure(f"Validation failed for {path}: {result.error}")
            
            # Convert to bytes
            content_bytes = content.encode('utf-8')
            original_size = len(content_bytes)
            
            # SECURITY: Validate file size before processing
            if original_size > self.config.max_file_size:
                self._logger.warning(
                    LogCategory.ARTIFACT,
                    f"Artifact size {original_size} exceeds max {self.config.max_file_size}",
                    path=path,
                    size=original_size,
                    max_size=self.config.max_file_size
                )
                return Result.failure(
                    f"Artifact size ({original_size} bytes) exceeds maximum allowed "
                    f"({self.config.max_file_size} bytes). Path: {path}"
                )
            
            # Check total artifact storage before writing
            total_size = await self._get_total_artifact_size()
            if total_size + original_size > self.config.max_total_artifact_size:
                self._logger.warning(
                    LogCategory.ARTIFACT,
                    "Total artifact storage would exceed limit",
                    current_size=total_size,
                    new_size=original_size,
                    max_size=self.config.max_total_artifact_size
                )
                return Result.failure(
                    f"Total artifact storage ({total_size} bytes) + new artifact "
                    f"({original_size} bytes) would exceed maximum allowed "
                    f"({self.config.max_total_artifact_size} bytes)"
                )
            
            # Compress if enabled
            compressed_size = original_size
            if self.config.enable_compression and len(content_bytes) >= self.config.compression_threshold:
                content_bytes = self._compress(content_bytes)
                compressed_size = len(content_bytes)
                path = f"{path}.gz"
                self._logger.debug(
                    LogCategory.ARTIFACT,
                    f"Compressed artifact: {path}",
                    path=path
                )
            
            # SECURITY: Check for compression bomb (suspicious compression ratio)
            if compressed_size > 0:
                compression_ratio = original_size / compressed_size
                if compression_ratio > self.config.max_compressed_ratio:
                    self._logger.warning(
                        LogCategory.ARTIFACT,
                        f"Suspicious compression ratio detected: {compression_ratio:.2f}x",
                        path=path,
                        original_size=original_size,
                        compressed_size=compressed_size,
                        ratio=compression_ratio
                    )
                    return Result.failure(
                        f"Suspicious compression ratio ({compression_ratio:.2f}x) detected. "
                        f"Possible compression bomb. Path: {path}"
                    )
            
            # Encrypt if enabled
            if self.config.enable_encryption and self.config.encryption_key:
                content_bytes = self._encrypt(content_bytes)
                path = f"{path}.enc"
                self._logger.debug(
                    LogCategory.ARTIFACT,
                    f"Encrypted artifact: {path}",
                    path=path
                )
            
            # Create backup if enabled
            if self.config.enable_backups:
                await self._create_backup(path, content_bytes)
            
            # Write to storage
            result = await self._storage.write(path, content_bytes)
            if result.is_failure:
                return result
            
            # Update index
            await self._index.add(path, content_bytes, artifact_type, tags)
            
            return Result.success(None)
            
        except Exception as e:
            return Result.failure(f"Failed to write artifact {path}: {e}")
    
    async def read_artifact(self, path: str) -> Result[str]:
        """
        Read artifact with automatic decompression and decryption
        
        Args:
            path: Relative path to artifact
            
        Returns:
            Result with artifact content
        """
        try:
            # Check for encrypted/compressed variants
            actual_path = path
            is_encrypted = False
            is_compressed = False
            
            # Check for encrypted version
            if await self._storage.exists(f"{path}.enc"):
                actual_path = f"{path}.enc"
                is_encrypted = True
            # Check for compressed version
            elif await self._storage.exists(f"{path}.gz"):
                actual_path = f"{path}.gz"
                is_compressed = True
            
            # Read from storage
            result = await self._storage.read(actual_path)
            if result.is_failure:
                return result
            
            content_bytes = result.value
            
            # Decrypt if needed
            if is_encrypted:
                content_bytes = self._decrypt(content_bytes)
                self._logger.debug(
                    LogCategory.ARTIFACT,
                    f"Decrypted artifact: {path}",
                    path=path
                )
            else:
                content_bytes = content_bytes
            
            # Decompress if needed
            if is_compressed:
                content_bytes = self._decompress(content_bytes)
                self._logger.debug(
                    LogCategory.ARTIFACT,
                    f"Decompressed artifact: {path}",
                    path=path
                )
            
            # Convert to string
            content = content_bytes.decode('utf-8')
            
            return Result.success(content)
            
        except Exception as e:
            return Result.failure(f"Failed to read artifact {path}: {e}")
    
    async def save_artifact(
        self,
        path: str,
        content: str,
        artifact_type: Optional[str] = None,
        tags: Optional[Set[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Result[None]:
        """
        Save artifact - alias for write_artifact for backward compatibility.
        
        This method exists to support legacy code that calls save_artifact().
        Internally delegates to write_artifact() for consistency.
        
        Args:
            path: Relative path to artifact
            content: Content to write
            artifact_type: Optional type classification
            tags: Optional tags for indexing
            metadata: Optional metadata
            
        Returns:
            Result indicating success or failure
        """
        return await self.write_artifact(
            path=path,
            content=content,
            artifact_type=artifact_type,
            tags=tags,
            metadata=metadata
        )
    
    async def artifact_exists(self, path: str) -> bool:
        """Check if artifact exists (including compressed/encrypted variants)"""
        return (await self._storage.exists(path) or
                await self._storage.exists(f"{path}.gz") or
                await self._storage.exists(f"{path}.enc"))
    
    async def delete_artifact(self, path: str) -> None:
        """Delete artifact and all its variants"""
        # Delete all variants
        for variant in [path, f"{path}.gz", f"{path}.enc"]:
            await self._storage.delete(variant)
        
        # Remove from index
        await self._index.remove(path)
    
    async def search_artifacts(
        self,
        query: str,
        fields: Optional[List[str]] = None
    ) -> List[ArtifactIndexEntry]:
        """Search artifacts by content or metadata"""
        return await self._index.search(query, fields)
    
    async def get_artifacts_by_type(self, artifact_type: str) -> List[ArtifactIndexEntry]:
        """Get all artifacts of a specific type"""
        return await self._index.get_by_type(artifact_type)
    
    async def get_artifacts_by_tags(self, tags: Set[str]) -> List[ArtifactIndexEntry]:
        """Get artifacts with all specified tags"""
        return await self._index.get_by_tags(tags)
    
    async def list_all_artifacts(self) -> List[ArtifactIndexEntry]:
        """List all artifacts"""
        with self._lock:
            return list(self._index._index.values())
    
    async def _get_total_artifact_size(self) -> int:
        """Get total size of all artifacts in storage"""
        total_size = 0
        try:
            artifacts = await self._storage.list()
            for artifact_path in artifacts:
                result = await self._storage.read(artifact_path)
                if result.is_success:
                    total_size += len(result.value)
        except Exception:
            pass
        return total_size
    
    def _compress(self, data: bytes) -> bytes:
        """Compress data using configured algorithm"""
        if self.config.compression_type == CompressionType.GZIP:
            return gzip.compress(data)
        # Add other compression types as needed
        return data
    
    def _decompress(self, data: bytes) -> bytes:
        """Decompress data using configured algorithm"""
        if self.config.compression_type == CompressionType.GZIP:
            return gzip.decompress(data)
        # Add other decompression types as needed
        return data
    
    def _encrypt(self, data: bytes) -> bytes:
        """Encrypt data using configured algorithm"""
        if not self.config.encryption_key:
            return data
        
        try:
            if self.config.encryption_type == EncryptionType.FERNET:
                from cryptography.fernet import Fernet
                from cryptography.hazmat.primitives import hashes
                from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
                import base64
                import os
                
                # Derive key from password
                kdf = PBKDF2HMAC(
                    algorithm=hashes.SHA256(),
                    length=32,
                    salt=os.urandom(16),
                    iterations=100000,
                )
                key = base64.urlsafe_b64encode(kdf.derive(self.config.encryption_key.encode()))
                
                # Encrypt
                f = Fernet(key)
                return f.encrypt(data)
            
            # Add other encryption types as needed
            return data
            
        except ImportError:
            self._logger.warning(LogCategory.ARTIFACT, "cryptography package not installed, encryption disabled")
            return data
        except Exception as e:
            self._logger.error(LogCategory.ARTIFACT, f"Encryption failed: {e}")
            return data
    
    def _decrypt(self, data: bytes) -> bytes:
        """Decrypt data using configured algorithm"""
        if not self.config.encryption_key:
            return data
        
        try:
            if self.config.encryption_type == EncryptionType.FERNET:
                from cryptography.fernet import Fernet
                from cryptography.hazmat.primitives import hashes
                from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
                import base64
                
                # Derive key from password
                kdf = PBKDF2HMAC(
                    algorithm=hashes.SHA256(),
                    length=32,
                    salt=data[:16],  # Salt is prepended
                    iterations=100000,
                )
                key = base64.urlsafe_b64encode(kdf.derive(self.config.encryption_key.encode()))
                
                # Decrypt
                f = Fernet(key)
                return f.decrypt(data[16:])  # Skip salt
            
            # Add other decryption types as needed
            return data
            
        except Exception as e:
            self._logger.error(LogCategory.ARTIFACT, f"Decryption failed: {e}")
            return data
    
    async def _create_backup(self, path: str, content: bytes) -> None:
        """Create a backup of an artifact"""
        if not self.config.enable_backups:
            return
        
        try:
            # Create backup filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_filename = f"{path.replace('/', '_')}.{timestamp}.bak"
            backup_path = self.backup_path / backup_filename
            
            # Write backup
            backup_path.parent.mkdir(parents=True, exist_ok=True)
            with open(backup_path, 'wb') as f:
                f.write(content)
            
            # Clean up old backups
            await self._cleanup_old_backups(path)
            
            self._logger.debug(
                LogCategory.ARTIFACT,
                f"Created backup: {backup_filename}",
                backup=backup_filename
            )
            
        except Exception as e:
            self._logger.warning(
                LogCategory.ARTIFACT,
                f"Failed to create backup for {path}: {e}",
                path=path
            )
    
    async def _cleanup_old_backups(self, original_path: str) -> None:
        """Clean up old backups, keeping only max_backups"""
        try:
            # Find all backups for this artifact
            base_name = original_path.replace('/', '_')
            pattern = f"{base_name}.*.bak"
            backups = sorted(
                self.backup_path.glob(pattern),
                key=lambda p: p.stat().st_mtime,
                reverse=True
            )
            
            # Remove excess backups
            for backup in backups[self.config.max_backups:]:
                backup.unlink()
                
                self._logger.debug(
                    LogCategory.ARTIFACT,
                    f"Removed old backup: {backup.name}",
                    backup=backup.name
                )
                
        except Exception as e:
            self._logger.warning(
                LogCategory.ARTIFACT,
                f"Failed to cleanup old backups: {e}"
            )
    
    async def restore_backup(self, path: str, backup_timestamp: Optional[str] = None) -> Result[None]:
        """
        Restore an artifact from backup
        
        Args:
            path: Original artifact path
            backup_timestamp: Specific backup timestamp (None = latest)
            
        Returns:
            Result indicating success or failure
        """
        try:
            base_name = path.replace('/', '_')
            
            if backup_timestamp:
                backup_filename = f"{base_name}.{backup_timestamp}.bak"
            else:
                # Find latest backup
                pattern = f"{base_name}.*.bak"
                backups = sorted(
                    self.backup_path.glob(pattern),
                    key=lambda p: p.stat().st_mtime,
                    reverse=True
                )
                if not backups:
                    return Result.failure(f"No backups found for {path}")
                backup_path = backups[0]
            
            # Restore backup
            content = backup_path.read_bytes()
            result = await self._storage.write(path, content)
            
            if result.is_failure:
                return result
            
            # Update index
            await self._index.update(path)
            
            self._logger.info(
                LogCategory.ARTIFACT,
                f"Restored backup: {backup_filename}",
                backup=backup_filename
            )
            
            return Result.success(None)
            
        except Exception as e:
            return Result.failure(f"Failed to restore backup for {path}: {e}")
    
    async def list_backups(self, path: str) -> List[str]:
        """List available backups for an artifact"""
        base_name = path.replace('/', '_')
        pattern = f"{base_name}.*.bak"
        backups = sorted(
            self.backup_path.glob(pattern),
            key=lambda p: p.stat().st_mtime,
            reverse=True
        )
        
        return [b.stem.replace(f"{base_name}.", "") for b in backups]
    
    async def rebuild_index(self) -> Result[None]:
        """Rebuild artifact index from scratch"""
        try:
            # Clear current index
            with self._lock:
                self._index._index.clear()
            
            # Re-initialize
            result = await self._index.initialize()
            
            if result.is_failure:
                return result
            
            self._logger.info(LogCategory.ARTIFACT, "Artifact index rebuilt")
            
            return Result.success(None)
            
        except Exception as e:
            return Result.failure(f"Failed to rebuild index: {e}")
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get artifact manager statistics"""
        with self._lock:
            total_size = sum(entry.size for entry in self._index._index.values())
            total_count = len(self._index._index)
            
            # Count by type
            by_type: Dict[str, int] = {}
            for entry in self._index._index.values():
                by_type[entry.type] = by_type.get(entry.type, 0) + 1
            
            return {
                'total_artifacts': total_count,
                'total_size_bytes': total_size,
                'total_size_mb': total_size / (1024 * 1024),
                'by_type': by_type,
                'backup_enabled': self.config.enable_backups,
                'compression_enabled': self.config.enable_compression,
                'encryption_enabled': self.config.enable_encryption
            }


# Global instance
_artifact_manager_v2: Optional[ArtifactManagerV2] = None


def get_artifact_manager_v2(
    project_root: Path,
    config: Optional[ArtifactConfig] = None
) -> ArtifactManagerV2:
    """Get or create global artifact manager instance"""
    global _artifact_manager_v2
    if _artifact_manager_v2 is None:
        _artifact_manager_v2 = ArtifactManagerV2(project_root, config)
    return _artifact_manager_v2


__all__ = [
    'ArtifactManagerV2',
    'ArtifactStorage',
    'FileSystemStorage',
    'ArtifactIndex',
    'ArtifactConfig',
    'ArtifactIndexEntry',
    'CompressionType',
    'EncryptionType',
    'DefaultValidators',
    'get_artifact_manager_v2',
]
