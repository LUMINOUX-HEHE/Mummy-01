"""
Tests for MUMMY Forge Reports generation.

Tests BUILD_MANIFEST, CONFIDENCE_REPORT, PRODUCTION_REPORT generation,
README.md and .gitignore auto-generation.
"""

import json
import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

from mummy.workflow_manager import WorkflowManager


@pytest.fixture
def forge_project_root(temp_project_root):
    """Create a project root with necessary artifacts for forge reports."""
    # Create architecture artifact
    arch_dir = temp_project_root / ".artifacts" / "architecture"
    arch_dir.mkdir(parents=True, exist_ok=True)
    (arch_dir / "ARCHITECTURE.md").write_text("# Architecture\nTest architecture document")
    
    # Create design artifact
    design_dir = temp_project_root / ".artifacts" / "design"
    design_dir.mkdir(parents=True, exist_ok=True)
    (design_dir / "DESIGN_RESEARCH.md").write_text("# Design\nTest design document")
    
    return temp_project_root


@pytest.fixture
def forge_manager(forge_project_root, mock_artifact_manager, mock_ai_interface, mock_skills_manager, sample_config):
    """Create a WorkflowManager for forge report testing."""
    manager = WorkflowManager(str(forge_project_root))
    manager.artifact_manager = mock_artifact_manager
    manager.ai_interface = mock_ai_interface
    manager.skills_manager = mock_skills_manager
    manager.config = sample_config
    
    # Set project scope
    manager.project_scope = {
        'needs_backend': True,
        'needs_frontend': True,
        'needs_database': True
    }
    
    return manager


class TestForgeReportsGeneration:
    """Tests for forge reports generation."""
    
    def test_generate_build_manifest(self, forge_manager, forge_project_root):
        """Test BUILD_MANIFEST.json generation."""
        forge_manager._generate_forge_reports("Test prompt for build manifest")
        
        manifest_path = forge_project_root / ".artifacts" / "BUILD_MANIFEST.json"
        assert manifest_path.exists()
        
        with open(manifest_path) as f:
            manifest = json.load(f)
        
        assert "project_name" in manifest
        assert "generated_at" in manifest
        assert "components" in manifest
    
    def test_generate_confidence_report(self, forge_manager, forge_project_root):
        """Test CONFIDENCE_REPORT.json generation."""
        forge_manager._generate_forge_reports("Test prompt for confidence report")
        
        report_path = forge_project_root / ".artifacts" / "CONFIDENCE_REPORT.json"
        assert report_path.exists()
        
        with open(report_path) as f:
            report = json.load(f)
        
        assert "overall_confidence" in report
        assert "phase_scores" in report
    
    def test_generate_production_report(self, forge_manager, forge_project_root):
        """Test PRODUCTION_REPORT.json generation."""
        forge_manager._generate_forge_reports("Test prompt for production report")
        
        report_path = forge_project_root / ".artifacts" / "PRODUCTION_REPORT.json"
        assert report_path.exists()
        
        with open(report_path) as f:
            report = json.load(f)
        
        assert "production_ready" in report
        assert "checklist" in report
    
    def test_auto_generate_readme(self, forge_manager, forge_project_root):
        """Test README.md auto-generation when missing."""
        readme_path = forge_project_root / "README.md"
        
        # Ensure README doesn't exist
        if readme_path.exists():
            readme_path.unlink()
        
        forge_manager._generate_forge_reports("Test prompt for README")
        
        assert readme_path.exists()
        content = readme_path.read_text()
        assert len(content) > 0
    
    def test_auto_generate_gitignore(self, forge_manager, forge_project_root):
        """Test .gitignore auto-generation when missing."""
        gitignore_path = forge_project_root / ".gitignore"
        
        # Ensure .gitignore doesn't exist
        if gitignore_path.exists():
            gitignore_path.unlink()
        
        forge_manager._generate_forge_reports("Test prompt for gitignore")
        
        assert gitignore_path.exists()
        content = gitignore_path.read_text()
        assert ".mummy_cache" in content or "node_modules" in content or len(content) > 0
    
    def test_preserve_existing_readme(self, forge_manager, forge_project_root):
        """Test that existing README.md is preserved."""
        readme_path = forge_project_root / "README.md"
        original_content = "# Original README\nThis should be preserved."
        readme_path.write_text(original_content)
        
        forge_manager._generate_forge_reports("Test prompt")
        
        # Content should be preserved
        content = readme_path.read_text()
        assert "Original README" in content
    
    def test_reports_with_minimal_scope(self, forge_project_root, mock_artifact_manager, mock_ai_interface, sample_config):
        """Test report generation with minimal project scope."""
        manager = WorkflowManager(str(forge_project_root))
        manager.artifact_manager = mock_artifact_manager
        manager.ai_interface = mock_ai_interface
        manager.config = sample_config
        
        manager.project_scope = {
            'needs_backend': False,
            'needs_frontend': True,
            'needs_database': False
        }
        
        manager._generate_forge_reports("Frontend-only project")
        
        manifest_path = forge_project_root / ".artifacts" / "BUILD_MANIFEST.json"
        assert manifest_path.exists()


class TestReportContent:
    """Tests for report content structure."""
    
    def test_build_manifest_structure(self, forge_manager, forge_project_root):
        """Test BUILD_MANIFEST has correct structure."""
        forge_manager._generate_forge_reports("Test prompt")
        
        with open(forge_project_root / ".artifacts" / "BUILD_MANIFEST.json") as f:
            manifest = json.load(f)
        
        # Check required fields
        assert isinstance(manifest.get("project_name"), str)
        assert isinstance(manifest.get("generated_at"), str)
        assert isinstance(manifest.get("components"), dict)
    
    def test_confidence_report_structure(self, forge_manager, forge_project_root):
        """Test CONFIDENCE_REPORT has correct structure."""
        forge_manager._generate_forge_reports("Test prompt")
        
        with open(forge_project_root / ".artifacts" / "CONFIDENCE_REPORT.json") as f:
            report = json.load(f)
        
        # Check required fields
        assert "overall_confidence" in report
        assert isinstance(report.get("phase_scores"), dict)
    
    def test_production_report_structure(self, forge_manager, forge_project_root):
        """Test PRODUCTION_REPORT has correct structure."""
        forge_manager._generate_forge_reports("Test prompt")
        
        with open(forge_project_root / ".artifacts" / "PRODUCTION_REPORT.json") as f:
            report = json.load(f)
        
        # Check required fields
        assert "production_ready" in report
        assert isinstance(report.get("checklist"), list)