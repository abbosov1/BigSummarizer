# BigSummarizer

**Open-source, $0 mandatory services AI-powered Document Intelligence platform.**

Understand More. Read Less. — Turn hundreds of pages into clear, source-grounded summaries, structured insights, multi-document comparisons, and RAG-powered Q&A using 100% open-source, locally runnable models.

## Core Principles
- **100% Open-Source & Self-Hosted:** No mandatory paid APIs, paid databases, paid hosting, or paid AI inference.
- **Offline-Capable:** Once models and datasets are cached locally, all core AI pipelines run without internet access.
- **Benchmark-Driven AI:** Pretrained open-weight models are benchmarked first; fine-tuning (LoRA/PEFT) is accepted only when verified metrics improve.
- **Security & Privacy First:** Argon2id password hashing, user-level data isolation, private file storage, magic-byte upload checks, SSRF protection, and RAG prompt-injection defenses.

## Tech Stack
- **Frontend:** Next.js, TypeScript, Tailwind CSS, shadcn/ui
- **Backend:** Python 3.12, FastAPI, Pydantic, SQLAlchemy (async), Alembic
- **AI / ML:** PyTorch, Hugging Face Transformers, Datasets, PEFT/LoRA, Accelerate, Sentence Transformers, Evaluate, spaCy, NLTK
- **Data Layer:** PostgreSQL 16 + `pgvector`, Valkey (Redis-compatible), Local Private Storage
- **Infra & Observability:** Docker, Docker Compose, Caddy, Prometheus, Grafana, OpenTelemetry

## Repository Layout
```text
BigSummarizer/
├── apps/
│   ├── web/        # Next.js frontend
│   └── api/        # FastAPI modular monolith backend
├── ai/             # Parsers, chunking, summarization, embeddings, RAG, routing, training, evaluation
├── data/           # Local dataset splits (raw/processed/curated excluded from Git)
├── configs/        # Model, routing, and training YAML configs
├── scripts/        # Utility, data, and backup/restore scripts
├── benchmarks/     # Reproducible AI benchmark runners and reports
├── docs/           # Architecture, licenses, hardware profile, deployment guides
├── docker/         # Dockerfiles, Postgres init, Caddy, Prometheus/Grafana configs
├── tests/          # Cross-cutting & phase verification tests
└── docker-compose.yml
```

## Quick Start (Phase 1 — Infrastructure)
```bash
cp .env.example .env
docker compose up -d
```

## Documentation
- [Architecture](docs/architecture.md)
- [Model & Dataset Licenses](docs/licenses.md)
- [Hardware Profile](docs/hardware_profile.md)
