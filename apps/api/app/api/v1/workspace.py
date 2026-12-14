"""Summaries, Insights, Jobs (with SSE), Exports, Collections, Dashboard, Settings, and Demo routes."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from fastapi.responses import StreamingResponse
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.parsers.document_parser import parse_document_bytes
from ai.summarization.engine import (
    SUPPORTED_MODES,
    HierarchicalSummarizationEngine,
    SummaryRequest,
)
from app.core.database import get_db
from app.models.tables import (
    Collection,
    CollectionDocument,
    Document,
    Entity,
    Job,
    KeyInsight,
    Summary,
    SummarySection,
    User,
    UserSettings,
)
from app.schemas.api_schemas import (
    CollectionAddDocRequest,
    CollectionCreateRequest,
    DemoSummarizeRequest,
    ExportRequest,
    JobOut,
    SettingsUpdateRequest,
    SummaryCreateRequest,
    SummaryOut,
)
from app.security.auth import demo_rate_limiter, get_current_user
from app.services.exporter import export_summary
from app.services.pipeline import (
    execute_summarization_job,
    get_owned_document,
    initial_stage_map,
)

router = APIRouter(tags=["workspace"])


@router.post("/summaries", response_model=JobOut, status_code=status.HTTP_202_ACCEPTED)
async def create_summary(
    body: SummaryCreateRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JobOut:
    if body.mode.lower() not in SUPPORTED_MODES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported mode '{body.mode}'. Allowed: {sorted(SUPPORTED_MODES)}",
        )
    doc = await get_owned_document(db, body.document_id, user.id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    job = Job(
        user_id=user.id,
        document_id=doc.id,
        job_type="summarization",
        status="pending",
        current_stage="uploading",
        stages=initial_stage_map(),
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    background_tasks.add_task(
        execute_summarization_job,
        job.id,
        doc.id,
        user.id,
        body.model_dump(),
    )
    return JobOut(
        id=job.id,
        document_id=job.document_id,
        summary_id=job.summary_id,
        job_type=job.job_type,
        status=job.status,
        current_stage=job.current_stage,
        stages=job.stages,
        error_message=job.error_message,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


@router.get("/summaries/{summary_id}", response_model=SummaryOut)
async def get_summary(
    summary_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SummaryOut:
    res = await db.execute(
        select(Summary).where(Summary.id == summary_id, Summary.user_id == user.id)
    )
    summary = res.scalar_one_or_none()
    if summary is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Summary not found")

    doc = await db.get(Document, summary.document_id)
    sec_rows = (
        (
            await db.execute(
                select(SummarySection)
                .where(SummarySection.summary_id == summary.id)
                .order_by(SummarySection.section_index)
            )
        )
        .scalars()
        .all()
    )
    return SummaryOut(
        id=summary.id,
        document_id=summary.document_id,
        document_title=doc.title if doc else "Document",
        mode=summary.mode,
        length=summary.length,
        output_format=summary.output_format,
        output_language=summary.output_language,
        model_name=summary.model_name,
        overall_summary=summary.overall_summary,
        main_takeaways=summary.main_takeaways,
        section_summaries=[
            {
                "section_index": s.section_index,
                "section_title": s.section_title,
                "page_start": s.page_start,
                "page_end": s.page_end,
                "summary_text": s.summary_text,
                "citations": s.citations,
            }
            for s in sec_rows
        ],
        citations=summary.citations,
        fact_check=summary.fact_check,
        created_at=summary.created_at,
    )


@router.get("/insights/{document_id}")
async def get_insights(
    document_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    doc = await get_owned_document(db, document_id, user.id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    insight_rows = (
        (
            await db.execute(
                select(KeyInsight).where(
                    KeyInsight.document_id == doc.id, KeyInsight.user_id == user.id
                )
            )
        )
        .scalars()
        .all()
    )
    entity_rows = (
        (
            await db.execute(
                select(Entity).where(Entity.document_id == doc.id, Entity.user_id == user.id)
            )
        )
        .scalars()
        .all()
    )

    grouped: dict[str, list[dict[str, Any]]] = {
        "fact": [],
        "date": [],
        "statistic": [],
        "argument": [],
        "problem_solution": [],
        "quote": [],
        "terminology": [],
    }
    for row in insight_rows:
        grouped.setdefault(row.category, []).append(
            {"id": row.id, "text": row.text, "page_number": row.page_number}
        )

    return {
        "document_id": doc.id,
        "facts": grouped["fact"],
        "dates": grouped["date"],
        "statistics": grouped["statistic"],
        "arguments": grouped["argument"],
        "problems_solutions": grouped["problem_solution"],
        "quotes": grouped["quote"],
        "terminology": grouped["terminology"],
        "entities": [
            {
                "id": e.id,
                "name": e.name,
                "entity_type": e.entity_type,
                "mentions": e.mentions,
                "pages": e.pages,
            }
            for e in entity_rows
        ],
    }


@router.get("/jobs", response_model=list[JobOut])
async def list_jobs(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[JobOut]:
    rows = (
        (
            await db.execute(
                select(Job).where(Job.user_id == user.id).order_by(desc(Job.created_at)).limit(30)
            )
        )
        .scalars()
        .all()
    )
    return [
        JobOut(
            id=j.id,
            document_id=j.document_id,
            summary_id=j.summary_id,
            job_type=j.job_type,
            status=j.status,
            current_stage=j.current_stage,
            stages=j.stages,
            error_message=j.error_message,
            created_at=j.created_at,
            updated_at=j.updated_at,
        )
        for j in rows
    ]


@router.get("/jobs/{job_id}", response_model=JobOut)
async def get_job(
    job_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JobOut:
    res = await db.execute(select(Job).where(Job.id == job_id, Job.user_id == user.id))
    job = res.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return JobOut(
        id=job.id,
        document_id=job.document_id,
        summary_id=job.summary_id,
        job_type=job.job_type,
        status=job.status,
        current_stage=job.current_stage,
        stages=job.stages,
        error_message=job.error_message,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


@router.get("/jobs/{job_id}/events")
async def stream_job_events(
    job_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    res = await db.execute(select(Job).where(Job.id == job_id, Job.user_id == user.id))
    if res.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")

    async def _gen() -> AsyncGenerator[str, None]:
        from app.core.database import AsyncSessionLocal

        for _ in range(120):
            async with AsyncSessionLocal() as s:
                j = await s.get(Job, job_id)
                if not j:
                    break
                payload = {
                    "id": j.id,
                    "status": j.status,
                    "current_stage": j.current_stage,
                    "stages": j.stages,
                    "summary_id": j.summary_id,
                    "error_message": j.error_message,
                }
                yield f"data: {json.dumps(payload)}\n\n"
                if j.status in {"completed", "failed", "cancelled"}:
                    break
            await asyncio.sleep(0.5)

    return StreamingResponse(_gen(), media_type="text/event-stream")


@router.post("/jobs/{job_id}/cancel")
async def cancel_job(
    job_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    res = await db.execute(select(Job).where(Job.id == job_id, Job.user_id == user.id))
    job = res.scalar_one_or_none()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    if job.status in {"pending", "processing"}:
        job.status = "cancelled"
        await db.commit()
    return {"status": job.status, "job_id": job.id}


@router.post("/exports")
async def create_export(
    body: ExportRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    summary_out = await get_summary(body.summary_id, user=user, db=db)
    file_bytes, media_type, ext = export_summary(summary_out.model_dump(), body.format)
    safe_name = "".join(
        ch if ch.isalnum() or ch in {"-", "_"} else "_" for ch in summary_out.document_title
    )[:60]
    return Response(
        content=file_bytes,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{safe_name}_summary.{ext}"'},
    )


@router.post("/collections", status_code=status.HTTP_201_CREATED)
async def create_collection(
    body: CollectionCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    col = Collection(
        user_id=user.id, name=body.name.strip(), description=body.description.strip()
    )
    db.add(col)
    await db.commit()
    await db.refresh(col)
    return {
        "id": col.id,
        "name": col.name,
        "description": col.description,
        "document_count": 0,
        "created_at": col.created_at,
    }


@router.get("/collections")
async def list_collections(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    cols = (
        (
            await db.execute(
                select(Collection)
                .where(Collection.user_id == user.id)
                .order_by(desc(Collection.created_at))
            )
        )
        .scalars()
        .all()
    )
    items: list[dict[str, Any]] = []
    for col in cols:
        cnt = (
            await db.execute(
                select(func.count(CollectionDocument.id)).where(
                    CollectionDocument.collection_id == col.id
                )
            )
        ).scalar_one()
        items.append(
            {
                "id": col.id,
                "name": col.name,
                "description": col.description,
                "document_count": int(cnt),
                "created_at": col.created_at,
            }
        )
    return items


@router.post("/collections/{collection_id}/documents", status_code=status.HTTP_201_CREATED)
async def add_document_to_collection(
    collection_id: str,
    body: CollectionAddDocRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    col = (
        await db.execute(
            select(Collection).where(Collection.id == collection_id, Collection.user_id == user.id)
        )
    ).scalar_one_or_none()
    if col is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
    doc = await get_owned_document(db, body.document_id, user.id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    existing = (
        await db.execute(
            select(CollectionDocument).where(
                CollectionDocument.collection_id == col.id,
                CollectionDocument.document_id == doc.id,
            )
        )
    ).scalar_one_or_none()
    if existing is None:
        db.add(CollectionDocument(collection_id=col.id, document_id=doc.id))
        await db.commit()
    return {"status": "added", "collection_id": col.id, "document_id": doc.id}


@router.delete("/collections/{collection_id}")
async def delete_collection(
    collection_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    col = (
        await db.execute(
            select(Collection).where(Collection.id == collection_id, Collection.user_id == user.id)
        )
    ).scalar_one_or_none()
    if col is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found")
    await db.delete(col)
    await db.commit()
    return {"status": "deleted", "collection_id": collection_id}


@router.get("/dashboard/stats")
async def dashboard_stats(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    total_docs = (
        await db.execute(select(func.count(Document.id)).where(Document.user_id == user.id))
    ).scalar_one()
    total_summaries = (
        await db.execute(select(func.count(Summary.id)).where(Summary.user_id == user.id))
    ).scalar_one()
    total_pages = (
        await db.execute(
            select(func.coalesce(func.sum(Document.page_count), 0)).where(
                Document.user_id == user.id
            )
        )
    ).scalar_one()
    active_jobs = (
        await db.execute(
            select(func.count(Job.id)).where(
                Job.user_id == user.id, Job.status.in_(["pending", "processing"])
            )
        )
    ).scalar_one()
    return {
        "total_documents": int(total_docs),
        "summaries_created": int(total_summaries),
        "pages_processed": int(total_pages),
        "active_jobs": int(active_jobs),
    }


@router.get("/history")
async def list_history(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = (
        (
            await db.execute(
                select(Summary, Document.title)
                .join(Document, Document.id == Summary.document_id)
                .where(Summary.user_id == user.id)
                .order_by(desc(Summary.created_at))
                .limit(50)
            )
        )
        .all()
    )
    return [
        {
            "summary_id": s.id,
            "document_id": s.document_id,
            "document_title": title,
            "mode": s.mode,
            "output_language": s.output_language,
            "model_name": s.model_name,
            "preview": s.overall_summary[:180],
            "created_at": s.created_at,
        }
        for s, title in rows
    ]


@router.get("/settings")
async def get_user_settings(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    s = (
        await db.execute(select(UserSettings).where(UserSettings.user_id == user.id))
    ).scalar_one_or_none()
    if s is None:
        s = UserSettings(user_id=user.id)
        db.add(s)
        await db.commit()
        await db.refresh(s)
    return {
        "theme": s.theme,
        "ui_language": s.ui_language,
        "default_summary_mode": s.default_summary_mode,
        "default_summary_length": s.default_summary_length,
        "default_output_language": s.default_output_language,
        "data_retention_days": s.data_retention_days,
    }


@router.patch("/settings")
async def update_user_settings(
    body: SettingsUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    s = (
        await db.execute(select(UserSettings).where(UserSettings.user_id == user.id))
    ).scalar_one_or_none()
    if s is None:
        s = UserSettings(user_id=user.id)
        db.add(s)
    for field_name, val in body.model_dump(exclude_none=True).items():
        setattr(s, field_name, val)
    await db.commit()
    await db.refresh(s)
    return {
        "theme": s.theme,
        "ui_language": s.ui_language,
        "default_summary_mode": s.default_summary_mode,
        "default_summary_length": s.default_summary_length,
        "default_output_language": s.default_output_language,
        "data_retention_days": s.data_retention_days,
    }


@router.post("/demo/summarize")
async def demo_summarize(body: DemoSummarizeRequest, request: Request) -> dict[str, Any]:
    """Public rate-limited interactive demo powered by the real local AI engine."""
    demo_rate_limiter.check(f"demo:{request.client.host if request.client else 'local'}")
    if body.mode.lower() not in SUPPORTED_MODES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid mode")
    parsed = parse_document_bytes(body.text.encode("utf-8"), "demo_input.txt")
    engine = HierarchicalSummarizationEngine()
    out = engine.process(
        parsed,
        SummaryRequest(mode=body.mode, length=body.length, include_insights=True),
    )
    return out.to_dict()
