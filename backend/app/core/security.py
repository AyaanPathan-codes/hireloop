from dataclasses import dataclass
from functools import lru_cache

import jwt
from fastapi import Depends, Header

from app.core.config import get_settings
from app.core.errors import AppError


@dataclass
class CurrentUser:
    id: str
    email: str | None


@lru_cache
def _jwks_client(url: str) -> jwt.PyJWKClient:
    # Caches Supabase's public signing keys; refetches when a new key id appears.
    return jwt.PyJWKClient(url)


def decode_token(token: str) -> dict:
    """Verify a Supabase access token and return its claims.

    Two modes:
    - SUPABASE_JWT_SECRET set  -> legacy HS256 shared secret.
    - otherwise                -> asymmetric keys from SUPABASE_URL/auth/v1/.well-known/jwks.json
      (the default for new Supabase projects).
    """
    settings = get_settings()
    if settings.supabase_jwt_secret:
        key, algorithms = settings.supabase_jwt_secret, ["HS256"]
    else:
        if not settings.supabase_url:
            raise jwt.InvalidTokenError("No JWT secret or Supabase URL configured")
        jwks_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/.well-known/jwks.json"
        key = _jwks_client(jwks_url).get_signing_key_from_jwt(token).key
        algorithms = ["ES256", "RS256"]
    return jwt.decode(token, key, algorithms=algorithms, audience=settings.supabase_jwt_audience)


def get_current_user(authorization: str | None = Header(default=None)) -> CurrentUser:
    """FastAPI dependency. The user id always comes from the token's `sub` claim, never the body."""
    if not authorization or not authorization.startswith("Bearer "):
        raise AppError("UNAUTHORIZED", "Please log in again.", status=401)

    token = authorization.removeprefix("Bearer ").strip()
    try:
        claims = decode_token(token)
    except (jwt.PyJWTError, KeyError):
        raise AppError("UNAUTHORIZED", "Your session expired. Please log in again.", status=401)

    if not claims.get("sub"):
        raise AppError("UNAUTHORIZED", "Please log in again.", status=401)
    return CurrentUser(id=claims["sub"], email=claims.get("email"))


CurrentUserDep = Depends(get_current_user)
