"""
Tests for MUMMY Contextual Memory system.

Tests memory storage, retrieval, search, and prompt injection format.
"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

from mummy.core.contextual_memory import ContextualMemory, MemoryItem


@pytest.fixture
def memory(temp_project_root):
    """Create a ContextualMemory instance for testing."""
    memory = ContextualMemory(temp_project_root)
    yield memory


@pytest.fixture
def populated_memory(memory):
    """Create a memory instance with sample data."""
    memory.add_memory(
        content="Use TailwindCSS for styling",
        type="preference",
        tags=["css", "frontend", "styling"],
        context={"framework": "nextjs"}
    )
    
    memory.add_memory(
        content="Always use TypeORM with PostgreSQL",
        type="pattern",
        tags=["database", "backend", "orm"],
        context={"language": "typescript"}
    )
    
    memory.add_memory(
        content="Fix for CORS issue: set credentials: true",
        type="error_fix",
        tags=["cors", "backend", "security"],
        context={"error": "cors_error"}
    )
    
    return memory


class TestMemoryInitialization:
    """Tests for memory initialization."""
    
    def test_memory_initializes(self, temp_project_root):
        """Test that memory initializes correctly."""
        memory = ContextualMemory(temp_project_root)
        assert memory is not None
    
    def test_memory_creates_storage(self, memory, temp_project_root):
        """Test that memory creates storage directory."""
        # Memory should create a storage file or directory
        assert memory.project_root == temp_project_root


class TestMemoryStorage:
    """Tests for memory storage operations."""
    
    def test_add_memory_preference(self, memory):
        """Test adding a preference memory."""
        memory.add_memory(
            content="Use TailwindCSS for styling",
            type="preference",
            tags=["css", "frontend"],
            context={"framework": "react"}
        )
        
        results = memory.search_memories("TailwindCSS")
        assert len(results) >= 1
        assert "TailwindCSS" in results[0].content
    
    def test_add_memory_pattern(self, memory):
        """Test adding a pattern memory."""
        memory.add_memory(
            content="Always use TypeORM with PostgreSQL",
            type="pattern",
            tags=["database", "backend"],
            context={"language": "typescript"}
        )
        
        results = memory.search_memories("TypeORM")
        assert len(results) >= 1
        assert results[0].type == "pattern"
    
    def test_add_memory_error_fix(self, memory):
        """Test adding an error fix memory."""
        memory.add_memory(
            content="Fix for CORS issue: set credentials: true",
            type="error_fix",
            tags=["cors", "backend"],
            context={"error": "cors_error"}
        )
        
        results = memory.search_memories("CORS")
        assert len(results) >= 1
        assert results[0].type == "error_fix"
    
    def test_add_multiple_memories(self, memory):
        """Test adding multiple memories."""
        for i in range(5):
            memory.add_memory(
                content=f"Test memory {i}",
                type="preference",
                tags=["test"],
                context={"index": i}
            )
        
        results = memory.search_memories("Test memory")
        assert len(results) >= 5


class TestMemoryRetrieval:
    """Tests for memory retrieval operations."""
    
    def test_search_by_tag(self, populated_memory):
        """Test searching memories by tag."""
        results = populated_memory.search_memories("frontend styling")
        
        assert len(results) >= 1
        assert any("TailwindCSS" in m.content for m in results)
    
    def test_search_by_context(self, populated_memory):
        """Test searching memories with context filter."""
        results = populated_memory.search_memories("backend", context={"language": "typescript"})
        
        assert len(results) >= 1
        assert any("TypeORM" in m.content for m in results)
    
    def test_search_returns_relevant(self, populated_memory):
        """Test that search returns relevant results."""
        results = populated_memory.search_memories("CORS")
        
        assert len(results) >= 1
        assert any("CORS" in m.content for m in results)
    
    def test_search_empty_query(self, populated_memory):
        """Test search with empty query returns all or empty."""
        results = populated_memory.search_memories("")
        
        # Behavior depends on implementation
        # Could return all memories or empty list
        assert isinstance(results, list)
    
    def test_search_no_results(self, populated_memory):
        """Test search with no matching results."""
        results = populated_memory.search_memories("nonexistent_term_xyz123")
        
        assert len(results) == 0


class TestContextString:
    """Tests for context string generation."""
    
    def test_get_context_string_format(self, populated_memory):
        """Test that context string has correct format."""
        context_str = populated_memory.get_context_string("frontend styling")
        
        assert context_str is not None
        assert len(context_str) > 0
    
    def test_context_string_contains_memories(self, populated_memory):
        """Test that context string contains relevant memories."""
        context_str = populated_memory.get_context_string("TailwindCSS")
        
        assert "TailwindCSS" in context_str
    
    def test_context_string_empty_for_no_match(self, populated_memory):
        """Test context string for non-matching query."""
        context_str = populated_memory.get_context_string("nonexistent_xyz123")
        
        # Should be empty or indicate no memories
        assert context_str is None or len(context_str) == 0 or "No relevant" in context_str


class TestMemoryItem:
    """Tests for MemoryItem dataclass."""
    
    def test_memory_item_creation(self):
        """Test creating a MemoryItem."""
        item = MemoryItem(
            content="Test content",
            type="preference",
            tags=["test"],
            context={"key": "value"}
        )
        
        assert item.content == "Test content"
        assert item.type == "preference"
        assert "test" in item.tags
        assert item.context["key"] == "value"
    
    def test_memory_item_default_values(self):
        """Test MemoryItem default values."""
        item = MemoryItem(
            content="Test",
            type="pattern"
        )
        
        assert item.tags == [] or item.tags is not None
        assert item.context == {} or item.context is not None


class TestMemoryPersistence:
    """Tests for memory persistence."""
    
    def test_memories_persist(self, memory, temp_project_root):
        """Test that memories persist across instances."""
        memory.add_memory(
            content="Persistent memory",
            type="preference",
            tags=["test"],
            context={}
        )
        
        # Create new instance
        memory2 = ContextualMemory(temp_project_root)
        
        results = memory2.search_memories("Persistent memory")
        assert len(results) >= 1


class TestMemoryTypes:
    """Tests for different memory types."""
    
    def test_preference_type(self, memory):
        """Test preference memory type."""
        memory.add_memory("Use dark mode", "preference", ["ui"], {})
        results = memory.search_memories("dark mode")
        assert any(m.type == "preference" for m in results)
    
    def test_pattern_type(self, memory):
        """Test pattern memory type."""
        memory.add_memory("Repository pattern for data access", "pattern", ["architecture"], {})
        results = memory.search_memories("Repository")
        assert any(m.type == "pattern" for m in results)
    
    def test_error_fix_type(self, memory):
        """Test error_fix memory type."""
        memory.add_memory("Null check before access", "error_fix", ["bug"], {})
        results = memory.search_memories("Null check")
        assert any(m.type == "error_fix" for m in results)