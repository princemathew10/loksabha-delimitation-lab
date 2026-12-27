"""State CEO/DEO Form 20 (booth-wise votes) availability tracker & local ingestion hook.

NOTE: Many Indian State CEO portals (including ceo.goa.gov.in) return HTTP 403 / timeout
from non-Indian cloud IPs, and several publish scanned PDFs requiring OCR. This module:
  1. Logs availability honestly to data/quality/form20_availability.csv (never fabricating votes).
  2. Supports --local-dir so users with official CEO Form 20 PDFs can ingest them directly.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
from src.seats import build_seat_allocation_table

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
AVAIL_CSV = REPO_ROOT / "data" / "quality" / "form20_availability.csv"

KNOWN_CEO_ENDPOINTS = {
    "goa": ("https://ceogoa.nic.in/appln/UIL/Form20n21.aspx?UOlevK=Qb25UcGilDg=", 403, "MISSING_GEO_BLOCKED", "301 -> https://ceo.goa.gov.in/ returned HTTP 403 Forbidden from US VM (136.119.14.4)"),
}


def write_form20_availability(local_dir: Path | None = None) -> pd.DataFrame:
    seats_df = build_seat_allocation_table()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    local_pdfs = list(local_dir.rglob("*.pdf")) if (local_dir and local_dir.exists()) else []
    rows = []
    for _, r in seats_df.iterrows():
        slug = r["slug"]
        matched = [p for p in local_pdfs if slug in p.stem.lower() or r["eci_state_code"].lower() in p.stem.lower()]
        if matched:
            rows.append({
                "slug": slug,
                "state_ut": r["state_ut"],
                "existing_seats": r["existing_seats"],
                "source_url": str(local_dir),
                "http_status": "",
                "status": "LOCAL_FILES_FOUND",
                "n_local_pdfs": len(matched),
                "checked_date_utc": now,
                "notes": "Local Form 20 PDFs supplied for booth-level parsing",
            })
        elif slug in KNOWN_CEO_ENDPOINTS:
            url, code, status, notes = KNOWN_CEO_ENDPOINTS[slug]
            rows.append({
                "slug": slug,
                "state_ut": r["state_ut"],
                "existing_seats": r["existing_seats"],
                "source_url": url,
                "http_status": code,
                "status": status,
                "n_local_pdfs": 0,
                "checked_date_utc": now,
                "notes": notes,
            })
        else:
            rows.append({
                "slug": slug,
                "state_ut": r["state_ut"],
                "existing_seats": r["existing_seats"],
                "source_url": "",
                "http_status": "",
                "status": "MISSING_NOT_FETCHED_GEO_OR_TIME",
                "n_local_pdfs": 0,
                "checked_date_utc": now,
                "notes": "Skipped remote CEO scrape from US VM; using official ECI GE-2024 Report #34 Assembly Segments (Category D fallback)",
            })
    df = pd.DataFrame(rows)
    AVAIL_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(AVAIL_CSV, index=False)
    print(f"Wrote {AVAIL_CSV} ({len(df)} States/UTs)")
    return df


def main() -> None:
    ap = argparse.ArgumentParser(description="Check/record Form 20 availability or stage local PDFs.")
    ap.add_argument("--local-dir", type=Path, default=None, help="Directory containing official CEO Form 20 PDFs")
    args = ap.parse_args()
    write_form20_availability(args.local_dir)


if __name__ == "__main__":
    main()
