# MUMMY - Multi-Agent Autonomous Software Factory

<div align="center">

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)

**Transform natural language prompts into complete, production-ready software projects**

[Installation](#installation) · [Quick Start](#quick-start) · [Documentation](#documentation) · [Architecture](#architecture)

</div>

---

## Table of Contents

- [Overview](#overview)
- [What Makes MUMMY Different?](#what-makes-mummy-different)
- [Features](#features)
  - [Multi-Agent Orchestration](#-multi-agent-orchestration)
  - [Modern UI/UX Generation](#-modern-uiux-generation)
  - [Intelligent Workflow Engine](#-intelligent-workflow-engine)
  - [Dynamic Skill Loading](#-dynamic-skill-loading)
  - [Starter Templates](#-starter-templates)
- [Architecture](#architecture)
  - [High-Level System Architecture](#high-level-system-architecture)
  - [Core Components](#core-components)
  - [Workflow States](#workflow-states)
  - [Data Flow](#data-flow)
- [Agent System](#agent-system)
  - [Agent Architecture](#agent-architecture)
  - [Agent Invocation Flow](#agent-invocation-flow)
  - [Phase-Wise Implementation](#phase-wise-implementation)
- [Installation](#installation)
  - [Prerequisites](#prerequisites)
  - [Install from Source](#install-from-source)
  - [Configuration](#configuration)
- [Quick Start](#quick-start)
  - [Create a New Project](#create-a-new-project)
  - [Resume Interrupted Work](#resume-interrupted-work)
  - [List Available Templates](#list-available-templates)
  - [Check System Status](#check-system-status)
- [Documentation](#documentation)
  - [Project Structure](#project-structure)
  - [Configuration Reference](#configuration-reference)
  - [Validation Gates](#validation-gates)
  - [Checkpoint and Recovery](#checkpoint-and-recovery-system)
- [Supported Technologies](#supported-technologies)
- [Development](#development)
  - [Running Tests](#running-tests)
  - [Code Quality](#code-quality)
  - [Pre-commit Hooks](#pre-commit-hooks)
- [Contributing](#contributing)
- [License](#license)
- [Acknowledgments](#acknowledgments)

---

## Overview

MUMMY (Multi-Agent Autonomous Software Factory) is an AI-powered system that creates complete, production-quality software projects from natural language descriptions. It uses a sophisticated **10-agent workflow** with state machine orchestration, dynamic skill loading, and automated quality assurance to deliver fully functional applications.

The system is designed to bridge the gap between ideation and implementation, allowing developers, entrepreneurs, and teams to rapidly prototype and build software without the traditional overhead of manual coding, architecture design, and quality assurance processes.

MUMMY operates as an autonomous software factory where each agent specializes in a specific phase of the software development lifecycle. From initial planning and architecture design to code generation, testing, and bug fixing, the system handles every aspect of project creation with minimal human intervention while maintaining high quality standards.

### What Makes MUMMY Different?

Unlike traditional code generators that produce boilerplate templates or simple scaffolding, MUMMY provides a comprehensive, intelligent approach to software development:

- **Understands Context**: The Planner Agent analyzes your requirements deeply, identifying functional and non-functional requirements, constraints, and success criteria. It creates a comprehensive project plan that guides all subsequent agents.

- **Designs Architecture**: The Architect Agent makes informed decisions about technology stack selection, system design, API contracts, and data models. It considers scalability, maintainability, and best practices specific to your project domain.

- **Generates Complete Code**: The Frontend and Backend Coding Agents produce fully functional, production-ready code. This includes components, services, API routes, database models, authentication systems, and all necessary infrastructure code.

- **Ensures Quality**: The Code Validator and Tester Agents automatically validate generated code against quality standards, run comprehensive test suites, and ensure the codebase meets professional development standards.

- **Self-Healing**: When bugs are detected, the Bug Analyzer, Fix Planner, and Fixer Agents work together to identify root causes, plan remediation strategies, and apply fixes automatically. The system iterates until all tests pass.

---

## Features

### Multi-Agent Orchestration

MUMMY employs **10 specialized AI agents**, each with a specific role in the software development lifecycle. This multi-agent approach ensures that each phase of development is handled by an agent specifically trained and optimized for that task.

| Agent | Role | Input | Output |
|-------|------|-------|--------|
| **Planner** | Analyzes requirements and creates comprehensive project plans | User prompt | `PROJECT_PLAN.md` |
| **Architect** | Designs system architecture, tech stack, and API contracts | Project plan | `ARCHITECTURE.md`, `FROZEN.lock` |
| **Design Researcher** | Scrapes design inspiration from 26+ sources for UI guidance | Architecture | `DESIGN_RESEARCH.md` |
| **Frontend Coder** | Generates stunning, modern UI components with animations | Design research | React/Vue/Angular code |
| **Backend Coder** | Creates robust API, services, and database layers | Architecture | NestJS/Express/FastAPI code |
| **Backend Integration** | **Integrates frontend-backend API layer**, creates API contracts and client helpers | Backend code | `API_CONTRACT.json`, `FRONTEND_API_INTEGRATION.json` |
| **Backend Integration** | Integrates frontend-backend API layer, creates API contracts | Backend code | `API_CONTRACT.json`, `FRONTEND_API_INTEGRATION.json` |
| **Code Validator** | Validates generated code quality and completeness | Generated code | `CODE_VALIDATION_REPORT.md` |
| **Tester** | Creates and runs comprehensive unit, integration, and E2E tests | Code files | `TEST_REPORT.md` |
| **Bug Analyzer** | Identifies and analyzes code defects when tests fail | Test failures | `BUG_ANALYSIS.md` |
| **Fix Planner** | Plans remediation strategies for identified bugs | Bug analysis | `FIX_PLAN.md` |
| **Fixer** | Applies fixes to resolve issues and iterates | Fix plan | Fixed code files |

Each agent operates independently within its phase while maintaining context from previous phases through the artifact system. This ensures coherent, well-integrated output across the entire project.

### Modern UI/UX Generation

MUMMY generates visually stunning, modern interfaces that rival professional design agencies. The Frontend Coding Agent is specifically trained to produce:

**Visual Effects:**
- **Glassmorphism effects** with backdrop blur and semi-transparent backgrounds
- **Multi-layer shadows** creating visual depth and hierarchy
- **Gradient backgrounds** with smooth color transitions
- **Subtle patterns and textures** for visual interest
- **Floating elements** with elevation effects

**Animations and Interactions:**
- **Page load animations** with fade-in, slide-up, and stagger effects
- **Scroll-triggered animations** using Intersection Observer
- **Hover effects** with smooth transitions, scale transforms, and glow effects
- **Button interactions** with ripple effects, press states, and loading spinners
- **Form field animations** with floating labels and focus rings
- **Micro-interactions** on all interactive elements

**Layout Patterns:**
- **CSS Grid** for complex, responsive layouts
- **Flexbox** for component alignment
- **Asymmetric layouts** for visual interest
- **Bento box layouts** for feature sections
- **Hero sections** with layered elements

**Typography Excellence:**
- **Perfect vertical rhythm** using 8px base grid
- **Strong typographic hierarchy** with 3+ font sizes
- **Fluid typography** using CSS clamp() for responsive sizing
- **Font pairing** with display and body fonts

### Intelligent Workflow Engine

The workflow engine is the heart of MUMMY, providing robust orchestration with:

**State Machine Orchestration:**
The system uses a 15-state workflow machine that ensures proper sequencing and validation at each phase. States transition automatically based on completion criteria, and the system maintains strict phase ordering to prevent incomplete or out-of-order execution.

**Checkpoint & Recovery:**
After each phase completion, MUMMY saves a checkpoint containing the current state, confidence history, and timestamp. If a workflow is interrupted (system crash, network failure, manual stop), you can resume from the last successful checkpoint without losing any work.

**Confidence Tracking:**
Throughout the workflow, MUMMY tracks confidence scores that reflect the quality and completeness of generated artifacts. The system monitors for improvement plateaus and can automatically adjust strategies or request human intervention when confidence drops below thresholds.

**Error Recovery:**
Each phase includes configurable retry logic with exponential backoff. When a phase fails, the system logs detailed error information, saves the current state, and can either retry automatically or wait for manual intervention depending on the error type.

### Dynamic Skill Loading

MUMMY dynamically loads **700+ specialized skills** based on the specific requirements of each project. The Skills Manager analyzes the project context and loads relevant skills from the skill library:

**Skill Loading Process:**
1. **Base Skills**: Load fundamental skills configured for each agent type
2. **Context Detection**: Analyze project description and architecture for technology patterns
3. **Pattern Matching**: Match detected patterns against 50+ technology contexts
4. **Skill Selection**: Load relevant skills for React, Python, PostgreSQL, etc.
5. **Deduplication**: Merge and deduplicate skills to avoid redundancy
6. **Injection**: Format and inject skills into agent prompts

**Supported Technology Patterns:**
- Languages: Python, TypeScript, JavaScript, Go, Rust, Java, C#
- Frameworks: React, Angular, Next.js, Vue, FastAPI, NestJS, Express
- Databases: PostgreSQL, MongoDB, MySQL, SQLite, Prisma, TypeORM
- Patterns: Testing, API design, microservices, monolith, serverless

### Starter Templates

For rapid project scaffolding, MUMMY provides pre-approved starter templates:

**Frontend Templates:**
- `react-typescript-starter`: React with TypeScript, Vite, Tailwind CSS
- `react-javascript-starter`: React with JavaScript, Vite, CSS modules
- `nextjs-typescript-starter`: Next.js App Router with TypeScript
- `vue-typescript-starter`: Vue 3 with TypeScript and Vite

**Backend Templates:**
- `nestjs-starter`: NestJS with TypeScript, TypeORM, JWT authentication
- `express-typescript-starter`: Express with TypeScript and middleware
- `fastify-starter`: Fastify with TypeScript and plugins

**Fullstack Templates:**
- Combined frontend + backend with workspace configuration
- Pre-configured API proxy and environment sharing
- Monorepo structure with shared types

---

## Architecture

### High-Level System Architecture

```
USER INPUT
    "Build a React dashboard with auth"
                    |
                    v
    +-----------------------------------+
    |       WORKFLOW MANAGER            |
    |  - State Machine (15 phases)      |
    |  - Agent Orchestration            |
    |  - Checkpoint/Recovery            |
    +-----------------------------------+
         |    |    |    |
         v    v    v    v
    +--------+--------+--------+--------+
    | Planner|  Arch  | Design | Coding | ...
    | Agent  | Agent  | Agent  | Agent  |
    +---+----+---+----+---+----+---+----+
        |        |        |        |
        +--------+--------+--------+
                 |
                 v
    +-----------------------------------+
    |       SKILLS MANAGER              |
    |  - Contextual Loader              |
    |  - 700+ skills                    |
    |  - Pattern Detection              |
    +-----------------------------------+
                 |
                 v
    +-----------------------------------+
    |       ARTIFACT MANAGER            |
    |  - Plans, Code, Tests             |
    |  - Validation                     |
    |  - Version Control                |
    +-----------------------------------+
                 |
                 v
    +-----------------------------------+
    |       GENERATED PROJECT           |
    |  - Complete source code           |
    |  - Configuration files            |
    |  - Documentation                  |
    +-----------------------------------+
```

### Core Components

#### 1. Workflow Manager ([`workflow_manager.py`](mummy/workflow_manager.py))

The central orchestrator that manages the entire software generation process. It implements a state machine pattern with well-defined transitions and handles:

- **State Transitions**: Manages progression through 15 workflow states
- **Agent Invocation**: Calls appropriate agents with proper context and inputs
- **Checkpoint Management**: Saves state after each phase for recovery
- **Confidence Tracking**: Monitors quality metrics throughout the workflow
- **Error Handling**: Catches exceptions, logs errors, and manages retries

The workflow manager ensures that each phase completes successfully before transitioning to the next, maintaining the integrity of the generation process.

#### 2. Artifact Manager ([`artifact_manager.py`](mummy/artifact_manager.py))

Manages all intermediate and final artifacts produced during the workflow. The artifact system provides:

- **Structured Storage**: Organized directory structure for each phase
- **Validation**: JSON schema validation for structured artifacts
- **Freezing**: Architecture artifacts can be frozen to prevent modifications
- **Retrieval**: Easy access to artifacts for subsequent phases

```
.mummy_artifacts/
|-- planning/
|   |-- PROJECT_PLAN.md
|   |-- REQUIREMENTS.json
|-- architecture/
|   |-- ARCHITECTURE.md
|   |-- FROZEN.lock
|-- design/
|   |-- DESIGN_RESEARCH.md
|-- coding/
|   |-- FILE_MANIFEST.json
|   |-- CODE_REVIEW.md
|-- testing/
|   |-- TEST_RESULTS.json
|   |-- BUG_REPORT.md
|-- CHECKPOINT.json
```

#### 3. Skills Manager ([`skills_manager.py`](mummy/skills_manager.py))

The Skills Manager is responsible for loading and managing the specialized knowledge that each agent needs:

- **Base Skills**: Pre-configured skills for each agent type
- **Contextual Loading**: Dynamic skill loading based on detected technologies
- **Caching**: In-memory caching for frequently used skills
- **Merging**: Combines base and contextual skills without duplication

#### 4. AI Interface ([`ai_interface_v2.py`](mummy/core/ai_interface_v2.py))

Abstracts AI provider interactions behind a unified interface:

- **Multi-Provider Support**: Anthropic, OpenAI, NVIDIA, OpenRouter
- **Rate Limiting**: Token bucket rate limiter for API protection
- **Streaming Support**: Real-time response streaming
- **Error Handling**: Automatic retries with exponential backoff
- **Token Management**: Tracks and reports token usage

### Workflow States

The workflow progresses through these states:

| State | Description | Next State |
|-------|-------------|------------|
| `IDLE` | Initial state, waiting for input | `PLANNING` |
| `PLANNING` | Creating project plan | `REQUIREMENT_ANALYSIS` |
| `REQUIREMENT_ANALYSIS` | Analyzing detailed requirements | `COMPETITIVE_RESEARCH` |
| `COMPETITIVE_RESEARCH` | Researching similar products | `ARCHITECTURE` |
| `ARCHITECTURE` | Designing system architecture | `DESIGN_RESEARCH` |
| `DESIGN_RESEARCH` | Gathering design inspiration | `BACKEND_CODING` |
| `BACKEND_CODING` | Generating backend code | `FRONTEND_CODING` |
| `FRONTEND_CODING` | Generating frontend code | `CODE_VALIDATION` |
| `CODE_VALIDATION` | Validating code quality | `TESTING` |
| `TESTING` | Running test suites | `VERIFICATION` or `BUG_ANALYSIS` |
| `BUG_ANALYSIS` | Analyzing test failures | `FIX_PLANNING` |
| `FIX_PLANNING` | Planning bug fixes | `FIXING` |
| `FIXING` | Applying fixes | `TESTING` |
| `VERIFICATION` | Final quality verification | `COMPLETE` |
| `COMPLETE` | Project finished | - |
| `FAILED` | Unrecoverable error | - |
| `CANCELLED` | User cancelled | - |

### Data Flow

The complete workflow follows this data flow:

```
1. USER INPUT: "Build React todo app with auth"
   |
   v
2. PLANNER AGENT
   - Analyzes requirements
   - Identifies features: CRUD, authentication, responsive design
   - Selects tech stack: React, TypeScript, Tailwind, Node.js
   - Creates PROJECT_PLAN.md
   |
   v
3. ARCHITECT AGENT
   - Designs component structure
   - Defines API contracts
   - Plans database schema
   - Creates ARCHITECTURE.md and freezes it
   |
   v
4. DESIGN RESEARCH AGENT
   - Scrapes Dribbble, Behance, Awwwards
   - Gathers 15+ design candidates
   - Extracts color palettes, typography, patterns
   - Creates DESIGN_RESEARCH.md
   |
   v
5. BACKEND CODING AGENT
   - Generates NestJS/Express backend
   - Creates models, services, controllers
   - Implements authentication middleware
   - Creates API routes
   |
   v
6. FRONTEND CODING AGENT
   - Generates React components
   - Implements responsive layouts
   - Adds animations and interactions
   - Connects to backend API
   |
   v
7. CODE VALIDATOR AGENT
   - Validates code completeness
   - Checks for missing imports
   - Verifies file manifest
   - Creates VALIDATION_REPORT.md
   |
   v
8. TESTER AGENT
   - Generates unit tests
   - Generates integration tests
   - Runs test suites
   - Creates TEST_REPORT.md
   |
   v
9. BUG FIX LOOP (if tests fail)
   a. Bug Analyzer: Identifies root causes
   b. Fix Planner: Plans remediation
   c. Fixer: Applies fixes
   d. Return to step 8
   |
   v
10. VERIFIER AGENT
    - Final quality check
    - Documentation verification
    - Creates VERIFICATION.md
    |
    v
11. COMPLETE: Project delivered!
```

---

## Agent System

### Agent Architecture

Each agent in MUMMY follows a consistent architecture:

1. **System Prompt**: Defines the agent's role, rules, and output format
2. **Skills**: 20-50 contextual skills loaded dynamically based on project needs
3. **Inputs**: Artifacts from previous phases (plans, architecture, design)
4. **Outputs**: Specific artifacts for the current phase

The agent architecture ensures consistency while allowing specialization. Each agent prompt is carefully crafted to produce optimal output for its specific task.

### Agent Invocation Flow

```python
def invoke_agent(agent_name: str, inputs: Dict):
    # 1. Build system prompt with skills
    context_text = " ".join(inputs.values())
    skills = skills_manager.get_agent_skills(
        agent_name, 
        context_text
    )
    prompt = build_agent_prompt(agent_name, inputs)
    
    # 2. Call AI provider
    response = ai_interface.generate(
        prompt=prompt,
        max_tokens=config['max_tokens']
    )
    
    # 3. Validate and save artifacts
    artifact_manager.write_artifact(
        f"{phase}/{artifact_name}",
        response
    )
```

### Frontend-Backend API Integration

The **Backend Integration Agent** is responsible for bridging the frontend and backend systems. This agent operates as the final phase of the backend generation pipeline (Phase 7 of 7) and produces critical integration artifacts:

**Key Outputs:**
- `API_CONTRACT.json` - Complete OpenAPI-style API documentation with all endpoints, request/response schemas, and authentication requirements
- `FRONTEND_API_INTEGRATION.json` - Frontend helper functions and API client code for seamless backend communication
- `BACKEND_MANIFEST.json` - Complete backend project manifest listing all generated files

**Integration Flow:**
```
Backend Phases 1-6 (Models, Routes, Controllers, Services, Middleware)
                    |
                    v
Backend Integration Agent (Phase 7)
    - Reads all backend artifacts
    - Generates API_CONTRACT.json
    - Creates FRONTEND_API_INTEGRATION.json with:
        * API client functions
        * Type definitions for frontend
        * Authentication helpers
        * Error handling utilities
                    |
                    v
Frontend Coding Agent
    - Receives API_CONTRACT.json
    - Receives FRONTEND_API_INTEGRATION.json
    - Generates frontend components that call backend APIs
    - Implements proper error handling and loading states
```

The Frontend Coding Agent then consumes these integration artifacts to generate frontend code that properly communicates with the backend, including:
- API service modules with typed request/response handling
- Authentication state management
- Error boundary components
- Loading state indicators

### Phase-Wise Implementation

The Planner Agent creates a detailed phase-wise implementation plan that guides the coding agents:

**Phase 1: Project Setup & Configuration**
- Create directory structure
- Initialize package.json/requirements.txt
- Configure build tools and linting

**Phase 2: Database Setup & Models**
- Create database schema
- Define models/entities
- Set up migrations

**Phase 3-6: Backend Development**
- Core infrastructure
- Data access layer
- Routes and controllers
- Business logic

**Phase 7-13: Frontend Development**
- Project setup
- Layout and navigation
- Core components
- Feature pages
- State management
- Forms and validation
- Data display

**Phase 14-15: Integration & Deployment**
- End-to-end testing
- Deployment preparation

---

## Installation

### Prerequisites

Before installing MUMMY, ensure you have:

- **Python 3.9+**: Required for running the application
- **pip**: Python package manager
- **API Keys**: At least one AI provider API key

Supported AI providers:
- Anthropic (Claude)
- OpenAI (GPT-4)
- NVIDIA (Nemotron)
- OpenRouter (Multiple models)

### Install from Source

```bash
# Clone the repository
git clone https://github.com/mummy-dev/mummy.git
cd mummy

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Linux/macOS:
source venv/bin/activate
# On Windows:
venv\Scripts\activate

# Install the package
pip install -e .

# Install development dependencies (optional)
pip install -e ".[dev]"
```

### Configuration

1. **Copy the example environment file:**
```bash
cp mummy/.env.example mummy/.env
```

2. **Add your API keys to `.env`:**
```env
# AI Provider API Keys (at least one required)
ANTHROPIC_API_KEY=sk-ant-xxxxx
OPENAI_API_KEY=sk-xxxxx
NVIDIA_API_KEY=nvapi-xxxxx
OPENROUTER_API_KEY=sk-or-xxxxx
```

3. **Configure agents in [`config.yaml`](mummy/config.yaml):**
```yaml
agents:
  planner:
    provider: "openrouter"
    model: "openrouter/aurora-alpha"
    max_tokens: 4000
    temperature: 0.2
  
  frontend_coding:
    provider: "nvidia"
    model: "qwen/qwen3-coder-480b-a35b-instruct"
    max_tokens: 16384
    temperature: 0.7
```

4. **Adjust system settings (optional):**
```yaml
system:
  max_fix_iterations: 3
  confidence_threshold: 0.7
  timeout_per_phase: 600
```

---

## Quick Start

### Create a New Project

The basic command to create a new project:

```bash
mummy create my-app -p "Build a React todo app with authentication"
```

**Options:**
- `--prompt, -p`: Natural language project description (required)
- `--output, -o`: Output directory (default: current directory)
- `--template, -t`: Pre-approved starter template
- `--frontend-template, -ft`: Frontend template for fullstack projects
- `--backend-template, -bt`: Backend template for fullstack projects

**Examples:**

```bash
# Simple frontend project
mummy create my-portfolio -p "Create a personal portfolio website with contact form"

# With specific template
mummy create my-dashboard -p "Create an analytics dashboard" -t react-typescript

# Fullstack project with templates
mummy create my-saas -p "Build a SaaS application with user management" \
    --frontend-template react-typescript \
    --backend-template nestjs

# Backend-only project
mummy create my-api -p "Create a REST API for task management" -t nestjs
```

### Resume Interrupted Work

If a workflow is interrupted, resume from the last checkpoint:

```bash
mummy resume ./my-app
```

The system will:
1. Load the checkpoint file
2. Restore the workflow state
3. Continue from the last successful phase
4. Skip already completed phases

### List Available Templates

View all available starter templates:

```bash
mummy templates
```

Output shows template name, type, framework, and features for each template.

### Check System Status

Check the status of a project:

```bash
mummy status ./my-app
```

This displays:
- Current workflow state
- Completed phases
- Confidence scores
- Any errors or warnings

---

## Documentation

### Project Structure

```
mummy/
|-- __init__.py              # Package initialization with V1/V2 imports
|-- cli.py                   # Command-line interface (Click-based)
|-- workflow_manager.py      # V1 workflow orchestration
|-- artifact_manager.py      # V1 artifact management
|-- ai_interface.py          # V1 AI abstraction layer
|-- skills_manager.py        # V1 skills management
|-- design_scraper.py        # Design inspiration scraper (26+ sources)
|-- config.yaml              # Main configuration file
|-- config_v2.yaml           # V2 configuration
|-- pyproject.toml           # Package metadata and dependencies
|-- core/                    # V2 implementations (recommended)
|   |-- __init__.py
|   |-- types.py             # Type definitions (WorkflowState, AgentName, etc.)
|   |-- workflow.py          # V2 workflow engine with async support
|   |-- artifact_manager_v2.py  # V2 artifact management
|   |-- ai_interface_v2.py   # V2 AI abstraction with rate limiting
|   |-- skills_manager_v2.py # V2 skills management
|   |-- cache.py             # Caching system for performance
|   |-- logging.py           # Structured logging utilities
|   |-- template_manager.py  # Template management and composition
|   |-- validation_gates.py  # Quality validation gates
|   |-- confidence_scorer.py # Quality scoring system
|   |-- incremental_frontend.py  # File-by-file generation
|   |-- templates/           # Starter templates directory
|       |-- react-typescript-starter/
|       |-- nestjs-starter/
|       |-- ...
|-- agents/                  # Agent prompt templates
|   |-- planner_prompt.txt
|   |-- architecture_prompt.txt
|   |-- frontend_coding_prompt.txt
|   |-- backend_coding_prompt.txt
|   |-- testing_prompt.txt
|   |-- ...
|-- tests/                   # Test suite
    |-- test_workflow.py
    |-- test_artifact_manager.py
    |-- ...
```

### Configuration Reference

#### System Settings

```yaml
system:
  # Maximum iterations for bug fix loop
  max_fix_iterations: 3
  
  # Quality threshold (0.0-1.0)
  confidence_threshold: 0.7
  
  # Timeout per phase in seconds
  timeout_per_phase: 600
  
  # Maximum retries per phase
  max_phase_retries: 2
  
  # Delay between retries in seconds
  phase_retry_delay: 5
  
  # Multi-phase generation for large projects
  use_multi_phase_frontend: true
  use_multi_phase_backend: true
  use_multi_phase_testing: true
  
  # Incremental file-by-file generation
  use_incremental_frontend: false
  
  # Progressive validation
  use_progressive_validation: true
  
  # Parallel page generation
  use_parallel_pages: true
  
  # Code review phase
  use_code_review: true
```

#### Agent Configuration

Each agent can be configured independently:

```yaml
agents:
  planner:
    provider: "openrouter"           # AI provider
    model: "openrouter/aurora-alpha" # Model identifier
    max_tokens: 4000                 # Maximum output tokens
    temperature: 0.2                 # Sampling temperature (0.0-1.0)
  
  frontend_coding:
    provider: "nvidia"
    model: "qwen/qwen3-coder-480b-a35b-instruct"
    max_tokens: 16384
    temperature: 0.7
```

### Validation Gates

MUMMY enforces quality through validation gates at each phase:

```yaml
validation:
  planning:
    required_artifacts:
      - "planning/PROJECT_PLAN.md"
    checks:
      - "has_requirements"
      - "has_scope"
  
  architecture:
    required_artifacts:
      - "architecture/ARCHITECTURE.md"
      - "architecture/FROZEN.lock"
    checks:
      - "has_tech_stack"
      - "has_api_contracts"
      - "architecture_frozen"
  
  frontend_coding:
    required_artifacts:
      - "coding/FRONTEND_MANIFEST.json"
    checks:
      - "has_frontend_manifest"
      - "all_frontend_files_exist"
```

### Checkpoint and Recovery System

The checkpoint system enables workflow recovery:

**Checkpoint Structure:**
```json
{
  "state": "CODING",
  "confidence_history": [0.85, 0.87, 0.90],
  "timestamp": "2026-02-10T09:30:00",
  "project_root": "/path/to/project",
  "completed_phases": ["PLANNING", "ARCHITECTURE", "DESIGN_RESEARCH"]
}
```

**Recovery Process:**
1. User runs `mummy resume /project`
2. WorkflowManager loads CHECKPOINT.json
3. Restores current_state and confidence_history
4. Continues from saved state, skipping completed phases

---

## Supported Technologies

### Frontend Frameworks

| Framework | TypeScript | JavaScript | Notes |
|-----------|------------|------------|-------|
| React | Yes | Yes | Vite-based, Tailwind support |
| Next.js | Yes | Yes | App Router structure |
| Vue.js | Yes | Yes | Vue 3 Composition API |
| Angular | Yes | No | NgModule-based |
| Vanilla | N/A | Yes | HTML/CSS/JS |

### Backend Frameworks

| Framework | Language | Database ORM | Notes |
|-----------|----------|--------------|-------|
| NestJS | TypeScript | TypeORM/Prisma | Full-featured enterprise |
| Express | TypeScript/JS | Any | Flexible middleware |
| FastAPI | Python | SQLAlchemy | Async support |
| Fastify | TypeScript/JS | Any | High performance |

### Databases

- PostgreSQL (recommended for production)
- MongoDB (for document-based projects)
- MySQL (for legacy compatibility)
- SQLite (for development/testing)

### Styling Solutions

- **Tailwind CSS**: Utility-first, highly recommended
- **Bootstrap**: Component-based styling
- **Custom CSS**: CSS variables and modern features

---

## Development

### Running Tests

```bash
# Run all tests
pytest mummy/tests/ -v

# Run with coverage report
pytest mummy/tests/ -v --cov=mummy --cov-report=term-missing

# Run specific test file
pytest mummy/tests/test_workflow.py -v

# Run only unit tests
pytest mummy/tests/ -v -m "unit"

# Run integration tests
pytest mummy/tests/ -v -m "integration"
```

### Code Quality

```bash
# Format code with black
black mummy/

# Sort imports with isort
isort mummy/

# Lint with flake8
flake8 mummy/

# Type check with mypy
mypy mummy/ --ignore-missing-imports

# Run all quality checks with tox
tox
```

### Pre-commit Hooks

```bash
# Install pre-commit hooks
pre-commit install

# Run all hooks manually
pre-commit run --all-files

# Run specific hook
pre-commit run black --all-files
```

---

## Contributing

We welcome contributions! Please follow these guidelines:

### Getting Started

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/amazing-feature`
3. Make your changes with tests
4. Commit: `git commit -m 'Add amazing feature'`
5. Push: `git push origin feature/amazing-feature`
6. Open a Pull Request

### Adding New Agents

1. Create prompt template: `agents/{agent}_prompt.txt`
2. Add phase to `WorkflowState` enum in [`core/types.py`](mummy/core/types.py)
3. Implement `_execute_{agent}()` method in workflow manager
4. Add state transition logic
5. Update configuration files
6. Add tests

### Adding New Skills

1. Create skill directory: `.agent/skills/skills/{skill-name}/`
2. Add `SKILL.md` with detailed instructions
3. Update `skills_config.yaml` with base skill mapping
4. Add to contextual patterns if technology-specific
5. Test with relevant projects

### Adding New Templates

1. Create template directory: `core/templates/{template-name}/`
2. Add `template.json` with metadata
3. Include all necessary files (package.json, configs, source structure)
4. Update TemplateType enum
5. Test template generation

---

## License

This project is licensed under the MIT License - see the [LICENSE](mummy/LICENSE) file for details.

```
MIT License

Copyright (c) 2026 MUMMY Team

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.
```

---

## Acknowledgments

- **AI Models**: Built with cutting-edge models from Anthropic (Claude), OpenAI (GPT-4), NVIDIA (Nemotron/Qwen), and OpenRouter
- **Design Inspiration**: Scraped from Dribbble, Behance, Awwwards, CSS Design Awards, and 22+ other design sources
- **Template Structures**: Inspired by industry best practices and production-proven patterns
- **Open Source Community**: Built on the shoulders of Python, Click, Rich, Pydantic, and many other excellent libraries

---

<div align="center">

**[Back to Top](#mummy---multi-agent-autonomous-software-factory)**

Made with passion by the MUMMY Team

</div>
