"""
MCP (Model Context Protocol) Tools Integration for MUMMY

This module provides integration with MCP tools, enabling:
- Tool discovery and registration
- Tool execution with proper context
- Tool result handling
- Tool chaining and composition
"""

from __future__ import annotations

import asyncio
import json
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union, TYPE_CHECKING

if TYPE_CHECKING:
    from .plugin_manager import BasePlugin


class ToolCategory(str, Enum):
    """Categories for MCP tools"""
    FILE_SYSTEM = "file_system"
    CODE_ANALYSIS = "code_analysis"
    DATABASE = "database"
    API = "api"
    TESTING = "testing"
    DEPLOYMENT = "deployment"
    MONITORING = "monitoring"
    SECURITY = "security"
    DOCUMENTATION = "documentation"
    COMMUNICATION = "communication"
    CUSTOM = "custom"


class ToolPermission(str, Enum):
    """Permission levels for tools"""
    READ = "read"           # Read-only operations
    WRITE = "write"         # Write operations
    EXECUTE = "execute"     # Execute commands
    ADMIN = "admin"         # Administrative operations
    NETWORK = "network"     # Network operations


@dataclass
class ToolParameter:
    """Definition of a tool parameter"""
    name: str
    type: str  # JSON Schema type
    description: str = ""
    required: bool = True
    default: Any = None
    enum: Optional[List[str]] = None
    min_value: Optional[Union[int, float]] = None
    max_value: Optional[Union[int, float]] = None
    pattern: Optional[str] = None  # Regex pattern for strings
    
    def to_json_schema(self) -> Dict[str, Any]:
        """Convert to JSON Schema"""
        schema: Dict[str, Any] = {
            'type': self.type,
            'description': self.description,
        }
        if self.enum:
            schema['enum'] = self.enum
        if self.min_value is not None:
            schema['minimum'] = self.min_value
        if self.max_value is not None:
            schema['maximum'] = self.max_value
        if self.pattern:
            schema['pattern'] = self.pattern
        return schema


@dataclass
class MCPToolResult:
    """Result from a tool execution"""
    success: bool
    data: Any = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    execution_time_ms: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            'success': self.success,
            'data': self.data,
            'error': self.error,
            'metadata': self.metadata,
            'execution_time_ms': self.execution_time_ms,
        }
    
    @classmethod
    def ok(cls, data: Any, metadata: Optional[Dict] = None) -> 'MCPToolResult':
        """Create a successful result"""
        return cls(
            success=True,
            data=data,
            metadata=metadata or {},
        )
    
    @classmethod
    def fail(cls, error: str, metadata: Optional[Dict] = None) -> 'MCPToolResult':
        """Create a failed result"""
        return cls(
            success=False,
            error=error,
            metadata=metadata or {},
        )


@dataclass
class ToolExecutionContext:
    """Context passed to tool execution"""
    workflow_id: str
    project_root: Path
    phase: str
    agent_name: str
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    permissions: List[ToolPermission] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def has_permission(self, permission: ToolPermission) -> bool:
        """Check if context has the given permission"""
        return permission in self.permissions or ToolPermission.ADMIN in self.permissions


class MCPTool(ABC):
    """
    Abstract base class for MCP tools.
    
    All tools must inherit from this class and implement the execute method.
    """
    
    # Tool metadata (override in subclass)
    NAME: str = "base_tool"
    DESCRIPTION: str = "Base tool class"
    CATEGORY: ToolCategory = ToolCategory.CUSTOM
    PERMISSIONS: List[ToolPermission] = []
    PARAMETERS: List[ToolParameter] = []
    RETURNS: str = "any"
    EXAMPLES: List[Dict[str, Any]] = []
    TIMEOUT_SECONDS: int = 30
    
    def __init__(self):
        self._last_execution_time: Optional[float] = None
        self._execution_count: int = 0
        self._error_count: int = 0
    
    @property
    def name(self) -> str:
        return self.NAME
    
    @property
    def definition(self) -> Dict[str, Any]:
        """Get the tool definition for MCP protocol"""
        properties = {}
        required = []
        
        for param in self.PARAMETERS:
            properties[param.name] = param.to_json_schema()
            if param.required:
                required.append(param.name)
        
        return {
            'name': self.NAME,
            'description': self.DESCRIPTION,
            'inputSchema': {
                'type': 'object',
                'properties': properties,
                'required': required,
            },
            'category': self.CATEGORY.value,
            'permissions': [p.value for p in self.PERMISSIONS],
        }
    
    @abstractmethod
    async def execute(
        self,
        context: ToolExecutionContext,
        **params
    ) -> MCPToolResult:
        """
        Execute the tool with given parameters.
        
        Args:
            context: Execution context
            **params: Tool parameters
            
        Returns:
            Tool execution result
        """
        pass
    
    def validate_params(self, params: Dict[str, Any]) -> Optional[str]:
        """
        Validate tool parameters.
        
        Returns:
            Error message if validation fails, None otherwise
        """
        for param in self.PARAMETERS:
            if param.required and param.name not in params:
                return f"Missing required parameter: {param.name}"
            
            value = params.get(param.name)
            if value is not None:
                # Type validation
                if param.type == 'string' and not isinstance(value, str):
                    return f"Parameter {param.name} must be a string"
                elif param.type == 'number' and not isinstance(value, (int, float)):
                    return f"Parameter {param.name} must be a number"
                elif param.type == 'integer' and not isinstance(value, int):
                    return f"Parameter {param.name} must be an integer"
                elif param.type == 'boolean' and not isinstance(value, bool):
                    return f"Parameter {param.name} must be a boolean"
                elif param.type == 'array' and not isinstance(value, list):
                    return f"Parameter {param.name} must be an array"
                elif param.type == 'object' and not isinstance(value, dict):
                    return f"Parameter {param.name} must be an object"
                
                # Enum validation
                if param.enum and value not in param.enum:
                    return f"Parameter {param.name} must be one of: {param.enum}"
                
                # Range validation
                if param.min_value is not None and isinstance(value, (int, float)):
                    if value < param.min_value:
                        return f"Parameter {param.name} must be >= {param.min_value}"
                if param.max_value is not None and isinstance(value, (int, float)):
                    if value > param.max_value:
                        return f"Parameter {param.name} must be <= {param.max_value}"
                
                # Pattern validation
                if param.pattern and isinstance(value, str):
                    import re
                    if not re.match(param.pattern, value):
                        return f"Parameter {param.name} does not match pattern: {param.pattern}"
        
        return None
    
    def check_permissions(self, context: ToolExecutionContext) -> bool:
        """Check if context has required permissions"""
        for permission in self.PERMISSIONS:
            if not context.has_permission(permission):
                return False
        return True
    
    def get_stats(self) -> Dict[str, Any]:
        """Get tool statistics"""
        return {
            'name': self.NAME,
            'execution_count': self._execution_count,
            'error_count': self._error_count,
            'last_execution_time': self._last_execution_time,
        }


class MCPToolRegistry:
    """
    Registry for MCP tools.
    
    Features:
    - Tool registration and discovery
    - Tool execution with validation
    - Tool categories and permissions
    - Execution statistics
    - Tool chaining support
    """
    
    def __init__(self):
        self._tools: Dict[str, MCPTool] = {}
        self._categories: Dict[ToolCategory, List[str]] = {
            cat: [] for cat in ToolCategory
        }
        self._execution_history: List[Dict[str, Any]] = []
        self._lock = threading.RLock()
        self._max_history = 1000
    
    def register_tool(self, tool: MCPTool) -> bool:
        """
        Register a tool.
        
        Args:
            tool: Tool instance to register
            
        Returns:
            True if registered successfully
        """
        with self._lock:
            if tool.NAME in self._tools:
                return False  # Already registered
            
            self._tools[tool.NAME] = tool
            self._categories[tool.CATEGORY].append(tool.NAME)
            return True
    
    def unregister_tool(self, name: str) -> bool:
        """
        Unregister a tool.
        
        Args:
            name: Tool name
            
        Returns:
            True if unregistered successfully
        """
        with self._lock:
            tool = self._tools.pop(name, None)
            if tool:
                self._categories[tool.CATEGORY].remove(name)
                return True
            return False
    
    def get_tool(self, name: str) -> Optional[MCPTool]:
        """Get a tool by name"""
        return self._tools.get(name)
    
    def list_tools(
        self,
        category: Optional[ToolCategory] = None,
        permission: Optional[ToolPermission] = None
    ) -> List[MCPTool]:
        """
        List tools, optionally filtered.
        
        Args:
            category: Optional category filter
            permission: Optional permission filter
            
        Returns:
            List of tools
        """
        tools = list(self._tools.values())
        
        if category:
            tools = [t for t in tools if t.CATEGORY == category]
        
        if permission:
            tools = [t for t in tools if permission in t.PERMISSIONS]
        
        return tools
    
    def get_tool_definitions(self) -> List[Dict[str, Any]]:
        """Get all tool definitions for MCP protocol"""
        return [tool.definition for tool in self._tools.values()]
    
    async def execute_tool(
        self,
        name: str,
        context: ToolExecutionContext,
        **params
    ) -> MCPToolResult:
        """
        Execute a tool with validation.
        
        Args:
            name: Tool name
            context: Execution context
            **params: Tool parameters
            
        Returns:
            Tool execution result
        """
        tool = self._tools.get(name)
        if not tool:
            return MCPToolResult.fail(f"Tool not found: {name}")
        
        # Validate parameters
        validation_error = tool.validate_params(params)
        if validation_error:
            return MCPToolResult.fail(validation_error)
        
        # Check permissions
        if not tool.check_permissions(context):
            return MCPToolResult.fail(
                f"Insufficient permissions for tool: {name}"
            )
        
        # Execute with timing
        start_time = time.perf_counter()
        try:
            result = await asyncio.wait_for(
                tool.execute(context, **params),
                timeout=tool.TIMEOUT_SECONDS
            )
            result.execution_time_ms = (time.perf_counter() - start_time) * 1000
            
            # Update stats
            tool._execution_count += 1
            tool._last_execution_time = time.time()
            
            # Record in history
            self._record_execution(name, context, params, result)
            
            return result
            
        except asyncio.TimeoutError:
            tool._error_count += 1
            return MCPToolResult.fail(
                f"Tool execution timed out after {tool.TIMEOUT_SECONDS}s"
            )
        except Exception as e:
            tool._error_count += 1
            return MCPToolResult.fail(f"Tool execution error: {str(e)}")
    
    def _record_execution(
        self,
        name: str,
        context: ToolExecutionContext,
        params: Dict[str, Any],
        result: MCPToolResult
    ) -> None:
        """Record execution in history"""
        with self._lock:
            self._execution_history.append({
                'timestamp': datetime.now().isoformat(),
                'tool': name,
                'workflow_id': context.workflow_id,
                'phase': context.phase,
                'agent': context.agent_name,
                'params': params,
                'success': result.success,
                'execution_time_ms': result.execution_time_ms,
            })
            
            # Trim history if needed
            if len(self._execution_history) > self._max_history:
                self._execution_history = self._execution_history[-self._max_history:]
    
    def get_execution_history(
        self,
        tool_name: Optional[str] = None,
        workflow_id: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Get execution history.
        
        Args:
            tool_name: Optional tool name filter
            workflow_id: Optional workflow ID filter
            limit: Maximum number of records
            
        Returns:
            List of execution records
        """
        history = self._execution_history
        
        if tool_name:
            history = [h for h in history if h['tool'] == tool_name]
        if workflow_id:
            history = [h for h in history if h['workflow_id'] == workflow_id]
        
        return history[-limit:]
    
    def get_stats(self) -> Dict[str, Any]:
        """Get registry statistics"""
        total_executions = sum(t._execution_count for t in self._tools.values())
        total_errors = sum(t._error_count for t in self._tools.values())
        
        return {
            'total_tools': len(self._tools),
            'tools_by_category': {
                cat.value: len(tools) for cat, tools in self._categories.items()
            },
            'total_executions': total_executions,
            'total_errors': total_errors,
            'error_rate': total_errors / total_executions if total_executions > 0 else 0,
        }


# ============================================================================
# Built-in Tools
# ============================================================================

class ReadFileTool(MCPTool):
    """Tool for reading files"""
    
    NAME = "read_file"
    DESCRIPTION = "Read contents of a file"
    CATEGORY = ToolCategory.FILE_SYSTEM
    PERMISSIONS = [ToolPermission.READ]
    PARAMETERS = [
        ToolParameter(
            name="path",
            type="string",
            description="Path to the file to read",
            required=True,
        ),
        ToolParameter(
            name="encoding",
            type="string",
            description="File encoding",
            required=False,
            default="utf-8",
        ),
    ]
    RETURNS = "string"
    
    async def execute(
        self,
        context: ToolExecutionContext,
        **params
    ) -> MCPToolResult:
        path = context.project_root / params['path']
        encoding = params.get('encoding', 'utf-8')
        
        if not path.exists():
            return MCPToolResult.fail(f"File not found: {path}")
        
        try:
            content = path.read_text(encoding=encoding)
            return MCPToolResult.ok(content, {'path': str(path)})
        except Exception as e:
            return MCPToolResult.fail(f"Failed to read file: {str(e)}")


class WriteFileTool(MCPTool):
    """Tool for writing files"""
    
    NAME = "write_file"
    DESCRIPTION = "Write content to a file"
    CATEGORY = ToolCategory.FILE_SYSTEM
    PERMISSIONS = [ToolPermission.WRITE]
    PARAMETERS = [
        ToolParameter(
            name="path",
            type="string",
            description="Path to the file to write",
            required=True,
        ),
        ToolParameter(
            name="content",
            type="string",
            description="Content to write",
            required=True,
        ),
        ToolParameter(
            name="encoding",
            type="string",
            description="File encoding",
            required=False,
            default="utf-8",
        ),
    ]
    RETURNS = "boolean"
    
    async def execute(
        self,
        context: ToolExecutionContext,
        **params
    ) -> MCPToolResult:
        path = context.project_root / params['path']
        content = params['content']
        encoding = params.get('encoding', 'utf-8')
        
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding=encoding)
            return MCPToolResult.ok(True, {'path': str(path)})
        except Exception as e:
            return MCPToolResult.fail(f"Failed to write file: {str(e)}")


class ExecuteCommandTool(MCPTool):
    """Tool for executing shell commands"""
    
    NAME = "execute_command"
    DESCRIPTION = "Execute a shell command"
    CATEGORY = ToolCategory.EXECUTE
    PERMISSIONS = [ToolPermission.EXECUTE]
    PARAMETERS = [
        ToolParameter(
            name="command",
            type="string",
            description="Command to execute",
            required=True,
        ),
        ToolParameter(
            name="timeout",
            type="integer",
            description="Timeout in seconds",
            required=False,
            default=60,
            min_value=1,
            max_value=3600,
        ),
    ]
    RETURNS = "object"
    TIMEOUT_SECONDS = 120
    
    async def execute(
        self,
        context: ToolExecutionContext,
        **params
    ) -> MCPToolResult:
        import subprocess
        
        command = params['command']
        timeout = params.get('timeout', 60)
        
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=str(context.project_root),
            )
            
            return MCPToolResult.ok({
                'returncode': result.returncode,
                'stdout': result.stdout,
                'stderr': result.stderr,
            })
        except subprocess.TimeoutExpired:
            return MCPToolResult.fail(f"Command timed out after {timeout}s")
        except Exception as e:
            return MCPToolResult.fail(f"Command execution failed: {str(e)}")


class SearchCodeTool(MCPTool):
    """Tool for searching code patterns"""
    
    NAME = "search_code"
    DESCRIPTION = "Search for patterns in code files"
    CATEGORY = ToolCategory.CODE_ANALYSIS
    PERMISSIONS = [ToolPermission.READ]
    PARAMETERS = [
        ToolParameter(
            name="pattern",
            type="string",
            description="Regex pattern to search for",
            required=True,
        ),
        ToolParameter(
            name="path",
            type="string",
            description="Directory to search in",
            required=False,
            default=".",
        ),
        ToolParameter(
            name="file_pattern",
            type="string",
            description="Glob pattern for files",
            required=False,
            default="*",
        ),
    ]
    RETURNS = "array"
    
    async def execute(
        self,
        context: ToolExecutionContext,
        **params
    ) -> MCPToolResult:
        import re
        import glob
        
        pattern = params['pattern']
        search_path = context.project_root / params.get('path', '.')
        file_pattern = params.get('file_pattern', '*')
        
        results = []
        try:
            regex = re.compile(pattern)
            
            for file_path in search_path.rglob(file_pattern):
                if file_path.is_file():
                    try:
                        content = file_path.read_text(encoding='utf-8', errors='ignore')
                        for match in regex.finditer(content):
                            results.append({
                                'file': str(file_path.relative_to(context.project_root)),
                                'line': content[:match.start()].count('\n') + 1,
                                'match': match.group(),
                                'context': content[max(0, match.start() - 50):match.end() + 50],
                            })
                    except Exception:
                        continue
            
            return MCPToolResult.ok(results)
        except re.error as e:
            return MCPToolResult.fail(f"Invalid regex pattern: {str(e)}")
        except Exception as e:
            return MCPToolResult.fail(f"Search failed: {str(e)}")


# Singleton instance
_tool_registry: Optional[MCPToolRegistry] = None


def get_tool_registry() -> MCPToolRegistry:
    """Get the singleton tool registry instance"""
    global _tool_registry
    if _tool_registry is None:
        _tool_registry = MCPToolRegistry()
        # Register built-in tools
        _tool_registry.register_tool(ReadFileTool())
        _tool_registry.register_tool(WriteFileTool())
        _tool_registry.register_tool(ExecuteCommandTool())
        _tool_registry.register_tool(SearchCodeTool())
    return _tool_registry
