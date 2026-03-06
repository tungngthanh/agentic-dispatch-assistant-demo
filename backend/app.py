from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException

from backend.graphs.execute_graph import build_execute_graph
from backend.graphs.extract_graph import build_extract_graph
from backend.graphs.plan_graph import build_plan_graph
from backend.graphs.state_store import AgentState, init_state, load_state, save_state
from backend.schemas import (
    ExecuteRequest,
    ExecuteResponse,
    ExtractRequest,
    ExtractResponse,
    PlanRequest,
    PlanResponse,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("agentic_demo")

app = FastAPI(title="Agentic AI Dispatch Demo", version="1.0.0")
extract_graph = build_extract_graph()
plan_graph = build_plan_graph()
execute_graph = build_execute_graph()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/extract", response_model=ExtractResponse)
def extract(payload: ExtractRequest) -> Any:
    try:
        state = init_state(payload.doc_path)
        logger.info("stage=extract event=start job_id=%s", state["job_id"])
        state = extract_graph.invoke(state)
        save_state(state)
        logger.info("stage=extract event=done job_id=%s", state["job_id"])
        return {
            "job_id": state["job_id"],
            "ocr_text": state.get("ocr_text", ""),
            "extracted_request": state.get("extracted_request", {}),
            "confidence": float(state.get("confidence", 0.0)),
            "validation_errors": state.get("validation_errors", []),
            "needs_review": bool(state.get("needs_review", False)),
        }
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("stage=extract event=error")
        raise HTTPException(status_code=500, detail=f"extract failed: {exc}") from exc


@app.post("/plan", response_model=PlanResponse)
def plan(payload: PlanRequest) -> Any:
    try:
        state = load_state(payload.job_id)
        logger.info("stage=plan event=start job_id=%s", payload.job_id)
        state = plan_graph.invoke(state)
        save_state(state)
        logger.info("stage=plan event=done job_id=%s", payload.job_id)
        return {"job_id": payload.job_id, "dispatch_plan": state.get("dispatch_plan", {})}
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("stage=plan event=error job_id=%s", payload.job_id)
        raise HTTPException(status_code=500, detail=f"plan failed: {exc}") from exc


@app.post("/execute", response_model=ExecuteResponse)
def execute(payload: ExecuteRequest) -> Any:
    try:
        state: AgentState = load_state(payload.job_id)
        state["execution_mode"] = payload.mode
        logger.info(
            "stage=execute event=start job_id=%s mode=%s", payload.job_id, payload.mode
        )
        state = execute_graph.invoke(state)
        save_state(state)
        logger.info("stage=execute event=done job_id=%s", payload.job_id)

        return {
            "job_id": payload.job_id,
            "actions": state.get("execution_actions", []),
            "status": state.get("_execution_status", "ready"),
            "updated_inventory_preview": state.get("updated_inventory_preview"),
        }
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("stage=execute event=error job_id=%s", payload.job_id)
        raise HTTPException(status_code=500, detail=f"execute failed: {exc}") from exc
