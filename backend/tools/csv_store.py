from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from backend.config import settings


def _db_path(filename: str) -> Path:
    return settings.db_dir / filename


def load_parts_master() -> pd.DataFrame:
    return pd.read_csv(_db_path("parts_master.csv"))


def load_inventory() -> pd.DataFrame:
    return pd.read_csv(_db_path("inventory.csv"))


def load_locations() -> pd.DataFrame:
    return pd.read_csv(_db_path("locations.csv"))


def load_policies_text() -> str:
    return _db_path("policies.md").read_text(encoding="utf-8")


def safe_write_inventory(inventory_df: pd.DataFrame) -> Path:
    inv_path = _db_path("inventory.csv")
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    backup_path = inv_path.with_name(f"inventory.backup.{ts}.csv")
    shutil.copy2(inv_path, backup_path)
    inventory_df.to_csv(inv_path, index=False)
    return backup_path
