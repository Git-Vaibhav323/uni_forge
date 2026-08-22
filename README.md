# ForgeData

Evidence-grounded product intelligence for industrial equipment and
non-industrial projects alike (replacement specs, RFQs, datasheets, BOMs,
tech migrations, catalog enrichment). Turns fragmented source material — PDF
datasheets, product photos, incomplete CSV catalogs, web pages — into a
complete, validated, human-approved output.

Every field carries its source. Nothing gets invented. Conflicts and
high-risk fields always pause for a person.

> **Full documentation lives in [`docs/`](docs/)** — this README is the
> map and the fast path to running it locally. See
> [`docs/architecture/README.md`](docs/architecture/README.md) for the full
> system design with diagrams, [`context.md`](context.md) for the governing
> data rules, and [`backend/README.md`](backend/README.md) for
> service-by-service backend detail.

---

## 1. Project overview

ForgeData runs a goal-driven loop, not a one-shot extraction:

```
Sign in → define goal → ingest documents (upload / web URL / pasted HTML)
   → extract facts + evidence (never invent)
   → check completeness → ask the single most important missing question
   → validate answer → update the record → repeat
   → pause for human approval on conflicts / high-risk fields
   → generate the final output → QA gate → download
```

Three rules shape everything else in the codebase (see
[`context.md`](context.md) for the full list):

1. **Evidence-first** — every field carries its source (document/URL, page,
   quoted text, confidence, status). Nothing renders as a bare value.
2. **Abstention over hallucination** — a field is `missing`, `conflicting`,
   or `needs_review` rather than guessed.
3. **Bulk-fix propagation** — one human correction can apply across every
   sibling record that shares the same extraction error.

## 2. Core features

- **Google sign-in** via Supabase Auth — every job is owned by the user who
  created it.
- **Adaptive questions** — one at a time, rule-based with an optional LLM for
  contextual wording, goal- and category-aware.
- **Evidence extraction** — PDFs, web pages, and (optionally) OCR'd nameplate
  photos, each producing a cited attribute, never a bare value.
- **Review holds** — a conflict or an unevidenced safety-critical field stops
  for a person; bulk propagation applies one correction across sibling jobs.
- **Compatibility + BOM** — requirement vs. rated-value checks, with
  `unknown` as a first-class abstention rather than a guessed pass/fail.
- **Report generation** — a QA-gated, citation-only document; a catalog job's
  deliverable is the 252-column Unilog delivery format instead.
- **Background pre-generation** — a report starts generating the moment a job
  is ready, so Print is often instant.
- **Full-screen, unmissable loading states** for review decisions and report
  generation — no operation looks frozen.
- **Catalog enrichment** — a messy 6-column feed classified, brand-resolved,
  and expanded into the full delivery schema, cell by cell, with a reason for
  every blank.

## 3. Architecture

```mermaid
flowchart LR
    User(("User")) --> FE["Next.js<br/>Netlify"]
    FE --> GW["FastAPI Gateway<br/>Railway"]
    GW --> Svcs["8 backend services<br/>(same container)"]
    FE -.OAuth.-> SB[("Supabase<br/>Auth")]
    GW --> SB
    Svcs --> AI["Groq / Gemini /<br/>OpenRouter"]
```

Full diagrams (request flow, job queue, AI fallback, data stores) are in
[`docs/architecture/README.md`](docs/architecture/README.md).

## 4. Tech stack

| Layer | Stack |
| --- | --- |
| Frontend | Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, Recharts, GSAP |
| Auth | Supabase Auth (Google OAuth), `@supabase/ssr` |
| Backend | FastAPI, Pydantic, SQLAlchemy 2, Alembic, `httpx` (gateway proxy) |
| Database | Supabase Postgres (PostgreSQL 16) |
| Object storage | Supabase Storage (S3-compatible API) |
| AI | Gemini (input phase); Groq → Gemini → OpenRouter fallback chain (report phase) |
| Testing | pytest (backend, ~465 tests), `tsc`/`eslint`/`next build` (frontend) |
| Deployment | Netlify (frontend), Railway (backend) |

## 5. Application workflow

A guided, linear workflow, not equal tabs — a job is opened like a case
file, answered, grounded in evidence, and lands on a report dashboard.

```
Jobs hub → New job → Questions → Evidence → [Review] → Report
   /      /projects/new                     only if      /dashboard
                                            holds exist
```

| Step | Route | Purpose |
| --- | --- | --- |
| Sign in | `/auth/login` | Google OAuth — public, the only unauthenticated route besides its callback |
| Hub | `/` | Job cards + filters + **Start new job** — protected |
| New job | `/projects/new` | Name, work type, deliverable, optional files |
| Setup | `/projects/[id]/setup` | Recap of how the job was opened; add more files |
| Questions | `/projects/[id]/questions` | One question at a time |
| Evidence | `/projects/[id]/evidence` | Uploads, web URLs, cited fields, re-scan |
| Review | `/projects/[id]/review` | Only when the backend reports holds |
| Report | `/projects/[id]/dashboard` | Charts, gaps, download — full-screen loader while generating |

`/projects/[id]` resolves to wherever the job actually stands — a generated
job opens its report, an unfinished one resumes at its first open question.
Review is conditional: inserted into the stepper only when
`project.pendingApprovalsCount > 0`, `conflictsCount > 0`, or a review item
is still open (`lib/workflow.ts`).

## 6. Authentication

Supabase Auth, Google OAuth only. The gateway is the sole service that
verifies a session; everything behind it trusts the gateway via a shared
internal secret. Full detail, sequence diagrams, and the exact env vars are
in [`docs/authentication/README.md`](docs/authentication/README.md) —
short version:

- **Sign-in**: `/auth/login` → Google → Supabase → `/auth/callback` → session
  cookie → redirected to wherever you were headed.
- **Route protection**: `middleware.ts` redirects any unauthenticated
  request on a non-`/auth` route to `/auth/login?next=<path>`.
- **Backend verification**: the gateway checks the Supabase JWT
  (`SUPABASE_JWT_SECRET`) on every request and refuses (fails closed) if it
  is not configured — this is not optional in production.
- **Profile**: created/refreshed on first sign-in, keyed by the Supabase user
  id, never duplicated.
- **Project isolation**: every project is stamped with its creator; the
  gateway returns `404` (not `403`) for a project someone else owns, whether
  reached directly or through a review/output/job id. Projects created
  before auth existed have no owner and stay reachable by anyone signed
  in — a deliberate legacy state, documented in
  [`docs/authentication/README.md`](docs/authentication/README.md#project-ownership).

## 7. Backend/service architecture

Nine independent FastAPI apps behind one gateway — see
[`backend/README.md`](backend/README.md) for the complete breakdown
(routes, DB tables, per-service test commands):

```
Frontend → gateway :8000 → project-service   :8001  (jobs CRUD)
                          → file-service      :8002  (uploads + object storage)
                          → question-service  :8003  (hybrid question engine)
                          → evidence-service  :8004  (cited attributes + catalog)
                          → review-service    :8005  (conflict / high-risk holds)
                          → generation-service :8008 (outputs + QA gate + download)

relationship-service :8006  (variants, compatibility, BOM) — internal only
vision-service       :8007  (nameplate OCR inspection) — internal only
```

Long-running work (extraction, catalog enrichment, report generation) runs
behind a `202 + job id` response and a poll loop
(`backend/shared/task_jobs.py`) rather than holding the HTTP request open.

## 8. Database/storage architecture

- **Postgres** — every ForgeData table (`projects`, `documents`,
  `attributes`, `questions`, `review_items`, `outputs`, `task_jobs`,
  `catalog_lines`, `user_profiles`, …), managed by Alembic (`backend/alembic/`,
  migrations `001`–`012`).
- **Object storage** — uploaded documents and generated report artifacts,
  S3-compatible API (Supabase Storage).
- **Supabase Auth** is a separate concern from both — it never holds
  ForgeData's own data, and ForgeData never reads/writes through Supabase's
  REST/RLS layer, only through its own SQLAlchemy connection to Postgres.

## 9. AI provider/fallback architecture

Two independently configured chains — see
[`docs/architecture/README.md#ai-provider-fallback`](docs/architecture/README.md#ai-provider-fallback)
for the diagram:

- **Input phase** (question wording): single provider, `LLM_PROVIDER`,
  recommended Gemini. Optional — rules cover it when off.
- **Report phase** (`generation-service`): **Groq → Gemini → OpenRouter**,
  built from whichever `GROQ_API_KEY`/`GEMINI_API_KEY`/`OPENROUTER_API_KEY`
  are set; falls back to the legacy single-provider pair if none are.
  Implemented as a linked-list `LlmSettings.fallback` in
  `backend/shared/llm_ranker.py`, so `complete_json` walks the chain with
  zero signature changes anywhere it is called from.

Every call has its own timeout and a rule-based fallback — no report or
question ever hard-fails because an AI provider is unreachable.

## 10. Caching/performance approach

- **Frontend request cache** (`lib/api.ts`) — short-TTL in-memory GET cache +
  in-flight dedupe, invalidated explicitly on every write.
- **Report pre-generation** — starts in the background
  (`components/job/JobProvider.tsx` + `lib/api.ts:prefetchOutput`) the moment
  a job is ready to generate, so clicking Print often just picks up an
  already-finished (or already-running) artifact. Any action that changes
  the record discards the prefetch.
- **Backend session-scoped memoization** — `load_catalog_parts_for_project`
  (replacement-recommendation jobs) caches on the SQLAlchemy session, cutting
  up to 3 redundant S3-reads-and-CSV-parses per report to 1.
- **Duplicate document-excerpt reads eliminated** in `generate_output` — a
  second, unconditional re-fetch of document text (S3 + PDF/OCR) was removed
  in favor of reusing the first read.

No external cache (Redis, etc.) — the per-session data volume does not
justify it; see [`docs/architecture/README.md#caching`](docs/architecture/README.md#caching).

## 11. Project structure

```
forge/
├── app/                    Next.js pages (workflow routes)
│   ├── auth/                login, OAuth callback
│   └── projects/[projectId]/  setup · questions · evidence · review · dashboard
├── components/
│   ├── auth/                 AuthProvider, UserMenu
│   ├── job/                  stepper, context menu, job shell/provider
│   ├── dashboard/             report dashboard + charts
│   └── ...                    catalog, questions, evidence, review, outputs, ui, shared
├── lib/
│   ├── types.ts               canonical schema (kept in sync with backend/shared/schemas.py)
│   ├── api.ts                 mock/live seam, request caching, report prefetch
│   ├── supabase/               browser + server Supabase clients
│   ├── workflow.ts             step model, conditional Review, resume routing
│   └── analytics.ts            dashboard data, derived client-side
├── middleware.ts             route protection
├── backend/
│   ├── gateway/               public API :8000 — auth, ownership checks, proxying
│   ├── shared/                 schemas, DB models, question engine, auth, task queue
│   ├── services/               9 independent FastAPI apps
│   ├── alembic/                 migrations 001–012
│   ├── scripts/                 run-dev.sh (local), start-prod.sh (Railway)
│   └── README.md               backend service-by-service detail
├── docs/
│   ├── architecture/            system design, diagrams, design tokens
│   ├── api/                     route table, auth requirement
│   ├── authentication/          full auth flow, Google OAuth setup, env vars
│   ├── deployment/               Netlify + Railway + Supabase, checklist
│   ├── development/               full local setup, troubleshooting
│   └── testing/                   suite structure, delivery-format scorecard
├── context.md                 governing data rules
├── netlify.toml                frontend deploy config
└── backend/railway.json         backend deploy config
```

## 12. Local development setup

```bash
# Backend — Postgres and object storage are Supabase, so there is no
# local infra to start; fill backend/.env in first (see §13).
cd backend && cp .env.example .env
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && alembic upgrade head
./scripts/run-dev.sh                # Windows: .\scripts\run-dev-detached.ps1

# Frontend (separate terminal, repo root)
cp .env.example .env.local
npm install && npm run dev
```

Open `http://localhost:3000` — you land on `/auth/login`. This needs a
Supabase project first; see
[§20 Google OAuth configuration](#20-google-oauth-configuration) below. Full
walkthrough with every failure mode: [`docs/development/README.md`](docs/development/README.md).

## 13. Environment variables

Two files, copied from their `.example`:

- **`backend/.env`** (from `backend/.env.example`) — database, object
  storage, LLM providers, and (at the bottom of the file) auth:
  `SUPABASE_URL`, `SUPABASE_JWT_SECRET`, `INTERNAL_SERVICE_TOKEN`.
- **`.env.local`** (repo root, from `.env.example`) — `NEXT_PUBLIC_API_BASE_URL`
  and the two public Supabase variables, `NEXT_PUBLIC_SUPABASE_URL` /
  `NEXT_PUBLIC_SUPABASE_ANON_KEY`.

Full table with where to get each value:
[`docs/authentication/README.md#required-environment-variables`](docs/authentication/README.md#required-environment-variables).

**Never commit `.env` or `.env.local`** — both are gitignored. `.env.example`
files carry placeholders only, never real secrets.

## 14. Database migrations

```bash
cd backend && source .venv/bin/activate && alembic upgrade head
```

12 migrations (`backend/alembic/versions/001`–`012`), one per schema change,
newest being `012_create_user_profiles.py` (adds `user_profiles` and
`projects.user_id` for auth). Run automatically on every Railway deploy via
`scripts/start-prod.sh`; run manually after pulling new ones locally.

## 15. Testing

```bash
# Backend (from backend/, venv active)
pytest

# Frontend (repo root)
npm run typecheck && npm run lint && npm run build
```

~465 backend tests (unit + module), no frontend unit suite —
`typecheck`/`lint`/`build` are the frontend gate. Full breakdown, what is and
is not covered (the gateway's auth logic is not exercised by pytest — see
why): [`docs/testing/README.md`](docs/testing/README.md).

## 16. Deployment

```
Frontend → Netlify
Backend  → Railway (one container, 9 processes — see docs/deployment)
Database/Auth/Storage → Supabase
```

Full step-by-step, every required variable, and the production checklist:
[`docs/deployment/README.md`](docs/deployment/README.md).

## 17. Netlify configuration

`netlify.toml` at the repo root: `npm run build`, publish `.next`,
`@netlify/plugin-nextjs` (turns `middleware.ts` and the OAuth callback route
into Netlify Edge Functions/Functions — do not set `output: "export"` in
`next.config.js`, it disables both).

Required env vars (Site settings → Environment variables):
`NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_SUPABASE_URL`,
`NEXT_PUBLIC_SUPABASE_ANON_KEY`.

## 18. Railway configuration

`backend/railway.json`: Nixpacks build, `bash scripts/start-prod.sh` start
command, `/health` healthcheck. Set the service's root directory to
`backend/`. Required env vars and the single-container trade-off are in
[§16](#16-deployment) → [`docs/deployment/README.md`](docs/deployment/README.md).

## 19. Supabase configuration

One project covers Auth always, and optionally Database + Storage too. Steps
for all three: [`docs/deployment/README.md#3-supabase-configuration`](docs/deployment/README.md#3-supabase-configuration)
and, for the full Postgres connection-string walkthrough,
[`backend/README.md` → Switch to Supabase](backend/README.md#switch-to-supabase-postgres--storage).

## 20. Google OAuth configuration

Google Cloud Console → OAuth client → redirect URI is Supabase's own
callback (`https://YOUR_PROJECT_REF.supabase.co/auth/v1/callback`), then
paste the client ID/secret into Supabase's Google provider settings, then add
*ForgeData's* callback URLs (`http://localhost:3000/auth/callback` and your
production URL) to Supabase's redirect allow-list. Full walkthrough:
[`docs/authentication/README.md#google-oauth-setup-one-time-in-supabase--google-cloud`](docs/authentication/README.md#google-oauth-setup-one-time-in-supabase--google-cloud).

## 21. Production checklist

- [ ] Supabase: Google provider enabled, redirect URLs include the production domain
- [ ] Railway: `SUPABASE_JWT_SECRET`, `INTERNAL_SERVICE_TOKEN` set (not left unset)
- [ ] Railway: `CORS_ORIGINS` includes the production Netlify domain
- [ ] Netlify: all 3 `NEXT_PUBLIC_*` variables set
- [ ] Sign-in works end to end on the production URL; a second Google account cannot see the first's projects
- [ ] `curl https://your-railway-domain/health` → `200`

Full checklist: [`docs/deployment/README.md#production-checklist`](docs/deployment/README.md#production-checklist).

## 22. Troubleshooting

Common issues (migration errors, Postgres connection, sign-in loops, 401s,
object storage, Netlify/Railway-specific) with fixes:
[`docs/development/README.md#troubleshooting`](docs/development/README.md#troubleshooting).

## 23. Security considerations

- **Auth fails closed at the gateway** — an unset `SUPABASE_JWT_SECRET`
  refuses every request rather than silently letting traffic through
  unauthenticated.
- **No frontend secrets** — only `NEXT_PUBLIC_*` variables reach the
  browser; the Supabase anon key can only reach Supabase Auth from this app,
  never ForgeData's own data (which lives behind the gateway, not behind
  Supabase's REST/RLS layer). There is no service-role key anywhere in this
  codebase, frontend or backend.
- **Backend never trusts a frontend-supplied user id** — the gateway derives
  identity itself from a verified JWT; internal services only trust the
  `X-Forwarded-User-Id` header the gateway attaches, and only after
  confirming the request carries the shared `INTERNAL_SERVICE_TOKEN` (set
  it before deploying — it fails open locally so the existing test suite
  keeps working without a gateway in front of it, but that is a local-dev
  concession, not a production posture).
- **Project isolation** — every project-scoped route resolves the owning
  project (directly or via a review/output/job id) and returns `404` — not
  `403` — for anything the caller does not own, so a guessed id cannot even
  confirm it exists.
- **`.env`/`.env.local` are gitignored**, `.env.example` files carry
  placeholders only. Verified no real secret is committed anywhere in this
  repository as part of this work.
- **CORS** is explicit-origin (not wildcarded), required because auth uses
  credentialed requests. The `localhost`/`127.0.0.1` regex allowance is now
  gated to `APP_ENV=development` (`gateway/main.py`) — previously unconditional,
  which would have let any locally-run page make credentialed requests to a
  deployed production API.
- **Next.js patched to 14.2.35** — the previously pinned 14.2.5 carried a
  critical Authorization Bypass in Middleware CVE (`GHSA-f82v-jwr5-mffw`),
  directly relevant since this app added middleware-based auth. Same
  minor-version line, verified with a clean typecheck/lint/build afterward.
  Several lower-severity advisories remain that only resolve on Next 15/16 —
  a major-version jump, deliberately out of scope here (stability over
  modernization); `npm audit` documents the rest.
- **Known risk, not yet resolved**: 9 backend processes (+ the gateway, which
  also opens its own pool for ownership checks) each default to
  `pool_size=5, max_overflow=5` (`shared/db/session.py`) against Supabase's
  session-mode pooler, which caps at **15** total concurrent clients
  project-wide. Under concurrent load this can exhaust the pool (observed
  directly during this audit — `EMAXCONNSESSION`). Session mode itself is
  required (not the 6543 transaction pooler) because Alembic's migration
  step needs it. Fixing this properly needs a decision the deployment plan
  should make: shrink `pool_size`/`max_overflow` per service (reduces
  concurrency headroom) or give the runtime app connections their own
  transaction-mode `DATABASE_URL` distinct from the one Alembic uses for
  migrations.
