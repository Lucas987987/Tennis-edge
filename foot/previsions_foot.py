#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/previsions_foot.py — paquet 947 : les % de l'algo foot pour les matchs à venir (coffre R2 privé).

    python foot/previsions_foot.py              # réajuste chaque championnat sur tous les résultats connus, prédit
    python foot/previsions_foot.py --local x.json

L'algo apprend à chaque passage : le modèle est réajusté sur tous les résultats connus (pondérés dans le temps),
avec les réglages gelés par l'étude 945 et les recalages retenus par l'étude 946. Seuls les marchés jugés
PUBLIABLES dans chaque championnat sont écrits ; les autres n'apparaissent pas.

Indépendant des cotes : rien ici ne lit de cote.

R2 (privé tant que la page foot n'existe pas) :
    prive/foot/previsions.json   les matchs à venir
    prive/foot/suivi.json        les % figés avant chaque match puis le résultat (futur bilan et règle de retrait)
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
sys.path.insert(0, os.path.join(ICI, "..", "scripts"))
import collecte_foot as CO  # noqa: E402
import etude_recalage_foot as RC  # noqa: E402
import modele_foot as MO  # noqa: E402

CLE_PREV = "prive/foot/previsions.json"
CLE_SUIVI = "prive/foot/suivi.json"
LIB = {"1n2": "Victoire / nul", "plus1.5": "Plus de 1,5 but", "plus2.5": "Plus de 2,5 buts",
       "plus3.5": "Plus de 3,5 buts", "btts": "Les deux équipes marquent"}


def reglages() -> dict:
    with open(os.path.join(ICI, "etude_modele_foot.json"), encoding="utf-8") as f:
        e5 = json.load(f)["championnats"]
    with open(os.path.join(ICI, "etude_recalage_foot.json"), encoding="utf-8") as f:
        e6 = json.load(f)["championnats"]
    out = {}
    for div, v in e5.items():
        r = v["reglages"]
        rc = e6.get(div, {})
        out[div] = {"xi": r["xi"], "pen": r["pen"], "delta": r["delta"],
                    "w": r["w_C"] if v["modele_retenu"] == "C" else 0.0,
                    "recalage": {"alpha": rc.get("recalage", {}).get("alpha", 1.0),
                                 "binaires": rc.get("recalage", {}).get("binaires", {})},
                    "recales": set(rc.get("recalage_retenu", [])),
                    "publiables": list(rc.get("publiables", []))}
    return out


def predire_div(div: str, reg: dict, calendrier: list, aujourd_hui: dt.date) -> list[dict]:
    a_venir = [c for c in calendrier if c[0] == div and c[1] >= aujourd_hui.isoformat()]
    if not a_venir or not reg["publiables"]:
        return []
    ch = MO.Championnat(CO.charger(div))
    cur = CO.saison_en_cours(aujourd_hui)
    equipes = set(ch.equipes_saison.get(cur, set())) | {c[3] for c in a_venir} | {c[4] for c in a_venir}
    promus = ch.promus(cur, equipes)
    for e in equipes:                                   # équipe jamais vue dans ce championnat : promue
        if e not in ch.idx:
            promus.add(e)
    coupure = aujourd_hui.toordinal()
    par = MO.ajuster(ch, coupure, reg["xi"], reg["pen"], reg["delta"], reg["w"], promus,
                     a_predire=equipes & set(ch.idx))
    if par is None:
        return []
    par["delta_inconnu"] = reg["delta"]
    sortie = []
    for c in a_venir:
        _, date, heure, dom, ext = c
        lam, mu = MO.buts_attendus(par, ch, dom, ext)
        p = MO.marches(MO.grille(lam, mu, par["rho"]))
        ligne = {"p": p}
        ligne = RC.recaler(ligne, reg["recalage"], reg["recales"])
        p = ligne["p"]
        pub = {}
        for m in reg["publiables"]:
            if m == "1n2":
                pub[m] = {"1": round(p["1"], 4), "N": round(p["N"], 4), "2": round(p["2"], 4)}
            elif m == "btts":
                pub[m] = round(p["btts"], 4)
            else:
                pub[m] = round(p["plus"][float(m[4:])], 4)
        m = {"id": f"{div}:{date}:{dom}:{ext}", "div": div, "comp": CO.DIVS[div], "date": date, "heure": heure,
             "dom": dom, "ext": ext, "buts": [round(lam, 2), round(mu, 2)], "p": pub}
        if "1n2" in reg["publiables"]:
            m["scores"] = p["scores"][:3]
        sortie.append(m)
    return sortie


def suivre(suivi: dict, matchs: list[dict], aujourd_hui: dt.date) -> dict:
    """Fige le dernier % publié avant le jour du match ; ajoute le résultat quand il est connu."""
    for m in matchs:
        if m["date"] > aujourd_hui.isoformat() or m["id"] not in suivi:
            suivi[m["id"]] = {"date": m["date"], "p": m["p"], "buts": m["buts"]}
    resultats = {}
    for div in CO.DIVS:
        doc = CO.charger(div)
        for s in doc["saisons"].values():
            for r in s:
                resultats[f"{div}:{r[0]}:{r[2]}:{r[3]}"] = [r[4], r[5]]
    for k, v in suivi.items():
        if "score" not in v and k in resultats:
            v["score"] = resultats[k]
    return suivi


def main(argv: list[str]) -> int:
    auj = dt.date.today()
    regs = reglages()
    p_cal = os.path.join(CO.BRUT, "calendrier.json")
    cal = json.load(open(p_cal, encoding="utf-8"))["matchs"] if os.path.exists(p_cal) else []
    matchs = []
    for div, reg in regs.items():
        ms = predire_div(div, reg, cal, auj)
        print(f"{div} {CO.DIVS[div]} : {len(ms)} matchs · publiés : {', '.join(LIB[x] for x in reg['publiables'])}",
              flush=True)
        matchs += ms
    matchs.sort(key=lambda m: (m["date"], m["heure"], m["div"]))
    doc = {"maj": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "paquet": 947,
           "championnats": {d: {"nom": CO.DIVS[d], "publiables": r["publiables"]} for d, r in regs.items()},
           "matchs": matchs}
    data = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if "--local" in argv:
        with open(argv[argv.index("--local") + 1], "wb") as f:
            f.write(data)
        return 0
    if not os.environ.get("R2_ACCESS_KEY_ID"):
        print("R2 absent : rien d'envoyé.")
        return 0
    import r2_io
    r2 = r2_io.client(quiet=True)
    try:
        suivi = json.loads(r2.get(CLE_SUIVI) or b"{}")
    except ValueError:
        suivi = {}
    suivi = suivre(suivi, matchs, auj)
    T = "application/json; charset=utf-8"
    r2.put(CLE_PREV, data, content_type=T)
    r2.put(CLE_SUIVI, json.dumps(suivi, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), content_type=T)
    print(f"✅ {len(matchs)} matchs envoyés · suivi : {len(suivi)} matchs ({sum('score' in v for v in suivi.values())} joués)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
