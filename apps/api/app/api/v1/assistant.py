"""RAG AI Assistant & Multi-Document Comparison endpoints (/api/v1/assistant, /api/v1/documents/compare)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.embeddings.embedder import HashEmbedder
from ai.rag.assistant import RetrievedChunk, answer_grounded_question, compare_documents
from app.core.database import get_db
from app.models.tables import (
    Conversation,
    Document,
    DocumentChunkModel,
    DocumentPage,
    Message,
    User,
)
from app.security.auth import get_current_user

router = APIRouter(tags=["assistant"])


class AssistantChatRequest(BaseModel):
    document_ids: list[str] = Field(min_length=1, max_length=20)
    question: str = Field(min_length=3, max_length=2000)
    conversation_id: str | None = None


class CompareDocumentsRequest(BaseModel):
    document_ids: list[str] = Field(min_length=2, max_length=10)


@router.post("/assistant/chat")
async def assistant_chat(
    body: AssistantChatRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    # Enforce strict user-level ownership on every requested document
    owned_docs = (
        (
            await db.execute(
                select(Document).where(
                    Document.id.in_(body.document_ids),
                    Document.user_id == user.id,
                )
            )
        )
        .scalars()
        .all()
    )
    if len(owned_docs) != len(set(body.document_ids)):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more requested documents were not found",
        )
    title_map = {d.id: d.title for d in owned_docs}

    # Retrieve top candidate chunks using pgvector cosine distance
    embedder = HashEmbedder(dimension=384)
    query_vec = embedder.embed([body.question])[0]

    distance_expr = DocumentChunkModel.embedding.cosine_distance(query_vec).label("dist")
    rows = (
        await db.execute(
            select(DocumentChunkModel, distance_expr)
            .where(
                DocumentChunkModel.document_id.in_(list(title_map.keys())),
                DocumentChunkModel.user_id == user.id,
                DocumentChunkModel.embedding.is_not(None),
            )
            .order_by(distance_expr)
            .limit(12)
        )
    ).all()

    candidates = [
        RetrievedChunk(
            document_id=chunk.document_id,
            document_title=title_map.get(chunk.document_id, "Document"),
            section_title=chunk.section_title,
            page_start=chunk.page_start,
            page_end=chunk.page_end,
            text=chunk.text,
            vector_score=max(0.0, 1.0 - float(dist)),
        )
        for chunk, dist in rows
    ]

    rag_res = answer_grounded_question(body.question, candidates)

    # Persist conversation & messages
    conv: Conversation | None = None
    if body.conversation_id:
        conv = (
            await db.execute(
                select(Conversation).where(
                    Conversation.id == body.conversation_id,
                    Conversation.user_id == user.id,
                )
            )
        ).scalar_one_or_none()

    if conv is None:
        conv = Conversation(
            user_id=user.id,
            title=body.question[:80],
            document_ids=list(title_map.keys()),
        )
        db.add(conv)
        await db.flush()

    db.add(Message(conversation_id=conv.id, role="user", content=body.question, sources=[]))
    db.add(
        Message(
            conversation_id=conv.id,
            role="assistant",
            content=rag_res.answer,
            sources=rag_res.sources,
        )
    )
    await db.commit()

    return {
        "conversation_id": conv.id,
        "answer": rag_res.answer,
        "grounded": rag_res.grounded,
        "sources": rag_res.sources,
        "injection_attempts_blocked": rag_res.injection_attempts_blocked,
    }


@router.get("/assistant/conversations")
async def list_conversations(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = (
        (
            await db.execute(
                select(Conversation)
                .where(Conversation.user_id == user.id)
                .order_by(desc(Conversation.created_at))
                .limit(30)
            )
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": c.id,
            "title": c.title,
            "document_ids": c.document_ids,
            "created_at": c.created_at,
        }
        for c in rows
    ]


@router.post("/documents/compare")
async def compare_user_documents(
    body: CompareDocumentsRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    owned_docs = (
        (
            await db.execute(
                select(Document).where(
                    Document.id.in_(body.document_ids),
                    Document.user_id == user.id,
                )
            )
        )
        .scalars()
        .all()
    )
    if len(owned_docs) < 2 or len(owned_docs) != len(set(body.document_ids)):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="At least two owned documents are required for comparison",
        )

    payload: list[dict[str, str]] = []
    for doc in owned_docs:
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
        full_text = "\n".join(p.text for p in pages)
        payload.append({"id": doc.id, "title": doc.title, "text": full_text})

    report = compare_documents(payload)
    return report.to_dict()
