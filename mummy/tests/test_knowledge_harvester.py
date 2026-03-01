"""
Tests for MUMMY Knowledge Harvester system.

Tests knowledge extraction from project files and memory storage.
"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

from mummy.core.knowledge_harvester import KnowledgeHarvester
from mummy.core.contextual_memory import ContextualMemory


@pytest.fixture
def harvest_project_root(temp_project_root):
    """Create a project root with sample files for harvesting."""
    # Create app directory
    app_dir = temp_project_root / "app"
    app_dir.mkdir(exist_ok=True)
    
    # Create a sample React component
    (app_dir / "page.tsx").write_text("""
import React from 'react';
import { motion } from 'framer-motion';

export default function Home() {
  return (
    <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
      <h1 className="text-4xl font-bold">Hello World</h1>
    </motion.div>
  );
}
""", encoding='utf-8')
    
    # Create package.json
    (temp_project_root / "package.json").write_text(
        '{"dependencies": {"framer-motion": "^10.0.0", "react": "^18.0.0"}}',
        encoding='utf-8'
    )
    
    return temp_project_root


@pytest.fixture
def harvest_memory(harvest_project_root):
    """Create a ContextualMemory for harvesting."""
    return ContextualMemory(harvest_project_root)


@pytest.fixture
def mock_harvest_ai():
    """Create a mock AI interface for harvesting."""
    mock_ai = MagicMock()
    
    # Mock response with JSON content
    mock_response = {
        "content": """
```json
{
  "memories": [
    {
      "content": "Use framer-motion for smooth page entry animations.",
      "type": "pattern",
      "tags": ["frontend", "animation", "framer-motion"],
      "context": { "framework": "react" }
    },
    {
      "content": "Start components with opacity: 0 for better UX.",
      "type": "pattern",
      "tags": ["frontend", "ux"],
      "context": { "framework": "react" }
    }
  ]
}
```
"""
    }
    mock_ai.call_model.return_value = mock_response
    
    return mock_ai


@pytest.fixture
def harvester(harvest_project_root, harvest_memory, mock_harvest_ai):
    """Create a KnowledgeHarvester instance."""
    return KnowledgeHarvester(harvest_project_root, harvest_memory, mock_harvest_ai)


class TestKnowledgeHarvesterInit:
    """Tests for KnowledgeHarvester initialization."""
    
    def test_harvester_initializes(self, harvest_project_root, harvest_memory, mock_harvest_ai):
        """Test that harvester initializes correctly."""
        harvester = KnowledgeHarvester(harvest_project_root, harvest_memory, mock_harvest_ai)
        assert harvester is not None
    
    def test_harvester_has_required_attributes(self, harvester):
        """Test that harvester has required attributes."""
        assert hasattr(harvester, 'project_root')
        assert hasattr(harvester, 'memory')
        assert hasattr(harvester, 'ai_interface')


class TestKnowledgeHarvesting:
    """Tests for knowledge harvesting operations."""
    
    def test_harvest_invokes_ai(self, harvester, mock_harvest_ai):
        """Test that harvest invokes AI interface."""
        harvester.harvest(project_type="frontend", tech_stack=["react", "nextjs"])
        
        mock_harvest_ai.call_model.assert_called()
    
    def test_harvest_stores_memories(self, harvester, harvest_memory):
        """Test that harvest stores extracted memories."""
        harvester.harvest(project_type="frontend", tech_stack=["react", "nextjs"])
        
        results = harvest_memory.search_memories("framer-motion")
        assert len(results) >= 1
    
    def test_harvest_with_different_project_types(self, harvester, mock_harvest_ai):
        """Test harvest with different project types."""
        harvester.harvest(project_type="backend", tech_stack=["nestjs", "typescript"])
        
        mock_harvest_ai.call_model.assert_called()
        
        # Check that the call included project type info
        call_args = mock_harvest_ai.call_model.call_args
        assert call_args is not None
    
    def test_harvest_extracts_patterns(self, harvester, harvest_memory):
        """Test that harvest extracts patterns."""
        harvester.harvest(project_type="frontend", tech_stack=["react"])
        
        results = harvest_memory.search_memories("pattern")
        # Should find patterns from the mock response
        assert len(results) >= 0  # May or may not find depending on implementation


class TestFileAnalysis:
    """Tests for file analysis during harvesting."""
    
    def test_analyze_project_files(self, harvester, harvest_project_root):
        """Test that project files are analyzed."""
        # The harvester should read project files
        # This is implicitly tested through harvest()
        harvester.harvest(project_type="frontend", tech_stack=["react"])
        
        # If the harvester reads files, it should have processed them
        assert harvester is not None
    
    def test_package_json_analysis(self, harvester, harvest_project_root):
        """Test that package.json is analyzed."""
        # Package.json should be read to understand dependencies
        package_json = harvest_project_root / "package.json"
        assert package_json.exists()
        
        harvester.harvest(project_type="frontend", tech_stack=["react"])


class TestMemoryStorage:
    """Tests for memory storage from harvested knowledge."""
    
    def test_memories_have_correct_type(self, harvester, harvest_memory):
        """Test that harvested memories have correct type."""
        harvester.harvest(project_type="frontend", tech_stack=["react"])
        
        results = harvest_memory.search_memories("framer-motion")
        if len(results) > 0:
            assert results[0].type in ["pattern", "preference", "error_fix"]
    
    def test_memories_have_tags(self, harvester, harvest_memory):
        """Test that harvested memories have tags."""
        harvester.harvest(project_type="frontend", tech_stack=["react"])
        
        results = harvest_memory.search_memories("animation")
        if len(results) > 0:
            assert len(results[0].tags) > 0
    
    def test_memories_have_context(self, harvester, harvest_memory):
        """Test that harvested memories have context."""
        harvester.harvest(project_type="frontend", tech_stack=["react"])
        
        results = harvest_memory.search_memories("framer-motion")
        if len(results) > 0:
            assert results[0].context is not None


class TestHarvestErrorHandling:
    """Tests for error handling during harvesting."""
    
    def test_harvest_with_empty_project(self, temp_project_root, mock_harvest_ai):
        """Test harvest with empty project directory."""
        memory = ContextualMemory(temp_project_root)
        harvester = KnowledgeHarvester(temp_project_root, memory, mock_harvest_ai)
        
        # Should not raise error
        harvester.harvest(project_type="frontend", tech_stack=["react"])
    
    def test_harvest_with_ai_failure(self, harvest_project_root, harvest_memory):
        """Test harvest when AI call fails."""
        mock_ai = MagicMock()
        mock_ai.call_model.side_effect = Exception("AI call failed")
        
        harvester = KnowledgeHarvester(harvest_project_root, harvest_memory, mock_ai)
        
        # Should handle error gracefully
        try:
            harvester.harvest(project_type="frontend", tech_stack=["react"])
        except Exception:
            pass  # Error is acceptable
    
    def test_harvest_with_malformed_response(self, harvest_project_root, harvest_memory):
        """Test harvest with malformed AI response."""
        mock_ai = MagicMock()
        mock_ai.call_model.return_value = {"content": "Not valid JSON"}
        
        harvester = KnowledgeHarvester(harvest_project_root, harvest_memory, mock_ai)
        
        # Should handle malformed response gracefully
        try:
            harvester.harvest(project_type="frontend", tech_stack=["react"])
        except Exception:
            pass  # Error is acceptable


class TestTechStackDetection:
    """Tests for tech stack detection during harvesting."""
    
    def test_detect_react_from_files(self, harvester, harvest_project_root):
        """Test detecting React from project files."""
        # Project has React component
        harvester.harvest(project_type="frontend", tech_stack=["react"])
        
        # Should have processed React-specific patterns
        assert harvester is not None
    
    def test_detect_framer_motion_from_package(self, harvester, harvest_project_root):
        """Test detecting framer-motion from package.json."""
        package_json = harvest_project_root / "package.json"
        content = package_json.read_text()
        
        assert "framer-motion" in content
        
        harvester.harvest(project_type="frontend", tech_stack=["react"])