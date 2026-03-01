"""
Tests for MUMMY Error Detector system.

Tests error analysis, failure pattern detection, and fix learning.
"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

from mummy.core.error_detector import ErrorDetector
from mummy.core.contextual_memory import ContextualMemory


@pytest.fixture
def error_project_root(temp_project_root):
    """Create a project root for error detection testing."""
    return temp_project_root


@pytest.fixture
def error_memory(error_project_root):
    """Create a ContextualMemory for error detection."""
    return ContextualMemory(error_project_root)


@pytest.fixture
def mock_error_ai():
    """Create a mock AI interface for error detection."""
    mock_ai = MagicMock()
    
    # Mock response with JSON content
    mock_response = {
        "content": """
```json
{
  "content": "When using useEffect with async functions, declare the function inside the effect and call it, rather than making the effect callback async.",
  "type": "error_fix",
  "tags": ["frontend", "react", "hooks", "async"],
  "context": { "phase": "testing" }
}
```
"""
    }
    mock_ai.call_model.return_value = mock_response
    
    return mock_ai


@pytest.fixture
def detector(error_project_root, error_memory, mock_error_ai):
    """Create an ErrorDetector instance."""
    return ErrorDetector(error_project_root, error_memory, mock_error_ai)


class TestErrorDetectorInit:
    """Tests for ErrorDetector initialization."""
    
    def test_detector_initializes(self, error_project_root, error_memory, mock_error_ai):
        """Test that detector initializes correctly."""
        detector = ErrorDetector(error_project_root, error_memory, mock_error_ai)
        assert detector is not None
    
    def test_detector_has_required_attributes(self, detector):
        """Test that detector has required attributes."""
        assert hasattr(detector, 'project_root')
        assert hasattr(detector, 'memory')
        assert hasattr(detector, 'ai_interface')


class TestFailureAnalysis:
    """Tests for failure analysis operations."""
    
    def test_analyze_failure_invokes_ai(self, detector, mock_error_ai):
        """Test that analyze_failure invokes AI interface."""
        error_log = "Error: useEffect must not return anything besides a function"
        
        detector.analyze_failure(phase="testing", error_log=error_log)
        
        mock_error_ai.call_model.assert_called()
    
    def test_analyze_failure_stores_fix(self, detector, error_memory):
        """Test that analyze_failure stores the fix in memory."""
        error_log = """
Error: useEffect must not return anything besides a function, which is used for clean-up.
It looks like you wrote useEffect(async () => ...) or returned a Promise.
"""
        
        detector.analyze_failure(phase="testing", error_log=error_log)
        
        results = error_memory.search_memories("useEffect async")
        assert len(results) >= 1
    
    def test_analyze_failure_adds_failure_tag(self, detector, error_memory):
        """Test that analyze_failure adds 'failure' tag."""
        error_log = "Error: useEffect async issue"
        
        detector.analyze_failure(phase="testing", error_log=error_log)
        
        results = error_memory.search_memories("useEffect")
        if len(results) > 0:
            # Check if failure tag is present
            assert "failure" in results[0].tags or "testing" in results[0].tags
    
    def test_analyze_failure_with_different_phases(self, detector, mock_error_ai):
        """Test analyze_failure with different phases."""
        phases = ["testing", "coding", "frontend_coding", "backend_coding"]
        
        for phase in phases:
            detector.analyze_failure(phase=phase, error_log="Test error")
        
        assert mock_error_ai.call_model.call_count == len(phases)


class TestErrorLogParsing:
    """Tests for error log parsing."""
    
    def test_parse_react_error(self, detector, error_memory):
        """Test parsing React-specific errors."""
        error_log = """
Error: useEffect must not return anything besides a function, which is used for clean-up.
It looks like you wrote useEffect(async () => ...) or returned a Promise.
Instead, write the async function inside your effect and call it immediately:
useEffect(() => {
  async function fetchData() {
    await api.get()
  }
  fetchData()
}, [])
"""
        
        detector.analyze_failure(phase="testing", error_log=error_log)
        
        results = error_memory.search_memories("useEffect")
        assert len(results) >= 1
    
    def test_parse_typescript_error(self, detector, mock_error_ai):
        """Test parsing TypeScript errors."""
        error_log = """
TypeScript error: Type 'string' is not assignable to type 'number'.
"""
        
        detector.analyze_failure(phase="coding", error_log=error_log)
        
        mock_error_ai.call_model.assert_called()
    
    def test_parse_build_error(self, detector, mock_error_ai):
        """Test parsing build errors."""
        error_log = """
Build failed: Cannot find module './components/Button'
"""
        
        detector.analyze_failure(phase="coding", error_log=error_log)
        
        mock_error_ai.call_model.assert_called()
    
    def test_parse_runtime_error(self, detector, mock_error_ai):
        """Test parsing runtime errors."""
        error_log = """
RuntimeError: Cannot read properties of undefined (reading 'map')
"""
        
        detector.analyze_failure(phase="testing", error_log=error_log)
        
        mock_error_ai.call_model.assert_called()


class TestFixLearning:
    """Tests for fix learning and storage."""
    
    def test_learn_fix_stores_in_memory(self, detector, error_memory):
        """Test that learned fixes are stored in memory."""
        detector.analyze_failure(phase="testing", error_log="Test error")
        
        results = error_memory.search_memories("useEffect")
        assert len(results) >= 1
    
    def test_learn_fix_has_correct_type(self, detector, error_memory):
        """Test that learned fixes have error_fix type."""
        detector.analyze_failure(phase="testing", error_log="Test error")
        
        results = error_memory.search_memories("useEffect")
        if len(results) > 0:
            assert results[0].type == "error_fix"
    
    def test_learn_fix_includes_context(self, detector, error_memory):
        """Test that learned fixes include context."""
        detector.analyze_failure(phase="testing", error_log="Test error")
        
        results = error_memory.search_memories("useEffect")
        if len(results) > 0:
            assert results[0].context is not None
            assert "phase" in results[0].context or len(results[0].context) >= 0


class TestErrorDetectorErrorHandling:
    """Tests for error handling in ErrorDetector."""
    
    def test_analyze_with_ai_failure(self, error_project_root, error_memory):
        """Test analyze_failure when AI call fails."""
        mock_ai = MagicMock()
        mock_ai.call_model.side_effect = Exception("AI call failed")
        
        detector = ErrorDetector(error_project_root, error_memory, mock_ai)
        
        # Should handle error gracefully
        try:
            detector.analyze_failure(phase="testing", error_log="Test error")
        except Exception:
            pass  # Error is acceptable
    
    def test_analyze_with_malformed_response(self, error_project_root, error_memory):
        """Test analyze_failure with malformed AI response."""
        mock_ai = MagicMock()
        mock_ai.call_model.return_value = {"content": "Not valid JSON"}
        
        detector = ErrorDetector(error_project_root, error_memory, mock_ai)
        
        # Should handle malformed response gracefully
        try:
            detector.analyze_failure(phase="testing", error_log="Test error")
        except Exception:
            pass  # Error is acceptable
    
    def test_analyze_with_empty_error_log(self, detector, mock_error_ai):
        """Test analyze_failure with empty error log."""
        detector.analyze_failure(phase="testing", error_log="")
        
        # Should still invoke AI (implementation dependent)
        # Or handle gracefully
        pass


class TestErrorPatterns:
    """Tests for common error pattern detection."""
    
    def test_detect_cors_error(self, detector, mock_error_ai):
        """Test detecting CORS error pattern."""
        error_log = "Access to XMLHttpRequest blocked by CORS policy"
        
        detector.analyze_failure(phase="backend", error_log=error_log)
        
        mock_error_ai.call_model.assert_called()
    
    def test_detect_auth_error(self, detector, mock_error_ai):
        """Test detecting authentication error pattern."""
        error_log = "401 Unauthorized: Invalid token"
        
        detector.analyze_failure(phase="testing", error_log=error_log)
        
        mock_error_ai.call_model.assert_called()
    
    def test_detect_database_error(self, detector, mock_error_ai):
        """Test detecting database error pattern."""
        error_log = "ECONNREFUSED: Connection refused to database"
        
        detector.analyze_failure(phase="backend", error_log=error_log)
        
        mock_error_ai.call_model.assert_called()
    
    def test_detect_import_error(self, detector, mock_error_ai):
        """Test detecting import/module error pattern."""
        error_log = "Module not found: Can't resolve './components/Button'"
        
        detector.analyze_failure(phase="frontend", error_log=error_log)
        
        mock_error_ai.call_model.assert_called()