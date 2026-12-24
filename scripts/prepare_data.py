#!/usr/bin/env python3
"""
Pre-processes grand_casablanca_master_data_v1.zip (or data_raw/) into
lightweight, validated static web assets under site/data/ for GitHub Pages.

Honest cartography guarantees:
- Missing / NaN numeric values are serialized as JSON null (never 0).
- Zero-branch communes are explicitly flagged (is_unbanked = True) so
  businesses_per_bank_branch = null is distinguished from missing data.
- 63/69 GeoJSON polygon coverage is preserved cleanly alongside a full
  69-commune table so the 6 non-polygon communes remain visible & searchable.
- Grid column n_osm_shops_500m (constant 0 across all 12,080 rows) is excluded.
"""

from __future__ import annotations

import json
import math
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
ZIP_PATH = ROOT / "grand_casablanca_master_data_v1.zip"
RAW_DIR = ROOT / "data_raw"
OUT_DIR = ROOT / "site" / "data"


def ensure_raw_data() -> Path:
    required = [
        "01_branches_grand_casa.csv",
        "02_communes_rgph2024_grand_casa.csv",
        "03_communes_grand_casa.geojson",
        "04_transit_and_economic_poles_grand_casa.csv",
        "05_realestate_res_comm_grand_casa_2026.csv",
        "06_grid_250m_grand_casa.csv",
    ]
    if all((RAW_DIR / f).is_file() for f in required):
        return RAW_DIR
    if not ZIP_PATH.is_file():
        raise FileNotFoundError(f"Missing both {RAW_DIR} and {ZIP_PATH}")
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        zf.extractall(RAW_DIR)
    return RAW_DIR


def clean_num(val: Any, ndigits: int | None = None) -> int | float | None:
    if val is None or pd.isna(val):
        return None
    f = float(val)
    if math.isnan(f) or math.isinf(f):
        return None
    if ndigits is None:
        return int(round(f))
    return round(f, ndigits)


def clean_str(val: Any) -> str | None:
    if val is None or pd.isna(val):
        return None
    s = str(val).strip()
    return s if s else None


def round_coords(obj: Any, ndigits: int = 5) -> Any:
    if isinstance(obj, list):
        if len(obj) == 2 and isinstance(obj[0], (int, float)) and isinstance(obj[1], (int, float)):
            return [round(float(obj[0]), ndigits), round(float(obj[1]), ndigits)]
        return [round_coords(x, ndigits) for x in obj]
    return obj


def write_json(path: Path, data: Any) -> int:
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    path.write_text(text, encoding="utf-8")
    return len(text.encode("utf-8"))


def main() -> None:
    raw = ensure_raw_data()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Load source tables
    branches_df = pd.read_csv(raw / "01_branches_grand_casa.csv")
    communes_df = pd.read_csv(raw / "02_communes_rgph2024_grand_casa.csv")
    with (raw / "03_communes_grand_casa.geojson").open("r", encoding="utf-8") as f:
        communes_gj = json.load(f)
    overlays_df = pd.read_csv(raw / "04_transit_and_economic_poles_grand_casa.csv")
    re_df = pd.read_csv(raw / "05_realestate_res_comm_grand_casa_2026.csv")
    grid_df = pd.read_csv(raw / "06_grid_250m_grand_casa.csv")

    # 2. Build communes lookup & GeoJSON (63 matched polygons + 69 full table)
    geom_names = {ft["properties"]["commune_hcp"] for ft in communes_gj["features"]}
    commune_records: dict[str, dict[str, Any]] = {}
    communes_all: list[dict[str, Any]] = []

    for _, row in communes_df.iterrows():
        key = clean_str(row["commune_short"])
        assert key is not None
        total_branches = int(row["total_bank_branches"])
        awb_branches = int(row["awb_branches"])
        pop24 = int(row["pop_rgph2024"])
        biz24 = int(row["hcp_businesses_2024"])

        rec = {
            "id": key,
            "name": clean_str(row["commune_name_hcp"]),
            "province": clean_str(row["province_hcp"]),
            "type": clean_str(row["commune_type"]),
            "has_geom": key in geom_names,
            "pop24": pop24,
            "pop14": clean_num(row["pop_rgph2014_est"]),
            "hh24": int(row["households_2024"]),
            "hh_size": clean_num(row["avg_household_size"], 2),
            "cagr": clean_num(row["pop_cagr_2014_2024_pct"], 2),
            "work_age": clean_num(row["pct_working_age_15_59"], 1),
            "hi_edu": clean_num(row["pct_higher_education"], 1),
            "illit": clean_num(row["pct_illiteracy_10plus"], 1),
            "act_rate": clean_num(row["activity_rate_pct"], 1),
            "unemp": clean_num(row["unemployment_rate_pct"], 1),
            "homeown": clean_num(row["pct_homeowners"], 1),
            "apts": clean_num(row["pct_apartments"], 1),
            "villas": clean_num(row["pct_villas"], 1),
            "poverty": clean_num(row["poverty_rate_2024_pct"], 1),
            "vuln": clean_num(row["vulnerability_rate_2024_pct"], 1),
            "biz24": biz24,
            "biz_per_1k": round(biz24 / pop24 * 1000, 1) if pop24 > 0 else None,
            "biz_comm": clean_num(row["pct_biz_commerce"], 1),
            "biz_serv": clean_num(row["pct_biz_services"], 1),
            "biz_ind": clean_num(row["pct_biz_industry"], 1),
            "biz_const": clean_num(row["pct_biz_construction"], 1),
            "biz_pme": clean_num(row["pct_biz_pme_10plus"], 1),
            "branches": total_branches,
            "awb": awb_branches,
            "rivals": total_branches - awb_branches,
            "awb_share": clean_num(row["awb_branch_share_pct"], 1) if total_branches > 0 else None,
            "br_per_100k": clean_num(row["branches_per_100k_pop"], 2),
            "biz_per_br": clean_num(row["businesses_per_bank_branch"], 1),
            "unbanked": total_branches == 0,
        }
        commune_records[key] = rec
        communes_all.append(rec)

    joined_features = []
    for idx, ft in enumerate(communes_gj["features"]):
        props = ft["properties"]
        key = props["commune_hcp"]
        if key not in commune_records:
            raise ValueError(f"Unmatched GeoJSON commune: {key}")
        rec = dict(commune_records[key])
        rec["name_ar"] = clean_str(props.get("name_ar"))
        rec["clat"] = clean_num(props.get("centroid_lat"), 5)
        rec["clon"] = clean_num(props.get("centroid_lon"), 5)
        joined_features.append(
            {
                "type": "Feature",
                "id": idx + 1,
                "properties": rec,
                "geometry": {
                    "type": ft["geometry"]["type"],
                    "coordinates": round_coords(ft["geometry"]["coordinates"], 5),
                },
            }
        )

    communes_out = {"type": "FeatureCollection", "features": joined_features}
    sz_comm_gj = write_json(OUT_DIR / "communes.geojson", communes_out)
    sz_comm_all = write_json(OUT_DIR / "communes_all.json", communes_all)

    # 3. Build branches GeoJSON (1,356 features)
    branch_features = []
    for idx, row in branches_df.iterrows():
        brand = clean_str(row["brand"]) or "Unknown"
        props = {
            "id": idx + 1,
            "name": clean_str(row["branch_name"]),
            "brand": brand,
            "awb": brand == "Attijariwafa bank",
            "peer": clean_str(row["peer_group"]),
            "fmt": clean_str(row["branch_format"]),
            "addr": clean_str(row["street_address_bam"]),
            "comm": clean_str(row["commune_hcp"]),
            "prov": clean_str(row["province"]),
            "ring": clean_str(row["urban_ring"]),
            "gps_t": int(row["gps_precision_tier"]),
            "pop500": clean_num(row["pop_500m_wp24"]),
            "pop1k": clean_num(row["pop_1000m_wp24"]),
            "bld500": clean_num(row["n_osm_buildings_500m"]),
            "d_same": clean_num(row["d_nearest_same_brand_m"]),
            "d_awb": clean_num(row["d_nearest_awb_m"]),
            "d_riv": clean_num(row["d_nearest_rival_m"]),
            "n_riv500": clean_num(row["n_rivals_500m"]),
            "n_riv1k": clean_num(row["n_rivals_1000m"]),
            "n_gab500": clean_num(row["n_gab_500m"]),
            "n_wafa500": clean_num(row["n_wafacash_500m"]),
            "d_wafa": clean_num(row["d_nearest_wafacash_m"]),
            "d_tr": clean_num(row["d_nearest_rapid_transit_m"]),
            "tr_name": clean_str(row["nearest_transit_name"]),
            "tr_mode": clean_str(row["nearest_transit_mode"]),
            "d_pole": clean_num(row["d_nearest_economic_pole_m"]),
            "n_poles1k": clean_num(row["n_economic_poles_1km"]),
            "re_nb": clean_str(row["re_neighborhood_match"]),
            "price_m2": clean_num(row["est_price_m2_mad"]),
            "rent_m2": clean_num(row["est_rent_m2_month_mad"], 1),
            "crent_m2": clean_num(row["est_comm_rent_m2_month_mad"], 1),
            "wealth": clean_str(row["wealth_tier"]),
            "foot_m": clean_num(row["osrm_foot_dist_m"]),
            "foot_min": clean_num(row["osrm_foot_time_min"], 1),
            "car_m": clean_num(row["osrm_car_dist_m"]),
            "car_min": clean_num(row["osrm_car_time_min"], 1),
        }
        branch_features.append(
            {
                "type": "Feature",
                "id": idx + 1,
                "properties": props,
                "geometry": {
                    "type": "Point",
                    "coordinates": [round(float(row["lon"]), 5), round(float(row["lat"]), 5)],
                },
            }
        )
    sz_branches = write_json(
        OUT_DIR / "branches.geojson", {"type": "FeatureCollection", "features": branch_features}
    )

    # 4. Build compact columnar 250m grid JSON (12,080 cells)
    ring_map = {"0_Core_Casablanca": 0, "1_Inner_Suburbs": 1, "2_Outer_Commuting_Belt": 2}
    comm_list = sorted(grid_df["commune_hcp"].dropna().unique().tolist())
    comm_idx = {c: i for i, c in enumerate(comm_list)}

    grid_payload = {
        "dlat": 0.0025,
        "dlon": 0.0025,
        "communes": comm_list,
        "rings": ["0_Core_Casablanca", "1_Inner_Suburbs", "2_Outer_Commuting_Belt"],
        "n": len(grid_df),
        "lat": [round(float(x), 5) for x in grid_df["lat"]],
        "lon": [round(float(x), 5) for x in grid_df["lon"]],
        "pop": [round(float(x), 1) for x in grid_df["pop_cell_rgph24_recal"]],
        "bld": [int(x) for x in grid_df["n_osm_buildings_250m"]],
        "dbank": [int(x) for x in grid_df["d_nearest_any_bank_m"]],
        "dawb": [int(x) for x in grid_df["d_nearest_awb_m"]],
        "nbank": [int(x) for x in grid_df["n_banks_500m"]],
        "nawb": [int(x) for x in grid_df["n_awb_500m"]],
        "dtr": [int(x) for x in grid_df["d_nearest_rapid_transit_m"]],
        "ring": [ring_map[r] for r in grid_df["urban_ring"]],
        "comm": [comm_idx[c] for c in grid_df["commune_hcp"]],
    }
    sz_grid = write_json(OUT_DIR / "grid_250m.json", grid_payload)

    # 5. Build overlays GeoJSON (922 features)
    overlay_features = []
    for idx, row in overlays_df.iterrows():
        overlay_features.append(
            {
                "type": "Feature",
                "id": idx + 1,
                "properties": {
                    "layer": clean_str(row["layer"]),
                    "cat": clean_str(row["category"]),
                    "name": clean_str(row["name"]),
                },
                "geometry": {
                    "type": "Point",
                    "coordinates": [round(float(row["lon"]), 5), round(float(row["lat"]), 5)],
                },
            }
        )
    sz_overlays = write_json(
        OUT_DIR / "overlays.geojson", {"type": "FeatureCollection", "features": overlay_features}
    )

    # 6. Build 2026 Real Estate benchmarks JSON (39 rows)
    re_rows = []
    for _, row in re_df.iterrows():
        re_rows.append(
            {
                "city": clean_str(row["city"]),
                "neighborhood": clean_str(row["neighborhood"]),
                "price_min": clean_num(row["price_m2_min_mad"]),
                "price_mid": clean_num(row["price_m2_mid_mad"]),
                "price_max": clean_num(row["price_m2_max_mad"]),
                "rent_min": clean_num(row["rent_m2_min_mad"], 1),
                "rent_mid": clean_num(row["rent_m2_mid_mad"], 1),
                "rent_max": clean_num(row["rent_m2_max_mad"], 1),
                "comm_rent_mid": clean_num(row["comm_rent_m2_mid_mad"], 1),
                "source": clean_str(row["source"]),
            }
        )
    re_payload = {
        "medians": {
            "price_mid": clean_num(re_df["price_m2_mid_mad"].median()),
            "rent_mid": clean_num(re_df["rent_m2_mid_mad"].median(), 1),
            "comm_rent_mid": clean_num(re_df["comm_rent_m2_mid_mad"].median(), 1),
        },
        "neighborhoods": re_rows,
    }
    sz_re = write_json(OUT_DIR / "realestate_2026.json", re_payload)

    # 7. Build meta.json
    brand_counts = branches_df["brand"].value_counts().to_dict()
    ring_counts = branches_df["urban_ring"].value_counts().to_dict()
    fmt_counts = branches_df["branch_format"].value_counts().to_dict()
    missing_geom = [r["id"] for r in communes_all if not r["has_geom"]]

    ring_summary = {}
    for ring_key in ["0_Core_Casablanca", "1_Inner_Suburbs", "2_Outer_Commuting_Belt"]:
        sub_b = branches_df[branches_df["urban_ring"] == ring_key]
        tot_b = int(len(sub_b))
        awb_b = int((sub_b["brand"] == "Attijariwafa bank").sum())
        ring_summary[ring_key] = {
            "branches": tot_b,
            "awb": awb_b,
            "awb_share": round(awb_b / tot_b * 100, 1) if tot_b else 0.0,
        }

    meta = {
        "dataset_version": "v1.0",
        "totals": {
            "branches": int(len(branches_df)),
            "awb_branches": int((branches_df["brand"] == "Attijariwafa bank").sum()),
            "rival_branches": int((branches_df["brand"] != "Attijariwafa bank").sum()),
            "communes_total": int(len(communes_all)),
            "communes_with_geom": int(len(joined_features)),
            "communes_missing_geom": missing_geom,
            "communes_unbanked": int(sum(1 for r in communes_all if r["unbanked"])),
            "communes_missing_cagr": int(sum(1 for r in communes_all if r["cagr"] is None)),
            "pop_rgph2024": int(communes_df["pop_rgph2024"].sum()),
            "businesses_2024": int(communes_df["hcp_businesses_2024"].sum()),
            "grid_cells": int(len(grid_df)),
            "transit_nodes": int((overlays_df["layer"] == "rapid_transit").sum()),
            "economic_poles": int((overlays_df["layer"] == "economic_pole").sum()),
        },
        "brands": [{"name": k, "count": int(v)} for k, v in brand_counts.items()],
        "rings": ring_counts,
        "ring_summary": ring_summary,
        "formats": fmt_counts,
    }
    sz_meta = write_json(OUT_DIR / "meta.json", meta)

    total_kb = (sz_comm_gj + sz_comm_all + sz_branches + sz_grid + sz_overlays + sz_re + sz_meta) / 1024
    print("Generated static data assets in site/data/:")
    for name, sz in [
        ("communes.geojson", sz_comm_gj),
        ("communes_all.json", sz_comm_all),
        ("branches.geojson", sz_branches),
        ("grid_250m.json", sz_grid),
        ("overlays.geojson", sz_overlays),
        ("realestate_2026.json", sz_re),
        ("meta.json", sz_meta),
    ]:
        print(f"  - {name:22s}: {sz/1024:7.1f} KB")
    print(f"  TOTAL uncompressed    : {total_kb:7.1f} KB")


if __name__ == "__main__":
    main()
