# Deployment

```
Frontend  → Netlify   (Next.js App Router, SSR via the Netlify Next.js Runtime)
Backend   → Railway   (9 FastAPI processes, one container — see below)
Auth/DB/Storage → Supabase (or your own Postgres + S3-compatible storage)
```

This describes the deployment this codebase is actually built for —
`netlify.toml` and `backend/railway.json` at the repo root implement exactly
this. Nothing here is aspirational.

## Before you start

You need, in order:

1. A Supabase project with Google OAuth configured — see
   [authentication → Google OAuth setup](../authentication/README.md#google-oauth-setup-one-time-in-supabase--google-cloud).
   Do this first: Railway needs `SUPABASE_JWT_SECRET` and the frontend needs
   the project URL/anon key.
2. A Railway account, with the backend's database and object storage decided
   — either Supabase's own Postgres/Storage (simplest — one project for
   everything) or separate services.
3. A Netlify account.

## 1. Backend → Railway

The backend is 9 separate FastAPI processes (gateway + 8 services). Deploying
each as its own Railway service is the most faithful to the architecture but
also the most expensive and the most moving parts. This repo ships the
pragmatic middle ground: **one Railway service, one container, all 9
processes** — `backend/scripts/start-prod.sh` starts the 8 internal services
bound to `127.0.0.1`, then execs the gateway bound to Railway's `$PORT`
(the only port Railway actually routes traffic to).

**Trade-off, stated plainly**: if an internal service crashes, the gateway's
own `/health` still reports healthy (it only checks itself) — Railway will
not restart the container for you, and the routes that service handled will
502 until something else restarts it. Fine for a small deployment. For real
production traffic, split into one Railway service per backend service
instead (each with its own `startCommand`, e.g.
`uvicorn services.evidence_service.main:app --host 0.0.0.0 --port $PORT`) and
point the gateway's `*_SERVICE_URL` variables at their Railway-internal
hostnames instead of `localhost`.

### Setup

1. **New Railway project** → Deploy from GitHub repo.
2. Set the service's **root directory** to `backend/` (Railway reads
   `backend/railway.json` from there — build via Nixpacks, auto-detected from
   `requirements.txt`).
3. **Environment variables** (Railway dashboard → Variables):

   | Variable | Value |
   | --- | --- |
   | `POSTGRES_*` | Supabase session pooler (see `backend/README.md` → **Supabase setup**) |
   | `OBJECT_STORAGE_*` | Supabase Storage (S3 connection) |
   | `CORS_ORIGINS` | Your Netlify URL, e.g. `https://your-app.netlify.app` |
   | `SUPABASE_URL` | Project Settings → API → Project URL. Required — projects on the newer JWT Signing Keys sign tokens ES256, verified against this host's JWKS endpoint |
   | `SUPABASE_JWT_SECRET` | JWT Keys → **Legacy JWT Secret** tab. Only used for legacy HS256 tokens; harmless to set either way |
   | `INTERNAL_SERVICE_TOKEN` | Any long random value — `openssl rand -hex 32`, or `python -c "import secrets; print(secrets.token_hex(32))"` on Windows. **Required** in production, unlike local dev |
   | `LLM_PROVIDER` / `LLM_API_KEY` | Optional — question wording |
   | `GROQ_API_KEY` / `GEMINI_API_KEY` / `OPENROUTER_API_KEY` | Optional — report generation fallback chain |

   Do **not** set `PROJECT_SERVICE_URL`/`FILE_SERVICE_URL`/etc. — the
   defaults (`http://localhost:800X`) are correct for the bundled
   single-container deployment.

4. Railway auto-detects `PORT` and injects it — `start-prod.sh` already reads
   `${PORT:-8000}` for the gateway.
5. Deploy. `start-prod.sh` runs `alembic upgrade head` before starting
   anything, so migrations apply on every deploy automatically.
6. Verify: `curl https://your-railway-domain/health` → `{"status":"ok","mode":"gateway"}`.

### What was checked/fixed for Railway readiness

- **Startup command**: `backend/scripts/start-prod.sh` (no `--reload`,
  correct `--host 0.0.0.0` for the gateway).
- **PORT handling**: gateway binds `${PORT:-8000}`; internal services stay on
  fixed `127.0.0.1` ports (never publicly exposed by Railway).
- **CORS**: configurable via `CORS_ORIGINS`, already read from env — just
  needs the Netlify domain added.
- **Database connection pooling**: `backend/shared/db/session.py` already
  sets `pool_size=5, max_overflow=5, pool_recycle=280` for Postgres — tuned
  for a handful of concurrent connections, appropriate for one container.
- **Migrations**: run automatically on every deploy (`start-prod.sh`).
- **Health endpoint**: `GET /health` on the gateway, used as Railway's
  healthcheck path (`backend/railway.json`).
- **Timeouts**: the gateway's own proxy timeouts (per-route, 15s–300s
  depending on the operation) are unchanged from local dev — they were
  already sized for the slowest real operation on each route (catalog
  enrichment gets 300s, a poll gets 15s).
- **No localhost assumptions blocking production**: the only `localhost`
  references left are the *correct* defaults for same-container internal
  routing (see above) and one line of help text in `app/settings/page.tsx`
  telling a local-mock-mode user what to type into `.env.local` — not a
  runtime dependency.

## 2. Frontend → Netlify

1. **New site from Git** → select the repo. Netlify detects
   `netlify.toml` at the root automatically.
2. **Environment variables** (Site settings → Environment variables):

   | Variable | Value |
   | --- | --- |
   | `NEXT_PUBLIC_API_BASE_URL` | Your Railway gateway URL, e.g. `https://your-app.up.railway.app` |
   | `NEXT_PUBLIC_SUPABASE_URL` | From your Supabase project |
   | `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Project Settings → API → `anon` `public` key |

3. Deploy. `netlify.toml` sets `command = "npm run build"`,
   `publish = ".next"`, and the `@netlify/plugin-nextjs` plugin — this is
   what turns `middleware.ts` and `app/auth/callback/route.ts` into Netlify
   Edge Functions/Functions. **Do not** add `output: "export"` to
   `next.config.js` — that disables both and breaks the whole auth flow.
4. Once deployed, go back to Supabase (Authentication → URL Configuration)
   and add `https://your-app.netlify.app/auth/callback` to the redirect URL
   allow-list, and set **Site URL** to the Netlify domain.

### What was checked/fixed for Netlify readiness

- **Production build**: `npm run build` verified clean (see
  [Part 9 verification](#) in the root README).
- **Client/server env boundary**: only `NEXT_PUBLIC_*` variables reach the
  browser; `lib/supabase/server.ts` (used only in the server-side OAuth
  callback route) reads the same two public variables, not a secret —
  there is no server-only Supabase secret in this app at all (see
  [authentication](../authentication/README.md)).
- **OAuth redirect in production**: `app/auth/login/page.tsx` builds the
  redirect URL from `window.location.origin`, so it is correct on whatever
  domain the app is actually running on — nothing hardcoded to localhost.
- **Routing on Netlify**: App Router + the Next.js Runtime plugin handles
  this; no custom `_redirects` needed.
- **API base URL configurable**: `NEXT_PUBLIC_API_BASE_URL`, already the
  existing pattern (this predates the auth work).
- **No hardcoded dev URLs**: confirmed via a repo-wide search — the only
  `localhost` string left in `app/**`/`components/**`/`lib/**` is help text,
  not a runtime value (see the Railway section above).
- **Static assets**: unchanged, served through Next's normal pipeline.

## 3. Supabase configuration

If using Supabase for the database and storage too (not just Auth):

- **Database**: Project Settings → Database → Connection string → **Session
  pooler** (port 5432, not the 6543 transaction pooler — SQLAlchemy/Alembic
  need session mode). Full steps in `backend/README.md` → **Switch to
  Supabase**.
- **Storage**: create a private bucket named `forgedata`, generate S3 access
  keys (Storage → S3 Access Keys), set `OBJECT_STORAGE_*` on Railway.
- **Auth**: see [authentication](../authentication/README.md) in full.

## Production checklist

- [ ] Supabase project created, Google provider enabled, redirect URLs include the production Netlify domain
- [ ] Railway: all variables in the table above set, `INTERNAL_SERVICE_TOKEN` generated (not left unset)
- [ ] Railway: `CORS_ORIGINS` includes the production Netlify domain
- [ ] Railway: `alembic upgrade head` confirmed applied (check the deploy log — `start-prod.sh` runs it automatically)
- [ ] Netlify: all 3 `NEXT_PUBLIC_*` variables set
- [ ] Netlify: build succeeds, `/auth/login` loads, "Sign in with Google" completes and lands back in the app
- [ ] A fresh sign-in shows up in `user_profiles` (query it, or just confirm the navbar shows the right name/avatar)
- [ ] Create a project as one user, confirm a second Google account cannot see it by guessing/changing the URL
- [ ] `curl https://your-railway-domain/health` returns `200`
- [ ] No secrets present in any committed file — see
      [Part 8: security review](../../README.md#security-considerations) in
      the root README
