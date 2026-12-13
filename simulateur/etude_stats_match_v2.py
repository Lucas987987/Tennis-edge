#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
etude_stats_match_v2.py — paquet 917 (13/12/2026, Lucas : « fais le tennis » — la méthode des joueurs NBA v2, 913, sur
les statistiques de match annoncées). Étude privée : aucun nom, aucune cote dans la sortie.

RÈGLE (écrite ici AVANT tout calcul ; elle ne bouge plus)
=========================================================
Statistiques : aces, doubles fautes, % de 1res balles, breaks réussis, % de jeux de service gagnés — par joueur et par
match. Le tenant : la valeur ANNONCÉE sur le site au dernier pronostic (fiche figée, simulateur/journal_pronostics/fiches,
clé dernier.feuille : simulation, décalage « en salle » et recalage compris). Réel : la feuille du match
(Tennis_Edge_Lab/live/pronostics_resultats.json).
Une seule idée : la simulation part de profils de service lents (archive, ajustements trimestriels). On ajoute la forme
RÉCENTE, lue dans nos feuilles TennisApi (feuilles/ et historique/archive_feuilles/) strictement AVANT le jour du match :
  - joueur : moyenne de la statistique sur ses 10 derniers matchs avec feuille (n = nombre de matchs trouvés) ;
  - adversaire : moyenne de ce que ses adversaires ont fait CONTRE lui sur ses 10 derniers matchs (aces subis, breaks
    subis…) ;
  ramenées vers la valeur annoncée quand il y a peu de matchs : (n × moyenne + 3 × annoncée) / (n + 3) ;
  et deux repères du match : en salle (fiche) et format en 5 sets.
Modèle, par circuit et par statistique : régression médiane (moindres écarts absolus, plancher 0,25, 30 tours) sur
[1, annoncé, forme du joueur, forme subie par l'adversaire, annoncé × salle, annoncé × 5 sets].
Découpage (nos fiches commencent le 28/10/2026) : APPRENDRE sur les matchs joués avant le 21/11/2026 ; JUGER UNE SEULE
FOIS sur les matchs du 21/11/2026 au 12/12/2026. Circuits séparés (ATP, WTA, Challenger) : un circuit avec moins de
1 000 cas jugés n'est pas jugeable (information seulement).
RETENU, par (circuit, statistique), si : ≥ 1 000 cas jugés ; gain d'erreur absolue moyenne sur l'annoncé ≥ 1 % ET
> 3 erreurs types (calculées match par match) ; ET fourchette 80 % v2 (quantiles 10-90 % des écarts par décile du
centre, appris sur l'apprentissage) bonne sur la période jugée (75-85 %). Sinon rien ne change.
Retenu : l'annoncé (et sa fourchette) devient la valeur v2 pour ce circuit et cette statistique, sur les fiches à venir ;
le suivi habituel des statistiques annoncées le juge ensuite.
REJUGEMENT ATP / WTA (écrit le 13/12/2026, AVANT toute donnée de la reprise ; mode --atp-wta-janvier) :
  l'ATP et la WTA n'ont pas pu être jugées (fin de saison). Même modèle, mêmes critères, circuits ATP et WTA seulement :
  APPRENDRE sur leurs matchs joués avant le 01/01/2027 ; JUGER UNE SEULE FOIS sur ceux du 01/01/2027 au 31/01/2027
  (reprise et Open d'Australie). Un circuit avec moins de 1 000 cas jugés reste non jugeable. Sortie à part :
  simulateur/etude_stats_match_v2_atp_wta.json ; le site ne la lit qu'une fois relue et branchée par un paquet.

JOURNAL (après coup)
  - Relecture indépendante après le premier passage : 11 matchs Challenger (12 lignes jugées sur 1 628) avaient leur
    PROPRE feuille datée de la veille du jour de la fiche (commencés la veille, figés le jour même) : elle entrait dans
    la forme. Bogue corrigé (feuille contre cet adversaire datée de la veille écartée), règle inchangée, étude relancée
    une fois ; les deux passages sont donnés (« premier_passage »). L'annoncé lu est désormais celui d'AVANT v2
    (feuille_avant_v2), pour qu'une étude future n'apprenne pas sur sa propre sortie.

Sortie : simulateur/etude_stats_match_v2.json.

Usage : python simulateur/etude_stats_match_v2.py [racine]
"""
import collections
import datetime as dt
import json
import os
import sys
import time
import unicodedata

ICI = os.path.dirname(os.path.abspath(__file__))
if ICI not in sys.path:
    sys.path.insert(0, ICI)

PAQUET = 917
STATS = ('aces', 'doubles_fautes', 'premiere_pct', 'breaks', 'jeux_service_gagnes_pct')
CIRCUITS = ('ATP', 'WTA', 'CH')
COUPURE, FIN = '2026-11-21', '2026-12-12'
N_FORME, PRIOR = 10, 3.0
MIN_CAS, SEUIL_Z, GAIN_MIN_PCT = 1000, 3.0, 1.0
SORTIE = os.path.join(ICI, 'etude_stats_match_v2.json')
COLONNES = ('1', 'annonce', 'forme_joueur', 'forme_subie_adversaire', 'annonce_x_salle', 'annonce_x_5_sets')


def cle_nom(n):
    x = unicodedata.normalize('NFKD', str(n or '')).encode('ascii', 'ignore').decode().lower()
    return ' '.join(''.join(ch if ch.isalpha() else ' ' for ch in x).split())


# ------------------------------------------------------------------------------------------------- historique
def historique(racine, depuis='2025-06-01'):
    """{clé du joueur: [(jour, {stat: valeur}, {stat: valeur de l'adversaire contre lui})]} trié par jour, toutes
    feuilles (récentes d'abord, puis archive) ; une feuille par identifiant."""
    import feuilles as FE
    vus, H = set(), collections.defaultdict(list)
    for src in (FE.lire(racine, depuis), FE.lire_archive(racine, depuis)):
        for r in src:
            if r.get('id') in vus or not r.get('stats'):
                continue
            vus.add(r.get('id'))
            try:
                fr = FE.feuille_reelle(r)
            except (KeyError, TypeError, ZeroDivisionError, ValueError):
                fr = None
            if not fr:
                continue
            f, _ = fr
            for i, cote in ((0, 'home'), (1, 'away')):
                k = cle_nom((r.get(cote) or {}).get('nom'))
                if k:
                    H[k].append((str(r.get('jour')), f[i], f[1 - i], cle_nom((r.get('away' if i == 0 else 'home') or {}).get('nom'))))
    for k in H:
        H[k].sort(key=lambda x: x[0])
    return H


def veille(jour):
    try:
        return (dt.date.fromisoformat(jour) - dt.timedelta(days=1)).isoformat()
    except ValueError:
        return jour


def forme(H, nom, jour, stat, subie=False, adversaire=None):
    """(moyenne, n) sur les N_FORME derniers matchs AVANT `jour` (strictement). `adversaire` : sa feuille contre CET
    adversaire datée de la veille est écartée (un match commencé la veille et figé le jour même — relecture 917)."""
    L = H.get(cle_nom(nom)) or []
    vals = []
    av, vj = cle_nom(adversaire) if adversaire else None, veille(jour)
    for e in reversed(L):
        j, f, g = e[0], e[1], e[2]
        if j >= jour or (av and j == vj and len(e) > 3 and e[3] == av):
            continue
        v = (g if subie else f).get(stat)
        if isinstance(v, (int, float)):
            vals.append(float(v))
            if len(vals) >= N_FORME:
                break
    return (sum(vals) / len(vals), len(vals)) if vals else (None, 0)


def ramene(m, n, annonce):
    return annonce if m is None else (n * m + PRIOR * annonce) / (n + PRIOR)


# ------------------------------------------------------------------------------------------------- lignes
def lignes(racine, H=None):
    """Une ligne par joueur, match et statistique : {uid, jour, c, k, annonce, reel, salle, cinq, fj, fa}."""
    import apres_match as AM
    with open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'), encoding='utf-8') as f:
        reels = {m['uid']: m.get('reel') for m in json.load(f).get('matchs') or [] if m.get('uid')}
    H = historique(racine) if H is None else H
    out = []
    for uid, fi in AM.toutes_les_fiches(racine).items():
        c, d, r = fi.get('circuit'), fi.get('dernier') or {}, reels.get(uid) or {}
        fp, fr = d.get('feuille_avant_v2') or d.get('feuille'), r.get('feuille')   # l'annoncé d'AVANT v2 (pas de boucle)
        if c not in CIRCUITS or not (fp and fr) or len(fp) != 2 or len(fr) != 2:
            continue
        jour = str(fi.get('debut'))[:10]
        noms = (fi.get('home'), fi.get('away'))
        cinq = int(fi.get('meilleur_des') == 5)
        salle = int(bool(d.get('en_salle')))
        for i in (0, 1):
            for k in STATS:
                a, x = fp[i].get(k), fr[i].get(k)
                if not (isinstance(a, (int, float)) and isinstance(x, (int, float))):
                    continue
                mj, nj = forme(H, noms[i], jour, k, adversaire=noms[1 - i])
                ma, na = forme(H, noms[1 - i], jour, k, subie=True, adversaire=noms[i])
                out.append({'uid': uid, 'jour': jour, 'c': c, 'k': k, 'annonce': float(a), 'reel': float(x), 'salle': salle,
                            'cinq': cinq, 'fj': ramene(mj, nj, float(a)), 'fa': ramene(ma, na, float(a)), 'nj': nj, 'na': na})
    return out


def X_de(L):
    import numpy as np
    a = np.array([l['annonce'] for l in L])
    return np.column_stack([np.ones(len(L)), a, [l['fj'] for l in L], [l['fa'] for l in L], a * np.array([l['salle'] for l in L]),
                            a * np.array([l['cinq'] for l in L])])


def lad(X, y, tours=30, plancher=0.25):
    import numpy as np
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    for _ in range(tours):
        w = 1.0 / np.maximum(np.abs(y - X @ b), plancher)
        Xw = X * w[:, None]
        b = np.linalg.solve(X.T @ Xw + 1e-9 * np.eye(X.shape[1]), Xw.T @ y)
    return b


def borner(k, v):
    """Un nombre (site) ou un tableau numpy (étude) : ≥ 0, et ≤ 100 pour un %."""
    if isinstance(v, (int, float)):
        v = max(0.0, float(v))
        return min(100.0, v) if k.endswith('_pct') else v
    import numpy as np
    v = np.maximum(0.0, v)
    return np.minimum(100.0, v) if k.endswith('_pct') else v


def gain_grappes(d, grappe):
    import numpy as np
    d = np.asarray(d, dtype=float)
    n = len(d)
    if n < 2:
        return 0.0, 0.0, 0.0
    _, inv, nb = np.unique(grappe, return_inverse=True, return_counts=True)
    som = np.bincount(inv, weights=d)
    m = d.sum() / n
    G = len(som)
    e = (G / (G - 1) * float(((som - nb * m) ** 2).sum())) ** 0.5 / n if G > 1 else 0.0
    return float(m), float(e), (float(m / e) if e > 0 else 0.0)


def fourchettes(c, y):
    import numpy as np
    bornes = np.quantile(c, np.linspace(0.1, 0.9, 9))
    k = np.searchsorted(bornes, c, side='right')
    q = np.zeros((10, 2))
    for d in range(10):
        e = (y - c)[k == d]
        q[d] = np.quantile(e, (0.10, 0.90)) if len(e) else 0.0
    return {'bornes': [round(float(b), 3) for b in bornes], 'quantiles': [[round(float(v), 3) for v in l] for l in q]}


def couverture(F, c, y):
    import numpy as np
    k = np.searchsorted(np.array(F['bornes']), c, side='right')
    q = np.array(F['quantiles'])[k]
    d = (y - c >= q[:, 0]) & (y - c <= q[:, 1])
    v = 100 * float(d.mean()) if len(d) else 0.0
    return {'n': int(len(y)), 'couverture_80': round(v, 1), 'bonne_80': bool(75 <= v <= 85)}


def etude(racine='.', journal=print):
    import numpy as np
    t0 = time.time()
    L = lignes(racine)
    journal(f'{len(L)} lignes ({time.time() - t0:.0f} s)')
    res = {'paquet': PAQUET, 'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'regle': 'RÈGLE' + __doc__.split('RÈGLE', 1)[1].split('JOURNAL')[0].rstrip(),
           'journal': 'JOURNAL' + __doc__.split('JOURNAL', 1)[1].split('Sortie :')[0].rstrip(),
           'coupure': COUPURE, 'fin': FIN, 'colonnes': list(COLONNES), 'circuits': {}}
    for c in CIRCUITS:
        R = {}
        for k in STATS:
            S = [l for l in L if l['c'] == c and l['k'] == k and l['jour'] <= FIN]
            A = [l for l in S if l['jour'] < COUPURE]
            J = [l for l in S if l['jour'] >= COUPURE]
            b = {'cas_apprentissage': len(A), 'cas_juges': len(J), 'jugeable': len(J) >= MIN_CAS}
            if len(A) < 200 or not J:
                b['retenu'] = False
                R[k] = b
                continue
            ya, yj = np.array([l['reel'] for l in A]), np.array([l['reel'] for l in J])
            co = lad(X_de(A), ya)
            va, vj = borner(k, X_de(A) @ co), borner(k, X_de(J) @ co)
            aj = np.array([l['annonce'] for l in J])
            g, e, z = gain_grappes(np.abs(aj - yj) - np.abs(vj - yj), [l['uid'] for l in J])
            m0 = float(np.abs(aj - yj).mean())
            F = fourchettes(va, ya)
            fj = couverture(F, vj, yj)
            b.update({'coefficients': [round(float(v), 6) for v in co], 'fourchettes': F, 'fourchette_jugee': fj,
                      'juge': {'eam_annonce': round(m0, 3), 'eam_v2': round(float(np.abs(vj - yj).mean()), 3),
                               'gain_pct': round(100 * g / m0, 2) if m0 else 0.0, 'z': round(z, 1),
                               'biais_annonce': round(float((aj - yj).mean()), 3), 'biais_v2': round(float((vj - yj).mean()), 3),
                               'forme_trouvee_pct': round(100 * float(np.mean([l['nj'] > 0 for l in J])), 1)}})
            jj = b['juge']
            b['retenu'] = bool(b['jugeable'] and jj['gain_pct'] >= GAIN_MIN_PCT and jj['z'] > SEUIL_Z and fj['bonne_80'])
            R[k] = b
            journal(f"{c:3s} {k:24s} appr {len(A):5d} jugés {len(J):5d} · EAM {jj['eam_annonce']} → {jj['eam_v2']} "
                    f"({jj['gain_pct']:+.2f} %, z {jj['z']}) · couv. {fj['couverture_80']} · forme {jj['forme_trouvee_pct']} % · "
                    f"{'RETENU' if b['retenu'] else ('—' if b['jugeable'] else 'non jugeable')}")
        res['circuits'][c] = R
    res['temps_s'] = round(time.time() - t0, 1)
    return res


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    global COUPURE, FIN, CIRCUITS, SORTIE
    if '--atp-wta-janvier' in argv:                      # le rejugement écrit le 13/12/2026 (voir l'en-tête)
        argv = [a for a in argv if a != '--atp-wta-janvier']
        COUPURE, FIN, CIRCUITS = '2027-01-01', '2027-01-31', ('ATP', 'WTA')
        SORTIE = os.path.join(ICI, 'etude_stats_match_v2_atp_wta.json')
    res = etude(argv[0] if argv else '.')
    with open(SORTIE, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print(f'{SORTIE} : {res["temps_s"]} s')
    return 0


if __name__ == '__main__':
    sys.exit(main())
