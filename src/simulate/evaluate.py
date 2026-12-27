"""Aggregate all-India & per-State/UT ReCom simulation ensembles (party-wise and alliance-wise separately).

Produces:
  - data/processed/state_simulation_summary.csv & .json   (all 36 States/UTs; 543 -> 824 seats)
  - data/processed/india_national_summary.csv & .json     (813 simulated + 11 non-assembly UT = 824)
  - data/processed/goa_ensemble_summary.csv & .json       (detailed Goa 2 -> 3 breakdown)
"""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd

from src.seats import PROVISIONAL_NOTICE, build_seat_allocation_table
from src.simulate.recom import build_party_to_alliance, load_yaml

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG_DIR = REPO_ROOT / "config"
PROC = REPO_ROOT / "data" / "processed"
QUAL = REPO_ROOT / "data" / "quality"

BEST_FOUND_LABEL = "best found (not maximum possible)"


def compute_2024_actual_winners(pc_df: pd.DataFrame, uncont_df: pd.DataFrame, p2a: dict[str, str]) -> pd.DataFrame:
    """Actual 2024 Lok Sabha PC winners (official ECI #33 + uncontested Surat #2A)."""
    contested = pc_df[~pc_df["is_nota"]].copy()
    winners = (
        contested.sort_values(["slug", "pc_no", "total_votes"], ascending=[True, True, False])
        .groupby(["slug", "state_ut", "pc_no", "pc_name"], as_index=False)
        .first()[["slug", "state_ut", "pc_no", "pc_name", "party", "total_votes", "evm_votes", "postal_votes"]]
    )
    winners["contested"] = True
    rows = winners.to_dict("records")
    for _, u in uncont_df.iterrows():
        rows.append({
            "slug": u["slug"],
            "state_ut": u["state_ut"],
            "pc_no": int(u["pc_no"]),
            "pc_name": u["pc_name"],
            "party": u["winner_party_uncontested"],
            "total_votes": np.nan,
            "evm_votes": np.nan,
            "postal_votes": np.nan,
            "contested": False,
        })
    wdf = pd.DataFrame(rows)
    wdf["alliance"] = wdf["party"].str.upper().map(lambda p: p2a.get(p, "OTHER"))
    return wdf


def main() -> None:
    sim_cfg = load_yaml(CONFIG_DIR / "simulation.yaml")
    alliances_cfg = load_yaml(CONFIG_DIR / "alliances.yaml")
    p2a = build_party_to_alliance(alliances_cfg)
    seats_df = build_seat_allocation_table()

    with open(PROC / "raw_state_simulation_results.json", "r", encoding="utf-8") as fh:
        raw_results = json.load(fh)
    raw_by_slug = {r["slug"]: r for r in raw_results}

    res_df = pd.read_csv(PROC / "india_sc_st_reservations.csv").set_index("slug")
    val_sum = pd.read_csv(QUAL / "validation_summary.csv")
    pc_df = pd.read_csv(PROC / "india_2024_pc_results.csv")
    uncont_df = pd.read_csv(PROC / "india_2024_uncontested.csv")
    postal_df = pd.read_csv(PROC / "india_2024_postal_votes.csv")
    cmp_2019 = pd.read_csv(PROC / "india_2019_pc_comparison.csv")
    geo_audit = pd.read_csv(QUAL / "ac_geo_match_audit.csv").set_index("slug")

    winners_2024 = compute_2024_actual_winners(pc_df, uncont_df, p2a)
    postal_by_slug = postal_df.groupby("slug")["postal_votes"].sum().to_dict()

    # Non-assembly UTs (5 UTs, 6 existing -> 11 expanded seats)
    non_asm_uts = seats_df[~seats_df["has_assembly"]].copy()
    non_asm_baseline_alliance = {"NDA": 0, "INDIA": 0, "OTHER": 0}
    non_asm_baseline_party: dict[str, int] = {}

    state_rows = []
    state_json_list = []
    ens_dfs: dict[str, pd.DataFrame] = {}

    for _, sr in seats_df.iterrows():
        slug = sr["slug"]
        st_name = sr["state_ut"]
        ex_s = int(sr["existing_seats"])
        exp_s = int(sr["expanded_seats"])
        has_asm = bool(sr["has_assembly"])
        rv = res_df.loc[slug]

        vsub = val_sum[val_sum["slug"] == slug]
        v_pass = int((vsub["pc_status"] == "PASS").sum())
        v_fail = int((vsub["pc_status"] == "FAIL").sum())
        v_noasm = int((vsub["pc_status"] == "NO_ASSEMBLY_SEGMENTS").sum())
        v_uncont = int((vsub["pc_status"] == "UNCONTESTED_NO_VOTE_DATA").sum())
        postal_tot = int(round(postal_by_slug.get(slug, 0)))

        w24_s = winners_2024[winners_2024["slug"] == slug]
        actual_2024_a = w24_s["alliance"].value_counts().to_dict()
        actual_2024_p = w24_s["party"].value_counts().to_dict()

        if has_asm and slug in raw_by_slug and raw_by_slug[slug]["status"] == "OK":
            sim = raw_by_slug[slug]
            epath = PROC / "ensembles" / f"{slug}.csv"
            edf = pd.read_csv(epath)
            ens_dfs[slug] = edf
            a_sum = sim["alliance_summary"]
            p_sum = sim["party_summary"]
            ga = geo_audit.loc[slug] if slug in geo_audit.index else None

            row = {
                "slug": slug,
                "state_ut": st_name,
                "entity_type": sr["entity_type"],
                "has_assembly": True,
                "status": "OK",
                "existing_seats": ex_s,
                "expanded_seats": exp_s,
                "delta_seats": exp_s - ex_s,
                "pop_2011": int(rv["pop_2011"]),
                "sc_seats_provisional": int(rv["sc_seats_provisional"]),
                "st_seats_provisional": int(rv["st_seats_provisional"]),
                "gen_seats_provisional": int(rv["gen_seats_provisional"]),
                "val_pass": v_pass,
                "val_fail": v_fail,
                "val_no_assembly": v_noasm,
                "val_uncontested": v_uncont,
                "pct_geo_votes_matched": float(ga["pct_votes_matched"]) if ga is not None else 100.0,
                "postal_votes_separate": postal_tot,
                "n_units": int(sim["n_units"]),
                "n_plans": int(sim["n_plans"]),
                "effective_epsilon": float(sim["effective_epsilon"]),
                "mean_polsby_popper": float(sim["mean_polsby_popper"]),
                "compactness_filter_relaxed": bool(sim.get("compactness_filter_relaxed", False)),
                "median_district_splits": float(sim["median_district_splits"]),
                "n_bridges": int(sim["n_bridges"]),
                "uncontested_seats_max_impacted": int(sim["uncontested_seats_max_impacted"]),
                "actual_2024_NDA": int(actual_2024_a.get("NDA", 0)),
                "actual_2024_INDIA": int(actual_2024_a.get("INDIA", 0)),
                "actual_2024_OTHER": int(actual_2024_a.get("OTHER", 0)),
                "sim_NDA_median": float(a_sum["NDA"]["median_seats"]),
                "sim_NDA_min": int(a_sum["NDA"]["min_seats"]),
                "sim_NDA_max_best_found": int(a_sum["NDA"]["best_found_seats"]),
                "sim_INDIA_median": float(a_sum["INDIA"]["median_seats"]),
                "sim_INDIA_min": int(a_sum["INDIA"]["min_seats"]),
                "sim_INDIA_max_best_found": int(a_sum["INDIA"]["best_found_seats"]),
                "sim_OTHER_median": float(a_sum["OTHER"]["median_seats"]),
                "sim_OTHER_min": int(a_sum["OTHER"]["min_seats"]),
                "sim_OTHER_max_best_found": int(a_sum["OTHER"]["best_found_seats"]),
                "sim_UNCONTESTED_median": float(a_sum.get("UNCONTESTED", {}).get("median_seats", 0.0)),
                "note": "PROVISIONAL SIMULATION — ReCom ensemble on validated 2024 AC-segment EVM votes (Category D). Postal votes kept separate.",
            }
            state_json_list.append({
                **row,
                "actual_2024_party": {k: int(v) for k, v in actual_2024_p.items()},
                "party_summary": p_sum,
                "alliance_summary": a_sum,
            })
        else:
            # Non-assembly UT: keep separate from ReCom simulated counts; compute existing-winner baseline for reference
            a_ref = {"NDA": 0, "INDIA": 0, "OTHER": 0}
            p_ref: dict[str, int] = {}
            if slug == "dadra-and-nagar-haveli-and-daman-and-diu":
                # 2 existing PCs (1 BJP/NDA, 1 IND/OTHER) -> 3 expanded seats (proportional/baseline note: keep unsimulated!)
                for _, wr in w24_s.iterrows():
                    a_ref[wr["alliance"]] = a_ref.get(wr["alliance"], 0) + 1
                    p_ref[wr["party"]] = p_ref.get(wr["party"], 0) + 1
                # Extra +1 seat cannot be assigned without sub-PC vote data -> mark UNSIMULATED
                unsim_extra = exp_s - ex_s
                a_ref["UNSIMULATED"] = unsim_extra
                p_ref["UNSIMULATED"] = unsim_extra
            else:
                # Single-PC UT (1 -> 2): cannot split without sub-PC vote data; track baseline winner + 1 unsimulated
                for _, wr in w24_s.iterrows():
                    a_ref[wr["alliance"]] = a_ref.get(wr["alliance"], 0) + 1
                    p_ref[wr["party"]] = p_ref.get(wr["party"], 0) + 1
                unsim_extra = exp_s - ex_s
                a_ref["UNSIMULATED"] = unsim_extra
                p_ref["UNSIMULATED"] = unsim_extra

            for a in ("NDA", "INDIA", "OTHER"):
                non_asm_baseline_alliance[a] += a_ref.get(a, 0)
            for p, c in p_ref.items():
                non_asm_baseline_party[p] = non_asm_baseline_party.get(p, 0) + c

            row = {
                "slug": slug,
                "state_ut": st_name,
                "entity_type": sr["entity_type"],
                "has_assembly": False,
                "status": "NO_SUB_PC_VOTE_UNITS",
                "existing_seats": ex_s,
                "expanded_seats": exp_s,
                "delta_seats": exp_s - ex_s,
                "pop_2011": int(rv["pop_2011"]),
                "sc_seats_provisional": int(rv["sc_seats_provisional"]),
                "st_seats_provisional": int(rv["st_seats_provisional"]),
                "gen_seats_provisional": int(rv["gen_seats_provisional"]),
                "val_pass": v_pass,
                "val_fail": v_fail,
                "val_no_assembly": v_noasm,
                "val_uncontested": v_uncont,
                "pct_geo_votes_matched": None,
                "postal_votes_separate": postal_tot,
                "n_units": ex_s,
                "n_plans": 0,
                "effective_epsilon": None,
                "mean_polsby_popper": None,
                "compactness_filter_relaxed": False,
                "median_district_splits": None,
                "n_bridges": 0,
                "uncontested_seats_max_impacted": 0,
                "actual_2024_NDA": int(actual_2024_a.get("NDA", 0)),
                "actual_2024_INDIA": int(actual_2024_a.get("INDIA", 0)),
                "actual_2024_OTHER": int(actual_2024_a.get("OTHER", 0)),
                "sim_NDA_median": None,
                "sim_NDA_min": None,
                "sim_NDA_max_best_found": None,
                "sim_INDIA_median": None,
                "sim_INDIA_min": None,
                "sim_INDIA_max_best_found": None,
                "sim_OTHER_median": None,
                "sim_OTHER_min": None,
                "sim_OTHER_max_best_found": None,
                "sim_UNCONTESTED_median": None,
                "note": "Non-assembly UT: no AC segments and Form 20 geo-blocked; PC-level ECI #33 results recorded separately, expanded seats NOT simulated.",
            }
            state_json_list.append({
                **row,
                "actual_2024_party": {k: int(v) for k, v in actual_2024_p.items()},
                "non_assembly_baseline_2024_alliance": a_ref,
                "non_assembly_baseline_2024_party": p_ref,
                "party_summary": {},
                "alliance_summary": {},
            })

        state_rows.append(row)

    state_sum_df = pd.DataFrame(state_rows)
    state_sum_df.to_csv(PROC / "state_simulation_summary.csv", index=False)
    with open(PROC / "state_simulation_summary.json", "w", encoding="utf-8") as fh:
        json.dump(
            {"disclaimer": PROVISIONAL_NOTICE, "states": state_json_list},
            fh,
            indent=2,
        )

    # National Monte Carlo across all 31 simulated legislative States/UTs (813 seats)
    rng = np.random.default_rng(int(sim_cfg["seed"]))
    n_draws = int(sim_cfg.get("national_monte_carlo_draws", 2000))
    sim_slugs = sorted(ens_dfs.keys())
    sim_total_seats = int(state_sum_df[state_sum_df["has_assembly"]]["expanded_seats"].sum())
    non_asm_total_seats = int(state_sum_df[~state_sum_df["has_assembly"]]["expanded_seats"].sum())
    assert sim_total_seats == 813 and non_asm_total_seats == 11 and sim_total_seats + non_asm_total_seats == 824

    # Alliance draws
    mc_alliance = {a: np.zeros(n_draws, dtype=np.int64) for a in ("NDA", "INDIA", "OTHER", "UNCONTESTED")}
    # Party draws
    all_parties = sorted({
        c[len("party_"):]
        for df in ens_dfs.values()
        for c in df.columns
        if c.startswith("party_")
    })
    mc_party = {p: np.zeros(n_draws, dtype=np.int64) for p in all_parties}

    sum_best_alliance = {"NDA": 0, "INDIA": 0, "OTHER": 0, "UNCONTESTED": 0}
    sum_min_alliance = {"NDA": 0, "INDIA": 0, "OTHER": 0, "UNCONTESTED": 0}
    sum_best_party = {p: 0 for p in all_parties}
    sum_min_party = {p: 0 for p in all_parties}

    for slug in sim_slugs:
        edf = ens_dfs[slug]
        idx = rng.integers(0, len(edf), size=n_draws)
        for a in ("NDA", "INDIA", "OTHER"):
            col = f"alliance_{a}"
            vals = edf[col].to_numpy(dtype=np.int64) if col in edf.columns else np.zeros(len(edf), dtype=np.int64)
            mc_alliance[a] += vals[idx]
            sum_best_alliance[a] += int(vals.max())
            sum_min_alliance[a] += int(vals.min())
        # Uncontested seats impacted (Gujarat Surat)
        unc_vals = (
            edf["uncontested_seats_impacted"].to_numpy(dtype=np.int64)
            if "party_UNCONTESTED" in edf.columns
            else np.zeros(len(edf), dtype=np.int64)
        )
        if "party_UNCONTESTED" in edf.columns:
            uv = edf["party_UNCONTESTED"].to_numpy(dtype=np.int64)
            mc_alliance["UNCONTESTED"] += uv[idx]
            sum_best_alliance["UNCONTESTED"] += int(uv.max())
            sum_min_alliance["UNCONTESTED"] += int(uv.min())

        for p in all_parties:
            col = f"party_{p}"
            if col in edf.columns:
                vals = edf[col].to_numpy(dtype=np.int64)
                mc_party[p] += vals[idx]
                sum_best_party[p] += int(vals.max())
                sum_min_party[p] += int(vals.min())

    actual_2024_all_a = winners_2024["alliance"].value_counts().to_dict()
    actual_2024_all_p = winners_2024["party"].value_counts().to_dict()
    actual_2019_p = cmp_2019.groupby("party")["seats_2019"].sum().to_dict()
    actual_2019_a = {"NDA": 0, "INDIA": 0, "OTHER": 0}
    for p, cnt in actual_2019_p.items():
        actual_2019_a[p2a.get(str(p).upper(), "OTHER")] += int(cnt)

    alliance_wise = {}
    for a in ("NDA", "INDIA", "OTHER", "UNCONTESTED"):
        if a == "UNCONTESTED" and int(mc_alliance[a].max()) == 0:
            continue
        arr = mc_alliance[a]
        alliance_wise[a] = {
            "actual_2024_seats_543": int(actual_2024_all_a.get(a, 0)),
            "mc_median_813_simulated": float(np.median(arr)),
            "mc_mean_813_simulated": round(float(np.mean(arr)), 2),
            "mc_p05_813_simulated": float(np.percentile(arr, 5)),
            "mc_p95_813_simulated": float(np.percentile(arr, 95)),
            "mc_min_813_simulated": int(arr.min()),
            "mc_max_813_simulated": int(arr.max()),
            "sum_state_min_813_simulated": int(sum_min_alliance[a]),
            "sum_state_best_found_813_simulated": int(sum_best_alliance[a]),
            "non_assembly_ut_2024_baseline_of_6": int(non_asm_baseline_alliance.get(a, 0)),
            "label": BEST_FOUND_LABEL,
        }

    party_wise = {}
    for p in all_parties:
        arr = mc_party[p]
        if int(sum_best_party[p]) == 0 and int(actual_2024_all_p.get(p, 0)) == 0:
            continue
        party_wise[p] = {
            "alliance_2024_config": p2a.get(p.upper(), "OTHER"),
            "actual_2019_seats_pc_only": int(actual_2019_p.get(p, 0)),
            "actual_2024_seats_543": int(actual_2024_all_p.get(p, 0)),
            "mc_median_813_simulated": float(np.median(arr)),
            "mc_mean_813_simulated": round(float(np.mean(arr)), 2),
            "mc_p05_813_simulated": float(np.percentile(arr, 5)),
            "mc_p95_813_simulated": float(np.percentile(arr, 95)),
            "mc_min_813_simulated": int(arr.min()),
            "mc_max_813_simulated": int(arr.max()),
            "sum_state_min_813_simulated": int(sum_min_party[p]),
            "sum_state_best_found_813_simulated": int(sum_best_party[p]),
            "non_assembly_ut_2024_baseline_of_6": int(non_asm_baseline_party.get(p, 0)),
            "label": BEST_FOUND_LABEL,
        }
    party_wise = dict(sorted(party_wise.items(), key=lambda kv: (-kv[1]["mc_median_813_simulated"], -kv[1]["actual_2024_seats_543"], kv[0])))

    nat_summary = {
        "disclaimer": PROVISIONAL_NOTICE,
        "seed": int(sim_cfg["seed"]),
        "monte_carlo_draws": n_draws,
        "seats_existing_total": 543,
        "seats_existing_states": 524,
        "seats_existing_uts": 19,
        "seats_expanded_total": 824,
        "seats_expanded_states": 792,
        "seats_expanded_uts": 32,
        "seats_simulated_legislative_31": sim_total_seats,
        "seats_non_assembly_ut_unsimulated_5": non_asm_total_seats,
        "non_assembly_ut_note": (
            "5 UTs without Legislative Assemblies (A&N Islands, Chandigarh, DNH&DD, Ladakh, Lakshadweep) "
            "expand from 6 to 11 seats. Because Form 20 booth PDFs are geo-blocked and no AC segments exist, "
            "those 11 seats are NOT simulated by ReCom; 2024 ECI #33 PC winners (6 seats) are reported separately "
            "alongside 5 unsimulated expansion seats."
        ),
        "validation_summary_543_pcs": {
            "PASS": int((val_sum["pc_status"] == "PASS").sum()),
            "FAIL": int((val_sum["pc_status"] == "FAIL").sum()),
            "NO_ASSEMBLY_SEGMENTS": int((val_sum["pc_status"] == "NO_ASSEMBLY_SEGMENTS").sum()),
            "UNCONTESTED_NO_VOTE_DATA": int((val_sum["pc_status"] == "UNCONTESTED_NO_VOTE_DATA").sum()),
        },
        "postal_votes_total_separate": int(round(postal_df["postal_votes"].sum())),
        "sc_st_provisional_824": {
            "sc_seats_provisional": int(res_df["sc_seats_provisional"].sum()),
            "st_seats_provisional": int(res_df["st_seats_provisional"].sum()),
            "gen_seats_provisional": int(res_df["gen_seats_provisional"].sum()),
            "method_note": "PROVISIONAL ASSUMPTION: proportional to Census 2011 SC/ST population share per State/UT (ROUND_HALF_UP).",
        },
        "comparison_2019_vs_2024_pc_level_only": {
            "note": "PC-level summary comparison only — never joined to 2024 on booth number (Data Rule 7).",
            "alliance_2019_mapped_with_2024_config": actual_2019_a,
            "alliance_2024_actual": {k: int(v) for k, v in actual_2024_all_a.items()},
        },
        "alliance_wise": alliance_wise,
        "party_wise": party_wise,
        "surat_uncontested_caveat": (
            "Gujarat PC-24 (Surat) was elected unopposed (BJP) in 2024 and carries NO vote data (NaN, never 0). "
            "Four Surat simulation units (ACs 155, 159, 9160, 9166) are flagged uncontested=True."
        ),
    }

    with open(PROC / "india_national_summary.json", "w", encoding="utf-8") as fh:
        json.dump(nat_summary, fh, indent=2)

    # Flat CSV for quick spreadsheet inspection
    nat_rows = []
    for a, info in alliance_wise.items():
        nat_rows.append({"level": "alliance", "name": a, "alliance_2024": a, **info})
    for p, info in party_wise.items():
        nat_rows.append({"level": "party", "name": p, "alliance_2024": info["alliance_2024_config"], **{k: v for k, v in info.items() if k != "alliance_2024_config"}})
    pd.DataFrame(nat_rows).to_csv(PROC / "india_national_summary.csv", index=False)

    # Detailed Goa ensemble summary (2 -> 3 seats)
    goa_sim = raw_by_slug["goa"]
    with open(PROC / "state_sample_maps" / "goa.json", "r", encoding="utf-8") as fh:
        goa_samples = json.load(fh)
    goa_summary = {
        "disclaimer": PROVISIONAL_NOTICE,
        "slug": "goa",
        "state_ut": "Goa",
        "existing_seats": 2,
        "expanded_seats": 3,
        "pop_2011_exact": 1458545,
        "north_goa_dist_2011": 818008,
        "south_goa_dist_2011": 640537,
        "sc_2011": 25449,
        "st_2011": 149275,
        "sc_seats_provisional": int(res_df.loc["goa", "sc_seats_provisional"]),
        "st_seats_provisional": int(res_df.loc["goa", "st_seats_provisional"]),
        "gen_seats_provisional": int(res_df.loc["goa", "gen_seats_provisional"]),
        "postal_votes_separate_goa": int(round(postal_by_slug.get("goa", 0))),
        "effective_epsilon": goa_sim["effective_epsilon"],
        "n_plans": goa_sim["n_plans"],
        "mean_polsby_popper": goa_sim["mean_polsby_popper"],
        "median_district_splits": goa_sim["median_district_splits"],
        "party_summary": goa_sim["party_summary"],
        "alliance_summary": goa_sim["alliance_summary"],
        "samples": goa_samples["samples"],
        "actual_2024_party": {k: int(v) for k, v in winners_2024[winners_2024["slug"] == "goa"]["party"].value_counts().to_dict().items()},
    }
    with open(PROC / "goa_ensemble_summary.json", "w", encoding="utf-8") as fh:
        json.dump(goa_summary, fh, indent=2)
    goa_rows = []
    for a, info in goa_sim["alliance_summary"].items():
        goa_rows.append({"level": "alliance", "name": a, **info})
    for p, info in goa_sim["party_summary"].items():
        goa_rows.append({"level": "party", "name": p, **info})
    pd.DataFrame(goa_rows).to_csv(PROC / "goa_ensemble_summary.csv", index=False)

    print("=== NATIONAL 824-SEAT PROVISIONAL SIMULATION SUMMARY ===")
    print(f"Simulated legislative seats: {sim_total_seats} (31 States/UTs) + Non-assembly UTs: {non_asm_total_seats} (5 UTs) = {sim_total_seats + non_asm_total_seats}")
    print("\nAlliance-wise (813 simulated seats; 2000 MC draws):")
    for a, info in alliance_wise.items():
        print(f"  {a:12s} | 2024 actual(543)={info['actual_2024_seats_543']:3d} | MC median={info['mc_median_813_simulated']:5.1f} (p05-p95: {info['mc_p05_813_simulated']:.0f}-{info['mc_p95_813_simulated']:.0f}) | sum best found={info['sum_state_best_found_813_simulated']:3d} (not max possible) | non-asm UT ref={info['non_assembly_ut_2024_baseline_of_6']}")
    print("\nTop 10 parties (813 simulated seats; 2000 MC draws):")
    for p, info in list(party_wise.items())[:10]:
        print(f"  {p:12s} ({info['alliance_2024_config']:5s}) | 2019={info['actual_2019_seats_pc_only']:3d} | 2024={info['actual_2024_seats_543']:3d} | MC med={info['mc_median_813_simulated']:5.1f} ({info['mc_min_813_simulated']}-{info['mc_max_813_simulated']}) | sum best found={info['sum_state_best_found_813_simulated']:3d}")
    print(f"\nGoa (2->3, n_plans={goa_sim['n_plans']}, eps={goa_sim['effective_epsilon']}):")
    for a, info in goa_sim["alliance_summary"].items():
        print(f"  {a:8s}: med={info['median_seats']:.1f}, range={info['min_seats']}-{info['max_seats']} ({info['label']})")


if __name__ == "__main__":
    main()
