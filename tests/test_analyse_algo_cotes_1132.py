# -*- coding: utf-8 -*-
"""1132 (27/12/2026, Lucas : « quand l'algo annonce 65 % quelles sont les cotes […] il faut vraiment tout analyser »)."""
import datetime as dt
import os
import sys

sys.dont_write_bytecode = True
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
for d in ('scripts', 'foot'):
    sys.path.insert(0, os.path.join(R, d))
import analyse_algo_cotes as AC  # noqa: E402
import collecte_foot as CO  # noqa: E402

CSV = 'Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,PSCH,PSCD,PSCA,PC>2.5,PC<2.5\nE0,27/12/2025,A,B,1,1,2.00,3.50,4.00,1.90,2.00\n'


def ligne(r='N', tot=2):
    return {'s': '2526', 'dom': 'A', 'ext': 'B', 'r': r, 'tot': tot, 'p': {'1': .5, 'N': .3, '2': .2, 'plus': {2.5: .55}}}


def test_foot_un_match():
    L = AC.cas_foot([ligne()], {'2526': AC.cotes_saison(CSV, CO.date_iso)}, 'E0')
    x = {(c['style'], round(c['p'], 2)): c for c in L}
    assert len(L) == 8 and x[('Match nul', .3)]['retour'] == 3.5 and x[('Victoire', .5)]['retour'] == 0
    dc = x[('Gagne ou nul', .8)]
    assert abs(dc['cote'] - 1 / (1 / 2 + 1 / 3.5)) < 1e-9 and dc['retour'] == dc['cote']
    assert x[('Pas de nul', .7)]['retour'] == 0 and x[('2 buts au plus', .45)]['retour'] == 2.0
    assert AC.cas_foot([ligne()], {}, 'E0') == []


def test_tranches():
    assert AC.tranche(.65, 5) == '65-70 %' and AC.tranche(.3, 2) == '30-32 %' and AC.tranche(.29, 2) == '28-30 %' and AC.tranche(1.0, 5) == '95-100 %'


def test_cote_a_un_et_ordre():
    L = [AC.cas('Gagne ou nul', '2026-01-01', str(i), p, .97, 1.0, True) for i, p in enumerate((.96, .07, .12))]
    x = AC.ranger(L, lambda c: AC.tranche(c['p'], 5))
    assert list(x) == ['5-10 %', '10-15 %', '95-100 %'] and x['95-100 %']['passe'] == 100.0


def test_rangement_et_messages():
    K = {'2526': AC.cotes_saison(CSV, CO.date_iso)}
    L = [dict(c, match=f"{i}") for i in range(500) for c in AC.cas_foot([ligne('1' if i % 2 else 'N')], K, 'E0')]
    A = AC.analyser_foot(L)
    v = A['Victoire']['tranches']['50-55 %']
    assert v['n'] == 500 and v['passe'] == 50.0 and v['pour100'] == 0.0 and v['annonce'] == 50.0
    assert set(A['Match nul']['championnats']) == {'E0'} and A['Match nul']['tranches']['30-32 %']['tient']
    m1, m2 = AC.messages_foot(A, {'relies': 500})
    assert 'Match nul' in m1 and 'Match nul, 30-32 %' in m2 and 'Match nul, E0, 30-32 %' in m2


def test_basket_relie_et_oriente():
    docs = [{'matchs': [{'id': 'N1', 'dom': {'code': 'LAL'}, 'ext': {'code': 'BOS'}}, {'id': 'N2', 'dom': 'MIA', 'ext': 'NYK'}]}]
    S = [{'N1': {'comp': 'N', 'debut': '2026-12-20T01:00:00Z', 'p_dom': 35, 'pd': 100, 'pe': 110},
          'N2': {'comp': 'N', 'debut': '2026-12-20T01:00:00Z', 'p_dom': 70, 'pd': 90, 'pe': 99}, '_x': 1}]
    lignes = [(dt.date(2026, 12, 20), 'N', 'BOS', 'LAL', 1.6, 2.4), (dt.date(2026, 12, 19), 'N', 'NYK', 'MIA', 2.5, 1.55)]
    a, b = sorted(AC.cas_basket(S, docs, lignes), key=lambda x: x['match'])
    assert a['p'] == .65 and a['cote'] == 1.6 and a['retour'] == 1.6
    assert b['p'] == .7 and b['cote'] == 1.55 and b['retour'] == 0
    assert AC.cas_basket(S, docs, []) == []


def test_joueurs():
    r = lambda i, sens, src='ligne': {'type': 'repere', 'id': i, 'stat': 'points', 'sens': sens, 'source_seuil': src, 'jour': '2026-12-20', 'match': i}
    J = [r('a', 'plus'), r('b', 'moins'), r('c', 'plus', 'moyenne'), {'type': 'jugement', 'id': 'a', 'issue': 'reussi'}, {'type': 'jugement', 'id': 'b', 'issue': 'manque'},
         {'type': 'jugement', 'id': 'c', 'issue': 'reussi'}, {'type': 'temoin_juge', 'id': 't', 'n': {'points': [9, 9, 0]}, 'n_ligne': {'points': [3, 5, 1]}}]
    x = AC.analyser_joueurs(J, [{'type': 'ligne_fin', 'id': 'a', 'prix_det': [1.9, 1.9]}])
    assert x['lignes']['points'] == [3, 5, 1] and x['reperes']['points|plus']['au_prix']['pour100'] == 90.0
    assert x['reperes']['points|moins'] == {'n': 1, 'reussis': 0, 'au_prix': {'n': 0, 'matchs': 0}} and x['sans_prix'] == 1
    m = AC.message_basket({}, x)
    assert 'au-dessus 38 %, en dessous 62 % sur 8' in m and 'Points, plus : 1 sur 1' in m
    assert AC.message_basket({}, AC.analyser_joueurs([], []))


def test_workflow():
    w = open(os.path.join(R, '.github', 'workflows', 'analyse_algo_cotes.yml'), encoding='utf-8').read()
    assert 'scripts/discret.py --pouls 5 -- python scripts/analyse_algo_cotes.py' in w and 'contents: read' in w and 'git push' not in w
    assert 'scripts/analyse_algo_cotes.py' in open(os.path.join(R, 'scripts', 'discret_scripts.txt'), encoding='utf-8').read().split()
