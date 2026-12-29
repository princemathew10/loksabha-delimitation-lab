"""Precompute compact JSON/GeoJSON payloads and all-36 State/UT analysis for the GitHub Pages dashboard.

Reads ONLY existing precomputed outputs (zero ReCom re-runs) and writes:
  - data/processed/dashboard/national.json
      (incl. state_insights for all 36 States/UTs, national_insights, quality_insights, glossary)
  - data/processed/dashboard/current_pcs/<slug>.geojson  (36 States/UTs)
  - data/processed/dashboard/ac_units/<slug>.geojson     (31 legislative States/UTs)
  - data/processed/dashboard/scenarios/<slug>.json       (31 legislative States/UTs)
  - docs/all_states_analysis.md                          (structured report covering all 36 States/UTs)
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
import warnings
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

SMALL_SLUGS = {
    "goa", "delhi", "puducherry", "sikkim", "chandigarh",
    "lakshadweep", "dadra-and-nagar-haveli-and-daman-and-diu",
}

REGIONS: dict[str, list[str]] = {
    "North India": ["uttar-pradesh", "rajasthan", "haryana", "punjab", "himachal-pradesh", "uttarakhand"],
    "West India": ["maharashtra", "gujarat", "goa"],
    "South India": ["tamil-nadu", "karnataka", "andhra-pradesh", "telangana", "kerala"],
    "East India": ["west-bengal", "bihar", "odisha", "jharkhand"],
    "Central India": ["madhya-pradesh", "chhattisgarh"],
    "Northeast India": ["assam", "arunachal-pradesh", "manipur", "meghalaya", "mizoram", "nagaland", "sikkim", "tripura"],
    "Union Territories": [
        "delhi", "jammu-and-kashmir", "puducherry",
        "andaman-and-nicobar-islands", "chandigarh",
        "dadra-and-nagar-haveli-and-daman-and-diu", "ladakh", "lakshadweep",
    ],
}

GLOSSARY = [
    {
        "term": "50% Round-Half-Up Seat Rule",
        "formula": "New seats = round half up (2024 seats × 1.5)",
        "definition": "Every State and UT grows by half its current Lok Sabha seats, rounding .5 upward.",
        "example": "Odisha has 21 seats; 21 × 1.5 = 31.5, which rounds up to 32. Across India, 543 becomes 824 (792 States + 32 UTs).",
    },
    {
        "term": "GerryChain ReCom (MCMC Ensemble)",
        "formula": "Merge 2 neighboring seats → draw a random spanning tree → cut into 2 balanced seats",
        "definition": "A computer algorithm (ReCombination Markov Chain Monte Carlo) that repeatedly redraws pairs of neighboring constituencies to generate hundreds of valid, contiguous alternative maps without favoring any party.",
        "example": "After a warm-up period ('burn-in'), every saved map represents a valid alternative layout that obeys contiguity and population limits.",
    },
    {
        "term": "Ensemble, Median & Typical Range (middle 90%)",
        "formula": "Median = 50th percentile; Typical range = 5th to 95th percentile (p05–p95)",
        "definition": "Instead of trusting one single map, we look at the whole batch (ensemble) of valid maps. The median is the middle outcome, and the middle 90% range shows what happens on 9 out of 10 random maps.",
        "example": "If an alliance has median 421 and middle 90% range 414–427, typical redraws move it by only about ±6 seats.",
    },
    {
        "term": "'Best Found' vs 'Maximum Possible'",
        "formula": "Best found = highest seat count observed inside our sampled maps",
        "definition": "Because there are astronomically many ways to draw maps, a sample can never prove the absolute theoretical maximum. We always report 'best found', never 'maximum possible'.",
        "example": "Adding up each state's single luckiest map gives a theoretical high across states that is unlikely to occur all at once.",
    },
    {
        "term": "Population Tolerance (±%)",
        "formula": "|Seat Pop − Ideal Pop| ÷ Ideal Pop ≤ Tolerance",
        "definition": "How far a simulated seat's Census 2011 population is allowed to differ from the state's exact average (state population ÷ new seat count). Default target is ±10%.",
        "example": "When only large assembly segments (ACs) are available — e.g., UP has 403 ACs for 120 seats (3.4 per seat) — hitting ±10% is mathematically rigid, so the algorithm logs a wider feasible tolerance.",
    },
    {
        "term": "Polsby-Popper Compactness (0 to 1)",
        "formula": "4 × π × Area ÷ (Perimeter²)",
        "definition": "A shape score comparing a seat's area to its border length. A perfect circle scores 1.0; stretched, jagged, or heavily winding shapes score closer to 0.0.",
        "example": "Coastal or island states naturally score lower (0.10–0.20) than compact landlocked states (0.20–0.30).",
    },
    {
        "term": "Fragile Seat (<5% Margin)",
        "formula": "(Winner votes − Runner-up votes) ÷ Total EVM votes < 5%",
        "definition": "A close constituency where less than 5% of EVM voters separate first and second place. Small shifts in turnout, candidates, or postal ballots could flip these seats.",
        "example": "A seat won by 12,000 votes out of 400,000 (3.0% margin) is flagged fragile.",
    },
    {
        "term": "Proportional Share & Seat Bonus",
        "formula": "Expected seats = Expanded seats × 2024 EVM vote share",
        "definition": "Shows how many seats a party or alliance would win if seats matched its exact statewide vote share. Winner-take-all voting usually gives the leading force a 'seat bonus' above this number.",
        "example": "Winning 45% of votes in a 40-seat state gives a proportional share of 18 seats, though geographically widespread support can yield 28+ seats.",
    },
    {
        "term": "Statistical Outlier / Possible Gerrymandering",
        "formula": "z-score = (Best − Mean) ÷ SD ≥ 2.0  OR  Best > Q3 + 1.5 × IQR",
        "definition": "A red warning flag when a map's seat count for one party sits unusually far above the normal batch of valid maps (2+ standard deviations above the mean, or beyond the Tukey IQR fence).",
        "example": "An outlier flag is a statistical alert that a specific map looks unusually lopsided — it is not proof of political intent.",
    },
    {
        "term": "Validation Gate & Mapping Confidence (A / B / C / D)",
        "formula": "Sum of AC EVM votes + PC postal votes == Official ECI PC total (diff = 0)",
        "definition": "Only constituencies whose sub-unit totals match official ECI results with zero error enter the simulator. Mapping tags show spatial precision: A (official booth area), B (exact village/ward), C (Voronoi approx.), D (parent assembly segment fallback).",
        "example": "All 536 contested assembly-segment PCs pass with 0 vote difference. Because CEO Form 20 booth PDFs returned HTTP 403 from cloud IPs, votes sit at Category D.",
    },
]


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
    is_out = bool(
        (std > 1e-9 and z >= 2.0)
        or (iqr > 0 and best > q3 + 1.5 * iqr)
        or (iqr == 0 and std > 0 and best > q3 + 1.0)
    )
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


def _leading_alliance(counts: dict[str, float]) -> tuple[str, float]:
    best = max(("NDA", "INDIA", "OTHER"), key=lambda a: counts.get(a, 0))
    return best, float(counts.get(best, 0))


def _build_state_insight_cards(
    st: dict,
    scen: dict | None,
    ns_votes_for_state: int,
    bridges_for_state: int,
) -> list[dict]:
    """Generate 3 concise, plain-English insight cards for ANY State or UT (all 36)."""
    name = st["state_ut"]
    ex_s = int(st["existing_seats"])
    exp_s = int(st["expanded_seats"])
    delta = exp_s - ex_s
    pop = int(st["pop_2011"])
    ideal_pop = round(pop / exp_s)
    sc_s = int(st["sc_seats_provisional"])
    st_s = int(st["st_seats_provisional"])
    postal = int(st["postal_votes_separate"])

    if not st["has_assembly"]:
        ill_a = st.get("illustrative_scaled_alliance", {})
        top_a, top_v = _leading_alliance(ill_a)
        act_a, act_v = _leading_alliance({
            "NDA": st["actual_2024_NDA"],
            "INDIA": st["actual_2024_INDIA"],
            "OTHER": st["actual_2024_OTHER"],
        })
        return [
            {
                "title": "Seat Expansion & 2024 Baseline",
                "badge": "ILLUSTRATIVE, NOT A FORECAST",
                "tone": "warn",
                "text": (
                    f"{name} grows from {ex_s} to {exp_s} seat{'s' if exp_s != 1 else ''} (+{delta}), "
                    f"averaging {ideal_pop:,} people per seat (Census 2011). In 2024, {act_a} won {int(act_v)}/{ex_s}; "
                    f"scaling 2024 vote share proportionally puts {top_a} at {int(top_v)}/{exp_s} (illustrative only, not a forecast)."
                ),
            },
            {
                "title": "Why No Map Redraw Was Simulated",
                "badge": "NO SUB-PC VOTE UNITS",
                "tone": "gray",
                "text": (
                    f"This Union Territory has no Legislative Assembly segments, and official booth-level Form 20 PDFs "
                    f"returned HTTP 403 (geo-blocked) from cloud servers. We refuse to invent fake split-seat boundaries "
                    f"without verified sub-constituency vote data."
                ),
            },
            {
                "title": "SC/ST Assumption & Postal Ballots",
                "badge": "PROVISIONAL",
                "tone": "info",
                "text": (
                    f"Proportional Census 2011 reservation gives {sc_s} SC and {st_s} ST reserved seat(s) out of {exp_s} "
                    f"(assumption only — Delimitation Commission decides). {postal:,} postal votes are kept separate at UT level."
                ),
            },
        ]

    # Legislative State / UT (31 entities)
    act_a, act_v = _leading_alliance({
        "NDA": st["actual_2024_NDA"],
        "INDIA": st["actual_2024_INDIA"],
        "OTHER": st["actual_2024_OTHER"],
    })
    sim_a_med = {
        "NDA": st["sim_NDA_median"] or 0,
        "INDIA": st["sim_INDIA_median"] or 0,
        "OTHER": st["sim_OTHER_median"] or 0,
    }
    sim_top_a, sim_top_v = _leading_alliance(sim_a_med)
    # Swing calculation across NDA, INDIA, OTHER
    swings = {
        "NDA": int((st["sim_NDA_max_best_found"] or 0) - (st["sim_NDA_min"] or 0)),
        "INDIA": int((st["sim_INDIA_max_best_found"] or 0) - (st["sim_INDIA_min"] or 0)),
        "OTHER": int((st["sim_OTHER_max_best_found"] or 0) - (st["sim_OTHER_min"] or 0)),
    }
    max_sw_a = max(swings, key=lambda k: swings[k])
    max_sw = swings[max_sw_a]

    # Fragile seats on compact median sample map
    med_sample = scen["samples"]["sample_1_compact_median"] if scen else None
    frag_cnt = int(med_sample["fragile_seats_count"]) if med_sample else 0
    eps_pct = round(float(st["effective_epsilon"]) * 100)
    acs_per_seat = round(int(st["n_units"]) / max(1, exp_s), 2)
    pp = float(st["mean_polsby_popper"])
    n_plans = int(st["n_plans"])

    # Card 1: Seats & Leading Force
    c1 = (
        f"{name} expands from {ex_s} to {exp_s} seats (+{delta}), averaging {ideal_pop:,} people per seat (Census 2011). "
        f"In 2024, {act_a} led with {int(act_v)}/{ex_s}; across {n_plans} valid redrawn maps, {sim_top_a} leads with a median "
        f"of {sim_top_v:g}/{exp_s} (NDA {sim_a_med['NDA']:g}, INDIA {sim_a_med['INDIA']:g}, OTHER {sim_a_med['OTHER']:g})."
    )

    # Card 2: Boundary Swing & Fragility
    if max_sw == 0:
        c2 = (
            f"Redrawing lines produced zero seat swings (0-seat spread across all {n_plans} maps), meaning 2024 support "
            f"is geographically decisive under these building units. The compact median map has {frag_cnt} fragile seat(s) "
            f"won by less than 5% of EVM votes."
        )
        c2_tone = "ok"
        c2_badge = "STABLE OUTCOME"
    else:
        c2 = (
            f"Purely from redrawing boundaries on identical 2024 votes, {max_sw_a} swings by {max_sw} seat(s) "
            f"(from {int(st[f'sim_{max_sw_a}_min'] or 0)} to {int(st[f'sim_{max_sw_a}_max_best_found'] or 0)} best found — not max possible). "
            f"The compact median map contains {frag_cnt} fragile seat(s) with EVM margins under 5%."
        )
        c2_tone = "warn" if (max_sw >= 4 or frag_cnt >= 3) else "info"
        c2_badge = f"±{max_sw} SEAT SWING" if max_sw > 0 else "STABLE"

    # Card 3: Population Balance, SC/ST & Specific Data Caveats
    extras = []
    if st["slug"] == "goa":
        extras.append("Uses exact village+town Census 2011 PCA (1,458,545; 3 urban towns split by electors).")
    else:
        extras.append("Uses revised district-weighted Census 2011 totals preserving exact state population.")
    if eps_pct > 10:
        extras.append(f"Coarse AC segments ({acs_per_seat} ACs/seat) required a ±{eps_pct}% balance floor instead of ±10%.")
    else:
        extras.append(f"Strictly balanced within ±{eps_pct}% ({acs_per_seat} ACs/seat).")
    if st["slug"] == "gujarat":
        extras.append("Surat PC-24 is uncontested (NaN votes, never 0); 7 composite urban clusters fill missing LGD city polygons.")
    if ns_votes_for_state > 0:
        extras.append(f"{ns_votes_for_state:,} special camp EVM votes logged separately (no polygon).")
    if bridges_for_state > 0:
        extras.append(f"{bridges_for_state} island/estuary contiguity bridge(s) used.")
    if st.get("compactness_filter_relaxed"):
        extras.append("Compactness filter relaxed to retain a larger valid plan sample.")
    c3 = (
        f"Provisional SC/ST reservation: {sc_s} SC, {st_s} ST, {exp_s - sc_s - st_s} GEN. "
        f"Mean compactness {pp:.2f}/1.00; {postal:,} postal votes kept separate. " + " ".join(extras)
    )

    return [
        {"title": "Seats & Leading Force", "badge": f"{ex_s} → {exp_s} SEATS", "tone": "info", "text": c1},
        {"title": "Boundary Swing & Fragile Seats", "badge": c2_badge, "tone": c2_tone, "text": c2},
        {"title": "Balance, SC/ST & Data Notes", "badge": f"±{eps_pct}% TOL.", "tone": "ok" if eps_pct <= 10 else "warn", "text": c3},
    ]


def _write_all_states_analysis_md(
    states_enriched: list[dict],
    state_insights: dict[str, list[dict]],
    fragile_counts: dict[str, int],
    nat_json: dict,
) -> None:
    by_slug = {s["slug"]: s for s in states_enriched}
    lines = [
        "# All-India State & UT Delimitation Analysis (All 36 Entities)",
        "",
        "> **PROVISIONAL SIMULATION — NOT OFFICIAL DELIMITATION COMMISSION BOUNDARIES.**",
        "> Every legislative State/UT (31 entities, `813` expanded seats) uses the upgraded uniform GerryChain ReCom ensemble (`config/simulation.yaml`); the 5 non-assembly UTs (`11` expanded seats) show proportional scaled baselines labelled **ILLUSTRATIVE, NOT A FORECAST**.",
        "",
        "## Why Goa Originally Had Extra Detail — And What Was Upgraded",
        "",
        "Goa was the initial pilot requested in the original project brief (`2 → 3` seats), so it received an earlier `2,000`-step override and village+town LGD crosswalk lookups (`publicmap/amche-atlas`, Unlicense) because those small crosswalk CSVs were publicly available in one clean file. After scaling to all 36 States/UTs, **every legislative State/UT now runs on a uniform, deep MCMC schedule** (`500–1,000` steps across all 31 entities, compactness fallback expanded to preserve healthy plan counts), and **all 36 States & UTs receive identical structured analysis and 3 plain-English insight cards** below and inside the interactive dashboard.",
        "",
        "*(Village+town Census 2011 crosswalks remain Goa-only solely because nationwide village-to-AC official crosswalks are not uniformly published in open machine-readable form; for the other 30 legislative States/UTs, exact revised Census 2011 district totals are apportioned across overlapping ACs.)*",
        "",
        "## Top 10 States by Boundary-Driven Seat Swing",
        "",
        "| Rank | State / UT | Seats | Max Swing (Alliance) | Range (Min–Best Found*) | Fragile Seats (<5%) | Plans | Balance Tol. |",
        "|---:|---|---:|---:|---|---:|---:|---:|",
    ]
    leg = [s for s in states_enriched if s["has_assembly"]]
    def _max_swing(s):
        return max(
            (s["sim_NDA_max_best_found"] or 0) - (s["sim_NDA_min"] or 0),
            (s["sim_INDIA_max_best_found"] or 0) - (s["sim_INDIA_min"] or 0),
            (s["sim_OTHER_max_best_found"] or 0) - (s["sim_OTHER_min"] or 0),
        )
    ranked = sorted(leg, key=lambda s: (-_max_swing(s), -fragile_counts.get(s["slug"], 0)))
    for i, s in enumerate(ranked[:10], start=1):
        sw_a = max(
            ("NDA", "INDIA", "OTHER"),
            key=lambda a: (s[f"sim_{a}_max_best_found"] or 0) - (s[f"sim_{a}_min"] or 0),
        )
        lo = int(s[f"sim_{sw_a}_min"] or 0)
        hi = int(s[f"sim_{sw_a}_max_best_found"] or 0)
        lines.append(
            f"| {i} | **{s['state_ut']}** | {s['existing_seats']}→{s['expanded_seats']} | "
            f"{sw_a}: **{hi - lo}** | {lo}–{hi} | {fragile_counts.get(s['slug'], 0)} | "
            f"{s['n_plans']} | ±{round(s['effective_epsilon']*100)}% |"
        )
    lines.append("")
    lines.append("*\\*'Best found' is the highest seat count seen in our sampled maps, never 'maximum possible'.*")
    lines.append("")

    # Region-by-region detailed breakdowns covering ALL 36 States/UTs
    for region, slugs in REGIONS.items():
        lines.append(f"## {region}")
        lines.append("")
        lines.append("| State / UT | Seats | SC/ST (Prov.) | 2024 Actual (N/I/O) | Expanded Med. (N/I/O) | Swing | Fragile (<5%) | Plans | Tol. | Compact. |")
        lines.append("|---|---:|---:|---|---|---:|---:|---:|---:|---:|")
        for slug in slugs:
            s = by_slug[slug]
            act = f"{s['actual_2024_NDA']}/{s['actual_2024_INDIA']}/{s['actual_2024_OTHER']}"
            scst = f"{s['sc_seats_provisional']}/{s['st_seats_provisional']}"
            if s["has_assembly"]:
                med = f"{s['sim_NDA_median']:g}/{s['sim_INDIA_median']:g}/{s['sim_OTHER_median']:g}"
                sw = f"±{_max_swing(s)}"
                fr = str(fragile_counts.get(slug, 0))
                pl = str(s["n_plans"])
                tol = f"±{round(s['effective_epsilon']*100)}%"
                pp = f"{s['mean_polsby_popper']:.2f}"
            else:
                ia = s["illustrative_scaled_alliance"]
                med = f"{ia.get('NDA',0)}/{ia.get('INDIA',0)}/{ia.get('OTHER',0)}*"
                sw = "N/A"
                fr = "N/A"
                pl = "0"
                tol = "N/A"
                pp = "N/A"
            lines.append(f"| **{s['state_ut']}** | {s['existing_seats']}→{s['expanded_seats']} | {scst} | {act} | {med} | {sw} | {fr} | {pl} | {tol} | {pp} |")
        lines.append("")
        for slug in slugs:
            s = by_slug[slug]
            lines.append(f"### {s['state_ut']} ({s['existing_seats']} → {s['expanded_seats']} seats)")
            for card in state_insights[slug]:
                lines.append(f"- **{card['title']}** *({card['badge']})*: {card['text']}")
            lines.append("")

    # Plain-English Glossary mirror
    lines.append("## Statistical Methods & Terms (Plain-English Guide)")
    lines.append("")
    for g in GLOSSARY:
        lines.append(f"- **{g['term']}** (`{g['formula']}`): {g['definition']} *Example:* {g['example']}")
    lines.append("")

    out_md = ROOT / "docs" / "all_states_analysis.md"
    out_md.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {out_md} ({out_md.stat().st_size // 1024} KB)")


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

    ns_votes_by_slug = ns_segs.groupby("slug")["evm_votes"].sum().to_dict() if not ns_segs.empty else {}
    bridges_by_slug = bridges.groupby("slug").size().to_dict() if not bridges.empty else {}

    # 1) PC-level 2024 winners & margins lookup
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
                "properties": {"pc_no": pc_no, **info, "val_status": val_map.get((slug, pc_no), "MISSING"), **mc},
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
    scenarios_mem: dict[str, dict] = {}
    st_lookup = {s["slug"]: s for s in state_json["states"]}
    fragile_counts: dict[str, int] = {}
    for slug in sorted(units["slug"].unique()):
        st = st_lookup[slug]
        edf = pd.read_csv(PROC / "ensembles" / f"{slug}.csv")
        smeta = json.loads((PROC / "state_sample_maps" / f"{slug}.json").read_text(encoding="utf-8"))

        sv = ac_non_nota[ac_non_nota["slug"] == slug]
        sv_tot = float(sv["evm_votes"].sum()) if not sv.empty else 0.0
        p_shares = (sv.groupby("party")["evm_votes"].sum() / max(1.0, sv_tot)).sort_values(ascending=False).to_dict() if sv_tot > 0 else {}
        a_shares = (sv.groupby("alliance")["evm_votes"].sum() / max(1.0, sv_tot)).sort_values(ascending=False).to_dict() if sv_tot > 0 else {}
        exp_seats = int(st["expanded_seats"])

        party_cols = [c for c in edf.columns if c.startswith("party_") and c != "party_UNCONTESTED"]
        party_cols.sort(key=lambda c: (-float(edf[c].max()), -float(edf[c].mean())))
        top_p_cols = [c for c in party_cols if edf[c].max() > 0][:10]
        top_parties = [c[len("party_"):] for c in top_p_cols]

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

        fragile_counts[slug] = int(samples_aug["sample_1_compact_median"]["fragile_seats_count"])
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
        scenarios_mem[slug] = payload
        fp = OUT / "scenarios" / f"{slug}.json"
        fp.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
        sc_bytes += fp.stat().st_size

    # 5) Enrich states + build insights for ALL 36 States & UTs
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
    state_insights: dict[str, list[dict]] = {}
    illustrative_ut_alliance = {"NDA": 0, "INDIA": 0, "OTHER": 0}
    illustrative_ut_party: dict[str, int] = {}

    for st in state_json["states"]:
        slug = st["slug"]
        entry = {**st, "mapping_coverage": mcov_state[slug], "fragile_seats_median_map": fragile_counts.get(slug)}
        if not st["has_assembly"]:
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
        state_insights[slug] = _build_state_insight_cards(
            entry,
            scenarios_mem.get(slug),
            int(round(ns_votes_by_slug.get(slug, 0))),
            int(bridges_by_slug.get(slug, 0)),
        )

    # National insight cards (Current 2024 & Expanded 824)
    aw = nat_json["alliance_wise"]
    top_gain_states = sorted(states_enriched, key=lambda s: -s["delta_seats"])[:4]
    gain_str = ", ".join(f"{s['state_ut']} (+{s['delta_seats']})" for s in top_gain_states)
    eps_10 = sum(1 for s in states_enriched if s["has_assembly"] and s["effective_epsilon"] <= 0.101)
    eps_15 = sum(1 for s in states_enriched if s["has_assembly"] and 0.101 < s["effective_epsilon"] <= 0.151)
    eps_hi = sum(1 for s in states_enriched if s["has_assembly"] and s["effective_epsilon"] > 0.151)
    min_plans = min(s["n_plans"] for s in states_enriched if s["has_assembly"])
    med_plans = int(np.median([s["n_plans"] for s in states_enriched if s["has_assembly"]]))

    national_insights = {
        "current_2024": [
            {
                "title": "Close 2024 Alliance Split",
                "badge": "543 ACTUAL SEATS",
                "tone": "info",
                "text": (
                    f"In 2024, NDA won {aw['NDA']['actual_2024_seats_543']} seats, INDIA won {aw['INDIA']['actual_2024_seats_543']}, "
                    f"and OTHER won {aw['OTHER']['actual_2024_seats_543']} (majority: 272). Compared to 2019 mapped with the same 2024 alliances "
                    f"(NDA {nat_json['comparison_2019_vs_2024_pc_level_only']['alliance_2019_mapped_with_2024_config']['NDA']}, "
                    f"INDIA {nat_json['comparison_2019_vs_2024_pc_level_only']['alliance_2019_mapped_with_2024_config']['INDIA']}), "
                    f"2024 was substantially more competitive."
                ),
            },
            {
                "title": "Who Gains the Most Seats Next",
                "badge": "+281 NEW SEATS",
                "tone": "ok",
                "text": (
                    f"Under the 50% rule (ROUND_HALF_UP), every state expands proportionally rather than reallocating across states. "
                    f"Largest raw seat additions: {gain_str}. All 36 States & UTs rise from 543 to 824 seats."
                ),
            },
            {
                "title": "Data Honesty & Special Cases",
                "badge": "536/536 PASS",
                "tone": "warn",
                "text": (
                    f"All 536 contested assembly-segment PCs match official ECI results with 0 vote error. "
                    f"Surat (Gujarat PC-24) was uncontested (no vote data, never 0), and {nat_json['postal_votes_total_separate']:,} "
                    f"postal ballots are kept separate at PC level."
                ),
            },
        ],
        "expanded_824": [
            {
                "title": "Typical Range vs 'Best Found'",
                "badge": "813 SIM. + 11 ILLUSTR.*",
                "tone": "info",
                "text": (
                    f"Across 2,000 random national map combinations (813 simulated seats; majority 407), NDA centers at "
                    f"median {aw['NDA']['mc_median_813_simulated']:g} (middle 90%: {aw['NDA']['mc_p05_813_simulated']:.0f}–{aw['NDA']['mc_p95_813_simulated']:.0f}), "
                    f"INDIA at {aw['INDIA']['mc_median_813_simulated']:g} ({aw['INDIA']['mc_p05_813_simulated']:.0f}–{aw['INDIA']['mc_p95_813_simulated']:.0f}), "
                    f"and OTHER at {aw['OTHER']['mc_median_813_simulated']:g}. Adding every state's single luckiest map gives "
                    f"'best found' totals ({aw['NDA']['sum_state_best_found_813_simulated']} / {aw['INDIA']['sum_state_best_found_813_simulated']}), not realistic simultaneous outcomes."
                ),
            },
            {
                "title": "Why Party Totals Differ from Alliances",
                "badge": "SEAT-SHARING EFFECT",
                "tone": "warn",
                "text": (
                    f"Alliance scoring pools partner votes (e.g., SP+INC in UP, AAP+INC in Punjab), whereas party scoring counts "
                    f"only each party's own votes on merged seats. That lets solo-heavy parties like BJP win higher party-wise "
                    f"pluralities ({nat_json['party_wise']['BJP']['mc_median_813_simulated']:g}) relative to their alliance ({aw['NDA']['mc_median_813_simulated']:g})."
                ),
            },
            {
                "title": "Equal Depth Across All 31 Legislative States/UTs",
                "badge": f"MEDIAN {med_plans} PLANS/STATE",
                "tone": "ok",
                "text": (
                    f"Every legislative State/UT now has {min_plans}+ precomputed ReCom maps (median {med_plans}). "
                    f"The 5 non-assembly UTs (6→11 seats) show scaled 2024 vote shares marked ILLUSTRATIVE, NOT A FORECAST. "
                    f"Surat (1 seat) remains flagged uncontested."
                ),
            },
        ],
    }

    quality_insights = [
        {
            "title": "Zero-Error Validation Gate",
            "badge": "536 PASS / 0 FAIL",
            "tone": "ok",
            "text": (
                "All 536 contested assembly-segment constituencies match official ECI Report #33 candidate-by-candidate "
                "(including NOTA and 3 Tamil Nadu homonym independent pairs) with zero vote difference."
            ),
        },
        {
            "title": "Why Goa Originally Looked Deeper — Now Equalized",
            "badge": "ALL 36 ANALYZED",
            "tone": "info",
            "text": (
                "Goa was the initial pilot and had an extra LGD village+town crosswalk CSV publicly available. "
                "Every legislative State/UT (31 entities) now runs uniform, deep ReCom ensembles, and all 36 States/UTs "
                "have identical structured insight cards and docs/all_states_analysis.md write-ups."
            ),
        },
        {
            "title": "Why Population Tolerance Varies by State",
            "badge": f"{eps_10} AT ±10%",
            "tone": "warn",
            "text": (
                f"{eps_10} States/UTs hit exact ±10% Census 2011 balance, {eps_15} run at ±11–15%, and {eps_hi} coarse-AC states "
                f"(such as UP with 3.36 ACs per seat) require ±17–39% because sub-AC booth Form 20 PDFs are geo-blocked (HTTP 403)."
            ),
        },
    ]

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
        "state_insights": state_insights,
        "national_insights": national_insights,
        "quality_insights": quality_insights,
        "glossary": GLOSSARY,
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

    # Write structured markdown report covering all 36 States & UTs
    _write_all_states_analysis_md(states_enriched, state_insights, fragile_counts, nat_json)

    tot_mb = (pc_bytes + ac_bytes + sc_bytes + nat_path.stat().st_size) / (1024 * 1024)
    print(f"DONE build_dashboard_data: national={nat_path.stat().st_size // 1024}KB, "
          f"current_pcs={pc_bytes // 1024}KB (36), ac_units={ac_bytes // 1024}KB (31), "
          f"scenarios={sc_bytes // 1024}KB (31), TOTAL={tot_mb:.2f} MB")


if __name__ == "__main__":
    main()
