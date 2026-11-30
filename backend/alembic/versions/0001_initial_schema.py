"""Initial CertiVerify AI database schema.

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-28
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", sa.String(32), nullable=False, server_default="candidate"),
        sa.Column("organization", sa.String(255), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_role", "users", ["role"])

    op.create_table(
        "institutions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False, unique=True),
        sa.Column("code", sa.String(64), nullable=False, unique=True),
        sa.Column("country", sa.String(120), nullable=False, server_default="India"),
        sa.Column("domain", sa.String(255), nullable=False),
        sa.Column("verification_api_url", sa.String(512), nullable=True),
        sa.Column("api_key_configured", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("integration_mode", sa.String(64), nullable=False, server_default="database_registry"),
        sa.Column("is_approved", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("contact_email", sa.String(255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_institutions_domain", "institutions", ["domain"])
    op.create_index("ix_institutions_is_approved", "institutions", ["is_approved"])

    op.create_table(
        "trusted_certificate_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("institution_id", sa.String(36), sa.ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("certificate_number", sa.String(128), nullable=False),
        sa.Column("candidate_name", sa.String(255), nullable=False),
        sa.Column("course_name", sa.String(255), nullable=False),
        sa.Column("department", sa.String(255), nullable=True),
        sa.Column("certificate_type", sa.String(64), nullable=False, server_default="degree"),
        sa.Column("issue_date", sa.String(64), nullable=False),
        sa.Column("completion_date", sa.String(64), nullable=True),
        sa.Column("grade", sa.String(64), nullable=True),
        sa.Column("signatory", sa.String(255), nullable=True),
        sa.Column("verification_url", sa.String(512), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", "certificate_number", name="uq_institution_cert_num"),
    )
    op.create_index("ix_trusted_cert_lookup", "trusted_certificate_records", ["certificate_number", "candidate_name"])

    op.create_table(
        "certificates",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("uploaded_by_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("stored_path", sa.String(512), nullable=False),
        sa.Column("preview_image_path", sa.String(512), nullable=True),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("mime_type", sa.String(100), nullable=False),
        sa.Column("sha256_hash", sa.String(64), nullable=False),
        sa.Column("perceptual_hash", sa.String(64), nullable=True),
        sa.Column("difference_hash", sa.String(64), nullable=True),
        sa.Column("document_type", sa.String(64), nullable=False, server_default="unknown"),
        sa.Column("classification_confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("malware_scan_status", sa.String(64), nullable=False, server_default="clean"),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_certificates_sha256", "certificates", ["sha256_hash"])
    op.create_index("ix_certificates_phash", "certificates", ["perceptual_hash"])

    op.create_table(
        "verification_requests",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("reference_code", sa.String(48), nullable=False, unique=True),
        sa.Column("certificate_id", sa.String(36), sa.ForeignKey("certificates.id", ondelete="CASCADE"), nullable=False),
        sa.Column("requested_by_id", sa.String(36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("current_step", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("step_message", sa.String(255), nullable=False, server_default="Queued"),
        sa.Column("processing_time_ms", sa.Integer(), nullable=True),
        sa.Column("reviewed_by_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_verif_req_status", "verification_requests", ["status"])

    op.create_table(
        "extracted_certificate_fields",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("verification_request_id", sa.String(36), sa.ForeignKey("verification_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("field_name", sa.String(64), nullable=False),
        sa.Column("extracted_value", sa.Text(), nullable=True),
        sa.Column("corrected_value", sa.Text(), nullable=True),
        sa.Column("ocr_confidence", sa.Float(), nullable=False, server_default="0"),
        sa.Column("source_location", sa.JSON(), nullable=True),
        sa.Column("validation_status", sa.String(32), nullable=False, server_default="extracted"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("verification_request_id", "field_name", name="uq_req_field_name"),
    )

    op.create_table(
        "forensic_findings",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("verification_request_id", sa.String(36), sa.ForeignKey("verification_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("check_name", sa.String(128), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("severity", sa.String(32), nullable=False, server_default="info"),
        sa.Column("score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("evidence_json", sa.JSON(), nullable=False),
        sa.Column("artifact_path", sa.String(512), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "duplicate_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("verification_request_id", sa.String(36), sa.ForeignKey("verification_requests.id", ondelete="CASCADE"), nullable=False),
        sa.Column("matched_certificate_id", sa.String(36), sa.ForeignKey("certificates.id", ondelete="CASCADE"), nullable=False),
        sa.Column("match_type", sa.String(32), nullable=False),
        sa.Column("similarity_score", sa.Float(), nullable=False),
        sa.Column("hamming_distance", sa.Integer(), nullable=True),
        sa.Column("details", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "verification_results",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("verification_request_id", sa.String(36), sa.ForeignKey("verification_requests.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("decision", sa.String(32), nullable=False),
        sa.Column("ocr_confidence_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("record_matching_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("visual_anomaly_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("overall_confidence_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("score_explanations", sa.JSON(), nullable=False),
        sa.Column("decision_reasons", sa.JSON(), nullable=False),
        sa.Column("db_match_details", sa.JSON(), nullable=False),
        sa.Column("qr_verification_details", sa.JSON(), nullable=False),
        sa.Column("matched_institution_id", sa.String(36), sa.ForeignKey("institutions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("matched_trusted_record_id", sa.String(36), sa.ForeignKey("trusted_certificate_records.id", ondelete="SET NULL"), nullable=True),
        sa.Column("manual_override", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_verif_results_decision", "verification_results", ["decision"])

    op.create_table(
        "verification_reports",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("verification_request_id", sa.String(36), sa.ForeignKey("verification_requests.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("report_reference_id", sa.String(64), nullable=False, unique=True),
        sa.Column("pdf_path", sa.String(512), nullable=False),
        sa.Column("report_sha256", sa.String(64), nullable=False),
        sa.Column("validation_url", sa.String(512), nullable=False),
        sa.Column("generated_by_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(128), nullable=False),
        sa.Column("resource_type", sa.String(64), nullable=False),
        sa.Column("resource_id", sa.String(64), nullable=True),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])

    op.create_table(
        "system_settings",
        sa.Column("key", sa.String(128), primary_key=True),
        sa.Column("value", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    for table in [
        "system_settings",
        "audit_logs",
        "verification_reports",
        "verification_results",
        "duplicate_records",
        "forensic_findings",
        "extracted_certificate_fields",
        "verification_requests",
        "certificates",
        "trusted_certificate_records",
        "institutions",
        "users",
    ]:
        op.drop_table(table)
