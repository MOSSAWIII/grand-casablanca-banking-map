# Data Quality & Completeness Audit Changelog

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
