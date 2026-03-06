"""
GitHub Actions Native Integration for MUMMY.

This module provides native GitHub Actions integration for CI/CD workflows,
including workflow generation, validation, optimization, and GitHub API integration.
"""

from .actions.generator import WorkflowGenerator
from .actions.parser import WorkflowParser
from .actions.validator import WorkflowValidator
from .actions.optimizer import WorkflowOptimizer
from .integration.client import GitHubClient
from .integration.webhook_handler import WebhookHandler
from .integration.checks import ChecksAPI
from .integration.pr_integration import PRIntegration

__version__ = "1.0.0"

__all__ = [
    "WorkflowGenerator",
    "WorkflowParser",
    "WorkflowValidator",
    "WorkflowOptimizer",
    "GitHubClient",
    "WebhookHandler",
    "ChecksAPI",
    "PRIntegration",
]
