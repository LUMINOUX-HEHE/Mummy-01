# Resonance Model JSON Schemas

## 1. Contextual Intelligence Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "$id": "https://forge.ai/schemas/resonance/contextual_intelligence.json",
  "title": "Contextual Intelligence",
  "description": "Structured semantic and contextual intelligence extracted from design sources",
  "type": "object",
  "properties": {
    "id": {
      "type": "string",
      "description": "Unique identifier for this intelligence record"
    },
    "source_url": {
      "type": "string",
      "format": "uri",
      "description": "URL of the design source"
    },
    "industry": {
      "type": "string",
      "enum": [
        "fintech",
        "healthcare",
        "ecommerce",
        "education",
        "entertainment",
        "productivity",
        "social",
        "gaming",
        "travel",
        "food",
        "other"
      ],
      "description": "Industry classification"
    },
    "target_audience": {
      "type": "string",
      "enum": [
        "consumer",
        "enterprise",
        "small_business",
        "developer",
        "student",
        "senior",
        "children",
        "mixed"
      ],
      "description": "Target audience classification"
    },
    "interaction_type": {
      "type": "string",
      "enum": [
        "dashboard",
        "landing_page",
        "tool",
        "marketplace",
        "social_feed",
        "editor",
        "viewer",
        "form",
        "wizard",
        "other"
      ],
      "description": "Functional classification of interaction type"
    },
    "emotional_tone": {
      "type": "string",
      "enum": [
        "professional",
        "casual",
        "playful",
        "serious",
        "urgent",
        "calm",
        "energetic",
        "minimal",
        "luxurious",
        "friendly"
      ],
      "description": "Emotional tone detected from description/comments"
    },
    "cultural_context": {
      "type": "string",
      "enum": [
        "north_america",
        "europe",
        "asia_pacific",
        "latin_america",
        "middle_east",
        "africa",
        "global"
      ],
      "description": "Regional cultural context"
    },
    "semantic_keywords": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "minItems": 1,
      "maxItems": 20,
      "description": "Key semantic terms extracted from content"
    },
    "design_patterns": {
      "type": "array",
      "items": {
        "type": "string",
        "enum": [
          "card_layout",
          "sidebar_navigation",
          "top_navigation",
          "grid_layout",
          "list_view",
          "modal_dialog",
          "drawer_panel",
          "tabbed_interface",
          "split_view",
          "masonry_layout",
          "infinite_scroll",
          "pagination",
          "breadcrumb",
          "stepper",
          "accordion",
          "carousel",
          "hero_section",
          "feature_grid",
          "testimonials",
          "pricing_table"
        ]
      },
      "minItems": 1,
      "maxItems": 10,
      "description": "Identified design patterns"
    },
    "sentiment_score": {
      "type": "number",
      "minimum": -1,
      "maximum": 1,
      "description": "Sentiment analysis score (-1 negative, 0 neutral, 1 positive)"
    },
    "timestamp": {
      "type": "string",
      "format": "date-time",
      "description": "When this intelligence was extracted"
    },
    "confidence": {
      "type": "number",
      "minimum": 0,
      "maximum": 1,
      "description": "Confidence score for this intelligence extraction"
    }
  },
  "required": [
    "id",
    "industry",
    "target_audience",
    "interaction_type",
    "emotional_tone",
    "cultural_context",
    "semantic_keywords",
    "design_patterns",
    "timestamp"
  ]
}
```

## 2. Emotional Intent Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "$id": "https://forge.ai/schemas/resonance/emotional_intent.json",
  "title": "Emotional Intent",
  "description": "Emotional intent classification for a project",
  "type": "object",
  "properties": {
    "id": {
      "type": "string",
      "description": "Unique identifier for this intent classification"
    },
    "project_id": {
      "type": "string",
      "description": "Associated project identifier"
    },
    "emotional_intent": {
      "type": "string",
      "enum": [
        "Trust",
        "Urgency",
        "Focus",
        "Creativity",
        "Exploration",
        "Authority",
        "Comfort",
        "Precision"
      ],
      "description": "Primary emotional intent for the project"
    },
    "confidence": {
      "type": "number",
      "minimum": 0,
      "maximum": 1,
      "description": "Confidence score for this classification"
    },
    "rationale": {
      "type": "string",
      "description": "Explanation for why this intent was chosen"
    },
    "product_category": {
      "type": "string",
      "description": "Category of the product"
    },
    "user_type": {
      "type": "string",
      "enum": [
        "consumer",
        "enterprise",
        "small_business",
        "developer",
        "student",
        "senior",
        "children",
        "mixed"
      ],
      "description": "Primary user type"
    },
    "core_action": {
      "type": "string",
      "description": "Primary action users will perform"
    },
    "risk_level": {
      "type": "string",
      "enum": [
        "financial",
        "health",
        "creative",
        "casual",
        "informational"
      ],
      "description": "Risk level associated with the product"
    },
    "desired_emotional_state": {
      "type": "string",
      "description": "Desired emotional state for users"
    },
    "secondary_intents": {
      "type": "array",
      "items": {
        "type": "string",
        "enum": [
          "Trust",
          "Urgency",
          "Focus",
          "Creativity",
          "Exploration",
          "Authority",
          "Comfort",
          "Precision"
        ]
      },
      "maxItems": 3,
      "description": "Secondary emotional intents (optional)"
    },
    "locked": {
      "type": "boolean",
      "description": "Whether this intent is locked for generation"
    },
    "locked_at": {
      "type": "string",
      "format": "date-time",
      "description": "When the intent was locked"
    },
    "timestamp": {
      "type": "string",
      "format": "date-time",
      "description": "When this intent was classified"
    }
  },
  "required": [
    "id",
    "project_id",
    "emotional_intent",
    "confidence",
    "rationale",
    "product_category",
    "user_type",
    "core_action",
    "risk_level",
    "timestamp"
  ]
}
```

## 3. Design Tokens Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "$id": "https://forge.ai/schemas/resonance/design_tokens.json",
  "title": "Design Tokens",
  "description": "Design tokens derived from emotional intent",
  "type": "object",
  "properties": {
    "id": {
      "type": "string",
      "description": "Unique identifier for this token set"
    },
    "emotional_intent": {
      "type": "string",
      "enum": [
        "Trust",
        "Urgency",
        "Focus",
        "Creativity",
        "Exploration",
        "Authority",
        "Comfort",
        "Precision"
      ],
      "description": "Source emotional intent"
    },
    "tokens": {
      "type": "object",
      "properties": {
        "spacing_scale": {
          "type": "string",
          "enum": ["tight", "normal", "wide", "spacious"],
          "description": "Scale for spacing between elements"
        },
        "border_radius": {
          "type": "string",
          "enum": ["sharp", "small", "medium", "large", "round"],
          "description": "Border radius for elements"
        },
        "color_contrast": {
          "type": "string",
          "enum": ["low", "moderate", "high", "very_high"],
          "description": "Color contrast level"
        },
        "animation_speed": {
          "type": "string",
          "enum": ["none", "slow", "calm", "normal", "fast"],
          "description": "Animation speed"
        },
        "typography_weight": {
          "type": "string",
          "enum": ["light", "regular", "medium", "bold"],
          "description": "Typography weight"
        },
        "semantic_density": {
          "type": "string",
          "enum": ["minimal", "balanced", "dense"],
          "description": "Information density"
        },
        "color_palette": {
          "type": "object",
          "properties": {
            "primary": {"type": "string", "format": "color"},
            "secondary": {"type": "string", "format": "color"},
            "accent": {"type": "string", "format": "color"},
            "background": {"type": "string", "format": "color"},
            "text": {"type": "string", "format": "color"},
            "success": {"type": "string", "format": "color"},
            "warning": {"type": "string", "format": "color"},
            "error": {"type": "string", "format": "color"}
          },
          "required": ["primary", "secondary", "background", "text"]
        },
        "typography": {
          "type": "object",
          "properties": {
            "primary_font": {"type": "string"},
            "secondary_font": {"type": "string"},
            "heading_font": {"type": "string"},
            "font_sizes": {
              "type": "object",
              "properties": {
                "xs": {"type": "string"},
                "sm": {"type": "string"},
                "md": {"type": "string"},
                "lg": {"type": "string"},
                "xl": {"type": "string"},
                "2xl": {"type": "string"},
                "3xl": {"type": "string"}
              }
            },
            "line_heights": {
              "type": "object",
              "properties": {
                "tight": {"type": "string"},
                "normal": {"type": "string"},
                "relaxed": {"type": "string"}
              }
            }
          },
          "required": ["primary_font"]
        },
        "shadows": {
          "type": "object",
          "properties": {
            "sm": {"type": "string"},
            "md": {"type": "string"},
            "lg": {"type": "string"},
            "xl": {"type": "string"}
          }
        },
        "transitions": {
          "type": "object",
          "properties": {
            "duration": {"type": "string"},
            "easing": {"type": "string"}
          }
        }
      },
      "required": [
        "spacing_scale",
        "border_radius",
        "color_contrast",
        "animation_speed",
        "typography_weight",
        "semantic_density"
      ]
    },
    "token_source": {
      "type": "string",
      "enum": ["deterministic_mapping", "custom_override"],
      "description": "How these tokens were derived"
    },
    "timestamp": {
      "type": "string",
      "format": "date-time",
      "description": "When these tokens were generated"
    }
  },
  "required": [
    "id",
    "emotional_intent",
    "tokens",
    "timestamp"
  ]
}
```

## 4. Resonance Score Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "$id": "https://forge.ai/schemas/resonance/resonance_score.json",
  "title": "Resonance Score",
  "description": "Resonance score for generated UI",
  "type": "object",
  "properties": {
    "id": {
      "type": "string",
      "description": "Unique identifier for this score"
    },
    "project_id": {
      "type": "string",
      "description": "Associated project identifier"
    },
    "ui_id": {
      "type": "string",
      "description": "Identifier for the scored UI"
    },
    "resonance_score": {
      "type": "number",
      "minimum": 0,
      "maximum": 100,
      "description": "Overall resonance score (0-100)"
    },
    "breakdown": {
      "type": "object",
      "properties": {
        "clarity": {
          "type": "number",
          "minimum": 0,
          "maximum": 1,
          "description": "UI hierarchy validation score"
        },
        "flow": {
          "type": "number",
          "minimum": 0,
          "maximum": 1,
          "description": "Navigation logic consistency score"
        },
        "cultural_alignment": {
          "type": "number",
          "minimum": 0,
          "maximum": 1,
          "description": "Region-based token validation score"
        },
        "intent_consistency": {
          "type": "number",
          "minimum": 0,
          "maximum": 1,
          "description": "Match between emotional intent and actual UI"
        },
        "friction": {
          "type": "number",
          "minimum": 0,
          "maximum": 1,
          "description": "Unnecessary steps, clutter (lower is better)"
        },
        "ambiguity": {
          "type": "number",
          "minimum": 0,
          "maximum": 1,
          "description": "Unclear CTA or structure (lower is better)"
        }
      },
      "required": [
        "clarity",
        "flow",
        "cultural_alignment",
        "intent_consistency",
        "friction",
        "ambiguity"
      ]
    },
    "passes_threshold": {
      "type": "boolean",
      "description": "Whether score meets the threshold (>= 75)"
    },
    "threshold": {
      "type": "number",
      "default": 75,
      "description": "Threshold used for this evaluation"
    },
    "recommendations": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "category": {
            "type": "string",
            "enum": ["clarity", "flow", "cultural_alignment", "intent_consistency", "friction", "ambiguity"]
          },
          "issue": {"type": "string"},
          "suggestion": {"type": "string"},
          "priority": {
            "type": "string",
            "enum": ["high", "medium", "low"]
          }
        }
      },
      "description": "Recommendations for improvement"
    },
    "iteration": {
      "type": "integer",
      "minimum": 1,
      "description": "Iteration number for this score"
    },
    "timestamp": {
      "type": "string",
      "format": "date-time",
      "description": "When this score was calculated"
    }
  },
  "required": [
    "id",
    "project_id",
    "ui_id",
    "resonance_score",
    "breakdown",
    "passes_threshold",
    "timestamp"
  ]
}
```

## 5. Traceability Log Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "$id": "https://forge.ai/schemas/resonance/traceability.json",
  "title": "Traceability Log",
  "description": "Complete traceability chain from emotional intent to UI output",
  "type": "object",
  "properties": {
    "id": {
      "type": "string",
      "description": "Unique identifier for this traceability log"
    },
    "project_id": {
      "type": "string",
      "description": "Associated project identifier"
    },
    "emotional_intent": {
      "type": "string",
      "enum": [
        "Trust",
        "Urgency",
        "Focus",
        "Creativity",
        "Exploration",
        "Authority",
        "Comfort",
        "Precision"
      ],
      "description": "Locked emotional intent"
    },
    "design_token_decisions": {
      "type": "object",
      "description": "Design token decisions made",
      "additionalProperties": true
    },
    "component_traceability": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "component": {
            "type": "string",
            "description": "Component name"
          },
          "tokens_used": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Design tokens applied to this component"
          },
          "intent_source": {
            "type": "string",
            "description": "Emotional intent source"
          },
          "file_path": {
            "type": "string",
            "description": "File path where component is defined"
          }
        },
        "required": ["component", "tokens_used", "intent_source"]
      },
      "description": "Traceability for each component"
    },
    "architecture_frozen": {
      "type": "boolean",
      "description": "Whether architecture was frozen before styling"
    },
    "architecture_frozen_at": {
      "type": "string",
      "format": "date-time",
      "description": "When architecture was frozen"
    },
    "resonance_score": {
      "type": "number",
      "minimum": 0,
      "maximum": 100,
      "description": "Final resonance score achieved"
    },
    "improvement_iterations": {
      "type": "integer",
      "minimum": 0,
      "description": "Number of improvement iterations performed"
    },
    "validation_checks": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "check": {"type": "string"},
          "passed": {"type": "boolean"},
          "message": {"type": "string"}
        }
      },
      "description": "Validation checks performed"
    },
    "timestamp": {
      "type": "string",
      "format": "date-time",
      "description": "When this traceability log was created"
    }
  },
  "required": [
    "id",
    "project_id",
    "emotional_intent",
    "design_token_decisions",
    "component_traceability",
    "resonance_score",
    "timestamp"
  ]
}
```

## 6. Feedback Metrics Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "$id": "https://forge.ai/schemas/resonance/feedback_metrics.json",
  "title": "Feedback Metrics",
  "description": "Behavioral metrics collected for feedback loop",
  "type": "object",
  "properties": {
    "id": {
      "type": "string",
      "description": "Unique identifier for this feedback record"
    },
    "project_id": {
      "type": "string",
      "description": "Associated project identifier"
    },
    "emotional_intent": {
      "type": "string",
      "enum": [
        "Trust",
        "Urgency",
        "Focus",
        "Creativity",
        "Exploration",
        "Authority",
        "Comfort",
        "Precision"
      ],
      "description": "Emotional intent used for this project"
    },
    "metrics": {
      "type": "object",
      "properties": {
        "session_duration": {
          "type": "object",
          "properties": {
            "average_seconds": {"type": "number"},
            "median_seconds": {"type": "number"},
            "p25_seconds": {"type": "number"},
            "p75_seconds": {"type": "number"},
            "total_sessions": {"type": "integer"}
          }
        },
        "task_completion": {
          "type": "object",
          "properties": {
            "completion_rate": {"type": "number", "minimum": 0, "maximum": 1},
            "total_tasks": {"type": "integer"},
            "completed_tasks": {"type": "integer"},
            "abandoned_tasks": {"type": "integer"}
          }
        },
        "drop_off_points": {
          "type": "array",
          "items": {
            "type": "object",
            "properties": {
              "page": {"type": "string"},
              "component": {"type": "string"},
              "drop_off_rate": {"type": "number", "minimum": 0, "maximum": 1},
              "total_visitors": {"type": "integer"},
              "drop_off_count": {"type": "integer"}
            }
          }
        },
        "conversion_behavior": {
          "type": "object",
          "properties": {
            "conversion_rate": {"type": "number", "minimum": 0, "maximum": 1},
            "primary_cta_clicks": {"type": "integer"},
            "secondary_cta_clicks": {"type": "integer"},
            "time_to_conversion": {
              "type": "object",
              "properties": {
                "average_seconds": {"type": "number"},
                "median_seconds": {"type": "number"}
              }
            }
          }
        },
        "navigation_patterns": {
          "type": "array",
          "items": {
            "type": "object",
            "properties": {
              "path": {"type": "array", "items": {"type": "string"}},
              "frequency": {"type": "integer"},
              "completion_rate": {"type": "number"}
            }
          }
        }
      }
    },
    "anomalies": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "type": {"type": "string"},
          "description": {"type": "string"},
          "severity": {"type": "string", "enum": ["low", "medium", "high"]},
          "timestamp": {"type": "string", "format": "date-time"}
        }
      },
      "description": "Detected anomalies in user behavior"
    },
    "recommendations": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "category": {"type": "string"},
          "suggestion": {"type": "string"},
          "expected_impact": {"type": "string"}
        }
      },
      "description": "Recommendations for improving emotional mapping"
    },
    "collection_period": {
      "type": "object",
      "properties": {
        "start": {"type": "string", "format": "date-time"},
        "end": {"type": "string", "format": "date-time"},
        "duration_days": {"type": "number"}
      }
    },
    "timestamp": {
      "type": "string",
      "format": "date-time",
      "description": "When this feedback was collected"
    }
  },
  "required": [
    "id",
    "project_id",
    "emotional_intent",
    "metrics",
    "collection_period",
    "timestamp"
  ]
}
```

## 7. Design Token Registry Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "$id": "https://forge.ai/schemas/resonance/token_registry.json",
  "title": "Design Token Registry",
  "description": "Complete registry of emotional intent to design token mappings",
  "type": "object",
  "properties": {
    "version": {
      "type": "string",
      "description": "Registry version"
    },
    "last_updated": {
      "type": "string",
      "format": "date-time",
      "description": "When registry was last updated"
    },
    "mappings": {
      "type": "object",
      "properties": {
        "Trust": {
          "$ref": "#/definitions/IntentMapping"
        },
        "Urgency": {
          "$ref": "#/definitions/IntentMapping"
        },
        "Focus": {
          "$ref": "#/definitions/IntentMapping"
        },
        "Creativity": {
          "$ref": "#/definitions/IntentMapping"
        },
        "Exploration": {
          "$ref": "#/definitions/IntentMapping"
        },
        "Authority": {
          "$ref": "#/definitions/IntentMapping"
        },
        "Comfort": {
          "$ref": "#/definitions/IntentMapping"
        },
        "Precision": {
          "$ref": "#/definitions/IntentMapping"
        }
      },
      "required": [
        "Trust",
        "Urgency",
        "Focus",
        "Creativity",
        "Exploration",
        "Authority",
        "Comfort",
        "Precision"
      ]
    },
    "cultural_overrides": {
      "type": "object",
      "description": "Cultural-specific token overrides",
      "additionalProperties": {
        "type": "object",
        "properties": {
          "emotional_intent": {"type": "string"},
          "overrides": {
            "type": "object",
            "additionalProperties": true
          }
        }
      }
    },
    "industry_overrides": {
      "type": "object",
      "description": "Industry-specific token overrides",
      "additionalProperties": {
        "type": "object",
        "properties": {
          "emotional_intent": {"type": "string"},
          "overrides": {
            "type": "object",
            "additionalProperties": true
          }
        }
      }
    }
  },
  "required": ["version", "last_updated", "mappings"],
  "definitions": {
    "IntentMapping": {
      "type": "object",
      "properties": {
        "spacing_scale": {
          "type": "string",
          "enum": ["tight", "normal", "wide", "spacious"]
        },
        "border_radius": {
          "type": "string",
          "enum": ["sharp", "small", "medium", "large", "round"]
        },
        "color_contrast": {
          "type": "string",
          "enum": ["low", "moderate", "high", "very_high"]
        },
        "animation_speed": {
          "type": "string",
          "enum": ["none", "slow", "calm", "normal", "fast"]
        },
        "typography_weight": {
          "type": "string",
          "enum": ["light", "regular", "medium", "bold"]
        },
        "semantic_density": {
          "type": "string",
          "enum": ["minimal", "balanced", "dense"]
        },
        "description": {
          "type": "string",
          "description": "Explanation of this mapping"
        },
        "use_cases": {
          "type": "array",
          "items": {"type": "string"},
          "description": "Example use cases for this intent"
        }
      },
      "required": [
        "spacing_scale",
        "border_radius",
        "color_contrast",
        "animation_speed",
        "typography_weight",
        "semantic_density"
      ]
    }
  }
}
```
