"""
Pytest configuration and fixtures for MUMMY tests.
"""

import pytest
import os
import shutil
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch


@pytest.fixture
def temp_project_root():
    """Create a temporary project directory for testing."""
    temp_dir = tempfile.mkdtemp(prefix="mummy_test_")
    yield Path(temp_dir)
    # Cleanup
    if os.path.exists(temp_dir):
        shutil.rmtree(temp_dir)


@pytest.fixture
def mock_artifact_manager(temp_project_root):
    """Create a mock artifact manager."""
    manager = MagicMock()
    manager.artifacts_path = temp_project_root / ".artifacts"
    manager.artifacts_path.mkdir(parents=True, exist_ok=True)
    
    # Mock methods
    def write_artifact(path, content):
        full_path = manager.artifacts_path / path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding='utf-8')
    
    def read_artifact(path):
        full_path = manager.artifacts_path / path
        return full_path.read_text(encoding='utf-8')
    
    def artifact_exists(path):
        full_path = manager.artifacts_path / path
        return full_path.exists()
    
    manager.write_artifact = write_artifact
    manager.read_artifact = read_artifact
    manager.artifact_exists = artifact_exists
    
    return manager


@pytest.fixture
def mock_ai_interface():
    """Create a mock AI interface."""
    interface = MagicMock()
    interface.clients = {"mock_provider": MagicMock()}
    
    def mock_call_model(**kwargs):
        return {
            "content": "Mock AI response content",
            "usage": {"total_tokens": 100, "prompt_tokens": 50, "completion_tokens": 50},
            "finish_reason": "stop"
        }
    
    interface.call_model = mock_call_model
    return interface


@pytest.fixture
def mock_skills_manager():
    """Create a mock skills manager."""
    manager = MagicMock()
    manager.get_agent_skills = MagicMock(return_value="")
    return manager


@pytest.fixture
def sample_config():
    """Sample configuration for testing."""
    return {
        "system": {
            "confidence_threshold": 0.8,
            "max_fix_iterations": 3,
            "timeout_per_phase": 600,
            "max_phase_retries": 2,
            "phase_retry_delay": 5,
            "use_multi_phase_frontend": True,
            "use_multi_phase_backend": True,
            "use_missing_files_regeneration": False,
        },
        "agents": {
            "planner": {
                "model": "claude-sonnet-4-20250514",
                "provider": "anthropic",
                "max_tokens": 8000,
                "temperature": 0.2
            },
            "frontend_coding": {
                "model": "claude-sonnet-4-20250514",
                "provider": "anthropic",
                "max_tokens": 16000,
                "temperature": 0.3
            },
            "backend_coding": {
                "model": "claude-sonnet-4-20250514",
                "provider": "anthropic",
                "max_tokens": 16000,
                "temperature": 0.2
            },
            "testing": {
                "model": "claude-sonnet-4-20250514",
                "provider": "anthropic",
                "max_tokens": 12000,
                "temperature": 0.0
            }
        }
    }


@pytest.fixture
def sample_tech_stack():
    """Sample tech stack for testing."""
    return {
        "frontend_framework": "react",
        "css_framework": "tailwind",
        "use_typescript": True,
        "use_react": True,
        "use_vue": False,
        "use_angular": False,
        "use_nextjs": False,
        "use_tailwind": True,
        "use_bootstrap": False,
        "use_sass": False
    }


@pytest.fixture
def sample_project_scope():
    """Sample project scope for testing."""
    return {
        "needs_backend": True,
        "needs_frontend": True,
        "needs_database": True,
        "tech_stack": {
            "frontend_framework": "react",
            "css_framework": "tailwind",
            "use_typescript": True,
        },
        "is_multipage": False
    }
