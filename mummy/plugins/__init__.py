"""
Domain Plugin Ecosystem for MUMMY

Provides a plugin system for domain-specific functionality.
Each domain plugin can define its own agents, skills, templates, and validation rules.
"""

from .base import Plugin, PluginMetadata, PluginCapability
from .registry import PluginRegistry
from .loader import PluginLoader
from .manager import PluginManager

__all__ = [
    'Plugin',
    'PluginMetadata',
    'PluginCapability',
    'PluginRegistry',
    'PluginLoader',
    'PluginManager',
]

__version__ = "1.0.0"
