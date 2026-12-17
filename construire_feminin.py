"""
construire_feminin.py
=====================
ScoutPro, football féminin : télécharge les quatre championnats féminins 2023/24 de StatsBomb Open Data
(WSL, Frauen-Bundesliga, Liga F, Serie A Women ; 634 matchs, environ 1,9 Go), puis écrit :

  data/feminin/joueuses.csv : une ligne par joueuse, équipe et saison (900 minutes au moins),
                              statistiques par 90, percentiles par poste, score, zones, profils proches ;
  data/feminin/equipes.csv  : contexte de chaque équipe (moyennes par match et rang dans la ligue).

Usage : python construire_feminin.py [dossier_donnees_brutes]   (par défaut : donnees_statsbomb/, jamais publié)
Durée : quelques minutes (téléchargement compris).
Données : StatsBomb Open Data. Crédit obligatoire : « Data: StatsBomb ».
"""
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from feminin.donnees import equipes_match, joueuses_match
from feminin.profils import construire

BASE = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
LIGUES = {  # clé : (competition_id, season_id, nom affiché, dossier)
    "wsl": (37, 281, "WSL", "wsl_2324"),
    "fbl": (135, 281, "Frauen-Bundesliga", "fbl_2324"),
    "ligaf": (182, 281, "Liga F", "ligaf_2324"),
    "seriea": (131, 281, "Serie A", "seriea_2324"),
}
SAISON = "2023/24"
SORTIE = Path("data/feminin")


def _fetch(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=60) as r:
        dest.write_bytes(r.read())


def telecharger(raw: Path, comp: int, season: int) -> list[dict]:
    mf = raw / f"matches_{comp}_{season}.json"
    _fetch(f"{BASE}/matches/{comp}/{season}.json", mf)
    matches = json.loads(mf.read_text(encoding="utf-8"))
    jobs = [(f"{BASE}/{kind}/{m['match_id']}.json", raw / kind / f"{m['match_id']}.json")
            for m in matches for kind in ("events", "lineups")]
    with ThreadPoolExecutor(max_workers=12) as ex:
        list(ex.map(lambda j: _fetch(*j), jobs))
    return matches


def main(raw_root: str = "donnees_statsbomb") -> None:
    pm_rows, em_rows, ident = [], [], {}
    for cle, (comp, season, nom, dossier) in LIGUES.items():
        raw = Path(raw_root) / dossier
        matches = telecharger(raw, comp, season)
        for m in matches:
            mid = m["match_id"]
            ev = json.loads((raw / "events" / f"{mid}.json").read_text(encoding="utf-8"))
            for team in json.loads((raw / "lineups" / f"{mid}.json").read_text(encoding="utf-8")):
                for p in team["lineup"]:
                    ident[p["player_id"]] = (p.get("player_nickname") or p["player_name"],
                                             (p.get("country") or {}).get("name"))
            for r in joueuses_match(ev):
                pm_rows.append({"match_id": mid, "ligue": nom, "saison": SAISON, **r})
            for r in equipes_match(ev):
                em_rows.append({"match_id": mid, "ligue": nom, "saison": SAISON, **r})
        print(f"{nom} : {len(matches)} matchs")
    pm, em = pd.DataFrame(pm_rows), pd.DataFrame(em_rows)
    prof, eq = construire(pm, em)
    prof.insert(1, "joueuse", prof["player_id"].map(lambda i: ident.get(i, (None, None))[0]).fillna(prof["player"]))
    prof.insert(2, "pays", prof["player_id"].map(lambda i: ident.get(i, (None, None))[1]))
    SORTIE.mkdir(parents=True, exist_ok=True)
    prof.round(4).to_csv(SORTIE / "joueuses.csv", index_label="cle")
    eq.round(4).to_csv(SORTIE / "equipes.csv", index=False)
    print(f"{len(prof)} joueuses profilées (≥ 900 min) : "
          + ", ".join(f"{p} {n}" for p, n in prof["poste"].value_counts().items())
          + f" ; {len(eq)} équipes → {SORTIE}/")


if __name__ == "__main__":
    main(*sys.argv[1:])
