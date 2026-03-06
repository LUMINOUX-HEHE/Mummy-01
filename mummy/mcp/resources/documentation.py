"""
Documentation Resources for MCP

Provides documentation access as MCP resources.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)


def register_resources(server) -> None:
    """Register documentation resources with an MCP server"""
    from ..server import MCPResource
    
    server.register_resource(MCPResource(
        uri="docs://readme",
        name="Project README",
        description="The project README documentation",
        mime_type="text/markdown",
        handler=get_readme
    ))
    
    server.register_resource(MCPResource(
        uri="docs://architecture",
        name="Architecture Documentation",
        description="The project architecture documentation",
        mime_type="text/markdown",
        handler=get_architecture
    ))
    
    server.register_resource(MCPResource(
        uri="docs://api",
        name="API Documentation",
        description="The project API documentation",
        mime_type="text/markdown",
        handler=get_api_docs
    ))


def get_readme(uri: str = "docs://readme") -> str:
    """Get project README"""
    project_root = Path(".")
    
    readme_paths = ["README.md", "readme.md", "README.rst", "README.txt"]
    
    for readme_path in readme_paths:
        path = project_root / readme_path
        if path.exists():
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    return f.read()
            except Exception as e:
                logger.error(f"Error reading README: {e}")
    
    return "# README\n\nNo README found in project."


def get_architecture(uri: str = "docs://architecture") -> str:
    """Get architecture documentation"""
    project_root = Path(".")
    
    arch_paths = ["ARCHITECTURE.md", "docs/ARCHITECTURE.md", "docs/architecture.md"]
    
    for arch_path in arch_paths:
        path = project_root / arch_path
        if path.exists():
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    return f.read()
            except Exception as e:
                logger.error(f"Error reading architecture: {e}")
    
    return "# Architecture\n\nNo architecture documentation found."


def get_api_docs(uri: str = "docs://api") -> str:
    """Get API documentation"""
    project_root = Path(".")
    
    api_paths = ["API.md", "docs/API.md", "docs/api.md", "API_REFERENCE.md"]
    
    for api_path in api_paths:
        path = project_root / api_path
        if path.exists():
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    return f.read()
            except Exception as e:
                logger.error(f"Error reading API docs: {e}")
    
    return "# API Documentation\n\nNo API documentation found."
