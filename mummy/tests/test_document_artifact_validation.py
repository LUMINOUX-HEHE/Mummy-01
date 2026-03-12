import threading
import re
from pathlib import Path
from unittest.mock import MagicMock

from mummy.workflow_manager import WorkflowManager


class DummyArtifactManager:
    def __init__(self, project_root: Path):
        self.artifacts_path = project_root / ".artifacts"
        self.artifacts_path.mkdir(parents=True, exist_ok=True)

    def write_artifact(self, path: str, content: str):
        full_path = self.artifacts_path / path
        full_path.parent.mkdir(parents=True, exist_ok=True)
        full_path.write_text(content, encoding="utf-8")

    def read_artifact(self, path: str) -> str:
        return (self.artifacts_path / path).read_text(encoding="utf-8")

    def artifact_exists(self, path: str) -> bool:
        return (self.artifacts_path / path).exists()


def make_manager(project_root: Path, sample_config: dict, ai_interface: MagicMock) -> WorkflowManager:
    manager = WorkflowManager.__new__(WorkflowManager)
    manager.project_root = project_root
    manager.config = sample_config
    manager.timeout_per_phase = 30
    manager.ai_interface = ai_interface
    manager.artifact_manager = DummyArtifactManager(project_root)
    manager.skills_manager = MagicMock()
    manager.skills_manager.get_agent_skills.return_value = ""
    manager._cancelled = False
    manager._cancellation_lock = threading.Lock()
    return manager


def test_planner_retries_placeholder_output(temp_project_root, sample_config):
    invalid_plan = """# Project Plan

## 1. Project Summary
- [Brief description]

## 4. Phase Plan
### Phase 1: Setup
[Copy the phase instructions from above]
"""
    valid_plan = """# Project Plan

## 1. Project Summary
- Enterprise collaboration platform for organizations, projects, and task execution.

## 2. Technical Strategy
- Frontend: React + TypeScript
- Backend: NestJS + TypeScript
- Data: PostgreSQL + Redis

## 3. Delivery Principles
- Preserve tenant isolation across every module.
- Build shared contracts before feature implementation.

## 4. Phase Plan
### Phase 1: Foundation
**Objective**
- Establish repo structure and shared configuration.

**Scope**
- Workspace setup, linting, env files, Docker, CI.

**Deliverables**
- Root configs, package manifests, local dev orchestration.

**Dependencies**
- None.

**Exit Criteria**
- Project installs and starts in development mode.

### Phase 2: Identity and Tenancy
**Objective**
- Implement auth, organizations, teams, and RBAC.

**Scope**
- OAuth, sessions, roles, tenant scoping.

**Deliverables**
- Auth module, org models, role guards, tenant middleware.

**Dependencies**
- Phase 1.

**Exit Criteria**
- Tenant-aware auth flows work end to end.

### Phase 3: Core Work Management
**Objective**
- Build projects, tasks, boards, and dependencies.

**Scope**
- CRUD, boards, timelines, comments, attachments.

**Deliverables**
- Domain modules, APIs, core UI views.

**Dependencies**
- Phase 2.

**Exit Criteria**
- Users can manage project and task workflows.

### Phase 4: Quality and Release
**Objective**
- Harden, test, and prepare the platform for release.

**Scope**
- Validation, testing, observability, deployment.

**Deliverables**
- Test suites, release docs, runtime checks.

**Dependencies**
- Phases 1 through 3.

**Exit Criteria**
- Critical flows are covered and deployment is documented.

## 5. Critical Path
- Shared contracts, tenant-aware auth, and task domain integrity are blocking dependencies.

## 6. Launch Readiness Checklist
- Security, tests, accessibility, docs, and deployment configuration are complete.
"""
    ai_interface = MagicMock()
    ai_interface.call_model.side_effect = [
        {"content": invalid_plan, "usage": {}},
        {"content": valid_plan, "usage": {}},
    ]
    manager = make_manager(temp_project_root, sample_config, ai_interface)

    response = manager.invoke_agent("planner", {"prompt": "Build an enterprise PM platform"})

    saved = manager.artifact_manager.read_artifact("planning/PROJECT_PLAN.md")
    assert ai_interface.call_model.call_count == 2
    assert "[Copy the phase instructions from above]" not in saved
    assert "### Phase 4: Quality and Release" in saved
    assert response["content"] == saved


def test_architecture_validator_flags_truncated_or_corrupted_output(temp_project_root, sample_config):
    ai_interface = MagicMock()
    manager = make_manager(temp_project_root, sample_config, ai_interface)

    invalid_architecture = """# System Architecture

## 1. Executive Summary
- Platform overview

## 2. Architecture Decisions
- ADR-001: Use modular monolith

## 3. System Topology
â”Œ
"""
    errors = manager._validate_document_artifact("architecture", invalid_architecture)

    assert errors
    assert any("mojibake" in error or "missing required section" in error for error in errors)


def test_architecture_validator_requires_diagrams_and_flow_detail(temp_project_root, sample_config):
    ai_interface = MagicMock()
    manager = make_manager(temp_project_root, sample_config, ai_interface)

    shallow_architecture = """# System Architecture

## 1. Executive Summary
- Enterprise project management platform for organizations, teams, and projects.

## 2. Architecture Decisions
- Decision: Use React, Node.js, PostgreSQL, and Redis.
- Context: The system needs a modern full-stack architecture.
- Chosen approach: Build a modular web application with realtime collaboration.
- Trade-offs: Simpler operations than microservices, but still enough scalability for growth.
- Rejected alternatives: A fully distributed microservice platform.

## 3. System Topology
- Browser clients call an API and a websocket service.
- Redis is used for caching and jobs.
- PostgreSQL stores application data.

## 4. Bounded Contexts and Core Modules
- Identity
- Projects
- Tasks
- Notifications

## 5. Frontend Architecture
- React SPA with authenticated routes.

## 6. Backend Architecture
- API server plus workers.

## 7. Data Architecture
- PostgreSQL for relational data.

## 8. API and Realtime Contracts
- REST endpoints and websocket updates.

## 9. Security Architecture
- OAuth, RBAC, and audit logging.

## 10. Reliability, Observability, and Operations
- Logs, metrics, tracing, backups.

## 11. Scalability and Performance
- Redis cache, background jobs, and search.

## 12. Implementation Notes for Coding Agents
- Build frontend, backend, and worker modules.
"""
    errors = manager._validate_document_artifact("architecture", shallow_architecture)

    assert errors
    assert any("product understanding" in error for error in errors)
    assert any("background research" in error for error in errors)
    assert any("mermaid diagrams" in error for error in errors)
    assert any("deployment topology" in error for error in errors)
    assert any("tenant isolation model" in error for error in errors)
    assert any("file creation plan" in error for error in errors)
    assert any("repository tree" in error for error in errors)


def test_architecture_validator_accepts_detailed_mermaid_architecture(temp_project_root, sample_config):
    ai_interface = MagicMock()
    manager = make_manager(temp_project_root, sample_config, ai_interface)

    detailed_architecture = """# System Architecture

## 1. Executive Summary
- System purpose: Deliver a multi-tenant enterprise project management and collaboration platform for organizations with portfolio planning, task execution, chat, analytics, notifications, and billing.
- Architecture style: Modular monolith API with explicit domain modules, a dedicated realtime gateway, and event-driven background workers.
- Major technical decisions: React plus TypeScript web client, Node.js plus Express API, BullMQ workers, PostgreSQL for transactional data, Redis for cache and queue infrastructure, Elasticsearch for search, and object storage abstraction for local, S3, and GCS deployments.
- Key quality attributes: Tenant isolation, auditability, predictable scaling, low-latency collaboration, operability, and generated-code friendliness.

## 2. Architecture Decisions
### ADR-001: Modular monolith over fine-grained microservices
- Decision: Keep the write path in one deployable API codebase with strict domain modules.
- Context: The generated codebase must stay coherent while still handling enterprise scope.
- Chosen approach: Use module boundaries, domain events, and background workers instead of network-chatter between many services.
- Trade-offs: Simpler transactions and local refactors, but a larger codebase that needs discipline.
- Rejected alternatives: Early microservices and a frontend-only architecture.

### ADR-002: Shared application database with enterprise option for dedicated tenant deployment
- Decision: Use a shared PostgreSQL cluster with tenant_id partitioning for standard tenants and support dedicated database deployment for regulated enterprise customers.
- Context: The platform needs strong tenant isolation without making the default SaaS footprint too expensive.
- Chosen approach: Separate control-plane identity data from tenant-scoped work-management data and make dedicated deployments a provisioning option.
- Trade-offs: Application-layer enforcement is mandatory, but operations stay practical for most tenants.
- Rejected alternatives: One database per tenant for every customer and an unscoped shared schema.

### ADR-003: REST for command workflows and GraphQL for analytics-heavy reads
- Decision: Use REST for writes and operational CRUD, and GraphQL for cross-module dashboard queries.
- Context: Task updates require strong validation while dashboards need flexible read composition.
- Chosen approach: Keep write-side contracts stable and expose curated GraphQL read models for analytics and composite views.
- Trade-offs: Two API surfaces must be maintained, but each serves a clear purpose.
- Rejected alternatives: GraphQL-only or REST-only architecture.

### ADR-004: Realtime collaboration via websocket gateway plus event fan-out
- Decision: Route chat, board presence, typing indicators, and task update broadcasts through a websocket gateway backed by Redis pub-sub.
- Context: The product includes realtime chat, notifications, and collaborative boards.
- Chosen approach: API commits state, publishes domain events, workers enrich side effects, and the gateway fan-outs tenant-scoped messages.
- Trade-offs: More moving parts than polling, but much better UX for active teams.
- Rejected alternatives: Polling or server-sent events for every realtime feature.

### ADR-005: Outbox-driven background jobs for notifications, exports, indexing, and digests
- Decision: Use transactional outbox records and BullMQ workers for all async side effects.
- Context: Notifications, webhook delivery, report export, search indexing, and file processing must be reliable.
- Chosen approach: Persist domain mutations and outbox rows in one transaction, then dispatch workers from the queue.
- Trade-offs: More infrastructure and worker code, but retries and idempotency become manageable.
- Rejected alternatives: Inline side effects inside request handlers.

## 3. System Topology
### Context Diagram
```mermaid
flowchart LR
    Browser[Web App]
    Api[API Service]
    Gateway[Realtime Gateway]
    Worker[Worker Service]
    Postgres[(PostgreSQL)]
    Redis[(Redis)]
    Search[(Elasticsearch)]
    Storage[(Object Storage)]
    IdP[OAuth and SSO Providers]
    Mail[Email and Push Providers]
    Stripe[Stripe]
    Browser --> Api
    Browser --> Gateway
    Api --> Postgres
    Api --> Redis
    Api --> Search
    Api --> Storage
    Api --> IdP
    Api --> Stripe
    Worker --> Redis
    Worker --> Postgres
    Worker --> Search
    Worker --> Storage
    Worker --> Mail
    Redis --> Gateway
```

### Deployment Topology
```mermaid
flowchart TB
    subgraph Edge
        CDN[CDN and WAF]
        Web[React Web App]
    end
    subgraph App
        LB[Load Balancer]
        ApiA[API Pod A]
        ApiB[API Pod B]
        GwA[Gateway Pod A]
        GwB[Gateway Pod B]
        WorkerA[Worker Pod A]
        WorkerB[Worker Pod B]
    end
    subgraph Data
        Pg[(PostgreSQL Primary plus Replica)]
        Cache[(Redis Cache plus Queue)]
        Es[(Elasticsearch)]
        Obj[(S3 or GCS)]
    end
    CDN --> Web
    CDN --> LB
    LB --> ApiA
    LB --> ApiB
    LB --> GwA
    LB --> GwB
    ApiA --> Pg
    ApiB --> Pg
    ApiA --> Cache
    ApiB --> Cache
    GwA --> Cache
    GwB --> Cache
    WorkerA --> Cache
    WorkerB --> Cache
    WorkerA --> Pg
    WorkerB --> Pg
    WorkerA --> Es
    WorkerB --> Obj
```

### Request Flow
- Browser requests pass through CDN and WAF, then hit the API service with a tenant slug, bearer token, and correlation ID.
- The API resolves the tenant, loads membership and RBAC grants, validates the command, executes the domain transaction, and writes an outbox event before returning.
- Read-heavy dashboard surfaces prefer pre-aggregated tables and GraphQL resolvers so the UI does not compose cross-domain joins client-side.

### Event Flow
- Outbox rows are enqueued to BullMQ for notification fan-out, search indexing, report generation, digest scheduling, and webhook delivery.
- Realtime events are published to Redis channels keyed by tenant and project so all gateway instances can broadcast consistent updates.
- Failed background jobs use exponential backoff, dedupe keys, and dead-letter queues for manual replay.

## 4. Bounded Contexts and Core Modules
| Context | Responsibilities | Owned Data | Public Interfaces | Events |
| --- | --- | --- | --- | --- |
| Identity and Access | Accounts, sessions, OAuth, SSO, memberships, roles | users, identities, org_memberships, api_keys | auth REST, admin REST | user.provisioned, membership.changed |
| Project Planning | Projects, workflows, milestones, sprints, templates | projects, workflows, milestones, sprints | project REST, project GraphQL | project.created, sprint.closed |
| Work Execution | Tasks, boards, subtasks, dependencies, timers, attachments | tasks, board_columns, task_dependencies, time_entries | task REST, board websocket | task.updated, task.moved |
| Collaboration | Comments, mentions, channels, direct messages, calls signaling | comments, chat_channels, messages, message_reads | chat REST, websocket gateway | comment.created, message.sent |
| Analytics and Reporting | Metrics, burndown, velocity, exports, saved reports | metric_snapshots, report_definitions, report_runs | analytics GraphQL, export REST | report.requested, metric.snapshot_ready |
| Notifications and Integrations | In-app alerts, email, push, Slack, Teams | notifications, notification_preferences, webhooks | notification REST, worker jobs | notification.queued, webhook.delivered |
| Billing and Tenant Admin | Plans, subscriptions, branding, audit review | subscriptions, invoices, audit_logs, org_settings | admin REST, billing webhook | subscription.updated, audit.recorded |

Interaction rules:
- Only the owning context writes its tables directly.
- Cross-context coordination uses service interfaces on the write path and events on the async path.
- Search documents and analytics snapshots are derived read models, not source-of-truth records.

## 5. Frontend Architecture
- Application structure: React feature folders split into app shell, identity, admin, projects, tasks, chat, notifications, analytics, and shared UI primitives.
- Routing and layout strategy: Public auth routes, tenant-scoped authenticated routes, project-scoped nested routes, and admin-only settings routes.
- State management approach: Server state via query cache, local collaborative state for board drag interactions, and websocket-driven invalidation for live updates.
- Data fetching approach: REST mutations for commands, GraphQL for dashboard reads, optimistic UI for board moves, and resumable uploads for attachments.
- Realtime UI considerations if applicable: Presence badges, typing indicators, live board updates, unread counts, and notification toasts all subscribe through tenant-scoped websocket channels.
- Permission-aware rendering: The route loader resolves tenant membership and feature flags before rendering protected surfaces so hidden actions stay consistent with backend enforcement.

## 6. Backend Architecture
- Service structure: One API service for command and query endpoints, one websocket gateway for realtime sessions and WebRTC signaling, and one worker service for asynchronous jobs.
- Module boundaries: auth, tenants, teams, projects, workflows, tasks, comments, attachments, chat, notifications, analytics, reporting, billing, admin, audit, and platform.
- API approach: REST controllers perform validation and authorization for writes, GraphQL resolvers assemble read models, and both share domain services and repositories.
- Background jobs: indexing, digests, reminder delivery, export generation, file preview extraction, webhook delivery, and billing reconciliation run in BullMQ workers.
- Integration patterns: provider adapters isolate Google, GitHub, Microsoft, SAML, Stripe, SMTP, push, Slack, Teams, S3, and GCS specifics from the domain layer.
- Transactional boundaries: every write command performs membership lookup, RBAC evaluation, domain validation, persistence, outbox write, and audit recording in one unit of work.

## 7. Data Architecture
- Primary data stores: PostgreSQL for transactional truth, Redis for cache and queues, Elasticsearch for full-text search, and object storage for binary files and exported reports.

### Core Entities and Relationships
- Organization owns teams, projects, members, billing settings, audit policies, and branding configuration.
- Project owns workflows, board columns, milestones, sprints, reports, and channels.
- Task belongs to one project and one workflow stage, can have many assignees, subtasks, dependencies, comments, time entries, labels, and attachments.
- Notification targets a user and optionally references a project, task, message, or report run.
- Audit log captures actor, tenant, resource type, resource ID, action, before state hash, after state hash, and correlation ID.

- Important indexes and query patterns: compound indexes on tenant_id plus project_id plus updated_at, task dependency lookups by blocking_task_id, unread notifications by user_id plus read_at, and message timelines by channel_id plus created_at.
- Consistency: transactional commands stay strongly consistent in PostgreSQL, while search documents, analytics snapshots, and digests are eventually consistent through workers.
- Retention and archival: soft-delete operational records, archive closed projects and old messages to colder storage, and keep audit logs on stricter retention schedules than chat content.

## 8. API and Realtime Contracts
- Main REST surface areas: `/auth`, `/tenants`, `/teams`, `/projects`, `/workflows`, `/tasks`, `/comments`, `/attachments`, `/chat`, `/notifications`, `/reports`, `/billing`, and `/admin`.
- GraphQL surface areas: portfolio dashboard, workload heatmaps, burndown and burnup widgets, velocity metrics, cross-project task search, and report builder previews.
- Websocket channels if applicable: tenant presence channel, project board channel, channel-chat stream, direct-message stream, notification stream, and call-signaling stream.
- Auth, pagination, filtering, and versioning expectations: bearer auth with refresh rotation, cursor pagination for messages and notifications, filter objects for task lists, and `/api/v1` versioning for REST.
- Representative event names: `task.updated`, `task.reminder_due`, `message.sent`, `notification.created`, `report.generated`, and `subscription.updated`.
- Payload ownership rules: only owning modules define canonical event payloads, and downstream consumers may enrich but must not redefine source fields.

### Critical User Workflow
```mermaid
sequenceDiagram
    participant U as User
    participant W as Web App
    participant A as API
    participant DB as PostgreSQL
    participant R as Redis
    participant G as Gateway
    U->>W: Move task to Done
    W->>A: PATCH /tasks/{id}/status
    A->>A: Resolve tenant and RBAC
    A->>DB: Update task and insert outbox event
    DB-->>A: Commit
    A->>R: Publish task.updated
    A-->>W: 200 with new task snapshot
    R->>G: Fan-out event
    G-->>W: Realtime board update
```

## 9. Security Architecture
- Authentication: OAuth2 for Google, GitHub, and Microsoft, password-based login for fallback, email verification, reset flows, and enterprise SAML SSO for configured tenants.
- Authorization: RBAC with tenant roles, team roles, project roles, capability checks, and field-level restrictions for billing and admin data.

### Tenant Isolation Model
- Control-plane identity records are global, but operational data is tenant-scoped through tenant_id and membership checks on every command and query.
- Object storage keys are prefixed by tenant and project, signed URLs are short-lived, and attachment access is revalidated per request.
- Enterprise premium tenants can be provisioned onto isolated database and storage stacks without changing application code.

- Secrets and key management: environment-injected secrets for local use, managed secret store in deployed environments, rotated API keys, and provider-specific signing secrets for webhooks.
- Audit logging: every privileged write records actor, tenant, permission evaluated, changed resource, and correlation ID.
- Rate limiting and abuse protection: per-IP auth throttles, per-tenant API quotas, webhook signature validation, upload scanning, and search query guardrails.

## 10. Reliability, Observability, and Operations
- Logging: structured JSON logs with request IDs, tenant IDs, user IDs when available, and job IDs for worker traces.
- Metrics: latency, error rate, queue lag, websocket connection count, export duration, search indexing lag, and tenant-scoped active users.
- Tracing: request-to-job distributed traces across API, workers, and gateway publish paths.
- Health checks: liveness for process health, readiness for dependency reachability, and deep checks for queue and search health on admin surfaces.
- Backup and recovery: daily full backups, point-in-time recovery for PostgreSQL, object storage versioning, and tested restore drills.
- Deployment environments: local, preview, staging, and production with environment-specific OAuth callbacks, secrets, and queue namespaces.
- Disaster recovery: document target recovery point and recovery time objectives, automate failover runbooks, and keep dead-letter replay tooling available to operators.

## 11. Scalability and Performance
- Expected load profile: interactive task and chat traffic during work hours, report exports in bursts near sprint close, and reminder fan-out around local business-day boundaries.
- Caching strategy: Redis caches tenant membership, project summaries, dashboard fragments, and feature-flag evaluations with short TTL plus explicit invalidation on writes.
- Async processing: digests, exports, search sync, webhook delivery, preview generation, and analytics rollups stay off the request path.
- Search strategy: Elasticsearch indexes tasks, comments, messages, attachments metadata, and saved reports with tenant filters embedded in every query.
- File delivery strategy: signed object-storage URLs, CDN caching for immutable assets, and background preview generation for images and common documents.
- Hotspots and mitigation: board updates use optimistic UI plus narrow websocket payloads, analytics use precomputed snapshots, and message history uses cursor pagination to avoid deep offsets.

## 12. Implementation Notes for Coding Agents
- Critical file or module groups expected in the codebase: `frontend/src/app`, `frontend/src/features/*`, `backend/src/modules/*`, `backend/src/realtime/*`, `backend/src/jobs/*`, `backend/src/shared/*`, and migration plus seed folders.
- Cross-cutting constraints the coding agents must preserve: every tenant-scoped query needs tenant filters, every mutating endpoint needs RBAC and audit logging, and every async side effect should originate from a durable outbox or queue message.
- Non-negotiable implementation priorities: tenant safety first, then correctness of task workflow rules, then realtime consistency, then analytics completeness.
- Repo shape: frontend and backend live in separate top-level apps with shared TypeScript contracts for DTOs, permissions, and event names.
- Sequencing guidance: build identity and tenancy first, then projects and tasks, then notifications and chat, then analytics and billing integrations.
- Must not violate rules: do not let GraphQL bypass authorization, do not let workers write cross-tenant data, do not let websocket handlers trust client-supplied tenant IDs, and do not couple reporting tables back into transactional write paths.
"""
    detail_prefix = """## 0.1 Product Understanding
### 0.1.1 Core Product Vision
- Build a multi-tenant enterprise project management and collaboration platform for organizations that need planning, execution, communication, analytics, and administration in one system.

### 0.1.2 Functional Requirements
- Support organizations, teams, RBAC, projects, workflows, tasks, comments, attachments, chat, notifications, analytics, billing, and admin controls.

### 0.1.3 Non-Functional Requirements
- Preserve tenant isolation, support realtime collaboration, keep operational observability, maintain accessibility, and scale predictable workloads without architectural drift.

### 0.1.4 Implicit Requirements and Architectural Assumptions
- The system needs durable async processing, search indexing, auditability, file preview pipelines, and deployment environments that separate local, staging, and production concerns.

## 0.2 Background Research
### 0.2.1 Technology Research
- React and TypeScript fit the interactive frontend, Node.js fits the shared language strategy, PostgreSQL handles transactional integrity, Redis supports cache and queues, and Elasticsearch handles search.

### 0.2.2 Architecture Pattern Research
- A modular monolith with workers fits a generated codebase better than early microservices while still preserving clean boundaries and extraction paths.

### 0.2.3 Verified Technology Versions and Tools
| Technology | Version | Purpose | Source |
| --- | --- | --- | --- |
| React | 19.x | Web UI | planning context |
| Node.js | 20.x LTS | Runtime | planning context |
| PostgreSQL | 16+ | Primary datastore | planning context |
| Redis | 7+ | Cache and queue backbone | planning context |
| Elasticsearch | 8+ | Full-text search | planning context |

## 0.3 Technical Architecture Design
"""
    detail_suffix = """

## 0.4 Delivery and Risk Model
### 0.4.1 Key Risks and Mitigations
- Risk: Realtime fan-out can become noisy during large board operations. Mitigation: narrow payloads, tenant-scoped channels, and optimistic UI reconciliation.
- Risk: Search and analytics lag can confuse users. Mitigation: expose eventual-consistency boundaries and track queue lag with alerts.
- Risk: Enterprise tenant isolation can drift if new modules bypass shared guards. Mitigation: central tenant middleware, test fixtures, and audit sampling.

### 0.4.2 Out of Scope and Deferred Concerns
- Native mobile apps, offline-first sync, marketplace plugins, and multi-region active-active deployments are deferred until the core SaaS workflow is stable.

## 0.5 Deliverable Mapping
### 0.5.1 File Creation Plan
| File Path | Purpose | Priority |
| --- | --- | --- |
| `frontend/src/app` | Route groups, layouts, and app shell | High |
| `frontend/src/features` | Feature folders for auth, tasks, chat, analytics, and admin | High |
| `backend/src/modules` | Domain modules and API entry points | High |
| `backend/src/realtime` | Gateway handlers and websocket auth | High |
| `backend/src/jobs` | Queue processors, schedulers, and retries | High |
| `backend/prisma` | Schema, migrations, and seeds | High |
| `shared/contracts` | DTOs, permission enums, and event names | High |

#### Repository Tree
```text
/
|- frontend/
|  |- src/
|  |  |- app/
|  |  |  |- (dashboard)/
|  |  |  |  |- page.tsx
|  |  |- components/
|  |  |  |- project/
|  |  |  |  |- kanban-board.tsx
|  |- package.json
|- backend/
|  |- src/
|  |  |- modules/
|  |  |  |- auth/
|  |  |  |  |- auth.module.ts
|  |  |  |- project/
|  |  |  |  |- project.service.ts
|  |- prisma/
|  |  |- schema.prisma
|  |- package.json
|- shared/
|  |- contracts/
|  |  |- events.ts
|- tests/
|  |- e2e/
|  |  |- task.spec.ts
```

- The repository tree above is the source of truth for top-level package boundaries and representative module placement.

### 0.5.2 Implementation Phases
- Phase 1: identity, tenancy, and shared contracts.
- Phase 2: projects, workflows, and tasks.
- Phase 3: chat, notifications, and websocket flows.
- Phase 4: analytics, reporting, billing, and search indexing.
- Phase 5: observability, hardening, and release verification.

## 0.6 References
### 0.6.1 Technology Documentation Sources
- Planning context and requirements artifacts were used as the primary source for feature scope and stack fit.
- Framework and infrastructure version placeholders in this test fixture are documented as planning-context assumptions that should be verified in a live generation run.

## 0.7 Execution Patterns
### 0.7.1 Implementation Notes for Coding Agents
- Preserve tenant filters, RBAC enforcement, audit logging, and durable queue publication across all modules.

### 0.7.2 Quality Standards
- Require unit coverage for domain rules, integration coverage for tenant-aware APIs, websocket tests for realtime permissions, and end-to-end coverage for the critical task and chat flows.
"""
    detailed_architecture = detailed_architecture.replace(
        "# System Architecture\n\n",
        "# System Architecture\n\n" + detail_prefix,
        1,
    )
    detailed_architecture = detailed_architecture.replace("## 1. Executive Summary", "### 0.3.1 Executive Summary", 1)
    detailed_architecture = detailed_architecture.replace("## 2. Architecture Decisions", "### 0.3.2 Architecture Decisions", 1)
    detailed_architecture = detailed_architecture.replace("## 3. System Topology", "### 0.3.3 System Topology", 1)
    detailed_architecture = detailed_architecture.replace("## 4. Bounded Contexts and Core Modules", "### 0.3.4 Bounded Contexts and Core Modules", 1)
    detailed_architecture = detailed_architecture.replace("## 5. Frontend Architecture", "### 0.3.5 Frontend Architecture", 1)
    detailed_architecture = detailed_architecture.replace("## 6. Backend Architecture", "### 0.3.6 Backend Architecture", 1)
    detailed_architecture = detailed_architecture.replace("## 7. Data Architecture", "### 0.3.7 Data Architecture", 1)
    detailed_architecture = detailed_architecture.replace("## 8. API and Realtime Contracts", "### 0.3.8 API and Realtime Contracts", 1)
    detailed_architecture = detailed_architecture.replace("## 9. Security Architecture", "### 0.3.9 Security Architecture", 1)
    detailed_architecture = detailed_architecture.replace("## 10. Reliability, Observability, and Operations", "### 0.3.10 Reliability, Observability, and Operations", 1)
    detailed_architecture = detailed_architecture.replace("## 11. Scalability and Performance", "### 0.3.11 Scalability and Performance", 1)
    detailed_architecture = detailed_architecture.replace("## 12. Implementation Notes for Coding Agents", "### 0.7.1 Implementation Notes for Coding Agents", 1)
    detailed_architecture = detailed_architecture + detail_suffix

    errors = manager._validate_document_artifact("architecture", detailed_architecture)

    assert errors == []


def test_architecture_validator_accepts_equivalent_tenant_isolation_wording(temp_project_root, sample_config):
    ai_interface = MagicMock()
    manager = make_manager(temp_project_root, sample_config, ai_interface)

    detailed_architecture = """# System Architecture

## 1. Executive Summary
- System purpose: Deliver a multi-tenant collaboration platform with strong tenant boundaries, auditability, and realtime coordination.
- Architecture style: Modular monolith API, websocket gateway, and background workers.
- Major technical decisions: React frontend, NestJS backend, PostgreSQL, Redis, Elasticsearch, and object storage.
- Key quality attributes: Security, scalability, reliability, and tenant-safe behavior.

## 2. Architecture Decisions
### ADR-001
- Decision: Use a modular backend with explicit domain boundaries.
- Context: The generated project must stay coherent.
- Chosen approach: Keep domains in one deployable app and use async jobs for side effects.
- Trade-offs: Easier transactions but a larger codebase.
- Rejected alternatives: Fine-grained microservices.

### ADR-002
- Decision: Use shared infrastructure with tenant-aware partitioning.
- Context: The platform needs cost efficiency and strong tenant safeguards.
- Chosen approach: Store tenant-scoped operational data with tenant_id and isolate enterprise tenants on dedicated stacks when needed.
- Trade-offs: Enforcement must stay consistent in every service path.
- Rejected alternatives: One database per tenant for all plans.

### ADR-003
- Decision: Split writes and analytics reads between REST and GraphQL.
- Context: Operational workflows and dashboards have different access patterns.
- Chosen approach: REST for commands, GraphQL for composed reads.
- Trade-offs: Two API surfaces.
- Rejected alternatives: REST-only.

### ADR-004
- Decision: Use websocket fan-out backed by Redis.
- Context: Boards, chat, and notifications need low-latency updates.
- Chosen approach: Publish tenant-scoped events through Redis and gateway nodes.
- Trade-offs: More moving parts than polling.
- Rejected alternatives: Polling-only realtime.

### ADR-005
- Decision: Run async work through an outbox and queue workers.
- Context: Notifications, indexing, and exports must be reliable.
- Chosen approach: Persist outbox rows and process them asynchronously.
- Trade-offs: Extra infrastructure.
- Rejected alternatives: Inline side effects.

## 3. System Topology
### Context Diagram
```mermaid
flowchart LR
    Web --> Api
    Api --> Pg
    Api --> Redis
    Api --> Search
    Worker --> Redis
    Worker --> Pg
```

### Deployment Topology
```mermaid
flowchart TB
    CDN --> Web
    LB --> ApiA
    LB --> ApiB
    ApiA --> Pg
    ApiB --> Redis
    Worker --> Search
```

### Request Flow
- Requests pass through edge controls, resolve the tenant, evaluate membership, validate the command, persist the change, and write outbox events.
- Read-heavy analytics use precomputed views so the frontend avoids expensive cross-domain composition on every request.

### Event Flow
- Workers consume outbox events for reminders, webhook delivery, search sync, analytics snapshots, and chat fan-out.
- Redis channels stay tenant-scoped so websocket nodes broadcast only to authorized subscribers.

## 4. Bounded Contexts and Core Modules
- Identity manages users, memberships, SSO, OAuth, and API keys.
- Work management owns projects, workflows, tasks, subtasks, dependencies, labels, and time tracking.
- Collaboration owns comments, mentions, messages, channels, and call signaling.
- Notifications owns inbox events, digests, push delivery, and webhook adapters.
- Billing and admin owns subscriptions, audit review, branding, and tenant settings.

## 5. Frontend Architecture
- Application structure: feature folders for auth, admin, projects, tasks, chat, analytics, and notifications.
- Routing and layout strategy: public routes, tenant-scoped protected routes, and project-scoped nested routes.
- State management approach: query cache plus websocket-driven invalidation.
- Data fetching approach: REST for commands and GraphQL for analytics.
- Realtime UI considerations if applicable: board presence, chat updates, and notification toasts.
- Permission-aware rendering: the shell resolves tenant membership before rendering protected actions.

## 6. Backend Architecture
- Service structure: API, gateway, and worker processes.
- Module boundaries: auth, tenants, projects, tasks, chat, notifications, analytics, billing, admin, and platform.
- API approach: validation and authorization at the edge, shared domain services underneath.
- Background processing: reminders, digests, exports, previews, indexing, and webhooks.
- Integration patterns: provider adapters for SSO, email, storage, billing, and collaboration webhooks.
- Transactional boundaries: write command, audit record, and outbox insert happen together.

## 7. Data Architecture
- Primary data stores: PostgreSQL, Redis, Elasticsearch, and object storage.

### Core Entities and Relationships
- Organization owns teams, projects, members, branding, billing settings, and audit policies.
- Project owns workflows, milestones, sprints, reports, channels, and board configuration.
- Task belongs to a project, workflow stage, labels, assignees, comments, dependencies, and attachments.
- Notification references a user and optional domain resources such as tasks, projects, reports, or messages.
- Audit entries capture actor, tenant, action, resource, and correlation metadata.

- Important indexes and query patterns: tenant_id plus project_id plus updated_at on work tables, unread notification lookups by user and read_at, and channel timelines by channel_id plus created_at.
- Consistency, retention, and archival considerations: transactional writes stay in PostgreSQL, read models are eventually consistent, and archived projects move to colder storage.

## 8. API and Realtime Contracts
- Main REST and GraphQL surface areas if applicable: auth, tenants, projects, workflows, tasks, chat, notifications, reports, billing, and admin.
- WebSocket or event channels if applicable: tenant presence, project updates, chat streams, direct messages, notification streams, and call signaling.
- Auth, pagination, filtering, and versioning expectations: bearer auth, cursor pagination, rich filters, and versioned REST routes.
- Include representative endpoint groups, websocket channels, event names, and payload ownership rules: task.updated, message.sent, notification.created, and report.generated stay owned by their source modules.
- State what is REST-write optimized versus GraphQL-read optimized: writes use REST and dashboards use GraphQL.

### Critical User Workflow
```mermaid
sequenceDiagram
    participant U as User
    participant W as Web
    participant A as API
    participant D as DB
    participant Q as Queue
    U->>W: Move task
    W->>A: PATCH task
    A->>D: Persist task and outbox
    A->>Q: Publish task.updated
    A-->>W: Updated task
```

## 9. Security Architecture
- Authentication: OAuth providers, password fallback, email verification, and enterprise SSO.
- Authorization: tenant RBAC, team roles, project roles, and scoped admin permissions.

### Tenant Isolation Strategy
- Every tenant-scoped table includes tenant_id and every command or query resolves membership before data access.
- Dedicated database deployment remains available for regulated enterprise customers without changing the domain model.
- Object storage paths, cache keys, websocket channels, and search filters stay tenant-scoped and never trust client-supplied tenant identifiers.

- Secrets and key management: managed secrets, rotated API keys, and signed webhook secrets.
- Audit logging: privileged changes record actor, tenant, permission decision, and correlation ID.
- Rate limiting and abuse protection: auth throttles, per-tenant quotas, webhook signature checks, and upload scanning.

## 10. Reliability, Observability, and Operations
- Logging: structured logs with request, tenant, and job IDs.
- Metrics: latency, error rate, queue lag, websocket connections, and indexing lag.
- Tracing: request-to-worker traces across synchronous and async paths.
- Health checks: liveness, readiness, queue health, and search health.
- Backup and recovery: point-in-time recovery, storage versioning, and restore drills.
- Deployment environments: local, preview, staging, and production.
- Include SLI or SLO-style thinking, alerting, failure handling, and disaster recovery expectations: error budget alerts, dead-letter monitoring, and failover runbooks.

## 11. Scalability and Performance
- Expected load profile: bursty collaboration traffic, export spikes, and notification fan-out windows.
- Caching strategy: Redis for memberships, summaries, dashboard fragments, and feature flags.
- Async processing: notifications, exports, previews, indexing, analytics rollups, and digests run off the request path.
- Search strategy: tenant-filtered Elasticsearch documents for tasks, comments, messages, and attachments.
- File delivery strategy: signed URLs, CDN caching, and background preview generation.
- Call out the known hotspots and how the architecture absorbs them: websocket fan-out stays narrow, dashboards use precomputed tables, and message history uses cursor pagination.

## 12. Implementation Notes for Coding Agents
- Critical file or module groups expected in the codebase: frontend features, backend modules, gateway handlers, workers, shared contracts, and migrations.
- Cross-cutting constraints the coding agents must preserve: tenant filters on every scoped query, RBAC plus audit logging on every mutation, and durable event publication.
- Non-negotiable implementation priorities: tenant safety, workflow correctness, realtime consistency, and observability.
- Include a concrete repo shape or folder map: separate frontend and backend apps with shared contracts.
- Include sequencing guidance for what must be built first: identity and tenancy before projects, tasks, and collaboration.
- Include explicit "must not violate" rules for future coding agents: never allow cross-tenant reads, never trust client tenant IDs, and never bypass authorization in GraphQL.
"""
    detail_prefix = """## 0.1 Product Understanding
### 0.1.1 Core Product Vision
- Deliver a tenant-safe collaboration platform with strong operational rigor and realtime coordination.

### 0.1.2 Functional Requirements
- Support users, memberships, projects, workflows, tasks, comments, chat, notifications, reporting, and tenant administration.

### 0.1.3 Non-Functional Requirements
- Protect tenant boundaries, preserve auditability, support observability, and keep generated implementation paths practical.

### 0.1.4 Implicit Requirements and Architectural Assumptions
- Background jobs, search indexing, storage isolation, and environment-aware deployment must exist even when not explicitly named in the brief.

## 0.2 Background Research
### 0.2.1 Technology Research
- The project benefits from a TypeScript-first stack with PostgreSQL, Redis, search infrastructure, and a websocket-capable backend.

### 0.2.2 Architecture Pattern Research
- A modular monolith plus workers gives better coherence than early microservices for generated codebases.

### 0.2.3 Verified Technology Versions and Tools
| Technology | Version | Purpose | Source |
| --- | --- | --- | --- |
| React | 19.x | UI | planning context |
| NestJS | 11.x | Backend framework | planning context |
| PostgreSQL | 16+ | Primary datastore | planning context |
| Redis | 7+ | Cache and queue | planning context |

## 0.3 Technical Architecture Design
"""
    detail_suffix = """

## 0.4 Delivery and Risk Model
### 0.4.1 Key Risks and Mitigations
- Risk: tenant drift through ad hoc modules. Mitigation: central authorization and tenant middleware.
- Risk: queue lag during spike windows. Mitigation: queue lag alerts, autoscaling workers, and dead-letter replay.

### 0.4.2 Out of Scope and Deferred Concerns
- Native apps, advanced automation marketplaces, and multi-region active-active replication are deferred.

## 0.5 Deliverable Mapping
### 0.5.1 File Creation Plan
- `frontend/src/features/*` for feature-isolated UI code.
- `backend/src/modules/*` for bounded contexts.
- `backend/src/jobs/*` for queue handlers and schedulers.
- `shared/contracts/*` for DTOs, permission enums, and event names.

#### Repository Tree
```text
/
|- frontend/
|  |- src/
|  |  |- features/
|  |  |  |- auth/
|  |  |  |  |- login-page.tsx
|  |  |  |- tasks/
|  |  |  |  |- task-board.tsx
|  |- package.json
|- backend/
|  |- src/
|  |  |- modules/
|  |  |  |- auth/
|  |  |  |  |- auth.module.ts
|  |  |  |- tasks/
|  |  |  |  |- tasks.service.ts
|  |- src/jobs/
|  |  |- notification.worker.ts
|  |- package.json
|- shared/
|  |- contracts/
|  |  |- permissions.ts
|- tests/
|  |- integration/
|  |  |- tasks.api.spec.ts
```

### 0.5.2 Implementation Phases
- Phase 1: auth, tenancy, shared contracts.
- Phase 2: projects, workflows, tasks.
- Phase 3: collaboration, notifications, and realtime.
- Phase 4: analytics, reporting, and billing.
- Phase 5: hardening, observability, and release verification.

## 0.6 References
### 0.6.1 Technology Documentation Sources
- This fixture uses planning-context assumptions for versions and stack selection; live runs should replace them with verified documentation links.

## 0.7 Execution Patterns
### 0.7.1 Implementation Notes for Coding Agents
- Preserve tenant filters, RBAC enforcement, audit logging, and durable event publication across every scoped module.

### 0.7.2 Quality Standards
- Unit, integration, websocket, and end-to-end tests must all preserve tenant-safe behavior and auditability guarantees.
"""
    detailed_architecture = detailed_architecture.replace(
        "# System Architecture\n\n",
        "# System Architecture\n\n" + detail_prefix,
        1,
    )
    detailed_architecture = detailed_architecture.replace("## 1. Executive Summary", "### 0.3.1 Executive Summary", 1)
    detailed_architecture = detailed_architecture.replace("## 2. Architecture Decisions", "### 0.3.2 Architecture Decisions", 1)
    detailed_architecture = detailed_architecture.replace("## 3. System Topology", "### 0.3.3 System Topology", 1)
    detailed_architecture = detailed_architecture.replace("## 4. Bounded Contexts and Core Modules", "### 0.3.4 Bounded Contexts and Core Modules", 1)
    detailed_architecture = detailed_architecture.replace("## 5. Frontend Architecture", "### 0.3.5 Frontend Architecture", 1)
    detailed_architecture = detailed_architecture.replace("## 6. Backend Architecture", "### 0.3.6 Backend Architecture", 1)
    detailed_architecture = detailed_architecture.replace("## 7. Data Architecture", "### 0.3.7 Data Architecture", 1)
    detailed_architecture = detailed_architecture.replace("## 8. API and Realtime Contracts", "### 0.3.8 API and Realtime Contracts", 1)
    detailed_architecture = detailed_architecture.replace("## 9. Security Architecture", "### 0.3.9 Security Architecture", 1)
    detailed_architecture = detailed_architecture.replace("## 10. Reliability, Observability, and Operations", "### 0.3.10 Reliability, Observability, and Operations", 1)
    detailed_architecture = detailed_architecture.replace("## 11. Scalability and Performance", "### 0.3.11 Scalability and Performance", 1)
    detailed_architecture = detailed_architecture.replace("## 12. Implementation Notes for Coding Agents", "### 0.7.1 Implementation Notes for Coding Agents", 1)
    detailed_architecture = detailed_architecture + detail_suffix

    errors = manager._validate_document_artifact("architecture", detailed_architecture)

    assert errors == []


def test_architecture_retry_restates_exact_headings(temp_project_root, sample_config):
    ai_interface = MagicMock()
    manager = make_manager(temp_project_root, sample_config, ai_interface)

    retry_task = manager._build_document_retry_task(
        "architecture",
        {"plan": "Plan", "requirements": "Requirements", "competitive_analysis": "Competition"},
        [
            "missing required section: product understanding",
            "missing required section: background research",
            "missing required section: deliverable mapping",
        ],
    )

    assert "Use these exact major heading titles" in retry_task
    assert "## 0.1 Product Understanding" in retry_task
    assert "## 0.5 Deliverable Mapping" in retry_task
    assert "### 0.7.2 Quality Standards" in retry_task
    assert "Repository Tree" in retry_task


def test_architecture_repair_injects_topology_and_repository_tree(temp_project_root, sample_config):
    ai_interface = MagicMock()
    manager = make_manager(temp_project_root, sample_config, ai_interface)

    content = """# System Architecture

## 0.3 Technical Architecture Design
### 0.3.3 System Topology
- Existing topology summary.

### 0.3.4 Bounded Contexts and Core Modules
- Existing bounded context summary.

## 0.5 Deliverable Mapping
### 0.5.1 File Creation Plan
- Existing file plan summary.

### 0.5.2 Implementation Phases
- Existing implementation phase summary.
"""
    repaired = manager._repair_architecture_document(
        content,
        {},
        [
            "architecture output must include at least 3 mermaid diagrams",
            "architecture output is missing required detail: deployment topology",
            "architecture output is missing required detail: request flow",
            "architecture output is missing required detail: event flow",
            "architecture output is missing required detail: repository tree",
            "architecture file creation plan must include a repository tree rooted at `/` with concrete folders and files",
        ],
    )

    assert repaired.count("```mermaid") >= 3
    assert "Deployment Topology" in repaired
    assert "Request Flow" in repaired
    assert "Event Flow" in repaired

    file_plan_match = re.search(
        r'###\s+0\.5\.1\s+File Creation Plan(?P<section>.*?)(?:\n###\s+0\.5\.2\s+Implementation Phases|\Z)',
        repaired,
        re.DOTALL,
    )
    assert file_plan_match is not None
    file_plan_section = file_plan_match.group("section")
    assert "Repository Tree" in file_plan_section
    assert re.search(r'(?m)^\s*/\s*$', file_plan_section) is not None


def test_architecture_repair_fixes_truncated_tail_sections(temp_project_root, sample_config):
    ai_interface = MagicMock()
    manager = make_manager(temp_project_root, sample_config, ai_interface)

    content = """# System Architecture

## 0.5 Deliverable Mapping
### 0.5.1 File Creation Plan
#### Repository Tree
```text
/
|-- frontend/
|-- backend/
"""
    repaired = manager._repair_architecture_document(
        content,
        {},
        [
            "document has an unclosed code fence",
            "missing required section: implementation phases",
            "missing required section: execution patterns",
            "missing required section: implementation notes for coding agents",
            "missing required section: quality standards",
            "architecture output is missing required detail: implementation phases",
            "architecture output is missing required detail: quality standards",
        ],
    )

    assert repaired.count("```") % 2 == 0
    assert "### 0.5.2 Implementation Phases" in repaired
    assert "Phase 1: Platform Foundation" in repaired
    assert "## 0.7 Execution Patterns" in repaired
    assert "### 0.7.1 Implementation Notes for Coding Agents" in repaired
    assert "### 0.7.2 Quality Standards" in repaired
    errors = manager._validate_document_artifact("architecture", repaired)
    assert "document has an unclosed code fence" not in errors
    assert "missing required section: implementation phases" not in errors
    assert "missing required section: execution patterns" not in errors
    assert "missing required section: implementation notes for coding agents" not in errors
    assert "missing required section: quality standards" not in errors
    assert "architecture output is missing required detail: implementation phases" not in errors
    assert "architecture output is missing required detail: quality standards" not in errors


def test_architecture_repair_replaces_invalid_repository_tree(temp_project_root, sample_config):
    ai_interface = MagicMock()
    manager = make_manager(temp_project_root, sample_config, ai_interface)

    content = """# System Architecture

## 0.5 Deliverable Mapping
### 0.5.1 File Creation Plan
#### Repository Tree
```text
frontend/
backend/
```

- Existing notes that refer to the malformed tree.

### 0.5.2 Implementation Phases
- Existing implementation phase summary.
"""
    repaired = manager._repair_architecture_document(
        content,
        {},
        [
            "architecture output is missing required detail: repository tree",
            "architecture file creation plan must include a repository tree rooted at `/` with concrete folders and files",
        ],
    )

    file_plan_match = re.search(
        r'###\s+0\.5\.1\s+File Creation Plan(?P<section>.*?)(?:\n###\s+0\.5\.2\s+Implementation Phases|\Z)',
        repaired,
        re.DOTALL,
    )
    assert file_plan_match is not None
    file_plan_section = file_plan_match.group("section")
    assert re.search(r'(?m)^\s*/\s*$', file_plan_section) is not None
    assert file_plan_section.count("|--") >= 10
    errors = manager._validate_document_artifact("architecture", repaired)
    assert "architecture file creation plan must include a repository tree rooted at `/` with concrete folders and files" not in errors


def test_invoke_agent_accepts_repaired_architecture_without_retry(temp_project_root, sample_config):
    ai_interface = MagicMock()
    ai_interface.call_model.return_value = {"content": "# System Architecture\n\nDraft", "usage": {}}
    manager = make_manager(temp_project_root, sample_config, ai_interface)
    manager._validate_document_artifact = MagicMock(
        side_effect=[
            ["architecture output is missing required detail: repository tree"],
            [],
        ]
    )
    manager._repair_architecture_document = MagicMock(return_value="# System Architecture\n\nRepaired")
    manager._save_agent_artifact = MagicMock()

    response = manager.invoke_agent(
        "architecture",
        {"plan": "Plan", "requirements": "Requirements", "competitive_analysis": "Competition"},
    )

    assert ai_interface.call_model.call_count == 1
    manager._repair_architecture_document.assert_called_once()
    manager._save_agent_artifact.assert_called_once_with("architecture", "# System Architecture\n\nRepaired")
    assert response["content"] == "# System Architecture\n\nRepaired"


def test_design_validator_rejects_generic_font_stack(temp_project_root, sample_config):
    ai_interface = MagicMock()
    manager = make_manager(temp_project_root, sample_config, ai_interface)

    invalid_design = """# Design Research

## 1. Product Interface Intent
- Clean SaaS dashboard.

## 2. Aesthetic Direction
- Standard enterprise minimalism.

## 3. Color System
- Blue, white, and gray.

## 4. Typography
- Preferred font: Inter, system-ui, sans-serif

## 5. Layout and Navigation Patterns
- Sidebar layout.

## 6. Component Direction
- Cards and tables.

## 7. Motion and Interaction
- Subtle hover transitions.

## 8. Accessibility and Internationalization
- Basic contrast support.

## 9. Screen-Level Recommendations
- Dashboard and settings.

## 10. Frontend Implementation Notes
- Use CSS variables.
"""
    errors = manager._validate_document_artifact("design_research", invalid_design)

    assert errors
    assert any("generic default font stack" in error for error in errors)


def test_design_research_task_avoids_duplicate_large_artifacts(temp_project_root, sample_config):
    ai_interface = MagicMock()
    manager = make_manager(temp_project_root, sample_config, ai_interface)

    large_architecture = ("Architecture detail.\n" * 500)
    task = manager._build_agent_task(
        "design_research",
        {
            "plan": "Project plan summary.\n" * 200,
            "architecture": large_architecture,
            "competitive_analysis": "Competitive notes.\n" * 100,
            "contextual_intelligence": "Resonance summary.\n" * 100,
        },
    )

    assert "Architecture detail." not in task
    assert "search architecture context" not in task.lower()
    assert "## 6. Component Direction" in task
    assert "## 8. Accessibility and Internationalization" in task
    assert len(task) < 2000


def test_architecture_task_avoids_duplicate_large_artifacts(temp_project_root, sample_config):
    ai_interface = MagicMock()
    manager = make_manager(temp_project_root, sample_config, ai_interface)

    large_plan = ("Project plan detail.\n" * 500)
    task = manager._build_agent_task(
        "architecture",
        {
            "plan": large_plan,
            "requirements": "Requirement detail.\n" * 300,
            "competitive_analysis": "Competitive note.\n" * 200,
        },
    )

    assert "Project plan detail." not in task
    assert "Requirement detail." not in task
    assert "Competitive note." not in task
    assert "## 0.1 Product Understanding" in task
    assert "### 0.5.1 File Creation Plan" in task
    assert "Core Entities and Relationships" in task
    assert "Tenant Isolation Model" in task
    assert "Repository Tree" in task
    assert len(task) < 2500


def test_design_research_retry_restates_exact_headings(temp_project_root, sample_config):
    ai_interface = MagicMock()
    manager = make_manager(temp_project_root, sample_config, ai_interface)

    retry_task = manager._build_document_retry_task(
        "design_research",
        {"plan": "Plan", "architecture": "Architecture"},
        [
            "missing required section: component direction",
            "missing required section: accessibility and internationalization",
            "missing required section: frontend implementation notes",
        ],
    )

    assert "Use these exact heading titles" in retry_task
    assert "## 6. Component Direction" in retry_task
    assert "## 8. Accessibility and Internationalization" in retry_task
    assert "## 10. Frontend Implementation Notes" in retry_task


def test_invoke_agent_uses_agent_specific_timeout_for_streaming_documents(temp_project_root, sample_config):
    ai_interface = MagicMock()
    ai_interface.call_model_streaming.return_value = iter(["# System Architecture\n"])
    sample_config["system"]["enable_streaming"] = True
    sample_config["agents"]["architecture"] = {
        "model": "mock-arch-model",
        "provider": "mock-provider",
        "max_tokens": 12000,
        "temperature": 0.1,
        "timeout": 120,
    }

    manager = make_manager(temp_project_root, sample_config, ai_interface)
    manager._validate_document_artifact = MagicMock(return_value=[])
    manager._save_agent_artifact = MagicMock()

    manager.invoke_agent(
        "architecture",
        {"plan": "Plan", "requirements": "Requirements", "competitive_analysis": "Competition"},
    )

    assert ai_interface.call_model_streaming.call_args.kwargs["timeout"] == 120


def test_document_retry_expands_timeout_after_validation_failure(temp_project_root, sample_config):
    ai_interface = MagicMock()
    ai_interface.call_model_streaming = MagicMock(
        side_effect=[
            iter(["first draft"]),
            iter(["second draft"]),
        ]
    )
    sample_config["system"]["enable_streaming"] = True
    sample_config["agents"]["architecture"] = {
        "model": "mock-arch-model",
        "provider": "mock-provider",
        "max_tokens": 12000,
        "temperature": 0.1,
    }

    manager = make_manager(temp_project_root, sample_config, ai_interface)
    manager._validate_document_artifact = MagicMock(
        side_effect=[
            ["missing required section: references"],
            [],
        ]
    )
    manager._save_agent_artifact = MagicMock()

    manager.invoke_agent(
        "architecture",
        {"plan": "Plan", "requirements": "Requirements", "competitive_analysis": "Competition"},
    )

    assert ai_interface.call_model_streaming.call_args_list[0].kwargs["timeout"] == 30
    assert ai_interface.call_model_streaming.call_args_list[1].kwargs["timeout"] == 45
