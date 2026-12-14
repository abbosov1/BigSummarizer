"""Phase 6 — End-to-end async FastAPI + PostgreSQL/pgvector integration and security tests."""

from __future__ import annotations

import uuid

import pymupdf
import pytest
from httpx import ASGITransport, AsyncClient

from app.core.database import init_db
from app.main import app


def _sample_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    for i in range(1, 4):
        page = doc.new_page()
        page.insert_textbox(
            pymupdf.Rect(50, 50, 540, 760),
            (
                f"{i}. Chapter {i} Energy Report\n\n"
                f"In 2025, GreenGrid Corp deployed {i * 200} solar inverters across Central Asia. "
                f"Efficiency rose by {12 + i}% while operating costs dropped by $4 million. "
                'The engineering lead noted: "Open-source document intelligence saves analysts 70% of review time."'
            ),
            fontsize=10,
        )
    raw = doc.tobytes()
    doc.close()
    return raw


@pytest.mark.asyncio
async def test_full_backend_lifecycle_and_user_isolation():
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Register User A & User B
        email_a = f"alice_{uuid.uuid4().hex[:8]}@example.com"
        email_b = f"bob_{uuid.uuid4().hex[:8]}@example.com"

        reg_a = await client.post(
            "/api/v1/auth/register",
            json={"email": email_a, "password": "StrongPassword123!", "full_name": "Alice"},
        )
        assert reg_a.status_code == 201
        headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

        reg_b = await client.post(
            "/api/v1/auth/register",
            json={"email": email_b, "password": "StrongPassword456!", "full_name": "Bob"},
        )
        assert reg_b.status_code == 201
        headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

        # 2. Reject fake PDF (magic byte mismatch)
        bad_upload = await client.post(
            "/api/v1/documents",
            files={"file": ("malware.pdf", b"NOT_A_REAL_PDF_FILE", "application/pdf")},
            headers=headers_a,
        )
        assert bad_upload.status_code == 400

        # 3. Reject SSRF URL import
        ssrf_resp = await client.post(
            "/api/v1/documents/url",
            json={"url": "http://169.254.169.254/latest/meta-data/"},
            headers=headers_a,
        )
        assert ssrf_resp.status_code == 400

        # 4. Upload real 3-page PDF as User A
        upload_resp = await client.post(
            "/api/v1/documents",
            files={"file": ("energy_2025.pdf", _sample_pdf_bytes(), "application/pdf")},
            headers=headers_a,
        )
        assert upload_resp.status_code == 201
        doc_id = upload_resp.json()["id"]

        # 5. User B MUST NOT access User A's document (user-level isolation)
        assert (await client.get(f"/api/v1/documents/{doc_id}", headers=headers_b)).status_code == 404
        assert (await client.delete(f"/api/v1/documents/{doc_id}", headers=headers_b)).status_code == 404

        # 6. Trigger summarization job (FastAPI BackgroundTasks runs before response completes in ASGI test)
        job_resp = await client.post(
            "/api/v1/summaries",
            json={"document_id": doc_id, "mode": "executive", "length": "medium"},
            headers=headers_a,
        )
        assert job_resp.status_code == 202
        job_id = job_resp.json()["id"]

        job_check = await client.get(f"/api/v1/jobs/{job_id}", headers=headers_a)
        assert job_check.status_code == 200
        job_data = job_check.json()
        assert job_data["status"] == "completed"
        summary_id = job_data["summary_id"]
        assert summary_id is not None

        # User B MUST NOT see User A's job or summary
        assert (await client.get(f"/api/v1/jobs/{job_id}", headers=headers_b)).status_code == 404
        assert (await client.get(f"/api/v1/summaries/{summary_id}", headers=headers_b)).status_code == 404

        # 7. Fetch summary & insights
        sum_resp = await client.get(f"/api/v1/summaries/{summary_id}", headers=headers_a)
        assert sum_resp.status_code == 200
        assert sum_resp.json()["overall_summary"]
        assert len(sum_resp.json()["citations"]) >= 3

        ins_resp = await client.get(f"/api/v1/insights/{doc_id}", headers=headers_a)
        assert ins_resp.status_code == 200
        assert len(ins_resp.json()["statistics"]) > 0

        # 8. Export PDF, DOCX, TXT, MD
        for fmt, magic in [("pdf", b"%PDF-"), ("docx", b"PK\x03\x04"), ("txt", b""), ("md", b"# ")]:
            exp = await client.post(
                "/api/v1/exports",
                json={"summary_id": summary_id, "format": fmt},
                headers=headers_a,
            )
            assert exp.status_code == 200
            assert len(exp.content) > 50
            if magic:
                assert exp.content.startswith(magic)

        # 9. Collections + Real Dashboard stats + History + Settings
        col_resp = await client.post(
            "/api/v1/collections",
            json={"name": "Energy Research", "description": "2025 reports"},
            headers=headers_a,
        )
        assert col_resp.status_code == 201
        col_id = col_resp.json()["id"]

        add_col = await client.post(
            f"/api/v1/collections/{col_id}/documents",
            json={"document_id": doc_id},
            headers=headers_a,
        )
        assert add_col.status_code == 201

        stats = (await client.get("/api/v1/dashboard/stats", headers=headers_a)).json()
        assert stats["total_documents"] == 1
        assert stats["summaries_created"] == 1
        assert stats["pages_processed"] == 3

        hist = (await client.get("/api/v1/history", headers=headers_a)).json()
        assert len(hist) == 1

        upd_set = await client.patch(
            "/api/v1/settings",
            json={"theme": "light", "default_summary_mode": "detailed"},
            headers=headers_a,
        )
        assert upd_set.status_code == 200
        assert upd_set.json()["theme"] == "light"

        # 10. Public interactive demo
        demo_resp = await client.post(
            "/api/v1/demo/summarize",
            json={
                "text": (
                    "BigSummarizer is an open-source Document Intelligence platform built with FastAPI and Next.js. "
                    "In 2025, it achieved 100% offline capability with zero mandatory paid services. "
                    "Users can analyze PDF, DOCX, TXT, Markdown, and HTML files with exact source citations."
                ),
                "mode": "quick",
                "length": "short",
            },
        )
        assert demo_resp.status_code == 200
        assert demo_resp.json()["overall_summary"]

        # 11. Cleanup: delete accounts
        assert (await client.delete("/api/v1/auth/account", headers=headers_a)).status_code == 200
        assert (await client.delete("/api/v1/auth/account", headers=headers_b)).status_code == 200
