# Data Quality & Completeness Audit Changelog

## Cycle 6 — 2026-12-24 (P0 Dynamic Recalculation + P1 Overlays & 69/69 Grid + Honest P2 Nulls)
Raw data in `data_raw/` remained **100% immutable**. Cycle 6 brought all non-branch layers up to the exact same honesty and completeness standard as the 1,429 bank branches:

| Metric | Before (v1.3) | After (v1.4 en ligne) | Upgrade |
|---|---:|---:|---|
| 250 m Grid communes & pop | 61 / 69 (97.4% · 12,080 cells) | **69 / 69 (100.0% · 12,219 cells)** | `data_enrichment/grid_missing_communes_250m.csv` (**+139 cells**, incl. *Almajjatia Oulad Taleb* 95,457 hab.) |
| Grid bank/AWB/transit distances | Stale (v1.0 1,356 unfixed BAM) | **Freshly recomputed (v1.4 1,429)** | P0 dynamic recalculation in `scripts/prepare_data.py` |
| Moved BAM branch context (333) | Stale pre-fix pop/RE/POI/OSRM | **Fresh pop/RE/transit/poles + honest nulls** | Stale >300 m POI/OSRM cleared to `null` (never wrong neighborhood!) |
| Transit overlays | 261 raw (118 dups, 7 unnamed, Skhirat) | **167 clean deduplicated (0 unnamed)** | `data_enrichment/overlays_clean.csv` (19 ONCF + 148 Tram/BW, Latin names) |
| Economic poles | 661 raw (468 unnamed noise!) | **190 named strategic hubs (+11 2026)** | Dropped unnamed `landuse_*` & retail noise; added *Aeria Mall*, *Tachfine Center*, *Les Myriades*, *Z.I.* |
| RE 2026 honest coverage | 99.16% (12 unmapped) | **98.95% (15 unmapped)** | 3 moved airport/beach branches stopped inheriting wrong city prices |
| Total static payload | 2,470.9 KB | **2,387.5 KB (−83 KB)** | Leaner & cleaner after stripping unnamed overlay bloat |

### Honest Pending External Refresh (P2 Rate-Limited / Official Gaps)
- **OSRM foot/car (`foot 68.2% / car 13.1%` of AWB, +12 verified pairs in `data_enrichment/osrm_awb_pairs.csv`)** and **OSM GAB/Wafacash** for moved/new branches: public `routing.openstreetmap.de` rate-limited after the first batch (`HTTP 429`) and Overpass endpoints returned `502/504`/timeout. `prepare_data.py` automatically ingests additional rows in `data_enrichment/osrm_awb_pairs.csv` and `data_enrichment/osm_gab_wafacash.csv` when public APIs allow; unmeasured values stay honestly displayed as `« Données indisponibles »`.
- **RGPH 2024 `pct_apartments` / `pct_villas`:** remain honestly `null` on 36 rural/peri-urban communes lacking HCP breakdown (never fabricated `0 %`).

## Cycle 5 — 2026-12-24 (BAM Address-Conflict Sweep, Attijari Entreprises, CFC Alignment & Quadtree Engine)
Raw data in `data_raw/` remained **100% immutable**. Cycle 5 combined immediate zero-cost enrichment (Option A) with a production resumable Google Maps Adaptive Quadtree hunter (`scripts/hunt_google_quadtree.py`, Option B) ready to eliminate Google's 20-result cap as soon as billing/daily quota is available.

| Metric | Before (v1.2) | After (v1.3 en ligne) | Patch Artifact |
|---|---:|---:|---|
| Total real bank branches | 1,425 (270 AWB) | **1,429 (274 AWB)** | `data_enrichment/branches_new.csv` (**+73 post-BAM** net after deduplicating 3 newly-resolved BAM rows) |
| Verified branch GPS fixes | 292 | **333 (+41 Cycle 5)** | `data_enrichment/branch_fixes.csv` (BAM address conflicts, BCP/Umnia/Al Yousr Google matches, CIH CASA CFC Tour 33) |
| GPS Grade A (corroborated / official) | 959 (67.3%) | **983 (68.8%)** | Grade B: 437 (30.6%) · Grade C: 9 (0.6%) |
| Format-aware duplicate guard | Strict `<40 m` all formats | **Format-aware `<40 m`** | Allows `Retail_Standard` + `Centre_Affaires_PME` co-located; caught & removed 3 newly-resolved same-format dups |
| Option B Google Quadtree engine | Not built | **`scripts/hunt_google_quadtree.py`** | Adaptive subdivision (zero 20-cap truncation), checkpointed `HTTP 429` resume, 14 brand×format text queries |

### Cycle 5 Additions & Key Fixes
- **Casablanca Finance City (1-for-1 match with Google Maps):**
  - Added *Attijariwafa bank — Anfa City (CFC)* (`Retail_Standard`, Main St / CFC Tower) and *Attijariwafa bank — Centre d'Affaires CFC* (`Centre_Affaires_PME`, Bd Moulay Abdellah Cherif) alongside *Borj Attijari (CFC)*.
  - Fixed *CIH Bank — CASA CFC [7800379]* from Al-Fida (6 km off) to Tour 33 (angle Bd Moulay Abdellah Cherif & Bd de l'Aéropostale).
- **Corporate (`attijarientreprises.com`) & Banque Populaire:**
  - Added standalone corporate centers *Centre Entreprises Zenata* and *Centre Entreprises Casa Moulay Ali Kettani*.
  - Added 3 verified *Banque Populaire* agencies (*Agence Al Bassatine* Bouznika, *Agence Sikiliya* Hay-Hassani, *Moulay Islimane* Aïn-Sebaâ).
  - Corrected 41 mis-geocoded BAM branches (up to 19.3 km off): *BCP SAAD EL KHEIR* (19.3 km), *BCP Al Qods* (16.5 km), *BCP ANASSI* (13.4 km), *BOA Zenith Millenium* (11–12 km), *CIH Riyad Al Oulfa* (10.5 km), *BCP AIN SEBAA* (9.8 km), *BCP Oulad Haddou* (9.4 km), *BCP MABROUKA* (8.7 km), *Umnia Casablanca El Oulfa* (7.8 km), *BCP Hay Chrifa* (5.4 km, moved out of CFC), *AWB Shopping Bank Casa Marina* (3.5 km), *BCP ATTAWFIK* (4.2 km), *BCP IBNOU TACHFINE* (8.7 km), etc.
- **Deduplication integrity:** removing 3 Cycle 4 rows (*BOA Ain Sebaa Bd Ali Yaata*, *CIH Barnossi Al Amal*, *CIH Bernoussi Al Boustane*) that resolved cleanly onto the original BAM IDs once those BAM rows were fixed.

## Cycle 4 — 2026-12-24 (Exhaustive Official Bank Feeds + Zero-False-Positive Hunt)
Raw data in `data_raw/` remained **100% immutable**. We extracted **1,052 live official branch records** directly from the 7 major Moroccan bank locators inside the 69 Grand Casablanca polygons (`Attijariwafa bank`, `Bank of Africa`, `BMCI`, `Crédit du Maroc`, `CIH Bank`, `Al Barid Bank`, `Saham Bank (ex-SG)`), excluding all ATMs/GABs/ELS, cash-transfer networks (`Wafacash`, `Barid Cash`, `Lana Cash`, `Cash Plus`), closed branches, subsidiaries, and non-branch hubs.

| Metric | Before (v1.1 enriched) | After (v1.2 enriched) | Patch Artifact |
|---|---:|---:|---|
| Total real bank branches | 1,356 (239 AWB) | **1,425 (270 AWB)** | `data_enrichment/branches_new.csv` (**+69 verified missing branches**) |
| Verified branch GPS fixes | 45 | **292 (+247 official)** | `data_enrichment/branch_fixes.csv` (92 direct/address + 155 unique 1-to-1 swapped-coord fixes) |
| GPS Grade A (corroborated / official) | 794 (58.6%) | **959 (67.3%)** | Grade B: 457 (32.1%), Grade C: 9 (0.6%) |
| GPS Tier 0+1 coverage | 99.04% | **99.16%** | 0 spatial outliers (>22 km) |
| Enriched same-brand duplicates | — | **0** | Automated guard in `scripts/dq_audit.py` |
| Branch ↔ Commune mismatches | 0 | **0** | Recomputed dynamically in `scripts/prepare_data.py` |

### Newly Added Verified Real Branches (+69, Zero False Positives)
- **Attijariwafa bank (+31):** includes *Casablanca — Borj Attijari (CFC)*, *Casa Hay El Hanaa*, *Casa Hay Essalam*, *Casa La Colline Expansion*, *Casa Morocco Mall*, *Casa El Manar*, *Casa Institut Pasteur*, *Casa Ligue Arabe*, *Casa Victor Hugo*, *Casa Murdoch*, *Casa Smiha*, *Express Bank Gare Casa Port*, *Casa Ahl Loughlam*, *Casa Omar Ibn Akhattab*, *Casa Panorama*, *Casa Hay Salama*, *Mohammedia Derb Marrakech*, *Médiouna Hassan II*, etc.
- **BMCI (+18):** includes *AIN HARROUDA*, *MOHAMMEDIA MOHAMED VI*, *CASA HAY AL BARAKA*, *CASA 6 NOVEMBRE*, *CASA PALMIERS*, *CASA IMAM MALIK*, *CASA ACHOROUK*, *CASA AZHAR*, etc.
- **Bank of Africa (+6):** *AEROPORT MOHAMMED V - CCDM*, *AIN SEBAA BD ALI YAATA - CCDM*, *BERNOUSSI HAY TARIK*, *SIDI MOUMEN AL OUALAA*, *SIDI MOUMEN EL HOUDA*, *MEDIOUNA ALLAL BEN ABDALLAH*.
- **Crédit du Maroc (+6):** *CASA IDRISSIA*, *SBATA 6 NOVEMBRE*, *CASA FRANCEVILLE*, *CASA LES ARENES*, *MOHAMMEDIA PALESTINE*, *CASA MOHAMMED V EXTENSION*.
- **Saham Bank (ex-SG) (+5):** *Banque Privée CASA NORD*, *F AIN CHOK*, *TB BIR ANZARANE*, *MAKDAD LAHRIZI*, *MOUSSA BNOU NOUSSAIR*.
- **CIH Bank (+2):** *CASA BARNOSSI AL AMAL*, *CASA BERNOUSSI AL BOUSTANE*.
- **Al Barid Bank (+1):** *NOUACEUR*.

### Notable Swapped / Mis-Geocoded BAM Coordinates Corrected (292 Total)
- **Bank of Africa `Succursale CFC [7800256]`:** moved from Sidi Moumen (15 km away) back into Casablanca Finance City.
- **Bank of Africa `Anfa place [7800238]`:** moved from Asoukhour Assawda (7.2 km away) to Anfa Place Mall.
- **Attijariwafa bank `CASA LAHRAOUIYINE [7801337]`:** moved from Anfa (15.7 km away) to Lahraouyine.
- **Attijariwafa bank `CASA MADINAT ERRAHMA [7801235]`:** moved from Hay-Hassani (6.6 km away) to Madinat Errahma / Dar Bouazza.
- **CIH Bank `CASA ERRAHMA EXTENSION [7800360]`:** moved from Sidi Moumen (23.5 km away) to Dar Bouazza.
- **CIH Bank `CASA CIL [7800315]`:** corrected to Bd Sidi Abderrahmane (695 m from CFC).
- **Al Barid Bank `Bouznika HAY RIAD [1210114]`:** moved from Sidi Bettache (35 km away) to Bouznika.
- **CFC Perimeter cleanup:** `BOA Hay Sadri`, `BOA RACINE`, and `BMCI Casa Ain Borja` returned to their true neighborhoods.

## Cycle 1 — 2026-12-24 (AI-Augmented Multi-Source Hunt)
Raw data in `data_raw/` remained **100% immutable**. All enrichments were added as provenance-tracked patches under `data_enrichment/` and verified deterministically by `scripts/dq_audit.py`.

| Metric | Before (v1.0 raw) | After (v1.1 enriched) | Patch Artifact |
|---|---:|---:|---|
| Commune polygons | 63 / 69 (91.3%) | **69 / 69 (100.0%)** | `data_enrichment/communes_osm_patch.geojson` (6 OSM relations T1) |
| RGPH 2014→2024 CAGR | 31 / 69 (44.9%) | **69 / 69 (100.0%)** | `data_enrichment/rgph2014_hcp_patch.csv` (39 HCP counts, province totals reconciled within ±0.11%) |
| GPS spatial outliers (>22 km) | 1 (`El Gara [6220542]`, 72 km off) | **0** | `data_enrichment/branch_fixes.csv` (verified El Gara center) |
| Branch ↔ Commune mismatches | 0 | **0** | Re-verified deterministically |
| Unused branch intelligence exposed | Cannibalisation & POI 500 m hidden | **Exposed in UI** | `n_same_brand_250m/500m/1000m`, `shops/offices/health/hotels 500m`, `detour`, GPS trust badge |
