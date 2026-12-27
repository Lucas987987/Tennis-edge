# -*- coding: utf-8 -*-
"""1131 (27/12/2026, Lucas : « Repère les styles de paris qui passe les plus souvent avec des cotes allant de 1.3 à 2 »)."""
import os
import sys

sys.dont_write_bytecode = True
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
for d in ('scripts', 'foot'):
    sys.path.insert(0, os.path.join(R, d))
import collecte_foot as CO  # noqa: E402
import styles_paris as SP  # noqa: E402

ENTETE = 'Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,PSCH,PSCD,PSCA,PC>2.5,PC<2.5,AHCh,PCAHH,PCAHA,AvgCH,AvgCD,AvgCA'


def styles(lignes):
    return {x['style']: x for x in SP.paris_foot(ENTETE + '\n' + '\n'.join(lignes), CO.date_iso)}


def test_foot_regle_bien():
    x = styles(['E0,27/12/2025,A,B,2,1,1.80,3.80,4.60,1.90,2.00,-0.75,1.95,1.95,,,'])
    assert x['Victoire à domicile']['retour'] == 1.80 and x["Victoire à l'extérieur"]['retour'] == 0
    assert x['Au moins 3 buts']['retour'] == 1.90 and x['2 buts au plus']['retour'] == 0
    assert abs(x['Handicap du favori']['retour'] - (1.95 + 1) / 2) < 1e-9          # -0,75, gagne d'un but : moitié gagnée
    assert abs(x["Handicap de l'outsider"]['retour'] - 0.5) < 1e-9
    y = styles(['E0,27/12/2025,A,B,0,0,,,,,,0.5,1.95,1.95,3.1,3.2,2.45'])            # sans la référence : la moyenne
    assert y["Victoire à l'extérieur"]['cote'] == 2.45 and y["Handicap de l'outsider"]['retour'] == 1.95
    assert styles(['E0,27/12/2025,A,B,,,1.80,3.80,4.60,,,,,,,,']) == {}                # pas joué


def test_handicap_rembourse():
    assert SP.retour_handicap(1, -1, 1.9) == 1 and SP.retour_handicap(2, -1, 1.9) == 1.9 and SP.retour_handicap(0, -0.25, 1.9) == 0.5


def test_tennis_sets_et_jeux():
    q = lambda c: {'cloture': c}
    D = {'u': {'commence_time': '2026-11-01T10:00:00Z', 'marches': {
        'total_sets 2.5': {'Over': q(2.2), 'Under': q(1.65)}, 'handicap_sets -1.5': {'1': q(1.9), '2': q(1.9)},
        'total_jeux 21.5': {'Over': q(1.8), 'Under': q(2.0)}, 'handicap_jeux 3.5': {'1': q(1.7), '2': q(2.1)},
        'total_jeux_set1 9.5': {'Over': q(1.8), 'Under': q(1.95)}, 'total_aces 6.5': {'Over': q(1.8)}}}}
    x = {p['style']: p['retour'] for p in SP.paris_derives(D, {'u': [(6, 4), (6, 2)]})}       # 2-0, 18 jeux, +6
    assert x['Match en 2 sets'] == 1.65 and x['3 sets ou plus'] == 0
    assert x['Gagner 2 sets à 0'] == 1.9 and x['Prendre au moins un set'] == 0
    assert x['Moins de jeux'] == 2.0 and x['Plus de jeux'] == 0 and x['Plus de jeux au 1er set'] == 1.8
    assert x["Handicap de jeux de l'outsider"] == 1.7 and x['Handicap de jeux du favori'] == 0 and len(x) == 10
    assert SP.paris_derives(D, {}) == []


def test_mesures_et_verdict():
    L = [SP.pari('s', f'2026-01-{1 + i % 28:02d}', str(i), 1.5, 1.5 if i % 10 < 8 else 0) for i in range(600)]
    x = SP.mesurer(L)
    assert x['passe'] == 80.0 and x['demande'] == 66.7 and x['pour100'] == 20.0 and x['tient']
    assert not SP.mesurer(L[:300])['tient']                                              # moitiés de 150 : trop peu
    d = SP.mesurer([dict(p, match=str(int(p['match']) // 2)) for p in L])
    assert d['matchs'] == 300 and not d['tient']
    t = SP.tableau([SP.pari('s', '2026-01-01', str(i), c, 0) for i, c in enumerate((1.29, 1.30, 1.50, 1.70, 1.99, 2.0))])
    assert [v.get('s', {}).get('n') for v in t.values()] == [1, 1, 2]


def test_messages():
    L = [SP.pari('A', '2026-01-01', str(i), 1.4, 1.4 if i % 4 else 0) for i in range(300)] + [SP.pari('B', '2026-01-01', 'z', 1.4, 0)]
    m = SP.message('Foot', SP.tableau(L), 'note')
    assert 'A : 75 %' in m and 'Trop peu de matchs : B (1)' in m and 'rien pour le moment' not in m.split('Trop')[0]
    assert SP.message('Foot', SP.tableau([]), 'note')


def test_workflow():
    w = open(os.path.join(R, '.github', 'workflows', 'styles_paris.yml'), encoding='utf-8').read()
    assert 'contents: read' in w and 'git push' not in w and 'scripts/discret.py --pouls 5 -- python scripts/styles_paris.py' in w
    assert 'for f in foot tennis_autres tennis_vainqueur; do' in w and '/tmp/styles/$f.txt' in w and '/tmp/preuve' not in w
    assert 'scripts/styles_paris.py' in open(os.path.join(R, 'scripts', 'discret_scripts.txt'), encoding='utf-8').read().split()
