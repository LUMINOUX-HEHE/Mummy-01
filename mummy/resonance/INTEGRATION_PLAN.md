# Resonance Model Integration Plan with Forge Agent Pipeline

## Overview

This document describes how to integrate the Resonance Model into the existing Forge AI (MUMMY) pipeline. The integration adds emotional intelligence to the design and frontend coding phases while maintaining backward compatibility.

## Integration Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    EXISTING MUMMY PIPELINE                            │
└─────────────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    RESONANCE MODEL LAYER (NEW)                         │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  Planning Phase Enhancement                                    │  │
│  │  - Extract product context                                     │  │
│  │  - Classify emotional intent                                   │  │
│  │  - Lock intent before generation                               │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                              │                                        │
│                              ▼                                        │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  Architecture Phase Enhancement                                │  │
│  │  - Freeze architecture before styling                           │  │
│  │  - Record component structure                                  │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                              │                                        │
│                              ▼                                        │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  Design Research Phase Enhancement                             │  │
│  │  - Use contextual intelligence instead of visual scraping       │  │
│  │  - Extract semantic + contextual intelligence                   │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                              │                                        │
│                              ▼                                        │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  Design Selection Phase Enhancement                           │  │
│  │  - Apply emotional-to-design translation                       │  │
│  │  - Generate design tokens from intent                         │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                              │                                        │
│                              ▼                                        │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  Frontend Coding Phase Enhancement                           │  │
│  │  - Generate UI using emotional design tokens                   │  │
│  │  - Trace components to intent and tokens                      │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                              │                                        │
│                              ▼                                        │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  Testing Phase Enhancement                                   │  │
│  │  - Validate resonance score threshold                         │  │
│  │  - Trigger redesign loop if score < 75                        │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                              │                                        │
│                              ▼                                        │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  Verification Phase Enhancement                              │  │
│  │  - Review traceability logs                                   │  │
│  │  - Validate all design elements traceable                     │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    POST-DEPLOYMENT (NEW)                             │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │  Feedback Loop                                               │  │
│  │  - Collect behavioral metrics                                 │  │
│  │  - Analyze session duration, completion, drop-offs            │  │
│  │  - Refine emotional mapping rules                             │  │
│  └──────────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────┘
```

## Phase-by-Phase Integration

### Phase 1: Planning Phase Enhancement

**File**: `mummy/core/workflow.py` (modify `_execute_planning` method)

**Changes**:
1. Initialize ResonanceEngine at workflow start
2. Extract product context from project plan
3. Classify emotional intent
4. Lock intent before proceeding

```python
# Add to workflow.py imports
from mummy.resonance import (
    ResonanceEngine, ResonanceConfig,
    create_project_brief, EmotionalIntent
)

# Add to WorkflowEngine.__init__
self._resonance_engine: Optional[ResonanceEngine] = None

# Add new method
def _initialize_resonance_engine(self, project_brief: str) -> Result[EmotionalIntent]:
    """Initialize resonance engine and classify emotional intent"""
    config = ResonanceConfig(
        artifacts_path=self.artifacts_path / "resonance",
        scoring_threshold=75.0
    )
    self._resonance_engine = ResonanceEngine(config)
    
    brief = create_project_brief(
        project_id=self.workflow_id,
        description=project_brief
    )
    
    result = self._resonance_engine.process_project_brief(brief, lock_intent=True)
    return result
```

### Phase 2: Architecture Phase Enhancement

**File**: `mummy/core/workflow.py` (modify `_execute_architecture` method)

**Changes**:
1. Extract component list from architecture
2. Freeze architecture before styling
3. Record file paths

```python
# Add to _execute_architecture method
def _freeze_resonance_architecture(self, architecture_artifact: str) -> Result[bool]:
    """Freeze architecture for resonance tracking"""
    if not self._resonance_engine:
        return Result.success(True)  # Skip if resonance not enabled
    
    # Parse architecture to extract components
    components = self._extract_components_from_architecture(architecture_artifact)
    file_paths = self._extract_file_paths_from_architecture(architecture_artifact)
    
    return self._resonance_engine.freeze_architecture(
        components=components,
        file_paths=file_paths,
        frozen_by="architecture_agent"
    )
```

### Phase 3: Design Research Phase Enhancement

**File**: `mummy/agents/design_research_prompt.txt` (modify prompt)

**Changes**:
1. Replace visual scraping instructions with contextual intelligence extraction
2. Focus on semantic analysis over visual similarity

```text
# Add to design_research_prompt.txt

## Resonance-Aware Design Research

Instead of focusing on visual similarity, extract contextual intelligence:

1. **Semantic Analysis**: Extract keywords, industry, audience, interaction type
2. **Emotional Tone**: Detect the emotional tone from descriptions and comments
3. **Cultural Context**: Infer regional context from URLs and content
4. **Design Patterns**: Identify functional patterns (card layout, sidebar, etc.)

Output format:
{
  "industry": "...",
  "target_audience": "...",
  "interaction_type": "...",
  "emotional_tone": "...",
  "cultural_context": "...",
  "semantic_keywords": [...],
  "design_patterns": [...]
}

DO NOT store raw visual similarity patterns.
Store structured semantic + contextual intelligence only.
```

### Phase 4: Design Research Phase Enhancement

**File**: `mummy/agents/design_research_prompt.txt` (modify prompt)

**Changes**:
1. Use emotional intent to guide design research
2. Apply design tokens from intent translation

```text
# Add to design_research_prompt.txt

## Resonance-Aware Design Research

Use the classified emotional intent to guide design research:

Emotional Intent: {{emotional_intent}}

Design Tokens for this intent:
{{design_tokens}}

Select design candidates that align with:
- The specified spacing scale
- The specified border radius
- The specified color contrast
- The specified animation speed
- The specified typography weight
- The specified semantic density

Ensure all design decisions trace back to the emotional intent.
```

### Phase 5: Frontend Coding Phase Enhancement

**File**: `mummy/agents/frontend_coding_prompt.txt` (modify prompt)

**Changes**:
1. Inject design tokens into frontend coding prompt
2. Require traceability for all components
3. Export tokens in specified format

```text
# Add to frontend_coding_prompt.txt

## Resonance-Aware Frontend Coding

Generate UI components using the following emotional design tokens:

### Design Tokens
{{design_tokens_css}}

### Component Requirements
For each component, you must:
1. Apply the specified design tokens
2. Trace the component back to the emotional intent
3. Document which tokens are used

### Traceability Format
For each component, include:
```typescript
// Component: Button
// Intent Source: {{emotional_intent}}
// Tokens Used: border_radius, color_contrast, animation_speed
```

### Token Export
Export design tokens as CSS variables in `src/styles/tokens.css`:
```css
:root {
  --spacing-scale: {{spacing_scale}};
  --border-radius: {{border_radius}};
  --color-primary: {{color_primary}};
  /* ... */
}
```

All styling must trace back to emotional intent. No random styling allowed.
```

### Phase 6: Testing Phase Enhancement

**File**: `mummy/core/workflow.py` (modify `_execute_testing` method)

**Changes**:
1. Score generated UI for resonance
2. Trigger redesign loop if score < 75
3. Validate traceability

```python
# Add to _execute_testing method
def _validate_resonance_score(self, ui_components: List[UIComponent]) -> Result[bool]:
    """Validate resonance score meets threshold"""
    if not self._resonance_engine:
        return Result.success(True)  # Skip if resonance not enabled
    
    # Create UI component objects
    ui_components = [
        UIComponent(
            name=comp["name"],
            type=comp["type"],
            content=comp["content"],
            tokens_used=comp["tokens_used"]
        )
        for comp in self._extract_ui_components()
    ]
    
    # Score the UI
    score_result = self._resonance_engine.score_ui(ui_components)
    
    if score_result.is_failure:
        return Result.failure(f"Resonance scoring failed: {score_result.error}")
    
    score = score_result.value
    
    # Check if redesign is needed
    if self._resonance_engine.should_redesign(score):
        # Trigger redesign loop
        return self._trigger_redesign_loop(score)
    
    # Create traceability log
    component_traceability = self._create_component_traceability(ui_components)
    traceability_result = self._resonance_engine.create_traceability_log(
        component_traceability, score
    )
    
    if traceability_result.is_failure:
        return Result.failure(f"Traceability logging failed: {traceability_result.error}")
    
    return Result.success(True)
```

### Phase 7: Verification Phase Enhancement

**File**: `mummy/agents/verifier_prompt.txt` (modify prompt)

**Changes**:
1. Review traceability logs
2. Validate all design elements traceable
3. Confirm resonance score meets threshold

```text
# Add to verifier_prompt.txt

## Resonance Verification

Verify the following:

1. **Intent Locking**: Emotional intent was locked before generation
2. **Architecture Freeze**: Architecture was frozen before styling
3. **Token Traceability**: All design tokens traceable to intent
4. **Component Traceability**: All components traceable to tokens and intent
5. **Resonance Score**: Score meets threshold (>= 75)

### Traceability Log
{{traceability_log}}

### Validation Checks
- [ ] Intent locked: {{intent_locked}}
- [ ] Architecture frozen: {{architecture_frozen}}
- [ ] Tokens traceable: {{tokens_traceable}}
- [ ] Components traceable: {{components_traceable}}
- [ ] Resonance score >= 75: {{resonance_passes}}

If any check fails, the project must be redesigned.
```

## Configuration Integration

### Add to `config_v2.yaml`

```yaml
# Resonance Model Configuration
resonance:
  enabled: true
  
  # Scoring configuration
  scoring:
    threshold: 75
    max_iterations: 3
  
  # Cache configuration
  cache_ttl_seconds: 86400
  
  # Token registry
  token_registry_path: "mummy/resonance/token_registry.json"
  
  # Artifacts path
  artifacts_path: ".mummy_artifacts/resonance"
  
  # Feedback collection
  feedback:
    min_sessions_for_analysis: 100
    min_days_for_analysis: 7
  
  # Emotional intents
  emotional_intents:
    - Trust
    - Urgency
    - Focus
    - Creativity
    - Exploration
    - Authority
    - Comfort
    - Precision
```

## Artifact Storage Structure

```
.mummy_artifacts/
├── resonance/
│   ├── contextual_intelligence.json
│   ├── emotional_intent.json
│   ├── design_tokens.json
│   ├── resonance_scores.json
│   ├── traceability_{project_id}.json
│   ├── architecture_freeze_{project_id}.json
│   └── feedback_{project_id}_{id}.json
├── planning/
├── architecture/
├── design/
├── coding/
├── testing/
└── verification/
```

## API Integration Points

### 1. Workflow Manager Integration

```python
# In workflow.py
from mummy.resonance import ResonanceEngine, ResonanceConfig

class WorkflowEngine:
    def __init__(self, ...):
        # ... existing code ...
        
        # Initialize resonance engine if enabled
        if config.get("resonance", {}).get("enabled", False):
            resonance_config = ResonanceConfig(
                scoring_threshold=config["resonance"]["scoring"]["threshold"],
                max_redesign_iterations=config["resonance"]["scoring"]["max_iterations"],
                artifacts_path=Path(config["resonance"]["artifacts_path"]),
                token_registry_path=Path(config["resonance"]["token_registry_path"])
            )
            self._resonance_engine = ResonanceEngine(resonance_config)
        else:
            self._resonance_engine = None
```

### 2. Agent Prompt Integration

Modify agent prompts to include resonance-specific instructions:

```python
# In agent invocation
def _build_agent_prompt(self, agent_name: str, inputs: Dict) -> str:
    prompt = self._load_prompt_template(agent_name)
    
    # Add resonance context if available
    if self._resonance_engine:
        state = self._resonance_engine.get_current_state()
        if state["emotional_intent"]:
            prompt = prompt.replace(
                "{{emotional_intent}}",
                state["emotional_intent"]
            )
            prompt = prompt.replace(
                "{{design_tokens}}",
                self._resonance_engine.export_tokens_for_frontend("json").value
            )
    
    # ... rest of prompt building ...
```

## Backward Compatibility

The integration is designed to be backward compatible:

1. **Optional Feature**: Resonance model can be disabled via configuration
2. **Graceful Degradation**: If resonance engine fails, workflow continues without it
3. **No Breaking Changes**: Existing prompts and workflows work unchanged when disabled

```python
# Example of graceful degradation
def _execute_frontend_coding(self, context: PhaseContext) -> Result[PhaseResult]:
    # Try to get design tokens
    design_tokens = None
    if self._resonance_engine:
        token_result = self._resonance_engine.get_design_tokens()
        if token_result.is_success:
            design_tokens = token_result.value
    
    # Build prompt with or without tokens
    prompt = self._build_frontend_coding_prompt(
        context.inputs,
        design_tokens=design_tokens
    )
    
    # ... rest of execution ...
```

## Testing Strategy

### Unit Tests

1. Test each resonance phase independently
2. Test integration points with workflow
3. Test backward compatibility

### Integration Tests

1. End-to-end workflow with resonance enabled
2. End-to-end workflow with resonance disabled
3. Redesign loop triggering

### Validation Tests

1. Verify traceability logs are complete
2. Verify resonance scores are calculated correctly
3. Verify design tokens are applied correctly

## Deployment Checklist

- [ ] Update `config_v2.yaml` with resonance configuration
- [ ] Modify workflow.py to initialize resonance engine
- [ ] Update agent prompts with resonance instructions
- [ ] Add resonance artifacts to artifact manager
- [ ] Update CLI to support resonance flags
- [ ] Write unit tests for resonance integration
- [ ] Write integration tests for resonance workflow
- [ ] Update documentation
- [ ] Train team on resonance model usage

## Rollback Plan

If issues arise during deployment:

1. Disable resonance via configuration: `resonance.enabled: false`
2. Workflow continues without resonance features
3. Investigate and fix issues
4. Re-enable resonance when ready

## Monitoring

Monitor the following metrics after deployment:

1. **Resonance Score Distribution**: Average scores across projects
2. **Redesign Loop Frequency**: How often redesign is triggered
3. **Traceability Validation Rate**: Percentage of projects passing traceability checks
4. **Feedback Collection**: Number of sessions collected for analysis
5. **Performance Impact**: Additional time added to workflow phases

## Success Criteria

The integration is successful when:

1. All 6 phases of the Resonance Model are integrated
2. Resonance scores are calculated for all frontend projects
3. Traceability logs are generated for all projects
4. Redesign loop triggers appropriately when score < 75
5. Feedback collection is functional post-deployment
6. No breaking changes to existing workflows
7. Performance impact is minimal (< 10% additional time)
