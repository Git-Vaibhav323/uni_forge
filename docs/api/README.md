# API

The frontend only ever talks to the **gateway** at `NEXT_PUBLIC_API_BASE_URL`
(`http://localhost:8000` locally). Every route below is proxied from there to
one of the internal services — see [architecture](../architecture/README.md)
for the request flow and [authentication](../authentication/README.md) for
what each route now requires.

This table is generated from the actual proxy routes in
`backend/gateway/proxy.py` — for the full method/status/DB-table detail
behind each one, see [`backend/README.md`](../../backend/README.md) → **API
contract**, which is the authoritative per-milestone reference.

## Auth requirement

**Every route below requires `Authorization: Bearer <Supabase access
token>`** except `GET /health`. A request with no token, an invalid token, or
a token for a project the caller does not own gets `401`/`404` respectively
— see `backend/gateway/auth.py`.

## Routes

| Method | Path | Forwarded to | Ownership check |
| --- | --- | --- | --- |
| GET | `/health` | gateway itself | none (public) |
| GET, POST | `/api/projects` | project-service :8001 | list is filtered to the caller; create stamps the caller as owner |
| GET, DELETE | `/api/projects/{project_id}` | project-service | `project_id` |
| POST | `/api/projects/{project_id}/files` | file-service :8002 | `project_id` |
| POST | `/api/projects/{project_id}/sources` | file-service | `project_id` |
| GET | `/api/projects/{project_id}/questions` | question-service :8003 | `project_id` |
| POST | `/api/projects/{project_id}/questions/{question_id}/answer` | question-service | `project_id` |
| GET | `/api/projects/{project_id}/attributes` | evidence-service :8004 | `project_id` |
| POST | `/api/projects/{project_id}/attributes/extract` | evidence-service | `project_id` |
| GET | `/api/projects/{project_id}/catalog/lines` | evidence-service | `project_id` |
| POST | `/api/projects/{project_id}/catalog/enrich` | evidence-service | `project_id` |
| GET | `/api/projects/{project_id}/reviews` | review-service :8005 | `project_id` |
| POST | `/api/reviews/{review_id}/decision` | review-service | resolved from `review_id` → its project |
| GET, POST | `/api/projects/{project_id}/outputs` | generation-service :8008 | `project_id` |
| GET | `/api/outputs/{output_id}/download` | generation-service | resolved from `output_id` → its project |
| GET | `/api/outputs/{output_id}/preview` | generation-service | resolved from `output_id` → its project |
| GET | `/api/jobs/{job_id}` | generation-service | resolved from `job_id` → its project |

**Internal only — not proxied, no public route:**

- `relationship-service` :8006 — variants, compatibility, BOM. Called by
  generation-service during report generation.
- `vision-service` :8007 — nameplate OCR inspection. evidence-service reads
  images via `shared/ocr.py` directly; these routes exist for debugging a bad
  OCR read.

## Request/response shapes

The wire contract (`Project`, `Attribute`, `Question`, `ReviewItem`,
`OutputArtifact`, `CatalogLine`, …) is defined once and mirrored in two
places that must be kept in sync:

- `backend/shared/schemas.py` (Pydantic — what the backend actually returns)
- `lib/types.ts` (TypeScript — what the frontend expects)

Neither auth nor this documentation pass changed any of these shapes —
`Project` does **not** expose `userId` to the frontend; ownership is enforced
entirely server-side and the frontend never needs to know or send it.

## Long-running operations

`POST /attributes/extract`, `POST /catalog/enrich`, and `POST /outputs` all
answer `202` with a job id rather than blocking — see the sequence diagram in
[architecture](../architecture/README.md#long-running-work-the-job-queue).
Poll `GET /api/jobs/{jobId}` until `state` is `succeeded` or `failed`.
