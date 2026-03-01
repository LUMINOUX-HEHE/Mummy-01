"""
Phase 3: Emotional-to-Design Translation System

Creates a deterministic mapping system from emotional intent to design tokens.
All styling must trace back to emotional intent. No random styling allowed.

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

from .emotional_intent import EmotionalIntent


# ============================================================================
# Enums
# ============================================================================

class SpacingScale(str, Enum):
    """Spacing scale options"""
    TIGHT = "tight"
    NORMAL = "normal"
    WIDE = "wide"
    SPACIOUS = "spacious"


class BorderRadius(str, Enum):
    """Border radius options"""
    SHARP = "sharp"
    SMALL = "small"
    MEDIUM = "medium"
    LARGE = "large"
    ROUND = "round"


class ColorContrast(str, Enum):
    """Color contrast options"""
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    VERY_HIGH = "very_high"


class AnimationSpeed(str, Enum):
    """Animation speed options"""
    NONE = "none"
    SLOW = "slow"
    CALM = "calm"
    NORMAL = "normal"
    FAST = "fast"


class TypographyWeight(str, Enum):
    """Typography weight options"""
    LIGHT = "light"
    REGULAR = "regular"
    MEDIUM = "medium"
    BOLD = "bold"


class SemanticDensity(str, Enum):
    """Semantic density options"""
    MINIMAL = "minimal"
    BALANCED = "balanced"
    DENSE = "dense"


class TokenSource(str, Enum):
    """Design token source"""
    DETERMINISTIC_MAPPING = "deterministic_mapping"
    CUSTOM_OVERRIDE = "custom_override"


# ============================================================================
# Data Classes
# ============================================================================

@dataclass
class ColorPalette:
    """Color palette definition"""
    primary: str
    secondary: str
    accent: str
    background: str
    text: str
    success: str = "#10B981"
    warning: str = "#F59E0B"
    error: str = "#EF4444"
    additional: List[str] = field(default_factory=list)


@dataclass
class Typography:
    """Typography definition"""
    primary_font: str
    secondary_font: Optional[str] = None
    heading_font: Optional[str] = None
    font_sizes: Dict[str, str] = field(default_factory=dict)
    line_heights: Dict[str, str] = field(default_factory=dict)


@dataclass
class Shadows:
    """Shadow definitions"""
    sm: Optional[str] = None
    md: Optional[str] = None
    lg: Optional[str] = None
    xl: Optional[str] = None


@dataclass
class Transitions:
    """Transition definitions"""
    duration: str = "300ms"
    easing: str = "ease-in-out"


@dataclass
class DesignTokens:
    """Complete design token set"""
    spacing_scale: SpacingScale
    border_radius: BorderRadius
    color_contrast: ColorContrast
    animation_speed: AnimationSpeed
    typography_weight: TypographyWeight
    semantic_density: SemanticDensity
    color_palette: Optional[ColorPalette] = None
    typography: Optional[Typography] = None
    shadows: Optional[Shadows] = None
    transitions: Optional[Transitions] = None


@dataclass
class DesignTokenSet:
    """Design token set with metadata"""
    id: str
    emotional_intent: EmotionalIntent
    tokens: DesignTokens
    token_source: TokenSource
    timestamp: datetime = field(default_factory=datetime.now)
    overrides_applied: Dict[str, Any] = field(default_factory=dict)


# ============================================================================
# Deterministic Token Mappings
# ============================================================================

# Base token mappings for each emotional intent
BASE_TOKEN_MAPPINGS: Dict[EmotionalIntent, Dict[str, str]] = {
    EmotionalIntent.TRUST: {
        "spacing_scale": "wide",
        "border_radius": "medium",
        "color_contrast": "moderate",
        "animation_speed": "calm",
        "typography_weight": "regular",
        "semantic_density": "balanced"
    },
    EmotionalIntent.URGENCY: {
        "spacing_scale": "tight",
        "border_radius": "sharp",
        "color_contrast": "high",
        "animation_speed": "fast",
        "typography_weight": "bold",
        "semantic_density": "dense"
    },
    EmotionalIntent.FOCUS: {
        "spacing_scale": "normal",
        "border_radius": "small",
        "color_contrast": "high",
        "animation_speed": "none",
        "typography_weight": "medium",
        "semantic_density": "minimal"
    },
    EmotionalIntent.CREATIVITY: {
        "spacing_scale": "wide",
        "border_radius": "large",
        "color_contrast": "moderate",
        "animation_speed": "normal",
        "typography_weight": "regular",
        "semantic_density": "balanced"
    },
    EmotionalIntent.EXPLORATION: {
        "spacing_scale": "wide",
        "border_radius": "medium",
        "color_contrast": "moderate",
        "animation_speed": "calm",
        "typography_weight": "regular",
        "semantic_density": "minimal"
    },
    EmotionalIntent.AUTHORITY: {
        "spacing_scale": "normal",
        "border_radius": "small",
        "color_contrast": "high",
        "animation_speed": "calm",
        "typography_weight": "bold",
        "semantic_density": "dense"
    },
    EmotionalIntent.COMFORT: {
        "spacing_scale": "wide",
        "border_radius": "large",
        "color_contrast": "low",
        "animation_speed": "slow",
        "typography_weight": "light",
        "semantic_density": "minimal"
    },
    EmotionalIntent.PRECISION: {
        "spacing_scale": "tight",
        "border_radius": "sharp",
        "color_contrast": "very_high",
        "animation_speed": "none",
        "typography_weight": "medium",
        "semantic_density": "dense"
    }
}

# Color palette mappings
COLOR_PALETTE_MAPPINGS: Dict[EmotionalIntent, ColorPalette] = {
    EmotionalIntent.TRUST: ColorPalette(
        primary="#2563EB",
        secondary="#64748B",
        accent="#3B82F6",
        background="#F8FAFC",
        text="#1E293B"
    ),
    EmotionalIntent.URGENCY: ColorPalette(
        primary="#DC2626",
        secondary="#F97316",
        accent="#EF4444",
        background="#FEF2F2",
        text="#7F1D1D"
    ),
    EmotionalIntent.FOCUS: ColorPalette(
        primary="#1E40AF",
        secondary="#475569",
        accent="#3B82F6",
        background="#FFFFFF",
        text="#0F172A"
    ),
    EmotionalIntent.CREATIVITY: ColorPalette(
        primary="#8B5CF6",
        secondary="#EC4899",
        accent="#A855F7",
        background="#FAF5FF",
        text="#581C87"
    ),
    EmotionalIntent.EXPLORATION: ColorPalette(
        primary="#059669",
        secondary="#10B981",
        accent="#34D399",
        background="#ECFDF5",
        text="#064E3B"
    ),
    EmotionalIntent.AUTHORITY: ColorPalette(
        primary="#1E3A8A",
        secondary="#1E40AF",
        accent="#2563EB",
        background="#F8FAFC",
        text="#0F172A"
    ),
    EmotionalIntent.COMFORT: ColorPalette(
        primary="#6366F1",
        secondary="#818CF8",
        accent="#A5B4FC",
        background="#EEF2FF",
        text="#312E81"
    ),
    EmotionalIntent.PRECISION: ColorPalette(
        primary="#0F172A",
        secondary="#334155",
        accent="#475569",
        background="#FFFFFF",
        text="#020617"
    )
}

# Typography mappings
TYPOGRAPHY_MAPPINGS: Dict[EmotionalIntent, Typography] = {
    EmotionalIntent.TRUST: Typography(
        primary_font="Inter",
        secondary_font="system-ui",
        heading_font="Inter",
        font_sizes={
            "xs": "0.75rem",
            "sm": "0.875rem",
            "md": "1rem",
            "lg": "1.125rem",
            "xl": "1.25rem",
            "2xl": "1.5rem",
            "3xl": "1.875rem"
        },
        line_heights={
            "tight": "1.25",
            "normal": "1.5",
            "relaxed": "1.75"
        }
    ),
    EmotionalIntent.URGENCY: Typography(
        primary_font="system-ui",
        secondary_font="sans-serif",
        heading_font="system-ui",
        font_sizes={
            "xs": "0.875rem",
            "sm": "1rem",
            "md": "1.125rem",
            "lg": "1.25rem",
            "xl": "1.5rem",
            "2xl": "2rem",
            "3xl": "2.5rem"
        },
        line_heights={
            "tight": "1.1",
            "normal": "1.3",
            "relaxed": "1.5"
        }
    ),
    EmotionalIntent.FOCUS: Typography(
        primary_font="Georgia",
        secondary_font="system-ui",
        heading_font="Georgia",
        font_sizes={
            "xs": "0.875rem",
            "sm": "1rem",
            "md": "1.125rem",
            "lg": "1.25rem",
            "xl": "1.5rem",
            "2xl": "1.875rem",
            "3xl": "2.25rem"
        },
        line_heights={
            "tight": "1.4",
            "normal": "1.6",
            "relaxed": "1.8"
        }
    ),
    EmotionalIntent.CREATIVITY: Typography(
        primary_font="Poppins",
        secondary_font="system-ui",
        heading_font="Poppins",
        font_sizes={
            "xs": "0.75rem",
            "sm": "0.875rem",
            "md": "1rem",
            "lg": "1.25rem",
            "xl": "1.5rem",
            "2xl": "2rem",
            "3xl": "2.5rem"
        },
        line_heights={
            "tight": "1.2",
            "normal": "1.5",
            "relaxed": "1.8"
        }
    ),
    EmotionalIntent.EXPLORATION: Typography(
        primary_font="Open Sans",
        secondary_font="system-ui",
        heading_font="Open Sans",
        font_sizes={
            "xs": "0.75rem",
            "sm": "0.875rem",
            "md": "1rem",
            "lg": "1.125rem",
            "xl": "1.25rem",
            "2xl": "1.5rem",
            "3xl": "1.875rem"
        },
        line_heights={
            "tight": "1.3",
            "normal": "1.6",
            "relaxed": "1.9"
        }
    ),
    EmotionalIntent.AUTHORITY: Typography(
        primary_font="Merriweather",
        secondary_font="system-ui",
        heading_font="Merriweather",
        font_sizes={
            "xs": "0.75rem",
            "sm": "0.875rem",
            "md": "1rem",
            "lg": "1.125rem",
            "xl": "1.25rem",
            "2xl": "1.5rem",
            "3xl": "1.875rem"
        },
        line_heights={
            "tight": "1.2",
            "normal": "1.5",
            "relaxed": "1.7"
        }
    ),
    EmotionalIntent.COMFORT: Typography(
        primary_font="Lato",
        secondary_font="system-ui",
        heading_font="Lato",
        font_sizes={
            "xs": "0.875rem",
            "sm": "1rem",
            "md": "1.125rem",
            "lg": "1.25rem",
            "xl": "1.5rem",
            "2xl": "1.875rem",
            "3xl": "2.25rem"
        },
        line_heights={
            "tight": "1.4",
            "normal": "1.7",
            "relaxed": "2.0"
        }
    ),
    EmotionalIntent.PRECISION: Typography(
        primary_font="JetBrains Mono",
        secondary_font="system-ui",
        heading_font="system-ui",
        font_sizes={
            "xs": "0.75rem",
            "sm": "0.875rem",
            "md": "1rem",
            "lg": "1.125rem",
            "xl": "1.25rem",
            "2xl": "1.5rem",
            "3xl": "1.75rem"
        },
        line_heights={
            "tight": "1.2",
            "normal": "1.4",
            "relaxed": "1.6"
        }
    )
}

# Shadow mappings - Updated for "Dominant" premium UI depth
SHADOW_MAPPINGS: Dict[EmotionalIntent, Shadows] = {
    EmotionalIntent.TRUST: Shadows(
        sm="0 2px 4px rgba(0,0,0,0.02), 0 1px 0 rgba(0,0,0,0.01)",
        md="0 4px 12px rgba(0,0,0,0.03), 0 2px 4px rgba(0,0,0,0.02)",
        lg="0 12px 24px rgba(0,0,0,0.04), 0 4px 8px rgba(0,0,0,0.02)",
        xl="0 24px 48px rgba(0,0,0,0.06), 0 8px 16px rgba(0,0,0,0.02)"
    ),
    EmotionalIntent.URGENCY: Shadows(
        sm="0 2px 4px 0 rgb(0 0 0 / 0.1)",
        md="0 4px 8px 0 rgb(0 0 0 / 0.15)",
        lg="0 8px 16px 0 rgb(0 0 0 / 0.2)",
        xl="0 16px 32px 0 rgb(0 0 0 / 0.25)"
    ),
    EmotionalIntent.FOCUS: Shadows(sm=None, md=None, lg=None, xl=None),
    EmotionalIntent.CREATIVITY: Shadows(
        sm="0 4px 10px rgba(139, 92, 246, 0.08)",
        md="0 12px 24px rgba(139, 92, 246, 0.12)",
        lg="0 24px 48px rgba(139, 92, 246, 0.16)",
        xl="0 40px 80px rgba(139, 92, 246, 0.2)"
    ),
    EmotionalIntent.EXPLORATION: Shadows(
        sm="0 2px 5px rgba(0,0,0,0.05)",
        md="0 5px 15px rgba(0,0,0,0.1)",
        lg="0 15px 35px rgba(0,0,0,0.15)",
        xl="0 30px 60px rgba(0,0,0,0.2)"
    ),
    EmotionalIntent.AUTHORITY: Shadows(
        sm="0 1px 2px rgba(0,0,0,0.05)",
        md="0 8px 16px rgba(0,0,0,0.08)",
        lg="0 16px 32px rgba(0,0,0,0.12)",
        xl="0 32px 64px rgba(0,0,0,0.16)"
    ),
    EmotionalIntent.COMFORT: Shadows(
        sm="0 4px 6px rgba(99, 102, 241, 0.04)",
        md="0 10px 15px rgba(99, 102, 241, 0.06)",
        lg="0 20px 25px rgba(99, 102, 241, 0.08)",
        xl="0 30px 50px rgba(99, 102, 241, 0.1)"
    ),
    EmotionalIntent.PRECISION: Shadows(sm=None, md=None, lg=None, xl=None)
}

# Transition mappings - Updated for "Dominant" premium snappy feel
TRANSITION_MAPPINGS: Dict[EmotionalIntent, Transitions] = {
    EmotionalIntent.TRUST: Transitions(duration="400ms", easing="cubic-bezier(0.23, 1, 0.32, 1)"),
    EmotionalIntent.URGENCY: Transitions(duration="200ms", easing="cubic-bezier(0.4, 0, 0.2, 1)"),
    EmotionalIntent.FOCUS: Transitions(duration="0ms", easing="none"),
    EmotionalIntent.CREATIVITY: Transitions(duration="500ms", easing="cubic-bezier(0.23, 1, 0.32, 1)"),
    EmotionalIntent.EXPLORATION: Transitions(duration="400ms", easing="cubic-bezier(0.23, 1, 0.32, 1)"),
    EmotionalIntent.AUTHORITY: Transitions(duration="300ms", easing="cubic-bezier(0.23, 1, 0.32, 1)"),
    EmotionalIntent.COMFORT: Transitions(duration="600ms", easing="cubic-bezier(0.4, 0, 0.2, 1)"),
    EmotionalIntent.PRECISION: Transitions(duration="0ms", easing="none")
}


# ============================================================================
# Main Class
# ============================================================================

class DesignTranslationEngine:
    """
    Creates a deterministic mapping system from emotional intent to design tokens.
    
    All styling must trace back to emotional intent. No random styling allowed.
    """
    
    def __init__(self, registry_path: Optional[Path] = None):
        """
        Initialize the design translation engine.
        
        Args:
            registry_path: Optional path to custom token registry JSON file
        """
        self._logger = get_logger()
        self._registry_path = registry_path
        self._custom_registry: Optional[Dict[str, Any]] = None
        
        if registry_path and registry_path.exists():
            self._load_custom_registry()
        
        self._logger.info(
            LogCategory.WORKFLOW,
            "Design Translation Engine initialized",
            registry_path=str(registry_path) if registry_path else "default"
        )
    
    def translate_intent_to_tokens(
        self,
        emotional_intent: EmotionalIntent,
        cultural_context: Optional[str] = None,
        industry: Optional[str] = None,
        custom_overrides: Optional[Dict[str, Any]] = None
    ) -> Result[DesignTokenSet]:
        """
        Translate emotional intent to design tokens deterministically.
        
        Args:
            emotional_intent: The emotional intent to translate
            cultural_context: Optional cultural context for overrides
            industry: Optional industry for overrides
            custom_overrides: Optional custom token overrides
            
        Returns:
            Result containing DesignTokenSet or error
        """
        try:
            # Generate unique ID
            content_hash = hashlib.md5(
                (emotional_intent.value + str(cultural_context) + 
                 str(industry) + str(custom_overrides)).encode()
            ).hexdigest()
            token_set_id = f"dt_{content_hash[:16]}"
            
            # Get base tokens from deterministic mapping
            base_mapping = BASE_TOKEN_MAPPINGS[emotional_intent]
            
            # Create design tokens
            tokens = DesignTokens(
                spacing_scale=SpacingScale(base_mapping["spacing_scale"]),
                border_radius=BorderRadius(base_mapping["border_radius"]),
                color_contrast=ColorContrast(base_mapping["color_contrast"]),
                animation_speed=AnimationSpeed(base_mapping["animation_speed"]),
                typography_weight=TypographyWeight(base_mapping["typography_weight"]),
                semantic_density=SemanticDensity(base_mapping["semantic_density"]),
                color_palette=COLOR_PALETTE_MAPPINGS[emotional_intent],
                typography=TYPOGRAPHY_MAPPINGS[emotional_intent],
                shadows=SHADOW_MAPPINGS[emotional_intent],
                transitions=TRANSITION_MAPPINGS[emotional_intent]
            )
            
            # Apply cultural overrides if provided
            overrides_applied = {}
            if cultural_context and self._custom_registry:
                cultural_overrides = self._apply_cultural_overrides(
                    emotional_intent, cultural_context, tokens
                )
                if cultural_overrides:
                    overrides_applied["cultural"] = cultural_overrides
            
            # Apply industry overrides if provided
            if industry and self._custom_registry:
                industry_overrides = self._apply_industry_overrides(
                    emotional_intent, industry, tokens
                )
                if industry_overrides:
                    overrides_applied["industry"] = industry_overrides
            
            # Apply custom overrides if provided
            if custom_overrides:
                self._apply_custom_overrides(tokens, custom_overrides)
                overrides_applied["custom"] = custom_overrides
            
            # Determine token source
            token_source = (
                TokenSource.CUSTOM_OVERRIDE if overrides_applied 
                else TokenSource.DETERMINISTIC_MAPPING
            )
            
            # Create token set
            token_set = DesignTokenSet(
                id=token_set_id,
                emotional_intent=emotional_intent,
                tokens=tokens,
                token_source=token_source,
                overrides_applied=overrides_applied
            )
            
            self._logger.info(
                LogCategory.WORKFLOW,
                "Emotional intent translated to design tokens",
                intent=emotional_intent.value,
                token_set_id=token_set_id,
                token_source=token_source.value,
                overrides=overrides_applied
            )
            
            return Result.success(token_set)
            
        except Exception as e:
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Failed to translate intent to tokens: {e}",
                error=str(e)
            )
            return Result.failure(f"Design token translation failed: {str(e)}")
    
    def _load_custom_registry(self) -> None:
        """Load custom token registry from file"""
        try:
            with open(self._registry_path, 'r') as f:
                self._custom_registry = json.load(f)
            
            self._logger.info(
                LogCategory.WORKFLOW,
                "Custom token registry loaded",
                path=str(self._registry_path)
            )
        except Exception as e:
            self._logger.warning(
                LogCategory.WORKFLOW,
                f"Failed to load custom registry: {e}",
                error=str(e)
            )
            self._custom_registry = None
    
    def _apply_cultural_overrides(
        self,
        intent: EmotionalIntent,
        cultural_context: str,
        tokens: DesignTokens
    ) -> Optional[Dict[str, Any]]:
        """Apply cultural-specific token overrides"""
        if not self._custom_registry or "cultural_overrides" not in self._custom_registry:
            return None
        
        cultural_overrides = self._custom_registry["cultural_overrides"]
        if cultural_context not in cultural_overrides:
            return None
        
        context_data = cultural_overrides[cultural_context]
        if intent.value not in context_data:
            return None
        
        overrides = context_data[intent.value].get("overrides", {})
        
        # Apply color palette overrides
        if "color_palette" in overrides and tokens.color_palette:
            for key, value in overrides["color_palette"].items():
                if hasattr(tokens.color_palette, key):
                    setattr(tokens.color_palette, key, value)
        
        return overrides
    
    def _apply_industry_overrides(
        self,
        intent: EmotionalIntent,
        industry: str,
        tokens: DesignTokens
    ) -> Optional[Dict[str, Any]]:
        """Apply industry-specific token overrides"""
        if not self._custom_registry or "industry_overrides" not in self._custom_registry:
            return None
        
        industry_overrides = self._custom_registry["industry_overrides"]
        if industry not in industry_overrides:
            return None
        
        industry_data = industry_overrides[industry]
        if intent.value not in industry_data:
            return None
        
        overrides = industry_data[intent.value].get("overrides", {})
        
        # Apply token overrides
        for key, value in overrides.items():
            if hasattr(tokens, key):
                # Convert string to enum if needed
                if key in ["spacing_scale", "border_radius", "color_contrast", 
                          "animation_speed", "typography_weight", "semantic_density"]:
                    enum_type = {
                        "spacing_scale": SpacingScale,
                        "border_radius": BorderRadius,
                        "color_contrast": ColorContrast,
                        "animation_speed": AnimationSpeed,
                        "typography_weight": TypographyWeight,
                        "semantic_density": SemanticDensity
                    }[key]
                    setattr(tokens, key, enum_type(value))
                else:
                    setattr(tokens, key, value)
        
        return overrides
    
    def _apply_custom_overrides(
        self,
        tokens: DesignTokens,
        overrides: Dict[str, Any]
    ) -> None:
        """Apply custom token overrides"""
        for key, value in overrides.items():
            if hasattr(tokens, key):
                # Handle nested objects
                if key == "color_palette" and tokens.color_palette:
                    for pk, pv in value.items():
                        if hasattr(tokens.color_palette, pk):
                            setattr(tokens.color_palette, pk, pv)
                elif key == "typography" and tokens.typography:
                    for tk, tv in value.items():
                        if hasattr(tokens.typography, tk):
                            setattr(tokens.typography, tk, tv)
                elif key == "shadows" and tokens.shadows:
                    for sk, sv in value.items():
                        if hasattr(tokens.shadows, sk):
                            setattr(tokens.shadows, sk, sv)
                elif key == "transitions" and tokens.transitions:
                    for trk, trv in value.items():
                        if hasattr(tokens.transitions, trk):
                            setattr(tokens.transitions, trk, trv)
                else:
                    # Convert string to enum if needed
                    if key in ["spacing_scale", "border_radius", "color_contrast", 
                              "animation_speed", "typography_weight", "semantic_density"]:
                        enum_type = {
                            "spacing_scale": SpacingScale,
                            "border_radius": BorderRadius,
                            "color_contrast": ColorContrast,
                            "animation_speed": AnimationSpeed,
                            "typography_weight": TypographyWeight,
                            "semantic_density": SemanticDensity
                        }[key]
                        setattr(tokens, key, enum_type(value))
                    else:
                        setattr(tokens, key, value)
    
    def get_token_for_frontend(
        self,
        token_set: DesignTokenSet,
        format: str = "css"
    ) -> Result[str]:
        """
        Export design tokens for frontend use.
        
        Args:
            token_set: The design token set to export
            format: Output format (css, scss, json, tailwind)
            
        Returns:
            Result containing formatted tokens or error
        """
        try:
            if format == "css":
                return Result.success(self._to_css(token_set))
            elif format == "scss":
                return Result.success(self._to_scss(token_set))
            elif format == "json":
                return Result.success(self._to_json(token_set))
            elif format == "tailwind":
                return Result.success(self._to_tailwind(token_set))
            else:
                return Result.failure(f"Unsupported format: {format}")
        except Exception as e:
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Failed to export tokens: {e}",
                error=str(e)
            )
            return Result.failure(f"Token export failed: {str(e)}")
    
    def _to_css(self, token_set: DesignTokenSet) -> str:
        """Convert tokens to CSS variables"""
        tokens = token_set.tokens
        lines = [":root {"]
        
        # Spacing
        spacing_values = {
            "tight": "0.5rem",
            "normal": "1rem",
            "wide": "1.5rem",
            "spacious": "2rem"
        }
        lines.append(f"  --spacing-scale: {spacing_values[tokens.spacing_scale.value]};")
        
        # Border radius
        radius_values = {
            "sharp": "0",
            "small": "0.25rem",
            "medium": "0.5rem",
            "large": "1rem",
            "round": "9999px"
        }
        lines.append(f"  --border-radius: {radius_values[tokens.border_radius.value]};")
        
        # Color palette
        if tokens.color_palette:
            lines.append(f"  --color-primary: {tokens.color_palette.primary};")
            lines.append(f"  --color-secondary: {tokens.color_palette.secondary};")
            lines.append(f"  --color-accent: {tokens.color_palette.accent};")
            lines.append(f"  --color-background: {tokens.color_palette.background};")
            lines.append(f"  --color-text: {tokens.color_palette.text};")
        
        # Typography
        if tokens.typography:
            lines.append(f"  --font-primary: {tokens.typography.primary_font};")
            if tokens.typography.secondary_font:
                lines.append(f"  --font-secondary: {tokens.typography.secondary_font};")
        
        # Transitions
        if tokens.transitions:
            lines.append(f"  --transition-duration: {tokens.transitions.duration};")
            lines.append(f"  --transition-easing: {tokens.transitions.easing};")
        
        lines.append("}")
        return "\n".join(lines)
    
    def _to_scss(self, token_set: DesignTokenSet) -> str:
        """Convert tokens to SCSS variables"""
        css = self._to_css(token_set)
        return css.replace(":root", "$tokens").replace("--", "$")
    
    def _to_json(self, token_set: DesignTokenSet) -> str:
        """Convert tokens to JSON"""
        return json.dumps(self.to_dict(token_set), indent=2)
    
    def _to_tailwind(self, token_set: DesignTokenSet) -> str:
        """Convert tokens to Tailwind CSS config"""
        tokens = token_set.tokens
        config = {
            "theme": {
                "extend": {}
            }
        }
        
        # Colors
        if tokens.color_palette:
            config["theme"]["extend"]["colors"] = {
                "primary": tokens.color_palette.primary,
                "secondary": tokens.color_palette.secondary,
                "accent": tokens.color_palette.accent,
                "background": tokens.color_palette.background,
                "text": tokens.color_palette.text
            }
        
        # Border radius
        radius_values = {
            "sharp": "0",
            "small": "0.25rem",
            "medium": "0.5rem",
            "large": "1rem",
            "round": "9999px"
        }
        config["theme"]["extend"]["borderRadius"] = {
            "DEFAULT": radius_values[tokens.border_radius.value]
        }
        
        # Typography
        if tokens.typography:
            config["theme"]["extend"]["fontFamily"] = {
                "sans": [tokens.typography.primary_font, "sans-serif"]
            }
        
        return json.dumps(config, indent=2)
    
    def to_dict(self, token_set: DesignTokenSet) -> Dict[str, Any]:
        """Convert token set to dictionary for JSON serialization"""
        tokens = token_set.tokens
        
        return {
            "id": token_set.id,
            "emotional_intent": token_set.emotional_intent.value,
            "tokens": {
                "spacing_scale": tokens.spacing_scale.value,
                "border_radius": tokens.border_radius.value,
                "color_contrast": tokens.color_contrast.value,
                "animation_speed": tokens.animation_speed.value,
                "typography_weight": tokens.typography_weight.value,
                "semantic_density": tokens.semantic_density.value,
                "color_palette": {
                    "primary": tokens.color_palette.primary,
                    "secondary": tokens.color_palette.secondary,
                    "accent": tokens.color_palette.accent,
                    "background": tokens.color_palette.background,
                    "text": tokens.color_palette.text,
                    "success": tokens.color_palette.success,
                    "warning": tokens.color_palette.warning,
                    "error": tokens.color_palette.error
                } if tokens.color_palette else None,
                "typography": {
                    "primary_font": tokens.typography.primary_font,
                    "secondary_font": tokens.typography.secondary_font,
                    "heading_font": tokens.typography.heading_font,
                    "font_sizes": tokens.typography.font_sizes,
                    "line_heights": tokens.typography.line_heights
                } if tokens.typography else None,
                "shadows": {
                    "sm": tokens.shadows.sm,
                    "md": tokens.shadows.md,
                    "lg": tokens.shadows.lg,
                    "xl": tokens.shadows.xl
                } if tokens.shadows else None,
                "transitions": {
                    "duration": tokens.transitions.duration,
                    "easing": tokens.transitions.easing
                } if tokens.transitions else None
            },
            "token_source": token_set.token_source.value,
            "overrides_applied": token_set.overrides_applied,
            "timestamp": token_set.timestamp.isoformat()
        }


# ============================================================================
# Utility Functions
# ============================================================================

def create_translation_engine(registry_path: Optional[Path] = None) -> DesignTranslationEngine:
    """Factory function to create a design translation engine"""
    return DesignTranslationEngine(registry_path)
