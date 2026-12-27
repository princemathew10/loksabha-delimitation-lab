"""Verify strict candidate-level validation across all 543 Lok Sabha PCs."""
from pathlib import Path
import pandas as pd
import pytest

from src.parse.validate import assert_pc_passes_validation

ROOT = Path(__file__).resolve().parent.parent


def test_validation_summary_counts():
    vs = pd.read_csv(ROOT / "data/quality/validation_summary.csv")
    assert len(vs) == 543
    counts = vs["pc_status"].value_counts().to_dict()
    assert counts.get("PASS", 0) == 536
    assert counts.get("FAIL", 0) == 0
    assert counts.get("NO_ASSEMBLY_SEGMENTS", 0) == 6
    assert counts.get("UNCONTESTED_NO_VOTE_DATA", 0) == 1

    pass_rows = vs[vs["pc_status"] == "PASS"]
    assert (pass_rows["max_abs_diff_evm"] == 0).all()
    assert (pass_rows["max_abs_diff_total"] == 0).all()
    assert pass_rows["simulator_eligible"].all()


def test_tn_homonym_pcs_pass():
    vs = pd.read_csv(ROOT / "data/quality/validation_summary.csv")
    for pc_no in (4, 11, 21):
        row = vs[(vs["slug"] == "tamil-nadu") & (vs["pc_no"] == pc_no)].iloc[0]
        assert row["pc_status"] == "PASS"
        assert int(row["max_abs_diff_evm"]) == 0
        assert int(row["max_abs_diff_total"]) == 0


def test_postal_votes_kept_separate():
    postal = pd.read_csv(ROOT / "data/processed/india_2024_postal_votes.csv")
    assert not postal.empty
    assert "postal_votes" in postal.columns
    ac_votes = pd.read_parquet(ROOT / "data/processed/india_2024_ac_votes_geo_matched.parquet")
    assert "postal_votes" not in ac_votes.columns


def test_validation_gate_rejects_non_pass():
    vs = pd.read_csv(ROOT / "data/quality/validation_summary.csv")
    # Uncontested Surat rejected
    with pytest.raises(ValueError, match="VALIDATION GATE REJECTED"):
        assert_pc_passes_validation(vs, "gujarat", 24)
    # Non-assembly UT rejected
    with pytest.raises(ValueError, match="VALIDATION GATE REJECTED"):
        assert_pc_passes_validation(vs, "chandigarh", 1)
    # Missing PC rejected
    with pytest.raises(ValueError, match="VALIDATION GATE REJECTED"):
        assert_pc_passes_validation(vs, "goa", 99)
