#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
polymarket_favori_track.py — 1104 (21/12/2026, Lucas : « suivre cette piste en privé ») — suivi de l'HYPOTHÈSE GELÉE
N°21 (même démarche que H13, scripts/kalshi_lead_track.py, gelée le 2026-09-05 ; règle et empreinte au registre des
gels du Lab, comme H19 et H20 : Tennis_Edge_Lab/registry/gel_h21.json).

    « Sur les favoris à 60–70 % (probabilité moyenne des trois sources), Polymarket place le favori plus bas que
      Pinnacle sans marge ; cet écart se referme-t-il avant le début (convergence vers la clôture) ? »

Gelée le 2026-12-21, AVANT toute nouvelle donnée. Empreinte SHA-256 de la règle (json trié, comme H20) :
    69b8b5e92b8d36bea3b850c43b45df59523f54358c93617e00efdbe9a51b5c8c
Elle est vérifiée à CHAQUE lancement (fichier du registre ET constante ci-dessous) : règle modifiée → aucun calcul.
Le seuil, les horizons, la tranche et la règle de décision ne bougent plus.

──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
POURQUOI CETTE HYPOTHÈSE (contexte avant le gel — il a servi à la formuler : AUCUNE valeur de preuve)

Étude complète du 20/12/2026 (scripts/etude_kalshi_pinnacle_complete.py, --source les_deux), avant le début :
  - Polymarket vs Pinnacle (Shin), côté favori : +0,38 pt [+0,27 ; +0,49] sur 1 970 matchs ; tranche 60–70 % :
    +1,00 pt [+0,66 ; +1,39] sur 725 matchs ;
  - Kalshi − Polymarket, côté favori : +0,33 [+0,25 ; +0,42] ; tranche 60–70 % : +0,91 [+0,58 ; +1,26] ;
  - Kalshi vs Pinnacle : −0,01 (pas d'écart).
Polymarket place donc le favori ~1 point plus bas que les deux autres sur les favoris à 60–70 %. Reste à savoir, sur
des matchs que personne n'a regardés, si cet écart se retrouve, et s'il se referme avant le début.

──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
PARAMÈTRES GELÉS — NE PLUS TOUCHER (texte complet dans le registre)

  juge sur        matchs dont le début prévu (heure de la courbe Pinnacle) est à partir du 2026-12-22 00:00 UTC ; les
                  matchs du 21/12/2026 et avant ne comptent pas ; un match n'est enregistré qu'une fois commencé depuis
                  au moins 24 h (partitions du jour au coffre), puis n'est plus jamais modifié
  circuits        ATP, WTA, Challenger — ITF exclu (jamais compté)
  sources         lecteurs de l'étude complète, sans recopie (charger_pinnacle, Apparieur, charger_releves, instants,
                  bootstrap ; Shin = polymarket_common.shin_ph) : Polymarket milieu de fourchette du marché « match »
                  (fourchette ≤ 10 pts, deux jetons moyennés), Pinnacle sans marge (Shin), Kalshi milieu ; grille de
                  5 min, dernière valeur connue, avant le début seulement
  tranche         favori et tranche par la MOYENNE DES TROIS SOURCES à l'instant (Pinnacle + Polymarket tant que Kalshi
                  n'a aucun relevé du match) ; dans la tranche si 0,60 ≤ p(favori) < 0,70 ; côté du favori fixé pour
                  tout le match au premier instant dans la tranche
  écart           Pinnacle sans marge − Polymarket, côté favori, en points (positif = Polymarket plus bas)
  (a) horizons    > 6 h, 1–6 h, < 1 h (moyenne par match des instants dans la tranche, puis moyenne des matchs) et
                  « dernier relevé avant le début » (dernières valeurs connues des deux sources juste avant le début)
  (b) entrée      PREMIER instant dans la tranche avec écart ≥ SEUIL_PTS = 1,0 pt : position imaginaire sur le favori
                  au prix Polymarket (milieu) ; CLV = 100 × (p clôture / p entrée − 1) en %, contre la dernière
                  probabilité Pinnacle sans marge avant le début ET contre le dernier prix Polymarket avant le début ;
                  une position par match
  (c) fermeture   part des matchs déclenchés avec |écart| < FERMETURE_PTS = 0,25 pt au dernier relevé
  unité           le match ; IC95 par bootstrap par match (2 000 tirages)

RÈGLE DE DÉCISION (écrite avant les données) — jugée sur la CLV contre Pinnacle des matchs déclenchés :
  n < 30                          → « rien n'est conclu avant 30 matchs » (code trop_peu)
  IC95 tout entier > 0            → « piste intéressante » (code interessante)
  CLV moyenne ≤ 0                 → « sans avantage » (code sans_avantage)
  sinon                           → « non concluant » (code non_concluant)
  Rapport FIGÉ aux paliers 30, 100 et 300 : calculé sur les 30 / 100 / 300 PREMIERS matchs déclenchés (ordre du début
  prévu), écrit une seule fois dans l'état. La CLV contre Polymarket, l'écart par horizon et la fermeture sont lus,
  ils ne décident pas.
LIMITE ASSUMÉE : prix milieu, hors frais et hors demi-fourchette — une CLV positive ici est NÉCESSAIRE, pas suffisante ;
si la piste est intéressante, un nouveau gel mesurera au prix d'achat.

──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
PRIVÉ. État cumulatif au coffre R2 (prive/etudes/h_polymarket_favori.json : un enregistrement par match, jamais
réécrit) ; court résumé au Telegram PRIVÉ (fichier resume_h21.txt du dossier --sortie, envoyé par le workflow). Rien
dans le dépôt, rien de public ni de payant tant que n < 30, aucun conseil de pari. Journal : des nombres seulement
(dans un workflow, toujours lancé par scripts/discret.py).

Lancé chaque lundi par le workflow de l'étude complète (.github/workflows/etude_kalshi_complete.yml, étape en plus
APRÈS l'étude) : il relit les partitions DÉJÀ rapatriées par l'étude (parts/), sans rien télécharger de plus, et
seulement la fenêtre utile (depuis le dernier enregistrement − 8 jours) : un lundi manqué est rattrapé le suivant.

Usage : python scripts/polymarket_favori_track.py [--racine .] [--sortie DIR] [--coffre] [--etat FICHIER]
        [--maintenant AAAA-MM-JJTHH:MM:SS] [--date JJ/MM/AAAA]
"""
import argparse
import bisect
import datetime as dt
import functools
import hashlib
import json
import os
import re
import statistics as st
import sys
import zlib

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
import etude_kalshi_pinnacle_complete as E  # noqa: E402  — lecteurs, Shin, grille, bootstrap (aucune recopie)

# ── Gel (NE PLUS TOUCHER) ───────────────────────────────────────────────────────────────────────────────────────────
CODE = 'H21'
GELE_LE = '2026-12-21'
EMPREINTE_GELEE = '69b8b5e92b8d36bea3b850c43b45df59523f54358c93617e00efdbe9a51b5c8c'
GEL = os.path.join(os.path.dirname(ICI), 'Tennis_Edge_Lab', 'registry', 'gel_h21.json')
DEBUT_JUGE = '2026-12-22T00:00:00'                 # premier début prévu compté (UTC)
TRANCHE = (0.60, 0.70)
SEUIL_PTS = 1.0
FERMETURE_PTS = 0.25
PAS_MIN = 5.0
HORIZONS = ((6.0, 1e9, '> 6 h'), (1.0, 6.0, '1–6 h'), (0.0, 1.0, '< 1 h'))
DERNIER = 'dernier relevé'
N_MIN = 30
PALIERS = (30, 100, 300)
N_BOOT = 2000
CIRCUITS_JUGES = ('ATP', 'WTA', 'Challenger')     # ITF : jamais
# ── Fonctionnement (ne change pas la règle) ─────────────────────────────────────────────────────────────────────────
MARGE_H = 24.0                                     # un match est enregistré 24 h après son début prévu
FENETRE_JOURS = 8                                  # partitions relues : depuis le dernier enregistrement − 8 jours
CLE_ETAT = 'prive/etudes/h_polymarket_favori.json'
RESUME = 'resume_h21.txt'
_DATE_NOM = re.compile(r'(\d{4}-\d{2}-\d{2})')
_DATE_CT = re.compile(r'"commence_time":\s*"(\d{4}-\d{2}-\d{2})')


# ════════════════════════════════════════════════════════════════════════════════════════════════ gel
def empreinte(regle):
    """SHA-256 du json trié de la règle (même calcul que Tennis_Edge_Lab/h20.py)."""
    return hashlib.sha256(json.dumps(regle, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()


def lire_gel(chemin=None):
    """Règle du registre, vérifiée deux fois (empreinte du fichier ET constante du script). Sinon : arrêt."""
    with open(chemin or GEL, encoding='utf-8') as f:
        doc = json.load(f)
    r = doc.get('regle') or {}
    e = empreinte(r)
    if e != doc.get('sha256') or e != EMPREINTE_GELEE:
        raise SystemExit(f'gel {CODE} MODIFIÉ (empreinte {e[:12]}) : aucun calcul.')
    if r.get('code') != CODE or r.get('gele_le') != GELE_LE or r.get('seuil_declenchement_pts') != SEUIL_PTS \
            or r.get('fermeture_pts') != FERMETURE_PTS or r.get('n_min') != N_MIN \
            or tuple(r.get('paliers') or ()) != PALIERS:
        raise SystemExit(f'gel {CODE} et constantes du script en désaccord : aucun calcul.')
    return r, e


# ════════════════════════════════════════════════════════════════════════════════════════════════ outils
def ts(iso):
    return E.epoch(iso)


def iso(t):
    return (E._EPOCH + dt.timedelta(seconds=t)).isoformat(timespec='seconds')


def horizon(heures):
    for lo, hi, lab in HORIZONS:
        if lo <= heures < hi:
            return lab
    return None


def fav(p, cote):
    """Probabilité du home de la courbe → probabilité du côté du favori ('home' / 'away')."""
    return p if cote == 'home' else 1.0 - p


def dans_tranche(p):
    return TRANCHE[0] <= p < TRANCHE[1]


def ic_bootstrap(v, nom):
    """IC95 par bootstrap PAR MATCH (une valeur par match) — E.bootstrap, graine fixe par mesure."""
    return E.bootstrap(v, N_BOOT, E.GRAINE + zlib.crc32(f'{CODE}:{nom}'.encode('utf-8')))


def _r(x, k=3):
    return None if x is None else round(x, k)


# ════════════════════════════════════════════════════════════════════════════════════════════════ un match
def analyser_match(pm, pin, kx=None, pas_min=PAS_MIN):
    """Mesures gelées pour UN match. `pm` / `kx` : séries de charger_releves ({'t', 'p'} : probabilité du home de la
    COURBE), `pin` : courbe de charger_pinnacle ({'ct', 't', 'p'}). Renvoie None si le match n'est jamais dans la
    tranche (ou sans instant commun avant le début), sinon l'enregistrement (dict, privé : prix)."""
    ct = pin['ct']
    pts = [x for x in E.instants(pm['t'], pm['p'], pin['t'], pin['p'], ct, pas_min) if x[3] == 'avant']
    if not pts:
        return None
    kt, kp = (kx['t'], kx['p']) if kx else ((), ())
    cote = None                         # 'home' / 'away' : côté du favori, fixé au premier instant dans la tranche
    trois = False
    par_h = {lab: [] for _, _, lab in HORIZONS}
    n_tranche = 0
    decl = None
    for T, p_b, p_m, _ in pts:
        p_k = E.valeur_avant(kt, kp, T)[0] if kt else None
        vals = [p_b, p_m] + ([p_k] if p_k is not None else [])
        p_moy = sum(vals) / len(vals)
        if cote is None:
            if not dans_tranche(max(p_moy, 1.0 - p_moy)):
                continue
            cote = 'home' if p_moy >= 0.5 else 'away'
            trois = p_k is not None
        if not dans_tranche(fav(p_moy, cote)):
            continue
        n_tranche += 1
        ecart = 100.0 * (fav(p_b, cote) - fav(p_m, cote))
        lab = horizon((ct - T) / 3600.0)
        if lab:
            par_h[lab].append(ecart)
        if decl is None and ecart >= SEUIL_PTS:
            decl = (T, fav(p_m, cote), ecart)
    if cote is None:
        return None
    f = functools.partial(fav, cote=cote)
    n_pre = bisect.bisect_left(pin['t'], ct)
    pin_clo = f(pin['p'][n_pre - 1]) if n_pre >= 1 else None
    pm_clo = E.valeur_avant(pm['t'], pm['p'], ct - 1e-3)[0]
    pm_clo = f(pm_clo) if pm_clo is not None else None
    ecart_dernier = 100.0 * (pin_clo - pm_clo) if pin_clo is not None and pm_clo is not None else None
    rec = {'ct': iso(ct), 'cote_favori': cote, 'trois_sources': trois, 'instants_tranche': n_tranche,
           'ecart_horizon': {lab: _r(st.mean(v)) if v else None for lab, v in par_h.items()},
           'ecart_dernier': _r(ecart_dernier), 'declenche': decl is not None}
    if decl is not None:
        T, p_e, e0 = decl
        rec.update({'t_declenchement': iso(T), 'heures_avant': _r((ct - T) / 3600.0, 2), 'ecart_declenchement': _r(e0),
                    'p_entree': _r(p_e, 5), 'p_pinnacle_cloture': _r(pin_clo, 5), 'p_polymarket_cloture': _r(pm_clo, 5),
                    'clv_pinnacle_pct': _r(100.0 * (pin_clo / p_e - 1.0)) if pin_clo is not None else None,
                    'clv_polymarket_pct': _r(100.0 * (pm_clo / p_e - 1.0)) if pm_clo is not None else None,
                    'ferme': ecart_dernier is not None and abs(ecart_dernier) < FERMETURE_PTS})
    return rec


def suivre(series_pm, series_kx, pin, debut, coupure, deja=(), depuis=None):
    """Nouveaux enregistrements : matchs Polymarket appariés à une courbe, début prévu dans [debut ; coupure] (et
    > `depuis` si donné), pas déjà enregistrés, ITF exclu. Renvoie (enregistrements {uid courbe: rec}, compteurs)."""
    kx_par_courbe = {s['pin']: s for s in (series_kx or {}).values()}
    neufs = {}
    cpt = {'examines': 0, 'hors_tranche': 0, 'itf_exclus': 0, 'circuit_inconnu': 0, 'deja_enregistres': 0}
    for _uid, s in sorted(series_pm.items()):
        e = pin.get(s['pin'])
        if e is None:
            continue
        ct = e['ct']
        if ct < debut or ct > coupure or (depuis is not None and ct <= depuis):
            continue
        if s['pin'] in deja or s['pin'] in neufs:
            cpt['deja_enregistres'] += 1
            continue
        circuit = s.get('circuit') or E.circuit_de(None, e.get('tournoi'))
        if circuit == 'ITF':
            cpt['itf_exclus'] += 1
            continue
        if circuit not in CIRCUITS_JUGES:
            cpt['circuit_inconnu'] += 1
            continue
        cpt['examines'] += 1
        rec = analyser_match(s, e, kx_par_courbe.get(s['pin']))
        if rec is None:
            cpt['hors_tranche'] += 1
            continue
        rec['circuit'] = circuit
        neufs[s['pin']] = rec
    return neufs, cpt


# ════════════════════════════════════════════════════════════════════════════════════════════════ statistiques
def _stat(v, nom):
    if not v:
        return {'n': 0, 'moyen': None, 'ic95': None}
    ic = ic_bootstrap(v, nom)
    return {'n': len(v), 'moyen': _r(st.mean(v)), 'median': _r(st.median(v)),
            'ic95': None if ic is None else [_r(x) for x in ic]}


def ordre(matchs):
    """Matchs dans l'ordre du début prévu (puis uid) : sert aux paliers figés."""
    return sorted(matchs.items(), key=lambda kv: (kv[1].get('ct') or '', kv[0]))


def verdict(clv):
    """Règle de décision gelée (en-tête) sur la CLV contre Pinnacle des matchs déclenchés."""
    n = clv.get('n', 0)
    if n < N_MIN:
        return {'code': 'trop_peu', 'texte': f"rien n'est conclu avant {N_MIN} matchs ({n} pour l'instant)"}
    ic = clv.get('ic95')
    if ic is not None and ic[0] > 0:
        return {'code': 'interessante', 'texte': 'piste intéressante (IC95 de la CLV tout entier au-dessus de 0)'}
    if clv.get('moyen') is not None and clv['moyen'] <= 0:
        return {'code': 'sans_avantage', 'texte': 'sans avantage (CLV moyenne ≤ 0)'}
    return {'code': 'non_concluant', 'texte': 'non concluant (IC95 de la CLV contient 0)'}


def statistiques(matchs):
    """(a), (b), (c) et le verdict sur un ensemble d'enregistrements {uid: rec}."""
    recs = [r for _, r in ordre(matchs)]
    dec = [r for r in recs if r.get('declenche')]
    a = {lab: _stat([r['ecart_horizon'][lab] for r in recs if (r.get('ecart_horizon') or {}).get(lab) is not None],
                    f'a:{lab}') for _, _, lab in HORIZONS}
    a[DERNIER] = _stat([r['ecart_dernier'] for r in recs if r.get('ecart_dernier') is not None], f'a:{DERNIER}')
    b_pin = _stat([r['clv_pinnacle_pct'] for r in dec if r.get('clv_pinnacle_pct') is not None], 'b:pinnacle')
    b_pm = _stat([r['clv_polymarket_pct'] for r in dec if r.get('clv_polymarket_pct') is not None], 'b:polymarket')
    fer = [1.0 if r.get('ferme') else 0.0 for r in dec if r.get('ecart_dernier') is not None]
    c = _stat(fer, 'c:fermeture')
    return {'n_tranche': len(recs), 'n_declenches': len(dec),
            'n_trois_sources': sum(1 for r in recs if r.get('trois_sources')),
            'par_circuit': {k: sum(1 for r in dec if r.get('circuit') == k) for k in CIRCUITS_JUGES},
            'ecart_par_horizon': a, 'clv_pinnacle': b_pin, 'clv_polymarket': b_pm, 'fermeture': c,
            'heures_avant_declenchement_median': _r(st.median([r['heures_avant'] for r in dec]), 2) if dec else None,
            'verdict': verdict(b_pin)}


def paliers_atteints(etat, date_edition):
    """Paliers 30 / 100 / 300 : rapport figé sur les P PREMIERS matchs déclenchés, écrit une seule fois."""
    nouveaux = []
    dec = [(u, r) for u, r in ordre(etat['matchs']) if r.get('declenche')]
    for p in PALIERS:
        if str(p) in etat['paliers'] or len(dec) < p:
            continue
        etat['paliers'][str(p)] = {'palier': p, 'atteint_le': date_edition, 'dernier_match': dec[p - 1][1].get('ct'),
                                   'statistiques': statistiques(dict(dec[:p]))}
        nouveaux.append(p)
    return nouveaux


# ════════════════════════════════════════════════════════════════════════════════════════════════ textes
def _pt(s):
    return f"{E.fr_nb(s.get('moyen'), 2, True)} pt (n {s.get('n', 0)})" if s.get('n') else '—'


def _ic(s, unite):
    ic = s.get('ic95')
    if not s.get('n'):
        return '—'
    b = f" [IC95 {E.fr_nb(ic[0], 2, True)} ; {E.fr_nb(ic[1], 2, True)}]" if ic else ''
    return f"{E.fr_nb(s.get('moyen'), 2, True)} {unite}{b} (n {s['n']})"


def resume_telegram(stats, etat, date_edition, nouveaux_paliers=(), examines=0):
    """Court résumé hebdomadaire du Telegram PRIVÉ (prix et noms de sources : jamais dans le journal public)."""
    L = [f"🔒 {CODE} — suivi privé (gelée le 21/12/2026, empreinte {EMPREINTE_GELEE[:12]}) — édition du {date_edition}",
         'Polymarket place-t-il le favori à 60–70 % plus bas que Pinnacle sans marge, et l’écart se referme-t-il avant '
         'le début ?',
         f"Matchs depuis le 22/12/2026 : {stats['n_tranche']} dans la tranche (dont {stats['n_trois_sources']} avec les "
         f"trois sources), {stats['n_declenches']} déclenchés (écart ≥ 1 pt) · {examines} examiné(s) cette fois"]
    a = stats['ecart_par_horizon']
    L.append('Écart Pinnacle − Polymarket (favori) : ' + ' · '.join(f'{lab} {_pt(a[lab])}'
                                                                   for lab in [h[2] for h in HORIZONS] + [DERNIER]))
    L.append(f"CLV vs Pinnacle : {_ic(stats['clv_pinnacle'], '%')}")
    L.append(f"CLV vs dernier prix Polymarket : {_ic(stats['clv_polymarket'], '%')}")
    c = stats['fermeture']
    L.append(f"Écart refermé (< 0,25 pt au dernier relevé) : "
             f"{E.fr_nb(100 * c['moyen'], 0) + ' % des déclenchés' if c.get('n') else '—'}")
    v = stats['verdict']
    if v['code'] == 'trop_peu':
        L.append(f"⏳ n = {stats['clv_pinnacle'].get('n', 0)} : rien n'est conclu avant {N_MIN} matchs déclenchés.")
    else:
        L.append(f"Règle gelée (CLV vs Pinnacle) : {v['texte']}.")
    for p in nouveaux_paliers:
        s = etat['paliers'][str(p)]['statistiques']
        L.append(f"📌 Palier n = {p} atteint (rapport figé sur les {p} premiers matchs déclenchés) : "
                 f"CLV vs Pinnacle {_ic(s['clv_pinnacle'], '%')} → {s['verdict']['texte']}.")
    L.append('Prix milieu, hors frais et hors demi-fourchette. Information privée, aucun conseil.')
    return '\n'.join(L)


# ════════════════════════════════════════════════════════════════════════════════════════════════ état
def etat_neuf(emp):
    return {'code': CODE, 'gele_le': GELE_LE, 'empreinte': emp, 'debut_juge': DEBUT_JUGE, 'fichier_gel':
            'Tennis_Edge_Lab/registry/gel_h21.json', 'enregistre_jusqu_au': None, 'matchs': {}, 'paliers': {},
            'compteurs': {}, 'editions': []}


def lire_etat(client=None, chemin=None):
    """(état ou None si absent, etag). Lecture au coffre (client) ou dans un fichier local (--etat). Une ERREUR de
    lecture lève : on n'écrase jamais un état qu'on n'a pas pu lire."""
    if chemin:
        if not os.path.exists(chemin):
            return None, None
        with open(chemin, encoding='utf-8') as f:
            return json.load(f), None
    got = client.get_with_etag(CLE_ETAT)
    if got is None:
        return None, None
    return json.loads(got[0]), got[1]


def ecrire_etat(etat, client=None, chemin=None, etag=None):
    data = json.dumps(etat, ensure_ascii=False, sort_keys=True, indent=1).encode('utf-8')
    if chemin:
        with open(chemin, 'wb') as f:
            f.write(data)
        return True
    if etag:
        client.put(CLE_ETAT, data, if_match=etag, content_type='application/json')
    else:
        client.put(CLE_ETAT, data, create_only=True, content_type='application/json')
    return True


# ════════════════════════════════════════════════════════════════════════════════════════════════ lecture
def fichiers_fenetre(fichiers, jour_min):
    """Partitions dont la date du nom est ≥ jour_min (AAAA-MM-JJ) ; une partition sans date est gardée."""
    out = []
    for p in fichiers:
        m = _DATE_NOM.search(os.path.basename(p))
        if m is None or m.group(1) >= jour_min:
            out.append(p)
    return out


def lignes_fenetre(lignes, jour_min, jour_max):
    """Courbes dont le début prévu tombe dans [jour_min ; jour_max] (filtre sur le texte, avant tout décodage)."""
    for line in lignes:
        m = _DATE_CT.search(line)
        if m is None or jour_min <= m.group(1) <= jour_max:
            yield line


def charger(racine, jour_min_parts, jour_min_ct, jour_max_ct):
    """Mêmes lecteurs que l'étude complète, sur la seule fenêtre utile. → (séries Polymarket, séries Kalshi, courbes)."""
    import oddspapi_v5 as ov
    pc = E.pc
    f_pm = fichiers_fenetre(ov.load_partitions(pc.PM_GLOB), jour_min_parts)
    f_kx = fichiers_fenetre(ov.load_partitions(pc.KX_GLOB), jour_min_parts)
    print(f'partitions relues : {len(f_pm)} + {len(f_kx)}')
    if not f_pm:
        return {}, {}, {}
    kuids = E.uids_kalshi(f_pm) | E.uids_kalshi(f_kx)
    pin, _st, _tous = E.charger_pinnacle(lignes_fenetre(E.lignes_courbes(racine), jour_min_ct, jour_max_ct),
                                         garder=E.garde_pour(kuids))
    series_pm, _ = E.charger_releves(f_pm, E.Apparieur(pin), source='polymarket')
    series_kx, _ = E.charger_releves(f_kx, E.Apparieur(pin), source='kalshi') if f_kx else ({}, None)
    print(f'courbes : {len(pin)} · séries : {len(series_pm)} + {len(series_kx)}')
    return series_pm, series_kx, pin


def _jour(t, decalage=0):
    return (E._EPOCH + dt.timedelta(seconds=t) + dt.timedelta(days=decalage)).strftime('%Y-%m-%d')


# ════════════════════════════════════════════════════════════════════════════════════════════════ main
def main(argv=None):
    ap = argparse.ArgumentParser(description=f'Suivi privé de l’hypothèse gelée {CODE}')
    ap.add_argument('--racine', default='.')
    ap.add_argument('--sortie', default='/tmp/h21')
    ap.add_argument('--coffre', action='store_true', help='état au coffre R2 privé (prive/etudes/)')
    ap.add_argument('--etat', default=None, help='état dans un fichier local (sans coffre : essais et tests)')
    ap.add_argument('--maintenant', default=None, help='AAAA-MM-JJTHH:MM:SS UTC (défaut : maintenant)')
    ap.add_argument('--date', default=None, help='JJ/MM/AAAA (défaut : aujourd’hui à Paris)')
    a = ap.parse_args(argv)
    regle, emp = lire_gel()
    racine, sortie = os.path.abspath(a.racine), os.path.abspath(a.sortie)
    etat_local = os.path.abspath(a.etat) if a.etat else None
    maintenant = ts(a.maintenant) if a.maintenant else ts(dt.datetime.now(dt.timezone.utc).isoformat())
    if a.date:
        date_edition = a.date
    else:
        try:
            from zoneinfo import ZoneInfo
            date_edition = E.date_fr(dt.datetime.now(ZoneInfo('Europe/Paris')))
        except Exception:  # noqa: BLE001
            date_edition = E.date_fr(dt.datetime.now(dt.timezone.utc))
    client = None
    if not etat_local:
        if a.coffre:
            try:
                import r2_io
                client = r2_io.client(quiet=True)
            except Exception:  # noqa: BLE001
                client = None
        if client is None:
            print('::warning::coffre R2 absent : suivi non enregistré (rien de publié).')
            return 0
    etat, etag = lire_etat(client, etat_local)           # une erreur de lecture lève : rien n'est écrasé
    if etat is None:
        etat = etat_neuf(emp)
    if etat.get('empreinte') != emp:
        raise SystemExit(f'état {CODE} écrit sous une autre empreinte : aucun calcul.')
    debut = ts(DEBUT_JUGE)
    coupure = maintenant - MARGE_H * 3600.0
    depuis = ts(etat['enregistre_jusqu_au']) if etat.get('enregistre_jusqu_au') else None
    os.makedirs(sortie, exist_ok=True)
    cpt = {}
    if coupure < debut or (depuis is not None and coupure <= depuis):
        print('aucun match à enregistrer pour l’instant (0)')
        neufs = {}
    else:
        base = max(debut, depuis or debut)
        os.chdir(racine)                         # lecteurs centraux (oddspapi_v5) : parts/ en relatif
        E.progres(1, 'lecture de la fenêtre')
        series_pm, series_kx, pin = charger(racine, _jour(base, -FENETRE_JOURS), _jour(base, -1), _jour(coupure, 1))
        E.progres(2, 'mesures gelées')
        neufs, cpt = suivre(series_pm, series_kx, pin, debut, coupure, deja=etat['matchs'], depuis=depuis)
        etat['matchs'].update(neufs)
        etat['enregistre_jusqu_au'] = iso(coupure)
        for k, v in cpt.items():
            etat['compteurs'][k] = etat['compteurs'].get(k, 0) + v
    nouveaux = paliers_atteints(etat, date_edition)
    stats = statistiques(etat['matchs'])
    etat['derniere_edition'] = {'date': date_edition, 'statistiques': stats}
    etat['editions'] = (etat.get('editions') or [])[-103:] + [
        {'date': date_edition, 'n_tranche': stats['n_tranche'], 'n_declenches': stats['n_declenches'],
         'verdict': stats['verdict']['code'], 'nouveaux': len(neufs)}]
    etat['mis_a_jour_le'] = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None).isoformat(timespec='seconds')
    try:
        ecrire_etat(etat, client, etat_local, etag)
    except Exception as e:  # noqa: BLE001 — état concurrent ou coffre indisponible : rien d'écrasé
        print(f'::warning::état du suivi non enregistré ({type(e).__name__})')
        return 1
    with open(os.path.join(sortie, RESUME), 'w', encoding='utf-8') as f:
        f.write(resume_telegram(stats, etat, date_edition, nouveaux, cpt.get('examines', 0)) + '\n')
    # Journal : des nombres seulement
    print(f"bilan : {len(neufs)} nouveau(x) · {stats['n_tranche']} dans la tranche · {stats['n_declenches']} "
          f"déclenché(s) · {len(etat['paliers'])} palier(s) · {sum(cpt.values()) if cpt else 0} examen(s)")
    return 0


if __name__ == '__main__':
    sys.exit(main())
