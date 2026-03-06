from __future__ import annotations

import logging
from typing import Any

from langgraph.graph import END, START, StateGraph

from backend.graphs.state_store import AgentState, now_iso
from backend.llm.gemini_client import GeminiLLMClient
from backend.tools.csv_store import load_inventory, safe_write_inventory
from backend.tools.inventory_tools import reserve_stock

logger = logging.getLogger(__name__)


def build_execute_graph() -> Any:
    llm = GeminiLLMClient()

    def llm_generate_actions(state: AgentState) -> AgentState:
        logger.info("execute_stage=llm_generate_actions job_id=%s", state.get("job_id"))
        mode = state.get("execution_mode", "dry_run")
        result = llm.execute(state.get("dispatch_plan", {}), mode)
        state["execution_actions"] = result.get("actions", [])
        state["_execution_status"] = result.get("status", "ready")
        return state

    def maybe_commit(state: AgentState) -> AgentState:
        logger.info("execute_stage=maybe_commit job_id=%s", state.get("job_id"))
        if state.get("execution_mode") != "commit":
            state["updated_inventory_preview"] = None
            return state

        inv = load_inventory()
        for pick in state.get("dispatch_plan", {}).get("pick_list", []):
            inv = reserve_stock(
                part_no=pick["part_no"],
                qty=int(pick["qty"]),
                location_id=pick["location_id"],
                inventory_df=inv,
            )
        backup = safe_write_inventory(inv)
        state["updated_inventory_preview"] = inv.head(20).to_dict(orient="records")
        state.setdefault("execution_actions", []).append(f"Inventory committed. Backup file: {backup.name}")
        state["_execution_status"] = "committed"
        return state

    def append_audit_log(state: AgentState) -> AgentState:
        logger.info("execute_stage=append_audit_log job_id=%s", state.get("job_id"))
        log_entry = {
            "timestamp": now_iso(),
            "stage": "execute",
            "mode": state.get("execution_mode", "dry_run"),
            "action_count": len(state.get("execution_actions", [])),
            "status": state.get("_execution_status", "ready"),
        }
        state.setdefault("audit_log", []).append(log_entry)
        return state

    graph = StateGraph(AgentState)
    graph.add_node("llm_generate_actions", llm_generate_actions)
    graph.add_node("maybe_commit", maybe_commit)
    graph.add_node("append_audit_log", append_audit_log)

    graph.add_edge(START, "llm_generate_actions")
    graph.add_edge("llm_generate_actions", "maybe_commit")
    graph.add_edge("maybe_commit", "append_audit_log")
    graph.add_edge("append_audit_log", END)

    return graph.compile()
