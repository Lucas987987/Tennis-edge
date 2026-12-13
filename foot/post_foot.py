#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/post_foot.py — paquet 958 : le brouillon X du foot, chaque matin, sur le Telegram privé (rien n'est publié seul).

    python foot/post_foot.py            # lit site/algo/foot.json au coffre, envoie le brouillon une fois par jour
    python foot/post_foot.py --essai    # affiche le brouillon sans rien envoyer

Le post : les deux matchs offerts du jour avec le % de l'algo (le favori, ou le pronostic principal du championnat),
puis la ligne du bilan d'hier (matchs jugés, vu juste). Le lien et l'offre du compte gratuit vont dans la réponse sous
le post (comme le basket, paquets 897 et 944). Même garde-fou que le basket : aucun mot de pari ni de prix.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
import zoneinfo

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "..", "basket"))
sys.path.insert(0, os.path.join(ICI, "..", "scripts"))
sys.path.insert(0, os.path.join(ICI, "..", "simulateur"))
import post_offerts as PO  # noqa: E402

PARIS = zoneinfo.ZoneInfo("Europe/Paris")
CLE_DOC, CLE_FAIT = "site/algo/foot.json", "prive/foot/post_fait.json"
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
    off = [m for m in doc.get("matchs", []) if m.get("id") in set(doc.get("offerts", []))]
    lignes = [l for l in (ligne_match(m) for m in off) if l]
    if not lignes:
        return None
    b = bilan_hier(doc, hier)
    texte = ("⚽ L'algo foot du jour, calculé sans aucune cote, seulement là où il a fait ses preuves :\n\n"
             + "\n".join(lignes) + ("\n\n" + b if b else "")
             + "\n\nTout le détail (buts attendus, scores probables) : https://gamesetalgo.com/foot")
    return texte


def main(argv: list[str]) -> int:
    auj = dt.datetime.now(PARIS).date()
    jour, hier = auj.isoformat(), (auj - dt.timedelta(days=1)).isoformat()
    import r2_io
    r2 = r2_io.client(quiet=True) if os.environ.get("R2_ACCESS_KEY_ID") else None
    if r2 is None:
        print("R2 absent : rien à lire.")
        return 0
    fait = json.loads(r2.get(CLE_FAIT) or b"{}")
    if fait.get("jour") == jour and "--essai" not in argv:
        print("Déjà envoyé aujourd'hui.")
        return 0
    doc = json.loads(r2.get(CLE_DOC) or b"{}")
    t = post(doc, jour, hier)
    if not t:
        print("Pas de match offert aujourd'hui : rien à envoyer.")
        return 0
    interdits = PO.mots_interdits(t.replace("sans aucune cote", ""))   # l'indépendance de l'algo, seule mention permise
    if interdits:
        print(f"::warning::mots interdits : {interdits} — rien n'est envoyé")
        return 0
    brouillon = "🐦 Brouillon X — foot du jour\n\n" + PO.brouillon_x(t, "Et vous, vous voyez quoi ce soir ?")
    if "--essai" in argv:
        print(brouillon)
        return 0
    if PO.envoyer_telegram(brouillon):
        r2.put(CLE_FAIT, json.dumps({"jour": jour}).encode("utf-8"), content_type="application/json; charset=utf-8")
        print("✅ brouillon envoyé")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
