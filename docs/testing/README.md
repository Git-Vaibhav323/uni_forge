# Testing

For exact commands (`pytest`, `npm run typecheck`, etc.) see
[development](../development/README.md#testing). This page is about what the
suite actually covers and how it is organized.

## Backend

~465 tests, two tiers, in `backend/tests/`:

- **`tests/unit/`** — pure functions, no DB, no HTTP: normalization rules,
  the QA gate, the LLM ranker's fallback/mute logic, catalog enrichment,
  compatibility rules, delivery-format rendering.
- **`tests/module/`** — one FastAPI service at a time, exercised through
  `fastapi.testclient.TestClient` against a real (SQLite in-memory, or
  Postgres via `TEST_DATABASE_URL`) database. Object storage and OCR are
  mocked (`backend/tests/conftest.py`); everything else is real — a test that
  posts a document really runs the extraction pipeline against it.

**Not covered by pytest**: the gateway's JWT verification and project-ownership
checks (`backend/gateway/auth.py`). Module tests intentionally bypass the
gateway — each service is tested in isolation, which is also why
`INTERNAL_SERVICE_TOKEN` fails open when unset (see
[authentication](../authentication/README.md#trust-model)) rather than
requiring every test to fake the gateway's headers. Verifying the gateway
itself means running the real stack and signing in — see
[authentication → local development](../authentication/README.md#local-development).

## Frontend

No unit test suite. `npm run typecheck` (tsc), `npm run lint` (next lint),
and `npm run build` (which also type-checks) are the verification gates —
sufficient given the app is mostly server-verified data flowing through
typed components, with the real risk surface being "does this render and
build," not isolated logic. UI changes are verified by running the dev
server and clicking through the actual flow.

## Delivery-format enrichment scorecard

[`docs/testing/delivery-scorecard.md`](delivery-scorecard.md) — field-level
accuracy of the catalog enrichment pipeline (`shared/enrichment/`) against
the ground-truth delivery rows in `seed_data/`. Regenerate it with:

```bash
cd backend
python scripts/score_delivery.py --use-llm
```

This is a data-quality artifact, not a pass/fail CI gate — there is no
automated check that fails a build when the score regresses.

## What "passing" means in this repo

A handful of `tests/module/test_vision_api.py`/`test_evidence_api.py` tests
depend on object-storage/OCR test doubles behaving a specific way and are
occasionally flaky in this environment (unrelated to application logic —
confirmed by running the exact same tests against an unmodified checkout of
the branch). If you see 2–5 failures in that area on a fresh clone, re-run
before assuming a regression; every other test is deterministic.
