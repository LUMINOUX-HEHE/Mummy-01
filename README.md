# MUMMY - Multi-Agent Autonomous Software Factory

"From natural language description to production-grade full-stack application - fully orchestrated."

MUMMY is an AI-powered software generation system that converts a natural-language prompt into a full delivery workflow: requirements, planning, architecture, design research, frontend and backend generation, validation, testing, fixing, verification, and, for supported enterprise builds, certification and a guarantee envelope.

This README is intentionally written as a handbook. It explains the project as a system, not just as a package.

## Table of Contents

- [What Is MUMMY?](#what-is-mummy)
- [High-Level Architecture](#high-level-architecture)
- [System Components](#system-components)
- [The Agent Pipeline](#the-agent-pipeline)
- [Agent Catalog](#agent-catalog)
- [Workflow State Machine](#workflow-state-machine)
- [Core Infrastructure Modules](#core-infrastructure-modules)
- [The Resonance Engine](#the-resonance-engine)
- [Multi-Phase Code Generation](#multi-phase-code-generation)
- [Enterprise Compiler, Certification, and Guarantee Envelope](#enterprise-compiler-certification-and-guarantee-envelope)
- [Workflow and Orchestration Layer](#workflow-and-orchestration-layer)
- [Type System and Result Models](#type-system-and-result-models)
- [Configuration Reference](#configuration-reference)
- [CLI Interface](#cli-interface)
- [Artifact Directory Structure](#artifact-directory-structure)
- [Technology Support](#technology-support)
- [Installation and Setup](#installation-and-setup)
- [Usage Examples](#usage-examples)
- [Project Structure](#project-structure)
- [Architecture Notes and Practical Reality](#architecture-notes-and-practical-reality)

## What Is MUMMY?

MUMMY is not a single prompt wrapper. It is a software factory with:

- a workflow manager and newer orchestration modules
- 40+ agent prompt files
- frontend, backend, testing, and fixing phases
- artifact persistence across phases
- deterministic enterprise compiler and certification support
- validation, scoring, and production-readiness checks

The project has two overlapping execution models:

1. The classic multi-agent workflow
   - requirements -> research -> planning -> architecture -> design -> coding -> validation -> testing -> fixing -> verification

2. The newer enterprise compiler path
   - prompt -> enterprise feature matrix -> generation contract -> AppSpec -> module pack resolution -> compiler plan -> certification pipeline -> runtime certification -> guarantee envelope

The repo’s current center of gravity is still `workflow_manager.py`, but the stronger enterprise logic now lives in `core/appspec/`, `core/domain_contracts.py`, `core/enterprise_feature_matrix.py`, and `core/validation_gates.py`.

## High-Level Architecture

```text
User Prompt
    |
    v
CLI (cli.py)
    |
    v
Workflow Control
  - workflow_manager.py
  - core/workflow.py
  - core/workflow_orchestrator.py
  - workflow/orchestrator.py
    |
    v
Planning / Design Agents
  - Requirement Analyst
  - Competitive Researcher
  - Planner
  - Architecture
  - Design Research
    |
    v
Generation Pipeline
  - Frontend phases
  - Backend phases
  - Missing file regeneration
  - API integration manifests
    |
    v
Quality Pipeline
  - Code validation
  - Testing
  - Bug analysis
  - Fix planning
  - Fixing
  - Verification
    |
    v
Enterprise Compiler / Certification
  - Feature matrix
  - AppSpec
  - Module packs
  - Certification pipeline
  - Runtime certification
  - Guarantee envelope
    |
    v
Generated Project + Artifact Trail
```

## System Components

| Layer | Module | Responsibility |
|---|---|---|
| CLI | `cli.py` | Prompt validation, template handling, rich terminal UI, command history |
| Orchestration V1 | `workflow_manager.py` | Main workflow controller still used by the CLI |
| Orchestration V2 | `core/workflow.py`, `core/workflow_orchestrator.py`, `workflow/orchestrator.py` | Modular workflow execution layer |
| State Machine | `workflow/state_machine.py` | Workflow states, frontend/backend/testing phases, transitions |
| Frontend Execution | `workflow/frontend_phases.py` | Frontend phase orchestration |
| Backend Execution | `workflow/backend_phases.py` | Backend phase orchestration |
| AI Interface | `ai_interface.py`, `core/ai_interface_v2.py` | Provider abstraction, streaming, retries |
| Provider Intelligence | `core/provider_intelligence.py` | Provider health and routing |
| Skills | `skills_manager.py`, `core/skills_manager_v2.py` | Skill loading and injection |
| Artifacts | `artifact_manager.py`, `core/artifact_manager_v2.py` | Artifact storage and retrieval |
| Memory | `core/contextual_memory.py` | Persistent learned context |
| Knowledge | `core/knowledge_harvester.py` | Pattern extraction from successful runs |
| Error Analysis | `core/error_detector.py` | Failure classification and memory feedback |
| Architecture Freeze | `core/architecture_enforcer.py` | Freeze and drift detection |
| Production Checks | `core/production_enforcer.py` | Secret scanning and required file checks |
| Confidence | `core/confidence_scorer.py` | Build scoring |
| Validation | `core/validation_gates.py` | Phase gates and compiler/runtime validation |
| Streaming | `core/streaming_file_extractor.py` | Stream-to-file extraction |
| File Tracking | `core/file_generation_tracker.py` | Live generation progress |
| Determinism | `core/determinism.py` | Build hashing and reproducibility |
| Templates | `core/template_manager.py`, `core/templates/` | Starter templates |
| Enterprise Compiler | `core/appspec/` | AppSpec schema, compiler, compatibility, certification |
| Enterprise Contracts | `core/domain_contracts.py` | Domain specs, adapter packs, executable gates |
| Enterprise Matrix | `core/enterprise_feature_matrix.py` | Capability coverage and guarantee envelope |
| Deterministic Scaffolding | `core/domain_code_generators.py`, `core/certified_pack_templates.py` | Certified source emission |
| Design Intelligence | `resonance/` | Emotional/design translation and traceability |

## The Agent Pipeline

MUMMY is artifact-driven. Agents generally do not talk to each other directly; they read prior artifacts and write new ones.

High-level sequence:

```text
Requirement Analyst
-> Competitive Researcher
-> Planner
-> Architecture
-> Design Research
-> Backend / Frontend Coding
-> Code Validator
-> Testing
-> Bug Analysis
-> Fix Planner
-> Fixer
-> Verifier
-> README / finish-up
```

The pipeline is supplemented by enterprise compiler artifacts for supported enterprise builds.

## Agent Catalog

The repo contains 40+ prompt files under `agents/`. The core production roles are below.

### Requirement Analyst Agent

| Property | Value |
|---|---|
| Prompt file | `agents/requirement_analyst_prompt.txt` |
| Main output | `planning/REQUIREMENTS.md` |
| Purpose | Convert the raw prompt into a structured requirements document |

### Competitive Researcher Agent

| Property | Value |
|---|---|
| Prompt file | `agents/competitive_researcher_prompt.txt` |
| Main output | Research context for planning/design |
| Purpose | Establish product-category expectations and UX baseline |

### Planner Agent

| Property | Value |
|---|---|
| Prompt file | `agents/planner_prompt.txt` |
| Main output | `planning/PROJECT_PLAN.md` |
| Purpose | Produce the execution plan and implementation order |

### Architecture Agent

| Property | Value |
|---|---|
| Prompt file | `agents/architecture_prompt.txt` |
| Main output | `architecture/ARCHITECTURE.md` |
| Purpose | Define system structure, file layout, and implementation constraints |

### Design Research Agent

| Property | Value |
|---|---|
| Prompt file | `agents/design_research_prompt.txt` |
| Main output | `design/DESIGN_RESEARCH.md` |
| Purpose | Provide UI direction, aesthetic strategy, and accessibility guidance |

### Frontend Coding Agents

| Property | Value |
|---|---|
| Prompt files | `agents/frontend_*_prompt.txt`, `agents/frontend_coding_prompt.txt`, `agents/frontend_incremental_prompt.txt` |
| Main output | Frontend source tree plus manifests |
| Purpose | Generate UI in bounded phases |

Frontend phases include:

- project setup
- architecture
- UI components
- layout
- core pages
- auth pages
- styling and integration

### Backend Coding Agents

| Property | Value |
|---|---|
| Prompt files | `agents/backend_*_prompt.txt`, `agents/backend_coding_prompt.txt` |
| Main output | Backend source tree, API contract, integration artifacts |
| Purpose | Generate backend layers in ordered phases |

Backend phases include:

- project setup
- database
- models
- routes
- controllers
- services
- middleware
- security
- integration

### Code Validator Agent

| Property | Value |
|---|---|
| Prompt file | `agents/code_validator_prompt.txt` |
| Main output | Validation report |
| Purpose | Catch syntax/import/completeness issues before deeper testing |

### Testing Agents

| Property | Value |
|---|---|
| Prompt files | `agents/testing_prompt.txt`, `agents/interactive_tester_prompt.txt`, `agents/vision_tester_prompt.txt` |
| Main output | Testing and QA reports |
| Purpose | Execute quality checks and expose failures to the fixing loop |

### Bug Analysis Agent

| Property | Value |
|---|---|
| Prompt file | `agents/bug_analysis_prompt.txt` |
| Main output | Bug analysis report |
| Purpose | Explain what failed and why |

### Fix Planner Agent

| Property | Value |
|---|---|
| Prompt file | `agents/fix_planner_prompt.txt` |
| Main output | Ordered fix plan |
| Purpose | Convert failures into precise repair instructions |

### Fixer Agent

| Property | Value |
|---|---|
| Prompt file | `agents/fixer_prompt.txt` |
| Main output | Direct code edits |
| Purpose | Apply surgical repairs during the fix loop |

### Verifier Agent

| Property | Value |
|---|---|
| Prompt file | `agents/verifier_prompt.txt` |
| Main output | Verification report |
| Purpose | Decide whether the project satisfies the original request |

### Utility Agents

Additional prompt-driven roles include:

- `readme_generator`
- `gitignore_generator`
- `knowledge_harvester`
- `error_analyzer`

## Workflow State Machine

The workflow state logic lives mainly in `workflow/state_machine.py` and the shared types layer.

Typical state progression:

```text
IDLE
-> REQUIREMENT_ANALYSIS
-> COMPETITIVE_RESEARCH
-> PLANNING
-> ARCHITECTURE
-> DESIGN_RESEARCH
-> BACKEND_CODING / FRONTEND_CODING
-> CODE_VALIDATION
-> TESTING
-> BUG_ANALYSIS
-> FIX_PLANNING
-> FIXING
-> VERIFICATION
-> COMPLETE / FAILED
```

The state machine matters because it defines:

- valid transitions
- phase dependencies
- rollback / retry boundaries
- frontend/backend/testing phase enums

## Core Infrastructure Modules

### Workflow Engine (V2)

Relevant files:

- `core/workflow.py`
- `core/workflow_orchestrator.py`
- `workflow/orchestrator.py`

Purpose:

- newer orchestration abstractions
- modular phase execution
- a path away from one giant manager file

### AI Interface Layer

Relevant files:

- `ai_interface.py`
- `core/ai_interface_v2.py`

Responsibilities:

- provider calls
- streaming output
- retry/timeout handling
- model normalization

### Provider Intelligence System

Relevant file:

- `core/provider_intelligence.py`

Responsibilities:

- provider health
- routing/failover
- provider-quality awareness

### Skills Manager

Relevant files:

- `skills_manager.py`
- `core/skills_manager_v2.py`
- `core/skill_learning.py`
- `core/skills_cache.py`

Responsibilities:

- skill loading
- skill ranking
- skill injection into agents

### Artifact Manager

Relevant files:

- `artifact_manager.py`
- `core/artifact_manager_v2.py`

Responsibilities:

- artifact persistence
- cross-phase memory bus
- report and planning storage

### Contextual Memory

Relevant file:

- `core/contextual_memory.py`

Responsibilities:

- store learned patterns
- persist useful context across runs

### Knowledge Harvester

Relevant file:

- `core/knowledge_harvester.py`

Responsibilities:

- extract reusable knowledge from successful builds

### Error Detector

Relevant file:

- `core/error_detector.py`

Responsibilities:

- classify failure patterns
- turn failures into reusable lessons

### Architecture Enforcer

Relevant file:

- `core/architecture_enforcer.py`

Responsibilities:

- freeze architecture
- detect drift

### Production Enforcer

Relevant file:

- `core/production_enforcer.py`

Responsibilities:

- secret scanning
- required production file checks

### Confidence Scorer

Relevant file:

- `core/confidence_scorer.py`

Responsibilities:

- compute build quality/confidence

### Validation Gates

Relevant file:

- `core/validation_gates.py`

Responsibilities:

- phase gating
- domain and compiler validation
- certification runtime validation

### Streaming File Extractor

Relevant file:

- `core/streaming_file_extractor.py`

Responsibilities:

- convert streamed model output into files on disk

### File Generation Tracker

Relevant file:

- `core/file_generation_tracker.py`

Responsibilities:

- live terminal display of file generation progress

### Determinism / Build Hasher

Relevant file:

- `core/determinism.py`

Responsibilities:

- build hashing
- reproducibility metadata

## The Resonance Engine

The Resonance subsystem lives under `resonance/` and gives MUMMY design intelligence beyond generic UI generation.

Key files:

- `resonance/contextual_intelligence.py`
- `resonance/emotional_intent.py`
- `resonance/design_translation.py`
- `resonance/resonance_scorer.py`
- `resonance/traceability.py`
- `resonance/feedback_loop.py`
- `resonance/token_registry.json`

Purpose:

- infer product and audience context
- map emotional intent to design tokens
- keep design decisions explainable and auditable

## Multi-Phase Code Generation

The repo uses phased generation to reduce truncation and improve structural consistency.

### Frontend phases

Defined in `workflow/state_machine.py`:

1. `PROJECT_SETUP`
2. `ARCHITECTURE`
3. `UI_COMPONENTS`
4. `LAYOUT`
5. `PAGES_CORE`
6. `PAGES_AUTH`
7. `STYLING_INTEGRATION`

### Backend phases

Defined in `workflow/state_machine.py`:

1. `PROJECT_SETUP`
2. `DATABASE`
3. `MODELS`
4. `ROUTES`
5. `CONTROLLERS`
6. `SERVICES`
7. `MIDDLEWARE`
8. `SECURITY`
9. `INTEGRATION`

### Testing phases

- `UNIT_TESTS`
- `COMPONENT_TESTS`
- `INTEGRATION_TESTS`
- `E2E_TESTS`

### Validation phases

- `SYNTAX_CHECK`
- `IMPORT_CHECK`
- `TYPE_CHECK`
- `LINT_CHECK`

## Enterprise Compiler, Certification, and Guarantee Envelope

This is the strongest control-plane part of the repo for enterprise builds.

Important modules:

- `core/enterprise_feature_matrix.py`
- `core/domain_contracts.py`
- `core/profile_stack_catalog.py`
- `core/domain_code_generators.py`
- `core/certified_pack_templates.py`
- `core/appspec/schema.py`
- `core/appspec/appspec_validator.py`
- `core/appspec/module_pack_registry.py`
- `core/appspec/compatibility_solver.py`
- `core/appspec/compiler.py`
- `core/appspec/certification_pipeline.py`
- `core/appspec/certification_runtime.py`

What this layer adds:

- enterprise domain selection
- capability coverage tracking
- adapter-pack support
- AppSpec generation
- module pack compatibility checks
- deterministic certified file emission
- certification stages
- runtime command discovery
- guarantee envelope generation

## Workflow and Orchestration Layer

### Current default path

The CLI currently routes through `workflow_manager.py`.

### Newer path

The repo also contains:

- `core/workflow.py`
- `core/workflow_orchestrator.py`
- `workflow/orchestrator.py`

These represent the more modular direction of the system.

### Actual high-level order in `workflow_manager.py`

1. Validate prerequisites
2. Detect project scope
3. Resolve template plan
4. Requirement analysis
5. Competitive research
6. Planning
7. Architecture
8. Design research
9. Dependency installation
10. Backend/frontend generation
11. Missing-file regeneration
12. Post-generation install
13. Compile fixer pass
14. Testing loop
15. Verification
16. Final validation
17. Complete or fail

## Type System and Result Models

Relevant file:

- `core/types.py`

This file centralizes shared workflow types and enums. It is the common type vocabulary for workflow state, results, and system-wide phase contracts.

## Configuration Reference

The main runtime config is `config.yaml`.

Important sections:

- `system`
- `skills`
- `agents`
- `templates`
- `validation`
- `resonance`

Key behavior toggles include:

- multi-phase frontend/backend/testing
- incremental frontend generation
- parallel backend phases
- parallel frontend/backend work
- progressive validation
- tool-based generation
- code review
- background dependency installation
- fast fixer support

## CLI Interface

The main CLI entrypoint is `cli.py`.

Important reality:

- The current command is `mummy create`, not `mummy build`.
- The CLI still uses `workflow_manager.py` by default.

Example:

```bash
mummy create my-app -p "Build a React dashboard"
```

Responsibilities:

- validate names and prompts
- select templates
- create the output directory
- invoke workflow execution
- present rich terminal output
- store command history

## Artifact Directory Structure

MUMMY is artifact-heavy by design.

Common artifact families:

- `planning/`
- `architecture/`
- `design/`
- `coding/`
- `validation/`
- `testing/`
- `debugging/`
- `verification/`
- `contracts/`

Important enterprise/compiler artifacts include:

- `planning/ENTERPRISE_FEATURE_MATRIX.json`
- `planning/ENTERPRISE_CAPABILITY_COVERAGE.json`
- `planning/DOMAIN_FEATURE_MANIFEST.json`
- `planning/GENERATION_CONTRACT.json`
- `planning/APPSPEC.json`
- `planning/MODULE_PACK_PLAN.json`
- `planning/COMPILER_PLAN.json`
- `planning/CERTIFICATION_PIPELINE.json`
- `planning/GUARANTEE_ENVELOPE.json`
- `testing/CERTIFICATION_RUNTIME.json`

## Technology Support

Support exists across multiple stacks and frameworks, but support depth varies.

Frontend-oriented support appears in the repo for:

- React
- Next.js
- Vue
- Angular
- vanilla frontend builds

Backend-oriented support appears in the repo for:

- NestJS
- Express-style stacks
- FastAPI
- Django
- Flask

Enterprise support explicitly models:

- OpenAPI
- GraphQL
- Redis
- Elasticsearch
- S3 / GCS
- Stripe
- Slack / Teams
- push notifications
- WebRTC

The strongest support path today is the certified enterprise web envelope.

## Installation and Setup

### Prerequisites

- Python 3.9+
- Node.js for generated JS/TS projects
- configured model provider credentials

### Install

```bash
git clone <repo-url>
cd brain/mummy
pip install -e .
```

Or:

```bash
pip install -r requirements.txt
```

### Configuration

Set up:

- `.env`
- `config.yaml`
- `config_v2.yaml` if applicable

## Usage Examples

```bash
mummy create project-manager -p "Build a React and NestJS project management platform with authentication and analytics"
mummy create portfolio -p "Build a frontend-only portfolio site with dark mode and animations"
mummy create social-api -p "Build a FastAPI backend for users, posts, and comments"
```

## Project Structure

```text
brain/mummy/
├── agents/
├── community/
├── core/
│   ├── appspec/
│   └── templates/
├── github/
├── mcp/
├── modes/
├── plugins/
├── resonance/
├── scheduler/
├── tests/
├── topology/
├── verification/
├── workflow/
├── cli.py
├── workflow_manager.py
├── ai_interface.py
├── artifact_manager.py
├── skills_manager.py
├── config.yaml
├── config_v2.yaml
├── pyproject.toml
├── requirements.txt
└── README.md
```

## Architecture Notes and Practical Reality

### Mixed-generation repo

This repository contains both legacy and newer subsystems. That is why you will see:

- V1-style modules still in active use
- V2/core-based modules that represent the intended direction

### Current execution center

The practical execution center is still `workflow_manager.py`, even though newer orchestrator modules exist.

### Strongest explicit support

If you want to understand where the repo is most structured and least hand-wavy, focus on:

- `core/enterprise_feature_matrix.py`
- `core/domain_contracts.py`
- `core/appspec/`
- `core/validation_gates.py`
- `core/domain_code_generators.py`
- `core/certified_pack_templates.py`

### Recommended reading order

1. `README.md`
2. `pyproject.toml`
3. `config.yaml`
4. `cli.py`
5. `workflow_manager.py`
6. `workflow/state_machine.py`
7. `core/enterprise_feature_matrix.py`
8. `core/domain_contracts.py`
9. `core/appspec/`
10. `core/validation_gates.py`
11. `tests/test_appspec_compiler.py`
12. `tests/test_enterprise_domain_slices.py`

### Final summary

MUMMY is best understood as a software production system, not just a code generator. It combines:

- multi-agent orchestration
- multi-phase code generation
- artifact-driven phase boundaries
- validation and self-healing loops
- design intelligence through Resonance
- deterministic enterprise certification for supported builds
