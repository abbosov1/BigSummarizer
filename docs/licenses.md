# BigSummarizer — Open-Source License Audit

All core dependencies, models, and datasets are audited before adoption. Commercial-unsafe or paid-only dependencies are explicitly flagged and excluded from production defaults.

## 1. Infrastructure & Frameworks
| Component | License | Commercial Use | Notes |
| :--- | :--- | :--- | :--- |
| Next.js / React | MIT | Yes | Frontend framework |
| Tailwind CSS / shadcn/ui | MIT | Yes | UI & styling |
| FastAPI / Pydantic | MIT | Yes | Backend API |
| SQLAlchemy / Alembic | MIT | Yes | ORM & migrations |
| PostgreSQL + `pgvector` | PostgreSQL License | Yes | Relational + vector DB |
| Valkey | BSD-3-Clause | Yes | Queue & cache |
| PyTorch | BSD-3-Clause | Yes | ML runtime |
| Hugging Face Transformers / Datasets / PEFT / Accelerate | Apache-2.0 | Yes | Model & training stack |
| Sentence Transformers | Apache-2.0 | Yes | Embeddings |
| PyMuPDF (`fitz`) | AGPL-3.0 | Conditional | Note: AGPL-3.0; `pypdf` (BSD-3) / `pdfplumber` (MIT) available if permissive-only distribution is required |
| `python-docx` | MIT | Yes | DOCX parsing & export |
| Caddy | Apache-2.0 | Yes | Reverse proxy & HTTPS |
| Prometheus / Grafana | Apache-2.0 / AGPL-3.0 | Yes (internal ops) | Self-hosted monitoring |

## 2. Candidate Open-Weight Models
| Model | License | Role | Production Eligibility |
| :--- | :--- | :--- | :--- |
| `facebook/bart-large-cnn` | MIT | English summarization baseline | Eligible |
| `sshleifer/distilbart-cnn-12-6` | Apache-2.0 | Fast CPU English summarization | Eligible |
| `allenai/led-base-16384` | Apache-2.0 | Long-document summarization | Eligible |
| `google/pegasus-xsum` / `pegasus-cnn_dailymail` | Apache-2.0 | Abstractive summarization | Eligible |
| `google/mt5-small` / `google/mt5-base` | Apache-2.0 | Multilingual (EN/UZ/RU) fine-tuning | Eligible |
| `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Apache-2.0 | Multilingual RAG embeddings | Eligible |
| `intfloat/multilingual-e5-small` | MIT | Multilingual RAG embeddings | Eligible |
| `csebuetnlp/mT5_multilingual_XLSum` | CC-BY-NC-SA-4.0 (derived from XL-Sum) | Research benchmark ONLY | **Non-commercial only — do NOT use for commercial production** |

## 3. Candidate Datasets
| Dataset | License | Notes |
| :--- | :--- | :--- |
| `abisee/cnn_dailymail` | Apache-2.0 | News summarization (EN) |
| `EdinburghNLP/xsum` | MIT / BBC terms | Extreme summarization (EN); verify redistribution |
| `ccdv/arxiv-summarization` | CC0 / arXiv | Scientific long-document summarization |
| `ccdv/pubmed-summarization` | CC0 / PubMed OA | Biomedical long-document summarization |
| `csebuetnlp/xlsum` | **CC-BY-NC-SA-4.0** | **Non-commercial restriction** — research/benchmark reference only, never used to train commercial production weights |
