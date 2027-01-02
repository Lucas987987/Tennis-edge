#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hockey/etude_xg_nhl.py — paquet 1268 (02/01/2027, Lucas : « fais tout, il faut que ce soit parfaitement fait »).
ÉTAPE 2 BIS du hockey : (a) les BUTS ATTENDUS PAR TIR améliorent-ils le modèle ? (b) le modèle tel qu'il tournera
VRAIMENT avant les matchs — sans connaître le gardien titulaire, avec le gardien PROBABLE — bat-il la référence naïve ?
Étude seule : rien n'est publié par ce paquet, aucune cote. Elle complète l'étude 1265 (hockey/etude_modele_nhl.py),
dont elle reprend exactement les périodes, la grille, la référence et les critères.

Pourquoi (b) : l'étude 1265 prédit chaque match avec le gardien titulaire RÉEL (celui de la feuille de match). Avant un
match, il n'est pas toujours connu. La production ne doit publier que ce qui tient SANS cette connaissance.

RÈGLE (écrite ici AVANT tout calcul, avant même que les données existent ; elle ne bouge plus)
==================================================================================================
Données : hockey/brut/NHL<année>.json.gz (matchs, feuilles) et hockey/brut/fil/NHL<année>.json.gz (fils de match).
L'étude attend des données complètes : au moins 800 matchs par saison de 2015-16 à 2025-26, la feuille (gardiens)
pour au moins 95 % des matchs des saisons 2020-21 → 2025-26, et le fil pour au moins 95 % des matchs de CHAQUE saison
2015-16 → 2025-26. Le PREMIER lancement sur des données complètes rend le verdict ; il est FIGÉ et n'est plus recalculé.
1. LE MODÈLE DE TIR (hockey/xg_nhl.py, variables fixées dans son en-tête) : appris UNE fois sur les tentatives des
   saisons 2015-16 → 2019-20 (chauffe), coefficients figés. Publié (ne décide rien) : log loss par tentative face à un
   taux constant, et calibration par tranche, sur 2020-21 → 2025-26.
2. LES RÉGLAGES : les étapes 1 à 3 de l'étude 1265 (base, gardien titulaire réel, veille), à l'identique, puis
   4. buts attendus : w ∈ {0,25 ; 0,5 ; 0,75 ; 1} — gardé seulement si le critère global de validation (2020-21 et
   2021-22) gagne ≥ 0,001.
3. JUGEMENT UNIQUE (2022-23 → 2025-26) :
   (a) EFFET DES BUTS ATTENDUS (si l'étape 4 les a gardés) : le modèle final contre le même sans buts attendus (w = 0),
       gardien réel tous deux ; CONFIRMÉ si le critère global gagne ≥ 0,001 et gagne dans chaque moitié (2022-23 +
       2023-24, 2024-25 + 2025-26). Non confirmé : la production tourne avec w = 0.
   (b) VERDICT DE PRODUCTION : le modèle retenu (w confirmé ou 0), avec le gardien PROBABLE à la place du titulaire
       réel (règle modele_nhl.SuiviGardiens, écrite avant : le plus titularisé des 10 derniers matchs ; le lendemain
       d'un match où il était titulaire, l'autre gardien s'il a au moins 2 titularisations), pronostic par pronostic face
       à la référence naïve de l'étude 1265, avec ses critères (≥ 1 000 matchs, gain ≥ 0,002, gain dans chaque moitié,
       calibration sous 3 points). SEULS les pronostics publiables ICI pourront être publiés « en rodage ».
   Publié aussi (ne décide rien) : la part des matchs où le gardien probable était le vrai titulaire, saison par saison.
Sortie : hockey/etude_xg_nhl.json. Le journal (public) : des chiffres seulement, aucune équipe, aucun joueur.
Usage : python hockey/etude_xg_nhl.py [racine]
"""
import datetime as dt
import gzip
import json
import os
import sys

import numpy as np

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_modele_nhl as E  # noqa: E402
import modele_nhl as MN  # noqa: E402
import xg_nhl as XG  # noqa: E402

PAQUET = 1268
SORTIE = os.path.join(ICI, 'etude_xg_nhl.json')
GRILLE_XG = [dict(w_xg=w) for w in (0.25, 0.5, 0.75, 1.0)]
TOUTES = tuple(range(2015, 2026))


def charger_fils(racine, annees=TOUTES):
    F = {}
    for a in annees:
        try:
            with gzip.open(os.path.join(racine, 'hockey', 'brut', 'fil', f'NHL{a}.json.gz'), 'rt', encoding='utf-8') as f:
                F.update(json.load(f))
        except (OSError, ValueError):
            continue
    return F


def completude(M, F):
    c = {}
    for m in M:
        x = c.setdefault(m['saison'], [0, 0, 0])
        x[0] += 1
        x[1] += bool(m.get('gardiens'))
        x[2] += m['id'] in F
    manque = []
    for a in TOUTES:
        n, g, f = c.get(a, [0, 0, 0])
        if n < E.MIN_SAISON or f < E.PART_FEUILLES * max(n, 1) or (a >= 2020 and g < E.PART_FEUILLES * max(n, 1)):
            manque.append(a)
    return {f'{a}-{a + 1}': c.get(a, [0, 0, 0]) for a in TOUTES}, manque


def modele_de_tir(M, F):
    """Coefficients appris sur la chauffe, et les mesures (log loss, calibration) sur 2020-21 → 2025-26."""
    XA, yA, XJ, yJ = [], [], [], []
    for m in M:
        T = XG.tentatives(F.get(m['id']), m.get('type', 2))
        for v, b, _, _, _ in T:
            (XA if m['saison'] in E.CHAUFFE else XJ).append(v)
            (yA if m['saison'] in E.CHAUFFE else yJ).append(b)
    if len(yA) < 10000:
        return None, {'note': 'trop peu de tentatives pour apprendre'}
    co = XG.ajuster(XA, yA)
    XJ, yJ = np.asarray(XJ, float), np.asarray(yJ, float)
    p = 1 / (1 + np.exp(-np.clip(XJ @ np.asarray(co), -30, 30)))
    base = float(np.mean(yA))
    ll = lambda q: float(-np.mean(yJ * np.log(np.clip(q, 1e-9, 1)) + (1 - yJ) * np.log(np.clip(1 - q, 1e-9, 1))))
    tranches = {}
    for q, y in zip(p, yJ):
        tranches.setdefault(min(9, int(q * 20)), []).append((q, y))
    cal = {f'{5 * k}-{5 * k + 5} %': [len(v), round(100 * float(np.mean([a for a, _ in v])), 2), round(100 * float(np.mean([b for _, b in v])), 2)]
           for k, v in sorted(tranches.items()) if len(v) >= 200}
    return co, {'tentatives_apprises': len(yA), 'tentatives_mesurees': int(len(yJ)), 'log_loss_xg': round(ll(p), 5),
                'log_loss_taux_constant': round(ll(np.full(len(yJ), base)), 5), 'calibration_par_tranche': cal,
                'coefficients': dict(zip(XG.NOMS, co))}


def rejouer(M, reglage, XGM=None, gardien='reel'):
    """[(saison, λ_dom, λ_ext, issues)] au fil de l'eau ; gardien 'reel' (feuille) ou 'probable' (règle d'avant-match).
    Renvoie aussi, par saison, [gardiens probables justes, gardiens comparés]."""
    mo, SG, out, justes = MN.Modele(**reglage), MN.SuiviGardiens(), [], {}
    for m in M:
        mo.nouvelle_saison(m['saison'])
        td, te = MN.titulaire(m, 'dom'), MN.titulaire(m, 'ext')
        pd, pe = SG.probable(m['dom'], m.get('date')), SG.probable(m['ext'], m.get('date'))
        j = justes.setdefault(m['saison'], [0, 0])
        for p, t in ((pd, td), (pe, te)):
            if p is not None and t:
                j[0] += p == t[0]
                j[1] += 1
        if gardien == 'probable':
            gd, ge = pd, pe
        else:
            gd, ge = (td[0] if td else None), (te[0] if te else None)
        lam = mo.lambdas(m, gd, ge)
        out.append((m['saison'], lam[0], lam[1], MN.issues(m)))
        mo.apprendre(m, lam, (XGM or {}).get(m['id']))
        SG.noter(m['dom'], m.get('date'), td[0] if td else None)
        SG.noter(m['ext'], m.get('date'), te[0] if te else None)
    return out, justes


def critere_par_moitie(R, delta, ot):
    out = []
    for mo in E.MOITIES:
        out.append(E.critere(E.pertes_modele(R, mo, delta, ot)))
    return out


def etude(M, F, journal=print):
    comptes, manque = completude(M, F)
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('Sortie :')[0].rstrip(),
           'matchs_feuilles_fils_par_saison': comptes}
    if manque:
        res['statut'] = 'données incomplètes : ' + ', '.join(f'{a}-{a + 1}' for a in manque) + ' — aucun verdict'
        journal('1268 NHL : ' + res['statut'])
        return res
    co, tir = modele_de_tir(M, F)
    res['modele_de_tir'] = tir
    if co is None:
        res['statut'] = 'modèle de tir impossible — aucun verdict'
        return res
    journal(f"1268 NHL tir : log loss {tir['log_loss_xg']} contre {tir['log_loss_taux_constant']} (taux constant), {tir['tentatives_mesurees']} tentatives")
    XGM = {m['id']: XG.xg_match(co, F.get(m['id']), m.get('type', 2)) for m in M}
    cache = {}

    def mesure(reg, gardien='reel'):
        cle = json.dumps(reg, sort_keys=True) + gardien
        if cle not in cache:
            R, justes = rejouer(M, reg, XGM, gardien)
            ot = E.apprendre_ot(R, E.CHAUFFE + E.VALIDATION)
            cache[cle] = (R, ot, E.critere(E.pertes_modele(R, E.VALIDATION, reg.get('delta', 0.0), ot)), justes)
        return cache[cle]

    base = min(E.GRILLE_BASE, key=lambda r: mesure(r)[2])
    etapes = {'base': {'reglage': base, 'critere_validation': round(mesure(base)[2], 5)}}
    reg = dict(base)
    for nom, grille in (('gardien', E.GRILLE_GARDIEN), ('veille', E.GRILLE_VEILLE), ('buts_attendus', GRILLE_XG)):
        meilleur = min(grille, key=lambda x: mesure({**reg, **x})[2])
        avant, apres = mesure(reg)[2], mesure({**reg, **meilleur})[2]
        garde = avant - apres >= E.SEUIL_GARDE
        etapes[nom] = {'reglage': meilleur, 'gain_validation': round(avant - apres, 5), 'garde': garde}
        if garde:
            reg = {**reg, **meilleur}
        journal(f"1268 NHL {nom} : gain de validation {round(avant - apres, 5)} · {'gardé' if garde else 'non gardé'}")
    res['etapes'] = etapes
    # (a) l'effet des buts attendus, jugé une fois
    if reg.get('w_xg'):
        sans = {k: v for k, v in reg.items() if k != 'w_xg'}
        Ra, ota, _, _ = mesure(reg)
        Rs, ots, _, _ = mesure(sans)
        ga = [s - a for s, a in zip(critere_par_moitie(Rs, sans.get('delta', 0.0), ots), critere_par_moitie(Ra, reg.get('delta', 0.0), ota))]
        g = E.critere(E.pertes_modele(Rs, E.JUGEMENT, sans.get('delta', 0.0), ots)) - E.critere(E.pertes_modele(Ra, E.JUGEMENT, reg.get('delta', 0.0), ota))
        conf = bool(g >= E.SEUIL_GARDE and all(x > 0 for x in ga))
        res['buts_attendus'] = {'w': reg['w_xg'], 'gain_jugement': round(g, 5), 'gain_moities': [round(x, 5) for x in ga], 'confirme': conf}
        journal(f"1268 NHL buts attendus : gain {round(g, 5)} · moitiés {[round(x, 5) for x in ga]} · {'confirmé' if conf else 'non confirmé'}")
        if not conf:
            reg = sans
    else:
        res['buts_attendus'] = {'confirme': False, 'note': "non gardés à la validation : pas de jugement"}
    # (b) le verdict de production : gardien probable
    Rp, otp, _, justes = mesure(reg, 'probable')
    res['reglage_production'] = reg
    res['prolongation_a_b'] = [round(otp[0], 4), round(otp[1], 4)]
    res['gardien_probable_juste'] = {f'{a}-{a + 1}': (round(100 * j[0] / j[1], 1) if j[1] else None) for a, j in sorted(justes.items())}
    res['coefficients_tir'] = co
    res['jugement_production'] = E.juger(Rp, reg.get('delta', 0.0), otp)
    pub = [k for k, v in res['jugement_production'].items() if v['publiable']]
    res['publiables'] = pub
    res['statut'] = ('PUBLIABLE en production (gardien probable) : ' + ', '.join(pub)) if pub else 'AUCUN pronostic ne bat la référence naïve avec le gardien probable'
    for k, v in res['jugement_production'].items():
        journal(f"1268 NHL production {k} : n {v['n']} · gain {v['gain']} · moitiés {v['gain_moities']} · calibration {v['calibration_points']} pts · "
                f"{'publiable' if v['publiable'] else 'non'}")
    journal(f"1268 NHL gardien probable juste : {res['gardien_probable_juste']}")
    journal('Verdict : ' + res['statut'])
    return res


def main(argv):
    racine = argv[1] if len(argv) > 1 else os.path.dirname(ICI)
    try:
        with open(SORTIE, encoding='utf-8') as f:
            ancien = json.load(f)
    except (OSError, ValueError):
        ancien = {}
    if ancien.get('jugement_production'):
        print('1268 NHL : verdict déjà rendu le ' + str(ancien.get('genere_le'))[:10] + ' — ' + str(ancien.get('statut')))
        return 0
    res = etude(E.charger(racine), charger_fils(racine))
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
