# loksabha-delimitation-lab

> **PROVISIONAL SIMULATION — NOT OFFICIAL DELIMITATION COMMISSION BOUNDARIES.**
> This repository simulates Lok Sabha constituency redraws under the **Constitution (107th Amendment) Act, 2026** and **Delimitation Act, 2026** (assented 12 Dec 2026) using official ECI 2024 data, Census 2011 population figures, Survey of India / LGD boundaries, and GerryChain (ReCom). The **Delimitation Commission of India** makes the final allocation, SC/ST reservations, and boundaries.

## Headline Numbers (543 → 824 Lok Sabha Seats)

| Metric | Value |
|---|---|
| **States (28)** | `524 → 792` seats (`ROUND_HALF_UP(existing × 1.5)`) |
| **Union Territories (8)** | `19 → 32` seats |
| **All-India Total** | **`543 → 824` seats (`+281`)** |
| **2024 Validation Gate (all 543 PCs)** | **`536 PASS`**, **`0 FAIL`**, **`6 NO_ASSEMBLY_SEGMENTS`** (5 non-assembly UTs), **`1 UNCONTESTED_NO_VOTE_DATA`** (Surat PC-24) |
| **Territorial EVM Vote Geo Match** | **`99.9947%`** (`640,453,263 / 640,487,442` PASS EVM votes; 11 special camp rows logged) |
| **Simulated Legislative States/UTs** | **31 States/UTs (`813` expanded seats)** via parallel GerryChain ReCom |
| **Non-Assembly UTs** | **5 UTs (`6 → 11` seats)** kept separate (`NO_SUB_PC_VOTE_UNITS`) |
| **Census 2011 Exact Basis** | **`1,210,854,977`** pop (`SC 201,378,372`, `ST 104,545,716`); Goa exact village+town PCA **`1,458,545`** |

## Live Interactive Dashboard (GitHub Pages)

- **4-Page Mobile-Responsive Dashboard:** https://princemathew10.github.io/loksabha-delimitation-lab/ (National View, State Drill-Down, Party Scenario Explorer with tolerance/compactness sliders & outlier alerts, Method & Plain-English Statistical Terms Guide — each page ends with **3 dynamic Key Insight Cards**). Deployed automatically from `web/` + `data/processed/dashboard/` via [`.github/workflows/pages.yml`](.github/workflows/pages.yml).
- **All 36 States & UTs Analysis Report:** [`docs/all_states_analysis.md`](docs/all_states_analysis.md) (structured region-by-region tables, top boundary-swing states, fragile seats, and 3 takeaways for every State and UT).

## Key Visuals

- **All-India Overview & 813-Seat Ensemble**: [`web/assets/india_delimitation_overview.png`](web/assets/india_delimitation_overview.png)
- **Goa (2 → 3 Seats) — 3 Sample Maps**: [`web/assets/goa_3_sample_maps.png`](web/assets/goa_3_sample_maps.png)
- **6 Major States Sample Plans**: [`web/assets/india_featured_states_maps.png`](web/assets/india_featured_states_maps.png)
- **Interactive Web Explorer (all 36 States/UTs)**: [`web/index.html`](web/index.html)

## Issues & Turnarounds (Transparency Note)

1. **State CEO Form 20 portals geo-blocked (HTTP 403)** from non-India cloud IPs → fell back to official **ECI GE-2024 Report #34** (AC segments) validated strictly against **Report #33** (`D_UNMAPPED` Category D). Local Form 20 PDFs can be ingested with `src/parse/form20.py`.
2. **`censusindia.gov.in` unreachable** from VM → used ORGI-derived revised Census 2011 PCA extracts cross-checked against exact official totals.
3. **Homonym IND candidates in 3 Tamil Nadu PCs** (`Chennai Central`, `Tiruvannamalai`, `Pollachi`) → fixed occurrence-order matching in `src/parse/validate.py`, reaching `536 / 536 PASS (0 FAIL)`.
4. **Gujarat LGD omits 20 urban ACs** (Ahmedabad `45–56`, Surat `160–167`) → extracted missing holes from `SOI_Districts` into 7 explicitly tagged `D_UNMAPPED_COMPOSITE_CITY` clusters (`0` votes dropped).
5. **Surat PC-24 uncontested** (Report #2A) → stored as `NaN` / no vote data (never `0`).
6. **Uniform deep ensembles across all 31 legislative States/UTs** → upgraded `init_balanced_partition` + deeper schedules (**66.6s**, **192–581 plans per state**; **10** at exact **`±10%`**, **14** at `11–15%`, **7** coarse-AC states at `17–39%` logged in `data/processed/state_simulation_summary.csv`). Goa originally had village+town crosswalk CSVs publicly available; see [`docs/limitations.md`](docs/limitations.md).

Full details in [`docs/limitations.md`](docs/limitations.md).

## Repository Structure

```text
config/
  seats_india.yaml      # 28 States + 8 UTs existing seats (543 -> 824)
  alliances.yaml        # Editable 2024 alliance membership (NDA/INDIA/OTHER) & colors
  simulation.yaml       # Fixed seed, ±10% pop tolerance, adaptive ReCom schedule
data/
  raw/manifest.csv      # Source URL, date, size & SHA-256 for every raw file (raw blobs gitignored)
  quality/              # validation.csv, validation_summary.csv, mapping_coverage.csv, audit CSVs
  processed/            # National/state/Goa summaries, sample maps, postal votes, uncontested CSV
  geo/                  # Simulation GeoPackages/Parquets (gitignored large blobs)
src/
  seats.py              # Exact ROUND_HALF_UP 50% rule
  download/             # Official data fetcher, manifest logger, Form 20 availability tracker
  parse/                # ECI #33/#34/#2A parser, strict validator, pdfplumber Form 20 parser
  geo/                  # A/B/C/D mapping hierarchy, all-India & Goa Census 2011 builder
  simulate/             # SC/ST provisional reservations, parallel ReCom, evaluator, map renderer
web/                    # Offline-friendly interactive explorer + PNG assets + simplified GeoJSONs
tests/                  # pytest verification suite (seat math, validation, uncontested, mapping, ReCom)
docs/                   # sources.md, method.md, limitations.md
```

## Quickstart (Reproduce Everything)

```bash
python3 -m pip install -r requirements.txt

# 1. Verify seat allocation (543 -> 824)
python3 -m src.seats

# 2. Download raw sources (with SHA-256 manifest) & parse ECI 2024 reports
python3 -m src.download.fetch_all
python3 -m src.parse.eci_2024

# 3. Run strict candidate-level validation gate (536 PASS / 0 FAIL)
python3 -m src.parse.validate

# 4. Build simulation geo units (exact Goa PCA + revised Census 2011 + SOI tags)
python3 -m src.geo.build_india_units

# 5. Run parallel GerryChain ReCom across all 31 legislative States/UTs
python3 -m src.simulate.recom

# 6. Aggregate national 824-seat party & alliance summaries (2,000 MC draws)
python3 -m src.simulate.evaluate

# 7. Render PNG maps & export web GeoJSONs
python3 -m src.simulate.render_maps

# 8. Run tests
pytest -v
```

### Viewing the Interactive Web Explorer

```bash
python3 -m http.server 8000 --directory web
# Open http://localhost:8000 in your browser
```

### Ingesting Local Form 20 Booth PDFs (When Run Inside India)

Place CEO/DEO Form 20 PDFs locally and parse them via [`src/parse/form20.py`](src/parse/form20.py) (`parse_form20_pdf`), then map booths with [`src/geo/map_units.py`](src/geo/map_units.py) (`classify_and_map_booths`) using the strict `A → B → C → D` hierarchy with zero silent fuzzy matching.

## Documentation & Terminology

- **Party-wise vs Alliance-wise:** Always reported separately; edit [`config/alliances.yaml`](config/alliances.yaml) to re-group parties.
- **"Best found", not "maximum possible":** Extreme maps from ReCom represent the highest count observed in our fixed-seed ensemble, never a proven mathematical maximum.
- **No PII, no booth-number cross-election joins:** See [`docs/sources.md`](docs/sources.md), [`docs/method.md`](docs/method.md), and [`docs/limitations.md`](docs/limitations.md).
- **License:** Code licensed under MIT ([`LICENSE`](LICENSE)). Upstream datasets retain their respective licenses audited in [`docs/sources.md`](docs/sources.md).
