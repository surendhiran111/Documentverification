"""Pydantic v2 request and response schemas."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# --- Auth & Users ---
class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="candidate", pattern="^(candidate|recruiter)$")
    organization: Optional[str] = Field(default=None, max_length=200)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserCreateByAdmin(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(pattern="^(admin|recruiter|candidate)$")
    organization: Optional[str] = None


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    role: Optional[str] = Field(default=None, pattern="^(admin|recruiter|candidate)$")
    organization: Optional[str] = None
    is_active: Optional[bool] = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    full_name: str
    role: str
    organization: Optional[str] = None
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Institutions & Trusted Records ---
class InstitutionCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    code: str = Field(min_length=2, max_length=64)
    country: str = "India"
    domain: str = Field(min_length=3, max_length=255)
    verification_api_url: Optional[str] = None
    integration_mode: str = Field(default="database_registry", pattern="^(database_registry|api_integration|manual)$")
    is_approved: bool = True
    contact_email: Optional[EmailStr] = None


class InstitutionUpdate(BaseModel):
    name: Optional[str] = None
    country: Optional[str] = None
    domain: Optional[str] = None
    verification_api_url: Optional[str] = None
    integration_mode: Optional[str] = None
    is_approved: Optional[bool] = None
    contact_email: Optional[EmailStr] = None


class InstitutionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    code: str
    country: str
    domain: str
    verification_api_url: Optional[str] = None
    api_key_configured: bool
    integration_mode: str
    is_approved: bool
    contact_email: Optional[str] = None
    created_at: datetime


class TrustedRecordCreate(BaseModel):
    institution_id: str
    certificate_number: str = Field(min_length=2, max_length=128)
    candidate_name: str = Field(min_length=2, max_length=255)
    course_name: str = Field(min_length=2, max_length=255)
    department: Optional[str] = None
    certificate_type: str = "degree"
    issue_date: str
    completion_date: Optional[str] = None
    grade: Optional[str] = None
    signatory: Optional[str] = None
    verification_url: Optional[str] = None
    status: str = Field(default="active", pattern="^(active|revoked)$")


class TrustedRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    institution_id: str
    certificate_number: str
    candidate_name: str
    course_name: str
    department: Optional[str] = None
    certificate_type: str
    issue_date: str
    completion_date: Optional[str] = None
    grade: Optional[str] = None
    signatory: Optional[str] = None
    verification_url: Optional[str] = None
    status: str
    created_at: datetime


# --- Certificates & Verification ---
class CertificateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    uploaded_by_id: str
    original_filename: str
    file_size_bytes: int
    mime_type: str
    sha256_hash: str
    perceptual_hash: Optional[str] = None
    document_type: str
    classification_confidence: float
    malware_scan_status: str
    metadata_json: Dict[str, Any]
    created_at: datetime


class ExtractedFieldOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    field_name: str
    extracted_value: Optional[str] = None
    corrected_value: Optional[str] = None
    ocr_confidence: float
    source_location: Optional[Dict[str, Any]] = None
    validation_status: str


class ExtractedFieldsUpdate(BaseModel):
    fields: Dict[str, Optional[str]]
    re_verify: bool = True


class ForensicFindingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    check_name: str
    category: str
    severity: str
    score: float
    summary: str
    evidence_json: Dict[str, Any]
    artifact_path: Optional[str] = None


class DuplicateRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    matched_certificate_id: str
    match_type: str
    similarity_score: float
    hamming_distance: Optional[int] = None
    details: str
    created_at: datetime


class VerificationResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    decision: str
    ocr_confidence_score: float
    record_matching_score: float
    visual_anomaly_score: float
    overall_confidence_score: float
    score_explanations: Dict[str, Any]
    decision_reasons: List[str]
    db_match_details: Dict[str, Any]
    qr_verification_details: Dict[str, Any]
    matched_institution_id: Optional[str] = None
    matched_trusted_record_id: Optional[str] = None
    manual_override: bool
    created_at: datetime
    updated_at: datetime


class VerificationReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    report_reference_id: str
    report_sha256: str
    validation_url: str
    generated_at: datetime


class VerificationDetailOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    reference_code: str
    certificate_id: str
    requested_by_id: str
    status: str
    current_step: int
    step_message: str
    processing_time_ms: Optional[int] = None
    reviewed_by_id: Optional[str] = None
    reviewer_notes: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    certificate: CertificateOut
    extracted_fields: List[ExtractedFieldOut] = []
    forensic_findings: List[ForensicFindingOut] = []
    duplicate_records: List[DuplicateRecordOut] = []
    result: Optional[VerificationResultOut] = None
    report: Optional[VerificationReportOut] = None


class ManualReviewDecision(BaseModel):
    decision: str = Field(pattern="^(VERIFIED|SUSPICIOUS|NOT_VERIFIED|MANUAL_REVIEW_REQUIRED)$")
    reviewer_notes: str = Field(min_length=3, max_length=2000)


class SystemSettingsUpdate(BaseModel):
    data_retention_days: int = Field(ge=30, le=3650)
    enable_ssrf_strict_mode: bool = True
    enable_malware_scan: bool = True
    auto_generate_pdf_report: bool = True
    anomaly_alert_threshold: float = Field(ge=0.2, le=0.95)
