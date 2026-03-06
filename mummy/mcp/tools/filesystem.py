"""
Filesystem Tools for MCP

Provides filesystem operations as MCP tools.
"""

from __future__ import annotations

import os
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


def register_tools(server) -> None:
    """Register filesystem tools with an MCP server"""
    from ..server import MCPTool
    
    server.register_tool(MCPTool(
        name="fs_read_file",
        description="Read the contents of a file",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file to read"
                }
            },
            "required": ["path"]
        },
        handler=read_file
    ))
    
    server.register_tool(MCPTool(
        name="fs_write_file",
        description="Write content to a file",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file to write"
                },
                "content": {
                    "type": "string",
                    "description": "Content to write"
                }
            },
            "required": ["path", "content"]
        },
        handler=write_file
    ))
    
    server.register_tool(MCPTool(
        name="fs_list_directory",
        description="List contents of a directory",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the directory to list"
                }
            },
            "required": ["path"]
        },
        handler=list_directory
    ))
    
    server.register_tool(MCPTool(
        name="fs_create_directory",
        description="Create a new directory",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the directory to create"
                },
                "parents": {
                    "type": "boolean",
                    "description": "Create parent directories if they don't exist",
                    "default": True
                }
            },
            "required": ["path"]
        },
        handler=create_directory
    ))
    
    server.register_tool(MCPTool(
        name="fs_delete_file",
        description="Delete a file",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file to delete"
                }
            },
            "required": ["path"]
        },
        handler=delete_file
    ))
    
    server.register_tool(MCPTool(
        name="fs_move_file",
        description="Move or rename a file",
        input_schema={
            "type": "object",
            "properties": {
                "source": {
                    "type": "string",
                    "description": "Source path"
                },
                "destination": {
                    "type": "string",
                    "description": "Destination path"
                }
            },
            "required": ["source", "destination"]
        },
        handler=move_file
    ))
    
    server.register_tool(MCPTool(
        name="fs_search_files",
        description="Search for files matching a pattern",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Directory to search in"
                },
                "pattern": {
                    "type": "string",
                    "description": "Glob pattern to match"
                }
            },
            "required": ["path", "pattern"]
        },
        handler=search_files
    ))
    
    server.register_tool(MCPTool(
        name="fs_get_file_info",
        description="Get information about a file or directory",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to get info for"
                }
            },
            "required": ["path"]
        },
        handler=get_file_info
    ))


def read_file(path: str) -> str:
    """Read a file"""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    
    if not file_path.is_file():
        raise ValueError(f"Path is not a file: {path}")
    
    with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
        return f.read()


def write_file(path: str, content: str) -> Dict[str, Any]:
    """Write a file"""
    file_path = Path(path)
    
    # Ensure parent directory exists
    file_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    
    return {
        "path": str(file_path),
        "size": len(content),
        "success": True
    }


def list_directory(path: str) -> Dict[str, Any]:
    """List directory contents"""
    dir_path = Path(path)
    if not dir_path.exists():
        raise FileNotFoundError(f"Directory not found: {path}")
    
    if not dir_path.is_dir():
        raise ValueError(f"Path is not a directory: {path}")
    
    entries = []
    for entry in dir_path.iterdir():
        entry_info = {
            "name": entry.name,
            "path": str(entry),
            "type": "directory" if entry.is_dir() else "file"
        }
        entries.append(entry_info)
    
    return {
        "path": str(dir_path),
        "entries": entries
    }


def create_directory(path: str, parents: bool = True) -> Dict[str, Any]:
    """Create a directory"""
    dir_path = Path(path)
    dir_path.mkdir(parents=parents, exist_ok=True)
    
    return {
        "path": str(dir_path),
        "created": True
    }


def delete_file(path: str) -> Dict[str, Any]:
    """Delete a file"""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    
    file_path.unlink()
    
    return {
        "path": str(file_path),
        "deleted": True
    }


def move_file(source: str, destination: str) -> Dict[str, Any]:
    """Move a file"""
    source_path = Path(source)
    dest_path = Path(destination)
    
    if not source_path.exists():
        raise FileNotFoundError(f"Source file not found: {source}")
    
    # Ensure parent directory exists
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    
    source_path.rename(dest_path)
    
    return {
        "source": str(source_path),
        "destination": str(dest_path),
        "success": True
    }


def search_files(path: str, pattern: str) -> Dict[str, Any]:
    """Search for files matching a pattern"""
    import fnmatch
    
    search_path = Path(path)
    if not search_path.exists():
        raise FileNotFoundError(f"Directory not found: {path}")
    
    matches = []
    for root, dirs, files in os.walk(search_path):
        for filename in files:
            if fnmatch.fnmatch(filename, pattern):
                matches.append(str(Path(root) / filename))
    
    return {
        "path": str(search_path),
        "pattern": pattern,
        "matches": matches
    }


def get_file_info(path: str) -> Dict[str, Any]:
    """Get file information"""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Path not found: {path}")
    
    stat = file_path.stat()
    
    info = {
        "path": str(file_path),
        "exists": True,
        "type": "directory" if file_path.is_dir() else "file",
        "size": stat.st_size,
        "created": stat.st_ctime,
        "modified": stat.st_mtime,
        "accessed": stat.st_atime
    }
    
    return info
