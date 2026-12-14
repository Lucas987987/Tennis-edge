#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""foot/etude_coupes_v4_foot.py — paquet 993 : les Coupes d'Europe, quatrième étape (les qualifications dans la forme
de coupe, la correction du modèle des buts : un nouveau candidat pour le fantôme). À lancer À LA MAIN.

    python foot/etude_coupes_v4_foot.py                     # refuse si les données sont incomplètes
    python foot/etude_coupes_v4_foot.py --malgre-absences   # passe même si l'historique des qualifications est incomplet
    python foot/etude_coupes_v4_foot.py --ajustement-apprentissage   # coefficients ajustés sur 2011-21 seulement
    python foot/etude_coupes_v4_foot.py --nouveau-candidat  # remplace un candidat 993 déjà livré (REMET LE FANTÔME À ZÉRO)
    python foot/etude_coupes_v4_foot.py --qualifs-imposees  # 998 : les qualifications DANS le candidat, sans le critère A

RÈGLE (écrite le 14/12/2026 AVANT tout calcul de cette étude, non modifiable ensuite — demande de Lucas du
14/12/2026 : améliorer le modèle des buts en coupe et les équipes « inconnues » ; résultats du 987 connus : aucune
covariable retenue, terme du nul écarté, pente de « plus de 2,5 buts » 0,72 et de « les deux marquent » 0,48 à 0,50
sur l'apprentissage, une équipe « inconnue » dans 36 % des matchs de Ligue des champions, 60 % de Ligue Europa, 62 %
de Conference League)

0. ÉTHIQUE DE MESURE. La période 2021-22 → 2025-26 A DÉJÀ SERVI pour le 1N2, « plus de 2,5 buts », « les deux
   marquent » (études 966 et 983) et pour les nouveaux pronostics de coupe (étude 987). CETTE ÉTUDE N'EN CALCULE
   AUCUNE MESURE : ni gain, ni calibration, ni pente sur 2021-26 ; elle ne modifie pas ce qui est publié et ne rejuge
   RIEN de ce qui l'a été (covariables et terme du nul du 987 relus tels quels ; nouveaux pronostics non touchés).
   Tout se DÉCIDE sur l'apprentissage 2011-12 → 2020-21 (rejeu glissant du 983 : chaque saison de 2015-16 à 2020-21
   prédite par les seules saisons d'apprentissage qui la précèdent) et se JUGE EN DIRECT par le fantôme du 987, dont
   les règles sont inchangées (bascule et promotion jugées UNE fois sur les 150 premiers matchs suivis, plus de 2
   erreurs types ; sinon on garde).
1. PARTIE A — LES QUALIFICATIONS (définitions dans foot/coupes_v4_foot.py). Les matchs des tours préliminaires
   (ESPN, depuis 2011, score à 90 minutes) entrent dans la forme de coupe du repli du 983. Retenues AUTOMATIQUEMENT
   si, sur le rejeu glissant de l'apprentissage, la somme des trois log loss baisse d'au moins 0,001 ET de plus de 2
   erreurs types (écart match par match, mêmes matchs) ; sinon la forme reste celle du 983. Un comptage (aucun
   résultat n'est jugé) est imprimé : la part des équipes « inconnues » alignées en coupe qui ont au moins 1, 3 ou 6
   matchs connus dans la fenêtre de la forme, avant (coupes seules) et après (coupes et qualifications).
2. PARTIE B — LE MODÈLE DES BUTS. Trois corrections de « plus de 2,5 buts » et « les deux marquent » — retrecissement,
   rho_coupe, surdispersion — essayées dans cet ordre fixe sur le rejeu de l'apprentissage retenu en A, chaque saison
   étant corrigée par des paramètres appris sur les AUTRES saisons du rejeu. Référence : la grille du candidat 987
   et son recalage logistique par coupe. Une correction est retenue si la somme des deux log loss baisse d'au moins
   0,001 ET de plus de 2 erreurs types. Les pentes de calibration avant / après (brut, référence, corrigé) sont
   imprimées, sur l'apprentissage seulement, saison laissée de côté.
3. PARTIE C — LE CANDIDAT 993 = le candidat 987 (mêmes championnats, mêmes options, mêmes covariables, même recalage
   du 1N2) + ce que A et B ont retenu. AJUSTER N'EST PAS DÉCIDER (règle 1.d du 987) : ses coefficients sont ajustés
   sur toutes les saisons terminées (avec --ajustement-apprentissage : 2011-21 seulement), sans aucune mesure sur
   2021-26. Les scores sont ceux des 90 MINUTES (règle du 988 : cette étude est postérieure). Le candidat porte un
   NOUVEL IDENTIFIANT (« 993-… ») : dès que foot/previsions_foot.py le lit, LE FANTÔME REPART DE ZÉRO (règle du 987 :
   un changement de candidat remet le fantôme à zéro, le journal est gardé). Pour ne pas le remettre à zéro par
   accident, UN CANDIDAT 993 DÉJÀ LIVRÉ N'EST PAS REMPLACÉ : relancer l'étude réimprime les diagnostics et garde le
   candidat ; seul --nouveau-candidat en livre un autre. Et SI RIEN N'EST RETENU (ni les qualifications, ni aucune
   correction des buts), AUCUN CANDIDAT N'EST LIVRÉ : le candidat du 987 reste suivi, son compteur n'est pas touché.
4. Refus (rien n'est calculé) si l'étude 983 ou l'étude 987 n'a pas jugé, si l'historique des coupes n'est pas lu
   jusqu'à la fin du jugement ou si la table des noms manque ; si l'historique des qualifications n'est pas lu en
   entier : refus aussi, sauf --malgre-absences.

5. AJOUT DU 14/12/2026 (paquet 998), APRÈS le premier passage — DÉCISION DE LUCAS, écrite comme telle : le premier
   passage a écarté les qualifications par la règle A (gain 0,0 : ESPN n'a les tours préliminaires de Ligue des
   champions et de Ligue Europa qu'à partir de 2020, presque rien dans l'apprentissage 2011-21, donc rien à mesurer).
   Comme elles donnent beaucoup plus de matchs aux équipes « inconnues » (Conference League : 9 → 22 matchs connus en
   moyenne) et que le fantôme n'est JAMAIS publié, Lucas a choisi de les mettre dans le candidat quand même :
   --qualifs-imposees. Le choix de A reste imprimé tel quel (« écartées par la règle ») et le candidat porte
   « qualifs_imposees » : vrai. Le juge est le fantôme, en direct, avec ses règles inchangées (150 matchs, plus de 2
   erreurs types). Le compteur repart de zéro à la première lecture du nouveau candidat.

Sortie : foot/etude_coupes_v4_foot.json (aucun nom d'équipe) : le candidat (identifiant, options, coefficients,
recalage, correction des buts), les choix (qualifications, corrections des buts), le comptage des matchs connus des
équipes « inconnues » avant / après, les pentes avant / après sur l'apprentissage.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import coupes_v2_foot as C2  # noqa: E402
import coupes_v3_foot as C3  # noqa: E402
import coupes_v4_foot as C4  # noqa: E402
import etude_coupes_v2_foot as E2  # noqa: E402
import etude_coupes_v3_foot as E3  # noqa: E402
import reglementaire_foot as RG  # noqa: E402

COUPES = dict(E2.COUPES)
HERITE = dict(E2.HERITE)
APPRENTISSAGE, JUGEMENT, PLIS = list(E2.APPRENTISSAGE), list(E2.JUGEMENT), list(E2.PLIS)
REFERENCE, PEN_NIVEAU = E2.REFERENCE, E2.PEN_NIVEAU
SORTIE = os.path.join(ICI, "etude_coupes_v4_foot.json")
SORTIE_V2 = os.path.join(ICI, "etude_coupes_v2_foot.json")
SORTIE_V3 = os.path.join(ICI, "etude_coupes_v3_foot.json")


def _pentes(rejeu: list[dict], pp, pb, coupes) -> dict:
    """Le diagnostic des buts du 987 (pente, % annoncé / réalisé, tiers) pour des % de buts donnés ligne par ligne."""
    L = [{**l, "p": {"plus": {2.5: float(a)}, "btts": float(b)}} for l, a, b in zip(rejeu, pp, pb)]
    return E3.diagnostic_buts(L, coupes)


def _ligne_pentes(nom: str, d: dict) -> str:
    t = d.get("toutes") or {}
    if not t:
        return f"  pentes ({nom}) : pas assez de matchs"
    return (f"  pentes ({nom}, apprentissage) : plus de 2,5 buts = {t['plus2.5']['pente']} {t['plus2.5']['pente_ic95']} ; "
            f"les deux marquent = {t['btts']['pente']} {t['btts']['pente_ic95']}")


def etudier(championnats: dict, reglages: dict, noms: dict, doc_coupes: dict, doc_details: dict | None,
            doc_qualifs: dict | None, etude_v2: dict, etude_v3: dict, coupes=COUPES, herite=HERITE, qualifs=C4.QUALIFS,
            herite_qualifs=C4.HERITE_QUALIFS, apprentissage=APPRENTISSAGE, jugement=JUGEMENT, plis=PLIS,
            reference=REFERENCE, pen_niveau=PEN_NIVEAU, codes_espn=(), ajustement_apprentissage: bool = False,
            qualifs_imposees: bool = False,
            n_min: int = C2.RECALAGE_MIN, jour: str | None = None, journal=lambda t: None) -> dict:
    """Le cœur de l'étude (aucun fichier lu ni écrit). Aucune mesure n'est calculée sur les saisons de `jugement`."""
    jour = jour or dt.date.today().isoformat()
    garde = list(apprentissage) + list(jugement)
    s_garde, s_app = set(garde), set(apprentissage)
    ms, prol = RG.matchs_joues_90(doc_coupes, doc_details, list(coupes))
    ms = [m for m in ms if m["s"] in s_garde]
    mq = [m for m in C4.matchs_qualifs(doc_qualifs, qualifs) if m["s"] in s_garde]
    divs = list(championnats)
    noms2 = C3.noms_complets(noms, championnats, codes_espn)
    tous = sorted(ms + mq, key=lambda m: (m["o"], m["coupe"]))
    prep = C2.preparer(tous, championnats, reglages, noms2, journal=journal)
    sans_q = C3.enrichir([l for l in prep if not C4.est_qualif(l, qualifs)], championnats)
    avec_q = C3.enrichir(prep, championnats)

    # ce que le 987 a décidé est relu tel quel (rien n'est rejugé)
    cand3 = etude_v3.get("candidat") or {}
    options = {o: bool((etude_v2.get("options") or {}).get(o)) for o in C2.OPTIONS}
    options.update({o: bool((cand3.get("options") or {}).get(o)) for o in C3.COVARIABLES})
    nul = bool((cand3.get("nul") or {}).get("retenue"))

    # ---- comptage : les matchs connus des équipes « inconnues », avant / après
    n_q = {q: sum(1 for m in mq if m["coupe"] == q) for q in qualifs}
    histo = {"toutes_saisons": C4.compter_historique(avec_q, coupes, qualifs),
             "apprentissage": C4.compter_historique(avec_q, coupes, qualifs, saisons=apprentissage)}
    journal(f"  qualifications lues : {n_q} ; prolongations en coupe : {prol}")
    for c in list(coupes) + ["toutes"]:
        h = histo["toutes_saisons"][c]
        if h["equipes"]:
            journal(f"  {c} : {h['equipes']} équipes « inconnues » alignées ; matchs connus en moyenne {h['moyenne_avant']} → "
                    f"{h['moyenne_apres']} ; part avec au moins " + " ; ".join(
                        f"{s} : {h['avant'][s]} → {h['apres'][s]}" for s in h["avant"]))

    # ---- PARTIE A : les qualifications dans la forme (décidé sur l'apprentissage seulement)
    app_sans = [l for l in sans_q if l["s"] in s_app]
    app_avec = [l for l in avec_q if l["s"] in s_app]
    args = (divs, reference, pen_niveau, options, list(apprentissage), list(plis), herite, qualifs, herite_qualifs)
    rejeu_sans = C4.rejouer(app_sans, *args)
    if any(C4.est_qualif(l, qualifs) for l in app_avec):
        rejeu_avec = C4.rejouer(app_avec, *args)
        choix_q = C4.comparer(rejeu_sans, rejeu_avec)
    else:
        rejeu_avec, choix_q = rejeu_sans, {"n": len(rejeu_sans), "gain": None, "retenue": False,
                                          "raison": "aucun match de qualification dans l'apprentissage"}
    avec_qualifs = bool(choix_q["retenue"]) or bool(qualifs_imposees)   # 998 : décision de Lucas (règle 5)
    if qualifs_imposees and not choix_q["retenue"]:
        journal("  qualifications IMPOSÉES dans le candidat (décision de Lucas, règle 5) : jugées en direct par le fantôme")
    journal(f"  qualifications dans la forme : gain {choix_q.get('gain')} (erreur type {choix_q.get('erreur_type')}) sur "
            f"{choix_q['n']} matchs → {'retenues' if avec_qualifs else 'écartées'}")
    lignes = avec_q if avec_qualifs else sans_q
    rejeu = rejeu_avec if avec_qualifs else rejeu_sans

    # ---- PARTIE B : la correction des buts (décidée sur l'apprentissage seulement, saison laissée de côté)
    opt_buts, choix_b, ref, cur = C4.choisir_buts(rejeu, list(coupes), herite, n_min=n_min, journal=journal)
    brut = ([l["p"]["plus"][2.5] for l in rejeu], [l["p"]["btts"] for l in rejeu])
    diag = {"brut": _pentes(rejeu, *brut, coupes)}
    if len(ref[0]):
        diag["reference"], diag["corrige"] = _pentes(rejeu, *ref, coupes), _pentes(rejeu, *cur, coupes)
    for nom_ in ("brut", "reference", "corrige"):
        if nom_ in diag:
            journal(_ligne_pentes({"brut": "avant : grille brute du candidat", "reference": "avant : avec le recalage "
                                   "logistique du 987", "corrige": "après : corrections retenues"}[nom_], diag[nom_]))

    # ---- PARTIE C : le candidat 993 (ajuster n'est pas décider)
    if ajustement_apprentissage:
        s_fit, plis_fit = list(apprentissage), list(plis)
    else:
        s_fit, plis_fit = garde, list(plis) + list(jugement)
    fit = [l for l in lignes if l["s"] in set(s_fit)]
    p0c, p1c, _ = C4.modele(fit, lignes, divs, reference, pen_niveau, options, herite, qualifs, herite_qualifs)
    rejeu_fit = rejeu if ajustement_apprentissage else C4.rejouer(fit, divs, reference, pen_niveau, options, s_fit,
                                                                  plis_fit, herite, qualifs, herite_qualifs)
    recal_c = C3.apprendre_recalage(rejeu_fit, list(coupes), herite, nul=nul, n_min=n_min)
    buts = C4.apprendre_buts(rejeu_fit, list(coupes), herite, opt_buts, n_min)
    corps = {"options": options, "parametres": p1c, "parametres_forme": p0c, "recalage": recal_c, "buts": buts,
             "qualifs": avec_qualifs}
    corps["qualifs_imposees"] = bool(qualifs_imposees and not choix_q["retenue"])
    candidat = {"id": "993-" + hashlib.sha1(json.dumps(corps, sort_keys=True).encode("utf-8")).hexdigest()[:10],
                "date": jour, **corps, "codes_qualifs": dict(qualifs) if avec_qualifs else {}, "score_90": True,
                "succede_a": cand3.get("id"), "nul": cand3.get("nul") or {"retenue": False},
                "choix_qualifs": choix_q, "choix_buts": choix_b, "k_forme": C2.K_FORME, "championnats": sorted(divs),
                "reglages_championnats": {d: reglages[d] for d in divs},
                "codes_espn": sorted(set(codes_espn) & set(divs)), "ajustement": [s_fit[0], s_fit[-1]],
                "fantome": {"n": C3.FANTOME_N, "erreurs_types": C3.FANTOME_Z}}
    journal(f"  candidat {candidat['id']} (succède à {cand3.get('id')}) : qualifications "
            f"{'dans la forme' if avec_qualifs else 'écartées'} ; corrections des buts : "
            f"{', '.join(o for o in C4.OPTIONS_BUTS if opt_buts[o]) or 'aucune (recalage logistique du 987 gardé)'} ; "
            f"γ = {buts['gamma']} ; φ = {buts['phi']} ; ajusté sur {s_fit[0]} → {s_fit[-1]} ({p1c['n']} matchs)")
    return {"candidat": candidat,
            "qualifications": {"matchs": n_q, "historique": histo, "seuils": list(C4.SEUILS_HISTORIQUE), "choix": choix_q},
            "buts": {"choix": choix_b, "pentes": diag}, "prolongations": prol}


def livrer(r: dict, ancien: dict | None, force: bool = False) -> tuple[dict, str]:
    """Quel candidat écrire ? (résultat à écrire, phrase du journal). Règle 3 : un candidat déjà livré est gardé ; si
    rien n'est retenu, aucun candidat n'est livré (le candidat du 987 reste suivi) ; `force` (--nouveau-candidat)
    livre celui de ce passage dans tous les cas."""
    c = r["candidat"]
    if force:
        return r, (f"  NOUVEAU CANDIDAT {c['id']} (demandé) : à sa première lecture par les prévisions, le fantôme repart "
                   "de zéro (150 matchs à suivre avant bascule ou promotion).")
    if ancien and ancien.get("id"):
        return ({**r, "candidat": ancien, "candidat_non_livre": c["id"]},
                f"  un candidat est déjà livré ({ancien['id']}) : il est GARDÉ (le fantôme n'est pas remis à zéro) ; celui "
                f"de ce passage ({c['id']}) n'est pas écrit. --nouveau-candidat pour le remplacer.")
    if not c["qualifs"] and not any((c["buts"].get("options") or {}).values()):
        return ({**r, "candidat": None, "candidat_non_livre": c["id"]},
                "  rien n'est retenu (ni les qualifications, ni une correction des buts) : AUCUN candidat n'est livré, le "
                "candidat du 987 reste suivi et le fantôme n'est pas remis à zéro.")
    return r, (f"  NOUVEAU CANDIDAT {c['id']} : à sa première lecture par les prévisions, le fantôme repart de zéro (150 "
               "matchs à suivre avant bascule ou promotion).")


def manques_qualifs(doc_qualifs: dict | None, auj: dt.date) -> list[str]:
    """Les tours préliminaires dont l'historique n'est pas lu jusqu'au dernier été terminé."""
    import espn_foot as ES
    dernier = auj.year if auj > ES.fenetre_qualifs(auj.year)[1] + dt.timedelta(days=30) else auj.year - 1
    out = []
    for q in ES.QUALIFS:
        lu = int(((doc_qualifs or {}).get("jusqua") or {}).get(q) or 0)
        if lu <= dernier:
            out.append(f"qualifications {q} : étés lus jusqu'à {lu - 1 if lu else 'néant'} (il faut {dernier})")
    return out


def main(argv: list[str]) -> int:
    import espn_foot as ES

    def journal(t):
        print(t, flush=True)

    def lire(chemin):
        try:
            doc = json.load(open(chemin, encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return doc if isinstance(doc, dict) else {}

    t0 = time.time()
    auj = dt.date.today()
    with open(os.path.join(ICI, "etude_modele_foot.json"), encoding="utf-8") as f:
        reglages = E2.reglages_geles(json.load(f))
    championnats, espn = E3.charger_championnats()
    for d in espn:
        reglages[d] = dict(E2.REGLAGE_DONNEES)
    noms, doc_coupes, doc_qualifs = ES.charger_noms(), ES.charger_coupes(), ES.charger_qualifs()
    etude_v2, etude_v3, deja = lire(SORTIE_V2), lire(SORTIE_V3), lire(SORTIE)
    doc = {"paquet": 993, "regle": __doc__.split("RÈGLE", 1)[1].split("Sortie :", 1)[0].strip(), "date": auj.isoformat()}
    bloquants, absences, notes = E2.manques({d: ch for d, ch in championnats.items() if d not in espn}, noms, doc_coupes)
    if etude_v2.get("etat") != "juge" or not etude_v2.get("parametres"):
        bloquants.append("l'étude 983 (foot/etude_coupes_v2_foot.json) n'a pas jugé")
    if etude_v3.get("etat") != "juge" or not (etude_v3.get("candidat") or {}).get("id"):
        bloquants.append("l'étude 987 (foot/etude_coupes_v3_foot.json) n'a pas livré de candidat")
    absences = manques_qualifs(doc_qualifs, auj)              # les absences de championnats ont été acceptées par le 987
    doc["absences"], doc["notes"] = absences, notes
    if absences and "--malgre-absences" not in argv:
        bloquants += [f"absence — {a}" for a in absences]
    if bloquants:
        doc.update({"etat": "donnees_incompletes", "manques": bloquants})
        if deja.get("etat") == "juge":                         # un candidat déjà livré n'est jamais effacé
            doc = {**deja, "dernier_refus": {"date": doc["date"], "manques": bloquants}}
        journal("Étude refusée : données incomplètes (rien n'a été calculé, à relancer plus tard).")
        for b in bloquants:
            journal(f"  - {b}")
        print("::warning::étude des coupes v4 : données incomplètes, aucun candidat livré")
    else:
        pleins = {d: ch for d, ch in championnats.items() if len(ch.j)}
        r = etudier(pleins, reglages, noms, doc_coupes, ES.charger_details(), doc_qualifs, etude_v2, etude_v3,
                    codes_espn=espn, ajustement_apprentissage="--ajustement-apprentissage" in argv,
                    qualifs_imposees="--qualifs-imposees" in argv, journal=journal)
        ancien = deja.get("candidat") if deja.get("etat") == "juge" else None
        r, phrase = livrer(r, ancien, "--nouveau-candidat" in argv)
        journal(phrase)
        doc.update({"etat": "juge", **r})
    doc["duree_s"] = round(time.time() - t0)
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    journal(f"écrit : foot/etude_coupes_v4_foot.json ({doc['etat']}, {doc['duree_s']} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
