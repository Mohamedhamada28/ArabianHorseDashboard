from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session, selectinload

from app.auth.dependencies import CurrentUser, SessionDep, SuperAdmin
from app.auth.invitations import issue, redeem
from app.auth.passwords import hash_password, verify_password
from app.auth.tokens import create_access_token, hash_refresh_token, new_refresh_token
from app.config import get_settings
from app.models import AuditLog, AuthLoginAttempt, RefreshToken, Role, User
from app.schemas.auth import (
    InvitationEmail,
    LoginRequest,
    PasswordChangeRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    UserSummary,
)

router = APIRouter(prefix="/auth", tags=["authentication"])


def summarize(user: User) -> UserSummary:
    role_codes = [role.code for role in user.roles]
    permission_codes = {permission.code for role in user.roles for permission in role.permissions}
    if "super_admin" in role_codes:
        permission_codes = {"*"}
    return UserSummary(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        owner_id=user.owner_id,
        roles=role_codes,
        permissions=sorted(permission_codes),
    )


def issue_pair(session: Session, user: User, *, family_id=None) -> TokenPair:
    settings = get_settings()
    if not settings.jwt_secret:
        raise HTTPException(status_code=503, detail="Authentication is not configured.")
    raw_refresh = new_refresh_token()
    now = datetime.now(UTC)
    refresh = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(raw_refresh),
        family_id=family_id or uuid4(),
        expires_at=now + timedelta(days=settings.refresh_token_days),
    )
    session.add(refresh)
    access_lifetime = settings.access_token_minutes * 60
    access = create_access_token(str(user.id), token_version=user.token_version, secret=settings.jwt_secret, issuer=settings.jwt_issuer, lifetime_seconds=access_lifetime)
    return TokenPair(access_token=access, refresh_token=raw_refresh, expires_in=access_lifetime, user=summarize(user))


@router.post("/invitations", status_code=201)
def invite(request: InvitationEmail, response: Response, user: SuperAdmin, session: SessionDep):
    try:
        code = issue(session, user, request.email)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None
    session.commit()
    response.headers["Cache-Control"] = "no-store"
    return {"code": code}


@router.post("/register", response_model=UserSummary, status_code=status.HTTP_201_CREATED)
def register(request: RegisterRequest, session: SessionDep) -> UserSummary:
    role = redeem(session, request.email, request.invitation_code)
    if role is None or session.scalar(select(User.id).where(User.email == request.email)):
        raise HTTPException(status_code=403, detail="Invitation unavailable for this email.")
    if not request.display_name.strip():
        raise HTTPException(status_code=422, detail="Display name is required.")
    user = User(email=request.email, display_name=request.display_name.strip(), password_hash=hash_password(request.password), roles=[role])
    session.add(user)
    session.flush()
    session.add(AuditLog(action="user.register", entity_type="user", entity_id=str(user.id), after_value={"email": user.email, "roles": ["super_admin"]}, source="team-invitation"))
    session.commit()
    return summarize(user)


@router.post("/login", response_model=TokenPair, responses={429: {"description": "Too many failed login attempts."}})
def login(request: LoginRequest, http_request: Request, session: SessionDep) -> TokenPair:
    email_key = sha256(("email:" + request.email.strip().lower()).encode()).hexdigest()
    client_host = http_request.client.host if http_request.client else "unknown"
    ip_key = sha256(("ip:" + client_host).encode()).hexdigest()
    cutoff = datetime.now(UTC) - timedelta(minutes=15)
    session.execute(delete(AuthLoginAttempt).where(AuthLoginAttempt.attempted_at < cutoff))
    email_failures = session.scalar(select(func.count()).select_from(AuthLoginAttempt).where(AuthLoginAttempt.key_hash == email_key, AuthLoginAttempt.attempted_at >= cutoff)) or 0
    ip_failures = session.scalar(select(func.count()).select_from(AuthLoginAttempt).where(AuthLoginAttempt.key_hash == ip_key, AuthLoginAttempt.attempted_at >= cutoff)) or 0
    if max(email_failures, ip_failures) >= 5:
        session.rollback()
        raise HTTPException(status_code=429, detail="Too many failed login attempts. Try again later.", headers={"Retry-After": "900"})
    user = session.scalar(select(User).options(selectinload(User.roles)).where(User.email == request.email.strip().lower()))
    if user is None or not user.is_active or not verify_password(request.password, user.password_hash):
        session.add_all([AuthLoginAttempt(key_hash=email_key), AuthLoginAttempt(key_hash=ip_key)])
        session.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password.", headers={"WWW-Authenticate": "Bearer"})
    pair = issue_pair(session, user)
    session.execute(delete(AuthLoginAttempt).where(AuthLoginAttempt.key_hash.in_([email_key, ip_key])))
    session.add(AuditLog(action="auth.login", entity_type="user", entity_id=str(user.id), source="REST API"))
    session.commit()
    return pair


@router.post("/refresh", response_model=TokenPair)
def refresh(request: RefreshRequest, session: SessionDep) -> TokenPair:
    now = datetime.now(UTC)
    digest = hash_refresh_token(request.refresh_token)
    token = session.scalar(select(RefreshToken).where(RefreshToken.token_hash == digest).with_for_update())
    if token is None:
        raise HTTPException(status_code=401, detail="Invalid refresh token.")
    if token.revoked_at is not None:
        session.execute(update(RefreshToken).where(RefreshToken.family_id == token.family_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=now))
        user = session.get(User, token.user_id)
        if user:
            user.token_version += 1
        session.commit()
        raise HTTPException(status_code=401, detail="Refresh token reuse detected; this session has been revoked.")
    if token.expires_at <= now:
        token.revoked_at = now
        session.commit()
        raise HTTPException(status_code=401, detail="Refresh token has expired.")
    user = session.scalar(select(User).options(selectinload(User.roles)).where(User.id == token.user_id))
    if user is None or not user.is_active:
        token.revoked_at = now
        session.commit()
        raise HTTPException(status_code=401, detail="Invalid refresh token.")
    token.revoked_at = now
    pair = issue_pair(session, user, family_id=token.family_id)
    session.add(AuditLog(action="auth.refresh", entity_type="user", entity_id=str(user.id), source="REST API"))
    session.commit()
    return pair


@router.post("/logout")
def logout(user: CurrentUser, session: SessionDep) -> dict[str, bool]:
    now = datetime.now(UTC)
    session.execute(update(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)).values(revoked_at=now))
    user.token_version += 1
    session.add(AuditLog(action="auth.logout", entity_type="user", entity_id=str(user.id), source="REST API"))
    session.commit()
    return {"logged_out": True}


@router.post("/password")
def change_password(request: PasswordChangeRequest, user: CurrentUser, session: SessionDep) -> dict[str, bool]:
    session.refresh(user, with_for_update=True)
    if not verify_password(request.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    user.password_hash = hash_password(request.new_password)
    user.token_version += 1
    session.execute(update(RefreshToken).where(
        RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)
    ).values(revoked_at=datetime.now(UTC)))
    session.add(AuditLog(action="auth.password_change", entity_type="user", entity_id=str(user.id), source="REST API"))
    session.commit()
    return {"changed": True}


@router.get("/me", response_model=UserSummary)
def me(user: CurrentUser) -> UserSummary:
    return summarize(user)
