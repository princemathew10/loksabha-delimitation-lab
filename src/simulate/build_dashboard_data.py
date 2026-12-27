"""Precompute compact JSON/GeoJSON payloads for the 4-page static GitHub Pages dashboard.

Reads ONLY existing precomputed outputs (zero ReCom re-runs) and writes to data/processed/dashboard/:
  - national.json
  - current_pcs/<slug>.geojson  (36 States/UTs)
  - ac_units/<slug>.geojson     (31 legislative States/UTs)
  - scenarios/<slug>.json       (31 legislative States/UTs)
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
import warnings
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

from src.seats import PROVISIONAL_NOTICE
from src.simulate.recom import build_party_to_alliance, load_yaml

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parent.parent.parent
RAW_BND = ROOT / "data" / "raw" / "boundaries"
PROC = ROOT / "data" / "processed"
GEO = ROOT / "data" / "geo"
QUAL = ROOT / "data" / "quality"
OUT = PROC / "dashboard"

EXACT_STATE_ALIASES = {
    "ANDAMAN & NICOBAR": "andaman-and-nicobar-islands",
    "ANDAMAN AND NICOBAR ISLANDS": "andaman-and-nicobar-islands",
    "ANDHRA PRADESH": "andhra-pradesh",
    "ARUNACHAL PRADESH": "arunachal-pradesh",
    "ASSAM": "assam",
    "BIHAR": "bihar",
    "CHANDIGARH": "chandigarh",
    "CHHATTISGARH": "chhattisgarh",
    "DADRA & NAGAR HAVELI & DAMAN & DIU": "dadra-and-nagar-haveli-and-daman-and-diu",
    "DADRA AND NAGAR HAVELI AND DAMAN AND DIU": "dadra-and-nagar-haveli-and-daman-and-diu",
    "DADRA & NAGAR HAVELI": "dadra-and-nagar-haveli-and-daman-and-diu",
    "DAMAN & DIU": "dadra-and-nagar-haveli-and-daman-and-diu",
    "DELHI": "delhi",
    "NCT OF DELHI": "delhi",
    "GOA": "goa",
    "GUJARAT": "gujarat",
    "HARYANA": "haryana",
    "HIMACHAL PRADESH": "himachal-pradesh",
    "JAMMU & KASHMIR": "jammu-and-kashmir",
    "JAMMU AND KASHMIR": "jammu-and-kashmir",
    "JHARKHAND": "jharkhand",
    "KARNATAKA": "karnataka",
    "KERALA": "kerala",
    "LADAKH": "ladakh",
    "LAKSHADWEEP": "lakshadweep",
    "MADHYA PRADESH": "madhya-pradesh",
    "MAHARASHTRA": "maharashtra",
    "MANIPUR": "manipur",
    "MEGHALAYA": "meghalaya",
    "MIZORAM": "mizoram",
    "NAGALAND": "nagaland",
    "ODISHA": "odisha",
    "ORISSA": "odisha",
    "PUDUCHERRY": "puducherry",
    "PUNJAB": "punjab",
    "RAJASTHAN": "rajasthan",
    "SIKKIM": "sikkim",
    "TAMIL NADU": "tamil-nadu",
    "TELANGANA": "telangana",
    "TRIPURA": "tripura",
    "UTTAR PRADESH": "uttar-pradesh",
    "UTTARAKHAND": "uttarakhand",
    "WEST BENGAL": "west-bengal",
}

SMALL_SLUGS = {"goa", "delhi", "puducherry", "sikkim", "chandigarh", "lakshadweep", "dadra-and-nagar-haveli-and-daman-and-diu"}


def _norm(s: object) -> str:
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = "".join(c for c in unicodedata.normalize("NFKD", str(s)) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).upper().strip()


def _round_coords(obj):
    if isinstance(obj, float):
        return round(obj, 4)
    if isinstance(obj, list):
        return [_round_coords(x) for x in obj]
    return obj


def _geom_to_compact(geom):
    if geom is None or geom.is_empty:
        return None
    g = json.loads(gpd.GeoSeries([geom]).to_json())["features"][0]["geometry"]
    g["coordinates"] = _round_coords(g["coordinates"])
    return g


def _largest_remainder(shares: dict[str, float], total_seats: int) -> dict[str, int]:
    """Scale proportional shares to integer seats summing to total_seats."""
    raw = {k: v * total_seats for k, v in shares.items()}
    flr = {k: int(math.floor(v)) for k, v in raw.items()}
    rem = total_seats - sum(flr.values())
    order = sorted(raw.keys(), key=lambda k: (raw[k] - flr[k], raw[k]), reverse=True)
    for i in range(rem):
        flr[order[i % len(order)]] += 1
    return {k: v for k, v in flr.items() if v > 0}


def _outlier_stats(vals: np.ndarray) -> dict:
    mean = float(np.mean(vals))
    std = float(np.std(vals))
    med = float(np.median(vals))
    q1 = float(np.percentile(vals, 25))
    q3 = float(np.percentile(vals, 75))
    iqr = q3 - q1
    p05 = float(np.percentile(vals, 5))
    p95 = float(np.percentile(vals, 95))
    best = int(np.max(vals))
    vmin = int(np.min(vals))
    z = (best - mean) / std if std > 1e-9 else 0.0
    is_out = bool((std > 1e-9 and z >= 2.0) or (iqr > 0 and best > q3 + 1.5 * iqr) or (iqr == 0 and std > 0 and best > q3 + 1.0))
    return {
        "mean": round(mean, 2),
        "std": round(std, 2),
        "median": round(med, 2),
        "q1": round(q1, 2),
        "q3": round(q3, 2),
        "iqr": round(iqr, 2),
        "p05": round(p05, 2),
        "p95": round(p95, 2),
        "min": vmin,
        "best_found": best,
        "z_score_best": round(z, 2),
        "is_outlier": is_out,
    }


def main() -> None:
    (OUT / "current_pcs").mkdir(parents=True, exist_ok=True)
    (OUT / "ac_units").mkdir(parents=True, exist_ok=True)
    (OUT / "scenarios").mkdir(parents=True, exist_ok=True)

    alliances_cfg = load_yaml(ROOT / "config" / "alliances.yaml")
    p2a = build_party_to_alliance(alliances_cfg)

    pc_df = pd.read_csv(PROC / "india_2024_pc_results.csv")
    uncont_df = pd.read_csv(PROC / "india_2024_uncontested.csv")
    val_sum = pd.read_csv(QUAL / "validation_summary.csv")
    mcov = pd.read_csv(QUAL / "mapping_coverage.csv")
    state_json = json.loads((PROC / "state_simulation_summary.json").read_text(encoding="utf-8"))
    nat_json = json.loads((PROC / "india_national_summary.json").read_text(encoding="utf-8"))
    ac_votes = pd.read_parquet(PROC / "india_2024_ac_votes_geo_matched.parquet")
    geo_audit = pd.read_csv(QUAL / "ac_geo_match_audit.csv")
    ns_segs = pd.read_csv(QUAL / "non_spatial_special_segments.csv")
    bridges = pd.read_csv(QUAL / "contiguity_bridges.csv")

    # 1) Build PC-level 2024 winners & margins lookup
    contested = pc_df[~pc_df["is_nota"]].copy()
    pc_info: dict[tuple[str, int], dict] = {}
    for (slug, pc_no), grp in contested.groupby(["slug", "pc_no"]):
        g = grp.sort_values("total_votes", ascending=False)
        w = g.iloc[0]
        r2 = g.iloc[1] if len(g) >= 2 else None
        tot_v = int(g["total_votes"].sum())
        mv = int(w["total_votes"] - (r2["total_votes"] if r2 is not None else 0))
        pc_info[(slug, int(pc_no))] = {
            "pc_name": str(w["pc_name"]),
            "winner_party": str(w["party"]),
            "winner_alliance": p2a.get(str(w["party"]).upper(), "OTHER"),
            "runner_up_party": str(r2["party"]) if r2 is not None else "",
            "margin_votes": mv,
            "margin_pct": round(100.0 * mv / max(1, tot_v), 2),
            "total_votes": tot_v,
            "postal_votes": int(g["postal_votes"].sum()),
            "uncontested": False,
        }
    for _, u in uncont_df.iterrows():
        pc_info[(u["slug"], int(u["pc_no"]))] = {
            "pc_name": str(u["pc_name"]),
            "winner_party": str(u["winner_party_uncontested"]),
            "winner_alliance": p2a.get(str(u["winner_party_uncontested"]).upper(), "OTHER"),
            "runner_up_party": "",
            "margin_votes": None,
            "margin_pct": None,
            "total_votes": None,
            "postal_votes": None,
            "uncontested": True,
        }

    val_map = {(r.slug, int(r.pc_no)): r.pc_status for r in val_sum.itertuples(index=False)}
    state_name_to_slug = {s["state_ut"]: s["slug"] for s in state_json["states"]}
    mcov["slug"] = mcov["state_ut"].map(state_name_to_slug)
    mcov_map = {
        (r.slug, int(r.pc_no)): {
            "pct_A": None if pd.isna(r.pct_A_OFFICIAL) else float(r.pct_A_OFFICIAL),
            "pct_B": None if pd.isna(r.pct_B_VILLAGE_WARD) else float(r.pct_B_VILLAGE_WARD),
            "pct_C": None if pd.isna(r.pct_C_APPROXIMATE) else float(r.pct_C_APPROXIMATE),
            "pct_D": None if pd.isna(r.pct_D_UNMAPPED) else float(r.pct_D_UNMAPPED),
        }
        for r in mcov.dropna(subset=["slug", "pc_no"]).itertuples(index=False)
    }

    # 2) Export current_pcs/<slug>.geojson (36 files)
    lgd_pc = gpd.read_parquet(RAW_BND / "LGD_Parliament_Constituencies.parquet").to_crs("EPSG:4326")
    lgd_pc["slug"] = lgd_pc["st_name"].map(lambda s: EXACT_STATE_ALIASES.get(_norm(s), ""))
    lgd_pc = lgd_pc[lgd_pc["slug"] != ""].copy()
    pc_bytes = 0
    for st in state_json["states"]:
        slug = st["slug"]
        sub = lgd_pc[lgd_pc["slug"] == slug].copy()
        tol = 0.002 if slug in SMALL_SLUGS else 0.010
        sub["geometry"] = sub.geometry.simplify(tol, preserve_topology=True)
        feats = []
        for _, r in sub.iterrows():
            pc_no_raw = pd.to_numeric(r.get("pc_no"), errors="coerce")
            if pd.isna(pc_no_raw) or int(pc_no_raw) <= 0:
                continue
            pc_no = int(pc_no_raw)
            info = pc_info.get((slug, pc_no), {
                "pc_name": str(r.get("pc_name", "")),
                "winner_party": "MISSING",
                "winner_alliance": "OTHER",
                "runner_up_party": "",
                "margin_votes": None,
                "margin_pct": None,
                "total_votes": None,
                "postal_votes": None,
                "uncontested": False,
            })
            mc = mcov_map.get((slug, pc_no), {"pct_A": None, "pct_B": None, "pct_C": None, "pct_D": None})
            geom = _geom_to_compact(r.geometry)
            if geom is None:
                continue
            feats.append({
                "type": "Feature",
                "properties": {
                    "pc_no": pc_no,
                    **info,
                    "val_status": val_map.get((slug, pc_no), "MISSING"),
                    **mc,
                },
                "geometry": geom,
            })
        fp = OUT / "current_pcs" / f"{slug}.geojson"
        fp.write_text(json.dumps({"type": "FeatureCollection", "slug": slug, "features": feats}, separators=(",", ":")), encoding="utf-8")
        pc_bytes += fp.stat().st_size

    # 3) Export ac_units/<slug>.geojson (31 legislative files)
    units = gpd.read_parquet(GEO / "india_ac_simulation_units.parquet").to_crs("EPSG:4326")
    ac_non_nota = ac_votes[~ac_votes["is_nota"]].copy()
    ac_non_nota["alliance"] = ac_non_nota["party"].str.upper().map(lambda p: p2a.get(p, "OTHER"))
    ac_win: dict[tuple[str, int], dict] = {}
    for (slug, ac_no), grp in ac_non_nota.groupby(["slug", "ac_no"]):
        p_agg = grp.groupby("party")["evm_votes"].sum().sort_values(ascending=False)
        a_agg = grp.groupby("alliance")["evm_votes"].sum().sort_values(ascending=False)
        tot = int(p_agg.sum())
        w_p = str(p_agg.index[0])
        mv = int(p_agg.iloc[0] - (p_agg.iloc[1] if len(p_agg) >= 2 else 0))
        ac_win[(slug, int(ac_no))] = {
            "winner_party": w_p,
            "winner_alliance": str(a_agg.index[0]),
            "margin_votes": mv,
            "margin_pct": round(100.0 * mv / max(1, tot), 2),
            "total_evm_votes": tot,
        }

    ac_bytes = 0
    for slug in sorted(units["slug"].unique()):
        sub = units[units["slug"] == slug].copy()
        tol = 0.002 if slug in SMALL_SLUGS else 0.012
        sub["geometry"] = sub.geometry.simplify(tol, preserve_topology=True)
        feats = []
        for _, r in sub.iterrows():
            ac_no = int(r["ac_no"])
            uncont = bool(r["uncontested"])
            w = ac_win.get((slug, ac_no)) if not uncont else None
            geom = _geom_to_compact(r.geometry)
            if geom is None:
                continue
            feats.append({
                "type": "Feature",
                "properties": {
                    "ac_no": ac_no,
                    "ac_name": str(r["ac_name"]),
                    "pc_no": int(r["pc_no"]),
                    "pop_2011": int(r["pop_2011"]),
                    "winner_party": "UNCONTESTED" if uncont else (w["winner_party"] if w else "MISSING"),
                    "winner_alliance": "UNCONTESTED" if uncont else (w["winner_alliance"] if w else "MISSING"),
                    "margin_votes": None if (uncont or not w) else w["margin_votes"],
                    "margin_pct": None if (uncont or not w) else w["margin_pct"],
                    "total_evm_votes": None if (uncont or not w) else w["total_evm_votes"],
                    "mapping_category": str(r["mapping_category"]),
                    "uncontested": uncont,
                },
                "geometry": geom,
            })
        fp = OUT / "ac_units" / f"{slug}.geojson"
        fp.write_text(json.dumps({"type": "FeatureCollection", "slug": slug, "features": feats}, separators=(",", ":")), encoding="utf-8")
        ac_bytes += fp.stat().st_size

    # 4) Export scenarios/<slug>.json (31 legislative files)
    sc_bytes = 0
    st_lookup = {s["slug"]: s for s in state_json["states"]}
    for slug in sorted(units["slug"].unique()):
        st = st_lookup[slug]
        edf = pd.read_csv(PROC / "ensembles" / f"{slug}.csv")
        smeta = json.loads((PROC / "state_sample_maps" / f"{slug}.json").read_text(encoding="utf-8"))

        # 2024 EVM vote shares in this state (party & alliance)
        sv = ac_non_nota[ac_non_nota["slug"] == slug]
        sv_tot = float(sv["evm_votes"].sum()) if not sv.empty else 0.0
        p_shares = (sv.groupby("party")["evm_votes"].sum() / max(1.0, sv_tot)).sort_values(ascending=False).to_dict() if sv_tot > 0 else {}
        a_shares = (sv.groupby("alliance")["evm_votes"].sum() / max(1.0, sv_tot)).sort_values(ascending=False).to_dict() if sv_tot > 0 else {}
        exp_seats = int(st["expanded_seats"])

        # Top parties by max seats in ensemble or vote share
        party_cols = [c for c in edf.columns if c.startswith("party_") and c != "party_UNCONTESTED"]
        party_cols.sort(key=lambda c: (-float(edf[c].max()), -float(edf[c].mean())))
        top_p_cols = [c for c in party_cols if edf[c].max() > 0][:10]
        top_parties = [c[len("party_"):] for c in top_p_cols]

        # Compact plans array: [plan_id, pop_dev_pct, mean_pp, dist_splits, alliance_dict, party_dict]
        plans = []
        for _, row in edf.iterrows():
            ad = {a: int(row[f"alliance_{a}"]) for a in ("NDA", "INDIA", "OTHER") if f"alliance_{a}" in edf.columns}
            if "party_UNCONTESTED" in edf.columns and int(row["party_UNCONTESTED"]) > 0:
                ad["UNCONTESTED"] = int(row["party_UNCONTESTED"])
            pd_row = {c[len("party_"):]: int(row[c]) for c in top_p_cols if int(row[c]) > 0}
            plans.append([
                int(row["plan_id"]),
                round(float(row["pop_dev_max"]) * 100.0, 2),
                round(float(row["mean_polsby_popper"]), 3),
                int(row["district_splits"]),
                ad,
                pd_row,
            ])

        # Augment sample seat metadata with margin_pct & fragile (<5%)
        samples_aug = {}
        for skey, sdata in smeta["samples"].items():
            seats_aug = {}
            fragile_cnt = 0
            for sno, si in sdata["seats"].items():
                tv = int(si["total_evm_votes"] or 0)
                mv = int(si["margin_votes_evm"] or 0)
                mp = round(100.0 * mv / tv, 2) if (tv > 0 and si["winner_party"] != "UNCONTESTED") else None
                is_frag = bool(mp is not None and mp < 5.0)
                if is_frag:
                    fragile_cnt += 1
                seats_aug[sno] = {**si, "margin_pct": mp, "fragile": is_frag}
            samples_aug[skey] = {**sdata, "fragile_seats_count": fragile_cnt, "seats": seats_aug}

        # Outlier flags
        outliers_a = {a: _outlier_stats(edf[f"alliance_{a}"].to_numpy(dtype=float)) for a in ("NDA", "INDIA", "OTHER") if f"alliance_{a}" in edf.columns}
        outliers_p = {p: _outlier_stats(edf[f"party_{p}"].to_numpy(dtype=float)) for p in top_parties}

        vote_share_2024 = {
            "alliances": {a: {"vote_share_pct": round(100.0 * a_shares.get(a, 0.0), 2), "prop_seats_expanded": round(exp_seats * a_shares.get(a, 0.0), 2)} for a in ("NDA", "INDIA", "OTHER")},
            "parties": {p: {"vote_share_pct": round(100.0 * p_shares.get(p, 0.0), 2), "prop_seats_expanded": round(exp_seats * p_shares.get(p, 0.0), 2)} for p in sorted(set(top_parties) | set(list(p_shares.keys())[:8]))},
        }

        payload = {
            "disclaimer": PROVISIONAL_NOTICE,
            "slug": slug,
            "state_ut": st["state_ut"],
            "existing_seats": int(st["existing_seats"]),
            "expanded_seats": exp_seats,
            "effective_epsilon": float(st["effective_epsilon"]),
            "n_plans": len(plans),
            "min_pop_dev_pct": round(float(edf["pop_dev_max"].min() * 100.0), 2),
            "max_pop_dev_pct": round(float(edf["pop_dev_max"].max() * 100.0), 2),
            "min_pp": round(float(edf["mean_polsby_popper"].min()), 3),
            "max_pp": round(float(edf["mean_polsby_popper"].max()), 3),
            "top_parties": top_parties,
            "vote_share_2024": vote_share_2024,
            "outliers": {"alliances": outliers_a, "parties": outliers_p},
            "samples": samples_aug,
            "plans": plans,
        }
        fp = OUT / "scenarios" / f"{slug}.json"
        fp.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
        sc_bytes += fp.stat().st_size

    # 5) Build national.json with 2024 actual + expanded (incl. ILLUSTRATIVE scaled 5 non-assembly UTs) + Page 4 metadata
    mcov_state = {}
    for st in state_json["states"]:
        sub = mcov[mcov["slug"] == st["slug"]]
        mcov_state[st["slug"]] = {
            "pct_A": round(float(sub["pct_A_OFFICIAL"].dropna().mean()), 2) if sub["pct_A_OFFICIAL"].notna().any() else None,
            "pct_B": round(float(sub["pct_B_VILLAGE_WARD"].dropna().mean()), 2) if sub["pct_B_VILLAGE_WARD"].notna().any() else None,
            "pct_C": round(float(sub["pct_C_APPROXIMATE"].dropna().mean()), 2) if sub["pct_C_APPROXIMATE"].notna().any() else None,
            "pct_D": round(float(sub["pct_D_UNMAPPED"].dropna().mean()), 2) if sub["pct_D_UNMAPPED"].notna().any() else None,
        }

    states_enriched = []
    illustrative_ut_alliance = {"NDA": 0, "INDIA": 0, "OTHER": 0}
    illustrative_ut_party: dict[str, int] = {}
    for st in state_json["states"]:
        slug = st["slug"]
        entry = {**st, "mapping_coverage": mcov_state[slug]}
        if not st["has_assembly"]:
            # Scale 2024 state/UT vote shares to expanded seats — explicitly ILLUSTRATIVE, NOT A FORECAST
            ut_rows = contested[contested["slug"] == slug].copy()
            ut_rows["alliance"] = ut_rows["party"].str.upper().map(lambda p: p2a.get(p, "OTHER"))
            tot_v = float(ut_rows["total_votes"].sum())
            p_sh = (ut_rows.groupby("party")["total_votes"].sum() / max(1.0, tot_v)).to_dict()
            a_sh = (ut_rows.groupby("alliance")["total_votes"].sum() / max(1.0, tot_v)).to_dict()
            p_scaled = _largest_remainder(p_sh, int(st["expanded_seats"]))
            a_scaled = _largest_remainder(a_sh, int(st["expanded_seats"]))
            for k, v in a_scaled.items():
                illustrative_ut_alliance[k] = illustrative_ut_alliance.get(k, 0) + v
            for k, v in p_scaled.items():
                illustrative_ut_party[k] = illustrative_ut_party.get(k, 0) + v
            entry["illustrative_scaled_alliance"] = a_scaled
            entry["illustrative_scaled_party"] = p_scaled
            entry["illustrative_label"] = "ILLUSTRATIVE, NOT A FORECAST"
        states_enriched.append(entry)

    # Top sources & license audit for Page 4
    sources_table = [
        {"name": "Constitution (107th Amendment) Act, 2026", "url": "https://egazette.gov.in/WriteReadData/2026/278682.pdf", "type": "Official Gazette", "license": "Public Act", "note": "Assented 12 Dec 2026; CG-DL-E-12122026-278682"},
        {"name": "Delimitation Act, 2026 (Act No. 23 of 2026)", "url": "https://egazette.gov.in/WriteReadData/2026/278681.pdf", "type": "Official Gazette", "license": "Public Act", "note": "50% round-half-up seat formula; Census 2011 basis"},
        {"name": "Commencement Notification S.O. 6788(E)", "url": "https://egazette.gov.in/WriteReadData/2026/278701.pdf", "type": "Official Gazette", "license": "Public Record", "note": "Delimitation Act, 2026 commencement"},
        {"name": "UT Laws (Amendment) Act, 2026 & S.O. 6789(E)", "url": "https://egazette.gov.in/WriteReadData/2026/278680.pdf", "type": "Official Gazette", "license": "Public Act", "note": "Act No. 22 of 2026 (commencement: 278702.pdf)"},
        {"name": "PIB FAQs on Delimitation Act, 2026 (16 Dec 2026)", "url": "https://www.pib.gov.in/PressReleasePage.aspx?PRID=2350310", "type": "Official PIB", "license": "Public Record", "note": "Press release PRID=2350310 (assent note: PRID=2348833)"},
        {"name": "ECI GE-2024 Report #33 (PC Detailed Results)", "url": "https://www.eci.gov.in/eci-backend/public/all_files/GE-2024-statistical-report/33-Constituency-Wise-Detailed-Result.xls", "type": "Official ECI", "license": "GODL-India", "note": "542 contested PCs; EVM & postal votes kept separate"},
        {"name": "ECI GE-2024 Report #34 (Assembly Segments)", "url": "https://www.eci.gov.in/eci-backend/public/all_files/GE-2024-statistical-report/34-Details-Of-Assembly-Segment-Of-PC.xls", "type": "Official ECI", "license": "GODL-India", "note": "4,134 unique AC rows; validated to 0 diff vs Report #33"},
        {"name": "ECI GE-2024 Report #2A (Surat Uncontested)", "url": "https://www.eci.gov.in/eci-backend/public/all_files/GE-2024-statistical-report/2A-Constituency-Data-Summery-Report-For-pc-Surat.xls", "type": "Official ECI", "license": "GODL-India", "note": "PC-24 Surat uncontested (BJP); NaN votes, never zero"},
        {"name": "SOI States, Districts, Subdistricts & LGD ACs/PCs", "url": "https://data.bharatlas.com/admin/states/SOI_States.8d6d1ef2.parquet", "type": "Boundary Mirror", "license": "CC0-1.0 / CC-BY-4.0", "note": "Govt of India external borders (36 clean States/UTs)"},
        {"name": "Census 2011 Revised District/Goa PCA", "url": "https://www.populationindia.com/data/pca-districts-2011.csv", "type": "ORGI Mirror", "license": "Public Record", "note": "Exact 1,210,854,977 pop; Goa 334 villages + 70 towns = 1,458,545"},
        {"name": "TCPD 2019 Lok Sabha (via yashveeeeeeer/india-geodata)", "url": "https://github.com/yashveeeeeeer/india-geodata", "type": "Comparison Only", "license": "TCPD Non-Commercial / CC0-1.0", "note": "PC-level 2019 comparison only; never booth-joined"},
        {"name": "amche-atlas Goa LGD Crosswalks", "url": "https://github.com/publicmap/amche-atlas", "type": "Crosswalk", "license": "Unlicense", "note": "Maps Goa villages/CTs/wards to ACs 1–40"},
    ]
    repo_audit = [
        {"repo": "s1d-labs/form20", "license": "null (none)", "status": "Not reused (URL lookup only)"},
        {"repo": "divij-sinha/india-elections", "license": "MIT", "status": "Inspected only (Goa absent)"},
        {"repo": "yashveeeeeeer/india-geodata", "license": "CC BY 4.0 docs / CC0-1.0 datasets", "status": "Only CC0-1.0 Districts_2011 & TCPD 2019 PC comparison"},
        {"repo": "Vonter/india-polling-stations", "license": "null (none)", "status": "Not reused (Karnataka only)"},
        {"repo": "datameet/maps", "license": "MIT repo / CC BY-SA 2.5 IN", "status": "Checked & discarded (missing Gujarat urban ACs)"},
    ]

    national_payload = {
        "disclaimer": PROVISIONAL_NOTICE,
        "national": nat_json,
        "illustrative_non_assembly_uts_11": {
            "label": "ILLUSTRATIVE, NOT A FORECAST",
            "alliances": illustrative_ut_alliance,
            "parties": illustrative_ut_party,
        },
        "states": states_enriched,
        "party_colors": alliances_cfg["party_colors"],
        "alliance_colors": alliances_cfg["alliance_colors"],
        "geo_match_audit": geo_audit.to_dict("records"),
        "non_spatial_special_segments_count": int(len(ns_segs)),
        "non_spatial_special_segments_votes": int(ns_segs["evm_votes"].sum()) if not ns_segs.empty else 0,
        "contiguity_bridges_count": int(len(bridges)),
        "sources": sources_table,
        "repo_license_audit": repo_audit,
        "explicit_limits": [
            "Past votes do not predict future votes.",
            "Candidates and alliances change.",
            "Postal votes are not placed by booth.",
            "This is not an official delimitation.",
        ],
    }
    nat_path = OUT / "national.json"
    nat_path.write_text(json.dumps(national_payload, separators=(",", ":")), encoding="utf-8")

    tot_mb = (pc_bytes + ac_bytes + sc_bytes + nat_path.stat().st_size) / (1024 * 1024)
    print(f"DONE build_dashboard_data: national={nat_path.stat().st_size // 1024}KB, "
          f"current_pcs={pc_bytes // 1024}KB (36), ac_units={ac_bytes // 1024}KB (31), "
          f"scenarios={sc_bytes // 1024}KB (31), TOTAL={tot_mb:.2f} MB")


if __name__ == "__main__":
    main()
