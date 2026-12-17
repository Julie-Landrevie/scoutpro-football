"""
construire_masculin.py
======================
Rapport détaillé de la vue masculine (data/enriched/*.json), recalculé le 17/12/2026 avec la même méthode
que la vue féminine. Remplace extend_all_data.py et compute_percentiles.py, qui avaient trois défauts :
  - les « par 90 » étaient des moyennes par match (un remplaçant de 10 minutes comptait comme 90) ;
  - « xA » comptait les passes décisives, pas l'xG des tirs créés ;
  - un joueur sans poste connu dans players.json était classé milieu par défaut (la moitié de l'échantillon).

Désormais :
  - temps de jeu reconstruit à partir des événements (titularisation, remplacements, cartons rouges),
    statistiques ramenées à 90 minutes de jeu réel ;
  - xA = xG (hors penalty) des tirs qui suivent la passe du joueur ;
  - poste = celui où il a joué le plus de minutes dans les événements (gardien, défense, milieu défensif,
    milieu, attaque) ; percentiles calculés dans ce groupe, pour les joueurs à 900 minutes ou plus.

Compétitions : les 43 saisons masculines de StatsBomb Open Data déjà utilisées par l'application (2 492 matchs,
environ 7 Go, téléchargés dans donnees_statsbomb/masculin/, jamais publiés).
Usage : python construire_masculin.py [dossier_donnees_brutes]
Données : StatsBomb Open Data. Crédit obligatoire : « Data: StatsBomb ».
"""
import json
import shutil
import sys
import unicodedata
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from feminin.donnees import joueuses_match

BASE = "https://raw.githubusercontent.com/statsbomb/open-data/master/data"
SORTIE = Path("data/enriched")
MIN_MINUTES = 900
COMPETITIONS = [
    (11, 90, "La Liga 2020/21"), (11, 42, "La Liga 2019/20"), (11, 4, "La Liga 2018/19"), (11, 1, "La Liga 2017/18"),
    (11, 2, "La Liga 2016/17"), (11, 27, "La Liga 2015/16"), (11, 26, "La Liga 2014/15"), (11, 25, "La Liga 2013/14"),
    (11, 24, "La Liga 2012/13"), (11, 23, "La Liga 2011/12"), (11, 22, "La Liga 2010/11"), (11, 21, "La Liga 2009/10"),
    (11, 41, "La Liga 2008/09"), (11, 40, "La Liga 2007/08"), (11, 39, "La Liga 2006/07"), (11, 38, "La Liga 2005/06"),
    (16, 4, "UCL 2018/19"), (16, 1, "UCL 2017/18"), (16, 2, "UCL 2016/17"), (16, 27, "UCL 2015/16"),
    (16, 26, "UCL 2014/15"), (16, 25, "UCL 2013/14"), (16, 24, "UCL 2012/13"), (16, 23, "UCL 2011/12"),
    (16, 22, "UCL 2010/11"), (16, 21, "UCL 2009/10"), (16, 41, "UCL 2008/09"),
    (2, 27, "PL 2015/16"), (2, 44, "PL 2003/04"),
    (7, 235, "Ligue 1 2022/23"), (7, 108, "Ligue 1 2021/22"), (7, 27, "Ligue 1 2015/16"),
    (9, 281, "Bundesliga 2023/24"), (9, 27, "Bundesliga 2015/16"), (12, 27, "Serie A 2015/16"),
    (43, 106, "World Cup 2022"), (43, 3, "World Cup 2018"), (43, 55, "World Cup 1990"),
    (55, 282, "Euro 2024"), (55, 43, "Euro 2020"), (223, 282, "Copa America 2024"),
    (1267, 107, "AFCON 2023"), (44, 107, "MLS 2023"),
]
KEY_STATS = ["xg_per90", "xA_per90", "key_passes_per90", "progressive_passes_per90", "progressive_carries_per90",
             "pressures_per90", "duel_win_pct", "interceptions_per90", "ball_recoveries_per90",
             "passes_final_third_per90", "carry_distance_per90", "pass_completion_pct", "shots_per90"]


def groupe(position):
    if not isinstance(position, str) or not position:
        return None
    if position == "Goalkeeper":
        return "GK"
    if "Back" in position:
        return "DEF"
    if "Defensive Midfield" in position:
        return "CDM"
    if "Midfield" in position:
        return "MID"
    if "Wing" in position or "Forward" in position or "Striker" in position:
        return "ATT"
    return None


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFD", name.lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.replace(" ", "_").replace("'", "").replace("-", "_").replace(".", "")


def _fetch(url: str, dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(url, timeout=90) as r:
        dest.write_bytes(r.read())


def main(raw_root: str = "donnees_statsbomb/masculin") -> None:
    raw = Path(raw_root)
    index = []
    for comp, season, label in COMPETITIONS:
        mf = raw / "matches" / f"{comp}_{season}.json"
        _fetch(f"{BASE}/matches/{comp}/{season}.json", mf)
        index += [(label, m["match_id"]) for m in json.loads(mf.read_text(encoding="utf-8"))]
    with ThreadPoolExecutor(max_workers=12) as ex:
        list(ex.map(lambda j: _fetch(f"{BASE}/events/{j[1]}.json", raw / "events" / f"{j[1]}.json"), index))
    print(f"{len(index)} matchs")

    rows = []
    for label, mid in index:
        ev = json.loads((raw / "events" / f"{mid}.json").read_text(encoding="utf-8"))
        for r in joueuses_match(ev):
            rows.append({"match_id": mid, "competition": label, **r})
    pm = pd.DataFrame(rows)
    pm["groupe"] = pm["position"].map(groupe)

    num = [c for c in pm.columns if c not in ("match_id", "competition", "player_id", "player", "team", "minutes",
                                              "position", "poste", "groupe") and not c.startswith("z_")]
    agg = pm.groupby("player_id").agg(player=("player", "first"), minutes=("minutes", "sum"),
                                      matchs=("match_id", "nunique"), **{c: (c, "sum") for c in num})
    pos_min = pm.dropna(subset=["position"]).groupby(["player_id", "position"])["minutes"].sum().reset_index()
    pos_main = pos_min.sort_values("minutes").groupby("player_id").tail(1).set_index("player_id")["position"]
    agg["position"] = pos_main
    agg["groupe"] = agg["position"].map(groupe)
    comps = pm.groupby("player_id")["competition"].agg(lambda s: sorted(set(s)))

    def p90(x, m):
        return round(float(x) / m * 90, 2) if m > 0 else 0.0

    out = {}
    for pid, a in agg.iterrows():
        m = float(a["minutes"])
        duels = a["tacles"] + a["duels_aeriens"]
        won = a["tacles_gagnes"] + a["duels_aeriens_gagnes"]
        d = {
            "player_name": a["player"], "player_id": int(pid), "position": a["position"], "matches_analyzed": int(a["matchs"]),
            "minutes_played": round(m), "competitions": comps[pid],
            "goals": int(a["buts"]), "xg_total": round(a["xg"], 2), "xg_per90": p90(a["xg"], m),
            "shots_total": int(a["tirs"]), "shots_per90": p90(a["tirs"], m),
            "key_passes": int(a["passes_cles"]), "key_passes_per90": p90(a["passes_cles"], m),
            "xA": round(a["xa"], 2), "xA_per90": p90(a["xa"], m),
            "passes_total": int(a["passes"]), "passes_completed": int(a["passes_reussies"]),
            "pass_completion_pct": round(100 * a["passes_reussies"] / a["passes"], 1) if a["passes"] else None,
            "progressive_passes": int(a["passes_progressives"]), "progressive_passes_per90": p90(a["passes_progressives"], m),
            "passes_final_third": int(a["passes_dernier_tiers"]), "passes_final_third_per90": p90(a["passes_dernier_tiers"], m),
            "progressive_carries": int(a["conduites_progressives"]),
            "progressive_carries_per90": p90(a["conduites_progressives"], m),
            "carry_distance_total": round(a["distance_conduite"]), "carry_distance_per90": p90(a["distance_conduite"], m),
            "pressures": int(a["pressions"]), "pressures_per90": p90(a["pressions"], m),
            "duels_total": int(duels), "duels_won": int(won),
            "duel_win_pct": round(100 * won / duels, 1) if duels else None,
            "interceptions": int(a["interceptions"]), "interceptions_per90": p90(a["interceptions"], m),
            "tackles": int(a["tacles"]), "tackles_per90": p90(a["tacles"], m),
            "ball_recoveries": int(a["recuperations"]), "ball_recoveries_per90": p90(a["recuperations"], m),
            "_groupe": a["groupe"],
        }
        s = slugify(a["player"])
        if s not in out or out[s]["minutes_played"] < d["minutes_played"]:
            out[s] = d

    # Percentiles : joueurs à MIN_MINUTES minutes ou plus, dans leur groupe de postes.
    ref = defaultdict(list)
    for s, d in out.items():
        if d["minutes_played"] >= MIN_MINUTES and d["_groupe"]:
            ref[d["_groupe"]].append(d)
    for g, members in ref.items():
        for stat in KEY_STATS:
            vals = pd.Series([m[stat] for m in members], dtype=float)
            pct = vals.rank(pct=True) * 100
            for m, v, p in zip(members, vals, pct):
                if pd.notna(v):
                    m.setdefault("percentiles", {})["pct_" + stat] = round(float(p), 1)
        for m in members:
            m["percentile_group"] = g
            m["percentile_sample_size"] = len(members)

    if SORTIE.exists():
        shutil.rmtree(SORTIE)
    SORTIE.mkdir(parents=True)
    for s, d in out.items():
        d.pop("_groupe")
        with open(SORTIE / f"{s}.json", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
    n_ref = sum(len(v) for v in ref.values())
    print(f"{len(out)} joueurs ; {n_ref} à {MIN_MINUTES} minutes ou plus avec percentiles ("
          + ", ".join(f"{g} {len(v)}" for g, v in sorted(ref.items())) + f") → {SORTIE}/")


if __name__ == "__main__":
    main(*sys.argv[1:])
