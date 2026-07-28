# AI Email Automation and Quotation Agent

Phase 4 of an email automation and quotation platform. It includes the existing
multi-tenant application, encrypted Gmail inbox integration, AI classification,
human-reviewed reply drafts, and structured extraction of sales requirements.
Quotation calculation, quotation PDF generation, RAG, product recommendation,
and automatic email sending are intentionally not implemented.

## Architecture

- `apps/web`: Next.js App Router, TypeScript, and Tailwind CSS status dashboard
- `apps/api`: FastAPI, Pydantic settings, async SQLAlchemy, Alembic, and tests
- `storage`: mounted local document and quotation output directories
- `infrastructure/docker`: home for future container infrastructure extensions
- `docker-compose.yml`: frontend, backend, PostgreSQL, and Redis

The frontend fetches `/api/v1/system/status` on the server for each page request.
The backend checks PostgreSQL with `SELECT 1` and Redis with `PING`.

Phase 1 uses Argon2 password hashing, rotating JWT access/refresh tokens,
revocation-backed logout, tenant-scoped repositories, and role-based write
permissions. All customer and product queries include the authenticated
organization ID.

Phase 2 uses Google OAuth authorization-code flow with offline access. OAuth
state is stored temporarily in Redis, tokens are encrypted with Fernet before
database persistence, and Gmail credentials are never returned by an API
response. Email HTML is sanitized before it reaches the frontend.

## Gmail OAuth setup

Create an OAuth 2.0 Web application in Google Cloud, enable the Gmail API, and
configure this authorized redirect URI exactly:

```text
http://localhost:8000/api/v1/integrations/gmail/callback
```

Add the required values to `.env`:

```dotenv
GMAIL_CLIENT_ID=your-google-client-id
GMAIL_CLIENT_SECRET=your-google-client-secret
GMAIL_REDIRECT_URI=http://localhost:8000/api/v1/integrations/gmail/callback
OAUTH_TOKEN_ENCRYPTION_KEY=your-fernet-key
```

Generate a new encryption key instead of using the development example:

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Keep that key stable. Replacing it makes previously stored OAuth credentials
undecryptable and requires Gmail reconnection. If the Google OAuth consent
screen is in testing mode, add the Gmail address as a test user.

## Prerequisites

- Docker Desktop with Docker Compose v2 (recommended)
- For native development: Node.js 22+, pnpm 10, Python 3.12, PostgreSQL 16, Redis 7

## Quick start with Docker

From the repository root:

```bash
cp .env.example .env
docker compose up --build
```

The backend container applies Alembic migrations automatically before starting.
Add the development seed data after the services are healthy:

```bash
docker compose exec backend python -m app.db.seed
```

Development credentials (local seed data only):

- Admin: `admin@example.com` / `AdminPass123!`
- Sales manager: `manager@example.com` / `ManagerPass123!`

On PowerShell, copy the environment file with:

```powershell
Copy-Item .env.example .env
docker compose up --build
```

Change `JWT_SECRET_KEY` and database credentials before using any shared or
deployed environment. The Gmail and AI values may remain empty at this stage.

To stop containers:

```bash
docker compose down
```

To stop containers and erase local PostgreSQL and Redis volumes:

```bash
docker compose down --volumes
```

## Native development

First copy `.env.example` to `.env`. When services run on the host, change the
hostnames in these values from Docker service names to `localhost`:

```dotenv
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/ai_email_agent
REDIS_URL=redis://localhost:6379/0
```

Start infrastructure only:

```bash
docker compose up -d postgres redis
```

Backend setup and run:

```powershell
cd apps/api
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
alembic upgrade head
python -m app.db.seed
uvicorn app.main:app --reload --port 8000
```

On macOS/Linux, activate Python with `source .venv/bin/activate`.

Frontend setup and run in a second terminal:

```bash
cd apps/web
corepack enable
pnpm install
pnpm dev
```

## Tests and checks

Backend:

```bash
cd apps/api
python -m pytest
```

Frontend:

```bash
cd apps/web
pnpm typecheck
pnpm test
pnpm build
```

Create and apply future database migrations:

```bash
cd apps/api
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

## URLs

- Frontend: <http://localhost:3000>
- Backend health: <http://localhost:8000/health>
- System status: <http://localhost:8000/api/v1/system/status>
- OpenAPI docs: <http://localhost:8000/docs>

Application pages:

- Login: <http://localhost:3000/login>
- Registration: <http://localhost:3000/register>
- Dashboard: <http://localhost:3000/dashboard>
- Customers: <http://localhost:3000/customers>
- Products: <http://localhost:3000/products>
- Organization settings: <http://localhost:3000/settings/organization>
- User management: <http://localhost:3000/settings/users>
- Email connection: <http://localhost:3000/settings/email>
- Business inbox: <http://localhost:3000/inbox>

## Phase 2 verification

After configuring Google OAuth:

1. Sign in and open `/settings/email`.
2. Click **Connect Gmail**, approve `gmail.readonly` and `gmail.send`, then
   confirm the connected address appears.
3. Click **Sync inbox** and open `/inbox`.
4. Open a thread, write a reply, and click **Save local draft**.
5. Review it and click **Send email**. The application never sends a draft
   automatically.

Useful API endpoints:

```text
GET  /api/v1/integrations/gmail/connect
GET  /api/v1/integrations/gmail/callback
GET  /api/v1/integrations/gmail/status
POST /api/v1/integrations/gmail/disconnect
POST /api/v1/email/sync
GET  /api/v1/email/threads
GET  /api/v1/email/threads/{thread_id}
POST /api/v1/email/threads/{thread_id}/draft-reply
POST /api/v1/email/drafts/{draft_id}/send
```

When all services are healthy, the system endpoint returns:

```json
{
  "api": "connected",
  "database": "connected",
  "redis": "connected"
}
```

## Environment validation

Backend settings are validated during startup. Required URLs must be valid,
`APP_ENV` must be one of `development`, `test`, `staging`, or `production`, the
database URL must use the async PostgreSQL driver, and `JWT_SECRET_KEY` must
contain at least 32 characters. Startup fails early with a Pydantic validation
message when configuration is invalid.

## Common setup errors

### `.env` file not found

Copy `.env.example` to `.env` in the repository root before running Compose.

### Database or Redis shows `disconnected`

Run `docker compose ps` and inspect logs with `docker compose logs postgres redis
backend`. For native development, use `localhost` in `DATABASE_URL` and
`REDIS_URL`; inside Compose, use the service names `postgres` and `redis`.

### Port already in use

Stop the process using ports 3000, 8000, 5432, or 6379, or change the host-side
port mapping in `docker-compose.yml`.

### PostgreSQL password changed but login still fails

PostgreSQL credentials are initialized only when its data volume is first
created. For disposable local data, run `docker compose down --volumes`, then
start again. This deletes the local development database.

### Frontend reports disconnected during startup

Wait for the backend health check to complete and refresh the page. If running
natively, ensure `BACKEND_URL=http://localhost:8000` is available to the Next.js
server process.

### PowerShell blocks virtual environment activation

Use `Set-ExecutionPolicy -Scope Process Bypass`, then activate again, or invoke
the virtual environment executables directly.

## Current folder structure

```text
ai-email-sales-agent/
├── apps/
│   ├── web/
│   │   ├── app/
│   │   ├── components/
│   │   ├── lib/
│   │   ├── services/
│   │   ├── types/
│   │   ├── public/
│   │   ├── Dockerfile
│   │   └── package.json
│   └── api/
│       ├── app/
│       │   ├── api/v1/
│       │   ├── core/
│       │   ├── db/
│       │   ├── models/
│       │   ├── schemas/
│       │   ├── services/
│       │   ├── repositories/
│       │   ├── integrations/
│       │   ├── agents/
│       │   ├── workers/
│       │   └── main.py
│       ├── alembic/
│       ├── tests/
│       ├── requirements.txt
│       └── Dockerfile
├── storage/
│   ├── documents/
│   └── quotations/
├── infrastructure/docker/
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```
## Phase 3: AI-assisted email review

Phase 3 adds organization-isolated email classification and professional reply drafts. AI-generated replies are never sent automatically: a permitted reviewer must inspect and approve a complete draft before an authenticated user can explicitly send it through the existing Gmail thread.

Configure the provider in `.env`:

```env
AI_PROVIDER=openai
AI_API_KEY=your-provider-key
AI_MODEL=gpt-4.1-mini
AI_TIMEOUT_SECONDS=30
AI_MAX_RETRIES=2
AI_TEMPERATURE=0.2
AUTO_ANALYZE_INCOMING_EMAILS=false
AUTO_GENERATE_REPLY_DRAFTS=false
AI_REDACT_SENSITIVE_DATA=true
```

Keep both automation flags disabled for a fully manual workflow. When automatic analysis or draft generation is enabled, sending still requires explicit approval and an explicit Send action.

Manual verification:

1. Connect Gmail and synchronize an incoming message.
2. Open its inbox thread and select **Analyze**.
3. Review the category, confidence, urgency, requested actions, customer match, and any security warning.
4. Select a tone and generate a reply.
5. Review and edit the complete draft, then save changes.
6. Approve the draft with an admin, sales manager, or reviewer account.
7. Confirm Send is unavailable before approval and enabled after approval.
8. Select **Send approved reply** and confirm it remains in the original Gmail thread.

AI provider calls are mocked by automated tests; tests never send confidential email content to a real provider.
