"""1238 : tirs du match par joueur (basket) ; 1240 : le match de coupe d'Europe dans les jambes (foot), rien retenu."""
import json
import pathlib
import sys
import types

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'foot'))
B = (R / 'algo/basket.html').read_text(encoding='utf-8')


def test_1238_tireurs_et_saison():
    c = B[B.index('function carteTirs1237('):B.index('function carteStats1235(')]
    assert 'data-tj=' in c and 't[5] !== jc' in c and 'saison1238(m.comp, jc)' in c and "tx('Saison', 'Season')" in c
    assert "closest('[data-tj]')" in B and 'E.tj1238 = \'\'' in B
    w = (R / 'workers/algo/worker.js').read_text(encoding='utf-8')
    assert "noms[ids[0]] || ''" in w and "nomBasket1079(g(r, 'PLAYER'))" in w


def test_1240_repos_coupe():
    import etude_coupe_repos_foot as CR
    ch = types.SimpleNamespace(j=[100, 103, 110, 112], saison=['2526'] * 4, dom=[0, 1, 0, 2], ext=[1, 2, 2, 1],
                               equipes=['A', 'B', 'C'])
    cal = {('2526', 'A'): [108], ('2526', 'C'): [111]}
    Rp = CR.repos(ch, cal)
    assert Rp[0] == (None, None, False, False)                       # premier match de la saison
    assert Rp[2] == (2, 7, True, False)                              # A : coupe 2 jours avant ; C : 7 jours (championnat)
    assert Rp[3] == (1, 9, True, False)                              # C : coupe la veille ; B : 9 jours (championnat)
    assert CR.concerne(Rp[3]) and CR.concerne(Rp[2]) and not CR.concerne((2, 9, False, False))   # repos court du seul championnat : 1223
    assert not CR.concerne((2, 3, True, True)) and not CR.concerne((0, 9, True, False))
    fl, fm = CR.facteurs(0.1, Rp[3])
    assert fl < 1 < fm and abs(fl * fm - 1) < 1e-12 and CR.facteurs(0.1, (9, 2, False, True))[0] > 1
    assert CR.matchs_coupe({'matchs': {'CL': {'1': ['2025-10-01T19:00Z', 'Lens', 'Ajax', 1, 0, 'post'], '2': ['2025-10-02', 'X', 'Y', None, None, 'pre']}}}) \
        == [(CR.MO.jour('2025-10-01'), '2526', 'Lens', 'Ajax')]


def test_1240_verdict_selon_la_regle():
    import etude_coupe_repos_foot as CR
    X = json.loads((R / 'foot/etude_coupe_repos_foot.json').read_text(encoding='utf-8'))
    assert X['paquet'] == 1240 and X['regle'].startswith('RÈGLE') and X['retenus'] == {} and CR.actifs() == {}
    for d, v in X['championnats'].items():
        if v['n_concernes'] < 100:
            assert v['jugeable'] is False and v['retenue'] is False, d
            continue
        ok = (v['parametre'] != 0 and v['gain_concernes'] >= 0.01 and v['z'] > 2 and all(g > 0 for g in v['gain_moities'])
              and v['ece_1n2_piste'] <= v['ece_1n2_production'] + 0.005)
        assert v['retenue'] is bool(ok) and v['parametre'] in CR.GRILLE, d
    assert 'etude_coupe_repos_foot' not in (R / 'foot/chaine_foot.py').read_text(encoding='utf-8')   # rien de retenu : rien de branché
