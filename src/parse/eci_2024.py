"""Parse official ECI GE-2024 Statistical Reports (#33, #34, #2A) and 2019 comparison data.

Data rules enforced:
- Official ECI reports are primary truth.
- Postal votes are stored strictly separate at PC level (never spread to sub-units).
- Uncontested seats (Surat PC-24) have NaN/missing votes (never 0).
- 2019 comparison data is stored separately and never joined to 2024 on booth numbers.
"""
from __future__ import annotations

import re
from pathlib import Path
import pandas as pd
import xlrd

from src.seats import build_seat_allocation_table

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
RAW_ECI = REPO_ROOT / "data" / "raw" / "eci"
PROC = REPO_ROOT / "data" / "processed"


def _norm_key(s: str) -> str:
    if not isinstance(s, str):
        return ""
    s = s.lower().strip()
    s = s.replace("&", "and")
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def _build_state_alias_map() -> dict[str, tuple[str, str]]:
    """Map normalized state names -> (slug, canonical state_ut)."""
    seats = build_seat_allocation_table()
    m = {}
    for _, r in seats.iterrows():
        for col in ("state_ut", "eci_state_name", "slug"):
            m[_norm_key(str(r[col]))] = (r["slug"], r["state_ut"])
    # Known spelling variants across ECI / LGD / TCPD
    extras = {
        "nct of delhi": "delhi",
        "delhi": "delhi",
        "andaman nicobar islands": "andaman-and-nicobar-islands",
        "andaman and nicobar islands": "andaman-and-nicobar-islands",
        "dadra nagar haveli and daman diu": "dadra-and-nagar-haveli-and-daman-and-diu",
        "dadra and nagar haveli and daman and diu": "dadra-and-nagar-haveli-and-daman-and-diu",
        "daman and diu": "dadra-and-nagar-haveli-and-daman-and-diu",
        "dadra and nagar haveli": "dadra-and-nagar-haveli-and-daman-and-diu",
        "jammu kashmir": "jammu-and-kashmir",
        "jammu and kashmir": "jammu-and-kashmir",
        "orissa": "odisha",
        "uttaranchal": "uttarakhand",
        "pondicherry": "puducherry",
        "chhatisgarh": "chhattisgarh",
    }
    by_slug = {r["slug"]: r["state_ut"] for _, r in seats.iterrows()}
    for k, slug in extras.items():
        m[_norm_key(k)] = (slug, by_slug[slug])
    return m


def _to_int_or_none(val) -> int | None:
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)):
        if pd.isna(val):
            return None
        return int(round(val))
    s = str(val).replace(",", "").strip()
    if not s or s == "-":
        return None
    return int(round(float(s)))


def parse_report_33(path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    state_map = _build_state_alias_map()
    wb = xlrd.open_workbook(str(path), ignore_workbook_corruption=True)
    sh = wb.sheet_by_index(0)
    rows = []
    for i in range(3, sh.nrows):
        r = sh.row_values(i)
        st_raw = str(r[0]).strip()
        if not st_raw or st_raw.lower().startswith(("note", "disclaimer", "these statistical")):
            continue
        pc_name = str(r[1]).strip()
        cand = str(r[2]).strip()
        if not pc_name or not cand:
            continue
        key = _norm_key(st_raw)
        if key not in state_map:
            raise ValueError(f"Unmapped state name in Report 33: {st_raw!r}")
        slug, canon = state_map[key]
        party = str(r[6]).strip()
        evm = _to_int_or_none(r[10])
        postal = _to_int_or_none(r[11])
        total = _to_int_or_none(r[12])
        is_nota = party.upper() == "NOTA" or cand.upper() == "NOTA"
        rows.append({
            "slug": slug,
            "state_ut": canon,
            "pc_name": pc_name,
            "pc_name_norm": _norm_key(pc_name),
            "candidate_name": cand,
            "candidate_norm": re.sub(r"\s+", " ", cand.upper()).strip(),
            "gender": str(r[3]).strip(),
            "age": _to_int_or_none(r[4]),
            "category": str(r[5]).strip(),
            "party": "NOTA" if is_nota else party,
            "is_nota": is_nota,
            "electors_pc": None,
            "total_votes_polled_pc": _to_int_or_none(r[8]),
            "valid_votes_pc": _to_int_or_none(r[9]),
            "evm_votes": evm,
            "postal_votes": postal,
            "total_votes": total,
        })
    pc_df = pd.DataFrame(rows)
    postal_df = pc_df[[
        "slug", "state_ut", "pc_name", "candidate_name", "party", "is_nota", "postal_votes"
    ]].copy()
    postal_df["note"] = "Postal votes kept strictly separate at PC level; never spread across sub-units."
    return pc_df, postal_df


def parse_report_34(path: Path) -> pd.DataFrame:
    state_map = _build_state_alias_map()
    wb = xlrd.open_workbook(str(path), ignore_workbook_corruption=True)
    sh = wb.sheet_by_index(0)
    rows = []
    nota_seen: dict[tuple, tuple] = {}
    for i in range(2, sh.nrows):
        r = sh.row_values(i)
        st_raw = str(r[0]).strip()
        if not st_raw or st_raw.lower().startswith(("note", "disclaimer", "these statistical")):
            continue
        pc_no = _to_int_or_none(r[1])
        ac_no = _to_int_or_none(r[4])
        if pc_no is None:
            continue
        key = _norm_key(st_raw)
        if key not in state_map:
            raise ValueError(f"Unmapped state name in Report 34: {st_raw!r}")
        slug, canon = state_map[key]
        pc_name = str(r[2]).strip()
        ac_name = str(r[5]).strip()
        electors_pc = _to_int_or_none(r[3])
        electors_ac = _to_int_or_none(r[6])
        nota_ac = _to_int_or_none(r[8])
        cand = str(r[9]).strip()
        party = str(r[10]).strip()
        evm = _to_int_or_none(r[11])
        rows.append({
            "slug": slug,
            "state_ut": canon,
            "pc_no": pc_no,
            "pc_name": pc_name,
            "pc_name_norm": _norm_key(pc_name),
            "electors_pc": electors_pc,
            "ac_no": ac_no,
            "ac_name": ac_name,
            "ac_name_norm": _norm_key(ac_name),
            "electors_ac": electors_ac,
            "candidate_name": cand,
            "candidate_norm": re.sub(r"\s+", " ", cand.upper()).strip(),
            "party": party,
            "is_nota": False,
            "evm_votes": evm,
        })
        if ac_no is not None:
            ac_key = (slug, pc_no, ac_no)
            if ac_key not in nota_seen:
                nota_seen[ac_key] = (canon, pc_name, _norm_key(pc_name), electors_pc, ac_name, _norm_key(ac_name), electors_ac, nota_ac)

    # Append NOTA once per (slug, pc_no, ac_no) — NEVER sum across candidates!
    for (slug, pc_no, ac_no), (canon, pc_name, pc_norm, elec_pc, ac_name, ac_norm, elec_ac, nota_ac) in nota_seen.items():
        if nota_ac is not None:
            rows.append({
                "slug": slug,
                "state_ut": canon,
                "pc_no": pc_no,
                "pc_name": pc_name,
                "pc_name_norm": pc_norm,
                "electors_pc": elec_pc,
                "ac_no": ac_no,
                "ac_name": ac_name,
                "ac_name_norm": ac_norm,
                "electors_ac": elec_ac,
                "candidate_name": "NOTA",
                "candidate_norm": "NOTA",
                "party": "NOTA",
                "is_nota": True,
                "evm_votes": nota_ac,
            })
    return pd.DataFrame(rows)


def parse_surat_uncontested(path: Path) -> pd.DataFrame:
    wb = xlrd.open_workbook(str(path), ignore_workbook_corruption=True)
    sh = wb.sheet_by_index(0)
    header = " | ".join(str(x).strip() for x in sh.row_values(1) if str(x).strip())
    contested_count = _to_int_or_none(sh.row_values(6)[6])
    return pd.DataFrame([{
        "slug": "gujarat",
        "state_ut": "Gujarat",
        "pc_no": 24,
        "pc_name": "Surat",
        "pc_name_norm": "surat",
        "category": "GEN",
        "contested": False,
        "contestants_count": contested_count,
        "winner_party_uncontested": "BJP",
        "evm_votes": None,
        "postal_votes": None,
        "total_votes": None,
        "status": "UNCONTESTED_NO_VOTE_DATA",
        "source_file": path.name,
        "source_header": header,
        "notes": "No polling occurred (candidate elected unopposed). Treated as missing/no vote data, never zero votes.",
    }])


def parse_2019_comparison(path: Path) -> pd.DataFrame:
    """Separate 2019 Lok Sabha state-level party seat counts (comparison only)."""
    state_map = _build_state_alias_map()
    df = pd.read_csv(path, low_memory=False)
    df19 = df[(df["Year"] == 2019) & (df["Position"] == 1) & (df["Poll_No"] == 0)].copy()
    slugs, canons = [], []
    for s in df19["State_Name"].fillna(""):
        k = _norm_key(str(s))
        if k in state_map:
            sl, ca = state_map[k]
        else:
            sl, ca = k.replace(" ", "-"), str(s)
        slugs.append(sl)
        canons.append(ca)
    df19["slug"] = slugs
    df19["state_ut"] = canons
    summary = (
        df19.groupby(["slug", "state_ut", "Party"], as_index=False)
        .size()
        .rename(columns={"Party": "party", "size": "seats_2019"})
        .sort_values(["slug", "seats_2019"], ascending=[True, False])
    )
    summary["election_year"] = 2019
    summary["usage_note"] = "COMPARISON_ONLY — never joined to 2024 on booth number"
    return summary


def main() -> None:
    PROC.mkdir(parents=True, exist_ok=True)
    pc_df, postal_df = parse_report_33(RAW_ECI / "33-Constituency-Wise-Detailed-Result.xls")
    ac_df = parse_report_34(RAW_ECI / "34-Details-Of-Assembly-Segment-Of-PC.xls")
    uncont_df = parse_surat_uncontested(RAW_ECI / "2A-Constituency-Data-Summery-Report-For-pc-Surat.xls")

    # Backfill pc_no onto pc_df from ac_df using (slug, pc_name_norm)
    pc_no_map = (
        ac_df[["slug", "pc_name_norm", "pc_no", "electors_pc"]]
        .drop_duplicates(subset=["slug", "pc_name_norm"])
    )
    pc_df = pc_df.drop(columns=["electors_pc"]).merge(pc_no_map, on=["slug", "pc_name_norm"], how="left")
    postal_df = postal_df.merge(
        pc_df[["slug", "pc_name", "candidate_name", "pc_no"]].drop_duplicates(),
        on=["slug", "pc_name", "candidate_name"],
        how="left",
    )

    pc_df.to_csv(PROC / "india_2024_pc_results.csv", index=False)
    postal_df.to_csv(PROC / "india_2024_postal_votes.csv", index=False)
    ac_df.to_csv(PROC / "india_2024_ac_segment_votes.csv", index=False)
    uncont_df.to_csv(PROC / "india_2024_uncontested.csv", index=False)

    tcpd = RAW_ECI / "All_States_GE.csv.gz"
    if tcpd.exists():
        cmp19 = parse_2019_comparison(tcpd)
        cmp19.to_csv(PROC / "india_2019_pc_comparison.csv", index=False)
        print(f"2019 comparison seats: {cmp19['seats_2019'].sum()}")

    print(f"Parsed Report 33: {len(pc_df)} candidate/NOTA rows across {pc_df[['slug','pc_name']].drop_duplicates().shape[0]} PCs")
    print(f"Parsed Report 34: {len(ac_df)} AC-candidate/NOTA rows across {ac_df[['slug','pc_no','ac_no']].drop_duplicates().shape[0]} unique (state,PC,AC) rows")
    print(f"Uncontested seats: {len(uncont_df)} (Surat PC-24)")


if __name__ == "__main__":
    main()
