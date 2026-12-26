#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/post_foot.py — paquet 958 : le brouillon X du foot, chaque matin, sur le Telegram privé (rien n'est publié seul).

    python foot/post_foot.py            # lit site/algo/foot.json au coffre, envoie le brouillon une fois par jour
    python foot/post_foot.py --essai    # affiche le brouillon sans rien envoyer

Le post : les deux matchs offerts du jour avec le % de l'algo (le favori, ou le pronostic principal du championnat),
puis la ligne du bilan d'hier (matchs jugés, vu juste). DEPUIS LE 1123 : les matchs du jour, dans la forme du
bouton « Post X » du site (post_jour, plus bas) ; l'ancien post ne sert plus que les jours sans match à poster. Le lien et l'offre du compte gratuit vont dans la réponse sous
le post (comme le basket, paquets 897 et 944). Même garde-fou que le basket : aucun mot de pari ni de prix.

PAQUET 1103 (21/12/2026, Lucas : « Oui pour les trois ») — la ligne « 🎯 Radar de l'algo » (1 à 2 cartes du jour, les
plus sûres, avec leur preuve courte ; règle écrite avant le code plus bas, à brouillon_matin).

PAQUET 995 (Lucas : « la Ligue des champions sur X, en vidéo ») — LES SOIRS DE COUPE. Règle écrite avant le code :
  - un « soir de coupe » = au moins un match de CL, EL ou ECL, pas encore joué, dont le coup d'envoi tombe ce jour-là
    (jour de Paris) et qui porte au moins un pronostic PUBLIÉ pour sa coupe (la clé « p » du document : rien d'autre) ;
  - L'AFFICHE d'une coupe = le match du jour le mieux classé par cette règle fixe, dans l'ordre :
      1. le plus de clubs des cinq grands championnats (Premier League, Liga, Bundesliga, Serie A, Ligue 1), lus dans
         la clé « clubs » du bloc de la coupe (nom ESPN → championnat) ;
      2. puis la plus grande somme des matchs européens joués par les deux clubs depuis 2011 (clé « europe », « n ») ;
      3. puis le match le plus serré (plus petit écart entre les deux victoires du 1N2, s'il est publié) ;
      4. puis le coup d'envoi le plus tardif, puis l'ordre alphabétique de l'identifiant.
    Rien dans cette règle ne regarde le % du favori pour choisir un match « facile », ni aucun prix ;
  - le brouillon du matin met EN TÊTE l'affiche de Ligue des champions (le % du 1N2 s'il est publié, sinon le pronostic
    principal publié ; le score le plus probable s'il est dans le document), puis UNE ligne par autre coupe (son
    affiche, et le nombre des autres matchs) ; viennent ensuite les matchs offerts (sans redite) et le bilan d'hier ;
  - les coupes sont « en rodage » : c'est dit dans le post. Le lien (page de la Ligue des champions un soir de CL) part
    dans la réponse sous le post, comme l'existant. Mêmes mots interdits ; seule mention permise : « sans aucune cote ».
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import zoneinfo

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "..", "basket"))
sys.path.insert(0, os.path.join(ICI, "..", "scripts"))
sys.path.insert(0, os.path.join(ICI, "..", "simulateur"))
import post_offerts as PO  # noqa: E402

PARIS = zoneinfo.ZoneInfo("Europe/Paris")
CLE_DOC, CLE_FAIT = "site/algo/foot.json", "prive/foot/post_fait.json"
# 980 (Lucas : « les décalages du foot visibles », avec le brouillon X comme au tennis, paquet 898) : le décalage OFFERT du
# foot (celui des comptes gratuits, prive/foot/decalages/libre.json), en second brouillon, une fois par jour, s'il se joue
# dans les 24 h. Sur X, le mot « cote » est permis (jamais « je vous conseille de parier ») ; aucun autre mot de pari.
CLE_DECALAGE, CLE_FAIT_DC = "prive/foot/decalages/libre.json", "prive/foot/post_decalage_fait.json"
DECALAGE_X = False   # 981 (Lucas) : décalages retirés du site — le rejeu historique montre qu'ils ne tiennent pas
LIB = {"plus1.5": "plus de 1,5 but", "plus2.5": "plus de 2,5 buts", "plus3.5": "plus de 3,5 buts",
       "btts": "les deux équipes marquent"}


def heure(m: dict) -> str:
    d = dt.datetime.fromisoformat(m["debut"].replace("Z", "+00:00")).astimezone(PARIS)
    return f"{d.hour} h {d.minute:02d}"


def ligne_match(m: dict) -> str | None:
    p = m.get("p") or {}
    if "1n2" in p:
        q = p["1n2"]
        k = max("1N2", key=lambda r: q[r])
        qui = {"1": m["dom"], "N": "le nul", "2": m["ext"]}[k]
        return f"⚽ {m['dom']} – {m['ext']} ({m['comp']}, {heure(m)}) : l'algo voit {qui} à {round(100 * q[k])} %"
    for k in ("btts", "plus2.5", "plus1.5", "plus3.5"):
        if k in p:
            return f"⚽ {m['dom']} – {m['ext']} ({m['comp']}, {heure(m)}) : {LIB[k]} à {round(100 * p[k])} %"
    return None


# ------------------------------------------------------------------ 995 : les soirs de coupe
COUPES = {"CL": "Ligue des champions", "EL": "Ligue Europa", "ECL": "Conference League"}
GRANDS = ("E0", "SP1", "D1", "I1", "F1")
PAGES_COUPES = {"CL": "ligue-des-champions", "EL": "ligue-europa", "ECL": "conference-league"}


def _debut(m: dict) -> dt.datetime | None:
    try:
        d = dt.datetime.fromisoformat(str(m["debut"]).replace("Z", "+00:00"))
    except (KeyError, ValueError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def _bloc(doc: dict, cle: str) -> dict:
    """Les clés « clubs » ou « europe » des trois coupes réunies (un club garde la même identité d'une coupe à l'autre)."""
    out: dict = {}
    for c in COUPES:
        v = ((doc.get("competitions") or {}).get(c) or {}).get(cle)
        if isinstance(v, dict):
            for k, x in v.items():
                out.setdefault(k, x)
    return out


def matchs_coupe(doc: dict, jour: str, coupe: str) -> list[dict]:
    """Les matchs de la coupe à jouer ce jour-là (jour de Paris) qui portent au moins un pronostic publié."""
    out, vus = [], set()
    for m in doc.get("matchs", []):
        d = _debut(m) if isinstance(m, dict) else None
        if (d is None or m.get("div") != coupe or m.get("fini") or m.get("attente") or not m.get("p")
                or not m.get("dom") or not m.get("ext") or m.get("id") in vus or d.astimezone(PARIS).date().isoformat() != jour):
            continue
        vus.add(m.get("id"))
        out.append(m)
    return out


def rang_affiche(m: dict, clubs: dict, europe: dict) -> tuple:
    """La clé de tri de la règle (995) : le plus petit tuple est la plus belle affiche."""
    grands = sum(1 for n in (m["dom"], m["ext"]) if isinstance(clubs.get(n), (list, tuple)) and clubs[n] and clubs[n][0] in GRANDS)
    vecu = 0
    for n in (m["dom"], m["ext"]):
        try:
            vecu += int((europe.get(n) or {}).get("n") or 0)
        except (TypeError, ValueError, AttributeError):
            pass
    q = (m.get("p") or {}).get("1n2")
    try:
        ecart = round(abs(float(q["1"]) - float(q["2"])), 4)
    except (TypeError, KeyError, ValueError):
        ecart = 2.0                                       # 1N2 non publié : après les matchs qui l'ont
    return (-grands, -vecu, ecart, -_debut(m).timestamp(), str(m.get("id")))


def affiche(doc: dict, jour: str, coupe: str = "CL") -> dict | None:
    """L'affiche du jour de la coupe (règle fixe du 995), ou None s'il n'y a pas de match publié ce jour-là."""
    ms = matchs_coupe(doc, jour, coupe)
    if not ms:
        return None
    clubs, europe = _bloc(doc, "clubs"), _bloc(doc, "europe")
    return min(ms, key=lambda m: rang_affiche(m, clubs, europe))


# ------------------------------------------------------------------ 1059 : l'affiche du jour, tous championnats
# 1059 (17/12/2026, Lucas : « On doit travailler sur les vidéos foot pour les partages ») — la vidéo automatique du jour
# (foot/video_foot.py) porte sur L'AFFICHE DU JOUR TOUS CHAMPIONNATS CONFONDUS. affiche() ci-dessus ne regarde qu'une
# coupe : elle est étendue ici, sans rien changer à la règle du 995. Règle écrite avant le code :
#   - candidats : les matchs du jour de Paris, PAS ENCORE COMMENCÉS (coup d'envoi au moins `marge_min` minutes après
#     maintenant), ni joués ni en attente du résultat, qui portent au moins un pronostic PUBLIÉ (clé « p ») et leurs buts
#     prévus (clé « buts ») ; tous les championnats publiés et les trois Coupes d'Europe ;
#   - classement, dans l'ordre :
#       1. le plus de clubs des cinq grands championnats (un match de Ligue 1, Premier League, Liga, Bundesliga ou Serie A
#          en compte 2 ; Ligue 2 et Championship : 0 ; une coupe : la clé « clubs » de son bloc, comme le 995) ;
#       2. puis la compétition : Ligue des champions, puis les cinq grands championnats (à égalité), puis Ligue Europa,
#          puis Conference League, puis le reste ;
#       3. puis le match le plus serré (plus petit écart entre les deux victoires du 1N2 publié ; sans 1N2 publié : après) ;
#       4. puis le coup d'envoi le plus tardif, puis l'ordre alphabétique de l'identifiant.
#     Rien ne regarde le % du favori pour choisir un match « facile », ni aucun prix.
RANG_COMP_JOUR = {"CL": 0, "F1": 1, "E0": 1, "SP1": 1, "I1": 1, "D1": 1, "EL": 2, "ECL": 3}


def matchs_jour(doc: dict, jour: str, maintenant: dt.datetime | None = None, marge_min: int = 0) -> list[dict]:
    """1059 : les matchs du jour (jour de Paris) de toutes les compétitions, pas encore commencés, avec un pronostic publié."""
    out, vus = [], set()
    limite = (maintenant + dt.timedelta(minutes=marge_min)) if maintenant else None
    for m in doc.get("matchs", []):
        d = _debut(m) if isinstance(m, dict) else None
        b = m.get("buts") if isinstance(m, dict) else None
        if (d is None or m.get("fini") or m.get("attente") or not isinstance(m.get("p"), dict) or not m.get("p")
                or not (isinstance(b, (list, tuple)) and len(b) == 2 and all(isinstance(x, (int, float)) for x in b))
                or not m.get("dom") or not m.get("ext") or m.get("id") in vus or d.astimezone(PARIS).date().isoformat() != jour
                or (limite is not None and d <= limite)):
            continue
        vus.add(m.get("id"))
        out.append(m)
    return out


def rang_jour(m: dict, clubs: dict) -> tuple:
    """1059 : la clé de tri de l'affiche du jour (le plus petit tuple est la plus belle affiche)."""
    if m.get("div") in GRANDS:
        grands = 2
    elif m.get("div") in COUPES:
        grands = sum(1 for n in (m["dom"], m["ext"]) if isinstance(clubs.get(n), (list, tuple)) and clubs[n] and clubs[n][0] in GRANDS)
    else:
        grands = 0
    q = (m.get("p") or {}).get("1n2")
    try:
        ecart = round(abs(float(q["1"]) - float(q["2"])), 4)
    except (TypeError, KeyError, ValueError):
        ecart = 2.0
    return (-grands, RANG_COMP_JOUR.get(m.get("div"), 4), ecart, -_debut(m).timestamp(), str(m.get("id")))


def affiche_jour(doc: dict, jour: str, maintenant: dt.datetime | None = None, marge_min: int = 0) -> dict | None:
    """1059 : l'affiche du jour, tous championnats confondus (règle fixe ci-dessus), ou None."""
    ms = matchs_jour(doc, jour, maintenant, marge_min)
    if not ms:
        return None
    clubs = _bloc(doc, "clubs")
    return min(ms, key=lambda m: rang_jour(m, clubs))


def pronostic(m: dict) -> str | None:
    """« Arsenal à 48 % » (1N2 publié) ou « plus de 2,5 buts à 61 % » (pronostic principal publié) ; sinon None."""
    p = m.get("p") or {}
    if isinstance(p.get("1n2"), dict):
        q = p["1n2"]
        k = max("1N2", key=lambda r: q[r])
        qui = {"1": m["dom"], "N": "le nul", "2": m["ext"]}[k]
        return f"{qui} à {round(100 * q[k])} %"
    for k in ("btts", "plus2.5", "plus1.5", "plus3.5"):
        if isinstance(p.get(k), (int, float)):
            return f"{LIB[k]} à {round(100 * p[k])} %"
    return None


def score_probable(m: dict) -> str | None:
    """« Real Madrid 2-1 Arsenal » : le premier des scores du document (présent seulement si le 1N2 est publié)."""
    s = (m.get("scores") or [None])[0]
    if isinstance(s, (list, tuple)) and len(s) >= 2 and all(isinstance(x, int) for x in s[:2]):
        return f"{m['dom']} {s[0]}-{s[1]} {m['ext']}"
    return None


def lignes_coupes(doc: dict, jour: str) -> tuple[list[str], set]:
    """(les lignes de tête du post un soir de coupe, les identifiants des matchs déjà cités)."""
    lignes, cites = [], set()
    a = affiche(doc, jour, "CL")
    pr = pronostic(a) if a else None
    if a and pr:
        cites.add(a["id"])
        lignes.append(f"⭐ Ligue des champions, l'affiche du soir : {a['dom']} – {a['ext']} ({heure(a)})")
        if isinstance((a.get("p") or {}).get("1n2"), dict):
            q = a["p"]["1n2"]
            pr = f"{a['dom']} {round(100 * q['1'])} %, nul {round(100 * q['N'])} %, {a['ext']} {round(100 * q['2'])} %"
        lignes.append(f"L'algo, calculé sans aucune cote : {pr}.")
        sc = score_probable(a)
        if sc:
            lignes.append(f"Score le plus probable : {sc}.")
        n = len(matchs_coupe(doc, jour, "CL")) - 1
        if n > 0:
            lignes.append(f"Et {n} autre{'s' if n > 1 else ''} match{'s' if n > 1 else ''} de Ligue des champions ce soir.")
    for c in ("EL", "ECL"):
        b = affiche(doc, jour, c)
        pr = pronostic(b) if b else None
        if not (b and pr):
            continue
        cites.add(b["id"])
        n = len(matchs_coupe(doc, jour, c)) - 1
        plus = f" (+ {n} autre{'s' if n > 1 else ''} match{'s' if n > 1 else ''})" if n > 0 else ""
        lignes.append(f"🏆 {COUPES[c]} : {b['dom']} – {b['ext']} ({heure(b)}), {pr}{plus}")
    if lignes:
        lignes.append("Coupes d'Europe : pronostics en rodage, publiés avant les matchs.")
    return lignes, cites


def lien_du_jour(doc: dict, jour: str) -> str:
    a = affiche(doc, jour, "CL")
    return f"https://gamesetalgo.com/foot/{PAGES_COUPES['CL']}" if a and pronostic(a) else "https://gamesetalgo.com/foot"


def bilan_hier(doc: dict, hier: str) -> str | None:
    n = ok = 0
    for m in doc.get("matchs", []):
        if not m.get("fini") or m.get("date") != hier or "1n2" not in (m.get("p") or {}):
            continue
        q, (x, y) = m["p"]["1n2"], m["score"]
        n += 1
        ok += max("1N2", key=lambda r: q[r]) == ("1" if x > y else "N" if x == y else "2")
    return f"📊 Hier : favori de l'algo vu juste sur {ok} des {n} matchs jugés." if n else None


def post(doc: dict, jour: str, hier: str) -> str | None:
    tete, cites = lignes_coupes(doc, jour) if jour else ([], set())          # 995 : les soirs de coupe
    off = [m for m in doc.get("matchs", []) if m.get("id") in set(doc.get("offerts", [])) and m.get("id") not in cites]
    lignes = [l for l in (ligne_match(m) for m in off) if l]
    if not lignes and not tete:
        return None
    b = bilan_hier(doc, hier)
    if not tete:
        return ("⚽ L'algo foot du jour, calculé sans aucune cote, seulement là où il a fait ses preuves :\n\n"
                + "\n".join(lignes) + ("\n\n" + b if b else "")
                + "\n\nTout le détail (buts attendus, scores probables) : https://gamesetalgo.com/foot")
    suite = ("\n\n⚽ Aussi aujourd'hui, là où l'algo a fait ses preuves :\n" + "\n".join(lignes)) if lignes else ""
    return ("\n".join(tete) + suite + ("\n\n" + b if b else "")
            + f"\n\nTout le détail (buts attendus, scores probables) : {lien_du_jour(doc, jour)}")


# ------------------------------------------------------------------ 1103 : la ligne « 🎯 Radar de l'algo »
# 1103 (21/12/2026, Lucas : « Oui pour les trois ») — le brouillon du matin porte aussi le RADAR DE L'ALGO (paquet 1102,
# bloc « radar » du document complet site/algo/foot.json, où toutes les cartes sont visibles). Règle écrite avant le code :
#   - cartes retenues : celles du radar dont le match se joue AUJOURD'HUI (jour de Paris) et n'a pas encore commencé,
#     avec un libellé et un % ; les PLUS SÛRES d'abord (plus haute probabilité, puis plus grande avance sur la fréquence
#     de base, puis l'identifiant) ; au plus RADAR_X = 2 cartes, une seule par match (pas de doublon visuel) ;
#   - chaque carte : le match, le critère annoncé, le % de l'algo et une PREUVE COURTE (« preuve : 74 % de réussite sur
#     1 240 matchs à 70–80 % » : la tranche du rejeu et du direct où tombe ce %) ;
#   - ≤ 280 caractères par post (longueur X de basket/post_offerts.longueur_x) : le bloc du radar le plus complet qui
#     tient dans un post (2 cartes avec preuve, sinon 1, sinon sans la preuve, sinon rien) ; il entre ENTIER dans le
#     post du matin s'il y tient, sinon il devient un 2e post du fil, sous le premier (jamais amputé pour tenir) ;
#   - aucun mot interdit (MOTS_INTERDITS de basket/post_offerts.py au complet) : une carte qui en contient un
#     n'est pas citée ; RIEN s'il n'y a aucune carte ;
#   - le lien gamesetalgo.com/foot/radar va dans la réponse sous le post, comme les liens existants.
RADAR_X = 2
LIEN_RADAR = "https://gamesetalgo.com/foot/radar"
LIMITE_X = 280


def _nb(n) -> str:
    return f"{int(n):,}".replace(",", " ")


def cartes_radar(doc: dict, jour: str, maintenant: dt.datetime) -> list[dict]:
    """1103 : les cartes du radar du jour, pas encore commencées, les plus sûres d'abord, une par match."""
    R = (doc or {}).get("radar")
    C = R.get("cartes") if isinstance(R, dict) else None
    out = []
    for c in C if isinstance(C, list) else []:
        d = _debut(c) if isinstance(c, dict) else None
        if (d is None or c.get("verrou") or not isinstance(c.get("p"), (int, float)) or not (c.get("lib") or {}).get("fr")
                or d <= maintenant or d.astimezone(PARIS).date().isoformat() != jour or not c.get("dom") or not c.get("ext")):
            continue
        out.append(c)
    out.sort(key=lambda c: (-float(c["p"]), -float(c.get("avance") or 0), str(c.get("id") or c.get("m") or "")))
    vus, garde = set(), []
    for c in out:
        k = c.get("m") or (c["dom"], c["ext"])
        if k in vus:
            continue
        vus.add(k)
        garde.append(c)
    return garde


def preuve_courte(c: dict) -> str:
    """« 74 % de réussite sur 1 240 matchs à 70–80 % » ou ''."""
    pv = c.get("preuve") or {}
    try:
        a, b = str(pv["tranche"]).split("-")
        return f"{round(float(pv['realise']))} % de réussite sur {_nb(pv['n'])} matchs à {a}–{b} %"
    except (KeyError, TypeError, ValueError):
        return ""


def ligne_radar(c: dict, avec_preuve: bool = True) -> str:
    """« • Hoffenheim – Bayern Munich (21 h 00) : Victoire de Bayern Munich, 78 % (preuve : 74 % de réussite sur 1 240
    matchs à 70–80 %) »"""
    pv = preuve_courte(c) if avec_preuve else ""
    return (f"• {c['dom']} – {c['ext']} ({heure(c)}) : {c['lib']['fr']}, {round(100 * float(c['p']))} %"
            + (f" (preuve : {pv})" if pv else ""))


def bloc_radar(doc: dict, jour: str, maintenant: dt.datetime, place: int = LIMITE_X) -> str | None:
    """1103 : le bloc « 🎯 Radar de l'algo » le plus complet qui tient dans `place` caractères (longueur X), ou None."""
    C = [c for c in cartes_radar(doc, jour, maintenant) if not PO.mots_interdits(ligne_radar(c))][:RADAR_X]
    if not C:
        return None
    for n, preuve in ((2, True), (1, True), (2, False), (1, False)):
        if n > len(C):
            continue
        t = "🎯 Radar de l'algo :\n" + "\n".join(ligne_radar(c, preuve) for c in C[:n])
        if PO.longueur_x(t) <= place:
            return t
    return None


def brouillon_matin(doc: dict, jour: str, hier: str, maintenant: dt.datetime | None = None,
                    question: str = "Et vous, vous voyez quoi ce soir ?") -> tuple[str, str] | None:
    """1103 : (titre, brouillon complet pour le Telegram privé) du matin : le post de toujours (958, 995) et, s'il y a des
    cartes du jour, le radar de l'algo, dans le post s'il y tient (≤ 280), sinon en 2e post du fil. None : rien à envoyer."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    t = post(doc, jour, hier)
    titre = "🐦 Brouillon X — Ligue des champions ce soir" if t and t.startswith("⭐") else "🐦 Brouillon X — foot du jour"
    lien_r = f"🎯 Le radar de l'algo, carte par carte : {LIEN_RADAR}"
    if not t:                                             # pas de match offert : le radar seul, s'il a des cartes
        r = bloc_radar(doc, jour, maintenant)
        if not r:
            return None
        return titre, PO.brouillon_x(r + "\n\n" + lien_r, question)
    if not bloc_radar(doc, jour, maintenant):
        return titre, PO.brouillon_x(t, question)
    r = bloc_radar(doc, jour, maintenant)                 # la version la plus complète qui tient dans un post
    tete, _, fin = t.rpartition("\n\n")                  # la dernière ligne du post de toujours porte le lien du jour
    p1, _ = PO.scinder_x(tete, None)
    if PO.longueur_x(p1 + "\n\n" + r) <= LIMITE_X:       # le radar tient ENTIER dans le post du matin
        return titre, PO.brouillon_x(tete + "\n\n" + r + "\n\n" + fin + "\n" + lien_r, question)
    # sinon : 2e post du fil (≤ 280 lui aussi), plutôt qu'un radar amputé dans le premier
    post1, rep = PO.scinder_x(t, None)
    rep2 = PO.scinder_x(lien_r, None)[1]
    if question and PO.longueur_x(r + "\n\n" + question) <= LIMITE_X:
        r += "\n\n" + question
    return titre + " — fil de 2 posts, à copier-coller dans l'ordre", (
        f"— Post 1/2 —\n{post1}\n\n— Post 2/2 (en fil sous le premier) —\n{r}"
        f"\n\n↪️ En réponse sous ton fil (les liens) :\n{rep}\n{rep2}\n{PO.ESSAI_X}")


# ------------------------------------------------------------------ 1123 : les matchs du jour, la forme du bouton du site
# 26/12/2026 (paquet 1123, Lucas : « fais le 3 ») — le brouillon du matin prend la forme la plus vue : celle du bouton
# « 📝 Post X · matchs du jour » de /foot (paquet 1122, algo/foot.html, bloc pxj…), elle-même reprise du basket, dont un
# post a fait 2 200 vues. Règles, les mêmes que le bouton (un test compare les deux textes, signe pour signe) :
#   - les matchs D'AUJOURD'HUI (heure de Paris) pas encore commencés, avec un pronostic publié ; aucun match : pas de post ;
#   - le plus net, le plus serré, le plus de buts attendus, puis chaque match par compétition (heure, les trois %, les
#     buts attendus — le score le plus probable était de 1-1 pour les 19 matchs du 26/12), le bilan d'hier, la phrase de preuve, le lien et les mots-clés ;
#   - un seul message à copier : il doit tenir dans un message Telegram (LONG_TG signes). Les grands samedis, les
#     compétitions du bas de l'ordre sont résumées en une ligne (« et n autres matchs »), jamais coupées en deux ;
#   - le radar de l'algo (1103) part ensuite dans un second message, à publier à part.
ORDRE_J = ("CL", "F1", "E0", "SP1", "I1", "D1", "EL", "ECL")
LONG_TG = 3800
_haut = lambda x: int(float(x) * 100 + 0.5)                # l'arrondi du site (Math.round), pas celui de Python

_fr1 = lambda x: f"{int(x * 10 + 0.5) / 10:.1f}".replace(".", ",")


def _un(m: dict) -> dict | None:
    q = (m.get("p") or {}).get("1n2")
    return q if isinstance(q, dict) and all(isinstance(q.get(k), (int, float)) for k in "1N2") else None


def _tri(q: dict) -> tuple[int, int, int]:
    a, b = _haut(q["1"]), _haut(q["2"])
    return a, max(0, 100 - a - b), b


def _autre(m: dict) -> str | None:
    p = m.get("p") or {}
    k = next((x for x in p if x in LIB and isinstance(p[x], (int, float))), None)
    return f"{LIB[k]} : {_haut(p[k])} %" if k else None


def _hj(m: dict) -> str:
    return _debut(m).astimezone(PARIS).strftime("%Hh%M")


def _nom_comp(m: dict) -> str:
    return COUPES.get(m.get("div")) or m.get("comp") or m.get("div")


def _rang(m: dict) -> int:
    return ORDRE_J.index(m["div"]) if m.get("div") in ORDRE_J else len(ORDRE_J)


def _vu(m: dict) -> bool | None:
    """Le pronostic principal d'un match fini, jugé comme sur sa carte (algo/foot.html, vuJuste) ; None : non jugé."""
    p, s = m.get("p") or {}, m.get("s90") if m.get("prol") else m.get("score")
    k = "1n2" if p.get("1n2") else next(iter(p), None)
    if not k or not isinstance(s, (list, tuple)) or len(s) != 2:
        return None
    x, y = s
    if k == "1n2":
        return max("1N2", key=lambda r: p[k][r]) == ("1" if x > y else "N" if x == y else "2")
    if k == "btts" or k.startswith("plus"):
        return (p[k] >= 0.5) == ((x > 0 and y > 0) if k == "btts" else x + y > float(k[4:]))
    return None


def matchs_a_poster(doc: dict, jour: str, maintenant: dt.datetime) -> list[dict]:
    out = []
    for m in doc.get("matchs", []):
        d = _debut(m) if isinstance(m, dict) else None
        if (d is not None and not m.get("fini") and not m.get("attente") and m.get("dom") and m.get("ext") and d > maintenant
                and d.astimezone(PARIS).date().isoformat() == jour and (_un(m) or _autre(m))):
            out.append(m)
    return sorted(out, key=_debut)


def hier_x(doc: dict, hier: str) -> str | None:
    n = ok = 0
    for m in doc.get("matchs", []):
        d = _debut(m) if isinstance(m, dict) and m.get("fini") and m.get("score") else None
        v = _vu(m) if d is not None and d.astimezone(PARIS).date().isoformat() == hier else None
        n += v is not None
        ok += v is True
    s = "s" if ok > 1 else ""
    return f"📋 Hier : {ok} pronostic{s} juste{s} sur {n}" if n else None


def post_jour(doc: dict, jour: str, hier: str, maintenant: dt.datetime | None = None, limite: int = LONG_TG) -> str | None:
    """1123 : le post des matchs du jour, prêt à copier (même texte que le bouton du site), ou None."""
    M = matchs_a_poster(doc, jour, maintenant or dt.datetime.now(dt.timezone.utc))
    if not M:
        return None
    noms = list(dict.fromkeys(_nom_comp(m) for m in sorted(M, key=_rang)))
    s, q = ("s" if len(M) > 1 else ""), ("ce soir" if all(int(_hj(m)[:2]) >= 17 for m in M) else "aujourd'hui")
    nom_c = " & ".join(noms) if len(noms) <= 2 else "Foot"
    T, B = [m for m in M if _un(m)], [m for m in M if isinstance(m.get("buts"), (list, tuple)) and len(m["buts"]) == 2
                                      and all(isinstance(x, (int, float)) for x in m["buts"])]
    fav = lambda m: (m["dom"], _un(m)["1"], m["ext"]) if _un(m)["1"] >= _un(m)["2"] else (m["ext"], _un(m)["2"], m["dom"])
    ecart = lambda m: abs(_un(m)["1"] - _un(m)["2"])
    L = [f"⚽ {nom_c.upper()} {q.upper()} : {len(M)} MATCH{s.upper()} PASSÉ{s.upper()} À L'ALGO", ""]
    net, serre = max(T, key=lambda m: fav(m)[1], default=None), min(T, key=ecart, default=None)
    if net:
        a, p, b = fav(net)
        L.append(f"💪 Le plus net : {a} à {_haut(p)} % contre {b}")
    if serre and serre is not net:
        x = _tri(_un(serre))
        L.append(f"⚖️ Le plus serré : {serre['dom']} {x[0]} % – {x[2]} % {serre['ext']}")
    if B:
        g = max(B, key=lambda m: sum(m["buts"]))
        L.append(f"🔥 Le plus de buts : {g['dom']} – {g['ext']}, {_fr1(sum(g['buts']))} attendus")
    G: dict = {}
    for m in M:
        G.setdefault(m["div"], []).append(m)
    blocs = []
    for g in sorted(G.values(), key=lambda g: _rang(g[0])):
        l = ["", f"🏟️ {_nom_comp(g[0])}{' (en rodage)' if g[0]['div'] in COUPES else ''} (heure de Paris)"]
        for m in g:
            l.append(f"🕗 {_hj(m)} · {m['dom']} 🆚 {m['ext']}")
            x, bx = _un(m), f" · {_fr1(sum(m['buts']))} buts attendus" if m in B else ""
            if x:
                a, n, b = _tri(x)
                l.append(f"   {'⚖️' if ecart(m) < 0.1 else '🎯'} {a} % – nul {n} % – {b} %{bx}")
            else:
                t = _autre(m)
                l.append(f"   🎯 {t[0].upper()}{t[1:]}{bx}")
        blocs.append((g, l))
    fin = []
    h = hier_x(doc, hier)
    if h:
        fin += ["", h + ", sur les % publiés avant chaque match."]
    tag = lambda c: "#" + "".join(w[:1].upper() + w[1:] for w in re.split(r"[^0-9A-Za-zÀ-ÿ]+", c))
    fin += ["", "✅ Chaque % est publié avant le match, figé, puis comparé au résultat : erreurs comprises.", "",
            f"👉 Tous les matchs : gamesetalgo.com/foot?source=x&p=foot-{jour[5:7]}{jour[8:10]}", "",
            " ".join(["#GameSetAlgo", *map(tag, noms[:3]), "#Foot"])]
    for garde in range(len(blocs), 0, -1):
        reste = blocs[garde:]
        k = sum(len(g) for g, _ in reste)
        r = ["", f"➕ {' et '.join(_nom_comp(g[0]) for g, _ in reste)} : {k} autre{'s' if k > 1 else ''} match{'s' if k > 1 else ''} sur le site"] if reste else []
        t = "\n".join(L + [x for _, l in blocs[:garde] for x in l] + r + fin)
        if len(t) + sum(1 for c in t if ord(c) > 0xFFFF) <= limite:
            return t
    return "\n".join(L + fin)


def brouillons_du_matin(doc: dict, jour: str, hier: str, maintenant: dt.datetime | None = None) -> list[tuple[str, str]]:
    """1123 : [(titre, texte)] à envoyer ce matin : le post des matchs du jour, puis le radar s'il a des cartes."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    t = post_jour(doc, jour, hier, maintenant)
    if not t:                                             # pas de match à poster : le brouillon d'avant, s'il a quelque chose
        x = brouillon_matin(doc, jour, hier, maintenant)
        return [x] if x else []
    out = [("🐦 Post X du matin — les matchs de foot du jour (à copier tel quel)", t)]
    r = bloc_radar(doc, jour, maintenant)
    if r:
        out.append(("🐦 Second post, à publier plus tard — le radar de l'algo",
                    PO.brouillon_x(r + f"\n\n🎯 Le radar de l'algo, carte par carte : {LIEN_RADAR}")))
    return out


def _pc(x) -> str:
    return f"{round(float(x))} %"


def phrase_decalage(e: dict) -> str | None:
    """« Lens, favori à domicile, gagne 71 % de ses matchs » — la situation et ce que fait vraiment l'équipe."""
    eq, q, r, t = e.get("equipe"), str(e.get("q") or ""), _pc(e["reel"]), e.get("type")
    if not eq:
        return None
    if t == "tr":
        a, _, b = q.partition("–")
        tr = f"donnée entre {a} et {b} % de chances de gagner" if b else f"donnée à {q.rstrip('+')} % de chances de gagner ou plus"
        return f"{eq}, {tr}, gagne {r} de ses matchs"
    if t == "lieu":
        role, _, lieu = q.partition("|")
        return f"{eq}, {'favori' if role == 'favori' else 'outsider'} {'à domicile' if lieu == 'dom' else 'à l’extérieur'}, gagne {r} de ses matchs"
    if t == "nul":
        return f"{eq} fait match nul dans {r} de ses matchs {'à domicile' if q == 'dom' else 'à l’extérieur'}"
    if t == "plus25":
        return f"Plus de 2,5 buts dans {r} des matchs de {eq}"
    return None


def post_decalage(libre: dict, maintenant: dt.datetime) -> str | None:
    e = (libre or {}).get("offert")
    if not isinstance(e, dict):
        return None
    try:
        debut = dt.datetime.fromisoformat(str(e["debut"]).replace("Z", "+00:00"))
        n, ann = int(e["n"]), float(e["ann"])
        float(e["reel"])
    except (KeyError, ValueError, TypeError):
        return None
    if not (maintenant < debut <= maintenant + dt.timedelta(hours=24)):
        return None
    ph = phrase_decalage(e)
    if not ph:
        return None
    co = "co" + "te"
    annonce = f"La {co} n'en annonce que {_pc(ann)}." if e.get("sens") == "+" else f"La {co} en annonce {_pc(ann)}."
    h = debut.astimezone(PARIS)
    joue = "Aujourd'hui" if h.date() == maintenant.astimezone(PARIS).date() else "Demain"
    return (f"📊 Décalage foot du jour : {ph}. {annonce} {n} matchs.\n"
            f"{joue}, {h.hour} h {h.minute:02d} : {e.get('dom', '')} – {e.get('ext', '')} ({e.get('comp', '')}).\n\n"
            f"Tous les décalages du foot : https://gamesetalgo.com/foot?source=x#decalages")


def envoyer_decalage(r2, argv: list[str]) -> None:
    jour = dt.datetime.now(PARIS).date().isoformat()
    if json.loads(r2.get(CLE_FAIT_DC) or b"{}").get("jour") == jour and "--essai" not in argv:
        return
    try:
        t = post_decalage(json.loads(r2.get(CLE_DECALAGE) or b"{}"), dt.datetime.now(dt.timezone.utc))
    except ValueError:
        t = None
    if not t:
        print("Pas de décalage foot offert dans les 24 h.")
        return
    if PO.mots_interdits(t.replace("co" + "te", "")):
        print("::warning::décalage foot : mots interdits — rien n'est envoyé")
        return
    brouillon = "🐦 Brouillon X — décalage foot du jour\n\n" + PO.brouillon_x(t, "Ça t’étonne ?")
    if "--essai" in argv:
        print(brouillon)
        return
    if PO.envoyer_telegram(brouillon):
        r2.put(CLE_FAIT_DC, json.dumps({"jour": jour}).encode("utf-8"), content_type="application/json; charset=utf-8")
        print("✅ brouillon du décalage foot envoyé")


def main(argv: list[str]) -> int:
    auj = dt.datetime.now(PARIS).date()
    jour, hier = auj.isoformat(), (auj - dt.timedelta(days=1)).isoformat()
    import r2_io
    r2 = r2_io.client(quiet=True) if os.environ.get("R2_ACCESS_KEY_ID") else None
    if r2 is None:
        print("R2 absent : rien à lire.")
        return 0
    try:
        if DECALAGE_X:
            envoyer_decalage(r2, argv)                 # 980 ; 981 : coupé
    except Exception as e:  # noqa: BLE001
        print(f"::warning::décalage foot : {e}")
    fait = json.loads(r2.get(CLE_FAIT) or b"{}")
    if fait.get("jour") == jour and "--essai" not in argv:
        print("Déjà envoyé aujourd'hui.")
        return 0
    doc = json.loads(r2.get(CLE_DOC) or b"{}")
    B = brouillons_du_matin(doc, jour, hier)              # 1123 : les matchs du jour, puis le radar de l'algo
    if not B:
        print("Pas de match ni de carte du radar aujourd'hui : rien à envoyer.")
        return 0
    envoye = False
    for titre, corps in B:
        interdits = PO.mots_interdits(corps.replace("sans aucune cote", ""))   # l'indépendance de l'algo, seule mention permise
        if interdits:
            print(f"::warning::mots interdits : {interdits} — ce brouillon n'est pas envoyé")
        elif "--essai" in argv:
            print(titre + "\n\n" + corps + "\n")
        else:                                             # le titre à part : le post se copie d'un appui long, sans rien effacer
            envoye = bool(PO.envoyer_telegram(titre) and PO.envoyer_telegram(corps)) or envoye
    if envoye:
        r2.put(CLE_FAIT, json.dumps({"jour": jour}).encode("utf-8"), content_type="application/json; charset=utf-8")
        print("✅ brouillon envoyé")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
