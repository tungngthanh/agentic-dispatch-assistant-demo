from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backend.config import settings
from backend.llm.prompts import EXECUTION_PROMPT, EXTRACTION_PROMPT, PLANNING_PROMPT
from backend.llm.mock_client import MockLLMClient


class GeminiLLMClient:
    def __init__(self) -> None:
        self._mock = MockLLMClient()
        self._enabled = bool(settings.gemini_api_key) and settings.llm_mode == "gemini"

    def _generate_json(self, prompt: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not self._enabled:
            raise RuntimeError("Gemini mode requested but GEMINI_API_KEY is missing")

        try:
            import google.generativeai as genai
        except Exception as exc:
            raise RuntimeError("google-generativeai package unavailable") from exc

        genai.configure(api_key=settings.gemini_api_key)
        model = genai.GenerativeModel(settings.gemini_model)
        full_prompt = (
            f"{prompt}\n\n"
            "Return valid JSON object only, no markdown.\n"
            f"Input payload:\n{json.dumps(payload, ensure_ascii=False)}"
        )
        response = model.generate_content(full_prompt)
        text = (response.text or "{}").strip()
        if text.startswith("```"):
            text = text.strip("`")
            text = text.replace("json", "", 1).strip()
        return json.loads(text)

    def _generate_json_from_file(
        self, prompt: str, file_path: Path, payload: dict[str, Any]
    ) -> dict[str, Any]:
        if not self._enabled:
            raise RuntimeError("Gemini mode requested but GEMINI_API_KEY is missing")

        try:
            import google.generativeai as genai
        except Exception as exc:
            raise RuntimeError("google-generativeai package unavailable") from exc

        genai.configure(api_key=settings.gemini_api_key)
        model = genai.GenerativeModel(settings.gemini_model)
        uploaded = genai.upload_file(path=str(file_path))
        full_prompt = (
            "Read this document image/PDF (including handwritten and multilingual text), "
            "then extract the request as strict JSON.\n"
            f"{prompt}\n\n"
            "Return valid JSON object only, no markdown.\n"
            f"Extra context:\n{json.dumps(payload, ensure_ascii=False)}"
        )
        response = model.generate_content([full_prompt, uploaded])
        text = (response.text or "{}").strip()
        if text.startswith("```"):
            text = text.strip("`")
            text = text.replace("json", "", 1).strip()
        return json.loads(text)

    def extract(self, ocr_text: str) -> dict[str, Any]:
        if not self._enabled:
            return self._mock.extract(ocr_text)
        return self._generate_json(EXTRACTION_PROMPT, {"ocr_text": ocr_text})

    def extract_from_document(self, doc_path: str, fallback_text: str = "") -> dict[str, Any]:
        path = Path(doc_path)
        if not self._enabled:
            return self._mock.extract(fallback_text or path.name)
        payload = {"fallback_ocr_text": fallback_text, "source_file": path.name}
        return self._generate_json_from_file(EXTRACTION_PROMPT, path, payload)

    def plan(
        self,
        extracted_request: dict[str, Any],
        inventory_candidates: dict[str, list[dict[str, Any]]],
        substitutions: dict[str, list[str]],
        policy_context: dict[str, Any],
    ) -> dict[str, Any]:
        if not self._enabled:
            return self._mock.plan(
                extracted_request, inventory_candidates, substitutions, policy_context
            )
        payload = {
            "extracted_request": extracted_request,
            "inventory_candidates": inventory_candidates,
            "substitutions": substitutions,
            "policy_context": policy_context,
        }
        return self._generate_json(PLANNING_PROMPT, payload)

    def execute(self, dispatch_plan: dict[str, Any], mode: str) -> dict[str, Any]:
        if not self._enabled:
            return self._mock.execute(dispatch_plan, mode)
        return self._generate_json(EXECUTION_PROMPT, {"dispatch_plan": dispatch_plan, "mode": mode})
