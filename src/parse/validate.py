"""Strict candidate-level validation gate for all 543 Lok Sabha constituencies.

Rule: sub-unit EVM sums + constituency postal votes == official ECI Report 33 total
for every candidate (including NOTA). Writes:
  - data/quality/validation.csv (candidate-level differences & PASS/FAIL/MISSING status)
  - data/quality/validation_summary.csv (one row per PC, all 543 PCs)
Only PASS constituencies enter the vote-based simulator.
"""
from __future__ import annotations

from pathlib import Path
import pandas as pd

from src.seats import build_seat_allocation_table

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
PROC = REPO_ROOT / "data" / "processed"
QUAL = REPO_ROOT / "data" / "quality"


def validate_all_pcs(
    pc_df: pd.DataFrame,
    ac_df: pd.DataFrame,
    uncont_df: pd.DataFrame,
    seats_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    has_asm = dict(zip(seats_df["slug"], seats_df["has_assembly"]))

    # Aggregate AC-segment EVM votes per (slug, pc_name_norm, candidate_norm, party, occ)
    # Disambiguates distinct homonym candidates sharing identical name & party in the same PC
    # (e.g., TN 2024: two S.SATHISH KUMAR (IND) in Chennai Central, ANNADURAI, S. in Tiruvannamalai,
    # KARTHIKEYAN D in Pollachi).
    ac_valid = ac_df.dropna(subset=["evm_votes"]).copy()
    ac_counts = (
        ac_df.groupby(["slug", "pc_name_norm"])["ac_no"]
        .nunique()
        .to_dict()
    )
    ac_valid["occ"] = ac_valid.groupby(["slug", "pc_name_norm", "ac_no", "candidate_norm", "party"]).cumcount()
    ac_sum = (
        ac_valid.groupby(["slug", "pc_name_norm", "candidate_norm", "party", "occ"], as_index=False)["evm_votes"]
        .sum()
        .rename(columns={"evm_votes": "subunit_evm_sum"})
    )

    # Sort homonym rows consistently by evm_votes within each (slug, pc_name_norm, candidate_norm, party)
    # so occurrence index aligns strictly without inventing or pooling votes across distinct candidates.
    ac_sum = ac_sum.sort_values(["slug", "pc_name_norm", "candidate_norm", "party", "subunit_evm_sum"], ascending=[True, True, True, True, False]).copy()
    ac_sum["rank_in_key"] = ac_sum.groupby(["slug", "pc_name_norm", "candidate_norm", "party"]).cumcount()

    pc_sorted = pc_df.sort_values(["slug", "pc_name_norm", "candidate_norm", "party", "evm_votes"], ascending=[True, True, True, True, False]).copy()
    pc_sorted["rank_in_key"] = pc_sorted.groupby(["slug", "pc_name_norm", "candidate_norm", "party"]).cumcount()

    merged = pc_sorted.merge(
        ac_sum[["slug", "pc_name_norm", "candidate_norm", "party", "rank_in_key", "subunit_evm_sum"]],
        on=["slug", "pc_name_norm", "candidate_norm", "party", "rank_in_key"],
        how="left",
    ).drop(columns=["rank_in_key"])

    # If any NOTA rows missed strictly because candidate_name spelling differed while is_nota=True
    if merged["subunit_evm_sum"].isna().any():
        ac_nota = (
            ac_valid[ac_valid["is_nota"]]
            .groupby(["slug", "pc_name_norm"], as_index=False)["evm_votes"]
            .sum()
            .rename(columns={"evm_votes": "nota_sum"})
        )
        merged = merged.merge(ac_nota, on=["slug", "pc_name_norm"], how="left")
        nota_fill = merged["is_nota"] & merged["subunit_evm_sum"].isna() & merged["nota_sum"].notna()
        merged.loc[nota_fill, "subunit_evm_sum"] = merged.loc[nota_fill, "nota_sum"]
        merged = merged.drop(columns=["nota_sum"])

    val_rows = []
    summary_rows = []

    for (slug, pc_name_norm), grp in merged.groupby(["slug", "pc_name_norm"], sort=True):
        state_ut = grp["state_ut"].iloc[0]
        pc_name = grp["pc_name"].iloc[0]
        pc_no = int(grp["pc_no"].iloc[0]) if pd.notna(grp["pc_no"].iloc[0]) else None
        is_leg = bool(has_asm.get(slug, True))
        n_ac = int(ac_counts.get((slug, pc_name_norm), 0))
        if not is_leg or n_ac == 0:
            # Non-assembly UT: Report 33 valid at PC level, no AC segments to validate
            pc_status = "NO_ASSEMBLY_SEGMENTS"
            ac_status = "MISSING"
            sim_eligible = False
            active_level = "PC_ONLY_NO_SUBUNITS"
        else:
            all_present = grp["subunit_evm_sum"].notna().all()
            diffs_evm = (grp["subunit_evm_sum"] - grp["evm_votes"]).abs() if all_present else None
            diffs_tot = ((grp["subunit_evm_sum"] + grp["postal_votes"]) - grp["total_votes"]).abs() if all_present else None
            if all_present and int(diffs_evm.max()) == 0 and int(diffs_tot.max()) == 0:
                ac_status = "PASS"
                pc_status = "PASS"
                sim_eligible = True
                active_level = "assembly_segment"
            else:
                ac_status = "FAIL"
                pc_status = "FAIL"
                sim_eligible = False
                active_level = "NONE"

        max_diff_evm = 0
        max_diff_tot = 0
        for _, r in grp.iterrows():
            sub_evm = int(r["subunit_evm_sum"]) if pd.notna(r["subunit_evm_sum"]) else None
            eci_evm = int(r["evm_votes"]) if pd.notna(r["evm_votes"]) else None
            eci_pos = int(r["postal_votes"]) if pd.notna(r["postal_votes"]) else None
            eci_tot = int(r["total_votes"]) if pd.notna(r["total_votes"]) else None
            if sub_evm is not None and eci_evm is not None and eci_pos is not None and eci_tot is not None:
                d_evm = sub_evm - eci_evm
                d_tot = (sub_evm + eci_pos) - eci_tot
                max_diff_evm = max(max_diff_evm, abs(d_evm))
                max_diff_tot = max(max_diff_tot, abs(d_tot))
                cand_status = "PASS" if (d_evm == 0 and d_tot == 0) else "FAIL"
            elif not is_leg or n_ac == 0:
                d_evm = d_tot = None
                cand_status = "MISSING"
            else:
                d_evm = d_tot = None
                cand_status = "MISSING"
            val_rows.append({
                "slug": slug,
                "state_ut": state_ut,
                "pc_no": pc_no,
                "pc_name": pc_name,
                "granularity": "assembly_segment_eci34",
                "candidate_name": r["candidate_name"],
                "party": r["party"],
                "is_nota": bool(r["is_nota"]),
                "subunit_evm_sum": sub_evm,
                "eci_postal_votes": eci_pos,
                "eci_evm_votes": eci_evm,
                "eci_total_votes": eci_tot,
                "diff_evm": d_evm,
                "diff_total": d_tot,
                "status": cand_status,
            })

        summary_rows.append({
            "slug": slug,
            "state_ut": state_ut,
            "pc_no": pc_no,
            "pc_name": pc_name,
            "n_candidates_incl_nota": len(grp),
            "n_ac_segments": n_ac,
            "eci_evm_votes": int(grp["evm_votes"].sum()),
            "eci_postal_votes": int(grp["postal_votes"].sum()),
            "eci_total_votes": int(grp["total_votes"].sum()),
            "max_abs_diff_evm": max_diff_evm if (is_leg and n_ac > 0) else None,
            "max_abs_diff_total": max_diff_tot if (is_leg and n_ac > 0) else None,
            "booth_form20_status": "MISSING",
            "ac_segment_status": ac_status,
            "pc_status": pc_status,
            "simulator_eligible": sim_eligible,
            "active_unit_level": active_level,
        })

    # Add uncontested PCs (e.g., Surat PC-24)
    for _, u in uncont_df.iterrows():
        val_rows.append({
            "slug": u["slug"],
            "state_ut": u["state_ut"],
            "pc_no": int(u["pc_no"]),
            "pc_name": u["pc_name"],
            "granularity": "uncontested_eci2a",
            "candidate_name": "",
            "party": u["winner_party_uncontested"],
            "is_nota": False,
            "subunit_evm_sum": None,
            "eci_postal_votes": None,
            "eci_evm_votes": None,
            "eci_total_votes": None,
            "diff_evm": None,
            "diff_total": None,
            "status": "MISSING",
        })
        summary_rows.append({
            "slug": u["slug"],
            "state_ut": u["state_ut"],
            "pc_no": int(u["pc_no"]),
            "pc_name": u["pc_name"],
            "n_candidates_incl_nota": 1,
            "n_ac_segments": 0,
            "eci_evm_votes": None,
            "eci_postal_votes": None,
            "eci_total_votes": None,
            "max_abs_diff_evm": None,
            "max_abs_diff_total": None,
            "booth_form20_status": "MISSING",
            "ac_segment_status": "MISSING",
            "pc_status": "UNCONTESTED_NO_VOTE_DATA",
            "simulator_eligible": False,
            "active_unit_level": "UNCONTESTED_NO_VOTE_DATA",
        })

    val_df = pd.DataFrame(val_rows)
    sum_df = pd.DataFrame(summary_rows).sort_values(["slug", "pc_no"]).reset_index(drop=True)
    return val_df, sum_df


def assert_pc_passes_validation(validation_summary_df: pd.DataFrame, slug: str, pc_no: int) -> None:
    sub = validation_summary_df[(validation_summary_df["slug"] == slug) & (validation_summary_df["pc_no"] == pc_no)]
    if sub.empty or not bool(sub["simulator_eligible"].iloc[0]):
        status = "NOT_FOUND" if sub.empty else sub["pc_status"].iloc[0]
        raise ValueError(f"VALIDATION GATE REJECTED ({slug}, PC {pc_no}): status={status}")


def main() -> None:
    QUAL.mkdir(parents=True, exist_ok=True)
    pc_df = pd.read_csv(PROC / "india_2024_pc_results.csv")
    ac_df = pd.read_csv(PROC / "india_2024_ac_segment_votes.csv")
    uncont_df = pd.read_csv(PROC / "india_2024_uncontested.csv")
    seats_df = build_seat_allocation_table()

    val_df, sum_df = validate_all_pcs(pc_df, ac_df, uncont_df, seats_df)
    val_df.to_csv(QUAL / "validation.csv", index=False)
    sum_df.to_csv(QUAL / "validation_summary.csv", index=False)

    print("=== VALIDATION SUMMARY (ALL 543 PCs) ===")
    print(sum_df["pc_status"].value_counts(dropna=False).to_string())
    fails = sum_df[sum_df["pc_status"] == "FAIL"]
    if not fails.empty:
        print("\nFAIL PCs (first 20):")
        print(fails[["state_ut", "pc_no", "pc_name", "max_abs_diff_evm", "max_abs_diff_total"]].head(20).to_string(index=False))

    # Also write mapping_coverage.csv immediately
    from src.geo.map_units import summarize_mapping_coverage
    cov_df = summarize_mapping_coverage(sum_df, QUAL / "mapping_coverage.csv")
    print(f"Wrote {QUAL / 'mapping_coverage.csv'} ({len(cov_df)} PCs)")


if __name__ == "__main__":
    main()
