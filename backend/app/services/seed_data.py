"""Initial seed data for users, approved institutions, trusted certificate records, and settings."""

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.models import Institution, SystemSetting, TrustedCertificateRecord, User


def seed_database(db: Session) -> None:
    """Idempotently populate starter users, institutions, trusted records, and system settings."""
    # 1. Default System Settings
    if not db.query(SystemSetting).filter(SystemSetting.key == "security_policy").first():
        db.add(SystemSetting(
            key="security_policy",
            value={
                "data_retention_days": 365,
                "enable_ssrf_strict_mode": True,
                "enable_malware_scan": True,
                "auto_generate_pdf_report": True,
                "anomaly_alert_threshold": 0.58,
            },
        ))
        db.commit()

    # 2. Seed Users (Admin, Recruiter, Candidate)
    demo_users = [
        ("admin@certiverify.ai", "Dr. Aravind Nair", "Admin@12345", "admin", "CertiVerify Trust Authority"),
        ("recruiter@acme-hr.com", "Priya Sharma", "Recruiter@123", "recruiter", "Acme Global Talent HR"),
        ("candidate@student.edu", "Rohan Verma", "Candidate@123", "candidate", "National Institute of Technology"),
    ]
    for email, full_name, pwd, role, org in demo_users:
        if not db.query(User).filter(User.email == email).first():
            db.add(User(
                email=email,
                full_name=full_name,
                hashed_password=hash_password(pwd),
                role=role,
                organization=org,
                is_active=True,
            ))
    db.commit()

    # 3. Approved Issuing Institutions
    inst_defs = [
        {
            "name": "National Institute of Technology Horizon",
            "code": "NITH",
            "country": "India",
            "domain": "nithorizon.edu",
            "verification_api_url": "https://verify.nithorizon.edu/api/v1/certificates",
            "api_key_configured": False,
            "integration_mode": "database_registry",
            "is_approved": True,
            "contact_email": "registrar@nithorizon.edu",
        },
        {
            "name": "Apex Institute of Engineering & Science",
            "code": "AIES",
            "country": "India",
            "domain": "apexies.ac.in",
            "verification_api_url": "https://registry.apexies.ac.in/verify",
            "api_key_configured": True,
            "integration_mode": "database_registry",
            "is_approved": True,
            "contact_email": "academics@apexies.ac.in",
        },
        {
            "name": "CloudScale Academy",
            "code": "CSA",
            "country": "United States",
            "domain": "cloudscale.org",
            "verification_api_url": None,
            "api_key_configured": False,
            "integration_mode": "database_registry",
            "is_approved": True,
            "contact_email": "credentials@cloudscale.org",
        },
        {
            "name": "Global Tech Internships Council",
            "code": "GTIC",
            "country": "Singapore",
            "domain": "gtic-verify.org",
            "verification_api_url": None,
            "api_key_configured": False,
            "integration_mode": "database_registry",
            "is_approved": True,
            "contact_email": "verify@gtic-verify.org",
        },
    ]

    inst_by_code = {}
    for idef in inst_defs:
        existing = db.query(Institution).filter(Institution.code == idef["code"]).first()
        if not existing:
            existing = Institution(**idef)
            db.add(existing)
            db.commit()
            db.refresh(existing)
        inst_by_code[idef["code"]] = existing

    # 4. Trusted Certificate Records
    records = [
        ("NITH", "NITH-2025-CS-1042", "Rohan Verma", "Bachelor of Technology in Computer Science", "Computer Science and Engineering", "degree", "2025-06-15", "2025-05-28", "9.12 CGPA", "Dr. Meenakshi Iyer", "https://nithorizon.edu/verify/NITH-2025-CS-1042", "active"),
        ("NITH", "NITH-2024-EC-0881", "Ananya Krishnan", "Bachelor of Technology in Electronics", "Electronics and Communication", "degree", "2024-06-20", "2024-05-30", "8.85 CGPA", "Dr. Meenakshi Iyer", "https://nithorizon.edu/verify/NITH-2024-EC-0881", "active"),
        ("AIES", "AIES-2025-DS-3310", "Siddharth Menon", "Master of Science in Data Science", "School of Data Analytics", "university", "2025-07-10", "2025-06-25", "9.40 CGPA", "Prof. Rajesh Kulkarni", "https://apexies.ac.in/verify/AIES-2025-DS-3310", "active"),
        ("CSA", "CSA-2025-ML-7721", "Priya Nair", "Professional Machine Learning Engineering", "AI Certification Board", "professional", "2025-09-01", "2025-08-29", "94%", "Elena Rostova", "https://cloudscale.org/verify/CSA-2025-ML-7721", "active"),
        ("GTIC", "GTIC-2025-INT-519", "Kabir Malhotra", "Summer Software Engineering Internship", "Platform Engineering", "internship", "2025-08-15", "2025-08-10", "Outstanding", "Marcus Chen", "https://gtic-verify.org/verify/GTIC-2025-INT-519", "active"),
        ("AIES", "AIES-2023-CS-0099", "Vikram Desai", "Bachelor of Engineering in Computer Science", "Computer Engineering", "degree", "2023-06-12", "2023-05-20", "8.10 CGPA", "Prof. Rajesh Kulkarni", "https://apexies.ac.in/verify/AIES-2023-CS-0099", "revoked"),
    ]
    for code, cert_num, cand, course, dept, ctype, issue_dt, comp_dt, grade, sig, url, status in records:
        inst = inst_by_code[code]
        exists = (
            db.query(TrustedCertificateRecord)
            .filter(
                TrustedCertificateRecord.institution_id == inst.id,
                TrustedCertificateRecord.certificate_number == cert_num,
            )
            .first()
        )
        if not exists:
            db.add(TrustedCertificateRecord(
                institution_id=inst.id,
                certificate_number=cert_num,
                candidate_name=cand,
                course_name=course,
                department=dept,
                certificate_type=ctype,
                issue_date=issue_dt,
                completion_date=comp_dt,
                grade=grade,
                signatory=sig,
                verification_url=url,
                status=status,
            ))
    db.commit()
