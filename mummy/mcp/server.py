"""
MCP Server Implementation for MUMMY

Exposes MUMMY capabilities as MCP-compliant tools and resources.
Supports both stdio and HTTP transports.
"""

from __future__ import annotations

import json
import asyncio
import subprocess
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Callable, AsyncGenerator
from enum import Enum
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class MCPErrorCode(Enum):
    """MCP protocol error codes"""
    PARSE_ERROR = -32700
    INVALID_REQUEST = -32600
    METHOD_NOT_FOUND = -32601
    INVALID_PARAMS = -32602
    INTERNAL_ERROR = -32603
    SERVER_ERROR = -32000
    TOOL_NOT_FOUND = -32001
    RESOURCE_NOT_FOUND = -32002


@dataclass
class MCPError(Exception):
    """MCP protocol error"""
    code: int
    message: str
    data: Optional[Dict] = None
    
    def to_dict(self) -> Dict:
        error = {"code": self.code, "message": self.message}
        if self.data:
            error["data"] = self.data
        return error


@dataclass
class MCPTool:
    """MCP Tool definition"""
    name: str
    description: str
    input_schema: Dict[str, Any]
    handler: Callable[..., Any]
    
    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema
        }


@dataclass
class MCPResource:
    """MCP Resource definition"""
    uri: str
    name: str
    description: str
    mime_type: str
    handler: Callable[..., str]
    
    def to_dict(self) -> Dict:
        return {
            "uri": self.uri,
            "name": self.name,
            "description": self.description,
            "mimeType": self.mime_type
        }


@dataclass
class MCPRequest:
    """MCP Request"""
    jsonrpc: str
    id: Optional[str]
    method: str
    params: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def from_dict(cls, data: Dict) -> MCPRequest:
        return cls(
            jsonrpc=data.get("jsonrpc", "2.0"),
            id=data.get("id"),
            method=data.get("method", ""),
            params=data.get("params", {})
        )


@dataclass
class MCPResponse:
    """MCP Response"""
    jsonrpc: str
    id: Optional[str]
    result: Optional[Dict] = None
    error: Optional[Dict] = None
    
    def to_dict(self) -> Dict:
        response = {"jsonrpc": self.jsonrpc, "id": self.id}
        if self.error:
            response["error"] = self.error
        else:
            response["result"] = self.result or {}
        return response
    
    @classmethod
    def success(cls, id: Optional[str], result: Dict) -> MCPResponse:
        return cls(jsonrpc="2.0", id=id, result=result)
    
    @classmethod
    def error(cls, id: Optional[str], code: int, message: str, data: Optional[Dict] = None) -> MCPResponse:
        return cls(jsonrpc="2.0", id=id, error={"code": code, "message": message, "data": data})


class MCPServer:
    """
    MCP Server implementation for MUMMY
    
    Exposes MUMMY capabilities as standardized MCP tools and resources.
    Supports stdio and HTTP transports.
    """
    
    def __init__(self, name: str = "mummy-mcp-server", version: str = "1.0.0"):
        self.name = name
        self.version = version
        self.tools: Dict[str, MCPTool] = {}
        self.resources: Dict[str, MCPResource] = {}
        self._initialized = False
        self._capabilities = {
            "tools": {"listChanged": True},
            "resources": {"subscribe": True, "listChanged": True}
        }
        
    def register_tool(self, tool: MCPTool) -> None:
        """Register an MCP tool"""
        self.tools[tool.name] = tool
        logger.info(f"Registered MCP tool: {tool.name}")
        
    def register_resource(self, resource: MCPResource) -> None:
        """Register an MCP resource"""
        self.resources[resource.uri] = resource
        logger.info(f"Registered MCP resource: {resource.uri}")
        
    def unregister_tool(self, name: str) -> None:
        """Unregister an MCP tool"""
        if name in self.tools:
            del self.tools[name]
            logger.info(f"Unregistered MCP tool: {name}")
            
    def unregister_resource(self, uri: str) -> None:
        """Unregister an MCP resource"""
        if uri in self.resources:
            del self.resources[uri]
            logger.info(f"Unregistered MCP resource: {uri}")
    
    async def handle_request(self, request: MCPRequest) -> MCPResponse:
        """Handle an MCP request"""
        try:
            if request.method == "initialize":
                return await self._handle_initialize(request)
            elif request.method == "initialized":
                return await self._handle_initialized(request)
            elif request.method == "tools/list":
                return await self._handle_tools_list(request)
            elif request.method == "tools/call":
                return await self._handle_tools_call(request)
            elif request.method == "resources/list":
                return await self._handle_resources_list(request)
            elif request.method == "resources/read":
                return await self._handle_resources_read(request)
            elif request.method == "ping":
                return MCPResponse.success(request.id, {})
            else:
                return MCPResponse.error(
                    request.id,
                    MCPErrorCode.METHOD_NOT_FOUND.value,
                    f"Method not found: {request.method}"
                )
        except MCPError as e:
            return MCPResponse.error(request.id, e.code, e.message, e.data)
        except Exception as e:
            logger.exception("Error handling MCP request")
            return MCPResponse.error(
                request.id,
                MCPErrorCode.INTERNAL_ERROR.value,
                str(e)
            )
    
    async def _handle_initialize(self, request: MCPRequest) -> MCPResponse:
        """Handle initialize request"""
        protocol_version = request.params.get("protocolVersion", "2024-11-05")
        
        result = {
            "protocolVersion": protocol_version,
            "capabilities": self._capabilities,
            "serverInfo": {
                "name": self.name,
                "version": self.version
            }
        }
        
        return MCPResponse.success(request.id, result)
    
    async def _handle_initialized(self, request: MCPRequest) -> MCPResponse:
        """Handle initialized notification"""
        self._initialized = True
        logger.info("MCP client initialized")
        return MCPResponse.success(request.id, {})
    
    async def _handle_tools_list(self, request: MCPRequest) -> MCPResponse:
        """Handle tools/list request"""
        tools_list = [tool.to_dict() for tool in self.tools.values()]
        return MCPResponse.success(request.id, {"tools": tools_list})
    
    async def _handle_tools_call(self, request: MCPRequest) -> MCPResponse:
        """Handle tools/call request"""
        name = request.params.get("name")
        arguments = request.params.get("arguments", {})
        
        if not name:
            raise MCPError(
                MCPErrorCode.INVALID_PARAMS.value,
                "Missing tool name"
            )
        
        tool = self.tools.get(name)
        if not tool:
            raise MCPError(
                MCPErrorCode.TOOL_NOT_FOUND.value,
                f"Tool not found: {name}"
            )
        
        try:
            if asyncio.iscoroutinefunction(tool.handler):
                result = await tool.handler(**arguments)
            else:
                result = tool.handler(**arguments)
            
            # Convert result to MCP content format
            if isinstance(result, dict):
                content = [{"type": "text", "text": json.dumps(result, indent=2)}]
            elif isinstance(result, str):
                content = [{"type": "text", "text": result}]
            else:
                content = [{"type": "text", "text": str(result)}]
            
            return MCPResponse.success(request.id, {"content": content})
            
        except Exception as e:
            logger.exception(f"Error executing tool {name}")
            raise MCPError(
                MCPErrorCode.SERVER_ERROR.value,
                f"Tool execution failed: {str(e)}"
            )
    
    async def _handle_resources_list(self, request: MCPRequest) -> MCPResponse:
        """Handle resources/list request"""
        resources_list = [resource.to_dict() for resource in self.resources.values()]
        return MCPResponse.success(request.id, {"resources": resources_list})
    
    async def _handle_resources_read(self, request: MCPRequest) -> MCPResponse:
        """Handle resources/read request"""
        uri = request.params.get("uri")
        
        if not uri:
            raise MCPError(
                MCPErrorCode.INVALID_PARAMS.value,
                "Missing resource URI"
            )
        
        resource = self.resources.get(uri)
        if not resource:
            raise MCPError(
                MCPErrorCode.RESOURCE_NOT_FOUND.value,
                f"Resource not found: {uri}"
            )
        
        try:
            content = resource.handler()
            return MCPResponse.success(request.id, {
                "contents": [{
                    "uri": uri,
                    "mimeType": resource.mime_type,
                    "text": content
                }]
            })
        except Exception as e:
            logger.exception(f"Error reading resource {uri}")
            raise MCPError(
                MCPErrorCode.SERVER_ERROR.value,
                f"Resource read failed: {str(e)}"
            )
    
    async def run_stdio(self) -> None:
        """Run server using stdio transport"""
        import sys
        
        logger.info("Starting MCP server on stdio")
        
        while True:
            try:
                line = await asyncio.get_event_loop().run_in_executor(
                    None, sys.stdin.readline
                )
                
                if not line:
                    break
                
                line = line.strip()
                if not line:
                    continue
                
                try:
                    data = json.loads(line)
                    request = MCPRequest.from_dict(data)
                    response = await self.handle_request(request)
                    
                    if request.id is not None:  # Only respond to requests with IDs
                        print(json.dumps(response.to_dict()), flush=True)
                        
                except json.JSONDecodeError as e:
                    error_response = MCPResponse.error(
                        None,
                        MCPErrorCode.PARSE_ERROR.value,
                        f"Parse error: {str(e)}"
                    )
                    print(json.dumps(error_response.to_dict()), flush=True)
                    
            except Exception as e:
                logger.exception("Error in stdio loop")
                
    async def run_http(self, host: str = "localhost", port: int = 8080) -> None:
        """Run server using HTTP transport"""
        from aiohttp import web
        
        async def handle(request: web.Request) -> web.Response:
            try:
                data = await request.json()
                mcp_request = MCPRequest.from_dict(data)
                mcp_response = await self.handle_request(mcp_request)
                return web.json_response(mcp_response.to_dict())
            except json.JSONDecodeError as e:
                return web.json_response({
                    "jsonrpc": "2.0",
                    "error": {
                        "code": MCPErrorCode.PARSE_ERROR.value,
                        "message": str(e)
                    }
                }, status=400)
        
        app = web.Application()
        app.router.add_post("/mcp", handle)
        
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, host, port)
        
        logger.info(f"Starting MCP HTTP server on {host}:{port}")
        await site.start()
        
        # Keep running
        while True:
            await asyncio.sleep(3600)


# Predefined MUMMY MCP Tools

def create_mummy_mcp_server() -> MCPServer:
    """Create a preconfigured MUMMY MCP server with all tools"""
    server = MCPServer(name="mummy", version="1.0.0")
    
    # Register filesystem tools
    from .tools import filesystem
    filesystem.register_tools(server)
    
    # Register git tools
    from .tools import git
    git.register_tools(server)
    
    # Register code analysis tools
    from .tools import code_analysis
    code_analysis.register_tools(server)
    
    # Register testing tools
    from .tools import testing
    testing.register_tools(server)
    
    # Register deployment tools
    from .tools import deployment
    deployment.register_tools(server)
    
    # Register resources
    from .resources import codebase, documentation
    codebase.register_resources(server)
    documentation.register_resources(server)
    
    return server
