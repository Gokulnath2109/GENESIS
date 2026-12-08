# Module 13 — Scientific Reporting Engine

## Overview
Module 13 (`app.scientific_reporting`) transforms structured outputs from Modules 01–12 into traceable, versioned, multi-format scientific documents (`markdown`, `html`, `pdf`, `docx`, `json`).

## Scientific Integrity Guarantees
- **Deterministic structured assembly**: Built from structured `ReportSection`s and `ContentBlock`s without external LLMs.
- **No fabricated citations or results**: Citations preserve original DOIs/arXiv IDs and flag incomplete metadata (`metadata_complete=False`).
- **Clear evidence boundaries**: Simulations are labeled as computational predictions (`is_simulated_data=True`); proposed experiments are labeled `PROPOSED_NOT_EXECUTED`; validation statuses and unresolved criticisms are preserved verbatim.
- **Secure rendering & downloads**: HTML outputs escape all untrusted text (`html.escape`); filenames are sanitized; exports are stored by generated ID under `reporting_storage_dir` and require `owner_id` authorization.

## Supported Export Formats
- **Markdown** (`.md`)
- **HTML** (`.html` with TOC, XSS escaping, and embedded SVG figures)
- **PDF** (`.pdf` via `reportlab`, text-searchable with embedded PNG figures and tables)
- **DOCX** (`.docx` OOXML ZIP archive via Python stdlib `zipfile`)
- **JSON** (`.json`)

## API Endpoints
- `POST /api/v1/reports/generate`
- `GET /api/v1/reports`
- `GET /api/v1/reports/{report_id}`
- `PATCH /api/v1/reports/{report_id}/sections/{section_id}`
- `POST /api/v1/reports/{report_id}/validate`
- `POST /api/v1/reports/{report_id}/export`
- `GET /api/v1/reports/{report_id}/exports/{export_id}`
- `GET /api/v1/reports/{report_id}/versions`
- `GET /api/v1/reports/{report_id}/versions/compare`
- `PATCH /api/v1/reports/{report_id}/review`

## Agent & Persistence
- Agent: `ScientificReportingAgent` (`agt-rep-real-11`, capability `REPORT_SYNTHESIS`)
- Database: `scientific_reports` table via Alembic migration `0010_scientific_reporting`
