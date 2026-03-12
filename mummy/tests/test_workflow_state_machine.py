"""
Tests for MUMMY workflow state machine.

Converted from verify_day8.py, verify_day9.py, verify_day10.py, etc.
"""

import pytest
import json
from pathlib import Path

from mummy.workflow.state_machine import (
    WorkflowState,
    DomainPhase,
    FrontendPhase,
    BackendPhase,
    TestingPhase,
    ValidationPhase,
    ReviewPhase,
    WorkflowException,
    WorkflowStateMachine,
    is_valid_transition,
    get_valid_transitions,
    FRONTEND_PHASES_CONFIG,
    BACKEND_PHASES_CONFIG,
    DOMAIN_PHASES_CONFIG,
    TESTING_PHASES_CONFIG,
    get_domain_phase_sequence,
)


class TestWorkflowState:
    """Tests for WorkflowState enum."""
    
    def test_state_values(self):
        """Test that all expected states exist."""
        expected_states = [
            "idle", "requirement_analysis", "competitive_research", "planning",
            "architecture", "design_research", "backend_coding", "frontend_coding",
            "code_validation", "testing", "bug_analysis", "fix_planning",
            "fixing", "verification", "complete", "failed"
        ]
        
        print(f"\nDEBUG: WorkflowState.IDLE.value = {WorkflowState.IDLE.value}")
        print(f"DEBUG: WorkflowState.PLANNING.value = {WorkflowState.PLANNING.value}")
        for state_name in expected_states:
            assert hasattr(WorkflowState, state_name.upper()) or \
                   any(s.value == state_name for s in WorkflowState)
    
    def test_state_enum_count(self):
        """Test that we have the expected number of states."""
        assert len(WorkflowState) >= 15  # At least 15 states


class TestFrontendPhase:
    """Tests for FrontendPhase enum."""
    
    def test_frontend_phases_exist(self):
        """Test that all frontend phases exist."""
        expected_phases = [
            "project_setup", "architecture", "ui_components",
            "layout", "pages_core", "pages_auth", "styling_integration"
        ]
        
        for phase_name in expected_phases:
            assert hasattr(FrontendPhase, phase_name.upper()) or \
                   any(p.value == phase_name for p in FrontendPhase)
    
    def test_frontend_phases_config(self):
        """Test that frontend phases have valid configuration."""
        for phase in FrontendPhase:
            config = FRONTEND_PHASES_CONFIG.get(phase)
            assert config is not None
            assert "name" in config
            assert "max_tokens" in config
            assert "temperature" in config
            assert config["max_tokens"] > 0


class TestDomainPhase:
    """Tests for domain-first workflow phases."""

    def test_domain_phases_exist(self):
        expected_phases = [
            "platform_foundation",
            "auth_identity",
            "org_rbac",
            "projects_workflows",
            "tasks_execution",
            "communication_realtime",
            "notifications_integrations",
            "analytics_reporting",
            "admin_billing",
            "experience_accessibility",
        ]

        for phase_name in expected_phases:
            assert any(phase.value == phase_name for phase in DomainPhase)

    def test_domain_phase_config(self):
        for phase in DomainPhase:
            config = DOMAIN_PHASES_CONFIG.get(phase)
            assert config is not None
            assert "dependencies" in config
            assert "legacy_backend_phases" in config
            assert "legacy_frontend_phases" in config

    def test_domain_phase_sequence_is_dependency_ordered(self):
        sequence = get_domain_phase_sequence()
        assert sequence[0] == DomainPhase.PLATFORM_FOUNDATION
        assert sequence[1] == DomainPhase.AUTH_IDENTITY
        assert sequence[2] == DomainPhase.ORG_RBAC


class TestBackendPhase:
    """Tests for BackendPhase enum."""
    
    def test_backend_phases_exist(self):
        """Test that all backend phases exist."""
        expected_phases = [
            "models", "routes", "controllers", "middleware", "integration"
        ]
        
        for phase_name in expected_phases:
            assert hasattr(BackendPhase, phase_name.upper()) or \
                   any(p.value == phase_name for p in BackendPhase)
    
    def test_backend_phases_config(self):
        """Test that backend phases have valid configuration."""
        for phase in BackendPhase:
            config = BACKEND_PHASES_CONFIG.get(phase)
            assert config is not None
            assert "name" in config
            assert "max_tokens" in config
            assert "temperature" in config


class TestStateTransitions:
    """Tests for state transition validation."""
    
    def test_valid_transition_idle_to_planning(self):
        """Test valid transition from IDLE to PLANNING."""
        assert is_valid_transition(WorkflowState.IDLE, WorkflowState.PLANNING)
    
    def test_valid_transition_planning_to_architecture(self):
        """Test valid transition from PLANNING to ARCHITECTURE."""
        assert is_valid_transition(WorkflowState.PLANNING, WorkflowState.ARCHITECTURE)

    def test_architecture_transitions_directly_to_design_research(self):
        """Architecture should flow directly to design research."""
        transitions = get_valid_transitions(WorkflowState.ARCHITECTURE)
        assert WorkflowState.DESIGN_RESEARCH in transitions
        assert WorkflowState.SEARCH_ARCHITECTURE not in transitions
    
    def test_valid_transition_to_failed(self):
        """Test that transition to FAILED is always valid."""
        for state in WorkflowState:
            assert is_valid_transition(state, WorkflowState.FAILED)
    
    def test_invalid_transition_idle_to_complete(self):
        """Test invalid transition from IDLE to COMPLETE."""
        assert not is_valid_transition(WorkflowState.IDLE, WorkflowState.COMPLETE)
    
    def test_invalid_transition_complete_to_any(self):
        """Test that COMPLETE state has no valid outgoing transitions."""
        transitions = get_valid_transitions(WorkflowState.COMPLETE)
        assert len(transitions) == 0


class TestWorkflowStateMachine:
    """Tests for WorkflowStateMachine class."""
    
    def test_initial_state(self):
        """Test that initial state is IDLE."""
        sm = WorkflowStateMachine()
        assert sm.state == WorkflowState.IDLE
    
    def test_transition_to(self):
        """Test valid state transition."""
        sm = WorkflowStateMachine()
        sm.transition_to(WorkflowState.PLANNING)
        assert sm.state == WorkflowState.PLANNING
    
    def test_transition_to_invalid_raises(self):
        """Test that invalid transition raises exception."""
        sm = WorkflowStateMachine()
        with pytest.raises(WorkflowException):
            sm.transition_to(WorkflowState.COMPLETE)
    
    def test_transition_without_validation(self):
        """Test transition without validation."""
        sm = WorkflowStateMachine()
        sm.transition_to(WorkflowState.COMPLETE, validate=False)
        assert sm.state == WorkflowState.COMPLETE
    
    def test_state_history(self):
        """Test that state history is recorded."""
        sm = WorkflowStateMachine()
        sm.transition_to(WorkflowState.PLANNING)
        sm.transition_to(WorkflowState.ARCHITECTURE)
        
        history = sm.state_history
        assert len(history) == 2
        assert history[0]["from_state"] == "idle"
        assert history[0]["to_state"] == "planning"
    
    def test_checkpoint_export_import(self):
        """Test checkpoint export and import."""
        sm = WorkflowStateMachine()
        sm.transition_to(WorkflowState.PLANNING, confidence=0.8)
        
        checkpoint = sm.to_checkpoint()
        assert "state" in checkpoint
        assert checkpoint["state"] == "planning"
        
        sm2 = WorkflowStateMachine()
        sm2.from_checkpoint(checkpoint)
        assert sm2.state == WorkflowState.PLANNING
    
    def test_can_transition_to(self):
        """Test can_transition_to method."""
        sm = WorkflowStateMachine()
        assert sm.can_transition_to(WorkflowState.PLANNING)
        assert not sm.can_transition_to(WorkflowState.COMPLETE)
    
    def test_get_valid_transitions(self):
        """Test get_valid_transitions method."""
        sm = WorkflowStateMachine()
        transitions = sm.get_valid_transitions()
        assert WorkflowState.PLANNING in transitions
        assert WorkflowState.REQUIREMENT_ANALYSIS in transitions


class TestTestingPhases:
    """Tests for testing phases configuration."""
    
    def test_testing_phases_exist(self):
        """Test that all testing phases exist."""
        expected_phases = [
            "unit_tests", "component_tests", "integration_tests", "e2e_tests"
        ]
        
        for phase_name in expected_phases:
            assert hasattr(TestingPhase, phase_name.upper()) or \
                   any(p.value == phase_name for p in TestingPhase)
    
    def test_testing_phases_config(self):
        """Test that testing phases have valid configuration."""
        for phase in TestingPhase:
            config = TESTING_PHASES_CONFIG.get(phase)
            assert config is not None
            assert "name" in config
            assert "max_tokens" in config


class TestValidationPhases:
    """Tests for validation phases."""
    
    def test_validation_phases_exist(self):
        """Test that all validation phases exist."""
        expected_phases = [
            "syntax_check", "import_check", "type_check", "lint_check"
        ]
        
        for phase_name in expected_phases:
            assert hasattr(ValidationPhase, phase_name.upper()) or \
                   any(p.value == phase_name for p in ValidationPhase)


class TestReviewPhases:
    """Tests for review phases."""
    
    def test_review_phases_exist(self):
        """Test that all review phases exist."""
        expected_phases = [
            "security_review", "performance_review", "accessibility_review"
        ]
        
        for phase_name in expected_phases:
            assert hasattr(ReviewPhase, phase_name.upper()) or \
                   any(p.value == phase_name for p in ReviewPhase)


class TestWorkflowException:
    """Tests for WorkflowException."""
    
    def test_exception_message(self):
        """Test that exception message is preserved."""
        msg = "Test workflow error"
        exc = WorkflowException(msg)
        assert str(exc) == msg
    
    def test_exception_is_exception(self):
        """Test that WorkflowException is an Exception."""
        exc = WorkflowException("test")
        assert isinstance(exc, Exception)
