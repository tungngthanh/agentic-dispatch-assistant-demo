from __future__ import annotations

from typing import Any

from backend.tools.csv_store import load_policies_text


def check_policy(request: dict[str, Any], plan: dict[str, Any]) -> dict[str, Any]:
    _ = load_policies_text()

    approvals = list(plan.get("approvals_required", []))
    warnings = list(plan.get("warnings", []))

    if request.get("priority") == "urgent":
        for item in request.get("items", []):
            if int(item.get("qty", 0)) > 20:
                msg = "Supervisor approval required for urgent dispatch item qty > 20."
                if msg not in approvals:
                    approvals.append(msg)

    if not request.get("qa_release_code"):
        msg = "QA release code missing for finished goods dispatch."
        if msg not in approvals:
            approvals.append(msg)

    requested_totals: dict[str, int] = {
        item["part_no"]: int(item["qty"]) for item in request.get("items", [])
    }
    planned_totals: dict[str, int] = {}
    for pick in plan.get("pick_list", []):
        planned_totals[pick["part_no"]] = planned_totals.get(pick["part_no"], 0) + int(pick["qty"])

    for part_no, req_qty in requested_totals.items():
        planned_qty = 0
        planned_qty += planned_totals.get(part_no, 0)
        for sub in plan.get("substitutions", []):
            if sub.get("original_part_no") == part_no:
                planned_qty += int(sub.get("qty", 0))

        if planned_qty < req_qty:
            warnings.append(
                f"Policy check: planned qty for {part_no} is {planned_qty}, requested {req_qty}."
            )

    return {"approvals_required": approvals, "warnings": warnings}


def parse_policy_context() -> dict[str, Any]:
    text = load_policies_text().lower()
    return {
        "requires_supervisor_for_urgent_over_20": "urgent dispatch" in text,
        "same_day_cutoff": "17:00" if "17:00" in text else "unknown",
        "needs_qa_release": "qa release code" in text,
        "insufficient_stock_rule": "propose substitutes" in text,
    }
