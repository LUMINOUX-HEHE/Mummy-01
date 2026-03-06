"""
MCP Client Implementation for MUMMY

Enables MUMMY to discover and use external MCP servers.
"""

from __future__ import annotations

import json
import asyncio
import subprocess
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Callable
from enum import Enum
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class MCPConnectionType(Enum):
    """MCP connection types"""
    STDIO = "stdio"
    HTTP = "http"
    WEBSOCKET = "websocket"


@dataclass
class MCPServerConfig:
    """MCP Server configuration"""
    name: str
    connection_type: MCPConnectionType
    command: Optional[str] = None  # For stdio
    args: List[str] = field(default_factory=list)  # For stdio
    url: Optional[str] = None  # For HTTP/WebSocket
    env: Dict[str, str] = field(default_factory=dict)
    timeout: int = 30


@dataclass
class MCPConnection:
    """MCP Connection handle"""
    config: MCPServerConfig
    process: Optional[subprocess.Popen] = None
    session_id: Optional[str] = None
    capabilities: Dict[str, Any] = field(default_factory=dict)
    tools: List[Dict] = field(default_factory=list)
    resources: List[Dict] = field(default_factory=list)
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    _request_id: int = 0
    
    def _get_next_id(self) -> str:
        """Get next request ID"""
        self._request_id += 1
        return str(self._request_id)


class MCPClient:
    """
    MCP Client for connecting to external MCP servers
    
    Supports multiple connection types and automatic reconnection.
    """
    
    def __init__(self):
        self.connections: Dict[str, MCPConnection] = {}
        self._callbacks: Dict[str, Callable] = {}
        
    async def connect(self, config: MCPServerConfig) -> MCPConnection:
        """Connect to an MCP server"""
        logger.info(f"Connecting to MCP server: {config.name}")
        
        connection = MCPConnection(config=config)
        
        if config.connection_type == MCPConnectionType.STDIO:
            await self._connect_stdio(connection)
        elif config.connection_type == MCPConnectionType.HTTP:
            await self._connect_http(connection)
        elif config.connection_type == MCPConnectionType.WEBSOCKET:
            await self._connect_websocket(connection)
        else:
            raise ValueError(f"Unsupported connection type: {config.connection_type}")
        
        self.connections[config.name] = connection
        logger.info(f"Connected to MCP server: {config.name}")
        
        return connection
    
    async def _connect_stdio(self, connection: MCPConnection) -> None:
        """Connect via stdio"""
        import os
        
        config = connection.config
        env = os.environ.copy()
        env.update(config.env)
        
        try:
            process = subprocess.Popen(
                [config.command] + config.args,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=env
            )
            connection.process = process
            
            # Initialize the connection
            await self._send_stdio_request(connection, {
                "jsonrpc": "2.0",
                "id": connection._get_next_id(),
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {"listChanged": True},
                        "resources": {"subscribe": True, "listChanged": True}
                    },
                    "clientInfo": {
                        "name": "mummy-mcp-client",
                        "version": "1.0.0"
                    }
                }
            })
            
            # Send initialized notification
            await self._send_stdio_request(connection, {
                "jsonrpc": "2.0",
                "method": "initialized"
            })
            
        except Exception as e:
            logger.exception(f"Failed to connect to MCP server via stdio: {config.name}")
            raise ConnectionError(f"Failed to connect: {str(e)}")
    
    async def _send_stdio_request(self, connection: MCPConnection, request: Dict) -> Optional[Dict]:
        """Send a request via stdio"""
        if not connection.process or connection.process.poll() is not None:
            raise ConnectionError("MCP server process is not running")
        
        request_line = json.dumps(request) + "\n"
        connection.process.stdin.write(request_line)
        connection.process.stdin.flush()
        
        # Read response if this is a request (has id)
        if "id" in request:
            response_line = connection.process.stdout.readline()
            if not response_line:
                raise ConnectionError("MCP server closed connection")
            return json.loads(response_line)
        
        return None
    
    async def _connect_http(self, connection: MCPConnection) -> None:
        """Connect via HTTP"""
        import aiohttp
        
        config = connection.config
        
        try:
            async with aiohttp.ClientSession() as session:
                # Initialize
                async with session.post(
                    f"{config.url}/mcp",
                    json={
                        "jsonrpc": "2.0",
                        "id": connection._get_next_id(),
                        "method": "initialize",
                        "params": {
                            "protocolVersion": "2024-11-05",
                            "capabilities": {},
                            "clientInfo": {
                                "name": "mummy-mcp-client",
                                "version": "1.0.0"
                            }
                        }
                    },
                    timeout=aiohttp.ClientTimeout(total=config.timeout)
                ) as resp:
                    if resp.status != 200:
                        raise ConnectionError(f"HTTP error: {resp.status}")
                    
                    data = await resp.json()
                    connection.session_id = data.get("result", {}).get("sessionId")
                    connection.capabilities = data.get("result", {}).get("capabilities", {})
                    
        except Exception as e:
            logger.exception(f"Failed to connect to MCP server via HTTP: {config.name}")
            raise ConnectionError(f"Failed to connect: {str(e)}")
    
    async def _connect_websocket(self, connection: MCPConnection) -> None:
        """Connect via WebSocket"""
        # WebSocket implementation would go here
        raise NotImplementedError("WebSocket transport not yet implemented")
    
    async def disconnect(self, name: str) -> None:
        """Disconnect from an MCP server"""
        connection = self.connections.get(name)
        if not connection:
            return
        
        logger.info(f"Disconnecting from MCP server: {name}")
        
        if connection.config.connection_type == MCPConnectionType.STDIO:
            if connection.process:
                connection.process.terminate()
                connection.process.wait()
        
        del self.connections[name]
        logger.info(f"Disconnected from MCP server: {name}")
    
    async def list_tools(self, connection_name: str) -> List[Dict]:
        """List available tools from a server"""
        connection = self.connections.get(connection_name)
        if not connection:
            raise ValueError(f"Not connected to server: {connection_name}")
        
        response = await self._send_request(connection, "tools/list", {})
        tools = response.get("result", {}).get("tools", [])
        connection.tools = tools
        return tools
    
    async def call_tool(
        self,
        connection_name: str,
        tool_name: str,
        arguments: Dict[str, Any]
    ) -> Dict:
        """Call a tool on a server"""
        connection = self.connections.get(connection_name)
        if not connection:
            raise ValueError(f"Not connected to server: {connection_name}")
        
        return await self._send_request(connection, "tools/call", {
            "name": tool_name,
            "arguments": arguments
        })
    
    async def list_resources(self, connection_name: str) -> List[Dict]:
        """List available resources from a server"""
        connection = self.connections.get(connection_name)
        if not connection:
            raise ValueError(f"Not connected to server: {connection_name}")
        
        response = await self._send_request(connection, "resources/list", {})
        resources = response.get("result", {}).get("resources", [])
        connection.resources = resources
        return resources
    
    async def read_resource(self, connection_name: str, uri: str) -> str:
        """Read a resource from a server"""
        connection = self.connections.get(connection_name)
        if not connection:
            raise ValueError(f"Not connected to server: {connection_name}")
        
        response = await self._send_request(connection, "resources/read", {
            "uri": uri
        })
        
        contents = response.get("result", {}).get("contents", [])
        if contents:
            return contents[0].get("text", "")
        return ""
    
    async def _send_request(
        self,
        connection: MCPConnection,
        method: str,
        params: Dict
    ) -> Dict:
        """Send a request to a server"""
        async with connection._lock:
            request_id = connection._get_next_id()
            
            request = {
                "jsonrpc": "2.0",
                "id": request_id,
                "method": method,
                "params": params
            }
            
            if connection.config.connection_type == MCPConnectionType.STDIO:
                return await self._send_stdio_request(connection, request)
            
            elif connection.config.connection_type == MCPConnectionType.HTTP:
                import aiohttp
                
                async with aiohttp.ClientSession() as session:
                    async with session.post(
                        f"{connection.config.url}/mcp",
                        json=request,
                        timeout=aiohttp.ClientTimeout(total=connection.config.timeout)
                    ) as resp:
                        if resp.status != 200:
                            raise ConnectionError(f"HTTP error: {resp.status}")
                        return await resp.json()
            
            else:
                raise NotImplementedError(f"Transport not implemented: {connection.config.connection_type}")
    
    def get_all_tools(self) -> Dict[str, List[Dict]]:
        """Get all tools from all connections"""
        return {
            name: conn.tools
            for name, conn in self.connections.items()
        }
    
    def get_all_resources(self) -> Dict[str, List[Dict]]:
        """Get all resources from all connections"""
        return {
            name: conn.resources
            for name, conn in self.connections.items()
        }
    
    async def discover_and_connect(self, config_file: Path) -> List[MCPConnection]:
        """Discover and connect to MCP servers from config file"""
        import yaml
        
        if not config_file.exists():
            logger.warning(f"MCP config file not found: {config_file}")
            return []
        
        with open(config_file) as f:
            config = yaml.safe_load(f)
        
        connections = []
        for server_name, server_config in config.get("mcpServers", {}).items():
            try:
                mcp_config = MCPServerConfig(
                    name=server_name,
                    connection_type=MCPConnectionType(server_config.get("transport", "stdio")),
                    command=server_config.get("command"),
                    args=server_config.get("args", []),
                    url=server_config.get("url"),
                    env=server_config.get("env", {}),
                    timeout=server_config.get("timeout", 30)
                )
                
                connection = await self.connect(mcp_config)
                connections.append(connection)
                
                # List available tools and resources
                await self.list_tools(server_name)
                await self.list_resources(server_name)
                
            except Exception as e:
                logger.error(f"Failed to connect to MCP server {server_name}: {e}")
        
        return connections
