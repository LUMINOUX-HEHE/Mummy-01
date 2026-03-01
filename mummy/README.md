# 🧠 MUMMY — Multi-Agent Autonomous Software Factory

> **"From natural language description to production-grade full-stack application — fully autonomous."**

MUMMY (Multi-Agent Autonomous Software Factory) is an AI-powered software generation system that converts a single natural language prompt into a complete, runnable, production-quality codebase. It orchestrates a pipeline of 14+ specialized AI agents, each with a dedicated role, through a deterministic state machine — producing projects that rival the output quality of top AI coding platforms like Cursor, v0, Bolt, and Gemini.

---

## 📋 Table of Contents

1. [What is MUMMY?](#what-is-mummy)
2. [High-Level Architecture](#high-level-architecture)
3. [System Components](#system-components)
4. [The Agent Pipeline](#the-agent-pipeline)
   - [Requirement Analyst Agent](#1-requirement-analyst-agent)
   - [Competitive Researcher Agent](#2-competitive-researcher-agent)
   - [Planner Agent](#3-planner-agent)
   - [Architecture Agent](#4-architecture-agent)
   - [Design Research Agent](#5-design-research-agent)
   - [Frontend Coding Agent](#6-frontend-coding-agent)
   - [Backend Coding Agent](#7-backend-coding-agent)
   - [Code Validator Agent](#8-code-validator-agent)
   - [Testing Agent](#9-testing-agent)
   - [Bug Analysis Agent](#10-bug-analysis-agent)
   - [Fix Planner Agent](#11-fix-planner-agent)
   - [Fixer Agent](#12-fixer-agent)
   - [Verifier Agent](#13-verifier-agent)
   - [README Generator Agent](#14-readme-generator-agent)
5. [Workflow State Machine](#workflow-state-machine)
6. [Core Infrastructure Modules](#core-infrastructure-modules)
   - [Workflow Engine (V2)](#workflow-engine-v2)
   - [AI Interface Layer](#ai-interface-layer)
   - [Provider Intelligence System](#provider-intelligence-system)
   - [Skills Manager](#skills-manager)
   - [Artifact Manager](#artifact-manager)
   - [Contextual Memory](#contextual-memory)
   - [Knowledge Harvester](#knowledge-harvester)
   - [Error Detector](#error-detector)
   - [Architecture Enforcer](#architecture-enforcer)
   - [Production Enforcer](#production-enforcer)
   - [Confidence Scorer](#confidence-scorer)
   - [Validation Gates](#validation-gates)
   - [Streaming File Extractor](#streaming-file-extractor)
   - [File Generation Tracker](#file-generation-tracker)
   - [Determinism / Build Hasher](#determinism--build-hasher)
7. [The Resonance Engine](#the-resonance-engine)
   - [Contextual Intelligence Layer](#phase-1-contextual-intelligence-layer)
   - [Emotional Intent Engine](#phase-2-emotional-intent-engine)
   - [Design Translation System](#phase-3-emotional-to-design-translation-system)
   - [Resonance Scorer](#phase-4-resonance-proxy-scoring-system)
   - [Traceability Logger](#phase-5-deterministic-traceability-logger)
8. [Multi-Phase Code Generation](#multi-phase-code-generation)
   - [Frontend Phases (7 Phases)](#frontend-phases-7-phases)
   - [Backend Phases (7 Phases)](#backend-phases-7-phases)
   - [Testing Phases (4 Phases)](#testing-phases-4-phases)
   - [Validation Phases (4 Phases)](#validation-phases-4-phases)
9. [Workflow & Orchestration Layer](#workflow--orchestration-layer)
10. [Type System & Result Types](#type-system--result-types)
11. [Configuration Reference](#configuration-reference)
12. [CLI Interface](#cli-interface)
13. [Artifact Directory Structure](#artifact-directory-structure)
14. [Technology Support](#technology-support)
15. [Installation & Setup](#installation--setup)
16. [Usage Examples](#usage-examples)
17. [Project Structure](#project-structure)

---

## What is MUMMY?

MUMMY solves the hardest problem in AI-assisted software development: **coherence over a full project lifecycle.** Most AI coding tools generate code for a single file or component. MUMMY generates an entire system — from requirements to running application — by decomposing the job into specialized roles, each executed by a purpose-built agent.

**Key Capabilities:**
- 🗣️ Natural language → full-stack application
- 🤖 14+ specialized agents working in a sequential pipeline
- 🔄 Self-healing bug fix loop (up to 5 iterations)
- 🎨 Resonance-driven UI/UX (emotionally coherent design decisions)
- 📡 Real-time streaming file display (Cursor/Bolt-style)
- 🔒 Architecture freeze — prevents design drift during fixes
- 🧠 Persistent contextual memory — learns from each build
- ⚡ Parallel execution — frontend & backend generated simultaneously
- ✅ Progressive validation gates at every phase transition
- 🔑 Multi-provider AI routing (NVIDIA, Anthropic, OpenAI, OpenRouter)

---

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                          USER INPUT                                  │
│         "Build a React SaaS dashboard with authentication"           │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     CLI INTERFACE (cli.py)                           │
│          Rich terminal output · Command history · Validation         │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                  WORKFLOW ORCHESTRATOR                               │
│  ┌─────────────┐   ┌──────────────────┐   ┌──────────────────────┐  │
│  │ State       │   │  Checkpoint /    │   │  Parallel Executor   │  │
│  │ Machine     │◄──│  Recovery System │   │  (Frontend+Backend)  │  │
│  └─────────────┘   └──────────────────┘   └──────────────────────┘  │
└────────┬──────────────────┬──────────────────────┬──────────────────┘
         │                  │                       │
         ▼                  ▼                       ▼
┌──────────────┐   ┌──────────────────┐   ┌─────────────────────────┐
│  RESONANCE   │   │   SKILLS MANAGER │   │    CONTEXTUAL MEMORY    │
│  ENGINE      │   │   (700+ skills)  │   │    (learned patterns)   │
└──────────────┘   └──────────────────┘   └─────────────────────────┘
         │
         ▼ (for each phase)
┌─────────────────────────────────────────────────────────────────────┐
│                       AGENT PIPELINE                                 │
│                                                                      │
│  [Requirement Analyst] → [Competitive Researcher] → [Planner]       │
│       → [Architecture] → [Design Research]                          │
│       → ┌─[Frontend Coding (7 phases)]──────────────────────┐       │
│         │  Project Setup → Architecture → UI Components      │       │
│         │  → Layout → Core Pages → Auth Pages → Styling      │       │
│         └───────────────────────────────────────────────────┘       │
│       → ┌─[Backend Coding (7 phases)]───────────────────────┐       │
│         │  Project Setup → Models → Routes → Controllers     │       │
│         │  → Services → Middleware → Integration             │       │
│         └───────────────────────────────────────────────────┘       │
│       → [Code Validator] → [Testing] → [Bug Analysis]               │
│       → [Fix Planner] → [Fixer] → (loop up to 5x)                   │
│       → [Verifier] → [README Generator]                             │
└───────────────────────────┬─────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                 ARTIFACT MANAGER + FILE EXTRACTOR                    │
│       Streaming file writes · Live tracker · Disk persistence        │
└───────────────────────────┬─────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     GENERATED PROJECT                                │
│        Complete codebase, tests, README, .gitignore, configs         │
└─────────────────────────────────────────────────────────────────────┘
```

---

## System Components

| Layer | Module | Responsibility |
|---|---|---|
| **CLI** | `cli.py` | Rich terminal UI, command parsing, command history |
| **Orchestration V1** | `workflow_manager.py` | Legacy workflow manager (deprecated → use V2) |
| **Orchestration V2** | `workflow/orchestrator.py` | Production orchestrator with parallel execution |
| **State Machine** | `workflow/state_machine.py` | Phase transitions, validation, rollback |
| **Frontend Phases** | `workflow/frontend_phases.py` | 7-phase frontend generation executor |
| **Backend Phases** | `workflow/backend_phases.py` | 7-phase backend generation executor |
| **AI Interface V1** | `ai_interface.py` | Legacy AI abstraction (deprecated) |
| **AI Interface V2** | `core/ai_interface_v2.py` | Production AI interface with streaming |
| **Provider Intelligence** | `core/provider_intelligence.py` | Multi-provider health, load balancing, fallbacks |
| **Skills Manager** | `skills_manager.py` / `core/skills_manager_v2.py` | Dynamic skill loading (700+ skills) |
| **Artifact Manager** | `artifact_manager.py` / `core/artifact_manager_v2.py` | Artifact CRUD, phase locking |
| **Contextual Memory** | `core/contextual_memory.py` | Persistent pattern/preference memory |
| **Knowledge Harvester** | `core/knowledge_harvester.py` | AI-powered pattern extraction from successful builds |
| **Error Detector** | `core/error_detector.py` | AI-powered failure analysis → memory |
| **Architecture Enforcer** | `core/architecture_enforcer.py` | Hash-based architecture freeze + drift detection |
| **Production Enforcer** | `core/production_enforcer.py` | Secret scanning, required files check |
| **Confidence Scorer** | `core/confidence_scorer.py` | Multi-axis build quality scoring (0-100) |
| **Validation Gates** | `core/validation_gates.py` | Quality thresholds per phase transition |
| **File Extractor** | `core/streaming_file_extractor.py` | Real-time streaming file parsing and disk writes |
| **File Tracker** | `core/file_generation_tracker.py` | Vibe-coding-style live file display |
| **Determinism** | `core/determinism.py` | SHA-256 build spec hashing for reproducibility |
| **Resonance Engine** | `resonance/` | 5-phase emotionally-driven design intelligence |
| **Config Validator** | `config_validator.py` | YAML config schema validation |
| **Type System** | `core/types.py` | Shared enums, Result, WorkflowState, AgentName |
| **Logging** | `core/logging.py` | Structured logging with categories |
| **Cache** | `core/cache.py` | In-memory/disk caching for AI responses |
| **Template Manager** | `core/template_manager.py` | Project starter template management |
| **Agents (prompts)** | `agents/*.txt` | 37 specialized agent prompt files |

---

## The Agent Pipeline

MUMMY operates through a sequential pipeline of 14 specialized agents. Each agent is a stateless prompt template backed by a dedicated AI model. Agents communicate exclusively through the **Artifact Manager** — one writes an artifact, the next reads it as input. This isolation prevents hallucination bleed and enables precise rollback.

Every agent follows a universal **4-Step Skill Learning Workflow**:
1. **READ TASK** — Ingest the assigned artifact from the previous phase
2. **PICK SKILLS** — Identify which of the 700+ skills are relevant
3. **LEARN SKILLS** — Study the selected skills before proceeding
4. **PERFORM TASK** — Generate output using learned best practices

---

### 1. Requirement Analyst Agent

| Property | Value |
|---|---|
| **Prompt file** | `agents/requirement_analyst_prompt.txt` |
| **Model** | `nvidia/nemotron-3-nano-30b-a3b` |
| **Input** | Raw user prompt |
| **Output** | `planning/REQUIREMENTS.md` — Technical Requirements Document (TRD) |
| **Purpose** | Expands a vague user prompt into a full TRD with functional requirements, non-functional requirements, risk assessments, and technical constraints |

The Requirement Analyst is the **first agent** in the pipeline. It takes the raw, potentially ambiguous user request and converts it into a structured Technical Requirements Document. This prevents downstream agents from making conflicting assumptions about scope.

**Output Sections Produced:**
- Core Objectives & success metrics
- Functional Requirements (Must-Have, Should-Have)
- Non-Functional Requirements (performance, scalability, accessibility, security)
- Technical Constraints (stack, platform, integrations)
- Risk Assessment with explicit stated assumptions

---

### 2. Competitive Researcher Agent

| Property | Value |
|---|---|
| **Prompt file** | `agents/competitive_researcher_prompt.txt` |
| **Model** | `meta/llama-3.1-70b-instruct` |
| **Input** | `planning/REQUIREMENTS.md` |
| **Output** | `planning/COMPETITIVE_ANALYSIS.md` |
| **Purpose** | Simulates a market scan of 3-5 competing products to establish UX standards, visual design language baselines, and innovation opportunities |

The Competitive Researcher ensures the generated project does not look generically AI-generated. It establishes the visual and functional bar by identifying:

**What it researches:**
- Industry-standard feature checklists ("must-haves" for the app category)
- Recommended UX patterns (e.g., "Pinterest masonry layout", "Tinder swipe")
- Visual design language (specific color palettes with hex codes, typography, aesthetic — e.g., "Neo-brutalist", "Glassmorphic")
- Innovation gaps and differentiator opportunities

This data feeds directly into both the **Design Research Agent** and the **Resonance Engine**.

---

### 3. Planner Agent

| Property | Value |
|---|---|
| **Prompt file** | `agents/planner_prompt.txt` |
| **Model** | `nvidia/nemotron-3-nano-30b-a3b` |
| **Input** | Requirements TRD + Competitive Analysis |
| **Output** | `planning/PROJECT_PLAN.md` |
| **Purpose** | Creates the master project plan with phase-wise instructions for all downstream coding agents |

The Planner is the **strategic orchestration agent**. It synthesizes the TRD and competitive analysis into an actionable plan.

**Critical Planner Responsibilities:**
- **Scope Detection** — Determines if the project is `frontend-only`, `backend-only`, or `full-stack` (affects which phases run)
- **Tech Stack Selection** — Recommends framework choices if not specified (React, NestJS, FastAPI, etc.)
- **Phase-wise Coding Instructions** — Produces explicit per-phase checklists telling coding agents exactly what files to create
- **Data Model Design** (for backend) — Defines entities, schemas, and relationships
- **User Flow Documentation** (for frontend) — Maps key user journeys

**Phase instructions produced for coding agents:**
```
Phase 1: Project Setup & Configuration
Phase 2: Architecture & Routing
Phase 3: Core UI Components / Models
Phase 4: Layout / Controllers
Phase 5: Pages / Services
Phase 6: Auth Pages / Middleware
Phase 7: Styling & Integration
```

---

### 4. Architecture Agent

| Property | Value |
|---|---|
| **Prompt file** | `agents/architecture_prompt.txt` |
| **Model** | `nvidia/nemotron-3-nano-30b-a3b` |
| **Input** | `planning/PROJECT_PLAN.md` |
| **Output** | `architecture/ARCHITECTURE.md` (then immediately **frozen**) |
| **Purpose** | Designs the complete system architecture using enterprise patterns, ADRs, and detailed component specifications |

The Architecture Agent is the **most critical planning agent** because its output is frozen immediately after creation. All subsequent agents — coding, testing, fixing — are bound by this specification and cannot deviate from it.

**Architecture Decisions Documented (per ADR format):**
- Microservices vs monolith vs modular monolith
- Database choices with justification
- Authentication strategy (JWT/OAuth/session)
- API design (REST/GraphQL/tRPC)
- State management patterns
- Caching strategy
- Error handling conventions
- Security considerations
- Scalability and deployment strategy

**Architecture outputs feed:**
- `ArchitectureEnforcer` — which creates a SHA-256 hash lock file
- All coding agents — which must strictly follow specifications
- `ValidationGates` — which enforces compliance

---

### 5. Design Research Agent

| Property | Value |
|---|---|
| **Prompt file** | `agents/design_research_prompt.txt` |
| **Model** | `nvidia/nemotron-3-nano-30b-a3b` |
| **Input** | Project plan + Architecture + Resonance Engine intelligence + Competitive analysis |
| **Output** | `design/DESIGN_RESEARCH.md` |
| **Purpose** | Researches and documents premium, modern UI/UX patterns to prevent generic-looking AI output |

The Design Research Agent integrates with the **Resonance Engine** — receiving pre-computed emotional intent, cultural context, sentiment scores, industry classification, and target audience from the `ContextualIntelligenceEngine`. This makes it the most design-aware agent in the system.

**Mandatory Research Requirements:**
- Cutting-edge trend mapping: Glassmorphism, Noise Textures, Masking, Advanced Bento Grid layouts
- **Aesthetic Soul Mandate** — identifies a named aesthetic stance (e.g., "Futuristic Noir", "Soft Organicism", "Editorial Minimalism")
- **Typography Rule** — Never defaults to Inter/Roboto; uses character-rich typefaces
- Premium pattern justification — must explain why a pattern is "Premium" not "Safe/Generic"
- Competitive visual patterns derived from the Competitive Researcher's findings

**Resonance inputs consumed:**
- `industry`, `target_audience`, `interaction_type`
- `emotional_tone`, `cultural_context`
- `semantic_keywords`, `design_patterns`
- `sentiment_score`, `confidence`
- `competitive_analysis`

---

### 6. Frontend Coding Agent

| Property | Value |
|---|---|
| **Prompt files** | `agents/frontend_coding_prompt.txt` + 7 phase-specific prompts |
| **Model** | `minimaxai/minimax-m2.5` (per phase sub-agents) |
| **Input** | Architecture, Design Research, Project Plan, Skills |
| **Output** | All frontend source files streamed directly to disk |
| **Purpose** | Generates complete, production-grade frontend codebase using 7 sequential phases |

The Frontend Coding Agent is actually **7 sub-agents** that run in sequence. This multi-phase approach was designed specifically to solve the **token limit problem** — generating an entire React application in one call results in truncation, missing files, and broken code. Each phase focuses on a bounded set of files with its own dedicated model configuration.

**Critical output directives:**
- **Never** write conversational text — only direct `OPERATION: WRITE` file blocks
- **Auto-detects** tech stack from `tech_stack` input (React/Vue/Angular/Svelte, TypeScript/JavaScript)
- Generates stunning, modern interfaces — not basic templates
- Each phase is fully independent with its own prompt, model, max_tokens, and temperature

**Phase Details:**

| Phase | Sub-prompt | What is Generated |
|---|---|---|
| 1. Project Setup | `frontend_project_setup_prompt.txt` | `package.json`, `tsconfig.json`, `vite.config.ts`, `.env`, path aliases |
| 2. Architecture | `frontend_architecture_prompt.txt` | Folder structure, `App.tsx`, `main.tsx`, routing, type definitions |
| 3. UI Components | `frontend_ui_components_prompt.txt` | `Button`, `Card`, `Input`, `Modal`, `Alert`, `Loader` — base UI library |
| 4. Layout | `frontend_layout_prompt.txt` | `Header`, `Sidebar`, `Footer`, `Layout` wrapper |
| 5. Core Pages | `frontend_pages_prompt.txt` | `Home`, `Dashboard`, `Settings`, `NotFound` |
| 6. Auth Pages | `frontend_pages_auth_prompt.txt` | `Login`, `Register`, `Profile`, `ForgotPassword` |
| 7. Styling & Integration | `frontend_styling_prompt.txt` | Global CSS, animations, responsive design, themes, API hooks |

All files are written to disk in real-time via the `StreamingFileExtractor` as the model streams tokens.

---

### 7. Backend Coding Agent

| Property | Value |
|---|---|
| **Prompt files** | `agents/backend_coding_prompt.txt` + 7 phase-specific prompts |
| **Model** | `minimaxai/minimax-m2.5` |
| **Input** | Architecture spec, Project Plan, Skills, API contracts |
| **Output** | All backend source files + API integration layer |
| **Purpose** | Generates complete, production-grade backend codebase in 7 sequential phases |

The Backend Coding Agent uses the same 7-phase architecture as the frontend. It produces the backend codebase AND the API integration layer (the frontend API client code that connects to the backend).

**Phase Details:**

| Phase | Sub-prompt | What is Generated |
|---|---|---|
| 1. Project Setup | `backend_project_setup_prompt.txt` | `package.json`/`pyproject.toml`, build config, `nest-cli.json`, environment files |
| 2. Models | `backend_models_prompt.txt` / `_optimized` | TypeORM/Prisma entities, Pydantic schemas, database models |
| 3. Routes | `backend_routes_prompt.txt` / `_optimized` | Express/NestJS/FastAPI route definitions |
| 4. Controllers | `backend_controllers_prompt.txt` / `_optimized` | Request handlers, DTO validation, response formatting |
| 5. Services | `backend_services_prompt.txt` | Business logic layer (critical — prevents logic bleeding into controllers) |
| 6. Middleware | `backend_middleware_prompt_optimized.txt` | Authentication middleware, request validation, logging, CORS |
| 7. Integration | `backend_integration_prompt.txt` / `_optimized` | API client code for frontend, type-safe API contracts |

**Parallel execution:** When `use_parallel_fullstack: true` is active, backend and frontend agents run **simultaneously** in separate threads using separate API key allocations, cutting total generation time significantly.

---

### 8. Code Validator Agent

| Property | Value |
|---|---|
| **Prompt file** | `agents/code_validator_prompt.txt` |
| **Model** | Configured in `config.yaml` |
| **Input** | All generated files from frontend + backend phase manifests |
| **Output** | `code_validation/VALIDATION_REPORT.md` |
| **Purpose** | Validates every generated file BEFORE the project is built, catching errors early |

The Code Validator is a **quality gate** placed between code generation and testing. It inspects files one-by-one without executing them.

**Validation Checks Performed:**
1. **Syntax Validation** — Unmatched brackets, braces, incomplete JSX tags, invalid token sequences
2. **Import Validation** — Verifies all import paths will resolve, detects circular imports, checks default vs named import consistency
3. **Completeness Validation** — Detects truncated files, placeholder comments (`// TODO`, `// ...`, `// rest of code`), empty implementations
4. **File Existence Validation** — Checks that imported components and config files actually exist
5. **TypeScript Validation** — Type errors, missing type definitions, incorrect type usage

**Routing logic:** When errors are found, the validator routes them to the correct agent:
- `.tsx`, `.jsx`, `.css`, `.html` → `frontend_coding` agent
- `.py`, server `.js/.ts` → `backend_coding` agent
- Config files → based on project type

---

### 9. Testing Agent

| Property | Value |
|---|---|
| **Prompt file** | `agents/testing_prompt.txt` |
| **Model** | Configured in `config.yaml` |
| **Input** | Complete generated codebase (provided as structured file paths + contents) |
| **Output** | `testing/TEST_REPORT.md` — structured report of ALL errors found |
| **Purpose** | **Runs the actual project** (install → build → execute → test) and captures every error with exact file paths and line numbers |

The Testing Agent's **primary job is to run the project**, not just write tests. It is strictly forbidden from fixing bugs — its only job is to discover, execute, and report all failures.

**What it actually does (in order):**
1. **Analyzes the codebase** — Reviews the provided file structure and contents to understand what was generated
2. **Detects project type** — Determines if the project is `frontend-only`, `backend-only`, or `full-stack` by inspecting directory structure and files
3. **Installs dependencies** — Runs `npm install` (or equivalent) in each sub-project
4. **Builds the project** — Runs `npm run build` and captures all compilation/bundling errors
5. **Runs the project** — Starts the dev server (`npm run dev` / `npm start`) and captures runtime errors
6. **Runs existing tests** — Executes `npm run test` if a test script exists
7. **Writes test files** — Generates actual test code files (`.test.ts` / `.spec.ts`) using Vitest/Jest/Playwright
8. **Produces the report** — Writes `TEST_REPORT.md` with all findings

**Execution sequences used:**

*For frontend-only projects:*
```bash
npm install
npm run build
timeout 10s npm run dev       # capture startup errors
npm run test                  # run existing tests
node --check <file>.js        # syntax check vanilla JS projects
```

*For full-stack projects:*
```bash
cd backend && npm install && npm run build
cd frontend && npm install && npm run build
# Start backend in background, wait 5s, then start frontend
npm run test
```

**Strict rules enforced:**
- Executes **REAL commands** — never simulates or imagines output
- Captures **EXACT error messages** with file paths and line numbers
- Does **NOT fix bugs** and does **NOT modify code**
- Does **NOT write shell commands in test files** — a dedicated section of the prompt explicitly guards against this common AI failure mode

**Critical: Test File Generation Rules**

When generating test code, every `.test.ts` / `.spec.ts` file MUST contain actual runnable test code using proper testing patterns — never shell commands, directory trees, or placeholder comments. The prompt enforces this with explicit ❌/✅ examples.

**Test frameworks used:**
- Frontend unit/component tests: Vitest + `@testing-library/react` + `userEvent`
- Backend tests: Jest (TypeScript/Node) / Pytest (Python)
- E2E tests: Playwright (`test`, `expect`, `page.goto`, `page.fill`, `page.click`)

**`TEST_REPORT.md` structure produced:**

| Section | Contents |
|---|---|
| Project Type Detection | Type, has backend, has frontend, has package.json |
| Dependency Installation | PASS / FAIL / SKIPPED + errors |
| Build/Compilation | PASS / FAIL / SKIPPED + build errors |
| Project Execution | Started PASS/FAIL + runtime errors |
| Test Results | Tests run / passed / failed counts |
| ALL ERRORS FOUND | Per-error: Type, File, Line, Message, Stack Trace |
| Summary | Total counts + `PROCEED TO VERIFICATION` or `START BUG FIX LOOP` |
| Errors for Fixer | `[File:Line] — error message` list for the Bug Analysis Agent |

---

### 10. Bug Analysis Agent

| Property | Value |
|---|---|
| **Prompt file** | `agents/bug_analysis_prompt.txt` |
| **Model** | Configured in `config.yaml` |
| **Input** | `testing/TEST_REPORT.md` + all error traces |
| **Output** | `debugging/BUG_ANALYSIS.md` |
| **Purpose** | Diagnoses root causes; categorizes bugs; assesses fix complexity; prioritizes fixes |

The Bug Analysis Agent reads ALL error output and performs structured root-cause analysis without touching the codebase.

**Bug Categories:**
| Category | Description |
|---|---|
| SYNTAX | Code parsing errors |
| LOGIC | Incorrect business logic |
| INTEGRATION | API/database connection failures |
| DEPENDENCY | Missing or incompatible packages |
| CONFIGURATION | Environment or config errors |
| DESIGN | UI/component rendering issues |

The output includes: bug ID, category, severity, affected files, root cause hypothesis, fix complexity estimate, and fix priority ranking.

---

### 11. Fix Planner Agent

| Property | Value |
|---|---|
| **Prompt file** | `agents/fix_planner_prompt.txt` |
| **Model** | Configured in `config.yaml` |
| **Input** | `debugging/BUG_ANALYSIS.md` + `architecture/ARCHITECTURE.md` |
| **Output** | `debugging/FIX_PLAN.md` |
| **Purpose** | Creates surgical fix strategies — determining order, specific files + lines, and validation criteria |

The Fix Planner bridges the Bug Analyst and the Fixer. It produces actionable fix plans that:
- Order fixes by severity (build errors first → runtime → test failures)
- Specify exact file paths and line numbers
- Ensure fixes don't violate the frozen architecture
- Define validation criteria to confirm the fix worked
- Prevent the Fixer from accidentally introducing new bugs

---

### 12. Fixer Agent

| Property | Value |
|---|---|
| **Prompt file** | `agents/fixer_prompt.txt` |
| **Model** | Configured in `config.yaml` |
| **Input** | `debugging/FIX_PLAN.md` + `debugging/ERRORS_FOUND.md` |
| **Output** | Directly modifies source files with surgical edits |
| **Purpose** | Applies minimal, precise code fixes without rewriting entire files |

The Fixer is the only agent permitted to modify existing source files. It uses **surgical edit mode** — making the smallest possible change to fix each specific bug, never rewriting whole files.

**File Operation Support:**
- `READ_FILE: path` — Read entire file
- `READ_FILE: path; LINES: 10-25` — Read specific line range
- `READ_FILE: path; CONTEXT_LINE: 15; CONTEXT_LINES: 5` — Read with context
- Patch-style edit operations with before/after context

**Strict constraints:**
- Only modifies files listed in the fix plan
- Cannot modify `architecture/` artifacts
- Cannot introduce new dependencies without architecture approval
- Bug fix loop runs up to `max_fix_iterations: 5` times before halting

---

### 13. Verifier Agent

| Property | Value |
|---|---|
| **Prompt file** | `agents/verifier_prompt.txt` |
| **Model** | Configured in `config.yaml` |
| **Input** | Original user prompt + `planning/` + `testing/` + full codebase |
| **Output** | `verification/VERIFICATION_REPORT.md` |
| **Purpose** | Final quality inspector — verifies the delivered project matches the original user intent |

The Verifier is the **last agent before delivery**. It performs a comprehensive intent alignment check.

**Verification Checklist:**
- All requirements from project plan addressed
- Architecture matches the specified tech stack
- All code files are complete and compilable
- Tests passing (or acceptable failure rate)
- `README.md` exists with setup instructions
- No critical security issues detected
- Project ran successfully (verified via test report)
- All errors were addressed by Fixer agent

**Output includes:**
- Intent Alignment score (0-100%)
- Feature coverage report
- Gap analysis (what was missed)
- Overall confidence score
- Delivery recommendation

---

### 14. README Generator Agent

| Property | Value |
|---|---|
| **Prompt file** | `agents/readme_generator_prompt.txt` |
| **Model** | Configured in `config.yaml` |
| **Input** | Project name, description, tech stack, features, file structure |
| **Output** | `README.md` in project root |
| **Purpose** | Generates a professional, emoji-enhanced README for the delivered project |

The README Generator creates developer-ready documentation including: project title, feature list, tech stack badges, getting started guide, installation steps, project structure overview, usage instructions, and contributing guidelines.

---

## Workflow State Machine

MUMMY's workflow is governed by a strict state machine that enforces valid phase transitions and prevents illegal state jumps.

```
IDLE
  └─► REQUIREMENT_ANALYSIS
          └─► COMPETITIVE_RESEARCH
                   └─► PLANNING
                            └─► ARCHITECTURE
                                     └─► DESIGN_RESEARCH
                                              ├─► BACKEND_CODING ──┐
                                              └─► FRONTEND_CODING ─┤
                                                                    └─► CODE_VALIDATION
                                                                             └─► TESTING
                                                                                  └─► BUG_ANALYSIS
                                                                                           └─► FIX_PLANNING
                                                                                                    └─► FIXING
                                                                                                         └─► (loop back to TESTING)
                                                                                                         └─► VERIFICATION
                                                                                                                  └─► COMPLETE
                                                                                                                  └─► FAILED
                                                                                                                  └─► CANCELLED
```

**All states are defined in `core/types.py` as the canonical `WorkflowState` enum:**

| State | Description |
|---|---|
| `IDLE` | Initial state, awaiting input |
| `REQUIREMENT_ANALYSIS` | TRD generation in progress |
| `COMPETITIVE_RESEARCH` | Market scan in progress |
| `PLANNING` | Master project plan creation |
| `ARCHITECTURE` | System architecture design + freeze |
| `DESIGN_RESEARCH` | UI/UX pattern research |
| `BACKEND_CODING` | 7-phase backend generation |
| `FRONTEND_CODING` | 7-phase frontend generation |
| `CODE_VALIDATION` | Pre-build file-by-file validation |
| `TESTING` | Test writing + execution |
| `BUG_ANALYSIS` | Root cause analysis |
| `FIX_PLANNING` | Fix strategy creation |
| `FIXING` | Surgical code fixes |
| `VERIFICATION` | Intent alignment check |
| `COMPLETE` | Successful delivery |
| `FAILED` | Unrecoverable error |
| `CANCELLED` | User-initiated or timeout cancellation |

**Checkpoint & Recovery:** After every phase the orchestrator saves a `CHECKPOINT.json` with:
- Current state
- Completed phases list
- All artifact paths
- Confidence scores
- Timestamp

If MUMMY crashes or is interrupted, `--resume` mode restores from the last checkpoint.

---

## Core Infrastructure Modules

### Workflow Engine (V2)

**`core/workflow.py`** — Production async workflow engine.

The V2 engine is fully asynchronous (using `asyncio`) and supports parallel phase execution. Key components:

- **`PhaseConfig`** — Configures each phase (timeout, max retries, retry delay, parallelization eligibility)
- **`PhaseContext`** — Immutable context passed to each phase executor (workflow ID, paths, config, inputs)
- **`PhaseExecutor`** (abstract) — Base class for all phase executors with built-in retry logic
- **`WorkflowEngine`** — Top-level orchestrator managing the full `PhaseConfig` registry

Each phase executor's `execute()` and `validate_output()` are async, enabling the engine to run multiple phases concurrently when `can_parallelize: true`.

---

### AI Interface Layer

**`ai_interface.py`** (V1, deprecated) / **`core/ai_interface_v2.py`** (V2)

The AI Interface is the **single abstraction layer** for all LLM calls. It handles:

- **Multi-provider routing** — Anthropic, OpenAI, OpenRouter, NVIDIA APIs
- **Streaming responses** — Real-time token streaming to the `StreamingFileExtractor`
- **Rate limiting** — Per-provider token-per-minute and request-per-minute limits
- **Retry logic** — Exponential backoff on API failures
- **Response caching** — SHA-256 keyed response cache to avoid redundant calls
- **WaitingTimer** — Daemon thread that prints elapsed time during long API calls
- **Token counting** — Tracks usage per agent per session

---

### Provider Intelligence System

**`core/provider_intelligence.py`**

Manages AI provider health with real-time metrics:

- **`ProviderMetrics`** — per-model request count, success rate, avg latency, consecutive failures
- **`ProviderStatus`** — `ONLINE` | `DEGRADED` | `OFFLINE` (determined automatically from failure rate)
- **Smart routing** — Automatically avoids degraded/offline providers
- **Fallback chains** — Each agent has a primary provider and automatic fallback options
- **Metrics persistence** — Provider health saved to `.mummy_cache/provider_metrics.json`

---

### Skills Manager

**`skills_manager.py`** / **`core/skills_manager_v2.py`**

The Skills Manager dynamically loads relevant expert knowledge — called "skills" — into each agent's system prompt before generation. This is what makes agents expert-level rather than generic.

**How it works:**
```
Agent invocation request
        ↓
Load base skills from config (agent-specific)
        ↓
Detect context patterns from prompt (50+ tech patterns)
        ↓
Load contextual skills (React, TypeScript, NestJS, FastAPI, etc.)
        ↓
Score + rank by relevance
        ↓
Return top-N skills (default: 10, configurable)
        ↓
Inject into agent system prompt
```

**Configuration:**
```yaml
skills:
  max_skills_per_agent: 10
  max_content_chars: 2000
  min_score_threshold: 1.0
```

Skills are stored as `.txt` files in `.agent/skills/skills/` — covering React, TypeScript, NestJS, FastAPI, PostgreSQL, Redis, authentication, testing, accessibility, performance, security, and 700+ more topics.

---

### Artifact Manager

**`artifact_manager.py`** / **`core/artifact_manager_v2.py`**

The Artifact Manager is the **shared memory bus** between all agents. Agents never communicate directly — they write artifacts, the next agent reads them.

**Artifact directory structure created:**
```
.artifacts/
├── planning/
│   ├── REQUIREMENTS.md
│   ├── COMPETITIVE_ANALYSIS.md
│   └── PROJECT_PLAN.md
├── architecture/
│   ├── ARCHITECTURE.md
│   ├── ARCHITECTURE_FREEZE.json   ← SHA-256 hash lock
│   └── TECH_STACK.json
├── design/
│   └── DESIGN_RESEARCH.md
├── code_validation/
│   └── VALIDATION_REPORT.md
├── testing/
│   ├── TEST_REPORT.md
│   └── BUG_REPORT.md
├── debugging/
│   ├── BUG_ANALYSIS.md
│   ├── FIX_PLAN.md
│   └── ERRORS_FOUND.md
├── verification/
│   └── VERIFICATION_REPORT.md
└── CHECKPOINT.json
```

**Key methods:**
- `write_artifact(phase, name, content)` — Atomic write with validation
- `read_artifact(phase, name)` — Read artifact with existence check
- `artifact_exists(phase, name)` — Existence check
- `freeze_architecture(spec)` — Creates the SHA-256 lock file

---

### Contextual Memory

**`core/contextual_memory.py`**

MUMMY maintains long-term memory across builds. Each successful project teaches MUMMY patterns it can reuse in future projects.

**Memory types stored:**
| Type | Example |
|---|---|
| `preference` | "User always wants dark-mode by default" |
| `pattern` | "NestJS + Prisma works better than TypeORM for this user" |
| `error_fix` | "Fix for `Cannot find module tsconfig-paths`" |
| `design_decision` | "Sidebar navigation preferred over top navigation for dashboards" |

**`MemoryItem` fields:**
- `content` — Textual description of the learned pattern
- `type` — Category of memory
- `tags` — Searchable tags (`["react", "auth", "jwt"]`)
- `context` — Phase and project context metadata
- `embedding` — Reserved for future vector search integration
- `usage_count` — Tracks how often this memory is retrieved

**Retrieval** uses keyword + tag matching (with a future vector search upgrade path).

---

### Knowledge Harvester

**`core/knowledge_harvester.py`**

Runs automatically after each successful build. Uses an AI model (Gemini Flash) to analyze the generated project's source code and extract reusable architectural patterns, naming conventions, and code quality insights — storing them in `ContextualMemory`.

This creates a **flywheel effect**: the more projects MUMMY builds, the better it becomes.

---

### Error Detector

**`core/error_detector.py`**

Runs after each failed build. Uses AI analysis (Llama 3.3-70B) to extract structured `error_fix` memories from error logs — so MUMMY avoids making the same mistake twice.

---

### Architecture Enforcer

**`core/architecture_enforcer.py`**

After the Architecture Agent writes `ARCHITECTURE.md`, the Architecture Enforcer immediately **freezes** it by computing a SHA-256 hash.

- `freeze_architecture(spec)` — Computes hash, saves `ARCHITECTURE_FREEZE.json`
- `is_frozen()` — Checks if freeze file exists
- `detect_drift(current_arch)` — Compares current architecture hash against frozen hash
- If drift is detected, the workflow halts with a descriptive error

This prevents the common AI failure mode of silently changing the architecture mid-build when a fix seems convenient.

---

### Production Enforcer

**`core/production_enforcer.py`**

Scans the generated project for production readiness issues:

- **Secret detection** — Scans all JS/TS/Python files for hardcoded API keys, passwords, tokens using regex patterns
- **Required files check** — Ensures `README.md` and `.gitignore` exist
- **Security patterns checked:** API key literals, password literals, generic long string tokens

Produces a `ProductionReport` with `is_production_ready: bool` and lists of all detected issues.

---

### Confidence Scorer

**`core/confidence_scorer.py`**

Produces a multi-dimensional quality score (0-100) for each build:

| Dimension | What it measures |
|---|---|
| `architecture_compliance` | Do generated files match the architecture spec? |
| `test_coverage` | Do test files exist? What's the coverage? |
| `code_quality` | No console.log, no hardcoded secrets, proper file organization |
| `design_adherence` | Does UI match the design research decisions? |

The `overall_confidence` score is a weighted average. If confidence plateaus below `confidence_threshold: 0.8` after multiple fix iterations, the workflow halts to avoid infinite loops.

---

### Validation Gates

**`core/validation_gates.py`**

Enforces quality thresholds at each phase transition. Prevents moving to the next phase if the current phase output doesn't meet minimum quality standards.

**Gate checks include:**
- Domain keyword validation (detects wrong-domain code generation — e.g., e-commerce code generated for a task manager)
- Critical file existence validation (all framework entry points must exist)
- Architecture compliance scoring
- Tech stack consistency checks

**`ValidationResult` fields:**
- `passed` — Boolean gate pass/fail
- `score` — Actual quality score achieved
- `threshold` — Minimum required score
- `blocking` — Whether a failure blocks the next phase or just warns

---

### Streaming File Extractor

**`core/streaming_file_extractor.py`**

The core of MUMMY's real-time file generation display. Instead of waiting for the full AI response and then extracting files, this module processes the token stream as it arrives.

**Algorithm:**
1. AI model begins streaming response tokens
2. Each chunk is fed to `StreamingFileExtractor.feed(chunk)`
3. The extractor scans the growing buffer for completed `````...````` code blocks with `File:` markers
4. When a complete block is detected: extract file path + content, write to disk, signal the `FileGenerationTracker`
5. The user sees each file appear on-screen **while the model is still generating the next file**
6. `finalize()` returns the complete accumulated content for artifact saving

**Supported file marker formats:**
```
OPERATION: WRITE
FILE: src/components/Button.tsx
---
CONTENT:
...
```
```
// File: src/components/Button.tsx
...
```
```html
<!-- File: src/index.html -->
...
```

---

### File Generation Tracker

**`core/file_generation_tracker.py`**

Provides the **vibe-coding visual experience** — showing each file being generated with a live file tree, code preview snippets, language detection, progress bars per phase, and colorized Rich terminal output.

**Tracks per file:**
- `FileStatus`: `PENDING` → `GENERATING` → `WRITING` → `COMPLETE` | `ERROR`
- `size_chars`, `size_lines`
- Language (auto-detected from extension)
- Generation time in milliseconds
- First few lines as preview

**Tracks per phase:**
- `PhaseProgress`: total expected files, completed count, start/end time, status

This is what makes MUMMY visually resemble Cursor, Bolt, and v0's streaming code generation experience.

---

### Determinism / Build Hasher

**`core/determinism.py`**

Ensures reproducible builds. Given the same prompt, architecture, design spec, and model configuration, MUMMY will produce a deterministic SHA-256 `build_hash`.

The `BuildManifest` records:
- `build_hash` — Unique fingerprint of the build specification
- `build_id` — Timestamped build identifier
- `output_files` — All generated file paths
- `model_versions` — Which model was used for each agent

This supports build auditing, caching, and regression testing.

---

## The Resonance Engine

The Resonance Engine (`resonance/`) is MUMMY's **design intelligence system** — a 5-phase pipeline that transforms a project description into emotionally coherent, culturally-aware design specifications. This is what prevents MUMMY from generating generic-looking AI output.

### Phase 1: Contextual Intelligence Layer

**`resonance/contextual_intelligence.py`** — `ContextualIntelligenceEngine`

Extracts structured semantic intelligence from the user's project description using rule-based classification (no external APIs required).

**Extracted dimensions:**
- `Industry` — fintech, healthcare, ecommerce, education, entertainment, productivity, social, gaming, travel, food
- `TargetAudience` — consumer, enterprise, small_business, developer, student, senior, children
- `InteractionType` — dashboard, landing_page, tool, marketplace, social_feed, editor, viewer, form, wizard
- `EmotionalTone` — professional, casual, playful, serious, urgent, calm, energetic, minimal, luxurious, friendly
- `CulturalContext` — north_america, europe, asia_pacific, latin_america, middle_east, africa, global
- `DesignPattern` — card_layout, sidebar_navigation, top_navigation, ...
- `sentiment_score` — Positive/negative/neutral sentiment of the project description
- `semantic_keywords` — Top domain-specific keywords extracted
- `confidence` — Classifier confidence level

---

### Phase 2: Emotional Intent Engine

**`resonance/emotional_intent.py`** — `EmotionalIntentEngine`

Maps the contextual intelligence output to one of **8 primary emotional intents**:

| Emotional Intent | Used For |
|---|---|
| **Trust** | Fintech, healthcare, legal, enterprise B2B |
| **Urgency** | E-commerce checkout, alerts, deadlines |
| **Focus** | Productivity tools, developer tools, editors |
| **Creativity** | Design tools, creative platforms, portfolios |
| **Exploration** | Discovery apps, marketplaces, travel |
| **Authority** | Government, enterprise dashboards, analytics |
| **Comfort** | Mental health, social apps, consumer tools |
| **Precision** | Data tools, scientific, medical |

**Additional classifications:**
- `RiskLevel` — financial, health, creative, casual, informational
- `UserType` — consumer, enterprise, developer, student, senior, children

---

### Phase 3: Emotional-to-Design Translation System

**`resonance/design_translation.py`** — `DesignTranslationEngine`

Creates a **deterministic mapping** from emotional intent to concrete design tokens. All styling decisions are traceable to an emotional reason.

**Design token dimensions:**

| Token | Options |
|---|---|
| `SpacingScale` | tight, normal, wide, spacious |
| `BorderRadius` | sharp, small, medium, large, round |
| `ColorContrast` | low, moderate, high, very_high |
| `AnimationSpeed` | none, slow, calm, normal, fast, energetic |
| `TypographyWeight` | light, regular, medium, semibold, bold |
| `SemanticDensity` | minimal, light, moderate, dense, very_dense |

**Example mapping:**
- `Trust` → high color contrast, normal spacing, small border radius, calm animations, bold typography
- `Creativity` → moderate contrast, wide spacing, large border radius, energetic animations, varied weights

The `DesignTokenSet` is serialized and injected into the Design Research Agent's prompt, constraining its output to be emotionally coherent.

---

### Phase 4: Resonance Proxy Scoring System

**`resonance/resonance_scorer.py`** — `ResonanceScorer`

Computes a **Resonance Score** (0-100) for a generated design:

$$R = \frac{Clarity \times Flow \times Cultural\_Alignment \times Intent\_Consistency}{Friction + Ambiguity}$$

**Score thresholds:**
- Score ≥ 75 → Design accepted, proceed to coding
- Score < 75 → Trigger redesign loop (Design Research Agent re-runs)

**Score breakdown:**
- `clarity` (0-1) — How clearly the design communicates its purpose
- `flow` (0-1) — How naturally the user can navigate the interface
- `cultural_alignment` (0-1) — How well the design matches the detected cultural context
- `intent_consistency` (0-1) — How consistent the design is with the emotional intent
- `friction` (0-1) — How much cognitive effort is required
- `ambiguity` (0-1) — How many unclear design decisions exist

---

### Phase 5: Deterministic Traceability Logger

**`resonance/traceability.py`**

Creates a full audit trail: `emotional_intent → design_token → component → UI element`. Every styling decision in the generated frontend code can be traced back to the original emotional intent from the Resonance Engine.

Also maintains a `token_registry.json` as the source of truth for all design token definitions.

---

## Multi-Phase Code Generation

MUMMY splits code generation into multiple sequential phases to overcome LLM token limits and improve output quality.

### Frontend Phases (7 Phases)

```python
FrontendPhase.PROJECT_SETUP       → 16,000 tokens  temperature=0.1
FrontendPhase.ARCHITECTURE        → 16,000 tokens  temperature=0.1
FrontendPhase.UI_COMPONENTS       → 16,000 tokens  temperature=0.2
FrontendPhase.LAYOUT              → 16,000 tokens  temperature=0.2
FrontendPhase.PAGES_CORE          → 16,000 tokens  temperature=0.3
FrontendPhase.PAGES_AUTH          → 16,000 tokens  temperature=0.3
FrontendPhase.STYLING_INTEGRATION → 16,000 tokens  temperature=0.2
```

Lower temperature = deterministic config files. Higher temperature = more creative page designs.

### Backend Phases (7 Phases)

```python
BackendPhase.PROJECT_SETUP  → 12,000 tokens  temperature=0
BackendPhase.MODELS         → 12,000 tokens  temperature=0
BackendPhase.ROUTES         → 12,000 tokens  temperature=0
BackendPhase.CONTROLLERS    → 12,000 tokens  temperature=0
BackendPhase.SERVICES       → 12,000 tokens  temperature=0
BackendPhase.MIDDLEWARE     → 12,000 tokens  temperature=0
BackendPhase.INTEGRATION    → 12,000 tokens  temperature=0
```

Backend uses temperature=0 for maximum determinism in business logic.

**Parallel backend optimization:**
When `use_parallel_backend_phases: true`, `CONTROLLERS` and `MIDDLEWARE` phases run concurrently (they have no dependency on each other).

### Testing Phases (4 Phases)

```python
TestingPhase.UNIT_TESTS          # Pure logic testing
TestingPhase.COMPONENT_TESTS     # UI rendering tests
TestingPhase.INTEGRATION_TESTS   # API + database tests  
TestingPhase.E2E_TESTS           # User journey tests
```

### Validation Phases (4 Phases)

```python
ValidationPhase.SYNTAX_CHECK  # Parse for syntax errors
ValidationPhase.IMPORT_CHECK  # Verify all imports resolve
ValidationPhase.TYPE_CHECK    # TypeScript type validation
ValidationPhase.LINT_CHECK    # ESLint/Prettier compliance
```

---

## Workflow & Orchestration Layer

### `workflow/orchestrator.py` — `WorkflowOrchestrator`

The V2 orchestrator is the production-grade replacement for the legacy `workflow_manager.py`. It uses the modular phase executor pattern:

- `workflow_id` — Unique ID per run (enables concurrent workflows)
- Checkpoint save/load from `CHECKPOINT.json`
- Parallel full-stack execution (frontend + backend in separate threads)
- Integration with all core modules: Architecture Enforcer, Production Enforcer, Confidence Scorer, Validation Gates, Contextual Memory, Knowledge Harvester, Error Detector

### `workflow/state_machine.py` — `WorkflowStateMachine`

Implements all valid state transitions. The `is_valid_transition(from_state, to_state)` guard prevents illegal state jumps. `get_resume_phase(last_state)` determines where to restart after a checkpoint recovery.

### `workflow/frontend_phases.py` — `FrontendPhaseExecutor`

Handles execution of all 7 frontend sub-phases including:
- `detect_tech_stack()` — Auto-detects React/Vue/Angular/Svelte from project plan
- `detect_multipage_requirement()` — Checks if app needs multiple pages
- `build_file_structure()` — Builds expected file manifest for validation
- `build_tech_stack_description()` — Formats tech stack for agent injection

### `workflow/backend_phases.py` — `BackendPhaseExecutor`

Handles execution of all 7 backend sub-phases including:
- `detect_backend_scope()` — Determines REST API, GraphQL, WebSocket requirements

---

## Type System & Result Types

**`core/types.py`** is the canonical source of all shared types.

### `Result[T]` — Functional Error Handling

```python
@dataclass(frozen=True)
class Result(Generic[T]):
    value: Optional[T] = None
    error: Optional[str] = None

    @property
    def is_success(self) -> bool: ...

    @classmethod
    def success(cls, value: T) -> Result[T]: ...

    @classmethod  
    def failure(cls, error: str) -> Result[T]: ...
```

All phase executors return `Result[T]` — never raise exceptions directly. This enables clean error propagation without exception handling boilerplate throughout the codebase.

### `WorkflowMetrics` — Session-level telemetry

Tracks total phases, successes, failures, total tokens used, total time elapsed, and per-phase timing breakdown for the full workflow session.

### `WorkflowResult` — Final delivery artifact

Contains the final workflow outcome: success boolean, project path, generated files list, metrics, verification report, and error details if failed.

---

## Configuration Reference

**`config.yaml`** controls every aspect of MUMMY's behavior:

```yaml
system:
  max_fix_iterations: 5           # Max bug-fix loop iterations
  confidence_threshold: 0.8       # Min quality score before delivery
  timeout_per_phase: 300          # Seconds per phase (5 minutes)
  max_phase_retries: 2            # Retries on phase failure
  use_multi_phase_frontend: true  # Enable 7-phase frontend generation
  use_multi_phase_backend: true   # Enable 7-phase backend generation
  use_parallel_fullstack: true    # Frontend + backend run simultaneously
  use_parallel_backend_phases: true  # CONTROLLERS + MIDDLEWARE in parallel
  use_progressive_validation: true   # Validate between phases
  use_tool_based_generation: true    # Use tool calls for file generation

skills:
  max_skills_per_agent: 10        # Max skills injected per agent
  max_content_chars: 2000         # Max chars per skill
  min_score_threshold: 1.0        # Minimum relevance score

agents:
  planner:
    provider: "nvidia"
    model: "nvidia/nemotron-3-nano-30b-a3b"
    max_tokens: 16000
    temperature: 0.5
  
  frontend_coding:
    provider: "nvidia"
    model: "minimaxai/minimax-m2.5"
    max_tokens: 8000
    temperature: 0
  
  # ... (each agent independently configurable)
```

**Supported providers:** `nvidia`, `openrouter`, `anthropic`, `openai`

---

## CLI Interface

**`cli.py`** provides a Rich-powered terminal interface:

```bash
# Generate a new project
mummy build "Build a React task management app with authentication"

# Resume from checkpoint
mummy build --resume "my-project"

# Specify output directory
mummy build --output ./my-output "Build a FastAPI REST API"

# Check project status
mummy status

# View command history
mummy history

# Validate configuration
mummy validate-config
```

**CLI Features:**
- Project name validation (alphanumeric, hyphens, underscores; 2-50 chars; Windows reserved names blocked)
- Prompt validation (minimum length, content checks)
- Command history (last 100 commands, persisted to `~/.mummy_history`)
- Rich progress panels, spinners, markdown rendering
- Live file generation display (via `FileGenerationTracker`)
- Windows UTF-8 compatibility (`sys.stdout` re-wrapped on win32)

---

## Artifact Directory Structure

During a build, MUMMY creates the following artifacts alongside your generated project:

```
<project-root>/
├── .artifacts/
│   ├── planning/
│   │   ├── REQUIREMENTS.md          ← TRD from Requirement Analyst
│   │   ├── COMPETITIVE_ANALYSIS.md  ← Market scan results
│   │   └── PROJECT_PLAN.md          ← Master plan from Planner
│   ├── architecture/
│   │   ├── ARCHITECTURE.md          ← Frozen architecture spec
│   │   ├── ARCHITECTURE_FREEZE.json ← SHA-256 hash lock
│   │   └── TECH_STACK.json          ← Detected tech stack config
│   ├── design/
│   │   └── DESIGN_RESEARCH.md       ← UI/UX patterns researched
│   ├── code_validation/
│   │   └── VALIDATION_REPORT.md     ← Pre-build file validation
│   ├── testing/
│   │   ├── TEST_REPORT.md           ← Test execution results
│   │   └── BUG_REPORT.md            ← Summarized bugs found
│   ├── debugging/
│   │   ├── BUG_ANALYSIS.md          ← Root cause analysis
│   │   ├── FIX_PLAN.md              ← Ordered fix strategies
│   │   └── ERRORS_FOUND.md          ← Raw error catalog
│   ├── verification/
│   │   └── VERIFICATION_REPORT.md   ← Final intent alignment report
│   └── CHECKPOINT.json              ← Recovery state
├── .mummy/
│   └── memory/
│       └── memory_index.json        ← Persistent contextual memory
└── [generated project files]
```

---

## Technology Support

MUMMY's agents auto-detect and support the following technologies:

**Frontend Frameworks:**
- React (JSX/TSX) + Vite
- Vue 3 (Composition API)
- Angular
- Svelte / SvelteKit
- Next.js

**Backend Frameworks:**
- NestJS (TypeScript)
- Express.js
- FastAPI (Python)
- Django
- Flask

**Databases:**
- PostgreSQL (TypeORM / Prisma / SQLAlchemy)
- MongoDB (Mongoose)
- MySQL
- SQLite (development)
- Redis (caching)

**Authentication:**
- JWT (access + refresh tokens)
- OAuth 2.0 (Google, GitHub)
- Passport.js strategies
- FastAPI OAuth2PasswordBearer

**Testing:**
- Vitest + Testing Library (frontend)
- Jest (backend JS/TS)
- Pytest (Python)
- Playwright (E2E)
- Cypress (E2E)

**Deployment & Config:**
- Docker + docker-compose
- GitHub Actions CI/CD
- `.env` environment management
- ESLint + Prettier
- TypeScript strict mode

---

## Installation & Setup

### Prerequisites

- Python 3.10+
- Node.js 18+ (for generated projects)
- At least one API key (NVIDIA NIM, OpenRouter, Anthropic, or OpenAI)

### Install

```bash
git clone <repo-url>
cd mummy
pip install -e .
```

Or with all dependencies:

```bash
pip install -r requirements.txt
```

### Configure API Keys

Copy `.env.example` to `.env` and fill in your API keys:

```bash
cp .env.example .env
```

```env
# .env
NVIDIA_API_KEY=your_nvidia_api_key
OPENROUTER_API_KEY=your_openrouter_api_key
ANTHROPIC_API_KEY=your_anthropic_api_key
OPENAI_API_KEY=your_openai_api_key
```

At minimum, one provider key is required. NVIDIA NIM is the default provider.

### Validate Setup

```bash
mummy validate-config
```

---

## Usage Examples

```bash
# Full-stack SaaS app
mummy build "Build a React + NestJS SaaS project management tool with workspaces, projects, tasks, team members, and Stripe billing"

# Frontend-only
mummy build "Build a React frontend only portfolio website with animations, dark mode, and a projects gallery. No backend needed."

# Backend API only
mummy build "Build a FastAPI backend only REST API for a social media platform with users, posts, comments, and follow relationships"

# Simple dashboard
mummy build "Build a React analytics dashboard with charts, dark mode, and mock data"

# Resume interrupted build
mummy build --resume task-manager-app
```

---

## Project Structure

```
mummy/
├── agents/                          # 37 agent prompt template files
│   ├── planner_prompt.txt
│   ├── architecture_prompt.txt
│   ├── design_research_prompt.txt
│   ├── frontend_coding_prompt.txt
│   ├── backend_coding_prompt.txt
│   ├── code_validator_prompt.txt
│   ├── testing_prompt.txt
│   ├── bug_analysis_prompt.txt
│   ├── fix_planner_prompt.txt
│   ├── fixer_prompt.txt
│   ├── verifier_prompt.txt
│   ├── readme_generator_prompt.txt
│   ├── requirement_analyst_prompt.txt
│   ├── competitive_researcher_prompt.txt
│   ├── knowledge_harvester_prompt.txt
│   ├── error_analyzer_prompt.txt
│   ├── frontend_*_prompt.txt        # Phase-specific frontend prompts
│   ├── backend_*_prompt.txt         # Phase-specific backend prompts
│   └── ...
├── core/                            # Core infrastructure modules (V2)
│   ├── types.py                     # Canonical type definitions
│   ├── workflow.py                  # Async workflow engine
│   ├── ai_interface_v2.py           # Production AI interface
│   ├── provider_intelligence.py     # Multi-provider routing
│   ├── skills_manager_v2.py         # Dynamic skills loading
│   ├── artifact_manager_v2.py       # Artifact persistence
│   ├── contextual_memory.py         # Persistent memory
│   ├── knowledge_harvester.py       # Post-build learning
│   ├── error_detector.py            # Failure analysis
│   ├── architecture_enforcer.py     # Architecture freeze
│   ├── production_enforcer.py       # Security scanning
│   ├── confidence_scorer.py         # Quality scoring
│   ├── validation_gates.py          # Phase quality gates
│   ├── streaming_file_extractor.py  # Real-time file extraction
│   ├── file_generation_tracker.py   # Live generation display
│   ├── determinism.py               # Build reproducibility
│   ├── incremental_frontend.py      # Incremental generation
│   ├── project_validator.py         # Post-gen validation
│   ├── project_auto_fixer.py        # Automated fix application
│   ├── config.py                    # Config loading utilities
│   ├── cache.py                     # Response caching
│   ├── logging.py                   # Structured logging
│   ├── template_manager.py          # Starter templates
│   ├── tool_handler.py              # Tool-call file generation
│   └── templates/                   # Built-in project templates
├── workflow/                        # V2 workflow orchestration
│   ├── orchestrator.py              # Main orchestrator
│   ├── state_machine.py             # State transition logic
│   ├── frontend_phases.py           # Frontend phase executor
│   ├── backend_phases.py            # Backend phase executor
│   └── __init__.py
├── resonance/                       # Design intelligence engine
│   ├── contextual_intelligence.py   # Phase 1: Context extraction
│   ├── emotional_intent.py          # Phase 2: Intent classification
│   ├── design_translation.py        # Phase 3: Token mapping
│   ├── resonance_scorer.py          # Phase 4: Quality scoring
│   ├── traceability.py              # Phase 5: Audit trail
│   ├── feedback_loop.py             # Redesign loop
│   ├── ARCHITECTURE.md
│   ├── INTEGRATION_PLAN.md
│   ├── token_registry.json
│   └── schemas/
├── workflow_manager.py              # Legacy V1 orchestrator (deprecated)
├── ai_interface.py                  # Legacy V1 AI interface (deprecated)
├── artifact_manager.py              # Legacy V1 artifact manager (deprecated)
├── skills_manager.py                # Legacy V1 skills manager (deprecated)
├── cli.py                           # CLI entry point
├── config.yaml                      # Primary configuration
├── config_v2.yaml                   # V2 configuration
├── requirements.txt                 # Python dependencies
├── setup.py                         # Package setup
├── pyproject.toml                   # Modern package config
├── design_scraper.py                # Visual design scraping tool
├── ARCHITECTURE.md                  # System architecture documentation
├── MIGRATION_PLAN.md                # V1 → V2 migration guide
├── CRITICAL_FIXES_SUMMARY.md        # Critical bug fix history
├── FILE_EXTRACTION_FIX_SUMMARY.md   # File extraction improvements
├── REFACTORING_SUMMARY.md           # Refactoring history
├── PERFORMANCE_ANALYSIS.md          # Performance benchmarks
├── IMPROVEMENT_RECOMMENDATIONS.md   # Future roadmap
├── STARTER_TEMPLATES.md             # Template documentation
└── tests/                           # Unit + integration tests
    ├── test_frontend_agent.py
    ├── test_frontend_e2e.py
    ├── test_skills_manager.py
    ├── test_file_parsing.py
    ├── test_design_quality.py
    └── test_debug.py
```

---

## Architecture Notes

- **V1 → V2 Migration**: `workflow_manager.py`, `ai_interface.py`, `artifact_manager.py`, and `skills_manager.py` are all deprecated in favor of their equivalents in `core/`. They issue `DeprecationWarning` on import. See `MIGRATION_PLAN.md` for the migration guide.
- **Parallel Execution**: When `use_parallel_fullstack: true`, frontend and backend agents run in separate threads. Each thread has its own AI interface instance to avoid shared state issues.
- **Token Management**: Multi-phase generation was specifically introduced to solve the LLM token limit problem. Each phase has a 16,000 token budget (raised from earlier limits to prevent truncation).
- **Windows Compatibility**: The CLI wraps `sys.stdout` with UTF-8 encoding on win32 to handle Rich's Unicode output correctly.
- **Caching**: AI responses are cached by SHA-256 hash of the (model, system_prompt, user_message) tuple. Cache is persisted to `.mummy_cache/`.

---

*MUMMY is under active development. See `IMPROVEMENT_RECOMMENDATIONS.md` for the planned roadmap and `MIGRATION_PLAN.md` for upgrading from V1 to V2 modules.*
