# Grand Casablanca & Périphéries — Réseau bancaire & dynamiques urbaines (2014–2024)

Ce projet est une cartographie analytique du réseau bancaire et des dynamiques urbaines du **Grand Casablanca et de ses périphéries**, conçue pour éclairer la stratégie d'implantation d'**Attijariwafa bank**.

Il met face à face l'implantation réelle des **1 429 agences bancaires** du bassin casablancais (dont **274 pour Attijariwafa bank** — socle BAM enrichi de **73 agences vérifiées post-BAM** et **333 corrections GPS**) et la réalité mesurée du territoire sur six provinces (**Casablanca**, **Mohammadia**, **Nouaceur**, **Médiouna**, **Berrechid**, **Benslimane**) — soit **5,67 millions d'habitants**, **208 932 entreprises** recensées et **12 219 carreaux habités de 250 m** (**69/69 communes, 100 % de la population RGPH 2024**).

- **Démo live (GitHub Pages) :** https://mossawiii.github.io/grand-casablanca-banking-map/

## Cinq dimensions croisées (v1.4)
1. **Offre bancaire à la rue (1 429 agences)** : agences retail et formats spécialisés (Centres d'Affaires PME, Dar Al Moukawil, Succursales, Banque Privée), maillage Wafacash et GAB.
2. **Profil officiel des 69 communes (HCP)** : RGPH 2024 (**69/69 polygones**, **69/69 TCAM 2014–2024**, études, activité, pauvreté, propriétaires) et recensement 2023–2024 des établissements à but lucratif.
3. **Grille micro-locale 250 m (12 219 carreaux · 69/69 communes)** : **100 % de la population RGPH 2024** recalée commune par commune (incluant *Almajjatia Oulad Taleb* et les 7 autres communes rurales ajoutées en Cycle 6), avec distances banques/AWB/transport **recalculées dynamiquement** sur le réseau v1.4.
4. **Repères immobiliers 2026 (39 quartiers)** : prix résidentiel (pouvoir d'achat) et loyer commercial au m² (pression locative). Les agences rurales ou aéroportuaires sans référence observée à < 2,5 km sont honnêtement affichées « Non référencé » (**98,95 %** couvertes).
5. **Infrastructures propres & accessibilité (357 points nommés, `0` sans nom)** : **167 stations de transport lourd** dédupliquées (Tram T1–T4, Busway BW1–BW2, 19 gares ONCF), **190 pôles économiques nommés** (incluant *Aeria Mall*, *Tachfine Center*, *Les Myriades*, zones industrielles majeures, CHU & universités) et temps réels OSRM marche/voiture pour les paires AWB.

## Qualité & complétude des données (v1.4)
Les fichiers sources bruts dans `data_raw/` restent **100 % immuables**. Tous les correctifs et ajouts sont tracés avec provenance dans `data_enrichment/` et audités automatiquement par `scripts/dq_audit.py` :
- **69 / 69 polygones communaux (100 %)** et **69 / 69 TCAM 2014–2024 (100 %)**.
- **69 / 69 communes dans la grille 250 m (100 % de la population RGPH 2024)** avec distances banques/AWB recalculées sur les **1 429 agences vérifiées**.
- **333 corrections GPS** (`data_enrichment/branch_fixes.csv`, **0 outlier > 22 km**, **983 agences Grade A**), contexte (`pop500`, `transit`, `pôles`, `immo 2026`) **recalculé à neuf** pour toutes les agences déplacées ; anciens POI/OSRM obsolètes nettoyés en « Données indisponibles » (jamais de données héritées d'un ancien quartier).
- **73 agences réelles ajoutées post-BAM** (`data_enrichment/branches_new.csv`, incluant les 3 implantations **AWB CFC**), contrôle anti-doublon sensible au format et zéro faux positif.
- **357 points d'overlays propres (`0` sans nom)** — charge utile totale réduite à **2 387,5 KB** non compressés.
- **Transparence sur les manques résiduels** : `pct_apartments` / `pct_villas` restent honnêtement `null` sur 36 communes rurales non ventilées par le HCP ; `28` communes non bancarisées (0 agence) sont distinguées explicitement ; le rafraîchissement OSRM/GAB-Wafacash OSM pour les agences déplacées/ajoutées s'intègre automatiquement via `data_enrichment/osrm_awb_pairs.csv` et `data_enrichment/osm_gab_wafacash.csv` dès disponibilité des serveurs publics.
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
python scripts/prepare_data.py
python scripts/dq_audit.py
python scripts/verify_site.py
python tests/test_ux_200.py
python -m http.server 8000 --directory site
```

Le workflow [`.github/workflows/deploy-pages.yml`](.github/workflows/deploy-pages.yml) reconstruit automatiquement `site/data/`, exécute `scripts/dq_audit.py` et `scripts/verify_site.py`, puis déploie `site/` sur GitHub Pages à chaque push sur `main`.
