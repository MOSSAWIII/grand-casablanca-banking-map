# Grand Casablanca Banking & Urban Growth Atlas (2014–2024)

A fast, zero-backend interactive web map built with **MapLibre GL JS** (WebGL) to explore where people and businesses are growing across **Grand Casablanca + Périphéries** (Casablanca, Mohammadia, Nouaceur, Médiouna, Berrechid, and Benslimane) versus where bank branches are concentrated — highlighting **Attijariwafa bank**'s 239 branches among 1,356 total branches.

## Features
- **4 Core Analytical Views**:
  1. **Coverage**: Normalized commune choropleths (*branches per 100k residents*, *businesses per bank branch*, *AWB branch share*) distinguishing **Unbanked (0 branches)** communes cleanly.
  2. **Growth 14–24**: RGPH 2014→2024 population CAGR (`-3.5%` to `+7.4%`) on a colorblind-safe diverging scale, with missing 2014 baselines rendered distinctly with diagonal hatching as **No data** (never `0`).
  3. **250 m Grid**: All **12,080 inhabited ~250 m cells** lazy-loaded and rendered via WebGL with instant GPU-side metric switching (*Underserved hotspots*, *RGPH 2024 recalibrated population*, *AWB white space*, and *OSM building footprints*).
  4. **Branches**: All **1,356 bank branches** with AWB highlighted in amber-gold, filterable by bank brand (23 brands), urban ring, and branch format, plus a 2026 real-estate wealth-tier mode.
- **Quick Lenses & Context Overlays**: 1-click analytical presets (*Saturated core*, *Suburban white space*, *AWB vs. rivals*, *Transit corridors*), toggleable Rapid Transit (261 Tram/Busway & ONCF rail) and Economic Poles (661 hubs), `Ctrl+K` / `Cmd+K` instant search, shareable URL hash state, and an accessible sortable **69-commune data table**.

## Data Sources & Known Limitations
Prepared reproducibly from `grand_casablanca_master_data_v1.zip`:
- **Bank branches (1,356)**: Bank Al-Maghrib (BAM) network, WorldPop 2024 catchments, OSM POIs/buildings, and OSRM walking/driving routing for AWB pairs.
- **Communes (69 HCP)**: Official RGPH 2024 census & HCP 2023–2024 business census joined to `03_communes_grand_casa.geojson` (`commune_short` ↔ `commune_hcp`).
- **Real estate (2026)**: 39 residential & commercial rent/price benchmarks (ReaConsult, Yakeey, Abraj, FeenWay, AlerteImmo).
- **Basemap**: Free CARTO Positron raster tiles (© OpenStreetMap contributors, © CARTO) — no API key required.

**Transparent dataset caveats**:
- **63 / 69 polygon coverage**: 6 rural/suburban communes in the HCP CSV (*Almajjatia Oulad Taleb* — 95,457 pop, 0 branches; *Ben Maachou*; *Sidi Abdelkhaleq*; *Lambarkiyne*; *Ouled Cebbah*; *Charrate*) have no OSM polygon boundary in the GeoJSON. They remain searchable and visible in the 69-commune table.
- **Missing CAGR baselines**: 38 of 69 communes have `NaN` for `pop_cagr_2014_2024_pct` and are explicitly hatched and labeled `"No data"`.
- **Unbanked communes**: 28 communes have `0` bank branches (`businesses_per_bank_branch` is undefined); they are styled and labeled distinctly as `"Unbanked (0 branches)"`.
- **Grid shops omitted**: `n_osm_shops_500m` is `0` across all 12,080 grid cells and is intentionally omitted.

## Local Development & Verification
```bash
# 1. Pre-process raw dataset into site/data/
python scripts/prepare_data.py

# 2. Verify data contracts, SHA-256 vendor checksums, and payload budget
python scripts/verify_site.py

# 3. Serve the zero-build static site locally
python -m http.server 8000 --directory site
```
Then open `http://localhost:8000/` in your browser.

## GitHub Pages Deployment (CI/CD)
This repo includes [`.github/workflows/deploy-pages.yml`](.github/workflows/deploy-pages.yml):
1. Push this repository to GitHub (`main` branch).
2. In GitHub, go to **Settings → Pages → Build and deployment → Source** and select **GitHub Actions**.
3. Every push to `main` automatically rebuilds `site/data/` from `grand_casablanca_master_data_v1.zip`, runs `scripts/verify_site.py`, and deploys `site/` to GitHub Pages.
