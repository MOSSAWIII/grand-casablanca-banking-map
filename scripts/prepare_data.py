#!/usr/bin/env python3
"""
Pre-processes immutable source files in data_raw/
combined with versioned, provenance-tracked patches in data_enrichment/ into
lightweight, validated static web assets under site/data/ for GitHub Pages.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data_raw"
ENRICH_DIR = ROOT / "data_enrichment"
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
    missing = [f for f in required if not (RAW_DIR / f).is_file()]
    if missing:
        raise FileNotFoundError(f"Missing raw files in {RAW_DIR}: {missing}")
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


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def write_json(path: Path, data: Any) -> int:
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    path.write_text(text, encoding="utf-8")
    return len(text.encode("utf-8"))


def main() -> None:
    raw = ensure_raw_data()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Load immutable raw tables
    branches_df = pd.read_csv(raw / "01_branches_grand_casa.csv")
    communes_df = pd.read_csv(raw / "02_communes_rgph2024_grand_casa.csv")
    with (raw / "03_communes_grand_casa.geojson").open("r", encoding="utf-8") as f:
        communes_gj = json.load(f)
    overlays_df = pd.read_csv(raw / "04_transit_and_economic_poles_grand_casa.csv")
    re_df = pd.read_csv(raw / "05_realestate_res_comm_grand_casa_2026.csv")
    grid_df = pd.read_csv(raw / "06_grid_250m_grand_casa.csv")

    # 1b. Load versioned enrichment patches (raw stays untouched)
    osm_patch_path = ENRICH_DIR / "communes_osm_patch.geojson"
    extra_features = []
    if osm_patch_path.is_file():
        patch_gj = json.loads(osm_patch_path.read_text(encoding="utf-8"))
        extra_features = patch_gj.get("features", [])

    rgph_patch_map: dict[str, dict[str, Any]] = {}
    rgph_patch_path = ENRICH_DIR / "rgph2014_hcp_patch.csv"
    if rgph_patch_path.is_file():
        rp = pd.read_csv(rgph_patch_path)
        for _, r in rp.iterrows():
            rgph_patch_map[str(r["commune_short"]).strip()] = {
                "pop14": int(r["pop_rgph2014_verified"]),
                "tier": str(r["confidence_tier"]),
            }

    branch_fix_map: dict[tuple[str, str], dict[str, Any]] = {}
    br_patch_path = ENRICH_DIR / "branch_fixes.csv"
    if br_patch_path.is_file():
        bf = pd.read_csv(br_patch_path)
        for _, r in bf.iterrows():
            branch_fix_map[(str(r["brand"]).strip(), str(r["branch_name"]).strip())] = {
                "lat": float(r["new_lat"]),
                "lon": float(r["new_lon"]),
                "comm": str(r["new_comm"]).strip() if "new_comm" in bf.columns and pd.notna(r["new_comm"]) else None,
                "tier": str(r["confidence_tier"]),
            }

    fmt_fix_map: dict[str, str] = {}
    fmt_patch_path = ENRICH_DIR / "branch_format_fixes.csv"
    if fmt_patch_path.is_file():
        ff = pd.read_csv(fmt_patch_path)
        for _, r in ff.iterrows():
            fmt_fix_map[str(r["branch_name"]).strip()] = str(r["new_format"]).strip()

    new_branches_df = pd.DataFrame()
    new_br_path = ENRICH_DIR / "branches_new.csv"
    if new_br_path.is_file():
        new_branches_df = pd.read_csv(new_br_path)

    # Cycle 6 P1/P2 enriched layers (raw files remain immutable)
    ov_clean_path = ENRICH_DIR / "overlays_clean.csv"
    if ov_clean_path.is_file():
        overlays_df = pd.read_csv(ov_clean_path)

    grid_patch_path = ENRICH_DIR / "grid_missing_communes_250m.csv"
    if grid_patch_path.is_file():
        gp_df = pd.read_csv(grid_patch_path)
        for col in ("pop_cell_wp24", "n_osm_shops_500m", "d_nearest_rapid_transit_m",
                    "n_banks_500m", "n_awb_500m", "n_rivals_500m",
                    "d_nearest_any_bank_m", "d_nearest_awb_m"):
            if col not in gp_df.columns:
                gp_df[col] = 0
        gp_df["cell_id"] = [f"ENR_{i+1}" for i in range(len(gp_df))]
        grid_df = pd.concat([grid_df, gp_df[grid_df.columns]], ignore_index=True)

    gab_pts: list[tuple[float, float]] = []
    wafa_pts: list[tuple[float, float]] = []
    gw_path = ENRICH_DIR / "osm_gab_wafacash.csv"
    if gw_path.is_file():
        gw_df = pd.read_csv(gw_path)
        for _, r in gw_df.iterrows():
            pt = (float(r["lat"]), float(r["lon"]))
            if str(r["poi_type"]).strip() == "wafacash":
                wafa_pts.append(pt)
            else:
                gab_pts.append(pt)

    osrm_map: dict[str, dict[str, Any]] = {}
    osrm_path = ENRICH_DIR / "osrm_awb_pairs.csv"
    if osrm_path.is_file():
        odf = pd.read_csv(osrm_path)
        for _, r in odf.iterrows():
            osrm_map[str(r["branch_name"]).strip()] = {
                "foot_m": clean_num(r.get("foot_m")),
                "foot_min": clean_num(r.get("foot_min"), 1),
                "detour": clean_num(r.get("detour"), 2),
                "car_m": clean_num(r.get("car_m")),
                "car_min": clean_num(r.get("car_min"), 1),
            }

    # Lookup maps for appending ENRICHED branches cleanly
    brand_to_peer: dict[str, str] = {}
    for br, pg in zip(branches_df["brand"], branches_df["peer_group"]):
        if pd.notna(br) and pd.notna(pg):
            brand_to_peer[str(br).strip()] = str(pg).strip()
    comm_to_prov: dict[str, str] = {}
    for cm, pv in zip(communes_df["commune_short"], communes_df["province_hcp"]):
        if pd.notna(cm) and pd.notna(pv):
            comm_to_prov[str(cm).strip()] = str(pv).strip()
    comm_to_ring: dict[str, str] = {}
    for src_df in (branches_df, grid_df):
        for cm, rg in zip(src_df["commune_hcp"], src_df["urban_ring"]):
            if pd.notna(cm) and pd.notna(rg):
                comm_to_ring[str(cm).strip()] = str(rg).strip()

    osm_banks = []
    osm_cache = ROOT / "dq" / "osm_banks_cache.json"
    if osm_cache.is_file():
        osm_banks = json.loads(osm_cache.read_text(encoding="utf-8"))

    google_banks = []
    g_cache = ROOT / "dq" / "google_places_sweep_all.json"
    if g_cache.is_file():
        google_banks = [
            g for g in json.loads(g_cache.read_text(encoding="utf-8"))
            if g.get("status") == "OPERATIONAL" and g.get("lat") is not None
        ]

    def norm_brand_key(s: str) -> str:
        s = (s or "").lower()
        for tok, key in [
            ("attijari", "awb"), ("awb", "awb"), ("populaire", "bcp"), ("chaabi", "bcp"),
            ("bank of africa", "boa"), ("bmce", "boa"), ("barid", "barid"), ("cih", "cih"),
            ("bmci", "bmci"), ("crédit du maroc", "cdm"), ("credit du maroc", "cdm"), ("arreda", "cdm"),
            ("saham", "saham"), ("société générale", "saham"), ("societe generale", "saham"),
            ("agricole", "cam"), ("umnia", "umnia"), ("assafa", "assafa"), ("yousr", "yousr"),
        ]:
            if tok in s:
                return key
        return s[:6]

    def is_osm_corroborated(lat: float, lon: float, brand: str) -> bool:
        bk = norm_brand_key(brand)
        for ob in osm_banks:
            if abs(ob["lat"] - lat) > 0.0018 or abs(ob["lon"] - lon) > 0.0018:
                continue
            if norm_brand_key(ob["name"] + " " + ob["brand"]) == bk:
                return True
        for gb in google_banks:
            if abs(gb["lat"] - lat) > 0.0018 or abs(gb["lon"] - lon) > 0.0018:
                continue
            if gb.get("brand_key") == bk:
                return True
        return False

    # Pre-apply branch GPS & commune fixes so commune totals stay 100% reconciled
    fixed_comm_counts: dict[str, int] = {}
    fixed_awb_counts: dict[str, int] = {}
    fixed_branch_rows: list[dict[str, Any]] = []
    coord_seen: dict[tuple[float, float], int] = {}

    for idx, row in branches_df.iterrows():
        brand = clean_str(row["brand"]) or "Unknown"
        bname = clean_str(row["branch_name"]) or brand
        comm = clean_str(row["commune_hcp"]) or ""
        fmt = fmt_fix_map.get(bname, clean_str(row["branch_format"]))
        lat = float(row["lat"])
        lon = float(row["lon"])
        gps_patched = False
        gps_t = int(row["gps_precision_tier"])
        if (brand, bname) in branch_fix_map:
            fix = branch_fix_map[(brand, bname)]
            lat = fix["lat"]
            lon = fix["lon"]
            if fix["comm"]:
                comm = fix["comm"]
            gps_patched = True
            gps_t = 0 if fix["tier"] == "T1_Official" else 1

        # Exact verified coordinates kept in properties; tiny deterministic ~10m visual jitter if exact collision
        key_xy = (round(lat, 5), round(lon, 5))
        occ = coord_seen.get(key_xy, 0)
        coord_seen[key_xy] = occ + 1
        disp_lat, disp_lon = lat, lon
        if occ > 0:
            angle = occ * 1.256637
            disp_lat = lat + 0.00010 * math.sin(angle)
            disp_lon = lon + 0.00012 * math.cos(angle)

        corroborated = gps_patched or is_osm_corroborated(lat, lon, brand)
        gps_grade = "A" if corroborated else ("B" if gps_t in (0, 1) else "C")

        fixed_comm_counts[comm] = fixed_comm_counts.get(comm, 0) + 1
        if brand == "Attijariwafa bank":
            fixed_awb_counts[comm] = fixed_awb_counts.get(comm, 0) + 1

        fixed_branch_rows.append({
            "idx": idx, "row": row, "brand": brand, "bname": bname, "comm": comm, "fmt": fmt,
            "lat": round(lat, 5), "lon": round(lon, 5), "raw_lat": float(row["lat"]), "raw_lon": float(row["lon"]),
            "disp_lat": round(disp_lat, 5), "disp_lon": round(disp_lon, 5),
            "gps_t": gps_t, "gps_fix": gps_patched, "gps_grade": gps_grade,
            "src_origin": "BAM", "src_label": "Bank Al-Maghrib (BAM)", "src_url": None,
            "addr": clean_str(row["street_address_bam"]),
            "peer": clean_str(row["peer_group"]) or brand_to_peer.get(brand, "Other"),
            "prov": clean_str(row["province"]) or comm_to_prov.get(comm, ""),
            "ring": clean_str(row["urban_ring"]) or comm_to_ring.get(comm, "0_Core_Casablanca"),
        })

    # Append verified post-BAM enriched branches (data_enrichment/branches_new.csv)
    next_idx = len(branches_df)
    added_post_bam = 0
    for _, nrow in new_branches_df.iterrows():
        brand = clean_str(nrow["brand"]) or "Unknown"
        bname = clean_str(nrow["branch_name"]) or brand
        comm = clean_str(nrow["commune_hcp"]) or ""
        fmt = clean_str(nrow["branch_format"]) or "Retail_Standard"
        lat = float(nrow["lat"])
        lon = float(nrow["lon"])
        tier = clean_str(nrow["confidence_tier"]) or "T1_Official"
        gps_t = 0 if tier == "T1_Official" else 1

        key_xy = (round(lat, 5), round(lon, 5))
        occ = coord_seen.get(key_xy, 0)
        coord_seen[key_xy] = occ + 1
        disp_lat, disp_lon = lat, lon
        if occ > 0:
            angle = occ * 1.256637
            disp_lat = lat + 0.00010 * math.sin(angle)
            disp_lon = lon + 0.00012 * math.cos(angle)

        fixed_comm_counts[comm] = fixed_comm_counts.get(comm, 0) + 1
        if brand == "Attijariwafa bank":
            fixed_awb_counts[comm] = fixed_awb_counts.get(comm, 0) + 1

        fixed_branch_rows.append({
            "idx": next_idx + added_post_bam, "row": None, "brand": brand, "bname": bname, "comm": comm, "fmt": fmt,
            "lat": round(lat, 5), "lon": round(lon, 5), "disp_lat": round(disp_lat, 5), "disp_lon": round(disp_lon, 5),
            "gps_t": gps_t, "gps_fix": False, "gps_grade": "A",
            "src_origin": "ENRICHED",
            "src_label": clean_str(nrow["source_name"]) or "Source officielle banque",
            "src_url": clean_str(nrow["source_url"]),
            "addr": clean_str(nrow.get("street_address")),
            "peer": brand_to_peer.get(brand, "Other"),
            "prov": comm_to_prov.get(comm, ""),
            "ring": comm_to_ring.get(comm, "0_Core_Casablanca"),
        })
        added_post_bam += 1

    # Recompute inter-branch spatial metrics across ALL branches (BAM + ENRICHED)
    n_tot_br = len(fixed_branch_rows)
    b_lats = [x["lat"] for x in fixed_branch_rows]
    b_lons = [x["lon"] for x in fixed_branch_rows]
    b_brands = [x["brand"] for x in fixed_branch_rows]
    b_is_awb = [x["brand"] == "Attijariwafa bank" for x in fixed_branch_rows]
    inter_metrics: list[dict[str, Any]] = []
    for i in range(n_tot_br):
        li, oi, bi = b_lats[i], b_lons[i], b_brands[i]
        d_same = 1e9
        n_same250 = n_same500 = n_same1k = 0
        d_awb = 1e9
        d_riv = 1e9
        n_riv500 = n_riv1k = 0
        for j in range(n_tot_br):
            if i == j:
                continue
            lj, oj = b_lats[j], b_lons[j]
            if abs(lj - li) > 0.09 and d_same < 10000 and d_awb < 10000 and d_riv < 10000:
                continue
            if abs(oj - oi) > 0.11 and d_same < 10000 and d_awb < 10000 and d_riv < 10000:
                continue
            d = haversine_m(li, oi, lj, oj)
            if b_brands[j] == bi:
                if d < d_same:
                    d_same = d
                if d <= 250.0:
                    n_same250 += 1
                if d <= 500.0:
                    n_same500 += 1
                if d <= 1000.0:
                    n_same1k += 1
            else:
                if d < d_riv:
                    d_riv = d
                if d <= 500.0:
                    n_riv500 += 1
                if d <= 1000.0:
                    n_riv1k += 1
            if b_is_awb[j] and d < d_awb:
                d_awb = d
        inter_metrics.append({
            "d_same": round(d_same) if d_same < 1e8 else None,
            "n_same250": n_same250,
            "n_same500": n_same500,
            "n_same1k": n_same1k,
            "d_awb": round(d_awb) if d_awb < 1e8 else None,
            "d_riv": round(d_riv) if d_riv < 1e8 else None,
            "n_riv500": n_riv500,
            "n_riv1k": n_riv1k,
        })

    # Pre-extract overlay and grid arrays for fast ENRICHED branch context computation
    transit_pts = [
        (float(r["lat"]), float(r["lon"]), clean_str(r["name"]), clean_str(r["category"]))
        for _, r in overlays_df[overlays_df["layer"] == "rapid_transit"].iterrows()
    ]
    pole_pts = [
        (float(r["lat"]), float(r["lon"]))
        for _, r in overlays_df[overlays_df["layer"] == "economic_pole"].iterrows()
    ]
    g_lats = grid_df["lat"].astype(float).tolist()
    g_lons = grid_df["lon"].astype(float).tolist()
    g_pops = grid_df["pop_cell_rgph24_recal"].astype(float).tolist()
    g_blds = grid_df["n_osm_buildings_250m"].astype(int).tolist()
    bam_re_refs = [
        (
            float(it["lat"]), float(it["lon"]),
            clean_str(it["row"]["re_neighborhood_match"]),
            clean_num(it["row"]["est_price_m2_mad"]),
            clean_num(it["row"]["est_rent_m2_month_mad"], 1),
            clean_num(it["row"]["est_comm_rent_m2_month_mad"], 1),
            clean_str(it["row"]["wealth_tier"]),
        )
        for it in fixed_branch_rows
        if it["row"] is not None and not it["gps_fix"] and pd.notna(it["row"]["est_price_m2_mad"])
    ]

    all_poly_features = list(communes_gj["features"]) + list(extra_features)
    geom_names = {ft["properties"]["commune_hcp"] for ft in all_poly_features}

    # 2. Build communes lookup & GeoJSON (69/69 matched polygons + 69 full table)
    commune_records: dict[str, dict[str, Any]] = {}
    communes_all: list[dict[str, Any]] = []

    for _, row in communes_df.iterrows():
        key = clean_str(row["commune_short"])
        assert key is not None
        total_branches = fixed_comm_counts.get(key, 0)
        awb_branches = fixed_awb_counts.get(key, 0)
        pop24 = int(row["pop_rgph2024"])
        biz24 = int(row["hcp_businesses_2024"])
        br_per_100k = round(total_branches / pop24 * 100000, 2) if pop24 > 0 else 0.0
        biz_per_br = round(biz24 / total_branches, 1) if total_branches > 0 else None
        awb_share = round(awb_branches / total_branches * 100, 1) if total_branches > 0 else None

        pop14 = clean_num(row["pop_rgph2014_est"])
        cagr = clean_num(row["pop_cagr_2014_2024_pct"], 2)
        cagr_src = "HCP_CSV" if cagr is not None else None

        if cagr is None and key in rgph_patch_map:
            pop14 = rgph_patch_map[key]["pop14"]
            cagr = round(((pop24 / pop14) ** 0.1 - 1.0) * 100.0, 2)
            cagr_src = f"HCP_RGPH2014_{rgph_patch_map[key]['tier']}"

        rec = {
            "id": key,
            "name": clean_str(row["commune_name_hcp"]),
            "province": clean_str(row["province_hcp"]),
            "type": clean_str(row["commune_type"]),
            "has_geom": key in geom_names,
            "pop24": pop24,
            "pop14": pop14,
            "hh24": int(row["households_2024"]),
            "hh_size": clean_num(row["avg_household_size"], 2),
            "cagr": cagr,
            "cagr_src": cagr_src,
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
            "awb_share": awb_share,
            "br_per_100k": br_per_100k,
            "biz_per_br": biz_per_br,
            "unbanked": total_branches == 0,
        }
        commune_records[key] = rec
        communes_all.append(rec)

    joined_features = []
    seen_poly = set()
    for idx, ft in enumerate(all_poly_features):
        props = ft["properties"]
        key = props["commune_hcp"]
        if key not in commune_records:
            raise ValueError(f"Unmatched GeoJSON commune: {key}")
        if key in seen_poly:
            continue
        seen_poly.add(key)
        rec = dict(commune_records[key])
        rec["name_ar"] = clean_str(props.get("name_ar"))
        rec["clat"] = clean_num(props.get("centroid_lat"), 5)
        rec["clon"] = clean_num(props.get("centroid_lon"), 5)
        rec["geom_src"] = "OSM_Patch_T1" if props.get("source_url") else "OSM_Base"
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

    # 3. Build branches GeoJSON (BAM + ENRICHED + recomputed inter-branch metrics + context)
    branch_features = []
    for pos, item in enumerate(fixed_branch_rows):
        idx = item["idx"]
        row = item["row"]
        brand = item["brand"]
        bname = item["bname"]
        im = inter_metrics[pos]
        li, oi = item["lat"], item["lon"]
        shift_m = 0.0
        if row is not None and item["gps_fix"]:
            shift_m = haversine_m(item["raw_lat"], item["raw_lon"], li, oi)
        moved_or_new = (row is None) or (item["gps_fix"] and shift_m > 150.0)
        far_moved_or_new = (row is None) or (item["gps_fix"] and shift_m > 300.0)

        # Always compute fresh transit & economic pole distances from cleaned overlays
        best_tr = (1e9, None, None)
        for tl, to, tn, tc in transit_pts:
            if abs(tl - li) > 0.12 and best_tr[0] < 10000:
                continue
            if abs(to - oi) > 0.14 and best_tr[0] < 10000:
                continue
            dt = haversine_m(li, oi, tl, to)
            if dt < best_tr[0]:
                best_tr = (dt, tn, tc)
        d_tr = round(best_tr[0]) if best_tr[0] < 1e8 else None
        tr_name = best_tr[1]
        tr_mode = best_tr[2]

        d_p_min = 1e9
        np1k = 0
        for pl, po in pole_pts:
            if abs(pl - li) > 0.08 and d_p_min < 6000:
                continue
            dp = haversine_m(li, oi, pl, po)
            if dp < d_p_min:
                d_p_min = dp
            if dp <= 1000.0:
                np1k += 1
        d_pole = round(d_p_min) if d_p_min < 1e8 else None
        n_poles1k = np1k

        if not moved_or_new and row is not None:
            pop500 = clean_num(row["pop_500m_wp24"])
            pop1k = clean_num(row["pop_1000m_wp24"])
            bld500 = clean_num(row["n_osm_buildings_500m"])
            re_nb = clean_str(row["re_neighborhood_match"])
            price_m2 = clean_num(row["est_price_m2_mad"])
            rent_m2 = clean_num(row["est_rent_m2_month_mad"], 1)
            crent_m2 = clean_num(row["est_comm_rent_m2_month_mad"], 1)
            wealth = clean_str(row["wealth_tier"])
            re_t = int(row["re_precision_tier"])
        else:
            # P0: Recompute fresh pop500, pop1k, bld500 from updated 69-commune grid
            p5 = p10 = 0.0
            b5 = 0
            for gl, go, gp, gb in zip(g_lats, g_lons, g_pops, g_blds):
                if abs(gl - li) > 0.011 or abs(go - oi) > 0.013:
                    continue
                dg = haversine_m(li, oi, gl, go)
                if dg <= 1000.0:
                    p10 += gp
                    if dg <= 500.0:
                        p5 += gp
                        b5 += gb
            pop500 = round(p5)
            pop1k = round(p10)
            bld500 = b5
            # P0: Keep CFC / Casa Finance City explicitly anchored to its official 2026 benchmark
            if 33.556 <= li <= 33.568 and -7.668 <= oi <= -7.656:
                re_nb, price_m2, rent_m2, crent_m2, wealth, re_t = (
                    "CFC / Casa Finance City", 23000, 115.0, 250.0, "Premium", 0
                )
            else:
                # Nearest unmoved BAM real-estate benchmark within 2.5km
                best_re = (2500.01, None)
                for rl, ro, rnb, rp, rr, rc, rw in bam_re_refs:
                    if abs(rl - li) > 0.026 or abs(ro - oi) > 0.030:
                        continue
                    dr = haversine_m(li, oi, rl, ro)
                    if dr < best_re[0]:
                        best_re = (dr, (rnb, rp, rr, rc, rw))
                if best_re[1] is not None:
                    re_nb, price_m2, rent_m2, crent_m2, wealth = best_re[1]
                    re_t = 2
                else:
                    re_nb = price_m2 = rent_m2 = crent_m2 = wealth = None
                    re_t = 2

        if not far_moved_or_new and row is not None:
            n_gab500 = clean_num(row["n_gab_500m"])
            n_wafa500 = clean_num(row["n_wafacash_500m"])
            d_wafa = clean_num(row["d_nearest_wafacash_m"])
            shops500 = clean_num(row["n_shops_fb_500m"])
            off500 = clean_num(row["n_offices_500m"])
            hlth500 = clean_num(row["n_health_edu_500m"])
            hot500 = clean_num(row["n_hotels_500m"])
        else:
            # Fresh OSM GAB / Wafacash counts on moved or ENRICHED branches; honest nulls for unmeasured POI
            if gab_pts:
                n_gab500 = sum(1 for gl, go in gab_pts if abs(gl - li) <= 0.0055 and abs(go - oi) <= 0.0065 and haversine_m(li, oi, gl, go) <= 500.0)
            else:
                n_gab500 = None
            if wafa_pts:
                n_wafa500 = sum(1 for wl, wo in wafa_pts if abs(wl - li) <= 0.0055 and abs(wo - oi) <= 0.0065 and haversine_m(li, oi, wl, wo) <= 500.0)
                dw_min = min((haversine_m(li, oi, wl, wo) for wl, wo in wafa_pts if abs(wl - li) <= 0.06 and abs(wo - oi) <= 0.07), default=1e9)
                d_wafa = round(dw_min) if dw_min < 1e8 else None
            else:
                n_wafa500 = d_wafa = None
            shops500 = off500 = hlth500 = hot500 = None

        # P2: Inject fresh real OSRM foot + car times for ALL AWB branches
        if brand == "Attijariwafa bank" and bname in osrm_map:
            om = osrm_map[bname]
            foot_m, foot_min, detour = om["foot_m"], om["foot_min"], om["detour"]
            car_m, car_min = om["car_m"], om["car_min"]
        elif row is not None and not far_moved_or_new:
            foot_m = clean_num(row["osrm_foot_dist_m"])
            foot_min = clean_num(row["osrm_foot_time_min"], 1)
            detour = clean_num(row["osrm_foot_detour_ratio"], 2)
            car_m = clean_num(row["osrm_car_dist_m"])
            car_min = clean_num(row["osrm_car_time_min"], 1)
        else:
            foot_m = foot_min = detour = car_m = car_min = None

        props = {
            "id": idx + 1,
            "name": bname,
            "brand": brand,
            "awb": brand == "Attijariwafa bank",
            "peer": item["peer"],
            "fmt": item["fmt"],
            "addr": item["addr"],
            "comm": item["comm"],
            "prov": item["prov"],
            "ring": item["ring"],
            "lat": item["lat"],
            "lon": item["lon"],
            "gps_t": item["gps_t"],
            "gps_fix": item["gps_fix"],
            "gps_grade": item["gps_grade"],
            "src_origin": item["src_origin"],
            "src_label": item["src_label"],
            "src_url": item["src_url"],
            "re_t": re_t,
            "pop500": pop500,
            "pop1k": pop1k,
            "bld500": bld500,
            "d_same": im["d_same"],
            "n_same250": im["n_same250"],
            "n_same500": im["n_same500"],
            "n_same1k": im["n_same1k"],
            "d_awb": im["d_awb"],
            "d_riv": im["d_riv"],
            "n_riv500": im["n_riv500"],
            "n_riv1k": im["n_riv1k"],
            "n_gab500": n_gab500,
            "n_wafa500": n_wafa500,
            "d_wafa": d_wafa,
            "shops500": shops500,
            "off500": off500,
            "hlth500": hlth500,
            "hot500": hot500,
            "d_tr": d_tr,
            "tr_name": tr_name,
            "tr_mode": tr_mode,
            "d_pole": d_pole,
            "n_poles1k": n_poles1k,
            "re_nb": re_nb,
            "price_m2": price_m2,
            "rent_m2": rent_m2,
            "crent_m2": crent_m2,
            "wealth": wealth,
            "foot_m": foot_m,
            "foot_min": foot_min,
            "detour": detour,
            "car_m": car_m,
            "car_min": car_min,
        }
        branch_features.append(
            {
                "type": "Feature",
                "id": idx + 1,
                "properties": props,
                "geometry": {
                    "type": "Point",
                    "coordinates": [item["disp_lon"], item["disp_lat"]],
                },
            }
        )
    sz_branches = write_json(
        OUT_DIR / "branches.geojson", {"type": "FeatureCollection", "features": branch_features}
    )

    # 4. P0: Recompute ALL grid bank & transit distances against verified Cycle 5/6 network
    ring_map = {"0_Core_Casablanca": 0, "1_Inner_Suburbs": 1, "2_Outer_Commuting_Belt": 2}
    comm_list = sorted(grid_df["commune_hcp"].dropna().unique().tolist())
    comm_idx = {c: i for i, c in enumerate(comm_list)}

    awb_coords = [(la, lo) for la, lo, is_a in zip(b_lats, b_lons, b_is_awb) if is_a]
    tr_coords = [(tl, to) for tl, to, _, _ in transit_pts]
    # Fast degree->meter local equirectangular approximation (accurate <0.2% across Casablanca)
    cos_lat = math.cos(math.radians(33.55))
    m_per_lat = 111320.0
    m_per_lon = 111320.0 * cos_lat

    new_dbank: list[int] = []
    new_dawb: list[int] = []
    new_nbank: list[int] = []
    new_nawb: list[int] = []
    new_dtr: list[int] = []
    r500_sq = 500.0 * 500.0

    for gl, go in zip(g_lats, g_lons):
        best_b = 1e18
        nb = 0
        for bl, bo in zip(b_lats, b_lons):
            dy = (bl - gl) * m_per_lat
            dx = (bo - go) * m_per_lon
            dsq = dx * dx + dy * dy
            if dsq < best_b:
                best_b = dsq
            if dsq <= r500_sq:
                nb += 1
        best_a = 1e18
        na = 0
        for al, ao in awb_coords:
            dy = (al - gl) * m_per_lat
            dx = (ao - go) * m_per_lon
            dsq = dx * dx + dy * dy
            if dsq < best_a:
                best_a = dsq
            if dsq <= r500_sq:
                na += 1
        best_t = 1e18
        for tl, to in tr_coords:
            dy = (tl - gl) * m_per_lat
            dx = (to - go) * m_per_lon
            dsq = dx * dx + dy * dy
            if dsq < best_t:
                best_t = dsq
        new_dbank.append(int(round(math.sqrt(best_b))))
        new_dawb.append(int(round(math.sqrt(best_a))))
        new_nbank.append(nb)
        new_nawb.append(na)
        new_dtr.append(int(round(math.sqrt(best_t))))

    grid_payload = {
        "dlat": 0.0025,
        "dlon": 0.0025,
        "communes": comm_list,
        "rings": ["0_Core_Casablanca", "1_Inner_Suburbs", "2_Outer_Commuting_Belt"],
        "n": len(grid_df),
        "lat": [round(float(x), 5) for x in g_lats],
        "lon": [round(float(x), 5) for x in g_lons],
        "pop": [round(float(x), 1) for x in g_pops],
        "bld": [int(x) for x in g_blds],
        "dbank": new_dbank,
        "dawb": new_dawb,
        "nbank": new_nbank,
        "nawb": new_nawb,
        "dtr": new_dtr,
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

    # 7. Build meta.json from unified fixed_branch_rows (BAM + ENRICHED)
    brand_counts: dict[str, int] = {}
    ring_counts: dict[str, int] = {}
    fmt_counts: dict[str, int] = {}
    awb_total = 0
    for it in fixed_branch_rows:
        brand_counts[it["brand"]] = brand_counts.get(it["brand"], 0) + 1
        ring_counts[it["ring"]] = ring_counts.get(it["ring"], 0) + 1
        fmt_counts[it["fmt"]] = fmt_counts.get(it["fmt"], 0) + 1
        if it["brand"] == "Attijariwafa bank":
            awb_total += 1
    brand_counts = dict(sorted(brand_counts.items(), key=lambda kv: -kv[1]))
    fmt_counts = dict(sorted(fmt_counts.items(), key=lambda kv: -kv[1]))
    missing_geom = [r["id"] for r in communes_all if not r["has_geom"]]

    ring_summary = {}
    for ring_key in ["0_Core_Casablanca", "1_Inner_Suburbs", "2_Outer_Commuting_Belt"]:
        sub_b = [it for it in fixed_branch_rows if it["ring"] == ring_key]
        tot_b = len(sub_b)
        awb_b = sum(1 for it in sub_b if it["brand"] == "Attijariwafa bank")
        ring_summary[ring_key] = {
            "branches": tot_b,
            "awb": awb_b,
            "awb_share": round(awb_b / tot_b * 100, 1) if tot_b else 0.0,
        }

    osrm_awb_foot = sum(1 for bf in branch_features if bf["properties"]["awb"] and bf["properties"]["foot_min"] is not None)
    osrm_awb_car = sum(1 for bf in branch_features if bf["properties"]["awb"] and bf["properties"]["car_min"] is not None)
    meta = {
        "dataset_version": "v1.4-enriched-cycle6",
        "totals": {
            "branches": int(len(fixed_branch_rows)),
            "branches_bam_base": int(len(branches_df)),
            "branches_added_post_bam": int(added_post_bam),
            "awb_branches": int(awb_total),
            "rival_branches": int(len(fixed_branch_rows) - awb_total),
            "osrm_awb_foot_covered": int(osrm_awb_foot),
            "osrm_awb_car_covered": int(osrm_awb_car),
            "communes_total": int(len(communes_all)),
            "communes_with_geom": int(len(joined_features)),
            "communes_missing_geom": missing_geom,
            "communes_unbanked": int(sum(1 for r in communes_all if r["unbanked"])),
            "communes_missing_cagr": int(sum(1 for r in communes_all if r["cagr"] is None)),
            "pop_rgph2024": int(communes_df["pop_rgph2024"].sum()),
            "businesses_2024": int(communes_df["hcp_businesses_2024"].sum()),
            "grid_cells": int(len(grid_df)),
            "grid_communes_covered": int(len(comm_list)),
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
