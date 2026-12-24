# Data Quality & Completeness Audit Changelog

## Cycle 1 — 2026-12-24 (AI-Augmented Multi-Source Hunt)
Raw data in `grand_casablanca_master_data_v1.zip` remained **100% immutable**. All enrichments were added as provenance-tracked patches under `data_enrichment/` and verified deterministically by `scripts/dq_audit.py`.

| Metric | Before (v1.0 raw) | After (v1.1 enriched) | Patch Artifact |
|---|---:|---:|---|
| Commune polygons | 63 / 69 (91.3%) | **69 / 69 (100.0%)** | `data_enrichment/communes_osm_patch.geojson` (6 OSM relations T1) |
| RGPH 2014→2024 CAGR | 31 / 69 (44.9%) | **69 / 69 (100.0%)** | `data_enrichment/rgph2014_hcp_patch.csv` (38 HCP counts, province totals reconciled within ±0.11%) |
| GPS spatial outliers (>22 km) | 1 (`El Gara [6220542]`, 72 km off) | **0** | `data_enrichment/branch_fixes.csv` (verified El Gara center) |
| Branch ↔ Commune mismatches | 0 | **0** | Re-verified deterministically |
| Unused branch intelligence exposed | Cannibalisation & POI 500 m hidden | **Exposed in UI** | `n_same_brand_250m/500m/1000m`, `shops/offices/health/hotels 500m`, `detour`, GPS trust badge |
