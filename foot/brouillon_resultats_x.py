#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
foot/brouillon_resultats_x.py — paquet 1101 (20/12/2026, Lucas : « Je veux la possibilité d'avoir les posts X résultats
du foot et d'avoir le taux de réussite »). LE BROUILLON X DES RÉSULTATS DU FOOT, À LA DEMANDE, AVEC LE TAUX DE RÉUSSITE.

Même chemin que le basket (paquet 1073) : le bouton « 📝 Brouillon X des résultats foot » de la page d'administration
(workers/algo/comptes.js, pageAdmin ; administrateur seulement) appelle le worker (POST /brouillon/foot, brouillonFoot),
qui lance .github/workflows/foot_brouillon_resultats.yml avec la zone et la date. Ce script écrit le brouillon et
l'envoie sur le Telegram PRIVÉ de Lucas — rien n'est publié tout seul. Le post SANS lien (897), terminé par une
question, puis la réponse à mettre dessous, avec le lien et l'offre du compte gratuit (944).

RÈGLE (écrite le 20/12/2026, AVANT le code) :
  * LA SOURCE : prive/foot/suivi.json au coffre R2, le suivi privé écrit par foot/previsions_foot.py (suivre). Pour
    chaque match publié sur le site, il garde le DERNIER % publié AVANT le coup d'envoi : l'entrée n'est réécrite que
    tant que le coup d'envoi est dans le futur, puis seul le score s'y ajoute. Rien n'est recalculé ici, jamais. C'est
    la même source que le bilan public (/foot/bilan, bilan_direct). Un match sans victoire / nul (1N2) figé n'apparaît
    pas (il n'y a rien à juger).
  * LA DATE : le jour de Paris du coup d'envoi (pour un match déplacé relié à un résultat d'une autre date, la date où
    il a été joué). Par défaut : la veille (heure de Paris). Le bouton accepte les 20 derniers jours.
  * LA ZONE : un championnat publié (F1 Ligue 1, E0 Premier League, D1 Bundesliga, I1 Serie A, SP1 Liga, F2 Ligue 2,
    E1 Championship), une Coupe d'Europe (CL, EL, ECL), « coupes » (les trois) ou « tout ».
  * UN PRONOSTIC EST « RÉUSSI » si l'issue la plus probable annoncée par l'algo (1, N ou 2 ; à égalité, dans l'ordre
    1, N, 2 — exactement la règle de bilan_direct) est l'issue réelle au TEMPS RÉGLEMENTAIRE (en coupe : le score à
    90 minutes, foot/reglementaire_foot.py). Un match de coupe allé en prolongation sans score à 90 minutes connu est
    montré « non jugé » et reste hors du taux. Un match sans score (reporté, annulé, ou résultat pas encore arrivé)
    est EXCLU ; il est seulement compté en tête du message privé.
  * LE TAUX DU JOUR : « x/n » (n = matchs jugés de la date et de la zone). Pas de pourcentage sous 30 matchs.
  * LE CUMUL : le même jugement sur tout le suivi de la zone, depuis le lancement (le premier match jugé) et sur la
    saison en cours (elle bascule au 1er juillet, comme collecte_foot.saison_en_cours) ; une seule ligne quand les deux
    sont identiques. Un pourcentage seulement à partir de 30 matchs jugés, sinon « n < 30 » : jamais de conclusion
    sous 30. Pour une zone de plusieurs compétitions : le cumul de la zone, puis le % de chaque compétition qui a ses
    30 matchs jugés ; les autres sont nommées « n < 30 ».
  * LA RÉFÉRENCE NAÏVE (message privé seulement, jamais dans le post) : « toujours l'équipe à domicile » (issue 1),
    sur EXACTEMENT les mêmes matchs jugés (jour et cumul). Choisie parce que c'est la plus simple et la plus
    défendable : aucun paramètre, aucun apprentissage, rien qui puisse profiter du recul.
  * LE FORMAT : un fil X, 280 caractères au plus par post, comptés comme X (basket/post_offerts.longueur_x : un lien
    vaut 23, un émoji 2), numérotés « 1/n » quand il y en a plusieurs ; la question au bout du dernier post s'il reste
    la place. Au-delà de MAX_POSTS posts, seuls les matchs ratés et non jugés sont listés (« et N autres pronostics
    réussis ✅ », comme le basket), le taux restant calculé sur tous les matchs.
  * LE GARDE-FOU : les probabilités de l'algo en % sont permises (comme foot/post_foot.py et le basket) ; jamais de
    cote, de prix, de conseil ni de nom de book (MOTS_INTERDITS de basket/post_offerts.py et NOMS_BOOKS ci-dessous) :
    le brouillon n'est pas envoyé s'il en contient. Le journal (public) n'affiche que des nombres : ni texte, ni
    équipe ; le workflow lance d'ailleurs ce script sous scripts/discret.py.

Usage : python foot/brouillon_resultats_x.py --zone tout|coupes|F1|E0|D1|I1|SP1|F2|E1|CL|EL|ECL [--date AAAA-MM-JJ]
        python foot/brouillon_resultats_x.py --zone F1 --date 2026-12-19 --essai suivi.json   (affiche, n'envoie rien)
Le workflow passe la zone et la date par l'environnement (ZONE, DATE_BROUILLON), validées ici.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, "..", "basket"))
import collecte_foot as CO  # noqa: E402 — les noms des championnats, la saison
import post_foot as PF  # noqa: E402 — 958 / 995 : les noms des coupes, l'heure de Paris, la lecture du coup d'envoi
import post_offerts as PO  # noqa: E402 — 765 / 897 / 944 : longueur X, mots interdits, offre du compte gratuit, Telegram
import reglementaire_foot as RG  # noqa: E402 — 988 : le score à 90 minutes en coupe

CLE_SUIVI = "prive/foot/suivi.json"                  # le même que foot/previsions_foot.CLE_SUIVI
CHAMPIONNATS = ("F1", "E0", "D1", "I1", "SP1", "F2", "E1")
COUPES = tuple(PF.COUPES)                            # ("CL", "EL", "ECL")
ZONES = ("tout", "coupes") + CHAMPIONNATS + COUPES
NOMS = {**CO.DIVS, **PF.COUPES}
NOMS_ZONE = {"tout": "Foot", "coupes": "Coupes d'Europe"}
EMOJI = {"F1": "🇫🇷", "F2": "🇫🇷", "E0": "🏴󠁧󠁢󠁥󠁮󠁧󠁿", "E1": "🏴󠁧󠁢󠁥󠁮󠁧󠁿", "D1": "🇩🇪", "I1": "🇮🇹", "SP1": "🇪🇸",
         "CL": "⭐", "EL": "🏆", "ECL": "🏆"}
ORDRE = ("CL", "F1", "E0", "SP1", "I1", "D1", "EL", "ECL", "F2", "E1")
LIEN = PO.SITE + "/foot/bilan?source=x"
QUESTION = "Quel résultat t'a le plus surpris ?"
LIMITE = 280
MAX_POSTS = 6
SEUIL = 30
DATE = re.compile(r"^20\d\d-\d\d-\d\d$")
JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
# Jamais un nom de book dans un brouillon public (en plus des MOTS_INTERDITS du basket). Mots entiers, sans casse.
NOMS_BOOKS = ("winamax", "betclic", "unibet", "bet365", "pmu", "parionssport", "parions", "zebet", "bwin", "betsson",
              "pinnacle", "1xbet", "williamhill", "william hill", "netbet", "vbet", "olybet", "genybet", "feelingbet",
              "pokerstars", "betfair", "kalshi", "polymarket", "oddspapi", "bookmaker", "bookmakers", "book", "books")
_BOOK = re.compile(r"(?<![\wÀ-ÿ])(" + "|".join(re.escape(b) for b in NOMS_BOOKS) + r")(?![\wÀ-ÿ])", re.I)


# ------------------------------------------------------------------------------------------------- le jugement
def favori(p1n2) -> str | None:
    """L'issue la plus probable annoncée (« 1 », « N » ou « 2 » ; égalité : ordre 1, N, 2, comme bilan_direct)."""
    if not isinstance(p1n2, dict) or not all(PO.nombre(p1n2.get(r)) for r in "1N2"):
        return None
    return max("1N2", key=lambda r: p1n2[r])


def issue(s) -> str:
    return "1" if s[0] > s[1] else ("N" if s[0] == s[1] else "2")


def jour_du_match(v: dict) -> str:
    """Le jour de Paris du coup d'envoi ; un match déplacé relié à un résultat d'une autre date : la date jouée."""
    if v.get("joue_le") and v.get("joue_le") != v.get("date"):
        return str(v["joue_le"])
    d = PF._debut(v)
    return d.astimezone(PF.PARIS).date().isoformat() if d else str(v.get("date") or "")


def dans_zone(div, zone: str) -> bool:
    if zone == "tout":
        return div in CHAMPIONNATS or div in COUPES
    if zone == "coupes":
        return div in COUPES
    return div == zone


def juge(v: dict):
    """→ (verdict, favori) pour une entrée du suivi : verdict True / False (jugé), 'ecarte' (coupe, prolongation sans
    score à 90 minutes), 'attente' (pas de score : reporté, annulé ou pas encore arrivé), None (pas de 1N2 figé)."""
    f = favori((v.get("p") or {}).get("1n2"))
    if f is None:
        return None, None
    if "score" not in v:
        return "attente", f
    s = RG.score_juge(v, COUPES)
    if s is None:
        return "ecarte", f
    return f == issue(s), f


def entrees(suivi: dict, zone: str):
    """Les entrées du suivi de la zone qui portent un 1N2 figé : [(clé, entrée, verdict, favori)]."""
    out = []
    for k, v in (suivi or {}).items():
        if str(k).startswith("_") or not isinstance(v, dict) or not dans_zone(v.get("div"), zone):
            continue
        verdict, f = juge(v)
        if verdict is None:
            continue
        out.append((k, v, verdict, f))
    return out


def compte(L) -> dict:
    """{'n', 'ok', 'dom'} sur les matchs jugés de la liste : réussis, et réussis par la référence « toujours le domicile »."""
    jug = [(v, verdict) for _, v, verdict, _ in L if verdict is True or verdict is False]
    return {"n": len(jug), "ok": sum(1 for _, x in jug if x is True),
            "dom": sum(1 for v, _ in jug if issue(RG.score_juge(v, COUPES)) == "1")}


def saison_de(jour: str) -> str:
    return CO.saison_en_cours(dt.date.fromisoformat(jour))


def cumuls(suivi: dict, zone: str, jour: str) -> dict:
    """Le cumul jusqu'à la date comprise : {'lancement': (premier jour jugé, compte), 'saison': (saison, compte),
    'par_comp': {div: compte}} (depuis le lancement)."""
    L = [x for x in entrees(suivi, zone) if x[2] in (True, False) and jour_du_match(x[1]) <= jour]
    s = saison_de(jour)
    premier = min((jour_du_match(v) for _, v, _, _ in L), default=None)
    par = {}
    for x in L:
        par.setdefault(x[1].get("div"), []).append(x)
    return {"lancement": (premier, compte(L)),
            "saison": (s, compte([x for x in L if saison_de(jour_du_match(x[1])) == s])),
            "par_comp": {d: compte(v) for d, v in par.items()}}


# ------------------------------------------------------------------------------------------------- le texte
def pc(ok: int, n: int) -> str:
    return f"{round(100 * ok / n)} %"


def taux(c: dict) -> str:
    """« 40/75 (53 %) », ou « 12/25 (n < 30) » : jamais de conclusion sous 30 matchs jugés."""
    if not c["n"]:
        return "aucun match jugé"
    return f"{c['ok']}/{c['n']} ({pc(c['ok'], c['n']) if c['n'] >= SEUIL else 'n < 30'})"


def jj_mm(jour: str) -> str:
    d = dt.date.fromisoformat(jour)
    return f"{d.day:02d}/{d.month:02d}"


def nom_saison(s: str) -> str:
    return f"20{s[:2]}-{s[2:]}"


def qui(v: dict, f: str) -> str:
    return {"1": v.get("dom"), "N": "nul", "2": v.get("ext")}[f]


def ligne_match(v: dict, verdict, f: str) -> str:
    x, y = v["score"][0], v["score"][1]
    d = v.get("details") if isinstance(v.get("details"), dict) else {}
    fin = d.get("fin") if v.get("div") in COUPES and d.get("fin") in RG.PROLONGATION else None
    s = f"{v.get('dom')} {x}-{y} {v.get('ext')}"
    if fin:
        s += " a.p." if fin == "ap" else " t.a.b."
        s90 = RG.score_juge(v, COUPES)
        if s90 is not None and list(s90) != [x, y]:
            s += f" ({s90[0]}-{s90[1]} à 90 min)"
    p = v["p"]["1n2"][f]
    annonce = f"{qui(v, f)} {round(100 * p)} %"
    se = (v.get("p") or {}).get("score_exact")              # 987 : le score exact, seulement s'il a été publié et figé
    if isinstance(se, dict) and se:
        k = max(se, key=lambda r: se[r])
        if k != "autre":
            annonce += f", score {k}"
    if verdict == "ecarte":
        return f"• {s} · non jugé (score à 90 min inconnu)"
    return f"{'✅' if verdict else '❌'} {s} · {annonce}"


def entete_post(zone: str, jour: str) -> str:
    d = dt.date.fromisoformat(jour)
    tete = (f"{EMOJI[zone]} {NOMS[zone]}" if zone in EMOJI else f"⚽ {NOMS_ZONE[zone]}")
    return f"{tete}, {JOURS[d.weekday()]} {jj_mm(jour)} · l'algo face aux résultats"


def blocs_matchs(du_jour, zone: str, seulement_rates: bool = False) -> list[list[str]]:
    """Un bloc de lignes par compétition (un seul bloc, sans titre, pour une zone d'une seule compétition)."""
    par = {}
    for x in du_jour:
        par.setdefault(x[1].get("div"), []).append(x)
    blocs = []
    for div in sorted(par, key=lambda c: ORDRE.index(c) if c in ORDRE else len(ORDRE)):
        L = sorted(par[div], key=lambda x: (str(x[1].get("debut")), str(x[0])))
        lignes = [ligne_match(v, verdict, f) for _, v, verdict, f in L if not (seulement_rates and verdict is True)]
        reussis = sum(1 for x in L if x[2] is True)
        if seulement_rates and reussis:
            lignes.append(f"… et {reussis} autre{'s' if reussis > 1 else ''} pronostic{'s' if reussis > 1 else ''} "
                          f"réussi{'s' if reussis > 1 else ''} ✅")
        if zone in ("tout", "coupes"):
            lignes.insert(0, f"{EMOJI.get(div, '⚽')} {NOMS.get(div, div)}")
        blocs.append(lignes)
    return blocs


def lignes_taux(jour_c: dict, cum: dict, zone: str) -> list[str]:
    out = [f"🎯 Taux de réussite du jour : {jour_c['ok']}/{jour_c['n']}"
           + (f" ({pc(jour_c['ok'], jour_c['n'])})" if jour_c["n"] >= SEUIL else "")]      # un % seulement dès 30 matchs
    premier, cl = cum["lancement"]
    s, cs = cum["saison"]
    if premier and cs["n"] == cl["n"]:
        out.append(f"📊 Depuis le lancement ({jj_mm(premier)}, saison {nom_saison(s)}) : {taux(cl)}")
    else:
        if cs["n"]:
            out.append(f"📊 Saison {nom_saison(s)} : {taux(cs)}")
        if premier:
            out.append(f"📊 Depuis le lancement ({jj_mm(premier)}/{premier[:4]}) : {taux(cl)}")
    if zone in ("tout", "coupes") and len(cum["par_comp"]) > 1:
        ordre = sorted(cum["par_comp"], key=lambda c: ORDRE.index(c) if c in ORDRE else len(ORDRE))
        assez = [d for d in ordre if cum["par_comp"][d]["n"] >= SEUIL]
        peu = [d for d in ordre if cum["par_comp"][d]["n"] < SEUIL]
        if assez:
            out.append("Par compétition : " + " · ".join(f"{NOMS.get(d, d)} {pc(cum['par_comp'][d]['ok'], cum['par_comp'][d]['n'])} "
                                                         f"({cum['par_comp'][d]['ok']}/{cum['par_comp'][d]['n']})" for d in assez))
        if peu:
            out.append("Encore n < 30 : " + ", ".join(NOMS.get(d, d) for d in peu))
    return out


LEGENDE = "✅/❌ : l'issue la plus probable pour l'algo (1/N/2, 90 min), figée avant le match."


def fil(blocs: list[list[str]], question: str | None = QUESTION, limite: int = LIMITE) -> list[str]:
    """Les posts du fil : chaque post ≤ limite (longueur X), numéroté « i/n » quand il y en a plusieurs. Un bloc reste
    entier s'il tient dans un post ; sinon il est coupé entre deux lignes (une ligne trop longue : entre deux mots)."""
    tout = "\n\n".join("\n".join(b) for b in blocs if b)
    if PO.longueur_x(tout) <= limite:
        if question and PO.longueur_x(tout + "\n\n" + question) <= limite:
            tout += "\n\n" + question
        return [tout]
    reserve = len("\n\n99/99")
    lim = limite - reserve

    def morceaux_ligne(l):
        if PO.longueur_x(l) <= lim:
            return [l]
        out, cur = [], ""
        for mot in l.split(" "):
            essai = (cur + " " + mot) if cur else mot
            if PO.longueur_x(essai) <= lim:
                cur = essai
            else:
                if cur:
                    out.append(cur)
                cur = mot[:lim]
        return out + ([cur] if cur else [])
    posts, cur = [], ""
    for b in blocs:
        if not b:
            continue
        texte_b = "\n".join(b)
        essai = (cur + "\n\n" + texte_b) if cur else texte_b
        if PO.longueur_x(essai) <= lim:
            cur = essai
            continue
        if cur:
            posts.append(cur)
            cur = ""
        for l in b:
            for m in morceaux_ligne(l):
                essai = (cur + "\n" + m) if cur else m
                if PO.longueur_x(essai) <= lim:
                    cur = essai
                else:
                    posts.append(cur)
                    cur = m
    if cur:
        posts.append(cur)
    if question and PO.longueur_x(posts[-1] + "\n\n" + question) <= lim:
        posts[-1] += "\n\n" + question
    n = len(posts)
    return [f"{p}\n\n{i}/{n}" for i, p in enumerate(posts, 1)] if n > 1 else posts


def construire(suivi: dict, zone: str, jour: str) -> dict:
    """→ {'posts', 'reponse', 'jour', 'cumul', 'attente', 'ecartes', 'abrege'} ou {'posts': [], …} sans match jugé."""
    L = [x for x in entrees(suivi, zone) if jour_du_match(x[1]) == jour]
    du_jour = [x for x in L if x[2] in (True, False, "ecarte")]
    attente = sum(1 for x in L if x[2] == "attente")
    cj = compte(L)
    cum = cumuls(suivi, zone, jour)
    base = {"jour": cj, "cumul": cum, "attente": attente, "ecartes": sum(1 for x in L if x[2] == "ecarte"),
            "reponse": f"Le bilan public de l'algo, compétition par compétition : {LIEN}\n{PO.ESSAI_X}\n{PO.VESTIAIRE_X}", "abrege": False}
    if not du_jour:
        return {**base, "posts": []}
    for rates in (False, True):
        blocs = [[entete_post(zone, jour)]] + blocs_matchs(du_jour, zone, rates) + [lignes_taux(cj, cum, zone) + [LEGENDE]]
        posts = fil(blocs)
        if len(posts) <= MAX_POSTS or rates:
            return {**base, "posts": posts, "abrege": rates}
    return {**base, "posts": []}


def interdits(texte: str) -> list[str]:
    """Mots interdits (pas de prix, de conseil, de book) : liste vide → le texte peut partir."""
    return sorted(set(PO.mots_interdits(texte)) | {m.group(1).lower() for m in _BOOK.finditer(texte or "")})


def message(suivi: dict, zone: str, jour: str):
    """→ (message complet pour le Telegram privé ou None, statut, résumé chiffré) ; statut : 'ok', 'rien', 'interdit'."""
    r = construire(suivi, zone, jour)
    nom = NOMS.get(zone) or NOMS_ZONE[zone]
    att = r["attente"]
    avert = (f"⏳ {att} match{'s' if att > 1 else ''} de cette date sans score dans le suivi (reporté, annulé ou résultat "
             f"pas encore arrivé) : exclu{'s' if att > 1 else ''} ; relance le bouton plus tard si le résultat manque.") if att else ""
    if not r["posts"]:
        return ((f"📝 Brouillon X foot ({nom}) : aucun match jugé pour le {jj_mm(jour)} dans le suivi (pronostic victoire / "
                 f"nul figé avant le coup d'envoi + score).") + ("\n" + avert if avert else "")), "rien", r
    public = "\n".join(r["posts"]) + "\n" + r["reponse"]
    if interdits(public):
        return None, "interdit", r
    cj, (premier, cl) = r["jour"], r["cumul"]["lancement"]
    prive = ("🔒 Pour toi seulement (pas dans le post) — référence naïve « toujours l'équipe à domicile », sur les mêmes "
             f"matchs jugés : jour {cj['dom']}/{cj['n']} (algo {cj['ok']}/{cj['n']}) ; depuis le lancement "
             f"{cl['dom']}/{cl['n']} (algo {cl['ok']}/{cl['n']})"
             + (f", soit {pc(cl['dom'], cl['n'])} contre {pc(cl['ok'], cl['n'])}." if cl["n"] >= SEUIL else " — n < 30 : rien n'est conclu."))
    n = len(r["posts"])
    tete = (f"📝 Brouillon X foot ({nom}, résultats du {jj_mm(jour)}) — "
            + (f"fil de {n} posts, à copier-coller dans l'ordre" if n > 1 else "à copier-coller")
            + (" (version courte : seulement les matchs ratés)" if r["abrege"] else ""))
    corps = "\n\n".join((f"— Post {i}/{n} —\n" if n > 1 else "") + p for i, p in enumerate(r["posts"], 1))
    return (tete + ("\n" + avert if avert else "") + "\n" + prive + "\n\n" + corps
            + f"\n\n↪️ En réponse sous ton {'fil' if n > 1 else 'post'} (le lien) :\n{r['reponse']}"), "ok", r


# ------------------------------------------------------------------------------------------------- l'envoi
def valider(zone, jour, maintenant, borne=True):
    """→ (zone, jour) valides, ou (None, None). `borne` : la date doit être dans les 20 derniers jours (bouton)."""
    zone = str(zone or "").strip()
    zone = zone.lower() if zone.lower() in ("tout", "coupes") else zone.upper()
    if zone not in ZONES:
        return None, None
    jour = str(jour or "").strip()
    if not jour:
        return zone, (maintenant.astimezone(PF.PARIS).date() - dt.timedelta(days=1)).isoformat()
    if not DATE.match(jour):
        return None, None
    try:
        d = dt.date.fromisoformat(jour)
    except ValueError:
        return None, None
    auj = maintenant.astimezone(PF.PARIS).date()
    if borne and not auj - dt.timedelta(days=20) <= d <= auj:
        return None, None
    return zone, jour


def passage(cf, zone, jour, maintenant=None, envoyer=PO.envoyer_telegram, journal=print):
    """'invalide', 'sans_suivi', 'rien', 'interdit', 'echec' ou 'envoye'. Le journal (public) : des nombres seulement."""
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    zone, jour = valider(zone, jour, maintenant)
    if not zone:
        journal("::warning::brouillon résultats foot : zone ou date refusée")
        return "invalide"
    try:
        suivi = json.loads(cf.get(CLE_SUIVI) or b"{}")
    except (ValueError, TypeError):
        suivi = {}
    if not isinstance(suivi, dict) or not any(not str(k).startswith("_") for k in suivi):
        journal("::warning::brouillon résultats foot : suivi absent ou vide")
        return "sans_suivi"
    msg, statut, r = message(suivi, zone, jour)
    if statut == "interdit":
        journal("::warning::brouillon résultats foot : brouillon retenu (mot interdit)")
        return statut
    if not envoyer(msg):
        journal("::warning::brouillon résultats foot : envoi Telegram impossible")
        return "echec"
    journal(f"brouillon résultats foot : envoyé au Telegram privé · {r['jour']['n']} matchs jugés · {len(r['posts'])} posts"
            + (f" · {r['attente']} sans score" if r["attente"] else ""))
    return "envoye" if statut == "ok" else "rien"


def _arg(args, nom):
    if nom in args:
        i = args.index(nom)
        return args[i + 1] if i + 1 < len(args) else ""
    return None


def main(argv):
    args = argv[1:]
    zone = _arg(args, "--zone")
    jour = _arg(args, "--date")
    zone = zone if zone is not None else os.environ.get("ZONE", "")
    jour = jour if jour is not None else os.environ.get("DATE_BROUILLON", "")
    essai = _arg(args, "--essai")
    maintenant = dt.datetime.now(dt.timezone.utc)
    if essai is not None:
        z, j = valider(zone, jour, maintenant, borne=False)
        if not z or not essai:
            print("brouillon résultats foot (essai) : --zone (tout, coupes, F1…), --date AAAA-MM-JJ et un suivi local")
            return 0
        with open(essai, encoding="utf-8") as h:
            suivi = json.load(h)
        msg, statut, _ = message(suivi, z, j)
        print(msg if msg else f"brouillon résultats foot (essai) : {statut}")
        return 1 if statut == "interdit" else 0
    cf = PO._coffre()
    if cf is None:
        print("::warning::brouillon résultats foot : coffre R2 indisponible, rien envoyé")
        return 0
    passage(cf, zone, jour, maintenant)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
