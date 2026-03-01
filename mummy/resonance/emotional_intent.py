"""
Phase 2: Emotional Intent Engine

Extracts emotional intent from project brief and classifies into one of 8 emotional intents:
Trust, Urgency, Focus, Creativity, Exploration, Authority, Comfort, Precision

No biometric hardware required. No academic research lab requirements.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
import hashlib

from ..core.types import Result
from ..core.logging import get_logger, LogCategory


# ============================================================================
# Enums
# ============================================================================

class EmotionalIntent(str, Enum):
    """Primary emotional intent classifications"""
    TRUST = "Trust"
    URGENCY = "Urgency"
    FOCUS = "Focus"
    CREATIVITY = "Creativity"
    EXPLORATION = "Exploration"
    AUTHORITY = "Authority"
    COMFORT = "Comfort"
    PRECISION = "Precision"


class RiskLevel(str, Enum):
    """Risk level classifications"""
    FINANCIAL = "financial"
    HEALTH = "health"
    CREATIVE = "creative"
    CASUAL = "casual"
    INFORMATIONAL = "informational"


class UserType(str, Enum):
    """User type classifications"""
    CONSUMER = "consumer"
    ENTERPRISE = "enterprise"
    SMALL_BUSINESS = "small_business"
    DEVELOPER = "developer"
    STUDENT = "student"
    SENIOR = "senior"
    CHILDREN = "children"
    MIXED = "mixed"


# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class EmotionalIntentClassification:
    """Emotional intent classification result"""
    id: str
    project_id: str
    emotional_intent: EmotionalIntent
    confidence: float
    rationale: str
    product_category: str
    user_type: UserType
    core_action: str
    risk_level: RiskLevel
    desired_emotional_state: str
    secondary_intents: List[EmotionalIntent] = field(default_factory=list)
    locked: bool = False
    locked_at: Optional[datetime] = None
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class ProjectBrief:
    """Project brief for emotional intent extraction"""
    project_id: str
    description: str
    product_category: Optional[str] = None
    target_audience: Optional[str] = None
    core_action: Optional[str] = None
    risk_level: Optional[str] = None
    desired_emotional_state: Optional[str] = None
    industry: Optional[str] = None
    region: Optional[str] = None
    additional_context: Optional[Dict[str, Any]] = None


# ============================================================================
# Intent Classification Rules
# ============================================================================

# Intent keyword mappings
INTENT_KEYWORDS: Dict[EmotionalIntent, Set[str]] = {
    EmotionalIntent.TRUST: {
        "trust", "reliable", "secure", "safe", "dependable", "professional",
        "enterprise", "business", "corporate", "financial", "banking",
        "insurance", "investment", "healthcare", "medical", "legal",
        "compliance", "regulation", "audit", "verification", "authentication",
        "privacy", "security", "protection", "guarantee", "warranty",
        "certified", "accredited", "established", "reputation", "credibility"
    },
    EmotionalIntent.URGENCY: {
        "urgent", "immediate", "now", "fast", "quick", "instant",
        "emergency", "critical", "time-sensitive", "limited", "deadline",
        "countdown", "flash", "sale", "offer", "deal", "expiring",
        "hurry", "last chance", "final", "ending soon", "don't miss",
        "alert", "notification", "real-time", "live", "breaking"
    },
    EmotionalIntent.FOCUS: {
        "focus", "concentrate", "attention", "distraction-free", "minimal",
        "clean", "simple", "clear", "read", "write", "edit", "study",
        "learn", "meditation", "mindfulness", "productivity", "efficiency",
        "workflow", "task", "project", "organize", "manage", "track",
        "analysis", "data", "report", "dashboard", "monitor"
    },
    EmotionalIntent.CREATIVITY: {
        "creative", "create", "design", "art", "music", "photo", "video",
        "edit", "compose", "imagine", "inspire", "innovate", "express",
        "portfolio", "showcase", "gallery", "studio", "workshop",
        "brainstorm", "ideate", "prototype", "mockup", "sketch", "draft",
        "colorful", "playful", "artistic", "aesthetic", "style"
    },
    EmotionalIntent.EXPLORATION: {
        "explore", "discover", "browse", "search", "find", "shop",
        "marketplace", "catalog", "collection", "variety", "selection",
        "recommend", "suggest", "personalize", "curate", "filter",
        "travel", "adventure", "journey", "experience", "tour",
        "content", "media", "entertainment", "news", "articles"
    },
    EmotionalIntent.AUTHORITY: {
        "authority", "expert", "professional", "leader", "premium",
        "elite", "exclusive", "high-end", "luxury", "quality",
        "certified", "accredited", "licensed", "official", "government",
        "institution", "organization", "association", "industry",
        "standard", "benchmark", "best practice", "guideline", "policy",
        "stunning", "dominant", "impressive", "world-class"
    },
    EmotionalIntent.COMFORT: {
        "comfort", "relax", "calm", "peaceful", "easy", "simple",
        "friendly", "welcoming", "accessible", "inclusive", "support",
        "help", "assist", "guide", "wellness", "health", "self-care",
        "meditation", "sleep", "rest", "recovery", "healing",
        "gentle", "soft", "warm", "cozy", "inviting"
    },
    EmotionalIntent.PRECISION: {
        "precise", "accurate", "exact", "detailed", "specific",
        "technical", "engineering", "scientific", "data", "analytics",
        "measurement", "calculation", "computation", "algorithm",
        "trading", "finance", "quantitative", "statistical", "analysis",
        "optimization", "efficiency", "performance", "metrics", "flawless"
    }
}

# Risk level mappings
RISK_KEYWORDS: Dict[RiskLevel, Set[str]] = {
    RiskLevel.FINANCIAL: {
        "financial", "money", "payment", "transaction", "banking",
        "investment", "trading", "insurance", "loan", "credit",
        "crypto", "wallet", "account", "budget", "expense"
    },
    RiskLevel.HEALTH: {
        "health", "medical", "doctor", "hospital", "clinic", "patient",
        "medicine", "treatment", "diagnosis", "wellness", "fitness",
        "therapy", "pharmacy", "nurse", "surgery", "vaccine"
    },
    RiskLevel.CREATIVE: {
        "creative", "design", "art", "music", "photo", "video",
        "portfolio", "showcase", "gallery", "studio", "workshop"
    },
    RiskLevel.CASUAL: {
        "casual", "fun", "entertainment", "game", "social", "chat",
        "news", "blog", "content", "media", "hobby"
    },
    RiskLevel.INFORMATIONAL: {
        "information", "documentation", "wiki", "knowledge", "reference",
        "guide", "tutorial", "help", "faq", "support"
    }
}

# User type mappings
USER_TYPE_KEYWORDS: Dict[UserType, Set[str]] = {
    UserType.CONSUMER: {
        "consumer", "personal", "individual", "home", "family", "lifestyle",
        "daily", "everyday", "personal use", "b2c"
    },
    UserType.ENTERPRISE: {
        "enterprise", "business", "corporate", "company", "organization",
        "professional", "b2b", "commercial", "industry", "scale", "team"
    },
    UserType.SMALL_BUSINESS: {
        "small business", "smb", "startup", "entrepreneur", "freelancer",
        "solo", "independent", "local business"
    },
    UserType.DEVELOPER: {
        "developer", "programmer", "engineer", "coder", "api", "sdk",
        "technical", "integration", "development", "git", "code", "cli"
    },
    UserType.STUDENT: {
        "student", "learner", "education", "school", "university", "college",
        "academic", "study", "learning", "course", "classroom"
    },
    UserType.SENIOR: {
        "senior", "elderly", "older adult", "accessibility", "large text",
        "simple", "easy to use", "accessible", "age-friendly"
    },
    UserType.CHILDREN: {
        "kid", "child", "children", "kids", "young", "fun", "playful",
        "colorful", "educational", "safe", "family-friendly"
    },
    UserType.MIXED: {
        "everyone", "all ages", "universal", "general", "mixed audience",
        "broad audience", "diverse"
    }
}

# Intent to risk level mapping (for validation)
INTENT_RISK_COMPATIBILITY: Dict[EmotionalIntent, Set[RiskLevel]] = {
    EmotionalIntent.TRUST: {RiskLevel.FINANCIAL, RiskLevel.HEALTH, RiskLevel.INFORMATIONAL},
    EmotionalIntent.URGENCY: {RiskLevel.FINANCIAL, RiskLevel.CASUAL},
    EmotionalIntent.FOCUS: {RiskLevel.CREATIVE, RiskLevel.INFORMATIONAL, RiskLevel.CASUAL},
    EmotionalIntent.CREATIVITY: {RiskLevel.CREATIVE, RiskLevel.CASUAL},
    EmotionalIntent.EXPLORATION: {RiskLevel.CASUAL, RiskLevel.INFORMATIONAL},
    EmotionalIntent.AUTHORITY: {RiskLevel.FINANCIAL, RiskLevel.HEALTH, RiskLevel.INFORMATIONAL},
    EmotionalIntent.COMFORT: {RiskLevel.HEALTH, RiskLevel.CASUAL},
    EmotionalIntent.PRECISION: {RiskLevel.FINANCIAL, RiskLevel.HEALTH, RiskLevel.INFORMATIONAL}
}


# ============================================================================
# Main Class
# ============================================================================

class EmotionalIntentEngine:
    """
    Extracts emotional intent from project brief and classifies into one of 8 emotional intents.
    
    No biometric hardware required. No academic research lab requirements.
    """
    
    def __init__(self, default_intent: EmotionalIntent = EmotionalIntent.TRUST):
        """
        Initialize the emotional intent engine.
        
        Args:
            default_intent: Default intent to use if classification fails
        """
        self._logger = get_logger()
        self._default_intent = default_intent
        self._locked_intents: Dict[str, EmotionalIntentClassification] = {}
        
        self._logger.info(
            LogCategory.WORKFLOW,
            "Emotional Intent Engine initialized",
            default_intent=default_intent.value
        )
    
    def classify_from_brief(
        self,
        brief: ProjectBrief,
        lock: bool = False
    ) -> Result[EmotionalIntentClassification]:
        """
        Classify emotional intent from project brief.
        
        Args:
            brief: Project brief containing description and context
            lock: Whether to lock the intent after classification
            
        Returns:
            Result containing EmotionalIntentClassification or error
        """
        try:
            # Check if already locked
            if brief.project_id in self._locked_intents:
                self._logger.info(
                    LogCategory.WORKFLOW,
                    "Returning locked emotional intent",
                    project_id=brief.project_id
                )
                return Result.success(self._locked_intents[brief.project_id])
            
            # Generate unique ID
            content_hash = hashlib.md5(
                (brief.description + str(brief.product_category) + 
                 str(brief.target_audience) + str(brief.core_action)).encode()
            ).hexdigest()
            classification_id = f"ei_{content_hash[:16]}"
            
            # Extract classifications
            emotional_intent = self._classify_emotional_intent(brief)
            user_type = self._classify_user_type(brief)
            risk_level = self._classify_risk_level(brief)
            
            # Validate intent-risk compatibility
            if risk_level not in INTENT_RISK_COMPATIBILITY[emotional_intent]:
                self._logger.warning(
                    LogCategory.WORKFLOW,
                    f"Intent-risk mismatch detected: {emotional_intent.value} vs {risk_level.value}",
                    intent=emotional_intent.value,
                    risk=risk_level.value
                )
                # Adjust intent to compatible one
                emotional_intent = self._find_compatible_intent(risk_level)
            
            # Calculate confidence
            confidence = self._calculate_confidence(brief, emotional_intent)
            
            # Generate rationale
            rationale = self._generate_rationale(brief, emotional_intent, risk_level)
            
            # Extract secondary intents
            secondary_intents = self._extract_secondary_intents(brief, emotional_intent)
            
            # Create classification
            classification = EmotionalIntentClassification(
                id=classification_id,
                project_id=brief.project_id,
                emotional_intent=emotional_intent,
                confidence=confidence,
                rationale=rationale,
                product_category=brief.product_category or "general",
                user_type=user_type,
                core_action=brief.core_action or "interact",
                risk_level=risk_level,
                desired_emotional_state=brief.desired_emotional_state or self._intent_to_state(emotional_intent),
                secondary_intents=secondary_intents,
                locked=lock,
                locked_at=datetime.now() if lock else None
            )
            
            # Lock if requested
            if lock:
                self._locked_intents[brief.project_id] = classification
                self._logger.info(
                    LogCategory.WORKFLOW,
                    "Emotional intent locked",
                    project_id=brief.project_id,
                    intent=emotional_intent.value
                )
            
            self._logger.info(
                LogCategory.WORKFLOW,
                "Emotional intent classified",
                project_id=brief.project_id,
                intent=emotional_intent.value,
                confidence=confidence,
                risk_level=risk_level.value
            )
            
            return Result.success(classification)
            
        except Exception as e:
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Failed to classify emotional intent: {e}",
                error=str(e)
            )
            return Result.failure(f"Emotional intent classification failed: {str(e)}")
    
    def _classify_emotional_intent(self, brief: ProjectBrief) -> EmotionalIntent:
        """Classify primary emotional intent from brief"""
        text = brief.description.lower()
        
        # Add context fields
        if brief.product_category:
            text += " " + brief.product_category.lower()
        if brief.core_action:
            text += " " + brief.core_action.lower()
        if brief.desired_emotional_state:
            text += " " + brief.desired_emotional_state.lower()
        
        # Score each intent
        scores = {}
        for intent, keywords in INTENT_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in text)
            if score > 0:
                scores[intent] = score
        
        if not scores:
            return self._default_intent
        
        # Return intent with highest score
        return max(scores.items(), key=lambda x: x[1])[0]
    
    def _classify_user_type(self, brief: ProjectBrief) -> UserType:
        """Classify user type from brief"""
        text = brief.description.lower()
        
        if brief.target_audience:
            text += " " + brief.target_audience.lower()
        
        # Score each user type
        scores = {}
        for user_type, keywords in USER_TYPE_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in text)
            if score > 0:
                scores[user_type] = score
        
        if not scores:
            return UserType.CONSUMER
        
        return max(scores.items(), key=lambda x: x[1])[0]
    
    def _classify_risk_level(self, brief: ProjectBrief) -> RiskLevel:
        """Classify risk level from brief"""
        text = brief.description.lower()
        
        if brief.risk_level:
            # Direct mapping if provided
            for risk in RiskLevel:
                if brief.risk_level.lower() == risk.value.lower():
                    return risk
        
        # Score each risk level
        scores = {}
        for risk, keywords in RISK_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in text)
            if score > 0:
                scores[risk] = score
        
        if not scores:
            return RiskLevel.CASUAL
        
        return max(scores.items(), key=lambda x: x[1])[0]
    
    def _find_compatible_intent(self, risk_level: RiskLevel) -> EmotionalIntent:
        """Find an emotional intent compatible with the given risk level"""
        for intent, compatible_risks in INTENT_RISK_COMPATIBILITY.items():
            if risk_level in compatible_risks:
                return intent
        
        return self._default_intent
    
    def _calculate_confidence(
        self,
        brief: ProjectBrief,
        intent: EmotionalIntent
    ) -> float:
        """Calculate confidence score for classification"""
        text = brief.description.lower()
        
        # Count keyword matches for the classified intent
        intent_matches = sum(
            1 for kw in INTENT_KEYWORDS[intent] if kw in text
        )
        
        # Additional context boosts confidence
        context_boost = 0
        if brief.product_category:
            context_boost += 0.1
        if brief.target_audience:
            context_boost += 0.1
        if brief.core_action:
            context_boost += 0.1
        if brief.desired_emotional_state:
            context_boost += 0.1
        
        # Calculate base confidence (0.5 to 1.0 range)
        confidence = 0.5 + min(intent_matches / 10.0, 0.4) + context_boost
        
        return round(min(confidence, 1.0), 2)
    
    def _generate_rationale(
        self,
        brief: ProjectBrief,
        intent: EmotionalIntent,
        risk_level: RiskLevel
    ) -> str:
        """Generate rationale for the classification"""
        rationale_parts = []
        
        # Intent rationale
        rationale_parts.append(f"Primary emotional intent: {intent.value}")
        
        # Risk level rationale
        rationale_parts.append(f"Risk level: {risk_level.value}")
        
        # Context rationale
        if brief.product_category:
            rationale_parts.append(f"Product category: {brief.product_category}")
        
        if brief.core_action:
            rationale_parts.append(f"Core action: {brief.core_action}")
        
        # Intent-specific rationale
        intent_rationales = {
            EmotionalIntent.TRUST: "Trust-focused design emphasizes stability, reliability, and professionalism",
            EmotionalIntent.URGENCY: "Urgency-focused design emphasizes quick action and immediate attention",
            EmotionalIntent.FOCUS: "Focus-focused design emphasizes concentration and clarity",
            EmotionalIntent.CREATIVITY: "Creativity-focused design emphasizes inspiration and expression",
            EmotionalIntent.EXPLORATION: "Exploration-focused design emphasizes discovery and curiosity",
            EmotionalIntent.AUTHORITY: "Authority-focused design emphasizes expertise and credibility",
            EmotionalIntent.COMFORT: "Comfort-focused design emphasizes relaxation and ease",
            EmotionalIntent.PRECISION: "Precision-focused design emphasizes accuracy and efficiency"
        }
        
        rationale_parts.append(intent_rationales.get(intent, ""))
        
        return ". ".join(rationale_parts) + "."
    
    def _extract_secondary_intents(
        self,
        brief: ProjectBrief,
        primary_intent: EmotionalIntent
    ) -> List[EmotionalIntent]:
        """Extract secondary emotional intents"""
        text = brief.description.lower()
        
        # Score all intents
        scores = {}
        for intent, keywords in INTENT_KEYWORDS.items():
            if intent != primary_intent:
                score = sum(1 for kw in keywords if kw in text)
                if score > 0:
                    scores[intent] = score
        
        # Return top 3 secondary intents
        sorted_intents = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return [intent for intent, _ in sorted_intents[:3]]
    
    def _intent_to_state(self, intent: EmotionalIntent) -> str:
        """Map intent to desired emotional state"""
        state_map = {
            EmotionalIntent.TRUST: "confident and secure",
            EmotionalIntent.URGENCY: "motivated and decisive",
            EmotionalIntent.FOCUS: "focused and productive",
            EmotionalIntent.CREATIVITY: "inspired and expressive",
            EmotionalIntent.EXPLORATION: "curious and engaged",
            EmotionalIntent.AUTHORITY: "respected and informed",
            EmotionalIntent.COMFORT: "relaxed and at ease",
            EmotionalIntent.PRECISION: "accurate and efficient"
        }
        return state_map.get(intent, "engaged")
    
    def get_locked_intent(self, project_id: str) -> Optional[EmotionalIntentClassification]:
        """Get locked emotional intent for a project"""
        return self._locked_intents.get(project_id)
    
    def unlock_intent(self, project_id: str) -> bool:
        """Unlock emotional intent for a project"""
        if project_id in self._locked_intents:
            del self._locked_intents[project_id]
            self._logger.info(
                LogCategory.WORKFLOW,
                "Emotional intent unlocked",
                project_id=project_id
            )
            return True
        return False
    
    def clear_all_locks(self) -> None:
        """Clear all locked intents"""
        self._locked_intents.clear()
        self._logger.debug(LogCategory.WORKFLOW, "All emotional intent locks cleared")
    
    def to_dict(self, classification: EmotionalIntentClassification) -> Dict[str, Any]:
        """Convert classification to dictionary for JSON serialization"""
        return {
            "id": classification.id,
            "project_id": classification.project_id,
            "emotional_intent": classification.emotional_intent.value,
            "confidence": classification.confidence,
            "rationale": classification.rationale,
            "product_category": classification.product_category,
            "user_type": classification.user_type.value,
            "core_action": classification.core_action,
            "risk_level": classification.risk_level.value,
            "desired_emotional_state": classification.desired_emotional_state,
            "secondary_intents": [i.value for i in classification.secondary_intents],
            "locked": classification.locked,
            "locked_at": classification.locked_at.isoformat() if classification.locked_at else None,
            "timestamp": classification.timestamp.isoformat()
        }
    
    def from_dict(self, data: Dict[str, Any]) -> EmotionalIntentClassification:
        """Create classification from dictionary"""
        return EmotionalIntentClassification(
            id=data["id"],
            project_id=data["project_id"],
            emotional_intent=EmotionalIntent(data["emotional_intent"]),
            confidence=data["confidence"],
            rationale=data["rationale"],
            product_category=data["product_category"],
            user_type=UserType(data["user_type"]),
            core_action=data["core_action"],
            risk_level=RiskLevel(data["risk_level"]),
            desired_emotional_state=data["desired_emotional_state"],
            secondary_intents=[EmotionalIntent(i) for i in data["secondary_intents"]],
            locked=data["locked"],
            locked_at=datetime.fromisoformat(data["locked_at"]) if data["locked_at"] else None,
            timestamp=datetime.fromisoformat(data["timestamp"])
        )


# ============================================================================
# Utility Functions
# ============================================================================

def create_intent_engine(default_intent: EmotionalIntent = EmotionalIntent.TRUST) -> EmotionalIntentEngine:
    """Factory function to create an emotional intent engine"""
    return EmotionalIntentEngine(default_intent)


def create_project_brief(
    project_id: str,
    description: str,
    **kwargs
) -> ProjectBrief:
    """Factory function to create a project brief"""
    return ProjectBrief(
        project_id=project_id,
        description=description,
        **kwargs
    )
