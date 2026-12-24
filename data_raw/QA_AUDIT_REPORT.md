# Grand Casablanca + Périphéries — Master Data Package (v1.0) & QA Audit

## Perimeter & Scale (6 Functional Provinces)
- **Total Bank Branches**: **1,356** (AWB: **239**, Rivals: **1,117**)
- **Official HCP Communes & Arrondissements**: **69** (16 Casablanca arrondissements + 53 suburban communes across Mohammadia, Nouaceur, Médiouna, Berrechid, Benslimane)
- **Official RGPH 2024 Population**: **5,668,277** inhabitants | **Official HCP 2023–2024 Businesses**: **208,932**
- **Wall-to-Wall ~250 m Inhabited Grid**: **12,080** cells reconciled commune-by-commune to official RGPH 2024 totals (**5,518,873** hab.)

## Automated QA Gate Results
- **GPS Precision (Street/POI tier 0+1)**: **1340/1356 (98.82%)** across all banks | **AWB: 238/239 (99.58%)**
- **Point-in-Polygon Commune Join**: **1356/1356 (100.00%)** matched to an official HCP commune/arrondissement
- **WorldPop 100 m > 0**: **1356/1356 (100.00%)** (AWB: **100.00%**)
- **Residential Real-Estate Coverage 2026 (tier 0+1)**: **1344/1356 (99.12%)** | **AWB: 238/239 (99.58%)**
- **Commercial Rent Coverage 2026**: **1344/1356 (99.12%)** (FeenWay 2026 observed corridors + SakenData 1.48x suburban commercial spread)
- **OSM Built-up Control**: **71,577** building footprints indexed (`n_osm_buildings_500m` > 0 on **97.3%** of branches)
- **Multimodal Rapid Transit**: **261** Tram T1–T4, Busway BW1–BW2 & ONCF stations + **661** economic poles indexed
- **OSRM Real Street Network (AWB)**: **222** AWB branches with true pedestrian routing (`<= 1.5 km`) + **39** suburban AWB branches with driving times

## Files Included
1. `01_branches_grand_casa.csv` — 1,356 bank branches × 64 columns
2. `02_communes_rgph2024_grand_casa.csv` — 69 official HCP communes/arrondissements (RGPH 2014→2024 + 2023–2024 Business Census + bank density)
3. `03_communes_grand_casa.geojson` — Administrative polygon boundaries (QGIS/MapLibre ready)
4. `04_transit_and_economic_poles_grand_casa.csv` — 922 rapid-transit nodes & economic poles
5. `05_realestate_res_comm_grand_casa_2026.csv` — 2026 residential & commercial rent/price referential
6. `06_grid_250m_grand_casa.csv` — Wall-to-wall inhabited ~250 m spatial grid