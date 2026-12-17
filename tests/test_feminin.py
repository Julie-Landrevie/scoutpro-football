"""Tests de la partie football féminin (événements fictifs, plus un contrôle sur les données publiées)."""
from pathlib import Path

import pandas as pd
import pytest

from feminin.donnees import equipes_match, joueuses_match, poste, zone
from feminin.profils import PROFIL, construire, percentiles, saisons, voisines

ROOT = Path(__file__).resolve().parents[1]


def ev(t, team="A", pid=None, minute=10, **kw):
    e = {"type": {"name": t}, "team": {"name": team}, "minute": minute, "second": 0, "period": 1 if minute < 45 else 2}
    if pid is not None:
        e["player"] = {"id": pid, "name": f"J{pid}"}
        e["position"] = {"name": kw.pop("position", "Left Wing")}
    e.update(kw)
    return e


def match():
    xi_a = {"type": {"name": "Starting XI"}, "team": {"name": "A"}, "minute": 0, "second": 0, "period": 1,
            "tactics": {"lineup": [{"player": {"id": 1, "name": "J1"}}, {"player": {"id": 2, "name": "J2"}}]}}
    xi_b = {"type": {"name": "Starting XI"}, "team": {"name": "B"}, "minute": 0, "second": 0, "period": 1,
            "tactics": {"lineup": [{"player": {"id": 3, "name": "J3"}}]}}
    return [
        xi_a, xi_b,
        ev("Pass", pid=1, location=[50, 10], **{"pass": {"end_location": [65, 10], "length": 15}}),   # progressive
        ev("Pass", pid=1, location=[50, 10], **{"pass": {"end_location": [55, 10], "length": 5}}),    # non
        ev("Pass", pid=1, location=[50, 10], **{"pass": {"end_location": [70, 10], "outcome": {"name": "Incomplete"}}}),
        ev("Pass", pid=1, location=[50, 0], **{"pass": {"end_location": [70, 5], "type": {"name": "Throw-in"}}}),
        ev("Carry", pid=1, location=[85, 70], carry={"end_location": [100, 70]}),
        ev("Dispossessed", pid=1, location=[90, 40]),
        ev("Pressure", team="B", pid=3, position="Center Back", location=[30, 40]),
        ev("Shot", team="B", pid=3, position="Center Back", location=[100, 40],
           shot={"statsbomb_xg": 0.3, "type": {"name": "Open Play"}, "outcome": {"name": "Saved"}}),
        ev("Shot", team="B", pid=3, position="Center Back", location=[108, 40],
           shot={"statsbomb_xg": 0.78, "type": {"name": "Penalty"}, "outcome": {"name": "Goal"}}),
        {"type": {"name": "Substitution"}, "team": {"name": "A"}, "minute": 60, "second": 0, "period": 2,
         "player": {"id": 2, "name": "J2"}, "substitution": {"replacement": {"id": 4, "name": "J4"}}},
        ev("Pass", pid=4, minute=89, position="Center Forward", location=[60, 40], **{"pass": {"end_location": [61, 40]}}),
    ]


def test_minutes_et_comptes():
    rows = {r["player_id"]: r for r in joueuses_match(match())}
    assert rows[1]["minutes"] == 89 and rows[2]["minutes"] == 60 and rows[4]["minutes"] == 29
    assert rows[1]["passes"] == 3 and rows[1]["passes_reussies"] == 2       # touche exclue
    assert rows[1]["passes_progressives"] == 1 and rows[1]["conduites_progressives"] == 1
    assert rows[1]["pertes"] == 1 and rows[3]["pressions"] == 1
    assert rows[3]["tirs"] == 1 and rows[3]["xg"] == pytest.approx(0.3)      # penalty exclu
    assert rows[1]["poste"] == "attaque" and rows[3]["poste"] == "défense"


def test_zones():
    assert zone([10, 10]) == "def_gauche" and zone([60, 40]) == "mil_axe" and zone([119, 79]) == "off_droite"
    rows = {r["player_id"]: r for r in joueuses_match(match())}
    assert rows[1]["z_mil_gauche"] == 4 and rows[1]["z_off_droite"] == 1 and rows[1]["z_off_axe"] == 1


def test_postes():
    assert poste("Goalkeeper") == "gardienne" and poste("Right Wing Back") == "défense"
    assert poste("Center Attacking Midfield") == "milieu" and poste("Secondary Striker") == "attaque"


def test_equipes():
    rows = {r["team"]: r for r in equipes_match(match())}
    assert rows["B"]["pressions"] == 1 and rows["A"]["xg_contre"] == pytest.approx(0.3)
    assert rows["A"]["part_passes"] == 1.0


def _pm(n=6):
    rows = []
    for i in range(n):
        for m in range(10):
            r = {"match_id": m, "player_id": i, "player": f"J{i}", "team": "A", "ligue": "L", "saison": "S",
                 "minutes": 90.0, "position": "Left Wing", "poste": "attaque"}
            r.update({s: 0.0 for s in ["passes", "passes_reussies", "passes_progressives", "passes_surface",
                                       "passes_longues", "centres", "passes_cles", "conduites", "conduites_progressives",
                                       "dribbles", "dribbles_reussis", "tirs", "xg", "pressions", "tacles", "interceptions",
                                       "recuperations", "degagements", "contres", "duels_aeriens", "duels_aeriens_gagnes",
                                       "fautes_commises", "fautes_subies", "pertes"]})
            r.update({"passes": 20.0, "passes_reussies": 10.0 + i, "pertes": float(i), "pressions": float(i)})
            r.update({"z_" + z: 1.0 for z in ["def_gauche", "def_axe", "def_droite", "mil_gauche", "mil_axe",
                                               "mil_droite", "off_gauche", "off_axe", "off_droite"]})
            rows.append(r)
    return pd.DataFrame(rows)


def test_seuil_minutes_et_par90():
    pm = _pm()
    pm.loc[pm.player_id == 0, "minutes"] = 80.0          # 800 min < 900
    s = saisons(pm)
    assert 0 not in s.player_id.values and len(s) == 5
    assert s.loc[s.player_id == 3, "pressions_90"].iat[0] == pytest.approx(3.0)
    assert s.loc[s.player_id == 3, "pct_passes_90"].iat[0] == pytest.approx(65.0)


def test_percentiles_pertes_inversees_et_voisines():
    p = voisines(percentiles(saisons(_pm())))
    best = p.loc[p.player_id == 0]
    assert best["pct_pertes"].iat[0] == 100.0                    # le moins de pertes = meilleur percentile
    assert p.loc[p.player_id == 5, "pct_pressions"].iat[0] == 100.0
    assert p["score"].between(0, 100).all() and len(PROFIL) == 14
    v = p.loc[p.player_id == 2, "voisines"].iat[0].split(";")
    assert len(v) == 3 and str(p.index[p.player_id == 2][0]) not in v


def test_construire_contexte():
    em = pd.DataFrame([{"match_id": m, "ligue": "L", "saison": "S", "team": tm, "passes": 400.0 + 100 * (tm == "A"),
                        "passes_reussies": 300.0, "pressions": 150.0 + 20 * (tm == "B"), "xg_pour": 1.0,
                        "xg_contre": 1.0, "part_passes": 0.5} for m in range(3) for tm in "AB"])
    _, eq = construire(_pm(), em)
    a = eq.set_index("team").loc["A"]
    assert a["rang_passes"] == 1 and a["rang_pressions"] == 2 and a["n_equipes"] == 2


@pytest.mark.skipif(not (ROOT / "data/feminin/joueuses.csv").exists(), reason="données non construites")
def test_donnees_publiees_fiche_caicedo():
    """Contrôle : les chiffres de la fiche Linda Caicedo (16/12/2026) sont retrouvés par l'application."""
    j = pd.read_csv(ROOT / "data/feminin/joueuses.csv", index_col="cle")
    assert (j.poste == "attaque").sum() == 161
    r = j[j.player_id == 386339].iloc[0]
    assert round(r.conduites_progressives_90, 1) == 7.3 and round(r.pct_conduites_progressives) == 98
    assert round(r.pressions_90, 1) == 10.6 and r.pct_pressions < 1
    assert round(r.pct_passes_90) == 87 and r.pct_pct_passes == 100
    assert round(r.pct_passes_progressives) == 89 and round(r.pct_pertes) == 17
    assert round(r.med_ligue_pressions, 1) == 19.1


def test_vue_masculine_xa_buts_et_postes():
    from construire_masculin import groupe
    assert groupe("Goalkeeper") == "GK" and groupe("Left Back") == "DEF" and groupe("Center Defensive Midfield") == "CDM"
    assert groupe("Right Midfield") == "MID" and groupe("Center Forward") == "ATT" and groupe(float("nan")) is None
    evs = match()
    evs[2]["pass"]["assisted_shot_id"] = "s1"
    evs[9]["id"] = "s1"                                           # tir non-penalty à 0,3 xG après la passe de J1
    evs[9]["team"] = {"name": "A"}
    evs[9]["shot"]["outcome"] = {"name": "Goal"}
    rows = {r["player_id"]: r for r in joueuses_match(evs)}
    assert rows[1]["xa"] == pytest.approx(0.3) and rows[3]["buts"] == 1
    assert rows[1]["passes_dernier_tiers"] == 0 and rows[1]["distance_conduite"] == pytest.approx(15 * 0.9144)


@pytest.mark.skipif(not (ROOT / "data/enriched/lionel_andres_messi_cuccittini.json").exists(), reason="données absentes")
def test_vue_masculine_par_90_sur_les_minutes():
    import json
    d = json.loads((ROOT / "data/enriched/lionel_andres_messi_cuccittini.json").read_text(encoding="utf-8"))
    assert d["xg_per90"] == pytest.approx(d["xg_total"] / d["minutes_played"] * 90, abs=0.01)
    assert d["percentile_group"] == "ATT" and d["minutes_played"] > 40000
