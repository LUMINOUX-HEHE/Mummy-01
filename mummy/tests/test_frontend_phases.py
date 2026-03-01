"""
Tests for MUMMY frontend phases.

Tests tech stack detection, multipage detection, and frontend phase execution.
"""

import pytest
from pathlib import Path

from mummy.workflow.frontend_phases import (
    detect_tech_stack,
    detect_multipage_requirement,
    build_tech_stack_description,
    build_file_structure,
    FrontendPhaseExecutor,
    FrontendPhase,
    FRONTEND_PHASES_CONFIG,
)


class TestTechStackDetection:
    """Tests for technology stack detection from user prompts."""
    
    def test_detect_react(self):
        """Test React framework detection."""
        prompt = "Create a React app with TypeScript"
        tech_stack = detect_tech_stack(prompt)
        
        assert tech_stack["use_react"] is True
        assert tech_stack["frontend_framework"] == "react"
    
    def test_detect_nextjs(self):
        """Test Next.js framework detection."""
        prompt = "Build a Next.js application"
        tech_stack = detect_tech_stack(prompt)
        
        assert tech_stack["use_nextjs"] is True
        assert tech_stack["use_react"] is True
        assert tech_stack["frontend_framework"] == "nextjs"
    
    def test_detect_vue(self):
        """Test Vue framework detection."""
        prompt = "Create a Vue.js single page application"
        tech_stack = detect_tech_stack(prompt)
        
        assert tech_stack["use_vue"] is True
        assert tech_stack["frontend_framework"] == "vue"
    
    def test_detect_angular(self):
        """Test Angular framework detection."""
        prompt = "Build an Angular enterprise app"
        tech_stack = detect_tech_stack(prompt)
        
        assert tech_stack["use_angular"] is True
        assert tech_stack["frontend_framework"] == "angular"
    
    def test_detect_tailwind(self):
        """Test Tailwind CSS detection."""
        prompt = "Create a website with Tailwind CSS styling"
        tech_stack = detect_tech_stack(prompt)
        
        assert tech_stack["use_tailwind"] is True
        assert tech_stack["css_framework"] == "tailwind"
    
    def test_detect_bootstrap(self):
        """Test Bootstrap CSS detection."""
        prompt = "Build a landing page using Bootstrap"
        tech_stack = detect_tech_stack(prompt)
        
        assert tech_stack["use_bootstrap"] is True
        assert tech_stack["css_framework"] == "bootstrap"
    
    def test_detect_typescript(self):
        """Test TypeScript detection."""
        prompt = "Create a TypeScript React application"
        tech_stack = detect_tech_stack(prompt)
        
        assert tech_stack["use_typescript"] is True
    
    def test_detect_sass(self):
        """Test SASS/SCSS detection."""
        prompt = "Build a site with SASS styling"
        tech_stack = detect_tech_stack(prompt)
        
        assert tech_stack["use_sass"] is True
    
    def test_default_vanilla(self):
        """Test default to React when no framework specified (React is the default)."""
        prompt = "Create a simple website"
        tech_stack = detect_tech_stack(prompt)
        
        # React is the default framework for modern apps
        assert tech_stack["frontend_framework"] == "react"
        assert tech_stack["css_framework"] == "tailwind"  # Tailwind is default CSS
    
    def test_case_insensitive_detection(self):
        """Test that detection is case insensitive."""
        prompts = [
            "REACT application",
            "React app",
            "react project",
        ]
        
        for prompt in prompts:
            tech_stack = detect_tech_stack(prompt)
            assert tech_stack["use_react"] is True


class TestMultipageDetection:
    """Tests for multipage requirement detection."""
    
    def test_detect_multipage_explicit(self):
        """Test explicit multipage detection."""
        prompt = "Create a multipage website with home, about, and contact pages"
        assert detect_multipage_requirement(prompt) is True
    
    def test_detect_multi_page_variant(self):
        """Test 'multi-page' variant detection."""
        prompt = "Build a multi-page application"
        assert detect_multipage_requirement(prompt) is True
    
    def test_detect_multiple_pages(self):
        """Test 'multiple pages' detection."""
        prompt = "I need multiple pages for my site"
        assert detect_multipage_requirement(prompt) is True
    
    def test_single_page_default(self):
        """Test single page default when not specified."""
        prompt = "Create a landing page"
        assert detect_multipage_requirement(prompt) is False


class TestTechStackDescription:
    """Tests for tech stack description builder."""
    
    def test_react_description(self):
        """Test React tech stack description."""
        tech_stack = {
            "frontend_framework": "react",
            "css_framework": "tailwind",
            "use_typescript": True,
        }
        
        description = build_tech_stack_description(tech_stack)
        
        assert "React" in description
        assert "Tailwind CSS" in description
        assert "TypeScript" in description
    
    def test_vue_description(self):
        """Test Vue tech stack description."""
        tech_stack = {
            "frontend_framework": "vue",
            "css_framework": "custom",
            "use_typescript": False,
        }
        
        description = build_tech_stack_description(tech_stack)
        
        assert "Vue.js" in description
        assert "JavaScript" in description
    
    def test_vanilla_description(self):
        """Test vanilla JavaScript description."""
        tech_stack = {
            "frontend_framework": "vanilla",
            "css_framework": "custom",
            "use_typescript": False,
        }
        
        description = build_tech_stack_description(tech_stack)
        
        assert "Vanilla JavaScript" in description


class TestFileStructure:
    """Tests for file structure builder."""
    
    def test_react_structure(self):
        """Test React file structure."""
        structure = build_file_structure(
            frontend_framework="react",
            css_framework="tailwind",
            use_typescript=True,
            is_multipage=False
        )
        
        assert "src/" in structure
        assert "App.tsx" in structure
        assert "package.json" in structure
    
    def test_nextjs_structure(self):
        """Test Next.js file structure."""
        structure = build_file_structure(
            frontend_framework="nextjs",
            css_framework="tailwind",
            use_typescript=True,
            is_multipage=True
        )
        
        assert "app/" in structure
        assert "layout.tsx" in structure
    
    def test_vue_structure(self):
        """Test Vue file structure."""
        structure = build_file_structure(
            frontend_framework="vue",
            css_framework="custom",
            use_typescript=False,
            is_multipage=False
        )
        
        assert "App.vue" in structure
    
    def test_vanilla_structure(self):
        """Test vanilla HTML/CSS/JS structure."""
        structure = build_file_structure(
            frontend_framework="vanilla",
            css_framework="custom",
            use_typescript=False,
            is_multipage=True
        )
        
        assert "index.html" in structure
        assert "about.html" in structure


class TestFrontendPhaseExecutor:
    """Tests for FrontendPhaseExecutor class."""
    
    def test_executor_initialization(self, temp_project_root, mock_artifact_manager, mock_ai_interface, mock_skills_manager, sample_config):
        """Test executor initialization."""
        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600
        )
        
        assert executor.project_root == temp_project_root
        assert executor.timeout_per_phase == 600
    
    def test_create_minimal_project_setup(self, temp_project_root, mock_artifact_manager, mock_ai_interface, mock_skills_manager, sample_config):
        """Test minimal project setup creation."""
        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600
        )
        
        tech_stack = {"frontend_framework": "react", "use_typescript": True}
        executor._create_minimal_project_setup(tech_stack)
        
        # Files are created in frontend/ subdirectory (frontend_subdir defaults to "frontend")
        assert (temp_project_root / "frontend" / "package.json").exists()
        assert (temp_project_root / "frontend" / "tsconfig.json").exists()
    
    def test_create_minimal_ui_components(self, temp_project_root, mock_artifact_manager, mock_ai_interface, mock_skills_manager, sample_config):
        """Test minimal UI components creation."""
        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600
        )
        
        tech_stack = {"frontend_framework": "react", "use_typescript": True}
        executor._create_minimal_ui_components(tech_stack)
        
        # Files are created in frontend/src/components/ui (frontend_subdir defaults to "frontend")
        assert (temp_project_root / "frontend" / "src" / "components" / "ui" / "Button.tsx").exists()
        assert (temp_project_root / "frontend" / "src" / "components" / "ui" / "Card.tsx").exists()
    
    def test_create_minimal_layout(self, temp_project_root, mock_artifact_manager, mock_ai_interface, mock_skills_manager, sample_config):
        """Test minimal layout creation."""
        executor = FrontendPhaseExecutor(
            project_root=temp_project_root,
            artifact_manager=mock_artifact_manager,
            ai_interface=mock_ai_interface,
            skills_manager=mock_skills_manager,
            config=sample_config,
            timeout_per_phase=600
        )
        
        tech_stack = {"frontend_framework": "react", "use_typescript": True}
        executor._create_minimal_layout(tech_stack)
        
        # Files are created in frontend/src/components (frontend_subdir defaults to "frontend")
        assert (temp_project_root / "frontend" / "src" / "components" / "Layout.tsx").exists()


class TestFrontendPhasesConfig:
    """Tests for frontend phases configuration."""
    
    def test_all_phases_have_config(self):
        """Test that all frontend phases have configuration."""
        for phase in FrontendPhase:
            assert phase in FRONTEND_PHASES_CONFIG
    
    def test_phase_config_structure(self):
        """Test that phase config has required fields."""
        required_fields = ["name", "description", "max_tokens", "temperature", "outputs"]
        
        for phase, config in FRONTEND_PHASES_CONFIG.items():
            for field in required_fields:
                assert field in config, f"Missing {field} in {phase.value} config"
    
    def test_phase_dependencies(self):
        """Test that phase dependencies are valid."""
        for phase, config in FRONTEND_PHASES_CONFIG.items():
            deps = config.get("dependencies", [])
            for dep in deps:
                assert isinstance(dep, FrontendPhase)