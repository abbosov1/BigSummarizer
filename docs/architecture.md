# BigSummarizer — System Architecture

## 1. High-Level Overview
BigSummarizer is a modular monolith web platform paired with a local AI/ML engine and background worker pool.

```text
[Next.js Web] ---> [Caddy HTTPS] ---> [FastAPI /api/v1]
                                          |       |
                                  [PostgreSQL] [Valkey/Redis]
                                  (+ pgvector)       |
                                                [Background Worker]
                                                     |
                                            [Local AI/ML Engine]
```

## 2. Document Processing Pipeline
1. **Document Upload:** Authenticated upload with MIME + magic-byte validation, size limit, and private storage (`storage/uploads/{user_id}/{doc_id}`).
2. **Document Parsing:** Format-specific extraction (`PyMuPDF` for PDF, `python-docx` for DOCX, TXT, Markdown, HTML / SSRF-protected URL fetcher) preserving page numbers and section hierarchy.
3. **Language Detection:** Automatic detection for English (`en`), Uzbek (`uz`), Russian (`ru`), and multilingual documents.
4. **Structure Detection:** Headings, sections, paragraphs, lists, and tables.
5. **Semantic Chunking:** Section-aware chunking with configurable token budget and overlap, preserving exact page/character spans.
6. **Chunk Summarization:** Local open-weight model inference via Model Router.
7. **Hierarchical Aggregation:** Tree/map-reduce synthesis into section summaries and executive/overall summaries with checkpointing.
8. **Fact & Consistency Check:** Cross-checking numbers, dates, entities, and claims against source chunks; attaching clickable source citations.
9. **Insights & Indexing:** Extracting key facts, entities, dates, statistics, quotes, terminology; generating embeddings into `pgvector` for RAG.

## 3. Data Isolation & Security Boundaries
- Every user-owned table enforces `user_id` ownership checks at the repository/service layer.
- Uploaded files and exports are stored outside any static web root and streamed only after authorization.
- RAG treats all document text as **untrusted data** separated from system instructions.
- Real job progress is persisted in PostgreSQL (`jobs` table) and pushed via SSE or polling — never simulated.
