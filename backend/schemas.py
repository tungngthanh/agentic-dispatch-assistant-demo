from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ExtractRequest(BaseModel):
    doc_path: str = Field(..., description="Path to .txt or .pdf on server")


class ExtractResponse(BaseModel):
    job_id: str
    ocr_text: str
    extracted_request: dict[str, Any]
    confidence: float
    validation_errors: list[str]
    needs_review: bool


class PlanRequest(BaseModel):
    job_id: str


class PlanResponse(BaseModel):
    job_id: str
    dispatch_plan: dict[str, Any]


class ExecuteRequest(BaseModel):
    job_id: str
    mode: Literal["dry_run", "commit"] = "dry_run"


class ExecuteResponse(BaseModel):
    job_id: str
    actions: list[str]
    status: str
    updated_inventory_preview: list[dict[str, Any]] | None = None
