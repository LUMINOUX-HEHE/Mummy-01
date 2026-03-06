"""
Plugin Registry for MUMMY

Manages plugin registration and discovery.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Type
from pathlib import Path
import logging

from .base import Plugin, PluginMetadata, PluginCapability

logger = logging.getLogger(__name__)


class PluginRegistry:
    """Registry for managing plugins"""
    
    def __init__(self):
        self._plugins: Dict[str, Plugin] = {}
        self._metadata: Dict[str, PluginMetadata] = {}
        
    def register(self, name: str, plugin: Plugin) -> bool:
        """Register a plugin"""
        try:
            if not plugin.initialize():
                logger.error(f"Failed to initialize plugin: {name}")
                return False
            
            self._plugins[name] = plugin
            self._metadata[name] = plugin.metadata
            logger.info(f"Registered plugin: {name}")
            return True
            
        except Exception as e:
            logger.exception(f"Error registering plugin {name}: {e}")
            return False
    
    def unregister(self, name: str) -> None:
        """Unregister a plugin"""
        if name in self._plugins:
            self._plugins[name].shutdown()
            del self._plugins[name]
            del self._metadata[name]
            logger.info(f"Unregistered plugin: {name}")
    
    def get(self, name: str) -> Optional[Plugin]:
        """Get a plugin by name"""
        return self._plugins.get(name)
    
    def list_plugins(self) -> List[str]:
        """List all registered plugin names"""
        return list(self._plugins.keys())
    
    def get_plugins_by_domain(self, domain: str) -> List[Plugin]:
        """Get plugins for a specific domain"""
        matching = []
        for name, metadata in self._metadata.items():
            if metadata.domain == domain:
                matching.append(self._plugins[name])
        return matching
    
    def clear(self) -> None:
        """Clear all plugins"""
        for plugin in self._plugins.values():
            plugin.shutdown()
        self._plugins.clear()
        self._metadata.clear()


# Global registry
_global_registry: Optional[PluginRegistry] = None


def get_plugin_registry() -> PluginRegistry:
    """Get the global plugin registry"""
    global _global_registry
    if _global_registry is None:
        _global_registry = PluginRegistry()
    return _global_registry
