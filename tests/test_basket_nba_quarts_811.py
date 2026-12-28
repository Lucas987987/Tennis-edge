"""811 : LES QUARTS-TEMPS NBA — la collecte garde les scores par quart-temps (« quarts »), un mode « --quarts »
reprenable les reprend pour les matchs déjà collectés, les pages de match les affichent, et la page en direct reçoit le
repère historique NBA (même forme que l'Europe). Hors réseau, avec de fausses réponses à la forme d'ESPN que lit déjà
collecte_nba.py (linescores des deux équipes dans le tableau du jour et dans l'en-tête du résumé)."""
import gzip
import html
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
sys.path.insert(0, str(R / 'basket'))
import collecte_nba as C  # noqa: E402
import pages_nba as PN  # noqa: E402


def lignes(*pts, cle='value'):
    return [{cle: (float(p) if cle == 'value' else str(p)), 'period': i + 1} for i, p in enumerate(pts)]


def equipe(cote, code, pts, cle='value', score=True):
    c = {'homeAway': cote, 'team': {'abbreviation': code}, 'linescores': lignes(*pts, cle=cle)}
    if score:
        c['score'] = str(sum(pts))
    return c


def evenement(eid, date, dom, ext, qd, qe, fini=True, cle='value'):
    return {'id': eid, 'date': date, 'name': f'{ext} at {dom}', 'season': {'year': 2016, 'type': 2},
            'competitions': [{'date': date, 'competitors': [equipe('home', dom, qd, cle), equipe('away', ext, qe, cle)],
                              'status': {'period': len(qd), 'type': {'completed': fini, 'state': 'post' if fini else 'in',
                                                                    'name': 'STATUS_FINAL' if fini else 'STATUS_IN_PROGRESS'}}}]}


def joueur(pid, pts, mn=48):
    return {'athlete': {'id': pid, 'displayName': 'Joueur ' + pid}, 'starter': True,
            'stats': [str(mn), '8-15', '1-4', '2-2', '1', '4', '5', '3', '1', '0', '2', '3', '+5', str(pts)]}


def resume(dom, ext, qd, qe, cle='displayValue', avec_lignes=True):
    cpt = [equipe('home', dom, qd, cle), equipe('away', ext, qe, cle)]
    if not avec_lignes:
        for c in cpt:
            del c['linescores']
    return {'header': {'competitions': [{'date': '2015-11-02T00:30Z', 'competitors': cpt, 'status': {'period': len(qd)}}]},
            'boxscore': {'players': [{'team': {'abbreviation': code}, 'statistics': [{'labels': C.ORDRE_ESPN, 'athletes': [
                joueur(code + '1', sum(q) - 20, 125), joueur(code + '2', 20, 125)]}]} for code, q in ((dom, qd), (ext, qe))]}}


# ------------------------------------------------------------------------------------------------- lecteur
def test_quarts_lus_dans_le_resume_et_dans_le_tableau():
    m = C.lire_resume(resume('BOS', 'NY', (28, 30, 25, 27), (22, 31, 29, 20)))
    assert m['quarts'] == [[28, 22], [30, 31], [25, 29], [27, 20]] and (m['pd'], m['pe'], m['prol']) == (110, 102, 0)
    p = C.lire_resume(resume('LAL', 'GS', (30, 25, 25, 20, 10, 12), (25, 25, 25, 25, 10, 9), cle='value'))
    assert p['quarts'][4:] == [[10, 10], [12, 9]] and p['prol'] == 2 and len(p['quarts']) == 6          # prolongations à la suite
    T = C.lire_tableau({'events': [evenement('1', '2015-11-02T00:30Z', 'BOS', 'NY', (28, 30, 25, 27), (22, 31, 29, 20)),
                                   evenement('2', '2015-11-02T03:00Z', 'LAL', 'GS', (30, 25), (25, 25), fini=False),
                                   evenement('3', '2015-11-02T01:00Z', 'MIA', 'ORL', (20, 20, 20, 20), (25, 25, 25, 24), cle='displayValue')]})
    assert T[0]['quarts'] == [[28, 22], [30, 31], [25, 29], [27, 20]] and T[2]['quarts'][3] == [20, 24]
    assert 'quarts' not in T[1]                                          # match en cours : rien de gardé


def test_lecteur_defensif():
    ok_d, ok_e = equipe('home', 'BOS', (28, 30, 25, 27)), equipe('away', 'NY', (22, 31, 29, 20))
    assert C.lire_quarts(ok_d, ok_e) == [[28, 22], [30, 31], [25, 29], [27, 20]]
    assert C.lire_quarts(ok_d, ok_e, 110, 102) is not None
    assert C.lire_quarts(ok_d, ok_e, 111, 102) is None                   # la somme n'est pas le score final
    assert C.lire_quarts(ok_d, equipe('away', 'NY', (22, 31, 29))) is None                               # pas autant de périodes
    assert C.lire_quarts(equipe('home', 'BOS', (60, 50)), equipe('away', 'NY', (52, 50))) is None      # moins de 4 périodes
    assert C.lire_quarts(equipe('home', 'BOS', (28, 30, 25, 27), score=False), ok_e) is None            # sans score : pas de contrôle possible
    for casse in (None, 'x', 3, [], {}, {'linescores': 'x'}, {'linescores': [None, 3, 'x', {}]}, {'linescores': [{'value': 'x'}] * 4},
                  {'linescores': [{'value': True}] * 4, 'score': '4'}, {'linescores': [{'value': -3}] * 4, 'score': '-12'},
                  {'linescores': [{'value': 27.5}] * 4, 'score': '110'}, {'linescores': [{'value': float('nan')}] * 4},
                  {'linescores': [{'displayValue': '25'}] * 4, 'score': {'x': 1}}, {'linescores': [{'value': 25}] * 4, 'score': None}):
        assert C.lire_quarts(casse, ok_e) is None and C.lire_quarts(ok_d, casse) is None
    assert C.points_periodes({'linescores': [{'displayValue': ' 31 '}, {'value': 20.0, 'displayValue': '99'}]}) == [31, 20]
    # un résumé sans linescores, ou dont les périodes ne font pas le score : le match est lu, sans « quarts »
    assert 'quarts' not in C.lire_resume(resume('BOS', 'NY', (28, 30, 25, 27), (22, 31, 29, 20), avec_lignes=False))
    faux = resume('BOS', 'NY', (28, 30, 25, 27), (22, 31, 29, 20))
    faux['header']['competitions'][0]['competitors'][0]['linescores'][0]['displayValue'] = '99'
    assert 'quarts' not in C.lire_resume(faux)
    for q in (None, 'x', [], [[1, 2]] * 3, [[25, 25], [25, 25], [25, 25], [25]], [[25, 25]] * 4 + [None]):
        assert not C.quarts_valides(q, 100, 100)
    assert C.quarts_valides([[25, 25]] * 4, 100, 100) and not C.quarts_valides([[25, 25]] * 4, 100, 101)
    assert not C.quarts_valides([['a', 1]] * 4, 100, 100)


def test_collecte_normale_garde_les_quarts_sans_requete_de_plus(tmp_path, monkeypatch):
    import datetime as dt
    monkeypatch.setattr(C, 'BRUT', str(tmp_path))
    ev = [evenement('11', '2015-11-02T00:30Z', 'BOS', 'NY', (28, 30, 25, 27), (22, 31, 29, 20)),
          evenement('12', '2015-11-02T02:00Z', 'LAL', 'GS', (30, 25, 25, 20), (25, 25, 25, 24))]
    R_ = {'11': resume('BOS', 'NY', (28, 30, 25, 27), (22, 31, 29, 20)),
          '12': resume('LAL', 'GS', (30, 25, 25, 20), (25, 25, 25, 24), avec_lignes=False)}      # le résumé se tait : le tableau le dit
    vus = []

    def get(url):
        vus.append(url)
        if 'summary' in url:
            return 200, json.dumps(R_[url.split('=')[1]])
        return 200, json.dumps({'events': ev if url.endswith('20151101') else []})

    C.collecter(minutes=1, aujourd_hui=dt.date(2015, 11, 6), get=get, journal=lambda *_: None, depuis=dt.date(2015, 11, 1))
    M = C.lire_saison(2015)['matchs']
    assert M['11']['quarts'] == [[28, 22], [30, 31], [25, 29], [27, 20]] and M['12']['quarts'] == [[30, 25], [25, 25], [25, 25], [20, 24]]
    assert sum('summary' in u for u in vus) == 2                         # une feuille par match, comme avant : rien de plus


# ------------------------------------------------------------------------------------------------- --quarts
def ancien(date, dom, ext, pd_, pe, **kw):
    return {'date': date, 'type': 'reguliere', 'dom': dom, 'ext': ext, 'pd': pd_, 'pe': pe, 'prol': 0, 'joueurs': {}, 'absents': {},
            'blesses': {}, **kw}


def monde_ancien(tmp_path, monkeypatch):
    monkeypatch.setattr(C, 'BRUT', str(tmp_path))
    C.ecrire_saison({'saison': 2015, 'matchs': {
        '1': ancien('2015-11-02T00:30Z', 'BOS', 'NY', 110, 102),          # soir du 1er en Amérique
        '2': ancien('2015-11-02T03:30Z', 'LAL', 'GS', 100, 99),           # idem (22 h 30 à New York)
        '3': ancien('2015-11-02T23:00Z', 'MIA', 'ORL', 90, 99),           # soir du 2
        '4': ancien('2015-11-03T00:00Z', 'DEN', 'UTAH', 101, 95),         # soir du 2, absent du tableau → résumé
        '5': ancien('2015-11-03T01:00Z', 'CHI', 'DET', 88, 80),           # soir du 2, nulle part → essai_quarts
        '6': ancien('2015-11-04T00:00Z', 'SA', 'OKC', 100, 100, quarts=[[25, 25]] * 4)}})       # déjà rempli : pas redemandé
    C.ecrire_saison({'saison': 2016, 'matchs': {'7': ancien('2016-10-26T00:00Z', 'CLE', 'NY', 117, 88)}})
    tableaux = {
        '20151101': [evenement('1', '2015-11-02T00:30Z', 'BOS', 'NY', (28, 30, 25, 27), (22, 31, 29, 20)),
                     evenement('2', '2015-11-02T03:30Z', 'LAL', 'GS', (30, 25, 25, 20), (25, 25, 25, 24))],
        '20151102': [evenement('3', '2015-11-02T23:00Z', 'MIA', 'ORL', (20, 20, 25, 25), (25, 25, 25, 24)),
                     evenement('5', '2015-11-03T01:00Z', 'CHI', 'DET', (20, 20, 20, 20), (20, 20, 20, 20))],   # ne fait pas 88-80
        '20161025': [evenement('7', '2016-10-26T00:00Z', 'CLE', 'NY', (28, 20, 34, 35), (18, 27, 19, 24))]}
    resumes = {'4': resume('DEN', 'UTAH', (25, 25, 25, 26), (20, 25, 25, 25)), '5': resume('CHI', 'DET', (22, 22, 22, 22), (20, 20, 20, 20), avec_lignes=False)}
    return tableaux, resumes


def test_reprise_un_tableau_par_jour_puis_le_resume(tmp_path, monkeypatch):
    tableaux, resumes = monde_ancien(tmp_path, monkeypatch)
    vus, journal = [], []

    def get(url):
        vus.append(url.split('/nba/')[1])
        if 'summary' in url:
            return 200, json.dumps(resumes[url.split('=')[1]])
        return 200, json.dumps({'events': tableaux.get(url[-8:], [])})

    r = C.collecter_quarts(minutes=1, get=get, journal=journal.append)
    assert vus == ['scoreboard?dates=20151101', 'scoreboard?dates=20151102', 'summary?event=4', 'summary?event=5', 'scoreboard?dates=20161025']
    assert r == {'remplis': 5, 'sans': 1, 'restent': 0, 'requetes': 5}
    M = C.lire_saison(2015)['matchs']
    assert M['1']['quarts'] == [[28, 22], [30, 31], [25, 29], [27, 20]] and M['2']['quarts'][3] == [20, 24]
    assert M['3']['quarts'][0] == [20, 25] and M['4']['quarts'] == [[25, 20], [25, 25], [25, 25], [26, 25]]
    assert 'quarts' not in M['5'] and M['5']['essai_quarts'] == 1 and M['6']['quarts'] == [[25, 25]] * 4
    assert C.lire_saison(2016)['matchs']['7']['quarts'][3] == [35, 24]
    assert M['1']['pd'] == 110 and M['1']['joueurs'] == {} and M['1']['type'] == 'reguliere'      # rien d'autre ne change
    assert 'TERMINÉ' in journal[-1] and 'Saison 2015 : 4 matchs' in journal[0]
    # relancé : plus rien à demander, les fichiers ne bougent pas
    avant = (tmp_path / 'NBA2015.json.gz').read_bytes()
    vus.clear()
    assert C.collecter_quarts(minutes=1, get=get, journal=lambda *_: None)['requetes'] == 0 and vus == []
    assert (tmp_path / 'NBA2015.json.gz').read_bytes() == avant
    assert C.jour_espn('2015-11-02T03:30Z').isoformat() == '2015-11-01' and C.jour_espn('2015-12-25T17:00Z').isoformat() == '2015-12-25'
    assert C.jour_espn('x') is None and C.jour_espn(None) is None


def test_reprise_reprenable_temps_panne_et_429(tmp_path, monkeypatch):
    tableaux, resumes = monde_ancien(tmp_path, monkeypatch)

    def get(url):
        if 'summary' in url:
            return 200, json.dumps(resumes[url.split('=')[1]])
        return 200, json.dumps({'events': tableaux.get(url[-8:], [])})

    # temps écoulé d'emblée : rien n'est demandé, tout reste à faire
    r = C.collecter_quarts(minutes=-1, get=get, journal=lambda *_: None)
    assert r['requetes'] == 0 and r['remplis'] == 0 and r['restent'] == 6
    # une panne (tableau illisible) ne marque RIEN : le jour sera redemandé
    r = C.collecter_quarts(minutes=1, get=lambda url: (500, ''), journal=lambda *_: None)
    assert r['remplis'] == 0 and r['sans'] == 0 and r['restent'] == 6
    assert all('essai_quarts' not in m for m in C.lire_saison(2015)['matchs'].values())
    # 429 au 2e tableau : ce qui est lu est écrit, arrêt propre, la suite au passage suivant
    n = []

    def get429(url):
        n.append(url)
        if len(n) == 2:
            raise C.TropDeRequetes()
        return get(url)

    journal = []
    r = C.collecter_quarts(minutes=1, get=get429, journal=journal.append)
    assert r['remplis'] == 2 and r['restent'] == 4 and '429' in journal[-1] and 'RESTE 4' in journal[-1] and len(n) == 2
    assert 'quarts' in C.lire_saison(2015)['matchs']['1'] and 'quarts' not in C.lire_saison(2016)['matchs']['7']
    r = C.collecter_quarts(minutes=1, get=get, journal=journal.append)
    assert r['remplis'] == 3 and r['sans'] == 1 and r['restent'] == 0
    # un résumé illisible (panne) non plus ne marque rien
    C.ecrire_saison({'saison': 2017, 'matchs': {'9': ancien('2017-11-03T00:00Z', 'DEN', 'UTAH', 101, 95)}})
    r = C.collecter_quarts(minutes=1, get=lambda url: (500, '') if 'summary' in url else (200, '{"events": []}'), journal=lambda *_: None)
    assert r['restent'] == 1 and 'essai_quarts' not in C.lire_saison(2017)['matchs']['9']


def test_reparation_garde_les_quarts(tmp_path, monkeypatch):
    import time
    monkeypatch.setattr(C, 'BRUT', str(tmp_path))
    C.ecrire_saison({'saison': 2015, 'matchs': {'1': {**ancien('2015-11-02T00:30Z', 'BOS', 'NY', 110, 102, quarts=[[28, 22], [30, 31], [25, 29], [27, 20]]),
                                                       'joueurs': {'BOS': [['a', 'A', 1, 240, 0] + [0] * 15], 'NY': [['b', 'B', 1, 240, 0] + [0] * 15]}}}})
    saisons, modif = {}, set()
    C.reparer(saisons, modif, time.time() + 60, lambda url: (200, json.dumps(resume('BOS', 'NY', (28, 30, 25, 27), (22, 31, 29, 20), avec_lignes=False))),
              lambda *_: None)
    m = saisons[2015]['matchs']['1']
    assert C.coherent(m) and m['quarts'] == [[28, 22], [30, 31], [25, 29], [27, 20]]


def test_options_et_workflow():
    src = (R / 'basket/nba/collecte_nba.py').read_text(encoding='utf-8')
    assert "'--quarts'" in src and 'collecter_quarts(o.minutes)' in src
    w = (R / '.github/workflows/basket_nba_collecte.yml').read_text(encoding='utf-8')
    assert re.search(r"workflow_dispatch:\n    inputs:\n      mode:\n.*\n        type: choice\n        default: normal\n        options:\n          - normal\n          - quarts\n", w)
    assert "MODE: ${{ github.event.inputs.mode || 'normal' }}" in w and 'if [ "$MODE" = "quarts" ]; then' in w
    assert 'collecte_nba.py --quarts --minutes 35' in w
    # le fonctionnement normal est intact : mêmes horaires, même commande, mêmes secrets, mêmes étapes après
    for x in ("cron: '37 */3 * * *'", "cron: '50 22 * * *'", "cron: '35 23 * * *'",
              'python basket/nba/collecte_nba.py --minutes 35 --echantillon /tmp/nba_echantillon', 'git add -- basket/nba/brut basket/nba/blessures',
              'python basket/nba/fantome_nba.py', 'python basket/nba/previsions_nba.py', 'python basket/nba/pages_nba.py basket/nba/brut --une-fois-par-jour 12 $FORCER'):
        assert x in w, x
    # 1043 : le radar privé des repères joueurs ajoute les deux secrets du Telegram privé (son étape seulement)
    assert sorted(set(re.findall(r'secrets\.(\w+)', w.replace('secrets.TELEGRAM_SITE_CHAT_ID || ', '')))) == ['R2_ACCESS_KEY_ID', 'R2_ENDPOINT', 'R2_SECRET_ACCESS_KEY',
                                                             'TELEGRAM_CHAT_ID', 'TELEGRAM_TOKEN']
    assert w.index('--quarts --minutes 35') < w.index('Publier les feuilles')       # la reprise est publiée par la même étape
    assert '\t' not in w


# ------------------------------------------------------------------------------------------------- pages
def test_page_de_match_avec_et_sans_quarts(tmp_path):
    import test_basket_nba_pages_806 as T6
    matchs = json.loads(json.dumps(T6.MATCHS))
    matchs['401000006']['quarts'] = [[30, 28], [29, 31], [30, 30], [30, 31]]                    # 119-120
    matchs['401000004']['quarts'] = [[30, 30], [30, 30], [30, 30], [20, 20], [10, 10], [11, 9]]  # 131-129, 2 prolongations
    matchs['401000001']['quarts'] = [[30, 28], [29, 31], [30, 30], [30, 31]]                    # ne fait pas 110-101 : pas affiché
    matchs['401000003']['quarts'] = 'x'
    d = tmp_path / 'brut'
    d.mkdir()
    with gzip.open(d / 'NBA2026.json.gz', 'wt', encoding='utf-8') as f:
        json.dump({'saison': 2026, 'matchs': matchs}, f)
    G = PN.generer(str(d), T6.A_VENIR, T6.MAINTENANT)
    fr, en = G['nba/match/pelicans-warriors-2026-12-08.html'], G['en/nba/match/pelicans-warriors-2026-12-08.html']
    assert ('<table><tr><th>Équipe</th><th>QT1</th><th>QT2</th><th>QT3</th><th>QT4</th><th>Total</th></tr>'
            '<tr><td>New Orleans Pelicans</td><td>30</td><td>29</td><td>30</td><td>30</td><td><b>119</b></td></tr>'
            '<tr><td>Golden State Warriors</td><td>28</td><td>31</td><td>30</td><td>31</td><td><b>120</b></td></tr></table>') in fr
    assert '<th>Team</th><th>Q1</th><th>Q2</th><th>Q3</th><th>Q4</th><th>Total</th>' in en and 'QT1' not in en
    pr = G['nba/match/pelicans-knicks-2026-11-10.html']
    assert '<th>QT4</th><th>Prol. 1</th><th>Prol. 2</th><th>Total</th>' in pr and '<td>11</td><td><b>131</b>' in pr
    assert '<th>Q4</th><th>OT1</th><th>OT2</th>' in G['en/nba/match/pelicans-knicks-2026-11-10.html']
    for sans in ('nba/match/pelicans-lakers-2026-10-22.html', 'nba/match/pelicans-spurs-2026-11-02.html', 'nba/match/celtics-pelicans-2026-10-24.html'):
        assert 'QT1' not in G[sans] and 'Résultat :' in html.unescape(G[sans])
    assert PN.quarts_de({'quarts': [[25, 25]] * 4}, 100, 100) == ([25] * 4, [25] * 4)
    for q in (None, [], [[25, 25]] * 3, [[25, 25, 1]] * 4, [[25, 'x']] * 4, [[25, 25]] * 3 + [[26, 25]], [[-5, 25], [55, 25], [25, 25], [25, 25]]):
        assert PN.quarts_de({'quarts': q}, 100, 100) is None


# ------------------------------------------------------------------------------------------------- repère historique
def saison_brute(d, s, matchs):
    with gzip.open(d / f'NBA{s}.json.gz', 'wt', encoding='utf-8') as f:
        json.dump({'saison': s, 'matchs': matchs}, f)


def test_historique_des_saisons_terminees(tmp_path):
    N = pytest.importorskip('previsions_nba')
    q = lambda *L: [list(x) for x in L]
    saison_brute(tmp_path, 2015, {
        'a': ancien('', 'BOS', 'NY', 110, 102, quarts=q((28, 22), (30, 31), (25, 29), (27, 20))),      # +6, +5, +1 : le meneur gagne
        'b': ancien('', 'LAL', 'GS', 100, 99, quarts=q((30, 25), (25, 25), (25, 25), (20, 24))),       # +5, +5, +5 : gagne
        'c': ancien('', 'MIA', 'ORL', 90, 99, quarts=q((20, 25), (20, 25), (25, 25), (25, 24))),       # −5, −10, −10 : l'extérieur mène et gagne
        'd': ancien('', 'DEN', 'UTAH', 101, 95, quarts=q((20, 40), (25, 25), (30, 15), (26, 15))),     # −20, −20, −5 : le meneur PERD
        'e': ancien('', 'CHI', 'DET', 105, 100, quarts=q((25, 25), (25, 26), (25, 25), (20, 14), (10, 10))),   # 0, −1, −1 puis prolongation
        'f': ancien('', 'SA', 'OKC', 100, 90),                                                              # sans quarts
        'g': ancien('', 'SA', 'OKC', 100, 90, quarts=q((25, 25), (25, 25), (25, 25), (26, 15))),          # ne fait pas le score
        'h': ancien('', 'EAST', 'WEST', 100, 90, quarts=q((40, 20), (20, 20), (20, 25), (20, 25)), etoiles=True),
        'i': ancien('', 'SA', 'OKC', 100, 90, quarts='x'), 'j': 'x'})
    saison_brute(tmp_path, 2026, {'z': ancien('', 'BOS', 'NY', 110, 102, quarts=q((28, 22), (30, 31), (25, 29), (27, 20)))})   # saison en cours
    (tmp_path / 'NBA2014.json.gz').write_bytes(b'pas du gzip')
    H = N.historique_quarts(str(tmp_path), 2026)
    assert sorted(H) == ['1', '2', '3'] and [x[:2] for x in H['1']] == [[1, 4], [5, 9], [10, 14], [15, 19], [20, 999]]
    assert H['1'] == [[1, 4, 0, 0], [5, 9, 3, 3], [10, 14, 0, 0], [15, 19, 0, 0], [20, 999, 1, 0]]
    assert H['2'] == [[1, 4, 1, 0], [5, 9, 2, 2], [10, 14, 1, 1], [15, 19, 0, 0], [20, 999, 1, 0]]
    assert H['3'] == [[1, 4, 2, 1], [5, 9, 2, 1], [10, 14, 1, 1], [15, 19, 0, 0], [20, 999, 0, 0]]
    assert json.loads(json.dumps(H)) == H
    assert N.historique_quarts(str(tmp_path), 2015) is None             # aucune saison terminée
    assert N.historique_quarts(str(tmp_path / 'vide'), 2026) is None and N.historique_quarts(str(tmp_path), None) is None
    vide = tmp_path / 'sans'
    vide.mkdir()
    saison_brute(vide, 2015, {'f': ancien('', 'SA', 'OKC', 100, 90)})
    assert N.historique_quarts(str(vide), 2026) is None                 # aucun quart-temps connu : rien (la page n'affiche rien)
    src = (R / 'basket/nba/previsions_nba.py').read_text(encoding='utf-8')
    assert "doc['reperes'].setdefault(COMP, {})['direct'] = {'historique': hq}" in src and 'if hq:' in src
    assert N.AVANCES_NBA == ((1, 4), (5, 9), (10, 14), (15, 19), (20, 999))


def test_document_nba_avec_et_sans_repere(monkeypatch, capsys, tmp_path):
    pytest.importorskip('numpy')
    import test_basket_nba_previsions_801 as T1
    sortie, _ = T1.lancer(monkeypatch, capsys, tmp_path)
    doc = json.loads(sortie.read_text(encoding='utf-8'))
    assert 'direct' not in doc['reperes']['N'] and 'terrain_pts' in doc['reperes']['N']        # pas de quarts-temps : rien
    # une saison terminée avec ses quarts-temps : le repère est publié, dans le document complet et le libre
    saison_brute(tmp_path / 'brut', 2015, {'a': ancien('2015-11-02T00:30Z', 'BOS', 'NY', 110, 102, quarts=[[28, 22], [30, 31], [25, 29], [27, 20]])})
    N = T1.N
    c = T1.monde()
    assert N.main([str(sortie), '--brut', str(tmp_path / 'brut'), '--blessures', str(tmp_path / 'bl')], c['maintenant']) == 0
    for f in (sortie, sortie.with_name('apercu_libre.json')):
        d = json.loads(f.read_text(encoding='utf-8'))['reperes']['N']
        assert d['direct'] == {'historique': {'1': [[1, 4, 0, 0], [5, 9, 1, 1], [10, 14, 0, 0], [15, 19, 0, 0], [20, 999, 0, 0]],
                                              '2': [[1, 4, 0, 0], [5, 9, 1, 1], [10, 14, 0, 0], [15, 19, 0, 0], [20, 999, 0, 0]],
                                              '3': [[1, 4, 1, 1], [5, 9, 0, 0], [10, 14, 0, 0], [15, 19, 0, 0], [20, 999, 0, 0]]}}
        assert 'terrain_pts' in d


# ------------------------------------------------------------------------------------------------- la page
PAGE = (R / 'algo/basket.html').read_text(encoding='utf-8')


def test_ligne_historique_nba_dans_la_page():
    assert "depuis ${m.comp === 'N' ? 2015 : 2008}" in PAGE and "since ${m.comp === 'N' ? 2015 : 2008}" in PAGE
    assert 'depuis 2008' not in PAGE and 'since 2008' not in PAGE
    if not shutil.which('node'):
        pytest.skip('node absent')
    debut, fin = PAGE.index('function tempsDirect(d)'), PAGE.index('function tableQuarts(m, d)')
    hist = [[1, 4, 900, 520], [5, 9, 800, 560], [10, 14, 500, 410], [15, 19, 20, 19], [20, 999, 150, 146]]
    js = f"""
let EN = false;
const tx = (fr, en) => EN ? en : fr;
const ordEn = n => n + (['th', 'st', 'nd', 'rd'][n % 10] || 'th');
const esc = s => String(s == null ? '' : s);
const titre = s => String(s || ''), nq = titre;
const COMP = {{ E: 'EuroLeague', U: 'EuroCup', N: 'NBA' }};
let D = {{ reperes: {{ N: {{ terrain_pts: 2.1, direct: {{ historique: {{ '1': {json.dumps(hist)}, '2': {json.dumps(hist)}, '3': {json.dumps(hist)} }} }} }},
                       E: {{ direct: {{ k_score: 0, historique: {{ '1': {json.dumps(hist)} }} }} }} }} }};
const REP = c => (D.reperes || {{}})[c] || {{}};
{PAGE[debut:fin]}
const m = {{ comp: 'N', dom: {{ nom: 'Boston Celtics' }}, ext: {{ nom: 'New York Knicks' }}, score_dom: 112, score_ext: 108 }};
const out = {{}};
out.q2 = ligneHistorique(m, {{ nba: true, a: 30, b: 23, q: 2, t: '08:00', live: true, quarts: [[30, 23], [0, 0], [0, 0], [0, 0]] }});
out.mi = ligneHistorique(m, {{ nba: true, a: 50, b: 62, q: 3, t: '11:59', live: true, quarts: [[30, 23], [20, 39], [0, 0], [0, 0]] }});
out.q1 = ligneHistorique(m, {{ nba: true, a: 10, b: 3, q: 1, t: '05:00', live: true, quarts: [[10, 3], [0, 0], [0, 0], [0, 0]] }});
out.egal = ligneHistorique(m, {{ nba: true, a: 25, b: 25, q: 2, t: '12:00', live: true, quarts: [[25, 25], [0, 0], [0, 0], [0, 0]] }});
out.peu = ligneHistorique(m, {{ nba: true, a: 40, b: 23, q: 2, t: '12:00', live: true, quarts: [[40, 23], [0, 0], [0, 0], [0, 0]] }});
out.gros = ligneHistorique(m, {{ nba: true, a: 45, b: 23, q: 2, t: '12:00', live: true, quarts: [[45, 23], [0, 0], [0, 0], [0, 0]] }});
out.europe = ligneHistorique({{ ...m, comp: 'E' }}, {{ a: 30, b: 23, q: 2, t: '08:00', live: true, quarts: [[30, 23], [0, 0], [0, 0], [0, 0]] }});
out.fin = scoreFin(m, {{ nba: true, a: 30, b: 23, q: 2, t: '12:00', live: true, quarts: [[30, 23]] }});
EN = true;
out.en = ligneHistorique(m, {{ nba: true, a: 30, b: 23, q: 2, t: '08:00', live: true, quarts: [[30, 23], [0, 0], [0, 0], [0, 0]] }});
D = {{ reperes: {{ N: {{ terrain_pts: 2.1 }} }} }};
out.sans = ligneHistorique(m, {{ nba: true, a: 30, b: 23, q: 2, t: '08:00', live: true, quarts: [[30, 23], [0, 0], [0, 0], [0, 0]] }});
console.log(JSON.stringify(out));
"""
    r = subprocess.run(['node', '-e', js], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-2000:]
    o = json.loads(r.stdout)
    assert o['q2'] == ('À la fin du 1er quart-temps, Boston Celtics menait de 7 : en NBA depuis 2015, les équipes qui menaient de 5 à 9 points '
                       'à ce moment ont gagné 70 % de leurs matchs (560 sur 800).')
    assert o['en'] == ('At the end of the 1st quarter, Boston Celtics led by 7: in the NBA since 2015, teams leading by 5 to 9 points '
                       'at that point won 70% of their matches (560 of 800).')
    assert o['mi'].startswith('À la fin du 2e quart-temps, New York Knicks menait de 12 : en NBA depuis 2015') and '82 %' in o['mi']
    assert o['q1'] == '' and o['egal'] == '' and o['sans'] == ''            # aucun quart fini, égalité, pas de repère : rien
    assert o['peu'] == ''                                                    # tranche de moins de 30 matchs : rien
    assert '22 points ou plus' not in o['gros'] and '20 points ou plus' in o['gros'] and '(146 sur 150)' in o['gros']
    assert 'en EuroLeague depuis 2008' in o['europe']                        # l'Europe ne change pas
    assert [round(x) for x in o['fin']] == [30 + 84, 23 + 81]                # le score attendu NBA ne change pas (pas de k_score)
