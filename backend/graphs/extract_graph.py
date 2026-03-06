from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from langgraph.graph import END, START, StateGraph

from backend.config import settings
from backend.graphs.state_store import AgentState
from backend.llm.gemini_client import GeminiLLMClient
from backend.tools.inventory_tools import validate_parts_and_qty

logger = logging.getLogger(__name__)


def _resolve_doc_path(doc_path: str) -> Path:
    path = Path(doc_path)
    if not path.is_absolute():
        path = settings.repo_root / doc_path
    return path


def _read_doc_text(doc_path: str) -> str:
    path = _resolve_doc_path(doc_path)
    if not path.exists():
        raise FileNotFoundError(f"Document not found: {path}")

    if path.suffix.lower() == ".txt":
        return path.read_text(encoding="utf-8")

    suffix = path.suffix.lower()

    if suffix == ".pdf":
        try:
            import fitz  # type: ignore

            text_parts: list[str] = []
            with fitz.open(path) as doc:
                for page in doc:
                    text_parts.append(page.get_text("text"))
            text = "\n".join(text_parts).strip()
            return text if text else "SCANNED_PDF_NO_TEXT"
        except Exception:
            return "SCANNED_PDF_NO_TEXT"

    if suffix in {".png", ".jpg", ".jpeg"}:
        # Keep demo runnable offline: images use simulated OCR output.
        return (
            "SCANNED_IMAGE_NO_OCR | Simulated OCR output from image file. "
            f"source={path.name}"
        )

    raise ValueError("Unsupported file extension. Use .txt, .pdf, .png, .jpg, or .jpeg")


def build_extract_graph() -> Any:
    llm = GeminiLLMClient()

    def load_pdf_text(state: AgentState) -> AgentState:
        logger.info("extract_stage=load_pdf_text job_id=%s", state.get("job_id"))
        state["ocr_text"] = _read_doc_text(state["doc_path"])
        return state

    def simulate_ocr(state: AgentState) -> AgentState:
        logger.info("extract_stage=simulate_ocr job_id=%s", state.get("job_id"))
        if state.get("ocr_text") == "SCANNED_PDF_NO_TEXT":
            state["ocr_text"] = (
                "SCANNED_PDF_NO_TEXT | USE LLM-based OCR"
            )
        return state

    def llm_extract(state: AgentState) -> AgentState:
        logger.info("extract_stage=llm_extract job_id=%s", state.get("job_id"))
        ocr_text = state.get("ocr_text", "")
        doc_abs_path = _resolve_doc_path(state["doc_path"])
        suffix = doc_abs_path.suffix.lower()
        should_use_vision = (
            settings.llm_mode == "gemini"
            and suffix in {".pdf", ".png", ".jpg", ".jpeg"}
            and ("SCANNED_" in ocr_text or suffix in {".png", ".jpg", ".jpeg"})
        )
        if should_use_vision:
            extracted = llm.extract_from_document(str(doc_abs_path), fallback_text=ocr_text)
        else:
            extracted = llm.extract(ocr_text)
        state["extracted_request"] = extracted
        state["confidence"] = 0.88 if settings.llm_mode == "mock" else 0.78
        return state

    def validate(state: AgentState) -> AgentState:
        logger.info("extract_stage=validate job_id=%s", state.get("job_id"))
        req = state.get("extracted_request", {})
        items = req.get("items", []) if isinstance(req, dict) else []
        errors = validate_parts_and_qty(items)
        state["validation_errors"] = errors
        state["needs_review"] = len(errors) > 0
        return state

    graph = StateGraph(AgentState)
    graph.add_node("load_pdf_text", load_pdf_text)
    graph.add_node("simulate_ocr", simulate_ocr)
    graph.add_node("llm_extract", llm_extract)
    graph.add_node("validate", validate)

    graph.add_edge(START, "load_pdf_text")
    graph.add_edge("load_pdf_text", "simulate_ocr")
    graph.add_edge("simulate_ocr", "llm_extract")
    graph.add_edge("llm_extract", "validate")
    graph.add_edge("validate", END)

    return graph.compile()
