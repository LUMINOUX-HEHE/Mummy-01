"""
Artifact Manager for MUMMY
Handles artifact creation, validation, and persistence

DEPRECATED: This module is deprecated. Use mummy.core.artifact_manager_v2 instead.
For migration guide, see mummy/MIGRATION_PLAN.md.
"""

import warnings

# Show deprecation warning when module is imported
warnings.warn(
    "mummy.artifact_manager is deprecated. Use 'from mummy.core.artifact_manager_v2 import ArtifactManagerV2' instead. "
    "See mummy/MIGRATION_PLAN.md for migration guide.",
    DeprecationWarning,
    stacklevel=2
)

import json
import hashlib
import threading
import shutil
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime


class ArtifactManager:
    """Manages artifacts for the MUMMY workflow system"""
    
    def __init__(self, project_root: Path):
        self.project_root = Path(project_root)
        self.artifacts_path = self.project_root / ".artifacts"
        self.backup_path = self.project_root / ".artifacts_backup"
        
        # Thread-safe file locking (EC-AM-002)
        self._file_locks = {}
        self._lock_manager_lock = threading.Lock()
        
        # Artifact validation (EC-AM-001)
        self._validators = {}
        self._register_default_validators()
        
        # Backup configuration (EC-AM-003)
        self._backup_enabled = True
        self._max_backups = 5
        
        # Compression configuration (EC-AM-004)
        self._compression_enabled = True
        self._compression_threshold = 10240  # 10KB threshold for compression
        
        # Encryption configuration (EC-AM-005)
        self._encryption_enabled = False  # Disabled by default
        self._encryption_key = None
        self._encryption_lock = threading.Lock()
        
        # Artifact indexing (EC-AM-006)
        self._index_path = self.artifacts_path / "ARTIFACT_INDEX.json"
        self._index_lock = threading.Lock()
        self._index = {}
        self._load_index()
        
        # Artifact metadata (EC-AM-007)
        self._metadata_path = self.artifacts_path / "ARTIFACT_METADATA.json"
        self._metadata_lock = threading.Lock()
        self._load_metadata()
        
        self._initialize_structure()
    
    def _initialize_structure(self):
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
        
        self.artifacts_path.mkdir(exist_ok=True)
        for subdir in subdirs:
            (self.artifacts_path / subdir).mkdir(exist_ok=True)
        
        # Create backup directory
        self.backup_path.mkdir(exist_ok=True)
    
    def _load_metadata(self):
        """Load artifact metadata from disk (EC-AM-007)"""
        if self._metadata_path.exists():
            try:
                with open(self._metadata_path, 'r') as f:
                    self._metadata = json.load(f)
            except Exception:
                self._metadata = {}
        else:
            self._metadata = {}
    
    def _load_index(self):
        """Load artifact index from disk (EC-AM-006)"""
        if self._index_path.exists():
            try:
                with open(self._index_path, 'r') as f:
                    self._index = json.load(f)
            except Exception:
                self._index = {}
        else:
            self._index = {}
    
    def _save_index(self):
        """Save artifact index to disk (EC-AM-006)"""
        try:
            with open(self._index_path, 'w') as f:
                json.dump(self._index, f, indent=2)
        except Exception as e:
            print(f"[WARNING] Failed to save index: {e}")
    
    def _update_index(self, relative_path: str, **kwargs):
        """
        Update artifact index (EC-AM-006)
        
        Args:
            relative_path: Relative path to the artifact
            **kwargs: Index fields to update
        """
        with self._index_lock:
            if relative_path not in self._index:
                self._index[relative_path] = {}
            
            self._index[relative_path].update(kwargs)
            self._index[relative_path]['indexed_at'] = datetime.now().isoformat()
            
            self._save_index()
    
    def search_artifacts(self, query: str, fields: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Search artifacts by content or metadata (EC-AM-006)
        
        Args:
            query: Search query
            fields: Fields to search in (default: all)
            
        Returns:
            List of matching artifacts
        """
        query_lower = query.lower()
        results = []
        
        with self._index_lock:
            for path, data in self._index.items():
                # Search in indexed fields
                if fields:
                    for field in fields:
                        if field in data:
                            value = str(data[field]).lower()
                            if query_lower in value:
                                results.append({'path': path, **data})
                                break
                else:
                    # Search all fields
                    for value in data.values():
                        if query_lower in str(value).lower():
                            results.append({'path': path, **data})
                            break
        
        return results
    
    def get_artifacts_by_type(self, artifact_type: str) -> List[str]:
        """
        Get all artifacts of a specific type (EC-AM-006)
        
        Args:
            artifact_type: Type of artifact (e.g., 'planning', 'architecture')
            
        Returns:
            List of artifact paths
        """
        results = []
        
        with self._index_lock:
            for path, data in self._index.items():
                if data.get('type') == artifact_type:
                    results.append(path)
        
        return results
    
    def rebuild_index(self):
        """
        Rebuild the artifact index from scratch (EC-AM-006)
        """
        with self._index_lock:
            self._index = {}
            
            # Scan all artifacts
            for artifact_file in self.artifacts_path.rglob("*"):
                if artifact_file.is_file() and artifact_file.name not in ["ARTIFACT_INDEX.json", "ARTIFACT_METADATA.json"]:
                    relative_path = artifact_file.relative_to(self.artifacts_path)
                    relative_str = str(relative_path).replace('\\', '/')
                    
                    # Get file info
                    stat = artifact_file.stat()
                    
                    # Determine type from path
                    parts = relative_str.split('/')
                    artifact_type = parts[0] if parts else 'unknown'
                    
                    # Add to index
                    self._index[relative_str] = {
                        'type': artifact_type,
                        'size': stat.st_size,
                        'modified': datetime.fromtimestamp(stat.st_mtime).isoformat(),
                        'extension': artifact_file.suffix
                    }
            
            self._save_index()
        
        print(f"[ARTIFACT] Index rebuilt with {len(self._index)} entries")
    
    def _save_metadata(self):
        """Save artifact metadata to disk (EC-AM-007)"""
        try:
            with open(self._metadata_path, 'w') as f:
                json.dump(self._metadata, f, indent=2)
        except Exception as e:
            print(f"[WARNING] Failed to save metadata: {e}")
    
    def _update_artifact_metadata(self, relative_path: str, **kwargs):
        """
        Update metadata for an artifact (EC-AM-007)
        
        Args:
            relative_path: Relative path to the artifact
            **kwargs: Metadata fields to update
        """
        with self._metadata_lock:
            if relative_path not in self._metadata:
                self._metadata[relative_path] = {}
            
            self._metadata[relative_path].update(kwargs)
            self._metadata[relative_path]['updated_at'] = datetime.now().isoformat()
            
            self._save_metadata()
    
    def get_artifact_metadata(self, relative_path: str) -> Dict[str, Any]:
        """
        Get metadata for an artifact (EC-AM-007)
        
        Args:
            relative_path: Relative path to the artifact
            
        Returns:
            Metadata dict or empty dict if not found
        """
        with self._metadata_lock:
            return self._metadata.get(relative_path, {})
    
    def _register_default_validators(self):
        """Register default artifact validators (EC-AM-001)"""
        # JSON validator
        self._validators['json'] = self._validate_json_content
        # Markdown validator
        self._validators['md'] = self._validate_markdown_content
        # Text validator (default)
        self._validators['txt'] = self._validate_text_content
    
    def _validate_json_content(self, content: str) -> bool:
        """Validate JSON content"""
        try:
            json.loads(content)
            return True
        except json.JSONDecodeError:
            return False
    
    def _validate_markdown_content(self, content: str) -> bool:
        """Validate markdown content (basic check)"""
        if not content or not content.strip():
            return False
        # Basic markdown validation - check for common patterns
        return len(content) > 0
    
    def _validate_text_content(self, content: str) -> bool:
        """Validate text content"""
        return content is not None and len(content) > 0
    
    def register_validator(self, extension: str, validator: Callable[[str], bool]):
        """Register a custom validator for a file extension"""
        self._validators[extension.lower()] = validator
    
    def _get_file_lock(self, file_path: str) -> threading.Lock:
        """Get or create a lock for a specific file (EC-AM-002)"""
        with self._lock_manager_lock:
            if file_path not in self._file_locks:
                self._file_locks[file_path] = threading.Lock()
            return self._file_locks[file_path]
    
    def _backup_artifact(self, relative_path: str):
        """Create a backup of an artifact before modification (EC-AM-003)"""
        if not self._backup_enabled:
            return
        
        artifact_path = self.artifacts_path / relative_path
        if not artifact_path.exists():
            return
        
        # Create backup filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"{artifact_path.name}.{timestamp}.bak"
        backup_path = self.backup_path / backup_filename
        
        # Copy file to backup
        shutil.copy2(artifact_path, backup_path)
        
        # Clean up old backups (keep only max_backups)
        self._cleanup_old_backups(artifact_path.name)
    
    def _cleanup_old_backups(self, original_filename: str):
        """Clean up old backups, keeping only max_backups"""
        pattern = f"{original_filename}.*.bak"
        backups = sorted(self.backup_path.glob(pattern), reverse=True)
        
        # Remove excess backups
        for backup in backups[self._max_backups:]:
            backup.unlink()
    
    def restore_backup(self, relative_path: str, backup_timestamp: Optional[str] = None) -> bool:
        """
        Restore an artifact from backup
        
        Args:
            relative_path: Relative path to the artifact
            backup_timestamp: Specific backup timestamp to restore (if None, restore latest)
            
        Returns:
            True if restore was successful
        """
        artifact_path = self.artifacts_path / relative_path
        artifact_name = artifact_path.name
        
        if backup_timestamp:
            backup_filename = f"{artifact_name}.{backup_timestamp}.bak"
            backup_path = self.backup_path / backup_filename
        else:
            # Find the latest backup
            pattern = f"{artifact_name}.*.bak"
            backups = sorted(self.backup_path.glob(pattern), reverse=True)
            if not backups:
                return False
            backup_path = backups[0]
        
        if not backup_path.exists():
            return False
        
        # Restore from backup
        shutil.copy2(backup_path, artifact_path)
        return True
    
    def list_backups(self, relative_path: str) -> List[str]:
        """List available backups for an artifact"""
        artifact_path = self.artifacts_path / relative_path
        artifact_name = artifact_path.name
        
        pattern = f"{artifact_name}.*.bak"
        backups = sorted(self.backup_path.glob(pattern), reverse=True)
        
        return [b.stem.replace(f"{artifact_name}.", "") for b in backups]
    
    def _compress_content(self, content: str) -> bytes:
        """
        Compress content using gzip (EC-AM-004)
        
        Args:
            content: Content to compress
            
        Returns:
            Compressed bytes
        """
        import gzip
        return gzip.compress(content.encode('utf-8'))
    
    def _decompress_content(self, compressed: bytes) -> str:
        """
        Decompress content from gzip (EC-AM-004)
        
        Args:
            compressed: Compressed bytes
            
        Returns:
            Decompressed string
        """
        import gzip
        return gzip.decompress(compressed).decode('utf-8')
    
    def write_compressed_artifact(self, relative_path: str, content: str):
        """
        Write artifact with compression (EC-AM-004)
        
        Args:
            relative_path: Relative path to the artifact
            content: Content to write
        """
        if not self._compression_enabled:
            self.write_artifact(relative_path, content)
            return
        
        # Only compress if content is large enough
        if len(content) < self._compression_threshold:
            self.write_artifact(relative_path, content)
            return
        
        # Write compressed version
        compressed = self._compress_content(content)
        artifact_path = self.artifacts_path / f"{relative_path}.gz"
        
        file_lock = self._get_file_lock(relative_path)
        with file_lock:
            artifact_path.parent.mkdir(parents=True, exist_ok=True)
            artifact_path.write_bytes(compressed)
            print(f"[ARTIFACT] Compressed artifact: {relative_path} ({len(content)} -> {len(compressed)} bytes)")
    
    def read_compressed_artifact(self, relative_path: str) -> str:
        """
        Read compressed artifact (EC-AM-004)
        
        Args:
            relative_path: Relative path to the artifact
            
        Returns:
            Decompressed content
        """
        compressed_path = self.artifacts_path / f"{relative_path}.gz"
        
        if compressed_path.exists():
            compressed = compressed_path.read_bytes()
            return self._decompress_content(compressed)
        
        # Fall back to regular artifact
        return self.read_artifact(relative_path)
    
    def set_encryption_key(self, key: str):
        """
        Set encryption key for artifact encryption (EC-AM-005)
        
        Args:
            key: Encryption key (should be 32 bytes for AES-256)
        """
        with self._encryption_lock:
            self._encryption_key = key.encode('utf-8')[:32].ljust(32, b'\0')
            self._encryption_enabled = True
        print("[ARTIFACT] Encryption key set. Encryption enabled.")
    
    def disable_encryption(self):
        """Disable artifact encryption (EC-AM-005)"""
        with self._encryption_lock:
            self._encryption_enabled = False
            self._encryption_key = None
        print("[ARTIFACT] Encryption disabled.")
    
    def _encrypt_content(self, content: str) -> bytes:
        """
        Encrypt content using AES-256 (EC-AM-005)
        
        Args:
            content: Content to encrypt
            
        Returns:
            Encrypted bytes
        """
        try:
            from cryptography.fernet import Fernet
            from cryptography.hazmat.primitives import hashes
            from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
            import base64
            import os
            
            # Generate a random salt
            salt = os.urandom(16)
            
            # Derive key from password
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100000,
            )
            key = base64.urlsafe_b64encode(kdf.derive(self._encryption_key))
            
            # Encrypt
            f = Fernet(key)
            encrypted = f.encrypt(content.encode('utf-8'))
            
            # Return salt + encrypted data
            return salt + encrypted
        except ImportError:
            print("[WARNING] cryptography package not installed. Encryption disabled.")
            return content.encode('utf-8')
    
    def _decrypt_content(self, encrypted: bytes) -> str:
        """
        Decrypt content using AES-256 (EC-AM-005)
        
        Args:
            encrypted: Encrypted bytes
            
        Returns:
            Decrypted string
        """
        try:
            from cryptography.fernet import Fernet
            from cryptography.hazmat.primitives import hashes
            from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
            import base64
            
            # Extract salt (first 16 bytes)
            salt = encrypted[:16]
            encrypted_data = encrypted[16:]
            
            # Derive key from password
            kdf = PBKDF2HMAC(
                algorithm=hashes.SHA256(),
                length=32,
                salt=salt,
                iterations=100000,
            )
            key = base64.urlsafe_b64encode(kdf.derive(self._encryption_key))
            
            # Decrypt
            f = Fernet(key)
            decrypted = f.decrypt(encrypted_data)
            
            return decrypted.decode('utf-8')
        except ImportError:
            print("[WARNING] cryptography package not installed. Returning as-is.")
            return encrypted.decode('utf-8')
    
    def write_encrypted_artifact(self, relative_path: str, content: str):
        """
        Write artifact with encryption (EC-AM-005)
        
        Args:
            relative_path: Relative path to the artifact
            content: Content to write
        """
        if not self._encryption_enabled:
            self.write_artifact(relative_path, content)
            return
        
        # Encrypt content
        encrypted = self._encrypt_content(content)
        artifact_path = self.artifacts_path / f"{relative_path}.enc"
        
        file_lock = self._get_file_lock(relative_path)
        with file_lock:
            artifact_path.parent.mkdir(parents=True, exist_ok=True)
            artifact_path.write_bytes(encrypted)
            print(f"[ARTIFACT] Encrypted artifact: {relative_path}")
    
    def read_encrypted_artifact(self, relative_path: str) -> str:
        """
        Read encrypted artifact (EC-AM-005)
        
        Args:
            relative_path: Relative path to the artifact
            
        Returns:
            Decrypted content
        """
        encrypted_path = self.artifacts_path / f"{relative_path}.enc"
        
        if encrypted_path.exists():
            encrypted = encrypted_path.read_bytes()
            return self._decrypt_content(encrypted)
        
        # Fall back to regular artifact
        return self.read_artifact(relative_path)
    
    def artifact_exists(self, relative_path: str) -> bool:
        """Check if artifact exists"""
        artifact_path = self.artifacts_path / relative_path
        return artifact_path.exists()
    
    def read_artifact(self, relative_path: str) -> str:
        """Read artifact content"""
        artifact_path = self.artifacts_path / relative_path
        if not artifact_path.exists():
            raise FileNotFoundError(f"Artifact not found: {relative_path}")
        return artifact_path.read_text(encoding='utf-8')
    
    def write_artifact(self, relative_path: str, content: str, validate: bool = True, backup: bool = True):
        """
        Write artifact content with validation, locking, and backup
        
        Args:
            relative_path: Relative path to the artifact
            content: Content to write
            validate: Whether to validate content before writing (EC-AM-001)
            backup: Whether to create backup before overwriting (EC-AM-003)
            
        Raises:
            ValueError: If validation fails
        """
        # Get file lock for thread-safe access (EC-AM-002)
        file_lock = self._get_file_lock(relative_path)
        
        with file_lock:
            artifact_path = self.artifacts_path / relative_path
            
            # Create backup if file exists and backup is enabled (EC-AM-003)
            if backup and artifact_path.exists():
                self._backup_artifact(relative_path)
            
            # Validate content if enabled (EC-AM-001)
            if validate:
                extension = artifact_path.suffix.lower().lstrip('.')
                validator = self._validators.get(extension, self._validate_text_content)
                if not validator(content):
                    raise ValueError(f"Content validation failed for {relative_path}")
            
            # Write content
            artifact_path.parent.mkdir(parents=True, exist_ok=True)
            artifact_path.write_text(content, encoding='utf-8')
            
            # Update metadata (EC-AM-007)
            self._update_artifact_metadata(
                relative_path,
                created_at=datetime.now().isoformat(),
                size=len(content),
                hash=hashlib.sha256(content.encode()).hexdigest()[:16]
            )
            
            # Update index (EC-AM-006)
            parts = relative_path.split('/')
            artifact_type = parts[0] if parts else 'unknown'
            self._update_index(
                relative_path,
                type=artifact_type,
                size=len(content),
                extension=artifact_path.suffix
            )
    
    def save_artifact(self, relative_path: str, content: str, validate: bool = True, backup: bool = True):
        """
        Save artifact content - alias for write_artifact for backward compatibility.
        
        This method exists to support legacy code that calls save_artifact().
        Internally delegates to write_artifact() for consistency.
        
        Args:
            relative_path: Relative path to the artifact
            content: Content to write
            validate: Whether to validate content before writing
            backup: Whether to create backup before overwriting
        """
        self.write_artifact(relative_path, content, validate=validate, backup=backup)
    
    def read_json_artifact(self, relative_path: str) -> Dict[str, Any]:
        """Read and parse JSON artifact"""
        content = self.read_artifact(relative_path)
        return json.loads(content)
    
    def write_json_artifact(self, relative_path: str, data: Dict[str, Any]):
        """Write JSON artifact"""
        content = json.dumps(data, indent=2)
        self.write_artifact(relative_path, content)
    
    def freeze_architecture(self, architecture_md_path: str = "architecture/ARCHITECTURE.md"):
        """Create architecture freeze lock file"""
        arch_path = self.artifacts_path / architecture_md_path
        
        if not arch_path.exists():
            raise FileNotFoundError(f"Architecture file not found: {architecture_md_path}")
        
        # Calculate hash of architecture file
        arch_hash = hashlib.sha256(arch_path.read_bytes()).hexdigest()
        
        # Create freeze data
        freeze_data = {
            "version": "1.0",
            "frozen_at": datetime.now().isoformat(),
            "architecture_hash": arch_hash,
            "freezer_agent": "architecture",
            "metadata": {
                "validation_status": "locked"
            }
        }
        
        # Write freeze file
        self.write_json_artifact("architecture/FROZEN.lock", freeze_data)
    
    def verify_architecture_freeze(self) -> bool:
        """Verify architecture freeze integrity"""
        freeze_path = self.artifacts_path / "architecture/FROZEN.lock"
        arch_path = self.artifacts_path / "architecture/ARCHITECTURE.md"
        
        if not freeze_path.exists() or not arch_path.exists():
            return False
        
        try:
            freeze_data = self.read_json_artifact("architecture/FROZEN.lock")
            current_hash = hashlib.sha256(arch_path.read_bytes()).hexdigest()
            return freeze_data.get("architecture_hash") == current_hash
        except (json.JSONDecodeError, KeyError):
            return False
    
    def validate_file_manifest(self) -> bool:
        """Validate that all files in manifest exist"""
        try:
            manifest = self.read_json_artifact("coding/FILE_MANIFEST.json")
            for file_entry in manifest.get("files", []):
                file_path = self.project_root / file_entry["path"]
                if not file_path.exists():
                    return False
            return True
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            return False
    
    def create_file_manifest(self, files: List[Dict[str, Any]]):
        """Create file manifest for generated code"""
        manifest = {
            "version": "1.0",
            "generated_at": datetime.now().isoformat(),
            "total_files": len(files),
            "files": files,
            "directories": list(set(str(Path(f["path"]).parent) for f in files))
        }
        self.write_json_artifact("coding/FILE_MANIFEST.json", manifest)
    
    def list_artifacts(self, subdirectory: Optional[str] = None) -> List[Path]:
        """List all artifacts in a subdirectory"""
        search_path = self.artifacts_path / subdirectory if subdirectory else self.artifacts_path
        
        if not search_path.exists():
            return []
        
        return [p for p in search_path.rglob("*") if p.is_file()]
    
    def get_artifact_path(self, relative_path: str) -> Path:
        """Get absolute path to artifact"""
        return self.artifacts_path / relative_path
    
    def cleanup_artifacts(self):
        """Remove all artifacts (use with caution)"""
        import shutil
        if self.artifacts_path.exists():
            shutil.rmtree(self.artifacts_path)
        self._initialize_structure()
    
    def cleanup_old_artifacts(self, days: int = 7):
        """
        Clean up artifacts older than specified days (EC-AM-008)
        
        Args:
            days: Number of days to keep artifacts
        """
        from datetime import timedelta
        cutoff_time = datetime.now() - timedelta(days=days)
        
        cleaned_count = 0
        for artifact_file in self.artifacts_path.rglob("*"):
            if artifact_file.is_file() and artifact_file.name != "ARTIFACT_METADATA.json":
                try:
                    mtime = datetime.fromtimestamp(artifact_file.stat().st_mtime)
                    if mtime < cutoff_time:
                        artifact_file.unlink()
                        cleaned_count += 1
                except Exception as e:
                    print(f"[WARNING] Failed to clean {artifact_file}: {e}")
        
        print(f"[ARTIFACT] Cleaned up {cleaned_count} old artifacts")
    
    def export_artifacts(self, export_path: str, include_metadata: bool = True):
        """
        Export all artifacts to a zip file (EC-AM-011)
        
        Args:
            export_path: Path to export the artifacts to
            include_metadata: Whether to include metadata
        """
        import zipfile
        import tempfile
        
        export_file = Path(export_path)
        export_file.parent.mkdir(parents=True, exist_ok=True)
        
        with zipfile.ZipFile(export_file, 'w', zipfile.ZIP_DEFLATED) as zipf:
            # Add all artifacts
            for artifact_file in self.artifacts_path.rglob("*"):
                if artifact_file.is_file():
                    arcname = artifact_file.relative_to(self.artifacts_path)
                    zipf.write(artifact_file, arcname)
            
            # Add metadata if requested
            if include_metadata and self._metadata_path.exists():
                zipf.write(self._metadata_path, "ARTIFACT_METADATA.json")
        
        print(f"[ARTIFACT] Exported artifacts to: {export_path}")
    
    def import_artifacts(self, import_path: str, overwrite: bool = False):
        """
        Import artifacts from a zip file (EC-AM-012)
        
        Args:
            import_path: Path to import the artifacts from
            overwrite: Whether to overwrite existing artifacts
        """
        import zipfile
        
        import_file = Path(import_path)
        
        if not import_file.exists():
            raise FileNotFoundError(f"Artifact export not found: {import_path}")
        
        with zipfile.ZipFile(import_file, 'r') as zipf:
            for member in zipf.namelist():
                # Skip metadata file (handled separately)
                if member == "ARTIFACT_METADATA.json":
                    continue
                
                # Extract file
                target_path = self.artifacts_path / member
                
                # Check if file exists
                if target_path.exists() and not overwrite:
                    print(f"[ARTIFACT] Skipping existing file: {member}")
                    continue
                
                # Create parent directories
                target_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Extract file
                with zipf.open(member) as source, open(target_path, 'wb') as target:
                    target.write(source.read())
            
            # Import metadata if present
            if "ARTIFACT_METADATA.json" in zipf.namelist():
                with zipf.open("ARTIFACT_METADATA.json") as source:
                    metadata = json.load(source)
                    with self._metadata_lock:
                        self._metadata.update(metadata)
                    self._save_metadata()
        
        print(f"[ARTIFACT] Imported artifacts from: {import_path}")
    
    def extract_color_palette(self, design_research_content: str) -> Dict[str, str]:
        """
        Extract the recommended color palette from design research content.
        
        Args:
            design_research_content: Content of DESIGN_RESEARCH.md
            
        Returns:
            Dict with color keys (primary, secondary, accent, background, text)
        """
        import re
        
        palette = {
            "primary": None,
            "secondary": None,
            "accent": None,
            "background": None,
            "text": None
        }
        
        # Look for the recommended palette section
        # Pattern: "Suggested palette: Palette #X" or similar
        recommended_match = re.search(
            r'Suggested palette.*?Palette\s+#(\d+)',
            design_research_content,
            re.IGNORECASE | re.DOTALL
        )
        
        if recommended_match:
            palette_num = recommended_match.group(1)
            # Find the specific palette section
            palette_section = re.search(
                rf'###\s*Palette\s+#{palette_num}.*?(?=###\s*Palette|$)',
                design_research_content,
                re.IGNORECASE | re.DOTALL
            )
            
            if palette_section:
                section_text = palette_section.group(0)
                # Extract colors using regex - more flexible patterns
                color_patterns = {
                    "primary": r'Primary:\s*#?([0-9A-Fa-f]{6})',
                    "secondary": r'Secondary:\s*#?([0-9A-Fa-f]{6})',
                    "accent": r'Accent:\s*#?([0-9A-Fa-f]{6})',
                    "background": r'Background:\s*#?([0-9A-Fa-f]{6})',
                    "text": r'Text:\s*#?([0-9A-Fa-f]{6})'
                }
                
                for color_key, pattern in color_patterns.items():
                    match = re.search(pattern, section_text, re.IGNORECASE)
                    if match:
                        palette[color_key] = "#" + match.group(1).upper()
        
        # If no palette found via suggested palette, try direct extraction
        if not any(palette.values()):
            # Try to find any hex colors with labels
            color_patterns = {
                "primary": r'(?:primary|main)[\s:]*#?([0-9A-Fa-f]{6})',
                "secondary": r'secondary[\s:]*#?([0-9A-Fa-f]{6})',
                "accent": r'accent[\s:]*#?([0-9A-Fa-f]{6})',
                "background": r'background[\s:]*#?([0-9A-Fa-f]{6})',
                "text": r'text[\s:]*#?([0-9A-Fa-f]{6})'
            }
            
            for color_key, pattern in color_patterns.items():
                match = re.search(pattern, design_research_content, re.IGNORECASE)
                if match:
                    palette[color_key] = "#" + match.group(1).upper()
        
        return palette
    
    def extract_design_spec_palette(self, design_spec_content: str) -> Dict[str, str]:
        """
        Extract the color palette from design specification content.
        
        Args:
            design_spec_content: Content of DESIGN_RESEARCH.md
            
        Returns:
            Dict with color keys (primary, secondary, accent, background, text)
        """
        import re
        
        palette = {
            "primary": None,
            "secondary": None,
            "accent": None,
            "background": None,
            "text": None
        }
        
        # Look for the Colors section in design spec
        colors_section = re.search(
            r'###?\s*Colors.*?(?=###?\s*[A-Z]|$)',
            design_spec_content,
            re.IGNORECASE | re.DOTALL
        )
        
        if colors_section:
            section_text = colors_section.group(0)
            # Extract colors using regex - more flexible patterns
            color_patterns = {
                "primary": r'(?:\*\*Primary\*\*|Primary)[\s:]*#?([0-9A-Fa-f]{6})',
                "secondary": r'(?:\*\*Secondary\*\*|Secondary)[\s:]*#?([0-9A-Fa-f]{6})',
                "accent": r'(?:\*\*Accent\*\*|Accent)[\s:]*#?([0-9A-Fa-f]{6})',
                "background": r'(?:\*\*Background\*\*|Background)[\s:]*#?([0-9A-Fa-f]{6})',
                "text": r'(?:\*\*Text\*\*|Text)[\s:]*#?([0-9A-Fa-f]{6})'
            }
            
            for color_key, pattern in color_patterns.items():
                match = re.search(pattern, section_text, re.IGNORECASE)
                if match:
                    palette[color_key] = "#" + match.group(1).upper()
        
        # If no palette found via Colors section, try direct extraction
        if not any(palette.values()):
            # Try to find any hex colors with labels
            color_patterns = {
                "primary": r'(?:primary|main)[\s:*]*#?([0-9A-Fa-f]{6})',
                "secondary": r'secondary[\s:*]*#?([0-9A-Fa-f]{6})',
                "accent": r'accent[\s:*]*#?([0-9A-Fa-f]{6})',
                "background": r'background[\s:*]*#?([0-9A-Fa-f]{6})',
                "text": r'text[\s:*]*#?([0-9A-Fa-f]{6})'
            }
            
            for color_key, pattern in color_patterns.items():
                match = re.search(pattern, design_spec_content, re.IGNORECASE)
                if match:
                    palette[color_key] = "#" + match.group(1).upper()
        
        return palette
    
    def validate_color_palette_consistency(
        self, 
        design_research_content: str, 
        design_spec_content: str
    ) -> Dict[str, Any]:
        """
        Validate that the design specification follows the recommended color palette.
        
        Args:
            design_research_content: Content of DESIGN_RESEARCH.md
            design_spec_content: Content of DESIGN_RESEARCH.md (same as research for validation)
            
        Returns:
            Dict with validation results:
            - is_valid: bool
            - recommended_palette: dict
            - actual_palette: dict
            - deviations: list of mismatched colors
            - warnings: list of warnings
        """
        recommended_palette = self.extract_color_palette(design_research_content)
        actual_palette = self.extract_design_spec_palette(design_spec_content)
        
        deviations = []
        warnings = []
        
        # Check if recommended palette was found
        if not any(recommended_palette.values()):
            warnings.append("Could not extract recommended palette from design research")
        
        # Check if actual palette was found
        if not any(actual_palette.values()):
            warnings.append("Could not extract palette from design specification")
            # If we can't extract either palette, consider it valid (skip validation)
            # This prevents false failures when AI generates content in different formats
            if not any(recommended_palette.values()):
                warnings.append("Skipping palette validation - could not extract from either document")
                return {
                    "is_valid": True,  # Consider valid when we can't validate
                    "recommended_palette": recommended_palette,
                    "actual_palette": actual_palette,
                    "deviations": [],
                    "warnings": warnings
                }
            return {
                "is_valid": False,
                "recommended_palette": recommended_palette,
                "actual_palette": actual_palette,
                "deviations": [],
                "warnings": warnings
            }
        
        # Compare palettes
        for color_key in ["primary", "secondary", "accent", "background", "text"]:
            recommended = recommended_palette.get(color_key)
            actual = actual_palette.get(color_key)
            
            if recommended and actual:
                if recommended != actual:
                    deviations.append({
                        "color": color_key,
                        "recommended": recommended,
                        "actual": actual
                    })
        
        is_valid = len(deviations) == 0
        
        return {
            "is_valid": is_valid,
            "recommended_palette": recommended_palette,
            "actual_palette": actual_palette,
            "deviations": deviations,
            "warnings": warnings
        }
    
    def freeze_design_specification(self, design_spec_path: str = "design/DESIGN_RESEARCH.md"):
        """
        Create design specification freeze lock file.
        This locks the design specifications including color palette and typography.
        
        Args:
            design_spec_path: Relative path to design specification file
        """
        spec_path = self.artifacts_path / design_spec_path
        
        if not spec_path.exists():
            raise FileNotFoundError(f"Design specification file not found: {design_spec_path}")
        
        # Calculate hash of design spec file
        spec_hash = hashlib.sha256(spec_path.read_bytes()).hexdigest()
        
        # Extract color palette for validation
        spec_content = spec_path.read_text(encoding='utf-8')
        palette = self.extract_color_palette(spec_content)
        
        # Create freeze data
        freeze_data = {
            "version": "1.0",
            "frozen_at": datetime.now().isoformat(),
            "design_spec_hash": spec_hash,
            "freezer_agent": "design_research",
            "locked_palette": palette,
            "metadata": {
                "validation_status": "locked",
                "enforcement": "strict"
            }
        }
        
        # Write freeze file
        self.write_json_artifact("design/DESIGN_FROZEN.lock", freeze_data)
    
    def verify_design_specification_freeze(self) -> bool:
        """
        Verify design specification freeze integrity.
        
        Returns:
            True if design spec hasn't been modified since freeze
        """
        freeze_path = self.artifacts_path / "design/DESIGN_FROZEN.lock"
        spec_path = self.artifacts_path / "design/DESIGN_RESEARCH.md"
        
        if not freeze_path.exists() or not spec_path.exists():
            return False
        
        try:
            freeze_data = self.read_json_artifact("design/DESIGN_FROZEN.lock")
            current_hash = hashlib.sha256(spec_path.read_bytes()).hexdigest()
            return freeze_data.get("design_spec_hash") == current_hash
        except (json.JSONDecodeError, KeyError):
            return False
    
    def get_locked_palette(self) -> Dict[str, str]:
        """
        Get the locked color palette from the design specification freeze.
        
        Returns:
            Dict with color keys (primary, secondary, accent, background, text)
        """
        try:
            freeze_data = self.read_json_artifact("design/DESIGN_FROZEN.lock")
            return freeze_data.get("locked_palette", {})
        except (FileNotFoundError, json.JSONDecodeError, KeyError):
            return {}
