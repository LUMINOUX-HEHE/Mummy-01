"""
Web Application Domain Plugin

Provides web application development capabilities.
"""

from mummy.plugins.base import (
    Plugin, PluginMetadata, PluginCapability,
    AgentDefinition, SkillDefinition, TemplateDefinition
)


class WebAppPlugin(Plugin):
    """Web application development plugin"""
    
    def get_metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="web_app",
            version="1.0.0",
            description="Web application development",
            author="MUMMY Team",
            domain="web_app",
            capabilities=[
                PluginCapability.AGENTS,
                PluginCapability.SKILLS,
                PluginCapability.TEMPLATES,
            ]
        )
    
    def register_agents(self) -> None:
        """Register web app agents"""
        self.add_agent(AgentDefinition(
            name="frontend_dev",
            description="Frontend development specialist",
            prompt_template="You are a frontend development expert...",
            required_skills=["react", "typescript", "css"]
        ))
    
    def register_skills(self) -> None:
        """Register web app skills"""
        self.add_skill(SkillDefinition(
            name="react_best_practices",
            description="React best practices",
            content="Use functional components and hooks...",
            tags=["react", "frontend"],
            applies_to=["*.tsx", "*.jsx"]
        ))
    
    def register_templates(self) -> None:
        """Register web app templates"""
        self.add_template(TemplateDefinition(
            name="react_vite",
            description="React + Vite starter template",
            files={"package.json": '{"name": "app"}'}
        ))


plugin = WebAppPlugin
