"""
Deployment Tools for MCP

Provides deployment operations as MCP tools.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)


def register_tools(server) -> None:
    """Register deployment tools with an MCP server"""
    from ..server import MCPTool
    
    server.register_tool(MCPTool(
        name="deploy_docker_build",
        description="Build a Docker image",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the project with Dockerfile"
                },
                "tag": {
                    "type": "string",
                    "description": "Image tag"
                }
            },
            "required": ["path", "tag"]
        },
        handler=docker_build
    ))
    
    server.register_tool(MCPTool(
        name="deploy_vercel",
        description="Deploy to Vercel",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the project"
                }
            },
            "required": ["path"]
        },
        handler=deploy_vercel
    ))


def docker_build(path: str, tag: str) -> Dict[str, Any]:
    """Build Docker image"""
    project_path = Path(path)
    
    try:
        result = subprocess.run(
            ["docker", "build", "-t", tag, "."],
            cwd=project_path,
            capture_output=True,
            text=True,
            check=True
        )
        
        return {
            "success": True,
            "tag": tag,
            "output": result.stdout
        }
    except subprocess.CalledProcessError as e:
        return {
            "success": False,
            "error": e.stderr
        }


def deploy_vercel(path: str) -> Dict[str, Any]:
    """Deploy to Vercel"""
    project_path = Path(path)
    
    try:
        result = subprocess.run(
            ["npx", "vercel", "--yes"],
            cwd=project_path,
            capture_output=True,
            text=True
        )
        
        return {
            "success": result.returncode == 0,
            "output": result.stdout,
            "error": result.stderr if result.returncode != 0 else None
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }
