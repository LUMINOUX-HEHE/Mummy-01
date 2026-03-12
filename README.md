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
   - [Workflow Engine V3](#workflow-engine-v3)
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
   - [Codebase Fixer](#codebase-fixer)
   - [Project Validator](#project-validator)
   - [Domain Contracts](#domain-contracts)
   - [Enterprise Feature Matrix](#enterprise-feature-matrix)
   - [Template Manager](#template-manager)
   - [Tool Handler](#tool-handler)
   - [Skill Learning](#skill-learning)
7. [The Resonance Engine](#the-resonance-engine)
   - [Contextual Intelligence Layer](#phase-1-contextual-intelligence-layer)
   - [Emotional Intent Engine](#phase-2-emotional-intent-engine)
   - [Design Translation System](#phase-3-emotional-to-design-translation-system)
   - [Resonance Scorer](#phase-4-resonance-proxy-scoring-system)
   - [Traceability Logger](#phase-5-deterministic-traceability-logger)
   - [Feedback Loop](#phase-6-feedback-loop)
8. [AppSpec Compiler System](#appspec-compiler-system)
   - [Schema & Validation](#schema--validation)
   - [Module Pack Registry](#module-pack-registry)
   - [Compatibility Solver](#compatibility-solver)
   - [Compiler](#compiler)
   - [Certification Pipeline](#certification-pipeline)
   - [Certification Runtime](#certification-runtime)
9. [Multi-Phase Code Generation](#multi-phase-code-generation)
   - [Frontend Phases (7 Phases)](#frontend-phases-7-phases)
   - [Backend Phases (7 Phases)](#backend-phases-7-phases)
   - [Testing Phases (4 Phases)](#testing-phases-4-phases)
   - [Validation Phases (4 Phases)](#validation-phases-4-phases)
10. [Plugin System](#plugin-system)
11. [GitHub Integration](#github-integration)
12. [Testing Infrastructure](#testing-infrastructure)
13. [Workflow & Orchestration Layer](#workflow--orchestration-layer)
14. [Type System & Result Types](#type-system--result-types)
15. [Configuration Reference](#configuration-reference)
16. [CLI Interface](#cli-interface)
17. [Artifact Directory Structure](#artifact-directory-structure)
18. [Technology Support](#technology-support)
19. [Installation & Setup](#installation--setup)
20. [Usage Examples](#usage-examples)
21. [Project Structure](#project-structure)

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
- 📦 AppSpec Compiler — certified module packs for enterprise applications
- 🔌 Plugin System — extensible architecture with MCP integration
- 🐙 GitHub Integration — native GitHub Actions and MummyAction support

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
│          Rich terminal output · Command history · Validation        │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                  WORKFLOW ORCHESTRATOR V3                            │
│  ┌─────────────┐   ┌──────────────────┐   ┌──────────────────────┐  │
│  │ State       │   │  Checkpoint /    │   │  Parallel Executor   │  │
│  │ Machine     │◄──│  Recovery System │   │  (Frontend+Backend)  │  │
│  └─────────────┘   └──────────────────┘   └──────────────────────┘  │
│  ┌─────────────────────────────────────────────────────────────────┐  │
│  │ Phase Executor · Phase Dossier · Iteration Control             │  │
│  └─────────────────────────────────────────────────────────────────┘  │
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
│  [Requirement Analyst] → [Competitive Researcher] → [Planner]     │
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
│                       APPSPEC SYSTEM                                 │
│  ┌──────────────┐  ┌────────────────┐  ┌────────────────────────┐  │
│  │ Schema       │  │ Module Pack    │  │ Certification          │  │
│  │ Validation   │  │ Registry       │  │ Pipeline               │  │
│  └──────────────┘  └────────────────┘  └────────────────────────┘  │
└───────────────────────────┬─────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       PLUGIN SYSTEM                                  │
│  ┌──────────────┐  ┌────────────────┐  ┌────────────────────────┐  │
│  │ Plugin       │  │ MCP            │  │ Domain                 │  │
│  │ Manager      │  │ Integration    │  │ Plugins                │  │
│  └──────────────┘  └────────────────┘  └────────────────────────┘  │
└───────────────────────────┬─────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       GITHUB INTEGRATION                             │
│  ┌──────────────┐  ┌────────────────┐  ┌────────────────────────┐  │
│  │ GitHub       │  │ MummyAction   │  │ Actions                │  │
│  │ Integration  │  │                │  │ Templates              │  │
│  └──────────────┘  └────────────────┘  └────────────────────────┘  │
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
| **Orchestration V3** | `workflow/orchestrator.py` | Production orchestrator with parallel execution, phase dossier |
| **State Machine** | `workflow/state_machine.py` | Phase transitions, validation, rollback, phase iteration |
| **Frontend Phases** | `workflow/frontend_phases.py` | 7-phase frontend generation executor |
| **Backend Phases** | `workflow/backend_phases.py` | 7-phase backend generation executor |
| **AI Interface V2** | `core/ai_interface_v2.py` | Production AI interface with streaming |
| **Provider Intelligence** | `core/provider_intelligence.py` | Multi-provider health, load balancing, fallbacks |
| **Skills Manager** | `core/skills_manager_v2.py` | Dynamic skill loading (700+ skills) |
| **Artifact Manager** | `core/artifact_manager_v2.py` | Artifact CRUD, phase locking |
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
| **Codebase Fixer** | `core/codebase_fixer.py` | Comprehensive codebase repair and fix automation |
| **Project Validator** | `core/project_validator.py` | Full project validation with domain contracts |
| **Domain Contracts** | `core/domain_contracts.py` | Domain-specific code generation contracts |
| **Enterprise Feature Matrix** | `core/enterprise_feature_matrix.py` | Enterprise feature definitions and compatibility |
| **Template Manager** | `core/template_manager.py` | Project starter template management |
| **Tool Handler** | `core/tool_handler.py` | Dynamic tool execution for agents |
| **Skill Learning** | `core/skill_learning.py` | Skill learning workflow implementation |
| **Resonance Engine** | `resonance/` | 6-phase emotionally-driven design intelligence |
| **AppSpec System** | `core/appspec/` | Certified module pack compiler system |
| **Plugin System** | `plugins/` | Extensible plugin architecture with MCP |
| **GitHub Integration** | `github/` | GitHub Actions and MummyAction support |
| **Testing Infrastructure** | `browser_tester.py`, `enhanced_browser_tester.py`, `intelligent_browser_tester.py` | Browser-based testing agents |
| **Vision Testing** | `vision_test_agent.py` | Visual UI/UX testing agent |
| **Exploratory Testing** | `exploratory_test_agent.py` | AI-powered exploratory testing |
| **Config Validator** | `config_validator.py` | YAML config schema validation |
| **Type System** | `core/types.py` | Shared enums, Result, WorkflowState, AgentName |
| **Logging** | `core/logging.py` | Structured logging with categories |
| **Cache** | `core/cache.py` | In-memory/disk caching for AI responses |
| **Agents (prompts)** | `agents/*.txt` | 40+ specialized agent prompt files |

---

## The Agent Pipeline

MUMMY operates through a sequential pipeline of 14 specialized agents. Each agent is a stateless prompt template backed by a dedicated AI model. Agents communicate exclusively through the **Artifact Manager** — one writes an artifact, the next reads it as input. This isolation prevents hallucination bleed and enables precise rollback.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    THE AGENT PIPELINE - 14 AGENTS                           │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                     PLANNING PHASE (Agents 1-5)                             │
└─────────────────────────────────────────────────────────────────────────────┘

    ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐
    │   [1]    │    │   [2]    │    │   [3]    │    │   [4]    │    │   [5]    │
    │ REQ      │───►│ COMPET.  │───►│ PLANNER  │───►│  ARCH.   │───►│  DESIGN  │
    │ ANALYST  │    │ RESEARCH │    │          │    │  AGENT   │    │ RESEARCH │
    └──────────┘    └──────────┘    └──────────┘    └──────────┘    └──────────┘
         │               │               │               │               │
         ▼               ▼               ▼               ▼               ▼
    REQUIREMENTS    COMPETITIVE    PROJECT_PLAN   ARCHITECTURE   DESIGN_
    .md             ANALYSIS.md    (frozen)       .md (frozen)   RESEARCH.md

┌─────────────────────────────────────────────────────────────────────────────┐
│                     CODING PHASE (Agents 6-7) - Parallel                   │
└─────────────────────────────────────────────────────────────────────────────┘

         ┌────────────────────────────────────────────────────────────────┐
         │                    [6] FRONTEND CODING                        │
         │                    7 Sub-Phases (Parallel with Backend)      │
         └────────────────────────────────────────────────────────────────┘
                                    │
         ┌──────────────────────────┼──────────────────────────┐
         ▼                          ▼                          ▼
    ┌─────────┐               ┌─────────┐               ┌─────────┐
    │ Phase 1 │               │ Phase 2 │               │ Phase 3 │
    │ Project │──────────────►│ Arch &  │──────────────►│   UI    │
    │ Setup   │               │ Routing │               │Components│
    └─────────┘               └─────────┘               └─────────┘
         │                                                  │
         ▼                                                  ▼
    ┌─────────┐                                       ┌─────────┐
    │ Phase 4 │                                       │ Phase 5 │
    │ Layout  │──────────────────────────────────────►│  Pages  │
    └─────────┘                                       └─────────┘
         │                                                  │
         ▼                                                  ▼
    ┌─────────┐                                       ┌─────────┐
    │ Phase 6 │                                       │ Phase 7 │
    │  Auth   │──────────────────────────────────────►│ Styling │
    │  Pages  │                                       │ & Integr│
    └─────────┘                                       └─────────┘

    ┌────────────────────────────────────────────────────────────────┐
    │                    [7] BACKEND CODING                          │
    │                    7 Sub-Phases (Parallel with Frontend)       │
    └────────────────────────────────────────────────────────────────┘
                                    │
         ┌──────────────────────────┼──────────────────────────┐
         ▼                          ▼                          ▼
    ┌─────────┐               ┌─────────┐               ┌─────────┐
    │ Phase 1 │               │ Phase 2 │               │ Phase 3 │
    │ Project │──────────────►│ Models  │──────────────►│ Routes  │
    │ Setup   │               │         │               │         │
    └─────────┘               └─────────┘               └─────────┘
         │                                                  │
         ▼                                                  ▼
    ┌─────────┐                                       ┌─────────┐
    │ Phase 4 │                                       │ Phase 5 │
    │Ctrlrlrs │──────────────────────────────────────►│Services │
    └─────────┘                                       └─────────┘
         │                                                  │
         ▼                                                  ▼
    ┌─────────┐                                       ┌─────────┐
    │ Phase 6 │                                       │ Phase 7 │
    │Midwlre │───────────────────────────────────────►│Integr.  │
    └─────────┘                                       └─────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                     VALIDATION PHASE (Agents 8-14)                          │
└─────────────────────────────────────────────────────────────────────────────┘

    ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐
    │   [8]    │    │   [9]    │    │  [10]    │    │  [11]    │    │  [12]    │
    │   CODE   │───►│ TESTING  │───►│   BUG    │───►│   FIX    │───►│  FIXER   │
    │VALIDATOR │    │  AGENT   │    │ ANALYSIS │    │ PLANNER  │    │  AGENT   │
    └──────────┘    └──────────┘    └──────────┘    └──────────┘    └──────────┘
         │               │               │               │               │
         ▼               ▼               ▼               ▼               ▼
    VALIDATION    TEST_REPORT   BUG_ANALYSIS   FIX_PLAN    FIXED_CODE
    _REPORT.md    (errors)      .md            .md

         │                                                                 │
         │            ┌─────────────────────────────────────────────┐    │
         │            │         SELF-HEALING LOOP (up to 5x)        │    │
         │            │                                                │    │
         └───────────►│  [10]→[11]→[12]→[9]→[10]→...               │◄───┘
                      └─────────────────────────────────────────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │   [13] VERIFIER      │
                         │   [14] README GEN    │
                         └──────────────────────┘
                                    │
                                    ▼
                         ┌──────────────────────┐
                         │    COMPLETE          │
                         │    PROJECT           │
                         └──────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                     4-STEP SKILL LEARNING WORKFLOW                         │
│                     (Every Agent follows this pattern)                    │
└─────────────────────────────────────────────────────────────────────────────┘

         ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐
         │  READ   │───►│  PICK   │───►│  LEARN  │───►│ PERFORM │
         │  TASK   │    │  SKILLS │    │  SKILLS │    │  TASK   │
         └─────────┘    └─────────┘    └─────────┘    └─────────┘
              │             │             │             │
              ▼             ▼             ▼             ▼
         Read from    Query Skill    Study Skill   Generate
         Artifact     Manager for    Docs & Best   Output
         Manager      Relevant       Practices      using
                      Skills (700+)                 Learned Skills
```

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

**What it produces:**
- Categorized bug list (syntax, runtime, type, build, test)
- Root cause analysis for each bug
- Fix complexity assessment (simple/medium/complex)
- Prioritized fix order
- Confidence score for each diagnosis

---

### 11. Fix Planner Agent

| Property | Value |
|---|---|
| **Prompt file** | `agents/fix_planner_prompt.txt` |
| **Model** | Configured in `config.yaml` |
| **Input** | `debugging/BUG_ANALYSIS.md` |
| **Output** | `debugging/FIX_PLAN.md` |
| **Purpose** | Creates an actionable fix plan mapping each bug to the correct fixer agent |

The Fix Planner synthesizes the bug analysis into an actionable plan.

**Fix plan includes:**
- Agent routing (which agent handles which bug)
- Fix order (dependencies between fixes)
- Rollback strategy for each fix
- Validation strategy post-fix

---

### 12. Fixer Agent

| Property | Value |
|---|---|
| **Prompt file** | `agents/fixer_prompt.txt` |
| **Model** | Configured in `config.yaml` |
| **Input** | `debugging/FIX_PLAN.md` + affected files |
| **Output** | Fixed source files |
| **Purpose** | Executes the fix plan, modifying only the files that need fixing |

The Fixer Agent is the **only agent allowed to modify code** during the bug fix loop. It receives the fix plan and executes it precisely.

**Fixer constraints:**
- Can ONLY modify files listed in the fix plan
- Must preserve unrelated code
- Must run syntax validation after each fix
- Cannot introduce new bugs

---

### 13. Verifier Agent

| Property | Value |
|---|---|
| **Prompt file** | `agents/verifier_prompt.txt` |
| **Model** | Configured in `config.yaml` |
| **Input** | Fixed codebase + original requirements |
| **Output** | `verification/VERIFICATION_REPORT.md` |
| **Purpose** | Confirms all bugs are resolved and requirements are met |

The Verifier Agent performs final validation:
- Re-runs the Testing Agent to confirm no new errors
- Validates requirements coverage
- Checks for regression (did fixes break working features?)
- Generates final quality score

---

### 14. README Generator Agent

| Property | Value |
|---|---|
| **Prompt file** | `agents/readme_generator_prompt.txt` |
| **Model** | Configured in `config.yaml` |
| **Input** | Complete generated project structure |
| **Output** | `README.md` for the generated project |
| **Purpose** | Generates professional documentation for the generated project |

The README Generator creates:
- Project overview
- Tech stack summary
- Setup instructions
- API documentation (if applicable)
- Folder structure explanation

---

## Workflow State Machine

The workflow state machine (`workflow/state_machine.py`) manages phase transitions with built-in validation gates, checkpointing, and rollback capabilities.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         WORKFLOW STATE MACHINE                               │
└─────────────────────────────────────────────────────────────────────────────┘

                           ┌──────────────┐
                           │     IDLE     │
                           └──────┬───────┘
                                  │
                                  ▼
                    ┌─────────────────────────┐
                    │    REQUIREMENT_ANALYSIS │
                    └───────────┬─────────────┘
                                │
                                ▼
                    ┌─────────────────────────┐
                    │ COMPETITIVE_RESEARCH    │
                    └───────────┬─────────────┘
                                │
                                ▼
                    ┌─────────────────────────┐
                    │       PLANNING          │
                    └───────────┬─────────────┘
                                │
                                ▼
                    ┌─────────────────────────┐
                    │      ARCHITECTURE       │──► [FREEZE ARCHITECTURE]
                    └───────────┬─────────────┘
                                │
                                ▼
                    ┌─────────────────────────┐
                    │    DESIGN_RESEARCH      │
                    └───────────┬─────────────┘
                                │
          ┌─────────────────────┼─────────────────────┐
          ▼                     ▼                     ▼
┌─────────────────┐  ┌─────────────────┐  ┌─────────────────────┐
│ FRONTEND_CODING │  │  BACKEND_CODING │  │   CODE_VALIDATION   │
│   (7 phases)    │  │   (7 phases)    │  │                     │
└────────┬────────┘  └────────┬────────┘  └──────────┬──────────┘
         │                    │                      │
         └────────────────────┼──────────────────────┘
                              │
                              ▼
                    ┌─────────────────────────┐
                    │       TESTING           │
                    └───────────┬─────────────┘
                                │
                                ▼
                    ┌─────────────────────────┐
                    │     BUG_ANALYSIS         │
                    └───────────┬─────────────┘
                                │
              ┌─────────────────┼─────────────────┐
              │                 │                 │
              ▼                 ▼                 ▼
      ┌───────────────┐  ┌───────────────┐  ┌───────────────┐
      │  FIX_PLANNING │  │  FIXING (loop)│  │   VERIFICATION│
      └───────────────┘  └───────┬───────┘  └───────────────┘
                                 │
                    ┌────────────┴────────────┐
                    │   (up to 5 iterations)  │
                    └────────────┬────────────┘
                                 │
                                 ▼
                    ┌─────────────────────────┐
                    │       COMPLETE          │
                    └─────────────────────────┘

                    ┌─────────────────────────┐
                    │   ERROR RECOVERY        │
                    │                         │
                    │  FAILED ◄──────────────┤
                    │    │                   │
                    │    │ CANCELLED         │
                    └────┴───────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                         VALIDATION GATES                                    │
│  Each transition requires passing quality thresholds before proceeding      │
│  • Confidence Score > threshold                                            │
│  • All required files generated                                            │
│  • Architecture compliance verified                                         │
└─────────────────────────────────────────────────────────────────────────────┘
```

**State Transitions:**

```
IDLE → REQUIREMENT_ANALYSIS → COMPETITIVE_RESEARCH → PLANNING → ARCHITECTURE
    → SEARCH_ARCHITECTURE → DESIGN_RESEARCH → FRONTEND_CODING / BACKEND_CODING
    → CODE_VALIDATION → TESTING → BUG_ANALYSIS → FIX_PLANNING → FIXING
    → [loop back to TESTING up to 5 times] → VERIFICATION → COMPLETE
    
Error states:
    → FAILED (irrecoverable error)
    → CANCELLED (user-initiated)
```

**State Machine Features:**
- **Checkpointing** — Saves workflow state at each phase transition
- **Recovery** — Resumes from last successful phase after crash
- **Validation Gates** — Enforces quality thresholds before phase progression
- **Rollback** — Reverts to previous state if phase fails after retries
- **Phase Iteration** — Tracks iteration count for fix loops

---

## Core Infrastructure Modules

### Workflow Engine V3

**File:** [`workflow/orchestrator.py`](mummy/workflow/orchestrator.py)

The Workflow Engine V3 is the central orchestration component that manages the entire code generation pipeline. It coordinates between agents, handles phase execution, manages state transitions, and provides parallel execution capabilities.

**Key Features:**
- Phase-based execution with detailed phase dossiers
- Parallel frontend/backend execution
- Checkpoint and recovery system
- Real-time progress tracking
- Phase iteration management

---

### AI Interface Layer

**Files:** 
- [`core/ai_interface_v2.py`](mummy/core/ai_interface_v2.py) — Production AI interface
- [`ai_interface.py`](mummy/ai_interface.py) — Legacy interface (deprecated)

Provides unified access to multiple AI providers with streaming support, automatic retries, and fallback mechanisms.

---

### Provider Intelligence System

**File:** [`core/provider_intelligence.py`](mummy/core/provider_intelligence.py)

Manages multiple AI providers with:
- Health monitoring and status tracking
- Load balancing across providers
- Automatic fallback on provider failure
- Cost optimization

---

### Skills Manager

**Files:** 
- [`core/skills_manager_v2.py`](mummy/core/skills_manager_v2.py) — Production skills manager
- [`skills_manager.py`](mummy/skills_manager.py) — Legacy manager

Dynamic skill loading system with 700+ skills organized by category. Supports skill recommendations, relevance scoring, and caching.

---

### Artifact Manager

**Files:** 
- [`core/artifact_manager_v2.py`](mummy/core/artifact_manager_v2.py) — Production artifact manager
- [`artifact_manager.py`](mummy/artifact_manager.py) — Legacy manager

Manages all artifacts (files, documents) produced during the workflow with phase locking, version control, and checkpointing.

---

### Contextual Memory

**File:** [`core/contextual_memory.py`](mummy/core/contextual_memory.py)

Persistent memory system that learns from each build, storing patterns, preferences, and successful strategies.

---

### Knowledge Harvester

**File:** [`core/knowledge_harvester.py`](mummy/core/knowledge_harvester.py)

AI-powered system that extracts patterns from successful builds and feeds them back into the skills system.

---

### Error Detector

**File:** [`core/error_detector.py`](mummy/core/error_detector.py)

AI-powered failure analysis that diagnoses errors and stores solutions in memory for future reference.

---

### Architecture Enforcer

**File:** [`core/architecture_enforcer.py`](mummy/core/architecture_enforcer.py)

Hash-based architecture freeze system that prevents design drift during bug fixes. Creates SHA-256 hash lock files.

---

### Production Enforcer

**File:** [`core/production_enforcer.py`](mummy/core/production_enforcer.py)

Validates production-readiness:
- Secret scanning
- Required files check
- Security vulnerability detection
- Best practices enforcement

---

### Confidence Scorer

**File:** [`core/confidence_scorer.py`](mummy/core/confidence_scorer.py)

Multi-axis build quality scoring system (0-100) that evaluates:
- Code quality
- Test coverage
- Documentation completeness
- Architecture adherence

---

### Validation Gates

**File:** [`core/validation_gates.py`](mummy/core/validation_gates.py)

Quality threshold enforcement system that gates phase transitions based on configurable quality metrics.

---

### Streaming File Extractor

**File:** [`core/streaming_file_extractor.py`](mummy/core/streaming_file_extractor.py)

Real-time streaming file parsing and disk writes. Enables Cursor/Bolt-style live file display during generation.

---

### File Generation Tracker

**File:** [`core/file_generation_tracker.py`](mummy/core/file_generation_tracker.py)

Vibe-coding-style live file display that shows file creation progress in real-time.

---

### Determinism / Build Hasher

**File:** [`core/determinism.py`](mummy/core/determinism.py)

SHA-256 build spec hashing for reproducible builds. Ensures same input produces same output.

---

### Codebase Fixer

**File:** [`core/codebase_fixer.py`](mummy/core/codebase_fixer.py)

Comprehensive codebase repair system that handles:
- Syntax error fixes
- Import resolution
- Missing dependency detection
- Truncated file recovery
- Code completion for partial implementations

---

### Project Validator

**File:** [`core/project_validator.py`](mummy/core/project_validator.py)

Full project validation system with:
- Domain contract validation
- Architecture compliance checking
- Feature matrix verification
- Integration testing

---

### Domain Contracts

**File:** [`core/domain_contracts.py`](mummy/core/domain_contracts.py)

Domain-specific code generation contracts that define:
- Expected file structures
- Required interfaces
- API contracts
- Integration patterns

---

### Enterprise Feature Matrix

**File:** [`core/enterprise_feature_matrix.py`](mummy/core/enterprise_feature_matrix.py)

Comprehensive enterprise feature definitions with:
- Feature categories
- Compatibility matrices
- Dependency graphs
- Migration paths

---

### Template Manager

**File:** [`core/template_manager.py`](mummy/core/template_manager.py)

Project starter template management system with:
- Template discovery
- Profile-based selection
- Custom template support
- Version management

---

### Tool Handler

**File:** [`core/tool_handler.py`](mummy/core/tool_handler.py)

Dynamic tool execution system for agents with:
- Tool discovery and registration
- Parameter validation
- Execution sandboxing
- Result caching

---

### Skill Learning

**File:** [`core/skill_learning.py`](mummy/core/skill_learning.py)

Implementation of the 4-step skill learning workflow:
- Task reading
- Skill picking
- Skill learning
- Task performance

---

## The Resonance Engine

The Resonance Engine is a 6-phase emotionally-driven design intelligence system that replaces naive visual scraping with a **Resonance-Aware Design Intelligence Layer**.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    THE RESONANCE ENGINE - 6 PHASES                         │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  PHASE 1:   │     │  PHASE 2:   │     │  PHASE 3:   │     │  PHASE 4:   │
│ CONTEXTUAL │────►│  EMOTIONAL  │────►│   DESIGN    │────►│  RESONANCE  │
│INTELLIGENCE │     │    INTENT   │     │TRANSLATION  │     │   SCORING   │
│             │     │             │     │             │     │             │
│ • Industry  │     │ • Tone      │     │ • Aesthetic │     │ • Visual    │
│ • Audience  │     │ • Mood      │     │ • Typography│     │   Coherence │
│ • Intent    │     │ • Cultural  │     │ • Layout    │     │ • UX Fit    │
│ • Context   │     │   Context   │     │ • Patterns  │     │ • Confidence│
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
        │                   │                   │                   │
        ▼                   ▼                   ▼                   ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  OUTPUTS TO DESIGN RESEARCH AGENT                                          │
│  • industry, target_audience, interaction_type                              │
│  • emotional_tone, cultural_context, sentiment_score                       │
│  • semantic_keywords, design_patterns, confidence                          │
└─────────────────────────────────────────────────────────────────────────────┘

       │                                                           │
       ▼                                                           │
┌─────────────┐                                                    │
│  PHASE 5:   │◄───────────────────────────────────────────────────┘
│ TRACEABILITY│          PHASE 6: FEEDBACK LOOP
│             │
│ • Decision  │     ┌─────────────────────────────────────────────┐
│   Logging   │     │  Behavioral Analytics & Learning             │
│ • Chain of  │────►│                                             │
│   Design    │     │  • Collect: Build outcomes, user feedback   │
│   Reasoning │     │  • Analyze: Resonance scores vs results      │
│ • Audit     │     │  • Adapt: Refine design translation rules    │
│   Trail     │     │  • Store: Update contextual memory            │
└─────────────┘     └─────────────────────────────────────────────┘
```

```
PLANNING → ARCHITECTURE → EMOTIONAL_INTENT → DESIGN_TRANSLATION 
    → FRONTEND_CODING → RESONANCE_SCORING → [REDESIGN_LOOP] → VERIFICATION
```

### Phase 1: Contextual Intelligence Layer

**File:** [`resonance/contextual_intelligence.py`](mummy/resonance/contextual_intelligence.py)

Extracts structured semantic + contextual intelligence from design sources:
- Industry classification
- Target audience detection
- Functional pattern classification
- Emotional tone detection
- Cultural inference

**Output:**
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

---

### Phase 2: Emotional Intent Engine

**File:** [`resonance/emotional_intent.py`](mummy/resonance/emotional_intent.py)

Classifies emotional intent from project brief:
- Product category analysis
- User type classification
- Risk level assessment
- Desired emotional state mapping

**Output:**
```json
{
  "emotional_intent": "Trust",
  "confidence": 0.92,
  "rationale": "Financial product requiring user confidence",
  "risk_level": "financial",
  "user_type": "enterprise"
}
```

**Supported Emotional Intents:**
- Trust, Urgency, Focus, Creativity
- Exploration, Authority, Comfort, Precision

---

### Phase 3: Emotional-to-Design Translation System

**File:** [`resonance/design_translation.py`](mummy/resonance/design_translation.py)

Maps emotional intent to design tokens deterministically:
- Spacing scale
- Border radius
- Color contrast
- Animation speed
- Typography weight
- Semantic density

**Output:**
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

---

### Phase 4: Resonance Proxy Scoring System

**File:** [`resonance/resonance_scorer.py`](mummy/resonance/resonance_scorer.py)

Calculates resonance score using proxy formula:
```
R = (Clarity × Flow × Cultural Alignment × Intent Consistency) / (Friction + Ambiguity)
```

- Score range: 0-100
- Threshold: 75 (trigger redesign if < 75)

**Output:**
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
  "passes_threshold": true
}
```

---

### Phase 5: Deterministic Traceability Logger

**File:** [`resonance/traceability.py`](mummy/resonance/traceability.py)

Logs traceability chain from intent to UI:
- Emotional intent → design token → component → UI
- Architecture freeze before styling
- All tokens traceable to intent

---

### Phase 6: Feedback Loop

**File:** [`resonance/feedback_loop.py`](mummy/resonance/feedback_loop.py)

Collects behavioral metrics and refines emotional mapping:
- Session duration
- Task completion rate
- Drop-off points
- Conversion behavior

---

## AppSpec Compiler System

The AppSpec system provides certified module packs for enterprise applications with compatibility checking and automated compilation.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       APPSPEC COMPILER SYSTEM                               │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                           INPUTS                                            │
│  • User Requirements    • Existing Project    • Module Pack Requests        │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      PHASE 1: SCHEMA & VALIDATION                           │
│  ┌────────────────┐    ┌────────────────┐    ┌────────────────────────┐    │
│  │   AppSpec     │    │   Validate    │    │   Schema Definition    │    │
│  │   Builder     │───►│   Structure   │───►│   (JSON Schema)        │    │
│  └────────────────┘    └────────────────┘    └────────────────────────┘    │
│         │                    │                      │                       │
│         ▼                    ▼                      ▼                       │
│    Typed AppSpec        Validated            Error Report                   │
│    (Python Dict)        / Invalid                                         │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      PHASE 2: MODULE PACK REGISTRY                          │
│  ┌────────────────┐    ┌────────────────┐    ┌────────────────────────┐    │
│  │   Module      │    │   Resolve    │    │   Module Pack          │    │
│  │   Request     │───►│   Packs       │───►│   Dependencies         │    │
│  └────────────────┘    └────────────────┘    └────────────────────────┘    │
│         │                    │                      │                       │
│         ▼                    ▼                      ▼                       │
│    Feature Type         Resolved          Dependency Graph                 │
│    Categories           Module Packs                                    │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      PHASE 3: COMPATIBILITY SOLVER                         │
│  ┌────────────────┐    ┌────────────────┐    ┌────────────────────────┐    │
│  │   Version     │    │   Conflict    │    │   Migration           │    │
│  │   Conflicts   │───►│   Resolution  │───►│   Path Planner         │    │
│  └────────────────┘    └────────────────┘    └────────────────────────┘    │
│         │                    │                      │                       │
│         ▼                    ▼                      ▼                       │
│    Dependency         Solved               Migration                        │
│    Issues             Conflicts            Plan                             │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      PHASE 4: COMPILER                                     │
│  ┌────────────────┐    ┌────────────────┐    ┌────────────────────────┐    │
│  │   Generate    │    │   Inject       │    │   Apply                │    │
│  │   Code        │───►│   Module      │───►│   Configurations       │    │
│  └────────────────┘    └────────────────┘    └────────────────────────┘    │
│         │                    │                      │                       │
│         ▼                    ▼                      ▼                       │
│    Source Code         Module Code           Config Files                   │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      PHASE 5: CERTIFICATION PIPELINE                        │
│  ┌────────────────┐    ┌────────────────┐    ┌────────────────────────┐    │
│  │   Quality     │    │   Security    │    │   Compatibility        │    │
│  │   Checks      │───►│   Scan        │───►│   Tests                │    │
│  └────────────────┘    └────────────────┘    └────────────────────────┘    │
│         │                    │                      │                       │
│         ▼                    ▼                      ▼                       │
│    Quality Score         Security             Test Results                  │
│                          Report                                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      PHASE 6: CERTIFICATION RUNTIME                        │
│  ┌────────────────┐    ┌────────────────┐    ┌────────────────────────┐    │
│  │   Runtime     │    │   Deployable  │    │   Certified           │    │
│  │   Validation │───►│   Artifact    │───►│   Module Pack          │    │
│  └────────────────┘    └────────────────┘    └────────────────────────┘    │
│         │                    │                      │                       │
│         ▼                    ▼                      ▼                       │
│    Runtime OK           Build Artifact        CERTIFIED ✓                  │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                      CERTIFIED MODULE PACKS                                │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐     │
│  │  Auth       │ │  Database    │ │   UI        │ │   API        │     │
│  │  Modules    │ │  Connectors  │ │  Components │ │  Integrations│     │
│  └──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘     │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Schema & Validation

**File:** [`core/appspec/schema.py`](mummy/core/appspec/schema.py)

```python
from mummy.core.appspec import build_app_spec, validate_app_spec

# Build AppSpec from requirements
app_spec = build_app_spec(requirements)

# Validate AppSpec structure
is_valid = validate_app_spec(app_spec)
```

---

### Module Pack Registry

**File:** [`core/appspec/module_pack_registry.py`](mummy/core/appspec/module_pack_registry.py)

Resolves module packs for enterprise features:
- Authentication modules
- Database connectors
- UI component libraries
- API integrations

---

### Compatibility Solver

**File:** [`core/appspec/compatibility_solver.py`](mummy/core/appspec/compatibility_solver.py)

Solves module pack compatibility issues:
- Version conflict resolution
- Dependency graph optimization
- Migration path planning

---

### Compiler

**File:** [`core/appspec/compiler.py`](mummy/core/appspec/compiler.py)

Compiles AppSpec into deployable application:
- Code generation from specs
- Configuration injection
- Integration assembly

---

### Certification Pipeline

**File:** [`core/appspec/certification_pipeline.py`](mummy/core/appspec/certification_pipeline.py)

Certifies module packs for production use:
- Security validation
- Performance benchmarking
- Compatibility testing

---

### Certification Runtime

**File:** [`core/appspec/certification_runtime.py`](mummy/core/appspec/certification_runtime.py)

Runtime certification execution:
- Dynamic validation
- Live compatibility checks
- Runtime security scanning

---

## Plugin System

**Directory:** [`mummy/plugins/`](mummy/plugins/)

Extensible plugin architecture with MCP integration.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         PLUGIN SYSTEM ARCHITECTURE                         │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                        MUMMY CORE                                          │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                     PLUGIN MANAGER                                  │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │   │
│  │  │  Plugin    │  │   Plugin    │  │  Version    │              │   │
│  │  │  Discovery │  │   Install   │  │  Management │              │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘              │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │   │
│  │  │  Plugin    │  │  Dependency │  │   Plugin    │              │   │
│  │  │  UnInstall │  │  Resolution │  │   Enable/   │              │   │
│  │  │            │  │             │  │   Disable   │              │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘              │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└───────────────────────────────┬─────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      PLUGIN REGISTRY                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  plugins/manifest.json                                              │   │
│  │  ┌────────────────────────────────────────────────────────────────┐ │   │
│  │  │  "mummy-plugin-example": {                                     │ │   │
│  │  │    "version": "1.0.0",                                        │ │   │
│  │  │    "enabled": true,                                           │ │   │
│  │  │    "dependencies": ["other-plugin"],                          │ │   │
│  │  │    "hooks": ["before_code_gen", "after_test"]              │ │   │
│  │  │  }                                                             │ │   │
│  │  └────────────────────────────────────────────────────────────────┘ │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└───────────────────────────────┬─────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      PLUGIN TYPES                                           │
│                                                                          │
│  ┌───────────────────┐    ┌───────────────────┐    ┌───────────────────┐ │
│  │   CORE PLUGINS   │    │   DOMAIN PLUGINS  │    │   MCP PLUGINS     │ │
│  │                   │    │                   │    │                   │ │
│  │ • Skills Manager │    │ • web_app         │    │ • mcp_integration │ │
│  │ • Artifact Mgr   │    │ • mobile_app      │    │ • External AI     │ │
│  │ • Config Manager │    │ • api_service     │    │ • Tool Sharing    │ │
│  │                   │    │ • dashboard      │    │ • Cross-platform  │ │
│  └───────────────────┘    └───────────────────┘    └───────────────────┘ │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      PLUGIN LIFECYCLE                                      │
│                                                                          │
│     ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐       │
│     │DISCOVER │────►│ INSTALL │────►│ ENABLE  │────►│  EXECUTE │       │
│     └─────────┘     └─────────┘     └─────────┘     └─────────┘       │
│                                                              │           │
│                                                              ▼           │
│     ┌─────────┐     ┌─────────┐                           ┌─────────┐ │
│     │DISABLE  │◄────│ UNINSTALL│◄──────────────────────────┤  HOOKS  │ │
│     └─────────┘     └─────────┘                           └─────────┘ │
│                                                                          │
│     Hook Points:                                                         │
│     • before_requirement_analysis    • after_code_generation           │
│     • before_planning                 • after_testing                   │
│     • before_architecture             • on_error                        │
│     • before_coding                   • on_complete                     │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Plugin Manager

**File:** [`plugins/plugin_manager.py`](mummy/plugins/plugin_manager.py)

Manages plugin lifecycle:
- Plugin discovery
- Installation/uninstallation
- Version management
- Dependency resolution

---

### MCP Integration

**File:** [`plugins/mcp_integration.py`](mummy/plugins/mcp_integration.py)

Model Context Protocol integration for:
- External AI service connections
- Tool sharing between agents
- Cross-platform communication

---

### Domain Plugins

**Directory:** [`plugins/domains/`](mummy/plugins/domains/)

Domain-specific plugins:
- [`plugins/domains/web_app.py`](mummy/plugins/domains/web_app.py) — Web application domain

---

## GitHub Integration

**Directory:** [`mummy/github/`](mummy/github/)

Native GitHub integration with Actions and MummyAction support.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      GITHUB INTEGRATION                                     │
└─────────────────────────────────────────────────────────────────────────────┘

                         ┌─────────────────────────┐
                         │      GITHUB REPO        │
                         │                         │
                         │  ┌───────────────────┐  │
                         │  │   .github/        │  │
                         │  │   workflows/      │  │
                         │  │   mummy-action/   │  │
                         │  └───────────────────┘  │
                         └───────────┬─────────────┘
                                     │
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         GITHUB ACTIONS                                      │
│                                                                          │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    mummy-action.yml                                │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │   │
│  │  │   Build     │  │   Test      │  │   Deploy    │              │   │
│  │  │   Project   │  │   Suite     │  │   Artifact  │              │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘              │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      MUMMYACTION WORKFLOW                                   │
│                                                                          │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  on: [push, pull_request]                                          │   │
│  │                                                                       │   │
│  │  jobs:                                                              │   │
│  │    mummy-build:                                                     │   │
│  │      runs-on: ubuntu-latest                                         │   │
│  │      steps:                                                         │   │
│  │        - uses: actions/checkout@v3                                  │   │
│  │        - name: Run MUMMY                                            │   │
│  │          uses: mummy/github/mummy-action@v1                        │   │
│  │          with:                                                      │   │
│  │            prompt: "${{ github.event.inputs.prompt }}"            │   │
│  │        - name: Upload Artifact                                      │   │
│  │          uses: actions/upload-artifact@v3                           │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         INTEGRATION POINTS                                  │
│                                                                          │
│  ┌───────────────────┐    ┌───────────────────┐    ┌───────────────────┐ │
│  │   Repository     │    │   Issue Tracking │    │   Pull Requests  │ │
│  │   Management     │    │                   │    │   Automation     │ │
│  │                   │    │ • Create Issues  │    │                   │ │
│  │ • Clone           │    │ • Track Bugs     │    │ • Auto Review    │ │
│  │ • Push Changes    │    │ • Feature Req    │    │ • Auto Merge     │ │
│  │ • Branch Mgmt     │    │                   │    │ • Status Checks │ │
│  └───────────────────┘    └───────────────────┘    └───────────────────┘ │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────────┘
```

### GitHub Integration

**File:** [`github/__init__.py`](mummy/github/__init__.py)

Core GitHub integration features:
- Repository management
- Issue tracking
- Pull request automation

---

### MummyAction

**Directory:** [`github/mummy_action/`](mummy/github/mummy_action/)

GitHub Action for MUMMY:
- Trigger builds from GitHub
- CI/CD integration
- Status reporting

---

### Actions Templates

**Directory:** [`github/actions/templates/`](mummy/github/actions/templates/)

Pre-built GitHub Actions templates for:
- Automated testing
- Deployment pipelines
- Code quality checks

---

## Testing Infrastructure

MUMMY includes comprehensive testing infrastructure for generated projects.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      TESTING INFRASTRUCTURE                                 │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                         TEST INPUT                                          │
│  • Generated Project    • Test Requirements    • Environment Config        │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                     PHASE 1: STATIC ANALYSIS                               │
│                                                                          │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │   browser_tester.py                                                 │   │
│  │                                                                      │   │
│  │   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                │   │
│  │   │   Open     │  │   Screenshot│ │   Element  │                │   │
│  │   │   Browser  │──►│   Capture   │──►│   Detection │                │   │
│  │   └─────────────┘  └─────────────┘  └─────────────┘                │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                     PHASE 2: ENHANCED TESTING                              │
│                                                                          │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │   enhanced_browser_tester.py                                       │   │
│  │                                                                      │   │
│  │   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                │   │
│  │   │  Visual    │  │  Performance│  │Accessibility│                │   │
│  │   │ Regression │  │  Profiling  │  │ Validation │                │   │
│  │   │  Testing   │  │             │  │            │                │   │
│  │   └─────────────┘  └─────────────┘  └─────────────┘                │   │
│  │        │                  │                 │                       │
│  │        ▼                  ▼                 ▼                       │
│  │   Visual Diff        Performance        A11y                         │
│  │   Report            Metrics            Report                       │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                     PHASE 3: INTELLIGENT TESTING                           │
│                                                                          │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │   intelligent_browser_tester.py                                     │   │
│  │                                                                      │   │
│  │   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                │   │
│  │   │  AI Element│  │  Auto Test │  │   Smart    │                │   │
│  │   │  Detection │  │  Generation │  │  Assertions│                │   │
│  │   └─────────────┘  └─────────────┘  └─────────────┘                │   │
│  │        │                  │                 │                       │
│  │        ▼                  ▼                 ▼                       │
│  │   Element Map         Test Cases         Assertions                  │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                     PHASE 4: VISION TESTING                                │
│                                                                          │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │   vision_test_agent.py                                              │   │
│  │                                                                      │   │
│  │   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                │   │
│  │   │   Layout   │  │  Design     │  │   Visual   │                │   │
│  │   │ Validation │  │  System     │  │  Consistency│                │   │
│  │   │            │  │  Compliance │  │   Checking │                │   │
│  │   └─────────────┘  └─────────────┘  └─────────────┘                │   │
│  │        │                  │                 │                       │
│  │        ▼                  ▼                 ▼                       │
│  │   Layout Score      Design Match      Visual Report                 │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                     PHASE 5: EXPLORATORY TESTING                          │
│                                                                          │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │   exploratory_test_agent.py                                         │   │
│  │                                                                      │   │
│  │   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                │   │
│  │   │  Automated │  │    Bug     │  │   Edge     │                │   │
│  │   │  Exploration│  │  Discovery │  │   Case     │                │   │
│  │   │            │  │            │  │  Identification│              │   │
│  │   └─────────────┘  └─────────────┘  └─────────────┘                │   │
│  │        │                  │                 │                       │
│  │        ▼                  ▼                 ▼                       │
│  │   Exploration       Bug Report        Edge Cases                     │
│  │   Paths                                                          │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         TEST OUTPUT                                         │
│  • Test Reports    • Bug Reports    • Performance Metrics    • Visual Diffs │
└─────────────────────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                         TEST AGENT WORKFLOW                                 │
│                                                                          │
│     ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐           │
│     │INSTALL │────►│ BUILD   │────►│  RUN   │────►│ANALYZE  │           │
│     │ Deps   │     │ Project │     │ Tests  │     │ Results │           │
│     └─────────┘     └─────────┘     └─────────┘     └─────────┘           │
│                                                              │            │
│                                                              ▼            │
│     ┌─────────┐     ┌─────────┐                           ┌─────────┐     │
│     │GENERATE │◄────│ CAPTURE │◄──────────────────────────┤  REPORT │     │
│     │ Test   │     │ Errors  │                           │         │     │
│     └─────────┘     └─────────┘                           └─────────┘     │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Browser Tester

**File:** [`browser_tester.py`](mummy/browser_tester.py)

Basic browser automation for testing generated applications.

---

### Enhanced Browser Tester

**File:** [`enhanced_browser_tester.py`](mummy/enhanced_browser_tester.py)

Advanced browser testing with:
- Visual regression testing
- Performance profiling
- Accessibility validation

---

### Intelligent Browser Tester

**File:** [`intelligent_browser_tester.py`](mummy/intelligent_browser_tester.py)

AI-powered browser testing:
- Intelligent element detection
- Automated test case generation
- Smart assertion writing

---

### Vision Test Agent

**File:** [`vision_test_agent.py`](mummy/vision_test_agent.py)

Visual UI/UX testing agent:
- Layout validation
- Design system compliance
- Visual consistency checking

---

### Exploratory Test Agent

**File:** [`exploratory_test_agent.py`](mummy/exploratory_test_agent.py)

AI-powered exploratory testing:
- Automated exploration
- Bug discovery
- Edge case identification

---

### Interactive Tester

**File:** [`agents/interactive_tester_prompt.txt`](mummy/agents/interactive_tester_prompt.txt)

Interactive testing prompt for user-guided testing sessions.

---

## Multi-Phase Code Generation

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                   MULTI-PHASE CODE GENERATION                               │
└─────────────────────────────────────────────────────────────────────────────┘

                    ┌─────────────────────────────────────────────────┐
                    │         FRONTEND 7-PHASE GENERATION            │
                    └─────────────────────────────────────────────────┘

    ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐
    │ PHASE 1 │────►│ PHASE 2 │────►│ PHASE 3 │────►│ PHASE 4 │
    │ Project │     │   Arch  │     │    UI   │     │ Layout  │
    │  Setup  │     │         │     │Components│     │         │
    └─────────┘     └─────────┘     └─────────┘     └─────────┘
         │               │               │               │
         ▼               ▼               ▼               ▼
    ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐
    │package   │     │App.tsx │     │ Button  │     │ Header  │
    │tsconfig  │     │main.tsx│     │ Card    │     │ Sidebar │
    │vite.cfg │     │router   │     │ Input   │     │ Footer  │
    │.env     │     │types    │     │ Modal   │     │ Layout  │
    └─────────┘     └─────────┘     └─────────┘     └─────────┘

         │               │               │               │
         │               │               │               │
         ▼               ▼               ▼               ▼
    ┌─────────────────────────────────────────────────────────────────┐
    │                    PHASE 5: CORE PAGES                          │
    │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐         │
    │  │  Home   │  │Dashboard│  │Settings │  │NotFound │         │
    │  └─────────┘  └─────────┘  └─────────┘  └─────────┘         │
    └─────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
    ┌─────────────────────────────────────────────────────────────────┐
    │                    PHASE 6: AUTH PAGES                          │
    │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐         │
    │  │  Login  │  │Register │  │ Profile │  │ForgotPW │         │
    │  └─────────┘  └─────────┘  └─────────┘  └─────────┘         │
    └─────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
    ┌─────────────────────────────────────────────────────────────────┐
    │                 PHASE 7: STYLING & INTEGRATION                 │
    │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐         │
    │  │GlobalCSS│  │Animations│ │ Themes  │  │API Hooks│         │
    │  └─────────┘  └─────────┘  └─────────┘  └─────────┘         │
    └─────────────────────────────────────────────────────────────────┘


    ════════════════════════════════════════════════════════════════════

                    ┌─────────────────────────────────────────────────┐
                    │          BACKEND 7-PHASE GENERATION             │
                    └─────────────────────────────────────────────────┘

    ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐
    │ PHASE 1 │────►│ PHASE 2 │────►│ PHASE 3 │────►│ PHASE 4 │
    │ Project │     │ Models  │     │ Routes  │     │ Ctrlrs  │
    │  Setup  │     │         │     │         │     │         │
    └─────────┘     └─────────┘     └─────────┘     └─────────┘
         │               │               │               │
         ▼               ▼               ▼               ▼
    ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐
    │package   │     │Entity   │     │ GET     │     │ Handler │
    │nest-cli  │     │Schema   │     │ POST    │     │ DTO     │
    │tsconfig  │     │Prisma   │     │ PUT     │     │ Response│
    │.env      │     │TypeORM  │     │ DELETE  │     │         │
    └─────────┘     └─────────┘     └─────────┘     └─────────┘

         │               │               │               │
         │               │               │               │
         ▼               ▼               ▼               ▼
    ┌─────────────────────────────────────────────────────────────────┐
    │                    PHASE 5: SERVICES                           │
    │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐         │
    │  │  User   │  │  Auth   │  │  Order  │  │Payment  │         │
    │  │ Service │  │ Service │  │ Service │  │ Service │         │
    │  └─────────┘  └─────────┘  └─────────┘  └─────────┘         │
    └─────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
    ┌─────────────────────────────────────────────────────────────────┐
    │                    PHASE 6: MIDDLEWARE                         │
    │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐         │
    │  │  Auth  │  │  CORS   │  │ Logging │  │Validation│         │
    │  │Middleware│ │        │  │         │  │         │         │
    │  └─────────┘  └─────────┘  └─────────┘  └─────────┘         │
    └─────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
    ┌─────────────────────────────────────────────────────────────────┐
    │                 PHASE 7: INTEGRATION                           │
    │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐         │
    │  │API      │  │Type-safe│  │API      │  │Frontend │         │
    │  │Client   │  │Contracts│  │Docs     │  │Service  │         │
    │  └─────────┘  └─────────┘  └─────────┘  └─────────┘         │
    └─────────────────────────────────────────────────────────────────┘


    ════════════════════════════════════════════════════════════════════

                    ┌─────────────────────────────────────────────────┐
                    │           TESTING 4-PHASE GENERATION          │
                    └─────────────────────────────────────────────────┘

    ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐
    │ PHASE 1 │────►│ PHASE 2 │────►│ PHASE 3 │────►│ PHASE 4 │
    │  Unit   │     │Integration│   │   E2E   │     │Performance│
    │  Tests  │     │  Tests   │     │  Tests  │     │  Tests   │
    └─────────┘     └─────────┘     └─────────┘     └─────────┘
         │               │               │               │
         ▼               ▼               ▼               ▼
    ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐
    │.test.ts │     │API Tests│     │Playwright│    │  Load   │
    │.spec.ts │     │Service  │     │Flow Tests│    │  Test   │
    │Vitest   │     │Tests    │     │Cypress   │    │  k6     │
    └─────────┘     └─────────┘     └─────────┘     └─────────┘


    ════════════════════════════════════════════════════════════════════

                    ┌─────────────────────────────────────────────────┐
                    │         VALIDATION 4-PHASE CHECKS             │
                    └─────────────────────────────────────────────────┘

    ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐
    │ PHASE 1 │────►│ PHASE 2 │────►│ PHASE 3 │────►│ PHASE 4 │
    │ Syntax  │     │ Import  │     │  Type   │     │  Arch   │
    │         │     │         │     │         │     │         │
    └─────────┘     └─────────┘     └─────────┘     └─────────┘
         │               │               │               │
         ▼               ▼               ▼               ▼
    ┌─────────┐     ┌─────────┐     ┌─────────┐     ┌─────────┐
    │Bracket  │     │Module   │     │TS Check │     │Pattern  │
    │Matching │     │Resolve  │     │         │     │Compliance│
    │JSX Valid│     │Circular │     │Type Defs│     │Design   │
    └─────────┘     └─────────┘     └─────────┘     └─────────┘

┌─────────────────────────────────────────────────────────────────────────────┐
│                         PARALLEL EXECUTION                                 │
│                                                                          │
│   Frontend Phases 1-7    ║    Backend Phases 1-7                        │
│   ┌───────────────────║╳────────────────────────────────────────────┐    │
│   │  Project Setup    ║║   │  Project Setup     │                  │    │
│   │  Architecture    ║║   │  Models           │                  │    │
│   │  UI Components   ║║   │  Routes           │                  │    │
│   │  Layout          ║║   │  Controllers      │                  │    │
│   │  Core Pages      ║║   │  Services         │                  │    │
│   │  Auth Pages      ║║   │  Middleware       │                  │    │
│   │  Styling         ║║   │  Integration      │                  │    │
│   └───────────────────║╳────────────────────────────────────────────┘    │
│                         ║║                                               │
│                         ║║    Both run simultaneously                    │
│                         ║║    using separate API keys                    │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Frontend Phases (7 Phases)

| Phase | Files Generated |
|---|---|
| 1. Project Setup | `package.json`, `tsconfig.json`, `vite.config.ts`, `.env` |
| 2. Architecture | Folder structure, `App.tsx`, `main.tsx`, routing |
| 3. UI Components | Button, Card, Input, Modal, Alert, Loader |
| 4. Layout | Header, Sidebar, Footer, Layout wrapper |
| 5. Core Pages | Home, Dashboard, Settings, NotFound |
| 6. Auth Pages | Login, Register, Profile, ForgotPassword |
| 7. Styling | Global CSS, animations, themes, API hooks |

### Backend Phases (7 Phases)

| Phase | Files Generated |
|---|---|
| 1. Project Setup | `package.json`, build config, environment files |
| 2. Models | TypeORM/Prisma entities, Pydantic schemas |
| 3. Routes | Express/NestJS/FastAPI route definitions |
| 4. Controllers | Request handlers, DTO validation |
| 5. Services | Business logic layer |
| 6. Middleware | Auth middleware, CORS, logging |
| 7. Integration | API client code, type-safe contracts |

### Testing Phases (4 Phases)

| Phase | Description |
|---|---|
| 1. Unit Tests | Component and function-level tests |
| 2. Integration Tests | API and service integration tests |
| 3. E2E Tests | End-to-end user flow tests |
| 4. Performance Tests | Load and stress testing |

### Validation Phases (4 Phases)

| Phase | Description |
|---|---|
| 1. Syntax Validation | Code syntax checking |
| 2. Import Validation | Module resolution verification |
| 3. Type Validation | TypeScript type checking |
| 4. Architecture Validation | Design pattern compliance |

---

## Workflow & Orchestration Layer

### Orchestrator V3

**File:** [`workflow/orchestrator.py`](mummy/workflow/orchestrator.py)

The main orchestration engine that coordinates the entire workflow:
- Phase execution management
- Parallel task coordination
- Checkpoint and recovery
- Real-time progress tracking

### State Machine

**File:** [`workflow/state_machine.py`](mummy/workflow/state_machine.py)

Manages workflow states:
- Phase transitions
- Validation gates
- Rollback mechanisms
- Error handling

### Phase Executor

**File:** [`workflow/phase_execution_brief.py`](mummy/workflow/phase_execution_brief.py)

Executes individual phases with:
- Input preparation
- Agent invocation
- Output validation
- Error handling

### Phase Dossier

**File:** [`workflow/phase_dossier.py`](mummy/workflow/phase_dossier.py)

Maintains phase execution metadata:
- Execution history
- Artifact references
- Quality metrics
- Iteration tracking

### Phase Iteration

**File:** [`workflow/phase_iteration.py`](mummy/workflow/phase_iteration.py)

Manages iteration cycles:
- Fix loop tracking
- Retry logic
- Convergence detection

### Frontend Phases

**File:** [`workflow/frontend_phases.py`](mummy/workflow/frontend_phases.py)

7-phase frontend generation with:
- Phase-specific prompts
- Model configuration per phase
- Output streaming
- Validation gates

### Backend Phases

**File:** [`workflow/backend_phases.py`](mummy/workflow/backend_phases.py)

7-phase backend generation with:
- Phase-specific prompts
- Model configuration per phase
- API contract generation
- Integration assembly

### Repo Intelligence

**File:** [`workflow/repo_intelligence.py`](mummy/workflow/repo_intelligence.py)

Repository analysis for:
- Existing code understanding
- Technology detection
- Architecture inference

---

## Type System & Result Types

**File:** [`core/types.py`](mummy/core/types.py)

Comprehensive type system with:

### Workflow States

```python
from mummy.core.types import WorkflowState

states = [
    WorkflowState.IDLE,
    WorkflowState.PLANNING,
    WorkflowState.REQUIREMENT_ANALYSIS,
    WorkflowState.COMPETITIVE_RESEARCH,
    WorkflowState.ARCHITECTURE,
    WorkflowState.SEARCH_ARCHITECTURE,
    WorkflowState.DESIGN_RESEARCH,
    WorkflowState.FRONTEND_CODING,
    WorkflowState.BACKEND_CODING,
    WorkflowState.CODE_VALIDATION,
    WorkflowState.TESTING,
    WorkflowState.BUG_ANALYSIS,
    WorkflowState.FIX_PLANNING,
    WorkflowState.FIXING,
    WorkflowState.VERIFICATION,
    WorkflowState.COMPLETE,
    WorkflowState.FAILED,
    WorkflowState.CANCELLED,
]
```

### Agent Names

```python
from mummy.core.types import AgentName

agents = [
    AgentName.PLANNER,
    AgentName.ARCHITECTURE,
    AgentName.DESIGN_RESEARCH,
    AgentName.FRONTEND_CODING,
    AgentName.BACKEND_CODING,
    AgentName.CODE_VALIDATOR,
    AgentName.TESTING,
    AgentName.BUG_ANALYSIS,
    AgentName.FIX_PLANNER,
    AgentName.FIXER,
    AgentName.VERIFIER,
]
```

### Result Type

```python
from mummy.core.types import Result

# Success
result = Result.success(value="data")

# Failure
error = Result.failure("Something went wrong")

# Check
if result.is_success:
    print(result.value)
```

---

## Configuration Reference

### config.yaml

**Main configuration file:** [`config.yaml`](mummy/config.yaml)

```yaml
version: "1.0.0"

system:
  max_fix_iterations: 5
  confidence_threshold: 0.75
  timeout_per_phase: 300
  enable_parallel_execution: true
  enable_streaming: true

agents:
  requirement_analyst:
    provider: nvidia
    model: nemotron-3-nano-30b-a3b
    max_tokens: 8000
    temperature: 0.7
  
  planner:
    provider: nvidia
    model: nemotron-3-nano-30b-a3b
    max_tokens: 10000
    temperature: 0.7
  
  # ... more agent configs

providers:
  nvidia:
    api_key: ${NVIDIA_API_KEY}
    base_url: https://integrate.api.nvidia.com/v1
  
  anthropic:
    api_key: ${ANTHROPIC_API_KEY}
  
  openai:
    api_key: ${OPENAI_API_KEY}

resonance:
  enabled: true
  scoring:
    threshold: 75
    max_iterations: 3
```

### config_v2.yaml

**Enhanced configuration:** [`config_v2.yaml`](mummy/config_v2.yaml)

Newer configuration format with enhanced features.

---

## CLI Interface

**File:** [`cli.py`](mummy/cli.py)

MUMMY provides a rich CLI interface:

```bash
# Create a new project
mummy create "Build a React SaaS dashboard"

# Continue from checkpoint
mummy continue --project my-project

# Validate configuration
mummy validate-config

# List available skills
mummy list-skills

# Run in debug mode
mummy create "..." --debug
```

---

## Artifact Directory Structure

```
.mummy_artifacts/
├── planning/
│   ├── REQUIREMENTS.md
│   ├── COMPETITIVE_ANALYSIS.md
│   └── PROJECT_PLAN.md
├── architecture/
│   ├── ARCHITECTURE.md
│   └── architecture.lock
├── design/
│   ├── DESIGN_RESEARCH.md
│   └── design_tokens.json
├── frontend/
│   └── [generated frontend files]
├── backend/
│   └── [generated backend files]
├── code_validation/
│   └── VALIDATION_REPORT.md
├── testing/
│   ├── TEST_REPORT.md
│   └── [test files]
├── debugging/
│   ├── BUG_ANALYSIS.md
│   ├── FIX_PLAN.md
│   └── [fixed files]
├── verification/
│   └── VERIFICATION_REPORT.md
└── resonance/
    ├── contextual_intelligence.json
    ├── emotional_intent.json
    ├── design_tokens.json
    ├── resonance_scores.json
    └── traceability.json
```

---

## Technology Support

### Frontend Frameworks
- React + TypeScript
- Vue 3 + TypeScript
- Angular + TypeScript
- Svelte + TypeScript

### Backend Frameworks
- Node.js (Express, NestJS)
- Python (FastAPI, Django)
- TypeScript (NestJS)

### Databases
- PostgreSQL
- MySQL
- MongoDB
- SQLite

### UI Libraries
- Tailwind CSS
- Shadcn UI
- Material UI
- Chakra UI
- Ant Design

### Testing
- Vitest
- Jest
- Playwright
- Pytest

---

## Installation & Setup

### Prerequisites
- Python 3.10+
- Node.js 18+
- API keys for AI providers

### Installation

```bash
# Clone the repository
git clone https://github.com/your-repo/mummy.git
cd mummy

# Install Python dependencies
pip install -r mummy/requirements.txt

# Install Node.js dependencies (for generated projects)
npm install -g npm

# Set up environment variables
cp mummy/.env.example mummy/.env
# Edit .env with your API keys
```

### Configuration

Edit `mummy/config.yaml` with your preferred AI providers:

```yaml
providers:
  nvidia:
    api_key: your_nvidia_api_key
  anthropic:
    api_key: your_anthropic_api_key
```

---

## Usage Examples

### Basic Usage

```bash
# Generate a React SaaS dashboard
mummy create "Build a React SaaS dashboard with authentication and user management"
```

### Advanced Usage

```bash
# Generate with specific tech stack
mummy create "Build an e-commerce platform" \
  --frontend react \
  --backend nestjs \
  --database postgresql \
  --ui shadcn

# Continue from checkpoint
mummy continue --project ecommerce-dashboard

# Debug mode
mummy create "Build a dashboard" --debug
```

### Programmatic Usage

```python
from mummy.workflow import create_workflow

# Create workflow
workflow = create_workflow(
    prompt="Build a React SaaS dashboard",
    config_path="config.yaml"
)

# Execute
result = workflow.execute()

# Check result
if result.status == "complete":
    print(f"Project created at: {result.project_root}")
```

---

## Project Structure

```
mummy/
├── agents/                    # Agent prompt templates
│   ├── coding/               # Coding agent implementations
│   ├── *.txt                 # Prompt files (40+)
│
├── core/                     # Core infrastructure
│   ├── appspec/             # AppSpec compiler system
│   ├── templates/            # Project templates
│   ├── ai_interface_v2.py   # AI interface
│   ├── artifact_manager_v2.py
│   ├── codebase_fixer.py
│   ├── confidence_scorer.py
│   ├── domain_contracts.py
│   ├── enterprise_feature_matrix.py
│   ├── file_fixer.py
│   ├── project_validator.py
│   ├── skills_manager_v2.py
│   ├── streaming_file_extractor.py
│   ├── template_manager.py
│   ├── tool_handler.py
│   ├── types.py
│   ├── validation_gates.py
│   └── workflow_orchestrator.py
│
├── resonance/               # Resonance engine
│   ├── contextual_intelligence.py
│   ├── design_translation.py
│   ├── emotional_intent.py
│   ├── feedback_loop.py
│   ├── resonance_scorer.py
│   ├── traceability.py
│   └── ARCHITECTURE.md
│
├── workflow/                # Workflow orchestration
│   ├── orchestrator.py
│   ├── state_machine.py
│   ├── frontend_phases.py
│   ├── backend_phases.py
│   ├── phase_dossier.py
│   ├── phase_iteration.py
│   └── repo_intelligence.py
│
├── plugins/                 # Plugin system
│   ├── plugin_manager.py
│   ├── mcp_integration.py
│   └── domains/
│
├── github/                  # GitHub integration
│   ├── mummy_action/
│   └── actions/
│
├── tests/                   # Test suite
│   ├── test_*.py
│
├── cli.py                   # CLI interface
├── config.yaml              # Main configuration
├── config_v2.yaml           # Enhanced configuration
└── README.md                # This file
```

---

## License

See [`LICENSE`](mummy/LICENSE) for details.

---

## Contributing

Contributions are welcome! Please read our contributing guidelines before submitting PRs.

---

## Support

- 📖 Documentation: [docs.mummy.ai](https://docs.mummy.ai)
- 💬 Discord: [Join our community](https://discord.gg/mummy)
- 🐛 Issues: [Report bugs](https://github.com/your-repo/mummy/issues)
