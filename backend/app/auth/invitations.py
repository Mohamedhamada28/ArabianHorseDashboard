"""All issuances and redemptions serialize on the super_admin role."""
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import Role, User, user_roles
from app.models.identity import TeamInvitation


def digest(code):
    return sha256(code.encode()).hexdigest()


def team_role(session):
    return session.scalars(select(Role).where(Role.code == "super_admin").with_for_update()).one()


def occupied(session, role):
    return session.scalar(select(func.count()).select_from(user_roles).where(user_roles.c.role_id == role.id))


def issue(session: Session, actor: User, email: str):
    role = team_role(session)
    if not actor.is_active or role.id not in {r.id for r in actor.roles}:
        raise ValueError("A current Super Admin is required.")
    if session.scalar(select(User.id).where(func.lower(User.email) == email)):
        raise ValueError("This email already has an account.")
    now = datetime.now(UTC)
    others = session.scalar(select(func.count()).select_from(TeamInvitation).where(
        TeamInvitation.used_at.is_(None), TeamInvitation.expires_at > now, TeamInvitation.email != email))
    if occupied(session, role) + others >= 6:
        raise ValueError("All six team seats are allocated.")
    code = token_urlsafe(32)
    session.merge(TeamInvitation(email=email, code_hash=digest(code), issued_by=actor.id,
                                 expires_at=now + timedelta(days=7), used_at=None))
    return code


def redeem(session, email, code):
    role = team_role(session)
    if occupied(session, role) >= 6:
        return None
    now = datetime.now(UTC)
    consumed = session.execute(update(TeamInvitation).where(
        TeamInvitation.email == email, TeamInvitation.code_hash == digest(code),
        TeamInvitation.expires_at > now, TeamInvitation.used_at.is_(None)
    ).values(used_at=now).execution_options(synchronize_session=False))
    return role if consumed.rowcount == 1 else None
