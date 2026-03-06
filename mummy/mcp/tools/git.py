"""
Git Tools for MCP

Provides Git operations as MCP tools.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


def register_tools(server) -> None:
    """Register git tools with an MCP server"""
    from ..server import MCPTool
    
    server.register_tool(MCPTool(
        name="git_status",
        description="Get the status of the git repository",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the git repository"
                }
            },
            "required": ["path"]
        },
        handler=git_status
    ))
    
    server.register_tool(MCPTool(
        name="git_log",
        description="Get the commit history",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the git repository"
                },
                "limit": {
                    "type": "integer",
                    "description": "Number of commits to show",
                    "default": 10
                }
            },
            "required": ["path"]
        },
        handler=git_log
    ))
    
    server.register_tool(MCPTool(
        name="git_branch",
        description="List branches in the repository",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the git repository"
                }
            },
            "required": ["path"]
        },
        handler=git_branch
    ))
    
    server.register_tool(MCPTool(
        name="git_diff",
        description="Show changes between commits or working tree",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the git repository"
                },
                "commit1": {
                    "type": "string",
                    "description": "First commit to compare"
                },
                "commit2": {
                    "type": "string",
                    "description": "Second commit to compare (default: working tree)"
                }
            },
            "required": ["path"]
        },
        handler=git_diff
    ))
    
    server.register_tool(MCPTool(
        name="git_add",
        description="Stage files for commit",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the git repository"
                },
                "files": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Files to stage"
                }
            },
            "required": ["path", "files"]
        },
        handler=git_add
    ))
    
    server.register_tool(MCPTool(
        name="git_commit",
        description="Commit staged changes",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the git repository"
                },
                "message": {
                    "type": "string",
                    "description": "Commit message"
                }
            },
            "required": ["path", "message"]
        },
        handler=git_commit
    ))
    
    server.register_tool(MCPTool(
        name="git_push",
        description="Push commits to remote",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the git repository"
                },
                "remote": {
                    "type": "string",
                    "description": "Remote name",
                    "default": "origin"
                },
                "branch": {
                    "type": "string",
                    "description": "Branch name (default: current branch)"
                }
            },
            "required": ["path"]
        },
        handler=git_push
    ))
    
    server.register_tool(MCPTool(
        name="git_clone",
        description="Clone a repository",
        input_schema={
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "Repository URL"
                },
                "destination": {
                    "type": "string",
                    "description": "Destination directory"
                }
            },
            "required": ["url", "destination"]
        },
        handler=git_clone
    ))


def _run_git_command(path: str, args: List[str]) -> str:
    """Run a git command"""
    repo_path = Path(path)
    if not (repo_path / ".git").exists():
        raise ValueError(f"Not a git repository: {path}")
    
    try:
        result = subprocess.run(
            ["git"] + args,
            cwd=repo_path,
            capture_output=True,
            text=True,
            check=True
        )
        return result.stdout
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Git command failed: {e.stderr}")


def git_status(path: str) -> Dict[str, Any]:
    """Get git status"""
    output = _run_git_command(path, ["status", "--porcelain", "-b"])
    
    staged = []
    unstaged = []
    untracked = []
    branch = ""
    
    for line in output.split("\n"):
        if line.startswith("##"):
            branch = line[3:].strip()
        elif len(line) >= 2:
            index = line[0]
            worktree = line[1]
            filename = line[3:].strip()
            
            if index != " " and index != "?":
                staged.append(filename)
            if worktree != " " and worktree != "?":
                unstaged.append(filename)
            if index == "?":
                untracked.append(filename)
    
    return {
        "branch": branch,
        "staged": staged,
        "unstaged": unstaged,
        "untracked": untracked
    }


def git_log(path: str, limit: int = 10) -> List[Dict[str, Any]]:
    """Get commit log"""
    format_str = "%H|%an|%ae|%ad|%s"
    output = _run_git_command(
        path,
        ["log", f"--pretty=format:{format_str}", f"-n{limit}"]
    )
    
    commits = []
    for line in output.strip().split("\n"):
        if "|" in line:
            parts = line.split("|", 4)
            if len(parts) == 5:
                commits.append({
                    "hash": parts[0],
                    "author": parts[1],
                    "email": parts[2],
                    "date": parts[3],
                    "message": parts[4]
                })
    
    return commits


def git_branch(path: str) -> List[Dict[str, Any]]:
    """List branches"""
    output = _run_git_command(path, ["branch", "-a", "--format=%(refname:short)|%(current)"])
    
    branches = []
    for line in output.strip().split("\n"):
        if "|" in line:
            name, current = line.split("|", 1)
            branches.append({
                "name": name,
                "current": current == "*"
            })
    
    return branches


def git_diff(path: str, commit1: Optional[str] = None, commit2: Optional[str] = None) -> str:
    """Show diff"""
    args = ["diff"]
    
    if commit1 and commit2:
        args.extend([commit1, commit2])
    elif commit1:
        args.append(commit1)
    
    return _run_git_command(path, args)


def git_add(path: str, files: List[str]) -> Dict[str, Any]:
    """Stage files"""
    for file in files:
        _run_git_command(path, ["add", file])
    
    return {
        "staged": files,
        "success": True
    }


def git_commit(path: str, message: str) -> Dict[str, Any]:
    """Commit changes"""
    output = _run_git_command(path, ["commit", "-m", message])
    
    # Extract commit hash from output
    commit_hash = ""
    if "[" in output and "]" in output:
        parts = output.split("[")[1].split("]")[0].split()
        if len(parts) >= 2:
            commit_hash = parts[1]
    
    return {
        "commit_hash": commit_hash,
        "message": message,
        "success": True
    }


def git_push(path: str, remote: str = "origin", branch: Optional[str] = None) -> Dict[str, Any]:
    """Push to remote"""
    args = ["push", remote]
    if branch:
        args.append(branch)
    
    output = _run_git_command(path, args)
    
    return {
        "remote": remote,
        "branch": branch,
        "output": output,
        "success": True
    }


def git_clone(url: str, destination: str) -> Dict[str, Any]:
    """Clone a repository"""
    dest_path = Path(destination)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        result = subprocess.run(
            ["git", "clone", url, str(dest_path)],
            capture_output=True,
            text=True,
            check=True
        )
        
        return {
            "url": url,
            "destination": str(dest_path),
            "success": True
        }
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Git clone failed: {e.stderr}")
