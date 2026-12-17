"""ScoutPro, football féminin : vue de l'application (appelée par app.py).

Fiche en deux pages, inspirée de la structure des rapports SCOUTED (SCOUTED × SkillCorner, « SCOUTED Pro:
Women’s Football Edition », décembre 2026) : une page « données » et une page « œil » remplie par l'analyste
après visionnage. Données : StatsBomb Open Data, quatre championnats 2023/24. Référentiel séparé :
une joueuse n'est comparée qu'à des joueuses du même groupe de postes.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from feminin.donnees import ZONES
from feminin.profils import FAMILLES, INVERSE, LIBELLES, MIN_MINUTES, PROFIL
from jl_ui import C, footer, fr_num, header, kpi, lang, note, plotly_style, rgba, t

DOSSIER = Path("data/feminin")
OEIL = DOSSIER / "oeil"
ALL = "__all__"
POSTES = {"défense": ("Défenseures", "Defenders"), "milieu": ("Milieux", "Midfielders"),
          "attaque": ("Attaquantes et ailières", "Forwards and wingers")}
POSTE_1 = {"défense": ("défenseure", "defender"), "milieu": ("milieu", "midfielder"),
           "attaque": ("attaquante ou ailière", "forward or winger")}
POSITIONS_FR = {
    "Goalkeeper": "Gardienne", "Right Back": "Latérale droite", "Left Back": "Latérale gauche",
    "Right Wing Back": "Piston droit", "Left Wing Back": "Piston gauche", "Center Back": "Défenseure centrale",
    "Right Center Back": "Défenseure centrale droite", "Left Center Back": "Défenseure centrale gauche",
    "Center Defensive Midfield": "Milieu défensive", "Right Defensive Midfield": "Milieu défensive droite",
    "Left Defensive Midfield": "Milieu défensive gauche", "Center Midfield": "Milieu centrale",
    "Right Center Midfield": "Milieu centrale droite", "Left Center Midfield": "Milieu centrale gauche",
    "Right Midfield": "Milieu droite", "Left Midfield": "Milieu gauche", "Right Wing": "Ailière droite",
    "Left Wing": "Ailière gauche", "Center Attacking Midfield": "Milieu offensive",
    "Right Attacking Midfield": "Milieu offensive droite", "Left Attacking Midfield": "Milieu offensive gauche",
    "Center Forward": "Avant-centre", "Right Center Forward": "Attaquante droite",
    "Left Center Forward": "Attaquante gauche", "Secondary Striker": "Second attaquant",
}
EQUIPE = [("pressions", "Pressions par match", "Pressures per match", 0),
          ("passes", "Passes par match", "Passes per match", 0),
          ("pct_passes", "Passes réussies", "Pass completion", 1),
          ("part_passes", "Part des passes du match (possession approchée)", "Share of the match’s passes (possession proxy)", 0),
          ("xg_pour", "xG pour par match", "xG for per match", 2),
          ("xg_contre", "xG contre par match", "xG against per match", 2)]


@st.cache_data
def charger():
    j = pd.read_csv(DOSSIER / "joueuses.csv", index_col="cle")
    e = pd.read_csv(DOSSIER / "equipes.csv")
    return j, e


def lib(s: str) -> str:
    return t(*LIBELLES[s])


def rang(p: float) -> str:
    v = max(1, int(round(p)))
    if lang() == "en":
        suf = "th" if 10 <= v % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(v % 10, "th")
        return f"{v}{suf}"
    return "1er" if v == 1 else f"{v}e"


def valeur(row, s: str) -> str:
    v = row[s + "_90"]
    if s == "pct_passes":
        return fr_num(v, 0, pct=True)
    return fr_num(v, 2 if s == "xg" else 1)


def position_lisible(pos) -> str:
    if not isinstance(pos, str):
        return "—"
    return POSITIONS_FR.get(pos, pos) if lang() == "fr" else pos


def nom_equipe(team: str) -> str:
    return team[:-2] if isinstance(team, str) and team.endswith(" W") else team


# ── éléments de la fiche ─────────────────────────────────────────────────────

def cercle(score: float, legende: str) -> str:
    r, circ = 52, 2 * 3.14159 * 52
    arc = circ * max(0.0, min(score, 100.0)) / 100
    return f"""
<div style="text-align:center">
<svg width="140" height="140" viewBox="0 0 140 140">
  <circle cx="70" cy="70" r="{r}" fill="none" stroke="var(--jl-grid)" stroke-width="10"/>
  <circle cx="70" cy="70" r="{r}" fill="none" stroke="var(--jl-teal)" stroke-width="10" stroke-linecap="round"
          stroke-dasharray="{arc:.1f} {circ:.1f}" transform="rotate(-90 70 70)"/>
  <text x="70" y="80" text-anchor="middle" style="font-family:'DM Serif Display',Georgia,serif;font-size:40px;fill:var(--jl-ink)">{score:.0f}</text>
</svg>
<div style="font-size:0.85rem;color:var(--jl-ink2);margin-top:-0.3rem">{legende}</div></div>"""


def barres_famille(row, stats: list[str], med_label: str) -> str:
    """Barres de percentile ; trait vertical = médiane du groupe (50e) ; valeur par 90 et médiane de la ligue."""
    html = ""
    for s in stats:
        p = float(row["pct_" + s])
        inv = t(" (moins = mieux)", " (fewer = better)") if s in INVERSE else ""
        med = row["med_ligue_" + s]
        med_txt = fr_num(med, 0, pct=True) if s == "pct_passes" else fr_num(med, 2 if s == "xg" else 1)
        html += (
            f'<div style="margin-bottom:9px">'
            f'<div style="display:flex;justify-content:space-between;font-size:0.85rem;color:var(--jl-ink2)">'
            f'<span>{lib(s)}{inv}</span><span><b style="color:var(--jl-ink)">{valeur(row, s)}</b>'
            f' · {med_label} {med_txt}</span></div>'
            f'<div style="position:relative;background:var(--jl-grid);border-radius:3px;height:9px;margin-top:3px">'
            f'<div style="width:{p:.0f}%;background:var(--jl-teal);height:9px;border-radius:3px"></div>'
            f'<div style="position:absolute;left:50%;top:-3px;width:2px;height:15px;background:var(--jl-ink2);opacity:.55"></div>'
            f'</div><div style="text-align:right;font-size:0.8rem;font-weight:700;color:var(--jl-ink)">{rang(p)}</div></div>')
    return html


def terrain_zones(row) -> str:
    """Terrain 3 tiers × 3 couloirs, attaque vers le haut ; % des actions avec ballon de la joueuse."""
    parts = {z: float(row.get("part_" + z, 0) or 0) for z in ZONES}
    mx = max(parts.values()) or 1
    lignes = ""
    for tiers in ("off", "mil", "def"):
        for couloir in ("gauche", "axe", "droite"):
            v = parts[f"{tiers}_{couloir}"]
            a = 0.08 + 0.8 * v / mx
            ink = "#ffffff" if a > 0.55 else "var(--jl-ink)"
            lignes += (f'<div style="background:{rgba(C["teal"], a)};display:flex;align-items:center;justify-content:center;'
                       f'color:{ink};font-weight:700;font-size:0.95rem">{fr_num(v * 100, 0, pct=True)}</div>')
    return f"""
<div style="max-width:250px;margin:auto">
<div style="font-size:0.75rem;color:var(--jl-ink2);text-align:center">{t("↑ sens de l’attaque", "↑ attacking direction")}</div>
<div style="display:grid;grid-template-columns:repeat(3,1fr);grid-template-rows:repeat(3,82px);gap:3px;
            border:2px solid var(--jl-compare);border-radius:6px;padding:3px">{lignes}</div>
<div style="display:flex;justify-content:space-between;font-size:0.75rem;color:var(--jl-ink2)">
<span>{t("gauche", "left")}</span><span>{t("axe", "centre")}</span><span>{t("droite", "right")}</span></div></div>"""


def lecture(row) -> str:
    pcts = {s: float(row["pct_" + s]) for s in PROFIL}
    hauts = sorted(pcts, key=pcts.get, reverse=True)[:3]
    bas = sorted(pcts, key=pcts.get)[:2]
    h = ", ".join(f"{lib(s).lower()} ({rang(pcts[s])})" for s in hauts)
    b = ", ".join(f"{lib(s).lower()} ({rang(pcts[s])})" for s in bas)
    return t(f"<b>Ce qui ressort</b> : {h}. <b>Ce qui ressort le moins</b> : {b}. "
             "Ce sont des fréquences d’actions : la vidéo dit si elles sont bien choisies et bien exécutées.",
             f"<b>What stands out</b>: {h}. <b>What stands out least</b>: {b}. "
             "These are action frequencies: the video tells whether they are well chosen and well executed.")


def charger_oeil(player_id: int) -> dict | None:
    f = OEIL / f"{int(player_id)}.json"
    if not f.exists():
        return None
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        return None
    return d if any(d.get(k) for k in ("style", "forces", "axes", "niveau", "projection")) else None


def bloc_oeil(titre: str, items) -> None:
    st.markdown(f"##### {titre}")
    if isinstance(items, str):
        items = [items]
    if not items:
        st.caption("—")
    for it in items:
        if isinstance(it, dict):
            st.markdown(f"**{it.get('titre', '')}**  \n{it.get('texte', '')}")
        else:
            st.markdown(str(it))


# ── vue ──────────────────────────────────────────────────────────────────────

def render() -> None:
    j, eq = charger()
    med_label = t("médiane", "median")

    with st.sidebar:
        st.markdown("### " + t("Filtres", "Filters"))
        search = st.text_input(t("Recherche", "Search"), placeholder=t("Nom…", "Name…"), key="f_search")
        ligue = st.selectbox(t("Championnat", "League"), [ALL] + sorted(j["ligue"].unique()), key="f_ligue",
                             format_func=lambda v: t("Les quatre", "All four") if v == ALL else v)
        poste = st.selectbox(t("Poste", "Position"), [ALL] + list(POSTES), key="f_poste",
                             format_func=lambda v: t("Tous", "All") if v == ALL else t(*POSTES[v]))
        clubs = sorted(j[j["ligue"] == ligue]["team"].unique() if ligue != ALL else j["team"].unique())
        club = st.selectbox(t("Équipe", "Team"), [ALL] + clubs, key="f_club",
                            format_func=lambda v: t("Toutes", "All") if v == ALL else nom_equipe(v))
        mmin = st.slider(t("Minutes jouées (minimum)", "Minutes played (minimum)"), MIN_MINUTES, 2500, MIN_MINUTES, 100,
                         key="f_min")
        st.caption(t(f"Référentiel : joueuses à {MIN_MINUTES} minutes ou plus, comparées dans leur groupe de postes, "
                     "dans les quatre championnats.",
                     f"Reference: players with {MIN_MINUTES}+ minutes, compared within their position group across "
                     "the four leagues."))

    header("ScoutPro · " + t("football féminin", "women’s football"),
           t("Profils de joueuses pour le recrutement : quatre championnats 2023/24 (WSL, Frauen-Bundesliga, Liga F, "
             "Serie A), données ouvertes StatsBomb. Chaque joueuse est comparée à des joueuses de son poste, jamais à des joueurs.",
             "Player profiles for recruitment: four 2023/24 leagues (WSL, Frauen-Bundesliga, Liga F, Serie A), StatsBomb "
             "open data. Each player is compared with players in her position, never with men."))

    m = j["minutes"] >= mmin
    if search:
        m &= j["joueuse"].str.lower().str.contains(search.lower(), na=False) | \
             j["player"].str.lower().str.contains(search.lower(), na=False)
    if ligue != ALL:
        m &= j["ligue"] == ligue
    if poste != ALL:
        m &= j["poste"] == poste
    if club != ALL:
        m &= j["team"] == club
    f = j[m].sort_values("score", ascending=False)

    col_list, col_fiche = st.columns([1, 2], gap="large")
    with col_list:
        st.markdown(f"**{len(f)}** {t('joueuses', 'players')}")
        if f.empty:
            st.info(t("Aucune joueuse ne correspond.", "No matching player."))
            footer("Données : StatsBomb (Open Data)", "Data: StatsBomb (Open Data)")
            return
        q = st.query_params.get("joueuse")
        options = f.index.tolist()
        defaut = 0
        if q:
            hit = [i for i in options if str(j.loc[i, "player_id"]) == str(q)]
            defaut = options.index(hit[0]) if hit else 0
        cle = st.selectbox(t("Sélectionner", "Select"), options, index=defaut, key="f_sel",
                           format_func=lambda i: f"{j.loc[i, 'joueuse']} · {nom_equipe(j.loc[i, 'team'])}")
        tbl = f[["joueuse", "team", "ligue", "poste", "minutes", "score"]].copy()
        tbl["team"] = tbl["team"].map(nom_equipe)
        tbl["poste"] = tbl["poste"].map(lambda p: t(*POSTE_1[p]))
        tbl.columns = [t("Joueuse", "Player"), t("Équipe", "Team"), t("Ligue", "League"), t("Poste", "Position"),
                       "Min.", t("Score", "Score")]
        st.dataframe(tbl, hide_index=True, width="stretch", height=430, column_config={
            t("Score", "Score"): st.column_config.ProgressColumn(t("Score", "Score"), min_value=0, max_value=100, format="%.0f"),
            "Min.": st.column_config.NumberColumn("Min.", format="%.0f", width="small")})
        note(t("<b>Score</b> : moyenne des 14 percentiles de la fiche (0 à 100), dans le groupe de postes. Il résume "
               "un profil statistique, pas un niveau : une milieu défensive et une ailière ne gagnent pas leurs points "
               "au même endroit.",
               "<b>Score</b>: mean of the card’s 14 percentiles (0 to 100), within the position group. It summarises a "
               "statistical profile, not a level: a holding midfielder and a winger do not earn their points in the same place."))

    r = j.loc[cle]
    grp = j[j["poste"] == r["poste"]]
    with col_fiche:
        st.markdown(f"""
<div class="jl-kpi" style="margin-bottom:0.8rem">
  <div style="font-family:'DM Serif Display',Georgia,serif;font-size:1.9rem;color:var(--jl-ink);line-height:1.1">{r['joueuse']}</div>
  <div style="color:var(--jl-ink2);margin:0.25rem 0 0.4rem 0">{nom_equipe(r['team'])} · {r['ligue']} {r['saison']}
  {(' · ' + r['pays']) if isinstance(r['pays'], str) else ''}</div>
  <span class="jl-tag">{position_lisible(r['position'])}</span>
  <span class="jl-tag">{fr_num(r['minutes'], 0)} min · {int(r['matchs'])} {t('matchs', 'matches')}</span>
  <span class="jl-tag">{t('Comparée à', 'Compared with')} {int(r['n_groupe'])} {t(*POSTES[r['poste']]).lower()}</span>
</div>""", unsafe_allow_html=True)

        onglets = st.tabs([t("Données", "Data"), t("Œil (vidéo)", "Eye test (video)"), t("Comparer", "Compare")])

        # ── page « données » ────────────────────────────────────────────
        with onglets[0]:
            c1, c2 = st.columns([1, 2])
            with c1:
                st.markdown(cercle(r["score"], t("score du profil (0-100)", "profile score (0-100)")), unsafe_allow_html=True)
            with c2:
                fam_cols = st.columns(2)
                for i, (k, (lab, _)) in enumerate(FAMILLES.items()):
                    kpi(fam_cols[i % 2], fr_num(r["fam_" + k], 0), t(*lab))
            note(lecture(r))

            st.markdown(f"#### {t('Percentiles par famille', 'Percentiles by family')}")
            st.caption(t(f"Valeur par 90 minutes, médiane des {t(*POSTES[r['poste']]).lower()} de {r['ligue']}, percentile "
                         "dans le groupe des quatre championnats. Trait vertical : médiane du groupe.",
                         f"Value per 90 minutes, median of {r['ligue']} {t(*POSTES[r['poste']]).lower()}, percentile within "
                         "the four-league group. Vertical mark: group median."))
            fc = st.columns(2)
            for i, (k, (lab, stats)) in enumerate(FAMILLES.items()):
                with fc[i % 2]:
                    st.markdown(f"##### {t(*lab)}")
                    st.markdown(barres_famille(r, stats, med_label), unsafe_allow_html=True)

            z1, z2 = st.columns(2)
            with z1:
                st.markdown(f"#### {t('Zones d’action', 'Area of action')}")
                st.markdown(terrain_zones(r), unsafe_allow_html=True)
                st.caption(t("Part de ses actions avec ballon (passes, conduites, dribbles, tirs, pertes) par zone.",
                             "Share of her on-ball actions (passes, carries, dribbles, shots, losses) by zone."))
            with z2:
                st.markdown(f"#### {t('Son équipe', 'Her team')}")
                e = eq[(eq["team"] == r["team"]) & (eq["ligue"] == r["ligue"])]
                if not e.empty:
                    e = e.iloc[0]
                    n = int(e["n_equipes"])
                    rows = ""
                    for c, fr_l, en_l, dec in EQUIPE:
                        v = e[c] * (100 if c == "part_passes" else 1)
                        txt = fr_num(v, dec, pct=c in ("pct_passes", "part_passes"))
                        rows += (f'<div style="display:flex;justify-content:space-between;padding:6px 0;'
                                 f'border-bottom:1px solid var(--jl-grid);font-size:0.9rem">'
                                 f'<span style="color:var(--jl-ink2)">{t(fr_l, en_l)}</span>'
                                 f'<span style="color:var(--jl-ink)"><b>{txt}</b> · {rang(e["rang_" + c])} '
                                 f'{t("sur", "of")} {n}</span></div>')
                    st.markdown(rows, unsafe_allow_html=True)
                    st.caption(t(f"Rang dans {r['ligue']} : 1er = la valeur la plus haute. Le contexte de l’équipe "
                                 "explique une partie des chiffres de la joueuse (une équipe qui presse peu, des pressions "
                                 "individuelles plus rares).",
                                 f"Rank in {r['ligue']}: 1st = highest value. The team context explains part of the player’s "
                                 "numbers (a team that presses little, fewer individual pressures)."))
                st.markdown(f"#### {t('Profils les plus proches', 'Most similar profiles')}")
                for v in str(r["voisines"]).split(";"):
                    if v and int(v) in j.index:
                        w = j.loc[int(v)]
                        st.markdown(f"- **{w['joueuse']}** · {nom_equipe(w['team'])} ({w['ligue']}) · "
                                    f"{t('score', 'score')} {fr_num(w['score'], 0)}")
                st.caption(t("Distance entre les 14 percentiles, dans le même groupe de postes.",
                             "Distance between the 14 percentiles, within the same position group."))

        # ── page « œil » ────────────────────────────────────────────────
        with onglets[1]:
            o = charger_oeil(r["player_id"])
            if o is None:
                note(t("<b>Page à remplir par l’analyste après visionnage.</b> Rien n’est écrit ici tant que la joueuse "
                       "n’a pas été observée en vidéo : les données disent quoi et combien, la vidéo dit comment et pourquoi.",
                       "<b>Page to be filled in by the analyst after watching her.</b> Nothing is written here until the "
                       "player has been watched on video: data say what and how often, video says how and why."), warn=True)
                st.caption(t(f"Fichier attendu : data/feminin/oeil/{int(r['player_id'])}.json (modèle : data/feminin/oeil/MODELE.json).",
                             f"Expected file: data/feminin/oeil/{int(r['player_id'])}.json (template: data/feminin/oeil/MODELE.json)."))
                st.markdown(t("**Rubriques** : style de jeu · forces · axes de progrès · niveau actuel · projection · "
                              "questions que la vidéo doit trancher.",
                              "**Sections**: playing style · strengths · areas to improve · current level · projection · "
                              "questions the video must settle."))
                st.markdown(f"##### {t('Questions de départ, tirées des données', 'Starting questions, from the data')}")
                pcts = {s: float(r["pct_" + s]) for s in PROFIL}
                for s in sorted(pcts, key=pcts.get, reverse=True)[:2]:
                    st.markdown("- " + t(f"{lib(s)} ({rang(pcts[s])}) : dans quelles situations, et avec quel effet ?",
                                         f"{lib(s)} ({rang(pcts[s])}): in which situations, and with what effect?"))
                s = min(pcts, key=pcts.get)
                st.markdown("- " + t(f"{lib(s)} ({rang(pcts[s])}) : choix de l’équipe, consigne ou limite de la joueuse ?",
                                     f"{lib(s)} ({rang(pcts[s])}): team choice, instruction or a limit of the player?"))
            else:
                st.caption(t(f"Observé par {o.get('auteur', '—')} · {o.get('date', '')} · matchs vus : {o.get('matchs_vus', '—')}",
                             f"Observed by {o.get('auteur', '—')} · {o.get('date', '')} · matches watched: {o.get('matchs_vus', '—')}"))
                a, b, c = st.columns(3)
                with a:
                    bloc_oeil(t("Style de jeu", "Playing style"), o.get("style"))
                with b:
                    bloc_oeil(t("Forces", "Strengths"), o.get("forces"))
                with c:
                    bloc_oeil(t("Axes de progrès", "Areas to improve"), o.get("axes"))
                a, b = st.columns(2)
                with a:
                    bloc_oeil(t("Niveau actuel", "Current level"), o.get("niveau"))
                with b:
                    bloc_oeil(t("Projection", "Projection"), o.get("projection"))

        # ── comparer ────────────────────────────────────────────────────
        with onglets[2]:
            autres = [i for i in grp.sort_values("score", ascending=False).index if i != cle]
            if not autres:
                st.caption("—")
            else:
                vois = [int(v) for v in str(r["voisines"]).split(";") if v]
                defaut = autres.index(vois[0]) if vois and vois[0] in autres else 0
                c2 = st.selectbox(t("Comparer avec", "Compare with"), autres, index=defaut, key="f_cmp",
                                  format_func=lambda i: f"{j.loc[i, 'joueuse']} · {nom_equipe(j.loc[i, 'team'])} ({j.loc[i, 'ligue']})")
                r2 = j.loc[c2]
                labels = [lib(s) for s in PROFIL][::-1]
                fig = go.Figure()
                fig.add_bar(y=labels, x=[r2["pct_" + s] for s in PROFIL][::-1], orientation="h", name=r2["joueuse"],
                            marker_color=C["compare"])
                fig.add_bar(y=labels, x=[r["pct_" + s] for s in PROFIL][::-1], orientation="h", name=r["joueuse"],
                            marker_color=C["teal"])
                fig.update_layout(barmode="group", xaxis=dict(range=[0, 100], title=t("percentile", "percentile")),
                                  legend=dict(orientation="h", y=1.06, traceorder="reversed"), bargap=0.25)
                st.plotly_chart(plotly_style(fig, height=560), width="stretch", theme="streamlit")
                tab = pd.DataFrame({t("Statistique (par 90)", "Stat (per 90)"): [lib(s) for s in PROFIL],
                                    r["joueuse"]: [valeur(r, s) for s in PROFIL],
                                    r2["joueuse"]: [valeur(r2, s) for s in PROFIL]})
                st.dataframe(tab, hide_index=True, width="stretch")

    st.caption(t("Méthode : temps de jeu et statistiques reconstruits à partir des événements, mêmes définitions que les "
                 "études courtes du portfolio (passe ou conduite progressive : au moins 10 yards, environ 9 mètres, vers l’avant, arrivée dans la "
                 "moitié adverse). Structure de fiche inspirée du rapport « SCOUTED Pro: Women’s Football Edition » "
                 "(SCOUTED × SkillCorner, décembre 2026). Limites : une saison, données d’événements sans tracking ni physique.",
                 "Method: playing time and stats rebuilt from event data, same definitions as the portfolio’s short studies "
                 "(progressive pass or carry: at least 10 yards forward, ending in the opposition half). Card structure "
                 "inspired by the “SCOUTED Pro: Women’s Football Edition” report (SCOUTED × SkillCorner, December 2026). "
                 "Limits: one season, event data without tracking or physical data."))
    footer("Données : StatsBomb (Open Data)", "Data: StatsBomb (Open Data)")
