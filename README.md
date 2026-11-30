# CertiVerify AI — Intelligent Certificate Verification & Forgery Detection Platform

CertiVerify AI is an enterprise-grade, explainable certificate verification platform combining AI OCR, trusted institutional registry matching, SSRF-hardened QR verification, perceptual duplicate hashing, and preliminary image forensic indicators.

## Core Design Principles

- **Evidence over Appearance:** Never classifies a certificate as genuine based on visual layout alone.
- **No False Forgery Accusations:** Unregistered certificates without tampering indicators are marked `NOT_VERIFIED`, never automatically labeled forged.
- **Transparent Score Separation:** OCR extraction confidence (legibility), trusted record matching score, and preliminary visual anomaly indicators (ELA, noise, IsolationForest) are calculated and reported separately.
- **Advisory Forensics:** Error Level Analysis (ELA) and ML anomaly scores are explicitly presented as preliminary indicators, never conclusive proof.

## Quick Start (Single Command with Docker Compose)

```bash
docker compose up --build
```

Services started:
- **Frontend UI:** http://localhost:5173
- **Backend API & Docs:** http://localhost:8000/docs
- **PostgreSQL 16:** localhost:5432

## Local Development Setup

### Backend
```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Demo Credentials
- **Administrator:** `admin@certiverify.ai` / `Admin@12345`
- **Recruiter / Verifier:** `recruiter@acme-hr.com` / `Recruiter@123`
- **Candidate / Student:** `candidate@student.edu` / `Candidate@123`

## Testing & Labeled Benchmark Evaluation

```bash
# Run unit, security, and API integration tests
cd backend && ../.venv/bin/pytest -v

# Generate labeled dataset & calculate confusion matrix + accuracy metrics
cd backend && ../.venv/bin/python tests/run_evaluation.py

# Frontend TypeScript build & Vitest
cd frontend && npm run build && npm test
```
