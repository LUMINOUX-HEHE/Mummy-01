"""Autonomous backend coding agent."""

from __future__ import annotations

from pathlib import Path

from ...core.tool_handler import create_backend_path_normalizer
from .coding_agent_base import CodingAgentBase


class BackendCodingAgent(CodingAgentBase):
    """IDE-style autonomous coding agent for backend workspaces."""

    agent_interface_name = "BACKEND_CODING_AGENT"
    config_key = "backend_coding"
    surface_name = "backend"
    default_workspace_dir = "backend"
    run_artifact_basename = "backend_coding_agent_run"

    def build_path_normalizer(self, workspace_root: Path):
        return create_backend_path_normalizer(self._relpath(workspace_root))
