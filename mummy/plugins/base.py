"""
Base Plugin Classes for MUMMY Plugin Ecosystem

Defines the plugin interface and base classes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional, Type, Callable
from enum import Enum
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class PluginCapability(Enum):
    """Capabilities a plugin can provide"""
    AGENTS = "agents"
    SKILLS = "skills"
    TEMPLATES = "templates"
    VALIDATORS = "validators"
    DEPLOYMENT = "deployment"
    TESTING = "testing"


@dataclass
class PluginMetadata:
    """Plugin metadata"""
    name: str
    version: str
    description: str
    author: str
    domain: str
    capabilities: List[PluginCapability] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    entry_point: str = "plugin"
    config_schema: Optional[Dict] = None


@dataclass
class AgentDefinition:
    """Definition of a domain-specific agent"""
    name: str
    description: str
    prompt_template: str
    required_skills: List[str] = field(default_factory=list)
    input_artifacts: List[str] = field(default_factory=list)
    output_artifacts: List[str] = field(default_factory=list)
    config: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SkillDefinition:
    """Definition of a domain-specific skill"""
    name: str
    description: str
    content: str
    tags: List[str] = field(default_factory=list)
    applies_to: List[str] = field(default_factory=list)


@dataclass
class TemplateDefinition:
    """Definition of a project template"""
    name: str
    description: str
    files: Dict[str, str] = field(default_factory=dict)
    structure: Dict[str, Any] = field(default_factory=dict)


class Plugin(ABC):
    """Base class for MUMMY plugins"""
    
    def __init__(self):
        self.metadata: Optional[PluginMetadata] = None
        self._agents: Dict[str, AgentDefinition] = {}
        self._skills: Dict[str, SkillDefinition] = {}
        self._templates: Dict[str, TemplateDefinition] = {}
        self._initialized = False
        
    @abstractmethod
    def get_metadata(self) -> PluginMetadata:
        """Return plugin metadata"""
        pass
    
    def initialize(self, config: Optional[Dict[str, Any]] = None) -> bool:
        """Initialize the plugin"""
        try:
            self.metadata = self.get_metadata()
            self._register_components()
            self._initialized = True
            return True
        except Exception as e:
            logger.exception(f"Failed to initialize plugin: {e}")
            return False
    
    def _register_components(self) -> None:
        """Register all plugin components"""
        self.register_agents()
        self.register_skills()
        self.register_templates()
    
    def register_agents(self) -> None:
        """Override in subclass"""
        pass
    
    def register_skills(self) -> None:
        """Override in subclass"""
        pass
    
    def register_templates(self) -> None:
        """Override in subclass"""
        pass
    
    def add_agent(self, agent: AgentDefinition) -> None:
        """Add an agent"""
        self._agents[agent.name] = agent
    
    def add_skill(self, skill: SkillDefinition) -> None:
        """Add a skill"""
        self._skills[skill.name] = skill
    
    def add_template(self, template: TemplateDefinition) -> None:
        """Add a template"""
        self._templates[template.name] = template
    
    def get_agents(self) -> List[AgentDefinition]:
        """Get all agents"""
        return list(self._agents.values())
    
    def get_skills(self) -> List[SkillDefinition]:
        """Get all skills"""
        return list(self._skills.values())
    
    def get_templates(self) -> List[TemplateDefinition]:
        """Get all templates"""
        return list(self._templates.values())
    
    def shutdown(self) -> None:
        """Shutdown the plugin"""
        self._initialized = False
