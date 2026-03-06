# Agentic AI Take-Home Demo

Local, runnable demo for staged agent workflow: `extract -> plan -> execute` with FastAPI, LangGraph, CSV-backed data, and Streamlit UI.

## Features
- 3 stage APIs:
  - `POST /extract`
  - `POST /plan`
  - `POST /execute`
- LangGraph state orchestration with persisted `job_id` state at `./data/state/{job_id}.json`
- LLM modes:
  - `LLM_MODE=mock` (offline deterministic demo)
  - `LLM_MODE=gemini` (real Gemini API if key provided)
- PDF/TXT input behavior:
  - `.txt`: read directly (fixture mode)
  - `.pdf`: extract text via LLM
  - scanned/no-text PDF: returns simulated OCR placeholder text
  - `.png/.jpg/.jpeg`: supported with simulated OCR placeholder text (offline demo mode)
  - when `LLM_MODE=gemini`, scanned PDFs and images are sent to Gemini multimodal for direct extraction
- Validation:
  - part number exists in `parts_master.csv`
  - qty is positive integer
  - failures set `needs_review=true` and return `validation_errors`
- Commit mode inventory updates with backup file for safe writes

## Project Structure
```text
repo/
  backend/
    app.py
    schemas.py
    config.py
    graphs/
      extract_graph.py
      plan_graph.py
      execute_graph.py
      state_store.py
    tools/
      inventory_tools.py
      policy_tools.py
      csv_store.py
    llm/
      gemini_client.py
      mock_client.py
      prompts.py
  ui/
    streamlit_app.py
  data/
    db/
      parts_master.csv
      inventory.csv
      locations.csv
      policies.md
    slips/
      slip_001.txt
      slip_002.txt
    state/
      .gitkeep
  README.md
  requirements.txt
```

## Setup
```bash
python -m venv .venv
source .venv/bin/activate  # macOS/Linux
pip install -r requirements.txt
```

Create environment settings (optional `.env`):
```bash
LLM_MODE=mock
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
```

## Run Backend
```bash
uvicorn backend.app:app --reload --port 8000
```

## Run UI
In a second terminal:
```bash
streamlit run ui/streamlit_app.py
```

## Demo Script (Exact Clicks)
1. Put slip path in textbox (default: `./data/slips/slip_001.txt`).
2. Click `Extract` and observe `job_id` + `extracted_request`.
3. Click `Plan` and observe `dispatch_plan`.
4. Click `Execute` in `dry_run` mode and observe `actions`.

## API Contracts
### `POST /extract`
Input:
```json
{"doc_path": "./data/slips/slip_001.txt"}
```
Output:
```json
{
  "job_id": "job_xxx",
  "ocr_text": "...",
  "extracted_request": {},
  "confidence": 0.88,
  "validation_errors": [],
  "needs_review": false
}
```

### `POST /plan`
Input:
```json
{"job_id": "job_xxx"}
```
Output:
```json
{
  "job_id": "job_xxx",
  "dispatch_plan": {
    "pick_list": [],
    "substitutions": [],
    "approvals_required": [],
    "warnings": []
  }
}
```

### `POST /execute`
Input:
```json
{"job_id": "job_xxx", "mode": "dry_run"}
```
Output:
```json
{
  "job_id": "job_xxx",
  "actions": [],
  "status": "ready",
  "updated_inventory_preview": null
}
```

In `mode="commit"`, inventory is updated and backup is written as `data/db/inventory.backup.<timestamp>.csv`.

## Notes on On-Prem
Gemini integration is isolated behind the same client interface as mock mode. For on-prem deployment, replace Gemini calls in `backend/llm/gemini_client.py` with your internal LLM endpoint while keeping the same method signatures (`extract`, `plan`, `execute`).

## Optional Enhancements
- Add real OCR engine integration (Tesseract or enterprise OCR service).
- Add auth, role-based approvals, and richer audit reporting.
- Add integration tests for all API stages.
