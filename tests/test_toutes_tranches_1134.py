# -*- coding: utf-8 -*-
"""1134 (27/12/2026, Lucas : « Regarde toutes les tranches […] des combinés sur le foot […] laisse rien de côté »)."""
import os
import random
import sys

sys.dont_write_bytecode = True
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
for d in ('scripts', 'foot'):
    sys.path.insert(0, os.path.join(R, d))
import toutes_tranches_foot as TT  # noqa: E402


def r(bd, be, h=2.0, n=3.5, a=4.0, **k):
    return dict({'FTHG': str(bd), 'FTAG': str(be), 'PSCH': str(h), 'PSCD': str(n), 'PSCA': str(a), 'PC>2.5': '1.9', 'PC<2.5': '2.0'}, **k)


def test_tranches_et_paris():
    assert TT.tranche(2.0) == '2,00-2,20' and TT.tranche(1.999) == '1,90-2,00' and TT.tranche(12) == '8,00 et plus' and TT.tranche(1.005) is None
    L = TT.paris_du_match(r(1, 1), 'reference')
    g = [(s, round(c, 3)) for s, c, ok in L if ok]
    assert ('Match nul', 3.5) in g and ('2 buts au plus', 2.0) in g and len(L) == 8 and sum(s == 'Gagne ou nul' for s, _ in g) == 2
    assert abs([c for s, c, _ in L if s == 'Pas de nul'][0] - 1 / (1 / 2 + 1 / 4)) < 1e-9
    assert TT.paris_du_match(r(1, 1), 'moyenne') == [] and TT.paris_du_match(dict(r(1, 1), FTHG=''), 'reference') == []
    assert [c for s, c, _ in TT.paris_du_match(r(2, 0, BbAvH='1.95', BbAvD='3.4', BbAvA='3.9'), 'moyenne') if s == 'Victoire à domicile'] == [1.95]


def test_un_match_ne_sert_qu_une_fois():
    J = [('a', 1.5, True), ('a', 1.5, False), ('b', 1.6, True), ('c', 1.7, True)]
    for g in range(20):
        L = TT.combiner(J, 2, random.Random(g))
        assert len(L) == 1 and L[0][0] in (1.5 * 1.6, 1.5 * 1.7, 1.6 * 1.7)
    assert TT.combiner(J[:2], 2, random.Random(1)) == []


def test_periodes():
    assert [TT.periode(a, en_cours=26) for a in (12, 18, 19, 25, 26)] == ['choix', 'choix', 'suite', 'suite', 'en_cours']


def matchs(graine, truque=False):
    g = random.Random(graine)
    for a in range(12, 27):
        for i in range(600):
            h = g.uniform(1.4, 4.0)
            p = [1 / h, .27, 1 - 1 / h - .27]
            if p[2] < .05:
                continue
            p1 = p[0] + (.12 if truque and 2.0 <= .96 * h < 2.2 else 0)
            x = g.random()
            bd, be = (1, 0) if x < p1 else (1, 1) if x < p1 + p[1] else (0, 1)
            c = [.96 / v for v in p]
            yield a, 'E0', f'20{a}-{1 + i // 60:02d}-{1 + i % 28:02d}', r(bd, be, *[f'{v:.2f}' for v in c], **{'PC>2.5': '', 'PC<2.5': ''})   # pas de paris buts : les scores sont factices


def test_rien_a_trouver_rien_de_trouve_et_un_vrai_avantage_est_vu():
    D = TT.analyser(matchs(1), 26)
    S = TT.resumer(D['cases']['reference'])
    assert D['matchs'] > 7000 and S['tient'] == [] and S['cases'] > 20 and S['top20']['choix'] > S['top20']['suite']
    D = TT.analyser(matchs(2, True), 26)
    assert 'Victoire à domicile, 2,00-2,20' in TT.resumer(D['cases']['reference'])['tient']
    D['resume'] = {p: TT.resumer(D['cases'][p]) for p in TT.PRIX}
    m = TT.message1(D)
    assert 'Victoire à domicile, 2,00-2,20' in m and 'Au prix moyen des books' in m
    assert TT.message2(dict(D, cases=dict(D['cases'], moyenne=D['cases']['reference']))).count('•') > 10


def test_algo_en_combines():
    cas = [{'style': 'Victoire', 'match': f'{s}{s + 1}|A{i}|B', 'jour': f'20{s}-09-{1 + i // 40:02d}', 'p': .72, 'cote': 1.5, 'gagne': i % 4 < 3, 'q': .6} for s in (22, 24, 26) for i in range(800)]
    A = TT.analyser_algo(cas)
    x = A['Combiné de 2, algo 70-80 %']
    assert x['choix']['n'] == 400 and 20 < x['choix']['pour100'] < 33 and A['Seul, algo 70-80 %']['suite']['pour100'] == 12.5
    m = TT.message3(A)
    assert '✅' in m and 'Combiné de 4' in m and TT.message3({})


def test_workflow_prive():
    w = open(os.path.join(R, '.github', 'workflows', 'toutes_tranches_foot.yml'), encoding='utf-8').read()
    assert "paths: ['scripts/toutes_tranches_foot.py']" in w and 'contents: read' in w and 'git push' not in w and 'schedule' not in w
    assert 'scripts/discret.py --pouls 5 -- python scripts/toutes_tranches_foot.py' in w
    assert 'scripts/toutes_tranches_foot.py' in open(os.path.join(R, 'scripts', 'discret_scripts.txt'), encoding='utf-8').read().split()
