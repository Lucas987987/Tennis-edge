"""1169 : loi du joueur (1168) mêlée à la table commune seuil par seuil (règle écrite avant). Jugement 1 : 2 points, rebonds
et passes passent et sont branchés ; points et 3 points (calibration) non ; retirés si le jugement 2 (01/03/2027) échoue."""
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'basket', 'nba'))
J = os.path.join(R, 'basket/nba/etude_seuils_joueur_nba.json')


def test_1169_verdict():
    d = json.load(open(J, encoding='utf-8'))
    assert d['paquet'] == 1169 and d['regle'].startswith('RÈGLE')
    for k, v in d['jugement_1'].items():
        pt, pc = v['pire_tranche_tenant'], v['pire_tranche_candidat']
        assert v['passe_1'] is bool(v['gain'] >= 0.002 and v['z'] > 2 and pc <= pt + 1.0), k
        assert v['branche'] is bool(v['passe_1'] and (k not in ('t3_reussis', 'deux_points') or v['gain'] > v['gain_loi_1168'])), k
        assert v['choix'] == d['site']['choix'][k]['choix']
    assert d['branches'] == ['deux_points', 't3_reussis', 'rebonds', 'passes']   # 1190 : correction du calcul


def test_1169_actifs_et_retrait(tmp_path):
    import etude_seuils_joueur_nba as ES
    assert list(ES.actifs(J, str(tmp_path / 'x.json'))) == ['deux_points', 't3_reussis', 'rebonds', 'passes']
    s = tmp_path / 's.json'
    s.write_text(json.dumps({'juge': True, 'retenus': ['passes']}), encoding='utf-8')
    assert list(ES.actifs(J, str(s))) == ['passes']
    S = ES.pour_site(J, str(tmp_path / 'x.json'))
    assert 'ligue' in S['deux_points']['A'] and 'ligue' not in S['rebonds']['A']


def test_1169_table_site_decroissante():
    import etude_seuils_joueur_nba as ES
    S = ES.pour_site(J, '/nonexistent')
    for st, base in (('rebonds', 8.0), ('passes', 6.0), ('deux_points', 4.5)):
        t = ES.table_site(st, S[st]['A'], S[st]['choix'], base, base)
        assert all(a >= b for a, b in zip(t, t[1:])) and 0.3 < t[int(base) - 1] < 0.8, (st, t[:10])
    t_peu, t_beaucoup = (ES.table_site('passes', S['passes']['A'], S['passes']['choix'], b, b) for b in (2.0, 9.0))
    assert t_beaucoup[5] > t_peu[5]


def test_1169_branche_sur_le_site():
    import numpy as np
    import previsions_nba as PN
    import etude_joueurs_v2_nba as W
    r = PN.regles_nba()
    assert set(r['tables_1169']) == {'deux_points', 't3_reussis', 'rebonds', 'passes'}
    v2 = np.zeros(len(W.IX))
    v2[W.IX['rebonds']], v2[W.IX['passes']], v2[W.IX['points']] = 8.5, 6.2, 21.0
    t = PN.extras_joueur(r, v2, v2, v2, None, None)['t']
    assert {'rebonds', 'passes'} <= set(t) and 'points' not in t   # sans adresse : pas de points (1171)
    assert "rebonds: 'rebonds', passes: 'passes'" in open(os.path.join(R, 'workers/algo/bankroll.js'), encoding='utf-8').read()


def test_1169_jugement_2_refuse_avant_la_date():
    import datetime as dt
    import etude_seuils_joueur_nba as ES
    try:
        ES.etude_suite(True, aujourdhui=dt.date(2027, 2, 28))
    except SystemExit as e:
        assert '2027-03-01' in str(e)
    else:
        raise AssertionError('aurait dû refuser')
