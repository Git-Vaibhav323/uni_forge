"""Auth primitives shared by the gateway and the internal services.

Trust model, in one picture:

    Browser --Bearer <supabase JWT>--> Gateway --X-Forwarded-User-Id, X-Internal-Auth--> Service

The gateway is the only process a client can reach directly and the only one
that verifies the Supabase JWT (`decode_supabase_jwt`). Everything behind it
(project-service, file-service, ...) never sees the JWT — it trusts the
`X-Forwarded-User-Id` header the gateway sets, but only after confirming the
request actually came from the gateway via `X-Internal-Auth`
(`require_internal_caller`). A service reachable directly — a misconfigured
network, a stray public port — cannot spoof a user id without knowing that
shared secret, which is never sent to the browser.

The gateway's own check fails **closed**: unset `SUPABASE_JWT_SECRET` refuses
every request rather than silently letting it through unauthenticated — it is
the actual public entry point, so there is nothing safe to fall back to.

The internal check fails **open** when `INTERNAL_SERVICE_TOKEN` is unset (with
a loud warning at service startup) — the same "safe when off, enforced when
configured" shape this codebase already uses for `LLM_PROVIDER`/`OCR_PROVIDER`.
That keeps local dev and the existing test suite working unchanged (services
are hit directly via `TestClient` there, with no gateway in front of them at
all), while a deployment that sets the token gets it enforced. It is a second
layer behind the gateway's real checks, not the primary one.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import jwt
from fastapi import HTTPException, Request

logger = logging.getLogger(__name__)

# Supabase stamps this on every access token it issues.
_EXPECTED_AUDIENCE = "authenticated"

INTERNAL_AUTH_HEADER = "x-internal-auth"
FORWARDED_USER_ID_HEADER = "x-forwarded-user-id"
FORWARDED_USER_EMAIL_HEADER = "x-forwarded-user-email"
FORWARDED_USER_NAME_HEADER = "x-forwarded-user-name"
FORWARDED_USER_AVATAR_HEADER = "x-forwarded-user-avatar"


@dataclass(frozen=True)
class SupabaseUser:
    """The identity claims this app actually uses, out of a Supabase JWT."""

    id: str
    email: str | None = None
    full_name: str | None = None
    avatar_url: str | None = None


class AuthError(Exception):
    """A request could not be authenticated. Callers turn this into a 401."""


def decode_supabase_jwt(token: str, secret: str) -> SupabaseUser:
    """Verify a Supabase-issued access token and read the identity off it.

    Supabase signs access tokens HS256 with the project's JWT secret (Project
    Settings → API → JWT Secret (Legacy)) — verifying locally needs no network
    call per request, unlike hitting Supabase's `/auth/v1/user` endpoint.
    """
    if not secret:
        raise AuthError("Auth is not configured on this server")
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            audience=_EXPECTED_AUDIENCE,
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError as exc:
        raise AuthError(f"Invalid or expired session ({exc})") from exc

    user_id = payload.get("sub")
    if not user_id:
        raise AuthError("Token carries no subject")

    metadata = payload.get("user_metadata") or {}
    full_name = metadata.get("full_name") or metadata.get("name")
    avatar_url = metadata.get("avatar_url") or metadata.get("picture")

    return SupabaseUser(
        id=str(user_id),
        email=payload.get("email"),
        full_name=str(full_name) if full_name else None,
        avatar_url=str(avatar_url) if avatar_url else None,
    )


def extract_bearer_token(request: Request) -> str | None:
    header = request.headers.get("authorization")
    if not header or not header.lower().startswith("bearer "):
        return None
    token = header[7:].strip()
    return token or None


def require_internal_caller(request: Request, expected_token: str | None) -> None:
    """A downstream service's guard: reject anything that didn't come through
    the gateway with the shared secret attached.

    No-ops when `expected_token` is unset — see the module docstring for why
    this one layer fails open instead of closed. Once configured, a missing
    or mismatched header is refused.
    """
    if not expected_token:
        return
    got = request.headers.get(INTERNAL_AUTH_HEADER)
    if got != expected_token:
        raise HTTPException(status_code=401, detail="Not reachable directly")


def warn_if_internal_auth_disabled(service_name: str, token: str | None) -> None:
    """Called once at import time by each service's `main.py`.

    Not a security control itself — just makes an intentionally-permissive
    default (see `require_internal_caller`) visible in the logs instead of
    silent, so it is not still off by accident once this reaches production.
    """
    if not token:
        logger.warning(
            "%s: INTERNAL_SERVICE_TOKEN is not set — this service will accept requests "
            "from anywhere on the network, not just the gateway. Fine for local dev; "
            "set it before deploying. See backend/.env.example.",
            service_name,
        )


def forwarded_user_id(request: Request) -> str | None:
    """The user id the gateway attached, once `require_internal_caller` has
    already confirmed the request actually came from the gateway."""
    return request.headers.get(FORWARDED_USER_ID_HEADER)
