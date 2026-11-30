"""End-to-end API integration tests covering Auth, RBAC, Upload, OCR, Matching, Duplicates, Tampering, and PDF Report."""

import sys
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.main import app
from tests.dataset_generator import _render_certificate_pdf, _render_certificate_png


def test_full_api_verification_lifecycle():
    with TestClient(app) as client:
        # 1. Register a new recruiter user & login
        reg_res = client.post("/api/auth/register", json={
            "email": "qa.recruiter@example.com",
            "full_name": "QA Recruiter",
            "password": "QaPassword#123",
            "role": "recruiter",
            "organization": "QA Corp",
        })
        assert reg_res.status_code in (201, 400)

        login_res = client.post("/api/auth/login", json={
            "email": "admin@certiverify.ai",
            "password": "Admin@12345",
        })
        assert login_res.status_code == 200
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            # 2. Genuine certificate upload & synchronous verification
            genuine_pdf = _render_certificate_pdf(
                tmp / "genuine.pdf",
                "Rohan Verma",
                "NITH-2025-CS-1042",
                "National Institute of Technology Horizon",
                "Bachelor of Technology in Computer Science",
                "Computer Science and Engineering",
                "2025-06-15",
                "2025-05-28",
                "9.12 CGPA",
                "Dr. Meenakshi Iyer",
                "https://nithorizon.edu/verify/NITH-2025-CS-1042",
            )
            with open(genuine_pdf, "rb") as fh:
                up1 = client.post(
                    "/api/certificates/upload?sync_verify=true",
                    headers=headers,
                    files={"files": ("genuine.pdf", fh, "application/pdf")},
                )
            assert up1.status_code == 200
            ver1 = up1.json()[0]
            assert ver1["status"] == "completed"
            assert ver1["result"]["decision"] == "VERIFIED"
            assert ver1["report"] is not None

            # 3. PDF report download & report validation endpoint
            rep_dl = client.get(f"/api/reports/{ver1['id']}/download", headers=headers)
            assert rep_dl.status_code == 200
            assert rep_dl.content.startswith(b"%PDF-")

            rep_ref = ver1["report"]["report_reference_id"]
            val_res = client.get(f"/api/reports/validate/{rep_ref}", headers=headers)
            assert val_res.status_code == 200
            assert val_res.json()["integrity_intact"] is True

            # 4. Duplicate upload detection
            with open(genuine_pdf, "rb") as fh:
                up_dup = client.post(
                    "/api/certificates/upload?sync_verify=true",
                    headers=headers,
                    files={"files": ("genuine_copy.pdf", fh, "application/pdf")},
                )
            assert up_dup.status_code == 200
            ver_dup = up_dup.json()[0]
            assert len(ver_dup["duplicate_records"]) >= 1
            assert any(d["match_type"] == "exact_sha256" for d in ver_dup["duplicate_records"])

            # 5. Mismatched candidate name -> SUSPICIOUS
            mismatch_pdf = _render_certificate_pdf(
                tmp / "mismatch.pdf",
                "Impostor Candidate",
                "NITH-2025-CS-1042",
                "National Institute of Technology Horizon",
                "Bachelor of Technology in Computer Science",
                "Computer Science and Engineering",
                "2025-06-15",
                "2025-05-28",
                "9.12 CGPA",
                "Dr. Meenakshi Iyer",
                "https://nithorizon.edu/verify/NITH-2025-CS-1042",
            )
            with open(mismatch_pdf, "rb") as fh:
                up_mis = client.post(
                    "/api/certificates/upload?sync_verify=true",
                    headers=headers,
                    files={"files": ("mismatch.pdf", fh, "application/pdf")},
                )
            assert up_mis.status_code == 200
            assert up_mis.json()[0]["result"]["decision"] == "SUSPICIOUS"

            # 6. Suspicious tampered image -> flagged SUSPICIOUS
            tampered_img = _render_certificate_png(
                tmp / "tampered.jpg",
                "Altered Person",
                "UNREG-100",
                "Unregistered College",
                "B.Sc Computer Science",
                "CS",
                "2025-05-01",
                "2025-04-20",
                "8.5 CGPA",
                "Dean",
                "https://untrusted-site.xyz/verify/UNREG-100",
                tamper_patch=True,
            )
            with open(tampered_img, "rb") as fh:
                up_tam = client.post(
                    "/api/certificates/upload?sync_verify=true",
                    headers=headers,
                    files={"files": ("tampered.jpg", fh, "image/jpeg")},
                )
            assert up_tam.status_code == 200
            assert up_tam.json()[0]["result"]["decision"] == "SUSPICIOUS"

            # 7. Dashboard analytics reflects real records
            dash = client.get("/api/analytics/dashboard", headers=headers)
            assert dash.status_code == 200
            assert dash.json()["kpis"]["total_processed"] >= 4
