"""Token-based role authentication, constant-time checks, and sliding-window rate limiting."""
from __future__ import annotations

import hmac
import time
from collections import defaultdict, deque
from fastapi import Depends, Header, HTTPException, Query, Request, status
from backend.app.core.config import Settings, get_settings

_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def resolve_role(token: str | None, settings: Settings) -> str | None:
    """Map a non-empty token to its authorized role using constant-time comparison."""
    if not token or not token.strip():
        return None
    t = token.strip()
    if settings.user_token and hmac.compare_digest(t, settings.user_token):
        return "user"
    if settings.caregiver_token and hmac.compare_digest(t, settings.caregiver_token):
        return "caregiver"
    if settings.research_token and hmac.compare_digest(t, settings.research_token):
        return "research"
    return None


def rate_limit(bucket_name: str, max_calls: int = 120, window_sec: float = 60.0):
    """Lightweight sliding-window rate limiter dependency (never logs secrets)."""

    def _limiter(request: Request) -> None:
        client_ip = request.client.host if request.client else "unknown"
        key = f"{bucket_name}:{client_ip}"
        now = time.monotonic()
        dq = _RATE_BUCKETS[key]
        while dq and (now - dq[0]) > window_sec:
            dq.popleft()
        if len(dq) >= max_calls:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded; please wait before retrying.",
            )
        dq.append(now)

    return _limiter


def get_current_role(
    authorization: str | None = Header(default=None),
    x_silentguard_token: str | None = Header(default=None),
    token: str | None = Query(default=None),
    settings: Settings = Depends(get_settings),
) -> str:
    """FastAPI dependency that validates bearer/header/query token and rejects blank tokens."""
    raw_token = None
    if authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization[7:].strip()
    elif x_silentguard_token:
        raw_token = x_silentguard_token.strip()
    elif token:
        raw_token = token.strip()

    role = resolve_role(raw_token, settings)
    if role is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing, blank, or invalid authentication token.",
        )
    return role


def require_roles(*allowed_roles: str):
    """Dependency factory enforcing role-based access control."""

    def _checker(role: str = Depends(get_current_role)) -> str:
        if role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{role}' is not authorized for this action. Required: {allowed_roles}",
            )
        return role

    return _checker
