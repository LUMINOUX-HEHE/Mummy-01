"""
Skills Manager for MUMMY
Manages skill discovery, selection, and learning for agents

DEPRECATED: This module is deprecated. Use mummy.core.skills_manager_v2 instead.
For migration guide, see mummy/MIGRATION_PLAN.md.
"""

import warnings

# Show deprecation warning when module is imported
warnings.warn(
    "mummy.skills_manager is deprecated. Use 'from mummy.core.skills_manager_v2 import SkillsManagerV2' instead. "
    "See mummy/MIGRATION_PLAN.md for migration guide.",
    DeprecationWarning,
    stacklevel=2
)

import json
import re
import time
from pathlib import Path
from typing import Dict, List, Set, Any, Optional
from collections import OrderedDict
import threading


class TTLCache:
    """
    Thread-safe LRU cache with TTL (Time-To-Live) support.
    
    Features:
    - LRU eviction when maxsize is reached
    - TTL-based automatic expiration
    - Thread-safe operations
    """
    
    def __init__(self, maxsize: int = 100, ttl: int = 3600):
        """
        Initialize TTL cache.
        
        Args:
            maxsize: Maximum number of items to cache (LRU eviction)
            ttl: Time-to-live in seconds (default: 1 hour)
        """
        self._maxsize = maxsize
        self._ttl = ttl
        self._cache: OrderedDict = OrderedDict()
        self._timestamps: Dict[str, float] = {}
        self._lock = threading.RLock()
        self._stats = {
            'hits': 0,
            'misses': 0,
            'evictions': 0,
            'expirations': 0
        }
    
    def get(self, key: str) -> Optional[Any]:
        """Get item from cache, returns None if not found or expired."""
        with self._lock:
            if key not in self._cache:
                self._stats['misses'] += 1
                return None
            
            # Check TTL expiration
            timestamp = self._timestamps.get(key, 0)
            if time.time() - timestamp > self._ttl:
                # Item expired
                del self._cache[key]
                del self._timestamps[key]
                self._stats['expirations'] += 1
                self._stats['misses'] += 1
                return None
            
            # Move to end (most recently used)
            self._cache.move_to_end(key)
            self._stats['hits'] += 1
            return self._cache[key]
    
    def set(self, key: str, value: Any) -> None:
        """Set item in cache with current timestamp."""
        with self._lock:
            # If key exists, update it
            if key in self._cache:
                self._cache.move_to_end(key)
                self._cache[key] = value
                self._timestamps[key] = time.time()
                return
            
            # Check if we need to evict
            while len(self._cache) >= self._maxsize:
                # Remove oldest item (LRU)
                oldest_key = next(iter(self._cache))
                del self._cache[oldest_key]
                del self._timestamps[oldest_key]
                self._stats['evictions'] += 1
            
            # Add new item
            self._cache[key] = value
            self._timestamps[key] = time.time()
    
    def clear(self) -> None:
        """Clear all items from cache."""
        with self._lock:
            self._cache.clear()
            self._timestamps.clear()
    
    def cleanup_expired(self) -> int:
        """Remove all expired items. Returns count of removed items."""
        with self._lock:
            current_time = time.time()
            expired_keys = [
                key for key, timestamp in self._timestamps.items()
                if current_time - timestamp > self._ttl
            ]
            for key in expired_keys:
                del self._cache[key]
                del self._timestamps[key]
                self._stats['expirations'] += 1
            return len(expired_keys)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        with self._lock:
            total_requests = self._stats['hits'] + self._stats['misses']
            hit_rate = self._stats['hits'] / total_requests if total_requests > 0 else 0
            return {
                **self._stats,
                'size': len(self._cache),
                'maxsize': self._maxsize,
                'ttl': self._ttl,
                'hit_rate': f"{hit_rate:.2%}"
            }


class SkillsManager:
    """
    Manages skills for agents with dynamic skill discovery and learning.
    
    New Workflow:
    1. Agent reads the assigned task
    2. Agent picks skills according to their needs
    3. Agent learns those skills (loads skill content)
    4. Agent performs the task with learned skills
    
    Improved caching with LRU eviction and TTL-based expiration.
    """
    
    # Cache configuration
    DEFAULT_CACHE_MAXSIZE = 100
    DEFAULT_CACHE_TTL = 3600  # 1 hour
    
    def __init__(self, skills_index_path: Optional[str] = None, 
                 cache_maxsize: int = None, cache_ttl: int = None):
        """
        Initialize the Skills Manager

        Args:
            skills_index_path: Path to skills_index.json (default: .agent/skills/skills_index.json)
            cache_maxsize: Maximum number of skills to cache (default: 100)
            cache_ttl: Cache TTL in seconds (default: 3600 = 1 hour)
        """
        # Check if skills are enabled FIRST - skip expensive loading if disabled
        self._enabled = True
        try:
            import yaml
            config_path = Path(__file__).parent / "config.yaml"
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            self._enabled = config.get('skills', {}).get('enabled', True)
        except Exception:
            pass  # Assume enabled if config can't be read
        
        if not self._enabled:
            print("[SKILLS] Skills Manager DISABLED in config - skipping skill index loading")
            self.skills_index = []
            self._context_patterns = {}
            self._learned_skills_cache = TTLCache(maxsize=1, ttl=1)
            self._stats = {'skills_loaded': 0, 'skills_failed': 0, 'skills_cached': 0}
            return
        
        if skills_index_path is None:
            # Use cross-platform path resolution
            skills_index_path = Path(__file__).parent.parent / ".agent" / "skills" / "skills_index.json"
        else:
            skills_index_path = Path(skills_index_path)

        self.skills_index_path = skills_index_path
        # The skills_base_path is the directory containing skill folders
        # Structure: .agent/skills/skills_index.json and .agent/skills/skills/{skill_id}/SKILL.md
        self.skills_base_path = skills_index_path.parent / "skills"

        # Thread-safe caching with LRU and TTL
        self._cache_lock = threading.RLock()
        self._skills_cache: Dict[str, Dict[str, Any]] = {}
        
        # Use TTLCache for learned skills with LRU eviction
        cache_size = cache_maxsize or self.DEFAULT_CACHE_MAXSIZE
        cache_ttl = cache_ttl or self.DEFAULT_CACHE_TTL
        self._learned_skills_cache = TTLCache(maxsize=cache_size, ttl=cache_ttl)

        # Statistics tracking
        self._stats = {
            'skills_loaded': 0,
            'skills_failed': 0,
            'skills_cached': 0
        }

        # Load skills index
        self._load_skills_index()

        # Context patterns for skill detection
        self._context_patterns = self._build_context_patterns()

        print(f"[SKILLS] Skills Manager initialized with {len(self.skills_index)} skills")
        print(f"[SKILLS] Skills base path: {self.skills_base_path}")
        print(f"[SKILLS] Cache config: maxsize={cache_size}, ttl={cache_ttl}s")
    
    def _load_skills_index(self):
        """Load the skills index from JSON file"""
        try:
            with open(self.skills_index_path, 'r', encoding='utf-8') as f:
                self.skills_index = json.load(f)
            print(f"[SKILLS] Loaded {len(self.skills_index)} skills from index")
        except FileNotFoundError:
            print(f"[WARNING] Skills index not found at {self.skills_index_path}")
            self.skills_index = []
        except json.JSONDecodeError as e:
            print(f"[ERROR] Failed to parse skills index: {e}")
            self.skills_index = []
    
    def _build_context_patterns(self) -> Dict[str, List[str]]:
        """
        Build context patterns for skill detection

        Returns:
            Dict mapping context keywords to skill categories
        """
        return {
            # Languages
            'python': ['python', 'py', 'django', 'flask', 'fastapi', 'celery', 'pandas', 'numpy', 'poetry', 'pip'],
            'javascript': ['javascript', 'js', 'node', 'nodejs', 'express', 'react', 'vue', 'angular', 'npm', 'yarn', 'pnpm'],
            'typescript': ['typescript', 'ts', 'tsx', 'angular', 'nest', 'deno'],
            'go': ['go', 'golang', 'gopher', 'gorilla'],
            'rust': ['rust', 'cargo', 'tokio'],
            'java': ['java', 'spring', 'maven', 'gradle', 'quarkus'],
            'csharp': ['c#', 'csharp', '.net', 'dotnet', 'asp', 'blazor'],
            'php': ['php', 'laravel', 'symfony', 'composer'],
            'ruby': ['ruby', 'rails', 'sinatra', 'gem'],

            # Frontend Frameworks
            'react': ['react', 'reactjs', 'jsx', 'tsx', 'next.js', 'nextjs', 'gatsby', 'remix', 'react query'],
            'vue': ['vue', 'vuejs', 'nuxt', 'nuxtjs', 'vite', 'pinia'],
            'angular': ['angular', 'angularjs', 'ionic'],
            'svelte': ['svelte', 'sveltekit', 'sapper'],
            'solid': ['solid', 'solidjs'],
            'qwik': ['qwik', 'qwikcity'],

            # UI Libraries
            'tailwind': ['tailwind', 'tailwindcss', 'tw'],
            'mui': ['mui', 'material ui', 'material-ui'],
            'chakra': ['chakra', 'chakra ui'],
            'antd': ['antd', 'ant design'],
            'bootstrap': ['bootstrap', 'bs'],

            # Backend
            'api': ['api', 'rest', 'graphql', 'endpoint', 'backend', 'server', 'grpc'],
            'database': ['database', 'db', 'sql', 'nosql', 'postgres', 'postgresql', 'mysql', 'mongodb', 'prisma', 'typeorm', 'sequelize'],
            'auth': ['auth', 'authentication', 'authorization', 'login', 'jwt', 'oauth', 'openid', 'saml', 'session'],
            'websocket': ['websocket', 'ws', 'socket.io', 'real-time', 'realtime'],

            # DevOps & Infrastructure
            'devops': ['devops', 'ci/cd', 'cicd', 'docker', 'kubernetes', 'k8s', 'deployment', 'terraform', 'ansible', 'helm'],
            'testing': ['test', 'testing', 'jest', 'pytest', 'vitest', 'cypress', 'playwright', 'selenium', 'unit test', 'integration test', 'e2e'],
            'monitoring': ['monitoring', 'logging', 'observability', 'prometheus', 'grafana', 'elk', 'elasticsearch', 'datadog', 'sentry'],

            # Architecture
            'architecture': ['architecture', 'design', 'pattern', 'microservice', 'monolith', 'microservices', 'serverless', 'event-driven'],
            'security': ['security', 'secure', 'vulnerability', 'encryption', 'auth', 'owasp', 'pentest', 'penetration'],
            'performance': ['performance', 'optimization', 'caching', 'cdn', 'load balancing', 'scalability'],

            # AI/ML
            'ai': ['ai', 'artificial intelligence', 'machine learning', 'ml', 'llm', 'gpt', 'claude', 'openai', 'anthropic'],
            'rag': ['rag', 'retrieval', 'vector', 'embedding', 'pinecone', 'weaviate', 'chromadb', 'qdrant'],
            'nlp': ['nlp', 'natural language', 'text processing', 'tokenization'],
            'cv': ['computer vision', 'image processing', 'opencv', 'yolo'],

            # Mobile
            'mobile': ['mobile', 'ios', 'android', 'react native', 'flutter', 'swift', 'kotlin', 'expo', 'capacitor'],
            'pwa': ['pwa', 'progressive web app', 'service worker', 'manifest'],

            # Cloud Platforms
            'cloud': ['cloud', 'aws', 'azure', 'gcp', 'serverless', 'lambda', 'functions'],
            'aws': ['aws', 'amazon web services', 'ec2', 's3', 'rds', 'dynamodb', 'lambda', 'api gateway'],
            'azure': ['azure', 'microsoft azure', 'app service', 'azure functions', 'cosmos db'],
            'gcp': ['gcp', 'google cloud', 'cloud run', 'cloud functions', 'firebase'],

            # Data
            'data': ['data', 'analytics', 'etl', 'pipeline', 'data engineering', 'data science'],
            'bigdata': ['big data', 'spark', 'hadoop', 'kafka', 'airflow', 'dbt'],

            # Blockchain
            'blockchain': ['blockchain', 'web3', 'crypto', 'ethereum', 'solidity', 'smart contract', 'defi'],

            # Game Development
            'gaming': ['game', 'gaming', 'unity', 'unreal', 'godot', 'game engine'],

            # IoT
            'iot': ['iot', 'internet of things', 'embedded', 'arduino', 'raspberry pi', 'esp32'],

            # Documentation
            'docs': ['documentation', 'docs', 'swagger', 'openapi', 'api docs', 'readme'],
        }
    
    # Frontend frameworks that are mutually exclusive
    FRONTEND_FRAMEWORKS = {'react', 'vue', 'angular', 'svelte'}
    
    def detect_context_from_task(self, task_text: str) -> Set[str]:
        """
        Detect technology contexts from task description
        
        Args:
            task_text: The task description text
            
        Returns:
            Set of detected context keywords
        """
        task_lower = task_text.lower()
        detected_contexts = set()
        
        for context, patterns in self._context_patterns.items():
            for pattern in patterns:
                if pattern.lower() in task_lower:
                    detected_contexts.add(context)
                    break
        
        return detected_contexts
    
    def detect_context_with_framework_resolution(self, task_text: str) -> Set[str]:
        """
        Detect technology contexts with automatic frontend framework resolution.
        
        This method enforces a single frontend framework choice when multiple
        frameworks are detected. Priority order: angular > react > vue > svelte
        
        Args:
            task_text: The task description text
            
        Returns:
            Set of detected context keywords with resolved framework
        """
        detected = self.detect_context_from_task(task_text)
        
        # Resolve frontend framework conflicts
        detected_frameworks = detected & self.FRONTEND_FRAMEWORKS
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
                
                print(f"[SKILLS] Resolved frontend framework conflict: detected {detected_frameworks}, selected '{selected_framework}'")
        
        return detected
    
    def find_relevant_skills(self, task_text: str, agent_name: str, limit: int = 20, min_score: float = 1.0) -> List[Dict[str, Any]]:
        """
        Find relevant skills based on task context and agent role

        Args:
            task_text: The task description
            agent_name: Name of the agent (e.g., 'planner', 'backend_coding')
            limit: Maximum number of skills to return
            min_score: Minimum relevance score to include a skill

        Returns:
            List of relevant skill dictionaries with _score field
        """
        # Detect contexts from task with framework conflict resolution
        contexts = self.detect_context_with_framework_resolution(task_text)

        if contexts:
            print(f"[SKILLS] Detected contexts: {', '.join(contexts)}")

        # Score each skill based on relevance
        scored_skills = []

        for skill in self.skills_index:
            score = 0.0
            skill_id = skill.get('id', '')
            skill_name = skill.get('name', '')
            skill_desc = skill.get('description', '').lower()
            skill_category = skill.get('category', '').lower()

            # Check if skill matches detected contexts (highest priority)
            for context in contexts:
                if context in skill_name.lower() or context in skill_desc or context in skill_category:
                    score += 3.0  # High score for context match

            # Check if skill matches agent role
            agent_keywords = self._get_agent_keywords(agent_name)
            for keyword in agent_keywords:
                if keyword in skill_name.lower() or keyword in skill_desc or keyword in skill_category:
                    score += 2.0  # Medium score for agent relevance

            # Check if skill keywords appear in task (word overlap)
            task_words = set(re.findall(r'\b\w+\b', task_text.lower()))
            skill_words = set(re.findall(r'\b\w+\b', skill_desc))
            overlap = task_words & skill_words
            score += len(overlap) * 0.2  # Small score for word overlap

            # Bonus for exact phrase matches in description
            task_lower = task_text.lower()
            for phrase in re.findall(r'\b\w+\s+\w+\b', task_lower):  # 2-word phrases
                if phrase in skill_desc:
                    score += 0.5

            if score >= min_score:
                # Store score for debugging
                skill_copy = skill.copy()
                skill_copy['_score'] = round(score, 2)
                scored_skills.append((skill_copy, score))

        # Sort by score (descending) and return top skills
        scored_skills.sort(key=lambda x: x[1], reverse=True)

        # Log top scores for debugging
        if scored_skills:
            print(f"[SKILLS] Found {len(scored_skills)} skills meeting threshold {min_score}:")
            for i, (skill, score) in enumerate(scored_skills[:5], 1):
                print(f"[SKILLS]   {i}. {skill.get('name')}: {score:.2f}")

        return [skill for skill, _ in scored_skills[:limit]]
    
    def _get_agent_keywords(self, agent_name: str) -> List[str]:
        """
        Get keywords relevant to a specific agent
        
        Args:
            agent_name: Name of the agent
            
        Returns:
            List of relevant keywords
        """
        agent_keywords = {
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
        return agent_keywords.get(agent_name, [])
    
    def learn_skill(self, skill_id: str) -> Optional[str]:
        """
        Learn a skill by loading its content from the SKILL.md file

        Args:
            skill_id: ID of the skill to learn

        Returns:
            Skill content as string, or None if not found
        """
        # Check cache first (TTLCache handles expiration automatically)
        cached_content = self._learned_skills_cache.get(skill_id)
        if cached_content is not None:
            self._stats['skills_cached'] += 1
            print(f"[SKILLS] Using cached skill: {skill_id}")
            return cached_content

        # Find skill in index
        skill = next((s for s in self.skills_index if s.get('id') == skill_id), None)
        if not skill:
            print(f"[SKILLS] ERROR: Skill not found in index: {skill_id}")
            self._stats['skills_failed'] += 1
            return None

        # Try multiple path resolution strategies
        skill_path = None
        attempted_paths = []

        # Strategy 1: Direct skill_id path (most common)
        # .agent/skills/skills/{skill_id}/SKILL.md
        path1 = self.skills_base_path / skill_id / "SKILL.md"
        attempted_paths.append(str(path1))
        if path1.exists():
            skill_path = path1

        # Strategy 2: Use the 'path' field from index if available
        # The path field might be like "skills/angular" or "angular"
        if not skill_path and 'path' in skill:
            path_from_index = skill['path']
            # Remove 'skills/' prefix if present to avoid duplication
            if path_from_index.startswith('skills/'):
                path_from_index = path_from_index[8:]  # Remove 'skills/' prefix
            path2 = self.skills_base_path / path_from_index / "SKILL.md"
            attempted_paths.append(str(path2))
            if path2.exists():
                skill_path = path2

        # Strategy 3: Try with just the skill name
        if not skill_path and 'name' in skill:
            path3 = self.skills_base_path / skill['name'] / "SKILL.md"
            attempted_paths.append(str(path3))
            if path3.exists():
                skill_path = path3

        # If no path found, log error
        if not skill_path:
            print(f"[SKILLS] ERROR: Skill file not found for '{skill_id}'")
            print("[SKILLS] Attempted paths:")
            for p in attempted_paths:
                print(f"[SKILLS]   - {p}")
            print(f"[SKILLS] Skills base path: {self.skills_base_path}")
            self._stats['skills_failed'] += 1
            return None

        # Load skill content
        try:
            with open(skill_path, 'r', encoding='utf-8') as f:
                skill_content = f.read()

            # Cache the learned skill using TTLCache
            self._learned_skills_cache.set(skill_id, skill_content)
            self._stats['skills_loaded'] += 1

            print(f"[SKILLS] [OK] Learned skill: {skill_id} ({len(skill_content)} chars)")
            return skill_content

        except Exception as e:
            print(f"[SKILLS] ERROR: Failed to load skill {skill_id}: {e}")
            print(f"[SKILLS] Path: {skill_path}")
            self._stats['skills_failed'] += 1
            return None
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics including hit rate and evictions."""
        return self._learned_skills_cache.get_stats()
    
    def clear_learned_cache(self) -> None:
        """Clear the learned skills cache only."""
        self._learned_skills_cache.clear()
        print("[SKILLS] Learned skills cache cleared")
    
    def cleanup_expired_cache(self) -> int:
        """Remove expired items from cache. Returns count of removed items."""
        removed = self._learned_skills_cache.cleanup_expired()
        if removed > 0:
            print(f"[SKILLS] Cleaned up {removed} expired cache entries")
        return removed
    
    def get_agent_skills(self, agent_name: str, task_text: str, 
                         max_skills: int = 10, min_score: float = 1.0,
                         max_content_chars: int = 2000) -> str:
        """
        Get skills for an agent based on their task

        This implements the new workflow:
        1. Agent reads the assigned task (task_text)
        2. Agent picks skills according to their needs (find_relevant_skills)
        3. Agent learns those skills (learn_skill)
        4. Return learned skills for task execution

        Args:
            agent_name: Name of the agent
            task_text: The task description
            max_skills: Maximum number of skills to load (default: 10, reduced from 20 for speed)
            min_score: Minimum relevance score threshold (default: 1.0)
            max_content_chars: Max chars per skill content (default: 2000)

        Returns:
            Formatted string with learned skills content
        """
        # Fast check using cached enabled status from __init__
        if not self._enabled:
            print("[SKILLS] Skills learning is DISABLED in config.yaml")
            return ""
        
        print("[SKILLS] ===============================================")
        print(f"[SKILLS] Getting skills for agent: {agent_name}")
        print(f"[SKILLS] Task preview: {task_text[:100]}...")
        print("[SKILLS] ===============================================")
        
        skills_start_time = time.time()

        # Step 1: Find relevant skills for this task
        find_start = time.time()
        relevant_skills = self.find_relevant_skills(task_text, agent_name,
                                                    limit=max_skills,
                                                    min_score=min_score)
        find_duration = time.time() - find_start
        print(f"[SKILLS] DEBUG: find_relevant_skills took {find_duration:.2f}s")

        if not relevant_skills:
            print(f"[SKILLS] No relevant skills found for {agent_name}")
            return ""

        print(f"[SKILLS] Found {len(relevant_skills)} relevant skills for {agent_name}")
        for i, skill in enumerate(relevant_skills[:10], 1):  # Show first 10
            print(f"[SKILLS]   {i}. {skill.get('name')} (score: {skill.get('_score', 0):.2f})")
        if len(relevant_skills) > 10:
            print(f"[SKILLS]   ... and {len(relevant_skills) - 10} more")

        # Step 2 & 3: Learn each relevant skill
        learned_skills = []
        failed_skills = []
        learn_start = time.time()

        for skill in relevant_skills:
            skill_id = skill.get('id')
            skill_name = skill.get('name')
            skill_desc = skill.get('description')

            # Learn the skill
            skill_content = self.learn_skill(skill_id)

            if skill_content:
                learned_skills.append({
                    'id': skill_id,
                    'name': skill_name,
                    'description': skill_desc,
                    'content': skill_content
                })
            else:
                failed_skills.append(skill_id)

        learn_duration = time.time() - learn_start
        print(f"[SKILLS] DEBUG: Learning {len(relevant_skills)} skills took {learn_duration:.2f}s ({learn_duration/len(relevant_skills):.2f}s per skill)")
        
        # Log results
        print(f"[SKILLS] Successfully learned {len(learned_skills)} skills")
        if failed_skills:
            print(f"[SKILLS] Failed to load {len(failed_skills)} skills: {', '.join(failed_skills[:5])}")

        # Step 4: Format learned skills for the agent
        format_start = time.time()
        formatted = self._format_learned_skills(learned_skills, max_content_chars=max_content_chars)
        format_duration = time.time() - format_start
        
        total_duration = time.time() - skills_start_time
        print(f"[SKILLS] DEBUG: Total skills loading took {total_duration:.2f}s ({total_duration/60:.2f} minutes)")
        print(f"[SKILLS] DEBUG: Breakdown - find: {find_duration:.2f}s, learn: {learn_duration:.2f}s, format: {format_duration:.2f}s")
        
        return formatted
    
    def _format_learned_skills(self, learned_skills: List[Dict[str, Any]], max_content_chars: int = 2000) -> str:
        """
        Format learned skills into a readable string for agents
        
        Args:
            learned_skills: List of learned skill dictionaries
            max_content_chars: Maximum characters per skill content (to prevent context overflow)
                           Reduced from 5000 to 2000 to speed up frontend phases
            
        Returns:
            Formatted string with skill content
        """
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
            # Truncate skill content to prevent context overflow
            content = skill['content']
            if len(content) > max_content_chars:
                content = content[:max_content_chars] + "\n... [truncated for context limit]"
            output.append(content)
            output.append("-" * 80)
            output.append("")
        
        output.append("=" * 80)
        output.append("END OF LEARNED SKILLS")
        output.append("=" * 80)
        output.append("")
        
        return "\n".join(output)
    
    def get_skill_summary(self, skill_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a summary of a skill without loading full content
        
        Args:
            skill_id: ID of the skill
            
        Returns:
            Skill summary dictionary or None
        """
        skill = next((s for s in self.skills_index if s.get('id') == skill_id), None)
        if skill:
            return {
                'id': skill.get('id'),
                'name': skill.get('name'),
                'description': skill.get('description'),
                'category': skill.get('category'),
                'risk': skill.get('risk'),
                'source': skill.get('source')
            }
        return None
    
    def list_all_skills(self, category: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        List all available skills, optionally filtered by category
        
        Args:
            category: Optional category filter
            
        Returns:
            List of skill summaries
        """
        skills = self.skills_index
        if category:
            skills = [s for s in skills if s.get('category') == category]
        
        return [
            {
                'id': s.get('id'),
                'name': s.get('name'),
                'description': s.get('description'),
                'category': s.get('category')
            }
            for s in skills
        ]
    
    def clear_cache(self):
        """Clear the skills cache"""
        with self._cache_lock:
            self._skills_cache.clear()
            self._learned_skills_cache.clear()
        print("[SKILLS] Cache cleared")

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get statistics about skill loading and caching

        Returns:
            Dict with statistics
        """
        with self._cache_lock:
            return {
                'total_skills': len(self.skills_index),
                'skills_loaded': self._stats.get('skills_loaded', 0),
                'skills_failed': self._stats.get('skills_failed', 0),
                'skills_cached': self._stats.get('skills_cached', 0),
                'cache_size': len(self._learned_skills_cache),
                'skills_base_path': str(self.skills_base_path),
                'skills_index_path': str(self.skills_index_path)
            }

    def verify_skill_loading(self, sample_size: int = 10) -> Dict[str, Any]:
        """
        Verify that skills can be loaded correctly

        Args:
            sample_size: Number of skills to test

        Returns:
            Dict with verification results
        """
        print(f"[SKILLS] Verifying skill loading (testing {sample_size} skills)...")

        results = {
            'tested': 0,
            'success': 0,
            'failed': 0,
            'failed_skills': [],
            'sample_skills': []
        }

        # Test a sample of skills
        for i, skill in enumerate(self.skills_index[:sample_size]):
            skill_id = skill.get('id')
            skill_name = skill.get('name')

            results['tested'] += 1

            # Try to load the skill
            content = self.learn_skill(skill_id)

            if content:
                results['success'] += 1
                results['sample_skills'].append({
                    'id': skill_id,
                    'name': skill_name,
                    'length': len(content),
                    'status': 'success'
                })
            else:
                results['failed'] += 1
                results['failed_skills'].append({
                    'id': skill_id,
                    'name': skill_name,
                    'status': 'failed'
                })

        # Print summary
        print("[SKILLS] Verification complete:")
        print(f"[SKILLS]   Tested: {results['tested']}")
        print(f"[SKILLS]   Success: {results['success']}")
        print(f"[SKILLS]   Failed: {results['failed']}")

        if results['failed'] > 0:
            print("[SKILLS] Failed skills:")
            for skill in results['failed_skills']:
                print(f"[SKILLS]   - {skill['name']} ({skill['id']})")

        return results


def get_skills_manager(skills_index_path: Optional[str] = None) -> SkillsManager:
    """
    Get a singleton instance of the Skills Manager
    
    Args:
        skills_index_path: Optional path to skills_index.json
        
    Returns:
        SkillsManager instance
    """
    if not hasattr(get_skills_manager, '_instance'):
        get_skills_manager._instance = SkillsManager(skills_index_path)
    return get_skills_manager._instance
