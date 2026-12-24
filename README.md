# Grand Casablanca & Périphéries — Réseau bancaire & dynamiques urbaines (2014–2024)

Ce projet est une cartographie analytique du réseau bancaire et des dynamiques urbaines du **Grand Casablanca et de ses périphéries**, conçue pour éclairer la stratégie d'implantation d'**Attijariwafa bank**.

Il met face à face l'implantation réelle des **1 429 agences bancaires** du bassin casablancais (dont **274 pour Attijariwafa bank** — socle BAM enrichi de **73 agences vérifiées post-BAM** et **333 corrections GPS** issues des sites officiels, des portails corporate et du recoupement Google/OSM) et la réalité mesurée du territoire sur six provinces (**Casablanca**, **Mohammadia**, **Nouaceur**, **Médiouna**, **Berrechid**, **Benslimane**) — soit **5,67 millions d'habitants**, **208 932 entreprises** recensées et **12 080 carreaux habités de 250 m**.

- **Démo live (GitHub Pages) :** https://mossawiii.github.io/grand-casablanca-banking-map/

## Cinq dimensions croisées
1. **Offre bancaire à la rue (1 429 agences)** : agences retail et formats spécialisés (Centres d'Affaires PME, Dar Al Moukawil, Succursales, Banque Privée), maillage Wafacash et GAB.
2. **Profil officiel des 69 communes (HCP)** : RGPH 2024 (croissance 2014–2024, niveau d'études, activité, pauvreté, statut de propriétaire) et recensement 2023–2024 des établissements à but lucratif.
3. **Grille micro-locale 250 m (12 080 carreaux)** : population recalée sur le RGPH 2024 et croisée avec 71 577 empreintes de bâtiments OSM.
4. **Repères immobiliers 2026 (39 quartiers)** : prix résidentiel (pouvoir d'achat) et loyer commercial au m² (pression locative sur les charges d'exploitation).
5. **Infrastructures & accessibilité** : 261 stations de transport lourd (Tramway T1–T4, Busway BW1–BW2, ONCF), 661 pôles économiques et temps réels OSRM marche/voiture pour les paires AWB.

## Qualité & complétude des données (v1.3)
Les fichiers sources bruts dans `data_raw/` restent **100 % immuables**. Tous les correctifs et ajouts sont tracés avec provenance dans `data_enrichment/` et audités automatiquement par `scripts/dq_audit.py` :
- **69 / 69 polygones communaux (100 %)** (`data_enrichment/communes_osm_patch.geojson`).
- **69 / 69 taux de croissance RGPH 2014–2024 (100 %)** (`data_enrichment/rgph2014_hcp_patch.csv`).
- **333 coordonnées GPS vérifiées / corrigées** (`data_enrichment/branch_fixes.csv`, **0 outlier spatial > 22 km**, **983 agences Grade A**).
- **73 agences réelles ajoutées post-BAM** (`data_enrichment/branches_new.csv`, incluant les 3 implantations **AWB CFC**, les centres corporate `attijarientreprises.com` et les agences **BCP** vérifiées), avec contrôle anti-doublon sensible au format (`Retail_Standard` vs `Centre_Affaires_PME`) et zéro faux positif.
- **28 communes non bancarisées (0 agence)** : distinguées explicitement comme telles (jamais `0` trompeur dans les ratios).
- **Fond de carte** : tuiles vectorielles libres **OpenFreeMap Positron** (sans clé API, sans filigrane).

## Chasse Google Maps adaptative (Option B — Quadtree)
Pour contourner la limite silencieuse de 20 résultats par cercle de Places API (New) `searchNearby`, [`scripts/hunt_google_quadtree.py`](scripts/hunt_google_quadtree.py) subdivise automatiquement toute tuile saturée en 4 sous-tuiles, avec sauvegarde incrémentale et reprise après `HTTP 429` :
```powershell
$env:GOOGLE_MAPS_API_KEY = "<votre_cle_api>"
python scripts/hunt_google_quadtree.py --quadtree --max-calls 300
python scripts/hunt_google_quadtree.py --brand-search
python scripts/hunt_google_quadtree.py --reconcile
```

## Développement local & CI/CD GitHub Pages
```bash
# 1. Pré-traiter les données brutes + enrichissements vers site/data/
python scripts/prepare_data.py

# 2. Exécuter l'audit qualité & anti-régression
python scripts/dq_audit.py

# 3. Vérifier les contrats de données et empreintes SHA-256
python scripts/verify_site.py

# 4. Lancer la suite de 200 scénarios UX/UI (Playwright)
python tests/test_ux_200.py

# 5. Servir le site statique en local
python -m http.server 8000 --directory site
```

Le workflow [`.github/workflows/deploy-pages.yml`](.github/workflows/deploy-pages.yml) reconstruit automatiquement `site/data/`, exécute `scripts/dq_audit.py` et `scripts/verify_site.py`, puis déploie `site/` sur GitHub Pages à chaque push sur `main`.
