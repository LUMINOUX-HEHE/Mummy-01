"""
Configuration Validator for MUMMY
Validates configuration values and environment variables
"""

import os
import re
from typing import Dict, Any, List, Tuple, Optional
from pathlib import Path


# Verified working models as of Feb 2026
VERIFIED_MODELS = {
    "openrouter": [
        "meta-llama/llama-3.3-70b-instruct:free",
        "nousresearch/hermes-3-405b-instruct:free",
        "microsoft/phi-3-mini-128k-instruct:free",
    ],
    "nvidia": [
        "meta/llama-3.1-405b-instruct",
        "z-ai/glm4.7",
        "z-ai/glm5",
        "deepseek-ai/deepseek-r1",
    ],
    "openai": [
        "gpt-4o",
        "gpt-4o-mini",
        "gpt-4-turbo",
        "gpt-3.5-turbo",
    ],
    "anthropic": [
        "claude-3-5-sonnet-20240620",
        "claude-3-opus-20240229",
        "claude-3-haiku-20240307",
    ],
    "modal": [
        "zai-org/GLM-5-FP8",
    ],
}

# Deprecated/invalid models that should be avoided
DEPRECATED_MODELS = {
    "openrouter": [
        "qwen/qwen-2.5-7b-instruct:free",  # 404 No endpoints found
        "google/gemma-3-27b-it:free",  # Rate limited upstream
        "meta-llama/llama-3.2-3b-instruct:free",  # Rate limited upstream
        "google/gemini-2.0-flash-exp:free",  # Discontinued
        "liquid/lfm2.5-1.2b-instruct:free",  # Discontinued
    ],
}


class ConfigurationValidator:
    """Validates MUMMY configuration files and environment variables"""
    
    # Valid providers
    VALID_PROVIDERS = ["anthropic", "openai", "openrouter", "modal", "nvidia"]
    
    # Valid agent names
    VALID_AGENTS = [
        "planner", "requirement_analyst", "competitive_researcher", "architecture",
        "design_research", "backend_coding", "frontend_coding", "code_validator",
        "coding", "testing", "bug_analysis", "fix_planner", "fixer", "verifier",
        "error_analyzer", "gitignore_generator", "knowledge_harvester", "readme_generator"
    ]
    
    # Valid skills
    VALID_SKILLS = [
        "docx", "web_search", "web_fetch", "frontend-design", "bash_tool",
        "str_replace", "python_tool", "file_tool"
    ]
    
    def __init__(self):
        self.errors: List[str] = []
        self.warnings: List[str] = []
    
    def validate_config(self, config: Dict[str, Any]) -> Tuple[bool, List[str], List[str]]:
        """
        Validate the entire configuration
        
        Args:
            config: Configuration dictionary
            
        Returns:
            Tuple of (is_valid, errors, warnings)
        """
        self.errors = []
        self.warnings = []
        
        # Validate system settings
        self._validate_system_settings(config.get('system', {}))
        
        # Validate agent configurations
        self._validate_agents(config.get('agents', {}))
        
        # Validate validation gates
        self._validate_validation_gates(config.get('validation', {}))
        
        # Validate skill paths
        self._validate_skill_paths(config.get('skills', {}))
        
        return len(self.errors) == 0, self.errors, self.warnings
    
    def _validate_system_settings(self, system: Dict[str, Any]):
        """Validate system settings"""
        # Validate max_fix_iterations
        max_fix = system.get('max_fix_iterations')
        if max_fix is None:
            self.errors.append("system.max_fix_iterations is required")
        elif not isinstance(max_fix, int) or max_fix < 1 or max_fix > 20:
            self.errors.append("system.max_fix_iterations must be an integer between 1 and 20")
        
        # Validate confidence_threshold
        confidence = system.get('confidence_threshold')
        if confidence is None:
            self.errors.append("system.confidence_threshold is required")
        elif not isinstance(confidence, (int, float)) or confidence < 0 or confidence > 1:
            self.errors.append("system.confidence_threshold must be a number between 0 and 1")
        
        # Validate timeout_per_phase
        timeout = system.get('timeout_per_phase')
        if timeout is None:
            self.warnings.append("system.timeout_per_phase is not set, using default 600s")
        elif not isinstance(timeout, (int, float)) or timeout < 10 or timeout > 3600:
            self.errors.append("system.timeout_per_phase must be a number between 10 and 3600 seconds")
    
    def _validate_agents(self, agents: Dict[str, Any]):
        """Validate agent configurations"""
        if not agents:
            self.errors.append("agents section is required")
            return
        
        for agent_name, agent_config in agents.items():
            if agent_name not in self.VALID_AGENTS:
                self.warnings.append(f"Unknown agent: {agent_name}")
            
            # Validate provider
            provider = agent_config.get('provider')
            if not provider:
                self.errors.append(f"agents.{agent_name}.provider is required")
            elif provider not in self.VALID_PROVIDERS:
                self.errors.append(f"agents.{agent_name}.provider must be one of {self.VALID_PROVIDERS}")
            
            # Validate model
            model = agent_config.get('model')
            if not model:
                self.errors.append(f"agents.{agent_name}.model is required")
            elif not isinstance(model, str) or len(model) < 3:
                self.errors.append(f"agents.{agent_name}.model must be a non-empty string")
            else:
                # Check for deprecated models
                if provider in DEPRECATED_MODELS:
                    if model in DEPRECATED_MODELS[provider]:
                        self.warnings.append(
                            f"agents.{agent_name}.model '{model}' is deprecated or known to have issues. "
                            f"Consider using one of: {VERIFIED_MODELS.get(provider, [])}"
                        )
                # Check if model is in verified list (informational)
                if provider in VERIFIED_MODELS:
                    if model not in VERIFIED_MODELS[provider]:
                        self.warnings.append(
                            f"agents.{agent_name}.model '{model}' is not in the verified models list for {provider}. "
                            f"Verified models: {VERIFIED_MODELS[provider]}"
                        )
            
            # Validate max_tokens
            max_tokens = agent_config.get('max_tokens')
            if max_tokens is None:
                self.errors.append(f"agents.{agent_name}.max_tokens is required")
            elif not isinstance(max_tokens, int) or max_tokens < 100 or max_tokens > 128000:
                self.errors.append(f"agents.{agent_name}.max_tokens must be an integer between 100 and 128000")
            
            # Validate temperature
            temperature = agent_config.get('temperature')
            if temperature is None:
                self.errors.append(f"agents.{agent_name}.temperature is required")
            elif not isinstance(temperature, (int, float)) or temperature < 0 or temperature > 2:
                self.errors.append(f"agents.{agent_name}.temperature must be a number between 0 and 2")
            
            # Validate skills
            skills = agent_config.get('skills', [])
            if not isinstance(skills, list):
                self.errors.append(f"agents.{agent_name}.skills must be a list")
            else:
                for skill in skills:
                    if skill not in self.VALID_SKILLS:
                        self.warnings.append(f"Unknown skill in {agent_name}: {skill}")
    
    def _validate_validation_gates(self, validation: Dict[str, Any]):
        """Validate validation gates configuration"""
        if not validation:
            self.warnings.append("validation section is missing")
            return
        
        required_phases = ["planning", "architecture", "design", "frontend_coding", 
                          "backend_coding", "testing"]
        
        for phase in required_phases:
            if phase not in validation:
                self.warnings.append(f"validation.{phase} is missing")
                continue
            
            phase_config = validation[phase]
            
            # Validate required_artifacts
            required_artifacts = phase_config.get('required_artifacts', [])
            if not isinstance(required_artifacts, list):
                self.errors.append(f"validation.{phase}.required_artifacts must be a list")
            
            # Validate checks
            checks = phase_config.get('checks', [])
            if not isinstance(checks, list):
                self.errors.append(f"validation.{phase}.checks must be a list")
    
    def _validate_skill_paths(self, skills: Dict[str, Any]):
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
                self.warnings.append(f"skills.{path_name} should be an absolute path")
    
    def validate_environment_variables(self) -> Tuple[bool, List[str], List[str]]:
        """
        Validate environment variables
        
        Returns:
            Tuple of (is_valid, errors, warnings)
        """
        self.errors = []
        self.warnings = []
        
        # Check for at least one API key
        api_keys = [
            "ANTHROPIC_API_KEY",
            "OPENAI_API_KEY",
            "OPENROUTER_API_KEY"
        ]
        
        has_any_key = any(os.getenv(key) for key in api_keys)
        if not has_any_key:
            self.errors.append("At least one API key must be set (ANTHROPIC_API_KEY, OPENAI_API_KEY, or OPENROUTER_API_KEY)")
        
        # Validate API key formats
        for key in api_keys:
            value = os.getenv(key)
            if value:
                if not self._validate_api_key_format(value):
                    self.errors.append(f"{key} has invalid format")
        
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
                self.warnings.append(f"{key} has invalid format")
        
        return len(self.errors) == 0, self.errors, self.warnings
    
    def _validate_api_key_format(self, key: str) -> bool:
        """Validate API key format"""
        if not key or len(key) < 10:
            return False
        # Basic check: should contain alphanumeric characters and possibly hyphens/underscores
        return bool(re.match(r'^[a-zA-Z0-9_-]+$', key))


def validate_config_file(config_path: str) -> Tuple[bool, List[str], List[str]]:
    """
    Validate a configuration file
    
    Args:
        config_path: Path to the configuration file
        
    Returns:
        Tuple of (is_valid, errors, warnings)
    """
    import yaml
    
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
    except FileNotFoundError:
        return False, [f"Configuration file not found: {config_path}"], []
    except yaml.YAMLError as e:
        return False, [f"Invalid YAML: {str(e)}"], []
    
    validator = ConfigurationValidator()
    return validator.validate_config(config)


def validate_environment() -> Tuple[bool, List[str], List[str]]:
    """
    Validate environment variables
    
    Returns:
        Tuple of (is_valid, errors, warnings)
    """
    validator = ConfigurationValidator()
    return validator.validate_environment_variables()


def backup_config(config_path: str) -> str:
    """
    Create a backup of the configuration file (EC-CE-005)
    
    Args:
        config_path: Path to the configuration file
        
    Returns:
        Path to the backup file
    """
    import shutil
    from datetime import datetime
    
    config_file = Path(config_path)
    if not config_file.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
    
    # Create backup filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_filename = f"{config_file.stem}.{timestamp}.bak{config_file.suffix}"
    backup_path = config_file.parent / backup_filename
    
    # Copy file to backup
    shutil.copy2(config_file, backup_path)
    
    print(f"[CONFIG] Configuration backed up to: {backup_path}")
    return str(backup_path)


def restore_config(backup_path: str, config_path: str) -> bool:
    """
    Restore configuration from backup (EC-CE-005)
    
    Args:
        backup_path: Path to the backup file
        config_path: Path to restore the configuration to
        
    Returns:
        True if restore was successful
    """
    import shutil
    
    backup_file = Path(backup_path)
    config_file = Path(config_path)
    
    if not backup_file.exists():
        raise FileNotFoundError(f"Backup file not found: {backup_path}")
    
    # Create backup of current config before restoring
    if config_file.exists():
        backup_config(str(config_file))
    
    # Restore from backup
    shutil.copy2(backup_file, config_file)
    
    print(f"[CONFIG] Configuration restored from: {backup_path}")
    return True


def get_config_version(config_path: str) -> Optional[str]:
    """
    Get the version of a configuration file (EC-CE-004)
    
    Args:
        config_path: Path to the configuration file
        
    Returns:
        Version string or None if not found
    """
    import yaml
    
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        return config.get('version', '1.0.0')
    except Exception:
        return None


def list_config_backups(config_path: str) -> List[str]:
    """
    List available configuration backups (EC-CE-005)
    
    Args:
        config_path: Path to the configuration file
        
    Returns:
        List of backup file paths
    """
    config_file = Path(config_path)
    if not config_file.exists():
        return []
    
    pattern = f"{config_file.stem}.*.bak{config_file.suffix}"
    backups = sorted(config_file.parent.glob(pattern), reverse=True)
    
    return [str(b) for b in backups]


def validate_model_availability(provider: str, model: str, timeout: int = 30) -> Tuple[bool, str]:
    """
    Validate that a model is available by making a test API call.
    
    Args:
        provider: Provider name (openrouter, nvidia, openai, anthropic, modal)
        model: Model identifier
        timeout: Timeout in seconds for the test call
        
    Returns:
        Tuple of (is_available, message)
    """
    import time
    
    print(f"[VALIDATION] Testing model availability: {provider}/{model}")
    
    try:
        if provider == "openrouter":
            import openai
            api_key = os.getenv("OPENROUTER_API_KEY")
            if not api_key:
                return False, "OPENROUTER_API_KEY not set"
            
            client = openai.OpenAI(
                api_key=api_key,
                base_url="https://openrouter.ai/api/v1",
                timeout=timeout
            )
            
            start_time = time.time()
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": "Say 'OK' if you can hear me."}],
                max_tokens=10,
                timeout=timeout
            )
            elapsed = time.time() - start_time
            
            if response and response.choices:
                return True, f"Model available (response time: {elapsed:.2f}s)"
            return False, "No response from model"
            
        elif provider == "nvidia":
            import openai
            api_key = os.getenv("NVIDIA_API_KEY")
            if not api_key:
                return False, "NVIDIA_API_KEY not set"
            
            client = openai.OpenAI(
                api_key=api_key,
                base_url="https://integrate.api.nvidia.com/v1",
                timeout=timeout
            )
            
            start_time = time.time()
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": "Say 'OK' if you can hear me."}],
                max_tokens=10,
                timeout=timeout
            )
            elapsed = time.time() - start_time
            
            if response and response.choices:
                return True, f"Model available (response time: {elapsed:.2f}s)"
            return False, "No response from model"
            
        elif provider == "openai":
            import openai
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                return False, "OPENAI_API_KEY not set"
            
            client = openai.OpenAI(api_key=api_key, timeout=timeout)
            
            start_time = time.time()
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": "Say 'OK' if you can hear me."}],
                max_tokens=10
            )
            elapsed = time.time() - start_time
            
            if response and response.choices:
                return True, f"Model available (response time: {elapsed:.2f}s)"
            return False, "No response from model"
            
        elif provider == "anthropic":
            try:
                import anthropic
            except ImportError:
                return False, "anthropic package not installed"
            
            api_key = os.getenv("ANTHROPIC_API_KEY")
            if not api_key:
                return False, "ANTHROPIC_API_KEY not set"
            
            client = anthropic.Anthropic(api_key=api_key)
            
            start_time = time.time()
            response = client.messages.create(
                model=model,
                max_tokens=10,
                messages=[{"role": "user", "content": "Say 'OK' if you can hear me."}]
            )
            elapsed = time.time() - start_time
            
            if response and response.content:
                return True, f"Model available (response time: {elapsed:.2f}s)"
            return False, "No response from model"
            
        elif provider == "modal":
            import openai
            api_key = os.getenv("MODAL_API_KEY")
            if not api_key:
                return False, "MODAL_API_KEY not set"
            
            # Modal uses OpenAI-compatible API
            client = openai.OpenAI(
                api_key=api_key,
                base_url=os.getenv("MODAL_API_BASE", "https://api.modal.com/v1"),
                timeout=timeout
            )
            
            start_time = time.time()
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": "Say 'OK' if you can hear me."}],
                max_tokens=10
            )
            elapsed = time.time() - start_time
            
            if response and response.choices:
                return True, f"Model available (response time: {elapsed:.2f}s)"
            return False, "No response from model"
            
        else:
            return False, f"Unknown provider: {provider}"
            
    except Exception as e:
        error_str = str(e)
        if "404" in error_str:
            return False, f"Model not found (404): {model}"
        elif "401" in error_str or "403" in error_str:
            return False, f"Authentication failed for {provider}"
        elif "429" in error_str:
            # Rate limited but model exists
            return True, "Model exists but rate limited (429)"
        elif "504" in error_str:
            return False, "Gateway timeout (504) - model may be slow"
        else:
            return False, f"Error: {error_str}"


def validate_all_configured_models(config: Dict[str, Any], quick: bool = True) -> Dict[str, Tuple[bool, str]]:
    """
    Validate all models configured in the config file.
    
    Args:
        config: Configuration dictionary
        quick: If True, only validate unique provider/model combinations
        
    Returns:
        Dictionary mapping "provider/model" to (is_available, message) tuples
    """
    results = {}
    validated = set()  # Track already validated models
    
    agents = config.get('agents', {})
    for agent_name, agent_config in agents.items():
        provider = agent_config.get('provider')
        model = agent_config.get('model')
        
        if not provider or not model:
            continue
            
        key = f"{provider}/{model}"
        
        # Skip if already validated (for quick mode)
        if quick and key in validated:
            continue
            
        validated.add(key)
        is_available, message = validate_model_availability(provider, model)
        results[key] = (is_available, message)
        
        # Log result
        status = "✓" if is_available else "✗"
        print(f"[VALIDATION] {status} {key}: {message}")
    
    return results


def startup_validation(config_path: str = "mummy/config.yaml") -> Tuple[bool, List[str], List[str]]:
    """
    Perform comprehensive startup validation including model availability.
    
    Args:
        config_path: Path to the configuration file
        
    Returns:
        Tuple of (is_valid, errors, warnings)
    """
    import yaml
    
    errors = []
    warnings = []
    
    print("[STARTUP] Performing startup validation...")
    
    # 1. Validate configuration file
    is_valid, config_errors, config_warnings = validate_config_file(config_path)
    errors.extend(config_errors)
    warnings.extend(config_warnings)
    
    if not is_valid:
        print(f"[STARTUP] Configuration validation failed: {len(errors)} errors")
        return False, errors, warnings
    
    # 2. Validate environment variables
    env_valid, env_errors, env_warnings = validate_environment()
    errors.extend(env_errors)
    warnings.extend(env_warnings)
    
    # 3. Load config and validate model availability
    try:
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)
        
        print("[STARTUP] Validating model availability...")
        model_results = validate_all_configured_models(config, quick=True)
        
        for model_key, (is_available, message) in model_results.items():
            if not is_available:
                warnings.append(f"Model {model_key} may not be available: {message}")
                
    except Exception as e:
        warnings.append(f"Could not validate model availability: {str(e)}")
    
    # Summary
    total_errors = len(errors)
    total_warnings = len(warnings)
    
    if total_errors == 0:
        print(f"[STARTUP] Validation complete. {total_warnings} warnings.")
        return True, errors, warnings
    else:
        print(f"[STARTUP] Validation failed. {total_errors} errors, {total_warnings} warnings.")
        return False, errors, warnings
