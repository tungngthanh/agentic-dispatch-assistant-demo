from __future__ import annotations

import logging
from typing import Any

from langgraph.graph import END, START, StateGraph

from backend.config import settings
from backend.graphs.state_store import AgentState
from backend.llm.gemini_client import GeminiLLMClient
from backend.tools.inventory_tools import find_substitutes, lookup_inventory
from backend.tools.policy_tools import check_policy, parse_policy_context

logger = logging.getLogger(__name__)


def build_plan_graph() -> Any:
    llm = GeminiLLMClient()

    def load_csv_db(state: AgentState) -> AgentState:
        logger.info("plan_stage=load_csv_db job_id=%s", state.get("job_id"))
        request = state.get("extracted_request", {})
        items = request.get("items", []) if isinstance(request, dict) else []

        inv_candidates: dict[str, list[dict[str, Any]]] = {}
        subs: dict[str, list[str]] = {}

        for item in items:
            part_no = item["part_no"]
            inv_candidates[part_no] = lookup_inventory(part_no)
            subs[part_no] = find_substitutes(part_no)
            for sub in subs[part_no]:
                inv_candidates[sub] = lookup_inventory(sub)

        state["inventory_snapshot"] = {
            "inventory_candidates": inv_candidates,
            "substitutions": subs,
            "policy_context": parse_policy_context(),
        }
        return state

    def llm_plan(state: AgentState) -> AgentState:
        logger.info("plan_stage=llm_plan job_id=%s", state.get("job_id"))
        snapshot = state.get("inventory_snapshot", {})
        plan = llm.plan(
            extracted_request=state.get("extracted_request", {}),
            inventory_candidates=snapshot.get("inventory_candidates", {}),
            substitutions=snapshot.get("substitutions", {}),
            policy_context=snapshot.get("policy_context", {}),
        )
        state["dispatch_plan"] = plan
        return state

    def verify_plan(state: AgentState) -> AgentState:
        logger.info("plan_stage=verify_plan job_id=%s", state.get("job_id"))
        request = state.get("extracted_request", {})
        plan = state.get("dispatch_plan", {})
        policy_result = check_policy(request, plan)
        plan["approvals_required"] = policy_result["approvals_required"]
        plan["warnings"] = policy_result["warnings"]

        if state.get("needs_review"):
            plan.setdefault("warnings", []).append(
                "Source extraction has validation errors; manual review recommended."
            )

        # qty coverage sanity check
        requested = {
            item["part_no"]: int(item["qty"]) for item in request.get("items", [])
        }
        coverage: dict[str, int] = {}
        for pick in plan.get("pick_list", []):
            part_no = pick["part_no"]
            coverage[part_no] = coverage.get(part_no, 0) + int(pick["qty"])
        for sub in plan.get("substitutions", []):
            orig = sub.get("original_part_no")
            coverage[orig] = coverage.get(orig, 0) + int(sub.get("qty", 0))

        for part_no, qty in requested.items():
            if coverage.get(part_no, 0) < qty:
                plan.setdefault("warnings", []).append(
                    f"Coverage shortfall for {part_no}: planned={coverage.get(part_no, 0)} requested={qty}"
                )

        state["dispatch_plan"] = plan
        return state

    graph = StateGraph(AgentState)
    graph.add_node("load_csv_db", load_csv_db)
    graph.add_node("llm_plan", llm_plan)
    graph.add_node("verify_plan", verify_plan)

    graph.add_edge(START, "load_csv_db")
    graph.add_edge("load_csv_db", "llm_plan")
    graph.add_edge("llm_plan", "verify_plan")
    graph.add_edge("verify_plan", END)

    return graph.compile()
