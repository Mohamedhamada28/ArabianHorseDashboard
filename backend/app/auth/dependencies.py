from collections.abc import Callable
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.auth.tokens import decode_access_token
from app.config import get_settings
from app.db import get_session
from app.models import Horse, Role, User

bearer_scheme = HTTPBearer(auto_error=False, scheme_name="BearerAuth")
SessionDep = Annotated[Session, Depends(get_session)]


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: SessionDep,
) -> User:
    if credentials is None:
        raise HTTPException(status_code=401, detail="Authentication required.", headers={"WWW-Authenticate": "Bearer"})
    settings = get_settings()
    if not settings.jwt_secret:
        raise HTTPException(status_code=503, detail="Authentication is not configured.")
    try:
        claims = decode_access_token(credentials.credentials, secret=settings.jwt_secret, issuer=settings.jwt_issuer)
        user_id = UUID(claims["sub"])
    except (InvalidTokenError, ValueError, TypeError, KeyError) as exc:
        raise HTTPException(status_code=401, detail="Invalid access token.", headers={"WWW-Authenticate": "Bearer"}) from exc
    user = session.scalar(select(User).options(selectinload(User.roles).selectinload(Role.permissions)).where(User.id == user_id))
    if user is None or not user.is_active or user.token_version != claims["ver"]:
        raise HTTPException(status_code=401, detail="Invalid access token.", headers={"WWW-Authenticate": "Bearer"})
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_super_admin(user: CurrentUser) -> User:
    if not any(role.code == "super_admin" for role in user.roles):
        raise HTTPException(403, "Super Admin access required.")
    return user


SuperAdmin = Annotated[User, Depends(require_super_admin)]


def user_has_permission(user: User, permission: str) -> bool:
    return any(role.code == "super_admin" or any(item.code == permission for item in role.permissions) for role in user.roles)


def require_permission(permission: str) -> Callable[..., User]:
    def dependency(user: CurrentUser) -> User:
        if not user_has_permission(user, permission):
            raise HTTPException(status_code=403, detail="You do not have permission to perform this action.")
        return user
    dependency.__name__ = f"require_{permission.replace('.', '_')}"
    return dependency


def authorize_horse(user: User, horse: Horse, *, action: str = "read") -> None:
    if user_has_permission(user, "horses.read.all"):
        return
    own_permission = f"horses.self.{action}"
    if user.owner_id is None or horse.owner_id != user.owner_id or not user_has_permission(user, own_permission):
        raise HTTPException(status_code=404, detail="Horse not found.")
