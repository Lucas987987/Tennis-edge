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



# ---------------------------------------------------------------------------------------------------- face-à-face
def face_a_face(M, equipes, n_derniers=3):
    """894 (Lucas : « comparer deux équipes de basket ») : pour chaque paire d'équipes de `equipes` ({(c, code)}), dans
    la même compétition : {c: {'A|B' (codes triés): [victoires de A, victoires de B, [[date, points A, points B, A à
    domicile (1/0)], … les n_derniers plus récents]]}} sur toutes les saisons connues (depuis DEBUT). Des résultats."""
    out = collections.defaultdict(dict)
    for m in M:
        c, a, b = m['c'], m['dom'], m['ext']
        if (c, a) not in equipes or (c, b) not in equipes or a == b:
            continue
        x, y = sorted((a, b))
        px, py = (m['pd'], m['pe']) if x == a else (m['pe'], m['pd'])
        f = out[c].setdefault(f'{x}|{y}', [0, 0, []])
        f[0 if px > py else 1] += 1
        f[2].append([m['date'], px, py, int(x == a)])
        if len(f[2]) > n_derniers:
            f[2] = f[2][-n_derniers:]
    return {c: dict(v) for c, v in out.items()}


# 894 : la page « Comparer deux équipes » (/basket/comparer, /nba/comparer). Les données de la page (équipes, liens,
# face-à-face) sont dans la page (<script type="application/json" id="cmp-d">) ; le profil des matchs et le palmarès
# viennent de /basket/profils.json. pct=False (NBA, % en rodage sur les pages) : « 41 sur 51 », jamais de %.
CMP_JS = r"""(function(){
var el=document.getElementById('cmp-d');if(!el)return;
var D=JSON.parse(el.textContent),fr=document.documentElement.lang!=='en',PF=null;
function tx(a,b){return fr?a:b;}
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
var LIG=[['mt_v','En tête à la mi-temps → victoire','Leading at half-time → win'],['mt_r','Menée à la mi-temps → victoire','Trailing at half-time → win'],
['serre','Matchs serrés (5 points ou moins)','Close games (5 points or fewer)'],['prol','Prolongations','Overtime'],
['q4','4e quart-temps gagné','Fourth quarter won'],['b2b','Le lendemain d’un match','Back-to-back days'],['tout','Tous les matchs','All games']];
var sc=document.getElementById('cmp-c'),sa=document.getElementById('cmp-a'),sb=document.getElementById('cmp-b'),out=document.getElementById('cmp-r');
var q=new URLSearchParams(location.search);
function choisi(s){var o=s.options[s.selectedIndex];return o?o.getAttribute('data-c'):'';}
function remplir(s,c,code){var T=D.c[c].t;s.innerHTML=T.map(function(t){return '<option data-c="'+esc(t[0])+'"'+(t[0]===code?' selected':'')+'>'+esc(t[1])+'</option>';}).join('');}
function comp(){return sc?choisi(sc):Object.keys(D.c)[0];}
function init(){var c=q.get('c')&&D.c[q.get('c')]?q.get('c'):Object.keys(D.c)[0];
 if(sc){sc.innerHTML=Object.keys(D.c).map(function(k){return '<option data-c="'+k+'"'+(k===c?' selected':'')+'>'+esc(D.c[k].nom)+'</option>';}).join('');}
 var T=D.c[c].t;remplir(sa,c,q.get('a')||(T[0]||[])[0]);remplir(sb,c,q.get('b')||(T[1]||[])[0]);}
FORMAT
function nomDe(c,code){var t=D.c[c].t.filter(function(x){return x[0]===code;})[0];return t?t:[code,code,''];}
function dessiner(){var c=comp(),a=choisi(sa),b=choisi(sb);if(!a||!b)return;
 try{history.replaceState(null,'','?c='+c+'&a='+a+'&b='+b);}catch(e){}
 var A=nomDe(c,a),B=nomDe(c,b),pa=PF&&PF[c]?PF[c][a]:null,pb=PF&&PF[c]?PF[c][b]:null;
 var h='<table class="t"><tr><th></th><th><a href="'+esc(A[2])+'">'+esc(A[1])+'</a></th><th><a href="'+esc(B[2])+'">'+esc(B[1])+'</a></th></tr>';
 LIG.forEach(function(l){var x=pa&&pa[l[0]],y=pb&&pb[l[0]];if(x||y)h+='<tr><td>'+tx(l[1],l[2])+'</td><td>'+cellule(x)+'</td><td>'+cellule(y)+'</td></tr>';});
 function ti(p){return p&&p.g&&p.g.t&&p.g.t.length?'<b>'+p.g.t.length+'</b> <small>'+p.g.t.slice(-3).join(', ')+'</small>':'—';}
 function pf(p){return p&&p.g&&p.g.pf&&p.g.pf[0]?'<b>'+p.g.pf[1]+'-'+(p.g.pf[0]-p.g.pf[1])+'</b>':'—';}
 function ff(p){return p&&p.g&&p.g.ff_n?'<b>'+p.g.ff_n+'</b>':'—';}
 h+='<tr><td>'+tx('Titres','Titles')+'</td><td>'+ti(pa)+'</td><td>'+ti(pb)+'</td></tr>';
 h+='<tr><td>'+D.c[c].phase+'</td><td>'+pf(pa)+'</td><td>'+pf(pb)+'</td></tr>';
 if(c==='E')h+='<tr><td>Final Four</td><td>'+ff(pa)+'</td><td>'+ff(pb)+'</td></tr>';
 h+='</table>';
 if(a===b){h='<p>'+tx('Choisis deux équipes différentes.','Pick two different teams.')+'</p>';}
 else{var k=a<b?a+'|'+b:b+'|'+a,f=(D.c[c].h2h||{})[k];
  if(f){var va=a<b?f[0]:f[1],vb=a<b?f[1]:f[0];
   h+='<h2>'+tx('Face-à-face','Head to head')+'</h2><p><b>'+esc(A[1])+' '+va+' – '+vb+' '+esc(B[1])+'</b> <small>'+tx('depuis ','since ')+D.c[c].debut+'</small></p><ul>';
   f[2].slice().reverse().forEach(function(m){var x=a<b?a:b,y=a<b?b:a,dom=m[3]?x:y,ext=m[3]?y:x,sd=m[3]?m[1]:m[2],se=m[3]?m[2]:m[1];
    h+='<li>'+esc(m[0])+' · '+esc(nomDe(c,dom)[1])+' '+sd+' – '+se+' '+esc(nomDe(c,ext)[1])+'</li>';});
   h+='</ul>';}
  else h+='<p>'+tx('Pas encore de face-à-face entre ces deux équipes dans nos données.','No head-to-head between these two teams in our data yet.')+'</p>';}
 out.innerHTML=h;}
init();
if(sc)sc.addEventListener('change',function(){var c=comp(),T=D.c[c].t;remplir(sa,c,(T[0]||[])[0]);remplir(sb,c,(T[1]||[])[0]);dessiner();});
sa.addEventListener('change',dessiner);sb.addEventListener('change',dessiner);
fetch('/basket/profils.json').then(function(r){return r.ok?r.json():null;}).then(function(P){PF=P||{};dessiner();}).catch(function(){PF={};dessiner();});
})();"""
CMP_FMT_PCT = "function cellule(c){return c?'<b>'+Math.round(100*c[1]/c[0])+' %</b> <small>'+c[1]+'/'+c[0]+'</small>':'—';}"
CMP_FMT_N = "function cellule(c){return c?'<b>'+c[1]+'</b> <small>'+tx('sur ','of ')+c[0]+'</small>':'—';}"


def comparer_js(pct=True):
    """894 : le script de la page Comparer (avec ou sans %)."""
    return CMP_JS.replace('FORMAT', CMP_FMT_PCT if pct else CMP_FMT_N)


def comparer_corps(donnees, L, intro, pied):
    """894 : le corps HTML de la page Comparer : choix (compétition si plusieurs, équipe A, équipe B), résultat rempli par
    le script, données de la page en JSON. Sans script : la liste des équipes (liens) reste lisible."""
    multi = len(donnees['c']) > 1
    lab = (lambda f, e_: f if L == 'fr' else e_)
    sel = ((f'<label>{lab("Compétition", "Competition")} <select id="cmp-c"></select></label> ' if multi else '')
           + f'<label>{lab("Équipe", "Team")} 1 <select id="cmp-a"></select></label> '
           + f'<label>{lab("Équipe", "Team")} 2 <select id="cmp-b"></select></label>')
    liste = ''.join(f'<h2>{_html.escape(x["nom"])}</h2><p>' + ' · '.join(f'<a href="{_html.escape(t[2])}">{_html.escape(t[1])}</a>' for t in x['t']) + '</p>'
                    for x in donnees['c'].values())
    data = json.dumps(donnees, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    return (f'{intro}<div class="carte" style="padding:12px">{sel}</div><div id="cmp-r"><noscript>{liste}</noscript></div>'
            f'<p class="sub">{pied}</p><script type="application/json" id="cmp-d">{data}</script>')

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
