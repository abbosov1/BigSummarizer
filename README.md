# BigSummarizer

**Open-source, $0 mandatory services AI-powered Document Intelligence platform.**

*Understand More. Read Less.* — Turn hundreds of pages into clear, source-grounded summaries, structured insights, multi-document comparisons, and RAG-powered Q&A using 100% open-source, locally runnable models.

## Core Principles
- **100% Open-Source & Self-Hosted:** No mandatory paid APIs, paid databases, paid hosting, or paid AI inference.
- **Offline-Capable:** Once models and datasets are cached locally, all core AI pipelines run without internet access.
- **Benchmark-Driven AI:** Pretrained open-weight models are benchmarked first; LoRA/PEFT fine-tuning is promoted only when verified metrics improve.
- **Security & Privacy First:** Argon2id password hashing, strict user-level data isolation, private storage, magic-byte upload checks, SSRF protection, and RAG prompt-injection defenses.

## Tech Stack
- **Frontend:** Next.js 15, TypeScript, Tailwind CSS (Dark default `#0B1020` + Light theme)
- **Backend:** Python 3.12, FastAPI (`/api/v1`), Pydantic, SQLAlchemy Async, Alembic
- **AI / ML:** PyTorch, Hugging Face Transformers, Datasets, PEFT/LoRA, Accelerate, Sentence Transformers, PyMuPDF, `python-docx`
- **Data Layer:** PostgreSQL 16 + `pgvector`, Valkey (Redis-compatible), Private Local Storage
- **Infra & Observability:** Docker, Docker Compose, Caddy (HTTPS), Prometheus, Grafana

## Local Development Quick Start

### 1. Start PostgreSQL (`pgvector`) & Valkey
```bash
cp .env.example .env
docker compose up -d --build postgres valkey
```

### 2. Run FastAPI Backend
```bash
python3 -m venv .venv
.venv/bin/pip install torch --index-url https://download.pytorch.org/whl/cpu
.venv/bin/pip install -e ".[ai,api,dev]"
cd apps/api && ../../.venv/bin/uvicorn app.main:app --reload --port 8000
```

### 3. Run Next.js Frontend
```bash
cd apps/web
npm install
npm run dev
```

## Running Tests & Benchmarks
```bash
# Full Python test suite (Phases 1–9: foundation, AI, datasets, LoRA, engine, API, RAG, security, 100-page stress, backup)
.venv/bin/pytest -v

# Linter
.venv/bin/ruff check ai/ apps/api/ benchmarks/ scripts/ tests/

# Frontend typecheck & production build
cd apps/web && npm run typecheck && npm run build

# Reproducible AI benchmark
.venv/bin/python benchmarks/run_benchmark.py --models extractive-tfidf-v1
```

## Documentation
- [Architecture](docs/architecture.md)
- [Model & Dataset Licenses](docs/licenses.md)
- [Hardware Profile](docs/hardware_profile.md)
- [Production Deployment](docs/deployment.md)
- [Offline Setup Guide](docs/offline_setup.md)

## Dalilda ishora, foiz va inkorni tekshirish

Fikrni tekshirishda manba `Harorat −5 °C` bo‘lsa, `5 °C` uchun raqam farqi chiqadi. Foiz va oddiy son farqlanadi. Tarjimada `5 foiz`, `5 процентов` va `5%` mos keladi. Iqtibosda `ot` va `o‘t` farqlanadi.

Bu qoidalar barcha o‘lchov birliklari, inkor doirasi yoki gapning mantiqiy to‘g‘riligini aniqlamaydi. Asl parchani tekshiring.

```bash
node --test tests/test_web_summary.mjs && node benchmarks/web_eval.mjs
```
