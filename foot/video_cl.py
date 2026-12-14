#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/video_cl.py — paquet 995 : LA VIDÉO « L'AFFICHE DE LIGUE DES CHAMPIONS DU SOIR ».

    python foot/video_cl.py [racine]            # les jours de match de Ligue des champions : rend et publie, une fois
    python foot/video_cl.py [racine] --essai    # rend la vidéo (videos/foot_cl.mp4), n'envoie rien, ne note rien

Pas un nouveau système : la vidéo « question / réponse » du jour (scripts/video_question.py, paquet 909) — même page,
même rendu (navigateur + ffmpeg, 1080×1920, 30 i/s, ~15 s, sans son), mêmes envois (Telegram privé avec le brouillon
X, Short YouTube, Reel Instagram, mêmes secrets), lancée par le même workflow (video_question.yml, sujet « cl »).

RÈGLE (écrite avant le code)
  - le match : l'AFFICHE de Ligue des champions du jour de Paris, choisie par la règle fixe de foot/post_foot.py
    (clubs des cinq grands championnats, puis vécu européen, puis match le plus serré…) — la même que le brouillon X ;
  - seulement un match PAS ENCORE COMMENCÉ, et seulement les pronostics PUBLIÉS pour la coupe (clé « p » de
    site/algo/foot.json) : la question « Qui gagne A – B ? » et le favori avec son % si le 1N2 est publié ; sinon le
    pronostic principal publié (« Plus de 2,5 buts dans A – B ? ») ; le score le plus probable s'il est au document ;
  - pas de match de Ligue des champions publié aujourd'hui : pas de vidéo (rien n'est noté) ;
  - aucun logo ni marque dessinée : du texte et une étoile ; aucun mot de pari ni de prix (garde-fou : rien ne part) ;
  - les coupes sont « en rodage » : c'est écrit dans la vidéo ;
  - une seule fois par jour (état au coffre : prive/video/foot_cl.json). Sans coffre : rien.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
for _d in (ICI, os.path.join(RACINE, "scripts"), os.path.join(RACINE, "basket")):
    if _d not in sys.path:
        sys.path.insert(0, _d)
import post_foot as PF  # noqa: E402

SITE = "https://gamesetalgo.com"
CLE_DOC, CLE_ETAT = "site/algo/foot.json", "prive/video/foot_cl.json"
LIEN = f"{SITE}/foot/{PF.PAGES_COUPES['CL']}"
ETIQUETTE = "★ Ligue des champions"
FIN = ("L’AFFICHE", "DU SOIR", "Le % de l’algo, chaque soir de Ligue des champions.")
QUESTIONS = {"btts": "Les deux équipes marquent dans {a} ?", "plus1.5": "Plus de 1,5 but dans {a} ?",
             "plus2.5": "Plus de 2,5 buts dans {a} ?", "plus3.5": "Plus de 3,5 buts dans {a} ?"}


def question(doc: dict, maintenant: dt.datetime) -> dict | None:
    """La question de la vidéo (même forme que scripts/video_question.py), ou None : pas de vidéo aujourd'hui."""
    jour = maintenant.astimezone(PF.PARIS).date().isoformat()
    doc = {**doc, "matchs": [m for m in doc.get("matchs", []) if isinstance(m, dict) and (PF._debut(m) or maintenant) > maintenant]}
    m = PF.affiche(doc, jour, "CL")
    if not m:
        return None
    p, a = m.get("p") or {}, f"{m['dom']} – {m['ext']}"
    lignes = []
    if isinstance(p.get("1n2"), dict):
        q = p["1n2"]
        k = max("1N2", key=lambda r: q[r])
        qu = f"Qui gagne {a} ?"
        rep = {"1": m["dom"], "N": "Match nul", "2": m["ext"]}[k] + f" {round(100 * q[k])} %"
        autres = [f"{n} {round(100 * q[r])} %" for r, n in (("1", m["dom"]), ("N", "nul"), ("2", m["ext"])) if r != k]
        lignes.append("Puis " + ", ".join(autres) + ".")
        sc = PF.score_probable(m)
        if sc:
            lignes.insert(0, f"Score le plus probable : {sc}.")
    else:
        k = next((x for x in ("btts", "plus2.5", "plus1.5", "plus3.5") if isinstance(p.get(x), (int, float))), None)
        if not k:
            return None
        v = float(p[k])
        qu, rep = QUESTIONS[k].format(a=a), f"{'Oui' if v >= .5 else 'Non'} {round(100 * max(v, 1 - v))} %"
    lignes.append(f"Ce soir, {PF.heure(m)} · pronostic en rodage, publié avant le match.")
    return {"theme": "cl", "etiquette": ETIQUETTE, "question": qu, "reponse": rep, "lignes": lignes[:3], "fin": FIN,
            "lien": LIEN, "id": m["id"], "affiche": a}


def textes(q: dict) -> dict:
    """Les textes publics de la vidéo : titre et description YouTube, texte X (post sans lien, lien en réponse)."""
    titre = f"{q['question']} L'affiche de Ligue des champions du soir ⭐ #Shorts"
    if len(titre) > 100:
        titre = f"{q['affiche']} ⭐ Ligue des champions #Shorts"
    if len(titre) > 100:
        titre = q["affiche"][:80].rstrip() + "… #Shorts"
    desc = "\n".join([
        f"{q['affiche']} · Ligue des champions",
        "",
        "L'affiche du soir vue par l'algorithme de Game Set Algo : son %, publié avant le match, puis comparé au résultat.",
        "L'algo est calculé à partir des résultats des équipes, sans rien reprendre des pronostics des autres.",
        "Pronostic en rodage sur les Coupes d'Europe.",
        "",
        f"Tous les matchs de Ligue des champions : {LIEN}?source=youtube",
        "",
        "Des probabilités, pas des certitudes.",
        "",
        "#football #LigueDesChampions #GameSetAlgo"])
    corps = (f"⭐ Ligue des champions, l'affiche du soir : {q['affiche']}\n\n{q['question']}\n"
             f"L'algo, calculé sans aucune cote : {q['reponse']}. " + " ".join(q["lignes"])
             + f"\n\nTous les matchs de Ligue des champions : {LIEN}?source=x")
    return {"titre": titre, "description": desc, "x": corps}


def interdits(T: dict) -> list:
    """Les mots interdits des textes publics et de la vidéo (liste vide : tout peut partir)."""
    PO = PF.PO
    return sorted(set(PO.mots_interdits(T["titre"]) + PO.mots_interdits(T["description"])
                      + PO.mots_interdits(T["x"].replace("sans aucune cote", ""))))


def youtube(chemin: str, T: dict, environ=None):
    e = environ if environ is not None else os.environ
    if not all(e.get(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN")):
        return None
    import publier_youtube as PY
    meta = {"snippet": {"title": T["titre"], "description": T["description"], "categoryId": PY.SPORTS, "defaultLanguage": "fr",
                        "tags": ["football", "Ligue des champions", "Game Set Algo", "algorithme", "statistiques"]},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
    return PY.envoyer(chemin, meta, PY.jeton(e))


def passage(racine: str, cf, maintenant: dt.datetime | None = None, essai: bool = False, journal=print, rendre=None) -> str:
    maintenant = maintenant or dt.datetime.now(dt.timezone.utc)
    jour = maintenant.astimezone(PF.PARIS).date().isoformat()

    def lire(cle):
        try:
            brut = cf.get(cle) if cf is not None else None
            return json.loads(brut) if brut else {}
        except (ValueError, TypeError):
            return {}
    if lire(CLE_ETAT).get("jour") == jour and not essai:
        journal("vidéo Ligue des champions : déjà faite aujourd'hui")
        return "deja"
    q = question(lire(CLE_DOC), maintenant)
    if not q:
        journal("vidéo Ligue des champions : pas d'affiche publiée à venir aujourd'hui, pas de vidéo")
        return "rien"
    T = textes(q)
    mots = interdits(T) + PF.PO.mots_interdits(" ".join([q["question"], q["reponse"], *q["lignes"]]))
    if mots:
        journal(f"::warning::vidéo Ligue des champions : mots interdits {sorted(set(mots))} — rien n'est fait")
        return "interdit"
    import video_question as VQ
    sortie = os.path.join(racine, "videos", "foot_cl.mp4")
    os.makedirs(os.path.dirname(sortie), exist_ok=True)
    (rendre or VQ.rendre)(q, racine, sortie)
    if essai:
        journal(f"vidéo Ligue des champions (essai) : {sortie} — {q['question']} → {q['reponse']}")
        return "essai"
    if cf is not None:                                  # l'état d'abord : jamais deux publications le même jour
        cf.put(CLE_ETAT, json.dumps({"jour": jour, "id": q["id"]}).encode())
    ok_t = VQ.telegram_video(sortie, f"⭐ Vidéo — l'affiche de Ligue des champions du soir : {q['affiche']}")
    PF.PO.envoyer_telegram("📝 Brouillon pour X (vidéo Ligue des champions) — à poster avec la vidéo\n\n"
                           + PF.PO.brouillon_x(T["x"], "Et vous, vous voyez quoi ce soir ?"))
    yid = None
    try:
        yid = youtube(sortie, T)
    except Exception as x:  # noqa: BLE001 — jamais bloquant
        journal(f"::warning::vidéo Ligue des champions : YouTube impossible ({type(x).__name__})")
    try:
        import publier_instagram as PI
        PI.main(["", sortie, "foot", f"cl-{jour}", q["affiche"], LIEN.replace("https://", "")], cf=cf, maintenant=maintenant)
    except Exception as x:  # noqa: BLE001
        journal(f"::warning::vidéo Ligue des champions : Instagram impossible ({type(x).__name__})")
    if cf is not None:
        cf.put(CLE_ETAT, json.dumps({"jour": jour, "id": q["id"], "youtube": yid, "telegram": ok_t}).encode())
    journal(f"vidéo Ligue des champions : Telegram {'oui' if ok_t else 'non'}, YouTube {'oui' if yid else 'non'}")
    return "envoye"


def main(argv: list[str]) -> int:
    essai = "--essai" in argv
    args = [a for a in argv[1:] if a != "--essai"]
    racine = args[0] if args else RACINE
    try:
        import r2_io
        cf = r2_io.client(quiet=True) if os.environ.get("R2_ACCESS_KEY_ID") else None
    except Exception:  # noqa: BLE001
        cf = None
    if cf is None:
        print("::warning::vidéo Ligue des champions : coffre R2 indisponible, rien fait")
        return 0
    passage(racine, cf, essai=essai)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
