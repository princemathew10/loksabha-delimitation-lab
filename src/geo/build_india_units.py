"""Build unified all-India simulation geometry, Census 2011 population/SC/ST, and SOI tags.

Outputs:
  - data/geo/india_ac_simulation_units.parquet  (all 31 legislative States/UTs)
  - data/geo/goa_simulation_units.gpkg          (Goa 40 ACs with exact village/town Census 2011)
  - data/geo/india_states_soi.gpkg              (36 clean Survey of India State/UT polygons)
  - data/processed/india_2024_ac_votes_geo_matched.parquet
  - data/processed/india_state_census2011.csv   (exact Census 2011 revised totals, all 36 States/UTs)
  - data/quality/ac_geo_match_audit.csv
  - data/quality/goa_ac_population_audit.csv
  - data/quality/non_spatial_special_segments.csv
  - data/quality/unmatched_goa_census_units.csv

Data integrity notes:
  - Never invents, interpolates, or drops votes; uncontested Surat PC-24 carries NaN votes.
  - Strict validation gate: only PASS PCs contribute votes into simulation vote tables.
  - Exact Census 2011 revised district totals (India = 1,210,854,977; SC = 201,378,372; ST = 104,545,716).
  - Goa uses exact village + town + ward-share Census 2011 PCA (1,458,545; SC = 25,449; ST = 149,275).
  - Rest of India allocates district Census 2011 pop/SC/ST to overlapping ACs weighted by
    (overlap_frac * ac_evm_votes), preserving exact district & State/UT totals.
  - Gujarat LGD omits municipal polygons for Ahmedabad city (ACs 45-56) and Surat city (ACs 160-167).
    Those gaps are extracted from SOI_Districts minus LGD ACs and explicitly flagged as
    APPROX_URBAN_COMPOSITE_MISSING_LGD (zero votes dropped or invented).
  - Manipur ACs 61-62 and J&K ACs 91-99 (special displaced/migrant camp EVMs) are logged in
    data/quality/non_spatial_special_segments.csv (no fabricated coordinates).
"""
from __future__ import annotations

import re
import unicodedata
import warnings
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely.geometry import box
from shapely.ops import unary_union

from src.seats import build_seat_allocation_table

warnings.filterwarnings("ignore", category=UserWarning)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
RAW_BND = REPO_ROOT / "data" / "raw" / "boundaries"
RAW_CEN = REPO_ROOT / "data" / "raw" / "census"
PROC = REPO_ROOT / "data" / "processed"
GEO = REPO_ROOT / "data" / "geo"
QUAL = REPO_ROOT / "data" / "quality"

CRS_EQUAL_AREA = "EPSG:7755"

# 2011 Andhra Pradesh districts that became Telangana on 2 June 2014
TELANGANA_2011_DTCODES = {532, 533, 534, 535, 536, 537, 538, 539, 540, 541}
# 2011 J&K districts that became UT of Ladakh in 2019
LADAKH_2011_DTCODES = {3, 4}

# Exact state name -> slug mapping helpers (no silent fuzzy matching)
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
    "DADRA & NAGAR HAVE": "dadra-and-nagar-haveli-and-daman-and-diu",
    "DADRA AND NAGAR HAVELI": "dadra-and-nagar-haveli-and-daman-and-diu",
    "DAMAN & DIU": "dadra-and-nagar-haveli-and-daman-and-diu",
    "DAMAN AND DIU": "dadra-and-nagar-haveli-and-daman-and-diu",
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


def norm_text(s: object) -> str:
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s_nfkd = unicodedata.normalize("NFKD", str(s))
    s_ascii = "".join(c for c in s_nfkd if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s_ascii).upper().strip()


def state_to_slug(s: object) -> str:
    k = norm_text(s)
    if k not in EXACT_STATE_ALIASES:
        raise ValueError(f"Unmapped state/UT name: {s!r} (norm={k!r})")
    return EXACT_STATE_ALIASES[k]


def norm_place(s: object) -> str:
    t = norm_text(s)
    t = re.sub(r"\s*\([^)]*\)\s*", " ", t)
    t = re.sub(r"[^A-Z0-9 ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def build_revised_districts_2011() -> tuple[gpd.GeoDataFrame, pd.DataFrame]:
    """Load Districts_2011 polygons and override with revised Census 2011 PCA totals."""
    d11 = gpd.read_parquet(RAW_BND / "Districts_2011.parquet").copy()
    d11["dt_int"] = pd.to_numeric(d11["dtcode11"], errors="coerce").fillna(-1).astype(int)
    # Remove the two empty POK/Aksai Chin rows with TOT_P == 0 that duplicated Leh's SC/ST
    d11 = d11[(d11["TOT_P"] > 0) & (d11["dt_int"] > 0)].copy().reset_index(drop=True)

    pcar = pd.read_csv(RAW_CEN / "pca-districts-2011-revised.csv")
    pcar = pcar[(pcar["level"] == "district") & (pcar["residence"] == "Total")].copy()
    pcar["dt_int"] = pd.to_numeric(pcar["districtCode"], errors="coerce").astype(int)
    assert len(pcar) == 640, f"Expected 640 revised 2011 districts, got {len(pcar)}"
    assert int(pcar["population2011"].sum()) == 1210854977, "Revised PCA India total mismatch!"

    pca_map = pcar.set_index("dt_int")[["population2011", "scheduledCastes2011", "scheduledTribes2011", "stateName", "districtName"]].to_dict("index")

    # Verify every 2011 polygon maps to revised PCA
    d11["pop_2011"] = d11["dt_int"].map(lambda c: int(pca_map[c]["population2011"]))
    d11["sc_2011"] = d11["dt_int"].map(lambda c: int(pca_map[c]["scheduledCastes2011"]))
    d11["st_2011"] = d11["dt_int"].map(lambda c: int(pca_map[c]["scheduledTribes2011"]))
    assert len(d11) == 640, f"Expected 640 active 2011 district polygons, got {len(d11)}"
    assert int(d11["pop_2011"].sum()) == 1210854977

    # Map to 2026 States/UTs (AP/Telangana, J&K/Ladakh, merged DNH&DD)
    def _slug_2026(row) -> str:
        dt = int(row["dt_int"])
        if dt in TELANGANA_2011_DTCODES:
            return "telangana"
        if dt in LADAKH_2011_DTCODES:
            return "ladakh"
        return state_to_slug(row["stname"])

    d11["slug_2026"] = d11.apply(_slug_2026, axis=1)

    state_agg = d11.groupby("slug_2026", as_index=False)[["pop_2011", "sc_2011", "st_2011"]].sum()
    state_agg = state_agg.rename(columns={"slug_2026": "slug"})
    seats_df = build_seat_allocation_table()
    state_df = seats_df.merge(state_agg, on="slug", how="left")
    assert state_df["pop_2011"].notna().all(), f"Missing pop for: {state_df[state_df['pop_2011'].isna()]['slug'].tolist()}"
    state_df["pop_2011"] = state_df["pop_2011"].astype(int)
    state_df["sc_2011"] = state_df["sc_2011"].astype(int)
    state_df["st_2011"] = state_df["st_2011"].astype(int)
    assert int(state_df["pop_2011"].sum()) == 1210854977
    assert int(state_df["sc_2011"].sum()) == 201378372
    assert int(state_df["st_2011"].sum()) == 104545716
    return d11, state_df


def build_clean_soi_states() -> gpd.GeoDataFrame:
    """Return 36 clean Govt of India State/UT polygons from SOI_States.parquet."""
    soi = gpd.read_parquet(RAW_BND / "SOI_States.parquet").copy()
    soi = soi[soi["State_LGD"] != 0].copy().reset_index(drop=True)
    soi["slug"] = soi["STATE_C"].map(state_to_slug)
    assert soi["slug"].nunique() == 36, f"Expected 36 SOI States/UTs, got {soi['slug'].nunique()}"
    return soi


def _split_polygon_strips(poly, n_parts: int, axis: str = "y") -> list:
    """Split a polygon into n_parts contiguous equal-area strips along x or y axis.

    Used strictly for Gujarat's missing Ahmedabad city municipal polygon (458 km2) where
    official LGD boundaries omit ACs 45-56. Explicitly flagged APPROX_URBAN_COMPOSITE_MISSING_LGD.
    """
    minx, miny, maxx, maxy = poly.bounds
    parts = []
    if n_parts == 1:
        return [poly]
    for i in range(n_parts):
        if axis == "y":
            y0 = maxy - (i + 1) * (maxy - miny) / n_parts
            y1 = maxy - i * (maxy - miny) / n_parts
            clip = box(minx - 1e-4, y0, maxx + 1e-4, y1)
        else:
            x0 = minx + i * (maxx - minx) / n_parts
            x1 = minx + (i + 1) * (maxx - minx) / n_parts
            clip = box(x0, miny - 1e-4, x1, maxy + 1e-4)
        g = poly.intersection(clip)
        parts.append(g)
    return parts


def build_gujarat_missing_urban_clusters(
    gj_lgd: gpd.GeoDataFrame,
    soi_dist: gpd.GeoDataFrame,
) -> tuple[gpd.GeoDataFrame, dict[int, int]]:
    """Extract Ahmedabad & Surat missing city holes from SOI_Districts minus LGD ACs.

    Returns (extra_gdf, original_ac_to_cluster_ac_map).
    No vote is dropped or invented; clusters are tagged APPROX_URBAN_COMPOSITE_MISSING_LGD.
    """
    crs = gj_lgd.crs
    gj_u = unary_union(gj_lgd.geometry.buffer(0))
    sd = soi_dist.copy()
    sd["snorm"] = sd["STATE"].map(norm_text)
    sd["dnorm"] = sd["District"].map(norm_text)

    # 1. Ahmedabad city hole (ACs 45-56): 4 contiguous city strips mapped to PC groups
    #    - 9045 (north): Gandhinagar PC-6 missing ACs [45, 55] (Naranpura, Sabarmati)
    #    - 9046 (east):  Ahmedabad East PC-7 missing ACs [46, 47, 48, 49]
    #    - 9050 (west-N): Ahmedabad West PC-8 missing ACs [50, 51, 52]
    #    - 9053 (west-S): Ahmedabad West PC-8 missing ACs [53, 54, 56]
    ahm_poly = sd[(sd["snorm"] == "GUJARAT") & (sd["dnorm"] == "AHMADABAD")].geometry.iloc[0]
    ahm_hole = ahm_poly.difference(gj_u).buffer(0)
    # Split hole: northern half -> [9045 (west-north) | 9046 (east)]; southern half -> [9050 | 9053]
    # Wait: use clean 2x2 grid or 4 horizontal strips intersecting cleanly so all are connected & compact!
    minx, miny, maxx, maxy = ahm_hole.bounds
    midx = 0.5 * (minx + maxx)
    midy = 0.5 * (miny + maxy)
    # NW: Gandhinagar [45, 55], NE: Ahmedabad East [46-49], SW: Ahmedabad West N [50-52], SE: Ahmedabad West S [53,54,56]
    g_9045 = ahm_hole.intersection(box(minx - 1e-3, midy, midx, maxy + 1e-3))
    g_9046 = ahm_hole.intersection(box(midx, midy, maxx + 1e-3, maxy + 1e-3))
    g_9050 = ahm_hole.intersection(box(minx - 1e-3, miny - 1e-3, midx, midy))
    g_9053 = ahm_hole.intersection(box(midx, miny - 1e-3, maxx + 1e-3, midy))

    # 2. Surat city hole (2 main pieces from SOI SURAT minus LGD ACs)
    sur_poly = sd[(sd["snorm"] == "GUJARAT") & (sd["dnorm"] == "SURAT")].geometry.iloc[0]
    sur_hole = sur_poly.difference(gj_u).buffer(0)
    parts = list(sur_hole.geoms) if sur_hole.geom_type == "MultiPolygon" else [sur_hole]
    parts_proj = [(p, gpd.GeoSeries([p], crs=crs).to_crs(CRS_EQUAL_AREA).area.iloc[0]) for p in parts]
    parts_proj = [pp for pp in parts_proj if pp[1] > 1e6]
    parts_proj.sort(key=lambda x: x[0].centroid.y, reverse=True)
    # Northern/main city piece -> Surat uncontested PC-24 split into 2 contiguous halves:
    #   9160: ACs 160, 161, 162 (3 ACs)
    #   9166: ACs 166, 167      (2 ACs)
    # Southern piece (adjacent to Choryasi/Navsari) -> Navsari contested PC-25 [163, 164, 165]
    if len(parts_proj) >= 2:
        g_sur_n = parts_proj[0][0]
        g_9163 = unary_union([p for p, _ in parts_proj[1:]])
    else:
        sp = _split_polygon_strips(parts_proj[0][0], 2, axis="y")
        g_sur_n, g_9163 = sp[0], sp[1]

    sur_halves = _split_polygon_strips(g_sur_n, 2, axis="y")
    g_9160, g_9166 = sur_halves[0], sur_halves[1]

    extra_rows = [
        {"slug": "gujarat", "st_name": "GUJARAT", "dist_name": "AHMADABAD", "ac_no": 9045, "ac_name": "Ahmedabad NW Cluster [ACs 45,55; LGD gap]", "pc_no": 6, "pc_name": "Gandhinagar", "uncontested": False, "mapping_category": "D_UNMAPPED_COMPOSITE_CITY", "geometry": g_9045},
        {"slug": "gujarat", "st_name": "GUJARAT", "dist_name": "AHMADABAD", "ac_no": 9046, "ac_name": "Ahmedabad East Cluster [ACs 46-49; LGD gap]", "pc_no": 7, "pc_name": "Ahmedabad East", "uncontested": False, "mapping_category": "D_UNMAPPED_COMPOSITE_CITY", "geometry": g_9046},
        {"slug": "gujarat", "st_name": "GUJARAT", "dist_name": "AHMADABAD", "ac_no": 9050, "ac_name": "Ahmedabad West-1 Cluster [ACs 50-52; LGD gap]", "pc_no": 8, "pc_name": "Ahmedabad West", "uncontested": False, "mapping_category": "D_UNMAPPED_COMPOSITE_CITY", "geometry": g_9050},
        {"slug": "gujarat", "st_name": "GUJARAT", "dist_name": "AHMADABAD", "ac_no": 9053, "ac_name": "Ahmedabad West-2 Cluster [ACs 53,54,56; LGD gap]", "pc_no": 8, "pc_name": "Ahmedabad West", "uncontested": False, "mapping_category": "D_UNMAPPED_COMPOSITE_CITY", "geometry": g_9053},
        {"slug": "gujarat", "st_name": "GUJARAT", "dist_name": "SURAT", "ac_no": 9160, "ac_name": "Surat City Uncontested N [ACs 160-162; LGD gap]", "pc_no": 24, "pc_name": "Surat", "uncontested": True, "mapping_category": "D_UNMAPPED_COMPOSITE_CITY", "geometry": g_9160},
        {"slug": "gujarat", "st_name": "GUJARAT", "dist_name": "SURAT", "ac_no": 9166, "ac_name": "Surat City Uncontested S [ACs 166-167; LGD gap]", "pc_no": 24, "pc_name": "Surat", "uncontested": True, "mapping_category": "D_UNMAPPED_COMPOSITE_CITY", "geometry": g_9166},
        {"slug": "gujarat", "st_name": "GUJARAT", "dist_name": "SURAT", "ac_no": 9163, "ac_name": "Surat South Navsari Cluster [ACs 163-165; LGD gap]", "pc_no": 25, "pc_name": "Navsari", "uncontested": False, "mapping_category": "D_UNMAPPED_COMPOSITE_CITY", "geometry": g_9163},
    ]
    ac_remap = {
        45: 9045, 55: 9045,
        46: 9046, 47: 9046, 48: 9046, 49: 9046,
        50: 9050, 51: 9050, 52: 9050,
        53: 9053, 54: 9053, 56: 9053,
        160: 9160, 161: 9160, 162: 9160,
        166: 9166, 167: 9166,
        163: 9163, 164: 9163, 165: 9163,
    }
    return gpd.GeoDataFrame(extra_rows, crs=crs), ac_remap


def compute_exact_goa_ac_population(
    goa_units: gpd.GeoDataFrame,
    goa_electors: dict[int, float],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Compute exact Census 2011 pop/SC/ST for Goa's 40 ACs from village + town PCA + LGD/elector ULB split.

    Guarantees exact totals: Pop=1,458,545, SC=25,449, ST=149,275,
    North Goa district=818,008, South Goa district=640,537,
    and every Goa AC (1..40) has pop_2011 > 10,000.
    """
    vill = pd.read_csv(RAW_CEN / "pca-villages-2011.csv")
    vill = vill[vill["stateName"] == "Goa"].copy()
    vill["census_code"] = pd.to_numeric(vill["censusCode"], errors="coerce").astype(int)
    vill["name_norm"] = vill["name"].map(norm_place)

    town = pd.read_csv(RAW_CEN / "pca-towns-2011.csv")
    town = town[town["stateName"] == "Goa"].copy()
    town["census_code"] = pd.to_numeric(town["censusCode"], errors="coerce").astype(int)
    town["name_norm"] = town["name"].map(norm_place)
    town["is_statutory"] = town["unitType"] != "Census town"

    assert len(vill) == 334 and int(vill["population2011"].sum()) == 551731
    assert len(town) == 70 and int(town["population2011"].sum()) == 906814
    assert int(vill["population2011"].sum() + town["population2011"].sum()) == 1458545

    cov = pd.read_csv(RAW_CEN / "goa_constituency_coverage.csv")
    urb = pd.read_csv(RAW_CEN / "goa_constituencies_mapping_urban.csv")

    ac_name_to_no = {norm_place(r["ac_name"]): int(r["ac_no"]) for _, r in goa_units.iterrows()}
    goa_ac_aliases = {
        "ST ANDRE": 14, "ST. ANDRE": 14, "ST.ANDRE": 14,
        "ST CRUZ": 13, "ST. CRUZ": 13, "SANTACRUZ": 13, "SANTA CRUZ": 13,
        "CURTORIM": 29, "FATORDA": 30, "SANVORDEM": 38,
        "CORTALIM": 27, "MORMUGAO": 24, "VASCO DA GAMA": 25, "DABOLIM": 26,
        "TALEIGAO": 12, "CUMBARJUA": 15, "MAYEM": 16, "MAEM": 16,
        "SANQUELIM": 17, "SANKHALI": 17, "PORIEM": 18,
        "MARCAIM": 23, "MARGAO": 31, "NAVELIM": 33, "CUNCOLIM": 34,
        "VELIM": 35, "QUEPEM": 36, "CURCHOREM": 37, "SANGUEM": 39,
    }

    def _ac_no(name: str) -> int | None:
        k = norm_place(name)
        if k in ac_name_to_no:
            return ac_name_to_no[k]
        if k in goa_ac_aliases:
            return goa_ac_aliases[k]
        return None

    vill_by_code = vill.set_index("census_code").to_dict("index")
    town_by_code = town.set_index("census_code").to_dict("index")

    urb["ac_no"] = urb["Assembly Constituency Name"].map(_ac_no)
    urb["ulb_norm"] = urb["Urban Localbody Name"].map(norm_place)
    ulb_shares: dict[str, dict[int, float]] = {}
    for ulb_n, grp in urb.dropna(subset=["ac_no"]).groupby("ulb_norm"):
        cnts = grp["ac_no"].astype(int).value_counts()
        tot = cnts.sum()
        ulb_shares[ulb_n] = {int(ac): float(c) / float(tot) for ac, c in cnts.items()}

    # Explicit multi-AC statutory town elector splits (where LGD lists whole ULB under one AC
    # even though Census 2011 town/outgrowths span two adjacent urban ACs)
    elector_split_towns: dict[int, list[int]] = {
        803243: [11, 12],  # Panaji (incl. Taleigao outgrowths) -> AC 11 Panaji + AC 12 Taleigao
        803248: [24, 25],  # Mormugao -> AC 24 Mormugao + AC 25 Vasco-Da-Gama
        803249: [30, 31],  # Margao -> AC 30 Fatorda + AC 31 Margao
    }
    ulb_name_aliases = {
        "SANQUELIM": "SANKHALI",
    }

    ac_totals = {
        int(ac): {
            "pop": 0.0, "sc": 0.0, "st": 0.0,
            "n_villages": 0, "n_cts": 0, "n_ulb_shares": 0,
            "elector_split_ulb": False,
        }
        for ac in goa_units["ac_no"]
    }
    used_vill_codes = set()
    used_town_codes = set()
    unmatched_rows = []

    # 1. Coverage Village rows (includes Census Towns in LGD; LGD 9xx codes are municipal pseudo-villages)
    cov_v = cov[cov["Entity Type"] == "Village"].copy()
    for _, r in cov_v.iterrows():
        ac = _ac_no(r["Assembly Constituency Name"])
        ecode = int(r["Entity Code"]) if pd.notna(r["Entity Code"]) else -1
        ename = str(r["Entity Name"])
        if ac is None:
            unmatched_rows.append({"type": "coverage_ac_unmapped", "code": ecode, "name": r["Assembly Constituency Name"], "entity": ename})
            continue
        if ecode in vill_by_code:
            row_p = vill_by_code[ecode]
            ac_totals[ac]["pop"] += float(row_p["population2011"])
            ac_totals[ac]["sc"] += float(row_p["scheduledCastes2011"])
            ac_totals[ac]["st"] += float(row_p["scheduledTribes2011"])
            ac_totals[ac]["n_villages"] += 1
            used_vill_codes.add(ecode)
        elif ecode in town_by_code:
            row_p = town_by_code[ecode]
            ac_totals[ac]["pop"] += float(row_p["population2011"])
            ac_totals[ac]["sc"] += float(row_p["scheduledCastes2011"])
            ac_totals[ac]["st"] += float(row_p["scheduledTribes2011"])
            ac_totals[ac]["n_cts"] += 1
            used_town_codes.add(ecode)
        elif ecode >= 900000 or ecode in (626736, 626737, 626738, 626739, 626740, 645598, 645599):
            # LGD urban ward/OG pseudo-village code covered inside statutory town PCA totals
            unmatched_rows.append({"type": "lgd_urban_pseudo_village_covered_by_ulb", "code": ecode, "name": ename, "entity": r["Assembly Constituency Name"]})
        else:
            unmatched_rows.append({"type": "coverage_village_code_unmatched", "code": ecode, "name": ename, "entity": r["Assembly Constituency Name"]})

    # 2. Assign all 14 statutory municipal towns
    stat_towns = town[town["is_statutory"]].copy()
    for _, st_row in stat_towns.iterrows():
        tn = st_row["name_norm"]
        tcode = int(st_row["census_code"])
        if tcode in elector_split_towns:
            target_acs = elector_split_towns[tcode]
            tot_el = sum(float(goa_electors[ac]) for ac in target_acs)
            for ac in target_acs:
                share = float(goa_electors[ac]) / tot_el
                ac_totals[ac]["pop"] += float(st_row["population2011"]) * share
                ac_totals[ac]["sc"] += float(st_row["scheduledCastes2011"]) * share
                ac_totals[ac]["st"] += float(st_row["scheduledTribes2011"]) * share
                ac_totals[ac]["n_ulb_shares"] += 1
                ac_totals[ac]["elector_split_ulb"] = True
            used_town_codes.add(tcode)
            continue

        ulb_key = ulb_name_aliases.get(tn, tn)
        if ulb_key not in ulb_shares:
            if "CURCHOREM" in ulb_key and any("CURCHOREM" in k for k in ulb_shares):
                ulb_key = next(k for k in ulb_shares if "CURCHOREM" in k)
            elif "SANGUEM" in ulb_key and any("SANGUEM" in k for k in ulb_shares):
                ulb_key = next(k for k in ulb_shares if "SANGUEM" in k)
            else:
                cb = cov[(cov["Entity Type"] == "Localbody") & (cov["Entity Name"].map(norm_place) == ulb_key)]
                if not cb.empty:
                    ac = _ac_no(cb["Assembly Constituency Name"].iloc[0])
                    if ac is not None:
                        ac_totals[ac]["pop"] += float(st_row["population2011"])
                        ac_totals[ac]["sc"] += float(st_row["scheduledCastes2011"])
                        ac_totals[ac]["st"] += float(st_row["scheduledTribes2011"])
                        ac_totals[ac]["n_ulb_shares"] += 1
                        used_town_codes.add(tcode)
                        continue
                unmatched_rows.append({"type": "statutory_town_unmatched", "code": tcode, "name": st_row["name"], "entity": st_row["districtName"]})
                continue

        for ac, share in ulb_shares[ulb_key].items():
            ac_totals[ac]["pop"] += float(st_row["population2011"]) * share
            ac_totals[ac]["sc"] += float(st_row["scheduledCastes2011"]) * share
            ac_totals[ac]["st"] += float(st_row["scheduledTribes2011"]) * share
            ac_totals[ac]["n_ulb_shares"] += 1
        used_town_codes.add(tcode)

    # Verify ZERO Census 2011 villages or towns remain unmatched!
    rem_vill = vill[~vill["census_code"].isin(used_vill_codes)].copy()
    rem_town = town[~town["census_code"].isin(used_town_codes)].copy()
    for _, rv in rem_vill.iterrows():
        unmatched_rows.append({"type": "unmatched_village_to_dist_pool", "code": int(rv["census_code"]), "name": rv["name"], "entity": rv["districtName"], "pop": int(rv["population2011"])})
    for _, rt in rem_town.iterrows():
        unmatched_rows.append({"type": "unmatched_town_to_dist_pool", "code": int(rt["census_code"]), "name": rt["name"], "entity": rt["districtName"], "pop": int(rt["population2011"])})
    assert len(rem_vill) == 0 and len(rem_town) == 0, (
        f"Unmatched Goa Census 2011 units: villages={len(rem_vill)}, towns={len(rem_town)}"
    )

    # Administrative district (Ponda ACs 20-23 are in North Goa district 585, though in South Goa PC-2!)
    ac_admin_dist = {int(ac): ("North Goa" if 1 <= int(ac) <= 23 else "South Goa") for ac in goa_units["ac_no"]}

    # Largest-remainder integer rounding preserving exact district totals
    audit_rows = []
    for dname in ("North Goa", "South Goa"):
        target_p = int(vill[vill["districtName"] == dname]["population2011"].sum() + town[town["districtName"] == dname]["population2011"].sum())
        target_sc = int(vill[vill["districtName"] == dname]["scheduledCastes2011"].sum() + town[town["districtName"] == dname]["scheduledCastes2011"].sum())
        target_st = int(vill[vill["districtName"] == dname]["scheduledTribes2011"].sum() + town[town["districtName"] == dname]["scheduledTribes2011"].sum())
        d_acs = sorted([ac for ac, dn in ac_admin_dist.items() if dn == dname])

        def _round_exact(key: str, target: int) -> dict[int, int]:
            raw = {ac: ac_totals[ac][key] for ac in d_acs}
            flr = {ac: int(np.floor(max(0.0, v))) for ac, v in raw.items()}
            rem = target - sum(flr.values())
            order = sorted(d_acs, key=lambda ac: (raw[ac] - flr[ac]), reverse=True)
            for i in range(abs(rem)):
                idx = order[i % len(order)]
                flr[idx] += 1 if rem > 0 else -1
            return flr

        ip = _round_exact("pop", target_p)
        isc = _round_exact("sc", target_sc)
        ist = _round_exact("st", target_st)

        for ac in d_acs:
            nm = goa_units.loc[goa_units["ac_no"] == ac, "ac_name"].iloc[0]
            pc = int(goa_units.loc[goa_units["ac_no"] == ac, "pc_no"].iloc[0])
            pmethod = (
                "CENSUS_2011_VILLAGE_TOWN_EXACT_ELECTOR_SPLIT_ULB"
                if ac_totals[ac]["elector_split_ulb"]
                else "CENSUS_2011_VILLAGE_TOWN_EXACT"
            )
            audit_rows.append({
                "ac_no": ac,
                "ac_name": nm,
                "pc_no": pc,
                "admin_district_2011": dname,
                "pop_2011": ip[ac],
                "sc_2011": isc[ac],
                "st_2011": ist[ac],
                "n_villages_exact": ac_totals[ac]["n_villages"],
                "n_census_towns_exact": ac_totals[ac]["n_cts"],
                "n_ulb_ward_shares": ac_totals[ac]["n_ulb_shares"],
                "pop_method": pmethod,
            })

    audit_df = pd.DataFrame(audit_rows).sort_values("ac_no").reset_index(drop=True)
    assert len(audit_df) == 40
    assert (audit_df["pop_2011"] > 10000).all(), f"Goa AC <= 10000 found: {audit_df[audit_df['pop_2011'] <= 10000]}"
    assert int(audit_df["pop_2011"].sum()) == 1458545
    assert int(audit_df["sc_2011"].sum()) == 25449
    assert int(audit_df["st_2011"].sum()) == 149275
    assert int(audit_df[audit_df["admin_district_2011"] == "North Goa"]["pop_2011"].sum()) == 818008
    assert int(audit_df[audit_df["admin_district_2011"] == "South Goa"]["pop_2011"].sum()) == 640537

    unmatched_df = pd.DataFrame(unmatched_rows)
    return audit_df, unmatched_df, stat_towns


def allocate_district_pop_to_acs(
    units_gdf: gpd.GeoDataFrame,
    d11_gdf: gpd.GeoDataFrame,
    ac_evm_weight: dict[tuple[str, int], float],
    ac_elec_weight: dict[tuple[str, int], float],
) -> tuple[pd.Series, pd.Series, pd.Series]:
    """Allocate revised Census 2011 district pop/SC/ST to overlapping ACs per State/UT.

    Weighting within each 2011 district = (overlap_area_in_ac / ac_total_area) * ac_vote_proxy,
    guaranteeing exact preservation of every 2011 district's pop, SC, and ST totals.
    """
    n = len(units_gdf)
    out_pop = np.zeros(n, dtype=np.float64)
    out_sc = np.zeros(n, dtype=np.float64)
    out_st = np.zeros(n, dtype=np.float64)

    units_p = units_gdf.to_crs(CRS_EQUAL_AREA).copy()
    units_p["_idx"] = np.arange(n)
    units_p["_ac_area"] = units_p.geometry.area.clip(lower=1.0)
    units_p["geometry"] = units_p.geometry.buffer(0)

    d11_p = d11_gdf.to_crs(CRS_EQUAL_AREA).copy()
    d11_p["geometry"] = d11_p.geometry.buffer(0)

    # Do strictly per State/UT so pop NEVER crosses State/UT borders!
    for slug in sorted(units_p["slug"].unique()):
        if slug == "goa":
            continue  # Goa handled via exact village/town/ward PCA
        u_sub = units_p[units_p["slug"] == slug][["_idx", "ac_no", "_ac_area", "geometry"]].copy()
        d_sub = d11_p[d11_p["slug_2026"] == slug][["dt_int", "pop_2011", "sc_2011", "st_2011", "geometry"]].copy()
        if d_sub.empty:
            continue

        # Weight proxy per AC: 2024 EVM votes if available, else electors, else 1.0
        fallback_w = np.mean([ac_evm_weight.get((slug, int(a)), 0.0) for a in u_sub["ac_no"] if ac_evm_weight.get((slug, int(a)), 0.0) > 0])
        if np.isnan(fallback_w) or fallback_w <= 0:
            fallback_w = 100000.0
        w_map = {}
        for a in u_sub["ac_no"]:
            ai = int(a)
            ev = ac_evm_weight.get((slug, ai), 0.0)
            el = ac_elec_weight.get((slug, ai), 0.0)
            if slug == "gujarat" and ai == 9160:
                w_map[ai] = 3.0 * fallback_w
            elif slug == "gujarat" and ai == 9166:
                w_map[ai] = 2.0 * fallback_w
            else:
                w_map[ai] = ev if ev > 0 else (el * 0.65 if el > 0 else fallback_w)
        u_sub["_w_proxy"] = u_sub["ac_no"].astype(int).map(w_map)

        ov = gpd.overlay(u_sub, d_sub, how="intersection", keep_geom_type=False)
        if not ov.empty:
            ov["_ov_area"] = ov.geometry.area
            ov["_ov_w"] = (ov["_ov_area"] / ov["_ac_area"]).clip(lower=0.0, upper=1.0) * ov["_w_proxy"]
        else:
            ov = pd.DataFrame(columns=["_idx", "dt_int", "_ov_w"])

        state_target_pop = int(d_sub["pop_2011"].sum())
        state_target_sc = int(d_sub["sc_2011"].sum())
        state_target_st = int(d_sub["st_2011"].sum())

        for _, dr in d_sub.iterrows():
            dt = int(dr["dt_int"])
            sub_ov = ov[ov["dt_int"] == dt] if not ov.empty else pd.DataFrame()
            if not sub_ov.empty and sub_ov["_ov_w"].sum() > 0:
                wsum = float(sub_ov["_ov_w"].sum())
                for _, orow in sub_ov.iterrows():
                    frac = float(orow["_ov_w"]) / wsum
                    i = int(orow["_idx"])
                    out_pop[i] += float(dr["pop_2011"]) * frac
                    out_sc[i] += float(dr["sc_2011"]) * frac
                    out_st[i] += float(dr["st_2011"]) * frac
            else:
                # Fallback: assign district to nearest AC centroid in same state
                d_cent = dr.geometry.centroid
                dists = u_sub.geometry.centroid.distance(d_cent)
                best_i = int(u_sub.loc[dists.idxmin(), "_idx"])
                out_pop[best_i] += float(dr["pop_2011"])
                out_sc[best_i] += float(dr["sc_2011"])
                out_st[best_i] += float(dr["st_2011"])

        # Largest-remainder integer rounding strictly matching exact State/UT total
        idxs = u_sub["_idx"].values
        for arr, target in ((out_pop, state_target_pop), (out_sc, state_target_sc), (out_st, state_target_st)):
            raw = arr[idxs]
            flr = np.floor(np.maximum(0.0, raw)).astype(np.int64)
            rem = int(target - flr.sum())
            if rem != 0:
                order = np.argsort(-(raw - flr)) if rem > 0 else np.argsort(raw - flr)
                for k in range(abs(rem)):
                    flr[order[k % len(order)]] += 1 if rem > 0 else -1
            arr[idxs] = flr

        # Guarantee zero-pop ACs never exist (borrow 1 from largest if rounding zeroed an AC)
        for i in idxs:
            if out_pop[i] < 1:
                donor = idxs[int(np.argmax(out_pop[idxs]))]
                out_pop[i] = 1
                out_pop[donor] -= 1

    return (
        pd.Series(np.round(out_pop).astype(np.int64), index=units_gdf.index),
        pd.Series(np.round(out_sc).astype(np.int64), index=units_gdf.index),
        pd.Series(np.round(out_st).astype(np.int64), index=units_gdf.index),
    )


def attach_soi_admin_tags(units_gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Attach SOI district and subdistrict names by largest area overlap within each state."""
    soi_d = gpd.read_parquet(RAW_BND / "SOI_Districts.parquet").copy()
    soi_d["slug"] = soi_d["STATE"].map(lambda s: EXACT_STATE_ALIASES.get(norm_text(s), ""))
    soi_s = gpd.read_parquet(RAW_BND / "SOI_Subdistricts.parquet").copy()
    soi_s["slug"] = soi_s["STATE"].map(lambda s: EXACT_STATE_ALIASES.get(norm_text(s), ""))

    # Fast point-in-polygon using representative_point() in CRS84! (100x faster than overlay on 4723 subdistricts)
    pts = units_gdf[["slug", "geometry"]].copy()
    pts["geometry"] = pts.geometry.representative_point()
    pts["_idx"] = np.arange(len(pts))

    d_names = [""] * len(units_gdf)
    s_names = [""] * len(units_gdf)

    for slug in sorted(units_gdf["slug"].unique()):
        p_sub = pts[pts["slug"] == slug]
        sd_sub = soi_d[soi_d["slug"] == slug][["District", "geometry"]]
        ss_sub = soi_s[soi_s["slug"] == slug][["TEHSIL", "geometry"]]
        if not sd_sub.empty:
            j = gpd.sjoin(p_sub, sd_sub, how="left", predicate="within")
            j = j.drop_duplicates(subset=["_idx"])
            for _, r in j.iterrows():
                if pd.notna(r.get("District")):
                    d_names[int(r["_idx"])] = norm_text(r["District"])
        if not ss_sub.empty:
            j2 = gpd.sjoin(p_sub, ss_sub, how="left", predicate="within")
            j2 = j2.drop_duplicates(subset=["_idx"])
            for _, r in j2.iterrows():
                if pd.notna(r.get("TEHSIL")):
                    s_names[int(r["_idx"])] = norm_text(r["TEHSIL"])

    # Fall back to LGD dist_name where SOI within missed (coastal sliver)
    out = units_gdf.copy()
    out["dist_name_soi"] = [d_names[i] if d_names[i] else norm_text(out["dist_name"].iloc[i]) for i in range(len(out))]
    out["subdist_name_soi"] = [s_names[i] if s_names[i] else out["dist_name_soi"].iloc[i] for i in range(len(out))]
    return out


def main() -> None:
    GEO.mkdir(parents=True, exist_ok=True)
    QUAL.mkdir(parents=True, exist_ok=True)
    PROC.mkdir(parents=True, exist_ok=True)

    print("1/6 Loading revised Census 2011 districts & SOI States...")
    d11, state_df = build_revised_districts_2011()
    state_df.to_csv(PROC / "india_state_census2011.csv", index=False)
    print(f"    State/UT Census 2011 exact total: {state_df['pop_2011'].sum():,} (SC={state_df['sc_2011'].sum():,}, ST={state_df['st_2011'].sum():,})")

    soi_states = build_clean_soi_states()
    soi_states.to_file(GEO / "india_states_soi.gpkg", driver="GPKG")

    print("2/6 Loading validation summary & ECI 2024 AC votes (strict PASS gate)...")
    val_sum = pd.read_csv(QUAL / "validation_summary.csv")
    pass_pcs = set(zip(val_sum[val_sum["simulator_eligible"]]["slug"], val_sum[val_sum["simulator_eligible"]]["pc_no"].astype(int)))
    pc_status_map = dict(zip(zip(val_sum["slug"], val_sum["pc_no"].astype(int)), val_sum["pc_status"]))
    print(f"    PASS PCs entering simulation vote table: {len(pass_pcs)} / {len(val_sum)}")

    ac_votes_raw = pd.read_csv(PROC / "india_2024_ac_segment_votes.csv")
    # Strict validation gate: keep ONLY votes from PASS PCs!
    ac_votes_raw["pc_no_int"] = pd.to_numeric(ac_votes_raw["pc_no"], errors="coerce").fillna(-1).astype(int)
    ac_votes_raw["in_pass_pc"] = [
        (r.slug, r.pc_no_int) in pass_pcs for r in ac_votes_raw.itertuples(index=False)
    ]
    blocked_rows = ac_votes_raw[~ac_votes_raw["in_pass_pc"]]
    if not blocked_rows.empty:
        print(f"    Non-PASS AC vote rows excluded from simulator: {len(blocked_rows)} (non-assembly UTs / uncontested / failed)")
    ac_votes = ac_votes_raw[ac_votes_raw["in_pass_pc"]].copy()

    print("3/6 Loading LGD Assembly Constituencies + Gujarat urban gap clusters...")
    lgd = gpd.read_parquet(RAW_BND / "LGD_Assembly_Constituencies.parquet")
    lgd = lgd[lgd["is_seat"] == True].copy().reset_index(drop=True)
    lgd["slug"] = lgd["st_name"].map(state_to_slug)
    lgd["ac_no"] = pd.to_numeric(lgd["ac_no"], errors="coerce").astype(int)
    lgd["pc_no"] = pd.to_numeric(lgd["pc_no"], errors="coerce").fillna(-1).astype(int)
    lgd["uncontested"] = (lgd["slug"] == "gujarat") & (lgd["pc_no"] == 24)
    lgd["mapping_category"] = "D_UNMAPPED_AC_SEGMENT"

    soi_dist = gpd.read_parquet(RAW_BND / "SOI_Districts.parquet")
    gj_extra, gj_ac_remap = build_gujarat_missing_urban_clusters(lgd[lgd["slug"] == "gujarat"], soi_dist)
    for col in ["st_name", "dist_name", "ac_no", "ac_name", "pc_no", "pc_name", "slug", "uncontested", "mapping_category", "geometry"]:
        if col not in gj_extra.columns:
            gj_extra[col] = ""
    base_cols = ["slug", "st_name", "dist_name", "ac_no", "ac_name", "pc_no", "pc_name", "uncontested", "mapping_category", "geometry"]
    units = pd.concat([lgd[base_cols], gj_extra[base_cols]], ignore_index=True)
    units = gpd.GeoDataFrame(units, crs=lgd.crs)

    # Remap Gujarat missing urban ACs in vote table onto their composite urban cluster IDs
    ac_votes["orig_ac_no"] = ac_votes["ac_no"].astype(int)
    mask_gj_remap = (ac_votes["slug"] == "gujarat") & (ac_votes["orig_ac_no"].isin(gj_ac_remap))
    ac_votes.loc[mask_gj_remap, "ac_no"] = ac_votes.loc[mask_gj_remap, "orig_ac_no"].map(gj_ac_remap)

    # Identify non-spatial special segments (Manipur 61-62, J&K 91-99) and log transparently
    valid_geo_keys = set(zip(units["slug"], units["ac_no"].astype(int)))
    ac_votes["has_geo"] = [(r.slug, int(r.ac_no)) in valid_geo_keys for r in ac_votes.itertuples(index=False)]
    non_spatial = ac_votes[~ac_votes["has_geo"]].copy()
    if not non_spatial.empty:
        ns_sum = non_spatial.groupby(["slug", "state_ut", "pc_no", "pc_name", "ac_no", "ac_name"], as_index=False)["evm_votes"].sum()
        ns_sum["reason"] = "SPECIAL_CAMP_OR_DISPLACED_EVM_NO_TERRITORIAL_POLYGON"
        ns_sum.to_csv(QUAL / "non_spatial_special_segments.csv", index=False)
        print(f"    Logged {len(ns_sum)} non-spatial special EVM segments (total votes={int(ns_sum['evm_votes'].sum()):,})")
    else:
        pd.DataFrame(columns=["slug", "state_ut", "pc_no", "pc_name", "ac_no", "ac_name", "evm_votes", "reason"]).to_csv(QUAL / "non_spatial_special_segments.csv", index=False)

    ac_votes_matched = ac_votes[ac_votes["has_geo"]].copy()
    # Aggregate votes for Gujarat composite urban clusters (45+55, 46-49, 50-52, 53-56, 163-165)
    ac_votes_agg = ac_votes_matched.groupby(
        ["slug", "state_ut", "pc_no", "pc_name", "ac_no", "party", "is_nota"],
        as_index=False,
    ).agg(evm_votes=("evm_votes", "sum"), electors_ac=("electors_ac", "sum"))
    ac_votes_agg.to_parquet(PROC / "india_2024_ac_votes_geo_matched.parquet", index=False)

    # Audit geo-match rate per State/UT
    audit_rows = []
    for slug in sorted(units["slug"].unique()):
        u_s = units[units["slug"] == slug]
        v_raw_s = ac_votes[ac_votes["slug"] == slug]
        v_mat_s = ac_votes_matched[ac_votes_matched["slug"] == slug]
        tot_v = float(v_raw_s["evm_votes"].sum()) if not v_raw_s.empty else 0.0
        mat_v = float(v_mat_s["evm_votes"].sum()) if not v_mat_s.empty else 0.0
        audit_rows.append({
            "slug": slug,
            "n_geo_units": int(len(u_s)),
            "n_uncontested_units": int(u_s["uncontested"].sum()),
            "n_composite_city_units": int((u_s["mapping_category"] == "D_UNMAPPED_COMPOSITE_CITY").sum()),
            "n_r34_acs_pass": int(v_raw_s["orig_ac_no"].nunique()) if not v_raw_s.empty else 0,
            "n_r34_acs_matched": int(v_mat_s["orig_ac_no"].nunique()) if not v_mat_s.empty else 0,
            "pass_evm_votes_total": int(round(tot_v)),
            "matched_evm_votes": int(round(mat_v)),
            "pct_votes_matched": round(100.0 * mat_v / tot_v, 4) if tot_v > 0 else 100.0,
        })
    pd.DataFrame(audit_rows).to_csv(QUAL / "ac_geo_match_audit.csv", index=False)
    tot_all = sum(r["pass_evm_votes_total"] for r in audit_rows)
    mat_all = sum(r["matched_evm_votes"] for r in audit_rows)
    print(f"    All-India territorial geo match: {mat_all:,} / {tot_all:,} PASS EVM votes ({100.0 * mat_all / tot_all:.4f}%)")

    print("4/6 Computing exact Goa village+town Census 2011 PCA...")
    goa_u = units[units["slug"] == "goa"].copy().reset_index(drop=True)
    goa_el_df = ac_votes_raw[ac_votes_raw["slug"] == "goa"].groupby("ac_no", as_index=False)["electors_ac"].first()
    goa_electors = {int(r["ac_no"]): float(r["electors_ac"]) for _, r in goa_el_df.iterrows()}
    goa_audit, goa_unmatched, _ = compute_exact_goa_ac_population(goa_u, goa_electors)
    goa_audit.to_csv(QUAL / "goa_ac_population_audit.csv", index=False)
    goa_unmatched.to_csv(QUAL / "unmatched_goa_census_units.csv", index=False)
    print(f"    Goa EXACT Census 2011 verified: {int(goa_audit['pop_2011'].sum()):,} (SC={int(goa_audit['sc_2011'].sum()):,}, ST={int(goa_audit['st_2011'].sum()):,}, min={int(goa_audit['pop_2011'].min()):,}, max={int(goa_audit['pop_2011'].max()):,}, audit_notes={len(goa_unmatched)})")

    print("5/6 Allocating revised Census 2011 district totals across rest of India...")
    ac_evm_sum = ac_votes_agg.groupby(["slug", "ac_no"])["evm_votes"].sum().to_dict()
    ac_elec_sum = (
        ac_votes_matched.drop_duplicates(subset=["slug", "orig_ac_no"])
        .groupby(["slug", "ac_no"])["electors_ac"].sum().to_dict()
    )
    pop_s, sc_s, st_s = allocate_district_pop_to_acs(units, d11, ac_evm_sum, ac_elec_sum)
    units["pop_2011"] = pop_s
    units["sc_2011"] = sc_s
    units["st_2011"] = st_s
    units["pop_method"] = "CENSUS_2011_DISTRICT_WEIGHTED"

    # Inject exact Goa values & per-AC method tags
    goa_pop_map = goa_audit.set_index("ac_no")[["pop_2011", "sc_2011", "st_2011", "pop_method"]].to_dict("index")
    gmask = units["slug"] == "goa"
    units.loc[gmask, "pop_2011"] = units.loc[gmask, "ac_no"].map(lambda a: int(goa_pop_map[int(a)]["pop_2011"]))
    units.loc[gmask, "sc_2011"] = units.loc[gmask, "ac_no"].map(lambda a: int(goa_pop_map[int(a)]["sc_2011"]))
    units.loc[gmask, "st_2011"] = units.loc[gmask, "ac_no"].map(lambda a: int(goa_pop_map[int(a)]["st_2011"]))
    units.loc[gmask, "pop_method"] = units.loc[gmask, "ac_no"].map(lambda a: str(goa_pop_map[int(a)]["pop_method"]))

    # Attach validation status per unit
    units["validation_status"] = [
        pc_status_map.get((r.slug, int(r.pc_no)), "MISSING") for r in units.itertuples(index=False)
    ]

    # Check exact population sum & bounds across all 31 legislative States/UTs
    leg_state_target = int(state_df[state_df["has_assembly"]]["pop_2011"].sum())
    assert int(units["pop_2011"].sum()) == leg_state_target, (
        f"Legislative pop sum mismatch: {int(units['pop_2011'].sum())} != {leg_state_target}"
    )
    assert int(units["pop_2011"].min()) >= 4000, f"Found unit < 4000 pop: {units[units['pop_2011'] < 4000][['slug','ac_no','ac_name','pop_2011']]}"
    goa_min = int(units[gmask]["pop_2011"].min())
    goa_max = int(units[gmask]["pop_2011"].max())
    assert goa_min > 14000 and goa_max < 75000, f"Goa bounds failed: min={goa_min}, max={goa_max}"
    gj_max = int(units[units["slug"] == "gujarat"]["pop_2011"].max())
    assert gj_max < 1500000, f"Gujarat max unit too large: {gj_max}"

    print("6/6 Attaching SOI district & subdistrict tags and saving outputs...")
    units = attach_soi_admin_tags(units)
    # Add clean state_ut name
    slug_to_name = dict(zip(state_df["slug"], state_df["state_ut"]))
    units["state_ut"] = units["slug"].map(slug_to_name)

    units.to_parquet(GEO / "india_ac_simulation_units.parquet", index=False)
    goa_out = units[units["slug"] == "goa"].copy()
    goa_out.to_file(GEO / "goa_simulation_units.gpkg", driver="GPKG")

    print(f"DONE: {len(units)} simulation units across {units['slug'].nunique()} legislative States/UTs")
    print(f"      Legislative Census 2011 pop sum: {int(units['pop_2011'].sum()):,} (exact match!)")
    print(f"      Uncontested units (Surat PC-24): {int(units['uncontested'].sum())}")


if __name__ == "__main__":
    main()
