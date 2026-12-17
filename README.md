# ⚽ ScoutPro — Player Intelligence Platform

> Football player scouting & profiling platform powered by StatsBomb Open Data  
> **Julie Landrevie · Football Data & Video Analyst**

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://scoutpro-football.streamlit.app)
[![GitHub](https://img.shields.io/badge/GitHub-Julie--Landrevie-181717?style=flat-square&logo=github)](https://github.com/Julie-Landrevie/scoutpro-football)

---

## Aperçu

ScoutPro est une interface de recrutement football data-driven inspirée des cartes FIFA.  
La **v2** enrichit chaque fiche joueur avec un **Scout Report** basé sur les vraies données StatsBomb — stats avancées, percentiles par groupe de poste, et analyse sur des centaines de matchs réels.

### Fonctionnalités

- 🔍 **Recherche** par position, club, nationalité, âge, note, dispositif tactique, ouverture au transfert
- 📊 **Profil joueur** — fiche FIFA-like, radar d'attributs, barres PAC/TIR/PAS/DRI/DEF/PHY
- 🎯 **Matching tactique** — top 5 profils selon le style de jeu et la formation
- 📈 **Comparaison** — radar superposé entre deux joueurs du même poste
- 💶 **Valeur marchande** — estimation par tranche de niveau + référence manuelle pour 98 stars
- 🔬 **Scout Report** *(v2)* — stats réelles StatsBomb : xG/90, passes progressives, pressing, carries, interceptions, percentiles vs groupe de poste

---

## Football féminin : profils de joueuses (décembre 2026)

Une vue **Football féminin** (par défaut ; la vue masculine reste accessible dans la barre latérale ou avec `?vue=masculin`).
**Référentiel séparé** : une joueuse n'est jamais comparée à des joueurs.

| | |
|---|---|
| Données | StatsBomb Open Data, saisons 2023/24 complètes : FA WSL, Frauen-Bundesliga, Liga F, Serie A Women (634 matchs) |
| Joueuses profilées | **621** à 900 minutes ou plus : 271 défenseures, 189 milieux, 161 attaquantes et ailières (gardiennes non profilées) |
| Comparaison | percentiles dans le groupe de postes, sur les quatre championnats ; médiane de la ligue affichée à côté |
| Profil | 14 statistiques par 90 minutes en 4 familles : passe, création et tir, porter le ballon (pertes : moins = mieux), défendre |

**La fiche suit la structure en deux pages des rapports SCOUTED** (« SCOUTED Pro: Women’s Football Edition », SCOUTED × SkillCorner, décembre 2026) :
- **Données** : score du profil (moyenne des 14 percentiles), scores par famille, lecture des points qui ressortent, percentiles par famille, zones d'action (3 tiers × 3 couloirs), contexte de l'équipe (rang dans la ligue en pressions, passes, xG…), profils les plus proches ;
- **Œil (vidéo)** : style de jeu, forces, axes de progrès, niveau actuel, projection. Rien n'y est écrit tant que la joueuse n'a pas été observée en vidéo : un fichier `data/feminin/oeil/<identifiant>.json` par joueuse, sur le modèle `data/feminin/oeil/MODELE.json` ;
- **Comparer** : deux joueuses du même groupe de postes, percentiles et valeurs par 90.

Les définitions (temps de jeu, passes et conduites progressives, pertes de balle) sont celles des [études courtes en football féminin](https://github.com/Julie-Landrevie/etudes-football-feminin), pour que les chiffres se recoupent.
Limites : une saison, données d'événements (ni tracking ni physique) ; le score résume un profil statistique, pas un niveau.

```bash
python construire_feminin.py      # télécharge les 634 matchs (~1,9 Go, dossier donnees_statsbomb/ non publié) et écrit data/feminin/
python -m pytest -q tests         # 10 tests
```

---

## Scout Report — stats avancées

Pour les joueurs couverts par les données StatsBomb open data (6 560 joueurs), un onglet **🔬 Scout Report** apparaît avec :

| Catégorie | Métriques |
|-----------|-----------|
| Offensif | xG total · xG/90 · xA/90 · Passes clés/90 · Tirs/90 · Buts |
| Progression | Passes progressives/90 · Carries progressives/90 · Distance portée balle · Passes tiers offensif |
| Pressing & Défense | Pressings/90 · Récupérations/90 · Interceptions/90 · Duels gagnés % |
| Percentiles | Chaque stat comparée aux joueurs du même groupe de poste (ATT / MID / CDM / DEF / GK), à 900 minutes ou plus (1 624 joueurs) |

> ⚠️ Les stats reflètent les matchs couverts par StatsBomb — pas nécessairement une saison complète. Le club affiché correspond à la période couverte, pas au club actuel.

**Méthode recalculée le 17/12/2026** (`construire_masculin.py`, mêmes définitions que la vue féminine) :
- les « par 90 » sont ramenés aux **minutes réellement jouées** (temps de jeu reconstruit à partir des événements) ; avant, c'était une moyenne par match ;
- **xA** = xG (hors penalty) des tirs qui suivent la passe du joueur ; avant, c'était le nombre de passes décisives ;
- le **poste** est celui où le joueur a joué le plus de minutes dans les événements ; avant, un joueur absent de `players.json` était classé milieu par défaut ;
- percentiles calculés seulement pour les joueurs à 900 minutes ou plus.

---

## Données

| Source | Compétitions couvertes | Joueurs et joueuses |
|--------|----------------------|---------|
| StatsBomb Open Data | La Liga 16 saisons (2005-2021) · UCL 11 saisons (2008-2019) · Premier League 2015/16 & 2003/04 · Ligue 1 3 saisons · Bundesliga 2 saisons · Serie A 2015/16 · World Cup 2018 & 2022 · Euro 2020 & 2024 · Copa America 2024 · AFCON 2023 · MLS 2023 | **6 560 joueurs** (1 624 à 900 min ou plus) |
| StatsBomb Open Data (féminin) | FA WSL · Frauen-Bundesliga · Liga F · Serie A Women, saisons 2023/24 complètes (634 matchs) | **621 joueuses profilées** (≥ 900 min) |
| Référence manuelle | Valeurs Transfermarkt + notes FIFA approximatives | **98 stars** |

---

## Structure du projet

```
scoutpro-football/
├── app.py                        # Application Streamlit (vues féminine et masculine)
├── feminin_app.py                # Vue football féminin (fiche en deux pages)
├── feminin/                      # Statistiques des joueuses, percentiles, contexte d'équipe
├── construire_feminin.py         # StatsBomb 2023/24 (4 championnats) → data/feminin/
├── tests/test_feminin.py         # 10 tests (vues féminine et masculine)
├── data_pipeline.py              # Pipeline StatsBomb → players.json
├── scout_report_pipeline.py      # Enrichissement stats avancées EDF
├── construire_masculin.py        # 43 saisons masculines → data/enriched/ (par 90 réels, xA, percentiles)
├── fix_all.py                    # Correction noms / nationalités / notes
├── apply_reference.py            # Application référence manuelle 98 stars
├── enrich_from_fbref.py          # Enrichissement FBref (soccerdata)
├── requirements.txt
└── data/
    ├── players.json              # 959 joueurs profilés
    ├── players_reference.json    # Référence manuelle 98 stars
    └── enriched/                 # 6 560 fichiers JSON stats avancées
```

---

## Installation & lancement

```bash
git clone https://github.com/Julie-Landrevie/scoutpro-football.git
cd scoutpro-football
pip install -r requirements.txt

# Régénérer les données (optionnel — 30-60 min)
python data_pipeline.py
python construire_masculin.py
python apply_reference.py
python fix_all.py

streamlit run app.py
```

---

## Stack technique

```
Python 3.11+ · pandas · numpy · statsbombpy · soccerdata
Streamlit · Plotly · mplsoccer · matplotlib
Git · GitHub · Streamlit Cloud
```

---

## Certifications & formation

- 🎓 Sports Analytics — University of Michigan (Coursera)
- 🎓 Analyse Vidéo et Data dans le Sport — Université de Lorraine
- ✅ Dartfish Certified Analyst
- ✅ Once Sport Certified 
- 🔨 Nacsport Certified *(en cours)*

---

📩 [julie.landrevie@free.fr](mailto:julie.landrevie@free.fr) · [Portfolio](https://notion.so/julie-landrevie) · [LinkedIn](https://linkedin.com/in/julie-landrevie)
