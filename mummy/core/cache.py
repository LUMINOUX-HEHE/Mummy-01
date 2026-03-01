"""
Cache Infrastructure for MUMMY
Provides high-performance, thread-safe caching with multiple backends
"""

from __future__ import annotations

import hashlib
import json
import pickle
import threading
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Optional, TypeVar

from .types import CacheProvider
from .logging import get_logger, LogCategory


T = TypeVar('T')


@dataclass
class CacheEntry:
    """A single cache entry with metadata"""
    key: str
    value: Any
    created_at: datetime
    expires_at: Optional[datetime] = None
    access_count: int = 0
    last_accessed: Optional[datetime] = None
    size_bytes: int = 0
    
    @property
    def is_expired(self) -> bool:
        """Check if entry has expired"""
        if self.expires_at is None:
            return False
        return datetime.now() >= self.expires_at
    
    @property
    def age_seconds(self) -> float:
        """Get age of entry in seconds"""
        return (datetime.now() - self.created_at).total_seconds()
    
    def touch(self) -> None:
        """Update access time and count"""
        self.access_count += 1
        self.last_accessed = datetime.now()


class CacheBackend(ABC):
    """Abstract base class for cache backends"""
    
    @abstractmethod
    def get(self, key: str) -> Optional[CacheEntry]:
        """Get entry from cache"""
        pass
    
    @abstractmethod
    def set(self, key: str, entry: CacheEntry) -> None:
        """Set entry in cache"""
        pass
    
    @abstractmethod
    def delete(self, key: str) -> bool:
        """Delete entry from cache"""
        pass
    
    @abstractmethod
    def clear(self) -> None:
        """Clear all entries"""
        pass
    
    @abstractmethod
    def keys(self) -> set[str]:
        """Get all keys in cache"""
        pass
    
    @abstractmethod
    def size(self) -> int:
        """Get number of entries in cache"""
        pass


class MemoryCacheBackend(CacheBackend):
    """In-memory cache backend with thread safety"""
    
    def __init__(self, max_size: int = 1000, max_memory_mb: int = 100):
        """
        Initialize memory cache
        
        Args:
            max_size: Maximum number of entries
            max_memory_mb: Maximum memory usage in MB
        """
        self._cache: Dict[str, CacheEntry] = {}
        self._lock = threading.RLock()
        self._max_size = max_size
        self._max_memory_bytes = max_memory_mb * 1024 * 1024
        self._current_memory_bytes = 0
    
    def get(self, key: str) -> Optional[CacheEntry]:
        """Get entry from cache"""
        with self._lock:
            entry = self._cache.get(key)
            if entry:
                if entry.is_expired:
                    self.delete(key)
                    return None
                entry.touch()
            return entry
    
    def set(self, key: str, entry: CacheEntry) -> None:
        """Set entry in cache"""
        with self._lock:
            # Check if we need to evict
            if key not in self._cache:
                self._ensure_capacity(entry.size_bytes)
            
            # Update memory usage
            if key in self._cache:
                self._current_memory_bytes -= self._cache[key].size_bytes
            
            self._current_memory_bytes += entry.size_bytes
            self._cache[key] = entry
    
    def delete(self, key: str) -> bool:
        """Delete entry from cache"""
        with self._lock:
            if key in self._cache:
                self._current_memory_bytes -= self._cache[key].size_bytes
                del self._cache[key]
                return True
            return False
    
    def clear(self) -> None:
        """Clear all entries"""
        with self._lock:
            self._cache.clear()
            self._current_memory_bytes = 0
    
    def keys(self) -> set[str]:
        """Get all keys in cache"""
        with self._lock:
            return set(self._cache.keys())
    
    def size(self) -> int:
        """Get number of entries in cache"""
        with self._lock:
            return len(self._cache)
    
    def _ensure_capacity(self, new_entry_size: int) -> None:
        """Ensure cache has capacity for new entry"""
        # Check size limit
        if len(self._cache) >= self._max_size:
            self._evict_lru()
        
        # Check memory limit
        while self._current_memory_bytes + new_entry_size > self._max_memory_bytes:
            if not self._evict_lru():
                break  # Cache is empty, can't evict more
    
    def _evict_lru(self) -> bool:
        """Evict least recently used entry"""
        if not self._cache:
            return False
        
        # Find LRU entry
        lru_key = min(
            self._cache.keys(),
            key=lambda k: (
                self._cache[k].last_accessed or datetime.min,
                self._cache[k].access_count
            )
        )
        
        self.delete(lru_key)
        return True


class DiskCacheBackend(CacheBackend):
    """Disk-based cache backend with persistence"""
    
    def __init__(self, cache_dir: Path, max_size_mb: int = 1000):
        """
        Initialize disk cache
        
        Args:
            cache_dir: Directory to store cache files
            max_size_mb: Maximum disk usage in MB
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._max_size_bytes = max_size_mb * 1024 * 1024
        self._index: Dict[str, Dict[str, Any]] = {}
        self._load_index()
    
    def _get_entry_path(self, key: str) -> Path:
        """Get file path for cache entry"""
        # Use hash of key as filename
        key_hash = hashlib.sha256(key.encode()).hexdigest()
        return self.cache_dir / f"{key_hash[:2]}" / f"{key_hash[2:]}.cache"
    
    def _load_index(self) -> None:
        """Load cache index from disk"""
        index_path = self.cache_dir / "cache_index.json"
        if index_path.exists():
            try:
                with open(index_path, 'r') as f:
                    self._index = json.load(f)
            except Exception:
                self._index = {}
    
    def _save_index(self) -> None:
        """Save cache index to disk"""
        index_path = self.cache_dir / "cache_index.json"
        try:
            with open(index_path, 'w') as f:
                json.dump(self._index, f)
        except Exception:
            pass
    
    def get(self, key: str) -> Optional[CacheEntry]:
        """Get entry from cache"""
        with self._lock:
            if key not in self._index:
                return None
            
            entry_data = self._index[key]
            entry_path = self._get_entry_path(key)
            
            if not entry_path.exists():
                del self._index[key]
                self._save_index()
                return None
            
            # Check expiration
            expires_at = entry_data.get('expires_at')
            if expires_at:
                expires_dt = datetime.fromisoformat(expires_at)
                if datetime.now() >= expires_dt:
                    self.delete(key)
                    return None
            
            # Load value
            try:
                with open(entry_path, 'rb') as f:
                    value = pickle.load(f)
                
                entry = CacheEntry(
                    key=key,
                    value=value,
                    created_at=datetime.fromisoformat(entry_data['created_at']),
                    expires_at=expires_dt,
                    access_count=entry_data.get('access_count', 0) + 1,
                    last_accessed=datetime.now(),
                    size_bytes=entry_data.get('size_bytes', 0)
                )
                
                # Update index
                self._index[key]['access_count'] = entry.access_count
                self._index[key]['last_accessed'] = entry.last_accessed.isoformat()
                self._save_index()
                
                return entry
            except Exception:
                self.delete(key)
                return None
    
    def set(self, key: str, entry: CacheEntry) -> None:
        """Set entry in cache"""
        with self._lock:
            entry_path = self._get_entry_path(key)
            entry_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Serialize value
            try:
                serialized = pickle.dumps(entry.value)
                entry.size_bytes = len(serialized)
                
                # Write to disk
                with open(entry_path, 'wb') as f:
                    f.write(serialized)
                
                # Update index
                self._index[key] = {
                    'created_at': entry.created_at.isoformat(),
                    'expires_at': entry.expires_at.isoformat() if entry.expires_at else None,
                    'access_count': entry.access_count,
                    'last_accessed': entry.last_accessed.isoformat() if entry.last_accessed else None,
                    'size_bytes': entry.size_bytes
                }
                
                self._save_index()
                self._ensure_capacity()
            except Exception:
                pass
    
    def delete(self, key: str) -> bool:
        """Delete entry from cache"""
        with self._lock:
            if key not in self._index:
                return False
            
            entry_path = self._get_entry_path(key)
            if entry_path.exists():
                entry_path.unlink()
            
            del self._index[key]
            self._save_index()
            return True
    
    def clear(self) -> None:
        """Clear all entries"""
        with self._lock:
            # Delete all cache files
            for key in list(self._index.keys()):
                self.delete(key)
    
    def keys(self) -> set[str]:
        """Get all keys in cache"""
        with self._lock:
            return set(self._index.keys())
    
    def size(self) -> int:
        """Get number of entries in cache"""
        with self._lock:
            return len(self._index)
    
    def _ensure_capacity(self) -> None:
        """Ensure cache doesn't exceed size limit"""
        total_size = sum(
            entry_data.get('size_bytes', 0)
            for entry_data in self._index.values()
        )
        
        while total_size > self._max_size_bytes and self._index:
            # Find LRU entry
            lru_key = min(
                self._index.keys(),
                key=lambda k: (
                    self._index[k].get('last_accessed', ''),
                    self._index[k].get('access_count', 0)
                )
            )
            
            if lru_key in self._index:
                total_size -= self._index[lru_key].get('size_bytes', 0)
                self.delete(lru_key)


class HybridCache(CacheProvider):
    """
    Hybrid cache with memory and disk backends.
    Uses memory for hot data and disk for cold data.
    """
    
    def __init__(
        self,
        memory_max_size: int = 100,
        memory_max_mb: int = 50,
        disk_cache_dir: Optional[Path] = None,
        disk_max_mb: int = 1000
    ):
        """
        Initialize hybrid cache
        
        Args:
            memory_max_size: Max entries in memory cache
            memory_max_mb: Max memory for cache in MB
            disk_cache_dir: Directory for disk cache
            disk_max_mb: Max disk usage in MB
        """
        if disk_cache_dir is None:
            disk_cache_dir = Path.home() / ".mummy_cache"
        
        self.memory_cache = MemoryCacheBackend(memory_max_size, memory_max_mb)
        self.disk_cache = DiskCacheBackend(disk_cache_dir, disk_max_mb)
        self._lock = threading.RLock()
        self._logger = get_logger()
    
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache (memory first, then disk)"""
        # Try memory cache first
        entry = self.memory_cache.get(key)
        if entry:
            self._logger.debug(
                LogCategory.CACHE,
                f"Cache hit (memory): {key}",
                cache_type="memory",
                key=key
            )
            return entry.value
        
        # Try disk cache
        entry = self.disk_cache.get(key)
        if entry:
            self._logger.debug(
                LogCategory.CACHE,
                f"Cache hit (disk): {key}",
                cache_type="disk",
                key=key
            )
            # Promote to memory cache
            self.memory_cache.set(key, entry)
            return entry.value
        
        self._logger.debug(
            LogCategory.CACHE,
            f"Cache miss: {key}",
            key=key
        )
        return None
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """
        Set value in cache
        
        Args:
            key: Cache key
            value: Value to cache
            ttl: Time to live in seconds (None = no expiration)
        """
        # Calculate expiration
        expires_at = None
        if ttl:
            expires_at = datetime.now() + timedelta(seconds=ttl)
        
        # Estimate size
        try:
            size_bytes = len(pickle.dumps(value))
        except Exception:
            size_bytes = 0
        
        # Create entry
        entry = CacheEntry(
            key=key,
            value=value,
            created_at=datetime.now(),
            expires_at=expires_at,
            size_bytes=size_bytes
        )
        
        # Set in both caches
        with self._lock:
            self.memory_cache.set(key, entry)
            self.disk_cache.set(key, entry)
        
        self._logger.debug(
            LogCategory.CACHE,
            f"Cache set: {key}",
            key=key,
            ttl=ttl,
            size_bytes=size_bytes
        )
    
    def delete(self, key: str) -> bool:
        """Delete value from cache"""
        with self._lock:
            memory_deleted = self.memory_cache.delete(key)
            disk_deleted = self.disk_cache.delete(key)
            return memory_deleted or disk_deleted
    
    def clear(self) -> None:
        """Clear all cache entries"""
        with self._lock:
            self.memory_cache.clear()
            self.disk_cache.clear()
        
        self._logger.info(
            LogCategory.CACHE,
            "Cache cleared"
        )
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        return {
            'memory': {
                'size': self.memory_cache.size(),
                'keys': len(self.memory_cache.keys())
            },
            'disk': {
                'size': self.disk_cache.size(),
                'keys': len(self.disk_cache.keys())
            }
        }
    
    def cleanup_expired(self) -> int:
        """Clean up expired entries, returns count of removed entries"""
        removed = 0
        
        # Clean memory cache (expired entries are auto-removed on access)
        # We need to scan for expired entries
        for key in list(self.memory_cache.keys()):
            entry = self.memory_cache.get(key)
            if entry and entry.is_expired:
                self.memory_cache.delete(key)
                removed += 1
        
        # Disk cache handles expiration on get, but we can scan
        for key in list(self.disk_cache.keys()):
            entry = self.disk_cache.get(key)
            if entry is None:  # Was expired and removed
                removed += 1
        
        if removed > 0:
            self._logger.info(
                LogCategory.CACHE,
                f"Cleaned up {removed} expired entries"
            )
        
        return removed


def generate_cache_key(*args: Any, **kwargs: Any) -> str:
    """
    Generate a cache key from arguments
    
    Args:
        *args: Positional arguments
        **kwargs: Keyword arguments
        
    Returns:
        Cache key string
    """
    # Create a deterministic string representation
    parts = []
    
    for arg in args:
        if isinstance(arg, (str, int, float, bool)):
            parts.append(str(arg))
        else:
            parts.append(hashlib.sha256(str(arg).encode()).hexdigest())
    
    for key, value in sorted(kwargs.items()):
        parts.append(f"{key}={value}")
    
    key_string = "|".join(parts)
    return hashlib.sha256(key_string.encode()).hexdigest()


# Global cache instance
_cache: Optional[HybridCache] = None


def get_cache() -> HybridCache:
    """
    Get the global cache instance
    
    Returns:
        HybridCache instance
    """
    global _cache
    if _cache is None:
        _cache = HybridCache()
    return _cache


def configure_cache(
    memory_max_size: int = 100,
    memory_max_mb: int = 50,
    disk_cache_dir: Optional[Path] = None,
    disk_max_mb: int = 1000
) -> HybridCache:
    """
    Configure the global cache
    
    Args:
        memory_max_size: Max entries in memory cache
        memory_max_mb: Max memory for cache in MB
        disk_cache_dir: Directory for disk cache
        disk_max_mb: Max disk usage in MB
        
    Returns:
        Configured cache instance
    """
    global _cache
    _cache = HybridCache(memory_max_size, memory_max_mb, disk_cache_dir, disk_max_mb)
    return _cache
