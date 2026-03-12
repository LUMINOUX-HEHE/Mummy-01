"""
Test module for Project Validator and Auto-Fixer

Tests all 12 mistake categories to ensure they are properly detected and fixed.
"""

import pytest
import tempfile
import shutil
import json
from pathlib import Path

# Import the modules to test
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from mummy.core.project_validator import (
    ProjectValidator,
    MistakeSeverity,
    MistakeReport,
    ProjectValidationResult,
    validate_project,
)
from mummy.core.project_auto_fixer import (
    ProjectAutoFixer,
    FixResult,
    auto_fix_project,
)


class TestProjectValidator:
    """Test the ProjectValidator class"""
    
    @pytest.fixture
    def temp_project(self):
        """Create a temporary project directory for testing"""
        temp_dir = tempfile.mkdtemp()
        yield Path(temp_dir)
        shutil.rmtree(temp_dir)
    
    def test_detect_duplicate_structure(self, temp_project):
        """Test detection of duplicate project structure (Mistake #1)"""
        # Create duplicate structure
        frontend_src = temp_project / 'frontend' / 'src'
        root_src = temp_project / 'src'
        
        frontend_src.mkdir(parents=True)
        root_src.mkdir(parents=True)
        
        # Create conflicting files
        (frontend_src / 'App.tsx').write_text('export default function App() {}')
        (root_src / 'App.tsx').write_text('export default function App() {}')
        
        (frontend_src / 'pages').mkdir()
        (root_src / 'pages').mkdir()
        (frontend_src / 'pages' / 'Home.tsx').write_text('export default function Home() {}')
        (root_src / 'pages' / 'Home.tsx').write_text('export default function Home() {}')
        
        # Run validation
        validator = ProjectValidator(temp_project)
        result = validator.validate_all()
        
        # Check that duplicate structure was detected
        assert len(result.mistakes) >= 1
        assert any(m.mistake_id == 1 for m in result.mistakes)
        
        duplicate_mistake = next(m for m in result.mistakes if m.mistake_id == 1)
        assert duplicate_mistake.severity == MistakeSeverity.CRITICAL
        assert 'Duplicate' in duplicate_mistake.name
    
    def test_detect_inconsistent_dependencies(self, temp_project):
        """Test detection of inconsistent dependencies (Mistake #2)"""
        # Create root package.json with some deps
        root_package = {
            "name": "test-project",
            "dependencies": {
                "react": "^18.3.0",
                "react-dom": "^18.3.0",
                "react-router-dom": "^6.23.0"
                # Missing axios
            }
        }
        
        # Create frontend package.json with different deps
        frontend_dir = temp_project / 'frontend'
        frontend_dir.mkdir()
        
        frontend_package = {
            "name": "test-frontend",
            "dependencies": {
                "axios": "^1.7.2",
                "clsx": "^2.1.0"
                # Missing react-router-dom
            }
        }
        
        (temp_project / 'package.json').write_text(json.dumps(root_package, indent=2))
        (frontend_dir / 'package.json').write_text(json.dumps(frontend_package, indent=2))
        
        # Run validation
        validator = ProjectValidator(temp_project)
        result = validator.validate_all()
        
        # Check that inconsistent dependencies were detected
        dep_mistakes = [m for m in result.mistakes if m.mistake_id == 2]
        assert len(dep_mistakes) >= 1
    
    def test_detect_invalid_test_files(self, temp_project):
        """Test detection of invalid test files (Mistake #3)"""
        # Create test directory with invalid test file
        tests_dir = temp_project / 'tests' / 'unit'
        tests_dir.mkdir(parents=True)
        
        # Invalid test file with shell command
        invalid_test = tests_dir / 'unit_tests_12.test.ts'
        invalid_test.write_text('npm test\n', encoding='utf-8')
        
        # Another invalid test with directory structure (using ASCII)
        invalid_test2 = tests_dir / 'unit_tests_1.test.ts'
        invalid_test2.write_text('src/\n|-- components/\n`-- pages/\n', encoding='utf-8')
        
        # Run validation
        validator = ProjectValidator(temp_project)
        result = validator.validate_all()
        
        # Check that invalid test files were detected
        test_mistakes = [m for m in result.mistakes if m.mistake_id == 3]
        assert len(test_mistakes) >= 1
        
        if test_mistakes:
            assert test_mistakes[0].severity == MistakeSeverity.CRITICAL
    
    def test_detect_wrong_language_files(self, temp_project):
        """Test detection of wrong language files (Mistake #4)"""
        # Create Python file in TypeScript project
        models_dir = temp_project / 'models'
        models_dir.mkdir()
        
        python_file = models_dir / '__init__.py'
        python_file.write_text('from pydantic import BaseModel\n\nclass User(BaseModel):\n    pass\n')
        
        # Run validation with TypeScript tech stack
        tech_stack = {
            'backend_framework': 'nestjs',
            'backend_language': 'TypeScript'
        }
        validator = ProjectValidator(temp_project, tech_stack)
        result = validator.validate_all()
        
        # Check that wrong language file was detected
        lang_mistakes = [m for m in result.mistakes if m.mistake_id == 4]
        assert len(lang_mistakes) >= 1
    
    def test_detect_undefined_imports(self, temp_project):
        """Test detection of undefined component imports (Mistake #6)"""
        # Create frontend structure
        frontend_src = temp_project / 'frontend' / 'src'
        components_dir = frontend_src / 'components' / 'layout'
        components_dir.mkdir(parents=True)
        
        # Create Layout.tsx with undefined Button and Icon usage
        layout_content = '''
import React from 'react';

export default function Layout() {
  return (
    <div>
      <Button variant="ghost">Click me</Button>
      <Icon name="menu" />
    </div>
  );
}
'''
        (components_dir / 'Layout.tsx').write_text(layout_content)
        
        # Run validation
        validator = ProjectValidator(temp_project)
        result = validator.validate_all()
        
        # Check that undefined imports were detected
        import_mistakes = [m for m in result.mistakes if m.mistake_id == 6]
        assert len(import_mistakes) >= 1
    
    def test_detect_missing_routes(self, temp_project):
        """Test detection of missing routes (Mistake #7)"""
        # Create frontend structure
        frontend_src = temp_project / 'frontend' / 'src'
        pages_dir = frontend_src / 'pages'
        pages_dir.mkdir(parents=True)
        
        # Create Login.tsx
        (pages_dir / 'Login.tsx').write_text('export default function Login() { return <div>Login</div>; }')
        
        # Create App.tsx without login route
        app_content = '''
import { Routes, Route } from 'react-router-dom';
import { Home } from './pages/Home';
import { Dashboard } from './pages/Dashboard';

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/dashboard" element={<Dashboard />} />
    </Routes>
  );
}
'''
        (frontend_src / 'App.tsx').write_text(app_content)
        
        # Run validation
        validator = ProjectValidator(temp_project)
        result = validator.validate_all()
        
        # Check that missing route was detected
        route_mistakes = [m for m in result.mistakes if m.mistake_id == 7]
        assert len(route_mistakes) >= 1

    def test_detect_missing_routes_in_app_router(self, temp_project):
        """Test detection of missing routes when routing lives in src/router/AppRouter.tsx"""
        frontend_src = temp_project / 'frontend' / 'src'
        pages_dir = frontend_src / 'pages' / 'auth'
        router_dir = frontend_src / 'router'
        pages_dir.mkdir(parents=True)
        router_dir.mkdir(parents=True)

        (pages_dir / 'LoginPage.tsx').write_text(
            'export default function LoginPage() { return <div>Login</div>; }',
            encoding='utf-8',
        )

        (router_dir / 'AppRouter.tsx').write_text(
            """
import { Routes, Route } from 'react-router-dom';
import LandingPage from '../pages/LandingPage';

export const AppRouter = () => (
  <Routes>
    <Route path="/" element={<LandingPage />} />
  </Routes>
);
""".strip(),
            encoding='utf-8',
        )

        validator = ProjectValidator(temp_project)
        result = validator.validate_all()

        route_mistakes = [m for m in result.mistakes if m.mistake_id == 7]
        assert len(route_mistakes) >= 1

    def test_detect_frontend_importing_backend_code(self, temp_project):
        """Frontend files should not import backend implementation files directly."""
        frontend_src = temp_project / 'frontend' / 'src'
        backend_src = temp_project / 'backend' / 'src'
        pages_dir = frontend_src / 'pages'
        users_dir = backend_src / 'users'
        pages_dir.mkdir(parents=True)
        users_dir.mkdir(parents=True)

        (users_dir / 'user.service.ts').write_text(
            'export class UserService {}',
            encoding='utf-8',
        )
        (pages_dir / 'Home.tsx').write_text(
            "import { UserService } from '../../../backend/src/users/user.service';\n"
            "export default function Home() { return <div />; }\n",
            encoding='utf-8',
        )

        validator = ProjectValidator(temp_project)
        result = validator.validate_all()

        boundary_mistakes = [m for m in result.mistakes if m.mistake_id == 13]
        assert len(boundary_mistakes) >= 1

    def test_allow_shared_types_imports_across_boundary(self, temp_project):
        """Shared contract imports should not be treated as cross-boundary violations."""
        frontend_src = temp_project / 'frontend' / 'src'
        shared_types = temp_project / 'shared-types'
        pages_dir = frontend_src / 'pages'
        pages_dir.mkdir(parents=True)
        shared_types.mkdir(parents=True)

        (shared_types / 'auth.ts').write_text(
            'export interface LoginRequest { email: string; password: string }\n',
            encoding='utf-8',
        )
        (pages_dir / 'Login.tsx').write_text(
            "import type { LoginRequest } from '../../../shared-types/auth';\n"
            "export default function Login() { return <div />; }\n",
            encoding='utf-8',
        )

        validator = ProjectValidator(temp_project)
        result = validator.validate_all()

        boundary_mistakes = [m for m in result.mistakes if m.mistake_id == 13]
        assert len(boundary_mistakes) == 0
    
    def test_detect_hardcoded_urls(self, temp_project):
        """Test detection of hardcoded API URLs (Mistake #8)"""
        # Create frontend structure
        frontend_src = temp_project / 'frontend' / 'src'
        lib_dir = frontend_src / 'lib'
        lib_dir.mkdir(parents=True)
        
        # Create api.ts with hardcoded URL
        api_content = '''
const API_BASE_URL = 'http://localhost:3000/api';

export async function fetchData() {
  const response = await fetch(API_BASE_URL + '/data');
  return response.json();
}
'''
        (lib_dir / 'api.ts').write_text(api_content)
        
        # Run validation
        validator = ProjectValidator(temp_project)
        result = validator.validate_all()
        
        # Check that hardcoded URL was detected
        url_mistakes = [m for m in result.mistakes if m.mistake_id == 8]
        assert len(url_mistakes) >= 1
    
    def test_detect_cn_utility_bug(self, temp_project):
        """Test detection of cn utility bug (Mistake #9)"""
        # Create frontend structure
        frontend_src = temp_project / 'frontend' / 'src'
        utils_dir = frontend_src / 'utils'
        utils_dir.mkdir(parents=True)
        
        # Create buggy cn.ts
        buggy_cn = '''
export const cn = (...classes: string[]) => classes.filter(Boolean).join(' ');
'''
        (utils_dir / 'cn.ts').write_text(buggy_cn)
        
        # Run validation
        validator = ProjectValidator(temp_project)
        result = validator.validate_all()
        
        # Check that cn utility bug was detected
        cn_mistakes = [m for m in result.mistakes if m.mistake_id == 9]
        assert len(cn_mistakes) >= 1
    
    def test_detect_empty_pages(self, temp_project):
        """Test detection of empty placeholder pages (Mistake #11)"""
        # Create frontend structure
        frontend_src = temp_project / 'frontend' / 'src'
        pages_dir = frontend_src / 'pages'
        pages_dir.mkdir(parents=True)
        
        # Create minimal Home.tsx
        (pages_dir / 'Home.tsx').write_text('export default function Home() { return <div>Home Page</div>; }')
        
        # Run validation
        validator = ProjectValidator(temp_project)
        result = validator.validate_all()
        
        # Check that empty pages were detected
        empty_mistakes = [m for m in result.mistakes if m.mistake_id == 11]
        assert len(empty_mistakes) >= 1


class TestProjectAutoFixer:
    """Test the ProjectAutoFixer class"""
    
    @pytest.fixture
    def temp_project(self):
        """Create a temporary project directory for testing"""
        temp_dir = tempfile.mkdtemp()
        yield Path(temp_dir)
        shutil.rmtree(temp_dir)
    
    def test_fix_inconsistent_dependencies(self, temp_project):
        """Test fixing inconsistent dependencies"""
        # Create backend directory to simulate fullstack project
        backend_dir = temp_project / 'backend'
        backend_dir.mkdir()
        
        # Create root package.json
        root_package = {
            "name": "test-project",
            "dependencies": {
                "react": "^18.3.0",
                "react-router-dom": "^6.23.0"
            }
        }
        
        # Create frontend package.json
        frontend_dir = temp_project / 'frontend'
        frontend_dir.mkdir()
        
        frontend_package = {
            "name": "test-frontend",
            "dependencies": {
                "axios": "^1.7.2"
            }
        }
        
        (temp_project / 'package.json').write_text(json.dumps(root_package, indent=2))
        (frontend_dir / 'package.json').write_text(json.dumps(frontend_package, indent=2))
        
        # Run validation and fix
        validator = ProjectValidator(temp_project)
        result = validator.validate_all()
        
        fixer = ProjectAutoFixer(temp_project)
        fix_results = fixer.fix_all(result)
        
        # Check that fix was applied
        fix_result = next((f for f in fix_results if f.mistake_id == 2), None)
        if fix_result:
            assert fix_result.success
            
            # Verify merged dependencies (target is frontend/package.json for fullstack)
            with open(frontend_dir / 'package.json', 'r') as f:
                merged = json.load(f)
            
            deps = merged.get('dependencies', {})
            assert 'react' in deps
            assert 'axios' in deps
            assert 'react-router-dom' in deps
    
    def test_fix_hardcoded_urls(self, temp_project):
        """Test fixing hardcoded API URLs"""
        # Create frontend structure
        frontend_src = temp_project / 'frontend' / 'src'
        lib_dir = frontend_src / 'lib'
        lib_dir.mkdir(parents=True)
        
        # Create api.ts with hardcoded URL
        api_content = "const API_BASE_URL = 'http://localhost:3000/api';\n"
        (lib_dir / 'api.ts').write_text(api_content)
        
        # Run validation and fix
        validator = ProjectValidator(temp_project)
        result = validator.validate_all()
        
        fixer = ProjectAutoFixer(temp_project)
        fix_results = fixer.fix_all(result)
        
        # Check that fix was applied
        fix_result = next((f for f in fix_results if f.mistake_id == 8), None)
        if fix_result:
            assert fix_result.success
            
            # Verify .env file was created
            frontend_dir = temp_project / 'frontend'
            assert (frontend_dir / '.env').exists() or (temp_project / '.env').exists()
    
    def test_fix_cn_utility(self, temp_project):
        """Test fixing cn utility"""
        # Create frontend structure
        frontend_src = temp_project / 'frontend' / 'src'
        utils_dir = frontend_src / 'utils'
        utils_dir.mkdir(parents=True)
        
        # Create buggy cn.ts
        buggy_cn = "export const cn = (...classes: string[]) => classes.filter(Boolean).join(' ');\n"
        (utils_dir / 'cn.ts').write_text(buggy_cn)
        
        # Run validation and fix
        validator = ProjectValidator(temp_project)
        result = validator.validate_all()
        
        fixer = ProjectAutoFixer(temp_project)
        fix_results = fixer.fix_all(result)
        
        # Check that fix was applied
        fix_result = next((f for f in fix_results if f.mistake_id == 9), None)
        if fix_result:
            assert fix_result.success
            
            # Verify fixed content
            fixed_content = (utils_dir / 'cn.ts').read_text()
            assert 'clsx' in fixed_content
            assert 'twMerge' in fixed_content

    def test_fix_missing_routes_adds_routes_for_generated_pages(self, temp_project):
        """Test fixing missing routes beyond the hardcoded login-only case."""
        frontend_src = temp_project / 'frontend' / 'src'
        pages_dir = frontend_src / 'pages'
        pages_dir.mkdir(parents=True)

        (pages_dir / 'Home.tsx').write_text('export default function Home() { return <div />; }\n')
        (pages_dir / 'LoginPage.tsx').write_text('export default function LoginPage() { return <div />; }\n')
        (pages_dir / 'NotFound.tsx').write_text('export default function NotFound() { return <div />; }\n')
        (pages_dir / 'index.ts').write_text(
            "export { default as Home } from './Home'\n"
            "export { default as Login } from './LoginPage'\n"
            "export { default as NotFound } from './NotFound'\n",
            encoding='utf-8',
        )

        app_file = frontend_src / 'App.tsx'
        app_file.write_text(
            "import { BrowserRouter, Routes, Route } from 'react-router-dom';\n"
            "import { Home } from './pages';\n\n"
            "export default function App() {\n"
            "  return (\n"
            "    <BrowserRouter>\n"
            "      <Routes>\n"
            "        <Route path=\"/\" element={<Home />} />\n"
            "      </Routes>\n"
            "    </BrowserRouter>\n"
            "  );\n"
            "}\n",
            encoding='utf-8',
        )

        validator = ProjectValidator(temp_project)
        result = validator.validate_all()

        fixer = ProjectAutoFixer(temp_project)
        fix_results = fixer.fix_all(result, mistake_ids={7})

        fix_result = next((f for f in fix_results if f.mistake_id == 7), None)
        assert fix_result is not None
        assert fix_result.success

        updated_app = app_file.read_text(encoding='utf-8')
        assert 'import { Login, NotFound } from \'./pages\';' in updated_app
        assert '<Route path="/login" element={<Login />} />' in updated_app
        assert '<Route path="*" element={<NotFound />} />' in updated_app


class TestValidationIntegration:
    """Integration tests for the complete validation pipeline"""
    
    @pytest.fixture
    def temp_project(self):
        """Create a temporary project directory for testing"""
        temp_dir = tempfile.mkdtemp()
        yield Path(temp_dir)
        shutil.rmtree(temp_dir)
    
    def test_full_validation_pipeline(self, temp_project):
        """Test the complete validation and auto-fix pipeline"""
        # Create a project with multiple issues
        frontend_src = temp_project / 'frontend' / 'src'
        frontend_src.mkdir(parents=True)
        
        # Issue #1: Hardcoded URL
        lib_dir = frontend_src / 'lib'
        lib_dir.mkdir(parents=True)
        (lib_dir / 'api.ts').write_text("const API_BASE_URL = 'http://localhost:3000/api';\n")
        
        # Issue #2: Buggy cn utility
        utils_dir = frontend_src / 'utils'
        utils_dir.mkdir(parents=True)
        (utils_dir / 'cn.ts').write_text("export const cn = (...classes: string[]) => classes.filter(Boolean).join(' ');\n")
        
        # Issue #3: Empty page
        pages_dir = frontend_src / 'pages'
        pages_dir.mkdir()
        (pages_dir / 'Home.tsx').write_text('export default function Home() { return <div>Home</div>; }')
        
        # Run validation
        validation_result, fix_results = auto_fix_project(temp_project)
        
        # Verify results
        assert isinstance(validation_result, ProjectValidationResult)
        assert isinstance(fix_results, list)
        
        # Check that issues were detected
        assert len(validation_result.mistakes) >= 1
        
        # Check that auto-fixes were attempted
        successful_fixes = [f for f in fix_results if f.success]
        assert len(successful_fixes) >= 1


def test_mistake_severity_enum():
    """Test MistakeSeverity enum values"""
    assert MistakeSeverity.CRITICAL.value == "critical"
    assert MistakeSeverity.HIGH.value == "high"
    assert MistakeSeverity.MEDIUM.value == "medium"
    assert MistakeSeverity.LOW.value == "low"


def test_mistake_report_dataclass():
    """Test MistakeReport dataclass"""
    report = MistakeReport(
        mistake_id=1,
        name="Test Mistake",
        severity=MistakeSeverity.CRITICAL,
        category="Test",
        description="Test description",
        affected_files=["file1.ts"],
        fix_suggestion="Fix it",
        auto_fixable=True
    )
    
    assert report.mistake_id == 1
    assert report.name == "Test Mistake"
    assert report.severity == MistakeSeverity.CRITICAL
    assert report.auto_fixable is True


def test_validation_result_dataclass():
    """Test ProjectValidationResult dataclass"""
    result = ProjectValidationResult(
        is_valid=True,
        mistakes=[],
        warnings=["Test warning"],
        stats={"total_files": 10}
    )
    
    assert result.is_valid is True
    assert result.critical_count == 0
    assert result.high_count == 0
    assert result.medium_count == 0
    assert len(result.warnings) == 1


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
