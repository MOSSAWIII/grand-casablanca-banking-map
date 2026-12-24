# Grand Casablanca & Périphéries — Réseau bancaire & dynamiques urbaines (2014–2024)

Ce projet est une cartographie analytique du réseau bancaire et des dynamiques urbaines du **Grand Casablanca et de ses périphéries**, conçue pour éclairer la stratégie d'implantation d'**Attijariwafa bank**.

Il met face à face l'implantation réelle des **1 356 agences bancaires** du bassin casablancais (dont **239 pour Attijariwafa bank**) et la réalité mesurée du territoire sur six provinces (**Casablanca**, **Mohammadia**, **Nouaceur**, **Médiouna**, **Berrechid**, **Benslimane**) — soit **5,67 millions d'habitants**, **208 932 entreprises** recensées et **12 080 carreaux habités de 250 m**.

- **Démo live (GitHub Pages) :** https://mossawiii.github.io/grand-casablanca-banking-map/

## Cinq dimensions croisées
1. **Offre bancaire à la rue (1 356 agences)** : agences retail et formats spécialisés (Centres d'Affaires PME, Dar Al Moukawil, Succursales, Banque Privée), maillage Wafacash et GAB.
2. **Profil officiel des 69 communes (HCP)** : RGPH 2024 (croissance 2014–2024, niveau d'études, activité, pauvreté, statut de propriétaire) et recensement 2023–2024 des établissements à but lucratif.
3. **Grille micro-locale 250 m (12 080 carreaux)** : population recalée sur le RGPH 2024 et croisée avec 71 577 empreintes de bâtiments OSM.
4. **Repères immobiliers 2026 (39 quartiers)** : prix résidentiel (pouvoir d'achat) et loyer commercial au m² (pression locative sur les charges d'exploitation).
5. **Infrastructures & accessibilité** : 261 stations de transport lourd (Tramway T1–T4, Busway BW1–BW2, ONCF), 661 pôles économiques et temps réels OSRM marche/voiture pour les paires AWB.

## Limites transparentes du jeu de données
- **63 / 69 polygones OSM** : 6 communes (*Almajjatia Oulad Taleb* — 95 457 hab., 0 agence — *Ben Maachou*, *Sidi Abdelkhaleq*, *Lambarkiyne*, *Ouled Cebbah*, *Charrate*) n'ont pas de géométrie dans le GeoJSON et restent consultables via le tableau triable des 69 communes.
- **38 communes sans base RGPH 2014** : rendues distinctement en hachures **« Données indisponibles »** (jamais `0 %`).
- **28 communes sans agence** : distinguées explicitement comme **« Non bancarisée (0 agence) »**.
- **Fond de carte** : tuiles vectorielles libres **OpenFreeMap Positron** (sans clé API, sans filigrane).

## Développement local & CI/CD GitHub Pages
```bash
# 1. Pré-traiter les données brutes vers site/data/
python scripts/prepare_data.py

# 2. Vérifier les contrats de données et empreintes SHA-256
python scripts/verify_site.py

# 3. Lancer la suite de 200 scénarios UX/UI (Playwright)
python tests/test_ux_200.py

# 4. Servir le site statique en local
python -m http.server 8000 --directory site
```

Le workflow [`.github/workflows/deploy-pages.yml`](.github/workflows/deploy-pages.yml) reconstruit automatiquement `site/data/`, exécute `scripts/verify_site.py`, puis déploie `site/` sur GitHub Pages à chaque push sur `main`.
