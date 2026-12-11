#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
basket/profil_basket.py — paquet 889 (11/12/2026, Lucas : « on regarde si on peut faire tout le travail d'aujourd'hui sur
le basket », puis « 1-2-3-4-5-6 »). LE PROFIL DES MATCHS D'UNE ÉQUIPE ET SES GRANDS RENDEZ-VOUS, au basket.

Des RÉSULTATS seulement (scores par quart-temps des données officielles : basket/brut/E|U<saison>.json.gz depuis 2007,
basket/nba/brut/NBA<saison>.json.gz depuis 2015) : aucun prix, aucun % ; rien ne change dans le % de l'algo.

RÈGLE ÉCRITE AVANT LE CODE
  - Une équipe = (compétition E | U | N, code officiel) ; le code reste le même d'une saison à l'autre.
  - LE PROFIL, sur ses matchs des 24 derniers mois (jusqu'à son dernier match connu), toutes phases :
      · en tête à la mi-temps → victoire (mi-temps à égalité : écartée) ;
      · menée à la mi-temps → victoire (le retour) ;
      · match serré (écart final de 5 points ou moins, prolongation comprise) → victoire ;
      · prolongation → victoire ;
      · le 4e quart-temps : la part des matchs où elle le gagne (égalité : non gagné) ;
      · deux matchs en deux jours : son bilan dans le match joué le lendemain d'un autre, à côté de son bilan total.
    Un match sans scores par quart-temps compte seulement pour « serré » et « deux jours » ; une ligne de moins de MIN
    (10) cas n'est pas montrée (prolongation : MIN_PROL, 5).
  - LES GRANDS RENDEZ-VOUS, sur TOUTES les saisons connues :
      · EuroLeague : phase finale (play-offs « PO » et Final Four « FF ») ; Final Four : participations, matchs ; titres =
        vainqueur du match « CHAMPIONSHIP GAME » ;
      · EuroCup : phase finale (« 8F », « 4F », « 2F », « Final ») ; titres = plus de victoires dans la finale (groupe
        « FINAL » / « FINALS », demi-finales et 3e place exclues) ;
      · NBA : play-offs (type « finales ») ; titre = plus de victoires dans la dernière série de la saison.
"""
import collections
import datetime as dt
import glob
import gzip
import json
import os
import re

MIN, MIN_PROL = 10, 5
FENETRE_JOURS = 730
MOIS = {m: i + 1 for i, m in enumerate(('Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'))}
PHASE_FINALE = {'E': ('PO', 'FF'), 'U': ('8F', '4F', '2F', 'Final'), 'N': ('finales',)}
NOMS = {}                                             # {(c, code): nom officiel le plus récent} (Europe), rempli par europe()
ORDRE = ('mt_v', 'mt_r', 'serre', 'prol', 'q4', 'b2b')


def _date(s):
    """« Oct 17, 2025 » → date, ou None."""
    m = re.match(r'^([A-Z][a-z]{2})\s+(\d{1,2}),\s*(\d{4})', str(s or '').strip())
    if not m or m.group(1) not in MOIS:
        return None
    try:
        return dt.date(int(m.group(3)), MOIS[m.group(1)], int(m.group(2)))
    except ValueError:
        return None


def _quarts(fe, pd_, pe):
    q = (fe or {}).get('ByQuarter') or []
    if len(q) != 2 or not all(isinstance(x, dict) for x in q):
        return None

    def ligne(x):
        return [x[k] for k in sorted(x, key=lambda k: (k.startswith('Extra'), int(re.sub(r'\D', '', k) or 0)))
                if re.match(r'^(Quarter|Extra)\d+$', k) and isinstance(x[k], int) and (k.startswith('Quarter') or x[k])]
    a, b = ligne(q[0]), ligne(q[1])
    if sum(a) == pe and sum(b) == pd_:
        a, b = b, a
    return (a, b) if sum(a) == pd_ and sum(b) == pe and len(a) == len(b) and len(a) >= 4 else None


def europe(dossier):
    """Tous les matchs joués d'EuroLeague (E) et d'EuroCup (U) : [{c, saison, date, dom, ext, pd, pe, q, phase, groupe}]."""
    out = []
    for f in sorted(glob.glob(os.path.join(dossier, '[EU]20[0-9][0-9].json.gz'))):
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as h:
                d = json.load(h)
        except (OSError, ValueError, EOFError):
            continue
        c, saison = os.path.basename(f)[0], int(os.path.basename(f)[1:5])
        for r in d.get('resultats') or []:
            if str(r.get('played') or '').lower() != 'true':
                continue
            try:
                pd_, pe = int(r['homescore']), int(r['awayscore'])
            except (KeyError, TypeError, ValueError):
                continue
            j = _date(r.get('date'))
            if j is None or pd_ == pe or not r.get('homecode') or not r.get('awaycode'):
                continue
            fe = (d.get('feuilles') or {}).get(str(r.get('gamenumber') or ''))
            NOMS[(c, r['homecode'])], NOMS[(c, r['awaycode'])] = r.get('hometeam') or r['homecode'], r.get('awayteam') or r['awaycode']
            out.append({'c': c, 'saison': saison, 'date': j.isoformat(), 'dom': r['homecode'], 'ext': r['awaycode'], 'pd': pd_, 'pe': pe,
                        'q': _quarts(fe, pd_, pe), 'phase': str(r.get('round') or 'RS'), 'groupe': str(r.get('group') or '')})
    out.sort(key=lambda m: (m['date'], m['c'], m['dom']))
    return out


def nba(dossier):
    """Tous les matchs joués de NBA connus : même forme, c = « N », phase = type (« reguliere », « finales », « play_in »)."""
    out = []
    for f in sorted(glob.glob(os.path.join(dossier, 'NBA20[0-9][0-9].json.gz'))):
        try:
            with gzip.open(f, 'rt', encoding='utf-8') as h:
                d = json.load(h)
        except (OSError, ValueError, EOFError):
            continue
        saison = int(os.path.basename(f)[3:7])
        for brut in ((d or {}).get('matchs') or {}).values():
            try:
                pd_, pe = int(brut['pd']), int(brut['pe'])
            except (KeyError, TypeError, ValueError):
                continue
            j = str(brut.get('date') or '')[:10]
            if not re.fullmatch(r'20\d\d-\d\d-\d\d', j) or pd_ == pe or min(pd_, pe) < 50 or not brut.get('dom') or not brut.get('ext'):
                continue
            q = brut.get('quarts')
            try:
                q = ([int(x[0]) for x in q], [int(x[1]) for x in q]) if isinstance(q, list) and len(q) >= 4 else None
            except (TypeError, ValueError, IndexError):
                q = None
            if q and (sum(q[0]) != pd_ or sum(q[1]) != pe):
                q = None
            out.append({'c': 'N', 'saison': saison, 'date': j, 'dom': brut['dom'], 'ext': brut['ext'], 'pd': pd_, 'pe': pe, 'q': q,
                        'phase': str(brut.get('type') or 'reguliere'), 'groupe': ''})
    out.sort(key=lambda m: (m['date'], m['dom']))
    return out


def vue(m, code):
    """Le match vu d'une équipe : (pour, contre, [ses quarts], [quarts adverses]) ; None si elle n'y joue pas."""
    if code == m['dom']:
        return m['pd'], m['pe'], (m['q'] or (None, None))[0], (m['q'] or (None, None))[1]
    if code == m['ext']:
        return m['pe'], m['pd'], (m['q'] or (None, None))[1], (m['q'] or (None, None))[0]
    return None


def par_equipe(M):
    """{(c, code): [matchs, du plus ancien au plus récent]}."""
    out = collections.defaultdict(list)
    for m in M:
        out[(m['c'], m['dom'])].append(m)
        out[(m['c'], m['ext'])].append(m)
    return out


def profil(matchs, code):
    """→ {'n', 'depuis', 'tout': [n, v], et chaque ligne de ORDRE présente : [cas, victoires] (« q4 » : [matchs, 4es
    quarts-temps gagnés])} ; None sans match."""
    if not matchs:
        return None
    fin = dt.date.fromisoformat(max(m['date'] for m in matchs))
    d0 = (fin - dt.timedelta(days=FENETRE_JOURS)).isoformat()
    M = [m for m in matchs if m['date'] >= d0]
    c = {k: [0, 0] for k in ORDRE}
    tout = [0, 0]
    jours = {m['date'] for m in M}
    for m in M:
        f, a, qf, qa = vue(m, code)
        g = int(f > a)
        tout[0] += 1
        tout[1] += g
        if abs(f - a) <= 5:
            c['serre'][0] += 1
            c['serre'][1] += g
        if (dt.date.fromisoformat(m['date']) - dt.timedelta(days=1)).isoformat() in jours:
            c['b2b'][0] += 1
            c['b2b'][1] += g
        if qf and qa:
            hf, ha = sum(qf[:2]), sum(qa[:2])
            if hf != ha:
                k = 'mt_v' if hf > ha else 'mt_r'
                c[k][0] += 1
                c[k][1] += g
            if len(qf) > 4:
                c['prol'][0] += 1
                c['prol'][1] += g
            c['q4'][0] += 1
            c['q4'][1] += int(qf[3] > qa[3])
    out = {'n': len(M), 'depuis': M[0]['date'], 'fin': M[-1]['date'], 'tout': tout}
    for k in ORDRE:
        if c[k][0] >= (MIN_PROL if k == 'prol' else MIN):
            out[k] = c[k]
    return out


def titres(M):
    """{(c, code): [saisons titrées]} : EuroLeague (« CHAMPIONSHIP GAME »), EuroCup (la finale), NBA (la dernière série).

    NBA : la dernière série n'est la finale que si aucune autre série ne se joue en même temps
    (889 : en 2020-21 les matchs de la finale manquent dans les données ; sans cette règle,
    la finale de conférence LAC-PHX passait pour la finale et donnait le titre à Phoenix).
    """
    out = collections.defaultdict(list)
    par = collections.defaultdict(list)
    for m in M:
        par[(m['c'], m['saison'])].append(m)
    for (c, s), L in par.items():
        if c == 'E':
            F = [m for m in L if m['phase'] == 'FF' and 'CHAMPIONSHIP' in m['groupe'].upper()]
        elif c == 'U':
            F = [m for m in L if m['phase'] == 'Final' and re.fullmatch(r'(?i)finals?', m['groupe'].strip())]
        else:
            P = sorted((m for m in L if m['phase'] == 'finales'), key=lambda m: m['date'])
            if not P:
                continue
            duo = {P[-1]['dom'], P[-1]['ext']}
            F = [m for m in P if {m['dom'], m['ext']} == duo and m['date'] >= (dt.date.fromisoformat(P[-1]['date']) - dt.timedelta(days=21)).isoformat()]
            if F and any({m['dom'], m['ext']} != duo and m['date'] >= F[0]['date'] for m in P):
                continue                                     # une autre série en même temps : pas la finale
        if not F:
            continue
        v = collections.Counter(m['dom'] if m['pd'] > m['pe'] else m['ext'] for m in F)
        gagnant, n = v.most_common(1)[0]
        if c == 'N' and n < 4:
            continue                                         # série pas finie (saison en cours)
        out[(c, gagnant)].append(s)
    return out


def grands(M):
    """{(c, code): {'pf': [matchs, victoires] en phase finale, 'ff': [matchs, victoires] au Final Four (EuroLeague),
    'ff_n': participations au Final Four, 'titres': [saisons]}} sur toutes les saisons connues."""
    T = titres(M)
    out = collections.defaultdict(lambda: {'pf': [0, 0], 'ff': [0, 0], 'ff_s': set()})
    for m in M:
        if m['phase'] not in PHASE_FINALE[m['c']]:
            continue
        for code, g in ((m['dom'], m['pd'] > m['pe']), (m['ext'], m['pe'] > m['pd'])):
            x = out[(m['c'], code)]
            x['pf'][0] += 1
            x['pf'][1] += int(g)
            if m['c'] == 'E' and m['phase'] == 'FF':
                x['ff'][0] += 1
                x['ff'][1] += int(g)
                x['ff_s'].add(m['saison'])
    R = {}
    for k in set(out) | set(T):
        x = out.get(k) or {'pf': [0, 0], 'ff': [0, 0], 'ff_s': set()}
        R[k] = {'pf': x['pf'], 'ff': x['ff'], 'ff_n': len(x['ff_s']), 'titres': sorted(T.get(k, []))}
    return R


def tout(brut_europe, brut_nba):
    """(profils {(c, code): profil}, grands {(c, code): …}) à partir des deux dossiers bruts."""
    M = europe(brut_europe) + nba(brut_nba)
    P = {k: x for k, L in par_equipe(M).items() for x in [profil(L, k[1])] if x}
    return P, grands(M)


# ------------------------------------------------------------------------------------------------ affichage (pages, appli)
# Les pages NBA ne montrent aucun nombre suivi de « % » (le % NBA est en rodage, test 806) : pct=False y écrit « 41 sur 51 ».
import html as _html

COMP_NOM = {'E': 'EuroLeague', 'U': 'EuroCup', 'N': 'NBA'}
DEBUT = {'E': '2007-08', 'U': '2007-08', 'N': '2015-16'}
Q = {'fr': {'mt_v': "Quel est le bilan de {nom} quand l'équipe mène à la mi-temps ?",
            'mt_r': "Quel est le bilan de {nom} quand l'équipe est menée à la mi-temps ?",
            'serre': 'Quel est le bilan de {nom} dans les matchs serrés ?',
            'prol': 'Quel est le bilan de {nom} en prolongation ?',
            'q4': 'Combien de fois {nom} remporte le 4e quart-temps ?',
            'b2b': "Comment joue {nom} le lendemain d'un match ?",
            'palm': 'Quel est le palmarès de {nom} en {comp} ?'},
     'en': {'mt_v': "What is {nom}'s record when leading at half-time?",
            'mt_r': "What is {nom}'s record when trailing at half-time?",
            'serre': "What is {nom}'s record in close games?",
            'prol': "What is {nom}'s record in overtime?",
            'q4': 'How often does {nom} win the fourth quarter?',
            'b2b': 'How does {nom} play on the second of back-to-back days?',
            'palm': "What is {nom}'s {comp} record in the big games?"}}
A = {'fr': {'mt_v': '{v} victoires sur {n}{p}, sur les 24 derniers mois.',
            'mt_r': '{v} victoires sur {n}{p} : autant de retours, sur les 24 derniers mois.',
            'serre': "{v} victoires sur {n} matchs finis à 5 points d'écart ou moins{p}, sur les 24 derniers mois.",
            'prol': '{v} victoires sur {n}{p}, sur les 24 derniers mois.',
            'q4': '{v} fois sur {n} matchs{p}, sur les 24 derniers mois.',
            'b2b': "{v} victoires sur {n}{p} en jouant deux jours de suite, contre {vt} sur {nt}{pt} sur l'ensemble de ses matchs."},
     'en': {'mt_v': '{v} wins out of {n}{p}, over the last 24 months.',
            'mt_r': '{v} wins out of {n}{p}: as many comebacks, over the last 24 months.',
            'serre': '{v} wins out of {n} games decided by 5 points or fewer{p}, over the last 24 months.',
            'prol': '{v} wins out of {n}{p}, over the last 24 months.',
            'q4': '{v} times out of {n} games{p}, over the last 24 months.',
            'b2b': '{v} wins out of {n}{p} on back-to-back days, vs {vt} out of {nt}{pt} over all its games.'}}


def _pc(c, L, pct):
    if not pct or not c or not c[0]:
        return ''
    x = round(100 * c[1] / c[0])
    return f' ({x} %)' if L == 'fr' else f' ({x}%)'


def palmares(c, g, L):
    """Une phrase du palmarès (grands rendez-vous), ou ''."""
    if not g:
        return ''
    t, ans = len(g['titres']), ', '.join(str(a + 1) for a in g['titres'])
    v, n = g['pf'][1], g['pf'][0]
    fr = L == 'fr'
    tit = ((f"{t} titre{'s' if t > 1 else ''} ({ans})" if fr else f"{t} title{'s' if t > 1 else ''} ({ans})") if t
           else (f'aucun titre depuis {DEBUT[c]}' if fr else f'no title since {DEBUT[c]}'))
    ff = ((f" · {g['ff_n']} Final Four ({g['ff'][1]} victoire{'s' if g['ff'][1] > 1 else ''}, {g['ff'][0] - g['ff'][1]} défaite{'s' if g['ff'][0] - g['ff'][1] > 1 else ''})" if fr
           else f" · {g['ff_n']} Final Four{'s' if g['ff_n'] > 1 else ''} ({g['ff'][1]}-{g['ff'][0] - g['ff'][1]})") if g.get('ff_n') else '')
    ph = ('play-offs' if c == 'N' else 'phase finale') if fr else ('playoffs' if c == 'N' else 'final phase')
    pf = (f" · {ph} : {v} victoire{'s' if v > 1 else ''}, {n - v} défaite{'s' if n - v > 1 else ''} (saisons {DEBUT[c]} et suivantes)" if fr else f' · {ph}: {v}-{n - v} (since {DEBUT[c]})') if n else ''
    return (tit[0].upper() + tit[1:] + ff + pf + '.')


def qr(c, code, nom, P, G, L='fr', pct=True):
    """[(question, réponse)] du profil et du palmarès d'une équipe."""
    x, g, out = P.get((c, code)), G.get((c, code)), []
    if x:
        for k in ORDRE:
            if k in x:
                out.append((Q[L][k].format(nom=nom), A[L][k].format(v=x[k][1], n=x[k][0], p=_pc(x[k], L, pct), vt=x['tout'][1], nt=x['tout'][0],
                                                                     pt=_pc(x['tout'], L, pct))))
    pa = palmares(c, g, L)
    if pa and (g['pf'][0] or g['titres']):
        out.append((Q[L]['palm'].format(nom=nom, comp=COMP_NOM[c]), pa))
    return out


def bloc_equipe(c, code, nom, P, G, L='fr', pct=True):
    """(HTML du bloc « Le profil de ses matchs », balisage FAQPage ou None) ; ('', None) sans rien à dire."""
    R = qr(c, code, nom, P, G, L, pct)
    if not R:
        return '', None
    e = lambda s: _html.escape(str(s), quote=True)  # noqa: E731
    x = P.get((c, code))
    sub = ((f"Ses {x['n']} matchs des 24 derniers mois, puis son palmarès depuis {DEBUT[c]}. Des résultats seulement : rien ne change dans le % de l'algo."
            if L == 'fr' else f"Its {x['n']} games over the last 24 months, then its record since {DEBUT[c]}. Results only: nothing changes the algo's %.")
           if x else (f'Son palmarès depuis {DEBUT[c]}.' if L == 'fr' else f'Its record since {DEBUT[c]}.'))
    h = (f'<div class="panel"><h2>{"🧩 Le profil de ses matchs" if L == "fr" else "🧩 How its games go"}</h2><p class="sub">{e(sub)}</p>'
         f'<ul class="l">' + ''.join(f'<li><b>{e(q)}</b><br>{e(a)}</li>' for q, a in R) + '</ul></div>')
    ld = {'@context': 'https://schema.org', '@type': 'FAQPage',
          'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in R]}
    return h, ld


def json_app(P, G):
    """Pour l'appli (/basket/profils.json, public : des résultats seulement) : {comp: {code: {lignes…, 'g': palmarès}}}."""
    out = collections.defaultdict(dict)
    for k in set(P) | set(G):
        x = {kk: v for kk, v in (P.get(k) or {}).items() if kk in ORDRE + ('tout', 'n')}
        g = G.get(k)
        if g and (g['pf'][0] or g['titres']):
            x['g'] = {'pf': g['pf'], 'ff': g['ff'], 'ff_n': g['ff_n'], 't': [a + 1 for a in g['titres']]}
        if x:
            out[k[0]][k[1]] = x
    return dict(out)


# ---------------------------------------------------------------------------------------------------- les curiosités
CUR_MIN = {'mt_r': 15, 'serre': 15, 'prol': MIN_PROL, 'q4': 30, 'b2b': 10, 'mt_v': 20}
CUR_ACTIF_J = 150
CUR_TOP = 10
CUR_T = {'fr': {'mt_r': 'Le plus de victoires après avoir été menée à la mi-temps', 'serre': 'La meilleure dans les matchs serrés (5 points ou moins)',
                'prol': 'La meilleure en prolongation', 'q4': 'Celle qui remporte le plus souvent le 4e quart-temps',
                'b2b': "La meilleure le lendemain d'un match", 'mt_v': 'La plus solide quand elle mène à la mi-temps',
                'titres': 'Le plus de titres depuis {d}', 'pf': 'Le meilleur bilan en {ph} depuis {d} (au moins {m} matchs)', 'min': 'au moins {m} cas'},
         'en': {'mt_r': 'Most wins after trailing at half-time', 'serre': 'Best in close games (5 points or fewer)',
                'prol': 'Best in overtime', 'q4': 'Wins the fourth quarter most often',
                'b2b': 'Best on back-to-back days', 'mt_v': 'Most solid when leading at half-time',
                'titres': 'Most titles since {d}', 'pf': 'Best record in the {ph} since {d} (at least {m} games)', 'min': 'at least {m} cases'}}
CUR_PF_MIN = 20


def curiosites(P, G, c, aujourdhui):
    """{type: [(code, taux, n, v)] (10 premiers)} pour une compétition : équipes actives (un match dans les
    CUR_ACTIF_J derniers jours) ; 'titres' : [(code, nombre, [années])] ; 'pf' : bilan en phase finale."""
    j0 = (dt.date.fromisoformat(str(aujourdhui)[:10]) - dt.timedelta(days=CUR_ACTIF_J)).isoformat()
    act = {k[1] for k, x in P.items() if k[0] == c and x.get('fin', '') >= j0}
    out = {}
    for t, m in CUR_MIN.items():
        L = [(k[1], x[t][1] / x[t][0], x[t][0], x[t][1]) for k, x in P.items() if k[0] == c and k[1] in act and t in x and x[t][0] >= m]
        out[t] = sorted(L, key=lambda z: (-z[1], -z[2], z[0]))[:CUR_TOP]
    out['titres'] = sorted([(k[1], len(g['titres']), [a + 1 for a in g['titres']]) for k, g in G.items() if k[0] == c and g['titres']],
                           key=lambda z: (-z[1], -max(z[2]), z[0]))[:CUR_TOP]
    out['pf'] = sorted([(k[1], g['pf'][1] / g['pf'][0], g['pf'][0], g['pf'][1]) for k, g in G.items() if k[0] == c and g['pf'][0] >= CUR_PF_MIN],
                       key=lambda z: (-z[1], -z[2], z[0]))[:CUR_TOP]
    return out


def corps_curiosites(c, P, G, aujourdhui, nom_lien, L='fr', pct=True):
    """Le HTML des curiosités d'une compétition (nom_lien(code) → HTML du nom), ou ''."""
    C = curiosites(P, G, c, aujourdhui)
    X, e = CUR_T[L], (lambda s: _html.escape(str(s), quote=True))
    ph = ('play-offs' if c == 'N' else 'phase finale') if L == 'fr' else ('playoffs' if c == 'N' else 'final phase')
    sur = (lambda v, n: f'{v} sur {n}') if L == 'fr' else (lambda v, n: f'{v} of {n}')
    h = ''
    for t in ('mt_r', 'serre', 'prol', 'q4', 'b2b', 'mt_v', 'pf'):
        if not C.get(t):
            continue
        tit = X['pf'].format(ph=ph, d=DEBUT[c], m=CUR_PF_MIN) if t == 'pf' else X[t] + f' <small>({e(X["min"].format(m=CUR_MIN[t]))})</small>'
        h += (f'<div class="panel"><h3>{tit if t != "pf" else e(tit)}</h3><ol>'
              + ''.join(f'<li>{nom_lien(z[0])} · <b>{e(sur(z[3], z[2]))}</b>{e(_pc([z[2], z[3]], L, pct))}</li>' for z in C[t]) + '</ol></div>')
    if C.get('titres'):
        h += (f'<div class="panel"><h3>{e(X["titres"].format(d=DEBUT[c]))}</h3><ol>'
              + ''.join(f'<li>{nom_lien(z[0])} · <b>{z[1]}</b> <small>({e(", ".join(map(str, z[2])))})</small></li>' for z in C['titres']) + '</ol></div>')
    return h
