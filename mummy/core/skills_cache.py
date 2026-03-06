"""
Optimized Skills Caching System for MUMMY

Provides LRU caching with TTL support for skills loading,
batch loading capabilities, and intelligent cache invalidation.
"""

from __future__ import annotations

import time
import hashlib
import json
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Callable, Set, Tuple
from threading import RLock
import threading

from .logging import get_logger, LogCategory


@dataclass
class CacheEntry:
    """Single cache entry with metadata"""
    key: str
    value: Any
    created_at: float
    accessed_at: float
    access_count: int = 0
    size_bytes: int = 0
    
    @property
    def age_seconds(self) -> float:
        return time.time() - self.created_at
    
    @property
    def idle_seconds(self) -> float:
        return time.time() - self.accessed_at
    
    def touch(self) -> None:
        """Update access time and count"""
        self.accessed_at = time.time()
        self.access_count += 1


@dataclass
class CacheStats:
    """Cache statistics"""
    hits: int = 0
    misses: int = 0
    evictions: int = 0
    total_entries: int = 0
    total_size_bytes: int = 0
    hit_rate: float = 0.0
    avg_entry_size: float = 0.0
    oldest_entry_age: float = 0.0
    
    def update_hit_rate(self) -> None:
        total = self.hits + self.misses
        self.hit_rate = self.hits / total if total > 0 else 0.0


class LRUCache:
    """
    Thread-safe LRU Cache with TTL support.
    
    Features:
    - O(1) get and put operations
    - Automatic eviction of oldest entries when size limit reached
    - TTL-based expiration
    - Size-based limits (entry count and total bytes)
    - Access statistics tracking
    """
    
    def __init__(
        self,
        max_entries: int = 100,
        max_size_bytes: Optional[int] = None,
        default_ttl_seconds: Optional[int] = None,
        name: str = "default"
    ):
        self.max_entries = max_entries
        self.max_size_bytes = max_size_bytes
        self.default_ttl_seconds = default_ttl_seconds
        self.name = name
        self._logger = get_logger()
        
        # OrderedDict maintains insertion order for LRU
        self._cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self._lock = RLock()
        self._stats = CacheStats()
        
        # Background cleanup thread
        self._cleanup_interval = 60  # seconds
        self._last_cleanup = time.time()
        self._cleanup_lock = threading.Lock()
    
    def _generate_key(self, *args, **kwargs) -> str:
        """Generate a cache key from arguments"""
        key_data = json.dumps({"args": args, "kwargs": kwargs}, sort_keys=True, default=str)
        return hashlib.sha256(key_data.encode()).hexdigest()[:32]
    
    def _evict_if_needed(self, new_entry_size: int = 0) -> None:
        """Evict entries if cache is over limits"""
        with self._lock:
            # Check size limits
            while len(self._cache) >= self.max_entries:
                self._evict_oldest()
            
            if self.max_size_bytes:
                current_size = sum(e.size_bytes for e in self._cache.values())
                while current_size + new_entry_size > self.max_size_bytes and self._cache:
                    self._evict_oldest()
                    current_size = sum(e.size_bytes for e in self._cache.values())
    
    def _evict_oldest(self) -> None:
        """Evict the oldest entry (LRU)"""
        if not self._cache:
            return
        
        # Get oldest entry (first in OrderedDict)
        oldest_key, oldest_entry = self._cache.popitem(last=False)
        self._stats.evictions += 1
        self._stats.total_entries = len(self._cache)
        self._stats.total_size_bytes = sum(e.size_bytes for e in self._cache.values())
        
        self._logger.debug(
            LogCategory.CACHE,
            f"Cache '{self.name}' evicted key: {oldest_key}",
            key=oldest_key,
            age=oldest_entry.age_seconds
        )
    
    def _cleanup_expired(self) -> None:
        """Remove expired entries"""
        with self._cleanup_lock:
            if time.time() - self._last_cleanup < self._cleanup_interval:
                return
            
            self._last_cleanup = time.time()
        
        if not self.default_ttl_seconds:
            return
        
        expired_keys = []
        with self._lock:
            now = time.time()
            for key, entry in self._cache.items():
                if entry.age_seconds > self.default_ttl_seconds:
                    expired_keys.append(key)
        
        for key in expired_keys:
            with self._lock:
                if key in self._cache:
                    entry = self._cache.pop(key)
                    self._stats.total_size_bytes -= entry.size_bytes
                    self._logger.debug(
                        LogCategory.CACHE,
                        f"Cache '{self.name}' expired key: {key}",
                        key=key,
                        age=entry.age_seconds
                    )
        
        self._stats.total_entries = len(self._cache)
    
    def get(self, key: str) -> Optional[Any]:
        """
        Get value from cache.
        
        Returns None if not found or expired.
        Updates access statistics.
        """
        self._cleanup_expired()
        
        with self._lock:
            entry = self._cache.get(key)
            
            if entry is None:
                self._stats.misses += 1
                self._stats.update_hit_rate()
                return None
            
            # Check TTL
            if self.default_ttl_seconds and entry.age_seconds > self.default_ttl_seconds:
                del self._cache[key]
                self._stats.total_size_bytes -= entry.size_bytes
                self._stats.misses += 1
                self._stats.total_entries = len(self._cache)
                self._stats.update_hit_rate()
                return None
            
            # Update access (LRU - move to end)
            entry.touch()
            self._cache.move_to_end(key)
            
            self._stats.hits += 1
            self._stats.update_hit_rate()
            
            return entry.value
    
    def put(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
        """
        Store value in cache.
        
        Automatically evicts oldest entries if size limits reached.
        """
        # Estimate size
        try:
            size = len(json.dumps(value, default=str).encode())
        except (TypeError, ValueError):
            size = 1024  # Default estimate
        
        self._evict_if_needed(size)
        
        with self._lock:
            # If key exists, update it
            if key in self._cache:
                old_entry = self._cache[key]
                self._stats.total_size_bytes -= old_entry.size_bytes
            
            # Create new entry
            now = time.time()
            entry = CacheEntry(
                key=key,
                value=value,
                created_at=now,
                accessed_at=now,
                size_bytes=size
            )
            
            self._cache[key] = entry
            self._cache.move_to_end(key)
            
            self._stats.total_entries = len(self._cache)
            self._stats.total_size_bytes = sum(e.size_bytes for e in self._cache.values())
    
    def invalidate(self, key: str) -> bool:
        """Invalidate a specific cache entry"""
        with self._lock:
            if key in self._cache:
                entry = self._cache.pop(key)
                self._stats.total_size_bytes -= entry.size_bytes
                self._stats.total_entries = len(self._cache)
                return True
            return False
    
    def invalidate_pattern(self, pattern: str) -> int:
        """Invalidate all entries matching a pattern (simple substring match)"""
        keys_to_remove = []
        
        with self._lock:
            for key in self._cache.keys():
                if pattern in key:
                    keys_to_remove.append(key)
            
            for key in keys_to_remove:
                entry = self._cache.pop(key)
                self._stats.total_size_bytes -= entry.size_bytes
            
            self._stats.total_entries = len(self._cache)
        
        return len(keys_to_remove)
    
    def clear(self) -> None:
        """Clear all cache entries"""
        with self._lock:
            self._cache.clear()
            self._stats.total_entries = 0
            self._stats.total_size_bytes = 0
            self._logger.info(
                LogCategory.CACHE,
                f"Cache '{self.name}' cleared"
            )
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        with self._lock:
            stats = {
                "name": self.name,
                "entries": len(self._cache),
                "max_entries": self.max_entries,
                "size_bytes": sum(e.size_bytes for e in self._cache.values()),
                "max_size_bytes": self.max_size_bytes,
                "hits": self._stats.hits,
                "misses": self._stats.misses,
                "evictions": self._stats.evictions,
                "hit_rate": self._stats.hit_rate,
                "default_ttl_seconds": self.default_ttl_seconds
            }
            
            if self._cache:
                ages = [e.age_seconds for e in self._cache.values()]
                stats["oldest_entry_seconds"] = max(ages)
                stats["newest_entry_seconds"] = min(ages)
                stats["avg_entry_age_seconds"] = sum(ages) / len(ages)
            
            return stats
    
    def get_or_compute(
        self, 
        key: str, 
        compute_func: Callable[[], Any],
        ttl_seconds: Optional[int] = None
    ) -> Any:
        """
        Get value from cache or compute and store it.
        
        This is a convenience method for the common pattern of:
        1. Check cache
        2. If miss, compute value
        3. Store in cache
        4. Return value
        """
        value = self.get(key)
        if value is not None:
            return value
        
        value = compute_func()
        self.put(key, value, ttl_seconds)
        return value


class SkillsCache:
    """
    Specialized cache for MUMMY skills with content-based invalidation.
    
    Features:
    - Content hash-based versioning
    - Batch loading support
    - Dependency tracking between skills
    - Automatic reloading on file changes
    """
    
    def __init__(
        self,
        max_entries: int = 100,
        ttl_seconds: int = 1800,  # 30 minutes
        skills_dir: Optional[Path] = None
    ):
        self._cache = LRUCache(
            max_entries=max_entries,
            default_ttl_seconds=ttl_seconds,
            name="skills"
        )
        self._skills_dir = skills_dir
        self._logger = get_logger()
        self._content_hashes: Dict[str, str] = {}
        self._skill_dependencies: Dict[str, Set[str]] = {}
        self._lock = RLock()
    
    def _compute_content_hash(self, content: str) -> str:
        """Compute hash of skill content for versioning"""
        return hashlib.sha256(content.encode()).hexdigest()[:16]
    
    def _get_file_mtime(self, skill_id: str) -> Optional[float]:
        """Get file modification time for a skill"""
        if not self._skills_dir:
            return None
        
        skill_file = self._skills_dir / f"{skill_id}.md"
        if skill_file.exists():
            return skill_file.stat().st_mtime
        return None
    
    def get_skill(self, skill_id: str, loader_func: Callable[[str], Optional[str]]) -> Optional[str]:
        """
        Get skill content from cache or load it.
        
        Args:
            skill_id: Unique identifier for the skill
            loader_func: Function to load skill content if not in cache
            
        Returns:
            Skill content or None if not found
        """
        cache_key = f"skill:{skill_id}"
        
        # Check if file has been modified
        current_mtime = self._get_file_mtime(skill_id)
        if current_mtime:
            with self._lock:
                cached_mtime = self._content_hashes.get(f"mtime:{skill_id}")
                if cached_mtime and current_mtime > float(cached_mtime):
                    # File changed, invalidate cache
                    self._cache.invalidate(cache_key)
                    self._logger.debug(
                        LogCategory.CACHE,
                        f"Skill {skill_id} changed on disk, invalidating cache"
                    )
        
        # Try cache first
        content = self._cache.get(cache_key)
        if content is not None:
            return content
        
        # Load from source
        content = loader_func(skill_id)
        if content is not None:
            # Store in cache
            self._cache.put(cache_key, content)
            
            # Store content hash for change detection
            with self._lock:
                self._content_hashes[f"hash:{skill_id}"] = self._compute_content_hash(content)
                if current_mtime:
                    self._content_hashes[f"mtime:{skill_id}"] = str(current_mtime)
            
            self._logger.debug(
                LogCategory.CACHE,
                f"Loaded and cached skill: {skill_id}",
                size=len(content)
            )
        
        return content
    
    def get_skills_batch(
        self, 
        skill_ids: List[str], 
        loader_func: Callable[[str], Optional[str]]
    ) -> Dict[str, Optional[str]]:
        """
        Load multiple skills efficiently.
        
        Returns dict mapping skill_id to content.
        """
        results = {}
        to_load = []
        
        # Check cache first for all skills
        for skill_id in skill_ids:
            cache_key = f"skill:{skill_id}"
            content = self._cache.get(cache_key)
            if content is not None:
                results[skill_id] = content
            else:
                to_load.append(skill_id)
        
        # Load missing skills
        if to_load:
            self._logger.info(
                LogCategory.CACHE,
                f"Batch loading {len(to_load)} skills",
                cached=len(results),
                to_load=len(to_load)
            )
            
            for skill_id in to_load:
                content = self.get_skill(skill_id, loader_func)
                results[skill_id] = content
        
        return results
    
    def register_dependency(self, skill_id: str, depends_on: str) -> None:
        """Register that one skill depends on another"""
        with self._lock:
            if skill_id not in self._skill_dependencies:
                self._skill_dependencies[skill_id] = set()
            self._skill_dependencies[skill_id].add(depends_on)
    
    def invalidate_with_dependencies(self, skill_id: str) -> int:
        """Invalidate a skill and all skills that depend on it"""
        invalidated = 0
        
        with self._lock:
            # Invalidate the skill itself
            if self._cache.invalidate(f"skill:{skill_id}"):
                invalidated += 1
            
            # Find and invalidate dependent skills
            to_invalidate = [skill_id]
            processed = set()
            
            while to_invalidate:
                current = to_invalidate.pop(0)
                if current in processed:
                    continue
                processed.add(current)
                
                # Find skills that depend on this one
                for sid, deps in self._skill_dependencies.items():
                    if current in deps and sid not in processed:
                        if self._cache.invalidate(f"skill:{sid}"):
                            invalidated += 1
                        to_invalidate.append(sid)
        
        if invalidated > 0:
            self._logger.info(
                LogCategory.CACHE,
                f"Invalidated {invalidated} skills (including dependencies)",
                root_skill=skill_id
            )
        
        return invalidated
    
    def preload_skills(
        self, 
        skill_ids: List[str], 
        loader_func: Callable[[str], Optional[str]]
    ) -> Dict[str, bool]:
        """
        Preload skills into cache.
        
        Returns dict mapping skill_id to success status.
        """
        results = {}
        
        self._logger.info(
            LogCategory.CACHE,
            f"Preloading {len(skill_ids)} skills",
            count=len(skill_ids)
        )
        
        for skill_id in skill_ids:
            content = self.get_skill(skill_id, loader_func)
            results[skill_id] = content is not None
        
        success_count = sum(1 for v in results.values() if v)
        self._logger.info(
            LogCategory.CACHE,
            f"Preloaded {success_count}/{len(skill_ids)} skills successfully",
            success=success_count,
            failed=len(skill_ids) - success_count
        )
        
        return results
    
    def get_stats(self) -> Dict[str, Any]:
        """Get skills cache statistics"""
        stats = self._cache.get_stats()
        with self._lock:
            stats["tracked_files"] = len(self._content_hashes) // 2  # hash + mtime per file
            stats["dependency_graph_size"] = len(self._skill_dependencies)
        return stats
    
    def clear(self) -> None:
        """Clear all cached skills"""
        self._cache.clear()
        with self._lock:
            self._content_hashes.clear()
            self._skill_dependencies.clear()


# Global skills cache instance
_skills_cache: Optional[SkillsCache] = None
_skills_cache_lock = threading.Lock()


def get_skills_cache(
    max_entries: int = 100,
    ttl_seconds: int = 1800,
    skills_dir: Optional[Path] = None
) -> SkillsCache:
    """Get or create the global skills cache"""
    global _skills_cache
    
    with _skills_cache_lock:
        if _skills_cache is None:
            _skills_cache = SkillsCache(
                max_entries=max_entries,
                ttl_seconds=ttl_seconds,
                skills_dir=skills_dir
            )
        return _skills_cache


def reset_skills_cache() -> None:
    """Reset the global skills cache"""
    global _skills_cache
    
    with _skills_cache_lock:
        if _skills_cache:
            _skills_cache.clear()
        _skills_cache = None