#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
carte_valeur.py — la carte de la valeur : où, à quel prix, et est-ce que ça tient ? (05/12/2026, paquet 704)

PRIVÉ : Telegram privé + coffre R2. Jamais sur le site, jamais dans le journal public (seulement des nombres de
matchs). L'algo n'est pas modifié : les cotes ne servent qu'à comparer.

LA DEMANDE (Lucas, 05/12/2026)
  « Construire quelque chose qui étudie tout et qui puisse retirer de la value quelque part », toutes cotes
  confondues (1,20, 1,50, 2, 2,50…), pour un bookmaker français comme Winamax. Exemples : les matchs 45-55 classés
  « fragile » (jouer celui à 45 %) ; en WTA, les outsiders à 2–2,5.

TROIS CARTES
  A. HISTOIRE — ATP et WTA, circuit principal, 2018 → 2026 (tennis-data.co.uk : clôture Pinnacle, moyenne et
     maximum des books). Pas l'algo, seulement les prix : à chaque tranche de cote, le joueur gagne-t-il plus ou
     moins souvent que sa cote ne le dit, et que rapporte-t-il au prix MOYEN des books (proche d'un book français,
     Winamax n'y figure pas) ?
  B. JOURNAL — nos pronostics depuis le 21/10/2026 (tous circuits). Chaque match joué des DEUX côtés. Prix
     Winamax au moment du premier pronostic (dernière cote relevée avant lui ; s'il n'y en a pas encore, la
     première relevée avant le début) ; clôture Pinnacle rendue juste (marge retirée).
     Cases : circuit × % de l'algo (dont 45–50 et 50–55) × fiabilité × tranche de cote × accord algo / Pinnacle ×
     écart Winamax / cote juste.
  C. DÉRIVÉS — nombre de sets, 2-0, total et handicap de jeux : prix des books français (gardés depuis le paquet
     704, 0 requête de plus) contre la clôture Pinnacle juste.

RÈGLE FIXÉE AVANT DE CALCULER (05/12/2026, 15 h)
  A. Apprendre sur 2018–2022, juger UNE fois sur 2023 → 2026. Mesure : gain par mise au prix moyen. Une case est
     candidate si, sur l'apprentissage, n ≥ 1 000 et gain > 2 erreurs types ; elle TIENT si, sur le jugement,
     n ≥ 1 000, gain de même signe (positif) et > 2 erreurs types.
  B et C. Apprendre sur la première moitié des dates, juger sur la seconde. Mesure : la CLV, seule validation des
     paris — prix Winamax (ou du book français) au pronostic × probabilité juste de clôture Pinnacle − 1.
     Candidate : n ≥ 30 et CLV moyenne > 0 sur l'apprentissage. TIENT : n ≥ 30 sur le jugement et intervalle à
     95 % de la CLV moyenne entièrement au-dessus de 0. Moins de 30 : rien à conclure. Le gain réel (résultats)
     est affiché, jamais jugé.
  TÉMOIN (A, B, C). Regarder des centaines de cases garantit des « trouvailles » par hasard. Le même calcul est
     refait dans un monde sans valeur (A : vainqueurs tirés au sort selon Pinnacle ; B, C : CLV mélangées entre
     les matchs du même circuit) ; le nombre moyen de cases qui « tiennent » par hasard est affiché à côté.
  Une case qui tient n'est pas un pari : elle entre en suivi fictif, jugée à nouveau sur les matchs suivants.

Usage : python simulateur/carte_valeur.py [racine] [--histoire DOSSIER] [--telegram]
"""
import csv
import datetime as dt
import glob
import gzip
import json
import math
import os
import random
import re
import sys
import unicodedata
from collections import defaultdict

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
SORTIE = os.path.join('simulateur', 'carte_valeur.json')
BOOK = 'winamax.fr'
FR = ('winamax.fr', 'unibet.fr', 'bet365.fr', 'pmu', 'netbet.fr', 'bwin.fr')
N_MIN = 30
N_MIN_HISTOIRE = 1000
Z_HISTOIRE = 2.0
Z_IC = 1.96
TIRAGES = int(os.environ.get('CARTE_TIRAGES', '20'))
ANNEE_JUGEMENT = 2023

COTES = (1.0, 1.15, 1.25, 1.35, 1.45, 1.6, 1.8, 2.0, 2.25, 2.5, 3.0, 4.0)       # histoire (beaucoup de matchs)
COTES_J = (1.0, 1.3, 1.6, 2.0, 2.5, 3.5)                                          # journal (moins de matchs)
PCTS = (0.0, 0.35, 0.45, 0.50, 0.55, 0.65, 0.75)


def _fr(x):
    return f'{x:.2f}'.replace('.', ',')


def tranche(x, bornes, pct=False):
    if x is None:
        return None
    for i in range(len(bornes) - 1, -1, -1):
        if x >= bornes[i]:
            if pct:
                return (f'{round(100 * bornes[i])}–{round(100 * bornes[i + 1])} %' if i + 1 < len(bornes)
                        else f'≥ {round(100 * bornes[i])} %') if i else f'< {round(100 * bornes[1])} %'
            return f'{_fr(bornes[i])}–{_fr(bornes[i + 1])}' if i + 1 < len(bornes) else f'≥ {_fr(bornes[i])}'
    return None


def _norm(s):
    s = unicodedata.normalize('NFD', str(s or '').lower().strip())
    return re.sub(r'[^a-z0-9]+', '_', ''.join(c for c in s if not unicodedata.combining(c))).strip('_')


def _cote(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if x > 1.0001 else None


def juste(a, b):
    a, b = _cote(a), _cote(b)
    return (1 / a) / (1 / a + 1 / b) if a and b else None


# ───────────────────────────── moteur commun : cases, apprentissage / jugement, témoin ─────────────────────────────

EXTRAS = ('won', 'p_algo', 'p_ref', 'roi')


def agreger(rows, combos):
    acc = {}
    for r in rows:
        v = r.get('val')
        if v is None:
            continue
        for c in combos:
            k = tuple((d, r['dims'].get(d)) for d in c)
            if any(x[1] is None for x in k):
                continue
            s = acc.setdefault(k, {'a': [0, 0.0, 0.0, {}], 'j': [0, 0.0, 0.0, {}]})[r['moitie']]
            s[0] += 1
            s[1] += v
            s[2] += v * v
            for e in EXTRAS:
                if r.get(e) is not None:
                    t = s[3].setdefault(e, [0, 0.0])
                    t[0] += 1
                    t[1] += r[e]
    return acc


def _stats(s):
    n, S, Q = s[0], s[1], s[2]
    if not n:
        return 0, None, None
    m = S / n
    if n < 2:
        return n, m, None
    return n, m, math.sqrt(max(Q / n - m * m, 0.0) * n / (n - 1) / n)


def juger(acc, n_min, z_apprendre, z_juger):
    """z_apprendre : la moyenne d'apprentissage doit dépasser z erreurs types (0 = simplement > 0)."""
    out = []
    for k, s in acc.items():
        na, ma, ea = _stats(s['a'])
        nj, mj, ej = _stats(s['j'])
        cand = bool(na >= n_min and ma is not None and ma > 0 and (z_apprendre == 0 or (ea and ma > z_apprendre * ea)))
        tient = bool(cand and nj >= n_min and mj is not None and ej and mj - z_juger * ej > 0)
        c = {'case': {d: v for d, v in k}, 'apprendre': {'n': na, 'moy': _r(ma), 'et': _r(ea)},
             'juger': {'n': nj, 'moy': _r(mj), 'et': _r(ej)}, 'candidate': cand, 'tient': tient}
        for h in ('a', 'j'):
            for e, (n, S) in s[h][3].items():
                c['apprendre' if h == 'a' else 'juger'][e] = _r(S / n) if n else None
        out.append(c)
    out.sort(key=lambda c: (not c['tient'], not c['candidate'], -(c['juger']['n'] or 0)))
    return out


def _r(x, k=4):
    return None if x is None else round(x, k)


def temoin(rows, combos, n_min, z_a, z_j, monde, tirages=TIRAGES, graine=704):
    """Nombre moyen de cases qui « tiennent » dans un monde sans valeur (monde(rows, rng) -> rows)."""
    if not rows or tirages <= 0:
        return None
    rng = random.Random(graine)
    t = [sum(c['tient'] for c in juger(agreger(monde(rows, rng), combos), n_min, z_a, z_j)) for _ in range(tirages)]
    return round(sum(t) / len(t), 2)


def melanger(groupe):
    """Monde B / C : les mesures sont mélangées entre les lignes du même groupe (moitié, circuit ou book)."""
    def monde(rows, rng):
        par = defaultdict(list)
        for i, r in enumerate(rows):
            if r.get('val') is not None:
                par[(r['moitie'], groupe(r))].append(i)
        out = [dict(r) for r in rows]
        for idx in par.values():
            v = [rows[i]['val'] for i in idx]
            rng.shuffle(v)
            for i, x in zip(idx, v):
                out[i]['val'] = x
        return out
    return monde


# ───────────────────────────── A. histoire (tennis-data.co.uk) ─────────────────────────────

def _date(s):
    s = str(s or '').strip()
    for f, n in (('%Y-%m-%d', 10), ('%d/%m/%Y', 10)):
        try:
            return dt.datetime.strptime(s[:n], f).date()
        except ValueError:
            continue
    return None


def niveau(serie):
    s = str(serie or '')
    if 'Grand Slam' in s:
        return 'Grand Chelem'
    if 'Masters' in s or '1000' in s or 'Premier Mandatory' in s:
        return 'Masters / 1000'
    return 'autres'


def charger_histoire(dossier):
    """Lignes par paires (les deux côtés d'un match). Fichiers atp_AAAA.csv / wta_AAAA.csv (tennis-data converti)."""
    rows = []
    for p in sorted(glob.glob(os.path.join(dossier or '', '*.csv'))):
        b = os.path.basename(p).lower()
        circuit = 'WTA' if b.startswith('wta') else 'ATP' if b.startswith('atp') else None
        if not circuit:
            continue
        with open(p, newline='', encoding='utf-8', errors='replace') as f:
            for r in csv.DictReader(f):
                if (r.get('Comment') or 'Completed').strip() != 'Completed':
                    continue
                d = _date(r.get('Date'))
                pw, pl = _cote(r.get('PSW')), _cote(r.get('PSL'))
                aw, al = _cote(r.get('AvgW')), _cote(r.get('AvgL'))
                if not d or not (pw and pl and aw and al):
                    continue
                fw = juste(pw, pl)
                base = {'moitie': 'a' if d.year < ANNEE_JUGEMENT else 'j', 'date': d.isoformat()}
                ctx = {'circuit': circuit, 'surface': (r.get('Surface') or '').strip() or None,
                       'niveau': niveau(r.get('Series') or r.get('Tier'))}
                for won, pin, avg, mx, p_ref in ((1, pw, aw, _cote(r.get('MaxW')), fw),
                                                 (0, pl, al, _cote(r.get('MaxL')), 1 - fw)):
                    rows.append(dict(base, won=won, p_ref=p_ref, pin=pin, avg=avg, mx=mx,
                                     dims=dict(ctx, cote=tranche(pin, COTES)), val=won * avg - 1,
                                     roi=won * pin - 1))
    return rows


def monde_pinnacle(rows, rng):
    """Monde A sans valeur : le vainqueur est tiré au sort selon la probabilité juste Pinnacle."""
    out = []
    for i in range(0, len(rows) - 1, 2):
        a, b = rows[i], rows[i + 1]
        y = 1 if rng.random() < a['p_ref'] else 0
        out.append(dict(a, won=y, val=y * a['avg'] - 1))
        out.append(dict(b, won=1 - y, val=(1 - y) * b['avg'] - 1))
    return out


COMBOS_A = (('circuit', 'cote'), ('circuit', 'cote', 'surface'), ('circuit', 'cote', 'niveau'))


def carte_histoire(rows, tirages=TIRAGES):
    if not rows:
        return None
    cases = juger(agreger(rows, COMBOS_A), N_MIN_HISTOIRE, Z_HISTOIRE, Z_HISTOIRE)
    # biais par tranche (toute la période) : le joueur gagne-t-il plus que sa cote Pinnacle ne le dit ?
    biais = []
    for c in cases:
        if len(c['case']) == 2:
            a, j = c['apprendre'], c['juger']
            n = a['n'] + j['n']
            if n:
                w = lambda k: ((a.get(k) or 0) * a['n'] + (j.get(k) or 0) * j['n']) / n
                biais.append({'circuit': c['case']['circuit'], 'cote': c['case']['cote'], 'n': n,
                              'gagne_pct': round(100 * w('won'), 1), 'pinnacle_pct': round(100 * w('p_ref'), 1),
                              'gain_moyen_pct': round(100 * ((a['moy'] or 0) * a['n'] + (j['moy'] or 0) * j['n']) / n, 2),
                              'gain_pinnacle_pct': round(100 * w('roi'), 2)})
    biais.sort(key=lambda b: (b['circuit'], COTES.index(float(b['cote'].replace('≥ ', '').split('–')[0].replace(',', '.')))))
    return {'matchs': len(rows) // 2, 'periode': [min(r['date'] for r in rows), max(r['date'] for r in rows)],
            'biais_par_tranche': biais, 'tiennent': [c for c in cases if c['tient']],
            'candidates': sum(c['candidate'] for c in cases), 'cases': len(cases),
            'temoin_tiennent': temoin(rows, COMBOS_A, N_MIN_HISTOIRE, Z_HISTOIRE, Z_HISTOIRE, monde_pinnacle, tirages)}


# ───────────────────────────── B. journal (nos pronostics, prix Winamax) ─────────────────────────────

def _ouvrir(p):
    return gzip.open(p, 'rt', encoding='utf-8') if p.endswith('.gz') else open(p, encoding='utf-8')


def _t(s):
    return str(s or '').replace(' ', 'T')[:19]


def charger_resultats_complets(racine):
    try:
        with open(os.path.join(racine, 'Tennis_Edge_Lab', 'live', 'pronostics_resultats.json'), encoding='utf-8') as f:
            M = json.load(f).get('matchs') or []
    except (OSError, ValueError):
        return {}
    return {m['uid']: m for m in M if m.get('uid')}


def charger_courbes(racine, uids, books):
    """{uid: {book: {'home', 'debut', 'h': [(t, cote)], 'a': [...]}}} — courbes vainqueur du match."""
    out = defaultdict(dict)
    vus = set()
    for p in sorted(glob.glob(os.path.join(racine, 'parts', 'hist_book_*'))):
        if p.endswith('.gz') and os.path.exists(p[:-3]):
            continue                                          # compression en cours : le .jsonl seul
        try:
            with _ouvrir(p) as f:
                for l in f:
                    if not l.startswith('{"uid": "'):
                        if not l.strip():
                            continue
                    else:
                        u = l[9:l.find('"', 9)]
                        if u not in uids:
                            continue
                    try:
                        r = json.loads(l)
                    except ValueError:
                        continue
                    b = (r.get('book') or '').lower()
                    if r.get('uid') not in uids or b not in books or (r['uid'], b) in vus:
                        continue
                    vus.add((r['uid'], b))
                    out[r['uid']][b] = {'home': r.get('home'), 'debut': _t(r.get('commence_time')),
                                        'h': [(_t(q[0]), q[1]) for q in r.get('home_curve') or [] if q and len(q) > 1],
                                        'a': [(_t(q[0]), q[1]) for q in r.get('away_curve') or [] if q and len(q) > 1]}
        except (OSError, EOFError):
            continue
    return out


def prix(courbe, quand, debut):
    """Cote disponible à `quand` : la dernière relevée avant ; sinon la première relevée avant le début."""
    pts = [(t, c) for t, c in courbe if t < debut and _cote(c)]
    if not pts:
        return None
    avant = [c for t, c in pts if t <= quand]
    return float(avant[-1] if avant else pts[0][1])


def cotes_match(rec, m, quand, debut):
    """(cote home, cote away) au moment `quand`, orientées comme notre pronostic ; None si l'orientation est douteuse."""
    if not rec:
        return None
    h, a = prix(rec['h'], quand, debut), prix(rec['a'], quand, debut)
    if not h or not a:
        return None
    if _norm(rec['home']) == _norm(m.get('home')):
        return h, a
    if _norm(rec['home']) == _norm(m.get('away')):
        return a, h
    return None


def accord(p_algo, p_pin):
    if p_algo is None or p_pin is None:
        return None
    e = p_algo - p_pin
    return 'algo plus haut (≥ 5 pts)' if e >= 0.05 else 'algo plus bas (≥ 5 pts)' if e <= -0.05 else 'proches (< 5 pts)'


def ecart_book(cote, p_pin):
    if not cote or p_pin is None:
        return None
    e = cote * p_pin - 1
    return 'au-dessus de la cote juste' if e >= 0 else 'jusqu’à 4 % en dessous' if e >= -0.04 else 'plus de 4 % en dessous'


def lignes_journal(R, C):
    rows = []
    for uid, m in R.items():
        g = (m.get('reel') or {})
        p = m.get('p_affiche')
        if not isinstance(p, (int, float)) or g.get('interrompu') or g.get('score_invalide'):
            continue
        q = _t(m.get('pronostique_le'))
        cb = C.get(uid) or {}
        debut = (cb.get('pinnacle') or {}).get('debut') or _t(m.get('debut'))
        pin_p = cotes_match(cb.get('pinnacle'), m, q, debut)
        pin_c = cotes_match(cb.get('pinnacle'), m, '9999', debut)
        wina = cotes_match(cb.get(BOOK), m, q, debut)
        frs = [x for x in (cotes_match(cb.get(b), m, q, debut) for b in FR) if x]
        f_p = juste(*pin_p) if pin_p else None
        f_c = juste(*pin_c) if pin_c else None
        won = {'home': 1, 'away': 0}.get(g.get('gagnant'))
        fiab = (m.get('fiabilite') or {}).get('niveau')
        for i, (pa, pp, pc, w) in enumerate(((p, f_p, f_c, won),
                                             (1 - p, 1 - f_p if f_p is not None else None,
                                              1 - f_c if f_c is not None else None,
                                              1 - won if won is not None else None))):
            cw = wina[i] if wina else None
            best = max((x[i] for x in frs), default=None)
            ref_cote = cw or (pin_p[i] if pin_p else None)
            rows.append({'uid': uid, 'debut': debut[:10], 'won': w, 'p_algo': pa, 'p_ref': pc,
                         'val': cw * pc - 1 if cw and pc is not None else None,
                         'clv_fr': best * pc - 1 if best and pc is not None else None,
                         'roi': w * cw - 1 if cw and w is not None else None,
                         'roi_pin': w * pin_c[i] - 1 if pin_c and w is not None else None,
                         'dims': {'circuit': m.get('circuit'), 'fiab': fiab, 'pct': tranche(pa, PCTS, pct=True),
                                  'cote': tranche(ref_cote, COTES_J), 'accord': accord(pa, pp),
                                  'ecart': ecart_book(cw, pp)}})
    return rows


def couper(rows):
    """Moitié apprentissage / jugement à la date médiane des lignes mesurables."""
    d = sorted(r['debut'] for r in rows if r.get('val') is not None)
    coupe = d[len(d) // 2] if d else '9999'
    for r in rows:
        r['moitie'] = 'a' if r['debut'] < coupe else 'j'
    return coupe


COMBOS_B = (('circuit', 'pct'), ('circuit', 'fiab'), ('circuit', 'cote'), ('circuit', 'accord'), ('circuit', 'ecart'),
            ('circuit', 'pct', 'fiab'), ('circuit', 'pct', 'accord'), ('circuit', 'cote', 'accord'),
            ('circuit', 'cote', 'ecart'))


def calibration(rows):
    """Toute la période, sans prix : l'algo à X % gagne-t-il X % ? Et Pinnacle sur les mêmes matchs ?"""
    acc = defaultdict(lambda: [0, 0.0, 0.0, 0, 0.0])
    for r in rows:
        if r['won'] is None or r['p_algo'] < 0.5:
            continue                                          # chaque match une fois : le côté favori de l'algo
        a = acc[(r['dims']['circuit'], r['dims']['pct'], r['dims']['fiab'] or '—')]
        a[0] += 1
        a[1] += r['won']
        a[2] += r['p_algo']
        if r['p_ref'] is not None:
            a[3] += 1
            a[4] += r['p_ref']
    out = []
    for (c, t, f), (n, w, pa, nr, pr) in sorted(acc.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
        out.append({'circuit': c, 'pct': t, 'fiab': f, 'n': n, 'gagne_pct': round(100 * w / n, 1),
                    'algo_pct': round(100 * pa / n, 1), 'pinnacle_pct': round(100 * pr / nr, 1) if nr else None})
    return out


def carte_journal(rows, tirages=TIRAGES):
    coupe = couper(rows)
    mesurables = [r for r in rows if r['val'] is not None]
    cases = juger(agreger(rows, COMBOS_B), N_MIN, 0, Z_IC)
    return {'cotes': len(rows) // 2, 'avec_winamax': len(mesurables) // 2 if mesurables else 0, 'coupe': coupe,
            'clv_winamax_moy_pct': _r(100 * sum(r['val'] for r in mesurables) / len(mesurables), 2) if mesurables else None,
            'clv_meilleur_fr_moy_pct': _moy_pct([r['clv_fr'] for r in rows]),
            'calibration': calibration(rows), 'cases': len(cases), 'candidates': sum(c['candidate'] for c in cases),
            'tiennent': [c for c in cases if c['tient']],
            'candidates_detail': [c for c in cases if c['candidate'] and not c['tient']][:15],
            'temoin_tiennent': temoin(rows, COMBOS_B, N_MIN, 0, Z_IC, melanger(lambda r: r['dims']['circuit']), tirages)}


def _moy_pct(v):
    v = [x for x in v if x is not None]
    return round(100 * sum(v) / len(v), 2) if v else None


# ───────────────────────────── C. marchés dérivés (books français) ─────────────────────────────

def _type_marche(nom):
    return re.sub(r'\s*[>−-]?\s*\d+(?:[.,]\d+)?$', '', nom).strip()


def lignes_derives(racine, R, coupe):
    import etude_marches_derives as emd
    Dp = emd.charger_derives(racine, 'pinnacle')
    if not Dp:
        return [], []
    J, L, S = emd.charger_journal(racine), emd.charger_lignes(racine), emd.charger_resultats(racine)
    pin = {(e[0], e[1]): e[3] for e in emd.evenements(Dp, J, L)}
    rows, books = [], []
    for b in FR:
        Db = emd.charger_derives(racine, b)
        if not Db:
            continue
        books.append(b)
        for uid, nom, p, mk, A, B, res, quand in emd.evenements(Db, J, L):
            mp = pin.get((uid, nom))
            if p is None or not mk or not mp or not all(k in mk and k in mp for k in (A, B)):
                continue
            pc = emd.juste(mp[A].get('cloture'), mp[B].get('cloture'))
            k = emd.cle_au_pronostic(Db[uid].get('commence_time'), quand, mk[A].get('ouverture_t'))
            kp = emd.cle_au_pronostic(Dp[uid].get('commence_time'), quand, mp[A].get('ouverture_t'))
            pp = emd.juste(mp[A].get(kp), mp[B].get(kp)) if kp else None
            if pc is None or not k:
                continue
            y = res(S[uid]) if uid in S else None
            debut = str(Db[uid].get('commence_time') or '')[:10]
            circuit = (R.get(uid) or {}).get('circuit')
            for side, pa, pr, ps, w in ((A, float(p), pc, pp, y),
                                        (B, 1 - float(p), 1 - pc, 1 - pp if pp is not None else None,
                                         1 - y if y is not None else None)):
                c = _cote(mk[side].get(k))
                if not c:
                    continue
                rows.append({'debut': debut, 'moitie': 'a' if debut < coupe else 'j', 'won': w, 'p_algo': pa,
                             'p_ref': pr, 'val': c * pr - 1, 'roi': w * c - 1 if w is not None else None,
                             'dims': {'book': b, 'circuit': circuit, 'marche': _type_marche(nom), 'issue': side,
                                      'accord': accord(pa, ps)}})
    return rows, books


COMBOS_C = (('book', 'marche', 'issue'), ('book', 'marche', 'issue', 'accord'), ('book', 'circuit', 'marche', 'issue'))


def carte_derives(rows, books, tirages=TIRAGES):
    if not rows:
        return {'books': books, 'paris_possibles': 0}
    cases = juger(agreger(rows, COMBOS_C), N_MIN, 0, Z_IC)
    return {'books': books, 'paris_possibles': len(rows), 'cases': len(cases),
            'candidates': sum(c['candidate'] for c in cases), 'tiennent': [c for c in cases if c['tient']],
            'temoin_tiennent': temoin(rows, COMBOS_C, N_MIN, 0, Z_IC, melanger(lambda r: r['dims']['book']), tirages)}


# ───────────────────────────── sortie ─────────────────────────────

def _case_txt(c):
    return ' · '.join(str(v) for v in c['case'].values())


def message(doc):
    L = ['<b>🗺️ Carte de la valeur (privé)</b>',
         '<i>Règle fixée avant : apprendre puis juger une seule fois · CLV seule validation · rien avant n ≥ 30 · '
         'un témoin dit combien de cases « tiennent » par hasard.</i>']
    A = doc.get('histoire')
    if A:
        L.append(f"\n<b>A. Histoire ATP/WTA</b> ({A['matchs']} matchs, {A['periode'][0][:4]}–{A['periode'][1][:4]}, "
                 f"jugé sur {ANNEE_JUGEMENT} →)")
        for c in ('ATP', 'WTA'):
            t = [b for b in A['biais_par_tranche'] if b['circuit'] == c]
            if t:
                L.append(f'{c} — cote : gagne / Pinnacle dit · gain au prix moyen')
                L += [f"  {b['cote']} : {b['gagne_pct']} / {b['pinnacle_pct']} % · {b['gain_moyen_pct']:+.1f} %" for b in t]
        L.append(f"Cases qui tiennent : {len(A['tiennent'])} sur {A['cases']} (témoin : {A['temoin_tiennent']})")
        L += [f"  ✅ {_case_txt(c)} : {100 * c['juger']['moy']:+.1f} % sur {c['juger']['n']}" for c in A['tiennent'][:8]]
    else:
        L.append('\nA. Histoire : fichiers tennis-data absents.')
    B = doc['journal']
    L.append(f"\n<b>B. Nos pronostics × Winamax</b> ({B['cotes']} matchs, {B['avec_winamax']} avec un prix Winamax ; "
             f"coupe au {B['coupe']})")
    if B['clv_winamax_moy_pct'] is not None:
        L.append(f"CLV moyenne Winamax (tout, les deux côtés) : {B['clv_winamax_moy_pct']:+.2f} % · meilleur book "
                 f"français : {B['clv_meilleur_fr_moy_pct']:+.2f} %" if B['clv_meilleur_fr_moy_pct'] is not None else
                 f"CLV moyenne Winamax : {B['clv_winamax_moy_pct']:+.2f} %")
    for c in B['calibration']:
        if c['pct'] in ('50–55 %', '55–65 %') and c['n'] >= 10:
            L.append(f"  {c['circuit']} {c['pct']} {c['fiab']} : algo {c['algo_pct']} % · gagné {c['gagne_pct']} % · "
                     f"Pinnacle {c['pinnacle_pct']} % (n {c['n']}{', rien à conclure' if c['n'] < N_MIN else ''})")
    L.append(f"Cases qui tiennent : {len(B['tiennent'])} sur {B['cases']} ({B['candidates']} candidates ; "
             f"témoin : {B['temoin_tiennent']})")
    L += [f"  ✅ {_case_txt(c)} : CLV {100 * c['juger']['moy']:+.1f} % sur {c['juger']['n']}" for c in B['tiennent'][:8]]
    C = doc['derives']
    L.append(f"\n<b>C. Marchés dérivés</b> — books : {', '.join(C['books']) or 'aucun encore'} · "
             f"{C['paris_possibles']} prix")
    if C.get('cases'):
        L.append(f"Cases qui tiennent : {len(C['tiennent'])} sur {C['cases']} (témoin : {C['temoin_tiennent']})")
        L += [f"  ✅ {_case_txt(c)} : CLV {100 * c['juger']['moy']:+.1f} % sur {c['juger']['n']}" for c in C['tiennent'][:6]]
    L.append('\n<i>Une case qui tient n’est pas un pari : elle passe en suivi fictif et se rejuge sur les matchs '
             'suivants. Si le témoin en trouve autant, c’est du hasard.</i>')
    return '\n'.join(L)


def construire(racine, histoire=None, tirages=TIRAGES):
    R = charger_resultats_complets(racine)
    try:                                                     # Actions : l'historique figé vient de R2
        sys.path.insert(0, os.path.join(racine, 'scripts'))
        import oddspapi_v5 as ov
        if os.path.abspath(racine) == os.path.abspath('.'):
            ov._r2_hist('book')
            ov._r2_hist('derives')
    except Exception:
        pass
    C = charger_courbes(racine, set(R), {'pinnacle', *FR})
    rows = lignes_journal(R, C)
    B = carte_journal(rows, tirages)
    D, books = lignes_derives(racine, R, B['coupe'])
    return {'genere_le': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
            'regle': __doc__.split('RÈGLE FIXÉE')[1].split('Usage :')[0].strip(),
            'histoire': carte_histoire(charger_histoire(histoire), tirages) if histoire else None,
            'journal': B, 'derives': carte_derives(D, books, tirages)}


def main(argv):
    args = [a for a in argv[1:] if not a.startswith('--')]
    hist = None
    if '--histoire' in argv:
        i = argv.index('--histoire')
        hist = argv[i + 1] if i + 1 < len(argv) else None
        args = [a for a in args if a != hist]
    racine = args[0] if args else os.path.join(ICI, '..')
    doc = construire(racine, hist or os.environ.get('CARTE_HISTOIRE'))
    sortie = os.environ.get('CARTE_VALEUR_SORTIE') or os.path.join(racine, SORTIE)
    with open(sortie, 'w', encoding='utf-8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    if '--telegram' in argv and os.environ.get('TELEGRAM_TOKEN') and os.environ.get('TELEGRAM_CHAT_ID'):
        import telegram_envoi as TE
        if TE.envoyer(message(doc), html=True):
            print('Carte de la valeur : envoyée sur le Telegram privé.')
    import telegram_envoi as TE_
    print(f"Matchs : journal {doc['journal']['cotes']}, histoire {(doc['histoire'] or {}).get('matchs', 0)}.")
    if not TE_.journal_public():
        print(message(doc))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
