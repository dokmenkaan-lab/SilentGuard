"""Token-based role authentication and authorization for SilentGuard."""
from __future__ import annotations

from fastapi import Depends, Header, HTTPException, Query, status
from backend.app.core.config import Settings, get_settings


def resolve_role(token: str | None, settings: Settings) -> str | None:
    """Map a non-empty token to its authorized role, or return None if invalid/blank."""
    if not token or not token.strip():
        return None
    t = token.strip()
    if settings.user_token and t == settings.user_token:
        return "user"
    if settings.caregiver_token and t == settings.caregiver_token:
        return "caregiver"
    if settings.research_token and t == settings.research_token:
        return "research"
    return None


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
