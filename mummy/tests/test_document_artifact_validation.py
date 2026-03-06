import threading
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
    assert any("mermaid diagrams" in error for error in errors)
    assert any("deployment topology" in error for error in errors)
    assert any("tenant isolation model" in error for error in errors)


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
    errors = manager._validate_document_artifact("architecture", detailed_architecture)

    assert errors == []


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
