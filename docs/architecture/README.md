# Architecture

ForgeData is a Next.js frontend talking to a FastAPI gateway that proxies to
nine independent Python services, all sharing one Postgres database and one
object store. Supabase provides authentication only — it is not where
ForgeData's own data lives.

This page is the map. For service-by-service detail (routes, what each one
owns, how to test it) see [`backend/README.md`](../../backend/README.md);
for the governing rules ForgeData's data model follows (evidence-first,
abstention over hallucination, bulk-fix propagation), see
[`context.md`](../../context.md) at the repo root.

## System overview

```mermaid
flowchart TD
    Browser["Browser<br/>Next.js App Router"]
    Netlify["Netlify<br/>(frontend hosting)"]
    Supabase["Supabase<br/>Auth (Google OAuth) + Postgres + Storage,\nor local Postgres/MinIO"]
    Gateway["API Gateway :8000<br/>(Railway, public)"]

    subgraph Services["Backend services — one container, internal ports only"]
        direction LR
        Project["project-service<br/>:8001"]
        File["file-service<br/>:8002"]
        Question["question-service<br/>:8003"]
        Evidence["evidence-service<br/>:8004"]
        Review["review-service<br/>:8005"]
        Relationship["relationship-service<br/>:8006 (internal)"]
        Vision["vision-service<br/>:8007 (internal)"]
        Generation["generation-service<br/>:8008"]
    end

    AI["AI providers<br/>Groq / Gemini / OpenRouter"]

    Browser -->|HTTPS| Netlify
    Netlify -->|serves| Browser
    Browser -->|"Bearer <Supabase JWT>"| Gateway
    Browser -.->|OAuth redirect| Supabase
    Gateway -->|verifies JWT,\nchecks ownership| Gateway
    Gateway -->|"X-Forwarded-User-Id,\nX-Internal-Auth"| Services
    Services --> Supabase
    Generation --> AI
    Question -.->|input-phase LLM| AI
```

## Request flow: a proxied API call

Every browser request to the backend goes through the gateway, never
directly to a service — this is both the routing layer and the only auth
checkpoint (see [authentication](../authentication/README.md) for the full
trust model).

```mermaid
sequenceDiagram
    participant B as Browser
    participant G as Gateway :8000
    participant DB as Postgres
    participant S as e.g. evidence-service :8004

    B->>G: GET /api/projects/prj-123/attributes<br/>Authorization: Bearer <jwt>
    G->>G: verify JWT (SUPABASE_JWT_SECRET)
    G->>DB: SELECT projects WHERE id = prj-123
    DB-->>G: user_id = caller? or NULL (legacy)
    alt owned by someone else
        G-->>B: 404 Project not found
    else owned by caller or unowned
        G->>S: GET /api/projects/prj-123/attributes<br/>X-Internal-Auth, X-Forwarded-User-Id
        S->>DB: query
        DB-->>S: rows
        S-->>G: 200 JSON
        G-->>B: 200 JSON
    end
```

## Long-running work: the job queue

Extraction, catalog enrichment, and report generation can take minutes —
holding an HTTP request open for that long is what used to make the UI look
frozen. Instead, the endpoint returns a job id immediately and the frontend
polls it.

```mermaid
sequenceDiagram
    participant FE as Frontend
    participant G as Gateway
    participant Svc as evidence/generation-service
    participant DB as Postgres (task_jobs)

    FE->>G: POST /api/projects/{id}/attributes/extract
    G->>Svc: forward
    Svc->>DB: create_job(queued)
    Svc-->>G: 202 {jobId}
    G-->>FE: 202 {jobId}
    Note over Svc,DB: background task runs the real work
    Svc->>DB: state = running → succeeded/failed
    loop every ~1.2s
        FE->>G: GET /api/jobs/{jobId}
        G->>Svc: forward (job's owning project already verified)
        Svc->>DB: read task_jobs row
        Svc-->>FE: {state, result}
    end
```

See `backend/shared/task_jobs.py` for the implementation — this is what
[Part 2/3 of the loaders work](../../README.md) (full-screen loading states
on Review and Report) is built on top of.

## Data stores

| Store | Holds | Where |
| --- | --- | --- |
| **Postgres** | Every ForgeData table: `projects`, `documents`, `attributes`, `questions`, `review_items`, `outputs`, `task_jobs`, `catalog_lines`, `user_profiles`, etc. | Local Docker, or Supabase's Postgres (same instance Auth uses, reached directly via `DATABASE_URL` — **not** through Supabase's REST/RLS layer) |
| **Object storage** | Uploaded documents, generated report artifacts | Local MinIO, or Supabase Storage (S3-compatible) |
| **Supabase Auth** | User identity only — session, Google OAuth, JWT issuance | Supabase-hosted; nothing else touches it |

ForgeData never uses Supabase's PostgREST/RLS layer for its own data — the
FastAPI services talk to Postgres directly with SQLAlchemy, using their own
`DATABASE_URL` credentials. This is why the Supabase anon key is safe to ship
to the browser (see [authentication](../authentication/README.md)): it can
only reach Supabase Auth, never ForgeData's tables.

## AI provider fallback

Two independent chains, configured separately because they run at different
points in the workflow and have different reliability needs:

```mermaid
flowchart LR
    subgraph Input["Input phase — question wording"]
        Q["question-service"] --> Gemini1["Gemini"]
    end
    subgraph Report["Report generation phase"]
        R["generation-service"] --> Groq["Groq (primary)"]
        Groq -.on failure.-> Gemini2["Gemini (fallback)"]
        Gemini2 -.on failure.-> OR["OpenRouter (fallback)"]
    end
```

- **Input phase** (`question-service`): a single configured provider
  (`LLM_PROVIDER`), recommended Gemini. Optional — rule-based questions work
  with it off.
- **Report phase** (`generation-service`): a fallback chain built from
  whichever of `GROQ_API_KEY` / `GEMINI_API_KEY` / `OPENROUTER_API_KEY` are
  set, tried in that order. Falls back to the legacy single `LLM_PROVIDER`
  pair if none of the three are configured. See
  `backend/shared/llm_ranker.py` (`LlmSettings.fallback`) and
  `backend/services/generation_service/repository.py` (`_llm_settings`).

Every LLM call has its own timeout and degrades to rule-based logic on
failure — nothing in the report or question flow hard-depends on an AI
provider being reachable.

## Caching

Two layers, both already existing before this document, kept simple
deliberately:

1. **Frontend request cache** (`lib/api.ts`) — in-memory dedupe + short TTL
   for GETs (`cachedGet`/`dedupe`), invalidated explicitly on writes
   (`invalidateApi`). No external cache (Redis, etc.) — the data set per
   session is small enough that this is sufficient.
2. **Report pre-generation** (`lib/api.ts` `prefetchOutput` +
   `components/job/JobProvider.tsx`) — once a job has everything a report
   needs (no open review holds, catalog processed if relevant), generation
   starts in the background so Print is often instant by the time the user
   clicks it. Invalidated the same way as the request cache — any action that
   changes the record (an answer, a review decision, re-enrichment) discards
   the prefetch so a later Print never serves a stale artifact.

Backend-side, `shared/replacement_discovery.py`'s `load_catalog_parts_for_project`
memoizes on the SQLAlchemy `Session` (`db.info`) — safe because one report
generation owns exactly one fresh session (see `shared/task_jobs.py:run_job`).

## Report generation

`generate_output` (`backend/services/generation_service/repository.py`) is
the single function behind both "Print" on the report dashboard and the
delivery-format export on the Catalog step:

1. Re-derive the record (`sync_record_from_questions`, `resolve_relationships`,
   `sync_reviews`).
2. Run the QA gate (`shared/qa.py`) — blocks entirely if a conflict or hold is
   still open; otherwise proceeds, writing gaps into the document rather than
   inventing values.
3. For `replacement_recommendation` jobs, run the replacement pipeline
   (discover candidates → enrich → persist) before building the report.
4. Render the artifact (`shared/output_render.py`) and store it.

A catalog job's real deliverable is always the 252-column delivery CSV,
regardless of which `type` was requested — see the comment on
`generate_output` for why.

## Frontend structure

| Path | Role |
| --- | --- |
| `app/` | Next.js App Router pages — the workflow routes plus `app/auth/*` |
| `middleware.ts` | Route protection — redirects an unauthenticated request to `/auth/login` before any page renders |
| `components/auth/` | `AuthProvider` (session state), `UserMenu` (navbar identity + sign-out) |
| `components/job/` | `JobProvider` (loads a job's data once, shares it down; also owns background report pre-generation), stepper, context menu |
| `components/dashboard/` | Report dashboard + charts |
| `lib/api.ts` | The mock/live seam — every backend call, request caching, prefetching |
| `lib/supabase/` | Browser and server Supabase clients (Auth only) |
| `lib/workflow.ts` | Step model, conditional Review step, resume routing |

## Backend structure

See [`backend/README.md`](../../backend/README.md) for the full
service-by-service breakdown (routes, DB tables, how to test each one). The
short version:

```
backend/
├── gateway/          public API :8000 — auth, ownership checks, proxying
├── shared/           schemas, DB models, question engine, auth, task queue
├── services/         9 independent FastAPI apps (see diagram above)
├── alembic/           migrations 001–012
└── scripts/           run-dev.sh (local), start-prod.sh (Railway)
```
