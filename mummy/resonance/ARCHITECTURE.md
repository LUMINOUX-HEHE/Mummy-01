# Resonance Model for Vibe Coding - System Architecture

## Executive Summary

The Resonance Model replaces naive visual scraping with a **Resonance-Aware Design Intelligence Layer** that infers emotional intent from product context, translates it into structured design tokens, generates emotionally coherent UI, and scores outputs using a deterministic resonance formula.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         FORGE AI PIPELINE                                │
│                    (Existing MUMMY Architecture)                         │
└──────────────────────────────┬──────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    RESONANCE DESIGN INTELLIGENCE LAYER                  │
│                         (NEW COMPONENT)                                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  PHASE 1: Contextual Design Intelligence Layer                  │  │
│  │  ┌────────────────────────────────────────────────────────────┐  │  │
│  │  │ Contextual Scraping Engine                                │  │  │
│  │  │ • Extract design metadata (industry, audience, use case)    │  │  │
│  │  │ • Apply sentiment analysis                                 │  │  │
│  │  │ • Cultural inference (region detection)                    │  │  │
│  │  │ • Functional classification                              │  │  │
│  │  │ • Emotional tone detection                                │  │  │
│  │  └────────────────────────────────────────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                              │                                           │
│                              ▼                                           │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  PHASE 2: Emotional Intent Engine                               │  │
│  │  ┌────────────────────────────────────────────────────────────┐  │  │
│  │  │ Intent Classifier                                         │  │  │
│  │  │ • Product category analysis                               │  │  │
│  │  │ • User type classification                                │  │  │
│  │  │ • Risk level assessment                                   │  │  │
│  │  │ • Desired emotional state mapping                         │  │  │
│  │  │                                                          │  │  │
│  │  │ Output: emotional_intent ∈ {Trust, Urgency, Focus,       │  │  │
│  │  │         Creativity, Exploration, Authority, Comfort,      │  │  │
│  │  │         Precision}                                         │  │  │
│  │  └────────────────────────────────────────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                              │                                           │
│                              ▼                                           │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  PHASE 3: Emotional-to-Design Translation System                │  │
│  │  ┌────────────────────────────────────────────────────────────┐  │  │
│  │  │ Design Token Registry                                     │  │  │
│  │  │ • spacing_scale, border_radius, color_contrast            │  │  │
│  │  │ • animation_speed, typography_weight, semantic_density      │  │  │
│  │  │                                                          │  │  │
│  │  │ Deterministic Mapping: emotional_intent → design_tokens   │  │  │
│  │  └────────────────────────────────────────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                              │                                           │
│                              ▼                                           │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  PHASE 4: Resonance Proxy Scoring System                       │  │
│  │  ┌────────────────────────────────────────────────────────────┐  │  │
│  │  │ Resonance Score Calculator                                │  │  │
│  │  │                                                          │  │  │
│  │  │ R = (Clarity × Flow × Cultural Alignment ×               │  │  │
│  │  │     Intent Consistency) / (Friction + Ambiguity)         │  │  │
│  │  │                                                          │  │  │
│  │  │ Score range: 0-100                                        │  │  │
│  │  │ Threshold: 75 (trigger redesign if < 75)                 │  │  │
│  │  └────────────────────────────────────────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                              │                                           │
│                              ▼                                           │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  PHASE 5: Deterministic Design Output                          │  │
│  │  ┌────────────────────────────────────────────────────────────┐  │  │
│  │  │ Traceability Logger                                       │  │  │
│  │  │ • emotional_intent → design_token → component → UI       │  │  │
│  │  │ • Architecture freeze before styling                     │  │  │
│  │  │ • All tokens traceable to intent                          │  │  │
│  │  └────────────────────────────────────────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                              │                                           │
│                              ▼                                           │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  PHASE 6: Feedback Loop                                        │  │
│  │  ┌────────────────────────────────────────────────────────────┐  │  │
│  │  │ Behavioral Analytics                                      │  │  │
│  │  │ • Session duration                                        │  │  │
│  │  │ • Task completion rate                                   │  │  │
│  │  │ • Drop-off points                                        │  │  │
│  │  │ • Conversion behavior                                    │  │  │
│  │  │                                                          │  │  │
│  │  │ Refine emotional mapping rules based on evidence          │  │  │
│  │  └────────────────────────────────────────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    FRONTEND CODING AGENT                                 │
│              (Uses emotional design tokens for generation)               │
└─────────────────────────────────────────────────────────────────────────┘
```

## Component Specifications

### 1. Contextual Design Intelligence Layer

**File**: `mummy/resonance/contextual_intelligence.py`

**Responsibilities**:
- Extract structured semantic + contextual intelligence from design sources
- Apply sentiment analysis and cultural inference
- Classify functional patterns
- Detect emotional tone from descriptions/comments

**Input**: Design source URL or content
**Output**: JSON with contextual intelligence

```json
{
  "industry": "fintech",
  "target_audience": "enterprise",
  "interaction_type": "dashboard",
  "emotional_tone": "professional",
  "cultural_context": "north_america",
  "semantic_keywords": ["analytics", "reporting", "data"],
  "design_patterns": ["card_layout", "sidebar_navigation"]
}
```

### 2. Emotional Intent Engine

**File**: `mummy/resonance/emotional_intent.py`

**Responsibilities**:
- Extract emotional intent from project brief
- Classify into one of 8 emotional intents
- Lock intent before generation

**Input**: Project brief, product context
**Output**: Emotional intent classification

```json
{
  "emotional_intent": "Trust",
  "confidence": 0.92,
  "rationale": "Financial product requiring user confidence",
  "risk_level": "financial",
  "user_type": "enterprise"
}
```

### 3. Emotional-to-Design Translation System

**File**: `mummy/resonance/design_translation.py`

**Responsibilities**:
- Map emotional intent to design tokens deterministically
- Provide design token registry
- Ensure no random styling

**Input**: Emotional intent
**Output**: Design token configuration

```json
{
  "Trust": {
    "spacing_scale": "wide",
    "border_radius": "medium",
    "color_contrast": "moderate",
    "animation_speed": "calm",
    "typography_weight": "regular",
    "semantic_density": "balanced"
  }
}
```

### 4. Resonance Proxy Scoring System

**File**: `mummy/resonance/resonance_scorer.py`

**Responsibilities**:
- Calculate resonance score using proxy formula
- Validate UI hierarchy, flow, cultural alignment
- Detect friction and ambiguity
- Trigger redesign loop if score < 75

**Input**: Generated UI, emotional intent, design tokens
**Output**: Resonance score (0-100) with breakdown

```json
{
  "resonance_score": 82,
  "breakdown": {
    "clarity": 0.85,
    "flow": 0.90,
    "cultural_alignment": 0.80,
    "intent_consistency": 0.88,
    "friction": 0.15,
    "ambiguity": 0.10
  },
  "passes_threshold": true,
  "recommendations": []
}
```

### 5. Deterministic Design Output

**File**: `mummy/resonance/traceability.py`

**Responsibilities**:
- Log traceability chain from intent to UI
- Ensure architecture freeze before styling
- Validate all design elements traceable

**Input**: Emotional intent, design tokens, generated components
**Output**: Traceability log

```json
{
  "emotional_intent": "Trust",
  "design_token_decisions": {
    "spacing_scale": "wide",
    "border_radius": "medium"
  },
  "component_traceability": [
    {
      "component": "Button",
      "tokens_used": ["border_radius", "color_contrast"],
      "intent_source": "Trust"
    }
  ],
  "resonance_score": 82,
  "improvement_iterations": 2
}
```

### 6. Feedback Loop

**File**: `mummy/resonance/feedback_loop.py`

**Responsibilities**:
- Collect behavioral metrics
- Analyze task completion and drop-off patterns
- Refine emotional mapping rules

**Input**: User behavior data
**Output**: Updated emotional mapping rules

## Integration with Forge Agent Pipeline

### Integration Points

1. **Planning Phase**: Extract product context for emotional intent classification
2. **Design Research Phase**: Use contextual intelligence instead of visual scraping
3. **Design Selection Phase**: Apply emotional-to-design translation
4. **Frontend Coding Phase**: Generate UI using emotional design tokens
5. **Testing Phase**: Validate resonance score threshold
6. **Verification Phase**: Review traceability logs

### Modified Workflow

```
PLANNING → ARCHITECTURE → EMOTIONAL_INTENT → DESIGN_TRANSLATION 
    → FRONTEND_CODING → RESONANCE_SCORING → [REDESIGN_LOOP] → VERIFICATION
```

## Data Flow

```
User Brief
    ↓
[Contextual Intelligence] → Contextual Data
    ↓
[Emotional Intent Engine] → Emotional Intent
    ↓
[Design Translation] → Design Tokens
    ↓
[Frontend Coding Agent] → UI Components
    ↓
[Resonance Scorer] → Score (0-100)
    ↓
[Score >= 75?] → Yes → [Traceability Logger] → Output
                → No → [Redesign Loop] → Back to Design Translation
```

## Storage Architecture

```
.mummy_artifacts/
├── resonance/
│   ├── contextual_intelligence.json
│   ├── emotional_intent.json
│   ├── design_tokens.json
│   ├── resonance_scores.json
│   ├── traceability.json
│   └── feedback_metrics.json
├── planning/
├── architecture/
├── design/
└── ...
```

## Configuration

Add to `config_v2.yaml`:

```yaml
resonance:
  enabled: true
  scoring:
    threshold: 75
    max_iterations: 3
  emotional_intents:
    - Trust
    - Urgency
    - Focus
    - Creativity
    - Exploration
    - Authority
    - Comfort
    - Precision
  design_tokens:
    spacing_scale: [tight, normal, wide, spacious]
    border_radius: [sharp, small, medium, large, round]
    color_contrast: [low, moderate, high, very_high]
    animation_speed: [none, slow, calm, normal, fast]
    typography_weight: [light, regular, medium, bold]
    semantic_density: [minimal, balanced, dense]
```

## API Design

### Main Entry Point

```python
from mummy.resonance import ResonanceEngine

engine = ResonanceEngine(config)

# Process project brief
result = engine.process_project_brief(
    brief="Build a fintech dashboard for enterprise users",
    context={"industry": "fintech", "region": "north_america"}
)

# Get design tokens for frontend agent
design_tokens = engine.get_design_tokens()

# Score generated UI
score = engine.score_ui(
    ui_components=generated_ui,
    emotional_intent=result.emotional_intent
)

# Get traceability log
traceability = engine.get_traceability()
```

## Error Handling

- **Invalid Emotional Intent**: Fallback to "Trust" (safest default)
- **Missing Design Tokens**: Use default token values
- **Low Resonance Score**: Automatic redesign with adjusted tokens
- **Traceability Failure**: Block deployment until resolved

## Performance Considerations

- **Caching**: Cache contextual intelligence for 24 hours
- **Parallel Processing**: Score multiple UI variants in parallel
- **Incremental Updates**: Update feedback rules without full retraining
- **Token Precomputation**: Precompute design token mappings

## Security & Privacy

- **No Biometric Data**: Never collect or process biometric information
- **Anonymized Metrics**: Strip PII from feedback metrics
- **Local Processing**: All processing done locally, no external API calls
- **Configurable Storage**: Option to disable feedback data collection

## Testing Strategy

1. **Unit Tests**: Each component independently
2. **Integration Tests**: End-to-end flow from brief to UI
3. **Resonance Validation**: Test scoring accuracy against human ratings
4. **Determinism Tests**: Verify same input produces same output
5. **Performance Tests**: Ensure < 5s for intent classification

## Monitoring & Observability

- **Resonance Score Distribution**: Track average scores across projects
- **Intent Classification Accuracy**: Monitor confidence levels
- **Redesign Loop Frequency**: Track how often redesign is triggered
- **Feedback Metric Trends**: Monitor behavioral patterns over time

## Future Extensions

1. **Multi-Intent Support**: Handle products with multiple emotional states
2. **A/B Testing Framework**: Test different token mappings
3. **Cultural Expansion**: Add more regional contexts
4. **Industry Specialization**: Industry-specific token refinements
5. **Real-time Adaptation**: Dynamic token adjustment based on live metrics
