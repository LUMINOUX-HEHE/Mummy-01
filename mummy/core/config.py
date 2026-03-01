"""
Configuration Management for MUMMY
Provides type-safe configuration loading, validation, and management
"""

from __future__ import annotations

import os
import re
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml
from dotenv import load_dotenv

from .types import (
    AgentConfig, AgentName, Config, ConfigurationException, ProviderName, Result,
    SystemConfig, ValidationException
)
from .logging import get_logger, LogCategory


load_dotenv()


class ConfigurationValidator:
    """Validates configuration values"""
    
    VALID_PROVIDERS = [p.value for p in ProviderName]
    VALID_AGENTS = [a.value for a in AgentName]
    
    # Valid skills
    VALID_SKILLS = [
        "docx", "web_search", "web_fetch", "frontend-design", "bash_tool",
        "str_replace", "python_tool", "file_tool"
    ]
    
    def __init__(self):
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self._logger = get_logger()
    
    def validate_config(self, config: Config) -> Result[Config]:
        """
        Validate the entire configuration
        
        Args:
            config: Configuration to validate
            
        Returns:
            Result with validated config or error
        """
        self.errors.clear()
        self.warnings.clear()
        
        # Validate system settings
        self._validate_system_config(config.system)
        
        # Validate agent configurations
        self._validate_agents_config(config.agents)
        
        # Validate validation gates
        self._validate_validation_config(config.validation)
        
        # Validate skill paths
        self._validate_skills_config(config.skills)
        
        if self.errors:
            return Result.failure("\n".join(self.errors))
        
        if self.warnings:
            for warning in self.warnings:
                self._logger.warning(LogCategory.CONFIG, warning)
        
        return Result.success(config)
    
    def _validate_system_config(self, system: SystemConfig) -> None:
        """Validate system configuration"""
        # Validate max_fix_iterations
        if system.max_fix_iterations < 1 or system.max_fix_iterations > 20:
            self.errors.append(
                f"system.max_fix_iterations must be between 1 and 20, got {system.max_fix_iterations}"
            )
        
        # Validate confidence_threshold
        if not 0 <= system.confidence_threshold <= 1:
            self.errors.append(
                f"system.confidence_threshold must be between 0 and 1, got {system.confidence_threshold}"
            )
        
        # Validate timeout_per_phase
        if system.timeout_per_phase < 10 or system.timeout_per_phase > 3600:
            self.errors.append(
                f"system.timeout_per_phase must be between 10 and 3600 seconds, got {system.timeout_per_phase}"
            )
        
        # Validate max_phase_retries
        if system.max_phase_retries < 0 or system.max_phase_retries > 10:
            self.errors.append(
                f"system.max_phase_retries must be between 0 and 10, got {system.max_phase_retries}"
            )
        
        # Validate phase_retry_delay
        if system.phase_retry_delay < 0 or system.phase_retry_delay > 300:
            self.errors.append(
                f"system.phase_retry_delay must be between 0 and 300 seconds, got {system.phase_retry_delay}"
            )
    
    def _validate_agents_config(self, agents: Dict[AgentName, AgentConfig]) -> None:
        """Validate agent configurations"""
        if not agents:
            self.errors.append("agents section is required and cannot be empty")
            return
        
        required_agents = [
            AgentName.PLANNER, AgentName.ARCHITECTURE, AgentName.DESIGN_RESEARCH,
            AgentName.FRONTEND_CODING,
            AgentName.BACKEND_CODING, AgentName.CODE_VALIDATOR, AgentName.TESTING, AgentName.VERIFIER
        ]
        
        for agent_name in required_agents:
            if agent_name not in agents:
                self.errors.append(f"Missing required agent: {agent_name.value}")
        
        for agent_name, agent_config in agents.items():
            self._validate_agent_config(agent_name, agent_config)
    
    def _validate_agent_config(self, agent_name: AgentName, config: AgentConfig) -> None:
        """Validate a single agent configuration"""
        # Validate provider
        if config.provider.value not in self.VALID_PROVIDERS:
            self.errors.append(
                f"agents.{agent_name.value}.provider must be one of {self.VALID_PROVIDERS}, got {config.provider.value}"
            )
        
        # Validate model
        if not config.model or len(config.model) < 3:
            self.errors.append(
                f"agents.{agent_name.value}.model must be a non-empty string with at least 3 characters"
            )
        
        # Validate max_tokens
        if config.max_tokens < 100 or config.max_tokens > 128000:
            self.errors.append(
                f"agents.{agent_name.value}.max_tokens must be between 100 and 128000, got {config.max_tokens}"
            )
        
        # Validate temperature
        if not 0 <= config.temperature <= 2:
            self.errors.append(
                f"agents.{agent_name.value}.temperature must be between 0 and 2, got {config.temperature}"
            )
        
        # Validate skills
        for skill in config.skills:
            if skill not in self.VALID_SKILLS:
                self.warnings.append(
                    f"Unknown skill in {agent_name.value}: {skill}"
                )
    
    def _validate_validation_config(self, validation: Dict[str, Any]) -> None:
        """Validate validation gates configuration"""
        if not validation:
            self.warnings.append("validation section is missing")
            return
        
        required_phases = [
            "planning", "architecture", "design", "frontend_coding",
            "backend_coding", "testing"
        ]
        
        for phase in required_phases:
            if phase not in validation:
                self.warnings.append(f"validation.{phase} is missing")
                continue
            
            phase_config = validation[phase]
            
            # Validate required_artifacts
            required_artifacts = phase_config.get('required_artifacts', [])
            if not isinstance(required_artifacts, list):
                self.errors.append(
                    f"validation.{phase}.required_artifacts must be a list"
                )
            
            # Validate checks
            checks = phase_config.get('checks', [])
            if not isinstance(checks, list):
                self.errors.append(
                    f"validation.{phase}.checks must be a list"
                )
    
    def _validate_skills_config(self, skills: Dict[str, str]) -> None:
        """Validate skill paths configuration"""
        if not skills:
            self.warnings.append("skills section is missing")
            return
        
        required_paths = ["base_path", "public", "user", "examples"]
        
        for path_name in required_paths:
            if path_name not in skills:
                self.warnings.append(f"skills.{path_name} is missing")
                continue
            
            path_value = skills[path_name]
            if not isinstance(path_value, str) or not path_value.startswith('/'):
                self.warnings.append(
                    f"skills.{path_name} should be an absolute path starting with /"
                )


class ConfigurationManager:
    """
    Manages MUMMY configuration with validation and hot-reload support
    """
    
    DEFAULT_CONFIG_PATH = Path(__file__).parent.parent / "config.yaml"
    
    def __init__(self, config_path: Optional[Path] = None):
        """
        Initialize configuration manager
        
        Args:
            config_path: Path to configuration file
        """
        self.config_path = config_path or self.DEFAULT_CONFIG_PATH
        self._config: Optional[Config] = None
        self._validator = ConfigurationValidator()
        self._logger = get_logger()
        self._load_config()
    
    def _load_config(self) -> None:
        """Load configuration from file"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config_dict = yaml.safe_load(f)
            
            self._config = self._parse_config_dict(config_dict)
            
            # Validate configuration
            result = self._validator.validate_config(self._config)
            
            if result.is_failure:
                raise ValidationException(
                    f"Configuration validation failed: {result.error}",
                    self._validator.errors
                )
            
            self._logger.info(
                LogCategory.CONFIG,
                f"Configuration loaded successfully from {self.config_path}"
            )
        
        except FileNotFoundError:
            raise ConfigurationException(
                f"Configuration file not found: {self.config_path}"
            )
        except yaml.YAMLError as e:
            raise ConfigurationException(
                f"Invalid YAML in configuration file: {e}"
            )
        except Exception as e:
            raise ConfigurationException(
                f"Failed to load configuration: {e}"
            )
    
    def _parse_config_dict(self, config_dict: Dict[str, Any]) -> Config:
        """Parse configuration dictionary into Config object"""
        # Parse system config
        system_dict = config_dict.get('system', {})
        system = SystemConfig(
            max_fix_iterations=system_dict.get('max_fix_iterations', 3),
            confidence_threshold=system_dict.get('confidence_threshold', 0.7),
            timeout_per_phase=system_dict.get('timeout_per_phase', 600),
            max_phase_retries=system_dict.get('max_phase_retries', 2),
            phase_retry_delay=system_dict.get('phase_retry_delay', 5),
            enable_parallel_execution=system_dict.get('enable_parallel_execution', False),
            enable_streaming=system_dict.get('enable_streaming', False)
        )
        
        # Parse agent configs
        agents_dict = config_dict.get('agents', {})
        agents: Dict[AgentName, AgentConfig] = {}
        
        for agent_name_str, agent_dict in agents_dict.items():
            try:
                agent_name = AgentName(agent_name_str)
                agents[agent_name] = AgentConfig(
                    provider=ProviderName(agent_dict.get('provider', 'openrouter')),
                    model=agent_dict.get('model', ''),
                    max_tokens=agent_dict.get('max_tokens', 4000),
                    temperature=agent_dict.get('temperature', 0.2),
                    skills=agent_dict.get('skills', []),
                    timeout=agent_dict.get('timeout')
                )
            except ValueError:
                self._logger.warning(
                    LogCategory.CONFIG,
                    f"Unknown agent name: {agent_name_str}"
                )
        
        # Parse validation config
        validation = config_dict.get('validation', {})
        
        # Parse skills config
        skills = config_dict.get('skills', {})
        
        return Config(
            version=config_dict.get('version', '1.0.0'),
            system=system,
            agents=agents,
            validation=validation,
            skills=skills
        )
    
    @property
    def config(self) -> Config:
        """Get current configuration"""
        if self._config is None:
            self._load_config()
        return self._config
    
    def reload(self) -> None:
        """Reload configuration from file"""
        self._logger.info(LogCategory.CONFIG, "Reloading configuration...")
        self._load_config()
    
    def get_agent_config(self, agent_name: AgentName) -> Optional[AgentConfig]:
        """
        Get configuration for a specific agent
        
        Args:
            agent_name: Name of the agent
            
        Returns:
            Agent configuration or None if not found
        """
        return self.config.agents.get(agent_name)
    
    def get_system_config(self) -> SystemConfig:
        """Get system configuration"""
        return self.config.system
    
    def update_agent_config(
        self,
        agent_name: AgentName,
        updates: Dict[str, Any]
    ) -> None:
        """
        Update configuration for a specific agent
        
        Args:
            agent_name: Name of the agent
            updates: Dictionary of fields to update
        """
        if agent_name not in self.config.agents:
            raise ConfigurationException(
                f"Agent not found: {agent_name.value}"
            )
        
        agent_config = self.config.agents[agent_name]
        
        for key, value in updates.items():
            if hasattr(agent_config, key):
                setattr(agent_config, key, value)
        
        self._logger.info(
            LogCategory.CONFIG,
            f"Updated configuration for agent: {agent_name.value}",
            agent=agent_name,
            updates=updates
        )
    
    def save_config(self, output_path: Optional[Path] = None) -> None:
        """
        Save current configuration to file
        
        Args:
            output_path: Path to save to (default: original config path)
        """
        output_path = output_path or self.config_path
        
        # Convert to dictionary
        config_dict = {
            'version': self.config.version,
            'system': asdict(self.config.system),
            'agents': {
                agent_name.value: asdict(agent_config)
                for agent_name, agent_config in self.config.agents.items()
            },
            'validation': self.config.validation,
            'skills': self.config.skills
        }
        
        # Write to file
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            yaml.dump(config_dict, f, default_flow_style=False, sort_keys=False)
        
        self._logger.info(
            LogCategory.CONFIG,
            f"Configuration saved to {output_path}"
        )
    
    def validate_environment(self) -> Tuple[bool, List[str], List[str]]:
        """
        Validate environment variables
        
        Returns:
            Tuple of (is_valid, errors, warnings)
        """
        errors = []
        warnings = []
        
        # Check for at least one API key
        api_keys = [
            "ANTHROPIC_API_KEY",
            "OPENAI_API_KEY",
            "OPENROUTER_API_KEY"
        ]
        
        has_any_key = any(os.getenv(key) for key in api_keys)
        if not has_any_key:
            errors.append(
                "At least one API key must be set (ANTHROPIC_API_KEY, OPENAI_API_KEY, or OPENROUTER_API_KEY)"
            )
        
        # Validate API key formats
        for key in api_keys:
            value = os.getenv(key)
            if value and not self._validate_api_key_format(value):
                errors.append(f"{key} has invalid format")
        
        # Check for agent-specific keys
        agent_keys = [
            "OPENROUTER_PLANNER_KEY", "OPENROUTER_ARCHITECTURE_KEY",
            "OPENROUTER_DESIGN_RESEARCH_KEY",
            "OPENROUTER_FRONTEND_CODING_KEY", "OPENROUTER_BACKEND_CODING_KEY",
            "OPENROUTER_CODE_VALIDATOR_KEY",
            "OPENROUTER_TESTING_KEY", "OPENROUTER_BUG_ANALYSIS_KEY",
            "OPENROUTER_FIX_PLANNER_KEY", "OPENROUTER_FIXER_KEY",
            "OPENROUTER_VERIFIER_KEY"
        ]
        
        for key in agent_keys:
            value = os.getenv(key)
            if value and not self._validate_api_key_format(value):
                warnings.append(f"{key} has invalid format")
        
        return len(errors) == 0, errors, warnings
    
    def _validate_api_key_format(self, key: str) -> bool:
        """
        Validate API key format.
        
        Supports various API key formats:
        - OpenAI: sk-... (alphanumeric with hyphens and underscores)
        - Anthropic: sk-ant-... (alphanumeric with hyphens)
        - OpenRouter: sk-or-... (may contain various characters)
        - Generic keys: alphanumeric with common special chars (.+-_)
        
        The validation is intentionally permissive to avoid false negatives
        while still catching obviously invalid keys.
        """
        if not key or len(key) < 10:
            return False
        
        # Check for obviously invalid characters (control chars, whitespace)
        # API keys should not contain control characters or whitespace
        if any(c.isspace() or ord(c) < 32 for c in key):
            return False
        
        # Allow common API key characters:
        # - Alphanumeric: a-zA-Z0-9
        # - Hyphens: -
        # - Underscores: _
        # - Dots: . (used in some JWT-based keys)
        # - Plus: + (used in some encoded keys)
        # - Equals: = (used in base64 encoded keys)
        # - Forward slash: / (used in some API keys)
        # Common patterns:
        # - sk-... (OpenAI style)
        # - sk-or-... (OpenRouter)
        # - sk-ant-... (Anthropic)
        # - Base64 encoded keys
        
        # Permissive pattern that allows most common API key characters
        return bool(re.match(r'^[a-zA-Z0-9._\-+/=]+$', key))


# Global configuration manager instance
_config_manager: Optional[ConfigurationManager] = None


def get_config_manager() -> ConfigurationManager:
    """
    Get the global configuration manager instance
    
    Returns:
        ConfigurationManager instance
    """
    global _config_manager
    if _config_manager is None:
        _config_manager = ConfigurationManager()
    return _config_manager


def get_config() -> Config:
    """
    Get the current configuration
    
    Returns:
        Config object
    """
    return get_config_manager().config


def configure_mummy(
    config_path: Optional[Path] = None,
    log_level: Optional[str] = None
) -> ConfigurationManager:
    """
    Configure MUMMY with custom settings
    
    Args:
        config_path: Path to configuration file
        log_level: Log level (DEBUG, INFO, WARNING, ERROR)
        
    Returns:
        ConfigurationManager instance
    """
    global _config_manager
    _config_manager = ConfigurationManager(config_path)
    
    # Validate environment
    is_valid, errors, warnings = _config_manager.validate_environment()
    
    if not is_valid:
        raise ConfigurationException(
            f"Environment validation failed: {'; '.join(errors)}"
        )
    
    if warnings:
        for warning in warnings:
            _config_manager._logger.warning(LogCategory.CONFIG, warning)
    
    return _config_manager
