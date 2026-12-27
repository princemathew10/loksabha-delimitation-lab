"""Verify simulation outputs, contiguity, pop balance, determinism, SC/ST, and 'best found' terminology."""
import json
from pathlib import Path
import geopandas as gpd
import networkx as nx
import pandas as pd

from src.simulate.recom import build_fast_graph, load_yaml, simulate_one_state
from src.seats import build_seat_allocation_table

ROOT = Path(__file__).resolve().parent.parent


def test_all_31_legislative_entities_simulated():
    raw_path = ROOT / "data/processed/raw_state_simulation_results.json"
    with open(raw_path, "r", encoding="utf-8") as fh:
        results = json.load(fh)
    assert len(results) == 31
    bad = [r for r in results if r.get("status") != "OK"]
    assert not bad, f"Non-OK states: {bad}"


def test_goa_exact_census_and_sample_maps_contiguous_balanced():
    goa_audit = pd.read_csv(ROOT / "data/quality/goa_ac_population_audit.csv")
    assert len(goa_audit) == 40
    assert int(goa_audit["pop_2011"].sum()) == 1458545
    assert int(goa_audit["sc_2011"].sum()) == 25449
    assert int(goa_audit["st_2011"].sum()) == 149275
    assert int(goa_audit[goa_audit["admin_district_2011"] == "North Goa"]["pop_2011"].sum()) == 818008
    assert int(goa_audit[goa_audit["admin_district_2011"] == "South Goa"]["pop_2011"].sum()) == 640537

    with open(ROOT / "data/processed/state_sample_maps/goa.json", "r", encoding="utf-8") as fh:
        g_meta = json.load(fh)
    assert g_meta["effective_epsilon"] == 0.10
    assert g_meta["n_plans"] >= 200
    assert len(g_meta["samples"]) == 3

    gdf = gpd.read_file(ROOT / "data/geo/goa_simulation_units.gpkg").to_crs("EPSG:7755")
    graph, _ = build_fast_graph(gdf, "goa")
    ac_to_node = {int(graph.node_data(n)["ac_no"]): n for n in graph.nodes}
    ideal = 1458545 / 3.0

    for label, sdata in g_meta["samples"].items():
        assert sdata["pop_dev_max_pct"] <= 10.05, f"{label} pop dev > 10%: {sdata['pop_dev_max_pct']}"
        for seat_no in (1, 2, 3):
            seat_nodes = [ac_to_node[int(ac)] for ac, s in sdata["ac_to_seat"].items() if int(s) == seat_no]
            assert graph.is_node_set_connected(set(seat_nodes)), f"Goa {label} seat {seat_no} not contiguous!"
            pop_s = sum(int(graph.node_data(n)["pop_int"]) for n in seat_nodes)
            assert abs(pop_s - ideal) / ideal <= 0.1005


def test_goa_fixed_seed_reproducibility():
    sim_cfg = load_yaml(ROOT / "config/simulation.yaml")
    # Use a fast override to verify deterministic seeding without doubling full runtime
    fast_cfg = dict(sim_cfg)
    fast_cfg["state_overrides"] = {"goa": {"steps": 120, "burn_in": 20, "thin": 2, "min_polsby_popper": 0.10}}
    alliances_cfg = load_yaml(ROOT / "config/alliances.yaml")
    seats_df = build_seat_allocation_table()
    leg_df = seats_df[seats_df["has_assembly"]].reset_index(drop=True)
    goa_idx = int(leg_df[leg_df["slug"] == "goa"].index[0])
    args = (
        "goa", "Goa", goa_idx, "state", 2, 3,
        ROOT / "data/geo/india_ac_simulation_units.parquet",
        ROOT / "data/processed/india_2024_ac_votes_geo_matched.parquet",
        fast_cfg, alliances_cfg,
    )
    # Run in temp without overwriting? Save/restore files around check:
    orig_json = (ROOT / "data/processed/state_sample_maps/goa.json").read_text(encoding="utf-8")
    orig_csv = (ROOT / "data/processed/ensembles/goa.csv").read_bytes()
    orig_gcsv = (ROOT / "data/processed/goa_ensemble_results.csv").read_bytes()
    orig_gmaps = {p: p.read_bytes() for p in (ROOT / "data/processed/goa_sample_maps").glob("*.geojson")}
    try:
        r1 = simulate_one_state(args)
        r2 = simulate_one_state(args)
        assert r1["alliance_summary"] == r2["alliance_summary"]
        assert r1["party_summary"] == r2["party_summary"]
        assert r1["n_plans"] == r2["n_plans"]
    finally:
        (ROOT / "data/processed/state_sample_maps/goa.json").write_text(orig_json, encoding="utf-8")
        (ROOT / "data/processed/ensembles/goa.csv").write_bytes(orig_csv)
        (ROOT / "data/processed/goa_ensemble_results.csv").write_bytes(orig_gcsv)
        for p, b in orig_gmaps.items():
            p.write_bytes(b)


def test_party_alliance_separate_best_found_and_scst():
    with open(ROOT / "data/processed/india_national_summary.json", "r", encoding="utf-8") as fh:
        nat = json.load(fh)
    assert "party_wise" in nat and "alliance_wise" in nat
    assert "PROVISIONAL SIMULATION" in nat["disclaimer"]
    for a, info in nat["alliance_wise"].items():
        assert "best found" in info["label"].lower()
        assert "maximum possible" not in info["label"].lower() or "not maximum possible" in info["label"].lower()

    res_df = pd.read_csv(ROOT / "data/processed/india_sc_st_reservations.csv")
    assert len(res_df) == 36
    assert int(res_df["expanded_seats"].sum()) == 824
    assert int(res_df["sc_seats_provisional"].sum() + res_df["st_seats_provisional"].sum() + res_df["gen_seats_provisional"].sum()) == 824
    assert res_df["method_note"].str.contains("PROVISIONAL ASSUMPTION").all()
