"""Verify uncontested seats (Surat PC-24) carry missing/NaN vote data, never zero."""
from pathlib import Path
import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent


def test_surat_uncontested_csv():
    df = pd.read_csv(ROOT / "data/processed/india_2024_uncontested.csv")
    assert len(df) >= 1
    surat = df[(df["slug"] == "gujarat") & (df["pc_no"] == 24)]
    assert len(surat) == 1
    row = surat.iloc[0]
    assert bool(row["contested"]) is False
    assert pd.isna(row["evm_votes"])
    assert pd.isna(row["postal_votes"])
    assert pd.isna(row["total_votes"])
    assert row["status"] == "UNCONTESTED_NO_VOTE_DATA"


def test_surat_validation_and_geo_flags():
    vs = pd.read_csv(ROOT / "data/quality/validation_summary.csv")
    surat = vs[(vs["slug"] == "gujarat") & (vs["pc_no"] == 24)].iloc[0]
    assert surat["pc_status"] == "UNCONTESTED_NO_VOTE_DATA"
    assert bool(surat["simulator_eligible"]) is False
    assert pd.isna(surat["eci_evm_votes"])

    units = gpd.read_parquet(ROOT / "data/geo/india_ac_simulation_units.parquet")
    sur_u = units[(units["slug"] == "gujarat") & (units["pc_no"] == 24)]
    assert len(sur_u) == 4  # Olpad (155), Surat East (159), 9160, 9166
    assert sur_u["uncontested"].all()

    votes = pd.read_parquet(ROOT / "data/processed/india_2024_ac_votes_geo_matched.parquet")
    sur_v = votes[(votes["slug"] == "gujarat") & (votes["pc_no"] == 24)]
    assert sur_v.empty
