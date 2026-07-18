"""
Supabase JWT verification.

Supabase issues HS256-signed JWTs (secret = SUPABASE_JWT_SECRET) for both
the anon and authenticated roles. This module verifies the bearer token
sent by the frontend (already logged in via supabase-js) and exposes the
current user to route handlers.
"""
from typing import Optional

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from pydantic import BaseModel

from app.config.settings import settings

bearer_scheme = HTTPBearer(auto_error=False)


class CurrentUser(BaseModel):
    id: str
    email: Optional[str] = None
    role: str = "authenticated"


def decode_supabase_jwt(token: str) -> dict:
    try:
        payload = jwt.decode(
            token,
            settings.SUPABASE_JWT_SECRET,
            algorithms=["HS256"],
            audience="authenticated",
            options={"verify_aud": bool(settings.SUPABASE_JWT_SECRET)},
        )
        return payload
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> CurrentUser:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_supabase_jwt(credentials.credentials)
    return CurrentUser(
        id=payload.get("sub"),
        email=payload.get("email"),
        role=payload.get("role", "authenticated"),
    )


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Optional[CurrentUser]:
    """For endpoints that work for both anonymous + logged in users."""
    if credentials is None:
        return None
    try:
        payload = decode_supabase_jwt(credentials.credentials)
        return CurrentUser(
            id=payload.get("sub"),
            email=payload.get("email"),
            role=payload.get("role", "authenticated"),
        )
    except HTTPException:
        return None


async def require_admin_key(x_admin_key: Optional[str] = Header(default=None)) -> None:
    """
    Protects operational endpoints (/api/admin/*): ingestion triggers,
    system health checks. These aren't end-user features and don't fit
    Supabase's user-login model well, so this uses a simple shared-secret
    header instead.

    Deliberately fails CLOSED: if ADMIN_API_KEY isn't configured, every
    request is rejected rather than silently left open. An empty/missing
    setting should never mean "no auth required" for an admin surface.
    """
    if not settings.ADMIN_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Admin endpoints are disabled: ADMIN_API_KEY is not configured on the server.",
        )
    if not x_admin_key or x_admin_key != settings.ADMIN_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid X-Admin-Key header.",
        )
