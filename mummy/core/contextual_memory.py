"""
Contextual Memory System
Enables long-term memory of successful patterns, user preferences, and error fixes.
"""

import json
import time
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict, field

@dataclass
class MemoryItem:
    """A single unit of memory"""
    content: str
    type: str  # 'preference', 'pattern', 'error_fix', 'design_decision'
    tags: List[str] = field(default_factory=list)
    context: Dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    usage_count: int = 0
    last_used: float = 0.0
    embedding: Optional[List[float]] = None  # For future vector search

class ContextualMemory:
    """
    Manages long-term memory for the AI.
    Stores and retrieves memories to enhance prompt context.
    """
    
    def __init__(self, project_root: Path):
        self.project_root = Path(project_root)
        self.memory_dir = self.project_root / ".mummy" / "memory"
        self.memory_file = self.memory_dir / "memory_index.json"
        self._memories: List[MemoryItem] = []
        
        # Ensure memory directory exists
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        
        # Load existing memories
        self._load_memory()
        
    def add_memory(self, content: str, type: str, tags: List[str], context: Dict[str, Any] = None):
        """Add a new memory item"""
        memory = MemoryItem(
            content=content,
            type=type,
            tags=tags,
            context=context or {},
            created_at=time.time(),
            usage_count=0,
            last_used=0.0
        )
        self._memories.append(memory)
        self._save_memory()
        print(f"[MEMORY] Learned new {type}: {tags}")
        
    def search_memories(self, query: str, context: Dict[str, Any] = None, limit: int = 5) -> List[MemoryItem]:
        """
        Search for relevant memories.
        Currently uses simple keyword/tag matching. 
        Future: Use embeddings for semantic search.
        """
        results = []
        query_terms = query.lower().split()
        
        context = context or {}
        
        for mem in self._memories:
            score = 0
            
            # Match type if specified only in query (simple heuristic)
            if mem.type in query_terms:
                score += 2
                
            # Match tags
            for tag in mem.tags:
                if tag.lower() in query.lower():
                    score += 3
            
            # Match content keywords
            for term in query_terms:
                if term in mem.content.lower():
                    score += 1
            
            # Context matching (boost relevant memories)
            for k, v in context.items():
                if k in mem.context and mem.context[k] == v:
                    score += 2
            
            if score > 0:
                results.append((mem, score))
        
        # Sort by score descending
        results.sort(key=lambda x: x[1], reverse=True)
        
        # Record usage for top results
        top_results = [r[0] for r in results[:limit]]
        for mem in top_results:
            mem.usage_count += 1
            mem.last_used = time.time()
            
        if top_results:
            self._save_memory()
            
        return top_results
    
    def get_context_string(self, query: str, context: Dict[str, Any] = None) -> str:
        """Get formatted context string to inject into prompts"""
        memories = self.search_memories(query, context)
        if not memories:
            return ""
            
        context_str = "\n\n## 🧠 Relevant Memories & Patterns\n"
        context_str += "I have recalled the following from previous work:\n"
        
        for mem in memories:
            context_str += f"- **[{mem.type.upper()}]** {mem.content}\n"
            
        return context_str

    def _save_memory(self):
        """Save memories to disk"""
        try:
            data = [asdict(m) for m in self._memories]
            with open(self.memory_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"[WARNING] Failed to save memory: {e}")

    def _load_memory(self):
        """Load memories from disk"""
        if not self.memory_file.exists():
            # Seed with some initial examples if empty
            return
            
        try:
            with open(self.memory_file, 'r') as f:
                data = json.load(f)
                self._memories = [MemoryItem(**m) for m in data]
        except Exception as e:
            print(f"[WARNING] Failed to load memory: {e}")
            self._memories = []

    def learn_from_feedback(self, feedback: str, context: Dict[str, Any]):
        """Analyze user feedback to learn new preferences"""
        # In a real system, we'd use an LLM to extract the preference.
        # For now, we store raw feedback if it looks like a preference.
        if "prefer" in feedback.lower() or "use" in feedback.lower() or "don't" in feedback.lower():
            self.add_memory(
                content=feedback,
                type="preference",
                tags=["user-feedback"],
                context=context
            )
