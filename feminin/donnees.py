"""Lecture des événements StatsBomb : une ligne par joueuse et par match, une ligne par équipe et par match.

Les définitions des statistiques sont celles des études courtes en football féminin
(dépôt etudes-football-feminin, module fiabilite.py), pour que les chiffres de ScoutPro
et ceux des études se recoupent : même temps de jeu, mêmes passes progressives, mêmes pertes.

Ajouts propres à ScoutPro :
  - zones : où la joueuse touche le ballon (passes, conduites, dribbles, tirs, pertes),
    sur un terrain découpé en 3 tiers × 3 couloirs, dans le sens de l'attaque ;
  - table équipe × match : passes, pressions, xG pour et contre, part des passes (possession approchée).
"""
from __future__ import annotations

from collections import defaultdict

STATS = {
    "passes": ("Passes tentées", "Passes attempted"),
    "passes_reussies": ("Passes réussies", "Completed passes"),
    "passes_progressives": ("Passes progressives", "Progressive passes"),
    "passes_surface": ("Passes dans la surface", "Passes into the box"),
    "passes_longues": ("Passes longues", "Long passes"),
    "centres": ("Centres", "Crosses"),
    "passes_cles": ("Passes menant à un tir", "Passes leading to a shot"),
    "conduites": ("Conduites de balle", "Carries"),
    "conduites_progressives": ("Conduites progressives", "Progressive carries"),
    "dribbles": ("Dribbles tentés", "Dribbles attempted"),
    "dribbles_reussis": ("Dribbles réussis", "Successful dribbles"),
    "tirs": ("Tirs (hors penalty)", "Shots (excl. penalties)"),
    "xg": ("xG (hors penalty)", "xG (excl. penalties)"),
    "pressions": ("Pressions", "Pressures"),
    "tacles": ("Tacles", "Tackles"),
    "interceptions": ("Interceptions", "Interceptions"),
    "recuperations": ("Récupérations", "Ball recoveries"),
    "degagements": ("Dégagements", "Clearances"),
    "contres": ("Contres", "Blocks"),
    "duels_aeriens": ("Duels aériens", "Aerial duels"),
    "duels_aeriens_gagnes": ("Duels aériens gagnés", "Aerial duels won"),
    "fautes_commises": ("Fautes commises", "Fouls committed"),
    "fautes_subies": ("Fautes subies", "Fouls won"),
    "pertes": ("Pertes de balle", "Ball losses"),
}

# Comptes supplémentaires (rapport de la vue masculine) : hors du profil féminin à 14 statistiques.
EXTRAS = {
    "buts": ("Buts (hors penalty)", "Goals (excl. penalties)"),
    "xa": ("xA : xG des tirs après sa passe", "xA: xG of shots after her pass"),
    "passes_dernier_tiers": ("Passes réussies vers le dernier tiers", "Completed passes into the final third"),
    "distance_conduite": ("Distance en conduite (m)", "Carry distance (m)"),
    "tacles_gagnes": ("Tacles gagnés", "Tackles won"),
}

# Terrain StatsBomb : 120 × 80, attaque vers la droite ; y = 0 est le côté gauche de l'équipe qui attaque.
TIERS = ("def", "mil", "off")
COULOIRS = ("gauche", "axe", "droite")
ZONES = [f"{t}_{c}" for t in TIERS for c in COULOIRS]
ACTIONS_BALLON = {"Pass", "Carry", "Dribble", "Shot", "Miscontrol", "Dispossessed"}


def poste(position: str | None) -> str | None:
    """Groupe de postes des études : gardienne, défense, milieu, attaque."""
    if not position:
        return None
    if position == "Goalkeeper":
        return "gardienne"
    if "Back" in position:
        return "défense"
    if "Midfield" in position:
        return "milieu"
    if "Wing" in position or "Forward" in position or "Striker" in position:
        return "attaque"
    return None


def zone(loc) -> str | None:
    if not loc or len(loc) < 2:
        return None
    x, y = loc[0], loc[1]
    t = TIERS[min(int(x // 40), 2)]
    c = COULOIRS[0 if y < 80 / 3 else 1 if y < 160 / 3 else 2]
    return f"{t}_{c}"


def _t(e) -> float:
    return e["minute"] + e.get("second", 0) / 60


def joueuses_match(events: list[dict]) -> list[dict]:
    """Une ligne par joueuse ayant joué : minutes, poste principal, comptes et zones."""
    end = max((_t(e) for e in events), default=0.0)
    on, off, team, name = {}, {}, {}, {}
    for e in events:
        t = e["type"]["name"]
        if t == "Starting XI":
            for l in e["tactics"]["lineup"]:
                pid = l["player"]["id"]
                on[pid], team[pid], name[pid] = 0.0, e["team"]["name"], l["player"]["name"]
        elif t == "Substitution":
            out_id, in_p = e["player"]["id"], e["substitution"]["replacement"]
            off[out_id] = _t(e)
            on[in_p["id"]], team[in_p["id"]], name[in_p["id"]] = _t(e), e["team"]["name"], in_p["name"]
        else:
            card = (e.get("foul_committed", {}).get("card") or e.get("bad_behaviour", {}).get("card") or {}).get("name")
            if card in ("Red Card", "Second Yellow") and "player" in e:
                off[e["player"]["id"]] = min(off.get(e["player"]["id"], end), _t(e))
    c = defaultdict(lambda: defaultdict(float))
    pos = defaultdict(lambda: defaultdict(int))
    shot_xg = {e["id"]: (e["shot"].get("statsbomb_xg", 0) or 0) for e in events
               if e["type"]["name"] == "Shot" and e["shot"].get("type", {}).get("name") != "Penalty" and "id" in e}
    for e in events:
        if "player" not in e:
            continue
        pid, t = e["player"]["id"], e["type"]["name"]
        if "position" in e:
            pos[pid][e["position"]["name"]] += 1
        k = c[pid]
        x0 = (e.get("location") or [None])[0]
        if t in ACTIONS_BALLON and e.get("period", 1) <= 4:
            z = zone(e.get("location"))
            if z:
                k["z_" + z] += 1
        if t == "Pass":
            p = e.get("pass", {})
            ok = "outcome" not in p
            k["passes"] += 1
            if p.get("type", {}).get("name") == "Throw-in":
                k["passes"] -= 1          # les touches ne comptent pas comme passes
                continue
            ex, ey = (p.get("end_location") or [x0 or 0, 40])[:2]
            k["passes_reussies"] += ok
            k["passes_progressives"] += ok and x0 is not None and ex - x0 >= 10 and ex >= 60
            k["passes_surface"] += ok and ex >= 102 and 18 <= ey <= 62 and not (x0 >= 102 and 18 <= e["location"][1] <= 62)
            k["passes_longues"] += p.get("length", 0) >= 35
            k["centres"] += bool(p.get("cross"))
            k["passes_cles"] += bool(p.get("shot_assist") or p.get("goal_assist"))
            k["xa"] += shot_xg.get(p.get("assisted_shot_id"), 0.0)
            k["passes_dernier_tiers"] += ok and ex >= 80 and (x0 or 0) < 80
            k["duels_aeriens_gagnes"] += bool(p.get("aerial_won"))
            k["duels_aeriens"] += bool(p.get("aerial_won"))
        elif t == "Carry":
            k["conduites"] += 1
            end_c = e.get("carry", {}).get("end_location") or e.get("location") or [x0 or 0, 40]
            ex = end_c[0]
            k["conduites_progressives"] += x0 is not None and ex - x0 >= 10 and ex >= 60
            if e.get("location"):
                k["distance_conduite"] += ((ex - e["location"][0]) ** 2 + (end_c[1] - e["location"][1]) ** 2) ** 0.5 * 0.9144
        elif t == "Dribble":
            k["dribbles"] += 1
            k["dribbles_reussis"] += e.get("dribble", {}).get("outcome", {}).get("name") == "Complete"
        elif t == "Shot":
            s = e.get("shot", {})
            if s.get("type", {}).get("name") != "Penalty":
                k["tirs"] += 1
                k["xg"] += s.get("statsbomb_xg", 0) or 0
                k["buts"] += s.get("outcome", {}).get("name") == "Goal"
            k["duels_aeriens_gagnes"] += bool(s.get("aerial_won"))
            k["duels_aeriens"] += bool(s.get("aerial_won"))
        elif t == "Pressure":
            k["pressions"] += 1
        elif t == "Duel":
            dt = e.get("duel", {}).get("type", {}).get("name")
            k["tacles"] += dt == "Tackle"
            k["tacles_gagnes"] += dt == "Tackle" and e.get("duel", {}).get("outcome", {}).get("name") in (
                "Won", "Success", "Success In Play", "Success Out")
            k["duels_aeriens"] += dt == "Aerial Lost"
        elif t == "Interception":
            k["interceptions"] += 1
        elif t == "Ball Recovery":
            k["recuperations"] += not e.get("ball_recovery", {}).get("recovery_failure", False)
        elif t == "Clearance":
            k["degagements"] += 1
            k["duels_aeriens_gagnes"] += bool(e.get("clearance", {}).get("aerial_won"))
            k["duels_aeriens"] += bool(e.get("clearance", {}).get("aerial_won"))
        elif t == "Block":
            k["contres"] += 1
        elif t == "Foul Committed":
            k["fautes_commises"] += 1
        elif t == "Foul Won":
            k["fautes_subies"] += 1
        elif t in ("Dispossessed", "Miscontrol"):
            k["pertes"] += 1
            if t == "Miscontrol":
                k["duels_aeriens_gagnes"] += bool(e.get("miscontrol", {}).get("aerial_won"))
                k["duels_aeriens"] += bool(e.get("miscontrol", {}).get("aerial_won"))
    rows = []
    for pid, start in on.items():
        minutes = max(0.0, off.get(pid, end) - start)
        if minutes <= 0:
            continue
        main = max(pos[pid], key=pos[pid].get) if pos[pid] else None
        row = {"player_id": pid, "player": name[pid], "team": team[pid], "minutes": round(minutes, 2),
               "position": main, "poste": poste(main)}
        row.update({s: float(c[pid].get(s, 0.0)) for s in STATS})
        row.update({s: float(c[pid].get(s, 0.0)) for s in EXTRAS})
        row.update({"z_" + z: float(c[pid].get("z_" + z, 0.0)) for z in ZONES})
        rows.append(row)
    return rows


def equipes_match(events: list[dict]) -> list[dict]:
    """Une ligne par équipe : passes, passes réussies, pressions, xG pour (hors penalty)."""
    d = defaultdict(lambda: defaultdict(float))
    for e in events:
        if e.get("period", 1) > 4 or "team" not in e:
            continue
        k, t = d[e["team"]["name"]], e["type"]["name"]
        if t == "Pass" and e.get("pass", {}).get("type", {}).get("name") != "Throw-in":
            k["passes"] += 1
            k["passes_reussies"] += "outcome" not in e["pass"]
        elif t == "Pressure":
            k["pressions"] += 1
        elif t == "Shot" and e["shot"].get("type", {}).get("name") != "Penalty":
            k["xg"] += e["shot"].get("statsbomb_xg", 0) or 0
    teams = list(d)
    rows = []
    for tm in teams:
        other = [o for o in teams if o != tm]
        opp = d[other[0]] if other else defaultdict(float)
        tot = d[tm]["passes"] + opp["passes"]
        rows.append({"team": tm, "passes": d[tm]["passes"], "passes_reussies": d[tm]["passes_reussies"],
                     "pressions": d[tm]["pressions"], "xg_pour": d[tm]["xg"], "xg_contre": opp["xg"],
                     "part_passes": d[tm]["passes"] / tot if tot else 0.5})
    return rows
