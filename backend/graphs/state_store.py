from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TypedDict
from uuid import uuid4

from backend.config import settings


class AgentState(TypedDict, total=False):
    job_id: str
    doc_path: str
    ocr_text: str
    extracted_request: dict[str, Any]
    confidence: float
    validation_errors: list[str]
    needs_review: bool
    inventory_snapshot: dict[str, Any]
    dispatch_plan: dict[str, Any]
    execution_actions: list[str]
    execution_mode: str
    audit_log: list[dict[str, Any]]
    timestamps: dict[str, str]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_job_id() -> str:
    return f"job_{uuid4().hex[:12]}"


def _state_path(job_id: str) -> Path:
    return settings.state_dir / f"{job_id}.json"


def init_state(doc_path: str) -> AgentState:
    job_id = new_job_id()
    state: AgentState = {
        "job_id": job_id,
        "doc_path": doc_path,
        "ocr_text": "",
        "extracted_request": {},
        "confidence": 0.0,
        "validation_errors": [],
        "needs_review": False,
        "inventory_snapshot": {},
        "dispatch_plan": {},
        "execution_actions": [],
        "audit_log": [],
        "timestamps": {"created_at": now_iso(), "updated_at": now_iso()},
    }
    return state


def save_state(state: AgentState) -> None:
    settings.state_dir.mkdir(parents=True, exist_ok=True)
    ts = state.get("timestamps", {})
    ts["updated_at"] = now_iso()
    state["timestamps"] = ts
    path = _state_path(state["job_id"])
    path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def load_state(job_id: str) -> AgentState:
    path = _state_path(job_id)
    if not path.exists():
        raise FileNotFoundError(f"State not found for job_id={job_id}")
    return json.loads(path.read_text(encoding="utf-8"))
