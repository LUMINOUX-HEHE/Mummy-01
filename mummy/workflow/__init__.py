"""
Workflow Module for MUMMY

This module contains the refactored workflow components split from the monolithic
workflow_manager.py for better maintainability and single responsibility.

Components:
- state_machine: State transitions and workflow state management
- frontend_phases: Frontend generation phase logic
- backend_phases: Backend generation phase logic  
- orchestrator: Main workflow orchestration
"""

from .state_machine import (
    WorkflowState,
    FrontendPhase,
    BackendPhase,
    TestingPhase,
    ValidationPhase,
    ReviewPhase,
    WorkflowException,
    FRONTEND_PHASES_CONFIG,
    BACKEND_PHASES_CONFIG,
    TESTING_PHASES_CONFIG,
    VALIDATION_PHASES_CONFIG,
    REVIEW_PHASES_CONFIG,
    is_valid_transition,
    get_valid_transitions,
)

__all__ = [
    # Enums
    'WorkflowState',
    'FrontendPhase',
    'BackendPhase', 
    'TestingPhase',
    'ValidationPhase',
    'ReviewPhase',
    # Exception
    'WorkflowException',
    # Configuration
    'FRONTEND_PHASES_CONFIG',
    'BACKEND_PHASES_CONFIG',
    'TESTING_PHASES_CONFIG',
    'VALIDATION_PHASES_CONFIG',
    'REVIEW_PHASES_CONFIG',
    # Functions
    'is_valid_transition',
    'get_valid_transitions',
]
