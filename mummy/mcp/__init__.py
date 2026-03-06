"""
MCP (Model Context Protocol) Integration for MUMMY

Provides standardized tool access following the Model Context Protocol specification.
Enables secure, standardized access to tools and data sources for AI agents.

Reference: https://modelcontextprotocol.io
"""

from .server import MCPServer, MCPRequest, MCPResponse, MCPTool
from .client import MCPClient, MCPConnection
from .tools import ToolRegistry, ToolExecutor
from .resources import ResourceProvider, ResourceManager

__all__ = [
    # Server
    'MCPServer',
    'MCPRequest', 
    'MCPResponse',
    'MCPTool',
    # Client
    'MCPClient',
    'MCPConnection',
    # Tools
    'ToolRegistry',
    'ToolExecutor',
    # Resources
    'ResourceProvider',
    'ResourceManager',
]

__version__ = "1.0.0"
