from types import SimpleNamespace
from uuid import uuid4

from app.api.v1.auth import summarize


def test_user_summary_includes_effective_permissions_for_frontend_navigation():
    user = SimpleNamespace(
        id=uuid4(),
        email="owner@example.invalid",
        display_name="Horse Owner",
        owner_id=None,
        roles=[SimpleNamespace(code="horse_owner", permissions=[SimpleNamespace(code="pedigree.self.read"), SimpleNamespace(code="horses.self.read")])],
    )

    result = summarize(user)

    assert "pedigree.self.read" in result.permissions
    assert "genetics.read" not in result.permissions
