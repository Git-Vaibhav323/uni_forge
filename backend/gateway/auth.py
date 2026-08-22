"""Gateway-side auth: verify the caller, resolve project ownership.

The gateway is the only process a browser reaches directly (see
`shared/auth.py` for the trust model), so it is also the only place that:

1. Verifies the Supabase JWT and creates/refreshes the user's profile row.
2. Decides whether the caller may touch the specific project a route names —
   directly (`{project_id}` in the path) or indirectly (`{review_id}`,
   `{output_id}`, `{job_id}` all belong to exactly one project).

A project with no owner (`user_id IS NULL`) predates auth and stays reachable
by any authenticated user — see the comment on `ProjectRow.user_id`.
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime, timezone

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from gateway.config import settings
from shared.auth import AuthError, SupabaseUser, decode_supabase_jwt, extract_bearer_token
from shared.db.models import OutputRow, ProjectRow, ReviewItemRow, TaskJobRow, UserProfileRow
from shared.db.session import get_session_factory


def get_db() -> Generator[Session, None, None]:
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()


def ensure_user_profile(db: Session, user: SupabaseUser) -> None:
    """Create the profile on first login; keep it in sync on later ones.

    A single indexed primary-key lookup, so this runs safely on every
    authenticated request rather than needing its own endpoint or cache.
    """
    row = db.get(UserProfileRow, user.id)
    now = datetime.now(timezone.utc)
    if row is None:
        db.add(
            UserProfileRow(
                id=user.id,
                email=user.email,
                full_name=user.full_name,
                avatar_url=user.avatar_url,
                created_at=now,
                updated_at=now,
            )
        )
        db.commit()
        return
    if row.email != user.email or row.full_name != user.full_name or row.avatar_url != user.avatar_url:
        row.email = user.email
        row.full_name = user.full_name
        row.avatar_url = user.avatar_url
        row.updated_at = now
        db.commit()


def require_user(request: Request, db: Session = Depends(get_db)) -> SupabaseUser:
    """Every proxied route depends on this — no valid session, no response."""
    token = extract_bearer_token(request)
    if not token:
        raise HTTPException(status_code=401, detail="Sign in to continue")
    try:
        user = decode_supabase_jwt(token, settings.supabase_jwt_secret or "", settings.supabase_url)
    except AuthError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc

    ensure_user_profile(db, user)
    return user


def _check_owner(project: ProjectRow | None, user: SupabaseUser) -> None:
    # A project belonging to someone else answers exactly like a project that
    # does not exist — a 403 would confirm the id is real.
    if project is None or project.user_id not in (None, user.id):
        raise HTTPException(status_code=404, detail="Project not found")


def require_project_owner(
    project_id: str, user: SupabaseUser = Depends(require_user), db: Session = Depends(get_db)
) -> SupabaseUser:
    _check_owner(db.get(ProjectRow, project_id), user)
    return user


def require_review_project_owner(
    review_id: str, user: SupabaseUser = Depends(require_user), db: Session = Depends(get_db)
) -> SupabaseUser:
    review = db.get(ReviewItemRow, review_id)
    _check_owner(db.get(ProjectRow, review.project_id) if review else None, user)
    return user


def require_output_project_owner(
    output_id: str, user: SupabaseUser = Depends(require_user), db: Session = Depends(get_db)
) -> SupabaseUser:
    output = db.get(OutputRow, output_id)
    _check_owner(db.get(ProjectRow, output.project_id) if output else None, user)
    return user


def require_job_project_owner(
    job_id: str, user: SupabaseUser = Depends(require_user), db: Session = Depends(get_db)
) -> SupabaseUser:
    job = db.get(TaskJobRow, job_id)
    _check_owner(db.get(ProjectRow, job.project_id) if job else None, user)
    return user


def forwarded_headers(user: SupabaseUser) -> dict[str, str]:
    """Identity headers attached to every request forwarded downstream.

    `_forward` in proxy.py strips any client-sent versions of these first —
    a service only ever sees the identity the gateway itself just verified.
    """
    headers = {
        "X-Internal-Auth": settings.internal_service_token or "",
        "X-Forwarded-User-Id": user.id,
    }
    if user.email:
        headers["X-Forwarded-User-Email"] = user.email
    if user.full_name:
        headers["X-Forwarded-User-Name"] = user.full_name
    if user.avatar_url:
        headers["X-Forwarded-User-Avatar"] = user.avatar_url
    return headers
