"""Fast parallel downloader for all-India ECI 2024, Census 2011, and CC0 boundary datasets."""
from __future__ import annotations

import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from src.download.manifest import download_with_provenance, record_manifest_entry

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
RAW = REPO_ROOT / "data" / "raw"

HTTP_FILES = [
    # ECI GE 2024 official statistical reports
    (
        "https://www.eci.gov.in/eci-backend/public/all_files/GE-2024-statistical-report/33-Constituency-Wise-Detailed-Result.xls",
        RAW / "eci" / "33-Constituency-Wise-Detailed-Result.xls",
        "ECI GE-2024 Report 33 (PC Detailed Results)",
        "GODL-India / Public Record (ECI)",
        "Official 542 contested PCs; Surat uncontested excluded",
    ),
    (
        "https://www.eci.gov.in/eci-backend/public/all_files/GE-2024-statistical-report/34-Details-Of-Assembly-Segment-Of-PC.xls",
        RAW / "eci" / "34-Details-Of-Assembly-Segment-Of-PC.xls",
        "ECI GE-2024 Report 34 (Assembly Segment Votes)",
        "GODL-India / Public Record (ECI)",
        "Official EVM votes per Assembly Segment across India",
    ),
    (
        "https://www.eci.gov.in/eci-backend/public/all_files/GE-2024-statistical-report/2A-Constituency-Data-Summery-Report-For-pc-Surat.xls",
        RAW / "eci" / "2A-Constituency-Data-Summery-Report-For-pc-Surat.xls",
        "ECI GE-2024 Report 2A (Surat Uncontested)",
        "GODL-India / Public Record (ECI)",
        "Official uncontested record for PC-24 Surat, Gujarat",
    ),
    # Official CC0-1.0 boundaries via fast bharatlas R2 mirror (SOI / LGD)
    (
        "https://data.bharatlas.com/electoral/constituencies/LGD_Assembly_Constituencies.a8609081.parquet",
        RAW / "boundaries" / "LGD_Assembly_Constituencies.parquet",
        "LGD Assembly Constituencies (via bharatlas)",
        "CC0-1.0",
        "4,130 post-delimitation AC polygons incl. Assam 2023 & J&K 2022 fixes",
    ),
    (
        "https://data.bharatlas.com/electoral/constituencies/LGD_Parliament_Constituencies.d813855d.parquet",
        RAW / "boundaries" / "LGD_Parliament_Constituencies.parquet",
        "LGD Parliamentary Constituencies (via bharatlas)",
        "CC0-1.0",
        "543 PC polygons incl. Assam 2023 & J&K 2022 fixes",
    ),
    (
        "https://data.bharatlas.com/admin/districts/SOI_Districts.458ef276.parquet",
        RAW / "boundaries" / "SOI_Districts.parquet",
        "Survey of India Districts (via bharatlas)",
        "CC0-1.0 / CC-BY-4.0",
        "Official Govt of India district boundaries",
    ),
    (
        "https://data.bharatlas.com/admin/subdistricts/SOI_Subdistricts.60888025.parquet",
        RAW / "boundaries" / "SOI_Subdistricts.parquet",
        "Survey of India Subdistricts (via bharatlas)",
        "CC0-1.0",
        "Official Govt of India subdistrict/tehsil boundaries",
    ),
    (
        "https://data.bharatlas.com/admin/states/SOI_States.8d6d1ef2.parquet",
        RAW / "boundaries" / "SOI_States.parquet",
        "Survey of India States & UTs (via bharatlas)",
        "CC0-1.0 / CC-BY-4.0",
        "Official Govt of India external and state/UT boundaries",
    ),
    # Census 2011 PCA
    (
        "https://raw.githubusercontent.com/pigshell/india-census-2011/master/pca-total.csv",
        RAW / "census" / "pca-total-640districts.csv",
        "ORGI Census 2011 District PCA (640 districts)",
        "Public Record (Census of India / MIT repo)",
        "Exact TOT_P, P_SC, P_ST for all 640 Census 2011 districts",
    ),
    (
        "https://www.populationindia.com/data/pca-districts-2011.csv",
        RAW / "census" / "pca-districts-2011-revised.csv",
        "ORGI Census 2011 District PCA (revised totals)",
        "Public Record (ORGI via PopulationIndia)",
        "Cross-check revised Manipur (2,855,794) and India (1,210,854,977) totals",
    ),
    (
        "https://www.populationindia.com/data/pca-villages-2011.csv",
        RAW / "census" / "pca-villages-2011.csv",
        "ORGI Census 2011 Village PCA (Goa extract source)",
        "Public Record (ORGI via PopulationIndia)",
        "Used for exact Goa 334-village Census 2011 PCA",
    ),
    (
        "https://www.populationindia.com/data/pca-towns-2011.csv",
        RAW / "census" / "pca-towns-2011.csv",
        "ORGI Census 2011 Town PCA (Goa extract source)",
        "Public Record (ORGI via PopulationIndia)",
        "Used for exact Goa 70-town Census 2011 PCA",
    ),
    # Goa LGD official crosswalks (Unlicense public domain)
    (
        "https://raw.githubusercontent.com/publicmap/amche-atlas/main/data/lgd-code-csv-lookup/filtered/goa_constituency_coverage.csv",
        RAW / "census" / "goa_constituency_coverage.csv",
        "LGD Goa Constituency Coverage (via amche-atlas)",
        "Unlicense",
        "Official LGD village/town -> AC coverage table for Goa",
    ),
    (
        "https://raw.githubusercontent.com/publicmap/amche-atlas/main/data/lgd-code-csv-lookup/filtered/goa_constituencies_mapping_urban.csv",
        RAW / "census" / "goa_constituencies_mapping_urban.csv",
        "LGD Goa Urban Ward -> AC Mapping (via amche-atlas)",
        "Unlicense",
        "Official LGD municipal ward -> AC mapping for Goa split towns",
    ),
    (
        "https://raw.githubusercontent.com/publicmap/amche-atlas/main/data/lgd-code-csv-lookup/filtered/goa_villages.csv",
        RAW / "census" / "goa_villages.csv",
        "LGD Goa Villages Directory (via amche-atlas)",
        "Unlicense",
        "LGD village codes <-> Census 2011 codes for Goa",
    ),
]

GH_RELEASES = [
    (
        "yashveeeeeeer/india-geodata",
        "census/2011",
        "Districts_2011.parquet",
        RAW / "boundaries",
        "Census 2011 District Polygons (via india-geodata)",
        "https://github.com/yashveeeeeeer/india-geodata/releases/download/census/2011/Districts_2011.parquet",
        "CC0-1.0",
        "All 640 Census 2011 district polygons for exact PCA join",
    ),
    (
        "yashveeeeeeer/india-geodata",
        "electoral-results-tcpd-2026-11-28",
        "All_States_GE.csv.gz",
        RAW / "eci",
        "TCPD Lok Sabha Historical Results (2019 comparison)",
        "https://github.com/yashveeeeeeer/india-geodata/releases/download/electoral-results-tcpd-2026-11-28/All_States_GE.csv.gz",
        "TCPD Non-Commercial (cite Agarwal et al. 2021)",
        "Used strictly for separate 2019 vs 2024 state-level comparison",
    ),
]


def _record_existing_legal_pdfs() -> None:
    legal_map = {
        "107th_amendment_2026.pdf": (
            "Constitution (107th Amendment) Act, 2026",
            "https://egazette.gov.in/WriteReadData/2026/278682.pdf",
        ),
        "delimitation_act_2026.pdf": (
            "Delimitation Act, 2026 (Act No. 23 of 2026)",
            "https://egazette.gov.in/WriteReadData/2026/278681.pdf",
        ),
        "commencement_delimitation_2026.pdf": (
            "Commencement Notification S.O. 6788(E) (12 Dec 2026)",
            "https://egazette.gov.in/WriteReadData/2026/278701.pdf",
        ),
        "ut_laws_amendment_2026.pdf": (
            "Union Territories Laws (Amendment) Act, 2026 (Act No. 22 of 2026)",
            "https://egazette.gov.in/WriteReadData/2026/278680.pdf",
        ),
    }
    for fname, (label, url) in legal_map.items():
        p = RAW / "legal" / fname
        if p.exists() and p.stat().st_size > 0:
            record_manifest_entry(
                p,
                label,
                url,
                200,
                "Public Act / Gazette of India",
                "Downloaded from egazette.gov.in with curl -k due to missing local issuer cert",
            )


def _download_gh_asset(spec: tuple) -> str:
    repo, tag, pattern, dest_dir, source_name, url, lic, notes = spec
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = dest_dir / pattern
    if not (target.exists() and target.stat().st_size > 0):
        subprocess.run(
            ["gh", "release", "download", tag, "-R", repo, "-p", pattern, "-D", str(dest_dir), "--clobber"],
            check=True,
        )
    record_manifest_entry(target, source_name, url, 200, lic, notes)
    return f"OK GH: {target.name} ({target.stat().st_size // 1024} KB)"


def main() -> None:
    _record_existing_legal_pdfs()
    errors = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {}
        for url, dest, name, lic, notes in HTTP_FILES:
            futs[ex.submit(download_with_provenance, url, dest, name, lic, notes, 120)] = dest.name
        for spec in GH_RELEASES:
            futs[ex.submit(_download_gh_asset, spec)] = spec[2]
        for fut in as_completed(futs):
            label = futs[fut]
            try:
                res = fut.result()
                print(f"DONE {label}: {res if isinstance(res, str) else res.get('bytes') + ' bytes'}")
            except Exception as exc:
                print(f"ERR  {label}: {exc}")
                errors.append((label, str(exc)))
    if errors:
        raise SystemExit(f"Download errors: {errors}")
    print("All raw files fetched and recorded in data/raw/manifest.csv")


if __name__ == "__main__":
    main()
