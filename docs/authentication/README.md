# Authentication

ForgeData uses **Supabase Auth** for sign-in (Google OAuth only) and its
**own** Postgres for everything else. Supabase never sees a job, a question,
or a document — it only ever answers "who is this."

## Trust model

```
Browser --Bearer <Supabase JWT>--> Gateway --X-Forwarded-User-Id, X-Internal-Auth--> Service
```

- **The gateway** (`backend/gateway/`) is the only process a browser reaches
  directly, and the only one that verifies the Supabase JWT
  (`backend/shared/auth.py:decode_supabase_jwt`). It also checks project
  ownership before forwarding — see [below](#project-ownership).
- **Every other service** never sees the JWT. It trusts the
  `X-Forwarded-User-Id` header the gateway attaches, but only once
  `X-Internal-Auth` (a shared secret, `INTERNAL_SERVICE_TOKEN`) confirms the
  request actually came from the gateway and not from wherever else the
  service might be reachable.

Both checks fail differently on purpose:

| Check | Unset behavior | Why |
| --- | --- | --- |
| Gateway JWT verification (`SUPABASE_JWT_SECRET`) | **Fails closed** — every request refused | This is the actual public entry point; there is nothing safe to fall back to. |
| Internal caller check (`INTERNAL_SERVICE_TOKEN`) | **Fails open**, with a startup warning | Keeps local dev and the existing test suite working — the test suite calls each service directly with no gateway in front of it at all (see `backend/tests/conftest.py`). Set it before deploying. |

## Sign-in flow

```mermaid
sequenceDiagram
    participant U as User
    participant FE as Next.js (Netlify)
    participant SB as Supabase Auth
    participant G as Google

    U->>FE: opens a protected route
    FE->>FE: middleware.ts: no session cookie
    FE-->>U: redirect to /auth/login?next=/projects/...
    U->>FE: clicks "Sign in with Google"
    FE->>SB: signInWithOAuth({ provider: "google" })
    SB->>G: redirect to Google consent screen
    G-->>SB: redirect back with an auth code
    SB-->>FE: redirect to /auth/callback?code=...&next=...
    FE->>SB: exchangeCodeForSession(code)
    SB-->>FE: session (sets cookie via @supabase/ssr)
    FE-->>U: redirect to `next` (or /)
    Note over FE,G: On the next API call, the gateway verifies the JWT<br/>and ensure_user_profile() creates/refreshes the profile row.
```

## User profile

A `user_profiles` row is created on first sign-in and refreshed on every
later one — see `backend/gateway/auth.py:ensure_user_profile`, called inside
the `require_user` dependency every proxied request goes through.

```python
# backend/shared/db/models.py
class UserProfileRow(Base):
    __tablename__ = "user_profiles"
    id: str            # the Supabase user id (JWT `sub`) — not a local id
    email: str | None
    full_name: str | None
    avatar_url: str | None
    created_at: datetime
    updated_at: datetime
```

- **Never duplicated** — `id` is the Supabase user id itself, so a repeat
  login is a single indexed `SELECT` + conditional `UPDATE`, not an insert.
- **Minimum useful fields** — email, name, avatar, nothing else. The
  navbar avatar/name shown in `components/auth/UserMenu.tsx` is actually read
  straight from the Supabase session (`user.user_metadata`), not from this
  table — the table exists for the backend to have an owner to attach
  projects to (see below), not to serve the UI.

## Project ownership

`projects.user_id` (nullable, FK → `user_profiles.id`, `ON DELETE SET NULL`)
was added in migration `012_create_user_profiles.py`.

- **New projects** are stamped with the creator's user id
  (`services/project_service/repository.py:create_project`).
- **Existing projects from before auth existed** have `user_id = NULL`.
  They stay reachable by *any* authenticated user rather than becoming
  orphaned or inaccessible — a deliberate legacy/shared state, not a
  security hole, since they predate the concept of an owner entirely. Every
  project created from this point on is isolated to its owner.
- The gateway checks ownership for **every** route that names a project,
  directly (`{project_id}` in the path) or indirectly (`{review_id}`,
  `{output_id}`, `{job_id}` — each resolved to its owning project first). A
  project belonging to someone else answers exactly like one that does not
  exist (`404`), never `403` — that would confirm the id is real. See
  `backend/gateway/auth.py` (`require_project_owner` and friends) and
  `backend/gateway/proxy.py`.
- `project_service` re-derives the same check itself (`_owns` in
  `repository.py`) as defense in depth, rather than trusting the gateway's
  header unconditionally.

## Route protection (frontend)

`middleware.ts` runs on every request before a page renders:

- No session + not on `/auth/*` → redirect to `/auth/login?next=<original path>`.
- Has a session + on `/auth/login` → redirect to `/`.
- Also refreshes the session cookie on every request — skipping this is the
  most common way a Supabase + Next.js app ends up silently logged out
  mid-session.

`AppShell` additionally renders `/auth/*` routes standalone (no sidebar/top
bar chrome), since there is nothing in the nav that makes sense to show
someone who is not signed in yet.

## Required environment variables

### Frontend (`.env.local`)

| Variable | Where to get it | Notes |
| --- | --- | --- |
| `NEXT_PUBLIC_SUPABASE_URL` | Supabase → Project Settings → API → Project URL | Public — safe in the browser bundle |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Same page → Project API keys → `anon` `public` | Public — can only reach Supabase Auth from this app, never ForgeData's own data (see [architecture](../architecture/README.md#data-stores)) |

### Backend (`backend/.env`)

| Variable | Where to get it | Notes |
| --- | --- | --- |
| `SUPABASE_URL` | Same as above | |
| `SUPABASE_JWT_SECRET` | Supabase → Project Settings → API → **JWT Secret (Legacy)** | Secret — verifies tokens locally (HS256), no per-request network call to Supabase |
| `INTERNAL_SERVICE_TOKEN` | Generate yourself: `openssl rand -hex 32` | Secret — same value on every backend service; see [trust model](#trust-model) above |

## Google OAuth setup (one-time, in Supabase + Google Cloud)

1. **Google Cloud Console** → APIs & Services → Credentials → **Create OAuth
   client ID** (Web application).
2. Add an **Authorized redirect URI**:
   `https://YOUR_PROJECT_REF.supabase.co/auth/v1/callback`
   (Supabase's own callback — not ForgeData's `/auth/callback`).
3. Copy the generated **Client ID** and **Client Secret**.
4. **Supabase Dashboard** → Authentication → Providers → **Google** → paste
   both, enable the provider.
5. **Supabase Dashboard** → Authentication → URL Configuration:
   - **Site URL**: your production frontend URL (e.g.
     `https://your-app.netlify.app`).
   - **Redirect URLs**: add every environment's callback —
     `http://localhost:3000/auth/callback` for local dev, and
     `https://your-app.netlify.app/auth/callback` for production. Supabase
     rejects a redirect target that is not on this list.

## Local development

1. Copy `.env.example` → `.env.local` (frontend) and
   `backend/.env.example` → `backend/.env` (backend); fill in the Supabase
   values from above.
2. Add `http://localhost:3000/auth/callback` to Supabase's redirect URL
   allow-list (see step 5 above) if you have not already.
3. `INTERNAL_SERVICE_TOKEN` is optional locally — every service falls back to
   trusting the gateway's header unconditionally, with a startup warning.
   Set it anyway if you want to test the real production posture.
4. Run the stack as usual (`docs/development/README.md`). Sign in with a
   Google account at `http://localhost:3000/auth/login`.

## Production

Set the same variables in Netlify (frontend) and Railway (backend) — see
[deployment](../deployment/README.md) for exactly where. The one thing that
changes between environments is the redirect URL allow-list in Supabase
(step 5 above) and `CORS_ORIGINS` on the gateway, which needs the Netlify
domain added.

## What this does *not* do

- No row-level security, no Supabase client-side data access — every read
  and write of ForgeData's own data goes through the FastAPI gateway.
- No password auth, no email/magic-link — Google OAuth only, by design (the
  brief specifically asked for Google via Supabase).
- No admin/roles system — every authenticated user has the same
  capabilities, scoped to their own projects.
