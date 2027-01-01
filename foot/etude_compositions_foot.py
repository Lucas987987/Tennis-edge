#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_compositions_foot.py — paquet 1105 (21/12/2026, Lucas : « Creuse ces pistes ») : la « force de l'équipe
alignée » (foot/force_alignee_foot.py) améliore-t-elle le 1N2 de l'algo ? Test PRÊT À TOURNER, qui répond « pas encore
assez de données » tant que l'historique des compositions (foot/rattrapage_compositions_foot.py) manque.

    python foot/etude_compositions_foot.py --sortie DOSSIER [--coffre] [--archive DOSSIER]

RÈGLE ÉCRITE AVANT LE CODE (elle ne change plus)
  Principe : l'algo reste INDÉPENDANT DES COTES. Aucune cote n'est lue ici (l'étude 1104 est appelée sans --csv).
  Données : l'archive (coffre prive/foot/archive/, ou --archive DOSSIER hors du dépôt) ; forces par
  force_alignee_foot.forces_matchs en mode « etude » (hypothèse H60 : XI constaté après coup = feuille officielle).
  Périodes : APPRENTISSAGE = saisons 2016-17 → 2023-24 présentes dans l'archive (en pratique 2022-23 et 2023-24, plus
  loin si ESPN les donne) ; ÉVALUATION = 2024-25 + 2025-26 (jamais vues pour apprendre).
  « PAS ENCORE ASSEZ DE DONNÉES » (rien d'autre n'est calculé, le modèle n'est même pas rejoué) tant que :
     a. moins de MIN_APP = 1 500 matchs de l'apprentissage ont la force des deux équipes, OU
     b. moins de MIN_EV = 1 500 matchs de l'évaluation l'ont, OU
     c. moins de MIN_CHAMP = 5 des 7 championnats ont au moins MIN_PAR_CHAMP = 150 matchs de l'évaluation avec force.
  Modèle : la version actuelle exactement comme l'étude 1104 (etude_1n2_diagnostic_foot.contexte : réglages 945 gelés,
  rejeu hebdomadaire sans résultat futur, recalage 946 gelé). Option « force alignée », à la manière de l'option C
  (repos) de modele_foot_v2 : λ' = λ·exp(β·x), μ' = μ·exp(−β·x), x = f_dom − f_ext (0 si inconnue) ; β PROPRE À CHAQUE
  CHAMPIONNAT, appris par maximum de vraisemblance de Poisson (modele_foot_v2.apprendre_repos) sur l'APPRENTISSAGE seul,
  puis gelé ; grille Dixon-Coles avec le ρ du rejeu, puis recalage 946 gelé.
  Mesure sur l'ÉVALUATION : écarts option − actuel du Brier 1N2 et du Brier plus25, par match, bootstrap apparié
  (2 000 tirages, graine 1105), 7 championnats ensemble et chacun (tous les matchs ; aussi les seuls matchs avec force).
  RETENUE (règle de 1104) : a. IC95 de l'écart de Brier 1N2 (7 ensemble) ENTIÈREMENT < 0 ; b. écart < 0 dans au moins
  5 des 7 championnats ; c. plus25 non dégradé (écart ≤ +0,0002 ET IC95 pas entièrement > 0). Rien d'autre ne décide.
  Rien n'est branché par ce paquet. Rapport PRIVÉ : JSON dans --sortie (hors du dépôt, refusé sinon), au coffre
  (prive/etudes/foot_compositions/) avec --coffre. Dans un workflow : toujours par scripts/discret.py.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(RACINE, "scripts"))
import archive_donnees_match_foot as AR  # noqa: E402
import force_alignee_foot as FA  # noqa: E402

PAQUET = 1105
CHAMPIONNATS = FA.CHAMPIONNATS
APPRENTISSAGE = ["1617", "1718", "1819", "1920", "2021", "2122", "2223", "2324"]
EVALUATION = ["2425", "2526"]
MIN_APP, MIN_EV, MIN_CHAMP, MIN_PAR_CHAMP = 1500, 1500, 5, 150
N_BOOT, GRAINE = 2000, 1105
TOL_PLUS25 = 0.0002
CLE_COFFRE = "prive/etudes/foot_compositions/"
# 1257 (01/01/2027, Lucas : « les championnats sont complètement indépendants… Lance tout ce que tu peux ») — LE SUIVI PAR
# CHAMPIONNAT, RÈGLE ÉCRITE AVANT DE VOIR LE DÉTAIL DE 1105 (elle ne change plus) :
#   • mêmes données et même calcul que 1105 (β de chaque championnat appris sur l'APPRENTISSAGE, gelé) ;
#   • évaluation : SEULEMENT les matchs joués à partir du 2 janvier 2027 (jamais vus par 1105), saison 2026-27 ;
#   • un championnat est RETENU s'il a au moins SUIVI_MIN = 150 matchs de ce suivi avec la force des deux équipes, si
#     l'IC95 de SON écart de Brier 1N2 (option − actuel) est ENTIÈREMENT < 0, et si son plus 2,5 n'est pas dégradé
#     (écart ≤ +0,0002 et IC95 pas entièrement > 0) ; chaque championnat est jugé seul ;
#   • en dessous de 150 matchs : « pas encore », rien n'est conclu ; rien n'est branché sans l'accord de Lucas. (150 et non
#     300 : une saison de championnat ne donne qu'environ 190 matchs de janvier à fin mai ; verdict attendu début juin 2027.)
SUIVI_DEPUIS, SUIVI_SAISONS, SUIVI_MIN = "2027-01-02", ["2627"], 150
DEPUIS_EV = None          # rempli par --suivi : date minimale des matchs de l'évaluation


def saison(t: dt.datetime) -> str:
    a = t.year if t.month >= 7 else t.year - 1
    return f"{a % 100:02d}{(a + 1) % 100:02d}"


def couverture(matchs: list, forces: dict) -> dict:
    """{"app": n, "ev": n, "par_champ_ev": {div: n}, "par_saison": {saison: [matchs, avec force]}} : les matchs dont
    les DEUX forces sont connues, par période."""
    out = {"app": 0, "ev": 0, "par_champ_ev": {d: 0 for d in CHAMPIONNATS}, "par_saison": {}}
    for m in matchs:
        f = forces.get(m["id"]) or {}
        ok = f.get("f_dom") is not None and f.get("f_ext") is not None
        s = saison(m["t"])
        v = out["par_saison"].setdefault(s, [0, 0])
        v[0] += 1
        v[1] += ok
        if not ok:
            continue
        if s in APPRENTISSAGE:
            out["app"] += 1
        elif s in EVALUATION:
            out["ev"] += 1
            if m["div"] in out["par_champ_ev"]:
                out["par_champ_ev"][m["div"]] += 1
    return out


def assez(c: dict) -> tuple[bool, list]:
    """La règle « pas encore assez de données » (a, b, c) → (assez ?, raisons manquantes)."""
    raisons = []
    if c["app"] < MIN_APP:
        raisons.append(f"apprentissage : {c['app']} matchs avec force (il en faut {MIN_APP})")
    if c["ev"] < MIN_EV:
        raisons.append(f"évaluation : {c['ev']} matchs avec force (il en faut {MIN_EV})")
    n = sum(1 for v in c["par_champ_ev"].values() if v >= MIN_PAR_CHAMP)
    if n < MIN_CHAMP:
        raisons.append(f"{n} championnats sur 7 avec au moins {MIN_PAR_CHAMP} matchs d'évaluation (il en faut {MIN_CHAMP})")
    return not raisons, raisons


def juger(ensemble: dict, par_champ: dict, plus25: dict) -> dict:
    """La règle de retenue (a, b, c) sur des écarts déjà mesurés : ensemble = {"diff", "ic95"} (Brier 1N2),
    par_champ = {div: diff}, plus25 = {"diff", "ic95"}."""
    ic = ensemble.get("ic95") or [None, None]
    a = ic[1] is not None and ic[1] < 0
    n_neg = sum(1 for v in par_champ.values() if v is not None and v < 0)
    b = n_neg >= MIN_CHAMP
    i25 = plus25.get("ic95") or [None, None]
    c = plus25.get("diff") is not None and plus25["diff"] <= TOL_PLUS25 and not (i25[0] is not None and i25[0] > 0)
    return {"a_ic95_favorable": a, "b_championnats_favorables": n_neg, "b": b, "c_plus25_non_degrade": c,
            "retenue": bool(a and b and c)}


def juger_suivi(detail: dict) -> dict:
    """1257 : la règle du suivi, championnat par championnat (voir SUIVI_*)."""
    out = {}
    for div, d in (detail or {}).items():
        b, b25 = (d or {}).get("brier_1n2") or {}, (d or {}).get("brier_plus25") or {}
        n = int((d or {}).get("n_ev_force") or 0)
        ic, i25 = b.get("ic95") or [None, None], b25.get("ic95") or [None, None]
        if n < SUIVI_MIN:
            out[div] = {"verdict": "pas_encore", "n_force": n}
            continue
        ok = (ic[1] is not None and ic[1] < 0 and b25.get("diff") is not None and b25["diff"] <= TOL_PLUS25
              and not (i25[0] is not None and i25[0] > 0))
        out[div] = {"verdict": "retenu" if ok else "non_retenu", "n_force": n}
    return out


def lignes_detail(rapport: dict) -> list:
    """1257 : une ligne par championnat (nombres seulement) pour le journal."""
    L = []
    for div, d in (rapport.get("detail") or {}).items():
        b = (d or {}).get("brier_1n2") or {}
        ic = b.get("ic95") or [None, None]
        if not b:
            L.append(f"  {div} : {d.get('note', 'non mesuré')}")
            continue
        L.append(f"  {div} : β {_n(d.get('beta'), 3)} · {d.get('n_ev', 0)} matchs ({d.get('n_ev_force', 0)} avec force) · "
                 f"écart {_n(b.get('diff'))} · IC95 [{_n(ic[0])} ; {_n(ic[1])}]"
                 + (f" · {rapport['suivi'][div]['verdict']}" if div in (rapport.get("suivi") or {}) else ""))
    return L


def charger_archive(cf=None, dossier: str | None = None) -> list:
    """Les fichiers de jour de l'archive (coffre, ou dossier local hors du dépôt)."""
    cf = cf or (AR.CoffreLocal(dossier) if dossier else None)
    if cf is None:
        return []
    docs = []
    for cle, _ in cf.list(AR.PREFIXE):
        if cle.endswith(".json") and AR.RE_JOUR.fullmatch(os.path.basename(cle)[:-5] or ""):
            d = AR._json(cf.get(cle) or b"", None)
            if isinstance(d, dict):
                docs.append(d)
    return docs


def mesurer(matchs: list, forces: dict, journal=print) -> dict:
    """La partie lourde (seulement quand il y a assez de données) : rejeu 1104 sans cote, β par championnat sur
    l'apprentissage, mesures sur l'évaluation."""
    import numpy as np
    import etude_1n2_diagnostic_foot as D
    import modele_foot_v2 as V2
    x_de = {}
    for m in matchs:
        f = forces.get(m["id"]) or {}
        x_de[(m["div"], m["t"].astimezone(AR.ES.LONDRES).date().isoformat(), m["dom"], m["ext"])] = f.get("x", 0.0)
    par_champ, d1_tous, d25_tous, d1_force = {}, [], [], []
    detail = {}
    for div in CHAMPIONNATS:
        ctx = D.contexte(div, None, journal=journal)                # aucune cote : dossier_csv = None
        ch = ctx["ch"]
        lignes = {"app": [], "ev": []}
        for partie in ("app", "ev"):
            T = ctx[partie]
            for i, k in enumerate(T["k"]):
                s = str(T["s"][i])
                cle = (div, dt.date.fromordinal(int(ch.j[k])).isoformat(), ch.equipes[ch.dom[k]], ch.equipes[ch.ext[k]])
                per = "app" if s in APPRENTISSAGE else ("ev" if s in EVALUATION and (DEPUIS_EV is None or cle[1] >= DEPUIS_EV) else "")
                if per:
                    lignes[per].append((partie, i, float(x_de.get(cle, 0.0)), int(ch.bd[k]), int(ch.be[k])))
        tab = {}
        for per, L in lignes.items():
            if not L:
                tab[per] = None
                continue
            T = {p: ctx[p] for p in ("app", "ev")}
            idx = [(p, i) for p, i, *_ in L]
            tab[per] = {"lam": np.array([T[p]["lam"][i] for p, i in idx]), "mu": np.array([T[p]["mu"][i] for p, i in idx]),
                        "rho": np.array([T[p]["rho"][i] for p, i in idx]), "r": np.array([T[p]["r"][i] for p, i in idx]),
                        "plus": np.array([T[p]["plus"][i] for p, i in idx]), "Pa": np.array([T[p]["Pa"][i] for p, i in idx]),
                        "p25a": np.array([T[p]["p25a"][i] for p, i in idx]), "x": np.array([v[2] for v in L]),
                        "bd": np.array([v[3] for v in L]), "be": np.array([v[4] for v in L])}
        A, E = tab["app"], tab["ev"]
        if A is None or E is None or not np.any(A["x"]):
            detail[div] = {"beta": None, "note": "pas de force dans l'apprentissage"}
            continue
        beta = V2.apprendre_repos(A["lam"], A["mu"], A["bd"], A["be"], A["x"][:, None])[0]
        z = beta * E["x"]
        P, p25 = D.probas_grille(E["lam"] * np.exp(z), E["mu"] * np.exp(-z), E["rho"])
        P, p25 = D.recaler_tableaux(P, p25, ctx["rc"], ctx["retenus"])
        d1 = D.brier_1n2_match(P, E["r"]) - D.brier_1n2_match(E["Pa"], E["r"])
        d25 = (p25 - E["plus"]) ** 2 - (E["p25a"] - E["plus"]) ** 2
        par_champ[div] = round(float(d1.mean()), 5)
        d1_tous.append(d1)
        d25_tous.append(d25)
        d1_force.append(d1[E["x"] != 0])
        detail[div] = {"beta": round(float(beta), 4), "n_ev": int(len(d1)), "n_ev_force": int((E["x"] != 0).sum()),
                       "brier_1n2": D.bootstrap(d1, N_BOOT, GRAINE), "brier_plus25": D.bootstrap(d25, N_BOOT, GRAINE)}
    if not d1_tous:
        return {"verdict": "pas_assez_de_donnees", "raisons": ["aucun championnat mesurable"], "detail": detail}
    ens = D.bootstrap(np.concatenate(d1_tous), N_BOOT, GRAINE)
    p25 = D.bootstrap(np.concatenate(d25_tous), N_BOOT, GRAINE)
    j = juger(ens, par_champ, p25)
    return {"verdict": "retenue" if j["retenue"] else "non_retenue", "brier_1n2": ens, "brier_plus25": p25,
            "brier_1n2_matchs_avec_force": D.bootstrap(np.concatenate(d1_force), N_BOOT, GRAINE),
            "par_championnat": par_champ, "regle": j, "detail": detail}


def etudier(docs: list, journal=print) -> dict:
    matchs = FA.matchs_depuis_archive(docs)
    forces = FA.forces_matchs(matchs, mode="etude")
    c = couverture(matchs, forces)
    ok, raisons = assez(c)
    rapport = {"paquet": PAQUET, "date": dt.date.today().isoformat(), "matchs_archives": len(matchs),
               "couverture": c}
    if not ok:
        rapport.update({"verdict": "pas_assez_de_donnees", "raisons": raisons,
                        "message": "pas encore assez de données : lancer le rattrapage des compositions "
                                   "(foot/rattrapage_compositions_foot.py, après la sonde)"})
        return rapport
    rapport.update(mesurer(matchs, forces, journal=journal))
    return rapport


def _n(x, dec=4):
    try:
        return f"{float(x):+.{dec}f}".replace(".", ",")
    except (TypeError, ValueError):
        return "?"


def noter_etude(rapport: dict, auto: bool = False, maintenant: dt.datetime | None = None) -> dict:
    """1106 : la section « etude » de l'avancement (foot/archive_donnees_match_foot.CLE_AVANCEMENT) : verdict, compteurs
    et le message du Telegram privé. Aucune cote (l'étude n'en lit aucune)."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    c = rapport.get("couverture") or {}
    base = (f"{rapport.get('matchs_archives', 0)} matchs archivés · {c.get('app', 0)} matchs d'apprentissage avec force · "
            f"{c.get('ev', 0)} d'évaluation")
    if rapport.get("verdict") == "pas_assez_de_donnees":
        texte = ("⚽ Foot · étude « force de l'équipe alignée » : pas encore assez de données — "
                 + " ; ".join(rapport.get("raisons") or []) + f".\n{base}. Rien n'est branché.")
    else:
        b, r = rapport.get("brier_1n2") or {}, rapport.get("regle") or {}
        ic = b.get("ic95") or [None, None]
        texte = (f"⚽ Foot · étude « force de l'équipe alignée » : {'RETENUE' if rapport.get('verdict') == 'retenue' else 'non retenue'}"
                 f" (règle écrite avant).\nÉcart de Brier 1N2 (option − actuel) {_n(b.get('diff'))}, IC95 [{_n(ic[0])} ; "
                 f"{_n(ic[1])}] · championnats favorables {r.get('b_championnats_favorables', '?')}/7 · plus 2,5 non dégradé : "
                 f"{'oui' if r.get('c_plus25_non_degrade') else 'non'}.\n{base}. Rien n'est branché sans ton accord.")
    return {"fin": maintenant.strftime("%Y-%m-%dT%H:%MZ"), "auto": bool(auto), "verdict": rapport.get("verdict"),
            "matchs_archives": rapport.get("matchs_archives", 0), "app": c.get("app", 0), "ev": c.get("ev", 0),
            "message": texte}


def main(argv=None, cf=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)

    def option(nom):
        if nom in args:
            i = args.index(nom)
            return args[i + 1] if i + 1 < len(args) else None
        return None
    sortie, dossier = option("--sortie"), option("--archive")
    suivi = "--suivi" in args
    if suivi:                                                       # 1257 : les matchs d'après le 2 janvier 2027
        global EVALUATION, DEPUIS_EV, MIN_EV, MIN_CHAMP, MIN_PAR_CHAMP
        EVALUATION, DEPUIS_EV, MIN_EV, MIN_CHAMP, MIN_PAR_CHAMP = list(SUIVI_SAISONS), SUIVI_DEPUIS, 1, 1, 1
    if sortie:
        r = os.path.realpath(sortie)
        if r == os.path.realpath(RACINE) or r.startswith(os.path.realpath(RACINE) + os.sep):
            print("::warning::étude 1105 : --sortie doit être hors du dépôt", flush=True)
            return 0
    if cf is None and not dossier:
        import r2_io
        cf = r2_io.client(quiet=True)
    try:
        docs = charger_archive(cf, dossier)
    except ValueError as e:
        print(f"::warning::étude 1105 : {e}", flush=True)
        return 0
    rapport = etudier(docs)
    if suivi:
        rapport["suivi"] = juger_suivi(rapport.get("detail"))
        rapport["suivi_regle"] = {"depuis": SUIVI_DEPUIS, "min_matchs_force": SUIVI_MIN}
    texte = json.dumps(rapport, ensure_ascii=False, indent=1, default=str)
    if sortie:
        os.makedirs(sortie, exist_ok=True)
        with open(os.path.join(sortie, "etude_compositions_foot.json"), "w", encoding="utf-8") as f:
            f.write(texte)
        with open(os.path.join(sortie, "verdict.txt"), "w", encoding="utf-8") as f:   # nombres et verdict seulement
            c = rapport["couverture"]
            f.write(f"étude 1105 : verdict {rapport['verdict']} · {rapport['matchs_archives']} matchs archivés · "
                    f"{c['app']} matchs d'apprentissage avec force · {c['ev']} d'évaluation\n")
            if rapport.get("verdict") in ("retenue", "non_retenue"):   # 1242 : les chiffres de la règle (nombres seulement)
                b, r = rapport.get("brier_1n2") or {}, rapport.get("regle") or {}
                ic = b.get("ic95") or [None, None]
                f.write(f"écart de Brier 1N2 (option − actuel) {_n(b.get('diff'))} · IC95 [{_n(ic[0])} ; {_n(ic[1])}] · "
                        f"championnats favorables {r.get('b_championnats_favorables', '?')}/7 · plus 2,5 non dégradé : "
                        f"{'oui' if r.get('c_plus25_non_degrade') else 'non'}\n")
            elif rapport.get("raisons"):
                f.write("raisons : " + " ; ".join(str(x) for x in rapport["raisons"]) + "\n")
            if rapport.get("detail"):                                   # 1257 : le détail par championnat (nombres seulement)
                f.write(("suivi depuis le " + SUIVI_DEPUIS + " (150 matchs avec force par championnat avant de conclure) :\n") if suivi
                        else "par championnat :\n")
                f.write("\n".join(lignes_detail(rapport)) + "\n")
    if "--coffre" in args and cf is not None:
        try:
            cf.put(CLE_COFFRE + ("suivi.json" if suivi else "rapport.json"), texte.encode("utf-8"), content_type="application/json; charset=utf-8")
        except Exception as e:  # noqa: BLE001
            print(f"::warning::étude 1105 : coffre impossible ({type(e).__name__})", flush=True)
        # 1106 (21/12/2026, Lucas : « oui active la sonde ») : le verdict et le texte du Telegram privé dans l'avancement
        # du rattrapage, que lit le worker (il prévient Lucas une fois, aux heures calmes)
        try:
            if not suivi:                                           # 1257 : le suivi ne touche pas l'avancement
                AR.ecrire_avancement(cf, "etude", noter_etude(rapport, auto="--auto" in args))
        except Exception as e:  # noqa: BLE001
            print(f"::warning::étude 1106 : avancement non écrit ({type(e).__name__})", flush=True)
    print(f"étude 1105 : verdict {rapport['verdict']} · {rapport['matchs_archives']} matchs archivés · "
          f"{rapport['couverture']['app']} + {rapport['couverture']['ev']} matchs avec force", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
