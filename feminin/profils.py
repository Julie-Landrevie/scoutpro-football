"""Profils de joueuses : saison par 90 minutes, percentiles par poste, score, profils proches, contexte d'équipe.

Référentiel séparé : une joueuse n'est comparée qu'à des joueuses du même groupe de postes,
dans les quatre championnats féminins 2023/24 (jamais à des joueurs).

Règles (les mêmes que la fiche Caicedo du 16/12/2026) :
  - une ligne par joueuse, équipe et saison ; 900 minutes au moins ;
  - poste = le groupe de postes le plus fréquent sur ses matchs (défense, milieu, attaque) ;
    les gardiennes ne sont pas profilées (ces statistiques ne les décrivent pas) ;
  - percentile = rang dans le groupe (0 à 100) ; pour les pertes de balle, moins = mieux ;
  - score = moyenne des 14 percentiles ; familles = moyenne des percentiles de la famille.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .donnees import STATS, ZONES

MIN_MINUTES = 900
POSTES = ["défense", "milieu", "attaque"]

FAMILLES = {
    "passe": (("Passe", "Passing"), ["passes_reussies", "pct_passes", "passes_progressives", "passes_surface"]),
    "creation": (("Création et tir", "Creating and shooting"), ["passes_cles", "xg", "tirs"]),
    "ballon": (("Porter le ballon", "Ball carrying"), ["conduites_progressives", "dribbles_reussis", "pertes"]),
    "defense": (("Défendre", "Defending"), ["pressions", "recuperations", "tacles", "interceptions"]),
}
PROFIL = [s for _, (_, stats) in FAMILLES.items() for s in stats]
INVERSE = {"pertes"}
LIBELLES = dict(STATS, pct_passes=("Taux de passes réussies", "Pass completion rate"))


def saisons(pm: pd.DataFrame, min_minutes: int = MIN_MINUTES) -> pd.DataFrame:
    """pm : table joueuse × match (avec colonnes ligue, saison). Renvoie une ligne par joueuse, équipe et saison."""
    keys = ["player_id", "team", "ligue", "saison"]
    agg = (pm.groupby(keys)
             .agg(player=("player", "first"), minutes=("minutes", "sum"), matchs=("match_id", "nunique"),
                  poste=("poste", lambda s: s.dropna().mode().iat[0] if s.notna().any() else None),
                  position=("position", lambda s: s.dropna().mode().iat[0] if s.notna().any() else None),
                  **{c: (c, "sum") for c in list(STATS) + ["z_" + z for z in ZONES]})
             .reset_index())
    agg = agg[(agg["minutes"] >= min_minutes) & agg["poste"].isin(POSTES)].copy()
    for s in STATS:
        agg[s + "_90"] = agg[s] / agg["minutes"] * 90
    agg["pct_passes_90"] = np.where(agg["passes"] > 0, agg["passes_reussies"] / agg["passes"].clip(lower=1) * 100, np.nan)
    touches = agg[["z_" + z for z in ZONES]].sum(axis=1).replace(0, np.nan)
    for z in ZONES:
        agg["part_" + z] = agg["z_" + z] / touches
    return agg.reset_index(drop=True)


def percentiles(agg: pd.DataFrame) -> pd.DataFrame:
    """Percentiles par groupe de postes, score, familles et médiane de la ligue pour chaque statistique."""
    out = agg.copy()
    for s in PROFIL:
        v = out[s + "_90"] * (-1 if s in INVERSE else 1)
        out["pct_" + s] = v.groupby(out["poste"]).rank(pct=True) * 100
        out["med_ligue_" + s] = out.groupby(["ligue", "poste"])[s + "_90"].transform("median")
    out["score"] = out[["pct_" + s for s in PROFIL]].mean(axis=1)
    for k, (_, stats) in FAMILLES.items():
        out["fam_" + k] = out[["pct_" + s for s in stats]].mean(axis=1)
    out["n_groupe"] = out.groupby("poste")["player_id"].transform("size")
    return out


def voisines(prof: pd.DataFrame, n: int = 3) -> pd.DataFrame:
    """Profils les plus proches : distance entre les 14 percentiles, dans le même groupe de postes."""
    out = prof.copy()
    out["voisines"] = ""
    cols = ["pct_" + s for s in PROFIL]
    for _, g in out.groupby("poste"):
        m = g[cols].to_numpy()
        for i, idx in enumerate(g.index):
            d = np.sqrt(((m - m[i]) ** 2).sum(axis=1))
            d[i] = np.inf
            order = np.argsort(d)[:n]
            out.at[idx, "voisines"] = ";".join(str(g.index[j]) for j in order)
    return out


def contexte_equipes(em: pd.DataFrame) -> pd.DataFrame:
    """em : table équipe × match (avec ligue, saison). Moyennes par match et rang dans la ligue (1 = le plus)."""
    keys = ["team", "ligue", "saison"]
    g = em.groupby(keys).agg(matchs=("match_id", "nunique"), passes=("passes", "mean"),
                             passes_reussies=("passes_reussies", "sum"), passes_tot=("passes", "sum"),
                             pressions=("pressions", "mean"), xg_pour=("xg_pour", "mean"),
                             xg_contre=("xg_contre", "mean"), part_passes=("part_passes", "mean")).reset_index()
    g["pct_passes"] = g["passes_reussies"] / g["passes_tot"] * 100
    g = g.drop(columns=["passes_reussies", "passes_tot"])
    for c in ["passes", "pressions", "xg_pour", "xg_contre", "part_passes", "pct_passes"]:
        g["rang_" + c] = g.groupby(["ligue", "saison"])[c].rank(ascending=False, method="min").astype(int)
    g["n_equipes"] = g.groupby(["ligue", "saison"])["team"].transform("size")
    return g


def construire(pm: pd.DataFrame, em: pd.DataFrame, min_minutes: int = MIN_MINUTES):
    prof = voisines(percentiles(saisons(pm, min_minutes)))
    return prof, contexte_equipes(em)
