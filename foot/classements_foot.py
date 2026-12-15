#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/classements_foot.py — paquet 987 : classements, résultats, statistiques de compétition, buteurs, passeurs,
cartons et chronologie des matchs (Lucas, 14/12/2026 : « le plus complet possible, à l'image de TennisExplorer mais
pour le foot »). Des FAITS descriptifs, visibles par tous : rien ici n'entre dans un % de l'algo ni dans une étude.
Fonctions pures (aucun fichier lu ni écrit), sans numpy.

RÈGLE DU CLASSEMENT (écrite avant le code)
  3 points la victoire, 1 le nul, 0 la défaite. Départage, dans l'ordre : points, différence de buts, buts marqués,
  puis ordre alphabétique (pour un affichage stable). Les confrontations directes ne sont PAS appliquées et les
  pénalités de points (retraits décidés par une ligue) ne sont PAS connues de nos sources : le classement officiel
  peut différer d'un rang ; la page le dit en petit. Forme : les 5 derniers matchs, du plus ancien au plus récent
  (V, N, D). Saison : du 1er juillet au 30 juin ; un championnat d'été (année civile) : du 1er janvier au 31 décembre.
  Coupes d'Europe : classement unique de la phase de ligue (format à 36 équipes, depuis 2024-25) sur les matchs joués
  du 1er septembre au 31 janvier ; avant 2024-25 (phases de groupes), pas de classement unique.

JOUEURS : buteurs (buts marqués, penalties compris et comptés à part ; un but contre son camp n'est crédité à aucun
buteur), passeurs (quand le résumé ESPN du match donne la passe décisive), cartons jaunes et rouges ; classés par
total puis par nom. D'après les tableaux ESPN : un match sans chronologie ne compte pas, la page affiche le nombre de
matchs comptés.

988 — SUITE
  SAISON AFFICHÉE (saison_affichee) : un championnat d'hiver, du 1er juillet au 30 juin (« 2026-27 ») ; un championnat
  d'été (Norvège, Suède, Irlande, Finlande, Kazakhstan, Biélorussie), l'ANNÉE CIVILE (« 2026 ») — et tant que la
  nouvelle année n'a aucun match joué, le classement final de l'année précédente reste affiché, avec son étiquette.
  RECORDS DE LA SAISON (records) : la plus large victoire (à écart égal, le plus de buts, puis la plus ancienne), le
  match avec le plus de buts (à égalité, le plus ancien), et les plus longues séries de la saison — victoires de
  suite, matchs sans défaite, matchs sans victoire — d'au moins 2 matchs (à égalité, la série finie le plus tôt, puis
  l'ordre alphabétique). Descriptif seulement.
  JOUEURS DES SAISONS PASSÉES (saisons_passees) : d'après les totaux de foot/brut/joueurs_historique.json.gz ; seules
  les saisons LUES EN ENTIER sont publiées, les 10 dernières ; par saison les 10 meilleurs buteurs et passeurs, les
  5 joueurs les plus avertis et les plus exclus, et pour chaque équipe de la saison en cours ses 3 meilleurs buteurs
  des 5 dernières saisons. La page dit pour combien de matchs la chronologie et les passes décisives sont connues.
"""
from __future__ import annotations

import datetime as dt

TOP_JOUEURS = 25
SAISONS_PUBLIEES, TOP_SAISON, TOP_CARTONS, SAISONS_EQUIPE, TOP_EQUIPE = 10, 10, 5, 5, 3      # 988 : saisons passées
SERIE_MIN = 2
PHASE_DE_LIGUE_DEPUIS = 2024
NOTE_CLASSEMENT = {"fr": "Départage : points, différence de buts, buts marqués. Confrontations directes et pénalités de "
                         "points non prises en compte : le classement officiel peut différer.",
                   "en": "Tie-break: points, goal difference, goals scored. Head-to-head and points deductions are not "
                         "applied: the official table may differ."}


def debut_saison(jour: dt.date, ete: bool = False) -> str:
    if ete:
        return f"{jour.year}-01-01"
    return f"{jour.year if jour.month >= 7 else jour.year - 1}-07-01"


def lignes_saison(doc: dict, jour: dt.date, ete: bool = False) -> list:
    """Les matchs joués de la saison en cours d'un document de collecte_foot, triés par date."""
    debut = debut_saison(jour, ete)
    out = [r for lignes in (doc or {}).get("saisons", {}).values() for r in lignes
           if debut <= r[0] <= jour.isoformat() and r[4] is not None and r[5] is not None]
    out.sort(key=lambda r: (r[0], r[1] or "", r[2]))
    return out


def classement(matchs: list) -> list[dict]:
    """matchs = [(date, domicile, extérieur, buts dom, buts ext)] (ou des lignes de collecte_foot) → le classement
    [{"e", "j", "g", "n", "p", "bp", "bc", "diff", "pts", "forme"}], rang = position dans la liste."""
    t: dict = {}
    for m in sorted(((r[0], r[2], r[3], r[4], r[5]) if len(r) > 5 else tuple(r) for r in matchs), key=lambda m: m[0]):
        _, dom, ext, x, y = m
        if x is None or y is None:
            continue
        for e, gf, ga in ((dom, int(x), int(y)), (ext, int(y), int(x))):
            v = t.setdefault(e, {"e": e, "j": 0, "g": 0, "n": 0, "p": 0, "bp": 0, "bc": 0, "pts": 0, "f": []})
            v["j"] += 1
            v["bp"] += gf
            v["bc"] += ga
            r = "V" if gf > ga else ("N" if gf == ga else "D")
            v["g" if r == "V" else ("n" if r == "N" else "p")] += 1
            v["pts"] += 3 if r == "V" else (1 if r == "N" else 0)
            v["f"].append(r)
    out = []
    for v in t.values():
        out.append({"e": v["e"], "j": v["j"], "g": v["g"], "n": v["n"], "p": v["p"], "bp": v["bp"], "bc": v["bc"],
                    "diff": v["bp"] - v["bc"], "pts": v["pts"], "forme": "".join(v["f"][-5:])})
    out.sort(key=lambda v: (-v["pts"], -v["diff"], -v["bp"], v["e"]))
    return out


def stats_competition(matchs: list) -> dict:
    """Buts par match, % de victoires à domicile / nuls / victoires à l'extérieur, plus de 2,5 buts, les deux marquent."""
    ms = [((r[4], r[5]) if len(r) > 5 else (r[3], r[4])) for r in matchs]
    ms = [(int(x), int(y)) for x, y in ms if x is not None and y is not None]
    n = len(ms)
    if not n:
        return {"n": 0}
    pc = lambda k: round(100.0 * k / n, 1)                                        # noqa: E731
    return {"n": n, "buts": round(sum(x + y for x, y in ms) / n + 1e-9, 2), "dom": pc(sum(x > y for x, y in ms)),
            "nul": pc(sum(x == y for x, y in ms)), "ext": pc(sum(x < y for x, y in ms)),
            "plus25": pc(sum(x + y > 2.5 for x, y in ms)), "btts": pc(sum(x > 0 and y > 0 for x, y in ms))}


def historique(doc: dict, equipes, saison_en_cours: str) -> dict:
    """{équipe: [[saison, rang final, points, matchs]]} pour les saisons TERMINÉES du document (les plus récentes
    d'abord), d'après la règle du classement ci-dessus (étiquette de saison de football-data)."""
    equipes = set(equipes)
    out: dict = {e: [] for e in equipes}
    for s in sorted((doc or {}).get("saisons", {}), key=lambda s: (int(s[:2]) + (0 if int(s[:2]) < 90 else -100)), reverse=True):
        if s == saison_en_cours:
            continue
        cl = classement(doc["saisons"][s])
        for k, v in enumerate(cl):
            if v["e"] in equipes:
                out[v["e"]].append([s, k + 1, v["pts"], v["j"]])
    return {e: v for e, v in out.items() if v}


def phase_de_ligue(matchs: list, jour: dt.date) -> list[dict] | None:
    """Le classement de la phase de ligue d'une coupe cette saison, ou None (ancien format, ou pas encore de match).
    matchs = [(date, domicile, extérieur, buts dom, buts ext)] de la coupe."""
    a = jour.year if jour.month >= 7 else jour.year - 1
    if a < PHASE_DE_LIGUE_DEPUIS:
        return None
    ms = [m for m in matchs if f"{a}-09-01" <= m[0] <= f"{a + 1}-01-31" and m[0] <= jour.isoformat()]
    return classement(ms) if ms else None


def phase_de_ligue_matchs(matchs: list, jour: dt.date) -> list:
    """1012 : les matchs que phase_de_ligue classe (même fenêtre), pour les classements par lieu et l'évolution."""
    a = jour.year if jour.month >= 7 else jour.year - 1
    if a < PHASE_DE_LIGUE_DEPUIS:
        return []
    return [m for m in matchs if f"{a}-09-01" <= m[0] <= f"{a + 1}-01-31" and m[0] <= jour.isoformat()]


def _cinq(m) -> tuple:
    return (m[0], m[2], m[3], m[4], m[5]) if len(m) > 5 else tuple(m)


def lieux(matchs: list) -> dict:
    """1012 — CLASSEMENTS PAR LIEU : {"dom": [[équipe, j, g, n, p, bp, bc, pts, forme]], "ext": […]} — le classement
    des seuls matchs joués à domicile, puis des seuls matchs joués à l'extérieur, calculés depuis nos résultats avec
    la règle du classement (points, différence de buts, buts marqués, ordre alphabétique). Une équipe sans match dans
    un lieu n'y figure pas."""
    ms = [m for m in (_cinq(r) for r in matchs) if m[3] is not None and m[4] is not None]
    out = {}
    for lieu, cote in (("dom", 1), ("ext", 2)):
        vus = [(m[0], m[cote], "", int(m[3]), int(m[4])) if cote == 1 else (m[0], "", m[cote], int(m[3]), int(m[4])) for m in ms]
        out[lieu] = [[v["e"], v["j"], v["g"], v["n"], v["p"], v["bp"], v["bc"], v["pts"], v["forme"]]
                     for v in classement(vus) if v["e"] != ""]
    return out


EVOLUTION_MAX = 60                                       # journées au plus (au-delà : rien, la page n'affiche pas de courbe)


def evolution(matchs: list) -> dict | None:
    """1012 — ÉVOLUTION DU RANG : {"n": journées, "rangs": {équipe: [rang après sa 1re journée, …]}}.
    Nos sources ne numérotent pas les journées : la « journée k » est l'état du classement quand chaque équipe a joué
    ses k premiers matchs (une équipe qui en a joué moins compte tous les siens) — un match reporté ne déforme donc
    pas la courbe. Rang selon la règle du classement (points, différence de buts, buts marqués, ordre alphabétique) ;
    la dernière journée redonne le classement calculé. La courbe d'une équipe s'arrête à son dernier match joué.
    None s'il n'y a pas au moins deux journées et deux équipes."""
    ms = sorted((m for m in (_cinq(r) for r in matchs) if m[3] is not None and m[4] is not None), key=lambda m: m[0])
    par: dict = {}
    for _, dom, ext, x, y in ms:
        x, y = int(x), int(y)
        par.setdefault(dom, []).append((x, y))
        par.setdefault(ext, []).append((y, x))
    n = max((len(v) for v in par.values()), default=0)
    if n < 2 or len(par) < 2 or n > EVOLUTION_MAX:
        return None
    cumul = {e: [0, 0, 0] for e in par}                   # points, différence, buts marqués
    rangs: dict = {e: [] for e in par}
    for k in range(n):
        for e, L in par.items():
            if k < len(L):
                a, b = L[k]
                c = cumul[e]
                c[0] += 3 if a > b else (1 if a == b else 0)
                c[1] += a - b
                c[2] += a
        ordre = sorted(par, key=lambda e: (-cumul[e][0], -cumul[e][1], -cumul[e][2], e))
        for r, e in enumerate(ordre):
            if k < len(par[e]):
                rangs[e].append(r + 1)
    return {"n": n, "rangs": rangs}


def _top(compte: dict, extra: dict | None = None, n: int = TOP_JOUEURS) -> list:
    L = sorted(compte.items(), key=lambda kv: (-kv[1], kv[0][0], kv[0][1]))[:n]
    return [[nom, eq, k] + ([extra.get((nom, eq), 0)] if extra is not None else []) for (nom, eq), k in L]


def joueurs(matchs: list[dict], equipe=lambda nom: nom) -> dict:
    """matchs = [{"dom", "ext", "ev": [[minute, texte, type, côté, joueur, passeur]]}] (foot/brut/joueurs.json.gz) →
    {"n": matchs avec chronologie, "buteurs": [[joueur, équipe, buts, dont penalties]], "passeurs": [[joueur, équipe,
    passes]], "jaunes": […], "rouges": […]}. equipe : traduit le nom ESPN d'une équipe en nom du site."""
    buts, pens, passes, jaunes, rouges, n = {}, {}, {}, {}, {}, 0
    for m in matchs:
        ev = m.get("ev") or []
        if not ev:
            continue
        n += 1
        for e in ev:
            if not isinstance(e, (list, tuple)) or len(e) < 6 or not e[4] or e[3] not in ("dom", "ext"):
                continue
            cle = (str(e[4]), str(equipe(m["dom"] if e[3] == "dom" else m["ext"])))
            if e[2] in ("but", "pen"):
                buts[cle] = buts.get(cle, 0) + 1
                if e[2] == "pen":
                    pens[cle] = pens.get(cle, 0) + 1
                if e[5]:
                    cp = (str(e[5]), cle[1])
                    passes[cp] = passes.get(cp, 0) + 1
            elif e[2] == "jaune":
                jaunes[cle] = jaunes.get(cle, 0) + 1
            elif e[2] == "rouge":
                rouges[cle] = rouges.get(cle, 0) + 1
    return {"n": n, "buteurs": _top(buts, pens), "passeurs": _top(passes), "jaunes": _top(jaunes), "rouges": _top(rouges)}


def chrono(v: dict) -> dict:
    """Ce que la page affiche d'un match terminé : {"ev": [[texte de la minute, type, côté, joueur, passeur]], "st":
    {statistique: [dom, ext]}, "mt": [dom, ext]} — seulement les clés présentes et bien formées."""
    out: dict = {}
    ev = [[str(e[1] or (f"{e[0]}'" if e[0] is not None else "")), str(e[2]), str(e[3]), str(e[4] or ""), str(e[5] or "")]
          for e in (v.get("ev") or []) if isinstance(e, (list, tuple)) and len(e) >= 6
          and e[2] in ("but", "pen", "csc", "jaune", "rouge")]
    if ev:
        out["ev"] = ev
    st = {k: [x[0], x[1]] for k, x in (v.get("st") or {}).items()
          if isinstance(x, (list, tuple)) and len(x) == 2 and all(isinstance(y, (int, float)) for y in x)}
    if st:
        out["st"] = st
    mt = v.get("mt")
    if isinstance(mt, (list, tuple)) and len(mt) == 2 and all(isinstance(y, int) for y in mt):
        out["mt"] = [mt[0], mt[1]]
    return out


def face_a_face(doc: dict, dom: str, ext: str, avant: str, n: int = 8) -> dict | None:
    """Toutes les confrontations connues des deux équipes dans ce championnat avant le jour `avant` : le bilan vu de
    `dom` et les `n` dernières."""
    L = sorted((r for lignes in (doc or {}).get("saisons", {}).values() for r in lignes
                if r[0] < avant and {r[2], r[3]} == {dom, ext} and r[4] is not None and r[5] is not None), key=lambda r: r[0])
    if not L:
        return None
    vu = [(r[4], r[5]) if r[2] == dom else (r[5], r[4]) for r in L]
    return {"n": len(L), "v": sum(a > b for a, b in vu), "nuls": sum(a == b for a, b in vu), "d": sum(a < b for a, b in vu),
            "bp": int(sum(a for a, _ in vu)), "bc": int(sum(b for _, b in vu)),
            "matchs": [{"d": r[0], "dom": r[2], "ext": r[3], "s": [int(r[4]), int(r[5])]} for r in L[-n:]]}


def competition(code: str, nom: str, lignes: list, jour: dt.date, doc: dict | None = None, saison: str | None = None,
                matchs_joueurs: list | None = None, equipe=lambda n: n, resultats: bool = True, coupe: bool = False,
                europe: dict | None = None, etiquette: str | None = None, ete: bool = False) -> dict:
    """Le bloc d'une compétition pour les documents du site. lignes = matchs joués de la saison [(date, dom, ext, x,
    y)] ou lignes de collecte_foot."""
    ms = sorted(((r[0], r[2], r[3], int(r[4]), int(r[5])) if len(r) > 5 else (r[0], r[1], r[2], int(r[3]), int(r[4]))
                 for r in lignes), key=lambda m: m[0])
    cl = phase_de_ligue(ms, jour) if coupe else classement(ms)
    out = {"nom": nom, "stats": stats_competition([(m[0], "", m[1], m[2], m[3], m[4]) for m in ms])}
    if coupe:
        out["coupe"] = True
    if etiquette:                                         # 988 : « 2026-27 », ou « 2026 » pour un championnat d'été
        out["saison"] = etiquette
    if ete:
        out["ete"] = True
    if cl:
        out["classement"] = cl
        try:                                              # 1012 : classements à domicile / à l'extérieur, évolution du rang
            base = phase_de_ligue_matchs(ms, jour) if coupe else ms
            lx = lieux(base)
            if lx["dom"] or lx["ext"]:
                out["lieux"] = lx
            ev = evolution(base)
            if ev:
                out["evolution"] = ev
        except Exception:  # noqa: BLE001 — des faits en plus : jamais bloquant pour le classement
            pass
    if resultats:
        out["resultats"] = [list(m) for m in ms]
        rec = records(ms)                                 # 988 : records et curiosités de la saison
        if rec:
            out["records"] = rec
    if matchs_joueurs is not None:
        j = joueurs(matchs_joueurs, equipe)
        if j["n"]:
            out["joueurs"] = j
    if doc is not None and saison and cl:
        h = historique(doc, {v["e"] for v in cl}, saison)
        if h:
            out["historique"] = h
    if europe:
        out["europe"] = europe
    return out


# ------------------------------------------------------------------ 988 : saison affichée, records, saisons passées
def etiquette_saison(annee: int, ete: bool = False) -> str:
    return str(annee) if ete else f"{annee}-{(annee + 1) % 100:02d}"


def saison_affichee(doc: dict, jour: dt.date, ete: bool = False) -> tuple[list, str]:
    """(matchs joués de la saison affichée, étiquette) — règle dans la docstring du module. Un championnat d'été sans
    match cette année civile montre l'année précédente (son classement final), jamais plus ancien."""
    if not ete:
        a = jour.year if jour.month >= 7 else jour.year - 1
        return lignes_saison(doc, jour), etiquette_saison(a)
    lignes = lignes_saison(doc, jour, True)
    if lignes:
        return lignes, etiquette_saison(jour.year, True)
    prec = [r for L in (doc or {}).get("saisons", {}).values() for r in L
            if f"{jour.year - 1}-01-01" <= r[0] <= f"{jour.year - 1}-12-31" and r[4] is not None and r[5] is not None]
    prec.sort(key=lambda r: (r[0], r[1] or "", r[2]))
    return prec, etiquette_saison(jour.year - 1 if prec else jour.year, True)


def records(matchs: list) -> dict:
    """matchs = [(date, domicile, extérieur, buts dom, buts ext)] d'une saison → {"ecart": [date, dom, ext, x, y],
    "buts": [date, dom, ext, x, y], "series": {"victoires" | "invaincu" | "sans_victoire": [équipe, longueur, du,
    au]}} ; {} sans match. Règle dans la docstring du module."""
    ms = sorted(((m[0], m[1], m[2], int(m[3]), int(m[4])) for m in matchs if m[3] is not None and m[4] is not None),
                key=lambda m: (m[0], m[1], m[2]))
    if not ms:
        return {}
    out = {"ecart": list(min(ms, key=lambda m: (-abs(m[3] - m[4]), -(m[3] + m[4]), m[0], m[1]))),
           "buts": list(min(ms, key=lambda m: (-(m[3] + m[4]), m[0], m[1])))}
    par: dict = {}
    for d, dom, ext, x, y in ms:
        par.setdefault(dom, []).append((d, x, y))
        par.setdefault(ext, []).append((d, y, x))
    series = {}
    for cle, test in (("victoires", lambda a, b: a > b), ("invaincu", lambda a, b: a >= b), ("sans_victoire", lambda a, b: a <= b)):
        best = None
        for e in sorted(par):
            n, debut = 0, None
            for d, a, b in par[e]:
                if test(a, b):
                    n, debut = n + 1, (debut or d)
                    if n >= SERIE_MIN and (best is None or (-n, d, e) < (-best[1], best[3], best[0])):
                        best = [e, n, debut, d]
                else:
                    n, debut = 0, None
        if best:
            series[cle] = best
    if series:
        out["series"] = series
    return out


def _cle(cle: str) -> tuple[str, str]:
    j, _, e = str(cle).partition("\t")
    return j, e


def saisons_passees(totaux: dict, jusqua: dict, equipe=lambda nom: nom, equipes=()) -> dict:
    """totaux = {saison: {"m", "n", "pm", "buts": {« joueur<TAB>équipe ESPN »: [buts, penalties]}, "passes", "jaunes",
    "rouges"}} et jusqua = {saison: date} (espn_foot.joueurs_historique, pour UNE compétition) → {saison: {"m", "n",
    "pm", "buteurs": [[joueur, équipe, buts, penalties]], "passeurs": [[joueur, équipe, n]], "jaunes": […], "rouges":
    […], "equipes": {équipe: [[joueur, buts, penalties]]}}}, les saisons lues en entier seulement, la plus récente
    d'abord. equipe : traduit le nom ESPN en nom du site ; equipes : les équipes qui reçoivent leur palmarès."""
    equipes = set(equipes)
    out: dict = {}
    ordre = sorted((sn for sn in (totaux or {}) if isinstance(sn, str) and len(sn) == 4 and sn.isdigit()),
                   key=lambda sn: int(sn[:2]) + (0 if int(sn[:2]) < 90 else -100), reverse=True)
    for sn in ordre:
        t = totaux[sn]
        if len(out) >= SAISONS_PUBLIEES:
            break
        if not isinstance(t, dict) or not t.get("n") or str((jusqua or {}).get(sn) or "") <= f"20{sn[2:]}-06-30":
            continue

        def liste(nom, top, pen=False):
            L = []
            for cle, v in (t.get(nom) or {}).items():
                j, e = _cle(cle)
                k = v[0] if isinstance(v, (list, tuple)) else v
                if j and isinstance(k, int) and k > 0:
                    L.append([j, str(equipe(e)), int(k)] + ([int(v[1])] if pen and isinstance(v, (list, tuple)) and len(v) > 1 else ([0] if pen else [])))
            L.sort(key=lambda r: (-r[2], r[0], r[1]))
            return L, L[:top]
        tous, buteurs = liste("buts", TOP_SAISON, True)
        bloc = {"m": int(t.get("m", 0)), "n": int(t.get("n", 0)), "pm": int(t.get("pm", 0)), "buteurs": buteurs,
                "passeurs": liste("passes", TOP_SAISON)[1], "jaunes": liste("jaunes", TOP_CARTONS)[1],
                "rouges": liste("rouges", TOP_CARTONS)[1]}
        if equipes and len(out) < SAISONS_EQUIPE:
            par: dict = {}
            for j, e, k, pen in tous:
                if e in equipes and len(par.setdefault(e, [])) < TOP_EQUIPE:
                    par[e].append([j, k, pen])
            if par:
                bloc["equipes"] = par
        out[sn] = bloc
    return out
