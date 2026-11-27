from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import JSON_DOCUMENT, Base, Timestamped, UUIDPrimaryKey


class Batch(UUIDPrimaryKey, Timestamped, Base):
    __tablename__ = "batches"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    source: Mapped[str] = mapped_column(String(300), nullable=False)
    data_classification: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Uploaded")
    validation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="Pending")
    dataset_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    uploaded_by: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    validation_report: Mapped[dict[str, Any] | None] = mapped_column(JSON_DOCUMENT, nullable=True)
    created_by_import_key: Mapped[str | None] = mapped_column(String(160), unique=True, nullable=True)


class BatchFile(UUIDPrimaryKey, Timestamped, Base):
    __tablename__ = "batch_files"

    batch_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("batches.id", ondelete="CASCADE"), index=True, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(300), nullable=False)
    data_source_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True)
    storage_key: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    media_kind: Mapped[str] = mapped_column(String(40), nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)


class BatchEvent(UUIDPrimaryKey, Base):
    __tablename__ = "batch_events"
    __table_args__ = (Index("ix_batch_events_history", "batch_id", "created_at"),)

    batch_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("batches.id", ondelete="CASCADE"), nullable=False)
    actor_user_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class BatchRecord(UUIDPrimaryKey, Timestamped, Base):
    __tablename__ = "batch_records"
    __table_args__ = (
        Index("ix_batch_records_source", "batch_id", "source_sheet", "source_row_number"),
        Index("ix_batch_records_class", "batch_id", "data_classification"),
    )

    batch_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("batches.id", ondelete="CASCADE"), nullable=False)
    source_file_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("batch_files.id", ondelete="SET NULL"), nullable=True)
    source_sheet: Mapped[str] = mapped_column(String(160), nullable=False)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    source_record_key: Mapped[str | None] = mapped_column(String(200), nullable=True)
    record_type: Mapped[str] = mapped_column(String(100), nullable=False)
    data_classification: Mapped[str] = mapped_column(String(40), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(120), nullable=False, default="Needs Review")
    raw_values: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, nullable=False)


class AnalysisJob(UUIDPrimaryKey, Timestamped, Base):
    __tablename__ = "analysis_jobs"
    __table_args__ = (Index("ix_analysis_jobs_queue", "status", "created_at"),)

    batch_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("batches.id", ondelete="SET NULL"), nullable=True)
    requested_by: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    job_type: Mapped[str] = mapped_column(String(100), nullable=False)
    request_key: Mapped[str | None] = mapped_column(String(200), unique=True, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="Queued")
    parameters: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, nullable=False, default=dict)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON_DOCUMENT, nullable=True)
    error_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    software_versions: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, nullable=False, default=dict)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    worker_id: Mapped[str | None] = mapped_column(String(160), nullable=True)


class MLModel(UUIDPrimaryKey, Timestamped, Base):
    __tablename__ = "ml_models"

    batch_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("batches.id", ondelete="CASCADE"), index=True, nullable=False)
    model_name: Mapped[str] = mapped_column(String(200), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(100), nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(64), nullable=False)
    data_classification: Mapped[str] = mapped_column(String(40), nullable=False)
    training_status: Mapped[str] = mapped_column(String(24), nullable=False, default="Not Run")
    training_sample_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    validation_sample_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    feature_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    validation_strategy: Mapped[str] = mapped_column(String(500), nullable=False)
    metrics: Mapped[dict[str, Any] | None] = mapped_column(JSON_DOCUMENT, nullable=True)
    model_version: Mapped[str] = mapped_column(String(80), nullable=False)
    artifact_storage_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    trained_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ModelExperiment(UUIDPrimaryKey, Timestamped, Base):
    __tablename__ = "model_experiments"

    model_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("ml_models.id", ondelete="CASCADE"), nullable=False, index=True)
    job_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("analysis_jobs.id", ondelete="CASCADE"), nullable=False)
    parameters: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, nullable=False, default=dict)
    metrics: Mapped[dict[str, Any] | None] = mapped_column(JSON_DOCUMENT, nullable=True)
    validation_groups: Mapped[dict[str, Any]] = mapped_column(JSON_DOCUMENT, nullable=False, default=dict)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
