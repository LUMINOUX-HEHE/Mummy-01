"""
Tests for MUMMY backend phases.

Tests backend scope detection and backend phase execution.
"""

import pytest
from pathlib import Path

from mummy.workflow.backend_phases import (
    detect_backend_scope,
    BackendPhaseExecutor,
    BackendPhase,
    BACKEND_PHASES_CONFIG,
)


class TestBackendScopeDetection:
    """Tests for backend scope detection from user prompts."""
    
    def test_detect_frontend_only(self):
        """Test frontend-only mode detection."""
        prompts = [
            "Create a frontend-only landing page",
            "Build a static website with no backend",
            "Just frontend UI for my app",
            "HTML and CSS landing page",
        ]
        
        for prompt in prompts:
            scope = detect_backend_scope(prompt)
            assert scope["needs_backend"] is False
            assert scope["needs_database"] is False
    
    def test_detect_full_stack(self):
        """Test full-stack mode detection."""
        prompts = [
            "Create a full stack application",
            "Build a complete app with backend and frontend",
            "End-to-end web application",
        ]
        
        for prompt in prompts:
            scope = detect_backend_scope(prompt)
            assert scope["needs_backend"] is True
            assert scope["needs_database"] is True
    
    def test_detect_backend_only(self):
        """Test backend-only mode detection."""
        prompts = [
            "Create a backend-only API",
            "Build an API server with no frontend",
            "Just the backend for my application",
        ]
        
        for prompt in prompts:
            scope = detect_backend_scope(prompt)
            # Backend-only should still have backend
            assert scope["needs_backend"] is True
    
    def test_default_full_stack(self):
        """Test default to full-stack when not specified."""
        prompt = "Create a web application"
        scope = detect_backend_scope(prompt)
        
        # Default should be full stack
        assert scope["needs_backend"] is True
        assert scope["needs_database"] is True


class TestBackendPhaseExecutor:
    """Tests for BackendPhaseExecutor class."""
    
    def test_executor_initialization(self, temp_project_root, mock_artifact_manager, mock_ai_interface, sample_config):
        """Test executor initialization."""
        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600
        )
        
        assert executor.project_root == temp_project_root
        assert executor.timeout_per_phase == 600
    
    def test_create_minimal_models(self, temp_project_root, mock_artifact_manager, mock_ai_interface, sample_config):
        """Test minimal models creation."""
        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600
        )
        
        executor._create_minimal_models()
        
        # Updated to check for TypeScript entities (new behavior)
        assert (temp_project_root / "src" / "modules" / "users" / "entities" / "user.entity.ts").exists()
    
    def test_create_minimal_api_contract(self, temp_project_root, mock_artifact_manager, mock_ai_interface, sample_config):
        """Test minimal API contract creation."""
        executor = BackendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            config=sample_config,
            timeout_per_phase=600
        )
        
        executor._create_minimal_api_contract()
        
        assert mock_artifact_manager.artifact_exists("coding/API_CONTRACT.json")
        assert mock_artifact_manager.artifact_exists("coding/FRONTEND_API_INTEGRATION.json")


class TestBackendPhasesConfig:
    """Tests for backend phases configuration."""
    
    def test_all_phases_have_config(self):
        """Test that all backend phases have configuration."""
        for phase in BackendPhase:
            assert phase in BACKEND_PHASES_CONFIG
    
    def test_phase_config_structure(self):
        """Test that phase config has required fields."""
        required_fields = ["name", "description", "max_tokens", "temperature", "outputs"]
        
        for phase, config in BACKEND_PHASES_CONFIG.items():
            for field in required_fields:
                assert field in config, f"Missing {field} in {phase.value} config"
    
    def test_phase_dependencies(self):
        """Test that phase dependencies are valid."""
        for phase, config in BACKEND_PHASES_CONFIG.items():
            deps = config.get("dependencies", [])
            for dep in deps:
                assert isinstance(dep, BackendPhase)
    
    def test_phase_order(self):
        """Test that phases are in logical order."""
        phase_order = list(BackendPhase)
        assert phase_order[0] == BackendPhase.PROJECT_SETUP  # PROJECT_SETUP is now first
        assert phase_order[-1] == BackendPhase.INTEGRATION