"""Booth-to-geography mapping hierarchy (A -> B -> C -> D) with zero silent fuzzy matching.

Priority order (use the first option that works and tag every unit):
  A. OFFICIAL: official polling area or boundary polygon.
  B. VILLAGE/WARD: exact normalized match of villages/wards named in the polling station list
     against official village/ward boundaries. Merge all booths serving the same area and sum votes.
     NO silent fuzzy matching — unmatched names are exported for manual review.
  C. APPROXIMATE: only if A and B fail AND a verified coordinate exists, Voronoi cells clipped
     to the parent existing constituency.
  D. UNMAPPED: no reliable location (or booth Form 20 unavailable). Keep votes attached to the
     parent assembly segment and report the gap explicitly.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional
import pandas as pd

CATEGORY_A = "A_OFFICIAL"
CATEGORY_B = "B_VILLAGE_WARD"
CATEGORY_C = "C_APPROXIMATE"
CATEGORY_D = "D_UNMAPPED"


def normalize_place_name(name: str) -> str:
    """Deterministic cleanup only (lowercase, strip punctuation/whitespace). No fuzzy matching."""
    if not isinstance(name, str):
        return ""
    s = name.lower().strip()
    s = re.sub(r"\(.*?\)", "", s)
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def classify_and_map_booths(
    booths_df: pd.DataFrame,
    official_area_ids: set[str],
    official_village_map: dict[str, str],
    manual_aliases: Optional[dict[str, str]] = None,
    unmatched_out: Optional[Path] = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Assign each booth record exactly one mapping category: A, B, C, or D.

    Never fuzzy-matches village names silently. Unmatched names are written to unmatched_out.
    """
    aliases = {normalize_place_name(k): v for k, v in (manual_aliases or {}).items()}
    norm_villages = {normalize_place_name(k): v for k, v in official_village_map.items()}

    out = booths_df.copy()
    cats = []
    unit_ids = []
    unmatched_rows = []

    for _, r in out.iterrows():
        area_id = str(r.get("official_area_id", "") or "").strip()
        village_raw = str(r.get("village_or_ward", "") or "").strip()
        norm_v = normalize_place_name(village_raw)
        has_coord = pd.notna(r.get("lat")) and pd.notna(r.get("lon"))

        if area_id and area_id in official_area_ids:
            cats.append(CATEGORY_A)
            unit_ids.append(f"OFFICIAL:{area_id}")
        elif norm_v and (norm_v in norm_villages or norm_v in aliases):
            target = norm_villages.get(norm_v) or aliases[norm_v]
            cats.append(CATEGORY_B)
            unit_ids.append(f"VW:{target}")
        elif has_coord:
            cats.append(CATEGORY_C)
            unit_ids.append(f"VORONOI:{r.get('ac_no')}:{r.get('booth_no')}")
            if village_raw:
                unmatched_rows.append({
                    "state_ut": r.get("state_ut", ""),
                    "pc_no": r.get("pc_no", ""),
                    "ac_no": r.get("ac_no", ""),
                    "booth_no": r.get("booth_no", ""),
                    "village_or_ward_raw": village_raw,
                    "normalized_name": norm_v,
                    "fallback_category": CATEGORY_C,
                    "votes": r.get("votes", None),
                    "review_status": "MANUAL_REVIEW_REQUIRED",
                })
        else:
            cats.append(CATEGORY_D)
            unit_ids.append(f"AC_FALLBACK:{r.get('ac_no')}")
            if village_raw:
                unmatched_rows.append({
                    "state_ut": r.get("state_ut", ""),
                    "pc_no": r.get("pc_no", ""),
                    "ac_no": r.get("ac_no", ""),
                    "booth_no": r.get("booth_no", ""),
                    "village_or_ward_raw": village_raw,
                    "normalized_name": norm_v,
                    "fallback_category": CATEGORY_D,
                    "votes": r.get("votes", None),
                    "review_status": "MANUAL_REVIEW_REQUIRED",
                })

    out["mapping_category"] = cats
    out["mapped_unit_id"] = unit_ids
    unmatched_df = pd.DataFrame(unmatched_rows)
    if unmatched_out is not None:
        unmatched_out.parent.mkdir(parents=True, exist_ok=True)
        unmatched_df.to_csv(unmatched_out, index=False)
    return out, unmatched_df


def summarize_mapping_coverage(
    validation_summary_df: pd.DataFrame,
    out_path: Path,
) -> pd.DataFrame:
    """Produce per-PC mapping coverage report (% of votes in A/B/C/D; postal votes kept separate)."""
    rows = []
    for _, r in validation_summary_df.iterrows():
        evm = float(r["eci_evm_votes"]) if pd.notna(r["eci_evm_votes"]) else None
        postal = float(r["eci_postal_votes"]) if pd.notna(r["eci_postal_votes"]) else None
        if r["pc_status"] == "UNCONTESTED_NO_VOTE_DATA":
            pct_a = pct_b = pct_c = pct_d = None
            note = "Uncontested seat — no vote data"
        elif r["booth_form20_status"] == "MISSING" and r["ac_segment_status"] == "PASS":
            pct_a = pct_b = pct_c = 0.0
            pct_d = 100.0
            note = "Booth Form 20 unavailable (geo-blocked/not supplied); 100% EVM votes attached to validated parent AC segment (Category D)"
        elif r["pc_status"] == "NO_ASSEMBLY_SEGMENTS":
            pct_a = pct_b = pct_c = 0.0
            pct_d = 100.0
            note = "UT without Legislative Assembly and Form 20 unavailable; votes kept at parent PC level"
        else:
            pct_a = pct_b = pct_c = None
            pct_d = None
            note = f"Validation status: {r['ac_segment_status']}"
        rows.append({
            "state_ut": r["state_ut"],
            "pc_no": r["pc_no"],
            "pc_name": r["pc_name"],
            "evm_votes_total": int(evm) if evm is not None else None,
            "postal_votes_separate": int(postal) if postal is not None else None,
            "pct_A_OFFICIAL": pct_a,
            "pct_B_VILLAGE_WARD": pct_b,
            "pct_C_APPROXIMATE": pct_c,
            "pct_D_UNMAPPED": pct_d,
            "mapping_note": note,
        })
    df = pd.DataFrame(rows)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)
    return df
