"""Lok Sabha 50% seat expansion rule under the 2026 legal framework.

PROVISIONAL SIMULATION — Final seat allocation is determined by the Delimitation Commission.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import yaml
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
SEATS_CONFIG_PATH = REPO_ROOT / "config" / "seats_india.yaml"
PROVISIONAL_NOTICE = (
    "PROVISIONAL SIMULATION — NOT OFFICIAL DELIMITATION COMMISSION BOUNDARIES OR ALLOCATION"
)


def compute_expanded_seats(existing_seats: int) -> int:
    """Increase existing Lok Sabha seats by 50%, rounding half up (e.g., 21 -> 32, 2 -> 3)."""
    if existing_seats < 1 or int(existing_seats) != existing_seats:
        raise ValueError(f"existing_seats must be a positive integer, got {existing_seats!r}")
    expanded = (Decimal(int(existing_seats)) * Decimal("1.5")).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    return int(expanded)


def load_seats_config(config_path: Path = SEATS_CONFIG_PATH) -> list[dict]:
    with open(config_path, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return data["entities"]


def build_seat_allocation_table(config_path: Path = SEATS_CONFIG_PATH) -> pd.DataFrame:
    rows = []
    for entry in load_seats_config(config_path):
        existing = int(entry["existing_seats"])
        expanded = compute_expanded_seats(existing)
        rows.append(
            {
                "slug": entry["slug"],
                "state_ut": entry["name"],
                "eci_state_name": entry["eci_name"],
                "eci_state_code": entry["eci_code"],
                "census_2011_state_code": str(entry["census_2011_state_code"]),
                "entity_type": entry["entity_type"],
                "has_assembly": bool(entry["has_assembly"]),
                "existing_seats": existing,
                "expanded_seats": expanded,
                "seat_gain": expanded - existing,
                "simulation_status": "PROVISIONAL_SIMULATION",
            }
        )
    return pd.DataFrame(rows)


def main() -> None:
    df = build_seat_allocation_table()
    out = REPO_ROOT / "data" / "processed" / "india_seat_allocation.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    st = df[df["entity_type"] == "state"]
    ut = df[df["entity_type"] == "ut"]
    print(f"{PROVISIONAL_NOTICE}")
    print(
        f"Existing: {st['existing_seats'].sum()} States + {ut['existing_seats'].sum()} UTs "
        f"= {df['existing_seats'].sum()}"
    )
    print(
        f"Expanded: {st['expanded_seats'].sum()} States + {ut['expanded_seats'].sum()} UTs "
        f"= {df['expanded_seats'].sum()}"
    )
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
