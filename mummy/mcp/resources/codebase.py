"""
Codebase Resources for MCP

Provides codebase access as MCP resources.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, Any
import logging

logger = logging.getLogger(__name__)


def register_resources(server) -> None:
    """Register codebase resources with an MCP server"""
    from ..server import MCPResource
    
    server.register_resource(MCPResource(
        uri="codebase://file",
        name="Codebase File",
        description="Access a file in the codebase by path",
        mime_type="text/plain",
        handler=get_file_resource
    ))
    
    server.register_resource(MCPResource(
        uri="codebase://structure",
        name="Codebase Structure",
        description="Get the structure of the codebase",
        mime_type="application/json",
        handler=get_structure_resource
    ))
    
    server.register_resource(MCPResource(
        uri="codebase://manifest",
        name="Codebase Manifest",
        description="Get the codebase manifest with all files",
        mime_type="application/json",
        handler=get_manifest_resource
    ))


def get_file_resource(uri: str = "codebase://file") -> str:
    """Get a file from the codebase"""
    # Parse path from query parameters
    # In real implementation, this would extract path from the URI
    return "File content would be returned here based on URI parameters"


def get_structure_resource(uri: str = "codebase://structure") -> str:
    """Get codebase structure"""
    import json
    
    # Get project root from environment or default
    project_root = Path(os.environ.get("MUMMY_PROJECT_ROOT", "."))
    
    structure = {
        "root": str(project_root),
        "directories": [],
        "files": []
    }
    
    try:
        for item in project_root.iterdir():
            if item.is_dir():
                structure["directories"].append({
                    "name": item.name,
                    "path": str(item.relative_to(project_root))
                })
            else:
                structure["files"].append({
                    "name": item.name,
                    "path": str(item.relative_to(project_root)),
                    "size": item.stat().st_size
                })
    except Exception as e:
        logger.error(f"Error getting structure: {e}")
    
    return json.dumps(structure, indent=2)


def get_manifest_resource(uri: str = "codebase://manifest") -> str:
    """Get codebase manifest"""
    import json
    
    project_root = Path(os.environ.get("MUMMY_PROJECT_ROOT", "."))
    
    manifest = {
        "root": str(project_root),
        "files": []
    }
    
    try:
        for file_path in project_root.rglob("*"):
            if file_path.is_file():
                manifest["files"].append({
                    "path": str(file_path.relative_to(project_root)),
                    "size": file_path.stat().st_size,
                    "extension": file_path.suffix
                })
    except Exception as e:
        logger.error(f"Error building manifest: {e}")
    
    return json.dumps(manifest, indent=2)
