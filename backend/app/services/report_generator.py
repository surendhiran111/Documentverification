"""Professional PDF verification report generator using ReportLab and QRCode."""

import hashlib
import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import qrcode
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import get_settings
from app.models.models import (
    Certificate,
    DuplicateRecord,
    ExtractedCertificateField,
    ForensicFinding,
    User,
    VerificationRequest,
    VerificationResult,
)

settings = get_settings()

DECISION_COLORS = {
    "VERIFIED": colors.HexColor("#0F766E"),
    "SUSPICIOUS": colors.HexColor("#B91C1C"),
    "NOT_VERIFIED": colors.HexColor("#B45309"),
    "MANUAL_REVIEW_REQUIRED": colors.HexColor("#1D4ED8"),
}


def generate_verification_pdf_report(
    req: VerificationRequest,
    cert: Certificate,
    result: VerificationResult,
    fields: List[ExtractedCertificateField],
    forensics: List[ForensicFinding],
    duplicates: List[DuplicateRecord],
    reviewer: Optional[User],
    output_path: Path,
    report_ref_id: str,
) -> Dict[str, str]:
    """Generate a comprehensive, tamper-hashed PDF verification report."""
    validation_url = f"{settings.FRONTEND_BASE_URL.rstrip('/')}/reports/validate/{report_ref_id}"

    # Create QR image linking to report-validation page
    qr = qrcode.QRCode(version=1, box_size=5, border=2)
    qr.add_data(validation_url)
    qr.make(fit=True)
    qr_pil = qr.make_image(fill_color="#0F172A", back_color="white").convert("RGB")
    qr_buf = io.BytesIO()
    qr_pil.save(qr_buf, format="PNG")
    qr_buf.seek(0)

    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0F172A")
    slate = colors.HexColor("#475569")
    border = colors.HexColor("#CBD5E1")
    bg_light = colors.HexColor("#F8FAFC")

    title_style = ParagraphStyle("CVTitle", parent=styles["Heading1"], fontSize=18, textColor=navy, spaceAfter=4)
    sub_style = ParagraphStyle("CVSub", parent=styles["Normal"], fontSize=9.5, textColor=slate, spaceAfter=10)
    section_style = ParagraphStyle("CVSec", parent=styles["Heading2"], fontSize=11.5, textColor=navy, spaceBefore=10, spaceAfter=6)
    body_style = ParagraphStyle("CVBody", parent=styles["Normal"], fontSize=9, leading=13, textColor=colors.HexColor("#1E293B"))
    small_style = ParagraphStyle("CVSmall", parent=styles["Normal"], fontSize=8, leading=11, textColor=slate)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )

    story: List[Any] = []

    # Header with QR code
    header_left = [
        Paragraph("<b>CertiVerify AI</b> — Certificate Verification Report", title_style),
        Paragraph(
            f"Report Ref: <b>{report_ref_id}</b> &nbsp;|&nbsp; Request Ref: <b>{req.reference_code}</b><br/>"
            f"Generated (UTC): {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
            sub_style,
        ),
    ]
    qr_flowable = Image(qr_buf, width=24 * mm, height=24 * mm)
    header_tbl = Table([[header_left, qr_flowable]], colWidths=[148 * mm, 28 * mm])
    header_tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ("LINEBELOW", (0, 0), (-1, -1), 1, border),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(header_tbl)
    story.append(Spacer(1, 8))

    # Decision Banner
    dec_color = DECISION_COLORS.get(result.decision, navy)
    dec_tbl = Table(
        [[
            Paragraph(f"<font color='white'><b>FINAL VERIFICATION DECISION: {result.decision.replace('_', ' ')}</b></font>", body_style),
            Paragraph(f"<font color='white'>Overall Evidence Index: {result.overall_confidence_score * 100:.1f}%</font>", body_style),
        ]],
        colWidths=[122 * mm, 54 * mm],
    )
    dec_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), dec_color),
        ("PADDING", (0, 0), (-1, -1), 8),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
    ]))
    story.append(dec_tbl)
    story.append(Spacer(1, 8))

    # Score Breakdown (Explicit Separation)
    story.append(Paragraph("1. Verification Evidence Scores (Transparent Breakdown)", section_style))
    score_rows = [
        ["Score Dimension", "Value", "Interpretation & Basis"],
        ["OCR Extraction Confidence", f"{result.ocr_confidence_score * 100:.1f}%", "Text recognition legibility only (NOT authenticity)."],
        ["Trusted Record Match Score", f"{result.record_matching_score * 100:.1f}%", "Authoritative database/institution record match."],
        ["Visual Anomaly Indicator", f"{result.visual_anomaly_score * 100:.1f}%", "Preliminary forensic indicator (NOT proof of forgery)."],
        ["Overall Evidence Index", f"{result.overall_confidence_score * 100:.1f}%", "Non-probabilistic corroboration summary."],
    ]
    score_tbl = Table(score_rows, colWidths=[50 * mm, 24 * mm, 102 * mm])
    score_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.5, border),
        ("BACKGROUND", (0, 1), (-1, -1), bg_light),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(score_tbl)

    # Decision Reasons
    story.append(Paragraph("2. Detailed Decision Evidence & Reasoning", section_style))
    for reason in (result.decision_reasons or []):
        story.append(Paragraph(f"• {reason}", body_style))

    # Certificate Summary + Preview Image
    field_map = {f.field_name: (f.corrected_value or f.extracted_value or "—") for f in fields}
    story.append(Paragraph("3. Certificate Summary & Preview", section_style))
    summary_rows = [
        ["Candidate Name", field_map.get("candidate_name", "—")],
        ["Certificate ID", field_map.get("certificate_id", "—")],
        ["Institution", field_map.get("institution_name", "—")],
        ["Course / Degree", field_map.get("course_name", "—")],
        ["Department", field_map.get("department", "—")],
        ["Issue / Completion Date", f"{field_map.get('issue_date', '—')} / {field_map.get('completion_date', '—')}"],
        ["Grade / CGPA", field_map.get("grade", "—")],
        ["Document Type", f"{cert.document_type.upper()} ({cert.classification_confidence * 100:.0f}% classifier conf.)"],
        ["File SHA-256", cert.sha256_hash[:32] + "..."],
    ]
    sum_tbl = Table(summary_rows, colWidths=[42 * mm, 76 * mm])
    sum_tbl.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, border),
        ("BACKGROUND", (0, 0), (0, -1), bg_light),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))

    preview_cell: Any = Paragraph("Preview unavailable", small_style)
    if cert.preview_image_path and Path(cert.preview_image_path).exists():
        try:
            with PILImage.open(cert.preview_image_path) as pim:
                pw, ph = pim.size
            max_w, max_h = 54 * mm, 48 * mm
            ratio = min(max_w / max(pw, 1), max_h / max(ph, 1))
            preview_cell = Image(str(cert.preview_image_path), width=pw * ratio, height=ph * ratio)
        except Exception:
            pass

    split_tbl = Table([[sum_tbl, preview_cell]], colWidths=[120 * mm, 56 * mm])
    split_tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (1, 0), (1, 0), "CENTER"),
    ]))
    story.append(split_tbl)

    # OCR Extraction Results
    story.append(Paragraph("4. OCR Extracted Fields (Distinguished from Verified Facts)", section_style))
    ocr_rows = [["Field", "Value (Extracted / Corrected)", "OCR Conf.", "Status"]]
    for f in fields:
        val = (f.corrected_value or f.extracted_value or "—")[:65]
        ocr_rows.append([
            f.field_name.replace("_", " ").title(),
            val,
            f"{f.ocr_confidence * 100:.0f}%",
            f.validation_status.upper(),
        ])
    ocr_tbl = Table(ocr_rows, colWidths=[40 * mm, 88 * mm, 20 * mm, 28 * mm])
    ocr_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, border),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(ocr_tbl)

    # Database & QR Verification Results
    story.append(Paragraph("5. Authoritative Database & QR Verification Findings", section_style))
    db_details = result.db_match_details or {}
    qr_details = result.qr_verification_details or {}
    story.append(Paragraph(
        f"<b>Verified Authoritative Fact — Database Registry Match:</b> "
        f"{'Matched record in ' + str(db_details.get('matched_institution_name')) if db_details.get('record_found') else 'No matching authoritative record found in approved registries.'} "
        f"(Record status: {db_details.get('record_status') or 'N/A'})",
        body_style,
    ))
    story.append(Paragraph(
        f"<b>QR Code & URL Security Check:</b> Detected={qr_details.get('qr_detected', False)} | "
        f"Status={qr_details.get('status', 'N/A')} | "
        f"Approved Domain={qr_details.get('belongs_to_approved_institution', False)} | "
        f"External API={qr_details.get('external_api_status', 'N/A')}",
        body_style,
    ))

    # Image Forensics & Duplicate Findings
    story.append(Paragraph("6. Automated Image Forensic Indicators & Duplicate Detection", section_style))
    story.append(Paragraph(
        "<i>Notice: Automated image forensics (ELA, noise, copy-move, ML anomaly) are advisory indicators only, never conclusive proof of tampering.</i>",
        small_style,
    ))
    for ff in forensics:
        story.append(Paragraph(
            f"• <b>{ff.check_name}</b> [{ff.severity.upper()}, score={ff.score:.2f}]: {ff.summary}",
            small_style,
        ))
    if duplicates:
        for d in duplicates:
            story.append(Paragraph(f"• <b>Duplicate Match ({d.match_type})</b>: {d.details}", small_style))
    else:
        story.append(Paragraph("• <b>Duplicate Detection:</b> No exact SHA-256 or perceptual duplicates found.", small_style))

    # Reviewer & Integrity Footer
    story.append(Paragraph("7. Reviewer & Report Integrity", section_style))
    rev_text = f"{reviewer.full_name} ({reviewer.email}, role={reviewer.role})" if reviewer else "Automated Verification Engine (No manual override)"
    story.append(Paragraph(f"<b>Reviewer:</b> {rev_text}", body_style))
    if req.reviewer_notes:
        story.append(Paragraph(f"<b>Reviewer Notes:</b> {req.reviewer_notes}", body_style))
    story.append(Paragraph(f"<b>Report Validation URL:</b> {validation_url}", small_style))

    doc.build(story)

    # Compute SHA-256 of generated PDF report for tamper evidence
    pdf_bytes = output_path.read_bytes()
    report_sha256 = hashlib.sha256(pdf_bytes).hexdigest()

    return {
        "report_reference_id": report_ref_id,
        "report_sha256": report_sha256,
        "validation_url": validation_url,
    }
