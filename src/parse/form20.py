"""Form 20 booth-wise PDF parser (pdfplumber, with optional OCR fallback) and cross-election join guard.

Strict data rules enforced:
- Never invent, interpolate, or fill missing votes.
- Keep postal votes separate at constituency level; never spread across booths.
- Never join 2019 to 2024 on booth number alone.
- Do not store any individual voter's personal data.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional
import pandas as pd

BOOTH_KEY_COLUMNS = ("election_year", "state_ut", "ac_no", "booth_no")


def parse_form20_pdf(
    pdf_path: Path,
    election_year: int,
    state_ut: str,
    pc_no: int,
    ac_no: int,
    candidate_columns: Optional[list[str]] = None,
) -> pd.DataFrame:
    """Extract booth-wise votes from a text-layer ECI/CEO Form 20 PDF using pdfplumber.

    Returns a tidy DataFrame keyed by (election_year, state_ut, ac_no, booth_no).
    Raises ValueError if no text layer tables are found (flagging OCR need explicitly).
    """
    import pdfplumber

    rows = []
    with pdfplumber.open(pdf_path) as pdf:
        for page_idx, page in enumerate(pdf.pages, start=1):
            tables = page.extract_tables() or []
            for tbl in tables:
                if not tbl or len(tbl) < 2:
                    continue
                for raw in tbl:
                    cells = [re.sub(r"\s+", " ", (c or "").strip()) for c in raw]
                    if not cells or not re.match(r"^\d+[A-Za-z]?$", cells[0]):
                        continue
                    booth_no = cells[0]
                    numeric_vals = []
                    for c in cells[1:]:
                        cleaned = c.replace(",", "")
                        if cleaned == "" or cleaned == "-":
                            numeric_vals.append(None)
                        elif re.match(r"^\d+$", cleaned):
                            numeric_vals.append(int(cleaned))
                        else:
                            numeric_vals.append(None)
                    if candidate_columns is not None:
                        for i, cand in enumerate(candidate_columns):
                            val = numeric_vals[i] if i < len(numeric_vals) else None
                            rows.append({
                                "election_year": int(election_year),
                                "state_ut": state_ut,
                                "pc_no": int(pc_no),
                                "ac_no": int(ac_no),
                                "booth_no": str(booth_no),
                                "candidate": cand,
                                "votes": val,
                                "source_page": page_idx,
                                "source_file": pdf_path.name,
                            })
                    else:
                        rows.append({
                            "election_year": int(election_year),
                            "state_ut": state_ut,
                            "pc_no": int(pc_no),
                            "ac_no": int(ac_no),
                            "booth_no": str(booth_no),
                            "raw_values": numeric_vals,
                            "source_page": page_idx,
                            "source_file": pdf_path.name,
                        })
    if not rows:
        raise ValueError(
            f"No text-layer booth rows extracted from {pdf_path}. "
            "Scanned Form 20 PDFs require explicit OCR processing."
        )
    return pd.DataFrame(rows)


def safe_join_elections(
    df_2024: pd.DataFrame,
    df_2019: pd.DataFrame,
    join_keys: list[str],
) -> pd.DataFrame:
    """Enforce Data Rule 7: booth numbers differ between elections.

    Refuses any join across elections that relies on booth_no / ps_no alone
    (or without a verified spatial/polling-station-location crosswalk).
    """
    forbidden_only = {"booth_no", "ps_no", "polling_station_no", "part_no"}
    key_set = {k.lower() for k in join_keys}
    if not key_set or key_set.issubset(forbidden_only | {"ac_no", "state_ut", "pc_no"}):
        raise ValueError(
            "DATA RULE 7 VIOLATION: Cannot join 2019 and 2024 booths on booth/part/AC number alone. "
            "Booth numbers differ between elections; use a verified spatial or name+address crosswalk."
        )
    return df_2024.merge(df_2019, on=join_keys, suffixes=("_2024", "_2019"))
