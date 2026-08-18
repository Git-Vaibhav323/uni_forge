# ForgeData

Evidence-grounded product intelligence for **industrial equipment and non-industrial
projects alike** (replacement specs, RFQs, datasheets, BOMs, tech migrations, etc.).
Turns fragmented data (PDFs, web pages, incomplete catalogs) into a complete,
validated, human-approved output.

Every field carries its source. Nothing gets invented. Conflicts and
high-risk fields always pause for human approval.

**→ Read `context.md`** for the full project brief.  
**→ Read `plan.md`** for the backend microservices roadmap.

---

## Prerequisites

| Tool | Version | Notes |
| --- | --- | --- |
| **Node.js** | 18+ | Frontend |
| **Python** | **3.12+** | Backend venv — **do not use 3.14** (deps not supported yet) |
| **Docker** | Colima or Docker Desktop | Optional if you use **Supabase** for Postgres + Storage. Otherwise Postgres + MinIO. |

---

## Run the full stack (first time)

### 1. Start infrastructure (Postgres + MinIO)

```bash
cd backend
cp .env.example .env
docker compose up -d
docker compose ps    # postgres + minio should be running/healthy
```

Postgres is on host port **5433** (not 5432) to avoid conflicts with local Postgres or Colima.

### 2. Set up backend (Python venv)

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

### 3. Start backend services (gateway + microservices)

**Terminal 1 — backend:**

```bash
cd backend
source .venv/bin/activate
./scripts/run-dev.sh
```

This starts:

| Process | Port | Role |
| --- | --- | --- |
| Gateway | **8000** | Public API (frontend connects here) |
| project-service | 8001 | Job CRUD |
| file-service | 8002 | File uploads + web sources + object storage |
| question-service | 8003 | Hybrid question engine + completeness loop |
| evidence-service | 8004 | PDF/web extraction → cited attributes (synced with Questions) |
| review-service | 8005 | Conflict / high-risk holds, decisions, propagation |
| relationship-service | 8006 | Variants, compatibility, BOM (internal — not proxied) |
| vision-service | 8007 | Nameplate OCR (internal — not proxied; OCR off by default) |
| generation-service | 8008 | Outputs, QA gate, artifact download |

Verify:

```bash
curl http://127.0.0.1:8000/health    # {"status":"ok","mode":"gateway"}
curl http://127.0.0.1:8004/health    # evidence-service
open http://127.0.0.1:8000/docs
```

### 4. Set up frontend

**Terminal 2 — frontend:**

```bash
cd /path/to/forge          # repo root (where package.json lives)
cp .env.example .env.local
npm install
npm run dev
```

`.env.local` must contain:

```
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

Open **http://localhost:3000**. Create a job with a file — it persists to Postgres (or Supabase) and object storage. The job walks Setup → Questions → Evidence → (Review) → Report. Answers on Questions appear as verified fields on Evidence. Review only appears when the backend reports a hold; otherwise the job goes straight to the report dashboard.

> **Important:** Without `.env.local` pointing at the gateway, the UI runs in **mock mode** (no live questions or evidence). Always set `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000`.

---

## Run every day

**Terminal 1 — backend:**

```bash
cd backend
docker compose up -d
source .venv/bin/activate
./scripts/run-dev.sh
```

**Terminal 2 — frontend:**

```bash
npm run dev
```

After pulling new backend migrations:

```bash
cd backend && source .venv/bin/activate && alembic upgrade head
```

---

## The workflow (frontend UX)

The UI is a **guided, linear workflow**, not five equal tabs. A job is opened
like a case file, answered, grounded in evidence, and lands on a report
dashboard.

```
Jobs hub  →  New job  →  Questions  →  Evidence  →  [Review]  →  Report
   /        /projects/new                            only if       dashboard
                                                     holds exist
```

Every step of an active job shares one header:

```
┌──────────────────────────────────────────────────────────────────┐
│ Job name · work type · deliverable      [≡ Context]  [Download]  │
│ ● Setup ── ● Questions ── ○ Evidence ── ○ Report                 │
├──────────────────────────────────────────────────────────────────┤
│   MAIN STAGE — current step only, full width                     │
└──────────────────────────────────────────────────────────────────┘
```

### Routes

| Step | Route | Purpose |
| --- | --- | --- |
| Hub | `/` | Job cards + filters + **Start new job** |
| New job | `/projects/new` | Name, work type, deliverable, optional files |
| Setup | `/projects/[id]/setup` | Read-only recap of how the job was opened; add more files |
| Questions | `/projects/[id]/questions` | One question at a time |
| Evidence | `/projects/[id]/evidence` | Uploads, web URLs, cited fields, re-scan |
| Review | `/projects/[id]/review` | **Only when the backend reports holds** |
| Report | `/projects/[id]/dashboard` | Charts, gaps, download — the hero screen |

`/projects/[id]` no longer renders a page. It works out where the job actually
stands and forwards there — a generated job opens its report, an unfinished one
resumes at its first open question.

### Review is conditional

Review is inserted into the stepper when, and only when, the backend says a
person has to decide something:

- `project.pendingApprovalsCount > 0`, or
- `project.conflictsCount > 0`, or
- a review item is still `pending` / `unresolved`.

A job that never raised a hold never sees the step. Once holds exist, the report
is blocked until each one is decided, and the dashboard shows a **Needs review**
banner linking back. A job whose holds were all resolved keeps the step visible
as history. `/projects/[id]/review` still resolves for a clean job — it just
forwards to the dashboard rather than showing an empty page.

All of this is derived in `lib/workflow.ts`; nothing about it is stored.

### The three-line menu

The **Context** button (top right, every job step) opens a focus-trapped
slide-over with three sections, so context never has to be hunted across tabs:

1. **Your inputs** — setup fields, every typed answer, every uploaded file and
   pasted URL, with timestamps.
2. **Question history** — answered and skipped questions, each with its answer
   and when it was settled.
3. **Previous steps** — each stage with a one-line recap (`3 sources · 12 cited
   fields`, `2 holds resolved`, `Generated 18 Aug`), navigable where reachable.

### Report dashboard

`/projects/[id]/dashboard` replaces both the old Overview and Outputs tabs:

- **Executive summary** — pulled from the generated file via `fetchOutputPreview`.
- **Download** — labelled by the artifact's extension (*PDF report*, *CSV
  export*), plus **Print again** (`generateOutput`).
- **Completeness** donut — cited vs withheld vs gaps. *Withheld* means the field
  claims a value with nothing behind it; it is not the same as a gap.
- **Established vs not established** — a publishable status **and** a citation.
  A status on its own is not proof.
- **Evidence coverage** — sources by kind, with your own answers counted as a
  source in their own right.
- **Review activity** — resolved vs pending by day. Hidden when no hold was ever
  raised.
- **New vs old** — for upgrade/replacement jobs. Pairs are recovered by prefix
  (`existing_part_number` is the prior side of `part_number`); answers supply the
  prior side too. A row only appears when **both** sides have a value, so a
  half-filled pair never implies a change that was not shown.
- **Gap list** — every field that will print as *not established*, each linking
  back to Questions or Evidence depending on what would close it.
- **QA notes** — from `output.qaNotes` when present.

All of it is derived client-side in `lib/analytics.ts` from
project / questions / attributes / reviews / outputs. **There is no analytics
endpoint and v1 does not add one.** A chart that cannot be honestly derived
renders an empty state instead of a fabricated shape.

### Jobs hub

A card grid with job name, work type, deliverable, % cited, status, file count,
open issues and last-touched. Filter by **All / Open / Generated / Blocked**.
Clicking a card resumes the job where it stalled; a generated job opens its
report.

### Old URLs

| Old | Now |
| --- | --- |
| `/projects/[id]` (Overview) | Resume redirect to the correct step |
| `/projects/[id]/outputs` | Redirect to `/projects/[id]/dashboard` |
| `/projects/[id]/questions` | Unchanged (workflow step) |
| `/projects/[id]/evidence` | Unchanged (workflow step) |
| `/projects/[id]/review` | Unchanged, but forwards out when there is nothing to review |

### Frontend files

| File | Role |
| --- | --- |
| `lib/workflow.ts` | Step model, conditional Review, resume routing |
| `lib/analytics.ts` | Chart/gap/comparison data from existing payloads |
| `components/job/JobProvider.tsx` | Loads job data **once** per job, shares it down |
| `components/job/JobShell.tsx` | Header + stepper + main stage |
| `components/job/JobStepper.tsx` | Stepper, arrow-key nav, mobile collapse |
| `components/job/JobContextMenu.tsx` | Three-line slide-over |
| `components/dashboard/ReportDashboard.tsx` | The report hub |
| `components/dashboard/Charts.tsx` | Recharts wrappers on the existing palette |
| `components/jobs/JobCard.tsx` | Hub card |

The backend contract is untouched — same `lib/api.ts` calls, same
`lib/types.ts`, same hooks in `hooks/useProjectData.ts`. Existing components
under `components/questions`, `components/evidence`, `components/review` and
`components/outputs` are reused as-is. `components/ui/Tabs.tsx` was removed with
the tab bar.

> **`npm install` is required after pulling this change** — the dashboard adds
> **Recharts** as a dependency.

### Accessibility

- Stepper: roving tabindex, arrow / Home / End keys, `aria-current="step"`,
  unreachable steps announced as such.
- Context menu: focus trapped while open, Esc closes, focus returns to the
  trigger.
- Charts: each has a caption and a visually hidden data table, so the numbers
  are readable without seeing the picture.
- Mobile: the stepper collapses to a progress bar with a step count, and the
  menu drawer goes full width.

---

## Mock mode (no backend)

Leave `NEXT_PUBLIC_API_BASE_URL` unset in `.env.local` (or delete the file).
Run `npm run dev` only — the UI uses seeded mock data from `lib/mock-data.ts`.

---

## What's live today

**M1–M8 are done.** Every step of the workflow is live against the real backend.

| Feature | Status |
| --- | --- |
| Jobs hub — list/create/remove jobs | ✅ Live API (M1) |
| Open a job — upload files | ✅ Live API (M2) |
| Questions + completion score | ✅ Live API (M3 — hybrid engine, goal-aware) |
| Evidence step — PDF + cited fields | ✅ Live API (M4 — synced with Questions) |
| Evidence step — web page sources | ✅ Live API (**direct fetch** or paste HTML) |
| Non-industrial jobs (e.g. techstack replacement) | ✅ Goal-only fields, scenario wording |
| Optional LLM question wording | ✅ Gemini / Groq (rules fallback when off) |
| Review step — conflicts, high-risk holds, approvals (conditional) | ✅ Live API (M5) |
| Compatibility checks + BOM resolution | ✅ Live (M6 — internal, feeds Review) |
| Nameplate photos as a cited source | ✅ Live (M7 — needs `OCR_PROVIDER`, off by default) |
| Report dashboard — charts, print + download, QA gate | ✅ Live API (M8) |

Every function in `lib/api.ts` is live: `listProjects`, `getProject`, `createProject`, `deleteProject`, `uploadDocument`, `addWebSource`, `listQuestions`, `answerQuestion`, `listAttributes`, `extractAttributes`, `listReviewItems`, `submitReviewDecision`, `listOutputs`, `generateOutput`, `outputDownloadUrl`.

### Review (M5)

Two sources disagreeing on a field, or a safety-critical field with no
evidence, becomes a **hold** on the Review step. Nothing is auto-filled. A
unit-only difference (285 PSI vs 19.65 bar) is normalized instead of asked
about — but 285 PSI vs 287 PSI, and 24 VDC vs 24 VAC, stay holds.

Decisions survive **Re-scan documents**: review items are keyed on
(job, field), not on attribute ids, which evidence-service regenerates on every
scan. Details: `backend/README.md` → **M5 — review-service**.

### Compatibility and BOM (M6)

Your answers on the Questions step are the **requirement**; the datasheet's cited
value is the **rating**. Deterministic rules compare them — a valve rated 285
PSI on a 300 PSI duty becomes a hold reading *"Does not meet requirement"*.
Rules that cannot be decided from the sources (chemical compatibility) abstain
instead of guessing. Jobs sharing a manufacturer and model family are linked as
variants, which is what bulk propagation now follows. No step of its own — it
feeds Review today and the report dashboard in M8. Details: `backend/README.md` → **M6**.

### Nameplate photos (M7)

Upload a photo of a nameplate and it becomes a cited source like any datasheet —
**if** OCR is switched on. `OCR_PROVIDER` defaults to `off`, so the stack runs on
a clean machine with no extra binaries; images are stored and simply read no
facts rather than failing.

A photo alone never produces a `known` fact — it lands as `unverified`, which
makes a safety-critical field a hold. A photo that *agrees* with a datasheet
confirms it; one that *disagrees* becomes a conflict naming both sources. OCR
cleanup never repairs misread characters, because "fixing" `28S` to `285` would
invent a rating. Details: `backend/README.md` → **M7**.

### Printing (M8)

**Print** on the report dashboard writes a real markdown file to object storage and
offers it for download. It is built only from values that are both publishable
**and cited** — an attribute claiming to be known with nothing behind it is
withheld.

Two kinds of QA result, and the difference matters:

- **Blocked** — sources still disagree, or a hold is unanswered. Nothing is
  printed; the dashboard shows exactly what to fix and there is no file to download.
- **Printed with caveats** — gaps, abstained checks, or photo-only values. The
  document is produced, and every caveat is written *into* it under **Not
  established** and **QA notes**, so the reader sees what the operator saw.

Details: `backend/README.md` → **M8**.

Hosted DB/files: set `POSTGRES_*` and `OBJECT_STORAGE_*` in `backend/.env` (see **Switch to Supabase** in `backend/README.md`). Local Docker Postgres/MinIO still works.

**Optional LLM** (contextual question text): add `LLM_PROVIDER=gemini`, `LLM_API_KEY`, and `LLM_MODEL=gemini-2.0-flash` to `backend/.env`. Without a key, rules + scenario templates still work. Restart backend after changing env.

### Web sources (no Apify required)

On the **Evidence** step you can add a manufacturer/catalog **URL**. ForgeData stores the page and cites labelled facts from it — same rules as PDFs (never invent; disagreements become `conflicting` for M5 Review).

| Mode | Config | When to use |
| --- | --- | --- |
| **Direct fetch** (default) | Nothing — `WEB_FETCH_PROVIDER` unset or `direct` | Public HTML catalog pages |
| **Paste HTML** | No API — expand “paste HTML” on the Evidence step | JS-heavy sites that block simple fetch |
| **Apify** | `WEB_FETCH_PROVIDER=apify` + token/actor | **Not wired yet** — env placeholders only |
| **Custom scraper** | `WEB_FETCH_PROVIDER=custom` + `WEB_FETCH_API_URL` | Your own fetch API |

You do **not** need Apify credentials for the current build. If you created an Apify account, keep the token for later — ForgeData does not call it until `_fetch_apify` is implemented.

Details: `backend/README.md` → **Web page sources**. Roadmap: `plan.md` → **M5 — review-service**.

---

## Troubleshooting

### `alembic`: `ModuleNotFoundError: No module named 'psycopg'`

You are using **system Python**, not the venv.

```bash
cd backend
source .venv/bin/activate
which alembic   # must point to backend/.venv/bin/alembic
alembic upgrade head
```

### Postgres: `connection refused` or `password authentication failed`

- Start Docker first: `colima start` or open Docker Desktop
- Run from `backend/`: `docker compose up -d`
- Use port **5433** in `backend/.env`:
  ```
  DATABASE_URL=postgresql+psycopg://forgedata:forgedata@localhost:5433/forgedata
  ```
- If port 5432 is taken, that is expected — use 5433

### Frontend: `Internal Server Error` on localhost:3000

- Do **not** add a `.babelrc` — Next.js uses SWC
- If `node_modules` is corrupt: `rm -rf node_modules .next && npm install`
- If port 3000 is busy: `lsof -ti :3000 | xargs kill -9`

### Upload fails / MinIO errors

```bash
cd backend
docker compose up -d
docker compose ps
```

MinIO console: http://127.0.0.1:9001 — login `forgedata` / `forgedata`

### Duplicate file upload (409)

Same file content uploaded twice to one job returns **409** with a message.
Retry with `intent=reupload` or `intent=replace` via `uploadDocument()` in `lib/api.ts`.

---

## Project structure

```
forge/
├── app/                 Next.js pages (workflow routes)
│   └── projects/[projectId]/
│                        setup · questions · evidence · review · dashboard
├── components/
│   ├── job/             stepper, context menu, job shell/provider
│   ├── dashboard/       report dashboard + charts
│   └── ...              questions, evidence, review, outputs, ui
├── lib/
│   ├── types.ts         canonical schema (keep in sync with backend)
│   ├── api.ts           mock/live seam
│   ├── workflow.ts      step model + conditional Review
│   └── analytics.ts     dashboard data, derived client-side
├── backend/
│   ├── gateway/         public API :8000
│   ├── services/        project :8001, file :8002, question :8003,
│   │                    evidence :8004, review :8005, relationship :8006,
│   │                    vision :8007, generation :8008
│   ├── shared/          schemas, DB models, question engine, record sync
│   └── README.md        backend details
├── plan.md              microservices build plan
└── context.md           architecture + rules
```

---

## Scripts

```bash
npm run dev        # frontend dev server (:3000)
npm run build      # production build
npm run typecheck  # tsc --noEmit
npm run lint       # next lint
```

Backend tests:

```bash
cd backend && source .venv/bin/activate && pytest
```

181 tests — unit + module (see `backend/README.md` for breakdown).

See **`backend/README.md`** for backend architecture, env vars, and API contract.
