from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import (
    JSON_DOCUMENT,
    Base,
    SourceStamped,
    Timestamped,
    UUIDPrimaryKey,
)


class Owner(UUIDPrimaryKey, Timestamped, Base):
    __tablename__ = "owners"

    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    contact_private: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, nullable=False, default=dict)
    source_reference: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, nullable=False, default=dict)


class Horse(Timestamped, SourceStamped, Base):
    __tablename__ = "horses"
    __table_args__ = (CheckConstraint("sex IN ('Male', 'Female', 'Unknown')", name="sex_valid"),)

    horse_uid: Mapped[str] = mapped_column(String(120), primary_key=True)
    registration_number: Mapped[str | None] = mapped_column(String(120), unique=True, index=True, nullable=True)
    microchip_id: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    name_ar: Mapped[str | None] = mapped_column(String(300), nullable=True)
    sex: Mapped[str] = mapped_column(String(12), nullable=False, default="Unknown")
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    birth_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    strain: Mapped[str | None] = mapped_column(String(160), nullable=True)
    color: Mapped[str | None] = mapped_column(String(120), nullable=True)
    owner_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("owners.id", ondelete="SET NULL"), index=True, nullable=True)
    record_status: Mapped[str] = mapped_column(String(24), nullable=False, default="Active")
    legacy_risk_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    original_identifiers: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, nullable=False, default=dict)


class ParentageClaim(UUIDPrimaryKey, Timestamped, SourceStamped, Base):
    __tablename__ = "parentage_claims"
    __table_args__ = (CheckConstraint("parent_role IN ('Sire', 'Dam')", name="parent_role_valid"),)

    horse_uid: Mapped[str] = mapped_column(String(120), ForeignKey("horses.horse_uid", ondelete="CASCADE"), index=True, nullable=False)
    parent_role: Mapped[str] = mapped_column(String(8), nullable=False)
    parent_name_raw: Mapped[str] = mapped_column(String(300), nullable=False)
    candidate_parent_uid: Mapped[str | None] = mapped_column(String(120), ForeignKey("horses.horse_uid", ondelete="SET NULL"), nullable=True)
    resolution_method: Mapped[str | None] = mapped_column(String(80), nullable=True)
    confidence: Mapped[str] = mapped_column(String(30), nullable=False, default="Unresolved")
    evidence_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class PedigreeRelationship(UUIDPrimaryKey, Timestamped, SourceStamped, Base):
    __tablename__ = "pedigree_relationships"
    __table_args__ = (
        UniqueConstraint("horse_uid", "parent_role", name="one_parent_role_per_horse"),
        CheckConstraint("parent_role IN ('Sire', 'Dam')", name="parent_role_valid"),
        CheckConstraint("parent_uid IS NOT NULL OR (parent_name IS NOT NULL AND length(trim(parent_name)) > 0)", name="parent_reference_present"),
        CheckConstraint("horse_uid <> parent_uid", name="not_self_parent"),
        Index("ix_pedigree_parent_uid", "parent_uid"),
    )

    horse_uid: Mapped[str] = mapped_column(String(120), ForeignKey("horses.horse_uid", ondelete="CASCADE"), nullable=False)
    parent_uid: Mapped[str | None] = mapped_column(String(120), ForeignKey("horses.horse_uid", ondelete="RESTRICT"), nullable=True)
    parent_name: Mapped[str | None] = mapped_column(String(300), nullable=True)
    parent_role: Mapped[str] = mapped_column(String(8), nullable=False)
    confidence: Mapped[str | None] = mapped_column(String(30), nullable=True)
    evidence_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class InbreedingCalculation(UUIDPrimaryKey, Base):
    __tablename__ = "inbreeding_calculations"
    __table_args__ = (Index("ix_inbreeding_horse_latest", "horse_uid", "calculated_at"),)

    horse_uid: Mapped[str] = mapped_column(String(120), ForeignKey("horses.horse_uid", ondelete="CASCADE"), nullable=False)
    coefficient: Mapped[float | None] = mapped_column(nullable=True)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    calculation_method: Mapped[str] = mapped_column(String(160), nullable=False)
    algorithm_version: Mapped[str] = mapped_column(String(80), nullable=False)
    generations_checked: Mapped[int] = mapped_column(Integer, nullable=False)
    known_ancestor_slots: Mapped[int] = mapped_column(Integer, nullable=False)
    total_ancestor_slots: Mapped[int] = mapped_column(Integer, nullable=False)
    pedigree_completeness: Mapped[float] = mapped_column(nullable=False)
    common_ancestor_uids: Mapped[list[str]] = mapped_column(JSON_DOCUMENT, nullable=False, default=list)
    generation_coverage: Mapped[list[dict]] = mapped_column(JSON_DOCUMENT, nullable=False, default=list)
    path_contributions: Mapped[list[dict]] = mapped_column(JSON_DOCUMENT, nullable=False, default=list)
    founder_assumptions: Mapped[list[str]] = mapped_column(JSON_DOCUMENT, nullable=False, default=list)
    invalid_relationships: Mapped[list[str]] = mapped_column(JSON_DOCUMENT, nullable=False, default=list)
    matrix_validation: Mapped[dict] = mapped_column(JSON_DOCUMENT, nullable=False, default=dict)
    calculation_warnings: Mapped[list[str]] = mapped_column(JSON_DOCUMENT, nullable=False, default=list)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class GeneticTest(UUIDPrimaryKey, Timestamped, SourceStamped, Base):
    __tablename__ = "genetic_tests"

    horse_uid: Mapped[str] = mapped_column(String(120), ForeignKey("horses.horse_uid", ondelete="CASCADE"), index=True, nullable=False)
    condition_code: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    result: Mapped[str] = mapped_column(String(80), nullable=False)
    test_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    laboratory: Mapped[str | None] = mapped_column(String(200), nullable=True)
    report_reference: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    result_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class GeneticRiskAssessment(UUIDPrimaryKey, Base):
    """Auditable offspring-risk calculation; probabilities are null if evidence is incomplete."""

    __tablename__ = "genetic_risk_assessments"
    __table_args__ = (Index("ix_genetic_risk_horse_latest", "horse_uid", "assessed_at"),)

    horse_uid: Mapped[str] = mapped_column(String(120), ForeignKey("horses.horse_uid", ondelete="CASCADE"), nullable=False)
    condition_code: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    inheritance_pattern: Mapped[str] = mapped_column(String(80), nullable=False)
    affected_probability: Mapped[float | None] = mapped_column(nullable=True)
    carrier_probability: Mapped[float | None] = mapped_column(nullable=True)
    clear_probability: Mapped[float | None] = mapped_column(nullable=True)
    rule_version: Mapped[str] = mapped_column(String(80), nullable=False)
    methodology: Mapped[str] = mapped_column(Text, nullable=False)
    limitations: Mapped[list[str]] = mapped_column(JSON_DOCUMENT, nullable=False, default=list)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, nullable=False, default=dict)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class GeneticVariant(UUIDPrimaryKey, Timestamped, SourceStamped, Base):
    __tablename__ = "genetic_variants"

    genetic_test_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("genetic_tests.id", ondelete="CASCADE"), nullable=True)
    sample_id: Mapped[str | None] = mapped_column(String(160), index=True, nullable=True)
    marker_id: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    chromosome: Mapped[str | None] = mapped_column(String(40), nullable=True)
    position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ref_allele: Mapped[str | None] = mapped_column(String(4), nullable=True)
    alt_allele: Mapped[str | None] = mapped_column(String(4), nullable=True)
    genotype_dosage: Mapped[float | None] = mapped_column(nullable=True)
    missing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
