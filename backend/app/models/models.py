"""SQLAlchemy ORM models for CertiVerify AI."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.core.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=new_uuid)
    email = Column(String(255), unique=True, nullable=False, index=True)
    full_name = Column(String(255), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False, default="candidate", index=True)  # admin | recruiter | candidate
    organization = Column(String(255), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    certificates = relationship("Certificate", back_populates="uploaded_by_user", cascade="all, delete-orphan")
    verification_requests = relationship(
        "VerificationRequest",
        foreign_keys="VerificationRequest.requested_by_id",
        back_populates="requested_by",
    )
    audit_logs = relationship("AuditLog", back_populates="user")


class Institution(Base):
    __tablename__ = "institutions"

    id = Column(String(36), primary_key=True, default=new_uuid)
    name = Column(String(255), unique=True, nullable=False, index=True)
    code = Column(String(64), unique=True, nullable=False, index=True)
    country = Column(String(120), nullable=False, default="India")
    domain = Column(String(255), nullable=False, index=True)
    verification_api_url = Column(String(512), nullable=True)
    api_key_configured = Column(Boolean, nullable=False, default=False)
    integration_mode = Column(String(64), nullable=False, default="database_registry")  # database_registry | api_integration | manual
    is_approved = Column(Boolean, nullable=False, default=True, index=True)
    contact_email = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    trusted_records = relationship("TrustedCertificateRecord", back_populates="institution", cascade="all, delete-orphan")


class TrustedCertificateRecord(Base):
    __tablename__ = "trusted_certificate_records"
    __table_args__ = (
        UniqueConstraint("institution_id", "certificate_number", name="uq_institution_cert_num"),
        Index("ix_trusted_cert_lookup", "certificate_number", "candidate_name"),
    )

    id = Column(String(36), primary_key=True, default=new_uuid)
    institution_id = Column(String(36), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True)
    certificate_number = Column(String(128), nullable=False, index=True)
    candidate_name = Column(String(255), nullable=False, index=True)
    course_name = Column(String(255), nullable=False)
    department = Column(String(255), nullable=True)
    certificate_type = Column(String(64), nullable=False, default="degree")
    issue_date = Column(String(64), nullable=False)
    completion_date = Column(String(64), nullable=True)
    grade = Column(String(64), nullable=True)
    signatory = Column(String(255), nullable=True)
    verification_url = Column(String(512), nullable=True)
    status = Column(String(32), nullable=False, default="active")  # active | revoked
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    institution = relationship("Institution", back_populates="trusted_records")


class Certificate(Base):
    __tablename__ = "certificates"

    id = Column(String(36), primary_key=True, default=new_uuid)
    uploaded_by_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = Column(String(255), nullable=False)
    stored_path = Column(String(512), nullable=False)
    preview_image_path = Column(String(512), nullable=True)
    file_size_bytes = Column(Integer, nullable=False)
    mime_type = Column(String(100), nullable=False)
    sha256_hash = Column(String(64), nullable=False, index=True)
    perceptual_hash = Column(String(64), nullable=True, index=True)
    difference_hash = Column(String(64), nullable=True, index=True)
    document_type = Column(String(64), nullable=False, default="unknown")
    classification_confidence = Column(Float, nullable=False, default=0.0)
    malware_scan_status = Column(String(64), nullable=False, default="clean")
    metadata_json = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    uploaded_by_user = relationship("User", back_populates="certificates")
    verification_requests = relationship("VerificationRequest", back_populates="certificate", cascade="all, delete-orphan")


class VerificationRequest(Base):
    __tablename__ = "verification_requests"

    id = Column(String(36), primary_key=True, default=new_uuid)
    reference_code = Column(String(48), unique=True, nullable=False, index=True)
    certificate_id = Column(String(36), ForeignKey("certificates.id", ondelete="CASCADE"), nullable=False, index=True)
    requested_by_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(32), nullable=False, default="queued", index=True)  # queued | processing | completed | failed
    current_step = Column(Integer, nullable=False, default=0)
    step_message = Column(String(255), nullable=False, default="Queued for verification")
    processing_time_ms = Column(Integer, nullable=True)
    reviewed_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewer_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    certificate = relationship("Certificate", back_populates="verification_requests")
    requested_by = relationship("User", foreign_keys=[requested_by_id], back_populates="verification_requests")
    reviewed_by = relationship("User", foreign_keys=[reviewed_by_id])
    result = relationship("VerificationResult", back_populates="verification_request", uselist=False, cascade="all, delete-orphan")
    extracted_fields = relationship("ExtractedCertificateField", back_populates="verification_request", cascade="all, delete-orphan")
    forensic_findings = relationship("ForensicFinding", back_populates="verification_request", cascade="all, delete-orphan")
    duplicate_records = relationship("DuplicateRecord", foreign_keys="DuplicateRecord.verification_request_id", back_populates="verification_request", cascade="all, delete-orphan")
    report = relationship("VerificationReport", back_populates="verification_request", uselist=False, cascade="all, delete-orphan")


class ExtractedCertificateField(Base):
    __tablename__ = "extracted_certificate_fields"
    __table_args__ = (
        UniqueConstraint("verification_request_id", "field_name", name="uq_req_field_name"),
    )

    id = Column(String(36), primary_key=True, default=new_uuid)
    verification_request_id = Column(String(36), ForeignKey("verification_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    field_name = Column(String(64), nullable=False)
    extracted_value = Column(Text, nullable=True)
    corrected_value = Column(Text, nullable=True)
    ocr_confidence = Column(Float, nullable=False, default=0.0)
    source_location = Column(JSON, nullable=True)  # {"page": 1, "bbox": [x1, y1, x2, y2], "raw_line": "..."}
    validation_status = Column(String(32), nullable=False, default="extracted")  # extracted | corrected | matched | mismatched | missing
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    verification_request = relationship("VerificationRequest", back_populates="extracted_fields")


class ForensicFinding(Base):
    __tablename__ = "forensic_findings"

    id = Column(String(36), primary_key=True, default=new_uuid)
    verification_request_id = Column(String(36), ForeignKey("verification_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    check_name = Column(String(128), nullable=False)
    category = Column(String(64), nullable=False)  # ela | compression | text_region | font_alignment | boundary | copy_move | metadata | qr_security
    severity = Column(String(32), nullable=False, default="info")  # info | low | medium | high
    score = Column(Float, nullable=False, default=0.0)  # 0.0 to 1.0 anomaly indicator
    summary = Column(Text, nullable=False)
    evidence_json = Column(JSON, nullable=False, default=dict)
    artifact_path = Column(String(512), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    verification_request = relationship("VerificationRequest", back_populates="forensic_findings")


class DuplicateRecord(Base):
    __tablename__ = "duplicate_records"

    id = Column(String(36), primary_key=True, default=new_uuid)
    verification_request_id = Column(String(36), ForeignKey("verification_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    matched_certificate_id = Column(String(36), ForeignKey("certificates.id", ondelete="CASCADE"), nullable=False, index=True)
    match_type = Column(String(32), nullable=False)  # exact_sha256 | perceptual_similar
    similarity_score = Column(Float, nullable=False)
    hamming_distance = Column(Integer, nullable=True)
    details = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    verification_request = relationship("VerificationRequest", foreign_keys=[verification_request_id], back_populates="duplicate_records")
    matched_certificate = relationship("Certificate")


class VerificationResult(Base):
    __tablename__ = "verification_results"

    id = Column(String(36), primary_key=True, default=new_uuid)
    verification_request_id = Column(String(36), ForeignKey("verification_requests.id", ondelete="CASCADE"), unique=True, nullable=False)
    decision = Column(String(32), nullable=False, index=True)  # VERIFIED | SUSPICIOUS | NOT_VERIFIED | MANUAL_REVIEW_REQUIRED
    ocr_confidence_score = Column(Float, nullable=False, default=0.0)
    record_matching_score = Column(Float, nullable=False, default=0.0)
    visual_anomaly_score = Column(Float, nullable=False, default=0.0)
    overall_confidence_score = Column(Float, nullable=False, default=0.0)
    score_explanations = Column(JSON, nullable=False, default=dict)
    decision_reasons = Column(JSON, nullable=False, default=list)
    db_match_details = Column(JSON, nullable=False, default=dict)
    qr_verification_details = Column(JSON, nullable=False, default=dict)
    matched_institution_id = Column(String(36), ForeignKey("institutions.id", ondelete="SET NULL"), nullable=True)
    matched_trusted_record_id = Column(String(36), ForeignKey("trusted_certificate_records.id", ondelete="SET NULL"), nullable=True)
    manual_override = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)

    verification_request = relationship("VerificationRequest", back_populates="result")
    matched_institution = relationship("Institution")
    matched_trusted_record = relationship("TrustedCertificateRecord")


class VerificationReport(Base):
    __tablename__ = "verification_reports"

    id = Column(String(36), primary_key=True, default=new_uuid)
    verification_request_id = Column(String(36), ForeignKey("verification_requests.id", ondelete="CASCADE"), unique=True, nullable=False)
    report_reference_id = Column(String(64), unique=True, nullable=False, index=True)
    pdf_path = Column(String(512), nullable=False)
    report_sha256 = Column(String(64), nullable=False)
    validation_url = Column(String(512), nullable=False)
    generated_by_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    generated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    verification_request = relationship("VerificationRequest", back_populates="report")
    generated_by = relationship("User")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=new_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(String(128), nullable=False, index=True)
    resource_type = Column(String(64), nullable=False)
    resource_id = Column(String(64), nullable=True)
    ip_address = Column(String(64), nullable=True)
    details = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, index=True)

    user = relationship("User", back_populates="audit_logs")


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key = Column(String(128), primary_key=True)
    value = Column(JSON, nullable=False, default=dict)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
