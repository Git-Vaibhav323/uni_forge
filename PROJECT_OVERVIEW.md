# ForgeData (uni_forge) — Project Overview

_Generated as a working snapshot of the codebase and what this session's work has been doing with it._

## What this project is

**ForgeData** is an evidence-grounded product-intelligence platform. It turns fragmented
source material — PDF datasheets, product photos, incomplete CSV catalogs, web pages — into a
**complete, validated, human-approved output**: a product configuration, bill of materials,
technical quote, datasheet, installation package, replacement recommendation, or RFQ response.

It is not a plain extractor and not a plain data checker. The core loop is goal-driven:

```
Define goal → ingest documents (upload / web URL / pasted HTML)
   → extract facts + evidence (never invent)
   → check completeness → ask the single most important missing question
   → validate answer → update the record → repeat
   → pause for human approval on conflicts / high-risk fields
   → generate the final output → QA gate → deliver
```

Three rules shape everything else in the codebase:

1. **Evidence-first** — every field carries its source (document/URL, page, quoted text,
   confidence, status). Nothing renders as a bare value.
2. **Abstention over hallucination** — a field is `missing`, `conflicting`, or `needs_review`
   rather than guessed.
3. **Bulk-fix propagation** — one human correction can apply across every sibling record that
   shares the same extraction error.
4. **Governance (non-negotiable)** — conflicts, high-risk fields (voltage, pressure,
   temperature, chemical compatibility, safety certs), bulk corrections, and published-data
   changes always pause for a human decision.

Full architecture/rules brief: `context.md`. Backend milestone roadmap: `plan.md`. Backend
internals/API contract: `backend/README.md`.

---

## Stack

| Layer | Tech |
|---|---|
| Frontend | Next.js 14 (App Router) + TypeScript + Tailwind CSS, `gsap`/`@gsap/react` for motion, `recharts` (lazy-loaded) for the report dashboard |
| Backend | Python 3.12, FastAPI, SQLAlchemy — one gateway + 8 microservices |
| Database | Postgres (local Docker or hosted Supabase) |
| Object storage | MinIO locally, or Supabase Storage (S3-compatible) |
| Optional | Gemini/Groq for LLM-assisted question wording & solution text; OCR (tesseract/OCR.space) for nameplate photos, off by default |

---

## Repository layout

```
uni_forge/
├── app/                          Next.js routes (App Router)
│   ├── page.tsx                  Jobs hub — the desk (list/filter/create/remove jobs)
│   ├── layout.tsx                Root layout: theme init script, AtmosphericBackground,
│   │                             ThemeProvider, ToastProvider, AppShell, PageTransition
│   ├── projects/new/             New job intake form
│   ├── projects/[projectId]/     One open job — layout.tsx wraps every step in JobProvider
│   │   ├── setup/                Recap of how the job was opened; add more files
│   │   ├── questions/            One question at a time (hybrid question engine)
│   │   ├── evidence/             Uploads, web sources, cited attributes, re-scan
│   │   ├── catalog/              Bulk catalog enrichment table (CSV/BOM-style jobs)
│   │   ├── review/               Conflict/high-risk holds — only rendered when one exists
│   │   ├── dashboard/            The report hub — charts, gaps, print/download
│   │   └── outputs/              (legacy path, redirects to dashboard)
│   └── settings/                 Connection / API mode info
│
├── components/                   All presentational + stateful UI, by feature
│   ├── ui/                       Shared primitives: Button, Card, Badge, Field, Progress,
│   │                             Skeleton, Toast, FilterTabs — the design-system layer
│   ├── layout/                   AppShell, Sidebar, TopBar, AtmosphericBackground,
│   │                             GlobalProgressBar, PageTransition
│   ├── job/                      JobProvider (per-job data context), JobShell, JobHeader,
│   │                             JobStepper, JobContextMenu, DownloadOutputButton
│   ├── jobs/                     JobCard — the hub's per-job card
│   ├── projects/                 New-job form pieces: CategorySelector, GoalSelector,
│   │                             UploadDropzone, RemoveJobButton
│   ├── questions/, evidence/, review/, catalog/, dashboard/, outputs/
│   │                             One folder per workflow step's own components
│   ├── shared/                   EmptyState, ErrorState, GenerationLoader,
│   │                             RunningOperation, UploadLoader, StatusBadge, Meters
│   └── theme/                    ThemeProvider / ThemeToggle (light/dark, class-based)
│
├── lib/                          Framework-agnostic logic, no JSX
│   ├── api.ts                    The one API client. `NEXT_PUBLIC_API_BASE_URL` set → real
│   │                             backend calls; unset → in-memory mock-data.ts (mock mode)
│   ├── types.ts                  Canonical schema — kept in sync with the backend by hand
│   ├── workflow.ts                Step model, conditional Review step, resume routing
│   ├── analytics.ts               All dashboard chart/gap/comparison data, derived client-side
│   ├── motion.ts                  Shared GSAP helpers (reveal/stagger, count-up, progress fill)
│   ├── categories.ts               Work-category list + free-text → icon/tone matching
│   ├── mock-data.ts                Seed data for mock mode
│   └── utils.ts                    cn(), date/relative-time formatting
│
├── hooks/
│   ├── useProjectData.ts          Per-resource fetch/cache hook (project/questions/
│   │                             attributes/reviews/outputs/catalog page)
│   └── useAsyncAction.ts          Guarded async action state (pending/success/error)
│
├── backend/
│   ├── gateway/                   Public API on :8000 — the only port the frontend calls.
│   │                             Proxies to the services below over a pooled httpx client.
│   ├── services/
│   │   ├── project_service/       :8001 — job CRUD
│   │   ├── file_service/          :8002 — uploads, web-source ingest, object storage
│   │   ├── question_service/      :8003 — hybrid question engine, completeness loop
│   │   ├── evidence_service/      :8004 — PDF/web extraction → cited attributes, catalog
│   │   ├── review_service/        :8005 — conflict/high-risk holds, decisions, propagation
│   │   ├── relationship_service/  :8006 — variants, compatibility, BOM (internal only)
│   │   ├── vision_service/        :8007 — nameplate OCR (internal only, off by default)
│   │   └── generation_service/    :8008 — output rendering, QA gate, artifact storage
│   ├── shared/                    Cross-service logic: question engine, record sync,
│   │                             completeness/QA rules, compatibility rules, output
│   │                             rendering, replacement pipeline, DB models (shared/db/)
│   ├── alembic/versions/          Schema migrations (Postgres)
│   ├── scripts/                   run-dev.sh / run-dev.ps1 (all services in one window),
│   │                             build_delivery.py, score_delivery.py (CLI tools)
│   └── tests/                     33 unit + 14 module-level test files (pytest)
│
├── seed_data/                     Sample datasheets, fixtures, and an example "expected
│                                 output" delivery CSV used for manual testing
├── context.md, plan.md            Architecture brief and milestone roadmap
├── backend/README.md              Backend API contract, env vars, milestone details
└── README.md                      Setup/run instructions (this session confirmed and
                                  corrected them for Windows + Git Bash)
```

---

## What we've actually been doing this session

Roughly in order:

1. **Fixed the app running in mock mode.** The frontend's `.env.local` was missing
   `NEXT_PUBLIC_API_BASE_URL`, so `lib/api.ts` silently served `lib/mock-data.ts` instead of
   the real backend. Fixed, verified live end-to-end against the real Supabase-backed data.
2. **Found and flagged a live secrets leak.** The committed `.env.example` at the repo root
   held real Supabase/Gemini/OCR/S3 credentials, publicly visible on GitHub. Sanitized the
   file to placeholders — **rotating those credentials is still the user's action item.**
3. **Gave correct run commands** for both frontend and backend from Git Bash (the project's
   `run-dev.ps1` needs PowerShell, which is broken on this machine), and cleaned up stray
   backend processes started during troubleshooting.
4. **A full glassmorphism visual redesign** of the whole frontend: translucent `.glass`/
   `.glass-panel`/`.glass-input` surface system, an atmospheric gradient background, GSAP
   entrance/stagger/count-up motion (`lib/motion.ts`), floating glass sidebar/topbar, and a
   two-step inline "remove job" confirm replacing the native browser dialog. Scoped entirely
   to presentation — no backend or API-contract changes.
5. **A second, narrower redesign of just the Jobs dashboard**, moving away from the glass/
   orange language for that one screen toward a documentary/archival palette (`doc-ink`,
   `doc-paper`, `doc-teal`, `doc-ochre`, `doc-moss`, `doc-brick`), non-pill status indicators,
   category icons resolved from free-text, and an honest 3-segment pipeline bar built only
   from data already loaded on the Jobs hub (no new per-card requests).
6. **A backend/frontend performance pass**, scoped to *provable* bottlenecks only: fixed
   `file_service`'s upload handler blocking the event loop on sync DB/S3 calls, and removed a
   confirmed duplicate attributes+evidence query inside `generation_service`'s QA step.
   Everything else audited (N+1s, indexes, gateway pooling, frontend re-renders/caching) was
   already in good shape, so it was left alone rather than "optimized" without a measured
   reason.

Current state: frontend and backend both run and integrate correctly; 460/465 backend tests
pass (the 5 failures are pre-existing, unrelated `vision`/OCR tests, confirmed via `git stash`
to fail identically before this session's changes).

## Known open items

- **Rotate the leaked credentials** (Supabase password, object-storage keys, Gemini key,
  OCR key) — still outstanding.
- The glassmorphism redesign and the Jobs-dashboard documentary redesign now coexist:
  Sidebar/TopBar/most screens use the glass/orange system, the Jobs hub uses the documentary
  palette. Intentional per how each request was scoped, but worth a conscious decision if the
  app should converge on one visual language.
- `EmptyState`/`ErrorState`/`SkeletonJobCard` on the Jobs hub still render in the glass style
  (not yet retinted to match the documentary redesign) — not requested, flagged only.
