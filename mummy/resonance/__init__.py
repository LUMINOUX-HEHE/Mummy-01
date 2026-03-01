"""
Resonance Model for Vibe Coding

A production-ready implementation of the Resonance Model that replaces naive visual
scraping with a Resonance-Aware Design Intelligence Layer.

This module provides the main ResonanceEngine class that orchestrates all phases:
1. Contextual Design Intelligence Layer
2. Emotional Intent Engine
3. Emotional-to-Design Translation System
4. Resonance Proxy Scoring System
5. Deterministic Design Output
6. Feedback Loop

No biometric hardware required. No academic research lab requirements.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .. import core
from ..core.types import Result
from ..core.logging import get_logger, LogCategory

from .contextual_intelligence import (
    ContextualIntelligenceEngine,
    ContextualIntelligence,
    create_intelligence_engine
)
from .emotional_intent import (
    EmotionalIntentEngine,
    EmotionalIntent,
    EmotionalIntentClassification,
    ProjectBrief,
    create_intent_engine,
    create_project_brief
)
from .design_translation import (
    DesignTranslationEngine,
    DesignTokenSet,
    create_translation_engine
)
from .resonance_scorer import (
    ResonanceScorer,
    ResonanceScore,
    UIGeneration,
    UIComponent,
    create_resonance_scorer
)
from .traceability import (
    TraceabilityLogger,
    TraceabilityLog,
    ComponentTraceability,
    create_traceability_logger
)
from .feedback_loop import (
    FeedbackLoop,
    FeedbackMetrics,
    UserSession,
    CollectionPeriod,
    create_feedback_loop,
    create_collection_period
)


# ============================================================================
# Configuration
# ============================================================================

@dataclass
class ResonanceConfig:
    """Configuration for the Resonance Engine"""
    # Scoring threshold
    scoring_threshold: float = 75.0
    
    # Maximum redesign iterations
    max_redesign_iterations: int = 3
    
    # Cache TTL in seconds
    cache_ttl_seconds: int = 86400
    
    # Paths
    artifacts_path: Optional[Path] = None
    token_registry_path: Optional[Path] = None
    
    # Feedback collection
    min_sessions_for_analysis: int = 100
    min_days_for_analysis: int = 7


# ============================================================================
# Main Engine
# ============================================================================

class ResonanceEngine:
    """
    Main Resonance Engine that orchestrates all phases of the Resonance Model.
    
    This engine provides a unified interface for:
    - Extracting contextual intelligence from design sources
    - Classifying emotional intent from project briefs
    - Translating emotional intent to design tokens
    - Scoring generated UI for resonance
    - Maintaining traceability throughout the process
    - Collecting feedback for continuous improvement
    """
    
    def __init__(self, config: Optional[ResonanceConfig] = None):
        """
        Initialize the Resonance Engine.
        
        Args:
            config: Optional configuration object
        """
        self._logger = get_logger()
        self._config = config or ResonanceConfig()
        
        # Initialize all phase engines
        self._contextual_engine = create_intelligence_engine(
            cache_ttl_seconds=self._config.cache_ttl_seconds
        )
        self._intent_engine = create_intent_engine()
        self._translation_engine = create_translation_engine(
            registry_path=self._config.token_registry_path
        )
        self._scorer = create_resonance_scorer(
            threshold=self._config.scoring_threshold
        )
        self._traceability_logger = create_traceability_logger(
            artifacts_path=self._config.artifacts_path
        )
        self._feedback_loop = create_feedback_loop(
            artifacts_path=self._config.artifacts_path
        )
        
        # State tracking
        self._current_project_id: Optional[str] = None
        self._current_intent: Optional[EmotionalIntent] = None
        self._current_tokens: Optional[DesignTokenSet] = None
        self._redesign_iterations: int = 0
        
        self._logger.info(
            LogCategory.WORKFLOW,
            "Resonance Engine initialized",
            scoring_threshold=self._config.scoring_threshold,
            max_iterations=self._config.max_redesign_iterations
        )
    
    def process_project_brief(
        self,
        brief: ProjectBrief,
        lock_intent: bool = True
    ) -> Result[EmotionalIntentClassification]:
        """
        Process a project brief and classify emotional intent.
        
        Args:
            brief: Project brief containing description and context
            lock_intent: Whether to lock the intent after classification
            
        Returns:
            Result containing EmotionalIntentClassification or error
        """
        try:
            self._current_project_id = brief.project_id
            
            # Classify emotional intent
            result = self._intent_engine.classify_from_brief(brief, lock=lock_intent)
            
            if result.is_success:
                self._current_intent = result.value.emotional_intent
                
                # Lock intent if requested
                if lock_intent:
                    self._traceability_logger.lock_emotional_intent(result.value)
            
            return result
            
        except Exception as e:
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Failed to process project brief: {e}",
                error=str(e)
            )
            return Result.failure(f"Project brief processing failed: {str(e)}")
    
    def extract_contextual_intelligence(
        self,
        project_brief: str,
        architecture: Optional[str] = None,
        source_url: Optional[str] = None,
        comments: Optional[List[str]] = None
    ) -> Result[ContextualIntelligence]:
        """
        Extract contextual intelligence from project brief and architecture.
        
        Args:
            project_brief: Project description text
            architecture: Optional architecture description
            source_url: Optional source URL
            comments: Optional list of comments
            
        Returns:
            Result containing ContextualIntelligence or error
        """
        return self._contextual_engine.extract_contextual_intelligence(project_brief, architecture)
    
    def get_design_tokens(
        self,
        emotional_intent: Optional[EmotionalIntent] = None,
        cultural_context: Optional[str] = None,
        industry: Optional[str] = None,
        custom_overrides: Optional[Dict[str, Any]] = None
    ) -> Result[DesignTokenSet]:
        """
        Get design tokens for the current or specified emotional intent.
        
        Args:
            emotional_intent: Optional emotional intent (uses current if not specified)
            cultural_context: Optional cultural context for overrides
            industry: Optional industry for overrides
            custom_overrides: Optional custom token overrides
            
        Returns:
            Result containing DesignTokenSet or error
        """
        try:
            intent = emotional_intent or self._current_intent
            if not intent:
                return Result.failure("No emotional intent specified or classified")
            
            result = self._translation_engine.translate_intent_to_tokens(
                intent, cultural_context, industry, custom_overrides
            )
            
            if result.is_success:
                self._current_tokens = result.value
            
            return result
            
        except Exception as e:
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Failed to get design tokens: {e}",
                error=str(e)
            )
            return Result.failure(f"Design token retrieval failed: {str(e)}")
    
    def score_ui(
        self,
        ui_components: List[UIComponent],
        emotional_intent: Optional[EmotionalIntent] = None,
        iteration: int = 1
    ) -> Result[ResonanceScore]:
        """
        Score generated UI for resonance.
        
        Args:
            ui_components: List of UI components to score
            emotional_intent: Optional emotional intent (uses current if not specified)
            iteration: Iteration number for this score
            
        Returns:
            Result containing ResonanceScore or error
        """
        try:
            intent = emotional_intent or self._current_intent
            if not intent:
                return Result.failure("No emotional intent specified or classified")
            
            if not self._current_tokens:
                return Result.failure("No design tokens available")
            
            # Create UI generation object
            ui_generation = UIGeneration(
                id=f"ui_{self._current_project_id}_{iteration}",
                project_id=self._current_project_id or "unknown",
                components=ui_components,
                emotional_intent=intent,
                design_tokens=self._current_tokens
            )
            
            # Score the UI
            result = self._scorer.score_ui(ui_generation, iteration)
            
            return result
            
        except Exception as e:
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Failed to score UI: {e}",
                error=str(e)
            )
            return Result.failure(f"UI scoring failed: {str(e)}")
    
    def create_traceability_log(
        self,
        component_traceability: List[ComponentTraceability],
        resonance_score: ResonanceScore
    ) -> Result[TraceabilityLog]:
        """
        Create complete traceability log.
        
        Args:
            component_traceability: List of component traceability records
            resonance_score: Final resonance score
            
        Returns:
            Result containing TraceabilityLog or error
        """
        try:
            if not self._current_project_id:
                return Result.failure("No project ID set")
            
            if not self._current_intent:
                return Result.failure("No emotional intent classified")
            
            if not self._current_tokens:
                return Result.failure("No design tokens available")
            
            result = self._traceability_logger.create_traceability_log(
                project_id=self._current_project_id,
                emotional_intent=self._current_intent,
                design_tokens=self._current_tokens,
                component_traceability=component_traceability,
                resonance_score=resonance_score,
                improvement_iterations=self._redesign_iterations
            )
            
            return result
            
        except Exception as e:
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Failed to create traceability log: {e}",
                error=str(e)
            )
            return Result.failure(f"Traceability log creation failed: {str(e)}")
    
    def record_user_session(self, session: UserSession) -> Result[bool]:
        """
        Record a user session for feedback analysis.
        
        Args:
            session: User session data
            
        Returns:
            Result indicating success or failure
        """
        return self._feedback_loop.record_session(session)
    
    def analyze_feedback(
        self,
        collection_period: CollectionPeriod
    ) -> Result[FeedbackMetrics]:
        """
        Analyze collected feedback and generate metrics.
        
        Args:
            collection_period: Period of data collection
            
        Returns:
            Result containing FeedbackMetrics or error
        """
        try:
            if not self._current_project_id:
                return Result.failure("No project ID set")
            
            if not self._current_intent:
                return Result.failure("No emotional intent classified")
            
            result = self._feedback_loop.analyze_feedback(
                project_id=self._current_project_id,
                emotional_intent=self._current_intent,
                collection_period=collection_period
            )
            
            return result
            
        except Exception as e:
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Failed to analyze feedback: {e}",
                error=str(e)
            )
            return Result.failure(f"Feedback analysis failed: {str(e)}")
    
    def should_redesign(self, resonance_score: ResonanceScore) -> bool:
        """
        Determine if redesign is needed based on resonance score.
        
        Args:
            resonance_score: The resonance score to evaluate
            
        Returns:
            True if redesign is needed, False otherwise
        """
        if not resonance_score.passes_threshold:
            if self._redesign_iterations < self._config.max_redesign_iterations:
                self._redesign_iterations += 1
                self._logger.info(
                    LogCategory.WORKFLOW,
                    "Redesign triggered",
                    score=resonance_score.resonance_score,
                    threshold=resonance_score.threshold,
                    iteration=self._redesign_iterations
                )
                return True
        
        return False
    
    def freeze_architecture(
        self,
        components: List[str],
        file_paths: List[str],
        frozen_by: str = "system"
    ) -> Result[bool]:
        """
        Freeze architecture before styling.
        
        Args:
            components: List of component names
            file_paths: List of file paths
            frozen_by: Who/what froze the architecture
            
        Returns:
            Result indicating success or failure
        """
        try:
            if not self._current_project_id:
                return Result.failure("No project ID set")
            
            result = self._traceability_logger.freeze_architecture(
                project_id=self._current_project_id,
                components=components,
                file_paths=file_paths,
                frozen_by=frozen_by
            )
            
            return result.map(lambda _: True)
            
        except Exception as e:
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Failed to freeze architecture: {e}",
                error=str(e)
            )
            return Result.failure(f"Architecture freeze failed: {str(e)}")
    
    def export_tokens_for_frontend(
        self,
        format: str = "css"
    ) -> Result[str]:
        """
        Export design tokens for frontend use.
        
        Args:
            format: Output format (css, scss, json, tailwind)
            
        Returns:
            Result containing formatted tokens or error
        """
        try:
            if not self._current_tokens:
                return Result.failure("No design tokens available")
            
            return self._translation_engine.get_token_for_frontend(
                self._current_tokens, format
            )
            
        except Exception as e:
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Failed to export tokens: {e}",
                error=str(e)
            )
            return Result.failure(f"Token export failed: {str(e)}")
    
    def to_dict(self, intelligence: ContextualIntelligence) -> Dict[str, Any]:
        """
        Convert ContextualIntelligence to dictionary for JSON serialization.
        
        Args:
            intelligence: ContextualIntelligence object
            
        Returns:
            Dictionary representation
        """
        return self._contextual_engine.to_dict(intelligence)
    
    def reset(self) -> None:
        """Reset the engine state for a new project"""
        self._current_project_id = None
        self._current_intent = None
        self._current_tokens = None
        self._redesign_iterations = 0
        
        self._logger.debug(LogCategory.WORKFLOW, "Resonance Engine state reset")
    
    def get_current_state(self) -> Dict[str, Any]:
        """Get current engine state"""
        return {
            "project_id": self._current_project_id,
            "emotional_intent": self._current_intent.value if self._current_intent else None,
            "redesign_iterations": self._redesign_iterations,
            "has_tokens": self._current_tokens is not None
        }


# ============================================================================
# Public API
# ============================================================================

__all__ = [
    # Main engine
    "ResonanceEngine",
    "ResonanceConfig",
    
    # Phase 1: Contextual Intelligence
    "ContextualIntelligenceEngine",
    "ContextualIntelligence",
    "create_intelligence_engine",
    
    # Phase 2: Emotional Intent
    "EmotionalIntentEngine",
    "EmotionalIntent",
    "EmotionalIntentClassification",
    "ProjectBrief",
    "create_intent_engine",
    "create_project_brief",
    
    # Phase 3: Design Translation
    "DesignTranslationEngine",
    "DesignTokenSet",
    "create_translation_engine",
    
    # Phase 4: Resonance Scoring
    "ResonanceScorer",
    "ResonanceScore",
    "UIGeneration",
    "UIComponent",
    "create_resonance_scorer",
    
    # Phase 5: Traceability
    "TraceabilityLogger",
    "TraceabilityLog",
    "ComponentTraceability",
    "create_traceability_logger",
    
    # Phase 6: Feedback Loop
    "FeedbackLoop",
    "FeedbackMetrics",
    "UserSession",
    "CollectionPeriod",
    "create_feedback_loop",
    "create_collection_period"
]
