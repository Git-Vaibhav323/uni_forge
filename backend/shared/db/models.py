from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from shared.db.base import Base


class UserProfileRow(Base):
    """One row per Supabase Auth user, created/refreshed on first authenticated
    request (see `gateway/auth.py:ensure_user_profile`) — never written from
    frontend-supplied data directly, only from a verified JWT's claims."""

    __tablename__ = "user_profiles"

    # The Supabase user id (JWT `sub`) — not a locally generated id, so a
    # profile is always addressable by the same value the token carries.
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    full_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class ProjectRow(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    # Nullable on purpose: projects created before auth existed have no owner.
    # They stay reachable by any authenticated user (a legacy/shared state,
    # not a security hole — see docs/authentication) rather than becoming
    # orphaned; every project created from here on is stamped with an owner
    # and isolated from every other user. ON DELETE SET NULL rather than
    # CASCADE — removing a profile must not silently delete someone's jobs.
    user_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("user_profiles.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    goal: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False, default="draft")
    completion_score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    blocking_fields_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    conflicts_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pending_approvals_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class DocumentRow(Base):
    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="processing")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(1024), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    pages: Mapped[int | None] = mapped_column(Integer, nullable=True)


class AttributeRow(Base):
    __tablename__ = "attributes"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    raw_value: Mapped[str] = mapped_column(Text, nullable=False, default="")
    normalized_value: Mapped[str | None] = mapped_column(String(255), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="missing")
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default="low")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    evidence_rows: Mapped[list["AttributeEvidenceRow"]] = relationship(
        back_populates="attribute", cascade="all, delete-orphan"
    )


class AttributeEvidenceRow(Base):
    __tablename__ = "attribute_evidence"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    attribute_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("attributes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_id: Mapped[str] = mapped_column(String(32), nullable=False)
    document_name: Mapped[str] = mapped_column(String(512), nullable=False)
    document_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    quote: Mapped[str] = mapped_column(Text, nullable=False)
    # What THIS source said for the field. Needed to render a conflict as
    # "source A says X / source B says Y" (M5). Not part of the locked
    # Evidence wire shape — review-service reads these rows directly.
    value: Mapped[str | None] = mapped_column(String(255), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    attribute: Mapped["AttributeRow"] = relationship(back_populates="evidence_rows")


class ReviewItemRow(Base):
    """One open decision for one field on one job.

    Identity is (project_id, field) — deliberately NOT the attribute id, which
    evidence-service regenerates on every re-scan (see evidence_service
    repository `_persist`). Keying on the field name lets a review item and its
    recorded decision survive "Re-scan documents".
    """

    __tablename__ = "review_items"
    __table_args__ = (
        UniqueConstraint("project_id", "field", name="uq_review_items_project_field"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field: Mapped[str] = mapped_column(String(128), nullable=False)
    product_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    issue_type: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    current_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    proposed_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Serialized list[ConflictValue] — the disagreeing sources with their quotes.
    values_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    evidence_ids_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    affected_products: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    # Fingerprint of the underlying disagreement. When a re-scan produces the
    # same signature we keep an existing decision instead of re-asking.
    signature: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    # Value the reviewer approved/typed; replayed onto attributes after re-scan.
    resolved_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class ReviewDecisionRow(Base):
    """Append-only audit trail. Never updated, never deleted by the service."""

    __tablename__ = "review_decisions"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    review_item_id: Mapped[str] = mapped_column(
        String(40), ForeignKey("review_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    field: Mapped[str] = mapped_column(String(128), nullable=False)
    action: Mapped[str] = mapped_column(String(16), nullable=False)
    value: Mapped[str | None] = mapped_column(Text, nullable=True)
    propagate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    affected_fields: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ProductRelationshipRow(Base):
    """A derived link between two jobs — never asserted, always justified.

    `basis` records WHY the link exists (e.g. "same manufacturer and model
    family"), so a propagated correction can be explained rather than trusted.
    """

    __tablename__ = "product_relationships"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "related_project_id", "relation", name="uq_relationship_pair"
        ),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    related_project_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    relation: Mapped[str] = mapped_column(String(32), nullable=False, default="variant")
    basis: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class CompatibilityFindingRow(Base):
    """Result of one deterministic rule for one job. `unknown` means abstained."""

    __tablename__ = "compatibility_findings"
    __table_args__ = (
        UniqueConstraint("project_id", "rule", name="uq_compat_project_rule"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    rule: Mapped[str] = mapped_column(String(64), nullable=False)
    field: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="unknown")
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    required_value: Mapped[str | None] = mapped_column(String(255), nullable=True)
    rated_value: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    evidence_ids_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class BomLineRow(Base):
    """One line of a resolved BOM/configuration. `missing` lines are the point."""

    __tablename__ = "bom_lines"
    __table_args__ = (
        UniqueConstraint("project_id", "position", name="uq_bom_project_position"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="specification")
    component: Mapped[str] = mapped_column(String(512), nullable=False)
    quantity: Mapped[str | None] = mapped_column(String(32), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="missing")
    source_field: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    evidence_ids_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class CatalogLineRow(Base):
    """One evaluated row from an uploaded catalog CSV."""

    __tablename__ = "catalog_lines"
    __table_args__ = (
        UniqueConstraint(
            "project_id", "document_id", "row_index", name="uq_catalog_project_doc_row"
        ),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    row_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    mfg_part_num: Mapped[str] = mapped_column(String(128), nullable=False)
    part_desc: Mapped[str] = mapped_column(Text, nullable=False, default="")
    e1_brand: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    unilog_brand: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    dib_brand: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    part_manuf: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    e1_brand_norm: Mapped[str | None] = mapped_column(String(255), nullable=True)
    unilog_brand_norm: Mapped[str | None] = mapped_column(String(255), nullable=True)
    dib_brand_norm: Mapped[str | None] = mapped_column(String(255), nullable=True)
    part_manuf_norm: Mapped[str | None] = mapped_column(String(255), nullable=True)
    evaluation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="brand_gap")
    recommended_brand: Mapped[str | None] = mapped_column(String(255), nullable=True)
    brand_source: Mapped[str | None] = mapped_column(String(32), nullable=True)
    findings_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    # -- delivery-format enrichment (010) ---------------------------------
    dept: Mapped[str | None] = mapped_column(String(128), nullable=True)
    class_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    fine: Mapped[str | None] = mapped_column(String(128), nullable=True)
    classpath: Mapped[str | None] = mapped_column(String(512), nullable=True, index=True)
    manufacturer_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    brand_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    enrichment_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="unclassified", index=True
    )
    coverage: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    # The 252-column payload, its per-column provenance, the deliberate blanks
    # and their reasons. Text keeps the table portable to SQLite for tests.
    enriched_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    provenance_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    withheld_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class OutputRow(Base):
    """A generated artifact. One per (job, type) — regenerating replaces it.

    `storage_key` is null when the QA gate blocked generation: the row records
    why, but no file was written, because there was nothing legitimate to write.
    """

    __tablename__ = "outputs"
    __table_args__ = (
        UniqueConstraint("project_id", "type", name="uq_outputs_project_type"),
    )

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    type: Mapped[str] = mapped_column(String(64), nullable=False)
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    storage_key: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    content_type: Mapped[str] = mapped_column(
        String(128), nullable=False, default="text/markdown"
    )
    size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    qa_notes_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    generated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class QuestionRow(Base):
    __tablename__ = "questions"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    field: Mapped[str] = mapped_column(String(128), nullable=False)
    text: Mapped[str] = mapped_column(String(512), nullable=False)
    input_type: Mapped[str] = mapped_column(String(32), nullable=False)
    options_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    why_asked: Mapped[str] = mapped_column(String(1024), nullable=False)
    priority: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="open")
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class TaskJobRow(Base):
    """One long-running operation, tracked so no HTTP request has to wait.

    Extraction re-reads every document (OCR, per-page parsing), calls the LLM
    for replacement discovery, and fetches every web source — unbounded work
    that used to run inside the POST that triggered it. The request would sit
    open for minutes and the browser had no way to tell a slow backend from a
    dead one.

    Now the POST records a row here, hands back its id, and returns. The work
    runs behind the response and the client polls this row. `state` is the
    whole contract: queued → running → succeeded | failed.
    """

    __tablename__ = "task_jobs"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # "extract" | "generate" | "enrich_catalog"
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False, default="queued", index=True)
    # What the worker is doing right now, in the user's words. Never a
    # percentage — none of these operations can report one honestly.
    note: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # The finished payload (an artifact row, an attribute list), so a client
    # that polls after completion does not have to re-request it separately.
    result_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
