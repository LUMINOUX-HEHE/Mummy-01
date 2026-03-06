"""
Plugin Manager for MUMMY

Manages plugin lifecycle and integration.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional
import logging

from .base import Plugin
from .registry import get_plugin_registry
from .loader import get_plugin_loader

logger = logging.getLogger(__name__)


class PluginManager:
    """Manages plugin lifecycle"""
    
    def __init__(self):
        self.registry = get_plugin_registry()
        self.loader = get_plugin_loader()
        self._initialized = False
    
    def initialize(self) -> bool:
        """Initialize the plugin manager"""
        try:
            self._load_builtin_plugins()
            self._load_user_plugins()
            self._initialized = True
            return True
        except Exception as e:
            logger.exception(f"Failed to initialize: {e}")
            return False
    
    def _load_builtin_plugins(self) -> None:
        """Load built-in plugins"""
        builtin_path = Path(__file__).parent / "domains"
        if builtin_path.exists():
            plugin_classes = self.loader.load_from_directory(builtin_path)
            for plugin_class in plugin_classes:
                try:
                    plugin = plugin_class()
                    self.registry.register(plugin.metadata.name, plugin)
                except Exception as e:
                    logger.exception(f"Error registering plugin: {e}")
    
    def _load_user_plugins(self) -> None:
        """Load user plugins"""
        user_plugin_dir = Path.home() / ".mummy" / "plugins"
        if user_plugin_dir.exists():
            plugin_classes = self.loader.load_from_directory(user_plugin_dir)
            for plugin_class in plugin_classes:
                try:
                    plugin = plugin_class()
                    self.registry.register(plugin.metadata.name, plugin)
                except Exception as e:
                    logger.exception(f"Error registering user plugin: {e}")
    
    def get_plugin(self, name: str) -> Optional[Plugin]:
        """Get a plugin by name"""
        return self.registry.get(name)
    
    def list_plugins(self) -> List[str]:
        """List all plugins"""
        return self.registry.list_plugins()
    
    def shutdown(self) -> None:
        """Shutdown all plugins"""
        self.registry.clear()
        self._initialized = False


def get_plugin_manager() -> PluginManager:
    """Get the global plugin manager"""
    return PluginManager()
