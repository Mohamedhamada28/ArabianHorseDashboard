"""Invitation integration with an ephemeral database and no operational accounts."""
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.auth.invitations import issue
from app.db import get_session
from app.main import app
from app.models import AuditLog, Base, Role, User, user_roles, role_permissions, Permission
from app.models.identity import TeamInvitation


def test_invitation_lifecycle():
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine, tables=[x.__table__ for x in (User, Role, Permission, AuditLog, TeamInvitation)] +
                             [user_roles, role_permissions])
    def sessions():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_session] = sessions
    try:
        client = TestClient(app)
        def register(email, code=None):
            fields = dict(email=email, password="temporary-unit-test", display_name="Test")
            if code is not None:
                fields["invitation_code"] = code
            return client.post("/api/v1/auth/register", json=fields)

        with Session(engine) as db:
            actor = User(email="issuer@example.test", display_name="Test", password_hash="unused",
                         roles=[Role(code="super_admin", display_name="Super Admin")])
            other = User(email="reader@example.test", display_name="Test", password_hash="unused")
            db.add_all([actor, other])
            db.commit()
            email = "member0@example.test"
            with pytest.raises(ValueError):
                issue(db, other, email)
            with pytest.raises(ValueError):
                issue(db, actor, actor.email)
            old = issue(db, actor, email)
            db.commit()
            codes = [issue(db, actor, f"member{i}@example.test") for i in range(5)]
            db.commit()
            assert len(set(codes)) == 5
            with pytest.raises(ValueError):
                issue(db, actor, "seventh@example.test")
            assert db.get(TeamInvitation, email).code_hash != codes[0]
        assert register(email).status_code == 422
        assert register(email, old).status_code == 403
        assert register("other@example.test", codes[0]).status_code == 403
        result = register(email.upper(), codes[0])
        assert result.status_code == 201 and result.json()["roles"] == ["super_admin"]
        assert result.json()["permissions"] == ["*"]
        assert register(email, codes[0]).status_code == 403
        with Session(engine) as db:
            db.get(TeamInvitation, "member1@example.test").expires_at = datetime.now(UTC)-timedelta(seconds=1)
            db.commit()
            assert codes[0] not in str(db.scalar(select(AuditLog)).after_value)
        assert register("member1@example.test", codes[1]).status_code == 403
    finally:
        app.dependency_overrides.pop(get_session)
        engine.dispose()
