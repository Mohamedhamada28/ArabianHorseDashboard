from app.models import Base, BatchRecord


def test_schema_contains_the_required_data_domains():
    expected = {
        "horses", "owners", "parentage_claims", "pedigree_relationships",
        "genetic_tests", "genetic_variants", "health_records", "breeding_plans",
        "batches", "batch_files", "batch_records", "batch_events", "users", "roles", "permissions", "audit_logs",
        "analysis_jobs", "ml_models", "model_experiments", "reports", "data_sources",
        "verification_evidence", "inbreeding_calculations",
    }

    assert expected <= set(Base.metadata.tables)


def test_horse_registry_uses_stable_identifiers_and_unique_registration_numbers():
    horses = Base.metadata.tables["horses"]

    assert "horse_uid" in horses.c
    assert horses.c.horse_uid.primary_key
    assert horses.c.registration_number.unique
    assert "name" not in {column.name for column in horses.primary_key.columns}


def test_pedigree_parent_and_role_are_unique_per_horse():
    relationships = Base.metadata.tables["pedigree_relationships"]
    unique_pairs = {tuple(column.name for column in constraint.columns) for constraint in relationships.constraints if constraint.__class__.__name__ == "UniqueConstraint"}

    assert ("horse_uid", "parent_role") in unique_pairs


def test_uploaded_files_link_to_a_provenance_source_record():
    files = Base.metadata.tables["batch_files"]

    assert "data_source_id" in files.c
    assert any(fk.target_fullname == "data_sources.id" for fk in files.c.data_source_id.foreign_keys)


def test_source_row_verification_status_supports_long_source_evidence_labels():
    assert BatchRecord.__table__.c.verification_status.type.length >= 64
