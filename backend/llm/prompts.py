EXTRACTION_PROMPT = """
You are an extraction agent.
Given OCR text, return strict JSON only with fields:
{
  "request_id": str,
  "requester": str,
  "site": str,
  "priority": "normal"|"urgent",
  "items": [{"part_no": str, "qty": int}],
  "notes": str,
  "qa_release_code": str|null
}
""".strip()

PLANNING_PROMPT = """
You are a dispatch planner.
Input includes extracted_request, inventory candidates, substitutions, and policies.
Return JSON only:
{
  "pick_list": [{"part_no": str, "qty": int, "location_id": str}],
  "substitutions": [{"original_part_no": str, "substitute_part_no": str, "qty": int, "reason": str}],
  "approvals_required": [str],
  "warnings": [str]
}
""".strip()

EXECUTION_PROMPT = """
You are an execution orchestrator.
Given a dispatch_plan, produce action strings in operation order.
Return JSON only:
{"actions": [str, ...], "status": "ready"|"committed"}
""".strip()
