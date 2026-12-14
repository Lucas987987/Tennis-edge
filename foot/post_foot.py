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
