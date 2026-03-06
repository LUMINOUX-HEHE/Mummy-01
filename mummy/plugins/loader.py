"""
Plugin Loader for MUMMY

Loads plugins from various sources.
"""

from __future__ import annotations

import importlib
import importlib.util
import sys
from pathlib import Path
from typing import Optional, Type, List
import logging

from .base import Plugin

logger = logging.getLogger(__name__)


class PluginLoader:
    """Loads plugins from files and packages"""
    
    def load_from_file(self, path: Path) -> Optional[Type[Plugin]]:
        """Load a plugin from a Python file"""
        try:
            module_name = f"mummy_plugin_{path.stem}"
            
            spec = importlib.util.spec_from_file_location(module_name, path)
            if spec is None or spec.loader is None:
                return None
            
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
            
            # Find Plugin subclass
            for attr_name in dir(module):
                attr = getattr(module, attr_name)
                if (isinstance(attr, type) and 
                    issubclass(attr, Plugin) and 
                    attr is not Plugin):
                    return attr
            
            return None
            
        except Exception as e:
            logger.exception(f"Error loading plugin from {path}: {e}")
            return None
    
    def load_from_directory(self, directory: Path) -> List[Type[Plugin]]:
        """Load all plugins from a directory"""
        plugins = []
        
        if not directory.exists():
            return plugins
        
        for file_path in directory.glob("*.py"):
            if file_path.name.startswith("_"):
                continue
            
            plugin_class = self.load_from_file(file_path)
            if plugin_class:
                plugins.append(plugin_class)
        
        return plugins


def get_plugin_loader() -> PluginLoader:
    """Get the global plugin loader"""
    return PluginLoader()
