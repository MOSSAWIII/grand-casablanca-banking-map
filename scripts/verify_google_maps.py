#!/usr/bin/env python3
"""
Optional local batch verifier using the official Google Places API (New).
Reads GOOGLE_MAPS_API_KEY from environment (NEVER committed to git).

Usage:
  set GOOGLE_MAPS_API_KEY=your_key_here        # Windows CMD
  $env:GOOGLE_MAPS_API_KEY="your_key_here"     # PowerShell
  python scripts/verify_google_maps.py --batch priority --dry-run
  python scripts/verify_google_maps.py --batch priority
  python scripts/verify_google_maps.py --batch awb
  python scripts/verify_google_maps.py --batch all
"""

from __future__ import annotations

import argparse
import json
import math
import os
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SITE_DATA = ROOT / "site" / "data"
ENRICH_DIR = ROOT / "data_enrichment"
FIXES_CSV = ENRICH_DIR / "branch_fixes.csv"
PLACES_URL = "https://places.googleapis.com/v1/places:searchText"


def hav_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371000.0 * 2 * math.asin(math.sqrt(a))


def point_in_ring(x: float, y: float, ring: list) -> bool:
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def point_in_poly(lon: float, lat: float, geom: dict) -> bool:
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    for poly in polys:
        if point_in_ring(lon, lat, poly[0]):
            if not any(point_in_ring(lon, lat, h) for h in poly[1:]):
                return True
    return False


def query_google_places(api_key: str, text_query: str, bias_lat: float, bias_lon: float) -> dict | None:
    payload = {
        "textQuery": text_query,
        "maxResultCount": 1,
        "locationBias": {
            "circle": {
                "center": {"latitude": bias_lat, "longitude": bias_lon},
                "radius": 5000.0,
            }
        },
    }
    req = urllib.request.Request(
        PLACES_URL,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": "places.id,places.displayName,places.location,places.formattedAddress",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.loads(r.read().decode("utf-8"))
    places = data.get("places", [])
    return places[0] if places else None


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify branch GPS via Google Places API (New)")
    parser.add_argument("--batch", choices=["priority", "awb", "all"], default="priority")
    parser.add_argument("--dry-run", action="store_true", help="List target branches without calling API")
    parser.add_argument("--min-delta-m", type=float, default=35.0, help="Only record fixes moving > N meters")
    args = parser.parse_args()

    branches_gj = json.loads((SITE_DATA / "branches.geojson").read_text(encoding="utf-8"))
    communes_gj = json.loads((SITE_DATA / "communes.geojson").read_text(encoding="utf-8"))
    poly_by_id = {ft["properties"]["id"]: ft["geometry"] for ft in communes_gj["features"]}

    targets = []
    for f in branches_gj["features"]:
        p = f["properties"]
        if args.batch == "priority" and (p["gps_grade"] == "C" or p["gps_fix"]):
            targets.append(p)
        elif args.batch == "awb" and p["awb"]:
            targets.append(p)
        elif args.batch == "all":
            targets.append(p)

    print(f"Batch '{args.batch}': {len(targets)} branches selected.")
    if args.dry_run:
        for p in targets[:10]:
            print(f"  [DRY-RUN] {p['brand']} | {p['name']} ({p['comm']}) Grade={p['gps_grade']}")
        return

    api_key = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("ERROR: Set GOOGLE_MAPS_API_KEY environment variable first (never commit it to git).")

    existing = pd.read_csv(FIXES_CSV) if FIXES_CSV.is_file() else pd.DataFrame()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    updates = []

    for i, p in enumerate(targets, 1):
        clean_name = (p["name"] or "").split("[")[0].strip()
        q = f"{p['brand']} {clean_name}, {p['comm']}, Maroc"
        try:
            hit = query_google_places(api_key, q, p["lat"], p["lon"])
        except Exception as e:
            print(f"  [{i}/{len(targets)}] ERR {p['name']}: {e}")
            continue
        time.sleep(0.15)
        if not hit or "location" not in hit:
            continue
        glat = float(hit["location"]["latitude"])
        glon = float(hit["location"]["longitude"])
        # Spatial gate: must fall inside declared commune polygon
        if p["comm"] in poly_by_id and not point_in_poly(glon, glat, poly_by_id[p["comm"]]):
            print(f"  [{i}/{len(targets)}] REJECTED (outside {p['comm']}): {p['name']}")
            continue
        delta = hav_m(p["lat"], p["lon"], glat, glon)
        if delta >= args.min_delta_m:
            updates.append(
                {
                    "branch_name": p["name"],
                    "brand": p["brand"],
                    "old_comm": p["comm"],
                    "new_comm": p["comm"],
                    "old_lat": round(p["lat"], 5),
                    "old_lon": round(p["lon"], 5),
                    "new_lat": round(glat, 5),
                    "new_lon": round(glon, 5),
                    "confidence_tier": "T1_GooglePlaces",
                    "source_url": f"https://www.google.com/maps/place/?q=place_id:{hit.get('id', '')}",
                    "retrieved_at": now,
                    "reason": f"Google Places API verified (delta={delta:.0f}m, {hit.get('formattedAddress', '')})",
                }
            )
            print(f"  [{i}/{len(targets)}] UPDATED {p['brand']} {p['name']} (delta={delta:.0f}m)")

    if updates:
        merged = pd.concat([existing, pd.DataFrame(updates)], ignore_index=True)
        merged = merged.drop_duplicates(subset=["brand", "branch_name"], keep="last")
        merged.to_csv(FIXES_CSV, index=False, encoding="utf-8")
        print(f"Saved {len(updates)} Google Places updates into {FIXES_CSV}. Re-run prepare_data.py & dq_audit.py.")
    else:
        print("No coordinates exceeded min-delta threshold; no changes written.")


if __name__ == "__main__":
    main()
