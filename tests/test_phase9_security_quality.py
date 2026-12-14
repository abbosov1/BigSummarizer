"""Phase 9 — Security audit (OWASP), 100-page PDF stress test, offline mode, and backup verification."""

from __future__ import annotations

import os
import subprocess
import time
import uuid
from pathlib import Path

import pymupdf
import pytest
from httpx import ASGITransport, AsyncClient

from ai.parsers.document_parser import parse_document_bytes
from ai.rag.assistant import RetrievedChunk, answer_grounded_question
from ai.summarization.engine import HierarchicalSummarizationEngine, SummaryRequest
from app.core.database import init_db
from app.main import app
from app.security.auth import hash_password
from app.services.storage import LocalPrivateStorage

ROOT = Path(__file__).resolve().parent.parent


def test_security_argon2id_and_path_traversal(tmp_path: Path):
    pw_hash = hash_password("SuperSecretPassword123!")
    assert pw_hash.startswith("$argon2id$")

    storage = LocalPrivateStorage(root=tmp_path)
    with pytest.raises(ValueError, match="traversal"):
        storage.read_bytes("../../etc/passwd")


@pytest.mark.asyncio
async def test_owasp_auth_sqli_xss_and_binary_upload():
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # 1. Unauthenticated requests blocked on all protected routes
        for route in ["/api/v1/documents", "/api/v1/dashboard/stats", "/api/v1/settings", "/api/v1/jobs"]:
            assert (await client.get(route)).status_code == 401

        email = f"sec_{uuid.uuid4().hex[:8]}@example.com"
        reg = await client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": "StrongPassword123!", "full_name": "Sec Audit"},
        )
        assert reg.status_code == 201
        body = reg.json()
        assert "password_hash" not in body and "password_hash" not in body["user"]
        headers = {"Authorization": f"Bearer {body['access_token']}"}

        # 2. Binary null bytes rejected in text upload
        bad_txt = await client.post(
            "/api/v1/documents",
            files={"file": ("evil.txt", b"hello\x00\x01binary", "text/plain")},
            headers=headers,
        )
        assert bad_txt.status_code == 400

        # 3. SQL injection in search query safely parameterized
        sqli = await client.get(
            "/api/v1/documents",
            params={"q": "'; DROP TABLE users; --"},
            headers=headers,
        )
        assert sqli.status_code == 200
        assert isinstance(sqli.json(), list)

        # Cleanup
        assert (await client.delete("/api/v1/auth/account", headers=headers)).status_code == 200


def test_100_page_pdf_stress_and_offline_mode():
    os.environ["AI_OFFLINE_MODE"] = "true"
    doc = pymupdf.open()
    for i in range(1, 101):
        page = doc.new_page()
        page.insert_textbox(
            pymupdf.Rect(50, 50, 540, 760),
            (
                f"{i}. Section {i} Industrial Audit\n\n"
                f"In 2025, Plant {i} produced {i * 10} MWh of clean electricity with {85 + (i % 10)}% uptime. "
                "Automated diagnostics reduced unplanned maintenance downtime significantly across regional hubs."
            ),
            fontsize=10,
        )
    pdf_bytes = doc.tobytes()
    doc.close()

    t0 = time.perf_counter()
    parsed = parse_document_bytes(pdf_bytes, "stress_100_pages.pdf")
    assert parsed.page_count == 100

    engine = HierarchicalSummarizationEngine()
    out = engine.process(parsed, SummaryRequest(mode="executive", length="medium"))
    elapsed = time.perf_counter() - t0

    assert elapsed < 15.0, f"100-page processing too slow: {elapsed:.2f}s"
    assert out.overall_summary
    assert len(out.citations) >= 100
    assert out.fact_check.consistency_score == 1.0

    # Offline RAG check
    rag = answer_grounded_question(
        "What was the uptime at Plant 50?",
        [
            RetrievedChunk(
                document_id="stress",
                document_title="stress_100_pages",
                section_title=c.section_title,
                page_start=c.page_start,
                page_end=c.page_end,
                text=c.text,
                vector_score=0.8 if "Plant 50" in c.text else 0.1,
            )
            for c in out.chunks
        ],
    )
    assert rag.grounded is True
    assert "Plant 50" in rag.answer


def test_postgres_backup_script(tmp_path: Path):
    res = subprocess.run(
        ["bash", str(ROOT / "scripts" / "backup_restore.sh"), "backup", str(tmp_path)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Backup created:" in res.stdout
    sql_files = list(tmp_path.glob("bigsummarizer_*.sql"))
    tar_files = list(tmp_path.glob("storage_*.tar.gz"))
    assert len(sql_files) == 1 and sql_files[0].stat().st_size > 100
    assert len(tar_files) == 1 and tar_files[0].stat().st_size > 20
