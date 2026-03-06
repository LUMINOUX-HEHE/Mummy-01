"""
Code Analysis Tools for MCP

Provides code analysis operations as MCP tools.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


def register_tools(server) -> None:
    """Register code analysis tools with an MCP server"""
    from ..server import MCPTool
    
    server.register_tool(MCPTool(
        name="code_analyze",
        description="Analyze code for structure and issues",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file to analyze"
                },
                "language": {
                    "type": "string",
                    "description": "Programming language (python, javascript, typescript, etc.)"
                }
            },
            "required": ["path", "language"]
        },
        handler=analyze_code
    ))
    
    server.register_tool(MCPTool(
        name="code_find_functions",
        description="Find all functions in a file",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file"
                },
                "language": {
                    "type": "string",
                    "description": "Programming language"
                }
            },
            "required": ["path", "language"]
        },
        handler=find_functions
    ))
    
    server.register_tool(MCPTool(
        name="code_find_classes",
        description="Find all classes in a file",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file"
                },
                "language": {
                    "type": "string",
                    "description": "Programming language"
                }
            },
            "required": ["path", "language"]
        },
        handler=find_classes
    ))
    
    server.register_tool(MCPTool(
        name="code_get_imports",
        description="Get all imports in a file",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file"
                },
                "language": {
                    "type": "string",
                    "description": "Programming language"
                }
            },
            "required": ["path", "language"]
        },
        handler=get_imports
    ))
    
    server.register_tool(MCPTool(
        name="code_check_syntax",
        description="Check if code has valid syntax",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file"
                },
                "language": {
                    "type": "string",
                    "description": "Programming language"
                }
            },
            "required": ["path", "language"]
        },
        handler=check_syntax
    ))
    
    server.register_tool(MCPTool(
        name="code_count_lines",
        description="Count lines of code",
        input_schema={
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file or directory"
                }
            },
            "required": ["path"]
        },
        handler=count_lines
    ))


def analyze_code(path: str, language: str) -> Dict[str, Any]:
    """Analyze code structure"""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    
    with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
        content = f.read()
    
    analysis = {
        "path": str(file_path),
        "language": language,
        "size": len(content),
        "lines": len(content.splitlines()),
        "functions": [],
        "classes": [],
        "imports": [],
        "syntax_valid": True,
        "issues": []
    }
    
    if language == "python":
        try:
            tree = ast.parse(content)
            
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    analysis["functions"].append({
                        "name": node.name,
                        "line": node.lineno,
                        "args": [arg.arg for arg in node.args.args]
                    })
                elif isinstance(node, ast.ClassDef):
                    analysis["classes"].append({
                        "name": node.name,
                        "line": node.lineno
                    })
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        analysis["imports"].append(alias.name)
                elif isinstance(node, ast.ImportFrom):
                    module = node.module or ""
                    for alias in node.names:
                        analysis["imports"].append(f"{module}.{alias.name}")
                        
        except SyntaxError as e:
            analysis["syntax_valid"] = False
            analysis["issues"].append({
                "type": "syntax_error",
                "message": str(e),
                "line": e.lineno
            })
    
    elif language in ["javascript", "typescript"]:
        # Basic regex-based analysis for JS/TS
        # In production, use a proper parser like esprima or typescript compiler API
        
        # Find functions
        func_pattern = r'(function|const|let|var)\s+(\w+)\s*[=\(]'
        for match in re.finditer(func_pattern, content):
            analysis["functions"].append({
                "name": match.group(2),
                "line": content[:match.start()].count('\n') + 1
            })
        
        # Find classes
        class_pattern = r'class\s+(\w+)'
        for match in re.finditer(class_pattern, content):
            analysis["classes"].append({
                "name": match.group(1),
                "line": content[:match.start()].count('\n') + 1
            })
        
        # Find imports
        import_pattern = r'import\s+.*?\s+from\s+[\'"](.+?)[\'"]'
        for match in re.finditer(import_pattern, content):
            analysis["imports"].append(match.group(1))
    
    return analysis


def find_functions(path: str, language: str) -> List[Dict[str, Any]]:
    """Find all functions in a file"""
    analysis = analyze_code(path, language)
    return analysis.get("functions", [])


def find_classes(path: str, language: str) -> List[Dict[str, Any]]:
    """Find all classes in a file"""
    analysis = analyze_code(path, language)
    return analysis.get("classes", [])


def get_imports(path: str, language: str) -> List[str]:
    """Get all imports in a file"""
    analysis = analyze_code(path, language)
    return analysis.get("imports", [])


def check_syntax(path: str, language: str) -> Dict[str, Any]:
    """Check code syntax"""
    file_path = Path(path)
    
    with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
        content = f.read()
    
    result = {
        "path": str(file_path),
        "language": language,
        "valid": True,
        "errors": []
    }
    
    if language == "python":
        try:
            ast.parse(content)
        except SyntaxError as e:
            result["valid"] = False
            result["errors"].append({
                "message": str(e),
                "line": e.lineno,
                "column": e.offset
            })
    elif language in ["javascript", "typescript"]:
        # Use a simple heuristic - more robust checking would use a proper parser
        # Check for basic syntax issues
        
        # Count braces
        open_braces = content.count('{')
        close_braces = content.count('}')
        if open_braces != close_braces:
            result["valid"] = False
            result["errors"].append({
                "message": f"Mismatched braces: {open_braces} open, {close_braces} close",
                "line": 0,
                "column": 0
            })
        
        # Count parentheses
        open_parens = content.count('(')
        close_parens = content.count(')')
        if open_parens != close_parens:
            result["valid"] = False
            result["errors"].append({
                "message": f"Mismatched parentheses: {open_parens} open, {close_parens} close",
                "line": 0,
                "column": 0
            })
    
    return result


def count_lines(path: str) -> Dict[str, Any]:
    """Count lines of code"""
    target_path = Path(path)
    
    if target_path.is_file():
        with open(target_path, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
        
        lines = content.splitlines()
        return {
            "path": str(target_path),
            "type": "file",
            "total_lines": len(lines),
            "code_lines": len([l for l in lines if l.strip() and not l.strip().startswith('#')]),
            "blank_lines": len([l for l in lines if not l.strip()]),
            "comment_lines": len([l for l in lines if l.strip().startswith('#')])
        }
    
    elif target_path.is_dir():
        total_lines = 0
        total_files = 0
        
        for file_path in target_path.rglob('*'):
            if file_path.is_file() and file_path.suffix in ['.py', '.js', '.ts', '.jsx', '.tsx', '.java', '.cpp', '.c', '.h']:
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                        total_lines += len(f.readlines())
                    total_files += 1
                except:
                    pass
        
        return {
            "path": str(target_path),
            "type": "directory",
            "total_files": total_files,
            "total_lines": total_lines
        }
    
    else:
        raise FileNotFoundError(f"Path not found: {path}")
