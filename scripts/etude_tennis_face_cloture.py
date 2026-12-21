#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""scripts/etude_tennis_face_cloture.py — paquet 1108 (21/12/2026). LE TENNIS FACE AUX COTES DE CLÔTURE (ÉTUDE PRIVÉE).

1108 (21/12/2026, Lucas : « le tennis face aux cotes de clôture », sur la saison complète, comme la série foot 1103) :
la même mesure que foot/etude_face_a_face_plus25_foot.py --serie (Brier, log loss, IC95 bootstrap apparié par match,
calibration, verdict automatique « au niveau / meilleur / en dessous »), pour l'algo TENNIS. RÉSULTAT PRIVÉ : la
comparaison avec les cotes de clôture ne va JAMAIS sur le site public ni dans le journal public. L'algo reste
indépendant des cotes : elles ne servent ici qu'à mesurer, après coup ; aucune n'entre dans un calcul de l'algo.

CE QUI EXISTAIT DÉJÀ (on ne le refait pas, on le complète) :
  simulateur/etude_algo_sous_pinnacle.py (607) : Elo de production contre la clôture tennis-data, sélection Victoire ;
  simulateur/etude_ecart_cloture.py / etude_ecart_pinnacle.py (04/11) : loupes des désaccords, en log loss ;
  simulateur/etude_algo_cloture.py (06/11) : l'algo ajoute-t-il de l'information à la clôture (β) ;
  simulateur/suivi_desaccords_pinnacle.py, roi_algo.py, top30_cotes.py, algo_branche.py (1006) : suivis privés.
  Aucun ne donnait le face-à-face complet « Brier algo − clôture, IC95 apparié, verdict » par circuit, sur deux
  échantillons séparés (figé / rejoué). C'est l'objet de ce script ; il réutilise leurs briques (relier par les noms,
  dernier relevé AVANT le début, matchs_juges de top30_cotes, boucle Elo de 607).

RÈGLE ÉCRITE AVANT DE LANCER (21/12/2026) — elle ne change plus :
  Circuits : ATP, WTA, Challenger (CH), chacun jugé À PART (une ligne « 3 circuits » pour information seulement).
    ITF EXCLU partout (jamais de pronostic ITF ; une ligne ITF lue par erreur est écartée et comptée).
  Échantillons, JAMAIS mélangés, chacun nommé dans le rapport :
    (a) « figes » — PRÉVISIONS FIGÉES réellement publiées avant le match : le % affiché au PREMIER pronostic
        (Tennis_Edge_Lab/live/pronostics_resultats.json, champ p_affiche, horodaté pronostique_le), seulement si
        pronostique_le < début du match ; matchs jugés sans abandon ni forfait, doublons de graphie retirés
        (top30_cotes.matchs_juges). Prospectif : le plus honnête.
    (a') « figes_dernier », POUR INFORMATION (n'entre pas dans la conclusion) : les mêmes matchs, avec le DERNIER %
        affiché avant le début (champ dernier, horodaté dernier_passage < début) ; il dit ce que coûte l'écart de
        temps entre le premier pronostic et la clôture.
    (b) « rejeu » — REJEU SANS FUITE : les pronostics hors échantillon de l'entraînement progressif
        (simulateur/pronostics_hors_echantillon.jsonl.gz, p_algo : mélange Elo + simulation dont les poids ne sont
        appris que sur les semaines d'AVANT ; Elo d'avant le match), noms, tour et importance lus dans les feuilles
        (feuilles/*.jsonl.gz, même id) ; abandons, forfaits et disqualifications écartés.
    (c) « rejeu_archive » — seulement avec --archive (Sackmann, sur GitHub) : l'Elo de production rejoué match après
        match sur l'archive (boucle de l'étude 607 : prédiction puis mise à jour, ≈ 78 % du mélange affiché), ATP et
        WTA, saisons 2025 et 2026, contre la clôture tennis-data (historique/tennis_data.csv.gz, PSW/PSL).
  Clôture : celle du book sharp (Pinnacle), marge retirée de deux façons à deux issues : proportionnelle
    (1/cote divisé par la somme) et Shin (1993). Pour (a) et (b) : dernier prix AVANT le début, d'abord la courbe
    complète clv_history/ (fetch_clv), sinon la capture closing_lines (cliché fiable T-3…T-25, sinon dernier relevé
    avant le début). Aucun relevé postérieur au début n'est lu. Match relié par le jour (± 1) et les deux noms
    (clés elo.cle, translittération de top30_cotes).
  Mesures, par échantillon × saison × circuit, puis par surface, tranche du favori (de l'algo et de la clôture),
    tour et importance : Brier et log loss de l'algo, de la clôture proportionnelle et Shin ; écarts algo − clôture
    (Brier prop, Brier Shin, log loss prop) et écart de réussite avec IC95 par bootstrap APPARIÉ par match (2 000
    tirages, graine 1108, percentiles 2,5 / 97,5) ; calibration par tranches de 10 points du favori (n, prévu,
    observé ; écart moyen pondéré en points) ; réussite = le favori désigné gagne (égalité à 50 % : un demi).
  Verdict AUTOMATIQUE (règle 1103) sur l'écart de Brier algo − clôture proportionnelle : IC95 entièrement < 0 →
    « meilleur que les cotes de clôture » ; entièrement > 0 → « en dessous des cotes de clôture » ; sinon « au niveau
    des cotes de clôture ». Une case de moins de 30 matchs : « trop peu de matchs (n < 30) », rien n'est conclu.
  Sorties PRIVÉES : JSON + texte + images dans --sortie (HORS du dépôt), au coffre R2 avec --coffre
    (prive/etudes/tennis_face_cloture/…), résumé pour le Telegram privé (resume.txt, legende.txt). Images : jamais de
    nom de book (« Cotes de clôture (sans marge) »), « Aucun conseil de pari ». Journal public : des nombres seulement
    (lancer par scripts/discret.py). Aucun export de données en masse : seuls des agrégats sortent.

Usage : python scripts/etude_tennis_face_cloture.py --racine . --sortie DOSSIER [--archive /tmp/sackmann]
        [--images DOSSIER] [--coffre] [--afficher]
"""
from __future__ import annotations

import datetime as dt
import glob
import gzip
import json
import math
import os
import random
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
SIMU = os.path.join(RACINE, 'simulateur')
for _p in (ICI, SIMU):
    if _p not in sys.path:
        sys.path.insert(0, _p)

PAQUET = 1108
N_BOOT = 2000
GRAINE = 1108
N_MIN = 30
EPS = 1e-12
CIRCUITS = ('ATP', 'WTA', 'CH')
TOUS = '3 circuits'
ECHANTILLONS = ('figes', 'figes_dernier', 'rejeu', 'rejeu_archive')
NOMS_ECH = {'figes': "(a) prévisions FIGÉES publiées avant le match (prospectif)",
            'figes_dernier': "(a') pour information : DERNIER % figé avant le début (mêmes matchs que (a))",
            'rejeu': "(b) REJEU sans fuite (entraînement progressif hors échantillon)",
            'rejeu_archive': "(c) REJEU archive (Elo de production, clôture tennis-data)"}
NOMS_CIRCUIT = {'ATP': 'ATP', 'WTA': 'WTA', 'CH': 'Challenger', TOUS: '3 circuits'}
DEPUIS_ARCHIVE = dt.date(2025, 1, 1)
SAISONS_ARCHIVE = ('2025', '2026')
PREFIXE_COFFRE = 'prive/etudes/tennis_face_cloture/'
VERDICTS = {'meilleur': 'meilleur que les cotes de clôture', 'niveau': 'au niveau des cotes de clôture',
            'dessous': 'en dessous des cotes de clôture', 'insuffisant': 'trop peu de matchs (n < 30)'}
AXES = ('surface', 'tranche_algo', 'tranche_cloture', 'tour', 'importance')
NOMS_AXES = {'surface': 'surface', 'tranche_algo': "tranche du favori de l'algo",
             'tranche_cloture': 'tranche du favori de la clôture', 'tour': 'tour', 'importance': 'importance'}
STATUTS_EXCLUS = ('retired', 'walkover', 'defaulted', 'abandon', 'forfait')


# ───────────────────────────────────────────────────────────────────────── retrait de la marge (deux issues)
def cote(v):
    """Une cote décimale lisible (> 1), sinon None."""
    try:
        x = float(str(v).strip().replace(',', '.'))
    except (TypeError, ValueError):
        return None
    return x if 1.0 < x < 1000 and math.isfinite(x) else None


def sans_marge_prop(c1: float, c2: float) -> float:
    """1108 : probabilité juste de l'issue 1 — marge retirée en proportion (1/cote divisé par la somme)."""
    a, b = 1 / c1, 1 / c2
    return a / (a + b)


def sans_marge_shin(c1: float, c2: float) -> tuple[float, float]:
    """1108 : Shin (1993) à deux issues, même formule et même dichotomie que la série foot 1103 ; rend (p1, z).
    p_i = (√(z² + 4(1 − z)·q_i²/S) − z) / (2(1 − z)), q_i = 1/cote, S = Σ q_i, z tel que Σ p_i = 1.
    Sans marge (S ≤ 1) : retombe sur la proportionnelle (z = 0)."""
    q = (1 / c1, 1 / c2)
    s = q[0] + q[1]
    if s <= 1.0:
        return q[0] / s, 0.0

    def probas(z):
        return [(math.sqrt(z * z + 4 * (1 - z) * x * x / s) - z) / (2 * (1 - z)) for x in q]

    lo, hi = 0.0, 0.999
    for _ in range(200):
        mi = (lo + hi) / 2
        if sum(probas(mi)) > 1:
            lo = mi
        else:
            hi = mi
    z = (lo + hi) / 2
    p = probas(z)
    return p[0] / (p[0] + p[1]), z


# ───────────────────────────────────────────────────────────────────────── mesures
def _borne(p):
    return min(max(float(p), EPS), 1 - EPS)


def brier(p, y) -> float:
    return sum((a - b) ** 2 for a, b in zip(p, y)) / len(p) if p else float('nan')


def log_loss(p, y) -> float:
    return (sum(-math.log(_borne(a)) if b else -math.log(1 - _borne(a)) for a, b in zip(p, y)) / len(p)
            if p else float('nan'))


def reussite_match(p, y) -> float:
    """1 si le favori désigné gagne, 0 sinon, 0,5 à 50 % pile (aucun favori)."""
    if abs(p - 0.5) < 1e-12:
        return 0.5
    return 1.0 if (p > 0.5) == bool(y) else 0.0


def bootstrap_apparie(colonnes: dict, n=N_BOOT, graine=GRAINE) -> dict:
    """1108 : moyenne de chaque écart par match et IC95 par bootstrap APPARIÉ — les MÊMES matchs tirés pour toutes les
    colonnes et les deux sources (graine fixe, percentiles 2,5 / 97,5). numpy s'il est là (rapide), sinon Python pur
    (mêmes règles ; tirages différents d'un moteur à l'autre, résultats identiques à graine et moteur égaux)."""
    noms = list(colonnes)
    m = len(colonnes[noms[0]]) if noms else 0
    if not m:
        return {k: {'diff': None, 'ic95': [None, None], 'n': 0} for k in noms}
    try:
        import numpy as np
        rng = np.random.default_rng(graine)
        idx = rng.integers(0, m, size=(n, m))
        moy = {k: np.asarray(colonnes[k], float)[idx].mean(axis=1) for k in noms}
        pct = {k: (float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5)), float(np.mean(v > 0)))
               for k, v in moy.items()}
    except ImportError:
        rng = random.Random(graine)
        tirs = {k: [] for k in noms}
        rng_idx = range(m)
        for _ in range(n):
            ix = rng.choices(rng_idx, k=m)
            for k in noms:
                c = colonnes[k]
                tirs[k].append(sum(c[i] for i in ix) / m)
        pct = {}
        for k, v in tirs.items():
            v.sort()
            pct[k] = (_percentile(v, 2.5), _percentile(v, 97.5), sum(1 for x in v if x > 0) / len(v))
    return {k: {'diff': round(sum(colonnes[k]) / m, 5), 'ic95': [round(pct[k][0], 5), round(pct[k][1], 5)],
                'part_tirages_positifs': round(pct[k][2], 4), 'n': m} for k in noms}


def _percentile(trie, q):
    """Percentile par interpolation linéaire (même définition que numpy par défaut), liste déjà triée."""
    if not trie:
        return float('nan')
    pos = (len(trie) - 1) * q / 100
    i = int(math.floor(pos))
    j = min(i + 1, len(trie) - 1)
    return trie[i] + (trie[j] - trie[i]) * (pos - i)


def verdict(ic95, n) -> str:
    """1108 : la règle 1103 (écart de Brier algo − clôture, négatif = algo meilleur), plus « insuffisant » sous 30."""
    if n < N_MIN or ic95 is None or ic95[0] is None:
        return 'insuffisant'
    bas, haut = ic95
    if haut < 0:
        return 'meilleur'
    if bas > 0:
        return 'dessous'
    return 'niveau'


def calibration_favori(p, y) -> list:
    """Calibration vue du favori désigné par la source : tranches 50–60 … 90–100 (n, prévu moyen, observé, en %)."""
    t = {}
    for a, b in zip(p, y):
        f, g = (a, b) if a >= 0.5 else (1 - a, 1 - b)
        k = min(int(f * 10), 9)
        v = t.setdefault(k, [0, 0.0, 0.0])
        v[0] += 1
        v[1] += f
        v[2] += g
    return [{'tranche': f"{10 * k}-{10 * k + 10}", 'n': v[0], 'prevu': round(100 * v[1] / v[0], 1),
             'observe': round(100 * v[2] / v[0], 1)} for k, v in sorted(t.items())]


def ecart_calibration(cal) -> float | None:
    """Écart moyen pondéré |prévu − observé| des tranches, en points (comme 1103)."""
    n = sum(t['n'] for t in cal)
    return round(sum(t['n'] * abs(t['prevu'] - t['observe']) for t in cal) / n, 2) if n else None


def tranche(p) -> str:
    """Tranche du favori (50–60, 60–70, 70–80, 80–90, 90–100)."""
    f = max(p, 1 - p)
    k = min(max(int(f * 10), 5), 9)
    return f"{10 * k}-{10 * k + 10} %"


def mesurer(lignes: list, n_boot=N_BOOT, graine=GRAINE) -> dict:
    """1108 : le face-à-face d'une case (mêmes matchs pour l'algo et la clôture)."""
    n = len(lignes)
    if not n:
        return {'n': 0, 'verdict': 'insuffisant'}
    y = [l['y'] for l in lignes]
    pa, pp, ps = [l['p_algo'] for l in lignes], [l['p_prop'] for l in lignes], [l['p_shin'] for l in lignes]
    ra = [reussite_match(a, b) for a, b in zip(pa, y)]
    rc = [reussite_match(a, b) for a, b in zip(pp, y)]
    cols = {'brier_algo_moins_prop': [(a - b) ** 2 - (c - b) ** 2 for a, c, b in zip(pa, pp, y)],
            'brier_algo_moins_shin': [(a - b) ** 2 - (c - b) ** 2 for a, c, b in zip(pa, ps, y)],
            'logloss_algo_moins_prop': [log_loss([a], [b]) - log_loss([c], [b]) for a, c, b in zip(pa, pp, y)],
            'reussite_algo_moins_cloture': [a - c for a, c in zip(ra, rc)]}
    bs = bootstrap_apparie(cols, n_boot, graine) if n >= 2 else {
        k: {'diff': round(sum(v) / n, 5), 'ic95': [None, None], 'n': n} for k, v in cols.items()}
    cal_a, cal_c = calibration_favori(pa, y), calibration_favori(pp, y)
    out = {'n': n, 'taux_home_pct': round(100 * sum(y) / n, 1),
           'brier': {'algo': round(brier(pa, y), 4), 'cloture_prop': round(brier(pp, y), 4),
                     'cloture_shin': round(brier(ps, y), 4)},
           'log_loss': {'algo': round(log_loss(pa, y), 4), 'cloture_prop': round(log_loss(pp, y), 4),
                        'cloture_shin': round(log_loss(ps, y), 4)},
           'ecarts': bs,
           'reussite_pct': {'algo': round(100 * sum(ra) / n, 1), 'cloture': round(100 * sum(rc) / n, 1)},
           'meme_favori_pct': round(100 * sum(1 for a, c in zip(pa, pp) if (a >= 0.5) == (c >= 0.5)) / n, 1),
           'calibration': {'algo': cal_a, 'cloture_prop': cal_c},
           'ecart_calibration_pts': {'algo': ecart_calibration(cal_a), 'cloture_prop': ecart_calibration(cal_c)}}
    out['verdict'] = verdict(bs['brier_algo_moins_prop']['ic95'], n)
    return out


# ───────────────────────────────────────────────────────────────────────── noms et clôtures
def _cle0():
    import elo as E
    import top30_cotes as T
    return lambda nom: E.cle(T.translit(nom or ''))


def _instant(s):
    """Horodatage ISO → datetime UTC conscient (naïf = UTC), ou None."""
    if not s:
        return None
    try:
        t = dt.datetime.fromisoformat(str(s).strip().replace('Z', '+00:00'))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def prix_avant(courbe, debut):
    """1108 : le DERNIER prix de la courbe [[t, cote], …] relevé AU PLUS TARD au début du match (aucun relevé d'après)."""
    t0 = _instant(debut)
    if t0 is None:
        return None
    meilleur = None
    for pt in courbe or []:
        try:
            t, c = _instant(pt[0]), cote(pt[1])
        except (IndexError, TypeError):
            continue
        if t is None or c is None or t > t0:
            continue
        if meilleur is None or t >= meilleur[0]:
            meilleur = (t, c)
    return meilleur


def clotures_clv(racine) -> list:
    """Clôtures de la courbe complète du book sharp (clv_history/ : fetch_clv), dernier prix avant le début."""
    fichiers = sorted(glob.glob(os.path.join(racine, 'clv_history', 'clv_history_*.jsonl')),
                      key=lambda p: _ordre_partition(os.path.basename(p)))
    par_uid = {}
    for p in fichiers:
        try:
            with open(p, encoding='utf-8') as f:
                for l in f:
                    if l.strip():
                        try:
                            r = json.loads(l)
                        except ValueError:
                            continue
                        par_uid[r.get('uid') or id(r)] = r          # le dernier gagnant, comme clv_store
        except OSError:
            continue
    out = []
    for r in par_uid.values():
        debut = r.get('commence_time')
        h, a = prix_avant(r.get('home_curve'), debut), prix_avant(r.get('away_curve'), debut)
        if not (h and a and r.get('home') and r.get('away')):
            continue
        out.append({'jour': str(debut)[:10], 'home': r['home'], 'away': r['away'], 'cote_h': h[1], 'cote_a': a[1],
                    'tournoi': r.get('tournament') or '', 'source': 'clv_history'})
    return out


def _ordre_partition(nom):
    """clv_history_2026-10.jsonl < clv_history_2026-10_2.jsonl < … (ordre d'écriture de clv_store)."""
    base = nom.rsplit('.', 1)[0].replace('clv_history_', '')
    mois, _, k = base.partition('_')
    return (mois, int(k) if k.isdigit() else 1)


def clotures_capture(racine) -> list:
    """Clôtures de la capture (closing_lines : cliché fiable le plus tardif, sinon dernier relevé avant le début)."""
    try:
        import closing_store as CS
        closing = CS.load_all_or(os.path.join(racine, 'closing_lines.json'), {}, max_age_days=None) or {}
    except Exception:  # noqa: BLE001 — sans capture locale, la courbe complète suffit
        closing = {}
    out = []
    for v in closing.values():
        if not (v.get('home') and v.get('away')):
            continue
        c = v.get('closing') or {}
        pt = None
        if c.get('reliable') and c.get('mins_before') is not None and c['mins_before'] >= 0:
            pt = c
        else:
            avant = [x for x in v.get('history') or [] if x.get('mins_before') is not None and x['mins_before'] >= 0]
            pt = avant[-1] if avant else None
        if not pt or not (cote(pt.get('home')) and cote(pt.get('away'))):
            continue
        out.append({'jour': str(v.get('commence_time') or v.get('date') or '')[:10], 'home': v['home'], 'away': v['away'],
                    'cote_h': cote(pt['home']), 'cote_a': cote(pt['away']), 'tournoi': v.get('tournament') or '',
                    'source': 'capture'})
    return out


def index_clotures(*listes, cle=None) -> dict:
    """{(jour, frozenset(clés)): clôture} ; la PREMIÈRE liste a priorité (courbe complète, puis capture)."""
    cle = cle or _cle0()
    idx = {}
    for L in listes:
        for c in L:
            h, a = cle(c['home']), cle(c['away'])
            if not h or not a or h == a or not c.get('jour'):
                continue
            idx.setdefault((c['jour'], frozenset((h, a))), dict(c, cle_h=h))
    return idx


def chercher(idx, jour, home, away, cle):
    """La clôture du même match (jour, veille ou lendemain) orientée vers `home` : (cote home, cote away, source)."""
    h, a = cle(home), cle(away)
    if not h or not a or h == a:
        return None
    try:
        j = dt.date.fromisoformat(str(jour)[:10])
    except ValueError:
        return None
    for d in (j, j - dt.timedelta(days=1), j + dt.timedelta(days=1)):
        c = idx.get((d.isoformat(), frozenset((h, a))))
        if c:
            return (c['cote_h'], c['cote_a'], c['source']) if c['cle_h'] == h else (c['cote_a'], c['cote_h'], c['source'])
    return None


def ligne(ech, jour, circuit, p_home, y, cotes, **extra) -> dict:
    """Une ligne de l'étude : % de l'algo (home), issue, clôture sans marge des deux façons."""
    ch, ca = cotes[0], cotes[1]
    ps, _ = sans_marge_shin(ch, ca)
    out = {'echantillon': ech, 'jour': str(jour)[:10], 'saison': str(jour)[:4], 'circuit': circuit,
           'p_algo': min(max(float(p_home), 0.0), 1.0), 'y': 1 if y else 0, 'p_prop': sans_marge_prop(ch, ca),
           'p_shin': ps, 'marge_pct': round(100 * (1 / ch + 1 / ca - 1), 2)}
    out['tranche_algo'] = tranche(out['p_algo'])
    out['tranche_cloture'] = tranche(out['p_prop'])
    out.update(extra)
    return out


# ───────────────────────────────────────────────────────────────────────── contexte des feuilles
def surface_lisible(brut) -> str:
    t = str(brut or '').lower()
    if 'indoor' in t or 'salle' in t or 'carpet' in t:
        return 'Salle'
    if 'clay' in t or 'terre' in t:
        return 'Terre'
    if 'grass' in t or 'gazon' in t:
        return 'Gazon'
    if 'hard' in t or 'dur' in t:
        return 'Dur'
    return 'inconnue'


TOURS = {'qualification round 1': 'Qualifications', 'qualification round 2': 'Qualifications',
         'qualification round 3': 'Qualifications', 'qualification final': 'Qualifications',
         'qualifications': 'Qualifications', 'round of 128': '1ers tours', 'round of 64': '1ers tours',
         'round of 32': '1ers tours', 'round robin': '1ers tours', 'round of 16': '8es et quarts',
         'quarterfinals': '8es et quarts', 'quarterfinal': '8es et quarts', 'semifinals': 'Demies et finale',
         'semifinal': 'Demies et finale', 'final': 'Demies et finale', '3rd place': 'Demies et finale'}


def tour_lisible(nom) -> str:
    return TOURS.get(str(nom or '').strip().lower(), 'inconnu')


def tour_archive(ordre) -> str:
    """Ordre des tours de l'archive (donnees.ORDRE_TOURS) → même regroupement que les feuilles."""
    try:
        o = int(ordre)
    except (TypeError, ValueError):
        return 'inconnu'
    return 'Qualifications' if o <= 3 else '1ers tours' if o <= 6 else '8es et quarts' if o <= 8 else 'Demies et finale'


def importance(categorie, points) -> str:
    c = str(categorie or '').lower()
    if 'davis' in c or 'billie' in c:
        return 'Équipes'
    if 'wta 125' in c:
        return 'WTA 125'
    if 'challenger' in c:
        return f"Challenger {points}" if points else 'Challenger'
    return {2000: 'Grand Chelem', 1000: '1000', 500: '500', 250: '250'}.get(points, 'inconnue')


def importance_archive(niveau) -> str:
    return {'G': 'Grand Chelem', 'M': '1000', 'PM': '1000', 'A': '250 / 500', 'P': '500', 'I': '250 / 500',
            'F': 'Finales'}.get(str(niveau or ''), 'autre')


def est_itf(*textes) -> bool:
    return any('itf' in str(t or '').lower() for t in textes)


def lire_feuilles(racine) -> list:
    out = []
    for p in sorted(glob.glob(os.path.join(racine, 'feuilles', '*.jsonl.gz'))):
        try:
            with gzip.open(p, 'rt', encoding='utf-8') as f:
                out.extend(json.loads(l) for l in f if l.strip())
        except (OSError, ValueError):
            continue
    return out


def contexte_feuille(r) -> dict:
    return {'surface': surface_lisible(r.get('surface')), 'tour': tour_lisible(r.get('tour')),
            'importance': importance(r.get('categorie'), r.get('points_tournoi'))}


# ───────────────────────────────────────────────────────────────────────── les échantillons
VERSIONS = ('combinaison', 'simulation', 'stats')      # même ordre que simulateur/pronostics_du_jour.py (p_affiche)


def p_dernier(m):
    """(a') : le dernier % affiché avant le début (première version disponible, comme p_affiche) et son horodatage."""
    de = m.get('dernier') or {}
    p = next(((de.get(k) or {}).get('p_home') for k in VERSIONS if (de.get(k) or {}).get('p_home') is not None), None)
    return p, m.get('dernier_passage')


def echantillon_figes(doc, idx, feuilles, cle, version='premier') -> tuple[list, dict]:
    """(a) : le % du PREMIER pronostic publié (p_affiche), figé avant le début, relié à la clôture du même match.
    version='dernier' → (a') : le dernier % figé avant le début (dernier_passage), pour information."""
    nom = 'figes' if version == 'premier' else 'figes_dernier'
    import top30_cotes as T
    J = T.matchs_juges(doc, '2000-01-01')
    par_cle = {}
    for r in feuilles:
        h, a = cle((r.get('home') or {}).get('nom')), cle((r.get('away') or {}).get('nom'))
        if h and a and r.get('jour'):
            par_cle[(r['jour'], frozenset((h, a)))] = r
    # l'ITF est écarté deux fois : par matchs_juges (circuit ITF) puis ici (tournoi ITF) ; compté une fois, sur le fichier
    itf = sum(1 for m in (doc or {}).get('matchs') or [] if m.get('circuit') == 'ITF' or est_itf(m.get('tournoi')))
    cpt = {'pronostics_juges': len(J), 'itf_ecartes': itf, 'hors_circuits': 0, 'fige_apres_debut': 0,
           'sans_cloture': 0, 'retenus': 0}
    out = []
    for m, p, g in J:
        c = m.get('circuit')
        if c == 'ITF' or est_itf(m.get('tournoi')):
            continue
        if c not in CIRCUITS:
            cpt['hors_circuits'] += 1
            continue
        fige_le = m.get('pronostique_le')
        if version != 'premier':
            p, fige_le = p_dernier(m)
            if p is None:
                cpt['sans_dernier'] = cpt.get('sans_dernier', 0) + 1
                continue
        fige, debut = _instant(fige_le), _instant(m.get('debut'))
        if fige is None or debut is None or fige >= debut:
            cpt['fige_apres_debut'] += 1                 # jamais une prévision faite après le début
            continue
        cl = chercher(idx, m.get('debut'), m.get('home'), m.get('away'), cle)
        if not cl:
            cpt['sans_cloture'] += 1
            continue
        jour = str(m.get('debut'))[:10]
        ctx = {'surface': surface_lisible(m.get('surface')), 'tour': 'inconnu', 'importance': 'inconnue'}
        h, a = cle(m.get('home')), cle(m.get('away'))
        for d in (0, -1, 1):
            r = par_cle.get(((dt.date.fromisoformat(jour) + dt.timedelta(days=d)).isoformat(), frozenset((h, a))))
            if r:
                ctx = contexte_feuille(r)
                break
        out.append(ligne(nom, jour, c, p, g == 'home', cl[:2], source_cloture=cl[2],
                         avance_h=round((debut - fige).total_seconds() / 3600, 1), **ctx))
    cpt['retenus'] = len(out)
    return out, cpt


def lire_hors_echantillon(racine) -> list:
    p = os.path.join(racine, 'simulateur', 'pronostics_hors_echantillon.jsonl.gz')
    try:
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            return [json.loads(l) for l in f if l.strip()]
    except (OSError, ValueError):
        return []


def echantillon_rejeu(pronos, idx, feuilles, cle) -> tuple[list, dict]:
    """(b) : pronostics hors échantillon (p_algo, vu de home) reliés aux feuilles (même id) puis à la clôture."""
    par_id = {r.get('id'): r for r in feuilles if r.get('id') is not None}
    cpt = {'pronostics': len(pronos), 'sans_p_algo': 0, 'sans_feuille': 0, 'itf_ecartes': 0, 'hors_circuits': 0,
           'abandons': 0, 'sans_cloture': 0, 'retenus': 0}
    out = []
    for x in pronos:
        if x.get('p_algo') is None or x.get('gagnant') not in ('home', 'away'):
            cpt['sans_p_algo'] += 1
            continue
        r = par_id.get(x.get('id'))
        if not r:
            cpt['sans_feuille'] += 1
            continue
        c = x.get('circuit')
        if c == 'ITF' or est_itf(r.get('categorie'), r.get('tournoi')):
            cpt['itf_ecartes'] += 1
            continue
        if c not in CIRCUITS:
            cpt['hors_circuits'] += 1
            continue
        if str((r.get('statut') or {}).get('texte') or '').lower() in STATUTS_EXCLUS:
            cpt['abandons'] += 1
            continue
        home, away = (r.get('home') or {}).get('nom'), (r.get('away') or {}).get('nom')
        jour = str(x.get('jour') or r.get('jour'))[:10]
        cl = chercher(idx, jour, home, away, cle)
        if not cl:
            cpt['sans_cloture'] += 1
            continue
        out.append(ligne('rejeu', jour, c, x['p_algo'], x['gagnant'] == 'home', cl[:2], source_cloture=cl[2],
                         **contexte_feuille(r)))
    cpt['retenus'] = len(out)
    return out, cpt


def echantillon_archive(archive, racine) -> tuple[list, dict]:
    """(c) : l'Elo de production rejoué sur l'archive (boucle de l'étude 607 : prédiction AVANT la mise à jour du
    match), ATP et WTA depuis 2025, relié à la clôture tennis-data. Orientation neutre : « home » = le joueur dont la clé
    vient en premier dans l'ordre alphabétique (jamais le vainqueur)."""
    import backtest_pronostic as BP
    import donnees as DN
    import elo as E
    import etude_depart_itf as ED
    M, _ = ED.matchs(archive, racine)
    td = DN.charger_td(os.path.join(racine, 'historique', 'tennis_data.csv.gz'), DEPUIS_ARCHIVE.isoformat())
    pin = {id(m): t for t, m in DN.joindre(td, M)}
    el, bas = E.de_production(racine)
    cpt = {'matchs_tennis_data': len(td), 'relies_archive': len(pin), 'abandons': 0, 'retenus': 0}
    out = []
    for m in M:
        g, p = E.cle(m.get('nom_g')), E.cle(m.get('nom_p'))
        if not g or not p or g == p:
            continue
        c, s = m['circuit'], m.get('surface')
        if bas and c in BP.BAS:
            el.presenter(g, E.depart_du_niveau(c, bas))
            el.presenter(p, E.depart_du_niveau(c, bas))
        t = pin.get(id(m))
        if t is not None and c in ('ATP', 'WTA') and m.get('niveau') != 'D':
            if m.get('abandon'):
                cpt['abandons'] += 1
            else:
                pe = el.proba(g, p, s)                      # AVANT la mise à jour de ce match
                gagnant_home = g < p
                ph = pe if gagnant_home else 1 - pe
                cotes = (t['psw'], t['psl']) if gagnant_home else (t['psl'], t['psw'])
                out.append(ligne('rejeu_archive', t['date'].isoformat(), c, ph, gagnant_home, cotes,
                                 source_cloture='tennis_data', surface=surface_lisible(s),
                                 tour=tour_archive(m.get('tour')), importance=importance_archive(m.get('niveau'))))
        el.maj(g, p, s, m.get('niveau') == 'G', E.part_jeux(m['sets']) if m.get('complet') and m.get('sets') else None)
    cpt['retenus'] = len(out)
    return out, cpt


# ───────────────────────────────────────────────────────────────────────── l'étude
def _case(ech, saison, circuit, axe, valeur, L, n_boot, graine) -> dict:
    r = {'echantillon': ech, 'saison': saison, 'circuit': circuit, 'axe': axe, 'case': valeur}
    r.update(mesurer(L, n_boot, graine))
    return r


def etudier(echantillons: dict, n_boot=N_BOOT, graine=GRAINE) -> dict:
    """{nom: lignes} → le rapport : cases globales (saison × circuit) puis par axe (toutes saisons, et chaque saison
    quand il y en a plusieurs). Chaque échantillon est mesuré SEUL (jamais de mélange entre (a), (b) et (c))."""
    doc = {'paquet': PAQUET, 'date': dt.date.today().isoformat(), 'graine': graine, 'tirages': n_boot,
           'n_min': N_MIN, 'regle_verdict': "IC95 de l'écart de Brier algo − clôture proportionnelle : < 0 meilleur, "
                                             "> 0 en dessous, sinon au niveau ; n < 30 : trop peu de matchs",
           'echantillons': {}, 'cases': []}
    for ech, L in echantillons.items():
        L = [l for l in L if l.get('echantillon') == ech and l.get('circuit') in CIRCUITS]
        saisons = sorted({l['saison'] for l in L})
        sources = {}
        for l in L:
            sources[l.get('source_cloture')] = sources.get(l.get('source_cloture'), 0) + 1
        doc['echantillons'][ech] = {'nom': NOMS_ECH.get(ech, ech), 'n': len(L), 'saisons': saisons,
                                    'sources_cloture': sources,
                                    'periode': [min(l['jour'] for l in L), max(l['jour'] for l in L)] if L else None,
                                    'par_circuit': {c: sum(1 for l in L if l['circuit'] == c) for c in CIRCUITS}}
        lots = [('toutes', L)] + ([(s, [l for l in L if l['saison'] == s]) for s in saisons] if len(saisons) > 1 else [])
        for saison, LS in lots:
            for c in CIRCUITS + (TOUS,):
                LC = LS if c == TOUS else [l for l in LS if l['circuit'] == c]
                doc['cases'].append(_case(ech, saison, c, 'global', 'tous', LC, n_boot, graine))
                if c == TOUS:
                    continue
                for axe in AXES:
                    for v in sorted({l.get(axe) or 'inconnu' for l in LC}):
                        LV = [l for l in LC if (l.get(axe) or 'inconnu') == v]
                        doc['cases'].append(_case(ech, saison, c, axe, v, LV, n_boot, graine))
    return doc


def case(doc, ech, circuit, saison='toutes', axe='global', valeur='tous'):
    for r in doc['cases']:
        if (r['echantillon'], r['circuit'], r['saison'], r['axe'], r['case']) == (ech, circuit, saison, axe, valeur):
            return r
    return None


def _f(v, nd=4, signe=False):
    if v is None:
        return '—'
    t = f"{v:+.{nd}f}" if signe else f"{v:.{nd}f}"
    return t.replace('.', ',').replace('-', '−')


def _ligne_case(r, libelle) -> str:
    if not r or not r.get('n'):
        return f"  {libelle} : aucun match"
    e = r['ecarts']['brier_algo_moins_prop']
    ll = r['ecarts']['logloss_algo_moins_prop']
    ru = r['ecarts']['reussite_algo_moins_cloture']
    return (f"  {libelle} ({r['n']}) : Brier algo {_f(r['brier']['algo'])} / clôture {_f(r['brier']['cloture_prop'])}"
            f" (Shin {_f(r['brier']['cloture_shin'])}) · écart {_f(e['diff'], 4, True)} [{_f(e['ic95'][0], 4, True)} ; "
            f"{_f(e['ic95'][1], 4, True)}] · log loss {_f(r['log_loss']['algo'])} / {_f(r['log_loss']['cloture_prop'])} "
            f"(écart {_f(ll['diff'], 4, True)} [{_f(ll['ic95'][0], 4, True)} ; {_f(ll['ic95'][1], 4, True)}]) · réussite "
            f"{_f(r['reussite_pct']['algo'], 1)} % / {_f(r['reussite_pct']['cloture'], 1)} % (écart "
            f"{_f(100 * ru['diff'] if ru['diff'] is not None else None, 1, True)} pts) · calibration "
            f"{_f(r['ecart_calibration_pts']['algo'], 1)} / {_f(r['ecart_calibration_pts']['cloture_prop'], 1)} pts → "
            f"{VERDICTS[r['verdict']]}")


def texte(doc, comptes=None) -> str:
    """Le rapport PRIVÉ complet (texte). Contient des comparaisons aux cotes de clôture : coffre et Telegram privés."""
    L = [f"LE TENNIS FACE AUX COTES DE CLÔTURE — paquet {PAQUET}, calcul du {doc['date']} (PRIVÉ)",
         "Clôture du book sharp, marge retirée (proportionnelle ; Shin entre parenthèses). Écart = algo − clôture "
         "(négatif = algo meilleur), IC95 bootstrap apparié par match (2 000 tirages, graine 1108).",
         f"Verdict : {doc['regle_verdict']}.", ""]
    for ech, info in doc['echantillons'].items():
        L.append(f"{info['nom']} — {info['n']} matchs"
                 + (f", du {info['periode'][0]} au {info['periode'][1]}" if info['periode'] else '')
                 + f" ; clôtures : {', '.join(f'{k} {v}' for k, v in sorted(info['sources_cloture'].items()))}")
        if comptes and ech in comptes:
            L.append("  comptes : " + ', '.join(f"{k} {v}" for k, v in comptes[ech].items()))
        for s in ['toutes'] + (info['saisons'] if len(info['saisons']) > 1 else []):
            L.append(f" saison {s if s != 'toutes' else 'complète (toutes les saisons disponibles)'}")
            for c in CIRCUITS + (TOUS,):
                L.append(_ligne_case(case(doc, ech, c, s), NOMS_CIRCUIT[c]))
        for c in CIRCUITS:
            if not (case(doc, ech, c) or {}).get('n'):
                continue
            L.append(f" détail {NOMS_CIRCUIT[c]} (toutes saisons)")
            for axe in AXES:
                for r in doc['cases']:
                    if r['echantillon'] == ech and r['circuit'] == c and r['saison'] == 'toutes' and r['axe'] == axe:
                        L.append(_ligne_case(r, f"{NOMS_AXES[axe]} {r['case']}"))
        petites = [r for r in doc['cases'] if r['echantillon'] == ech and r['axe'] == 'global' and r['circuit'] in CIRCUITS
                   and r['saison'] == 'toutes' and r['n'] < N_MIN]
        if petites:
            L.append("  ⚠ trop peu de matchs (n < 30) : " + ', '.join(f"{NOMS_CIRCUIT[r['circuit']]} ({r['n']})"
                                                                     for r in petites))
        L.append("")
    L.append("Lecture : la clôture est le prix le plus informé ; parier à la clôture donne une CLV nulle par construction. "
             "Ce face-à-face mesure la précision, il ne valide aucun pari. Aucun conseil de pari.")
    return '\n'.join(L) + '\n'


def resume_telegram(doc) -> str:
    """Le résumé court du Telegram PRIVÉ : une ligne par échantillon × circuit."""
    L = [f"<b>🎾 Le tennis face aux cotes de clôture (privé, paquet {PAQUET})</b>",
         "Brier algo / clôture sans marge · écart [IC95 apparié] → verdict"]
    for ech, info in doc['echantillons'].items():
        L.append(f"\n<b>{info['nom']}</b> — {info['n']} matchs")
        for c in CIRCUITS:
            r = case(doc, ech, c)
            if not r or not r.get('n'):
                L.append(f"{NOMS_CIRCUIT[c]} : aucun match")
                continue
            e = r['ecarts']['brier_algo_moins_prop']
            L.append(f"{NOMS_CIRCUIT[c]} ({r['n']}) : {_f(r['brier']['algo'])} / {_f(r['brier']['cloture_prop'])} · "
                     f"{_f(e['diff'], 4, True)} [{_f(e['ic95'][0], 4, True)} ; {_f(e['ic95'][1], 4, True)}] → "
                     f"{VERDICTS[r['verdict']]}")
    L.append("\nAucun conseil de pari. Détail complet et images au coffre privé.")
    return '\n'.join(L)


def resume_journal(doc, comptes) -> list:
    """Ce que le journal PUBLIC peut afficher : des nombres de matchs, rien d'autre (ni cote, ni écart, ni verdict)."""
    L = []
    for ech, info in doc['echantillons'].items():
        L.append(f"{ech} : {info['n']} matchs (" + ', '.join(f"{c} {info['par_circuit'][c]}" for c in CIRCUITS) + ")")
    for ech, cp in (comptes or {}).items():
        L.append(f"{ech} comptes : " + ', '.join(f"{v}" for v in cp.values()))
    return L


# ───────────────────────────────────────────────────────────────────────── images (style 1103, matplotlib)
FOND, PANNEAU, TXT, SUB, GRILLE = "#191919", "#222222", "#f2f2f2", "#a6a6a6", "#3a3a3a"
C_ALGO, C_DESSOUS, C_CLOT = "#338ced", "#e8704a", "#9a9a9a"
NOM_CLOT = "Cotes de clôture (sans marge)"


def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager as fm
    for f in fm.findSystemFonts():
        if "Inter" in os.path.basename(f) and "Display" not in os.path.basename(f):
            try:
                fm.fontManager.addfont(f)
            except Exception:  # noqa: BLE001
                pass
    noms = {f.name for f in fm.fontManager.ttflist}
    plt.rcParams["font.family"] = "Inter" if "Inter" in noms else "DejaVu Sans"
    return matplotlib, plt


def _ajuste(fig, x, y, s, taille, largeur=0.88, **kw):
    t = fig.text(x, y, s, fontsize=taille, **kw)
    rd = fig.canvas.get_renderer()
    while t.get_window_extent(rd).width > largeur * fig.bbox.width and taille > 8:
        taille -= 0.5
        t.set_fontsize(taille)
    return t


def _date_fr(iso) -> str:
    """2026-10-22 → 22/10/2026 (dates à la française sur les images)."""
    try:
        return dt.date.fromisoformat(str(iso)[:10]).strftime('%d/%m/%Y')
    except ValueError:
        return str(iso or '')


def titre_image(nom_ech, verdicts) -> str:
    """Titre honnête et automatique (comme 1103) : le verdict commun s'il n'y en a qu'un, sinon neutre."""
    v = [x for x in verdicts if x != 'insuffisant']
    if v and len(v) == len(verdicts) and all(x == v[0] for x in v):
        return f"Tennis, {nom_ech} : l'algo {VERDICTS[v[0]]}"
    return f"Tennis, {nom_ech} : l'algo face aux cotes de clôture"


def image_echantillon(doc, ech, chemin, date_calcul) -> str:
    """1108 : une image 1080 × 1080 par échantillon — Brier algo / clôture par circuit, puis écart et IC95."""
    matplotlib, plt = _plt()
    from matplotlib.patches import FancyBboxPatch
    court = {'figes': 'prévisions figées', 'figes_dernier': 'dernier % figé', 'rejeu': 'rejeu sans fuite',
             'rejeu_archive': 'rejeu archive'}[ech]
    rows = [case(doc, ech, c) for c in CIRCUITS]
    rows = [r for r in rows if r and r.get('n')]
    fig = plt.figure(figsize=(10.8, 10.8), dpi=100, facecolor=FOND)
    _ajuste(fig, 0.06, 0.945, titre_image(court, [r['verdict'] for r in rows]), 27, color=TXT, weight="bold")
    info = doc['echantillons'][ech]
    per = [_date_fr(x) for x in (info['periode'] or ['', ''])]
    _ajuste(fig, 0.06, 0.905, f"Du {per[0]} au {per[1]} · erreur de prévision (Brier, plus bas = meilleur)", 15,
            color=SUB)
    for (y0, y1) in ((0.50, 0.875), (0.10, 0.475)):
        fig.patches.append(FancyBboxPatch((0.04, y0), 0.92, y1 - y0, boxstyle="round,pad=0,rounding_size=0.012",
                                          transform=fig.transFigure, facecolor=PANNEAU, edgecolor="none", zorder=-10))
    _ajuste(fig, 0.07, 0.835, "Brier par circuit (mêmes matchs pour les deux)", 19, color=TXT, weight="bold")
    ax = fig.add_axes([0.07, 0.535, 0.86, 0.27], facecolor=PANNEAU)
    if rows:
        ys = list(range(len(rows)))[::-1]
        va = [r['brier']['algo'] for r in rows]
        vc = [r['brier']['cloture_prop'] for r in rows]
        lo = math.floor((min(va + vc) - 0.02) * 100) / 100
        hi = max(va + vc) + 0.03
        ax.set_xlim(lo, hi)
        ax.barh([y + 0.18 for y in ys], va, height=0.32, color=C_ALGO, label="Game Set Algo")
        ax.barh([y - 0.18 for y in ys], vc, height=0.32, color=C_CLOT, label=NOM_CLOT)
        for y, r, a, c in zip(ys, rows, va, vc):
            ax.text(lo + 0.002, y + 0.45, f"{NOMS_CIRCUIT[r['circuit']]} ({r['n']} matchs)", color=TXT, fontsize=13)
            ax.text(a + 0.002, y + 0.18, _f(a), color=TXT, fontsize=13, va="center", weight="bold")
            ax.text(c + 0.002, y - 0.18, _f(c), color=TXT, fontsize=13, va="center")
        ax.set_ylim(-0.6, len(rows) - 0.2)
        fig.legend(*ax.get_legend_handles_labels(), loc="upper right", bbox_to_anchor=(0.95, 0.868), frameon=False,
                   labelcolor=TXT, fontsize=11)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, p: _f(v, 2)))
    ax.set_yticks([])
    ax.tick_params(axis="x", colors=SUB, labelsize=11)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.grid(axis="x", color=GRILLE, lw=0.6)
    ax.set_axisbelow(True)
    _ajuste(fig, 0.07, 0.435, "Écart algo − clôture, intervalle à 95 %", 19, color=TXT, weight="bold")
    ax2 = fig.add_axes([0.30, 0.17, 0.48, 0.23], facecolor=PANNEAU)
    couleur = {'meilleur': C_ALGO, 'niveau': TXT, 'dessous': C_DESSOUS, 'insuffisant': SUB}
    courts = {'meilleur': 'meilleur', 'niveau': 'au niveau', 'dessous': 'en dessous', 'insuffisant': 'n < 30'}
    if rows:
        ys = list(range(len(rows)))[::-1]
        bas = min([0.0] + [r['ecarts']['brier_algo_moins_prop']['ic95'][0] or 0 for r in rows])
        haut = max([0.0] + [r['ecarts']['brier_algo_moins_prop']['ic95'][1] or 0 for r in rows])
        marge = max(haut - bas, 0.002) * 0.12
        ax2.set_xlim(bas - marge, haut + marge)
        ax2.set_ylim(-0.6, len(rows) - 0.4)
        for y, r in zip(ys, rows):
            e, col = r['ecarts']['brier_algo_moins_prop'], couleur[r['verdict']]
            if e['ic95'][0] is not None:
                ax2.plot(e['ic95'], [y, y], color=col, lw=3, solid_capstyle="round", zorder=3)
            ax2.plot([e['diff']], [y], "o", color=col, ms=11, markeredgecolor=PANNEAU, markeredgewidth=2, zorder=4)
            yf = fig.transFigure.inverted().transform(ax2.transData.transform((0, y)))[1]
            fig.text(0.07, yf, f"{NOMS_CIRCUIT[r['circuit']]} ({r['n']})", color=TXT, fontsize=14, va="center")
            fig.text(0.80, yf, courts[r['verdict']], color=col, fontsize=14, va="center", weight="bold")
        ax2.axvline(0, color=SUB, lw=1.2, ls="--", zorder=2)
        x0 = fig.transFigure.inverted().transform(ax2.transData.transform((0, 0)))[0]
        fig.text(x0 - 0.01, 0.12, "← algo meilleur", color=SUB, fontsize=12, ha="right")
        fig.text(x0 + 0.01, 0.12, "clôture meilleure →", color=SUB, fontsize=12, ha="left")
    ax2.set_yticks([])
    ax2.tick_params(axis="x", colors=SUB, labelsize=11)
    ax2.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(5))
    ax2.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, p: _f(v, 3, True) if v else "0"))
    for sp in ax2.spines.values():
        sp.set_visible(False)
    ax2.grid(axis="x", color=GRILLE, lw=0.6)
    ax2.set_axisbelow(True)
    _ajuste(fig, 0.06, 0.058, f"Brier : 0 = parfait. Cotes de clôture sans marge, calcul Game Set Algo, {date_calcul}. "
                              "Aucun conseil de pari.", 11, color=SUB)
    fig.text(0.06, 0.022, "GAMESETALGO.COM", color=C_ALGO, fontsize=18, weight="bold")
    fig.savefig(chemin, facecolor=FOND)
    plt.close(fig)
    return chemin


def rendre_images(doc, dossier, date_calcul) -> list:
    os.makedirs(dossier, exist_ok=True)
    out = []
    for ech, info in doc['echantillons'].items():
        if info['n']:
            out.append(image_echantillon(doc, ech, os.path.join(dossier, f"tennis_face_cloture_{ech}.png"), date_calcul))
    return out


# ───────────────────────────────────────────────────────────────────────── coffre et lancement
def vers_coffre(envois: dict) -> int:
    """Rapport et images au coffre R2 PRIVÉ (jamais dans le dépôt public)."""
    try:
        import r2_io
        c = r2_io.client(quiet=True)
    except Exception:  # noqa: BLE001
        c = None
    if c is None:
        print("::warning::coffre R2 absent : rapport non envoyé")
        return 0
    n = 0
    for cle, (p, typ) in envois.items():
        try:
            with open(p, 'rb') as f:
                c.put(cle, f.read(), content_type=typ)
            n += 1
        except Exception:  # noqa: BLE001
            print("::warning::un fichier de l'étude n'a pas pu être envoyé au coffre")
    print(f"{n} fichier(s) au coffre privé")
    return n


def hors_depot(chemin, racine=RACINE) -> bool:
    a, r = os.path.realpath(chemin), os.path.realpath(racine)
    return os.path.commonpath([a, r]) != r


def charger_echantillons(racine, archive=None) -> tuple[dict, dict]:
    """Les trois échantillons (le troisième seulement avec l'archive Sackmann) et leurs comptes."""
    cle = _cle0()
    idx = index_clotures(clotures_clv(racine), clotures_capture(racine), cle=cle)
    feuilles = lire_feuilles(racine)
    try:
        with open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'), encoding='utf-8') as f:
            doc = json.load(f)
    except (OSError, ValueError):
        doc = {}
    ech, cpt = {}, {}
    ech['figes'], cpt['figes'] = echantillon_figes(doc, idx, feuilles, cle)
    ech['figes_dernier'], cpt['figes_dernier'] = echantillon_figes(doc, idx, feuilles, cle, version='dernier')
    ech['rejeu'], cpt['rejeu'] = echantillon_rejeu(lire_hors_echantillon(racine), idx, feuilles, cle)
    if archive:
        ech['rejeu_archive'], cpt['rejeu_archive'] = echantillon_archive(archive, racine)
        ech['rejeu_archive'] = [l for l in ech['rejeu_archive'] if l['saison'] in SAISONS_ARCHIVE]
    cpt['clotures_indexees'] = {'matchs': len(idx)}
    return ech, cpt


def main(argv) -> int:
    def opt(nom, defaut=None):
        return argv[argv.index(nom) + 1] if nom in argv and argv.index(nom) + 1 < len(argv) else defaut

    racine = os.path.abspath(opt('--racine', RACINE))
    sortie, images, archive = opt('--sortie'), opt('--images'), opt('--archive')
    if not sortie:
        raise SystemExit("::error::--sortie DOSSIER obligatoire (hors du dépôt)")
    if not hors_depot(sortie, racine) or (images and not hors_depot(images, racine)):
        raise SystemExit("::error::--sortie et --images doivent être HORS du dépôt (rapport privé)")
    os.makedirs(sortie, exist_ok=True)
    ech, cpt = charger_echantillons(racine, archive)
    doc = etudier(ech)
    doc['comptes'] = cpt
    date_calcul = opt('--date') or dt.date.today().strftime('%d/%m/%Y')
    t = texte(doc, cpt)
    pj, pt = os.path.join(sortie, 'tennis_face_cloture.json'), os.path.join(sortie, 'tennis_face_cloture.txt')
    with open(pj, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    with open(pt, 'w', encoding='utf-8') as f:
        f.write(t)
    with open(os.path.join(sortie, 'resume.txt'), 'w', encoding='utf-8') as f:
        f.write(resume_telegram(doc))
    with open(os.path.join(sortie, 'legende.txt'), 'w', encoding='utf-8') as f:
        f.write(f"Le tennis face aux cotes de clôture (privé, paquet {PAQUET}). Aucun conseil de pari.")
    envois = {PREFIXE_COFFRE + 'tennis_face_cloture.json': (pj, 'application/json'),
              PREFIXE_COFFRE + 'tennis_face_cloture.txt': (pt, 'text/plain; charset=utf-8')}
    if images:
        for p in rendre_images(doc, images, date_calcul):
            envois[PREFIXE_COFFRE + 'images/' + os.path.basename(p)] = (p, 'image/png')
    for l in resume_journal(doc, cpt):                   # journal : des nombres seulement
        print(l)
    if '--afficher' in argv:
        print(t)
    if '--coffre' in argv:
        vers_coffre(envois)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
