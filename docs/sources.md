# Data & Legal Sources

> **PROVISIONAL SIMULATION — NOT OFFICIAL DELIMITATION COMMISSION BOUNDARIES.**
> Machine-readable provenance for every downloaded raw file (URL, download date, byte size, and SHA-256 checksum) is tracked in [`data/raw/manifest.csv`](../data/raw/manifest.csv).

## 1. Verified Legal Context (Official Gazette of India & PIB)

| Document | Citation / Date | Official Source URL | Local Staged File |
|---|---|---|---|
| Constitution (107th Amendment) Act, 2026 | Assented 12 Dec 2026; Gazette Part II, Sec. 1, No. 53 (`CG-DL-E-12122026-278682`) | https://egazette.gov.in/WriteReadData/2026/278682.pdf | `data/raw/legal/107th_amendment_2026.pdf` |
| Delimitation Act, 2026 | Act No. 23 of 2026, assented 12 Dec 2026 | https://egazette.gov.in/WriteReadData/2026/278681.pdf (PRS mirror: https://prsindia.org/files/bills_acts/bills_parliament/2026/Delimitation_Act_2026.pdf) | `data/raw/legal/delimitation_act_2026.pdf` |
| Commencement Notification — Delimitation Act, 2026 | S.O. 6788(E) | https://egazette.gov.in/WriteReadData/2026/278701.pdf | `data/raw/legal/commencement_delimitation_2026.pdf` |
| Union Territories Laws (Amendment) Act, 2026 | Act No. 22 of 2026 | https://egazette.gov.in/WriteReadData/2026/278680.pdf | `data/raw/legal/ut_laws_amendment_2026.pdf` |
| Commencement Notification — UT Laws (Amendment) Act, 2026 | S.O. 6789(E) | https://egazette.gov.in/WriteReadData/2026/278702.pdf | Recorded in `data/raw/manifest.csv` if fetched |
| PIB Press Release (FAQs on Delimitation Act, 2026) | 16 Dec 2026 (`PRID=2350310`) | https://www.pib.gov.in/PressReleasePage.aspx?PRID=2350310 | Web reference |
| PIB Press Release (Assent Note) | 12 Dec 2026 (`PRID=2348833`) | https://www.pib.gov.in/PressReleasePage.aspx?PRID=2348833 | Web reference |
| PIB Press Note | `NoteId=161045` | https://www.pib.gov.in/PressNoteDetails.aspx?id=161045&NoteId=161045&ModuleId=3 | Web reference |

*TLS note:* `egazette.gov.in` failed default OpenSSL chain verification on the remote Linux VM (`unable to get local issuer certificate`); official PDFs were fetched directly from `egazette.gov.in` with `curl -skL` and hashed in `data/raw/manifest.csv`.

## 2. Primary Election Data (Official ECI Statistical Reports)

1. **Lok Sabha 2024 Constituency-Wise Detailed Result (Report #33)**
   - File: `data/raw/eci/33-Constituency-Wise-Detailed-Result.xls`
   - Covers 542 contested Parliamentary Constituencies (8,901 candidate/NOTA rows), keeping EVM votes and postal votes strictly separate.
2. **Lok Sabha 2024 Details of Assembly Segment of PC (Report #34)**
   - File: `data/raw/eci/34-Details-Of-Assembly-Segment-Of-PC.xls`
   - Covers 65,859 AC-candidate/NOTA rows across 4,134 unique `(state, PC, AC)` rows. Parsed with `xlrd(..., ignore_workbook_corruption=True)` due to minor OLE short-stream metadata quirk.
3. **Lok Sabha 2024 Uncontested Seat Summary (Report #2A — Surat PC-24, Gujarat)**
   - File: `data/raw/eci/2A-Constituency-Data-Summery-Report-For-pc-Surat.xls`
   - Confirms 15 nominated, 6 rejected, 8 withdrawn, 1 contesting (BJP elected unopposed). Treated as having **no vote data (`NaN`)**, never zero.
4. **Lok Sabha 2019 Comparison Only (TCPD Indian Elections dataset)**
   - File: `data/raw/eci/All_States_GE.csv.gz`
   - Used strictly for **PC-level 2019 vs 2024 seat summary comparison**. Never joined to 2024 on booth number (Data Rule 7).
5. **State CEO Form 20 Booth-Wise PDFs**
   - Logged per State/UT in [`data/quality/form20_availability.csv`](../data/quality/form20_availability.csv). State CEO portals (including `ceogoa.nic.in` → `ceo.goa.gov.in`, HTTP 403) were geo-blocked from non-India VM IPs during automated acquisition; see [`limitations.md`](limitations.md) and [`README.md`](../README.md) for local `--local-dir` ingestion.

## 3. Census 2011 & Boundary Sources

| Dataset | Local File | License | Notes |
|---|---|---|---|
| Survey of India State/UT Boundaries | `data/raw/boundaries/SOI_States.parquet` | CC0-1.0 / CC-BY-4.0 (via `bharatlas.com` mirror) | 40 rows; filtered to `State_LGD != 0` → 36 States/UTs with Govt of India external boundaries |
| Survey of India Districts & Subdistricts | `SOI_Districts.parquet` (742), `SOI_Subdistricts.parquet` (4,723) | CC0-1.0 / CC-BY-4.0 | Used for administrative split metrics & Gujarat municipal hole extraction |
| LGD Assembly & Parliament Constituencies | `LGD_Assembly_Constituencies.parquet` (4,130), `LGD_Parliament_Constituencies.parquet` (545) | CC0-1.0 | Filtered to `is_seat == True` (4,102 AC polygons across 31 legislative States/UTs) |
| Census 2011 District Boundaries + PCA | `Districts_2011.parquet` (642) | CC0-1.0 | Two empty `TOT_P == 0` rows in J&K/Aksai Chin removed; totals overridden from revised PCA |
| Census 2011 Revised District PCA | `data/raw/census/pca-districts-2011-revised.csv` | ORGI public extract (via `populationindia.com`) | Exact 640 districts, **1,210,854,977** pop, **201,378,372** SC, **104,545,716** ST (includes revised Senapati Manipur `479,148`) |
| Census 2011 Total District PCA | `data/raw/census/pca-total-640districts.csv` | Via `pigshell/india-census-2011` | Cross-check table |
| Goa Census 2011 Village & Town PCA | `pca-villages-2011.csv` (334), `pca-towns-2011.csv` (70) | ORGI public extract (via `populationindia.com`) | Exact Goa totals: `551,731` rural + `906,814` urban = **`1,458,545`** (SC `25,449`, ST `149,275`) |
| Goa LGD Crosswalks | `goa_constituency_coverage.csv`, `goa_constituencies_mapping_urban.csv`, `goa_villages.csv` | **Unlicense** (`publicmap/amche-atlas`) | Maps Goa villages, Census towns, and municipal wards to ACs 1–40 |

*Access note:* `censusindia.gov.in` was unreachable from the remote VM (port 443 connection failure); ORGI-derived public extracts mirrored above were cross-checked against exact published totals.

## 4. License Audit of Referenced Unofficial Repositories

Before consulting or reusing any third-party repository, its license was checked via the GitHub API:

| Repository | License | How Used in This Repo |
|---|---|---|
| `github.com/s1d-labs/form20` | `null` (no license) | Consulted only to locate official CEO Goa URL; **zero code or data reused** |
| `github.com/divij-sinha/india-elections` | `MIT` | Inventory inspected (Goa absent); **zero unverified votes reused** |
| `github.com/yashveeeeeeer/india-geodata` | Docs `CC BY 4.0`; per-dataset varies (`NOASSERTION`) | **Only `CC0-1.0` datasets** (`Districts_2011.parquet`) and TCPD 2019 comparison (`All_States_GE.csv.gz`, non-commercial citation) used |
| `github.com/Vonter/india-polling-stations` | `null` (no license) | Karnataka only (KSRSAC polygons); **not reused** |
| `github.com/datameet/maps` | `MIT` repo / `CC BY-SA 2.5 IN` constituencies (`indian_village_boundaries`: `ODbL-1.0`) | Checked `India_AC.shp` solely to test whether missing Gujarat urban ACs (`45–56`, `160–167`) existed — they did not, so **discarded and not reused** |
| `github.com/publicmap/amche-atlas` | `Unlicense` | Reused Goa LGD crosswalk CSVs |
| `github.com/pigshell/india-census-2011` | Public Census extract | Reused `pca-total-640districts.csv` for cross-check |
| `github.com/in-rolls/eci_results` | `MIT` (code) | Inspected only; primary 2024 data comes directly from official ECI reports |
