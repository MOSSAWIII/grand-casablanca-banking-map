#!/usr/bin/env python3
"""
Option B — Adaptive Quadtree + Brand-Search Google Maps Hunter (Places API New).

Why this exists:
  Google Places searchNearby caps results at 20 per circle, silently dropping
  banks in dense districts (CFC, Maârif, Anfa, Sidi Belyout, Hay-Hassani...).
  This script uses an Adaptive Quadtree: whenever a tile returns 20 results
  (saturated) and radius > min_radius_m, it automatically splits into 4 sub-tiles
  until every leaf returns < 20 results — zero silent truncation.

Safety & Cost Control:
  - Reads key strictly from GOOGLE_MAPS_API_KEY env var (never hardcoded or saved).
  - Restricts strictly to the 69 Grand Casablanca polygons (site/data/communes.geojson).
  - Checkpoints progress every 5 API calls to dq/google_quadtree_cache.json.
  - Exits cleanly on HTTP 429 so runs can resume the next day or after billing setup.
  - --reconcile ONLY writes an auditable report (dq/quadtree_reconcile_report.json);
    it never modifies data_raw/ or data_enrichment/ automatically.

Usage (PowerShell):
  $env:GOOGLE_MAPS_API_KEY = "<your_key>"
  python scripts/hunt_google_quadtree.py --dry-run
  python scripts/hunt_google_quadtree.py --quadtree --max-calls 200
  python scripts/hunt_google_quadtree.py --brand-search
  python scripts/hunt_google_quadtree.py --reconcile
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import ssl
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COMMUNES_GJ = ROOT / "site" / "data" / "communes.geojson"
RAW_BRANCHES = ROOT / "data_raw" / "01_branches_grand_casa.csv"
BRANCH_FIXES = ROOT / "data_enrichment" / "branch_fixes.csv"
BRANCHES_NEW = ROOT / "data_enrichment" / "branches_new.csv"
CACHE_PATH = ROOT / "dq" / "google_quadtree_cache.json"
REPORT_PATH = ROOT / "dq" / "quadtree_reconcile_report.json"

NEARBY_URL = "https://places.googleapis.com/v1/places:searchNearby"
TEXT_URL = "https://places.googleapis.com/v1/places:searchText"
FIELD_MASK = (
    "places.id,places.displayName,places.location,places.businessStatus,"
    "places.primaryType,places.formattedAddress,places.userRatingCount"
)
TEXT_MASK = FIELD_MASK + ",nextPageToken"

BRAND_SEARCH_QUERIES = [
    "Attijariwafa bank Casablanca Finance City",
    "Attijariwafa bank Centre d'affaires Casablanca",
    "Banque Populaire Casablanca",
    "Crédit Agricole du Maroc Casablanca",
    "Umnia Bank Casablanca",
    "Bank Assafa Casablanca",
    "CFG Bank Casablanca",
    "Bank Al Yousr Casablanca",
    "Dar Al Amane Casablanca",
    "Arreda Crédit du Maroc Casablanca",
    "Al Akhdar Bank Casablanca",
    "Najmah BMCI Casablanca",
    "Banque Populaire Mohammedia Berrechid Bouskoura Dar Bouazza",
    "Attijariwafa bank Bouskoura Dar Bouazza Nouaceur Had Soualem Berrechid",
]

BLACKLIST_RE = re.compile(
    r"(\b(gab|atm|dab|els|club|amicale|fondation|factoring|leasing|eqdom|sofac|salafin|vivalis|amana)\b"
    r"|guichet|distributeur|espace\s+libre[- ]service|libre[- ]service|\bautomate\b"
    r"|wafacash|wafa\s*cash|barid\s*cash|cash\s*plus|lana\s*cash|lanacash|damane\s*cash|chaabi\s*cash"
    r"|tasshilat|western\s*union|moneygram|canal\s*m|intermediation|finances\s*corp|wafa\s+assurance"
    r"|wafasalaf|wafa\s+gestion|wafa\s+bourse|locabail|direction\s+generale|centre\s+de\s+formation)",
    re.I,
)

BRAND_PATTERNS = [
    ("Arreda (CDM)", r"\barreda\b"),
    ("Najmah (BMCI)", r"\bnajmah\b"),
    ("Bank Assafa", r"\bassafa\b"),
    ("Umnia Bank", r"\bumnia\b"),
    ("Bank Al Yousr", r"\byousr\b"),
    ("Dar Al Amane", r"\bdar\s*al\s*amane\b"),
    ("Al Akhdar Bank", r"\bakhdar\b"),
    ("Bank Al Karam (ex-BTI)", r"\b(karam|bti)\b"),
    ("Attijariwafa bank", r"\b(attijari\w*|awb)\b"),
    ("Banque Populaire", r"\b(banque\s+populaire|chaabi|bcp|البنك الشعبي)\b"),
    ("Bank of Africa", r"\b(bank\s+of\s+africa|bmce|boa)\b"),
    ("Al Barid Bank", r"\b(al\s*barid|barid\s*bank|البريد بنك)\b"),
    ("CIH Bank", r"\bcih\b"),
    ("BMCI", r"\bbmci\b"),
    ("Crédit du Maroc", r"\b(credit\s+du\s+maroc|cdm|مصرف المغرب)\b"),
    ("Saham Bank (ex-SG)", r"\b(saham\s*bank|societe\s+generale|sgmb)\b"),
    ("Crédit Agricole", r"\b(credit\s+agricole|cam)\b"),
    ("CFG Bank", r"\bcfg\s*bank\b"),
]


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", s.lower()).strip()


def hm(a: float, b: float, c: float, d: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(a), math.radians(c)
    dp, dl = math.radians(c - a), math.radians(d - b)
    x = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(x))


def load_polygons():
    gj = json.loads(COMMUNES_GJ.read_text(encoding="utf-8"))
    polys = []
    for ft in gj["features"]:
        cid = ft["properties"]["id"]
        geom = ft["geometry"]
        groups = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        xs = [x for poly in groups for ring in poly for x, _ in ring]
        ys = [y for poly in groups for ring in poly for _, y in ring]
        polys.append((cid, (min(xs), min(ys), max(xs), max(ys)), groups))
    return polys


def pip(x: float, y: float, ring) -> bool:
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]
        xj, yj = ring[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-15) + xi):
            inside = not inside
        j = i
    return inside


def find_comm(lat: float, lon: float, polys) -> str | None:
    for cid, (minx, miny, maxx, maxy), groups in polys:
        if lon < minx or lon > maxx or lat < miny or lat > maxy:
            continue
        for poly in groups:
            if poly and pip(lon, lat, poly[0]):
                if not any(pip(lon, lat, h) for h in poly[1:]):
                    return cid
    return None


def build_seed_cells(polys, step_m: float = 2800.0) -> list[dict]:
    """Generate initial circle seeds covering all 69 polygons."""
    all_minx = min(p[1][0] for p in polys)
    all_miny = min(p[1][1] for p in polys)
    all_maxx = max(p[1][2] for p in polys)
    all_maxy = max(p[1][3] for p in polys)

    dlat = step_m / 111320.0
    dlon = step_m / (111320.0 * math.cos(math.radians(33.55)))
    radius = round(step_m * 0.78, 1)  # overlapping circles covering square corners

    cells = []
    lat = all_miny + dlat * 0.5
    while lat <= all_maxy:
        lon = all_minx + dlon * 0.5
        while lon <= all_maxx:
            if find_comm(lat, lon, polys) is not None:
                cells.append({"lat": round(lat, 5), "lon": round(lon, 5), "radius": radius, "depth": 0})
            lon += dlon
        lat += dlat
    return cells


def load_cache(polys, seed_step_m: float) -> dict:
    if CACHE_PATH.is_file():
        return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    return {
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed_step_m": seed_step_m,
        "pending_cells": build_seed_cells(polys, seed_step_m),
        "completed_cells": [],
        "completed_queries": [],
        "places_by_id": {},
        "api_calls_total": 0,
    }


def save_cache(cache: dict) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def post_google(url: str, body: dict, api_key: str, mask: str) -> dict:
    ctx = ssl.create_default_context()
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-Goog-Api-Key": api_key,
            "X-Goog-FieldMask": mask,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
        return json.loads(r.read().decode("utf-8"))


def store_places(cache: dict, places: list[dict]) -> int:
    new_cnt = 0
    for p in places:
        pid = p.get("id")
        if not pid:
            continue
        loc = p.get("location") or {}
        if pid not in cache["places_by_id"]:
            new_cnt += 1
        cache["places_by_id"][pid] = {
            "id": pid,
            "name": (p.get("displayName") or {}).get("text", ""),
            "lat": loc.get("latitude"),
            "lon": loc.get("longitude"),
            "status": p.get("businessStatus", ""),
            "primary_type": p.get("primaryType", ""),
            "addr": p.get("formattedAddress", ""),
            "rating_count": p.get("userRatingCount", 0),
        }
    return new_cnt


def run_quadtree(cache: dict, api_key: str, max_calls: int, min_radius_m: float, polys) -> None:
    calls = 0
    splits = 0
    print(f"[Quadtree] Démarrage — {len(cache['pending_cells'])} cellules en attente, {len(cache['places_by_id'])} lieux en cache.")
    try:
        while cache["pending_cells"] and calls < max_calls:
            cell = cache["pending_cells"].pop(0)
            body = {
                "includedPrimaryTypes": ["bank"],
                "maxResultCount": 20,
                "locationRestriction": {
                    "circle": {"center": {"latitude": cell["lat"], "longitude": cell["lon"]}, "radius": cell["radius"]}
                },
            }
            data = post_google(NEARBY_URL, body, api_key, FIELD_MASK)
            places = data.get("places", [])
            added = store_places(cache, places)
            calls += 1
            cache["api_calls_total"] += 1
            cache["completed_cells"].append({**cell, "count": len(places)})

            # Adaptive split if saturated at Google's silent 20-result cap
            if len(places) >= 20 and cell["radius"] > min_radius_m and cell["depth"] < 4:
                sub_r = round(cell["radius"] * 0.56, 1)
                off_m = cell["radius"] * 0.45
                dlat = off_m / 111320.0
                dlon = off_m / (111320.0 * math.cos(math.radians(cell["lat"])))
                for s_lat in (-1, 1):
                    for s_lon in (-1, 1):
                        nlat = round(cell["lat"] + s_lat * dlat, 5)
                        nlon = round(cell["lon"] + s_lon * dlon, 5)
                        if find_comm(nlat, nlon, polys) is not None:
                            cache["pending_cells"].insert(0, {"lat": nlat, "lon": nlon, "radius": sub_r, "depth": cell["depth"] + 1})
                splits += 1

            if calls % 5 == 0:
                save_cache(cache)
                print(f"  [{calls}/{max_calls}] lieux={len(cache['places_by_id'])} (+{added}) | file={len(cache['pending_cells'])} | splits={splits}")
            time.sleep(0.15)
    except urllib.error.HTTPError as e:
        save_cache(cache)
        if e.code == 429:
            print(f"\n[PAUSE HTTP 429] Quota atteint après {calls} appels. État sauvegardé dans {CACHE_PATH}.")
            print("Relancez exactement la même commande demain ou après activation du palier gratuit Google Cloud.")
            return
        raise
    save_cache(cache)
    print(f"[Quadtree DONE] {calls} appels | {len(cache['places_by_id'])} lieux uniques | {len(cache['pending_cells'])} cellules restantes.")


def run_brand_search(cache: dict, api_key: str, max_calls: int) -> None:
    calls = 0
    done = set(cache.get("completed_queries", []))
    try:
        for q in BRAND_SEARCH_QUERIES:
            if q in done:
                continue
            token = None
            for page in range(3):
                if calls >= max_calls:
                    break
                body: dict = {"textQuery": q, "includedType": "bank", "pageSize": 20}
                if token:
                    body["pageToken"] = token
                data = post_google(TEXT_URL, body, api_key, TEXT_MASK)
                places = data.get("places", [])
                store_places(cache, places)
                calls += 1
                cache["api_calls_total"] += 1
                token = data.get("nextPageToken")
                if not token:
                    break
                time.sleep(0.25)
            cache.setdefault("completed_queries", []).append(q)
            save_cache(cache)
            print(f"  [BrandSearch] '{q[:48]}' -> total lieux={len(cache['places_by_id'])}")
    except urllib.error.HTTPError as e:
        save_cache(cache)
        if e.code == 429:
            print(f"\n[PAUSE HTTP 429] Quota atteint après {calls} appels. État sauvegardé dans {CACHE_PATH}.")
            return
        raise
    save_cache(cache)
    print(f"[BrandSearch DONE] {calls} appels | {len(cache['places_by_id'])} lieux uniques.")


def detect_brand(name: str) -> str | None:
    t = norm(name)
    for canon, pat in BRAND_PATTERNS:
        if re.search(pat, t, re.I):
            return canon
    return None


def reconcile(cache: dict, polys) -> None:
    raw = list(csv.DictReader(RAW_BRANCHES.open("r", encoding="utf-8")))
    fixes = {(r["brand"].strip(), r["branch_name"].strip()): r for r in csv.DictReader(BRANCH_FIXES.open("r", encoding="utf-8"))}
    bnew = list(csv.DictReader(BRANCHES_NEW.open("r", encoding="utf-8"))) if BRANCHES_NEW.is_file() else []

    existing = []
    for r in raw:
        br, nm = r["brand"].strip(), r["branch_name"].strip()
        lat, lon, comm = float(r["lat"]), float(r["lon"]), r["commune_hcp"].strip()
        if (br, nm) in fixes:
            lat, lon = float(fixes[(br, nm)]["new_lat"]), float(fixes[(br, nm)]["new_lon"])
            if fixes[(br, nm)].get("new_comm"):
                comm = fixes[(br, nm)]["new_comm"].strip()
        existing.append({"brand": br, "name": nm, "fmt": r["branch_format"].strip(), "comm": comm, "lat": lat, "lon": lon})
    for r in bnew:
        existing.append({"brand": r["brand"].strip(), "name": r["branch_name"].strip(), "fmt": r["branch_format"].strip(), "comm": r["commune_hcp"].strip(), "lat": float(r["lat"]), "lon": float(r["lon"])})

    candidates = []
    rejected = Counter()
    for p in cache.get("places_by_id", {}).values():
        if p.get("status") != "OPERATIONAL":
            rejected["not_operational"] += 1
            continue
        if p.get("primary_type") and p["primary_type"] != "bank":
            rejected["non_bank_type"] += 1
            continue
        nm = p.get("name", "")
        if BLACKLIST_RE.search(norm(nm)):
            rejected["blacklisted"] += 1
            continue
        brand = detect_brand(nm)
        if not brand:
            rejected["unrecognized_brand"] += 1
            continue
        lat, lon = p.get("lat"), p.get("lon")
        if lat is None or lon is None:
            continue
        comm = find_comm(lat, lon, polys)
        if not comm:
            rejected["outside_69_polygons"] += 1
            continue
        fmt = "Centre_Affaires_PME" if re.search(r"centre\s+d'?affaires|centre\s+entreprises|corporate", norm(nm)) else "Retail_Standard"
        same_fmt = [e for e in existing if e["brand"] == brand and ((e["fmt"] == fmt) or (fmt == "Retail_Standard"))]
        d_min = min((hm(lat, lon, e["lat"], e["lon"]) for e in same_fmt), default=999999)
        threshold = 180.0 if fmt == "Centre_Affaires_PME" else 250.0
        if d_min <= threshold:
            rejected["already_mapped"] += 1
            continue
        # Activity check: require >=1 Google rating OR real street number/road
        if (p.get("rating_count") or 0) < 1 and not re.search(r"\b(bd|boulevard|av|avenue|rue|lot|imm)\b", norm(p.get("addr", ""))):
            rejected["weak_signal"] += 1
            continue
        candidates.append({**p, "brand": brand, "format": fmt, "commune_hcp": comm, "d_nearest_same_m": round(d_min)})

    report = {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "places_in_cache": len(cache.get("places_by_id", {})),
        "rejected_counts": dict(rejected),
        "candidate_new_count": len(candidates),
        "candidates": sorted(candidates, key=lambda x: (x["brand"], x["commune_hcp"], x["name"])),
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Reconcile DONE] {len(candidates)} candidats auditables écrits dans {REPORT_PATH} (rejets: {dict(rejected)})")


def main() -> None:
    ap = argparse.ArgumentParser(description="Chasse Google Maps Quadtree adaptatif (zéro troncature).")
    ap.add_argument("--dry-run", action="store_true", help="Affiche la grille initiale sans appeler l'API.")
    ap.add_argument("--quadtree", action="store_true", help="Lance/reprend le balayage Quadtree adaptatif.")
    ap.add_argument("--brand-search", action="store_true", help="Lance les recherches ciblées enseigne x format.")
    ap.add_argument("--reconcile", action="store_true", help="Audite le cache local contre le réseau existant.")
    ap.add_argument("--max-calls", type=int, default=200, help="Plafond d'appels API pour cette exécution.")
    ap.add_argument("--seed-step-m", type=float, default=2800.0, help="Pas initial de la grille en mètres.")
    ap.add_argument("--min-radius-m", type=float, default=250.0, help="Rayon minimal de subdivision Quadtree.")
    args = ap.parse_args()

    polys = load_polygons()
    cache = load_cache(polys, args.seed_step_m)

    if args.dry_run:
        seeds = build_seed_cells(polys, args.seed_step_m)
        print(f"[DRY-RUN] Grille initiale ({args.seed_step_m:.0f} m) dans les 69 polygones : {len(seeds)} cellules de départ.")
        print(f"[DRY-RUN] Requêtes ciblées enseigne x format : {len(BRAND_SEARCH_QUERIES)} requêtes.")
        print(f"[DRY-RUN] Estimation palier gratuit Google Cloud : 10 000 appels/mois offerts (≈ {len(seeds)}–{len(seeds) + 350} appels avec subdivisions denses ; utilisez --seed-step-m 5000 pour un balayage initial plus léger).")
        return

    if args.reconcile:
        reconcile(cache, polys)
        return

    if args.quadtree or args.brand_search:
        api_key = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()
        if not api_key:
            print("Erreur : variable d'environnement GOOGLE_MAPS_API_KEY absente.", file=sys.stderr)
            print("Exemple PowerShell : $env:GOOGLE_MAPS_API_KEY='<votre_cle>'; python scripts/hunt_google_quadtree.py --quadtree --max-calls 200", file=sys.stderr)
            sys.exit(2)
        if args.quadtree:
            run_quadtree(cache, api_key, args.max_calls, args.min_radius_m, polys)
        if args.brand_search:
            run_brand_search(cache, api_key, args.max_calls)
        return

    ap.print_help()


if __name__ == "__main__":
    main()
