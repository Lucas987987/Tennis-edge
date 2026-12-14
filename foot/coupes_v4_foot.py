#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/coupes_v4_foot.py — paquet 993 : les briques de la quatrième étape des Coupes d'Europe (fonctions pures,
partagées par l'étude foot/etude_coupes_v4_foot.py et par la production foot/previsions_foot.py). Le module ne lit ni
n'écrit aucun fichier ; numpy seul. Les briques du 983 et du 987 (foot/coupes_v2_foot.py, foot/coupes_v3_foot.py) ne
changent pas : le modèle PUBLIÉ reste calculé par elles, à l'identique.

ÉTHIQUE DE MESURE (écrite le 14/12/2026 AVANT tout calcul de ce paquet, non modifiable ensuite)
  La période 2021-22 → 2025-26 a DÉJÀ SERVI : deux fois pour le 1N2, « plus de 2,5 buts » et « les deux marquent »
  en coupe (études 966 et 983), une fois pour les nouveaux pronostics de coupe (étude 987). Elle ne sert plus à rien
  décider ni à rien juger. Tout ce que ce paquet change
    - se DÉCIDE sur l'apprentissage 2011-12 → 2020-21 seulement (rejeu glissant du 983 : chaque saison de 2015-16 à
      2020-21 prédite par les seules saisons d'apprentissage qui la précèdent) ;
    - ne touche PAS au modèle publié : cela devient un nouveau CANDIDAT du fantôme du 987, dont les règles ne
      changent pas (% figés au coup d'envoi, jamais montrés ; BASCULE par pronostic et PROMOTION par coupe, jugées UNE
      fois sur les 150 premiers matchs suivis, plus de 2 erreurs types ; sinon on garde) ;
    - se JUGE donc EN DIRECT seulement. Un nouveau candidat a un nouvel identifiant (« 993-… ») : comme prévu au 987,
      LE CHANGEMENT DE CANDIDAT REMET LE FANTÔME À ZÉRO (les matchs déjà suivis avec l'ancien candidat ne comptent
      plus, le journal est gardé).
  Ce qui a été décidé ou jugé par le 987 n'est PAS rejugé : les covariables (toutes écartées), le terme du nul
  (écarté) et les verdicts des nouveaux pronostics sont relus tels quels.

CE QUE LE CANDIDAT 993 AJOUTE AU CANDIDAT 987

1. LES QUALIFICATIONS DANS LA FORME DE COUPE. Les tours préliminaires (Ligue des champions, Ligue Europa, Conference
   League : codes CLQ, ELQ, ECLQ, lus sur ESPN depuis 2011, résultats seuls) entrent dans la FORME DE COUPE du repli
   du 983 : plus de matchs pour les petits clubs. Rien d'autre ne change dans la forme (même fenêtre : les deux
   saisons précédentes et la saison en cours, avant le lundi du match ; même rétrécissement K = 6 ; les équipes
   « inconnues », et les autres si l'option forme_connus du 983 est retenue).
     - un match de qualification n'est JAMAIS un match d'apprentissage des niveaux, jamais un match prédit ni jugé :
       il ne sert qu'à la forme ;
     - attendu d'un match de qualification : celui du modèle sans forme (niveaux et forces du lundi), avec un niveau
       de buts et un avantage du terrain PROPRES au tour préliminaire (c, h : en moyenne sur l'apprentissage, attendu
       = marqué ; moins de 100 matchs : ceux d'un autre tour préliminaire, sinon de la coupe) ;
     - la saison d'un match de qualification bascule au 1er JUIN (un tour joué fin juin appartient à la saison qui
       commence), le score est celui des 90 minutes (règle du 988) ;
     - DÉCISION AUTOMATIQUE, critère du 983 : retenues si, sur le rejeu glissant de l'apprentissage, la somme des
       trois log loss (1N2, plus de 2,5 buts, les deux marquent) baisse d'au moins 0,001 ET de plus de 2 erreurs
       types (écart mesuré match par match). Sinon la forme reste celle du 983.

2. LE MODÈLE DES BUTS. Constat du 987 sur l'apprentissage : pente de calibration de « plus de 2,5 buts » 0,72, de
   « les deux marquent » 0,48 à 0,50 : le modèle de coupe exagère les écarts (ses % de buts sont trop loin de 50 %).
   Trois corrections, qui ne touchent QUE « plus de 2,5 buts » et « les deux marquent » (le 1N2 du candidat ne
   change pas), essayées dans cet ordre fixe :
       retrecissement  niveau du match s = (ln λ + ln μ) / 2, écart d = (ln λ − ln μ) / 2 ; pour les buts seulement
                       s' = a + γ_s (s − s̄), d' = e + γ_d (d − d̄) (a, e, s̄, d̄ par coupe ; γ_s, γ_d communs aux
                       coupes), par maximum de vraisemblance de Poisson des SCORES du rejeu. γ < 1 : les forces
                       d'attaque et de défense comptent moins pour les buts. Remplace le recalage logistique par
                       coupe (12 paramètres) par 2 paramètres communs et 2 par coupe ;
       rho_coupe       la correction des petits scores ρ estimée coupe par coupe (au lieu d'un ρ commun) ;
       surdispersion   les deux équipes partagent un facteur aléatoire (loi gamma de moyenne 1, variance φ) : le
                       total de buts suit une loi binomiale négative, φ par maximum de vraisemblance des scores.
   Une coupe de moins de 200 matchs hérite (Conference League ← Ligue Europa), sinon prend la moyenne.
   RÉFÉRENCE = ce que fait le candidat 987 : grille de Poisson + recalage logistique par coupe. DÉCISION AUTOMATIQUE :
   chaque saison du rejeu de l'apprentissage est corrigée par des paramètres appris sur les AUTRES saisons du rejeu ;
   une correction est retenue si la somme des deux log loss (plus de 2,5 buts + les deux marquent) baisse d'au moins
   0,001 ET de plus de 2 erreurs types par rapport à la référence (corrections déjà retenues en place). Sans
   « retrecissement », le recalage logistique par coupe reste appliqué en dernier.
   Les pentes avant / après sont calculées de la même façon (saison laissée de côté), sur l'apprentissage seulement.

3. AJUSTER N'EST PAS DÉCIDER (règle 1.d du 987, inchangée) : une fois les choix faits sur 2011-21, les coefficients
   du candidat (niveaux, recalage, correction des buts) sont ajustés sur toutes les saisons terminées ; aucune mesure
   du candidat sur 2021-26 n'est calculée ni écrite.
"""
from __future__ import annotations

import datetime as dt
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coupes_foot as CF  # noqa: E402
import coupes_v2_foot as C2  # noqa: E402
import coupes_v3_foot as C3  # noqa: E402
import etude_recalage_foot as RC  # noqa: E402
import modele_foot as MO  # noqa: E402
import reglementaire_foot as RG  # noqa: E402

QUALIFS = {"CLQ": "CL", "ELQ": "EL", "ECLQ": "ECL"}       # tour préliminaire → sa coupe
HERITE_QUALIFS = {"ECLQ": "ELQ", "ELQ": "CLQ", "CLQ": "ELQ"}
NIVEAU_QUALIF_MIN = 100
MOIS_BASCULE_QUALIF = 6
SEUILS_HISTORIQUE = (1, 3, 6)
OPTIONS_BUTS = ("retrecissement", "rho_coupe", "surdispersion")
PRONOS_BUTS = ("plus2.5", "btts")
PHI_MAX = 0.5
GAMMA_MAX = 1.5
MOYENNE = "_"                                             # la « coupe » de repli : moyenne des coupes apprises
EPS = 1e-9


# ---------------------------------------------------------------- les matchs de qualification

def saison_qualif(iso: str) -> str:
    """Saison « 2526 » d'un match de qualification : bascule au 1er JUIN (le premier tour se joue fin juin)."""
    j = dt.date.fromisoformat(iso[:10])
    a = j.year if j.month >= MOIS_BASCULE_QUALIF else j.year - 1
    return f"{a % 100:02d}{(a + 1) % 100:02d}"


def matchs_qualifs(doc_qualifs: dict | None, codes=QUALIFS) -> list[dict]:
    """Les matchs de qualification terminés (foot/brut/coupes_qualifs.json.gz), au format des matchs de coupe, avec
    le score à 90 minutes (un match en prolongation sans score à 90 minutes connu est écarté)."""
    ms, _ = RG.matchs_joues_90(doc_qualifs or {}, None, [c for c in codes])
    out = []
    for m in ms:
        jour = dt.date.fromordinal(m["o"]).isoformat()
        out.append({**m, "s": saison_qualif(jour)})
    return out


def est_qualif(l: dict, codes=QUALIFS) -> bool:
    return l["coupe"] in codes


def niveaux_qualifs(p0: dict, lignes_q: list[dict], codes=QUALIFS, herite=HERITE_QUALIFS,
                    n_min: int = NIVEAU_QUALIF_MIN) -> dict:
    """{code: {"c", "h", "h_ko": 0, "n"}} : niveau de buts et avantage du terrain propres à chaque tour préliminaire,
    les niveaux et les forces de p0 (appris sur les coupes seulement) étant fixés : en moyenne, attendu = marqué.
    Moins de `n_min` matchs : un autre tour préliminaire appris (celui de `herite`, sinon le plus fourni), sinon la
    coupe ; sinon le code est absent."""
    out = {}
    for q in codes:
        L = [l for l in lignes_q if l["coupe"] == q and l["x"] is not None and l["y"] is not None]
        if len(L) < n_min:
            continue
        nu = {**p0, "coupes": {**p0["coupes"], q: {"c": 0.0, "h": 0.0, "h_ko": 0.0}}}
        e = [C2.attendus(nu, l, base=True) for l in L]
        ed, ee = sum(v[0] for v in e), sum(v[1] for v in e)
        c = math.log(max(sum(l["y"] for l in L), 0.5) / max(ee, EPS))
        h = math.log(max(sum(l["x"] for l in L), 0.5) / max(ed, EPS)) - c
        out[q] = {"c": round(c, 5), "h": round(h, 5), "h_ko": 0.0, "n": len(L)}
    appris = dict(out)
    plus_fourni = max(appris, key=lambda q: (appris[q]["n"], q)) if appris else None
    for q in codes:
        if q in out:
            continue
        source = (herite or {}).get(q)
        if source not in appris:
            source = plus_fourni
        if source in appris:
            out[q] = {**appris[source], "n": 0, "herite_de": source}
        elif codes[q] in p0["coupes"]:
            k = p0["coupes"][codes[q]]
            out[q] = {"c": k["c"], "h": k["h"], "h_ko": 0.0, "n": 0, "herite_de": codes[q]}
    return out


def compter_historique(lignes: list[dict], coupes, codes=QUALIFS, seuils=SEUILS_HISTORIQUE, saisons=None) -> dict:
    """Combien de matchs connus a une équipe « inconnue » quand elle joue un match de coupe ? Un comptage (aucun score
    n'est lu, sauf pour savoir que le match a été joué). Unité : une équipe « inconnue » alignée dans un match de
    coupe. Fenêtre de la forme du 983 (avant le lundi, depuis l'avant-dernière saison). AVANT : matchs de coupe
    seulement ; APRÈS : coupes et qualifications. {coupe | "toutes": {"equipes", "avant": {seuil: part}, "apres":
    {seuil: part}, "moyenne_avant", "moyenne_apres"}}."""
    hist: dict = {}
    releves: dict = {c: [] for c in coupes}
    garde = None if saisons is None else set(saisons)
    for i in sorted(range(len(lignes)), key=lambda k: (lignes[k]["o"], k)):
        l = lignes[i]
        a = C2.annee(l["s"])
        q = est_qualif(l, codes)
        if not q and l["coupe"] in releves and (garde is None or l["s"] in garde):
            for cle, ident in (("dom0", l["idd"]), ("ext0", l["ide"])):
                if l[cle][0] != C2.INCONNU:
                    continue
                h = [e for e in hist.get(ident, ()) if e[0] < l["L"] and e[1] >= a - 2]
                releves[l["coupe"]].append((sum(1 for e in h if not e[2]), len(h)))
        if l["x"] is not None and l["y"] is not None:
            for ident in (l["idd"], l["ide"]):
                hist.setdefault(ident, []).append((l["o"], a, q))
    out = {}
    for c in list(coupes) + ["toutes"]:
        R = [r for k in coupes for r in releves[k]] if c == "toutes" else releves[c]
        n = len(R)
        out[c] = {"equipes": n,
                  "avant": {str(s): round(sum(1 for r in R if r[0] >= s) / n, 4) if n else None for s in seuils},
                  "apres": {str(s): round(sum(1 for r in R if r[1] >= s) / n, 4) if n else None for s in seuils},
                  "moyenne_avant": round(float(np.mean([r[0] for r in R])), 2) if n else None,
                  "moyenne_apres": round(float(np.mean([r[1] for r in R])), 2) if n else None}
    return out


# ---------------------------------------------------------------- le modèle (987 + qualifications dans la forme)

def modele(app: list[dict], lignes: list[dict], divs, reference: str, pen: float, options: dict, herite: dict | None,
           codes=QUALIFS, herite_qualifs=HERITE_QUALIFS, k: float = C2.K_FORME) -> tuple[dict, dict, list[dict]]:
    """Les deux passes du 983, les qualifications en plus dans la forme :
      (1) p0 sans forme, appris sur les matchs de COUPE de `app` (le même que le 983) ; s'il y a des matchs de
          qualification dans `app`, p0 reçoit en plus leur niveau (niveaux_qualifs) ;
      (2) formes de toutes les `lignes` d'après p0 (les qualifications de `lignes` comptent dans la forme) ;
      (3) p1 (formes et covariables) appris sur les matchs de COUPE des saisons de `app`.
    Sans aucun match de qualification, le résultat est celui de coupes_v3_foot.modele."""
    saisons = {l["s"] for l in app if not est_qualif(l, codes)}
    p0 = C2.heriter(C2.apprendre([l for l in app if not est_qualif(l, codes)], divs, reference, pen, options), herite)
    app_q = [l for l in app if est_qualif(l, codes)]
    if app_q:
        p0 = {**p0, "coupes": {**p0["coupes"], **niveaux_qualifs(p0, app_q, codes, herite_qualifs)}}
    avec = C2.formes(lignes, p0, options, k)
    p1 = C2.heriter(C3.apprendre([l for l in avec if l["s"] in saisons and not est_qualif(l, codes)], divs, reference,
                                 pen, options), herite)
    return p0, p1, avec


def issue(l: dict, params: dict) -> dict:
    """Une ligne prédite, avec les buts attendus bruts (pour la correction des buts)."""
    lam, mu = C3.attendus(params, l)
    return {**C3.issue(l, MO.marches(MO.grille(lam, mu, params["rho"]))), "lam": lam, "mu": mu}


def rejouer(lignes: list[dict], divs, reference: str, pen: float, options: dict, apprentissage: list, plis: list,
            herite: dict | None, codes=QUALIFS, herite_qualifs=HERITE_QUALIFS) -> list[dict]:
    """Le rejeu glissant du 983 : chaque saison de `plis` prédite par les saisons d'apprentissage d'avant. Seuls les
    matchs de coupe sont prédits ; les matchs de qualification présents dans `lignes` ne servent qu'à la forme."""
    out = []
    for f in plis:
        avant = {s for s in apprentissage if C2.annee(s) < C2.annee(f)}
        app = [l for l in lignes if l["s"] in avant]
        if not any(not est_qualif(l, codes) for l in app):
            continue
        vues = [l for l in lignes if l["s"] in avant or l["s"] == f]
        _p0, p1, avec = modele(app, vues, divs, reference, pen, options, herite, codes, herite_qualifs)
        for l in avec:
            if l["s"] == f and l["x"] is not None and l["coupe"] in p1["coupes"] and not est_qualif(l, codes):
                out.append(issue(l, p1))
    return out


def comparer(avant: list[dict], apres: list[dict], seuil: float = C2.SEUIL_OPTION) -> dict:
    """Le critère du 983 entre deux rejeux des MÊMES matchs (même ordre) : somme des trois log loss."""
    if len(avant) != len(apres) or len(avant) < 2:
        return {"n": len(avant), "gain": None, "retenue": False}
    d = C2.notes(avant) - C2.notes(apres)
    g, et = float(d.mean()), float(d.std(ddof=1) / math.sqrt(len(d)))
    return {"n": len(d), "gain": round(g, 5), "erreur_type": round(et, 5), "seuil": seuil, "erreurs_types": C2.Z_OPTION,
            "retenue": bool(g >= seuil and g > C2.Z_OPTION * et)}


# ---------------------------------------------------------------- la grille des buts

def grilles(lam, mu, rho, phi: float = 0.0) -> np.ndarray:
    """Les grilles de scores (n, 11, 11) de n matchs. phi = 0 : la grille de modele_foot.grille (Poisson, correction ρ
    des petits scores). phi > 0 : les deux équipes partagent un facteur gamma de moyenne 1 et de variance phi
    (binomiale négative à deux issues), même correction ρ."""
    lam = np.atleast_1d(np.asarray(lam, dtype=float))[:, None, None]
    mu = np.atleast_1d(np.asarray(mu, dtype=float))[:, None, None]
    rho = np.broadcast_to(np.asarray(rho, dtype=float), (lam.shape[0],))[:, None, None]
    n = MO.MAX_BUTS + 1
    k = np.arange(n)
    X, Y = k[None, :, None], k[None, None, :]
    lf = np.array([math.lgamma(v + 1) for v in k])
    if phi <= 1e-6:
        lg = -lam - mu + X * np.log(lam) + Y * np.log(mu) - lf[X] - lf[Y]
    else:
        r = 1.0 / phi
        lgam = math.lgamma(r) + np.concatenate([[0.0], np.cumsum(np.log(r + np.arange(2 * n - 2)))])   # ln Γ(r + m)
        T = r + lam + mu
        lg = lgam[X + Y] - math.lgamma(r) - lf[X] - lf[Y] + r * np.log(r / T) + X * np.log(lam / T) + Y * np.log(mu / T)
    g = np.clip(np.exp(lg) * MO.tau(X, Y, lam, mu, rho), 0, None)
    return g / g.sum(axis=(1, 2), keepdims=True)


def _buts(g: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(plus de 2,5 buts, les deux marquent) de grilles (n, 11, 11)."""
    k = np.arange(g.shape[1])
    tot = k[:, None] + k[None, :]
    return g[:, tot > 2.5].sum(axis=1), g[:, 1:, 1:].sum(axis=(1, 2))


def niveau_ecart(lam, mu) -> tuple[np.ndarray, np.ndarray]:
    a, b = np.log(np.maximum(np.asarray(lam, dtype=float), EPS)), np.log(np.maximum(np.asarray(mu, dtype=float), EPS))
    return (a + b) / 2.0, (a - b) / 2.0


def _groupes(L: list[dict], coupes, herite: dict | None, n_min: int) -> tuple[list, dict]:
    """(coupes assez fournies, {coupe: groupe}) : une coupe de moins de `n_min` lignes hérite, sinon prend la moyenne."""
    n = {c: sum(1 for l in L if l["coupe"] == c) for c in set(coupes) | {l["coupe"] for l in L}}
    pleins = sorted(c for c in n if n[c] >= n_min)
    g = {}
    for c in n:
        source = (herite or {}).get(c)
        g[c] = c if c in pleins else (source if source in pleins else MOYENNE)
    return pleins, g


def apprendre_retrecissement(L: list[dict], coupes, herite: dict | None, n_min: int) -> tuple[list, dict]:
    """([γ_s, γ_d], {coupe | "_": {"a", "e", "m", "n"}}) par maximum de vraisemblance de Poisson des scores :
        ln λ' = a + e + γ_s (s − m) + γ_d (d − n) ; ln μ' = a − e + γ_s (s − m) − γ_d (d − n).
    Convexe : Newton avec recherche linéaire, départ à l'identité (γ = 1, a = m, e = n)."""
    pleins, g = _groupes(L, coupes, herite, n_min)
    neutre = ([1.0, 1.0], {c: {"a": 0.0, "e": 0.0, "m": 0.0, "n": 0.0} for c in list(g) + [MOYENNE]})
    seul = not pleins
    F = L if seul else [l for l in L if l["coupe"] in pleins]
    if len(F) < 30:
        return neutre
    noms = [MOYENNE] if seul else pleins
    ig = {c: i for i, c in enumerate(noms)}
    gi = np.array([0 if seul else ig[l["coupe"]] for l in F])
    s, d = niveau_ecart([l["lam"] for l in F], [l["mu"] for l in F])
    G = len(noms)
    m = np.array([s[gi == i].mean() for i in range(G)])
    nn = np.array([d[gi == i].mean() for i in range(G)])
    S, D = s - m[gi], d - nn[gi]
    n = len(F)
    X = np.zeros((2 * n, 2 * G + 2))
    lignes = np.arange(n)
    X[2 * lignes, gi] = X[2 * lignes + 1, gi] = 1.0
    X[2 * lignes, G + gi], X[2 * lignes + 1, G + gi] = 1.0, -1.0
    X[2 * lignes, 2 * G], X[2 * lignes + 1, 2 * G] = S, S
    X[2 * lignes, 2 * G + 1], X[2 * lignes + 1, 2 * G + 1] = D, -D
    y = np.zeros(2 * n)
    y[0::2], y[1::2] = [l["x"] for l in F], [l["y"] for l in F]

    def valeur(t):
        e = np.clip(X @ t, -30, 30)
        return float(np.sum(np.exp(e) - y * e))

    t = np.concatenate([m, nn, [1.0, 1.0]])
    ft = valeur(t)
    for _ in range(100):
        e = np.exp(np.clip(X @ t, -30, 30))
        gr = X.T @ (e - y)
        H = (X * e[:, None]).T @ X + 1e-6 * np.eye(X.shape[1])
        try:
            pas = np.linalg.solve(H, gr)
        except np.linalg.LinAlgError:
            break
        p, q, fq = 1.0, t, ft
        while p > 1e-8:
            q = t - p * pas
            fq = valeur(q)
            if fq <= ft - 1e-4 * p * float(gr @ pas):
                break
            p *= 0.5
        if not fq <= ft:
            break
        ecart, t, ft = ft - fq, q, fq
        if abs(ecart) < 1e-10 or np.max(np.abs(p * pas)) < 1e-9:
            break
    gam = [float(min(max(t[2 * G], 0.0), GAMMA_MAX)), float(min(max(t[2 * G + 1], 0.0), GAMMA_MAX))]
    cen = {c: {"a": float(t[i]), "e": float(t[G + i]), "m": float(m[i]), "n": float(nn[i])} for c, i in ig.items()}
    if not seul:
        w = np.array([np.sum(gi == i) for i in range(G)], dtype=float)
        w /= w.sum()
        cen[MOYENNE] = {"a": float(w @ t[:G]), "e": float(w @ t[G:2 * G]), "m": float(w @ m), "n": float(w @ nn)}
    for c, source in g.items():
        if c not in cen:
            cen[c] = dict(cen[source if source in cen else MOYENNE])
    return gam, cen


def _retrecir(corr: dict, coupes_l: list, lam, mu) -> tuple[np.ndarray, np.ndarray]:
    lam, mu = np.asarray(lam, dtype=float), np.asarray(mu, dtype=float)
    if not (corr.get("options") or {}).get("retrecissement"):
        return lam, mu
    cen, (gs, gd) = corr["centres"], corr["gamma"]
    k = [cen.get(c) or cen[MOYENNE] for c in coupes_l]
    s, d = niveau_ecart(lam, mu)
    s2 = np.array([v["a"] for v in k]) + gs * (s - np.array([v["m"] for v in k]))
    d2 = np.array([v["e"] for v in k]) + gd * (d - np.array([v["n"] for v in k]))
    return np.exp(s2 + d2), np.exp(s2 - d2)


def _rho(corr: dict, coupes_l: list) -> np.ndarray:
    r = corr.get("rho") or {}
    return np.array([r.get(c, r.get(MOYENNE, 0.0)) for c in coupes_l], dtype=float)


def _logit(p):
    p = np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def probas_lot(corr: dict | None, coupes_l: list, lam, mu, brut_plus, brut_btts) -> tuple[np.ndarray, np.ndarray]:
    """(plus de 2,5 buts, les deux marquent) de n matchs d'après la correction `corr`. brut_* : les % de la grille du
    candidat (utilisés tels quels quand aucune correction de la grille n'est retenue)."""
    opt = (corr or {}).get("options") or {}
    if any(opt.get(o) for o in OPTIONS_BUTS):
        l2, m2 = _retrecir(corr, coupes_l, lam, mu)
        pp, pb = _buts(grilles(l2, m2, _rho(corr, coupes_l), float(corr.get("phi") or 0.0)))
    else:
        pp, pb = np.asarray(brut_plus, dtype=float), np.asarray(brut_btts, dtype=float)
    lo = (corr or {}).get("logistique")
    if lo:
        ab = [lo.get(c) or lo.get(MOYENNE) or {} for c in coupes_l]
        for cle, v in (("plus2.5", pp), ("btts", pb)):
            a = np.array([(x.get(cle) or [0.0, 1.0])[0] for x in ab])
            b = np.array([(x.get(cle) or [0.0, 1.0])[1] for x in ab])
            v[:] = 1.0 / (1.0 + np.exp(-(a + b * _logit(v))))
    return np.clip(pp, EPS, 1 - EPS), np.clip(pb, EPS, 1 - EPS)


def probas_buts(corr: dict | None, coupe: str, lam: float, mu: float, brut: dict) -> dict:
    """{"plus2.5", "btts"} d'un match (production) ; brut = les deux % de la grille du candidat."""
    pp, pb = probas_lot(corr, [coupe], [lam], [mu], np.array([brut["plus2.5"]], dtype=float),
                        np.array([brut["btts"]], dtype=float))
    return {"plus2.5": float(pp[0]), "btts": float(pb[0])}


def apprendre_buts(L: list[dict], coupes, herite: dict | None, options: dict | None,
                   n_min: int = C2.RECALAGE_MIN) -> dict:
    """La correction des buts apprise sur des lignes de rejeu {"coupe", "lam", "mu", "x", "y", "p"}, dans l'ordre
    fixe : rétrécissement (scores), ρ (scores), surdispersion φ (scores), enfin — sans rétrécissement — le recalage
    logistique par coupe. Renvoie {"options", "gamma", "centres", "rho", "phi", "logistique", "n"}."""
    opt = {o: bool((options or {}).get(o)) for o in OPTIONS_BUTS}
    corr = {"options": opt, "gamma": [1.0, 1.0], "centres": {}, "rho": {}, "phi": 0.0, "logistique": None, "n": len(L)}
    if not L:
        return corr
    cl = [l["coupe"] for l in L]
    lam, mu = np.array([l["lam"] for l in L], dtype=float), np.array([l["mu"] for l in L], dtype=float)
    x, y = np.array([l["x"] for l in L], dtype=int), np.array([l["y"] for l in L], dtype=int)
    pleins, g = _groupes(L, coupes, herite, n_min)
    grille_changee = any(opt.values())
    if opt["retrecissement"]:
        gam, cen = apprendre_retrecissement(L, coupes, herite, n_min)
        corr["gamma"] = [round(v, 5) for v in gam]
        corr["centres"] = {c: {k: round(v, 5) for k, v in d.items()} for c, d in cen.items()}
    if grille_changee:
        l2, m2 = _retrecir(corr, cl, lam, mu)
        un = np.ones(len(L))
        rho = {MOYENNE: round(float(MO.estimer_rho(x, y, l2, m2, un)), 5)}
        if opt["rho_coupe"]:
            for c in pleins:
                k = np.array([v == c for v in cl])
                rho[c] = round(float(MO.estimer_rho(x[k], y[k], l2[k], m2[k], un[k])), 5)
        for c, source in g.items():
            rho.setdefault(c, rho.get(source, rho[MOYENNE]))
        corr["rho"] = rho
        if opt["surdispersion"]:
            rl = _rho(corr, cl)
            xi, yi, lig = np.minimum(x, MO.MAX_BUTS), np.minimum(y, MO.MAX_BUTS), np.arange(len(L))

            def nll(phi):
                return -float(np.sum(np.log(np.maximum(grilles(l2, m2, rl, phi)[lig, xi, yi], 1e-12))))
            corr["phi"] = round(float(MO.section_doree(nll, 0.0, PHI_MAX, tol=1e-3)), 4)
    if not opt["retrecissement"]:
        bp = np.array([l["p"]["plus"][2.5] for l in L], dtype=float)
        bb = np.array([l["p"]["btts"] for l in L], dtype=float)
        pp, pb = probas_lot({**corr, "logistique": None}, cl, lam, mu, bp, bb)
        op, ob = (x + y > 2.5).astype(float), ((x > 0) & (y > 0)).astype(float)
        lo = {}
        for c in pleins:
            k = np.array([v == c for v in cl])
            lo[c] = {"plus2.5": [round(float(v), 4) for v in RC.logistique(_logit(pp[k]), op[k])],
                     "btts": [round(float(v), 4) for v in RC.logistique(_logit(pb[k]), ob[k])]}
        neutre = {"plus2.5": [0.0, 1.0], "btts": [0.0, 1.0]}
        for c, source in g.items():
            lo.setdefault(c, lo.get(source, neutre))
        lo.setdefault(MOYENNE, neutre)
        corr["logistique"] = lo
    return corr


def pertes_buts(pp, pb, L: list[dict]) -> np.ndarray:
    """Par match : la somme des deux log loss (plus de 2,5 buts, les deux marquent)."""
    x, y = np.array([l["x"] for l in L]), np.array([l["y"] for l in L])
    pp, pb = np.clip(pp, EPS, 1 - EPS), np.clip(pb, EPS, 1 - EPS)
    return -np.log(np.where(x + y > 2.5, pp, 1 - pp)) - np.log(np.where((x > 0) & (y > 0), pb, 1 - pb))


def hors_saison(rejeu: list[dict], coupes, herite: dict | None, options: dict | None,
                n_min: int = C2.RECALAGE_MIN) -> tuple[np.ndarray, np.ndarray]:
    """Les % de buts de chaque ligne du rejeu, corrigés par des paramètres appris sur les AUTRES saisons du rejeu."""
    pp, pb = np.full(len(rejeu), 0.5), np.full(len(rejeu), 0.5)
    for s in sorted({l["s"] for l in rejeu}):
        dans = [i for i, l in enumerate(rejeu) if l["s"] == s]
        reste = [l for l in rejeu if l["s"] != s]
        corr = apprendre_buts(reste, coupes, herite, options, n_min)
        H = [rejeu[i] for i in dans]
        a, b = probas_lot(corr, [l["coupe"] for l in H], [l["lam"] for l in H], [l["mu"] for l in H],
                          np.array([l["p"]["plus"][2.5] for l in H], dtype=float),
                          np.array([l["p"]["btts"] for l in H], dtype=float))
        pp[dans], pb[dans] = a, b
    return pp, pb


def choisir_buts(rejeu: list[dict], coupes, herite: dict | None, seuil: float = C2.SEUIL_OPTION,
                 n_min: int = C2.RECALAGE_MIN, journal=lambda t: None):
    """Choix glouton des corrections des buts, dans l'ordre fixe OPTIONS_BUTS, saison par saison laissée de côté.
    Renvoie (options, détail, (% de la référence), (% après corrections)) — les % sont ceux de chaque ligne, corrigés
    hors de sa saison."""
    retenues = {o: False for o in OPTIONS_BUTS}
    detail = {"n": len(rejeu), "seuil": seuil, "erreurs_types": C2.Z_OPTION, "depart": None, "arrivee": None,
              "options": {o: {"gain": None, "retenue": False} for o in OPTIONS_BUTS}}
    if len({l["s"] for l in rejeu}) < 2 or len(rejeu) < 2:
        vide = (np.zeros(0), np.zeros(0))
        return retenues, detail, vide, vide
    ref = hors_saison(rejeu, coupes, herite, retenues, n_min)
    cur, notes = ref, pertes_buts(*ref, rejeu)
    detail["depart"] = round(float(notes.mean()), 5)
    journal(f"  buts — référence (grille du candidat + recalage logistique, saison laissée de côté) : {len(rejeu)} matchs, "
            f"note {detail['depart']}")
    for o in OPTIONS_BUTS:
        essai = {**retenues, o: True}
        pe = hors_saison(rejeu, coupes, herite, essai, n_min)
        d = notes - pertes_buts(*pe, rejeu)
        g, et = float(d.mean()), float(d.std(ddof=1) / math.sqrt(len(d)))
        ok = bool(g >= seuil and g > C2.Z_OPTION * et)
        detail["options"][o] = {"gain": round(g, 5), "erreur_type": round(et, 5), "retenue": ok}
        journal(f"  correction {o:15} gain {g:+.5f} (erreur type {et:.5f}) → {'retenue' if ok else 'écartée'}")
        if ok:
            retenues, cur, notes = essai, pe, notes - d
    detail["arrivee"] = round(float(notes.mean()), 5)
    return retenues, detail, ref, cur
