#!/usr/bin/env python3
"""
Automated CI/CD verification gate for Grand Casablanca Banking Map.
Checks:
1. Vendored MapLibre GL JS SHA-256 integrity.
2. Exact data-contract counts & join integrity.
3. Honest cartography invariants (null preservation, no NaN literals, unbanked flags).
4. Static asset size budget for fast GitHub Pages loading.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
DATA = SITE / "data"
VENDOR = SITE / "vendor"


def verify_vendor_hashes() -> None:
    sums_file = VENDOR / "SHA256SUMS.txt"
    assert sums_file.is_file(), "Missing site/vendor/SHA256SUMS.txt"
    checked = 0
    for line in sums_file.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        expected_hash, filename = line.split()
        target = VENDOR / filename
        assert target.is_file(), f"Missing vendored file: {target}"
        actual_hash = hashlib.sha256(target.read_bytes()).hexdigest().lower()
        assert actual_hash == expected_hash.lower(), (
            f"Hash mismatch for {filename}: expected {expected_hash}, got {actual_hash}"
        )
        checked += 1
    assert checked >= 2, "Expected at least maplibre-gl.js and maplibre-gl.css checksums"
    print(f"[PASS] Verified {checked} vendored asset SHA-256 checksums")


def verify_data_contracts() -> None:
    required_files = [
        "communes.geojson",
        "communes_all.json",
        "branches.geojson",
        "grid_250m.json",
        "overlays.geojson",
        "realestate_2026.json",
        "meta.json",
    ]
    total_bytes = 0
    for fn in required_files:
        p = DATA / fn
        assert p.is_file(), f"Missing data asset: {p}"
        raw_text = p.read_text(encoding="utf-8")
        assert ":NaN" not in raw_text and "Infinity" not in raw_text, f"Invalid JSON numeric literal in {fn}"
        total_bytes += len(raw_text.encode("utf-8"))

    assert total_bytes < 2.8 * 1024 * 1024, f"Data payload too large: {total_bytes / 1024:.1f} KB"

    communes_gj = json.loads((DATA / "communes.geojson").read_text(encoding="utf-8"))
    communes_all = json.loads((DATA / "communes_all.json").read_text(encoding="utf-8"))
    branches_gj = json.loads((DATA / "branches.geojson").read_text(encoding="utf-8"))
    grid = json.loads((DATA / "grid_250m.json").read_text(encoding="utf-8"))
    overlays_gj = json.loads((DATA / "overlays.geojson").read_text(encoding="utf-8"))
    re_data = json.loads((DATA / "realestate_2026.json").read_text(encoding="utf-8"))
    meta = json.loads((DATA / "meta.json").read_text(encoding="utf-8"))

    n_branches = len(branches_gj["features"])
    awb_count = sum(1 for f in branches_gj["features"] if f["properties"]["awb"])
    assert len(communes_gj["features"]) == 69, f"Expected 69 commune polygons, got {len(communes_gj['features'])}"
    assert len(communes_all) == 69, f"Expected 69 total communes, got {len(communes_all)}"
    assert n_branches == meta["totals"]["branches"] and n_branches >= 1356, f"Branch count mismatch: {n_branches} vs {meta['totals']['branches']}"
    assert awb_count == meta["totals"]["awb_branches"] and awb_count >= 239, f"AWB count mismatch: {awb_count} vs {meta['totals']['awb_branches']}"
    assert grid["n"] == meta["totals"]["grid_cells"] and grid["n"] >= 12080 and len(grid["pop"]) == grid["n"], f"Grid mismatch: {grid['n']} vs {meta['totals']['grid_cells']}"
    assert len(grid["communes"]) == 69, f"Expected 69 communes in grid, got {len(grid['communes'])}"
    assert "shops" not in grid, "Constant-zero n_osm_shops_500m should not be emitted"
    expected_ov = meta["totals"]["transit_nodes"] + meta["totals"]["economic_poles"]
    assert len(overlays_gj["features"]) == expected_ov, f"Expected {expected_ov} overlays, got {len(overlays_gj['features'])}"
    unnamed_ov = sum(1 for ft in overlays_gj["features"] if not ft["properties"].get("name"))
    assert unnamed_ov == 0, f"Expected 0 unnamed overlays after P1 cleanup, got {unnamed_ov}"
    assert len(re_data["neighborhoods"]) == 39, "Expected 39 real estate neighborhoods"

    # Honest cartography & enriched completeness checks
    null_cagr = sum(1 for c in communes_all if c["cagr"] is None)
    unbanked = sum(1 for c in communes_all if c["unbanked"] is True)
    assert null_cagr == 0, f"Expected 0 null CAGR communes after RGPH 2014 enrichment, got {null_cagr}"
    assert unbanked == sum(1 for c in communes_all if c["branches"] == 0), "Unbanked flag mismatch"
    assert (SITE / ".nojekyll").is_file(), "Missing site/.nojekyll for GitHub Pages"

    print(
        f"[PASS] Data contracts verified: {n_branches} branches ({awb_count} AWB), 69/69 communes "
        f"(69/69 CAGR, {unbanked} unbanked), {grid['n']} grid cells (69/69 communes), "
        f"{expected_ov} named overlays (0 unnamed), {total_bytes/1024:.1f} KB total"
    )


def main() -> None:
    verify_vendor_hashes()
    verify_data_contracts()
    print("[OK] All site verification checks passed.")


if __name__ == "__main__":
    main()
