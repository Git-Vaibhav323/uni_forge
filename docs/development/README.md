# Development

Full local setup, start to a working app in the browser. For the concise
version see the root [`README.md`](../../README.md); for backend
service-by-service detail see [`backend/README.md`](../../backend/README.md).

## Prerequisites

| Tool | Version | Notes |
| --- | --- | --- |
| Node.js | 18+ | Frontend |
| Python | 3.12+ | Backend venv — not 3.14 (deps not yet supported) |
| A Supabase project | — | Required — provides Postgres, object storage, and sign-in. See [authentication](../authentication/README.md#google-oauth-setup-one-time-in-supabase--google-cloud) |

## 1. Configuration

Postgres, object storage, and auth are all Supabase, so there is no local
infrastructure to start:

```bash
cd backend
cp .env.example .env
```

Fill in the `POSTGRES_*`, `OBJECT_STORAGE_*`, and `SUPABASE_*` values from
your Supabase project — the table in
[`backend/README.md`](../../backend/README.md) → **Step 1** says where each
one lives in the dashboard.

Use the **session pooler** host (`aws-0-<region>.pooler.supabase.com`), not
`db.<ref>.supabase.co` — the latter is IPv6-only and hangs on networks
without IPv6.

## 2. Backend environment

Fill in `backend/.env` (copied from `.env.example` above):

- **Database** (required): `POSTGRES_HOST`/`PORT`/`DB`/`USER`/`PASSWORD` from
  Supabase → Database → Connection pooling (session pooler).
- **Object storage** (required): `OBJECT_STORAGE_*` from Supabase → Storage →
  S3 connection. The bucket must already exist.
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
./scripts/run-dev.sh               # Windows: .\scripts\run-dev-detached.ps1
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
cd backend && source .venv/bin/activate && ./scripts/run-dev.sh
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

Tests default to in-memory SQLite, so they need no database of their own. To
run them against Postgres instead (closer to production), point
`TEST_DATABASE_URL` at a scratch database — never the one holding real data,
since the suite creates and drops tables:

```bash
TEST_DATABASE_URL=postgresql+psycopg://user:pass@host:5432/scratch_db pytest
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

### Postgres: connection refused / times out / password authentication failed

- Use the **session pooler** host, not `db.<ref>.supabase.co` (IPv6-only)
- Do not percent-encode `POSTGRES_PASSWORD` — it is passed as a discrete
  connection parameter, so `%` and `!` are taken literally
- Confirm `POSTGRES_USER` is the full `postgres.<project-ref>` form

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

### Upload fails / object storage errors

Check `backend/.env` has every `OBJECT_STORAGE_*` value from `.env.example`,
that `OBJECT_STORAGE_SECURE=true`, and that the bucket named in
`OBJECT_STORAGE_BUCKET` exists under Supabase → Storage. The endpoint is the
S3-compatible one (`https://<ref>.storage.supabase.co/storage/v1/s3`), and
`OBJECT_STORAGE_REGION` must match the project's region.

### `Internal Server Error` on `localhost:3000`

- No `.babelrc` — Next.js uses SWC.
- Corrupt `node_modules`: `rm -rf node_modules .next && npm install`.
- Port 3000 busy: `lsof -ti :3000 | xargs kill -9`.
