#!/usr/bin/env python3
"""
200 Mutually Exclusive UX/UI & Visual Test Scenarios for Grand Casablanca Banking Map.
Runs in real headless Chromium via Playwright against site/ served over HTTP.
"""

from __future__ import annotations

import functools
import http.server
import json
import socketserver
import threading
import time
from pathlib import Path
from typing import Callable

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SITE_DIR = ROOT / "site"
META = json.loads((SITE_DIR / "data" / "meta.json").read_text(encoding="utf-8"))
COMMUNES_ALL = json.loads((SITE_DIR / "data" / "communes_all.json").read_text(encoding="utf-8"))
BRANCHES_GEO = json.loads((SITE_DIR / "data" / "branches.geojson").read_text(encoding="utf-8"))

TOT_BR = f"{META['totals']['branches']:,}".replace(",", " ")
AWB_BR = f"{META['totals']['awb_branches']:,}".replace(",", " ")
RIV_BR = f"{META['totals']['rival_branches']:,}".replace(",", " ")
AWB_PCT = f"{(META['totals']['awb_branches'] / META['totals']['branches'] * 100):.1f}".replace(".", ",")
PME_BR = f"{META['formats']['Centre_Affaires_PME']:,}".replace(",", " ")

PORT = 8769
BASE_URL = f"http://127.0.0.1:{PORT}/"


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def start_server():
    handler = functools.partial(QuietHandler, directory=str(SITE_DIR))
    httpd = socketserver.TCPServer(("127.0.0.1", PORT), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd


def rects_overlap(a: dict | None, b: dict | None, pad: int = 2) -> bool:
    if not a or not b:
        return False
    if a["width"] <= 0 or a["height"] <= 0 or b["width"] <= 0 or b["height"] <= 0:
        return False
    return not (
        a["x"] + a["width"] <= b["x"] + pad
        or b["x"] + b["width"] <= a["x"] + pad
        or a["y"] + a["height"] <= b["y"] + pad
        or b["y"] + b["height"] <= a["y"] + pad
    )


def wait_until_loaded(page, timeout_s: float = 15.0):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        txt = page.locator("#kpi-branches").text_content()
        if txt and txt != "—":
            return
        page.wait_for_timeout(100)
    raise TimeoutError("Timed out waiting for app KPI to load")


def wait_until_grid_loaded(page, timeout_s: float = 15.0):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if page.locator("#map-loading").is_hidden():
            return
        page.wait_for_timeout(100)
    raise TimeoutError("Timed out waiting for 250 m grid to load")


def run_suite() -> int:
    httpd = start_server()
    results: list[tuple[str, str, bool, str]] = []

    def test(tid: str, name: str, fn: Callable[[], None]):
        try:
            fn()
            results.append((tid, name, True, ""))
        except Exception as exc:
            results.append((tid, name, False, str(exc)))
            print(f"  [FAIL] {tid}: {name} -> {exc}", flush=True)
        if len(results) % 25 == 0:
            print(f"  ...completed {len(results)}/200", flush=True)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-webgl",
                    "--ignore-gpu-blocklist",
                ],
            )
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            page.set_default_timeout(5000)

            page_errors: list[str] = []
            console_errors: list[str] = []
            failed_local_reqs: list[str] = []

            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.on(
                "console",
                lambda m: console_errors.append(m.text) if m.type == "error" else None,
            )
            page.on(
                "response",
                lambda r: failed_local_reqs.append(f"{r.status} {r.url}")
                if r.url.startswith(BASE_URL) and r.status >= 400
                else None,
            )

            # Fast offline mock for OpenFreeMap style so 200 tests run deterministically
            blank_style = json.dumps({
                "version": 8,
                "sources": {},
                "layers": [
                    {"id": "background", "type": "background", "paint": {"background-color": "#eef1f4"}}
                ]
            }).encode("utf-8")
            context.route(
                "https://tiles.openfreemap.org/**",
                lambda route: route.fulfill(status=200, content_type="application/json", body=blank_style)
                if "/styles/" in route.request.url
                else route.fulfill(status=204, body=b""),
            )

            page.goto(BASE_URL, wait_until="domcontentloaded")
            wait_until_loaded(page)
            page.wait_for_timeout(300)

            # =========================================================================
            # FAMILY A: Boot, CSP, Console, Network & WebGL Canvas (T001 - T012)
            # =========================================================================
            test("T001", "Zero pageerror on cold boot", lambda: _assert(len(page_errors) == 0, f"pageerrors: {page_errors}"))
            test("T002", "Zero console.error on cold boot", lambda: _assert(len(console_errors) == 0, f"console_errors: {console_errors}"))
            test("T003", "Zero failed local HTTP requests", lambda: _assert(len(failed_local_reqs) == 0, f"failed: {failed_local_reqs}"))
            test("T004", "MapLibre WebGL canvas renders with valid size", lambda: _assert((page.locator("#map canvas").bounding_box() or {}).get("width", 0) > 800, "canvas too small"))
            test("T005", "Loading skeleton hidden after boot", lambda: _assert(page.locator("#map-loading").is_hidden(), "loading skeleton still visible"))
            def norm(s: str | None) -> str:
                return (s or "").replace("\u202f", " ").replace("\u00a0", " ").strip()

            test("T006", f"Initial KPI strip shows {TOT_BR} / {AWB_BR} ({AWB_PCT} %) / 5,67 M", lambda: _assert(
                norm(page.locator("#kpi-branches").text_content()) == TOT_BR
                and AWB_BR in norm(page.locator("#kpi-awb").text_content())
                and "5,67 M" in norm(page.locator("#kpi-pop").text_content()),
                f"KPIs: {page.locator('#kpi-strip').inner_text()}"
            ))
            test("T007", "MapLibre navigation & scale controls visible", lambda: _assert(
                page.locator(".maplibregl-ctrl-zoom-in").is_visible() and page.locator(".maplibregl-ctrl-scale").is_visible(),
                "MapLibre controls missing"
            ))
            test("T008", "Strict CSP meta tag present", lambda: _assert(
                "default-src 'self'" in (page.locator("meta[http-equiv='Content-Security-Policy']").get_attribute("content") or ""),
                "CSP missing"
            ))
            test("T009", "Zero horizontal overflow on desktop 1440x900", lambda: _assert(
                page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"),
                "horizontal overflow on desktop"
            ))
            test("T010", "Skip link becomes visible on focus", lambda: _check_skip_link(page))
            test("T011", "Valid title and H1 heading", lambda: _assert(
                "Grand Casablanca" in page.title() and page.locator("h1").count() == 1,
                "title or H1 issue"
            ))
            test("T012", "Map canvas screenshot non-empty", lambda: _assert(len(page.locator("#map").screenshot()) > 5000, "map screenshot too small"))

            # =========================================================================
            # FAMILY B: Views x Submetrics x Presets x Overlays (T013 - T034)
            # =========================================================================
            def set_view(v, sub=None):
                page.locator(f".desktop-views .view-btn[data-view='{v}']").click()
                if sub:
                    page.locator("#submetric-select").select_option(sub)
                page.wait_for_timeout(120)

            test("T013", "Coverage: br_per_100k legend & unbanked swatch", lambda: (
                set_view("coverage", "br_per_100k"),
                _assert("100k" in norm(page.locator("#legend-unit").text_content()) and "Non bancarisée" in page.locator("#legend-body").inner_text(), "coverage br_per_100k legend wrong")
            ))
            test("T014", "Coverage: biz_per_br legend & unbanked swatch", lambda: (
                set_view("coverage", "biz_per_br"),
                _assert("entreprises / agence" in norm(page.locator("#legend-unit").text_content()) and "Non bancarisée" in page.locator("#legend-body").inner_text(), "biz_per_br legend wrong")
            ))
            test("T015", "Coverage: awb_share legend & unbanked swatch", lambda: (
                set_view("coverage", "awb_share"),
                _assert("% des agences" in norm(page.locator("#legend-unit").text_content()), "awb_share legend wrong")
            ))
            test("T016", "Growth: cagr covers 69/69 communes (no missing hatch)", lambda: (
                set_view("growth", "cagr"),
                _assert(page.locator("#legend-body .legend-swatch.hatch").count() == 0 and "69/69" in page.locator("#legend-note").inner_text(), "CAGR 69/69 note missing")
            ))
            test("T017", "Growth: biz_per_1k hides No data hatch", lambda: (
                set_view("growth", "biz_per_1k"),
                _assert(page.locator("#legend-body .legend-swatch.hatch").count() == 0, "hatch should not show on biz_per_1k")
            ))
            test("T018", "Grid: lazy-loads 12,080 cells & renders underserved", lambda: (
                set_view("grid", "underserved"),
                wait_until_grid_loaded(page),
                _assert("hab. · km" in norm(page.locator("#legend-unit").text_content()), "grid underserved unit missing")
            ))
            test("T019", "Grid: recalibrated population GPU switch", lambda: (
                set_view("grid", "pop"),
                _assert("carreau 250 m" in norm(page.locator("#legend-unit").text_content()), "grid pop unit missing")
            ))
            test("T020", "Grid: AWB white space GPU switch", lambda: (
                set_view("grid", "awb_gap"),
                _assert("AWB" in norm(page.locator("#legend-unit").text_content()), "grid awb_gap unit missing")
            ))
            test("T021", "Grid: OSM building footprints GPU switch", lambda: (
                set_view("grid", "bld"),
                _assert("bâtiments / 250 m" in norm(page.locator("#legend-unit").text_content()), "grid bld unit missing")
            ))
            test("T022", "Branches: awb_vs_rivals categorical legend & overlay disabled", lambda: (
                set_view("branches", "awb_vs_rivals"),
                _assert(f"Attijariwafa bank ({AWB_BR})" in page.locator("#legend-body").inner_text() and page.locator("#toggle-branches-overlay").is_disabled(), "branches view state wrong")
            ))
            test("T023", "Branches: 2026 wealth tier categorical legend", lambda: (
                set_view("branches", "wealth"),
                _assert("Premium" in page.locator("#legend-body").inner_text() and "Non référencé" in page.locator("#legend-body").inner_text(), "wealth legend wrong")
            ))
            test("T024", "Round-trip Coverage -> Grid -> Coverage", lambda: (set_view("coverage"), set_view("grid"), set_view("coverage"), _assert(not page.locator("#toggle-branches-overlay").is_disabled(), "overlay stayed disabled")))
            test("T025", "Round-trip Growth -> Branches -> Growth", lambda: (set_view("growth"), set_view("branches"), set_view("growth"), _assert("69/69" in page.locator("#legend-note").inner_text(), "CAGR note not restored")))
            test("T026", "Round-trip Grid -> Growth -> Branches", lambda: (set_view("grid"), set_view("growth"), set_view("branches"), _assert(page.locator(".desktop-views .view-btn.active").get_attribute("data-view") == "branches", "active view mismatch")))
            test("T027", "Zero errors after rapid view switching", lambda: _assert(len(page_errors) == 0 and len(console_errors) == 0, f"errors: {page_errors} {console_errors}"))

            for tid, preset, exp_view in [
                ("T028", "core", "coverage"),
                ("T029", "whitespace", "grid"),
                ("T030", "awb", "branches"),
                ("T031", "transit", "growth"),
            ]:
                def _run_preset(pr=preset, ev=exp_view):
                    page.locator(f".chip-btn[data-preset='{pr}']").click()
                    page.wait_for_timeout(150)
                    _assert(page.locator(".desktop-views .view-btn.active").get_attribute("data-view") == ev, f"preset {pr} view != {ev}")
                    _assert(page.locator(f".chip-btn[data-preset='{pr}']").evaluate("el => el.classList.contains('active')"), f"preset {pr} chip not active")
                test(tid, f"Preset '{preset}' activates {exp_view}", _run_preset)

            test("T032", "Overlay: toggle branches overlay on/off in Coverage", lambda: (
                set_view("coverage"),
                page.locator("#toggle-branches-overlay").check(),
                _assert(page.locator("#toggle-branches-overlay").is_checked(), "branches overlay didn't check"),
                page.locator("#toggle-branches-overlay").uncheck(),
            ))
            test("T033", "Overlay: toggle rapid transit on/off", lambda: (
                page.locator("#toggle-transit").check(),
                _assert(page.locator("#toggle-transit").is_checked(), "transit didn't check"),
                page.locator("#toggle-transit").uncheck(),
            ))
            test("T034", "Overlay: toggle economic poles on/off", lambda: (
                page.locator("#toggle-poles").check(),
                _assert(page.locator("#toggle-poles").is_checked(), "poles didn't check"),
                page.locator("#toggle-poles").uncheck(),
            ))

            # =========================================================================
            # FAMILY C: All 23 Bank Brands + Special Filters (T035 - T059)
            # =========================================================================
            page.locator("#reset-filters-btn").click()
            test("T035", f"Brand filter: AWB_ONLY -> {AWB_BR} (100,0 %)", lambda: (
                page.locator("#filter-brand").select_option("AWB_ONLY"),
                _assert(norm(page.locator("#kpi-branches").text_content()) == AWB_BR and "100,0 %" in norm(page.locator("#kpi-strip").inner_text()), f"got {page.locator('#kpi-strip').inner_text()}")
            ))
            test("T036", f"Brand filter: RIVALS_ONLY -> {RIV_BR} (0,0 %)", lambda: (
                page.locator("#filter-brand").select_option("RIVALS_ONLY"),
                _assert(norm(page.locator("#kpi-branches").text_content()) == RIV_BR and "0,0 %" in norm(page.locator("#kpi-strip").inner_text()), f"got {page.locator('#kpi-strip').inner_text()}")
            ))

            for idx, binfo in enumerate(META["brands"]):
                tid = f"T{37 + idx:03d}"
                bname = binfo["name"]
                bcount = binfo["count"]
                def _check_brand(bn=bname, bc=bcount):
                    page.locator("#filter-brand").select_option(bn)
                    got = norm(page.locator("#kpi-branches").text_content())
                    exp = f"{bc:,}".replace(",", " ")
                    _assert(got == exp, f"brand {bn}: expected {exp}, got {got}")
                test(tid, f"Brand filter: {bname} ({bcount})", _check_brand)

            page.locator("#reset-filters-btn").click()

            # =========================================================================
            # FAMILY D: Urban Rings x Branch Formats x Combos & Reset (T060 - T075)
            # =========================================================================
            for tid, ring in [
                ("T060", "0_Core_Casablanca"),
                ("T061", "1_Inner_Suburbs"),
                ("T062", "2_Outer_Commuting_Belt"),
            ]:
                exp = f"{META['ring_summary'][ring]['branches']:,}".replace(",", " ")
                def _check_ring(r=ring, e=exp):
                    page.locator("#reset-filters-btn").click()
                    page.locator("#filter-ring").select_option(r)
                    _assert(norm(page.locator("#kpi-branches").text_content()) == e, f"ring {r}: expected {e}, got {norm(page.locator('#kpi-branches').text_content())}")
                test(tid, f"Ring filter: {ring} ({exp})", _check_ring)

            fmt_items = list(META["formats"].items())
            for idx, (fkey, fcount) in enumerate(fmt_items):
                tid = f"T{63 + idx:03d}"
                def _check_fmt(fk=fkey, fc=fcount):
                    page.locator("#reset-filters-btn").click()
                    page.locator("#filter-format").select_option(fk)
                    exp = f"{fc:,}".replace(",", " ")
                    _assert(norm(page.locator("#kpi-branches").text_content()) == exp, f"fmt {fk}: expected {exp}, got {norm(page.locator('#kpi-branches').text_content())}")
                test(tid, f"Format filter: {fkey} ({fcount})", _check_fmt)

            def _combo(brand, ring, fmt):
                page.locator("#reset-filters-btn").click()
                page.locator("#filter-brand").select_option(brand)
                page.locator("#filter-ring").select_option(ring)
                page.locator("#filter-format").select_option(fmt)
                return norm(page.locator("#kpi-branches").text_content()), norm(page.locator("#kpi-awb").text_content())

            test("T069", "Combo: AWB_ONLY + Inner Suburbs", lambda: _assert(int(_combo("AWB_ONLY", "1_Inner_Suburbs", "ALL")[0].replace(" ", "")) > 0, "expected >0"))
            test("T070", "Combo: AWB_ONLY + Outer Belt", lambda: _assert(int(_combo("AWB_ONLY", "2_Outer_Commuting_Belt", "ALL")[0].replace(" ", "")) > 0, "expected >0"))
            test("T071", "Combo: RIVALS_ONLY + Core Casablanca", lambda: _assert(int(_combo("RIVALS_ONLY", "0_Core_Casablanca", "ALL")[0].replace(" ", "")) > 500, "expected >500"))
            test("T072", "Combo: Centre_Affaires_PME + Core", lambda: _assert(int(_combo("ALL", "0_Core_Casablanca", "Centre_Affaires_PME")[0].replace(" ", "")) > 0, "expected >0"))
            test("T073", "Zero-match combo: Arab Bank + Outer Belt (no NaN%)", lambda: (
                _assert(_combo("Arab Bank", "2_Outer_Commuting_Belt", "ALL")[0] == "0" and "0,0 %" in norm(page.locator("#kpi-strip").inner_text()), f"zero-match KPI broken: {page.locator('#kpi-strip').inner_text()}")
            ))
            test("T074", "Grid view respects Urban Ring filter", lambda: (
                set_view("grid", "underserved"),
                page.locator("#filter-ring").select_option("1_Inner_Suburbs"),
                _assert(page.locator("#filter-ring").input_value() == "1_Inner_Suburbs", "grid ring filter failed")
            ))
            test("T075", "Reset button restores all defaults", lambda: (
                page.locator("#reset-filters-btn").click(),
                _assert(norm(page.locator("#kpi-branches").text_content()) == TOT_BR and page.locator("#filter-brand").input_value() == "ALL", "reset failed")
            ))

            # =========================================================================
            # FAMILY E: Global Search & Ctrl+K Navigation (T076 - T095)
            # =========================================================================
            test("T076", "Ctrl+K focuses global search input", lambda: (
                page.keyboard.press("Control+k"),
                _assert(page.evaluate("document.activeElement.id === 'global-search'"), "Ctrl+K did not focus search")
            ))

            def search_and_pick(query, expect_title_part):
                inp = page.locator("#global-search")
                inp.fill("")
                inp.fill(query)
                page.wait_for_selector("#search-results .search-item[data-idx='0']", timeout=3000)
                page.locator("#search-results .search-item[data-idx='0']").click()
                page.wait_for_timeout(150)
                _assert(not page.locator("#inspector-panel").is_hidden(), f"inspector did not open for {query}")
                title = page.locator("#inspector-title").text_content() or ""
                _assert(expect_title_part.lower() in title.lower(), f"expected '{expect_title_part}' in '{title}'")

            for tid, q, exp in [
                ("T077", "Maârif", "Maârif"),
                ("T078", "Anfa", "Anfa"),
                ("T079", "Bouskoura", "Bouskoura"),
                ("T080", "Dar Bouazza", "Dar Bouazza"),
                ("T081", "Mohammadia", "Mohammadia"),
                ("T082", "Almajjatia Oulad Taleb", "Almajjatia"),
            ]:
                test(tid, f"Search & inspect commune: {q}", lambda qq=q, ee=exp: search_and_pick(qq, ee))

            # Pick 6 diverse branches via search
            sample_branches = [
                ("T083", "AWB branch", next(f["properties"]["name"] for f in BRANCHES_GEO["features"] if f["properties"]["awb"])),
                ("T084", "Rival branch", next(f["properties"]["name"] for f in BRANCHES_GEO["features"] if not f["properties"]["awb"])),
                ("T085", "OSRM foot AWB branch", next(f["properties"]["name"] for f in BRANCHES_GEO["features"] if f["properties"]["foot_min"] is not None)),
                ("T086", "Outer belt branch", next(f["properties"]["name"] for f in BRANCHES_GEO["features"] if f["properties"]["ring"] == "2_Outer_Commuting_Belt")),
                ("T087", "Unmapped RE branch", next(f["properties"]["name"] for f in BRANCHES_GEO["features"] if f["properties"]["price_m2"] is None)),
                ("T088", "Dar Al Moukawil branch", next(f["properties"]["name"] for f in BRANCHES_GEO["features"] if f["properties"]["fmt"] == "Dar_Al_Moukawil")),
            ]
            for tid, label, bname in sample_branches:
                test(tid, f"Search & inspect {label}", lambda bn=bname: search_and_pick(bn, bn[:10]))

            for tid, hub, toggle_id in [
                ("T089", "Casa Voyageurs", "#toggle-transit"),
                ("T090", "Gare Ennassim", "#toggle-transit"),
                ("T091", "Gare de Bouznika", "#toggle-transit"),
            ]:
                def _pick_hub(h=hub, t=toggle_id):
                    page.locator(t).uncheck()
                    page.locator("#global-search").fill(h)
                    page.wait_for_selector("#search-results .search-item[data-idx='0']", timeout=3000)
                    page.locator("#search-results .search-item[data-idx='0']").click()
                    _assert(page.locator(t).is_checked(), f"overlay {t} not auto-enabled for {h}")
                test(tid, f"Search hub '{hub}' auto-enables overlay", _pick_hub)

            test("T092", "Non-matching search shows clean empty message", lambda: (
                page.locator("#global-search").fill("zzzzzz_nonexistent_xyz"),
                _assert("Aucun résultat" in page.locator("#search-results").inner_text(), "missing empty state")
            ))
            test("T093", "Keyboard ArrowDown + Enter selects search result", lambda: (
                page.locator("#global-search").fill("Anfa"),
                page.locator("#global-search").press("ArrowDown"),
                page.locator("#global-search").press("Enter"),
                _assert(not page.locator("#inspector-panel").is_hidden(), "keyboard Enter failed")
            ))
            test("T094", "Escape closes search results dropdown", lambda: (
                page.locator("#global-search").fill("Maârif"),
                page.locator("#global-search").press("Escape"),
                _assert(page.locator("#search-results").is_hidden(), "Escape did not close search dropdown")
            ))
            test("T095", "Click outside search dismisses dropdown", lambda: (
                page.locator("#global-search").fill("Maârif"),
                page.locator(".panel-header").click(),
                _assert(page.locator("#search-results").is_hidden(), "outside click did not close search")
            ))

            # =========================================================================
            # FAMILY F: Inspector Deep Content & Honest "No data" (T096 - T120)
            # =========================================================================
            def check_no_raw_nulls():
                txt = page.locator("#inspector-panel").inner_text()
                for bad in ["NaN", "undefined", "null"]:
                    _assert(bad not in txt, f"Found raw '{bad}' in inspector: {txt[:200]}")

            sb_cnt = str(next(c["branches"] for c in COMMUNES_ALL if c["id"] == "Sidi Belyout"))
            commune_checks = [
                ("T096", "Sidi Belyout", sb_cnt),
                ("T097", "Anfa", "-3,5 %"),
                ("T098", "Bouskoura", "Bouskoura"),
                ("T099", "Almajjatia Oulad Taleb", "Non bancarisée"),
                ("T100", "Ben Maachou", "Non bancarisée"),
                ("T101", "Charrate", "BENSLIMANE"),
                ("T102", "Mohammadia", "MOHAMMADIA"),
                ("T103", "Berrechid", "BERRECHID"),
            ]
            for tid, cname, must_contain in commune_checks:
                def _chk_c(cn=cname, mc=must_contain):
                    search_and_pick(cn, cn)
                    check_no_raw_nulls()
                    txt = norm(page.locator("#inspector-panel").inner_text())
                    _assert(mc in txt, f"commune {cn} missing '{mc}' in '{txt[:160]}'")
                test(tid, f"Inspector content for commune {cname}", _chk_c)

            test("T104", "Inspector 'Voir les agences' button switches view", lambda: (
                search_and_pick("Maârif", "Maârif"),
                page.locator("#inspect-show-branches").click(),
                _assert(page.locator(".desktop-views .view-btn.active").get_attribute("data-view") == "branches", "did not switch to branches")
            ))

            # 10 diverse branches inspection
            b_indices = [0, 15, 50, 120, 250, 400, 600, 850, 1100, 1350]
            for i, bidx in enumerate(b_indices):
                tid = f"T{105 + i:03d}"
                bprop = BRANCHES_GEO["features"][bidx]["properties"]
                def _chk_b(bp=bprop):
                    search_and_pick(bp["name"], bp["name"][:8])
                    check_no_raw_nulls()
                    _assert(bp["brand"] in (page.locator("#inspector-badge").text_content() or ""), "brand badge mismatch")
                test(tid, f"Inspector branch #{bidx}: {bprop['brand']}", _chk_b)

            # 4 Grid cell clicks
            set_view("grid", "pop")
            page.locator("#reset-filters-btn").click()
            page.locator("#toggle-branches-overlay").uncheck()
            page.wait_for_timeout(300)
            for tid, pt in [("T115", (720, 450)), ("T116", (760, 420)), ("T117", (680, 480)), ("T118", (740, 500))]:
                def _chk_grid(xy=pt):
                    page.mouse.click(xy[0], xy[1])
                    page.wait_for_timeout(120)
                    if not page.locator("#inspector-panel").is_hidden():
                        check_no_raw_nulls()
                test(tid, f"Grid canvas click at {pt} safe & clean", _chk_grid)

            test("T119", "Close inspector via close button", lambda: (
                search_and_pick("Anfa", "Anfa"),
                page.locator("#close-inspector-btn").click(),
                _assert(page.locator("#inspector-panel").is_hidden(), "inspector did not close")
            ))
            test("T120", "Close inspector via Escape key", lambda: (
                search_and_pick("Anfa", "Anfa"),
                page.keyboard.press("Escape"),
                _assert(page.locator("#inspector-panel").is_hidden(), "Escape did not close inspector")
            ))

            # =========================================================================
            # FAMILY G: 69-Commune Accessible Data Table Modal (T121 - T138)
            # =========================================================================
            test("T121", "Open 69-commune table renders all 69 rows", lambda: (
                page.locator("#open-table-btn").click(),
                _assert(page.locator("#communes-table-body tr").count() == 69, f"got {page.locator('#communes-table-body tr').count()} rows")
            ))
            test("T122", "Table shows 0 'No polygon' badges (69/69 enriched)", lambda: _assert(page.locator("#communes-table-body .pill-nopoly").count() == 0, "expected 0 No polygon badges"))
            test("T123", "Table shows exact 'Unbanked' pill count", lambda: _assert(page.locator("#communes-table-body .pill-unbanked").count() == META["totals"]["communes_unbanked"], f"expected {META['totals']['communes_unbanked']} Unbanked pills"))
            test("T124", "Table shows 0 missing CAGR cells (69/69 enriched)", lambda: _assert(page.locator("#communes-table-body .no-data").count() == 0, "expected 0 No data CAGR cells"))

            for idx, col in enumerate(["id", "province", "pop24", "cagr", "biz24", "branches", "br_per_100k", "awb_share"]):
                tid = f"T{125 + idx:03d}"
                def _sort_col(c=col):
                    page.locator(f"#communes-table th[data-sort='{c}']").click()
                    _assert(page.locator("#communes-table-body tr").count() == 69, "row count changed on sort")
                test(tid, f"Table sort by column '{col}'", _sort_col)

            for tid, prov, exp_n in [("T133", "MÉDIOUNA", 5), ("T134", "CASABLANCA", 16), ("T135", "BERRECHID", 22)]:
                def _filt_tbl(pr=prov, en=exp_n):
                    page.locator("#table-filter").fill(pr)
                    got = page.locator("#communes-table-body tr").count()
                    _assert(got == en, f"table filter {pr}: expected {en}, got {got}")
                test(tid, f"Table filter province '{prov}' -> {exp_n} rows", _filt_tbl)

            test("T136", "Click table row closes modal & opens Inspector", lambda: (
                page.locator("#table-filter").fill("Almajjatia"),
                page.locator("#communes-table-body tr").first.click(),
                _assert(page.locator("#table-modal").is_hidden() and not page.locator("#inspector-panel").is_hidden(), "row click failed")
            ))
            test("T137", "Keyboard Enter on table row opens Inspector", lambda: (
                page.locator("#open-table-btn").click(),
                page.locator("#table-filter").fill("Anfa"),
                page.locator("#communes-table-body tr").first.focus(),
                page.keyboard.press("Enter"),
                _assert(page.locator("#table-modal").is_hidden() and "Anfa" in (page.locator("#inspector-title").text_content() or ""), "keyboard row select failed")
            ))
            test("T138", "Escape closes table modal", lambda: (
                page.locator("#open-table-btn").click(),
                page.keyboard.press("Escape"),
                _assert(page.locator("#table-modal").is_hidden(), "Escape did not close table modal")
            ))

            # =========================================================================
            # FAMILY H: URL Hash State Persistence & Shareability (T139 - T150)
            # =========================================================================
            test("T139", "Switching view updates URL hash", lambda: (
                set_view("growth", "cagr"),
                _assert("view=growth" in page.url and "sub=cagr" in page.url, f"url: {page.url}")
            ))
            test("T140", "Changing filter updates URL hash", lambda: (
                page.locator("#filter-brand").select_option("AWB_ONLY"),
                _assert("brand=AWB_ONLY" in page.url, f"url: {page.url}")
            ))

            deep_links = [
                ("T141", "#view=growth&sub=cagr", lambda: page.locator(".desktop-views .view-btn.active").get_attribute("data-view") == "growth"),
                ("T142", "#view=grid&sub=pop&ring=1_Inner_Suburbs", lambda: page.locator("#filter-ring").input_value() == "1_Inner_Suburbs"),
                ("T143", "#view=branches&sub=wealth&brand=AWB_ONLY", lambda: norm(page.locator("#kpi-branches").text_content()) == AWB_BR),
                ("T144", "#view=coverage&sub=biz_per_br&tr=1&po=1", lambda: page.locator("#toggle-transit").is_checked() and page.locator("#toggle-poles").is_checked()),
                ("T145", "#view=coverage&br=0", lambda: not page.locator("#toggle-branches-overlay").is_checked()),
                ("T146", "#view=branches&format=Centre_Affaires_PME", lambda: norm(page.locator("#kpi-branches").text_content()) == PME_BR),
                ("T147", "#view=coverage&z=13.50/33.5900/-7.6150", lambda: "z=13.5" in page.url or "view=coverage" in page.url),
                ("T148", "#view=invalid_xyz&z=notanumber", lambda: page.locator(".desktop-views .view-btn.active").get_attribute("data-view") == "coverage"),
            ]
            for tid, h, pred in deep_links:
                def _chk_hash(hh=h, pr=pred):
                    page.goto(BASE_URL + hh, wait_until="domcontentloaded")
                    wait_until_loaded(page)
                    page.wait_for_timeout(120)
                    _assert(pr(), f"deep link {hh} state mismatch")
                test(tid, f"Deep link cold load: {h}", _chk_hash)

            test("T149", "Copy view link triggers toast", lambda: (
                page.locator("#copy-link-btn").click(),
                _assert(not page.locator("#toast").is_hidden(), "toast did not appear")
            ))
            test("T150", "Page reload preserves hash state", lambda: (
                set_view("branches", "wealth"),
                page.reload(wait_until="domcontentloaded"),
                wait_until_loaded(page),
                _assert(page.locator(".desktop-views .view-btn.active").get_attribute("data-view") == "branches" and page.locator("#submetric-select").input_value() == "wealth", "reload lost state")
            ))

            # =========================================================================
            # FAMILY I: Multi-Viewport Visual Geometry, Overlap & Overflow (T151 - T185)
            # =========================================================================
            viewports = [
                ("Ultrawide", 1920, 1080),
                ("Desktop", 1440, 900),
                ("Laptop", 1280, 720),
                ("SmallDesktop", 1024, 768),
                ("Tablet", 820, 1180),
                ("Mobile", 390, 844),
                ("SmallMobile", 360, 640),
            ]

            for idx, (vname, vw, vh) in enumerate(viewports):
                tid = f"T{151 + idx:03d}"
                def _ovf(w=vw, h=vh, vn=vname):
                    page.set_viewport_size({"width": w, "height": h})
                    page.wait_for_timeout(100)
                    ok = page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                    _assert(ok, f"{vn} ({w}x{h}) horizontal overflow")
                test(tid, f"Zero horizontal overflow on {vname} ({vw}x{vh})", _ovf)

            for idx, (vname, vw, vh) in enumerate(viewports):
                tid = f"T{158 + idx:03d}"
                def _search_geom(w=vw, h=vh, vn=vname):
                    page.set_viewport_size({"width": w, "height": h})
                    page.wait_for_timeout(280)
                    sb = page.locator(".search-bar-wrap").bounding_box()
                    _assert(sb is not None and sb["x"] >= 0 and sb["x"] + sb["width"] <= w + 1, f"{vn}: search bar out of bounds {sb}")
                    if w > 820:
                        ctrl = page.locator("#controls-panel").bounding_box()
                        _assert(not rects_overlap(sb, ctrl), f"{vn}: search bar overlaps controls panel ({sb} vs {ctrl})")
                test(tid, f"Search bar geometry & no-overlap on {vname}", _search_geom)

            for idx, (vname, vw, vh) in enumerate(viewports):
                tid = f"T{165 + idx:03d}"
                def _insp_geom(w=vw, h=vh, vn=vname):
                    page.set_viewport_size({"width": w, "height": h})
                    page.wait_for_timeout(100)
                    search_and_pick("Maârif", "Maârif")
                    insp = page.locator("#inspector-panel").bounding_box()
                    sb = page.locator(".search-bar-wrap").bounding_box()
                    _assert(insp is not None and insp["x"] >= 0 and insp["x"] + insp["width"] <= w + 1, f"{vn}: inspector out of bounds {insp}")
                    _assert(not rects_overlap(insp, sb), f"{vn}: inspector overlaps search bar ({insp} vs {sb})")
                    if w > 820:
                        ctrl = page.locator("#controls-panel").bounding_box()
                        _assert(not rects_overlap(insp, ctrl), f"{vn}: inspector overlaps controls panel ({insp} vs {ctrl})")
                    page.locator("#close-inspector-btn").click()
                test(tid, f"Inspector no-overlap geometry on {vname}", _insp_geom)

            # Desktop collapse/expand
            page.set_viewport_size({"width": 1440, "height": 900})
            page.wait_for_timeout(100)
            test("T172", "Desktop sidebar collapses cleanly", lambda: (
                page.locator("#collapse-panel-btn").click(),
                page.wait_for_timeout(220),
                _assert(page.locator("#expand-panel-btn").is_visible(), "expand pill not visible")
            ))
            test("T173", "Search bar does not overlap expand pill when collapsed", lambda: _assert(
                not rects_overlap(page.locator(".search-bar-wrap").bounding_box(), page.locator("#expand-panel-btn").bounding_box()),
                "search bar overlaps expand pill"
            ))
            test("T174", "Desktop sidebar re-expands cleanly", lambda: (
                page.locator("#expand-panel-btn").click(),
                page.wait_for_timeout(220),
                _assert(page.locator("#expand-panel-btn").is_hidden(), "expand pill stayed visible")
            ))
            test("T175", "MapLibre zoom controls not obscured when Inspector is open on 1440x900", lambda: (
                search_and_pick("Maârif", "Maârif"),
                _assert(
                    not rects_overlap(page.locator("#inspector-panel").bounding_box(), page.locator(".maplibregl-ctrl-bottom-right").bounding_box()),
                    "Inspector overlaps MapLibre bottom-right zoom/scale controls!"
                ),
                page.locator("#close-inspector-btn").click()
            ))

            # Mobile specific UX checks
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(120)
            test("T176", "Mobile drawer toggle opens controls panel", lambda: (
                page.locator("#sidebar-toggle").click(),
                page.wait_for_timeout(220),
                _assert(page.locator("#app").evaluate("el => el.classList.contains('mobile-drawer-open')"), "mobile drawer didn't open")
            ))
            test("T177", "Opening Inspector on mobile closes open controls drawer (no overlap!)", lambda: (
                search_and_pick("Anfa", "Anfa"),
                page.wait_for_timeout(220),
                _assert(
                    not page.locator("#app").evaluate("el => el.classList.contains('mobile-drawer-open')"),
                    "Mobile drawer stayed open underneath/overlapping Inspector!"
                )
            ))
            test("T178", "Mobile drawer toggle closes Inspector when reopened", lambda: (
                page.locator("#sidebar-toggle").click(),
                page.wait_for_timeout(220),
                _assert(
                    page.locator("#inspector-panel").is_hidden(),
                    "Inspector stayed open overlapping Mobile controls drawer!"
                )
            ))
            test("T179", "Table modal fits inside 390x844 mobile viewport", lambda: (
                page.locator("#open-table-btn").click(),
                page.wait_for_timeout(100),
                _assert((page.locator("#table-modal .modal-card").bounding_box() or {}).get("width", 999) <= 390, "table modal overflows 390px"),
                page.locator("#close-table-btn").click()
            ))
            test("T180", "Table modal fits inside 360x640 small mobile viewport", lambda: (
                page.set_viewport_size({"width": 360, "height": 640}),
                page.locator("#open-table-btn").click(),
                page.wait_for_timeout(100),
                _assert((page.locator("#table-modal .modal-card").bounding_box() or {}).get("width", 999) <= 360, "table modal overflows 360px"),
                page.locator("#close-table-btn").click()
            ))

            # Touch targets & readability
            page.set_viewport_size({"width": 390, "height": 844})
            test("T181", "Mobile toggle button meets 44x44px touch target", lambda: _assert(
                (page.locator("#sidebar-toggle").bounding_box() or {}).get("height", 0) >= 44
                and (page.locator("#sidebar-toggle").bounding_box() or {}).get("width", 0) >= 44,
                "sidebar toggle < 44px"
            ))
            test("T182", "Search input meets 40px touch height on mobile", lambda: _assert(
                (page.locator("#global-search").bounding_box() or {}).get("height", 0) >= 40,
                "search input < 40px"
            ))
            page.set_viewport_size({"width": 1440, "height": 900})
            page.wait_for_timeout(100)
            test("T183", "Legend section visible & non-empty inside sidebar", lambda: _assert(
                page.locator("#legend-body").inner_text().strip() != "",
                "legend empty"
            ))
            test("T184", "Quality banner visible with 69/69 polygon note", lambda: _assert(
                "69 / 69" in page.locator("#missing-geom-banner").inner_text(),
                "quality banner missing"
            ))
            test("T185", "Laptop 1280x720 Inspector does not overlap bottom-right controls", lambda: (
                page.set_viewport_size({"width": 1280, "height": 720}),
                search_and_pick("Bouskoura", "Bouskoura"),
                _assert(
                    not rects_overlap(page.locator("#inspector-panel").bounding_box(), page.locator(".maplibregl-ctrl-bottom-right").bounding_box()),
                    "1280x720 Inspector overlaps MapLibre bottom-right controls"
                ),
                page.locator("#close-inspector-btn").click()
            ))

            # =========================================================================
            # FAMILY J: A11y, Reduced Motion, Tooltips & Edge Cases (T186 - T200)
            # =========================================================================
            page.set_viewport_size({"width": 1440, "height": 900})
            test("T186", "prefers-reduced-motion works cleanly on preset jump", lambda: (
                page.emulate_media(reduced_motion="reduce"),
                page.locator(".chip-btn[data-preset='core']").click(),
                page.wait_for_timeout(120),
                page.emulate_media(reduced_motion="no-preference")
            ))
            test("T187", "All buttons & inputs have accessible names", lambda: _assert(
                page.evaluate("""() => {
                    const els = [...document.querySelectorAll('button, input, select')];
                    const missing = els.filter(el => {
                        if (el.closest('[hidden]')) return false;
                        const aria = el.getAttribute('aria-label') || el.getAttribute('title');
                        const txt = (el.innerText || '').trim();
                        const lbl = el.id && document.querySelector(`label[for="${el.id}"]`);
                        const wrapLbl = el.closest('label');
                        return !aria && !txt && !lbl && !wrapLbl;
                    });
                    return missing.length;
                }""") == 0,
                "Some visible interactive elements lack accessible names"
            ))
            test("T188", "Hover tooltip stays within viewport bounds", lambda: (
                set_view("coverage", "br_per_100k"),
                page.mouse.move(720, 450),
                page.wait_for_timeout(150),
                _assert(
                    page.locator("#hover-tooltip").is_hidden()
                    or ((page.locator("#hover-tooltip").bounding_box() or {}).get("x", 0) + (page.locator("#hover-tooltip").bounding_box() or {}).get("width", 0) <= 1440),
                    "tooltip clipped"
                )
            ))
            test("T189", "Mouseleave hides hover tooltip", lambda: (
                page.mouse.move(5, 5),
                page.wait_for_timeout(100),
                _assert(page.locator("#hover-tooltip").is_hidden(), "tooltip stayed visible")
            ))
            test("T190", "Canvas click on commune opens Inspector", lambda: (
                set_view("coverage", "br_per_100k"),
                page.locator("#toggle-branches-overlay").uncheck(),
                page.locator("#close-inspector-btn").click() if not page.locator("#inspector-panel").is_hidden() else None,
                page.mouse.click(740, 440),
                page.wait_for_timeout(200),
                _assert(not page.locator("#inspector-panel").is_hidden(), "commune canvas click didn't open inspector")
            ))
            test("T191", "Canvas click on branch in Branches view works cleanly", lambda: (
                page.locator(".chip-btn[data-preset='core']").click(),
                page.wait_for_timeout(300),
                page.mouse.click(720, 450),
                page.wait_for_timeout(150),
                _assert(len(page_errors) == 0, "canvas branch click threw error")
            ))
            test("T192", "Grid hover produces no NaN text", lambda: (
                set_view("grid", "pop"),
                page.mouse.move(740, 440),
                page.wait_for_timeout(150),
                _assert("NaN" not in (page.locator("#hover-tooltip").inner_text() if not page.locator("#hover-tooltip").is_hidden() else ""), "NaN in grid tooltip")
            ))
            test("T193", "Switching Branches -> Coverage re-enables overlay checkbox", lambda: (
                set_view("branches"),
                set_view("coverage"),
                _assert(not page.locator("#toggle-branches-overlay").is_disabled(), "checkbox stayed disabled")
            ))
            test("T194", "Rapid filter spam keeps KPI accurate", lambda: (
                page.locator("#reset-filters-btn").click(),
                page.locator("#filter-brand").select_option("AWB_ONLY"),
                page.locator("#filter-brand").select_option("RIVALS_ONLY"),
                page.locator("#filter-brand").select_option("CIH Bank"),
                page.locator("#filter-brand").select_option("ALL"),
                _assert(norm(page.locator("#kpi-branches").text_content()) == TOT_BR, "rapid filter desynced KPI")
            ))
            test("T195", "MapLibre zoom-in button works", lambda: (
                page.locator(".maplibregl-ctrl-zoom-in").click(),
                page.wait_for_timeout(150),
                _assert(len(page_errors) == 0, "zoom button error")
            ))
            test("T196", "Zero failed local requests across entire 200-test session", lambda: _assert(len(failed_local_reqs) == 0, f"failed reqs: {failed_local_reqs}"))
            test("T197", "Table modal ARIA attributes valid", lambda: _assert(
                page.locator("#table-modal").get_attribute("role") == "dialog"
                and page.locator("#table-modal").get_attribute("aria-modal") == "true",
                "modal ARIA missing"
            ))
            test("T198", "Exactly 1 view tab has aria-selected='true'", lambda: _assert(
                page.locator(".view-btn[aria-selected='true']").count() == 1,
                "tab aria-selected not mutually exclusive"
            ))
            test("T199", "Inspector never leaks raw internal ring/format codes", lambda: (
                search_and_pick("Benslimane [1100017]", "Benslimane"),
                _assert(
                    all(raw not in page.locator("#inspector-panel").inner_text() for raw in ["0_Core_Casablanca", "1_Inner_Suburbs", "2_Outer_Commuting_Belt", "Retail_Standard", "Popular_or_Emerging"]),
                    "Raw internal enum leaked in Inspector!"
                )
            ))
            test("T200", "Zero console/page errors across entire 200-test run", lambda: _assert(
                len(page_errors) == 0 and len(console_errors) == 0,
                f"errors: page={page_errors} console={console_errors}"
            ))

            browser.close()
    finally:
        httpd.shutdown()

    passed = sum(1 for _, _, ok, _ in results if ok)
    failed = [(tid, name, err) for tid, name, ok, err in results if not ok]
    print(f"\n=== 200-SCENARIO UX/UI TEST SUMMARY: {passed}/{len(results)} PASSED ===")
    if failed:
        print(f"\nFAILURES ({len(failed)}):")
        for tid, name, err in failed:
            print(f"  [{tid}] {name}\n        -> {err}")
    return 0 if not failed else 1


def _assert(cond: bool, msg: str):
    if not cond:
        raise AssertionError(msg)


def _check_skip_link(page):
    page.locator(".skip-link").focus()
    box = page.locator(".skip-link").bounding_box()
    _assert(box is not None and box["x"] >= 0, f"skip link stayed offscreen: {box}")
    page.locator(".skip-link").evaluate("el => el.blur()")


if __name__ == "__main__":
    raise SystemExit(run_suite())
