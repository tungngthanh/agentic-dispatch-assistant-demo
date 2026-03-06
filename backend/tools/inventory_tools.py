from __future__ import annotations

from typing import Any

import pandas as pd

from backend.tools.csv_store import load_inventory, load_locations, load_parts_master


def lookup_inventory(part_no: str) -> list[dict[str, Any]]:
    inv = load_inventory()
    loc = load_locations()
    rows = inv[inv["part_no"] == part_no].copy()
    if rows.empty:
        return []
    merged = rows.merge(loc, on="location_id", how="left")
    merged = merged.sort_values(by=["available", "on_hand"], ascending=False)
    return merged.to_dict(orient="records")


def find_substitutes(part_no: str) -> list[str]:
    parts = load_parts_master()
    hit = parts[parts["part_no"] == part_no]
    if hit.empty:
        return []
    text = str(hit.iloc[0].get("compatible_substitutes", "")).strip()
    if not text:
        return []
    return [item.strip() for item in text.split("|") if item.strip()]


def validate_parts_and_qty(items: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    part_set = set(load_parts_master()["part_no"].astype(str).tolist())

    for idx, item in enumerate(items):
        part_no = str(item.get("part_no", "")).strip()
        qty = item.get("qty")

        if part_no not in part_set:
            errors.append(f"items[{idx}] part_no '{part_no}' does not exist in parts_master.csv")

        if not isinstance(qty, int) or qty <= 0:
            errors.append(f"items[{idx}] qty '{qty}' is not a positive integer")

    return errors


def reserve_stock(part_no: str, qty: int, location_id: str, inventory_df: pd.DataFrame) -> pd.DataFrame:
    mask = (inventory_df["part_no"] == part_no) & (inventory_df["location_id"] == location_id)
    if not mask.any():
        raise ValueError(f"No inventory row for part_no={part_no}, location_id={location_id}")

    idx = inventory_df[mask].index[0]
    available = int(inventory_df.at[idx, "available"])
    if available < qty:
        raise ValueError(
            f"Insufficient available stock for {part_no} at {location_id}: available={available}, requested={qty}"
        )

    inventory_df.at[idx, "reserved"] = int(inventory_df.at[idx, "reserved"]) + qty
    inventory_df.at[idx, "available"] = available - qty
    return inventory_df
