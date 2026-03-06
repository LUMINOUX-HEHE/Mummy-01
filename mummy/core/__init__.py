"""
MUMMY Core Module
Provides foundational infrastructure for the Multi-Agent Autonomous Software Factory

This module includes:
- Type definitions and data structures
- Logging infrastructure
- Caching system
- Configuration management
"""

from .types import (
    # Enums
    WorkflowState,
    AgentName,
    ProviderName,
    
    # Result types
    Result,
    
    # Configuration types
    AgentConfig,
    SystemConfig,
    Config,
    
    # Artifact types
    ArtifactMetadata,
    Artifact,
    
    # AI types
    TokenUsage,
    AIResponse,
    AIRequest,
    
    # Workflow types
    PhaseResult,
    WorkflowMetrics,
    WorkflowResult,
    
    # Skills types
    Skill,
    LearnedSkill,
    SkillScore,
    LearningStatus,
    LearningSource,
    
    # Design types
    ColorPalette,
    Typography,
    DesignCandidate,
    
    # Progress types
    ProgressUpdate,
    
    # Protocols
    ProgressCallback,
    Validator,
    CacheProvider,
    
    # Exceptions
    MummyException,
    WorkflowException,
    ArtifactException,
    AIException,
    ConfigurationException,
    SkillsException,
    ValidationException,
    
    # Utility types
    JSONValue,
    JSONObject,
    JSONArray,
    FilePath,
    AgentInputs,
    ContextSet,
)

from .logging import (
    # Enums
    LogLevel,
    LogCategory,
    
    # Classes
    MummyLogger,
    ColoredFormatter,
    StructuredFormatter,
    LogEntry,
    get_logger,
    configure_logger,
)

from .cache import (
    CacheEntry,
    CacheBackend,
    MemoryCacheBackend,
    DiskCacheBackend,
    HybridCache,
    generate_cache_key,
    get_cache,
    configure_cache,
)

from .project_validator import (
    MistakeSeverity,
    MistakeReport,
    ProjectValidationResult,
    ProjectValidator,
    validate_project,
)

from .project_auto_fixer import (
    FixResult as AutoFixResult,
    ProjectAutoFixer,
    auto_fix_project,
)

from .config import (
    ConfigurationValidator,
    ConfigurationManager,
    get_config_manager,
    get_config,
    configure_mummy,
)

# V2 Production-grade modules
from .workflow import (
    WorkflowEngine,
    PhaseExecutor,
    PhaseConfig,
    PhaseContext,
    PhasePriority,
)

from .ai_interface_v2 import (
    AIInterfaceV2,
    AIProvider,
    AnthropicProvider,
    OpenAIProvider,
    OpenRouterProvider,
    ModelConfig,
    ConnectionPoolConfig,
    ModelCapability,
    get_ai_interface_v2,
)

from .skills_manager_v2 import (
    SkillsManagerV2,
    SkillRepository,
    FileSystemSkillRepository,
    SkillsCache,
    ContextDetector,
    SkillLoadingStrategy,
    SkillIndexEntry,
    SkillCacheEntry,
    get_skills_manager_v2,
    LearningStatus,
    LearningSource,
)

from .skill_learning import (
    SkillLearningEngine,
    SkillLearningRecord,
    LearningMetrics,
    AgentSkillProfile,
    get_skill_learning_engine,
)

from .artifact_manager_v2 import (
    ArtifactManagerV2,
    ArtifactStorage,
    FileSystemStorage,
    ArtifactIndex,
    ArtifactConfig,
    ArtifactIndexEntry,
    CompressionType,
    EncryptionType,
    DefaultValidators,
    get_artifact_manager_v2,
)

# Optimized workflow orchestrator (replaces deprecated workflow_manager.py)
from .workflow_orchestrator import (
    WorkflowOrchestrator,
    WorkflowConfig,
    PhaseExecutor,
    PhaseConfig,
    PhaseContext,
    PhasePriority,
    PhaseExecutionResult,
    ExecutionMode,
    get_orchestrator,
    reset_orchestrator,
)

# Optimized skills caching system
from .skills_cache import (
    LRUCache,
    SkillsCache,
    CacheEntry,
    CacheStats,
    get_skills_cache,
    reset_skills_cache,
)

from .file_fixer import (
    FileFixer,
    FileEdit,
    FixResult,
    FileBackup,
    EditType,
    FileFixerException,
    create_fixer,
)

from .codebase_fixer import (
    CodebaseFixer,
    FixAttempt,
    FIXER_SYSTEM_PROMPT,
    get_fixer_tools,
)

__all__ = [
    # Types
    'WorkflowState',
    'AgentName',
    'ProviderName',
    'LogLevel',
    'LogCategory',
    'Result',
    'AgentConfig',
    'SystemConfig',
    'Config',
    'ArtifactMetadata',
    'Artifact',
    'TokenUsage',
    'AIResponse',
    'AIRequest',
    'PhaseResult',
    'WorkflowMetrics',
    'WorkflowResult',
    'Skill',
    'LearnedSkill',
    'SkillScore',
    'LearningStatus',
    'LearningSource',
    'ColorPalette',
    'Typography',
    'DesignCandidate',
    'ProgressUpdate',
    'ProgressCallback',
    'Validator',
    'CacheProvider',
    'MummyException',
    'WorkflowException',
    'ArtifactException',
    'AIException',
    'ConfigurationException',
    'SkillsException',
    'ValidationException',
    'JSONValue',
    'JSONObject',
    'JSONArray',
    'FilePath',
    'AgentInputs',
    'ContextSet',
    
    # Logging
    'MummyLogger',
    'ColoredFormatter',
    'StructuredFormatter',
    'LogEntry',
    'get_logger',
    'configure_logger',
    
    # Cache
    'CacheEntry',
    'CacheBackend',
    'MemoryCacheBackend',
    'DiskCacheBackend',
    'HybridCache',
    'generate_cache_key',
    'get_cache',
    'configure_cache',
    
    # Config
    'ConfigurationValidator',
    'ConfigurationManager',
    'get_config_manager',
    'get_config',
    'configure_mummy',
    
    # V2 Production-grade modules
    'WorkflowEngine',
    'PhaseExecutor',
    'PhaseConfig',
    'PhaseContext',
    'PhasePriority',
    'AIInterfaceV2',
    'AIProvider',
    'AnthropicProvider',
    'OpenAIProvider',
    'OpenRouterProvider',
    'ModelConfig',
    'ConnectionPoolConfig',
    'ModelCapability',
    'SkillsManagerV2',
    'SkillRepository',
    'FileSystemSkillRepository',
    'SkillsCache',
    'ContextDetector',
    'SkillLoadingStrategy',
    'SkillIndexEntry',
    'SkillCacheEntry',
    'LearningStatus',
    'LearningSource',
    'SkillLearningEngine',
    'SkillLearningRecord',
    'LearningMetrics',
    'AgentSkillProfile',
    'get_skill_learning_engine',
    'ArtifactManagerV2',
    'ArtifactStorage',
    'FileSystemStorage',
    'ArtifactIndex',
    'ArtifactConfig',
    'ArtifactIndexEntry',
    'CompressionType',
    'EncryptionType',
    'DefaultValidators',
    'get_ai_interface_v2',
    'get_skills_manager_v2',
    'get_artifact_manager_v2',
    
    # File Fixer
    'FileFixer',
    'FileEdit',
    'FixResult',
    'FileBackup',
    'EditType',
    'FileFixerException',
    'create_fixer',
    
    # Codebase Fixer (real file access for LLM fixer agent)
    'CodebaseFixer',
    'FixAttempt',
    'FIXER_SYSTEM_PROMPT',
    'get_fixer_tools',
]

__version__ = "2.0.0"
__author__ = "MUMMY Team"
