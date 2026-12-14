#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/cartes_foot.py — paquet 970 : une image de partage par match de foot (comme le basket, paquet 853).

Quand un lien de page match foot est partagé (X, WhatsApp…), l'aperçu montre une carte au style du site :
  - match à venir : les deux équipes, le championnat, la date ; JAMAIS de % (« Qui va gagner ? Le % de l'algo est sur
    le site »), comme sa page ;
  - match joué des JOURS derniers jours : le score, le vainqueur (ou le nul) et, si le 1N2 était publié, le favori de
    l'algo avant le match (« vu juste » ou « surprise ») — déjà public dans le bilan.
Adresses : /partage/foot/<page>.png et /en/partage/foot/<page>.png. Une image n'est envoyée au coffre que si elle a
changé (empreintes : prive/foot/cartes.json). Sans Pillow : aucune image, les pages gardent l'image générique.
"""
from __future__ import annotations

import datetime as dt
import os
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
sys.path.insert(0, os.path.join(RACINE, "scripts"))
sys.path.insert(0, os.path.join(RACINE, "basket"))
SITE = "https://gamesetalgo.com"
GENERIQUE = SITE + "/partage.png"
JOURS = 3
CLE_ETAT = "prive/foot/cartes.json"


def disponible() -> bool:
    try:
        import images_partage as IP
        return IP.disponible()
    except ImportError:
        return False


def bas_resultat(m: dict, L: str) -> str:
    x, y = m["score"]
    if x == y:
        txt = f"Match nul {x}-{y}" if L == "fr" else f"Draw {x}-{y}"
    else:
        g = m["dom"] if x > y else m["ext"]
        txt = f"{g} a gagné {max(x, y)}-{min(x, y)}" if L == "fr" else f"{g} won {max(x, y)}-{min(x, y)}"
    if m.get("prol") in ("ap", "tab"):                    # 988 : match de coupe allé en prolongation
        txt += (" (a.p.)" if m["prol"] == "ap" else " (t.a.b.)") if L == "fr" else (" (a.e.t.)" if m["prol"] == "ap" else " (pens)")
    q = (m.get("p") or {}).get("1n2")
    sj = m.get("s90") if m.get("prol") else m["score"]    # 988 : le 1N2 se juge sur le score à 90 minutes
    if q and isinstance(sj, (list, tuple)) and len(sj) == 2:
        fav = max("1N2", key=lambda r: q[r])
        res = "1" if sj[0] > sj[1] else ("N" if sj[0] == sj[1] else "2")
        if L == "fr":
            txt += " · l'algo avait vu juste" if fav == res else " · surprise"
        else:
            txt += " · the algorithm called it" if fav == res else " · upset"
    return txt


def specs(matchs: list[dict], chemin_match, quand, auj: dt.date, langues=("fr", "en")) -> dict:
    """{(L, chemin de la page): {chemin de l'image, dom, ext, sous, bas}}."""
    depuis = (auj - dt.timedelta(days=JOURS)).isoformat()
    out = {}
    for L in langues:
        for m in matchs:
            if m.get("attente") or (m.get("fini") and (m["date"] < depuis or "score" not in m)):
                continue
            page = chemin_match(m)
            nom = page.rsplit("/", 1)[1]
            out[(L, page)] = {
                "chemin": ("en/" if L == "en" else "") + f"partage/foot/{nom}.png", "dom": m["dom"], "ext": m["ext"],
                "sous": f"{m['comp']} · {quand(m, L)}",
                "bas": bas_resultat(m, L) if m.get("fini") else None,
                "etiquette": ("FOOT · " if L == "fr" else "FOOTBALL · ") + m["comp"].upper()}
    return out


def appliquer(pages: dict, S: dict) -> dict:
    """La page de chaque match annonce sa propre image (og:image)."""
    for (L, page), x in S.items():
        cle = ("en/" if L == "en" else "") + page[1:] + ".html"
        if cle in pages:
            pages[cle] = pages[cle].replace(GENERIQUE, f"{SITE}/{x['chemin']}")
    return pages


def dessiner(S: dict, racine: str = RACINE) -> dict:
    """{chemin: octets PNG}. Une image ratée ne bloque jamais les pages."""
    if not disponible():
        return {}
    import images_partage as IP
    out = {}
    with tempfile.TemporaryDirectory() as d:
        for (L, _), x in S.items():
            f = os.path.join(d, x["chemin"])
            try:
                IP.carte(f, racine, x["dom"], x["ext"], x["sous"], L, etiquette=x["etiquette"], texte_bas=x["bas"])
                with open(f, "rb") as h:
                    out[x["chemin"]] = h.read()
            except Exception:  # noqa: BLE001
                continue
    return out


def publier(r2, images: dict, journal=print) -> int:
    import cartes_basket as CB
    return CB.publier(r2, images, CLE_ETAT, journal=journal)
