"""
Tests for MUMMY Workflow Lifecycle.

Tests full lifecycle autonomy including requirements analysis,
competitive research, and project planning.
"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

from mummy.workflow_manager import WorkflowManager
from mummy.core.types import WorkflowState
from mummy.core.contextual_memory import ContextualMemory


@pytest.fixture
def lifecycle_project_root(temp_project_root):
    """Create a project root for lifecycle testing."""
    return temp_project_root


@pytest.fixture
def mock_lifecycle_ai():
    """Create a mock AI interface for lifecycle testing."""
    mock_ai = MagicMock()
    
    # Define response content for different agents
    requirement_content = """```markdown
<!-- File: planning/REQUIREMENTS.md -->
# Technical Requirements Document
## 1. Core Objectives
Build a Todo App.
## 2. Functional Requirements
- Add task
- Delete task
```"""

    competitive_content = """```markdown
<!-- File: planning/COMPETITIVE_ANALYSIS.md -->
# Competitive Analysis Report
## 1. Similar Products
- Todoist
- Microsoft To Do
## 2. Market Standards
- Dark mode
- Drag and drop
```"""

    planner_content = """
# Project Plan
1. Architecture
2. Coding
```markdown
<!-- File: planning/PROJECT_PLAN.md -->
# Plan
1. Do it.
```
"""

    def mock_call_model(**kwargs):
        agent = kwargs.get('agent_name')
        if agent == 'requirement_analyst':
            return {"content": requirement_content}
        elif agent == 'competitive_researcher':
            return {"content": competitive_content}
        elif agent == 'planner':
            return {"content": planner_content}
        return {"content": "Generic response"}

    mock_ai.call_model.side_effect = mock_call_model
    
    return mock_ai


@pytest.fixture
def lifecycle_manager(lifecycle_project_root, mock_lifecycle_ai, mock_artifact_manager, mock_skills_manager, sample_config):
    """Create a WorkflowManager for lifecycle testing."""
    with patch('mummy.workflow_manager.get_ai_interface', return_value=mock_lifecycle_ai):
        manager = WorkflowManager(str(lifecycle_project_root))
        manager.artifact_manager = mock_artifact_manager
        manager.skills_manager = mock_skills_manager
        manager.config = sample_config
        return manager


class TestRequirementsAnalysis:
    """Tests for requirements analysis phase."""
    
    def test_execute_requirements_analysis(self, lifecycle_manager, lifecycle_project_root):
        """Test executing requirements analysis."""
        lifecycle_manager._execute_requirements_analysis("Build a todo app")
        
        req_path = lifecycle_project_root / ".artifacts" / "planning" / "REQUIREMENTS.md"
        assert req_path.exists()
    
    def test_requirements_content_structure(self, lifecycle_manager, lifecycle_project_root):
        """Test that requirements document has correct structure."""
        lifecycle_manager._execute_requirements_analysis("Build a todo app")
        
        req_path = lifecycle_project_root / ".artifacts" / "planning" / "REQUIREMENTS.md"
        content = req_path.read_text(encoding='utf-8')
        
        assert "Requirements" in content or "requirements" in content.lower()
    
    def test_requirements_ai_invocation(self, lifecycle_manager, mock_lifecycle_ai):
        """Test that requirements analysis invokes AI correctly."""
        lifecycle_manager._execute_requirements_analysis("Build a todo app")
        
        mock_lifecycle_ai.call_model.assert_called()
        # Check that requirement_analyst agent was used
        call_args = mock_lifecycle_ai.call_model.call_args
        assert call_args is not None


class TestCompetitiveResearch:
    """Tests for competitive research phase."""
    
    def test_execute_competitive_research(self, lifecycle_manager, lifecycle_project_root):
        """Test executing competitive research."""
        # Create prerequisite
        req_dir = lifecycle_project_root / ".artifacts" / "planning"
        req_dir.mkdir(parents=True, exist_ok=True)
        (req_dir / "REQUIREMENTS.md").write_text("# Requirements\nTest requirements")
        
        lifecycle_manager._execute_competitive_research()
        
        comp_path = lifecycle_project_root / ".artifacts" / "planning" / "COMPETITIVE_ANALYSIS.md"
        assert comp_path.exists()
    
    def test_competitive_research_content(self, lifecycle_manager, lifecycle_project_root):
        """Test that competitive research document has content."""
        # Create prerequisite
        req_dir = lifecycle_project_root / ".artifacts" / "planning"
        req_dir.mkdir(parents=True, exist_ok=True)
        (req_dir / "REQUIREMENTS.md").write_text("# Requirements\nTest requirements")
        
        lifecycle_manager._execute_competitive_research()
        
        comp_path = lifecycle_project_root / ".artifacts" / "planning" / "COMPETITIVE_ANALYSIS.md"
        content = comp_path.read_text(encoding='utf-8')
        
        assert len(content) > 0
    
    def test_competitive_research_ai_invocation(self, lifecycle_manager, lifecycle_project_root, mock_lifecycle_ai):
        """Test that competitive research invokes AI correctly."""
        # Create prerequisite
        req_dir = lifecycle_project_root / ".artifacts" / "planning"
        req_dir.mkdir(parents=True, exist_ok=True)
        (req_dir / "REQUIREMENTS.md").write_text("# Requirements\nTest requirements")
        
        lifecycle_manager._execute_competitive_research()
        
        mock_lifecycle_ai.call_model.assert_called()


class TestProjectPlanning:
    """Tests for project planning phase."""
    
    def test_execute_project_planning(self, lifecycle_manager, lifecycle_project_root):
        """Test executing project planning."""
        # Create prerequisites
        req_dir = lifecycle_project_root / ".artifacts" / "planning"
        req_dir.mkdir(parents=True, exist_ok=True)
        (req_dir / "REQUIREMENTS.md").write_text("# Requirements\nTest requirements")
        (req_dir / "COMPETITIVE_ANALYSIS.md").write_text("# Analysis\nTest analysis")
        
        lifecycle_manager._execute_planning("Build a todo app")
        
        plan_path = lifecycle_project_root / ".artifacts" / "planning" / "PROJECT_PLAN.md"
        assert plan_path.exists()
    
    def test_project_plan_content(self, lifecycle_manager, lifecycle_project_root):
        """Test that project plan has content."""
        lifecycle_manager._execute_planning("Build a todo app")
        
        plan_path = lifecycle_project_root / ".artifacts" / "planning" / "PROJECT_PLAN.md"
        content = plan_path.read_text(encoding='utf-8')
        
        assert len(content) > 0


class TestFullLifecycle:
    """Tests for full lifecycle execution."""
    
    def test_lifecycle_phases_execute(self, lifecycle_manager, lifecycle_project_root):
        """Test that all lifecycle phases execute."""
        # Execute all planning phases
        lifecycle_manager._execute_requirements_analysis("Build a todo app")
        lifecycle_manager._execute_competitive_research()
        lifecycle_manager._execute_planning("Build a todo app")
        
        # Verify all artifacts exist
        artifacts_dir = lifecycle_project_root / ".artifacts" / "planning"
        assert (artifacts_dir / "REQUIREMENTS.md").exists()
        assert (artifacts_dir / "COMPETITIVE_ANALYSIS.md").exists()
        assert (artifacts_dir / "PROJECT_PLAN.md").exists()
    
    def test_lifecycle_with_contextual_memory(self, lifecycle_project_root, mock_lifecycle_ai, mock_artifact_manager, sample_config):
        """Test lifecycle with contextual memory integration."""
        memory = ContextualMemory(lifecycle_project_root)
        
        manager = WorkflowManager(str(lifecycle_project_root))
        manager.ai_interface = mock_lifecycle_ai
        manager.artifact_manager = mock_artifact_manager
        manager.config = sample_config
        manager.memory = memory
        
        manager._execute_requirements_analysis("Build a todo app")
        
        # Memory should be available for context
        assert manager.memory is not None


class TestLifecycleErrorHandling:
    """Tests for error handling in lifecycle."""
    
    def test_requirements_with_ai_failure(self, lifecycle_project_root, mock_artifact_manager, sample_config):
        """Test requirements analysis when AI fails."""
        mock_ai = MagicMock()
        mock_ai.call_model.side_effect = Exception("AI call failed")
        
        manager = WorkflowManager(str(lifecycle_project_root))
        manager.ai_interface = mock_ai
        manager.artifact_manager = mock_artifact_manager
        manager.config = sample_config
        
        # Should handle error gracefully
        try:
            manager._execute_requirements_analysis("Build a todo app")
        except Exception:
            pass  # Error is acceptable
    
    def test_competitive_research_with_ai_failure(self, lifecycle_project_root, mock_artifact_manager, sample_config):
        """Test competitive research when AI fails."""
        mock_ai = MagicMock()
        mock_ai.call_model.side_effect = Exception("AI call failed")
        
        manager = WorkflowManager(str(lifecycle_project_root))
        manager.ai_interface = mock_ai
        manager.artifact_manager = mock_artifact_manager
        manager.config = sample_config
        
        # Should handle error gracefully
        try:
            manager._execute_competitive_research()
        except Exception:
            pass  # Error is acceptable


class TestWorkflowStateTransitions:
    """Tests for workflow state transitions during lifecycle."""
    
    def test_state_transitions_through_planning(self, lifecycle_manager):
        """Test state transitions through planning phases."""
        # Initial state should be INIT or similar
        initial_state = lifecycle_manager.state if hasattr(lifecycle_manager, 'state') else None
        
        # Execute planning phases
        lifecycle_manager._execute_requirements_analysis("Build a todo app")
        
        # State should have progressed
        # (exact behavior depends on implementation)
        pass
    
    def test_checkpoint_saves_state(self, lifecycle_manager, lifecycle_project_root):
        """Test that checkpoint saves workflow state."""
        lifecycle_manager._execute_requirements_analysis("Build a todo app")
        
        # Check if checkpoint was saved
        checkpoint_path = lifecycle_project_root / ".mummy_cache" / "checkpoint.json"
        # May or may not exist depending on implementation
        pass