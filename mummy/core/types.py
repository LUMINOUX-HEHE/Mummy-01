"""
Core Type Definitions for MUMMY
Provides comprehensive type safety across the entire system
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import (
    Any, Callable, Dict, Generic, List, Optional, Protocol, 
    Set, TypeVar, Union, runtime_checkable
)
from datetime import datetime
from pathlib import Path


# ============================================================================
# Workflow Types
# ============================================================================

class WorkflowState(str, Enum):
    """
    Workflow state enumeration with type safety.
    
    EDGE CASE FIX: Unified states that were previously inconsistent between
    workflow_manager.py and core/workflow.py. All states are now consolidated here.
    
    States from old workflow_manager.py:
    - REQUIREMENT_ANALYSIS (was missing in core/workflow.py)
    - COMPETITIVE_RESEARCH (was missing in core/workflow.py)
    
    States from old core/workflow.py:
    - CANCELLED (was missing in workflow_manager.py)
    
    New states:
    - CODE_VALIDATION (validates generated code before testing)
    """
    IDLE = "idle"
    PLANNING = "planning"
    REQUIREMENT_ANALYSIS = "requirement_analysis"
    COMPETITIVE_RESEARCH = "competitive_research"
    ARCHITECTURE = "architecture"
    SEARCH_ARCHITECTURE = "search_architecture"
    DESIGN_RESEARCH = "design_research"
    BACKEND_CODING = "backend_coding"
    FRONTEND_CODING = "frontend_coding"
    CODE_VALIDATION = "code_validation"  # Validate generated code before testing
    TESTING = "testing"
    BUG_ANALYSIS = "bug_analysis"
    FIX_PLANNING = "fix_planning"
    FIXING = "fixing"
    VERIFICATION = "verification"
    COMPLETE = "complete"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AgentName(str, Enum):
    """Valid agent names with type safety"""
    PLANNER = "planner"
    ARCHITECTURE = "architecture"
    DESIGN_RESEARCH = "design_research"
    FRONTEND_CODING = "frontend_coding"
    BACKEND_CODING = "backend_coding"
    CODE_VALIDATOR = "code_validator"  # NEW: Validates generated code files
    TESTING = "testing"
    BUG_ANALYSIS = "bug_analysis"
    FIX_PLANNER = "fix_planner"
    FIXER = "fixer"
    VERIFIER = "verifier"


class ProviderName(str, Enum):
    """Valid AI provider names"""
    ANTHROPIC = "anthropic"
    OPENAI = "openai"
    OPENROUTER = "openrouter"
    NVIDIA = "nvidia"


# ============================================================================
# Result Types
# ============================================================================

T = TypeVar('T')


@dataclass(frozen=True)
class Result(Generic[T]):
    """
    A type-safe result wrapper that can represent success or failure.
    This is a functional programming pattern for error handling.
    """
    value: Optional[T] = None
    error: Optional[str] = None
    
    @property
    def is_success(self) -> bool:
        """Check if result is successful"""
        return self.error is None
    
    @property
    def is_failure(self) -> bool:
        """Check if result is a failure"""
        return self.error is not None
    
    @classmethod
    def success(cls, value: T) -> Result[T]:
        """Create a successful result"""
        return cls(value=value, error=None)
    
    @classmethod
    def failure(cls, error: str) -> Result[T]:
        """Create a failed result"""
        return cls(value=None, error=error)
    
    def unwrap(self) -> T:
        """Unwrap the value, raising an exception if failed"""
        if self.is_failure:
            raise RuntimeError(f"Attempted to unwrap failed result: {self.error}")
        return self.value  # type: ignore
    
    def unwrap_or(self, default: T) -> T:
        """Unwrap the value or return default if failed"""
        return self.value if self.is_success else default
    
    def map(self, func: Callable[[T], Any]) -> Result[Any]:
        """Transform the value if successful"""
        if self.is_success:
            try:
                return Result.success(func(self.value))  # type: ignore
            except Exception as e:
                return Result.failure(str(e))
        return self


# ============================================================================
# Configuration Types
# ============================================================================

@dataclass
class AgentConfig:
    """Configuration for a single agent"""
    provider: ProviderName
    model: str
    max_tokens: int
    temperature: float
    skills: List[str] = field(default_factory=list)
    timeout: Optional[int] = None


@dataclass
class SystemConfig:
    """System-wide configuration"""
    max_fix_iterations: int
    confidence_threshold: float
    timeout_per_phase: int
    max_phase_retries: int = 2
    phase_retry_delay: int = 5
    enable_parallel_execution: bool = False
    enable_streaming: bool = False


@dataclass
class Config:
    """Complete MUMMY configuration"""
    version: str = "1.0.0"
    system: SystemConfig = field(default_factory=SystemConfig)
    agents: Dict[AgentName, AgentConfig] = field(default_factory=dict)
    validation: Dict[str, Any] = field(default_factory=dict)
    skills: Dict[str, str] = field(default_factory=dict)


# ============================================================================
# Artifact Types
# ============================================================================

@dataclass
class ArtifactMetadata:
    """Metadata for an artifact"""
    path: str
    type: str
    size: int
    created_at: datetime
    updated_at: datetime
    checksum: str
    tags: Set[str] = field(default_factory=set)


@dataclass
class Artifact:
    """Represents an artifact with its content and metadata"""
    path: str
    content: str
    metadata: ArtifactMetadata


# ============================================================================
# AI Interface Types
# ============================================================================

@dataclass
class TokenUsage:
    """Token usage statistics"""
    input_tokens: int
    output_tokens: int
    total_tokens: int
    
    @property
    def cost_estimate(self) -> float:
        """Estimate cost based on token usage (placeholder)"""
        # This would be provider-specific
        return (self.input_tokens * 0.000003) + (self.output_tokens * 0.000015)


@dataclass
class AIResponse:
    """Response from an AI provider"""
    content: str
    model: str
    provider: ProviderName
    usage: TokenUsage
    cached: bool = False
    latency_ms: Optional[int] = None


@dataclass
class AIRequest:
    """Request to an AI provider"""
    system_prompt: str
    user_message: str
    model: str
    provider: ProviderName
    max_tokens: int
    temperature: float
    agent_name: Optional[AgentName] = None
    timeout: Optional[int] = None


# ============================================================================
# Workflow Types
# ============================================================================

@dataclass
class PhaseResult:
    """Result of a workflow phase execution"""
    phase_name: str
    success: bool
    duration_seconds: float
    artifacts_created: List[str] = field(default_factory=list)
    error: Optional[str] = None
    retry_count: int = 0


@dataclass
class WorkflowMetrics:
    """Metrics collected during workflow execution"""
    phase_durations: Dict[str, float] = field(default_factory=dict)
    api_call_counts: Dict[str, int] = field(default_factory=dict)
    error_counts: Dict[str, int] = field(default_factory=dict)
    token_usage: Dict[str, TokenUsage] = field(default_factory=dict)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    
    @property
    def total_duration(self) -> Optional[float]:
        """Total workflow duration in seconds"""
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return None
    
    @property
    def total_tokens(self) -> int:
        """Total tokens used across all providers"""
        return sum(usage.total_tokens for usage in self.token_usage.values())


@dataclass
class WorkflowResult:
    """Final result of workflow execution"""
    status: WorkflowState
    project_root: Path
    fix_iterations: int
    state_history: List[Dict[str, Any]] = field(default_factory=list)
    metrics: WorkflowMetrics = field(default_factory=WorkflowMetrics)
    error: Optional[str] = None


# ============================================================================
# Skills Types
# ============================================================================

class LearningStatus(str, Enum):
    """Status of skill learning"""
    NOT_LEARNED = "not_learned"
    LEARNING = "learning"
    LEARNED = "learned"
    NEEDS_REVIEW = "needs_review"
    MASTERED = "mastered"


class LearningSource(Enum):
    """Source of skill learning"""
    TASK_CONTEXT = "task_context"
    MANUAL = "manual"
    RECOMMENDATION = "recommendation"
    FEEDBACK = "feedback"
    AUTO_DISCOVERY = "auto_discovery"


@dataclass
class Skill:
    """Represents a single skill"""
    id: str
    name: str
    description: str
    category: str
    risk: str = "low"
    source: str = "internal"
    path: Optional[str] = None


@dataclass
class LearnedSkill:
    """A skill that has been loaded with its content"""
    skill: Skill
    content: str
    learned_at: datetime


@dataclass
class SkillScore:
    """A skill with its relevance score"""
    skill: Skill
    score: float
    matched_contexts: Set[str] = field(default_factory=set)


# ============================================================================
# Design Types
# ============================================================================

@dataclass
class ColorPalette:
    """Represents a color palette"""
    primary: str
    secondary: str
    accent: str
    background: str
    text: str
    additional: List[str] = field(default_factory=list)


@dataclass
class Typography:
    """Represents typography settings"""
    primary_font: str
    secondary_font: Optional[str] = None
    font_sizes: Dict[str, str] = field(default_factory=dict)
    line_heights: Dict[str, str] = field(default_factory=dict)


@dataclass
class DesignCandidate:
    """Represents a design candidate from scraping"""
    id: str
    title: str
    description: str
    source: str
    url: str
    thumbnail_url: str
    image_url: str
    designer_name: str
    designer_url: str
    likes: int
    views: int
    tags: List[str] = field(default_factory=list)
    color_palette: Optional[ColorPalette] = None
    typography: Optional[Typography] = None
    suitability_score: float = 0.0


# ============================================================================
# Progress Types
# ============================================================================

@dataclass
class ProgressUpdate:
    """Progress update for workflow execution"""
    workflow_id: str
    current_phase: WorkflowState
    phase_progress: float  # 0.0 to 1.0
    overall_progress: float  # 0.0 to 1.0
    message: str
    timestamp: datetime = field(default_factory=datetime.now)


# ============================================================================
# Protocol Types
# ============================================================================

@runtime_checkable
class ProgressCallback(Protocol):
    """Protocol for progress callbacks"""
    def __call__(self, update: ProgressUpdate) -> None:
        """Handle progress update"""
        ...


@runtime_checkable
class Validator(Protocol):
    """Protocol for artifact validators"""
    def validate(self, content: str) -> Result[bool]:
        """Validate content"""
        ...


@runtime_checkable
class CacheProvider(Protocol):
    """Protocol for cache providers"""
    def get(self, key: str) -> Optional[Any]:
        """Get value from cache"""
        ...
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Set value in cache"""
        ...
    
    def delete(self, key: str) -> bool:
        """Delete value from cache"""
        ...
    
    def clear(self) -> None:
        """Clear all cache entries"""
        ...


# ============================================================================
# Exception Types
# ============================================================================

class MummyException(Exception):
    """Base exception for MUMMY"""
    pass


class WorkflowException(MummyException):
    """Exception raised during workflow execution"""
    def __init__(self, message: str, phase: Optional[WorkflowState] = None):
        super().__init__(message)
        self.phase = phase


class ArtifactException(MummyException):
    """Exception raised during artifact operations"""
    pass


class AIException(MummyException):
    """Exception raised during AI operations"""
    def __init__(self, message: str, provider: Optional[ProviderName] = None):
        super().__init__(message)
        self.provider = provider


class ConfigurationException(MummyException):
    """Exception raised during configuration operations"""
    pass


class SkillsException(MummyException):
    """Exception raised during skills operations"""
    pass


class ValidationException(MummyException):
    """Exception raised during validation"""
    def __init__(self, message: str, errors: List[str]):
        super().__init__(message)
        self.errors = errors


# ============================================================================
# Utility Types
# ============================================================================

JSONValue = Union[str, int, float, bool, None, Dict[str, Any], List[Any]]
JSONObject = Dict[str, JSONValue]
JSONArray = List[JSONValue]

FilePath = Union[str, Path]
AgentInputs = Dict[str, str]
ContextSet = Set[str]
