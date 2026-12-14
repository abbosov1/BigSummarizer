"""Document upload, URL import, listing, detail, update, and deletion (/api/v1/documents)."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.parsers.document_parser import SSRFError, fetch_url_document
from app.core.config import get_settings
from app.core.database import get_db
from app.models.tables import (
    CollectionDocument,
    Document,
    DocumentPage,
    DocumentSection,
    Summary,
    User,
)
from app.schemas.api_schemas import (
    DocumentOut,
    DocumentUpdateRequest,
    DocumentUrlImportRequest,
)
from app.security.auth import get_current_user, validate_upload_file
from app.services.pipeline import get_owned_document
from app.services.storage import LocalPrivateStorage

router = APIRouter(prefix="/documents", tags=["documents"])


async def _to_document_out(db: AsyncSession, doc: Document) -> DocumentOut:
    s_res = await db.execute(
        select(Summary.id)
        .where(Summary.document_id == doc.id)
        .order_by(desc(Summary.created_at))
        .limit(1)
    )
    latest_summary_id = s_res.scalar_one_or_none()
    return DocumentOut(
        id=doc.id,
        title=doc.title,
        original_filename=doc.original_filename,
        file_type=doc.file_type,
        file_size_bytes=doc.file_size_bytes,
        detected_language=doc.detected_language,
        page_count=doc.page_count,
        word_count=doc.word_count,
        status=doc.status,
        is_favorite=doc.is_favorite,
        source_url=doc.source_url,
        created_at=doc.created_at,
        latest_summary_id=latest_summary_id,
    )


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DocumentOut:
    settings = get_settings()
    filename = file.filename or "document.txt"
    content = await file.read()
    file_type = validate_upload_file(filename, content, max_mb=settings.max_upload_size_mb)

    doc_id = str(uuid.uuid4())
    storage_path = LocalPrivateStorage().save_upload(user.id, doc_id, file_type, content)
    title = Path(filename).stem or "Untitled Document"

    doc = Document(
        id=doc_id,
        user_id=user.id,
        title=title[:255],
        original_filename=filename[:255],
        file_type=file_type,
        file_size_bytes=len(content),
        storage_path=storage_path,
        status="uploaded",
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    return await _to_document_out(db, doc)


@router.post("/url", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def import_url_document(
    body: DocumentUrlImportRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DocumentOut:
    try:
        parsed = fetch_url_document(body.url)
    except SSRFError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to fetch URL content: {exc}",
        ) from exc

    doc_id = str(uuid.uuid4())
    payload = parsed.full_text.encode("utf-8")
    storage_path = LocalPrivateStorage().save_upload(user.id, doc_id, "txt", payload)
    title = (body.title or parsed.title or "Imported Article").strip()[:255]

    doc = Document(
        id=doc_id,
        user_id=user.id,
        title=title,
        original_filename=f"{title}.txt",
        file_type="html",
        file_size_bytes=len(payload),
        storage_path=storage_path,
        source_url=body.url,
        page_count=parsed.page_count,
        word_count=parsed.word_count,
        status="uploaded",
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    return await _to_document_out(db, doc)


@router.get("", response_model=list[DocumentOut])
async def list_documents(
    q: str | None = Query(default=None),
    file_type: str | None = Query(default=None),
    favorite: bool | None = Query(default=None),
    collection_id: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[DocumentOut]:
    stmt = select(Document).where(Document.user_id == user.id)
    if q:
        stmt = stmt.where(Document.title.ilike(f"%{q.strip()}%"))
    if file_type:
        stmt = stmt.where(Document.file_type == file_type.lower().strip())
    if favorite is not None:
        stmt = stmt.where(Document.is_favorite.is_(favorite))
    if collection_id:
        stmt = stmt.join(CollectionDocument, CollectionDocument.document_id == Document.id).where(
            CollectionDocument.collection_id == collection_id
        )
    stmt = stmt.order_by(desc(Document.created_at))
    docs = (await db.execute(stmt)).scalars().all()
    return [await _to_document_out(db, d) for d in docs]


@router.get("/{document_id}")
async def get_document_detail(
    document_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    doc = await get_owned_document(db, document_id, user.id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    pages = (
        (
            await db.execute(
                select(DocumentPage)
                .where(DocumentPage.document_id == doc.id)
                .order_by(DocumentPage.page_number)
            )
        )
        .scalars()
        .all()
    )
    sections = (
        (
            await db.execute(
                select(DocumentSection)
                .where(DocumentSection.document_id == doc.id)
                .order_by(DocumentSection.section_index)
            )
        )
        .scalars()
        .all()
    )
    out = await _to_document_out(db, doc)
    return {
        **out.model_dump(),
        "pages": [{"page_number": p.page_number, "text": p.text} for p in pages],
        "sections": [
            {
                "section_index": s.section_index,
                "title": s.title,
                "level": s.level,
                "page_start": s.page_start,
                "page_end": s.page_end,
            }
            for s in sections
        ],
    }


@router.patch("/{document_id}", response_model=DocumentOut)
async def update_document(
    document_id: str,
    body: DocumentUpdateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DocumentOut:
    doc = await get_owned_document(db, document_id, user.id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    if body.title is not None:
        doc.title = body.title.strip()
    if body.is_favorite is not None:
        doc.is_favorite = body.is_favorite
    await db.commit()
    await db.refresh(doc)
    return await _to_document_out(db, doc)


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    doc = await get_owned_document(db, document_id, user.id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    LocalPrivateStorage().delete_file(doc.storage_path)
    await db.delete(doc)
    await db.commit()
    return {"status": "deleted", "document_id": document_id}
