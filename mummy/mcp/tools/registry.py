"""
Tool Registry and Executor for MCP

Manages tool registration and execution with validation.
"""

from __future__ import annotations

import json
import asyncio
from dataclasses import dataclass
from typing import Dict, List, Optional, Any, Callable, get_type_hints
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


@dataclass
class ToolDefinition:
    """Definition of an MCP tool"""
    name: str
    description: str
    parameters: Dict[str, Any]
    required: List[str]
    handler: Callable
    returns: Optional[str] = None


class ToolRegistry:
    """Registry for MCP tools"""
    
    def __init__(self):
        self._tools: Dict[str, ToolDefinition] = {}
        
    def register(
        self,
        name: str,
        description: str,
        handler: Callable,
        parameters: Optional[Dict[str, Any]] = None,
        required: Optional[List[str]] = None,
        returns: Optional[str] = None
    ) -> None:
        """Register a tool"""
        # Auto-generate schema from type hints if not provided
        if parameters is None:
            parameters = self._infer_parameters(handler)
        
        if required is None:
            required = list(parameters.keys())
        
        self._tools[name] = ToolDefinition(
            name=name,
            description=description,
            parameters=parameters,
            required=required,
            handler=handler,
            returns=returns
        )
        
        logger.info(f"Registered tool: {name}")
        
    def _infer_parameters(self, handler: Callable) -> Dict[str, Any]:
        """Infer parameters from function type hints"""
        import inspect
        
        hints = get_type_hints(handler)
        sig = inspect.signature(handler)
        
        parameters = {}
        for name, param in sig.parameters.items():
            if name == 'self':
                continue
                
            param_type = hints.get(name, str)
            param_schema = self._type_to_schema(param_type)
            
            if param.default is not inspect.Parameter.empty:
                param_schema["default"] = param.default
            else:
                param_schema.setdefault("required", True)
            
            parameters[name] = param_schema
        
        return parameters
    
    def _type_to_schema(self, t: type) -> Dict[str, Any]:
        """Convert Python type to JSON schema"""
        type_map = {
            str: {"type": "string"},
            int: {"type": "integer"},
            float: {"type": "number"},
            bool: {"type": "boolean"},
            list: {"type": "array"},
            dict: {"type": "object"},
            Path: {"type": "string", "format": "path"},
        }
        
        # Handle Optional types
        origin = getattr(t, "__origin__", None)
        if origin is not None:
            if origin is list or origin is List:
                args = getattr(t, "__args__", [str])
                item_type = args[0] if args else str
                return {
                    "type": "array",
                    "items": self._type_to_schema(item_type)
                }
            elif origin is dict or origin is Dict:
                return {"type": "object"}
            elif origin is Optional:
                args = getattr(t, "__args__", [str])
                schema = self._type_to_schema(args[0])
                schema["nullable"] = True
                return schema
        
        return type_map.get(t, {"type": "string"})
    
    def get(self, name: str) -> Optional[ToolDefinition]:
        """Get a tool definition"""
        return self._tools.get(name)
    
    def list_tools(self) -> List[Dict[str, Any]]:
        """List all registered tools as MCP schema"""
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "inputSchema": {
                    "type": "object",
                    "properties": tool.parameters,
                    "required": tool.required
                }
            }
            for tool in self._tools.values()
        ]
    
    def unregister(self, name: str) -> None:
        """Unregister a tool"""
        if name in self._tools:
            del self._tools[name]
            logger.info(f"Unregistered tool: {name}")


class ToolExecutor:
    """Executes MCP tools with validation"""
    
    def __init__(self, registry: ToolRegistry):
        self.registry = registry
        
    async def execute(self, name: str, arguments: Dict[str, Any]) -> Any:
        """Execute a tool with validation"""
        tool = self.registry.get(name)
        if not tool:
            raise ValueError(f"Tool not found: {name}")
        
        # Validate required parameters
        for required_param in tool.required:
            if required_param not in arguments:
                raise ValueError(f"Missing required parameter: {required_param}")
        
        # Execute
        try:
            if asyncio.iscoroutinefunction(tool.handler):
                result = await tool.handler(**arguments)
            else:
                result = tool.handler(**arguments)
            
            logger.info(f"Executed tool {name} successfully")
            return result
            
        except Exception as e:
            logger.exception(f"Tool execution failed: {name}")
            raise RuntimeError(f"Tool execution failed: {str(e)}")
    
    def validate(self, name: str, arguments: Dict[str, Any]) -> List[str]:
        """Validate tool arguments without executing"""
        tool = self.registry.get(name)
        if not tool:
            return [f"Tool not found: {name}"]
        
        errors = []
        
        # Check required parameters
        for required_param in tool.required:
            if required_param not in arguments:
                errors.append(f"Missing required parameter: {required_param}")
        
        # Check parameter types
        for param_name, param_value in arguments.items():
            if param_name in tool.parameters:
                param_schema = tool.parameters[param_name]
                if not self._validate_type(param_value, param_schema.get("type")):
                    errors.append(
                        f"Invalid type for parameter {param_name}: "
                        f"expected {param_schema.get('type')}, got {type(param_value).__name__}"
                    )
        
        return errors
    
    def _validate_type(self, value: Any, expected_type: Optional[str]) -> bool:
        """Validate a value against an expected type"""
        if expected_type is None:
            return True
        
        type_checks = {
            "string": lambda v: isinstance(v, str),
            "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
            "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
            "boolean": lambda v: isinstance(v, bool),
            "array": lambda v: isinstance(v, list),
            "object": lambda v: isinstance(v, dict),
        }
        
        check = type_checks.get(expected_type)
        if check:
            return check(value)
        
        return True


# Global registry instance
_global_registry: Optional[ToolRegistry] = None
_global_executor: Optional[ToolExecutor] = None


def get_tool_registry() -> ToolRegistry:
    """Get the global tool registry"""
    global _global_registry
    if _global_registry is None:
        _global_registry = ToolRegistry()
    return _global_registry


def get_tool_executor() -> ToolExecutor:
    """Get the global tool executor"""
    global _global_executor
    if _global_executor is None:
        _global_executor = ToolExecutor(get_tool_registry())
    return _global_executor
