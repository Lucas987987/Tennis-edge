#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/reglementaire_foot.py — paquet 988 : le score à 90 MINUTES d'un match de coupe (honnêteté des bilans).

RÈGLE (écrite avant le code, 14/12/2026)
  Les pronostics de l'algo foot — victoire / nul, plus ou moins de buts, les deux équipes marquent, double chance,
  écart, score exact — portent sur le TEMPS RÉGLEMENTAIRE (90 minutes et le temps additionnel). Le score qu'ESPN
  donne d'un match de coupe terminé inclut la prolongation (jamais les tirs au but). Donc, pour un match de coupe :
    1. match sans prolongation (ESPN ne le marque ni « AET » ni « PEN ») : le score final EST le score à 90 minutes ;
    2. match marqué « prolongation » ou « tirs au but » : on prend le score à 90 minutes quand il est CONNU, dans
       l'ordre : (a) le score par période d'ESPN (`linescores` : au moins trois périodes dont la somme redonne le
       score final → les deux premières) ; (b) la liste des buts (`details`) si elle est COMPLÈTE (autant de buts par
       équipe que le score final, toutes les minutes lisibles) → les buts de minute ≤ 90 (« 90'+4' » compte 90) ;
       (c) un score final de 0-0 : le score à 90 minutes était forcément 0-0 ;
    3. match marqué « prolongation » SANS score à 90 minutes connu : ÉCARTÉ DU JUGEMENT de ces pronostics (ni vu
       juste, ni raté, ni dans la règle de retrait, ni dans le fantôme) mais COMPTÉ (le bilan affiche combien de
       matchs sont ainsi écartés). On ne devine jamais un score à 90 minutes.
  Ne changent pas : la mi-temps (déjà à part) et la QUALIFICATION, qui se juge sur le score final, prolongation et
  tirs au but compris. Le score affiché reste le score final, avec la mention « a.p. » ou « t.a.b. ».

  Où la règle s'applique : le suivi en direct (previsions_foot.suivre, issue_suivi, bilan_direct, retraits, la vue du
  fantôme), les pages (« vu juste » d'un match de coupe) et les études de coupe À VENIR (matchs_joues_90 ci-dessous
  remplace etude_coupes_foot.matchs_joues).

  ÉTUDES DÉJÀ JUGÉES (966, 983, 987) : elles ne sont PAS relancées. Elles ont été jugées sur le score final ESPN,
  prolongation comprise (limite écrite dans etude_coupes_v2_foot.py). Impact attendu, à mesurer à la prochaine
  étude et non mesuré ici : seuls les matchs allés en prolongation sont concernés (tours à élimination directe et
  tours préliminaires — de l'ordre de 1 à 3 % des matchs de coupe), et parmi eux seulement ceux où un but a été
  marqué en prolongation. Sens du biais : un peu trop de victoires et pas assez de nuls, un peu trop de buts (plus
  de 2,5 buts, les deux marquent) sur ces matchs-là. Trop peu de matchs pour renverser un verdict, mais assez pour
  que les prochaines études partent du score à 90 minutes.

Fonctions pures : aucun fichier lu ni écrit, aucune cote.
"""
from __future__ import annotations

PROLONGATION = ("ap", "tab")


def _score(s):
    """[dom, ext] en entiers positifs, ou None."""
    if isinstance(s, (list, tuple)) and len(s) == 2 and all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in s):
        return [int(s[0]), int(s[1])]
    return None


def depuis_periodes(periodes, final):
    """(a) `linescores` : periodes = [[buts dom par période], [buts ext par période]] → le score après les deux
    premières périodes, seulement s'il y a au moins trois périodes lisibles dont la somme redonne le score final."""
    final = _score(final)
    if final is None or not isinstance(periodes, (list, tuple)) or len(periodes) != 2:
        return None
    for p, tot in zip(periodes, final):
        if not isinstance(p, (list, tuple)) or len(p) < 3 or any(not isinstance(x, int) or isinstance(x, bool) or x < 0 for x in p) \
                or sum(p) != tot:
            return None
    return [int(sum(periodes[0][:2])), int(sum(periodes[1][:2]))]


def depuis_buts(buts, final):
    """(b) `details` : buts = [(côté "dom" / "ext", minute)] sans les tirs au but → les buts de minute ≤ 90, seulement
    si la liste est complète (autant de buts par côté que le score final, toutes les minutes connues)."""
    final = _score(final)
    if final is None:
        return None
    out = []
    for cote, tot in zip(("dom", "ext"), final):
        mins = [m for c, m in buts if c == cote]
        if len(mins) != tot or any(not isinstance(m, int) or isinstance(m, bool) for m in mins):
            return None
        out.append(sum(1 for m in mins if m <= 90))
    if any(c not in ("dom", "ext") for c, _ in buts):
        return None
    return out


def score_90(final, fin=None, s90=None):
    """(score à 90 minutes ou None, le match est-il allé en prolongation ?) — la règle du module.
    final = [dom, ext] (score ESPN, prolongation comprise) ; fin = "ap" / "tab" / None ; s90 = score à 90 minutes
    relevé par la collecte (ou None)."""
    final = _score(final)
    if final is None:
        return None, fin in PROLONGATION
    if fin not in PROLONGATION:
        return final, False
    s = _score(s90)
    if s is not None and s[0] <= final[0] and s[1] <= final[1]:
        return s, True
    if final == [0, 0]:
        return [0, 0], True
    return None, True


def prolongations(doc_coupes: dict, doc_details: dict, coupes) -> dict:
    """{(coupe, identifiant ESPN): {"fin": "ap" | "tab", "s90": [dom, ext] (si connu)}} — les deux sources de la
    collecte : foot/brut/coupes.json.gz (7e et 8e valeurs d'un match, écrites par le paquet 988) et
    foot/brut/coupes_details.json.gz (clés « fin » et « s90 »)."""
    out = {}
    for c in coupes:
        dd = ((doc_details or {}).get("matchs") or {}).get(c) or {}
        for ident, m in (((doc_coupes or {}).get("matchs") or {}).get(c) or {}).items():
            if not isinstance(m, (list, tuple)) or len(m) < 6:
                continue
            v = dd.get(ident) if isinstance(dd.get(ident), dict) else {}
            fin = (m[6] if len(m) > 6 and m[6] in PROLONGATION else None) or (v.get("fin") if v.get("fin") in PROLONGATION else None)
            if not fin:
                continue
            x = {"fin": fin}
            s = _score(m[7] if len(m) > 7 else None) or _score(v.get("s90"))
            if s is not None:
                x["s90"] = s
            out[(c, str(ident))] = x
    return out


def matchs_joues_90(doc_coupes: dict, doc_details: dict, coupes) -> tuple[list, dict]:
    """Pour les études de coupe À VENIR : les matchs terminés au format d'etude_coupes_foot.matchs_joues, mais avec
    le score à 90 MINUTES (x, y) ; « final » garde le score ESPN et « prol » la fin du match ("ap" / "tab") quand il y
    a eu prolongation. Un match en prolongation sans score à 90 minutes connu est écarté. Renvoie (matchs, compte)
    avec compte = {"prolongations": n, "ecartes": n}."""
    import coupes_foot as CF
    import modele_foot as MO
    P = prolongations(doc_coupes, doc_details, coupes)
    out, compte = [], {"prolongations": 0, "ecartes": 0}
    for c in coupes:
        for ident, m in sorted((((doc_coupes or {}).get("matchs") or {}).get(c) or {}).items()):
            if len(m) < 6 or m[5] != "post" or m[3] is None or m[4] is None:
                continue
            p = P.get((c, str(ident))) or {}
            s, prol = score_90([int(m[3]), int(m[4])], p.get("fin"), p.get("s90"))
            if prol:
                compte["prolongations"] += 1
            if s is None:
                compte["ecartes"] += 1
                continue
            jour = str(m[0])[:10]
            o = MO.jour(jour)
            l = {"coupe": c, "o": o, "L": CF.lundi(o), "s": CF.saison_du(jour), "dom": m[1], "ext": m[2], "x": s[0], "y": s[1]}
            if prol:
                l["final"], l["prol"] = [int(m[3]), int(m[4])], p["fin"]
            out.append(l)
    out.sort(key=lambda r: (r["o"], r["coupe"]))
    return out, compte


def score_juge(v: dict, coupes) -> list | None:
    """Le score qui juge les pronostics du temps réglementaire pour une entrée du suivi : le score à 90 minutes d'un
    match de coupe (détails « fin » et « s90 »), le score final partout ailleurs ; None = écarté du jugement."""
    if v.get("div") in coupes:
        d = v.get("details") if isinstance(v.get("details"), dict) else {}
        return score_90(v.get("score"), d.get("fin"), d.get("s90"))[0]
    return v.get("score")


def ecarte(v: dict, coupes) -> bool:
    """Un match de coupe terminé, allé en prolongation, sans score à 90 minutes connu."""
    return "score" in v and v.get("div") in coupes and score_juge(v, coupes) is None


def suivi_90(suivi: dict, coupes) -> dict:
    """Une vue du suivi où le score de chaque match de coupe est son score à 90 minutes ; les matchs écartés (règle 3)
    n'y sont pas. Les entrées ne sont pas modifiées (copies)."""
    out = {}
    for k, v in suivi.items():
        if k.startswith("_") or not isinstance(v, dict) or "score" not in v or v.get("div") not in coupes:
            out[k] = v
            continue
        s = score_juge(v, coupes)
        if s is not None:
            out[k] = {**v, "score": s}
    return out
