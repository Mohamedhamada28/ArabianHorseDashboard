from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.permissions import ROLE_LABELS, ROLE_PERMISSIONS
from app.models import Permission, Role


def seed_roles(session: Session) -> None:
    role_by_code = {row.code: row for row in session.scalars(select(Role)).all()}
    for code, label in ROLE_LABELS.items():
        role = role_by_code.get(code)
        if role is None:
            role = Role(code=code, display_name=label)
            session.add(role)
            role_by_code[code] = role

    codes = sorted({permission for permissions in ROLE_PERMISSIONS.values() for permission in permissions if permission != "*"})
    permissions = {row.code: row for row in session.scalars(select(Permission)).all()}
    for code in codes:
        if code not in permissions:
            permission = Permission(code=code, description=code.replace(".", " ").replace("_", " ").capitalize())
            session.add(permission)
            permissions[code] = permission
    session.flush()
    for role_code, permission_codes in ROLE_PERMISSIONS.items():
        role_by_code[role_code].permissions = [permissions[code] for code in permission_codes if code != "*" and code in permissions]
