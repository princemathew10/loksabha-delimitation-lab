"""Verify A/B/C/D mapping hierarchy, zero silent fuzzy matching, and Data Rule 7 join guard."""
import pandas as pd
import pytest

from src.geo.map_units import (
    CATEGORY_A,
    CATEGORY_B,
    CATEGORY_C,
    CATEGORY_D,
    classify_and_map_booths,
)
from src.parse.form20 import safe_join_elections


def test_abcd_priority_and_no_silent_fuzzy(tmp_path):
    booths = pd.DataFrame([
        {"state_ut": "Goa", "pc_no": 1, "ac_no": 1, "booth_no": "1", "official_area_id": "AREA-01", "village_or_ward": "Aldona", "lat": 15.59, "lon": 73.87, "votes": 500},
        {"state_ut": "Goa", "pc_no": 1, "ac_no": 1, "booth_no": "2", "official_area_id": "", "village_or_ward": "Aldona (CT)", "lat": 15.59, "lon": 73.87, "votes": 400},
        # Near-miss spelling MUST NOT fuzzy-match to 'Aldona' -> falls back to C (coord exists) & logged!
        {"state_ut": "Goa", "pc_no": 1, "ac_no": 1, "booth_no": "3", "official_area_id": "", "village_or_ward": "Aldonna", "lat": 15.58, "lon": 73.86, "votes": 300},
        # No official id, unmatched name, no coord -> D & logged!
        {"state_ut": "Goa", "pc_no": 1, "ac_no": 1, "booth_no": "4", "official_area_id": "", "village_or_ward": "UnknownHamlet", "lat": None, "lon": None, "votes": 200},
    ])
    unmatched_csv = tmp_path / "unmatched.csv"
    mapped, unmatched = classify_and_map_booths(
        booths,
        official_area_ids={"AREA-01"},
        official_village_map={"Aldona": "V626704"},
        unmatched_out=unmatched_csv,
    )
    assert list(mapped["mapping_category"]) == [CATEGORY_A, CATEGORY_B, CATEGORY_C, CATEGORY_D]
    assert len(unmatched) == 2
    assert set(unmatched["village_or_ward_raw"]) == {"Aldonna", "UnknownHamlet"}
    assert unmatched_csv.exists()


def test_rule7_rejects_booth_number_only_join():
    df24 = pd.DataFrame([{"state_ut": "Goa", "ac_no": 1, "booth_no": "1", "votes": 500}])
    df19 = pd.DataFrame([{"state_ut": "Goa", "ac_no": 1, "booth_no": "1", "votes": 450}])
    with pytest.raises(ValueError, match="DATA RULE 7 VIOLATION"):
        safe_join_elections(df24, df19, ["booth_no"])
    with pytest.raises(ValueError, match="DATA RULE 7 VIOLATION"):
        safe_join_elections(df24, df19, ["state_ut", "ac_no", "booth_no"])
