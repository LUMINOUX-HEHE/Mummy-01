"""
Skills Manager V2 for MUMMY
Production-grade skills management with advanced caching, lazy loading, and performance optimization
"""

from __future__ import annotations

import asyncio
import json
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import (
    Any, Dict, List, Optional, Set, TypeVar
)

import threading
from functools import lru_cache

from .types import Result, Skill, SkillScore
from .logging import get_logger, LogCategory
from .cache import get_cache
from .skill_learning import (
    SkillLearningEngine,
    LearningStatus,
    LearningSource,
    get_skill_learning_engine
)


T = TypeVar('T')


class SkillLoadingStrategy(Enum):
    """Strategy for loading skills"""
    EAGER = "eager"  # Load all at startup
    LAZY = "lazy"  # Load on demand
    HYBRID = "hybrid"  # Preload common, lazy load others


@dataclass
class SkillIndexEntry:
    """Entry in the skills index"""
    id: str
    name: str
    description: str
    category: str
    risk: str = "low"
    source: str = "internal"
    path: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    file_size_bytes: int = 0
    last_modified: Optional[datetime] = None


@dataclass
class SkillCacheEntry:
    """Cached skill entry"""
    skill_id: str
    content: str
    loaded_at: datetime
    access_count: int = 0
    last_accessed: Optional[datetime] = None
    size_bytes: int = 0


class SkillRepository(ABC):
    """Abstract repository for skill storage"""
    
    @abstractmethod
    async def load_index(self) -> Result[List[SkillIndexEntry]]:
        """Load skills index"""
        pass
    
    @abstractmethod
    async def load_skill_content(self, skill_id: str) -> Result[str]:
        """Load skill content by ID"""
        pass
    
    @abstractmethod
    async def skill_exists(self, skill_id: str) -> bool:
        """Check if skill exists"""
        pass
    
    @abstractmethod
    async def get_skill_path(self, skill_id: str) -> Optional[Path]:
        """Get file path for skill"""
        pass


class FileSystemSkillRepository(SkillRepository):
    """File system based skill repository"""
    
    def __init__(self, skills_base_path: Path):
        self.skills_base_path = Path(skills_base_path)
        self._logger = get_logger()
        self._index_cache: Optional[List[SkillIndexEntry]] = None
        self._index_lock = threading.Lock()
    
    async def load_index(self) -> Result[List[SkillIndexEntry]]:
        """Load skills index from JSON file"""
        with self._index_lock:
            if self._index_cache is not None:
                return Result.success(self._index_cache)
        
        index_path = self.skills_base_path.parent / "skills_index.json"
        
        try:
            if not index_path.exists():
                self._logger.warning(
                    LogCategory.SKILLS,
                    f"Skills index not found: {index_path}"
                )
                return Result.success([])
            
            with open(index_path, 'r', encoding='utf-8') as f:
                index_data = json.load(f)
            
            # Parse index entries
            entries = []
            for item in index_data:
                entry = SkillIndexEntry(
                    id=item.get('id', ''),
                    name=item.get('name', ''),
                    description=item.get('description', ''),
                    category=item.get('category', ''),
                    risk=item.get('risk', 'low'),
                    source=item.get('source', 'internal'),
                    path=item.get('path'),
                    tags=item.get('tags', []),
                    dependencies=item.get('dependencies', []),
                    file_size_bytes=item.get('file_size_bytes', 0),
                    last_modified=datetime.fromisoformat(item['last_modified']) if item.get('last_modified') else None
                )
                entries.append(entry)
            
            self._index_cache = entries
            self._logger.info(
                LogCategory.SKILLS,
                f"Loaded {len(entries)} skills from index"
            )
            
            return Result.success(entries)
            
        except json.JSONDecodeError as e:
            return Result.failure(f"Invalid JSON in skills index: {e}")
        except Exception as e:
            return Result.failure(f"Failed to load skills index: {e}")
    
    async def load_skill_content(self, skill_id: str) -> Result[str]:
        """Load skill content from file"""
        # Get skill path
        skill_path = await self._resolve_skill_path(skill_id)
        
        if skill_path is None:
            return Result.failure(f"Skill not found: {skill_id}")
        
        try:
            with open(skill_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            self._logger.debug(
                LogCategory.SKILLS,
                f"Loaded skill: {skill_id} ({len(content)} chars)",
                skill_id=skill_id,
                size=len(content)
            )
            
            return Result.success(content)
            
        except FileNotFoundError:
            return Result.failure(f"Skill file not found: {skill_path}")
        except Exception as e:
            return Result.failure(f"Failed to load skill {skill_id}: {e}")
    
    async def skill_exists(self, skill_id: str) -> bool:
        """Check if skill file exists"""
        skill_path = await self._resolve_skill_path(skill_id)
        return skill_path is not None and skill_path.exists()
    
    async def get_skill_path(self, skill_id: str) -> Optional[Path]:
        """Resolve skill file path"""
        # Try multiple resolution strategies
        strategies = [
            self._resolve_by_id,
            self._resolve_by_path_field,
            self._resolve_by_name
        ]
        
        for strategy in strategies:
            path = await strategy(skill_id)
            if path and path.exists():
                return path
        
        return None
    
    async def _resolve_by_id(self, skill_id: str) -> Optional[Path]:
        """Resolve by direct skill ID"""
        path = self.skills_base_path / skill_id / "SKILL.md"
        return path if path.exists() else None
    
    async def _resolve_by_path_field(self, skill_id: str) -> Optional[Path]:
        """Resolve using path field from index"""
        if self._index_cache is None:
            await self.load_index()
        
        skill = next((s for s in self._index_cache if s.id == skill_id), None)
        if skill and skill.path:
            # Remove 'skills/' prefix if present
            path_str = skill.path
            if path_str.startswith('skills/'):
                path_str = path_str[8:]
            path = self.skills_base_path / path_str / "SKILL.md"
            return path if path.exists() else None
        
        return None
    
    async def _resolve_by_name(self, skill_id: str) -> Optional[Path]:
        """Resolve by skill name"""
        if self._index_cache is None:
            await self.load_index()
        
        skill = next((s for s in self._index_cache if s.id == skill_id), None)
        if skill and skill.name:
            path = self.skills_base_path / skill.name / "SKILL.md"
            return path if path.exists() else None
        
        return None


class SkillsCache:
    """High-performance skills cache with LRU eviction"""
    
    def __init__(self, max_size: int = 100, ttl_seconds: int = 3600):
        """
        Initialize skills cache
        
        Args:
            max_size: Maximum number of skills to cache
            ttl_seconds: Time-to-live for cache entries
        """
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        
        self._cache: Dict[str, SkillCacheEntry] = {}
        self._access_order: List[str] = []
        self._lock = threading.RLock()
        self._logger = get_logger()
    
    def get(self, skill_id: str) -> Optional[str]:
        """Get skill from cache"""
        with self._lock:
            entry = self._cache.get(skill_id)
            
            if entry is None:
                return None
            
            # Check if expired
            if datetime.now() - entry.loaded_at > timedelta(seconds=self.ttl_seconds):
                self._remove_entry(skill_id)
                return None
            
            # Update access info
            entry.access_count += 1
            entry.last_accessed = datetime.now()
            
            # Move to end of access order (LRU)
            if skill_id in self._access_order:
                self._access_order.remove(skill_id)
            self._access_order.append(skill_id)
            
            self._logger.debug(
                LogCategory.SKILLS,
                f"Cache hit: {skill_id} (access count: {entry.access_count})",
                skill_id=skill_id,
                access_count=entry.access_count
            )
            
            return entry.content
    
    def set(self, skill_id: str, content: str) -> None:
        """Set skill in cache"""
        with self._lock:
            # Check if already cached
            if skill_id in self._cache:
                self._remove_entry(skill_id)
            
            # Create cache entry
            entry = SkillCacheEntry(
                skill_id=skill_id,
                content=content,
                loaded_at=datetime.now(),
                size_bytes=len(content.encode('utf-8'))
            )
            
            # Evict if at capacity
            while len(self._cache) >= self.max_size:
                self._evict_lru()
            
            # Add to cache
            self._cache[skill_id] = entry
            self._access_order.append(skill_id)
            
            self._logger.debug(
                LogCategory.SKILLS,
                f"Cached skill: {skill_id} ({entry.size_bytes} bytes)",
                skill_id=skill_id,
                size_bytes=entry.size_bytes
            )
    
    def _remove_entry(self, skill_id: str) -> None:
        """Remove entry from cache"""
        if skill_id in self._cache:
            del self._cache[skill_id]
        if skill_id in self._access_order:
            self._access_order.remove(skill_id)
    
    def _evict_lru(self) -> None:
        """Evict least recently used entry"""
        if not self._access_order:
            return
        
        lru_id = self._access_order.pop(0)
        entry = self._cache.get(lru_id)
        
        self._logger.debug(
            LogCategory.SKILLS,
            f"Evicted LRU skill: {lru_id} (accessed {entry.access_count} times)",
            skill_id=lru_id,
            access_count=entry.access_count
        )
        
        self._remove_entry(lru_id)
    
    def clear(self) -> None:
        """Clear all cache entries"""
        with self._lock:
            self._cache.clear()
            self._access_order.clear()
            self._logger.info(LogCategory.SKILLS, "Skills cache cleared")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        with self._lock:
            total_size = sum(e.size_bytes for e in self._cache.values())
            return {
                'size': len(self._cache),
                'max_size': self.max_size,
                'total_bytes': total_size,
                'hit_rate': self._calculate_hit_rate()
            }
    
    def _calculate_hit_rate(self) -> float:
        """Calculate cache hit rate"""
        # This would need tracking of hits/misses
        return 0.0


class ContextDetector:
    """Detects technology contexts from text"""
    
    # Pre-compiled regex patterns for performance
    PATTERNS = {
        'python': re.compile(r'\b(python|py|django|flask|fastapi|celery|pandas|numpy|poetry|pip)\b', re.IGNORECASE),
        'javascript': re.compile(r'\b(javascript|js|node|nodejs|express|react|vue|angular|npm|yarn|pnpm)\b', re.IGNORECASE),
        'typescript': re.compile(r'\b(typescript|ts|tsx|angular|nest|deno)\b', re.IGNORECASE),
        'go': re.compile(r'\b(go|golang|gopher|gorilla)\b', re.IGNORECASE),
        'rust': re.compile(r'\b(rust|cargo|tokio)\b', re.IGNORECASE),
        'java': re.compile(r'\b(java|spring|maven|gradle|quarkus)\b', re.IGNORECASE),
        'csharp': re.compile(r'\b(c#|csharp|\.net|dotnet|asp|blazor)\b', re.IGNORECASE),
        'php': re.compile(r'\b(php|laravel|symfony|composer)\b', re.IGNORECASE),
        'ruby': re.compile(r'\b(ruby|rails|sinatra|gem)\b', re.IGNORECASE),
        'react': re.compile(r'\b(react|reactjs|jsx|tsx|next\.js|nextjs|gatsby|remix|react query)\b', re.IGNORECASE),
        'vue': re.compile(r'\b(vue|vuejs|nuxt|nuxtjs|vite|pinia)\b', re.IGNORECASE),
        'angular': re.compile(r'\b(angular|angularjs|ionic)\b', re.IGNORECASE),
        'svelte': re.compile(r'\b(svelte|sveltekit|sapper)\b', re.IGNORECASE),
        'tailwind': re.compile(r'\b(tailwind|tailwindcss|tw)\b', re.IGNORECASE),
        'mui': re.compile(r'\b(mui|material ui|material-ui)\b', re.IGNORECASE),
        'chakra': re.compile(r'\b(chakra|chakra ui)\b', re.IGNORECASE),
        'antd': re.compile(r'\b(antd|ant design)\b', re.IGNORECASE),
        'bootstrap': re.compile(r'\b(bootstrap|bs)\b', re.IGNORECASE),
        'api': re.compile(r'\b(api|rest|graphql|endpoint|backend|server|grpc)\b', re.IGNORECASE),
        'database': re.compile(r'\b(database|db|sql|nosql|postgres|postgresql|mysql|mongodb|prisma|typeorm|sequelize)\b', re.IGNORECASE),
        'auth': re.compile(r'\b(auth|authentication|authorization|login|jwt|oauth|openid|saml|session)\b', re.IGNORECASE),
        'websocket': re.compile(r'\b(websocket|ws|socket\.io|real-time|realtime)\b', re.IGNORECASE),
        'devops': re.compile(r'\b(devops|ci/cd|cicd|docker|kubernetes|k8s|deployment|terraform|ansible|helm)\b', re.IGNORECASE),
        'testing': re.compile(r'\b(test|testing|jest|pytest|vitest|cypress|playwright|selenium|unit test|integration test|e2e)\b', re.IGNORECASE),
        'monitoring': re.compile(r'\b(monitoring|logging|observability|prometheus|grafana|elk|elasticsearch|datadog|sentry)\b', re.IGNORECASE),
        'architecture': re.compile(r'\b(architecture|design|pattern|microservice|monolith|microservices|serverless|event-driven)\b', re.IGNORECASE),
        'security': re.compile(r'\b(security|secure|vulnerability|encryption|auth|owasp|pentest|penetration)\b', re.IGNORECASE),
        'performance': re.compile(r'\b(performance|optimization|caching|cdn|load balancing|scalability)\b', re.IGNORECASE),
        'ai': re.compile(r'\b(ai|artificial intelligence|machine learning|ml|llm|gpt|claude|openai|anthropic)\b', re.IGNORECASE),
        'rag': re.compile(r'\b(rag|retrieval|vector|embedding|pinecone|weaviate|chromadb|qdrant)\b', re.IGNORECASE),
        'nlp': re.compile(r'\b(nlp|natural language|text processing|tokenization)\b', re.IGNORECASE),
        'cv': re.compile(r'\b(computer vision|image processing|opencv|yolo)\b', re.IGNORECASE),
        'mobile': re.compile(r'\b(mobile|ios|android|react native|flutter|swift|kotlin|expo|capacitor)\b', re.IGNORECASE),
        'pwa': re.compile(r'\b(pwa|progressive web app|service worker|manifest)\b', re.IGNORECASE),
        'cloud': re.compile(r'\b(cloud|aws|azure|gcp|serverless|lambda|functions)\b', re.IGNORECASE),
        'aws': re.compile(r'\b(aws|amazon web services|ec2|s3|rds|dynamodb|lambda|api gateway)\b', re.IGNORECASE),
        'azure': re.compile(r'\b(azure|microsoft azure|app service|azure functions|cosmos db)\b', re.IGNORECASE),
        'gcp': re.compile(r'\b(gcp|google cloud|cloud run|cloud functions|firebase)\b', re.IGNORECASE),
        'data': re.compile(r'\b(data|analytics|etl|pipeline|data engineering|data science)\b', re.IGNORECASE),
        'bigdata': re.compile(r'\b(big data|spark|hadoop|kafka|airflow|dbt)\b', re.IGNORECASE),
        'blockchain': re.compile(r'\b(blockchain|web3|crypto|ethereum|solidity|smart contract|defi)\b', re.IGNORECASE),
        'gaming': re.compile(r'\b(game|gaming|unity|unreal|godot|game engine)\b', re.IGNORECASE),
        'iot': re.compile(r'\b(iot|internet of things|embedded|arduino|raspberry pi|esp32)\b', re.IGNORECASE),
        'docs': re.compile(r'\b(documentation|docs|swagger|openapi|api docs|readme)\b', re.IGNORECASE),
    }
    
    # Frontend frameworks that are mutually exclusive
    FRONTEND_FRAMEWORKS = {'react', 'vue', 'angular', 'svelte'}
    
    @classmethod
    def detect(cls, text: str) -> Set[str]:
        """
        Detect technology contexts from text
        
        Args:
            text: Text to analyze
            
        Returns:
            Set of detected context keywords
        """
        text_lower = text.lower()
        detected = set()
        
        for context, pattern in cls.PATTERNS.items():
            if pattern.search(text_lower):
                detected.add(context)
        
        return detected
    
    @classmethod
    def detect_with_framework_resolution(cls, text: str) -> Set[str]:
        """
        Detect technology contexts with automatic frontend framework resolution.
        
        This method enforces a single frontend framework choice when multiple
        frameworks are detected. Priority order: angular > react > vue > svelte
        
        Args:
            text: Text to analyze
            
        Returns:
            Set of detected context keywords with resolved framework
        """
        detected = cls.detect(text)
        
        # Resolve frontend framework conflicts
        detected_frameworks = detected & cls.FRONTEND_FRAMEWORKS
        if len(detected_frameworks) > 1:
            # Priority-based resolution: Angular > React > Vue > Svelte
            # Angular is most specific (requires TypeScript, has distinct patterns)
            # React is next most common
            # Vue and Svelte are less common
            priority_order = ['angular', 'react', 'vue', 'svelte']
            
            selected_framework = None
            for framework in priority_order:
                if framework in detected_frameworks:
                    selected_framework = framework
                    break
            
            if selected_framework:
                # Remove other frameworks, keep only the selected one
                removed = detected_frameworks - {selected_framework}
                detected -= removed
                
                # Log the resolution
                import logging
                logger = logging.getLogger('mummy.context_detector')
                logger.info(
                    f"[CONTEXT_DETECTOR] Resolved frontend framework conflict: "
                    f"detected {detected_frameworks}, selected '{selected_framework}'"
                )
        
        return detected
    
    @classmethod
    @lru_cache(maxsize=1000)
    def get_agent_keywords(cls, agent_name: str) -> List[str]:
        """
        Get keywords relevant to a specific agent (cached)
        
        Args:
            agent_name: Name of the agent
            
        Returns:
            List of relevant keywords
        """
        keywords = {
            'planner': ['plan', 'planning', 'requirement', 'architecture', 'design', 'task', 'milestone'],
            'architecture': ['architecture', 'design', 'pattern', 'structure', 'component', 'system'],
            'design_research': ['design', 'research', 'ui', 'ux', 'color', 'typography', 'layout'],
            'backend_coding': ['backend', 'api', 'server', 'database', 'auth', 'code', 'implement'],
            'frontend_coding': ['frontend', 'ui', 'component', 'react', 'vue', 'angular', 'code'],
            'testing': ['test', 'testing', 'verify', 'validate', 'check', 'quality'],
            'bug_analysis': ['bug', 'error', 'issue', 'debug', 'fix', 'problem'],
            'fix_planner': ['fix', 'plan', 'solution', 'resolve', 'repair'],
            'fixer': ['fix', 'repair', 'solve', 'implement', 'code'],
            'verifier': ['verify', 'validate', 'check', 'review', 'quality'],
        }
        return keywords.get(agent_name, [])


class SkillsManagerV2:
    """
    Production-grade skills manager with:
    - Advanced caching with LRU eviction
    - Lazy loading strategy
    - Parallel skill loading
    - Context detection with regex
    - Performance metrics
    """
    
    def __init__(
        self,
        skills_base_path: Optional[Path] = None,
        loading_strategy: SkillLoadingStrategy = SkillLoadingStrategy.HYBRID,
        cache_size: int = 100,
        cache_ttl_seconds: int = 3600
    ):
        """
        Initialize skills manager
        
        Args:
            skills_base_path: Path to skills directory
            loading_strategy: Strategy for loading skills
            cache_size: Maximum skills to cache
            cache_ttl_seconds: Cache time-to-live
        """
        if skills_base_path is None:
            skills_base_path = Path(__file__).parent.parent / ".agent" / "skills" / "skills"
        
        self.skills_base_path = Path(skills_base_path)
        self.loading_strategy = loading_strategy
        
        # Initialize components
        self._logger = get_logger()
        self._cache = get_cache()
        self._skills_cache = SkillsCache(cache_size, cache_ttl_seconds)
        self._repository = FileSystemSkillRepository(self.skills_base_path)
        self._context_detector = ContextDetector()
        
        # Initialize skill learning engine
        self._learning_engine = get_skill_learning_engine()
        
        # Statistics
        self._stats_lock = threading.Lock()
        self._stats = {
            'skills_loaded': 0,
            'skills_cached': 0,
            'cache_hits': 0,
            'cache_misses': 0,
            'total_load_time': 0.0
        }
        
        # Preload common skills if hybrid strategy
        self._common_skills: Set[str] = set()
        if loading_strategy == SkillLoadingStrategy.HYBRID:
            self._common_skills = {
                'clean-code', 'testing-patterns', 'react-best-practices',
                'typescript-pro', 'python-pro', 'api-design-principles'
            }
        
        self._logger.info(
            LogCategory.SKILLS,
            f"Skills Manager V2 initialized with strategy: {loading_strategy.value}",
            strategy=loading_strategy.value
        )
    
    async def initialize(self) -> Result[None]:
        """Initialize skills manager and preload if needed"""
        try:
            # Load skills index
            result = await self._repository.load_index()
            if result.is_failure:
                return Result.failure(f"Failed to load skills index: {result.error}")
            
            self._skills_index = result.value
            
            # Preload common skills if hybrid strategy
            if self.loading_strategy == SkillLoadingStrategy.HYBRID:
                await self._preload_common_skills()
            
            self._logger.info(
                LogCategory.SKILLS,
                f"Skills Manager initialized with {len(self._skills_index)} skills"
            )
            
            return Result.success(None)
            
        except Exception as e:
            return Result.failure(f"Failed to initialize skills manager: {e}")
    
    async def _preload_common_skills(self) -> None:
        """Preload commonly used skills"""
        self._logger.info(
            LogCategory.SKILLS,
            f"Preloading {len(self._common_skills)} common skills"
        )
        
        for skill_id in self._common_skills:
            await self.get_skill(skill_id)
    
    async def get_skill(self, skill_id: str) -> Result[str]:
        """
        Get skill content with caching
        
        Args:
            skill_id: ID of skill to load
            
        Returns:
            Result with skill content or error
        """
        # Check cache first
        cached = self._skills_cache.get(skill_id)
        if cached is not None:
            with self._stats_lock:
                self._stats['cache_hits'] += 1
            return Result.success(cached)
        
        # Cache miss - load from repository
        with self._stats_lock:
            self._stats['cache_misses'] += 1
        
        start_time = time.perf_counter()
        result = await self._repository.load_skill_content(skill_id)
        load_time = time.perf_counter() - start_time
        
        if result.is_success:
            # Cache the skill
            self._skills_cache.set(skill_id, result.value)
            
            with self._stats_lock:
                self._stats['skills_loaded'] += 1
                self._stats['skills_cached'] += 1
                self._stats['total_load_time'] += load_time
            
            self._logger.debug(
                LogCategory.SKILLS,
                f"Loaded skill: {skill_id} in {load_time:.3f}s",
                skill_id=skill_id,
                load_time=load_time
            )
        
        return result
    
    async def get_skills_batch(self, skill_ids: List[str]) -> Dict[str, Result[str]]:
        """
        Get multiple skills in parallel
        
        Args:
            skill_ids: List of skill IDs to load
            
        Returns:
            Dict mapping skill ID to result
        """
        # Check which skills are already cached
        cached_results = {}
        uncached_ids = []
        
        for skill_id in skill_ids:
            cached = self._skills_cache.get(skill_id)
            if cached is not None:
                cached_results[skill_id] = Result.success(cached)
                with self._stats_lock:
                    self._stats['cache_hits'] += 1
            else:
                uncached_ids.append(skill_id)
                with self._stats_lock:
                    self._stats['cache_misses'] += 1
        
        # Load uncached skills in parallel
        if uncached_ids:
            tasks = [self._repository.load_skill_content(sid) for sid in uncached_ids]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            for i, skill_id in enumerate(uncached_ids):
                result = results[i]
                if isinstance(result, Exception):
                    cached_results[skill_id] = Result.failure(str(result))
                elif result.is_success:
                    # Cache the skill
                    self._skills_cache.set(skill_id, result.value)
                    cached_results[skill_id] = result
                    
                    with self._stats_lock:
                        self._stats['skills_loaded'] += 1
                        self._stats['skills_cached'] += 1
                else:
                    cached_results[skill_id] = result
        
        return cached_results
    
    async def find_relevant_skills(
        self,
        task_text: str,
        agent_name: str,
        limit: int = 20
    ) -> Result[List[SkillScore]]:
        """
        Find relevant skills based on task context and agent role
        
        Args:
            task_text: The task description
            agent_name: Name of the agent
            limit: Maximum number of skills to return
            
        Returns:
            Result with list of scored skills
        """
        try:
            # Detect contexts from task with framework conflict resolution
            contexts = self._context_detector.detect_with_framework_resolution(task_text)
            
            if contexts:
                self._logger.debug(
                    LogCategory.SKILLS,
                    f"Detected contexts: {', '.join(contexts)}",
                    contexts=list(contexts)
                )
            
            # Get agent keywords
            agent_keywords = ContextDetector.get_agent_keywords(agent_name)
            
            # Score each skill
            scored_skills = []
            task_words = set(re.findall(r'\b\w+\b', task_text.lower()))
            
            for skill in self._skills_index:
                score = 0.0
                matched_contexts = set()
                
                # Check context matches (highest priority)
                for context in contexts:
                    if (context in skill.name.lower() or 
                        context in skill.description.lower() or 
                        context in skill.category.lower()):
                        score += 3.0
                        matched_contexts.add(context)
                
                # Check agent keyword matches
                for keyword in agent_keywords:
                    if (keyword in skill.name.lower() or 
                        keyword in skill.description.lower() or 
                        keyword in skill.category.lower()):
                        score += 2.0
                
                # Check word overlap
                skill_words = set(re.findall(r'\b\w+\b', skill.description.lower()))
                overlap = task_words & skill_words
                score += len(overlap) * 0.2
                
                # Bonus for exact phrase matches
                task_lower = task_text.lower()
                for phrase in re.findall(r'\b\w+\s+\w+\b', task_lower):
                    if phrase in skill.description.lower():
                        score += 0.5
                
                if score > 0:
                    skill_obj = Skill(
                        id=skill.id,
                        name=skill.name,
                        description=skill.description,
                        category=skill.category,
                        risk=skill.risk,
                        source=skill.source,
                        path=skill.path
                    )
                    scored_skills.append(SkillScore(
                        skill=skill_obj,
                        score=round(score, 2),
                        matched_contexts=matched_contexts
                    ))
            
            # Sort by score and return top N
            scored_skills.sort(key=lambda x: x.score, reverse=True)
            
            top_skills = scored_skills[:limit]
            
            self._logger.debug(
                LogCategory.SKILLS,
                f"Found {len(top_skills)} relevant skills for {agent_name}",
                agent=agent_name,
                count=len(top_skills)
            )
            
            return Result.success(top_skills)
            
        except Exception as e:
            return Result.failure(f"Failed to find relevant skills: {e}")
    
    async def get_agent_skills(
        self,
        agent_name: str,
        task_text: str,
        limit: int = 20
    ) -> Result[str]:
        """
        Get formatted skills for an agent
        
        Args:
            agent_name: Name of the agent
            task_text: The task description
            limit: Maximum number of skills to load
            
        Returns:
            Result with formatted skills string
        """
        # Find relevant skills
        result = await self.find_relevant_skills(task_text, agent_name, limit)
        
        if result.is_failure:
            return Result.failure(result.error)
        
        scored_skills = result.value
        
        if not scored_skills:
            self._logger.info(
                LogCategory.SKILLS,
                f"No relevant skills found for {agent_name}",
                agent=agent_name
            )
            return Result.success("")
        
        # Load skills in parallel
        skill_ids = [s.skill.id for s in scored_skills]
        load_results = await self.get_skills_batch(skill_ids)
        
        # Format learned skills
        learned_skills = []
        failed_skills = []
        
        for skill_id, load_result in load_results.items():
            if load_result.is_success:
                skill = next((s for s in scored_skills if s.skill.id == skill_id), None)
                if skill:
                    learned_skills.append({
                        'id': skill_id,
                        'name': skill.skill.name,
                        'description': skill.skill.description,
                        'content': load_result.value
                    })
            else:
                failed_skills.append(skill_id)
        
        if failed_skills:
            self._logger.warning(
                LogCategory.SKILLS,
                f"Failed to load {len(failed_skills)} skills: {', '.join(failed_skills[:5])}",
                failed_count=len(failed_skills)
            )
        
        # Format output
        return Result.success(self._format_learned_skills(learned_skills))
    
    def _format_learned_skills(self, learned_skills: List[Dict[str, Any]]) -> str:
        """Format learned skills into a readable string"""
        if not learned_skills:
            return ""
        
        output = []
        output.append("=" * 80)
        output.append("LEARNED SKILLS")
        output.append("=" * 80)
        output.append(f"\nYou have learned {len(learned_skills)} skills relevant to your task:\n")
        
        for i, skill in enumerate(learned_skills, 1):
            output.append(f"### Skill {i}: {skill['name']}")
            output.append(f"**ID:** {skill['id']}")
            output.append(f"**Description:** {skill['description']}")
            output.append("")
            output.append("**Skill Content:**")
            output.append("-" * 80)
            output.append(skill['content'])
            output.append("-" * 80)
            output.append("")
        
        output.append("=" * 80)
        output.append("END OF LEARNED SKILLS")
        output.append("=" * 80)
        output.append("")
        
        return "\n".join(output)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get skills manager statistics"""
        with self._stats_lock:
            stats = self._stats.copy()
        
        # Add cache stats
        stats['cache_stats'] = self._skills_cache.get_stats()
        
        # Calculate hit rate
        total_requests = stats['cache_hits'] + stats['cache_misses']
        if total_requests > 0:
            stats['cache_hit_rate'] = stats['cache_hits'] / total_requests
        else:
            stats['cache_hit_rate'] = 0.0
        
        # Calculate average load time
        if stats['skills_loaded'] > 0:
            stats['avg_load_time'] = stats['total_load_time'] / stats['skills_loaded']
        else:
            stats['avg_load_time'] = 0.0
        
        return stats
    
    def clear_cache(self) -> None:
        """Clear skills cache"""
        self._skills_cache.clear()
        self._logger.info(LogCategory.SKILLS, "Skills cache cleared")

    async def learn_skills_with_tracking(
        self,
        agent_name: str,
        task_text: str,
        limit: int = 20,
        track_learning: bool = True
    ) -> Result[str]:
        """
        Learn skills with full tracking in the skill learning engine.
        
        This method:
        1. Finds relevant skills for the task
        2. Loads the skill content
        3. Records each skill as learned in the learning engine
        4. Returns formatted skills string
        
        Args:
            agent_name: Name of the agent
            task_text: The task description
            limit: Maximum number of skills to learn
            track_learning: Whether to track learning in the engine
            
        Returns:
            Result with formatted learned skills
        """
        # Find relevant skills
        result = await self.find_relevant_skills(task_text, agent_name, limit)
        
        if result.is_failure:
            return Result.failure(result.error)
        
        scored_skills = result.value
        
        if not scored_skills:
            self._logger.info(
                LogCategory.SKILLS,
                f"No relevant skills found for {agent_name}",
                agent=agent_name
            )
            return Result.success("")
        
        # Load skills in parallel
        skill_ids = [s.skill.id for s in scored_skills]
        load_results = await self.get_skills_batch(skill_ids)
        
        # Track learning if enabled
        if track_learning:
            for skill_id, load_result in load_results.items():
                if load_result.is_success:
                    self._learning_engine.learn_skill(
                        skill_id=skill_id,
                        agent_name=agent_name,
                        task_context=task_text[:200],  # Truncate for storage
                        source=LearningSource.TASK_CONTEXT
                    )
        
        # Format learned skills
        learned_skills = []
        failed_skills = []
        
        for skill_id, load_result in load_results.items():
            if load_result.is_success:
                skill = next((s for s in scored_skills if s.skill.id == skill_id), None)
                if skill:
                    learned_skills.append({
                        'id': skill_id,
                        'name': skill.skill.name,
                        'description': skill.skill.description,
                        'content': load_result.value,
                        'score': skill.score
                    })
            else:
                failed_skills.append(skill_id)
        
        if failed_skills:
            self._logger.warning(
                LogCategory.SKILLS,
                f"Failed to load {len(failed_skills)} skills: {', '.join(failed_skills[:5])}",
                failed_count=len(failed_skills)
            )
        
        # Format output
        return Result.success(self._format_learned_skills(learned_skills))

    def record_skill_outcome(
        self,
        skill_id: str,
        agent_name: str,
        success: bool,
        error_message: Optional[str] = None
    ) -> Result[None]:
        """
        Record the outcome of using a skill.
        
        This updates the proficiency score based on whether
        the skill usage was successful.
        
        Args:
            skill_id: ID of the skill used
            agent_name: Name of the agent
            success: Whether the skill usage was successful
            error_message: Error message if failed
            
        Returns:
            Result indicating success/failure
        """
        return self._learning_engine.record_skill_usage(
            skill_id=skill_id,
            agent_name=agent_name,
            success=success,
            error_message=error_message
        )

    def get_learning_metrics(self, agent_name: str) -> Dict[str, Any]:
        """
        Get learning metrics for an agent.
        
        Args:
            agent_name: Name of the agent
            
        Returns:
            Dictionary with learning metrics
        """
        return self._learning_engine.get_metrics(agent_name).to_dict()

    def get_learned_skills(
        self,
        agent_name: str,
        status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get learned skills for an agent.
        
        Args:
            agent_name: Name of the agent
            status: Optional status filter (not_learned, learning, learned, needs_review, mastered)
            
        Returns:
            List of learned skill records
        """
        status_enum = None
        if status:
            try:
                status_enum = LearningStatus(status)
            except ValueError:
                pass
        
        records = self._learning_engine.get_agent_skills(agent_name, status_enum)
        return [r.to_dict() for r in records]

    def recommend_new_skills(
        self,
        agent_name: str,
        task_context: str,
        available_skill_ids: List[str],
        limit: int = 5
    ) -> Result[List[str]]:
        """
        Recommend new skills for an agent based on learning history.
        
        Args:
            agent_name: Name of the agent
            task_context: Current task context
            available_skill_ids: IDs of available skills
            limit: Maximum recommendations
            
        Returns:
            Result with list of recommended skill IDs
        """
        return self._learning_engine.recommend_skills(
            agent_name=agent_name,
            task_context=task_context,
            available_skill_ids=available_skill_ids,
            limit=limit
        )


# Global instance
_skills_manager_v2: Optional[SkillsManagerV2] = None


def get_skills_manager_v2(
    skills_base_path: Optional[Path] = None,
    loading_strategy: SkillLoadingStrategy = SkillLoadingStrategy.HYBRID,
    cache_size: int = 100,
    cache_ttl_seconds: int = 3600
) -> SkillsManagerV2:
    """Get or create global skills manager instance"""
    global _skills_manager_v2
    if _skills_manager_v2 is None:
        _skills_manager_v2 = SkillsManagerV2(
            skills_base_path=skills_base_path,
            loading_strategy=loading_strategy,
            cache_size=cache_size,
            cache_ttl_seconds=cache_ttl_seconds
        )
    return _skills_manager_v2


__all__ = [
    'SkillsManagerV2',
    'SkillRepository',
    'FileSystemSkillRepository',
    'SkillsCache',
    'ContextDetector',
    'SkillLoadingStrategy',
    'SkillIndexEntry',
    'SkillCacheEntry',
    'get_skills_manager_v2',
    # Learning exports
    'LearningStatus',
    'LearningSource',
]
