"""Provisional SC/ST reserved Lok Sabha seat counts from Census 2011.

Explicit assumption: proportional allocation rounded to nearest whole seat (ROUND_HALF_UP),
capped so SC + ST <= total expanded seats. Final reservation is determined solely by the
Delimitation Commission under Article 330 of the Constitution.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import pandas as pd

METHOD_NOTE = (
    "PROVISIONAL ASSUMPTION: proportional to Census 2011 SC/ST population share "
    "within each State/UT (ROUND_HALF_UP). Final reserved seats are determined by the Delimitation Commission."
)


def _rhu(val: float) -> int:
    return int(Decimal(str(val)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def compute_sc_st_seats(total_seats: int, pop_total: int, pop_sc: int, pop_st: int) -> dict:
    if pop_total <= 0:
        return {"sc_expected": 0.0, "st_expected": 0.0, "sc_seats_provisional": 0, "st_seats_provisional": 0, "gen_seats_provisional": total_seats}
    sc_exp = total_seats * (pop_sc / pop_total)
    st_exp = total_seats * (pop_st / pop_total)
    sc_seats = min(_rhu(sc_exp), total_seats)
    st_seats = min(_rhu(st_exp), total_seats - sc_seats)
    return {
        "sc_expected": round(sc_exp, 3),
        "st_expected": round(st_exp, 3),
        "sc_seats_provisional": sc_seats,
        "st_seats_provisional": st_seats,
        "gen_seats_provisional": total_seats - sc_seats - st_seats,
    }


def build_national_reservation_table(state_pop_df: pd.DataFrame, out_path: Path) -> pd.DataFrame:
    rows = []
    for _, r in state_pop_df.iterrows():
        res = compute_sc_st_seats(
            int(r["expanded_seats"]),
            int(r["pop_2011"]),
            int(r["sc_2011"]),
            int(r["st_2011"]),
        )
        rows.append({
            "slug": r["slug"],
            "state_ut": r["state_ut"],
            "entity_type": r["entity_type"],
            "existing_seats": int(r["existing_seats"]),
            "expanded_seats": int(r["expanded_seats"]),
            "pop_2011": int(r["pop_2011"]),
            "sc_2011": int(r["sc_2011"]),
            "st_2011": int(r["st_2011"]),
            "sc_pct": round(100.0 * int(r["sc_2011"]) / int(r["pop_2011"]), 2),
            "st_pct": round(100.0 * int(r["st_2011"]) / int(r["pop_2011"]), 2),
            **res,
            "method_note": METHOD_NOTE,
        })
    df = pd.DataFrame(rows)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)
    return df
