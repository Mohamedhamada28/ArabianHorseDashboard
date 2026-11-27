from app.auth.permissions import ROLE_PERMISSIONS, has_permission


def test_all_requested_roles_are_defined_with_backend_permissions():
    assert {
        "super_admin", "admin", "data_manager", "genetic_specialist",
        "veterinarian", "horse_owner", "researcher", "viewer",
    } <= set(ROLE_PERMISSIONS)
    assert "registry.write" in ROLE_PERMISSIONS["data_manager"]
    assert "health.write" in ROLE_PERMISSIONS["veterinarian"]
    assert "analysis.queue" in ROLE_PERMISSIONS["genetic_specialist"]


def test_owner_scope_is_not_replaced_by_global_registry_access():
    assert has_permission(["horse_owner"], "horses.self.read")
    assert not has_permission(["horse_owner"], "horses.read.all")
    assert has_permission(["admin"], "horses.read.all")
