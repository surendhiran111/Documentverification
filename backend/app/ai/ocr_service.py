"""OCR extraction service using PyMuPDF (for digital PDFs & rasterization) and EasyOCR."""

import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import pymupdf as fitz
import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)

_EASYOCR_READER = None


def get_easyocr_reader():
    """Lazy singleton for EasyOCR reader to avoid slow startup when unused."""
    global _EASYOCR_READER
    if _EASYOCR_READER is None:
        import easyocr
        _EASYOCR_READER = easyocr.Reader(["en"], gpu=False, verbose=False)
    return _EASYOCR_READER


def render_document_to_image(file_path: Path, preview_out_path: Path) -> Tuple[Path, str, Dict[str, Any], List[Dict[str, Any]]]:
    """Load an image or PDF, save a normalized PNG preview, and extract any embedded PDF text lines.

    Returns (preview_png_path, embedded_text, metadata_dict, pdf_text_lines).
    """
    ext = file_path.suffix.lower()
    metadata: Dict[str, Any] = {}
    pdf_lines: List[Dict[str, Any]] = []
    embedded_text = ""

    if ext == ".pdf":
        doc = fitz.open(str(file_path))
        metadata = {
            "page_count": doc.page_count,
            "producer": doc.metadata.get("producer") or "",
            "creator": doc.metadata.get("creator") or "",
            "author": doc.metadata.get("author") or "",
            "creation_date": doc.metadata.get("creationDate") or "",
            "mod_date": doc.metadata.get("modDate") or "",
            "title": doc.metadata.get("title") or "",
            "source_format": "PDF",
        }
        page = doc[0]
        pix = page.get_pixmap(dpi=200, alpha=False)
        pix.save(str(preview_out_path))

        # Extract text blocks with bounding boxes from page 1
        raw_dict = page.get_text("dict")
        scale = 200.0 / 72.0
        for block in raw_dict.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                spans = line.get("spans", [])
                line_text = "".join(s.get("text", "") for s in spans).strip()
                if not line_text:
                    continue
                bbox = line.get("bbox", [0, 0, 0, 0])
                scaled_bbox = [round(v * scale, 1) for v in bbox]
                fonts = list({s.get("font", "") for s in spans if s.get("font")})
                sizes = [round(s.get("size", 0), 1) for s in spans if s.get("size")]
                pdf_lines.append({
                    "text": line_text,
                    "confidence": 0.99,
                    "bbox": scaled_bbox,
                    "page": 1,
                    "source": "pdf_text_layer",
                    "fonts": fonts,
                    "font_sizes": sizes,
                })
        embedded_text = "\n".join(item["text"] for item in pdf_lines)
        doc.close()
    else:
        with Image.open(file_path) as img:
            info = dict(img.info or {})
            exif_data = {}
            try:
                raw_exif = img.getexif()
                if raw_exif:
                    for tag_id, val in raw_exif.items():
                        exif_data[str(tag_id)] = str(val)[:150]
            except Exception:
                pass
            metadata = {
                "width": img.width,
                "height": img.height,
                "mode": img.mode,
                "format": img.format,
                "software": str(info.get("Software") or info.get("software") or exif_data.get("305") or ""),
                "exif": exif_data,
                "source_format": img.format or ext.lstrip(".").upper(),
            }
            rgb_img = img.convert("RGB")
            rgb_img.save(str(preview_out_path), format="PNG")

    return preview_out_path, embedded_text, metadata, pdf_lines


def run_ocr_on_image(image_path: Path, pdf_lines: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """Run OCR on a rendered certificate image; combines PDF text layer when rich, otherwise EasyOCR."""
    if pdf_lines and len(pdf_lines) >= 4:
        return pdf_lines

    img_bgr = cv2.imread(str(image_path))
    if img_bgr is None:
        return pdf_lines or []

    # Upscale small images for cleaner OCR accuracy
    h, w = img_bgr.shape[:2]
    scale = 1.0
    if w < 1200:
        scale = 1200.0 / max(w, 1)
        img_bgr = cv2.resize(img_bgr, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_CUBIC)

    reader = get_easyocr_reader()
    results = reader.readtext(img_bgr, detail=1, paragraph=False)

    ocr_lines: List[Dict[str, Any]] = []
    for bbox_pts, text, conf in results:
        clean_text = (text or "").strip()
        if not clean_text:
            continue
        xs = [pt[0] / scale for pt in bbox_pts]
        ys = [pt[1] / scale for pt in bbox_pts]
        ocr_lines.append({
            "text": clean_text,
            "confidence": round(float(conf), 4),
            "bbox": [round(min(xs), 1), round(min(ys), 1), round(max(xs), 1), round(max(ys), 1)],
            "page": 1,
            "source": "easyocr",
        })

    # Group lines that lie on roughly the same horizontal baseline for better context
    ocr_lines.sort(key=lambda item: (round(item["bbox"][1] / 18), item["bbox"][0]))
    merged_lines: List[Dict[str, Any]] = []
    for item in ocr_lines:
        if (
            merged_lines
            and abs(item["bbox"][1] - merged_lines[-1]["bbox"][1]) < 16
            and item["bbox"][0] >= merged_lines[-1]["bbox"][2] - 12
        ):
            prev = merged_lines[-1]
            prev["text"] = f"{prev['text']} {item['text']}".strip()
            prev["confidence"] = round(min(prev["confidence"], item["confidence"]), 4)
            prev["bbox"] = [
                min(prev["bbox"][0], item["bbox"][0]),
                min(prev["bbox"][1], item["bbox"][1]),
                max(prev["bbox"][2], item["bbox"][2]),
                max(prev["bbox"][3], item["bbox"][3]),
            ]
        else:
            merged_lines.append(item)
    return merged_lines


def _match_labeled_field(lines: List[Dict[str, Any]], label_patterns: List[str]) -> Optional[Dict[str, Any]]:
    """Find a value matching 'Label: Value' on the same line or the immediately following line."""
    for idx, line in enumerate(lines):
        txt = line["text"].strip()
        for pat in label_patterns:
            m = re.search(pat, txt, flags=re.IGNORECASE)
            if m:
                val = m.group(1).strip(" :-\t|")
                if val:
                    return {
                        "value": val,
                        "confidence": line["confidence"],
                        "location": {"page": line["page"], "bbox": line["bbox"], "raw_line": txt, "source": line.get("source")},
                    }
                # Try next line if label was standalone
                if idx + 1 < len(lines):
                    nxt = lines[idx + 1]
                    return {
                        "value": nxt["text"].strip(),
                        "confidence": round(min(line["confidence"], nxt["confidence"]), 4),
                        "location": {"page": nxt["page"], "bbox": nxt["bbox"], "raw_line": nxt["text"], "source": nxt.get("source")},
                    }
    return None


def parse_certificate_fields(
    lines: List[Dict[str, Any]],
    qr_payloads: Optional[List[Dict[str, Any]]] = None,
) -> Tuple[Dict[str, Dict[str, Any]], str]:
    """Extract structured certificate fields with OCR confidence and document coordinates."""
    full_text = "\n".join(l["text"] for l in lines)
    qr_payloads = qr_payloads or []

    def empty_field() -> Dict[str, Any]:
        return {"value": None, "confidence": 0.0, "location": None, "validation_status": "missing"}

    fields: Dict[str, Dict[str, Any]] = {
        "candidate_name": empty_field(),
        "certificate_id": empty_field(),
        "institution_name": empty_field(),
        "course_name": empty_field(),
        "department": empty_field(),
        "issue_date": empty_field(),
        "completion_date": empty_field(),
        "grade": empty_field(),
        "signatory": empty_field(),
        "qr_data": empty_field(),
        "verification_url": empty_field(),
    }

    # 1. Certificate ID / Registration Number
    cert_match = _match_labeled_field(lines, [
        r"(?:certificate\s*(?:id|no\.?|number)|reg(?:istration)?\.?\s*(?:no\.?|number|id)|credential\s*id|roll\s*no\.?)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\/]{3,32})",
    ])
    if not cert_match:
        for line in lines:
            m = re.search(r"\b([A-Z]{2,6}[-/]\d{4}[-/][A-Z0-9-]{3,16}|CERT[-/][A-Z0-9-]{4,20})\b", line["text"])
            if m:
                cert_match = {
                    "value": m.group(1),
                    "confidence": line["confidence"],
                    "location": {"page": line["page"], "bbox": line["bbox"], "raw_line": line["text"], "source": line.get("source")},
                }
                break
    if cert_match:
        fields["certificate_id"] = {**cert_match, "validation_status": "extracted"}

    # 2. Candidate Full Name
    name_match = _match_labeled_field(lines, [
        r"(?:candidate\s*name|student\s*name|name\s*of\s*(?:candidate|student)|awarded\s*to|presented\s*to|this\s*is\s*to\s*certify\s*that)\s*[:\-]?\s*([A-Za-z][A-Za-z .'-]{2,60})",
    ])
    if not name_match:
        for idx, line in enumerate(lines):
            if re.search(r"(?:certify\s+that|awarded\s+to|presented\s+to)", line["text"], re.I) and idx + 1 < len(lines):
                cand_line = lines[idx + 1]
                if 2 <= len(cand_line["text"].split()) <= 5 and not any(ch.isdigit() for ch in cand_line["text"]):
                    name_match = {
                        "value": cand_line["text"].strip(),
                        "confidence": cand_line["confidence"],
                        "location": {"page": cand_line["page"], "bbox": cand_line["bbox"], "raw_line": cand_line["text"], "source": cand_line.get("source")},
                    }
                    break
    if name_match:
        cleaned_name = re.sub(r"\s+(has|successfully|completed|bearing).*$", "", name_match["value"], flags=re.I).strip()
        name_match["value"] = cleaned_name
        fields["candidate_name"] = {**name_match, "validation_status": "extracted"}

    # 3. Institution Name
    inst_match = _match_labeled_field(lines, [
        r"(?:institution|university|college|issued\s*by|academy|school)\s*[:\-]\s*(.+)$",
    ])
    if not inst_match:
        for line in lines[:8]:
            if re.search(r"(?:university|institute\s+of\s+technology|college|academy|board\s+of|school\s+of|foundation|institute)", line["text"], re.I):
                inst_match = {
                    "value": line["text"].strip(),
                    "confidence": line["confidence"],
                    "location": {"page": line["page"], "bbox": line["bbox"], "raw_line": line["text"], "source": line.get("source")},
                }
                break
    if inst_match:
        fields["institution_name"] = {**inst_match, "validation_status": "extracted"}

    # 4. Course / Degree Name
    course_match = _match_labeled_field(lines, [
        r"(?:course|degree|program(?:me)?|certification|qualification)\s*[:\-]\s*(.+)$",
    ])
    if not course_match:
        for line in lines:
            if re.search(r"(?:bachelor\s+of|master\s+of|b\.tech|m\.tech|b\.sc|m\.sc|mba|ph\.d|diploma\s+in|certified\s+|internship\s+in|data\s+science|computer\s+science)", line["text"], re.I):
                course_match = {
                    "value": line["text"].strip(),
                    "confidence": line["confidence"],
                    "location": {"page": line["page"], "bbox": line["bbox"], "raw_line": line["text"], "source": line.get("source")},
                }
                break
    if course_match:
        fields["course_name"] = {**course_match, "validation_status": "extracted"}

    # 5. Department
    dept_match = _match_labeled_field(lines, [
        r"(?:department|dept\.?|faculty\s+of|school\s+of|branch|discipline)\s*[:\-]\s*(.+)$",
    ])
    if dept_match:
        fields["department"] = {**dept_match, "validation_status": "extracted"}

    # 6. Issue Date
    issue_match = _match_labeled_field(lines, [
        r"(?:issue\s*date|date\s*of\s*issue|issued\s*on|dated)\s*[:\-]?\s*([0-9]{4}[-/][0-9]{2}[-/][0-9]{2}|[0-9]{1,2}\s+[A-Za-z]{3,9}\s+[0-9]{4}|[0-9]{2}[-/][0-9]{2}[-/][0-9]{4})",
    ])
    if issue_match:
        fields["issue_date"] = {**issue_match, "validation_status": "extracted"}

    # 7. Completion Date
    comp_match = _match_labeled_field(lines, [
        r"(?:completion\s*date|completed\s*on|date\s*of\s*completion|graduated\s*on)\s*[:\-]?\s*([0-9]{4}[-/][0-9]{2}[-/][0-9]{2}|[0-9]{1,2}\s+[A-Za-z]{3,9}\s+[0-9]{4}|[0-9]{2}[-/][0-9]{2}[-/][0-9]{4})",
    ])
    if comp_match:
        fields["completion_date"] = {**comp_match, "validation_status": "extracted"}

    # 8. Grade / CGPA / Percentage
    grade_match = _match_labeled_field(lines, [
        r"(?:grade|cgpa|gpa|percentage|score|division|class)\s*[:\-]?\s*([A-Za-z0-9.+%\s/]{1,24})",
    ])
    if grade_match:
        fields["grade"] = {**grade_match, "validation_status": "extracted"}

    # 9. Authorized Signatory
    sig_match = _match_labeled_field(lines, [
        r"(?:authorized\s*signatory|signatory|registrar|controller\s*of\s*examinations|dean|director|principal)\s*[:\-]?\s*([A-Za-z .'-]{3,60})",
    ])
    if sig_match:
        fields["signatory"] = {**sig_match, "validation_status": "extracted"}

    # 10 & 11. QR data and Verification URL
    if qr_payloads:
        primary_qr = qr_payloads[0]
        fields["qr_data"] = {
            "value": primary_qr.get("raw_data"),
            "confidence": 0.99,
            "location": {"page": 1, "bbox": primary_qr.get("bbox"), "raw_line": primary_qr.get("raw_data"), "source": primary_qr.get("decoder")},
            "validation_status": "extracted",
        }
        if primary_qr.get("extracted_url"):
            fields["verification_url"] = {
                "value": primary_qr["extracted_url"],
                "confidence": 0.99,
                "location": {"page": 1, "bbox": primary_qr.get("bbox"), "raw_line": primary_qr["extracted_url"], "source": primary_qr.get("decoder")},
                "validation_status": "extracted",
            }

    if not fields["verification_url"]["value"]:
        for line in lines:
            m = re.search(r"(https?://[^\s<>\"']+)", line["text"])
            if m:
                fields["verification_url"] = {
                    "value": m.group(1).rstrip(".,;)"),
                    "confidence": line["confidence"],
                    "location": {"page": line["page"], "bbox": line["bbox"], "raw_line": line["text"], "source": line.get("source")},
                    "validation_status": "extracted",
                }
                break

    return fields, full_text
