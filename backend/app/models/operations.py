from datetime import date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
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


class HealthRecord(UUIDPrimaryKey, Timestamped, SourceStamped, Base):
    __tablename__ = "health_records"

    horse_uid: Mapped[str] = mapped_column(String(120), ForeignKey("horses.horse_uid", ondelete="CASCADE"), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(120), nullable=False)
    event_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Unknown")
    description: Mapped[str] = mapped_column(Text, nullable=False)
    report_reference: Mapped[str | None] = mapped_column(String(1000), nullable=True)


class BreedingPlan(UUIDPrimaryKey, Timestamped, SourceStamped, Base):
    __tablename__ = "breeding_plans"

    plan_name: Mapped[str] = mapped_column(String(200), nullable=False)
    sire_uid: Mapped[str] = mapped_column(String(120), ForeignKey("horses.horse_uid", ondelete="RESTRICT"), nullable=False)
    dam_uid: Mapped[str] = mapped_column(String(120), ForeignKey("horses.horse_uid", ondelete="RESTRICT"), nullable=False)
    planned_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Draft")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class DataSource(UUIDPrimaryKey, Timestamped, Base):
    __tablename__ = "data_sources"

    source_type: Mapped[str] = mapped_column(String(80), nullable=False)
    source_name: Mapped[str] = mapped_column(String(300), nullable=False)
    source_uri: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    source_classification: Mapped[str] = mapped_column(String(40), nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, nullable=False, default=dict)


class VerificationEvidence(UUIDPrimaryKey, Timestamped, Base):
    __tablename__ = "verification_evidence"
    __table_args__ = (Index("ix_evidence_entity", "entity_type", "entity_id"),)

    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(160), nullable=False)
    field_name: Mapped[str] = mapped_column(String(120), nullable=False)
    field_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Needs Review")
    data_source_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True)
    source_location: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, nullable=False, default=dict)
    reviewed_by: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class AuditLog(UUIDPrimaryKey, Base):
    __tablename__ = "audit_logs"

    actor_user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    before_value: Mapped[dict[str, Any] | None] = mapped_column(JSON_DOCUMENT, nullable=True)
    after_value: Mapped[dict[str, Any] | None] = mapped_column(JSON_DOCUMENT, nullable=True)
    source: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Report(UUIDPrimaryKey, Timestamped, Base):
    __tablename__ = "reports"

    report_type: Mapped[str] = mapped_column(String(120), nullable=False)
    requested_by: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    batch_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("batches.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Queued")
    storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    parameters: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, nullable=False, default=dict)


class Notification(UUIDPrimaryKey, Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_created", "user_id", "created_at"),
        Index("ix_notifications_user_read", "user_id", "read_at"),
    )

    user_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    target_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, nullable=False, default=dict)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
