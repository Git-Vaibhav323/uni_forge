# Development

Full local setup, start to a working app in the browser. For the concise
version see the root [`README.md`](../../README.md); for backend
service-by-service detail see [`backend/README.md`](../../backend/README.md).

## Prerequisites

| Tool | Version | Notes |
| --- | --- | --- |
| Node.js | 18+ | Frontend |
| Python | 3.12+ | Backend venv — not 3.14 (deps not yet supported) |
| Docker | Colima or Docker Desktop | Optional if you use Supabase for Postgres + Storage; otherwise local Postgres + MinIO |
| A Supabase project | — | Required for sign-in — see [authentication](../authentication/README.md#google-oauth-setup-one-time-in-supabase--google-cloud) |

## 1. Infrastructure

```bash
cd backend
cp .env.example .env
docker compose up -d
docker compose ps    # postgres + minio should be running/healthy
```

Postgres runs on host port **5433** (not 5432) to avoid clashing with a local
Postgres install or Colima.

Using Supabase for Postgres/Storage instead of local Docker? See
`backend/README.md` → **Switch to Supabase**.

## 2. Backend environment

Fill in `backend/.env` (copied from `.env.example` above):

- **Database**: local Docker default works as-is, or set `POSTGRES_*`/`DATABASE_URL` for Supabase.
- **Object storage**: local MinIO default works as-is, or set `OBJECT_STORAGE_*` for Supabase Storage.
- **Auth** (required for sign-in to work): `SUPABASE_URL`, `SUPABASE_JWT_SECRET`,
  `INTERNAL_SERVICE_TOKEN` — see [authentication](../authentication/README.md#required-environment-variables).
  The app boots without these, but every API call will `401`.
- **LLM** (optional): `LLM_PROVIDER`/`LLM_API_KEY` for question wording, plus
  `GROQ_API_KEY`/`GEMINI_API_KEY`/`OPENROUTER_API_KEY` for report generation
  — see [architecture](../architecture/README.md#ai-provider-fallback).

## 3. Backend — Python venv + migrations

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head               # must use venv alembic, not system python
```

Verify:

```bash
which alembic    # → .../backend/.venv/bin/alembic
python --version # → Python 3.12.x
```

## 4. Backend — start every service

```bash
cd backend
source .venv/bin/activate
./scripts/run-dev.sh               # Windows: .\scripts\run-dev.ps1
```

Starts the gateway (:8000) and all 8 internal services (:8001–:8008) with
`--reload`. Verify:

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/api/projects   # 401 without a token — expected once auth is configured
```

API docs: `http://127.0.0.1:8000/docs` (per-service; the gateway itself has
no OpenAPI schema of its own since it is a pure proxy — hit each service's
own `:800X/docs` for its actual schema).

## 5. Frontend

```bash
cp .env.example .env.local     # repo root
npm install
npm run dev
```

`.env.local` needs:

```
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
NEXT_PUBLIC_SUPABASE_URL=https://YOUR_PROJECT_REF.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your_supabase_anon_public_key
```

Open `http://localhost:3000` — you land on `/auth/login`. Sign in with
Google, then create a job.

Without the two `NEXT_PUBLIC_SUPABASE_*` variables, the login page renders a
clear "sign-in is not configured" message rather than crashing — useful if
you are only working on non-auth frontend code and have not set up a
Supabase project yet, but you will not be able to reach any protected route
past the login page.

Without `NEXT_PUBLIC_API_BASE_URL`, the UI runs in **mock mode** against
`lib/mock-data.ts` — no backend, no Supabase, fully clickable. Useful for UI
work in isolation. See `docs/development/demo-data-notes.md` for what the
seed data demonstrates.

## Everyday startup

```bash
cd backend && docker compose up -d && source .venv/bin/activate && ./scripts/run-dev.sh
```

```bash
npm run dev   # repo root, separate terminal
```

After pulling new backend migrations:

```bash
cd backend && source .venv/bin/activate && alembic upgrade head
```

## Testing

**Backend** (from `backend/`, venv active):

```bash
pytest                  # everything — unit + module, ~465 tests
pytest tests/unit       # fast, no DB
pytest tests/module     # hits each service directly via TestClient (SQLite in-memory)
```

Module tests **do not** go through the gateway — each service is tested in
isolation via `fastapi.testclient.TestClient` (see `backend/tests/conftest.py`).
This is also why `INTERNAL_SERVICE_TOKEN` failing open when unset matters:
without that, every one of these tests would need to inject the header
itself. There is no dedicated gateway test suite — the gateway's own
JWT-verification and ownership logic is exercised through the running app,
not pytest, since it depends on a real Supabase-issued token.

Postgres-backed test run (optional, closer to production):

```bash
TEST_DATABASE_URL=postgresql+psycopg://forgedata:forgedata@localhost:5433/forgedata pytest
```

**Frontend**:

```bash
npm run typecheck   # tsc --noEmit
npm run lint         # next lint
npm run build        # production build — also runs the type check
```

There is no frontend unit test suite in this repo; `build`/`typecheck`/`lint`
are the verification gates.

## Troubleshooting

### `alembic`: `ModuleNotFoundError: No module named 'psycopg'`

System Python is being used, not the venv.

```bash
source .venv/bin/activate
which alembic   # must point to backend/.venv/bin/alembic
```

### Postgres: connection refused / password authentication failed

- Start Docker: `colima start` or open Docker Desktop
- `cd backend && docker compose up -d`
- Confirm port **5433** in `backend/.env`, not 5432

### Frontend redirects to `/auth/login` in a loop, or 500s on every page

`NEXT_PUBLIC_SUPABASE_URL`/`NEXT_PUBLIC_SUPABASE_ANON_KEY` are missing or
wrong — `middleware.ts` cannot read a session without them. Check
`.env.local`, then restart `npm run dev` (env changes need a restart, not
just a browser refresh).

### Every API call returns 401 even after signing in

`SUPABASE_JWT_SECRET` in `backend/.env` does not match the value in your
Supabase project (Project Settings → API → **JWT Secret (Legacy)**), or it is
unset — the gateway logs a warning at startup if so. Restart the backend
after fixing it.

### Google sign-in redirects to an error page

The redirect URL is not on Supabase's allow-list. Add
`http://localhost:3000/auth/callback` (and your production URL) under
Authentication → URL Configuration → Redirect URLs in the Supabase
dashboard.

### Upload fails / MinIO errors

```bash
cd backend && docker compose up -d && docker compose ps
```

MinIO console: `http://127.0.0.1:9001` (`forgedata` / `forgedata`).

### `Internal Server Error` on `localhost:3000`

- No `.babelrc` — Next.js uses SWC.
- Corrupt `node_modules`: `rm -rf node_modules .next && npm install`.
- Port 3000 busy: `lsof -ti :3000 | xargs kill -9`.
