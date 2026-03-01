# MUMMY Architecture

## System Overview

MUMMY (Multi-Agent Autonomous Software Factory) is an AI-powered system that creates complete software projects from natural language descriptions. It uses a **10-agent workflow** with state machine orchestration, dynamic skill loading, and automated quality assurance.

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      USER INPUT                              │
│          "Build a React dashboard with auth"                 │
└────────────────────┬────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────┐
│                  WORKFLOW MANAGER                            │
│  • State Machine (8 phases)                                  │
│  • Agent Orchestration                                       │
│  • Checkpoint/Recovery                                       │
└────────┬───────────┬──────────┬──────────┬──────────────────┘
         │           │          │          │
         ▼           ▼          ▼          ▼
    ┌────────┐  ┌────────┐  ┌────────┐  ┌────────┐
    │ Planner│  │  Arch  │  │ Design │  │ Coding │  ...
    │ Agent  │  │ Agent  │  │ Agent  │  │ Agent  │
    └───┬────┘  └───┬────┘  └───┬────┘  └───┬────┘
        │           │           │           │
        └───────────┴───────────┴───────────┘
                     │
                     ▼
        ┌────────────────────────┐
        │  SKILLS MANAGER        │
        │  + Contextual Loader   │
        │  (700+ skills)         │
        └────────────────────────┘
                     │
                     ▼
        ┌────────────────────────┐
        │  ARTIFACT MANAGER      │
        │  (Plans, Code, Tests)  │
        └────────────────────────┘
                     │
                     ▼
        ┌────────────────────────┐
        │  GENERATED PROJECT     │
        └────────────────────────┘
```

## Core Components

### 1. Workflow Manager (`workflow_manager.py`)

**Responsibility**: Orchestrates the entire workflow, manages state transitions, handles failures.

**Key Features**:
- **State Machine**: 8 distinct workflow states
- **Agent Invocation**: Calls appropriate agents with context
- **Checkpoint System**: Saves state after each phase
- **Confidence Tracking**: Monitors quality and plateau detection
- **Error Recovery**: Handles failures gracefully

**State Machine**:
```
PLANNING → ARCHITECTURE → DESIGN_RESEARCH 
    → CODING → TESTING → [BUG_FIX_LOOP] → VERIFICATION
```

**State Transitions**:
```python
def run(self):
    while self.current_state != WorkflowState.COMPLETE:
        if self.current_state == WorkflowState.PLANNING:
            self._execute_planning()
        elif self.current_state == WorkflowState.ARCHITECTURE:
            self._execute_architecture()
        # ... etc
```

### 2. Artifact Manager (`artifact_manager.py`)

**Responsibility**: Manages all intermediate and final artifacts.

**Directory Structure**:
```
.mummy_artifacts/
├── planning/
│   ├── PROJECT_PLAN.md
│   └── REQUIREMENTS.json
├── architecture/
│   ├── ARCHITECTURE.md
│   └── FROZEN.lock         # Prevents modifications
├── design/
│   └── DESIGN_RESEARCH.md
├── coding/
│   ├── FILE_MANIFEST.json
│   └── CODE_REVIEW.md
├── testing/
│   ├── TEST_RESULTS.json
│   └── BUG_REPORT.md
└── CHECKPOINT.json         # Recovery state
```

**Key Methods**:
- `write_artifact()` - Save artifacts with validation
- `read_artifact()` - Load artifacts
- `artifact_exists()` - Check existence
- `freeze_architecture()` - Lock architecture decisions

### 3. Skills Manager (`skills_manager.py`)

**Responsibility**: Loads and manages specialized skills for agents.

**Features**:
- **Base Skills**: Configured in `skills_config.yaml`
- **Contextual Loading**: Dynamic detection via `contextual_skills_loader.py`
- **Caching**: Loaded skills cached for performance
- **700+ Skills**: From `.agent/skills/skills/`

**Flow**:
```
Agent Request → Skills Manager
              ↓
    Load base skills (skills_config.yaml)
              ↓
    Detect context patterns (50+ technologies)
              ↓
    Load contextual skills (React, Python, etc.)
              ↓
    Merge & deduplicate
              ↓
    Return 20-50 relevant skills
```

### 4. Contextual Skills Loader (`contextual_skills_loader.py`)

**Responsibility**: Detects technology patterns and loads relevant skills.

**Pattern Detection**:
```python
# Input: "Build a React dashboard with TypeScript"
contexts = detect_context_from_text(text)
# Returns: {"react", "typescript", "frontend"}

skills = get_skills_for_contexts(contexts)
# Returns: ["react-best-practices", "typescript-pro", 
#           "frontend-dev-guidelines", ...]
```

**50+ Patterns Supported**:
- Languages: Python, TypeScript, JavaScript, Go, Rust, ...
- Frameworks: React, Angular, Next.js, FastAPI, ...
- Databases: PostgreSQL, MongoDB, Prisma, ...
- Patterns: Testing, API design, architecture, ...

### 5. Design Scraper (`design_scraper.py`)

**Responsibility**: Automatically scrape design inspiration from 26 sources.

**Architecture**:
```
Search Query → DuckDuckGo (future)
             ↓
    Playwright/BeautifulSoup
             ↓
    Extract: title, tags, colors, thumbnails
             ↓
    Cache (24 hours)
             ↓
    Return structured data
```

**Supported Sources**:
- 11 design sites (Dribbble, Behance, Awwwards, ...)
- 8 color tools (Coolors, Adobe Color, ...)
- 5 typography sources (Google Fonts, Typewolf, ...)

### 6. AI Interface (`ai_interface.py`)

**Responsibility**: Abstracts AI provider interactions.

**Supported Providers**:
- Anthropic (Claude)
- OpenAI (GPT-4)

**Features**:
- Unified interface across providers
- Token management
- Error handling & retries
- Configuration via `config.yaml`

## Agent System

### Agent Architecture

Each agent is a **specialized AI** with:
1. **System Prompt**: Defines role, rules, and output format
2. **Skills**: 20-50 contextual skills loaded dynamically
3. **Inputs**: Artifacts from previous phases
4. **Outputs**: Specific artifacts for next phase

### 10 Agents

| Agent | Phase | Input | Output |
|-------|-------|-------|--------|
| **Planner** | Planning | User prompt | PROJECT_PLAN.md |
| **Architect** | Architecture | Plan | ARCHITECTURE.md |
| **Design Researcher** | Design Research | Plan + Arch | DESIGN_RESEARCH.md |
| **Coder** | Coding | Plan + Arch + Design | Code files |
| **Tester** | Testing | Code | TEST_RESULTS.json |
| **Bug Analyzer** | Bug Fix | Test results | BUG_ANALYSIS.md |
| **Fix Planner** | Bug Fix | Analysis | FIX_PLAN.md |
| **Fixer** | Bug Fix | Fix plan | Fixed code |
| **Verifier** | Verification | Everything | VERIFICATION.md |

### Agent Invocation Flow

```python
def invoke_agent(self, agent_name: str, inputs: Dict):
    # 1. Build system prompt with skills
    context_text = " ".join(inputs.values())
    skills = self.skills_manager.get_agent_skills(
        agent_name, 
        context_text
    )
    prompt = self._build_agent_prompt(agent_name, inputs)
    
    # 2. Call AI
    response = self.ai.generate(
        prompt=prompt,
        max_tokens=config['max_tokens']
    )
    
    # 3. Validate & save artifacts
    self.artifact_manager.write_artifact(
        f"{phase}/{artifact_name}",
        response
    )
```

## Data Flow

### Complete Workflow

```
1. USER → "Build React todo app"
           ↓
2. PLANNER → PROJECT_PLAN.md
   - Features: CRUD, auth, responsive
   - Tech: React, TypeScript, Tailwind
           ↓
3. ARCHITECT → ARCHITECTURE.md
   - Components: TodoList, TodoItem, Auth
   - State: React Context
   - API: REST
           ↓
4. DESIGN RESEARCH → DESIGN_RESEARCH.md
   - Scrapes Dribbble, Behance
   - 15 design candidates
   - Color palettes, fonts
           ↓
5. CODER → Source code
   - src/components/TodoList.tsx
   - src/components/Auth.tsx
   - src/styles/tailwind.css
   Loads: react-best-practices, typescript-pro, 
          clean-code, tailwind-design-system (30+ skills)
            ↓
7. TESTER → TEST_RESULTS.json
   - Unit tests: 45 passed
   - Integration: 12 passed
   - Coverage: 87%
           ↓
8. BUG FIX LOOP (if needed)
   a. Bug Analyzer → BUG_ANALYSIS.md
   b. Fix Planner → FIX_PLAN.md
   c. Fixer → Fixed code
   d. Re-test → Back to step 7
           ↓
9. VERIFIER → VERIFICATION.md
   - Code quality: ✓
   - Tests passing: ✓
   - Documentation: ✓
           ↓
10. COMPLETE → Project delivered!
```

## Checkpoint & Recovery System

### Checkpoint Structure

```json
{
  "state": "CODING",
  "confidence_history": [0.85, 0.87, 0.90],
  "timestamp": "2026-02-10T09:30:00",
  "project_root": "/path/to/project"
}
```

### Recovery Flow

```
1. User runs: mummy resume /project
              ↓
2. WorkflowManager.__init__()
              ↓
3. _load_or_init_state()
   - Reads CHECKPOINT.json
   - Restores current_state
   - Loads confidence_history
              ↓
4. manager.run()
   - Continues from saved state
   - Skips completed phases
```

## Contextual Skills Loading

### Detection Algorithm

```python
def detect_context_from_text(text: str) -> Set[str]:
    """
    Input: "Build React dashboard with PostgreSQL"
    
    1. Convert to lowercase
    2. Regex match: \b(react|postgres|dashboard)\b
    3. Map to contexts: {"react", "postgres", "frontend"}
    4. Return detected contexts
    """
```

### Skill Enrichment

```python
def get_agent_skills(agent_name, context_text):
    """
    1. Load base skills from skills_config.yaml
       Example: ["clean-code", "testing-patterns"]
    
    2. Detect contexts from input text
       Example: ["react", "typescript", "frontend"]
    
    3. Load contextual skills for each context
       react → ["react-best-practices", "react-patterns", ...]
       typescript → ["typescript-pro", "typescript-expert", ...]
       frontend → ["frontend-dev-guidelines", ...]
    
    4. Merge base + contextual, deduplicate
       Result: 35 unique skills
    
    5. Format and inject into agent prompt
    """
```

## Configuration System

### config.yaml

```yaml
agents:
  planner:
    model: "claude-sonnet-4-20250514"
    max_tokens: 16000
  coding:
    model: "claude-sonnet-4-20250514"
    max_tokens: 32000
```

### skills_config.yaml

```yaml
agent_skills:
  coding:
    - clean-code
    - error-handling-patterns
    # Base skills...
```

### design_resources.yaml

```yaml
scraping:
  enabled: true
  limits:
    max_pages_per_site: 15
    timeout_seconds: 30
```

## Performance Optimizations

1. **Skills Caching**: Loaded skills cached in memory
2. **Design Scraping Cache**: 24-hour cache for scraped data
3. **Artifact Validation**: JSON schema validation upfront
4. **Incremental Checkpoints**: Save after each phase, not every step

## Error Handling

```python
try:
    manager.run()
except WorkflowException as e:
    # Known workflow error
    log_error(e)
    save_checkpoint()
except Exception as e:
    # Unexpected error
    log_critical(e)
    save_checkpoint()
    # Can resume later!
```

## Extensibility

### Adding New Agents

1. Create prompt template: `agents/{agent}_prompt.txt`
2. Add phase to WorkflowState enum
3. Implement `_execute_{agent}()` method
4. Add state transition logic

### Adding New Skills

1. Create skill directory: `.agent/skills/skills/{skill-name}/`
2. Add `SKILL.md` with instructions
3. Update `skills_config.yaml`
4. (Optional) Add to contextual patterns

### Adding Scraping Sources

1. Add method: `scrape_{source}()`
2. Update `search_designs()` source_map
3. Add to `design_resources.yaml`

## Security Considerations

1. **API Keys**: Stored in `.env`, never committed
2. **Artifact Validation**: JSON schema prevents injection
3. **Sandboxed Execution**: Agents can't execute arbitrary code
4. **Checkpoint Integrity**: JSON validation on load

## Deployment

MUMMY is designed to run locally:
- No server required
- Full control over data
- API calls go directly to AI providers
- All artifacts stored locally

For production use:
- Run on dedicated machine
- Use environment-specific `.env`
- Set up monitoring/alerts
- Regular checkpoint backups

---

This architecture enables MUMMY to create complete, production-quality software projects with minimal human intervention while maintaining quality, consistency, and recoverability.
