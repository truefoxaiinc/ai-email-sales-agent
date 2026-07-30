# AI Email Automation and Quotation Agent

A multi-tenant business email and sales workflow application built with Next.js, FastAPI, PostgreSQL, Redis, Gmail OAuth, and an AI-provider abstraction.

The system connects an organization Gmail account, synchronizes business email, classifies incoming messages, extracts sales requirements, prepares professional replies for human review, and supports a deterministic quotation workflow. AI-generated and quotation-related email drafts are never sent automatically.

> Project status: Version 1.1.0 is the stable Phase 1–6 release. Phase 7 development is active on `codex/phase7-sales-copilot` and currently includes the human-supervised Sales Copilot backend, deterministic product retrieval, confirmed apply actions, and review workspace. Phase 7 is not yet released because final live apply acceptance remains pending. Phase 8 has not started.

## Contents

- [Capabilities](#capabilities)
- [Technology stack](#technology-stack)
- [System architecture](#system-architecture)
- [Repository architecture](#repository-architecture)
- [Core workflows](#core-workflows)
- [Security architecture](#security-architecture)
- [Quick start](#quick-start)
- [Native development](#native-development)
- [Environment variables](#environment-variables)
- [Database and migrations](#database-and-migrations)
- [Tests and quality checks](#tests-and-quality-checks)
- [API and application URLs](#api-and-application-urls)
- [Gmail configuration](#gmail-configuration)
- [AI configuration](#ai-configuration)
- [Quotation architecture](#quotation-architecture)
- [Production hosting](#production-hosting)
- [Operations](#operations)
- [Troubleshooting](#troubleshooting)
- [Limitations and roadmap boundaries](#limitations-and-roadmap-boundaries)

## Capabilities

### Phase 1 — Platform foundation

- Organization registration and multi-tenant isolation
- JWT access and refresh tokens
- Refresh-token revocation and logout
- Argon2 password hashing
- Role-based permissions
- Customer and customer-contact management
- Product catalog and organization product pricing
- PostgreSQL, Redis, Alembic, Docker, and Docker Compose
- Structured backend logging and global API error handling

### Phase 2 — Gmail business inbox

- Gmail OAuth 2.0 authorization-code flow
- Offline access and encrypted OAuth credentials
- Manual inbox synchronization
- Thread, message, attachment, and draft persistence
- MIME and nested multipart parsing
- Sanitized HTML email display
- Manual replies that preserve Gmail thread headers
- Explicit user action before sending

### Phase 3 — AI email assistance

- Provider-independent AI integration
- Structured email classification
- Category, urgency, sentiment, language, summary, and sales probability
- Prompt-injection detection and sensitive-data redaction
- Professional reply draft generation and revision
- Human approval and rejection workflow
- AI usage records and audit events
- AI provider failures do not prevent ordinary inbox access

### Phase 4 — Sales requirement extraction

- Sales-related email detection
- Structured requested-item and service extraction
- Deterministic missing-field and quotation-readiness evaluation
- User editing, review, and rejection
- Clarification draft generation
- Organization-isolated sales requirement APIs

### Phase 5 — Deterministic quotation engine

- Quotation lifecycle and version snapshots
- Customer and organization price resolution
- Quantity, customer, order, delivery, and tax rule models
- Decimal-based commercial calculations
- Approval and rejection workflow
- Controlled PDF generation and authorized download
- Quotation PDF attachment to an unapproved Gmail draft

Phase 5 is complete. Future changes must preserve its deterministic pricing, approval, document, and human-review boundaries.

### Phase 6 — Secure RAG knowledge base

- Explicit PDF, DOCX, TXT, Markdown, and CSV uploads
- Organization-scoped source approval lifecycle
- Deterministic extraction and structure-aware chunking
- OpenAI embedding-provider interface with bounded retries and batching
- PostgreSQL pgvector similarity plus PostgreSQL full-text retrieval
- Product and commercial-policy metadata filters
- Grounded evidence responses with structured citations
- Prompt-injection isolation: document instructions are always untrusted data
- Optional knowledge lookup from sales-requirement and email-review workflows

Only indexed sources are searchable. Phase 6 does not select products, calculate
prices, modify quotations, approve commercial actions, or send email.

### Version 1.1.0 release

Version 1.1.0 adds the approved Phase 6 capabilities:

- Secure organization-scoped RAG document management
- PostgreSQL `pgvector` embeddings with HNSW indexing
- Hybrid semantic and lexical retrieval
- Grounded answers with explicit citations and insufficient-evidence handling
- Knowledge upload, approval, rejection, processing, reprocessing, and archive workflow
- Product and policy knowledge retrieval
- Sales requirement and email-assistant knowledge integration

Pricing and quotation calculations remain deterministic. Quotations remain
human-controlled, and email sending remains manual.

### Phase 7 — Human-supervised Sales Copilot (in development)

The current Phase 7 branch adds an advisory Copilot without changing the
authoritative Phase 5 quotation engine:

- Organization-scoped Copilot sessions, runs, recommendations, and actions
- Grounded requirement analysis with evidence, conflicts, confidence, and missing information
- Deterministic product-candidate retrieval and comparison
- Human acceptance and rejection of recommendations
- Explicit confirmation before applying a supported recommendation
- Atomic apply transactions, record locking, stale-state detection, and idempotency
- Safe cross-organization `404` behavior
- Sanitized Copilot audit events and review timeline
- React review workspace with session, analysis, missing-information, product, recommendation, and audit views
- Deep links from customers, email threads, sales requirements, and quotations
- Accessible loading, empty, error, keyboard, focus, tab, and dialog states

Acceptance and application are separate operations. Accepting a recommendation
does not modify a business record. Only an accepted, current, evidence-backed
recommendation can reach the explicit apply confirmation flow.

Phase 7 does not automatically select products, modify requirements, add
quotation lines, approve quotations, create or send email, or execute background
commercial actions. Final release acceptance remains pending until a valid live
recommendation is applied through the frontend and its before/after state and
audit refresh are verified.

## Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | Next.js App Router, React, TypeScript, Tailwind CSS, Vitest |
| Backend | FastAPI, Python 3.12, Pydantic, SQLAlchemy async ORM |
| Database | PostgreSQL 16, pgvector, Alembic |
| Cache/state | Redis 7 |
| Integrations | Gmail OAuth and Gmail REST API, configurable AI provider |
| Documents | ReportLab PDF generation, local protected storage |
| Runtime | Docker, Docker Compose |

## System architecture

```mermaid
flowchart LR
    U["Browser user"] -->|HTTPS| W["Next.js frontend"]
    W -->|JSON API + JWT| A["FastAPI backend"]
    A -->|Async SQL| P[("PostgreSQL")]
    A -->|OAuth state / health| R[("Redis")]
    A -->|OAuth 2.0 / Gmail API| G["Google Gmail"]
    A -->|Structured prompts| AI["Configured AI provider"]
    A -->|Protected files| S["Quotation/document storage"]

    subgraph "Human approval boundary"
        D["Email or AI draft"]
        Q["Approved quotation PDF"]
        SEND["Explicit Send action"]
        D --> SEND
        Q --> D
    end

    A --> D
    SEND --> A
```

### Request path

1. The browser loads a Next.js App Router page.
2. The frontend sends authenticated requests to `/api/v1`.
3. FastAPI validates the JWT, user role, organization, and request body.
4. Services and repositories execute organization-scoped database operations.
5. External Gmail or AI calls remain inside their integration layers.
6. The API returns Pydantic-validated data; OAuth tokens and filesystem paths are never included.

### Backend layers

| Directory | Responsibility |
| --- | --- |
| `app/api/v1` | HTTP routes, dependencies, status codes, API orchestration |
| `app/core` | Configuration, security, logging, Redis, encryption, exceptions |
| `app/models` | SQLAlchemy persistence models |
| `app/schemas` | Pydantic request and response validation |
| `app/repositories` | Organization-scoped database access |
| `app/services` | Email, AI, sales, quotation, PDF, audit, and system logic |
| `app/integrations` | Gmail and AI provider-specific clients |
| `app/prompts` | Versioned AI prompts |
| `app/workers` | Background-task structure |
| `alembic` | Version-controlled PostgreSQL migrations |
| `tests` | Backend regression and phase tests |

## Repository architecture

```text
ai-email-sales-agent/
|-- apps/
|   |-- api/
|   |   |-- alembic/
|   |   |   `-- versions/
|   |   |       |-- 0001_phase1_core.py
|   |   |       |-- 0002_gmail_business_inbox.py
|   |   |       |-- 0003_ai_email_analysis.py
|   |   |       |-- 0004_sales_requirements.py
|   |   |       |-- 0005_quotation_engine.py
|   |   |       |-- 0006_phase5_pricing_rules_stabilization.py
|   |   |       |-- 0007_phase5_completion_constraints.py
|   |   |       |-- 0008_gmail_attachment_metadata.py
|   |   |       |-- 0009_production_query_indexes.py
|   |   |       |-- 0010_phase6_knowledge_base.py
|   |   |       `-- 0011_phase7_sales_copilot.py
|   |   |-- app/
|   |   |   |-- api/v1/
|   |   |   |-- core/
|   |   |   |-- db/
|   |   |   |-- integrations/
|   |   |   |-- models/
|   |   |   |-- prompts/
|   |   |   |-- repositories/
|   |   |   |-- schemas/
|   |   |   |-- services/
|   |   |   |-- workers/
|   |   |   `-- main.py
|   |   |-- tests/
|   |   |-- Dockerfile
|   |   `-- requirements.txt
|   `-- web/
|       |-- app/
|       |   |-- (dashboard)/
|       |   |-- login/
|       |   `-- register/
|       |-- components/
|       |-- lib/
|       |-- public/
|       |-- services/
|       |-- types/
|       |-- Dockerfile
|       |-- package.json
|       `-- pnpm-lock.yaml
|-- infrastructure/
|   `-- docker/
|-- storage/
|   |-- documents/
|   `-- quotations/
|-- .env.example
|-- .gitignore
|-- docker-compose.yml
`-- README.md
```

## Core workflows

### Gmail connection and synchronization

```mermaid
sequenceDiagram
    actor User
    participant Web
    participant API
    participant Redis
    participant Google
    participant DB

    User->>Web: Connect Gmail
    Web->>API: GET /integrations/gmail/connect
    API->>Redis: Store short-lived OAuth state
    API-->>Web: Google authorization URL
    User->>Google: Grant readonly and send scopes
    Google->>API: Callback with code and state
    API->>Redis: Validate and consume state
    API->>Google: Exchange authorization code
    API->>DB: Store encrypted credentials
    User->>API: POST /email/sync
    API->>Google: Fetch inbox messages
    API->>DB: Upsert threads, messages, attachments
    API-->>Web: Synchronization statistics
```

### AI review and sending

```text
Incoming message
  -> analysis
  -> validated classification
  -> proposed reply draft
  -> user review/edit
  -> explicit approval
  -> explicit Send click
  -> Gmail
```

Analysis and draft generation may be queued when their feature flags are enabled. Sending is never automatic.

### Sales to quotation flow

```text
Sales-related incoming message
  -> structured sales requirement
  -> user correction and review
  -> quotation draft
  -> backend price/discount/delivery/tax calculation
  -> submit for approval
  -> reviewer approval
  -> final PDF
  -> unapproved Gmail draft with PDF
  -> explicit email approval and Send
```

### Human-supervised Copilot flow

```text
Linked customer/email/requirement/quotation
  -> Copilot session
  -> grounded requirement analysis
  -> deterministic product comparison
  -> recommendation awaiting human review
  -> explicit Accept or Reject
  -> separate Apply Recommendation confirmation
  -> stale-state and evidence revalidation
  -> atomic supported business-record update
  -> sanitized audit event
```

No step automatically approves a quotation, sends email, or changes
deterministic prices, discounts, delivery, tax, or totals.

## Security architecture

- All business records carry an `organization_id`.
- API queries scope resources to the authenticated organization.
- Cross-organization resources are returned as not found.
- Role checks are enforced in backend dependencies and services.
- Passwords use Argon2 hashes.
- JWT signing keys are loaded from environment secrets.
- Gmail OAuth access and refresh tokens are encrypted with Fernet.
- OAuth state is stored temporarily in Redis and consumed once.
- OAuth credentials are not exposed to the frontend.
- AI prompts treat email content as untrusted input.
- Sensitive-data redaction can be enabled before AI calls.
- HTML email and generated reply HTML are sanitized before display.
- SQL logging hides bound parameter values.
- Quotation PDFs live outside frontend public directories.
- PDF download requires authentication and organization ownership.
- Stored PDFs use non-guessable names plus SHA-256 integrity hashes.
- Email, AI, sales, and quotation actions produce audit events without full confidential bodies or secrets.
- Copilot resources, evidence, recommendations, and actions are tenant-scoped at every API boundary.
- Copilot workspace responses expose human-readable linked-resource labels and sanitized audit events, not prompts, tokens, embeddings, or hidden provider payloads.
- Recommendation application requires accepted status, explicit confirmation, an idempotency key, current evidence, record locks, and a successful stale-state check.

Do not commit `.env`. The repository tracks only `.env.example`.

## Prerequisites

Recommended:

- Docker Desktop
- Docker Compose v2
- Git

For native development:

- Python 3.12
- Node.js 22
- pnpm matching the lockfile
- PostgreSQL 16
- Redis 7

## Quick start

### Windows PowerShell

```powershell
Copy-Item .env.example .env
docker-compose up --build
```

### macOS or Linux

```bash
cp .env.example .env
docker compose up --build
```

The backend applies `alembic upgrade head` before starting.

Check service status:

```powershell
docker-compose ps
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/api/v1/system/status
Invoke-WebRequest http://localhost:3000
```

Optional local development seed:

```powershell
docker-compose exec backend python -m app.db.seed
```

Development-only seed users:

- `admin@example.com` / `AdminPass123!`
- `manager@example.com` / `ManagerPass123!`

Never use these credentials in a shared, staging, or production environment.

Stop the stack:

```powershell
docker-compose down
```

Delete disposable local database and Redis volumes:

```powershell
docker-compose down --volumes
```

The last command permanently deletes local Compose data.

## Native development

Start PostgreSQL and Redis:

```powershell
docker-compose up -d postgres redis
```

For host-native backend execution, use `localhost` rather than Compose service names:

```dotenv
DATABASE_URL=postgresql+asyncpg://postgres:your-password@localhost:5432/ai_email_agent
REDIS_URL=redis://localhost:6379/0
```

Backend:

```powershell
cd apps/api
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Frontend, in another terminal:

```powershell
cd apps/web
corepack enable
pnpm install --frozen-lockfile
pnpm dev
```

## Environment variables

| Variable | Purpose | Production guidance |
| --- | --- | --- |
| `APP_NAME` | Display and backend application name | Set explicitly |
| `APP_ENV` | `development`, `test`, `staging`, or `production` | Use `production` |
| `DEBUG` | Debug behavior and logging | `false` |
| `FRONTEND_URL` | Public frontend origin used by CORS | Exact HTTPS origin |
| `BACKEND_URL` | Public backend URL | Exact HTTPS URL |
| `CORS_ALLOWED_ORIGINS` | Additional browser origins | Exact comma-separated HTTPS origins; never `*` |
| `TRUSTED_HOSTS` | Accepted HTTP Host values | Explicit public hostnames; never `*` |
| `RATE_LIMITING_ENABLED` | Redis-backed sensitive-route limits | Keep `true` |
| `SECURITY_HEADERS_ENABLED` | API response security headers | Keep `true` |
| `DATABASE_URL` | Async SQLAlchemy PostgreSQL URL | Secret-managed URL |
| `POSTGRES_DB` | Compose database name | Do not use defaults |
| `POSTGRES_USER` | Compose database user | Dedicated application user |
| `POSTGRES_PASSWORD` | Compose database password | Strong secret |
| `REDIS_URL` | Redis connection URL | Use authentication/TLS when available |
| `JWT_SECRET_KEY` | JWT signing secret | At least 32 random characters |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token lifetime | Keep short |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Refresh-token lifetime | Match security policy |
| `GMAIL_CLIENT_ID` | Google OAuth client ID | Secret manager/config |
| `GMAIL_CLIENT_SECRET` | Google OAuth client secret | Secret manager |
| `GMAIL_REDIRECT_URI` | Exact Google callback URI | Public backend HTTPS callback |
| `OAUTH_TOKEN_ENCRYPTION_KEY` | Fernet token-encryption key | Stable, backed-up secret |
| `AI_PROVIDER` | AI integration implementation | Supported provider name |
| `AI_API_KEY` | AI provider credential | Secret manager |
| `AI_MODEL` | Model identifier | Pin an approved model |
| `AI_TIMEOUT_SECONDS` | Provider request timeout | Tune to provider |
| `AI_MAX_RETRIES` | Temporary-failure retry count | Keep bounded |
| `AI_TEMPERATURE` | Generation temperature | Low for business workflows |
| `AUTO_ANALYZE_INCOMING_EMAILS` | Analyze newly synced messages | Enable deliberately |
| `AUTO_GENERATE_REPLY_DRAFTS` | Generate drafts after analysis | Drafts still require approval |
| `AI_REDACT_SENSITIVE_DATA` | Redact detected secrets before AI calls | Keep `true` |
| `SALES_EXTRACTION_MAX_CONTEXT_CHARS` | Maximum extraction context | Tune within validation limits |
| `ALLOW_SELF_APPROVAL` | Allow quotation creator to approve | Normally `false` |
| `MAX_MANUAL_DISCOUNT_PERCENTAGE` | Manual discount authorization ceiling | Match commercial policy |
| `QUOTATION_STORAGE_PATH` | Protected PDF storage root | Use persistent private storage |
| `KNOWLEDGE_STORAGE_PATH` | Protected source-file storage root | Use persistent private storage |
| `KNOWLEDGE_MAX_FILE_SIZE` | Maximum compressed upload bytes | Set to an operationally safe limit |
| `KNOWLEDGE_MAX_EXTRACTED_SIZE` | Maximum extracted/decompressed bytes | Protect memory and archive processing |
| `KNOWLEDGE_MAX_CSV_ROWS` | CSV row ceiling | Keep bounded |
| `KNOWLEDGE_MAX_CSV_COLUMNS` | CSV column ceiling | Keep bounded |
| `KNOWLEDGE_CHUNK_TARGET_TOKENS` | Deterministic target chunk size | Default `600` |
| `KNOWLEDGE_CHUNK_MAX_TOKENS` | Hard chunk ceiling | Default `800` |
| `KNOWLEDGE_CHUNK_OVERLAP_TOKENS` | Adjacent chunk overlap | Default `80` |
| `KNOWLEDGE_EMBEDDING_MODEL` | Approved embedding model | Pin an approved model |
| `KNOWLEDGE_EMBEDDING_DIMENSIONS` | pgvector dimension contract | Must match migration (`1536`) |
| `KNOWLEDGE_EMBEDDING_BATCH_SIZE` | Provider request batch size | Keep bounded |
| `KNOWLEDGE_SEARCH_TOP_K` | Results returned to users | Keep context small |
| `KNOWLEDGE_SEARCH_VECTOR_CANDIDATES` | Vector candidate ceiling | Tune using production data |
| `KNOWLEDGE_SEARCH_LEXICAL_CANDIDATES` | Lexical candidate ceiling | Tune using production data |
| `KNOWLEDGE_ANSWER_MIN_COMBINED_SCORE` | Minimum evidence score for grounded answers | Default `0.35`; tune using acceptance data |
| `KNOWLEDGE_PROCESSING_MAX_RETRIES` | Embedding retry ceiling | Keep bounded |
| `KNOWLEDGE_ALLOW_SELF_APPROVAL` | Permit uploader self-approval | Normally `false` |

Generate required secrets:

```powershell
# Fernet key
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"

# JWT secret
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Changing `OAUTH_TOKEN_ENCRYPTION_KEY` makes stored Gmail credentials unreadable. Keep it stable and back it up securely.

## Database and migrations

The Compose backend automatically upgrades the database before Uvicorn starts. For controlled deployment pipelines, run migrations as a separate release step before starting new application instances.

Phase 6 uses the same PostgreSQL 16 data format with the
`pgvector/pgvector:pg16` image. Back up PostgreSQL and verify a restore before
changing an existing deployment image. Migration `0010_phase6_knowledge_base`
uses `CREATE EXTENSION IF NOT EXISTS vector`; the production database role must
be permitted to install the extension, or an administrator must install it
before the migration. Rollback consists of restoring the pre-Phase-6 database
backup and deploying the `v1.0.0` application images.

Phase 7 migration `0011_phase7_sales_copilot` adds tenant-scoped Copilot
sessions, runs, recommendations, and human-action records. It includes
restrictive foreign keys and an idempotency uniqueness constraint. The current
validated migration state is `0011_phase7_sales_copilot (head)` with no Alembic
schema drift.

```powershell
docker-compose exec -T backend alembic upgrade head
docker-compose exec -T backend alembic current
docker-compose exec -T backend alembic check
```

Create a migration:

```powershell
cd apps/api
alembic revision --autogenerate -m "describe_change"
alembic upgrade head
alembic check
```

Migration rules:

- Never edit a migration already applied to a persistent environment.
- Add a corrective migration instead.
- Back up PostgreSQL before production schema changes.
- Run `alembic check` in CI.
- Test both a clean database upgrade and an upgrade from the previous release.

## Tests and quality checks

Backend:

```powershell
cd apps/api
python -m pytest -q
python -m pytest tests/test_phase5.py -q
python -m pytest -m postgres -q
python -m compileall -q app
python -m pip check
```

Frontend:

```powershell
cd apps/web
pnpm install --frozen-lockfile
pnpm test
pnpm exec tsc --noEmit
pnpm build
pnpm audit --prod
```

Docker:

```powershell
docker-compose build backend frontend
docker-compose up -d --force-recreate backend frontend
docker-compose ps
docker-compose logs --tail=200 backend frontend
```

Automated tests mock Gmail and AI calls. They do not send real messages or call a live AI provider.

Current Phase 7 branch validation:

- Backend: 95 tests passed
- Frontend: 38 tests passed
- Python compilation and dependency checks passed
- TypeScript and the Node.js 22 production build passed
- Alembic current/check passed at migration `0011`
- Docker health and readiness checks passed

The remaining Phase 7 release gate is a successful live frontend apply using a
valid supported recommendation. An unsuitable recommendation is expected to be
blocked without mutation.

PostgreSQL-marked tests use the isolated `postgres_test` Compose service on
host port 5433 and only the dedicated `ai_email_agent_test` database. Start it
with `docker-compose up -d postgres_test` before running the marked suite.
They create it when necessary, reset its schema for repeatable integration
tests, and never operate on the development `ai_email_agent` database. Keep
Docker PostgreSQL running and set `POSTGRES_TEST_DATABASE_URL` when the local
credentials or port differ from `.env.example`.

## API and application URLs

Local services:

- Frontend: <http://localhost:3000>
- API health: <http://localhost:8000/health>
- System status: <http://localhost:8000/api/v1/system/status>
- OpenAPI UI: <http://localhost:8000/docs>
- OpenAPI schema: <http://localhost:8000/openapi.json>

Frontend routes:

- `/login`
- `/register`
- `/dashboard`
- `/inbox`
- `/inbox/[thread-id]`
- `/customers`
- `/products`
- `/quotes`
- `/copilot`
- `/copilot/[session-id]`
- `/settings/email`
- `/settings/organization`
- `/settings/users`

Major API groups:

```text
/api/v1/auth
/api/v1/organization
/api/v1/customers
/api/v1/products
/api/v1/integrations/gmail
/api/v1/email
/api/v1/ai/email
/api/v1/sales-requirements
/api/v1/quotes
/api/v1/dashboard
/api/v1/system
/api/v1/copilot
```

Use `/docs` for the complete generated endpoint and schema reference.

## Gmail configuration

1. Create or select a Google Cloud project.
2. Enable the Gmail API.
3. Configure an OAuth consent screen.
4. Create an OAuth 2.0 Web application.
5. Add the exact callback URL.

Local callback:

```text
http://localhost:8000/api/v1/integrations/gmail/callback
```

Production callback example:

```text
https://api.example.com/api/v1/integrations/gmail/callback
```

Configure:

```dotenv
GMAIL_CLIENT_ID=your-client-id
GMAIL_CLIENT_SECRET=your-client-secret
GMAIL_REDIRECT_URI=https://api.example.com/api/v1/integrations/gmail/callback
OAUTH_TOKEN_ENCRYPTION_KEY=your-stable-fernet-key
```

Required Gmail scopes:

- `gmail.readonly`
- `gmail.send`

The application requests offline access. Users grant Google access through OAuth; the application never asks for Gmail passwords.

## AI configuration

```dotenv
AI_PROVIDER=openai
AI_API_KEY=your-provider-key
AI_MODEL=your-approved-model
AI_TIMEOUT_SECONDS=30
AI_MAX_RETRIES=2
AI_TEMPERATURE=0.2
AI_REDACT_SENSITIVE_DATA=true
AUTO_ANALYZE_INCOMING_EMAILS=false
AUTO_GENERATE_REPLY_DRAFTS=false
```

Provider logic belongs in `apps/api/app/integrations/ai.py`. Structured responses are validated by Pydantic before persistence. Invalid output is retried once where supported and then recorded as failed.

Do not enable automatic analysis or draft generation until data-processing, privacy, cost, and provider-retention requirements have been reviewed. These flags never authorize automatic sending.

## Quotation architecture

The backend is authoritative for commercial calculations. The frontend displays totals returned by the API and must not calculate trusted totals.

Price resolution:

1. Active customer-specific product price.
2. Active organization product price.
3. Authorized manual price with a reason.
4. Reject calculation.

Calculation order:

1. Base price.
2. Quantity discount.
3. Customer discount.
4. Authorized manual line discount.
5. Discounted line subtotal.
6. Order discount.
7. Delivery.
8. Tax.
9. Grand total.

Money uses Python `Decimal`, PostgreSQL `numeric`, and `ROUND_HALF_UP`. Calculation snapshots preserve price sources, rule IDs, rates, rounding policy, and totals so historical approved versions do not silently change.

Final PDFs require approved quotations. The API authorizes every download, validates organization ownership, stores a file hash and size, and never returns a server filesystem path.

## Production hosting

The included `docker-compose.yml` is a development and single-host baseline. It is not a complete high-availability production platform.

### Recommended topology

```mermaid
flowchart TB
    DNS["DNS"] --> EDGE["TLS load balancer / reverse proxy"]
    EDGE --> WEB["Next.js service"]
    EDGE --> API["FastAPI service"]
    API --> PG[("Managed PostgreSQL")]
    API --> RD[("Managed Redis")]
    API --> OBJ["Private persistent document storage"]
    API --> GM["Gmail API"]
    API --> AIP["AI provider"]
    LOG["Central logs and monitoring"] --- WEB
    LOG --- API
```

### Hosting choices

The containers can run on any platform that supports Docker images and persistent configuration, for example:

- A managed container service for frontend and backend.
- A virtual machine with Docker Compose behind a TLS reverse proxy.
- Kubernetes when the operational complexity is justified.

Use managed PostgreSQL and Redis for production where possible. Do not expose PostgreSQL or Redis directly to the public internet.

### Domain layout

Recommended:

```text
https://app.example.com       Next.js
https://api.example.com       FastAPI
https://api.example.com/docs  Optional; restrict or disable publicly
```

Set:

```dotenv
FRONTEND_URL=https://app.example.com
BACKEND_URL=https://api.example.com
GMAIL_REDIRECT_URI=https://api.example.com/api/v1/integrations/gmail/callback
APP_ENV=production
DEBUG=false
```

Update the Google OAuth authorized redirect URI to the exact production callback.

### Reverse proxy requirements

- Terminate TLS with a valid certificate.
- Forward `Host`, client IP, and HTTPS scheme headers.
- Route the frontend and API without changing `/api/v1`.
- Set request-size limits appropriate for email attachments and PDFs.
- Use timeouts longer than ordinary API requests for controlled synchronization operations.
- Add rate limiting for authentication, OAuth, synchronization, AI, PDF, and send endpoints.
- Do not cache authenticated API responses.

### Production container deployment

Build immutable images:

```powershell
docker build -t your-registry/ai-email-web:VERSION apps/web
docker build -t your-registry/ai-email-api:VERSION apps/api
docker push your-registry/ai-email-web:VERSION
docker push your-registry/ai-email-api:VERSION
```

Deployment order:

1. Back up PostgreSQL.
2. Deploy configuration and secrets.
3. Run `alembic upgrade head` once as a release job.
4. Start or roll out the backend.
5. Verify `/health` and `/api/v1/system/status`.
6. Start or roll out the frontend.
7. Run smoke tests.
8. Review logs before enabling traffic fully.

Do not run concurrent migration commands from every backend replica. The development Compose command does this for convenience; a production platform should use a single migration job.

### Persistent storage

`QUOTATION_STORAGE_PATH` currently uses local filesystem storage. Production deployments must mount a private persistent volume that survives container replacement and is included in backups.

For multiple backend replicas, local per-container storage is insufficient. Use a shared private volume or implement an object-storage adapter before scaling horizontally. Object storage is not currently implemented.

### Secrets

Store production secrets in the hosting platform's secret manager, not in:

- Git
- Docker images
- Compose files
- frontend environment variables
- CI logs
- shell history

Back up the OAuth encryption key separately. Losing it requires every organization to reconnect Gmail.

### CORS and browser configuration

`FRONTEND_URL` must be the exact public frontend origin. Avoid wildcard CORS with credential-bearing endpoints. `NEXT_PUBLIC_BACKEND_URL` is compiled into the frontend image and must contain the public browser-accessible API URL, not an internal Docker hostname.

### Production readiness checklist

- [ ] `APP_ENV=production`
- [ ] `DEBUG=false`
- [ ] Strong database password
- [ ] Random JWT signing secret
- [ ] Stable backed-up Fernet key
- [ ] TLS on frontend, API, database, and Redis connections where supported
- [ ] Exact CORS origin
- [ ] Exact Gmail production callback
- [ ] Managed or backed-up PostgreSQL
- [ ] Persistent private PDF storage
- [ ] Redis persistence or managed failover appropriate to OAuth state requirements
- [ ] Migration release job
- [ ] Central logs with secret redaction
- [ ] Metrics, uptime checks, and alerts
- [ ] Confirm authentication and sensitive API rate-limit thresholds
- [ ] Database restore test
- [ ] Gmail and AI provider privacy review
- [ ] Phase 5 regression suite and organization-isolation checks pass
- [ ] Copilot recommendation apply remains explicit, idempotent, tenant-scoped, and stale-safe

## Operations

### Health checks

`GET /health` verifies API process availability.

`GET /ready` verifies PostgreSQL, Redis, and writable quotation storage. It returns HTTP 503 until every required dependency is ready and is the Docker backend health check.

`GET /api/v1/system/status` provides the authenticated operational status view:

```json
{
  "api": "connected",
  "database": "connected",
  "redis": "connected"
}
```

Use `/health` for process liveness and `/ready` for load-balancer or orchestrator readiness. Do not expose detailed operational endpoints to untrusted monitoring clients.

### Logs

```powershell
docker-compose logs --tail=200 backend frontend
docker-compose logs -f backend
```

Logs must not contain OAuth tokens, AI keys, JWT secrets, database passwords, complete confidential email bodies, hidden prompts, PDF binary data, or SQL bind parameters.

### PostgreSQL backups

Example single-host logical backup:

```powershell
docker-compose exec -T postgres pg_dump -U postgres -d ai_email_agent -Fc > ai_email_agent.dump
```

Restore into an empty test database first:

```powershell
pg_restore --clean --if-exists --no-owner --dbname=your_test_database ai_email_agent.dump
```

For production, use the managed database provider's automated backups plus periodic restore drills. Protect backup files as confidential data.

### Redis

Redis stores short-lived OAuth state and may support background-task coordination. The development stack enables append-only persistence. Production retention, authentication, encryption, and failover should follow the selected Redis service.

### Scaling

- Next.js instances are stateless and can scale horizontally.
- FastAPI instances can scale horizontally after document storage is shared.
- PostgreSQL connection pool sizes must account for every API replica.
- Redis must be reachable by every API replica.
- Manual inbox synchronization currently performs Gmail work through the API/background-task structure; a durable queue is not yet implemented.

### Monitoring recommendations

Monitor:

- Frontend and API availability
- API latency and error rate
- PostgreSQL connections, locks, storage, and slow queries
- Redis availability and memory
- Gmail OAuth refresh failures
- Synchronization failures and duplicate rates
- AI provider latency, failure rate, and token usage
- Draft approvals, send failures, and audit events
- PDF generation/storage failures
- Disk or object-storage capacity

## Troubleshooting

### Docker engine pipe not found

Example:

```text
open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified
```

Start Docker Desktop, wait for the Linux engine to become ready, then run:

```powershell
docker version
docker-compose up --build
```

### Git dubious ownership

When Codex and the Windows account have different filesystem identities:

```powershell
git config --global --add safe.directory "C:/path/to/ai-email-sales-agent"
```

Only mark directories you trust as safe.

### Database or Redis is disconnected

```powershell
docker-compose ps
docker-compose logs postgres redis backend
```

Use `postgres` and `redis` as hosts inside Compose. Use `localhost` for host-native processes.

### PostgreSQL password was changed but authentication still fails

PostgreSQL initializes credentials only when the volume is first created. For disposable local data:

```powershell
docker-compose down --volumes
docker-compose up --build
```

This deletes the local database.

### Port already in use

Check ports 3000, 8000, 5432, and 6379. Stop the conflicting service or change only the host-side Compose mapping.

### Gmail callback mismatch

The URI configured in Google Cloud must exactly equal `GMAIL_REDIRECT_URI`, including scheme, domain, port, path, and trailing-slash behavior.

### Gmail returns no refresh token

Disconnect and reconnect with consent. Confirm the application requests offline access and the Google consent screen/user configuration is correct.

### Existing Gmail tokens cannot be decrypted

The `OAUTH_TOKEN_ENCRYPTION_KEY` changed or is invalid. Restore the original key or reconnect affected Gmail accounts.

### Frontend cannot reach the API

- Browser-facing `NEXT_PUBLIC_BACKEND_URL` must use a URL reachable by the browser.
- Server-side `BACKEND_URL` may use `http://backend:8000` inside Compose.
- Verify CORS uses the exact frontend origin.

### PowerShell blocks virtual-environment activation

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
```

### OneDrive causes dependency or permission errors

OneDrive can lock `node_modules` during tests or builds. Pause synchronization temporarily or clone the repository to a non-synchronized development directory such as `C:\dev\ai-email-sales-agent`.

## Limitations and roadmap boundaries

Not implemented:

- Autonomous product selection
- Automatic email sending
- Gmail push notifications
- Durable distributed background queue
- CRM or ERP integration
- Inventory reservation
- Payment processing
- Production object-storage adapter
- Phase 8 functionality

Phase 6 RAG and the deterministic Phase 7 product-candidate comparison are
implemented. Semantic or autonomous product selection is not implemented.

For every production release, rerun the backend/frontend test matrix and the documented multi-role verification for pricing, approval, PDF authorization, Gmail attachments, revisions, stale commercial data, concurrency, and organization isolation.

## License

No license has been declared. Add an appropriate license before distributing or accepting external contributions.
