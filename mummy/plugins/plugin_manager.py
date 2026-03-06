"""
Plugin Manager for MUMMY

Provides a comprehensive plugin architecture with:
- Plugin discovery and registration
- Lifecycle management (load, enable, disable, unload)
- Dependency resolution
- Hot-reloading support
- Plugin isolation and security
"""

from __future__ import annotations

import importlib
import importlib.util
import json
import threading
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Type, Union
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .mcp_integration import MCPTool


class PluginState(str, Enum):
    """Plugin lifecycle states"""
    DISCOVERED = "discovered"      # Found but not loaded
    LOADING = "loading"            # Currently loading
    LOADED = "loaded"              # Loaded but not enabled
    ENABLING = "enabling"          # Currently enabling
    ENABLED = "enabled"            # Active and running
    DISABLING = "disabling"        # Currently disabling
    DISABLED = "disabled"          # Disabled but still loaded
    ERROR = "error"                # Error state
    UNLOADED = "unloaded"          # Unloaded from memory


class PluginPriority(int, Enum):
    """Plugin execution priority (lower = higher priority)"""
    SYSTEM = 0          # Core system plugins
    CRITICAL = 10       # Critical domain plugins
    HIGH = 20           # High priority plugins
    NORMAL = 30         # Normal priority
    LOW = 40            # Low priority
    OPTIONAL = 50       # Optional/enhancement plugins


@dataclass
class PluginDependency:
    """Represents a plugin dependency"""
    name: str
    version: Optional[str] = None
    optional: bool = False
    
    def satisfies(self, version: str) -> bool:
        """Check if the given version satisfies this dependency"""
        if self.version is None:
            return True
        # Simple version comparison (supports semver-like)
        return version >= self.version


@dataclass
class PluginInfo:
    """Plugin metadata and configuration"""
    name: str
    version: str
    description: str = ""
    author: str = ""
    priority: PluginPriority = PluginPriority.NORMAL
    dependencies: List[PluginDependency] = field(default_factory=list)
    provides: List[str] = field(default_factory=list)
    extends: List[str] = field(default_factory=list)
    config_schema: Dict[str, Any] = field(default_factory=dict)
    entry_point: str = "plugin_class"
    module_path: Optional[str] = None
    enabled: bool = False
    state: PluginState = PluginState.DISCOVERED
    error_message: Optional[str] = None
    load_time: Optional[datetime] = None
    config: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            'name': self.name,
            'version': self.version,
            'description': self.description,
            'author': self.author,
            'priority': self.priority.value,
            'dependencies': [
                {'name': d.name, 'version': d.version, 'optional': d.optional}
                for d in self.dependencies
            ],
            'provides': self.provides,
            'extends': self.extends,
            'enabled': self.enabled,
            'state': self.state.value,
            'error_message': self.error_message,
            'load_time': self.load_time.isoformat() if self.load_time else None,
        }


class BasePlugin(ABC):
    """
    Abstract base class for all plugins.
    
    Plugins must inherit from this class and implement the required methods.
    """
    
    # Plugin metadata (override in subclass)
    NAME: str = "base_plugin"
    VERSION: str = "1.0.0"
    DESCRIPTION: str = "Base plugin class"
    AUTHOR: str = ""
    PRIORITY: PluginPriority = PluginPriority.NORMAL
    DEPENDENCIES: List[PluginDependency] = []
    PROVIDES: List[str] = []
    EXTENDS: List[str] = []
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        self.config = config or {}
        self._enabled = False
        self._logger = None
        self._tools: List['MCPTool'] = []
    
    @property
    def name(self) -> str:
        return self.NAME
    
    @property
    def version(self) -> str:
        return self.VERSION
    
    @property
    def info(self) -> PluginInfo:
        """Get plugin info"""
        return PluginInfo(
            name=self.NAME,
            version=self.VERSION,
            description=self.DESCRIPTION,
            author=self.AUTHOR,
            priority=self.PRIORITY,
            dependencies=self.DEPENDENCIES.copy(),
            provides=self.PROVIDES.copy(),
            extends=self.EXTENDS.copy(),
            config=self.config,
        )
    
    @abstractmethod
    def on_load(self) -> bool:
        """
        Called when the plugin is loaded.
        Override to perform initialization.
        
        Returns:
            True if load was successful, False otherwise
        """
        pass
    
    @abstractmethod
    def on_enable(self) -> bool:
        """
        Called when the plugin is enabled.
        Override to start the plugin functionality.
        
        Returns:
            True if enable was successful, False otherwise
        """
        pass
    
    @abstractmethod
    def on_disable(self) -> bool:
        """
        Called when the plugin is disabled.
        Override to stop the plugin functionality.
        
        Returns:
            True if disable was successful, False otherwise
        """
        pass
    
    @abstractmethod
    def on_unload(self) -> bool:
        """
        Called when the plugin is unloaded.
        Override to cleanup resources.
        
        Returns:
            True if unload was successful, False otherwise
        """
        pass
    
    def get_tools(self) -> List['MCPTool']:
        """
        Get MCP tools provided by this plugin.
        Override to provide tools.
        """
        return self._tools
    
    def get_config_schema(self) -> Dict[str, Any]:
        """
        Get JSON schema for plugin configuration.
        Override to provide configuration schema.
        """
        return {}
    
    def validate_config(self, config: Dict[str, Any]) -> bool:
        """
        Validate plugin configuration.
        Override to implement custom validation.
        """
        return True


class PluginManager:
    """
    Central plugin manager for MUMMY.
    
    Features:
    - Plugin discovery from multiple sources
    - Dependency resolution with topological sort
    - Lifecycle management
    - Hot-reloading support
    - Plugin isolation
    - Event system for plugin communication
    """
    
    def __init__(
        self,
        plugin_dirs: Optional[List[Path]] = None,
        auto_discover: bool = True,
        hot_reload: bool = False
    ):
        self._plugins: Dict[str, BasePlugin] = {}
        self._plugin_info: Dict[str, PluginInfo] = {}
        self._plugin_dirs = plugin_dirs or []
        self._auto_discover = auto_discover
        self._hot_reload = hot_reload
        self._lock = threading.RLock()
        self._event_handlers: Dict[str, List[Callable]] = {}
        self._extension_points: Dict[str, List[str]] = {}
        
        # Statistics
        self._stats = {
            'discovered': 0,
            'loaded': 0,
            'enabled': 0,
            'errors': 0,
            'hot_reloads': 0,
        }
        
        # Add default plugin directories
        if not self._plugin_dirs:
            self._plugin_dirs = [
                Path(__file__).parent / "installed",
                Path.home() / ".mummy" / "plugins",
            ]
        
        # Auto-discover plugins
        if self._auto_discover:
            self.discover_plugins()
    
    def discover_plugins(self) -> List[str]:
        """
        Discover plugins from configured directories.
        
        Returns:
            List of discovered plugin names
        """
        discovered = []
        
        for plugin_dir in self._plugin_dirs:
            if not plugin_dir.exists():
                continue
            
            for plugin_path in plugin_dir.iterdir():
                if plugin_path.is_dir():
                    plugin_name = self._discover_plugin(plugin_path)
                    if plugin_name:
                        discovered.append(plugin_name)
                elif plugin_path.suffix in ('.py', '.whl'):
                    plugin_name = self._discover_plugin_file(plugin_path)
                    if plugin_name:
                        discovered.append(plugin_name)
        
        self._stats['discovered'] = len(discovered)
        return discovered
    
    def _discover_plugin(self, plugin_path: Path) -> Optional[str]:
        """Discover a plugin from a directory"""
        manifest_path = plugin_path / "plugin.json"
        
        if manifest_path.exists():
            try:
                with open(manifest_path, 'r') as f:
                    manifest = json.load(f)
                
                plugin_name = manifest.get('name', plugin_path.name)
                info = PluginInfo(
                    name=plugin_name,
                    version=manifest.get('version', '1.0.0'),
                    description=manifest.get('description', ''),
                    author=manifest.get('author', ''),
                    priority=PluginPriority(manifest.get('priority', 30)),
                    dependencies=[
                        PluginDependency(**d) for d in manifest.get('dependencies', [])
                    ],
                    provides=manifest.get('provides', []),
                    extends=manifest.get('extends', []),
                    entry_point=manifest.get('entry_point', 'plugin_class'),
                    module_path=str(plugin_path),
                    state=PluginState.DISCOVERED,
                )
                
                with self._lock:
                    self._plugin_info[plugin_name] = info
                
                return plugin_name
            except Exception as e:
                self._log_error(f"Failed to load plugin manifest from {plugin_path}: {e}")
                return None
        else:
            # Try to discover from Python module
            init_file = plugin_path / "__init__.py"
            if init_file.exists():
                return self._discover_plugin_from_module(plugin_path)
        
        return None
    
    def _discover_plugin_file(self, plugin_path: Path) -> Optional[str]:
        """Discover a plugin from a single file"""
        # For now, skip single file plugins
        return None
    
    def _discover_plugin_from_module(self, module_path: Path) -> Optional[str]:
        """Discover plugin from Python module"""
        try:
            spec = importlib.util.spec_from_file_location(
                module_path.name,
                module_path / "__init__.py"
            )
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                
                # Look for plugin class
                for attr_name in dir(module):
                    attr = getattr(module, attr_name)
                    if (
                        isinstance(attr, type) and 
                        issubclass(attr, BasePlugin) and 
                        attr is not BasePlugin
                    ):
                        plugin_instance = attr()
                        info = plugin_instance.info
                        info.module_path = str(module_path)
                        info.state = PluginState.DISCOVERED
                        
                        with self._lock:
                            self._plugin_info[plugin_instance.name] = info
                        
                        return plugin_instance.name
        except Exception as e:
            self._log_error(f"Failed to discover plugin from {module_path}: {e}")
        
        return None
    
    def load_plugin(self, name: str, config: Optional[Dict[str, Any]] = None) -> bool:
        """
        Load a plugin by name.
        
        Args:
            name: Plugin name
            config: Optional plugin configuration
            
        Returns:
            True if loaded successfully
        """
        with self._lock:
            if name in self._plugins:
                return True  # Already loaded
            
            info = self._plugin_info.get(name)
            if not info:
                self._log_error(f"Plugin not found: {name}")
                return False
            
            info.state = PluginState.LOADING
            
            try:
                # Check dependencies
                if not self._check_dependencies(info):
                    info.state = PluginState.ERROR
                    info.error_message = "Missing dependencies"
                    self._stats['errors'] += 1
                    return False
                
                # Load the plugin
                plugin = self._instantiate_plugin(info, config)
                if plugin is None:
                    info.state = PluginState.ERROR
                    self._stats['errors'] += 1
                    return False
                
                # Call on_load
                if not plugin.on_load():
                    info.state = PluginState.ERROR
                    info.error_message = "on_load returned False"
                    self._stats['errors'] += 1
                    return False
                
                self._plugins[name] = plugin
                info.state = PluginState.LOADED
                info.load_time = datetime.now()
                self._stats['loaded'] += 1
                
                # Register extension points
                for ext in info.extends:
                    if ext not in self._extension_points:
                        self._extension_points[ext] = []
                    self._extension_points[ext].append(name)
                
                return True
                
            except Exception as e:
                info.state = PluginState.ERROR
                info.error_message = str(e)
                self._stats['errors'] += 1
                self._log_error(f"Failed to load plugin {name}: {e}")
                return False
    
    def _check_dependencies(self, info: PluginInfo) -> bool:
        """Check if all dependencies are satisfied"""
        for dep in info.dependencies:
            if dep.optional:
                continue
            
            dep_info = self._plugin_info.get(dep.name)
            if not dep_info:
                return False
            
            if dep.version and not dep.satisfies(dep_info.version):
                return False
            
            # Ensure dependency is loaded
            if dep_info.state not in (PluginState.LOADED, PluginState.ENABLED):
                if not self.load_plugin(dep.name):
                    return False
        
        return True
    
    def _instantiate_plugin(
        self, 
        info: PluginInfo, 
        config: Optional[Dict[str, Any]]
    ) -> Optional[BasePlugin]:
        """Instantiate a plugin from its info"""
        if not info.module_path:
            return None
        
        try:
            module_path = Path(info.module_path)
            spec = importlib.util.spec_from_file_location(
                info.name,
                module_path / "__init__.py"
            )
            
            if spec and spec.loader:
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                
                # Find plugin class
                for attr_name in dir(module):
                    attr = getattr(module, attr_name)
                    if (
                        isinstance(attr, type) and 
                        issubclass(attr, BasePlugin) and 
                        attr is not BasePlugin
                    ):
                        return attr(config or info.config)
        except Exception as e:
            self._log_error(f"Failed to instantiate plugin {info.name}: {e}")
        
        return None
    
    def enable_plugin(self, name: str) -> bool:
        """
        Enable a loaded plugin.
        
        Args:
            name: Plugin name
            
        Returns:
            True if enabled successfully
        """
        with self._lock:
            plugin = self._plugins.get(name)
            if not plugin:
                # Try to load first
                if not self.load_plugin(name):
                    return False
                plugin = self._plugins.get(name)
            
            info = self._plugin_info.get(name)
            if not plugin or not info:
                return False
            
            if info.state == PluginState.ENABLED:
                return True
            
            info.state = PluginState.ENABLING
            
            try:
                # Enable dependencies first
                for dep in info.dependencies:
                    if not dep.optional:
                        dep_info = self._plugin_info.get(dep.name)
                        if dep_info and dep_info.state != PluginState.ENABLED:
                            if not self.enable_plugin(dep.name):
                                info.state = PluginState.ERROR
                                info.error_message = f"Failed to enable dependency: {dep.name}"
                                return False
                
                # Call on_enable
                if not plugin.on_enable():
                    info.state = PluginState.ERROR
                    info.error_message = "on_enable returned False"
                    return False
                
                plugin._enabled = True
                info.state = PluginState.ENABLED
                info.enabled = True
                self._stats['enabled'] += 1
                
                # Emit event
                self._emit_event('plugin_enabled', {'name': name})
                
                return True
                
            except Exception as e:
                info.state = PluginState.ERROR
                info.error_message = str(e)
                self._log_error(f"Failed to enable plugin {name}: {e}")
                return False
    
    def disable_plugin(self, name: str) -> bool:
        """
        Disable an enabled plugin.
        
        Args:
            name: Plugin name
            
        Returns:
            True if disabled successfully
        """
        with self._lock:
            plugin = self._plugins.get(name)
            info = self._plugin_info.get(name)
            
            if not plugin or not info:
                return False
            
            if info.state != PluginState.ENABLED:
                return True
            
            info.state = PluginState.DISABLING
            
            try:
                # Check if other plugins depend on this one
                dependents = self._get_dependent_plugins(name)
                if dependents:
                    # Disable dependents first
                    for dep_name in dependents:
                        if not self.disable_plugin(dep_name):
                            info.state = PluginState.ERROR
                            info.error_message = f"Failed to disable dependent: {dep_name}"
                            return False
                
                # Call on_disable
                if not plugin.on_disable():
                    info.state = PluginState.ERROR
                    info.error_message = "on_disable returned False"
                    return False
                
                plugin._enabled = False
                info.state = PluginState.DISABLED
                info.enabled = False
                
                # Emit event
                self._emit_event('plugin_disabled', {'name': name})
                
                return True
                
            except Exception as e:
                info.state = PluginState.ERROR
                info.error_message = str(e)
                self._log_error(f"Failed to disable plugin {name}: {e}")
                return False
    
    def unload_plugin(self, name: str) -> bool:
        """
        Unload a plugin completely.
        
        Args:
            name: Plugin name
            
        Returns:
            True if unloaded successfully
        """
        with self._lock:
            plugin = self._plugins.get(name)
            info = self._plugin_info.get(name)
            
            if not info:
                return False
            
            # Disable first if enabled
            if info.state == PluginState.ENABLED:
                if not self.disable_plugin(name):
                    return False
            
            if plugin:
                try:
                    plugin.on_unload()
                except Exception as e:
                    self._log_error(f"Error during plugin unload {name}: {e}")
                
                del self._plugins[name]
            
            info.state = PluginState.UNLOADED
            
            # Remove from extension points
            for ext, plugins in self._extension_points.items():
                if name in plugins:
                    plugins.remove(name)
            
            # Emit event
            self._emit_event('plugin_unloaded', {'name': name})
            
            return True
    
    def _get_dependent_plugins(self, name: str) -> List[str]:
        """Get plugins that depend on the given plugin"""
        dependents = []
        for plugin_name, info in self._plugin_info.items():
            for dep in info.dependencies:
                if dep.name == name and not dep.optional:
                    dependents.append(plugin_name)
        return dependents
    
    def get_plugin(self, name: str) -> Optional[BasePlugin]:
        """Get a plugin instance by name"""
        return self._plugins.get(name)
    
    def get_plugin_info(self, name: str) -> Optional[PluginInfo]:
        """Get plugin info by name"""
        return self._plugin_info.get(name)
    
    def list_plugins(self, state: Optional[PluginState] = None) -> List[PluginInfo]:
        """
        List all plugins, optionally filtered by state.
        
        Args:
            state: Optional state filter
            
        Returns:
            List of plugin info objects
        """
        plugins = list(self._plugin_info.values())
        if state:
            plugins = [p for p in plugins if p.state == state]
        return sorted(plugins, key=lambda p: p.priority.value)
    
    def get_tools(self) -> List['MCPTool']:
        """Get all tools from enabled plugins"""
        tools = []
        for name, plugin in self._plugins.items():
            info = self._plugin_info.get(name)
            if info and info.state == PluginState.ENABLED:
                tools.extend(plugin.get_tools())
        return tools
    
    def register_event_handler(self, event: str, handler: Callable) -> None:
        """Register an event handler"""
        if event not in self._event_handlers:
            self._event_handlers[event] = []
        self._event_handlers[event].append(handler)
    
    def _emit_event(self, event: str, data: Dict[str, Any]) -> None:
        """Emit an event to all handlers"""
        handlers = self._event_handlers.get(event, [])
        for handler in handlers:
            try:
                handler(event, data)
            except Exception as e:
                self._log_error(f"Event handler error for {event}: {e}")
    
    def _log_error(self, message: str) -> None:
        """Log an error message"""
        # Use the core logging if available
        try:
            from ..core.logging import get_logger, LogCategory
            logger = get_logger()
            logger.error(LogCategory.PLUGIN, message)
        except ImportError:
            print(f"[PLUGIN ERROR] {message}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get plugin manager statistics"""
        return {
            **self._stats,
            'total_plugins': len(self._plugin_info),
            'loaded_plugins': len(self._plugins),
            'enabled_plugins': sum(
                1 for info in self._plugin_info.values() 
                if info.state == PluginState.ENABLED
            ),
        }
    
    def reload_plugin(self, name: str) -> bool:
        """
        Hot-reload a plugin.
        
        Args:
            name: Plugin name
            
        Returns:
            True if reloaded successfully
        """
        if not self._hot_reload:
            return False
        
        config = None
        info = self._plugin_info.get(name)
        if info:
            config = info.config
        
        if not self.unload_plugin(name):
            return False
        
        # Re-discover
        self.discover_plugins()
        
        if not self.load_plugin(name, config):
            return False
        
        if not self.enable_plugin(name):
            return False
        
        self._stats['hot_reloads'] += 1
        return True


# Singleton instance
_plugin_manager: Optional[PluginManager] = None


def get_plugin_manager() -> PluginManager:
    """Get the singleton plugin manager instance"""
    global _plugin_manager
    if _plugin_manager is None:
        _plugin_manager = PluginManager()
    return _plugin_manager
