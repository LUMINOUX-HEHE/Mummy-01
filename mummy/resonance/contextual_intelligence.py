"""
Phase 1: Contextual Design Intelligence Layer

Extracts structured semantic + contextual intelligence from design sources.
Applies sentiment analysis, cultural inference, functional classification,
and emotional tone detection.

No biometric hardware required. No academic research lab requirements.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
import hashlib

from ..core.types import Result
from ..core.logging import get_logger, LogCategory


# ============================================================================
# Enums
# ============================================================================

class Industry(str, Enum):
    """Industry classifications"""
    FINTECH = "fintech"
    HEALTHCARE = "healthcare"
    ECOMMERCE = "ecommerce"
    EDUCATION = "education"
    ENTERTAINMENT = "entertainment"
    PRODUCTIVITY = "productivity"
    SOCIAL = "social"
    GAMING = "gaming"
    TRAVEL = "travel"
    FOOD = "food"
    OTHER = "other"


class TargetAudience(str, Enum):
    """Target audience classifications"""
    CONSUMER = "consumer"
    ENTERPRISE = "enterprise"
    SMALL_BUSINESS = "small_business"
    DEVELOPER = "developer"
    STUDENT = "student"
    SENIOR = "senior"
    CHILDREN = "children"
    MIXED = "mixed"


class InteractionType(str, Enum):
    """Functional interaction type classifications"""
    DASHBOARD = "dashboard"
    LANDING_PAGE = "landing_page"
    TOOL = "tool"
    MARKETPLACE = "marketplace"
    SOCIAL_FEED = "social_feed"
    EDITOR = "editor"
    VIEWER = "viewer"
    FORM = "form"
    WIZARD = "wizard"
    OTHER = "other"


class EmotionalTone(str, Enum):
    """Emotional tone classifications"""
    PROFESSIONAL = "professional"
    CASUAL = "casual"
    PLAYFUL = "playful"
    SERIOUS = "serious"
    URGENT = "urgent"
    CALM = "calm"
    ENERGETIC = "energetic"
    MINIMAL = "minimal"
    LUXURIOUS = "luxurious"
    FRIENDLY = "friendly"


class CulturalContext(str, Enum):
    """Regional cultural context classifications"""
    NORTH_AMERICA = "north_america"
    EUROPE = "europe"
    ASIA_PACIFIC = "asia_pacific"
    LATIN_AMERICA = "latin_america"
    MIDDLE_EAST = "middle_east"
    AFRICA = "africa"
    GLOBAL = "global"


class DesignPattern(str, Enum):
    """Design pattern classifications"""
    CARD_LAYOUT = "card_layout"
    SIDEBAR_NAVIGATION = "sidebar_navigation"
    TOP_NAVIGATION = "top_navigation"
    GRID_LAYOUT = "grid_layout"
    LIST_VIEW = "list_view"
    MODAL_DIALOG = "modal_dialog"
    DRAWER_PANEL = "drawer_panel"
    TABBED_INTERFACE = "tabbed_interface"
    SPLIT_VIEW = "split_view"
    MASONRY_LAYOUT = "masonry_layout"
    INFINITE_SCROLL = "infinite_scroll"
    PAGINATION = "pagination"
    BREADCRUMB = "breadcrumb"
    STEPPER = "stepper"
    ACCORDION = "accordion"
    CAROUSEL = "carousel"
    HERO_SECTION = "hero_section"
    FEATURE_GRID = "feature_grid"
    TESTIMONIALS = "testimonials"
    PRICING_TABLE = "pricing_table"


# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class ContextualIntelligence:
    """Structured semantic and contextual intelligence"""
    id: str
    source_url: Optional[str]
    industry: Industry
    target_audience: TargetAudience
    interaction_type: InteractionType
    emotional_tone: EmotionalTone
    cultural_context: CulturalContext
    semantic_keywords: List[str]
    design_patterns: List[DesignPattern]
    sentiment_score: float
    timestamp: datetime
    confidence: float
    raw_description: Optional[str] = None
    raw_comments: Optional[List[str]] = None


# ============================================================================
# Keyword Mappings for Classification
# ============================================================================

INDUSTRY_KEYWORDS: Dict[Industry, Set[str]] = {
    Industry.FINTECH: {
        "bank", "finance", "financial", "money", "payment", "transaction",
        "investment", "trading", "crypto", "wallet", "account", "loan",
        "credit", "debit", "insurance", "tax", "budget", "expense"
    },
    Industry.HEALTHCARE: {
        "health", "medical", "doctor", "hospital", "clinic", "patient",
        "medicine", "treatment", "diagnosis", "wellness", "fitness",
        "therapy", "pharmacy", "nurse", "surgery", "vaccine"
    },
    Industry.ECOMMERCE: {
        "shop", "store", "buy", "sell", "cart", "checkout", "product",
        "order", "shipping", "delivery", "marketplace", "retail", "wholesale",
        "inventory", "catalog", "discount", "coupon", "deal"
    },
    Industry.EDUCATION: {
        "learn", "teach", "course", "lesson", "student", "teacher",
        "school", "university", "college", "training", "tutorial",
        "quiz", "exam", "grade", "curriculum", "study", "classroom"
    },
    Industry.ENTERTAINMENT: {
        "movie", "music", "game", "video", "stream", "play", "watch",
        "listen", "entertainment", "fun", "media", "content", "show",
        "episode", "channel", "broadcast", "live"
    },
    Industry.PRODUCTIVITY: {
        "task", "project", "manage", "organize", "schedule", "calendar",
        "todo", "note", "document", "collaborate", "team", "workflow",
        "productivity", "efficiency", "automation", "tool"
    },
    Industry.SOCIAL: {
        "social", "network", "connect", "friend", "follow", "share",
        "message", "chat", "community", "profile", "feed", "post",
        "comment", "like", "group", "forum"
    },
    Industry.GAMING: {
        "game", "play", "player", "level", "score", "achievement",
        "leaderboard", "multiplayer", "esport", "gaming", "arcade",
        "puzzle", "adventure", "rpg", "fps", "strategy"
    },
    Industry.TRAVEL: {
        "travel", "trip", "flight", "hotel", "booking", "vacation",
        "destination", "tour", "adventure", "explore", "map", "route",
        "transport", "airline", "cruise", "rental"
    },
    Industry.FOOD: {
        "food", "recipe", "cook", "restaurant", "delivery", "menu",
        "meal", "dining", "cuisine", "chef", "ingredient", "grocery",
        "nutrition", "diet", "cafe", "bar"
    }
}

AUDIENCE_KEYWORDS: Dict[TargetAudience, Set[str]] = {
    TargetAudience.CONSUMER: {
        "consumer", "personal", "individual", "home", "family", "lifestyle",
        "daily", "everyday", "personal use"
    },
    TargetAudience.ENTERPRISE: {
        "enterprise", "business", "corporate", "company", "organization",
        "professional", "b2b", "commercial", "industry", "scale"
    },
    TargetAudience.SMALL_BUSINESS: {
        "small business", "smb", "startup", "entrepreneur", "freelancer",
        "solo", "independent", "local business"
    },
    TargetAudience.DEVELOPER: {
        "developer", "programmer", "engineer", "coder", "api", "sdk",
        "technical", "integration", "development", "git", "code"
    },
    TargetAudience.STUDENT: {
        "student", "learner", "education", "school", "university", "college",
        "academic", "study", "learning", "course"
    },
    TargetAudience.SENIOR: {
        "senior", "elderly", "older adult", "accessibility", "large text",
        "simple", "easy to use", "accessible"
    },
    TargetAudience.CHILDREN: {
        "kid", "child", "children", "kids", "young", "fun", "playful",
        "colorful", "educational", "safe"
    },
    TargetAudience.MIXED: {
        "everyone", "all ages", "universal", "general", "mixed audience"
    }
}

INTERACTION_KEYWORDS: Dict[InteractionType, Set[str]] = {
    InteractionType.DASHBOARD: {
        "dashboard", "analytics", "metrics", "chart", "graph", "report",
        "overview", "statistics", "data", "monitor", "track", "kpi"
    },
    InteractionType.LANDING_PAGE: {
        "landing", "homepage", "home", "welcome", "intro", "hero",
        "marketing", "promotion", "campaign"
    },
    InteractionType.TOOL: {
        "tool", "utility", "calculator", "converter", "generator",
        "editor", "creator", "builder", "maker"
    },
    InteractionType.MARKETPLACE: {
        "marketplace", "store", "shop", "buy", "sell", "listing",
        "catalog", "browse", "search products"
    },
    InteractionType.SOCIAL_FEED: {
        "feed", "timeline", "posts", "updates", "stream", "activity",
        "social", "following"
    },
    InteractionType.EDITOR: {
        "editor", "edit", "modify", "create", "compose", "write",
        "author", "content creation"
    },
    InteractionType.VIEWER: {
        "viewer", "view", "read", "display", "show", "present",
        "gallery", "browse"
    },
    InteractionType.FORM: {
        "form", "input", "submit", "survey", "questionnaire",
        "application", "registration", "sign up"
    },
    InteractionType.WIZARD: {
        "wizard", "step", "guided", "onboarding", "setup", "walkthrough",
        "tutorial", "process"
    }
}

EMOTIONAL_TONE_KEYWORDS: Dict[EmotionalTone, Set[str]] = {
    EmotionalTone.PROFESSIONAL: {
        "professional", "business", "corporate", "formal", "serious",
        "reliable", "trustworthy", "expert", "quality", "premium"
    },
    EmotionalTone.CASUAL: {
        "casual", "relaxed", "friendly", "informal", "easygoing",
        "chill", "laid back", "simple"
    },
    EmotionalTone.PLAYFUL: {
        "playful", "fun", "game", "entertaining", "cheerful", "joyful",
        "whimsical", "colorful", "animated"
    },
    EmotionalTone.SERIOUS: {
        "serious", "important", "critical", "urgent", "formal",
        "professional", "authoritative"
    },
    EmotionalTone.URGENT: {
        "urgent", "immediate", "now", "fast", "quick", "emergency",
        "critical", "time-sensitive", "limited time"
    },
    EmotionalTone.CALM: {
        "calm", "peaceful", "relaxing", "serene", "tranquil", "quiet",
        "gentle", "soothing", "meditative"
    },
    EmotionalTone.ENERGETIC: {
        "energetic", "dynamic", "vibrant", "active", "exciting",
        "bold", "powerful", "intense"
    },
    EmotionalTone.MINIMAL: {
        "minimal", "simple", "clean", "minimalist", "basic",
        "essential", "stripped down", "focused"
    },
    EmotionalTone.LUXURIOUS: {
        "luxury", "premium", "exclusive", "high-end", "elegant",
        "sophisticated", "refined", "upscale"
    },
    EmotionalTone.FRIENDLY: {
        "friendly", "welcoming", "approachable", "warm", "inviting",
        "helpful", "supportive", "kind"
    }
}

DESIGN_PATTERN_KEYWORDS: Dict[DesignPattern, Set[str]] = {
    DesignPattern.CARD_LAYOUT: {"card", "card layout", "card design", "card component"},
    DesignPattern.SIDEBAR_NAVIGATION: {"sidebar", "side navigation", "side menu", "drawer"},
    DesignPattern.TOP_NAVIGATION: {"top nav", "header", "navigation bar", "top menu"},
    DesignPattern.GRID_LAYOUT: {"grid", "grid layout", "grid system"},
    DesignPattern.LIST_VIEW: {"list", "list view", "list layout"},
    DesignPattern.MODAL_DIALOG: {"modal", "dialog", "popup", "overlay"},
    DesignPattern.DRAWER_PANEL: {"drawer", "panel", "slide-out", "off-canvas"},
    DesignPattern.TABBED_INTERFACE: {"tab", "tabs", "tabbed", "tab interface"},
    DesignPattern.SPLIT_VIEW: {"split", "split view", "split screen", "pane"},
    DesignPattern.MASONRY_LAYOUT: {"masonry", "pinterest layout", "waterfall"},
    DesignPattern.INFINITE_SCROLL: {"infinite scroll", "load more", "endless scroll"},
    DesignPattern.PAGINATION: {"pagination", "page", "pages", "page navigation"},
    DesignPattern.BREADCRUMB: {"breadcrumb", "trail", "navigation path"},
    DesignPattern.STEPPER: {"stepper", "step", "progress", "wizard step"},
    DesignPattern.ACCORDION: {"accordion", "collapsible", "expandable", "toggle"},
    DesignPattern.CAROUSEL: {"carousel", "slider", "swipe", "gallery"},
    DesignPattern.HERO_SECTION: {"hero", "hero section", "banner", "featured"},
    DesignPattern.FEATURE_GRID: {"feature", "features", "feature grid", "benefits"},
    DesignPattern.TESTIMONIALS: {"testimonial", "review", "quote", "feedback"},
    DesignPattern.PRICING_TABLE: {"pricing", "price", "plan", "subscription", "tier"}
}

# Sentiment word lists (simplified, production would use NLP library)
POSITIVE_WORDS = {
    "good", "great", "excellent", "amazing", "wonderful", "fantastic",
    "love", "like", "enjoy", "happy", "pleased", "satisfied", "impressed",
    "beautiful", "clean", "intuitive", "easy", "helpful", "useful",
    "effective", "efficient", "smooth", "fast", "quick", "responsive"
}

NEGATIVE_WORDS = {
    "bad", "terrible", "awful", "horrible", "hate", "dislike", "unhappy",
    "disappointed", "frustrated", "annoyed", "confusing", "difficult",
    "slow", "laggy", "broken", "buggy", "error", "fail", "problem",
    "issue", "ugly", "messy", "cluttered", "complicated"
}


# ============================================================================
# Main Class
# ============================================================================

class ContextualIntelligenceEngine:
    """
    Extracts structured semantic and contextual intelligence from design sources.
    
    This engine replaces naive visual scraping with intelligent semantic analysis.
    No biometric hardware required. No academic research lab requirements.
    """
    
    def __init__(self, cache_ttl_seconds: int = 86400):
        """
        Initialize the contextual intelligence engine.
        
        Args:
            cache_ttl_seconds: Time-to-live for cached intelligence (default: 24 hours)
        """
        self._logger = get_logger()
        self._cache_ttl = cache_ttl_seconds
        self._cache: Dict[str, Tuple[ContextualIntelligence, datetime]] = {}
        
        self._logger.info(
            LogCategory.WORKFLOW,
            "Contextual Intelligence Engine initialized",
            cache_ttl=cache_ttl_seconds
        )
    
    def extract_contextual_intelligence(
        self,
        project_brief: str,
        architecture: Optional[str] = None
    ) -> Result[ContextualIntelligence]:
        """
        Extract contextual intelligence from project brief and architecture.
        
        Args:
            project_brief: Project description text
            architecture: Optional architecture description
            
        Returns:
            Result containing ContextualIntelligence or error
        """
        try:
            # Combine brief and architecture for comprehensive analysis
            combined_text = project_brief
            if architecture:
                combined_text += "\n\n" + architecture
            
            # Generate unique ID
            content_hash = hashlib.md5(
                (combined_text).encode()
            ).hexdigest()
            intelligence_id = f"ci_{content_hash[:16]}"
            
            # Check cache
            cached = self._get_from_cache(intelligence_id)
            if cached:
                self._logger.debug(
                    LogCategory.WORKFLOW,
                    "Returning cached contextual intelligence",
                    id=intelligence_id
                )
                return Result.success(cached)
            
            # Extract classifications
            industry = self._classify_industry(combined_text)
            target_audience = self._classify_audience(combined_text)
            interaction_type = self._classify_interaction(combined_text)
            emotional_tone = self._classify_emotional_tone(combined_text, None)
            cultural_context = self._infer_cultural_context(combined_text, None)
            semantic_keywords = self._extract_semantic_keywords(combined_text)
            design_patterns = self._identify_design_patterns(combined_text)
            sentiment_score = self._calculate_sentiment(combined_text, None)
            
            # Calculate confidence based on keyword matches
            confidence = self._calculate_confidence(
                combined_text, industry, target_audience, interaction_type, emotional_tone
            )
            
            # Create intelligence object
            intelligence = ContextualIntelligence(
                id=intelligence_id,
                source_url=None,
                industry=industry,
                target_audience=target_audience,
                interaction_type=interaction_type,
                emotional_tone=emotional_tone,
                cultural_context=cultural_context,
                semantic_keywords=semantic_keywords,
                design_patterns=design_patterns,
                sentiment_score=sentiment_score,
                timestamp=datetime.now(),
                confidence=confidence,
                raw_description=project_brief,
                raw_comments=None
            )
            
            # Cache the result
            self._add_to_cache(intelligence)
            
            self._logger.info(
                LogCategory.WORKFLOW,
                "Extracted contextual intelligence",
                id=intelligence_id,
                industry=industry.value,
                audience=target_audience.value,
                interaction=interaction_type.value,
                tone=emotional_tone.value,
                confidence=confidence
            )
            
            return Result.success(intelligence)
            
        except Exception as e:
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Failed to extract contextual intelligence: {e}",
                error=str(e)
            )
            return Result.failure(f"Contextual intelligence extraction failed: {str(e)}")
    
    def extract_from_json(
        self,
        data: Dict[str, Any],
        source_url: Optional[str] = None
    ) -> Result[ContextualIntelligence]:
        """
        Extract contextual intelligence from JSON data.
        
        Args:
            data: JSON data dictionary
            source_url: Optional source URL
            
        Returns:
            Result containing ContextualIntelligence or error
        """
        try:
            # Extract text fields
            text_parts = []
            
            # Common field names
            for field in ["description", "title", "summary", "content", "text"]:
                if field in data and data[field]:
                    text_parts.append(str(data[field]))
            
            # Extract comments if available
            comments = None
            if "comments" in data and isinstance(data["comments"], list):
                comments = [str(c) for c in data["comments"] if c]
            
            # Combine text parts
            combined_text = " ".join(text_parts)
            
            if not combined_text:
                return Result.failure("No extractable text found in JSON data")
            
            return self.extract_from_text(combined_text, source_url, comments)
            
        except Exception as e:
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Failed to extract from JSON: {e}",
                error=str(e)
            )
            return Result.failure(f"JSON extraction failed: {str(e)}")
    
    def _classify_industry(self, text: str) -> Industry:
        """Classify industry from text using keyword matching"""
        text_lower = text.lower()
        scores = {}
        
        for industry, keywords in INDUSTRY_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in text_lower)
            if score > 0:
                scores[industry] = score
        
        if not scores:
            return Industry.OTHER
        
        # Return industry with highest score
        return max(scores.items(), key=lambda x: x[1])[0]
    
    def _classify_audience(self, text: str) -> TargetAudience:
        """Classify target audience from text using keyword matching"""
        text_lower = text.lower()
        scores = {}
        
        for audience, keywords in AUDIENCE_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in text_lower)
            if score > 0:
                scores[audience] = score
        
        if not scores:
            return TargetAudience.CONSUMER
        
        return max(scores.items(), key=lambda x: x[1])[0]
    
    def _classify_interaction(self, text: str) -> InteractionType:
        """Classify interaction type from text using keyword matching"""
        text_lower = text.lower()
        scores = {}
        
        for interaction, keywords in INTERACTION_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in text_lower)
            if score > 0:
                scores[interaction] = score
        
        if not scores:
            return InteractionType.OTHER
        
        return max(scores.items(), key=lambda x: x[1])[0]
    
    def _classify_emotional_tone(
        self,
        text: str,
        comments: Optional[List[str]] = None
    ) -> EmotionalTone:
        """Classify emotional tone from text and comments"""
        text_lower = text.lower()
        
        # Include comments if available
        if comments:
            text_lower += " " + " ".join(c.lower() for c in comments)
        
        scores = {}
        
        for tone, keywords in EMOTIONAL_TONE_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in text_lower)
            if score > 0:
                scores[tone] = score
        
        if not scores:
            return EmotionalTone.PROFESSIONAL
        
        return max(scores.items(), key=lambda x: x[1])[0]
    
    def _infer_cultural_context(
        self,
        text: str,
        source_url: Optional[str] = None
    ) -> CulturalContext:
        """Infer cultural context from text and URL"""
        text_lower = text.lower()
        
        # Check URL for regional indicators
        if source_url:
            url_lower = source_url.lower()
            
            # Domain TLD indicators
            if any(tld in url_lower for tld in [".us", ".ca", ".mx"]):
                return CulturalContext.NORTH_AMERICA
            elif any(tld in url_lower for tld in [".uk", ".de", ".fr", ".es", ".it"]):
                return CulturalContext.EUROPE
            elif any(tld in url_lower for tld in [".jp", ".kr", ".cn", ".in", ".au"]):
                return CulturalContext.ASIA_PACIFIC
            elif any(tld in url_lower for tld in [".br", ".ar", ".mx"]):
                return CulturalContext.LATIN_AMERICA
            elif any(tld in url_lower for tld in [".ae", ".sa", ".eg"]):
                return CulturalContext.MIDDLE_EAST
        
        # Text-based inference
        region_keywords = {
            CulturalContext.NORTH_AMERICA: {"american", "usa", "canada", "north america"},
            CulturalContext.EUROPE: {"european", "europe", "uk", "british", "german", "french"},
            CulturalContext.ASIA_PACIFIC: {"asia", "pacific", "japan", "korea", "china", "india"},
            CulturalContext.LATIN_AMERICA: {"latin america", "brazil", "mexico", "argentina"},
            CulturalContext.MIDDLE_EAST: {"middle east", "arab", "gulf", "dubai", "riyadh"},
            CulturalContext.AFRICA: {"africa", "nigeria", "south africa", "kenya"}
        }
        
        for region, keywords in region_keywords.items():
            if any(kw in text_lower for kw in keywords):
                return region
        
        return CulturalContext.GLOBAL
    
    def _extract_semantic_keywords(self, text: str) -> List[str]:
        """Extract semantic keywords from text"""
        # Tokenize and filter
        words = re.findall(r'\b[a-z]{3,}\b', text.lower())
        
        # Remove common stop words
        stop_words = {
            "the", "and", "for", "are", "but", "not", "you", "all", "can",
            "had", "her", "was", "one", "our", "out", "with", "this", "that",
            "from", "they", "will", "have", "been", "more", "when", "into",
            "some", "than", "them", "very", "just", "over", "such", "your",
            "about", "would", "which", "their", "said", "each", "does", "she",
            "both", "after", "also", "should", "being", "were", "could"
        }
        
        keywords = [w for w in words if w not in stop_words]
        
        # Count frequency and return top keywords
        from collections import Counter
        keyword_counts = Counter(keywords)
        
        # Return top 20 most frequent keywords
        return [kw for kw, _ in keyword_counts.most_common(20)]
    
    def _identify_design_patterns(self, text: str) -> List[DesignPattern]:
        """Identify design patterns mentioned in text"""
        text_lower = text.lower()
        found_patterns = []
        
        for pattern, keywords in DESIGN_PATTERN_KEYWORDS.items():
            if any(kw in text_lower for kw in keywords):
                found_patterns.append(pattern)
        
        return found_patterns
    
    def _calculate_sentiment(
        self,
        text: str,
        comments: Optional[List[str]] = None
    ) -> float:
        """
        Calculate sentiment score (-1 to 1).
        
        Simplified implementation. Production would use NLP library.
        """
        text_lower = text.lower()
        
        # Include comments if available
        if comments:
            text_lower += " " + " ".join(c.lower() for c in comments)
        
        # Count positive and negative words
        positive_count = sum(1 for word in POSITIVE_WORDS if word in text_lower)
        negative_count = sum(1 for word in NEGATIVE_WORDS if word in text_lower)
        
        total = positive_count + negative_count
        if total == 0:
            return 0.0
        
        # Normalize to -1 to 1 range
        return (positive_count - negative_count) / total
    
    def _calculate_confidence(
        self,
        text: str,
        industry: Industry,
        audience: TargetAudience,
        interaction: InteractionType,
        tone: EmotionalTone
    ) -> float:
        """Calculate confidence score based on keyword match strength"""
        text_lower = text.lower()
        
        # Count keyword matches for each classification
        industry_matches = sum(
            1 for kw in INDUSTRY_KEYWORDS[industry] if kw in text_lower
        )
        audience_matches = sum(
            1 for kw in AUDIENCE_KEYWORDS[audience] if kw in text_lower
        )
        interaction_matches = sum(
            1 for kw in INTERACTION_KEYWORDS[interaction] if kw in text_lower
        )
        tone_matches = sum(
            1 for kw in EMOTIONAL_TONE_KEYWORDS[tone] if kw in text_lower
        )
        
        # Calculate base confidence from matches
        total_matches = industry_matches + audience_matches + interaction_matches + tone_matches
        
        # Normalize confidence (0.5 to 1.0 range)
        confidence = 0.5 + min(total_matches / 20.0, 0.5)
        
        return round(confidence, 2)
    
    def _get_from_cache(self, intelligence_id: str) -> Optional[ContextualIntelligence]:
        """Get intelligence from cache if not expired"""
        if intelligence_id in self._cache:
            intelligence, cached_at = self._cache[intelligence_id]
            age = (datetime.now() - cached_at).total_seconds()
            
            if age < self._cache_ttl:
                return intelligence
            else:
                # Remove expired entry
                del self._cache[intelligence_id]
        
        return None
    
    def _add_to_cache(self, intelligence: ContextualIntelligence) -> None:
        """Add intelligence to cache"""
        self._cache[intelligence.id] = (intelligence, datetime.now())
    
    def clear_cache(self) -> None:
        """Clear all cached intelligence"""
        self._cache.clear()
        self._logger.debug(LogCategory.WORKFLOW, "Contextual intelligence cache cleared")
    
    def to_dict(self, intelligence: ContextualIntelligence) -> Dict[str, Any]:
        """Convert intelligence to dictionary for JSON serialization"""
        return {
            "id": intelligence.id,
            "source_url": intelligence.source_url,
            "industry": intelligence.industry.value,
            "target_audience": intelligence.target_audience.value,
            "interaction_type": intelligence.interaction_type.value,
            "emotional_tone": intelligence.emotional_tone.value,
            "cultural_context": intelligence.cultural_context.value,
            "semantic_keywords": intelligence.semantic_keywords,
            "design_patterns": [p.value for p in intelligence.design_patterns],
            "sentiment_score": intelligence.sentiment_score,
            "timestamp": intelligence.timestamp.isoformat(),
            "confidence": intelligence.confidence
        }
    
    def from_dict(self, data: Dict[str, Any]) -> ContextualIntelligence:
        """Create intelligence from dictionary"""
        return ContextualIntelligence(
            id=data["id"],
            source_url=data.get("source_url"),
            industry=Industry(data["industry"]),
            target_audience=TargetAudience(data["target_audience"]),
            interaction_type=InteractionType(data["interaction_type"]),
            emotional_tone=EmotionalTone(data["emotional_tone"]),
            cultural_context=CulturalContext(data["cultural_context"]),
            semantic_keywords=data["semantic_keywords"],
            design_patterns=[DesignPattern(p) for p in data["design_patterns"]],
            sentiment_score=data["sentiment_score"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            confidence=data["confidence"]
        )


# ============================================================================
# Utility Functions
# ============================================================================

def create_intelligence_engine(cache_ttl_seconds: int = 86400) -> ContextualIntelligenceEngine:
    """Factory function to create a contextual intelligence engine"""
    return ContextualIntelligenceEngine(cache_ttl_seconds)
