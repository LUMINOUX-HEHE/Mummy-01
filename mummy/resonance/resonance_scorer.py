"""
Phase 4: Resonance Proxy Scoring System

Implements a simplified resonance score:
R = (Clarity × Flow × Cultural Alignment × Intent Consistency) / (Friction + Ambiguity)

Score range: 0-100
If score < 75: Trigger redesign loop.

No biometric hardware required. No academic research lab requirements.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
import hashlib

from ..core.types import Result
from ..core.logging import get_logger, LogCategory

from .emotional_intent import EmotionalIntent
from .design_translation import DesignTokenSet


# ============================================================================
# Enums
# ============================================================================

class ScoreCategory(str, Enum):
    """Score breakdown categories"""
    CLARITY = "clarity"
    FLOW = "flow"
    CULTURAL_ALIGNMENT = "cultural_alignment"
    INTENT_CONSISTENCY = "intent_consistency"
    FRICTION = "friction"
    AMBIGUITY = "ambiguity"


class RecommendationPriority(str, Enum):
    """Recommendation priority levels"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class ScoreBreakdown:
    """Individual score components"""
    clarity: float  # 0-1
    flow: float  # 0-1
    cultural_alignment: float  # 0-1
    intent_consistency: float  # 0-1
    friction: float  # 0-1 (lower is better)
    ambiguity: float  # 0-1 (lower is better)


@dataclass
class Recommendation:
    """Improvement recommendation"""
    category: ScoreCategory
    issue: str
    suggestion: str
    priority: RecommendationPriority


@dataclass
class ResonanceScore:
    """Complete resonance score result"""
    id: str
    project_id: str
    ui_id: str
    resonance_score: float  # 0-100
    breakdown: ScoreBreakdown
    passes_threshold: bool
    threshold: float
    recommendations: List[Recommendation]
    iteration: int
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class UIComponent:
    """UI component for scoring"""
    name: str
    type: str
    content: str
    tokens_used: List[str]
    file_path: Optional[str] = None


@dataclass
class UIGeneration:
    """Generated UI for scoring"""
    id: str
    project_id: str
    components: List[UIComponent]
    emotional_intent: EmotionalIntent
    design_tokens: DesignTokenSet
    cultural_context: Optional[str] = None


# ============================================================================
# Scoring Rules
# ============================================================================

# Clarity scoring rules
CLARITY_RULES = {
    "hierarchy_depth": {
        "optimal": (3, 5),
        "penalty_per_level": 0.1
    },
    "heading_levels": {
        "optimal": (1, 6),
        "penalty_per_missing": 0.05
    },
    "visual_weight": {
        "optimal_contrast": 4.5,
        "penalty_per_contrast_point": 0.02
    }
}

# Flow scoring rules
FLOW_RULES = {
    "navigation_depth": {
        "optimal": (1, 3),
        "penalty_per_level": 0.15
    },
    "cta_clarity": {
        "required_elements": ["action_verb", "benefit"],
        "penalty_per_missing": 0.1
    },
    "consistency": {
        "pattern_repetition": 0.8,
        "penalty_per_violation": 0.05
    }
}

# Cultural alignment scoring rules
CULTURAL_ALIGNMENT_RULES = {
    "color_meanings": {
        "north_america": {
            "trust": ["blue", "green"],
            "warning": ["yellow", "orange"],
            "error": ["red"]
        },
        "asia_pacific": {
            "trust": ["red", "gold"],
            "warning": ["yellow"],
            "error": ["black"]
        },
        "middle_east": {
            "trust": ["green", "blue"],
            "warning": ["yellow"],
            "error": ["red"]
        }
    },
    "reading_direction": {
        "ltr": ["north_america", "europe", "latin_america"],
        "rtl": ["middle_east"]
    }
}

# Intent consistency scoring rules
INTENT_CONSISTENCY_RULES = {
    "trust": {
        "required_tokens": ["wide", "medium", "moderate", "calm"],
        "forbidden_tokens": ["fast", "sharp", "high"]
    },
    "urgency": {
        "required_tokens": ["tight", "sharp", "high", "fast"],
        "forbidden_tokens": ["slow", "calm", "low"]
    },
    "focus": {
        "required_tokens": ["normal", "small", "high", "none"],
        "forbidden_tokens": ["wide", "large", "slow"]
    },
    "creativity": {
        "required_tokens": ["wide", "large", "moderate", "normal"],
        "forbidden_tokens": ["sharp", "very_high", "none"]
    },
    "exploration": {
        "required_tokens": ["wide", "medium", "moderate", "calm"],
        "forbidden_tokens": ["tight", "sharp", "fast"]
    },
    "authority": {
        "required_tokens": ["normal", "small", "high", "calm"],
        "forbidden_tokens": ["large", "low", "slow"]
    },
    "comfort": {
        "required_tokens": ["wide", "large", "low", "slow"],
        "forbidden_tokens": ["sharp", "very_high", "fast"]
    },
    "precision": {
        "required_tokens": ["tight", "sharp", "very_high", "none"],
        "forbidden_tokens": ["wide", "large", "slow"]
    }
}

# Friction detection rules
FRICTION_RULES = {
    "unnecessary_steps": {
        "max_steps": 3,
        "penalty_per_extra_step": 0.15
    },
    "form_complexity": {
        "max_fields": 7,
        "penalty_per_extra_field": 0.05
    },
    "modal_depth": {
        "max_modals": 1,
        "penalty_per_extra_modal": 0.2
    },
    "loading_states": {
        "required": True,
        "penalty_if_missing": 0.1
    }
}

# Ambiguity detection rules
AMBIGUITY_RULES = {
    "cta_clarity": {
        "min_length": 2,
        "max_length": 5,
        "penalty_per_violation": 0.1
    },
    "icon_labels": {
        "required": True,
        "penalty_if_missing": 0.15
    },
    "error_messages": {
        "required_specificity": True,
        "penalty_if_vague": 0.1
    },
    "placeholder_text": {
        "required": True,
        "penalty_if_missing": 0.05
    }
}


# ============================================================================
# Main Class
# ============================================================================

class ResonanceScorer:
    """
    Calculates resonance score using proxy formula:
    R = (Clarity × Flow × Cultural Alignment × Intent Consistency) / (Friction + Ambiguity)
    
    Score range: 0-100
    If score < 75: Trigger redesign loop.
    """
    
    def __init__(self, threshold: float = 75.0):
        """
        Initialize the resonance scorer.
        
        Args:
            threshold: Minimum score threshold (default: 75)
        """
        self._logger = get_logger()
        self._threshold = threshold
        
        self._logger.info(
            LogCategory.WORKFLOW,
            "Resonance Scorer initialized",
            threshold=threshold
        )
    
    def score_ui(
        self,
        ui_generation: UIGeneration,
        iteration: int = 1
    ) -> Result[ResonanceScore]:
        """
        Calculate resonance score for generated UI.
        
        Args:
            ui_generation: The generated UI to score
            iteration: Iteration number for this score
            
        Returns:
            Result containing ResonanceScore or error
        """
        try:
            # Generate unique ID
            content_hash = hashlib.md5(
                (ui_generation.id + ui_generation.emotional_intent.value + 
                 str(iteration)).encode()
            ).hexdigest()
            score_id = f"rs_{content_hash[:16]}"
            
            # Calculate individual scores
            clarity = self._calculate_clarity(ui_generation)
            flow = self._calculate_flow(ui_generation)
            cultural_alignment = self._calculate_cultural_alignment(ui_generation)
            intent_consistency = self._calculate_intent_consistency(ui_generation)
            friction = self._calculate_friction(ui_generation)
            ambiguity = self._calculate_ambiguity(ui_generation)
            
            # Create breakdown
            breakdown = ScoreBreakdown(
                clarity=clarity,
                flow=flow,
                cultural_alignment=cultural_alignment,
                intent_consistency=intent_consistency,
                friction=friction,
                ambiguity=ambiguity
            )
            
            # Calculate resonance score using proxy formula
            # R = (Clarity × Flow × Cultural Alignment × Intent Consistency) / (Friction + Ambiguity)
            numerator = clarity * flow * cultural_alignment * intent_consistency
            denominator = friction + ambiguity
            
            # Avoid division by zero
            if denominator == 0:
                denominator = 0.01
            
            raw_score = (numerator / denominator) * 100
            resonance_score = min(max(raw_score, 0), 100)
            
            # Check threshold
            passes_threshold = resonance_score >= self._threshold
            
            # Generate recommendations
            recommendations = self._generate_recommendations(breakdown, ui_generation)
            
            # Create score result
            score = ResonanceScore(
                id=score_id,
                project_id=ui_generation.project_id,
                ui_id=ui_generation.id,
                resonance_score=round(resonance_score, 2),
                breakdown=breakdown,
                passes_threshold=passes_threshold,
                threshold=self._threshold,
                recommendations=recommendations,
                iteration=iteration
            )
            
            self._logger.info(
                LogCategory.WORKFLOW,
                "Resonance score calculated",
                project_id=ui_generation.project_id,
                ui_id=ui_generation.id,
                score=resonance_score,
                passes_threshold=passes_threshold,
                iteration=iteration
            )
            
            return Result.success(score)
            
        except Exception as e:
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Failed to calculate resonance score: {e}",
                error=str(e)
            )
            return Result.failure(f"Resonance scoring failed: {str(e)}")
    
    def _calculate_clarity(self, ui: UIGeneration) -> float:
        """Calculate clarity score (UI hierarchy validation)"""
        score = 1.0
        
        # Analyze hierarchy depth
        hierarchy_depth = self._analyze_hierarchy_depth(ui)
        optimal_min, optimal_max = CLARITY_RULES["hierarchy_depth"]["optimal"]
        if hierarchy_depth < optimal_min:
            score -= (optimal_min - hierarchy_depth) * CLARITY_RULES["hierarchy_depth"]["penalty_per_level"]
        elif hierarchy_depth > optimal_max:
            score -= (hierarchy_depth - optimal_max) * CLARITY_RULES["hierarchy_depth"]["penalty_per_level"]
        
        # Analyze heading levels
        heading_levels = self._analyze_heading_levels(ui)
        if heading_levels < 3:
            score -= (3 - heading_levels) * CLARITY_RULES["heading_levels"]["penalty_per_missing"]
        
        # Analyze visual weight (contrast)
        contrast_score = self._analyze_contrast(ui)
        if contrast_score < CLARITY_RULES["visual_weight"]["optimal_contrast"]:
            score -= (CLARITY_RULES["visual_weight"]["optimal_contrast"] - contrast_score) * CLARITY_RULES["visual_weight"]["penalty_per_contrast_point"]
        
        return max(score, 0)
    
    def _calculate_flow(self, ui: UIGeneration) -> float:
        """Calculate flow score (navigation logic consistency)"""
        score = 1.0
        
        # Analyze navigation depth
        nav_depth = self._analyze_navigation_depth(ui)
        optimal_min, optimal_max = FLOW_RULES["navigation_depth"]["optimal"]
        if nav_depth > optimal_max:
            score -= (nav_depth - optimal_max) * FLOW_RULES["navigation_depth"]["penalty_per_level"]
        
        # Analyze CTA clarity
        cta_score = self._analyze_cta_clarity(ui)
        if cta_score < 1.0:
            score -= (1.0 - cta_score) * FLOW_RULES["cta_clarity"]["penalty_per_missing"]
        
        # Analyze consistency
        consistency_score = self._analyze_consistency(ui)
        if consistency_score < FLOW_RULES["consistency"]["pattern_repetition"]:
            score -= (FLOW_RULES["consistency"]["pattern_repetition"] - consistency_score) * FLOW_RULES["consistency"]["penalty_per_violation"]
        
        return max(score, 0)
    
    def _calculate_cultural_alignment(self, ui: UIGeneration) -> float:
        """Calculate cultural alignment score (region-based token validation)"""
        score = 1.0
        
        if not ui.cultural_context:
            return score
        
        # Analyze color meanings
        color_score = self._analyze_color_cultural_alignment(ui)
        score *= color_score
        
        # Analyze reading direction
        direction_score = self._analyze_reading_direction(ui)
        score *= direction_score
        
        return max(score, 0)
    
    def _calculate_intent_consistency(self, ui: UIGeneration) -> float:
        """Calculate intent consistency score (match between intent and UI)"""
        intent = ui.emotional_intent.value
        
        if intent not in INTENT_CONSISTENCY_RULES:
            return 1.0
        
        rules = INTENT_CONSISTENCY_RULES[intent]
        score = 1.0
        
        # Check required tokens
        tokens = ui.design_tokens.tokens
        token_values = {
            "spacing_scale": tokens.spacing_scale.value,
            "border_radius": tokens.border_radius.value,
            "color_contrast": tokens.color_contrast.value,
            "animation_speed": tokens.animation_speed.value
        }
        
        required_tokens = rules["required_tokens"]
        for required in required_tokens:
            if required not in token_values.values():
                score -= 0.1
        
        # Check forbidden tokens
        forbidden_tokens = rules["forbidden_tokens"]
        for forbidden in forbidden_tokens:
            if forbidden in token_values.values():
                score -= 0.15
        
        return max(score, 0)
    
    def _calculate_friction(self, ui: UIGeneration) -> float:
        """Calculate friction score (unnecessary steps, clutter)"""
        friction = 0.0
        
        # Analyze unnecessary steps
        steps = self._count_steps(ui)
        max_steps = FRICTION_RULES["unnecessary_steps"]["max_steps"]
        if steps > max_steps:
            friction += (steps - max_steps) * FRICTION_RULES["unnecessary_steps"]["penalty_per_extra_step"]
        
        # Analyze form complexity
        form_fields = self._count_form_fields(ui)
        max_fields = FRICTION_RULES["form_complexity"]["max_fields"]
        if form_fields > max_fields:
            friction += (form_fields - max_fields) * FRICTION_RULES["form_complexity"]["penalty_per_extra_field"]
        
        # Analyze modal depth
        modals = self._count_modals(ui)
        max_modals = FRICTION_RULES["modal_depth"]["max_modals"]
        if modals > max_modals:
            friction += (modals - max_modals) * FRICTION_RULES["modal_depth"]["penalty_per_extra_modal"]
        
        # Check loading states
        if not self._has_loading_states(ui):
            friction += FRICTION_RULES["loading_states"]["penalty_if_missing"]
        
        return min(friction, 1)
    
    def _calculate_ambiguity(self, ui: UIGeneration) -> float:
        """Calculate ambiguity score (unclear CTA or structure)"""
        ambiguity = 0.0
        
        # Analyze CTA clarity
        cta_length = self._analyze_cta_length(ui)
        min_length = AMBIGUITY_RULES["cta_clarity"]["min_length"]
        max_length = AMBIGUITY_RULES["cta_clarity"]["max_length"]
        if cta_length < min_length or cta_length > max_length:
            ambiguity += AMBIGUITY_RULES["cta_clarity"]["penalty_per_violation"]
        
        # Check icon labels
        if not self._has_icon_labels(ui):
            ambiguity += AMBIGUITY_RULES["icon_labels"]["penalty_if_missing"]
        
        # Check error messages
        if not self._has_specific_error_messages(ui):
            ambiguity += AMBIGUITY_RULES["error_messages"]["penalty_if_vague"]
        
        # Check placeholder text
        if not self._has_placeholder_text(ui):
            ambiguity += AMBIGUITY_RULES["placeholder_text"]["penalty_if_missing"]
        
        return min(ambiguity, 1)
    
    def _generate_recommendations(
        self,
        breakdown: ScoreBreakdown,
        ui: UIGeneration
    ) -> List[Recommendation]:
        """Generate improvement recommendations based on score breakdown"""
        recommendations = []
        
        # Clarity recommendations
        if breakdown.clarity < 0.7:
            recommendations.append(Recommendation(
                category=ScoreCategory.CLARITY,
                issue="UI hierarchy is unclear",
                suggestion="Simplify the visual hierarchy and ensure clear heading levels",
                priority=RecommendationPriority.HIGH
            ))
        
        # Flow recommendations
        if breakdown.flow < 0.7:
            recommendations.append(Recommendation(
                category=ScoreCategory.FLOW,
                issue="Navigation flow is inconsistent",
                suggestion="Streamline the navigation path and ensure consistent patterns",
                priority=RecommendationPriority.HIGH
            ))
        
        # Cultural alignment recommendations
        if breakdown.cultural_alignment < 0.7:
            recommendations.append(Recommendation(
                category=ScoreCategory.CULTURAL_ALIGNMENT,
                issue="Design doesn't align with cultural context",
                suggestion=f"Adjust color scheme and layout for {ui.cultural_context} cultural norms",
                priority=RecommendationPriority.MEDIUM
            ))
        
        # Intent consistency recommendations
        if breakdown.intent_consistency < 0.7:
            recommendations.append(Recommendation(
                category=ScoreCategory.INTENT_CONSISTENCY,
                issue="Design doesn't match emotional intent",
                suggestion=f"Review design tokens to align with {ui.emotional_intent.value} intent",
                priority=RecommendationPriority.HIGH
            ))
        
        # Friction recommendations
        if breakdown.friction > 0.3:
            recommendations.append(Recommendation(
                category=ScoreCategory.FRICTION,
                issue="High friction in user flow",
                suggestion="Reduce unnecessary steps and simplify forms",
                priority=RecommendationPriority.HIGH
            ))
        
        # Ambiguity recommendations
        if breakdown.ambiguity > 0.3:
            recommendations.append(Recommendation(
                category=ScoreCategory.AMBIGUITY,
                issue="Unclear elements in the UI",
                suggestion="Add labels to icons, improve CTA text, and clarify error messages",
                priority=RecommendationPriority.MEDIUM
            ))
        
        return recommendations
    
    # Helper methods for analysis
    
    def _analyze_hierarchy_depth(self, ui: UIGeneration) -> int:
        """Analyze the depth of UI hierarchy"""
        max_depth = 0
        for component in ui.components:
            depth = component.content.count("div") + component.content.count("section")
            max_depth = max(max_depth, depth)
        return max_depth
    
    def _analyze_heading_levels(self, ui: UIGeneration) -> int:
        """Count heading levels used"""
        levels = set()
        for component in ui.components:
            for i in range(1, 7):
                if f"<h{i}" in component.content.lower():
                    levels.add(i)
        return len(levels)
    
    def _analyze_contrast(self, ui: UIGeneration) -> float:
        """Analyze color contrast (simplified)"""
        # In production, this would use a proper contrast calculation
        # For now, return a default value
        return 4.5
    
    def _analyze_navigation_depth(self, ui: UIGeneration) -> int:
        """Analyze navigation depth"""
        depth = 0
        for component in ui.components:
            if "nav" in component.content.lower():
                depth += 1
        return depth
    
    def _analyze_cta_clarity(self, ui: UIGeneration) -> float:
        """Analyze CTA clarity"""
        score = 0.0
        for component in ui.components:
            content = component.content.lower()
            if any(verb in content for verb in ["click", "submit", "buy", "sign up"]):
                score += 0.5
            if any(benefit in content for benefit in ["now", "free", "save", "get"]):
                score += 0.5
        return min(score, 1.0)
    
    def _analyze_consistency(self, ui: UIGeneration) -> float:
        """Analyze design consistency"""
        # Simplified consistency check
        return 0.8
    
    def _analyze_color_cultural_alignment(self, ui: UIGeneration) -> float:
        """Analyze color cultural alignment"""
        if not ui.cultural_context:
            return 1.0
        
        # Simplified check - in production would compare actual colors
        return 0.9
    
    def _analyze_reading_direction(self, ui: UIGeneration) -> float:
        """Analyze reading direction alignment"""
        # Simplified check
        return 1.0
    
    def _count_steps(self, ui: UIGeneration) -> int:
        """Count steps in user flow"""
        steps = 0
        for component in ui.components:
            if "step" in component.content.lower():
                steps += 1
        return steps
    
    def _count_form_fields(self, ui: UIGeneration) -> int:
        """Count form fields"""
        fields = 0
        for component in ui.components:
            fields += component.content.lower().count("input")
            fields += component.content.lower().count("select")
            fields += component.content.lower().count("textarea")
        return fields
    
    def _count_modals(self, ui: UIGeneration) -> int:
        """Count modals"""
        modals = 0
        for component in ui.components:
            if "modal" in component.content.lower():
                modals += 1
        return modals
    
    def _has_loading_states(self, ui: UIGeneration) -> bool:
        """Check if loading states are present"""
        for component in ui.components:
            if "loading" in component.content.lower() or "spinner" in component.content.lower():
                return True
        return False
    
    def _analyze_cta_length(self, ui: UIGeneration) -> int:
        """Analyze CTA text length"""
        for component in ui.components:
            if "button" in component.content.lower():
                # Extract button text (simplified)
                words = component.content.split()
                return len(words)
        return 0
    
    def _has_icon_labels(self, ui: UIGeneration) -> bool:
        """Check if icons have labels"""
        for component in ui.components:
            if "icon" in component.content.lower() and "label" in component.content.lower():
                return True
        return False
    
    def _has_specific_error_messages(self, ui: UIGeneration) -> bool:
        """Check if error messages are specific"""
        for component in ui.components:
            if "error" in component.content.lower():
                return True
        return False
    
    def _has_placeholder_text(self, ui: UIGeneration) -> bool:
        """Check if placeholder text is present"""
        for component in ui.components:
            if "placeholder" in component.content.lower():
                return True
        return False
    
    def to_dict(self, score: ResonanceScore) -> Dict[str, Any]:
        """Convert score to dictionary for JSON serialization"""
        return {
            "id": score.id,
            "project_id": score.project_id,
            "ui_id": score.ui_id,
            "resonance_score": score.resonance_score,
            "breakdown": {
                "clarity": score.breakdown.clarity,
                "flow": score.breakdown.flow,
                "cultural_alignment": score.breakdown.cultural_alignment,
                "intent_consistency": score.breakdown.intent_consistency,
                "friction": score.breakdown.friction,
                "ambiguity": score.breakdown.ambiguity
            },
            "passes_threshold": score.passes_threshold,
            "threshold": score.threshold,
            "recommendations": [
                {
                    "category": r.category.value,
                    "issue": r.issue,
                    "suggestion": r.suggestion,
                    "priority": r.priority.value
                }
                for r in score.recommendations
            ],
            "iteration": score.iteration,
            "timestamp": score.timestamp.isoformat()
        }


# ============================================================================
# Utility Functions
# ============================================================================

def create_resonance_scorer(threshold: float = 75.0) -> ResonanceScorer:
    """Factory function to create a resonance scorer"""
    return ResonanceScorer(threshold)
