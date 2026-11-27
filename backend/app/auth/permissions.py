from collections.abc import Iterable

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "super_admin": frozenset({"*"}),
    "admin": frozenset({
        "users.manage", "roles.manage", "registry.read", "registry.write", "registry.archive", "batches.read",
        "pedigree.read", "pedigree.write", "genetics.read", "genetics.write", "health.read", "health.write",
        "breeding.read", "breeding.write", "batches.manage", "batches.validate", "batches.process",
        "analysis.queue", "analysis.read", "models.read", "reports.create", "reports.read",
        "audit.read", "system.read", "sources.manage", "horses.read.all",
    }),
    "data_manager": frozenset({
        "registry.read", "registry.write", "registry.archive", "pedigree.read", "pedigree.write", "genetics.read", "batches.read",
        "health.read", "breeding.read", "batches.manage", "batches.validate", "batches.process",
        "reports.create", "reports.read", "sources.manage", "horses.read.all",
    }),
    "genetic_specialist": frozenset({
        "registry.read", "pedigree.read", "pedigree.write", "genetics.read", "genetics.write", "batches.read", "batches.manage",
        "batches.validate", "batches.process", "analysis.queue", "analysis.read", "models.read",
        "reports.create", "reports.read", "horses.read.all",
    }),
    "veterinarian": frozenset({
        "registry.read", "pedigree.read", "genetics.read", "health.read", "health.write",
        "breeding.read", "reports.read", "horses.read.all",
    }),
    "horse_owner": frozenset({"horses.self.read", "horses.self.write", "pedigree.self.read", "health.self.read", "breeding.self.read", "reports.self.read"}),
    "researcher": frozenset({"registry.read", "pedigree.read", "batches.read", "analysis.read", "models.read", "reports.read", "horses.read.all"}),
    "viewer": frozenset({"registry.read", "pedigree.read", "reports.read", "horses.read.all"}),
}

ROLE_LABELS = {
    "super_admin": "Super Admin", "admin": "Admin", "data_manager": "Data Manager",
    "genetic_specialist": "Genetic Specialist", "veterinarian": "Veterinarian",
    "horse_owner": "Horse Owner", "researcher": "Researcher", "viewer": "Viewer",
}


def has_permission(role_codes: Iterable[str], permission: str) -> bool:
    return any(permission in ROLE_PERMISSIONS.get(role, frozenset()) or "*" in ROLE_PERMISSIONS.get(role, frozenset()) for role in role_codes)


def permissions_for(role_codes: Iterable[str]) -> set[str]:
    result: set[str] = set()
    for role in role_codes:
        permissions = ROLE_PERMISSIONS.get(role, frozenset())
        if "*" in permissions:
            return {"*"}
        result.update(permissions)
    return result
