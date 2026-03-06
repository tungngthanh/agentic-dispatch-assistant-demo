from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


load_dotenv()


@dataclass(frozen=True)
class Settings:
    llm_mode: str = os.getenv("LLM_MODE", "mock").strip().lower()
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-1.5-flash").strip()
    print(llm_mode)
    repo_root: Path = Path(__file__).resolve().parents[1]

    @property
    def state_dir(self) -> Path:
        return self.repo_root / "data" / "state"

    @property
    def db_dir(self) -> Path:
        return self.repo_root / "data" / "db"


settings = Settings()
