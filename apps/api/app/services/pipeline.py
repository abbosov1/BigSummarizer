"""Document processing & summarization pipeline persisting real job stages to PostgreSQL."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.embeddings.embedder import BaseEmbedder, HashEmbedder
from ai.inference.summarizer import ExtractiveSummarizer
from ai.parsers.document_parser import parse_document_bytes
from ai.summarization.engine import HierarchicalSummarizationEngine, SummaryRequest
from app.core.database import AsyncSessionLocal
from app.models.tables import (
    Document,
    DocumentChunkModel,
    DocumentPage,
    DocumentSection,
    Entity,
    Job,
    KeyInsight,
    Summary,
    SummarySection,
)
from app.services.storage import LocalPrivateStorage

PIPELINE_STAGES = [
    "uploading",
    "parsing",
    "detecting_language",
    "analyzing_structure",
    "chunking",
    "summarizing",
    "aggregating",
    "checking_facts",
    "finalizing",
]


def initial_stage_map() -> dict[str, str]:
    stages = {s: "pending" for s in PIPELINE_STAGES}
    stages["uploading"] = "completed"
    return stages


async def execute_summarization_job(
    job_id: str,
    document_id: str,
    user_id: str,
    request_params: dict[str, Any],
    embedder: BaseEmbedder | None = None,
) -> str | None:
    """Run the full summarization + indexing pipeline and persist all artifacts in PostgreSQL."""
    async with AsyncSessionLocal() as db:
        job = await db.get(Job, job_id)
        doc = await db.get(Document, document_id)
        if not job or not doc or job.status == "cancelled":
            return None

        async def _set_stage(stage: str, status: str) -> None:
            stages = dict(job.stages or initial_stage_map())
            stages[stage] = status
            job.stages = stages
            job.current_stage = stage
            job.status = "processing"
            await db.commit()

        try:
            await _set_stage("parsing", "processing")
            storage = LocalPrivateStorage()
            raw_bytes = storage.read_bytes(doc.storage_path)
            parsed = parse_document_bytes(raw_bytes, doc.original_filename)

            doc.page_count = parsed.page_count
            doc.word_count = parsed.word_count
            doc.status = "processing"

            # Replace pages & sections idempotently
            await db.execute(delete(DocumentPage).where(DocumentPage.document_id == doc.id))
            await db.execute(delete(DocumentSection).where(DocumentSection.document_id == doc.id))
            for page in parsed.pages:
                db.add(DocumentPage(document_id=doc.id, page_number=page.page_number, text=page.text))
            for idx, sec in enumerate(parsed.sections):
                db.add(
                    DocumentSection(
                        document_id=doc.id,
                        section_index=idx,
                        title=sec.title[:255],
                        level=sec.level,
                        page_start=sec.page_start,
                        page_end=sec.page_end,
                    )
                )
            await _set_stage("parsing", "completed")

            # Run Phase 5 hierarchical engine
            engine = HierarchicalSummarizationEngine(summarizer=ExtractiveSummarizer())
            summary_req = SummaryRequest(
                mode=request_params.get("mode", "standard"),
                length=request_params.get("length", "medium"),
                output_format=request_params.get("output_format", "structured"),
                source_language=request_params.get("source_language", "auto"),
                output_language=request_params.get("output_language", "original"),
                focus_sections=request_params.get("focus_sections", []),
                include_insights=request_params.get("include_insights", True),
                include_citations=request_params.get("include_citations", True),
            )

            stage_trace: list[tuple[str, str]] = []
            ckpt_path = Path(storage.root) / "exports" / f"ckpt_{job_id}.json"
            result = engine.process(
                parsed,
                request=summary_req,
                checkpoint_path=ckpt_path,
                on_stage=lambda s, st: stage_trace.append((s, st)),
            )
            if ckpt_path.is_file():
                ckpt_path.unlink(missing_ok=True)

            for stage_name, stage_status in stage_trace:
                if stage_name in PIPELINE_STAGES:
                    stages = dict(job.stages)
                    stages[stage_name] = stage_status
                    job.stages = stages
                    job.current_stage = stage_name

            doc.detected_language = result.detected_language

            # Persist chunks + vector embeddings for RAG
            emb = embedder or HashEmbedder(dimension=384)
            vectors = emb.embed([c.text for c in result.chunks]) if result.chunks else []
            await db.execute(delete(DocumentChunkModel).where(DocumentChunkModel.document_id == doc.id))
            for ch, vec in zip(result.chunks, vectors, strict=True):
                db.add(
                    DocumentChunkModel(
                        document_id=doc.id,
                        user_id=user_id,
                        chunk_index=ch.chunk_index,
                        section_title=ch.section_title[:255],
                        page_start=ch.page_start,
                        page_end=ch.page_end,
                        text=ch.text,
                        word_count=ch.word_count,
                        embedding=vec,
                    )
                )

            # Persist summary & section summaries
            summary_row = Summary(
                document_id=doc.id,
                user_id=user_id,
                mode=result.mode,
                length=summary_req.length,
                output_format=summary_req.output_format,
                output_language=result.output_language,
                model_name=result.model_name,
                overall_summary=result.overall_summary,
                main_takeaways=result.main_takeaways,
                citations=[asdict(c) for c in result.citations],
                fact_check=asdict(result.fact_check),
            )
            db.add(summary_row)
            await db.flush()

            for idx, sec_sum in enumerate(result.section_summaries):
                db.add(
                    SummarySection(
                        summary_id=summary_row.id,
                        section_index=idx,
                        section_title=sec_sum.section_title[:255],
                        page_start=sec_sum.page_start,
                        page_end=sec_sum.page_end,
                        summary_text=sec_sum.summary,
                        citations=[asdict(c) for c in sec_sum.citations],
                    )
                )

            # Persist insights & entities
            if result.insights is not None:
                await db.execute(delete(KeyInsight).where(KeyInsight.document_id == doc.id))
                await db.execute(delete(Entity).where(Entity.document_id == doc.id))
                all_insight_items = (
                    result.insights.facts
                    + result.insights.dates
                    + result.insights.statistics
                    + result.insights.arguments
                    + result.insights.problems_solutions
                    + result.insights.quotes
                    + result.insights.terminology
                )
                for item in all_insight_items:
                    db.add(
                        KeyInsight(
                            document_id=doc.id,
                            user_id=user_id,
                            category=item.category,
                            text=item.text,
                            page_number=item.page_number,
                        )
                    )
                for ent in result.insights.entities:
                    db.add(
                        Entity(
                            document_id=doc.id,
                            user_id=user_id,
                            name=ent.name[:255],
                            entity_type=ent.entity_type,
                            mentions=ent.mentions,
                            pages=ent.pages,
                        )
                    )

            doc.status = "ready"
            job.summary_id = summary_row.id
            job.status = "completed"
            job.current_stage = "finalizing"
            stages = dict(job.stages)
            stages["finalizing"] = "completed"
            job.stages = stages
            await db.commit()
            return summary_row.id

        except Exception as exc:
            job.status = "failed"
            job.error_message = str(exc)[:1000]
            stages = dict(job.stages or {})
            stages[job.current_stage] = "failed"
            job.stages = stages
            doc.status = "failed"
            await db.commit()
            raise


async def get_owned_document(db: AsyncSession, document_id: str, user_id: str) -> Document | None:
    res = await db.execute(
        select(Document).where(Document.id == document_id, Document.user_id == user_id)
    )
    return res.scalar_one_or_none()
