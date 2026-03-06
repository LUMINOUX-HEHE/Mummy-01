"""
Testing Tools for MCP

Provides test execution and analysis as MCP tools.
"""

from __future__ import annotations

import subprocess
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


def register_tools(server) -> None:
    """Register testing tools with an MCP server"""
    from ..server import MCPTool
    
    server.register_tool(MCPTool(
        name="test_run",
        description="Run tests in a project",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the project"
                },
                "runner": {
                    "type": "string",
                    "description": "Test runner (pytest, jest, mocha, etc.)",
                    "default": "pytest"
                },
                "pattern": {
                    "type": "string",
                    "description": "Test pattern to match",
                    "default": ""
                }
            },
            "required": ["path"]
        },
        handler=run_tests
    ))
    
    server.register_tool(MCPTool(
        name="test_discover",
        description="Discover tests in a project",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the project"
                },
                "runner": {
                    "type": "string",
                    "description": "Test runner",
                    "default": "pytest"
                }
            },
            "required": ["path"]
        },
        handler=discover_tests
    ))
    
    server.register_tool(MCPTool(
        name="test_coverage",
        description="Run tests with coverage analysis",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the project"
                },
                "runner": {
                    "type": "string",
                    "description": "Test runner",
                    "default": "pytest"
                }
            },
            "required": ["path"]
        },
        handler=get_coverage
    ))


def run_tests(
    path: str,
    runner: str = "pytest",
    pattern: str = ""
) -> Dict[str, Any]:
    """Run tests in a project"""
    project_path = Path(path)
    if not project_path.exists():
        raise FileNotFoundError(f"Project path not found: {path}")
    
    results = {
        "path": str(project_path),
        "runner": runner,
        "success": False,
        "passed": 0,
        "failed": 0,
        "skipped": 0
    }
    
    try:
        if runner == "pytest":
            cmd = ["pytest", "-v"]
            if pattern:
                cmd.extend(["-k", pattern])
            
            result = subprocess.run(
                cmd,
                cwd=project_path,
                capture_output=True,
                text=True
            )
            
            results["raw_output"] = result.stdout
            results["success"] = result.returncode == 0
            
            # Parse output for counts
            for line in result.stdout.split('\n'):
                if ' passed' in line:
                    parts = line.split()
                    for i, part in enumerate(parts):
                        if part.isdigit():
                            if i + 1 < len(parts):
                                if parts[i + 1] == 'passed':
                                    results["passed"] = int(part)
                                elif parts[i + 1] == 'failed':
                                    results["failed"] = int(part)
                                elif parts[i + 1] == 'skipped':
                                    results["skipped"] = int(part)
        
        elif runner == "jest":
            cmd = ["npx", "jest", "--passWithNoTests"]
            if pattern:
                cmd.extend(["--testNamePattern", pattern])
            
            result = subprocess.run(
                cmd,
                cwd=project_path,
                capture_output=True,
                text=True
            )
            
            results["raw_output"] = result.stdout
            results["success"] = result.returncode == 0
        
        # Save results to file
        results_file = project_path / ".mummy_test_results.json"
        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2)
            
    except Exception as e:
        results["error"] = str(e)
    
    return results


def discover_tests(path: str, runner: str = "pytest") -> List[Dict[str, Any]]:
    """Discover tests in a project"""
    project_path = Path(path)
    tests = []
    
    try:
        if runner == "pytest":
            result = subprocess.run(
                ["pytest", "--collect-only", "-q"],
                cwd=project_path,
                capture_output=True,
                text=True
            )
            
            for line in result.stdout.split('\n'):
                if '::' in line:
                    parts = line.split('::')
                    if len(parts) >= 2:
                        tests.append({
                            "name": parts[-1].strip(),
                            "module": parts[0].strip()
                        })
        
        elif runner in ["jest", "mocha"]:
            test_patterns = ['**/*.test.js', '**/*.test.ts', '**/*.spec.js', '**/*.spec.ts']
            for pattern in test_patterns:
                for test_file in project_path.glob(pattern):
                    tests.append({
                        "name": test_file.name,
                        "path": str(test_file.relative_to(project_path))
                    })
    
    except Exception as e:
        logger.error(f"Error discovering tests: {e}")
    
    return tests


def get_coverage(path: str, runner: str = "pytest") -> Dict[str, Any]:
    """Run tests with coverage analysis"""
    project_path = Path(path)
    
    results = {
        "path": str(project_path),
        "runner": runner,
        "coverage": {}
    }
    
    try:
        if runner == "pytest":
            subprocess.run(
                ["pytest", "--cov=.", "--cov-report=term"],
                cwd=project_path,
                capture_output=True,
                text=True
            )
    except Exception as e:
        results["error"] = str(e)
    
    return results
