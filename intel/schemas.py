"""Pydantic v2 schema：与模型字段一一对应（校验输入/输出）。"""
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class IntelItemIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=False)

    org_id: str
    site_id: str | None = None
    source_id: str | None = None
    raw_page_id: str | None = None
    title: str | None = Field(default=None, max_length=300)
    publisher: str | None = Field(default=None, max_length=200)
    published_at: date | None = None
    source_url: str = Field(min_length=1, max_length=1000)
    body_text: str | None = None
    body_sentences: list[dict[str, Any]] | None = None
    body_sha256: str | None = Field(default=None, max_length=64)
    simhash: int | None = None
    dup_group_id: str | None = None
    is_primary: bool = False
    item_type: str = "other"
    summary: str | None = Field(default=None, max_length=150)
    applicable_to: str | None = Field(default=None, max_length=300)
    key_conditions: list[dict[str, Any]] | None = None
    deadline: date | None = None
    deadline_source_text: str | None = Field(default=None, max_length=300)
    status: str = "extracted"
    discard_reason: str | None = Field(default=None, max_length=300)


class IntelItemOut(IntelItemIn):
    id: str
    created_at: datetime | None = None
    updated_at: datetime | None = None
    deleted_at: datetime | None = None


class IntelTagIn(BaseModel):
    org_id: str
    code: str = Field(max_length=64)
    name: str = Field(max_length=100)
    dimension: str
    parent_id: str | None = None
    crm_tag_code: str | None = Field(default=None, max_length=64)


class IntelItemTagIn(BaseModel):
    org_id: str
    item_id: str
    tag_id: str
    source: str = "ai"
    confidence: float | None = Field(default=None, ge=0, le=1)


class IntelItemMatchIn(BaseModel):
    org_id: str
    item_id: str
    member_company_id: str
    score: int | None = Field(default=None, ge=0, le=100)
    matched_tags: list[dict[str, Any]] | None = None
    manager_id: str | None = None
    status: str = "suggested"
    removed_reason: str | None = Field(default=None, max_length=300)
