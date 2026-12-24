#!/usr/bin/env python3
"""
Deterministic Data Quality & Completeness Auditor for Grand Casablanca Banking Map.
Reads immutable data_raw/ + versioned data_enrichment/ + generated site/data/,
validates provenance on all enrichment patches, computes completeness scorecards,
enforces ratchet thresholds (dq/thresholds.json), and writes:
  - site/data/dq_report.json (consumed by the live UI Scorecard)
  - dq/anomalies_queue.json (open backlog for future AI-augmented hunting cycles)
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data_raw"
ENRICH_DIR = ROOT / "data_enrichment"
SITE_DATA = ROOT / "site" / "data"
DQ_DIR = ROOT / "dq"
THRESHOLDS_PATH = DQ_DIR / "thresholds.json"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def validate_enrichment_provenance() -> dict:
    summary = {
        "osm_polygons_patched": 0,
        "rgph2014_patched": 0,
        "branch_gps_patched": 0,
        "branches_added_post_bam": 0,
    }

    osm_patch = ENRICH_DIR / "communes_osm_patch.geojson"
    if osm_patch.is_file():
        gj = json.loads(osm_patch.read_text(encoding="utf-8"))
        for ft in gj.get("features", []):
            pr = ft.get("properties", {})
            for req in ("commune_hcp", "osm_id", "source_url", "retrieved_at", "confidence_tier"):
                assert pr.get(req), f"Missing provenance '{req}' in communes_osm_patch.geojson"
            summary["osm_polygons_patched"] += 1

    rgph_patch = ENRICH_DIR / "rgph2014_hcp_patch.csv"
    if rgph_patch.is_file():
        df = pd.read_csv(rgph_patch)
        for req in ("commune_short", "pop_rgph2014_verified", "confidence_tier", "source_url", "retrieved_at"):
            assert req in df.columns and df[req].notna().all(), f"Missing provenance '{req}' in rgph2014_hcp_patch.csv"
        summary["rgph2014_patched"] = int(len(df))

    br_patch = ENRICH_DIR / "branch_fixes.csv"
    if br_patch.is_file():
        df = pd.read_csv(br_patch)
        for req in ("branch_name", "brand", "new_lat", "new_lon", "confidence_tier", "source_url", "retrieved_at", "reason"):
            assert req in df.columns and df[req].notna().all(), f"Missing provenance '{req}' in branch_fixes.csv"
        summary["branch_gps_patched"] = int(len(df))

    br_new = ENRICH_DIR / "branches_new.csv"
    if br_new.is_file():
        df = pd.read_csv(br_new)
        for req in ("branch_name", "brand", "branch_format", "commune_hcp", "lat", "lon", "confidence_tier", "source_name", "source_url", "retrieved_at"):
            assert req in df.columns and df[req].notna().all(), f"Missing provenance '{req}' in branches_new.csv"
        summary["branches_added_post_bam"] = int(len(df))

    ov_clean = ENRICH_DIR / "overlays_clean.csv"
    if ov_clean.is_file():
        df = pd.read_csv(ov_clean)
        for req in ("layer", "category", "name", "lat", "lon", "source_name", "confidence_tier", "retrieved_at"):
            assert req in df.columns and df[req].notna().all(), f"Missing provenance '{req}' in overlays_clean.csv"
        summary["overlays_cleaned"] = int(len(df))

    grid_patch = ENRICH_DIR / "grid_missing_communes_250m.csv"
    if grid_patch.is_file():
        df = pd.read_csv(grid_patch)
        for req in ("commune_hcp", "province", "urban_ring", "lat", "lon", "pop_cell_rgph24_recal", "n_osm_buildings_250m", "source_name", "retrieved_at"):
            assert req in df.columns and df[req].notna().all(), f"Missing provenance '{req}' in grid_missing_communes_250m.csv"
        summary["grid_cells_added"] = int(len(df))

    gw = ENRICH_DIR / "osm_gab_wafacash.csv"
    if gw.is_file():
        df = pd.read_csv(gw)
        for req in ("poi_type", "lat", "lon", "osm_id", "retrieved_at"):
            assert req in df.columns and df[req].notna().all(), f"Missing provenance '{req}' in osm_gab_wafacash.csv"
        summary["osm_gab_wafacash_pois"] = int(len(df))

    osrm = ENRICH_DIR / "osrm_awb_pairs.csv"
    if osrm.is_file():
        df = pd.read_csv(osrm)
        for req in ("branch_name", "nearest_awb_name", "source_url", "retrieved_at"):
            assert req in df.columns and df[req].notna().all(), f"Missing provenance '{req}' in osrm_awb_pairs.csv"
        summary["osrm_awb_pairs_computed"] = int(len(df))

    return summary


def main() -> None:
    DQ_DIR.mkdir(parents=True, exist_ok=True)
    thresholds = json.loads(THRESHOLDS_PATH.read_text(encoding="utf-8"))
    provenance = validate_enrichment_provenance()

    communes_gj = json.loads((SITE_DATA / "communes.geojson").read_text(encoding="utf-8"))
    communes_all = json.loads((SITE_DATA / "communes_all.json").read_text(encoding="utf-8"))
    branches_gj = json.loads((SITE_DATA / "branches.geojson").read_text(encoding="utf-8"))
    grid = json.loads((SITE_DATA / "grid_250m.json").read_text(encoding="utf-8"))
    overlays_gj = json.loads((SITE_DATA / "overlays.geojson").read_text(encoding="utf-8"))

    # Commune centroid lookup for GPS outlier detection (> 22 km from declared commune centroid)
    centroids = {
        ft["properties"]["id"]: (ft["properties"]["clat"], ft["properties"]["clon"])
        for ft in communes_gj["features"]
        if ft["properties"].get("clat") is not None
    }

    anomalies: list[dict] = []

    # 1. Commune completeness
    n_comm = len(communes_all)
    n_geom = len(communes_gj["features"])
    n_cagr = sum(1 for c in communes_all if c["cagr"] is not None)
    n_unbanked = sum(1 for c in communes_all if c["unbanked"])

    # 2. Branch quality & spatial outlier check
    n_branches = len(branches_gj["features"])
    n_awb = sum(1 for f in branches_gj["features"] if f["properties"]["awb"])
    n_gps01 = sum(1 for f in branches_gj["features"] if f["properties"]["gps_t"] in (0, 1))
    n_gps2 = n_branches - n_gps01
    n_re_ok = sum(1 for f in branches_gj["features"] if f["properties"]["price_m2"] is not None)
    n_re_missing = n_branches - n_re_ok

    gps_outliers = []
    for f in branches_gj["features"]:
        p = f["properties"]
        lon, lat = f["geometry"]["coordinates"]
        if p["comm"] in centroids:
            clat, clon = centroids[p["comm"]]
            dist_km = haversine_km(lat, lon, clat, clon)
            if dist_km > 22.0:
                gps_outliers.append(
                    {"branch": p["name"], "brand": p["brand"], "commune": p["comm"], "dist_km": round(dist_km, 1)}
                )

    for o in gps_outliers:
        anomalies.append({"severity": "P0", "type": "GPS_OUTLIER", **o})
    if n_gps2 > 0:
        anomalies.append({"severity": "P2", "type": "GPS_TIER_2_COARSE", "count": n_gps2})
    if n_re_missing > 0:
        anomalies.append({"severity": "P2", "type": "UNMAPPED_REAL_ESTATE", "count": n_re_missing})

    # 3. Reconciliation: branches in 01 vs 02
    actual_counts: dict[str, int] = {}
    for f in branches_gj["features"]:
        cm = f["properties"]["comm"]
        actual_counts[cm] = actual_counts.get(cm, 0) + 1
    mismatches = sum(1 for c in communes_all if c["branches"] != actual_counts.get(c["id"], 0))

    # 4. Duplicate guard for ENRICHED branches (0 exact name+commune dups, 0 <40m same-brand collisions)
    import re
    import unicodedata

    def norm_dup(s: str) -> str:
        t = unicodedata.normalize("NFKD", str(s or ""))
        t = "".join(ch for ch in t if not unicodedata.combining(ch))
        t = re.sub(r"\[[^\]]*\]|\([^)]*\)", " ", t.lower())
        return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", t)).strip()

    enriched_dups = []
    feats = branches_gj["features"]
    for i, f1 in enumerate(feats):
        p1 = f1["properties"]
        if p1.get("src_origin") != "ENRICHED":
            continue
        k1 = (p1["brand"], p1["comm"], norm_dup(p1["name"]))
        for j, f2 in enumerate(feats):
            if i == j:
                continue
            p2 = f2["properties"]
            if p2["brand"] != p1["brand"]:
                continue
            if (p2["brand"], p2["comm"], norm_dup(p2["name"])) == k1:
                enriched_dups.append((p1["brand"], p1["name"], p2["name"], "exact_name_comm"))
                break
            d_m = haversine_km(p1["lat"], p1["lon"], p2["lat"], p2["lon"]) * 1000.0
            # Format-aware: allow distinct formats (e.g. Retail + Centre d'Affaires PME) in same building
            if d_m < 40.0 and p2.get("fmt") == p1.get("fmt"):
                enriched_dups.append((p1["brand"], p1["name"], p2["name"], f"same_fmt_dist_{d_m:.0f}m"))
                break

    # 5. Grid, Overlay & OSRM completeness reconciliation
    grid_pop_sum = round(sum(grid["pop"]))
    rgph_pop_sum = sum(c["pop24"] for c in communes_all)
    grid_coverage_pct = round(grid_pop_sum / rgph_pop_sum * 100, 2)
    grid_comm_count = len(grid["communes"])

    overlays_total = len(overlays_gj["features"])
    overlays_unnamed = sum(1 for ft in overlays_gj["features"] if not ft["properties"].get("name"))

    osrm_awb_foot = sum(1 for f in feats if f["properties"]["awb"] and f["properties"].get("foot_min") is not None)
    osrm_awb_car = sum(1 for f in feats if f["properties"]["awb"] and f["properties"].get("car_min") is not None)
    osrm_foot_pct = round(osrm_awb_foot / n_awb * 100, 1)
    osrm_car_pct = round(osrm_awb_car / n_awb * 100, 1)

    gps01_pct = round(n_gps01 / n_branches * 100, 2)
    re_pct = round(n_re_ok / n_branches * 100, 2)
    geom_pct = round(n_geom / n_comm * 100, 1)
    cagr_pct = round(n_cagr / n_comm * 100, 1)

    report = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scorecard": {
            "communes_polygons": {"covered": n_geom, "total": n_comm, "pct": geom_pct},
            "communes_cagr_2014_2024": {"covered": n_cagr, "total": n_comm, "pct": cagr_pct},
            "branches_gps_precision_t01": {"covered": n_gps01, "total": n_branches, "pct": gps01_pct},
            "branches_realestate_2026": {"covered": n_re_ok, "total": n_branches, "pct": re_pct},
            "grid_250m_pop_coverage": {"covered": grid_pop_sum, "total": rgph_pop_sum, "pct": grid_coverage_pct},
            "grid_communes_covered": {"covered": grid_comm_count, "total": n_comm, "pct": round(grid_comm_count / n_comm * 100, 1)},
            "osrm_awb_foot_coverage": {"covered": osrm_awb_foot, "total": n_awb, "pct": osrm_foot_pct},
            "osrm_awb_car_coverage": {"covered": osrm_awb_car, "total": n_awb, "pct": osrm_car_pct},
            "branch_commune_reconciliation_mismatches": mismatches,
            "gps_spatial_outliers": len(gps_outliers),
            "enriched_duplicates": len(enriched_dups),
            "communes_unbanked": n_unbanked,
            "overlays_total": overlays_total,
            "overlays_unnamed": overlays_unnamed,
        },
        "enrichments_applied": provenance,
        "open_anomalies_count": len(anomalies),
    }

    (SITE_DATA / "dq_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (DQ_DIR / "anomalies_queue.json").write_text(json.dumps(anomalies, ensure_ascii=False, indent=2), encoding="utf-8")

    # Enforce ratchet thresholds
    assert n_geom >= thresholds["min_communes_with_geom"], f"Polygons {n_geom} < {thresholds['min_communes_with_geom']}"
    assert n_cagr >= thresholds["min_communes_with_cagr"], f"CAGR {n_cagr} < {thresholds['min_communes_with_cagr']}"
    assert n_branches >= thresholds["min_branches_total"], f"Branches {n_branches} < {thresholds['min_branches_total']}"
    assert n_awb >= thresholds["min_awb_branches"], f"AWB {n_awb} < {thresholds['min_awb_branches']}"
    assert len(enriched_dups) <= thresholds["max_same_brand_exact_duplicates"], f"Enriched dups: {enriched_dups}"
    assert len(gps_outliers) <= thresholds["max_gps_outliers"], f"GPS outliers: {gps_outliers}"
    assert mismatches <= thresholds["max_branch_commune_mismatches"], f"Mismatches: {mismatches}"
    assert gps01_pct >= thresholds["min_gps_tier01_pct"], f"GPS T0+T1 {gps01_pct}% < threshold"
    assert re_pct >= thresholds["min_re_coverage_pct"], f"RE coverage {re_pct}% < threshold"
    if "min_grid_communes" in thresholds:
        assert grid_comm_count >= thresholds["min_grid_communes"], f"Grid communes {grid_comm_count} < {thresholds['min_grid_communes']}"
    if "min_grid_pop_coverage_pct" in thresholds:
        assert grid_coverage_pct >= thresholds["min_grid_pop_coverage_pct"], f"Grid pop coverage {grid_coverage_pct}% < threshold"
    if "max_unnamed_overlays" in thresholds:
        assert overlays_unnamed <= thresholds["max_unnamed_overlays"], f"Unnamed overlays {overlays_unnamed} > {thresholds['max_unnamed_overlays']}"
    if "min_osrm_awb_foot_pct" in thresholds:
        assert osrm_foot_pct >= thresholds["min_osrm_awb_foot_pct"], f"OSRM foot {osrm_foot_pct}% < threshold"
    if "min_osrm_awb_car_pct" in thresholds:
        assert osrm_car_pct >= thresholds["min_osrm_awb_car_pct"], f"OSRM car {osrm_car_pct}% < threshold"

    print(
        f"[DQ PASS] Branches: {n_branches} (AWB {n_awb}, +{provenance['branches_added_post_bam']}) | "
        f"Grid: {grid_comm_count}/{n_comm} ({grid_coverage_pct}% pop) | Overlays: {overlays_total} ({overlays_unnamed} unnamed) | "
        f"OSRM AWB: foot {osrm_foot_pct}% / car {osrm_car_pct}% | GPS T0+1: {gps01_pct}% | RE: {re_pct}% | "
        f"Outliers: {len(gps_outliers)} | Dups: {len(enriched_dups)} | Mismatches: {mismatches}"
    )


if __name__ == "__main__":
    main()
