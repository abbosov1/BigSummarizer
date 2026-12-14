"""Pydantic request and response schemas for BigSummarizer REST API v1."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    created_at: datetime


class SettingsUpdateRequest(BaseModel):
    theme: str | None = None
    ui_language: str | None = None
    default_summary_mode: str | None = None
    default_summary_length: str | None = None
    default_output_language: str | None = None
    data_retention_days: int | None = Field(default=None, ge=1, le=3650)


class DocumentUrlImportRequest(BaseModel):
    url: str = Field(min_length=8, max_length=1024)
    title: str | None = None


class DocumentUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    is_favorite: bool | None = None


class SummaryCreateRequest(BaseModel):
    document_id: str
    mode: str = "standard"
    length: str = "medium"
    output_format: str = "structured"
    source_language: str = "auto"
    output_language: str = "original"
    focus_sections: list[str] = Field(default_factory=list)
    include_insights: bool = True
    include_citations: bool = True


class ExportRequest(BaseModel):
    summary_id: str
    format: str = Field(pattern="^(pdf|docx|txt|md|markdown)$")


class CollectionCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)


class CollectionAddDocRequest(BaseModel):
    document_id: str


class DemoSummarizeRequest(BaseModel):
    text: str = Field(min_length=40, max_length=15000)
    mode: str = "standard"
    length: str = "short"


class JobOut(BaseModel):
    id: str
    document_id: str | None
    summary_id: str | None
    job_type: str
    status: str
    current_stage: str
    stages: dict[str, str]
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class DocumentOut(BaseModel):
    id: str
    title: str
    original_filename: str
    file_type: str
    file_size_bytes: int
    detected_language: str
    page_count: int
    word_count: int
    status: str
    is_favorite: bool
    source_url: str | None
    created_at: datetime
    latest_summary_id: str | None = None


class SummaryOut(BaseModel):
    id: str
    document_id: str
    document_title: str
    mode: str
    length: str
    output_format: str
    output_language: str
    model_name: str
    overall_summary: str
    main_takeaways: list[str]
    section_summaries: list[dict[str, Any]]
    citations: list[dict[str, Any]]
    fact_check: dict[str, Any]
    created_at: datetime
