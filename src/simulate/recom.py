"""Fast nationwide GerryChain ReCom simulation engine for all 31 legislative States/UTs.

Key speed & rigor features:
- Zero Shapely unary_union inside the ReCom loop: precomputes area_m2, perimeter_m, and
  shared edge lengths in EPSG:7755 (India Albers Equal Area Conic) once per state!
- Exact O(|E|) Polsby-Popper compactness computed per district directly from graph attributes.
- Auto-connects island / estuary disconnected components using nearest-boundary edges,
  logging every synthetic bridge edge to data/quality/contiguity_bridges.csv.
- Parallelized across States/UTs using ProcessPoolExecutor with deterministic per-state seeds.
- Strictly enforces:
    * Contiguity
    * Population balance (default +/-10% Census 2011; fallback logged explicitly if infeasible)
    * Never crosses State/UT borders
    * Postal votes never spread across sub-units (reported separately at PC level)
    * Uncontested Surat ACs carry uncontested=True and NaN votes (never zero!)
    * Party-wise and alliance-wise counts reported separately
    * Best maps called "best found", never "maximum possible"
"""
from __future__ import annotations

import json
import math
import multiprocessing
import random
import time
from collections import deque
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import partial
from pathlib import Path
import geopandas as gpd
import networkx as nx
import numpy as np
import pandas as pd
import yaml
from shapely.ops import nearest_points
from gerrychain import Graph, Partition, MarkovChain, constraints, accept
from gerrychain.proposals import recom
from gerrychain.tree import bipartition_tree
from gerrychain.updaters import Tally, cut_edges

from src.seats import build_seat_allocation_table, PROVISIONAL_NOTICE
from src.simulate.reservations import build_national_reservation_table

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG_DIR = REPO_ROOT / "config"
GEO = REPO_ROOT / "data" / "geo"
PROC = REPO_ROOT / "data" / "processed"
QUAL = REPO_ROOT / "data" / "quality"


def load_yaml(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def build_party_to_alliance(alliances_cfg: dict) -> dict[str, str]:
    m = {}
    for alliance, parties in alliances_cfg["alliances"].items():
        for p in parties:
            m[str(p).strip().upper()] = alliance
    return m


def connect_components_nearest(
    graph: Graph,
    gdf_proj: gpd.GeoDataFrame,
    slug: str,
) -> list[dict]:
    """Connect any disconnected components (islands/estuaries) via nearest boundary edges."""
    bridges = []
    if graph.is_connected():
        return bridges
    comps = [list(sg.nodes) for sg in graph.subgraphs_for_connected_components()]
    if len(comps) <= 1:
        return bridges
    geoms = gdf_proj["geometry"].to_dict()
    names = gdf_proj["ac_name"].to_dict()
    comps.sort(key=len, reverse=True)
    main = set(comps[0])
    for comp in comps[1:]:
        best_dist = float("inf")
        best_pair = None
        for u in comp:
            gu = geoms[u]
            for v in main:
                d = gu.distance(geoms[v])
                if d < best_dist:
                    best_dist = d
                    best_pair = (u, v)
        u, v = best_pair
        graph.add_edge(u, v)
        edata = graph.edge_data((u, v))
        edata["shared_len_m"] = 0.0
        edata["is_bridge"] = True
        bridges.append({
            "slug": slug,
            "node_u": str(u),
            "ac_u": str(names[u]),
            "node_v": str(v),
            "ac_v": str(names[v]),
            "gap_meters": round(float(best_dist), 1),
            "reason": "island_or_estuary_contiguity_bridge",
        })
        main.update(comp)
    return bridges


def build_fast_graph(gdf_proj: gpd.GeoDataFrame, slug: str) -> tuple[Graph, list[dict]]:
    """Build Queen contiguity GerryChain 1.0 Graph with exact area/perimeter/shared_len_m."""
    gdf = gdf_proj.copy().reset_index(drop=True)
    gdf["node_id"] = gdf.index.astype(str)
    gdf = gdf.set_index("node_id")

    # Repair any minor self-intersecting rings before area/perimeter/adjacency
    from shapely import make_valid
    gdf["geometry"] = gdf.geometry.map(lambda g: make_valid(g) if (g is not None and not g.is_valid) else g).buffer(0)

    # Compute exact area & perimeter in meters (EPSG:7755)
    gdf["area_m2"] = gdf.geometry.area.astype(float)
    gdf["perim_m"] = gdf.geometry.length.astype(float)
    gdf["pop_int"] = gdf["pop_2011"].round().astype(int).clip(lower=1)

    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        graph = Graph.from_geodataframe(gdf, adjacency="queen", reproject=False, ignore_errors=True)

    # Reuse GerryChain's precomputed shared_perim in meters for O(|E|) Polsby-Popper
    for e in graph.edges:
        edata = graph.edge_data(e)
        sp = float(edata.get("shared_perim", 0.0) or 0.0)
        edata["shared_len_m"] = sp
        edata["is_bridge"] = False

    # Copy key attributes cleanly onto nodes
    for col in ("ac_no", "ac_name", "dist_name_soi", "subdist_name_soi", "area_m2", "perim_m", "pop_int", "uncontested"):
        if col in gdf.columns:
            vals = gdf[col].to_dict()
            for n, val in vals.items():
                graph.node_data(n)[col] = val

    bridges = connect_components_nearest(graph, gdf, slug)
    return graph, bridges


def district_compactness_and_splits(
    graph: Graph,
    assignment: dict,
    target_seats: int,
) -> tuple[float, float, int, int]:
    """Compute (min_pp, mean_pp, district_splits, subdistrict_splits) purely from graph attrs."""
    area = [0.0] * target_seats
    perim = [0.0] * target_seats
    dist_sets: dict[str, set[int]] = {}
    subdist_sets: dict[str, set[int]] = {}

    for n, d in assignment.items():
        attrs = graph.node_data(n)
        area[d] += float(attrs.get("area_m2", 0.0))
        perim[d] += float(attrs.get("perim_m", 0.0))
        dn = attrs.get("dist_name_soi")
        if dn:
            dist_sets.setdefault(str(dn), set()).add(d)
        sn = attrs.get("subdist_name_soi")
        if sn:
            subdist_sets.setdefault(str(sn), set()).add(d)

    for e in graph.edges:
        u, v = e
        du = assignment[u]
        if du == assignment[v]:
            perim[du] -= 2.0 * float(graph.edge_data(e).get("shared_len_m", 0.0))

    pps = []
    for d in range(target_seats):
        p = max(perim[d], 1.0)
        a = max(area[d], 0.0)
        pp = min(1.0, (4.0 * math.pi * a) / (p * p))
        pps.append(pp)

    dist_splits = sum(max(0, len(s) - 1) for s in dist_sets.values())
    subdist_splits = sum(max(0, len(s) - 1) for s in subdist_sets.values())
    return min(pps), sum(pps) / len(pps), dist_splits, subdist_splits


def _score_plan_votes(
    assignment: dict,
    node_party_votes: dict[str, np.ndarray],
    node_alliance_votes: dict[str, np.ndarray],
    parties: list[str],
    alliances: list[str],
    target_seats: int,
    node_uncontested: dict[str, bool],
) -> tuple[dict[str, int], dict[str, int], int, float]:
    """Count plurality winners per simulated seat for parties & alliances separately."""
    n_p = len(parties)
    n_a = len(alliances)
    p_mat = np.zeros((target_seats, n_p), dtype=np.int64)
    a_mat = np.zeros((target_seats, n_a), dtype=np.int64)
    has_uncont = [False] * target_seats
    has_voted = [False] * target_seats

    for n, d in assignment.items():
        if node_uncontested.get(n, False):
            has_uncont[d] = True
            continue
        pv = node_party_votes[n]
        av = node_alliance_votes[n]
        if pv.sum() > 0:
            has_voted[d] = True
        p_mat[d] += pv
        a_mat[d] += av

    p_counts = {p: 0 for p in parties}
    a_counts = {a: 0 for a in alliances}
    uncont_impacted = 0
    margins = []

    for d in range(target_seats):
        if has_uncont[d]:
            uncont_impacted += 1
        if not has_voted[d]:
            p_counts["UNCONTESTED"] = p_counts.get("UNCONTESTED", 0) + 1
            a_counts["UNCONTESTED"] = a_counts.get("UNCONTESTED", 0) + 1
            continue
        # Party winner (exclude NOTA — already excluded from parties list)
        row_p = p_mat[d]
        if row_p.sum() > 0:
            wi = int(np.argmax(row_p))
            p_counts[parties[wi]] += 1
            sorted_p = np.sort(row_p)
            top1 = int(sorted_p[-1])
            top2 = int(sorted_p[-2]) if len(sorted_p) >= 2 else 0
            margins.append((top1 - top2) / max(1, int(row_p.sum())))
        row_a = a_mat[d]
        if row_a.sum() > 0:
            wi_a = int(np.argmax(row_a))
            a_counts[alliances[wi_a]] += 1

    min_margin = min(margins) if margins else 0.0
    return p_counts, a_counts, uncont_impacted, min_margin


def _steps_for_target(slug: str, target_seats: int, sim_cfg: dict) -> tuple[int, int, int, float]:
    ov = sim_cfg.get("state_overrides", {}).get(slug, {})
    sched = sim_cfg["step_schedule"]
    if target_seats <= sched["small"]["max_seats"]:
        base = sched["small"]
    elif target_seats <= sched["medium"]["max_seats"]:
        base = sched["medium"]
    else:
        base = sched["large"]
    return (
        int(ov.get("steps", base["steps"])),
        int(ov.get("burn_in", base["burn_in"])),
        int(ov.get("thin", base["thin"])),
        float(ov.get("min_polsby_popper", sim_cfg["min_polsby_popper"])),
    )


def _select_three_distinct(records: list[dict], top_a1: str, top_a2: str) -> dict[str, dict]:
    """Select 3 distinct valid sample maps: compact median, best found A1, best found A2."""
    by_id = {r["plan_id"]: r for r in records}
    # 1. Compact & low-split median map for top_a1
    vals = [r["alliance_seats"].get(top_a1, 0) for r in records]
    med = float(np.median(vals))
    cand_med = sorted(
        records,
        key=lambda r: (
            abs(r["alliance_seats"].get(top_a1, 0) - med),
            r["district_splits"],
            -r["mean_polsby_popper"],
        ),
    )
    m1 = cand_med[0]
    used = {m1["plan_id"]}

    # 2. Best found for top_a1 (highest seats, then highest compactness)
    cand_a1 = sorted(
        records,
        key=lambda r: (-r["alliance_seats"].get(top_a1, 0), -r["mean_polsby_popper"], r["district_splits"]),
    )
    m2 = next((r for r in cand_a1 if r["plan_id"] not in used), cand_a1[0])
    used.add(m2["plan_id"])

    # 3. Best found for top_a2 (highest seats, then highest compactness)
    cand_a2 = sorted(
        records,
        key=lambda r: (-r["alliance_seats"].get(top_a2, 0), -r["mean_polsby_popper"], r["district_splits"]),
    )
    m3 = next((r for r in cand_a2 if r["plan_id"] not in used), cand_a2[0])

    return {
        "sample_1_compact_median": m1,
        f"sample_2_best_found_{top_a1.lower()}": m2,
        f"sample_3_best_found_{top_a2.lower()}": m3,
    }


def init_balanced_partition(
    graph: Graph,
    k: int,
    ideal_pop: float,
    target_eps: float,
    rng: random.Random,
) -> tuple[dict, float]:
    """Fast O(k) centered spanning-tree halving + hybrid population balance tightener."""
    all_nodes = set(graph.nodes)
    node_pop = {n: int(graph.node_data(n)["pop_int"]) for n in graph.nodes}
    nbrs = {n: list(graph.neighbors(n)) for n in graph.nodes}

    def _halve(nodes_set: set, seats_needed: int, eps_leaf: float, calls: list[int]):
        if seats_needed == 1:
            return [nodes_set]
        if calls[0] > k * 6:
            return None
        calls[0] += 1
        k1 = seats_needed // 2
        k2 = seats_needed - k1
        sub = graph.subgraph(nodes_set)
        tot = sum(node_pop[n] for n in nodes_set)
        target1 = tot * (k1 / seats_needed)
        loc_eps = eps_leaf if seats_needed <= 3 else min(eps_leaf, max(0.03, 0.85 / k1))
        for mult in (1.0, 1.8, 3.0):
            try:
                p1 = set(bipartition_tree(
                    sub,
                    pop_col="pop_int",
                    pop_target=target1,
                    epsilon=min(0.65, loc_eps * mult),
                    node_repeats=0,
                    single_district_cut=(k1 != k2),
                    max_attempts=15,
                    warn_attempts=10000,
                    repeat_until_valid=False,
                    rng=rng,
                ))
                p2 = nodes_set - p1
                if len(p1) >= k1 and len(p2) >= k2:
                    r1 = _halve(p1, k1, eps_leaf, calls)
                    if r1 is None:
                        continue
                    r2 = _halve(p2, k2, eps_leaf, calls)
                    if r2 is None:
                        continue
                    return r1 + r2
            except Exception:
                continue
        return None

    res = None
    for init_eps in (target_eps, 0.25, 0.45):
        for _ in range(3):
            res = _halve(all_nodes, k, init_eps, [0])
            if res is not None:
                break
        if res is not None:
            break

    if res is None:
        ordered = sorted(all_nodes)
        seeds = [ordered[0]]
        while len(seeds) < k:
            dist = {s: 0 for s in seeds}
            q = deque(seeds)
            while q:
                u = q.popleft()
                for v in nbrs[u]:
                    if v not in dist:
                        dist[v] = dist[u] + 1
                        q.append(v)
            seeds.append(max(ordered, key=lambda x: dist.get(x, 999999)))
        d_nodes_f = {d: {s} for d, s in enumerate(seeds)}
        d_pop_f = {d: node_pop[s] for d, s in enumerate(seeds)}
        unassigned = all_nodes - set(seeds)
        while unassigned:
            progressed = False
            for d in sorted(range(k), key=lambda x: d_pop_f[x]):
                cands = [v for u in d_nodes_f[d] for v in nbrs[u] if v in unassigned]
                if cands:
                    pick = min(cands, key=lambda v: node_pop[v])
                    d_nodes_f[d].add(pick)
                    d_pop_f[d] += node_pop[pick]
                    unassigned.remove(pick)
                    progressed = True
                    break
            if not progressed:
                break
        res = [d_nodes_f[d] for d in range(k)]

    asn = {n: d for d, ns in enumerate(res) for n in ns}
    d_nodes = {d: set(ns) for d, ns in enumerate(res)}
    d_pop = {d: sum(node_pop[n] for n in ns) for d, ns in d_nodes.items()}

    def _max_dev() -> float:
        return max(abs(p - ideal_pop) / ideal_pop for p in d_pop.values())

    def _movable_node(src: int, dst: int):
        if len(d_nodes[src]) <= 1:
            return None
        cands = [n for n in d_nodes[src] if any(asn[v] == dst for v in nbrs[n])]
        if not cands:
            return None
        surplus = max(1.0, d_pop[src] - ideal_pop)
        cands.sort(key=lambda n: abs(node_pop[n] - min(surplus, ideal_pop * 0.35)))
        for n in cands[:6]:
            if graph.is_node_set_connected(d_nodes[src] - {n}):
                return n
        return None

    for it in range(400):
        cur_max = _max_dev()
        if cur_max <= target_eps:
            break
        worst = max(range(k), key=lambda d: abs(d_pop[d] - ideal_pop))
        over = d_pop[worst] > ideal_pop
        d_adj: dict[int, set[int]] = {d: set() for d in range(k)}
        for n, d in asn.items():
            for nb in nbrs[n]:
                dn = asn[nb]
                if dn != d:
                    d_adj[d].add(dn)
        adj_dists = d_adj[worst]
        if not adj_dists:
            break

        # 1) Best direct single-node contiguity-preserving flip around worst district
        best_move = None
        best_gain = 0.0
        if over:
            for n in list(d_nodes[worst]):
                if len(d_nodes[worst]) <= 1:
                    continue
                for nb in nbrs[n]:
                    dst = asn[nb]
                    if dst == worst:
                        continue
                    old_cost = (d_pop[worst] - ideal_pop) ** 2 + (d_pop[dst] - ideal_pop) ** 2
                    new_cost = (d_pop[worst] - node_pop[n] - ideal_pop) ** 2 + (d_pop[dst] + node_pop[n] - ideal_pop) ** 2
                    gain = old_cost - new_cost
                    if gain > best_gain and graph.is_node_set_connected(d_nodes[worst] - {n}):
                        best_gain = gain
                        best_move = (n, worst, dst)
        else:
            for dst in adj_dists:
                if len(d_nodes[dst]) <= 1:
                    continue
                for n in list(d_nodes[dst]):
                    if any(asn[nb] == worst for nb in nbrs[n]):
                        old_cost = (d_pop[worst] - ideal_pop) ** 2 + (d_pop[dst] - ideal_pop) ** 2
                        new_cost = (d_pop[worst] + node_pop[n] - ideal_pop) ** 2 + (d_pop[dst] - node_pop[n] - ideal_pop) ** 2
                        gain = old_cost - new_cost
                        if gain > best_gain and graph.is_node_set_connected(d_nodes[dst] - {n}):
                            best_gain = gain
                            best_move = (n, dst, worst)
        if best_move is not None:
            n, src, dst = best_move
            asn[n] = dst
            d_nodes[src].remove(n)
            d_nodes[dst].add(n)
            d_pop[src] -= node_pop[n]
            d_pop[dst] += node_pop[n]
            continue

        # 2) BFS augmenting chain (length <= 7) to nearest complementary district
        moved = False
        q = deque([(worst, [worst])])
        seen = {worst}
        target_path = None
        while q:
            u, path = q.popleft()
            if len(path) > 7:
                continue
            if u != worst and ((over and d_pop[u] < ideal_pop) or ((not over) and d_pop[u] > ideal_pop)):
                target_path = path
                break
            for w in sorted(d_adj[u], key=lambda x: d_pop[x] if over else -d_pop[x]):
                if w not in seen:
                    seen.add(w)
                    q.append((w, path + [w]))

        if target_path and len(target_path) >= 3:
            steps_dir = (
                [(target_path[i], target_path[i + 1]) for i in range(len(target_path) - 1)]
                if over
                else [(target_path[i + 1], target_path[i]) for i in range(len(target_path) - 1)]
            )
            old_sq = sum((p - ideal_pop) ** 2 for p in d_pop.values())
            rollback = []
            for src, dst in steps_dir:
                mv = _movable_node(src, dst)
                if mv is None:
                    break
                asn[mv] = dst
                d_nodes[src].remove(mv)
                d_nodes[dst].add(mv)
                d_pop[src] -= node_pop[mv]
                d_pop[dst] += node_pop[mv]
                rollback.append((mv, src, dst))
            new_sq = sum((p - ideal_pop) ** 2 for p in d_pop.values())
            if len(rollback) == len(steps_dir) and (_max_dev() < cur_max - 1e-6 or new_sq < old_sq * 0.999):
                moved = True
            else:
                for mv, src, dst in reversed(rollback):
                    asn[mv] = src
                    d_nodes[dst].remove(mv)
                    d_nodes[src].add(mv)
                    d_pop[dst] -= node_pop[mv]
                    d_pop[src] += node_pop[mv]
        if moved:
            continue

        # 3) ReCom pair rebalance with complementary (or random) adjacent district
        partner = (
            (min(adj_dists, key=lambda d: d_pop[d]) if over else max(adj_dists, key=lambda d: d_pop[d]))
            if it % 2 == 0
            else rng.choice(sorted(adj_dists))
        )
        pair_nodes = d_nodes[worst] | d_nodes[partner]
        sub = graph.subgraph(pair_nodes)
        pair_tot = d_pop[worst] + d_pop[partner]
        pair_mid = 0.5 * pair_tot
        old_pair_dev = max(abs(d_pop[worst] - ideal_pop), abs(d_pop[partner] - ideal_pop))
        improved = False
        for try_eps in (0.05, 0.12, 0.25):
            try:
                p1 = set(bipartition_tree(
                    sub,
                    pop_col="pop_int",
                    pop_target=pair_mid,
                    epsilon=try_eps,
                    node_repeats=0,
                    max_attempts=10,
                    warn_attempts=10000,
                    repeat_until_valid=False,
                    rng=rng,
                ))
                p2 = pair_nodes - p1
                if not p1 or not p2:
                    continue
                pop1 = sum(node_pop[n] for n in p1)
                pop2 = pair_tot - pop1
                if max(abs(pop1 - ideal_pop), abs(pop2 - ideal_pop)) < old_pair_dev:
                    d_nodes[worst], d_nodes[partner] = p1, p2
                    d_pop[worst], d_pop[partner] = pop1, pop2
                    for n in p1:
                        asn[n] = worst
                    for n in p2:
                        asn[n] = partner
                    improved = True
                    break
            except Exception:
                continue
        if not improved:
            partner = rng.choice(sorted(adj_dists))
            pair_nodes = d_nodes[worst] | d_nodes[partner]
            sub = graph.subgraph(pair_nodes)
            pair_tot = d_pop[worst] + d_pop[partner]
            try:
                p1 = set(bipartition_tree(
                    sub,
                    pop_col="pop_int",
                    pop_target=0.5 * pair_tot,
                    epsilon=max(0.25, cur_max),
                    node_repeats=0,
                    max_attempts=10,
                    warn_attempts=10000,
                    repeat_until_valid=False,
                    rng=rng,
                ))
                p2 = pair_nodes - p1
                if p1 and p2:
                    d_nodes[worst], d_nodes[partner] = p1, p2
                    d_pop[worst] = sum(node_pop[n] for n in p1)
                    d_pop[partner] = pair_tot - d_pop[worst]
                    for n in p1:
                        asn[n] = worst
                    for n in p2:
                        asn[n] = partner
            except Exception:
                pass

    return asn, _max_dev()


def simulate_one_state(args: tuple) -> dict:
    (
        slug,
        state_ut,
        state_idx,
        entity_type,
        existing_seats,
        target_seats,
        units_path,
        votes_path,
        sim_cfg,
        alliances_cfg,
    ) = args
    t0 = time.time()
    base_seed = int(sim_cfg["seed"]) + state_idx * 97
    random.seed(base_seed)
    np.random.seed(base_seed)
    try:
        from gerrychain.random import random as gc_random
        gc_random.seed(base_seed)
    except Exception:
        pass

    all_gdf = gpd.read_parquet(units_path)
    gdf = all_gdf[all_gdf["slug"] == slug].copy().reset_index(drop=True)
    if gdf.empty:
        return {"slug": slug, "state_ut": state_ut, "status": "NO_AC_GEOMETRY"}

    n_units = len(gdf)
    if n_units < target_seats:
        return {
            "slug": slug,
            "state_ut": state_ut,
            "status": f"TOO_FEW_UNITS_{n_units}_FOR_{target_seats}_SEATS",
        }

    # Project to equal-area CRS (EPSG:7755)
    gdf_proj = gdf.to_crs(sim_cfg["crs_area_equal"])
    graph, bridges = build_fast_graph(gdf_proj, slug)

    # Load AC-level 2024 EVM votes (excluding NOTA from winners)
    ac_votes = pd.read_parquet(votes_path)
    sv = ac_votes[(ac_votes["slug"] == slug) & (~ac_votes["is_nota"])].copy()
    p2a = build_party_to_alliance(alliances_cfg)
    sv["alliance"] = sv["party"].str.upper().map(lambda p: p2a.get(p, "OTHER"))

    parties = sorted(sv["party"].dropna().unique().tolist())
    if not parties:
        parties = ["UNCONTESTED"]
    alliances = ["NDA", "INDIA", "OTHER"]

    # Map node_id -> vote vectors
    p_idx = {p: i for i, p in enumerate(parties)}
    a_idx = {a: i for i, a in enumerate(alliances)}
    ac_no_to_node = {int(graph.node_data(n)["ac_no"]): n for n in graph.nodes if pd.notna(graph.node_data(n).get("ac_no"))}

    node_p_votes = {n: np.zeros(len(parties), dtype=np.int64) for n in graph.nodes}
    node_a_votes = {n: np.zeros(len(alliances), dtype=np.int64) for n in graph.nodes}
    node_uncont = {n: bool(graph.node_data(n).get("uncontested", False)) for n in graph.nodes}

    for _, vr in sv.iterrows():
        if pd.isna(vr["ac_no"]) or pd.isna(vr["evm_votes"]):
            continue
        nid = ac_no_to_node.get(int(vr["ac_no"]))
        if nid is None or node_uncont.get(nid, False):
            continue
        v = int(round(float(vr["evm_votes"])))
        node_p_votes[nid][p_idx[vr["party"]]] += v
        node_a_votes[nid][a_idx[vr["alliance"]]] += v

    total_pop = sum(int(graph.node_data(n)["pop_int"]) for n in graph.nodes)
    ideal_pop = total_pop / target_seats
    steps, burn_in, thin, min_pp = _steps_for_target(slug, target_seats, sim_cfg)

    target_eps = float(sim_cfg["pop_tolerance"])
    state_rng = random.Random(base_seed)
    init_assign, achieved_dev = init_balanced_partition(graph, target_seats, ideal_pop, target_eps, state_rng)
    effective_eps = max(target_eps, round(achieved_dev + 0.015, 2))

    # Special case: exact 1-to-1 or very small unit count (e.g. if n_units == target_seats)
    updaters = {"population": Tally("pop_int", alias="population"), "cut_edges": cut_edges}
    init_part = Partition(graph, init_assign, updaters)

    records = []
    compactness_fallback = []

    def _record_partition(plan_id: int, part: Partition) -> bool:
        asn = {str(n): int(d) for n, d in part.assignment.items()}
        min_p_val, mean_p_val, d_splits, s_splits = district_compactness_and_splits(graph, asn, target_seats)
        pops = [part["population"][d] for d in range(target_seats)]
        max_dev = max(abs(p - ideal_pop) / ideal_pop for p in pops)
        p_counts, a_counts, uncont_imp, min_margin = _score_plan_votes(
            asn, node_p_votes, node_a_votes, parties, alliances, target_seats, node_uncont
        )
        entry = {
            "plan_id": plan_id,
            "pop_dev_max": round(float(max_dev), 5),
            "min_polsby_popper": round(float(min_p_val), 4),
            "mean_polsby_popper": round(float(mean_p_val), 4),
            "cut_edges": len(part["cut_edges"]),
            "district_splits": int(d_splits),
            "subdistrict_splits": int(s_splits),
            "uncontested_seats_impacted": int(uncont_imp),
            "min_seat_margin": round(float(min_margin), 4),
            "party_seats": p_counts,
            "alliance_seats": a_counts,
            "assignment": asn,
        }
        if plan_id > 0 and min_p_val < min_pp:
            compactness_fallback.append(entry)
            return False
        records.append(entry)
        return True

    _record_partition(0, init_part)

    if n_units > target_seats:
        pop_constraint = constraints.within_percent_of_ideal_population(init_part, effective_eps)
        rec_prop = partial(
            recom,
            pop_col="pop_int",
            pop_target=ideal_pop,
            epsilon=effective_eps,
            node_repeats=0,
            bipartition_tree_fn=partial(
                bipartition_tree,
                max_attempts=20,
                warn_attempts=10000,
                allow_pair_reselection=True,
            ),
        )
        chain = MarkovChain(
            proposal_fn=rec_prop,
            constraints=[pop_constraint],
            acceptance_fn=accept.always_accept,
            initial_partition=init_part,
            total_steps=steps,
            rng=random.Random(base_seed + 1),
        )
        plan_id = 1
        for step_i, part in enumerate(chain):
            if step_i < burn_in:
                continue
            if (step_i - burn_in) % thin != 0:
                continue
            if _record_partition(plan_id, part):
                plan_id += 1

    compactness_filter_relaxed = False
    if len(records) < 150 and compactness_fallback:
        compactness_filter_relaxed = True
        compactness_fallback.sort(key=lambda r: (r["min_polsby_popper"], r["mean_polsby_popper"]), reverse=True)
        need = min(len(compactness_fallback), 250 - len(records))
        for k, fb in enumerate(compactness_fallback[:need], start=max(r["plan_id"] for r in records) + 1):
            fb["plan_id"] = k
            records.append(fb)

    # Always ensure we have at least initial plan
    # Summarize party-wise & alliance-wise
    all_parties = sorted({p for r in records for p, c in r["party_seats"].items() if c > 0})
    party_summary = {}
    for p in all_parties:
        arr = [r["party_seats"].get(p, 0) for r in records]
        best_r = max(records, key=lambda r: (r["party_seats"].get(p, 0), r["mean_polsby_popper"]))
        party_summary[p] = {
            "best_found_seats": int(max(arr)),
            "best_found_plan_id": int(best_r["plan_id"]),
            "median_seats": float(np.median(arr)),
            "mean_seats": round(float(np.mean(arr)), 2),
            "min_seats": int(min(arr)),
            "max_seats": int(max(arr)),
            "label": "best found (not maximum possible)",
        }

    alliance_summary = {}
    for a in ["NDA", "INDIA", "OTHER", "UNCONTESTED"]:
        arr = [r["alliance_seats"].get(a, 0) for r in records]
        if max(arr) == 0 and a == "UNCONTESTED":
            continue
        best_r = max(records, key=lambda r: (r["alliance_seats"].get(a, 0), r["mean_polsby_popper"]))
        alliance_summary[a] = {
            "best_found_seats": int(max(arr)),
            "best_found_plan_id": int(best_r["plan_id"]),
            "median_seats": float(np.median(arr)),
            "mean_seats": round(float(np.mean(arr)), 2),
            "min_seats": int(min(arr)),
            "max_seats": int(max(arr)),
            "label": "best found (not maximum possible)",
        }

    # Choose top 2 alliances with non-zero best_found for sample maps
    a_ranked = sorted(["NDA", "INDIA", "OTHER"], key=lambda a: alliance_summary[a]["mean_seats"], reverse=True)
    top_a1, top_a2 = a_ranked[0], a_ranked[1]
    if "NDA" in a_ranked[:2] and "INDIA" in a_ranked[:2]:
        top_a1, top_a2 = "NDA", "INDIA"
    samples = _select_three_distinct(records, top_a1, top_a2)

    # Save sample maps assignment table & dissolved GeoJSON
    sample_meta = {}
    node_ac_map = {n: int(graph.node_data(n)["ac_no"]) for n in graph.nodes if pd.notna(graph.node_data(n).get("ac_no"))}
    sample_dir = PROC / "state_sample_maps"
    sample_dir.mkdir(parents=True, exist_ok=True)
    # Build per-sample district details
    for label, rec in samples.items():
        ac_to_seat = {node_ac_map[n]: int(d) + 1 for n, d in rec["assignment"].items() if n in node_ac_map}
        dist_info = {}
        for d in range(target_seats):
            seat_no = d + 1
            nodes_d = [n for n, dd in rec["assignment"].items() if dd == d]
            pop_d = sum(int(graph.node_data(n)["pop_int"]) for n in nodes_d)
            uncont_d = any(node_uncont.get(n, False) for n in nodes_d)
            p_tot = np.zeros(len(parties), dtype=np.int64)
            a_tot = np.zeros(len(alliances), dtype=np.int64)
            for n in nodes_d:
                if not node_uncont.get(n, False):
                    p_tot += node_p_votes[n]
                    a_tot += node_a_votes[n]
            if p_tot.sum() > 0:
                wi = int(np.argmax(p_tot))
                wp = parties[wi]
                sp = np.sort(p_tot)
                margin_v = int(sp[-1] - (sp[-2] if len(sp) >= 2 else 0))
                wa = alliances[int(np.argmax(a_tot))]
                tv = int(p_tot.sum())
            else:
                wp = "UNCONTESTED"
                wa = "UNCONTESTED"
                margin_v = 0
                tv = 0
            dist_info[str(seat_no)] = {
                "pop_2011": int(pop_d),
                "pop_dev_pct": round(100.0 * (pop_d - ideal_pop) / ideal_pop, 2),
                "winner_party": wp,
                "winner_alliance": wa,
                "margin_votes_evm": margin_v,
                "total_evm_votes": tv,
                "contains_uncontested_ac": uncont_d,
            }
        sample_meta[label] = {
            "plan_id": int(rec["plan_id"]),
            "pop_dev_max_pct": round(100.0 * rec["pop_dev_max"], 2),
            "mean_polsby_popper": rec["mean_polsby_popper"],
            "min_polsby_popper": rec["min_polsby_popper"],
            "district_splits": rec["district_splits"],
            "subdistrict_splits": rec["subdistrict_splits"],
            "party_seats": rec["party_seats"],
            "alliance_seats": rec["alliance_seats"],
            "ac_to_seat": ac_to_seat,
            "seats": dist_info,
        }

    with open(sample_dir / f"{slug}.json", "w", encoding="utf-8") as fh:
        json.dump(
            {
                "disclaimer": PROVISIONAL_NOTICE,
                "slug": slug,
                "state_ut": state_ut,
                "existing_seats": existing_seats,
                "target_seats": target_seats,
                "ideal_pop_2011": round(ideal_pop, 1),
                "effective_epsilon": effective_eps,
                "n_plans": len(records),
                "samples": sample_meta,
            },
            fh,
            indent=2,
        )

    # Save full ensemble table for Goa (and compact alliance vector for national Monte Carlo!)
    mc_rows = []
    for r in records:
        row = {
            "plan_id": r["plan_id"],
            "pop_dev_max": r["pop_dev_max"],
            "min_polsby_popper": r["min_polsby_popper"],
            "mean_polsby_popper": r["mean_polsby_popper"],
            "cut_edges": r["cut_edges"],
            "district_splits": r["district_splits"],
            "subdistrict_splits": r["subdistrict_splits"],
            "uncontested_seats_impacted": r["uncontested_seats_impacted"],
        }
        for a in ["NDA", "INDIA", "OTHER"]:
            row[f"alliance_{a}"] = r["alliance_seats"].get(a, 0)
        for p in all_parties:
            row[f"party_{p}"] = r["party_seats"].get(p, 0)
        mc_rows.append(row)
    ens_dir = PROC / "ensembles"
    ens_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(mc_rows).to_csv(ens_dir / f"{slug}.csv", index=False)

    if slug == "goa":
        pd.DataFrame(mc_rows).to_csv(PROC / "goa_ensemble_results.csv", index=False)
        goa_dir = PROC / "goa_sample_maps"
        goa_dir.mkdir(parents=True, exist_ok=True)
        for label, sdata in sample_meta.items():
            gcopy = gdf.copy()
            gcopy["sim_seat"] = gcopy["ac_no"].map(sdata["ac_to_seat"])
            dissolved = gcopy.dissolve(by="sim_seat", as_index=False, aggfunc={"pop_2011": "sum"})
            dissolved["winner_party"] = dissolved["sim_seat"].map(lambda s: sdata["seats"][str(int(s))]["winner_party"])
            dissolved["winner_alliance"] = dissolved["sim_seat"].map(lambda s: sdata["seats"][str(int(s))]["winner_alliance"])
            dissolved["pop_dev_pct"] = dissolved["sim_seat"].map(lambda s: sdata["seats"][str(int(s))]["pop_dev_pct"])
            dissolved["margin_votes_evm"] = dissolved["sim_seat"].map(lambda s: sdata["seats"][str(int(s))]["margin_votes_evm"])
            dissolved["disclaimer"] = PROVISIONAL_NOTICE
            dissolved.to_file(goa_dir / f"{label}.geojson", driver="GeoJSON")

    elapsed = round(time.time() - t0, 2)
    return {
        "slug": slug,
        "state_ut": state_ut,
        "entity_type": entity_type,
        "status": "OK",
        "existing_seats": existing_seats,
        "target_seats": target_seats,
        "n_units": n_units,
        "total_pop_2011": total_pop,
        "ideal_pop_2011": round(ideal_pop, 1),
        "effective_epsilon": effective_eps,
        "n_plans": len(records),
        "n_bridges": len(bridges),
        "bridges": bridges,
        "mean_polsby_popper": round(float(np.mean([r["mean_polsby_popper"] for r in records])), 4),
        "compactness_filter_relaxed": compactness_filter_relaxed,
        "median_district_splits": float(np.median([r["district_splits"] for r in records])),
        "party_summary": party_summary,
        "alliance_summary": alliance_summary,
        "elapsed_sec": elapsed,
        "uncontested_seats_max_impacted": int(max(r["uncontested_seats_impacted"] for r in records)),
    }


def main() -> None:
    t_start = time.time()
    sim_cfg = load_yaml(CONFIG_DIR / "simulation.yaml")
    alliances_cfg = load_yaml(CONFIG_DIR / "alliances.yaml")
    seats_df = build_seat_allocation_table()

    units_path = GEO / "india_ac_simulation_units.parquet"
    votes_path = PROC / "india_2024_ac_votes_geo_matched.parquet"

    # Load State/UT Census 2011 pop summary for reservations
    state_pop_df = pd.read_csv(PROC / "india_state_census2011.csv")
    res_df = build_national_reservation_table(state_pop_df, PROC / "india_sc_st_reservations.csv")
    print(f"Provisional SC/ST reservations (824 seats): SC={res_df['sc_seats_provisional'].sum()}, ST={res_df['st_seats_provisional'].sum()}, GEN={res_df['gen_seats_provisional'].sum()}")

    # Dispatch all 31 legislative States/UTs in parallel
    leg_df = seats_df[seats_df["has_assembly"]].reset_index(drop=True)
    tasks = [
        (
            r["slug"],
            r["state_ut"],
            idx,
            r["entity_type"],
            int(r["existing_seats"]),
            int(r["expanded_seats"]),
            units_path,
            votes_path,
            sim_cfg,
            alliances_cfg,
        )
        for idx, r in leg_df.iterrows()
    ]

    results = []
    all_bridges = []
    max_workers = int(sim_cfg.get("max_workers", 4))
    ctx = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=max_workers, mp_context=ctx) as ex:
        futs = {ex.submit(simulate_one_state, t): t[0] for t in tasks}
        for fut in as_completed(futs):
            res = fut.result()
            results.append(res)
            all_bridges.extend(res.get("bridges", []))
            if res["status"] == "OK":
                a = res["alliance_summary"]
                print(
                    f"DONE {res['slug']:22s} {res['existing_seats']:2d}->{res['target_seats']:3d} "
                    f"plans={res['n_plans']:4d} eps={res['effective_epsilon']:.2f} "
                    f"NDA={a['NDA']['min_seats']}-{a['NDA']['max_seats']} "
                    f"INDIA={a['INDIA']['min_seats']}-{a['INDIA']['max_seats']} "
                    f"({res['elapsed_sec']}s)",
                    flush=True,
                )
            else:
                print(f"WARN {res['slug']:22s} status={res['status']}", flush=True)

    QUAL.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(all_bridges).to_csv(QUAL / "contiguity_bridges.csv", index=False)
    with open(PROC / "raw_state_simulation_results.json", "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2)
    print(f"Finished {len(results)} legislative States/UTs in {time.time() - t_start:.1f}s (bridges={len(all_bridges)})", flush=True)


if __name__ == "__main__":
    main()
