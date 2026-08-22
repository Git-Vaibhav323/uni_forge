from __future__ import annotations

import json
import logging

import httpx
from fastapi import APIRouter, Depends, Request, Response

from gateway.auth import (
    forwarded_headers,
    require_job_project_owner,
    require_output_project_owner,
    require_project_owner,
    require_review_project_owner,
    require_user,
)
from gateway.config import settings
from shared.auth import SupabaseUser

router = APIRouter()
logger = logging.getLogger(__name__)

_client = httpx.AsyncClient(
    timeout=15.0,
    limits=httpx.Limits(max_keepalive_connections=20, max_connections=40),
)

# Never let a client set these directly — only the gateway may, after it has
# verified who is actually calling. See shared/auth.py for the trust model.
_STRIPPED_INBOUND_HEADERS = {
    "x-internal-auth",
    "x-forwarded-user-id",
    "x-forwarded-user-email",
    "x-forwarded-user-name",
    "x-forwarded-user-avatar",
}


@router.api_route("/api/projects", methods=["GET", "POST", "OPTIONS"])
async def proxy_projects_root(request: Request, user: SupabaseUser = Depends(require_user)) -> Response:
    # No project_id yet: POST creates one (stamped with `user`), GET lists
    # only the caller's own — both handled downstream in project-service
    # from the X-Forwarded-User-Id header this call attaches.
    return await _forward(request, settings.project_service_url, user=user)


@router.api_route("/api/projects/{project_id}", methods=["GET", "DELETE", "OPTIONS"])
async def proxy_project_detail(
    project_id: str, request: Request, user: SupabaseUser = Depends(require_project_owner)
) -> Response:
    return await _forward(request, settings.project_service_url, user=user)


@router.api_route("/api/projects/{project_id}/files", methods=["POST", "OPTIONS"])
async def proxy_project_files(
    project_id: str, request: Request, user: SupabaseUser = Depends(require_project_owner)
) -> Response:
    return await _forward(request, settings.file_service_url, timeout=120.0, user=user)


@router.api_route("/api/projects/{project_id}/sources", methods=["POST", "OPTIONS"])
async def proxy_project_sources(
    project_id: str, request: Request, user: SupabaseUser = Depends(require_project_owner)
) -> Response:
    # Fetching a remote catalog page can be slow; allow the same budget as uploads.
    return await _forward(request, settings.file_service_url, timeout=120.0, user=user)


@router.api_route("/api/projects/{project_id}/questions", methods=["GET", "OPTIONS"])
async def proxy_project_questions(
    project_id: str, request: Request, user: SupabaseUser = Depends(require_project_owner)
) -> Response:
    # ensure_open_question may call the optional LLM planner.
    return await _forward(request, settings.question_service_url, timeout=60.0, user=user)


@router.api_route("/api/projects/{project_id}/attributes", methods=["GET", "OPTIONS"])
async def proxy_project_attributes(
    project_id: str, request: Request, user: SupabaseUser = Depends(require_project_owner)
) -> Response:
    return await _forward(request, settings.evidence_service_url, user=user)


@router.api_route(
    "/api/projects/{project_id}/attributes/extract",
    methods=["POST", "OPTIONS"],
)
async def proxy_project_attributes_extract(
    project_id: str, request: Request, user: SupabaseUser = Depends(require_project_owner)
) -> Response:
    # Queues a job and returns 202. The OCR, the LLM call and the per-source
    # web fetches all happen behind the response, so the old 120s budget —
    # which existed only to survive that work — is no longer needed.
    return await _forward(request, settings.evidence_service_url, timeout=30.0, user=user)


@router.api_route("/api/projects/{project_id}/catalog/lines", methods=["GET", "OPTIONS"])
async def proxy_catalog_lines(
    project_id: str, request: Request, user: SupabaseUser = Depends(require_project_owner)
) -> Response:
    return await _forward(request, settings.evidence_service_url, timeout=60.0, user=user)


@router.api_route("/api/projects/{project_id}/catalog/enrich", methods=["POST", "OPTIONS"])
async def proxy_catalog_enrich(
    project_id: str, request: Request, user: SupabaseUser = Depends(require_project_owner)
) -> Response:
    # Enriching a thousand-row feed parses and classifies every line.
    return await _forward(request, settings.evidence_service_url, timeout=300.0, user=user)


@router.api_route("/api/projects/{project_id}/reviews", methods=["GET", "OPTIONS"])
async def proxy_project_reviews(
    project_id: str, request: Request, user: SupabaseUser = Depends(require_project_owner)
) -> Response:
    # Derives the queue from the current record before returning it.
    return await _forward(request, settings.review_service_url, timeout=60.0, user=user)


@router.api_route("/api/reviews/{review_id}/decision", methods=["POST", "OPTIONS"])
async def proxy_review_decision(
    review_id: str, request: Request, user: SupabaseUser = Depends(require_review_project_owner)
) -> Response:
    # A propagated decision can touch sibling jobs; allow a wider budget.
    return await _forward(request, settings.review_service_url, timeout=60.0, user=user)


@router.api_route(
    "/api/projects/{project_id}/outputs", methods=["GET", "POST", "OPTIONS"]
)
async def proxy_project_outputs(
    project_id: str, request: Request, user: SupabaseUser = Depends(require_project_owner)
) -> Response:
    # POST now queues a job and returns 202 immediately, so this no longer
    # needs a long budget — the work happens behind the response.
    return await _forward(request, settings.generation_service_url, timeout=30.0, user=user)


@router.api_route("/api/jobs/{job_id}", methods=["GET", "OPTIONS"])
async def proxy_job_status(
    job_id: str, request: Request, user: SupabaseUser = Depends(require_job_project_owner)
) -> Response:
    """Polling endpoint for a queued operation.

    Served by generation-service, but `task_jobs` is in the shared database, so
    it can answer for a job any service started. A poll is a single indexed
    primary-key read and must stay quick — a slow status check would defeat the
    point of moving the work off the request path.
    """
    return await _forward(request, settings.generation_service_url, timeout=15.0, user=user)


@router.api_route("/api/outputs/{output_id}/download", methods=["GET", "OPTIONS"])
async def proxy_output_download(
    output_id: str, request: Request, user: SupabaseUser = Depends(require_output_project_owner)
) -> Response:
    return await _forward(request, settings.generation_service_url, timeout=60.0, user=user)


@router.api_route("/api/outputs/{output_id}/preview", methods=["GET", "OPTIONS"])
async def proxy_output_preview(
    output_id: str, request: Request, user: SupabaseUser = Depends(require_output_project_owner)
) -> Response:
    return await _forward(request, settings.generation_service_url, timeout=60.0, user=user)


@router.api_route(
    "/api/projects/{project_id}/questions/{question_id}/answer",
    methods=["POST", "OPTIONS"],
)
async def proxy_project_question_answer(
    project_id: str,
    question_id: str,
    request: Request,
    user: SupabaseUser = Depends(require_project_owner),
) -> Response:
    # Answer + record sync + next-question LLM can exceed the default proxy budget.
    return await _forward(request, settings.question_service_url, timeout=60.0, user=user)


async def _forward(
    request: Request, upstream_base: str, *, user: SupabaseUser | None, timeout: float = 15.0
) -> Response:
    if request.method == "OPTIONS":
        return Response(status_code=204)

    url = f"{upstream_base}{request.url.path}"
    if request.url.query:
        url = f"{url}?{request.url.query}"

    headers = {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in {"host", "content-length"} | _STRIPPED_INBOUND_HEADERS
    }
    if user is not None:
        headers.update(forwarded_headers(user))
    body = await request.body()

    try:
        upstream = await _client.request(
            request.method,
            url,
            headers=headers,
            content=body,
            timeout=timeout,
        )
    except httpx.TimeoutException:
        return _error_response(
            504,
            "Upstream service timed out. Try again — the answer may already be saved.",
        )
    except httpx.RequestError as exc:
        logger.exception("Upstream request failed for %s %s", request.method, url)
        return _error_response(502, "Upstream service unavailable.")

    # Content-Disposition must survive the hop or a download arrives unnamed
    # and renders inline instead of saving (M8).
    passthrough = {}
    disposition = upstream.headers.get("content-disposition")
    if disposition:
        passthrough["content-disposition"] = disposition

    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        media_type=upstream.headers.get("content-type"),
        headers=passthrough or None,
    )


def _error_response(status_code: int, detail: str) -> Response:
    """JSON error bodies so CORS middleware can attach headers on proxy failures."""
    return Response(
        content=json.dumps({"detail": detail}),
        status_code=status_code,
        media_type="application/json",
    )
