from __future__ import annotations

import re
from typing import Any


class MockLLMClient:
    def extract(self, ocr_text: str) -> dict[str, Any]:
        part_matches = re.findall(r"P-\d{4}", ocr_text.upper())
        first_part = part_matches[0] if part_matches else "P-1001"
        qty_match = re.search(r"qty\s*[:=]?\s*(\d+)", ocr_text.lower())
        qty = int(qty_match.group(1)) if qty_match else 12
        priority = "urgent" if "urgent" in ocr_text.lower() or "加急" in ocr_text else "normal"
        qa_code = None
        qa_match = re.search(r"QA[-_ ]?([A-Z0-9]{3,})", ocr_text.upper())
        if qa_match:
            qa_code = f"QA-{qa_match.group(1)}"

        return {
            "request_id": "REQ-MOCK-001",
            "requester": "Alex Tan",
            "site": "SG-DC1",
            "priority": priority,
            "items": [{"part_no": first_part, "qty": qty}],
            "notes": "Derived in mock mode from OCR fixture.",
            "qa_release_code": qa_code,
        }

    def plan(
        self,
        extracted_request: dict[str, Any],
        inventory_candidates: dict[str, list[dict[str, Any]]],
        substitutions: dict[str, list[str]],
        policy_context: dict[str, Any],
    ) -> dict[str, Any]:
        pick_list: list[dict[str, Any]] = []
        substitutions_out: list[dict[str, Any]] = []
        approvals: list[str] = []
        warnings: list[str] = []

        for item in extracted_request.get("items", []):
            part_no = item["part_no"]
            qty = int(item["qty"])
            candidates = inventory_candidates.get(part_no, [])
            if candidates and int(candidates[0]["available"]) >= qty:
                pick_list.append(
                    {"part_no": part_no, "qty": qty, "location_id": candidates[0]["location_id"]}
                )
            else:
                available = int(candidates[0]["available"]) if candidates else 0
                if available > 0 and candidates:
                    pick_list.append(
                        {
                            "part_no": part_no,
                            "qty": available,
                            "location_id": candidates[0]["location_id"],
                        }
                    )
                remaining = max(qty - available, 0)
                subs = substitutions.get(part_no, [])
                if remaining > 0 and subs:
                    sub_part = subs[0]
                    sub_candidates = inventory_candidates.get(sub_part, [])
                    if sub_candidates:
                        substitutions_out.append(
                            {
                                "original_part_no": part_no,
                                "substitute_part_no": sub_part,
                                "qty": remaining,
                                "reason": "Primary part insufficient; using first compatible substitute.",
                            }
                        )
                        pick_list.append(
                            {
                                "part_no": sub_part,
                                "qty": remaining,
                                "location_id": sub_candidates[0]["location_id"],
                            }
                        )
                    else:
                        warnings.append(f"No inventory found for substitute {sub_part}.")
                elif remaining > 0:
                    warnings.append(f"Insufficient stock for {part_no}, shortage={remaining}.")

        if extracted_request.get("priority") == "urgent":
            for item in extracted_request.get("items", []):
                if int(item["qty"]) > 20:
                    approvals.append("Supervisor approval required for urgent qty > 20.")
                    break

        if policy_context.get("needs_qa_release") and not extracted_request.get("qa_release_code"):
            approvals.append("QA release code missing for finished goods dispatch.")

        return {
            "pick_list": pick_list,
            "substitutions": substitutions_out,
            "approvals_required": approvals,
            "warnings": warnings,
        }

    def execute(self, dispatch_plan: dict[str, Any], mode: str) -> dict[str, Any]:
        actions: list[str] = [
            "Create dispatch ticket in WMS.",
            "Print pick list and hand over to warehouse operator.",
        ]
        for pick in dispatch_plan.get("pick_list", []):
            actions.append(
                f"Reserve {pick['qty']} of {pick['part_no']} at {pick['location_id']}."
            )
        if dispatch_plan.get("approvals_required"):
            actions.append("Collect approvals before shipment release.")
        actions.append("Notify requester with ETA and tracking reference.")

        status = "committed" if mode == "commit" else "ready"
        return {"actions": actions[:6], "status": status}
