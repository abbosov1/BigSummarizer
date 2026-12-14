"""Phase 1 — Foundation verification tests."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_monorepo_directories_exist():
    required_dirs = [
        "apps/web",
        "apps/api/app/api",
        "apps/api/app/core",
        "apps/api/app/models",
        "apps/api/app/schemas",
        "apps/api/app/services",
        "apps/api/app/repositories",
        "apps/api/app/workers",
        "apps/api/app/security",
        "ai/models",
        "ai/inference",
        "ai/training",
        "ai/evaluation",
        "ai/chunking",
        "ai/summarization",
        "ai/multilingual",
        "ai/embeddings",
        "ai/rag",
        "ai/routing",
        "ai/parsers",
        "data/raw",
        "data/processed",
        "data/curated",
        "data/evaluation",
        "configs",
        "scripts",
        "benchmarks",
        "docs",
        "docker",
        "tests",
    ]
    for rel in required_dirs:
        assert (ROOT / rel).is_dir(), f"Missing directory: {rel}"


def test_required_root_and_doc_files_exist():
    required_files = [
        ".gitignore",
        ".env.example",
        "LICENSE",
        "README.md",
        "docker-compose.yml",
        "docker/postgres/init.sql",
        "docker/monitoring/prometheus.yml",
        "docs/architecture.md",
        "docs/licenses.md",
        "docs/hardware_profile.md",
    ]
    for rel in required_files:
        path = ROOT / rel
        assert path.is_file() and path.stat().st_size > 0, f"Missing or empty file: {rel}"


def test_postgres_and_pgvector_healthy():
    res = subprocess.run(
        [
            "docker",
            "exec",
            "bigsummarizer-postgres",
            "psql",
            "-U",
            "bigsummarizer",
            "-d",
            "bigsummarizer",
            "-tAc",
            "SELECT extname FROM pg_extension WHERE extname = 'vector';",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert res.stdout.strip() == "vector"


def test_valkey_healthy():
    res = subprocess.run(
        ["docker", "exec", "bigsummarizer-valkey", "valkey-cli", "ping"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert res.stdout.strip() == "PONG"
