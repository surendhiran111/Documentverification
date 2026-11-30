export type UserRole = 'admin' | 'recruiter' | 'candidate'

export interface User {
  id: string
  email: string
  full_name: string
  role: UserRole
  organization?: string | null
  is_active: boolean
  created_at: string
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  user: User
}

export type DecisionType = 'VERIFIED' | 'SUSPICIOUS' | 'NOT_VERIFIED' | 'MANUAL_REVIEW_REQUIRED'

export interface Certificate {
  id: string
  uploaded_by_id: string
  original_filename: string
  file_size_bytes: number
  mime_type: string
  sha256_hash: string
  perceptual_hash?: string | null
  document_type: string
  classification_confidence: number
  malware_scan_status: string
  metadata_json: Record<string, unknown>
  created_at: string
}

export interface ExtractedField {
  id: string
  field_name: string
  extracted_value?: string | null
  corrected_value?: string | null
  ocr_confidence: number
  source_location?: {
    page?: number
    bbox?: number[]
    raw_line?: string
    source?: string
  } | null
  validation_status: string
}

export interface ForensicFinding {
  id: string
  check_name: string
  category: string
  severity: 'info' | 'low' | 'medium' | 'high'
  score: number
  summary: string
  evidence_json: Record<string, unknown>
  artifact_path?: string | null
}

export interface DuplicateRecord {
  id: string
  matched_certificate_id: string
  match_type: 'exact_sha256' | 'perceptual_similar'
  similarity_score: number
  hamming_distance?: number | null
  details: string
  created_at: string
}

export interface VerificationResult {
  id: string
  decision: DecisionType
  ocr_confidence_score: number
  record_matching_score: number
  visual_anomaly_score: number
  overall_confidence_score: number
  score_explanations: Record<string, unknown>
  decision_reasons: string[]
  db_match_details: Record<string, unknown>
  qr_verification_details: Record<string, unknown>
  matched_institution_id?: string | null
  matched_trusted_record_id?: string | null
  manual_override: boolean
  created_at: string
  updated_at: string
}

export interface VerificationReport {
  id: string
  report_reference_id: string
  report_sha256: string
  validation_url: string
  generated_at: string
}

export interface VerificationDetail {
  id: string
  reference_code: string
  certificate_id: string
  requested_by_id: string
  status: string
  current_step: number
  step_message: string
  processing_time_ms?: number | null
  reviewed_by_id?: string | null
  reviewer_notes?: string | null
  created_at: string
  completed_at?: string | null
  certificate: Certificate
  extracted_fields: ExtractedField[]
  forensic_findings: ForensicFinding[]
  duplicate_records: DuplicateRecord[]
  result?: VerificationResult | null
  report?: VerificationReport | null
}

export interface Institution {
  id: string
  name: string
  code: string
  country: string
  domain: string
  verification_api_url?: string | null
  api_key_configured: boolean
  integration_mode: string
  is_approved: boolean
  contact_email?: string | null
  created_at: string
}

export interface TrustedRecord {
  id: string
  institution_id: string
  certificate_number: string
  candidate_name: string
  course_name: string
  department?: string | null
  certificate_type: string
  issue_date: string
  completion_date?: string | null
  grade?: string | null
  signatory?: string | null
  verification_url?: string | null
  status: string
  created_at: string
}
