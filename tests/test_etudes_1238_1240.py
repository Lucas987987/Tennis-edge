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


def test_1241_treve_internationale():
    import etude_treve_foot as TR
    ch = types.SimpleNamespace(j=[__import__('datetime').date(2025, 9, d).toordinal() for d in (1, 2, 16, 20)],
                               saison=['2526'] * 4, dom=[0, 2, 0, 1], ext=[1, 3, 3, 2], equipes=['A', 'B', 'C', 'D'])
    assert TR.concernes(ch) == {2, 3}                                # A–D : 15 et 14 j ; B–C : 19 et 18 j (septembre)
    ch.j = ch.j[:3] + [ch.j[2] + 5]                                  # B–C 5 jours après A–D : C à 19 j, B à 20 j → toujours concerné
    assert TR.concernes(ch) == {2, 3}
    ch.dom, ch.ext = [0, 2, 0, 0], [1, 3, 3, 2]                      # A rejoue 5 jours après : A–C pas concerné
    assert TR.concernes(ch) == {2}
    ch.j = [__import__('datetime').date(2025, 12, d).toordinal() for d in (1, 2, 16, 20)]
    assert TR.concernes(ch) == set()                                 # décembre : hors fenêtres
    assert TR.facteurs('A', 0.1)[0] == TR.facteurs('A', 0.1)[1] > 1 and TR.facteurs('B', 0.1)[0] * TR.facteurs('B', 0.1)[1] == 1.0
    X = json.loads((R / 'foot/etude_treve_foot.json').read_text(encoding='utf-8'))
    assert X['paquet'] == 1241 and X['regle'].startswith('RÈGLE') and X['retenus'] == {} and TR.actifs() == {}
    for d, V in X['championnats'].items():
        for p in TR.PISTES:
            v = V[p]
            ok = v['jugeable'] and (v['parametre'] != 0 and v['gain_concernes'] >= 0.01 and v['z'] > 2
                                    and all(g > 0 for g in v['gain_moities']) and v['ece_1n2_piste'] <= v['ece_1n2_production'] + 0.005)
            assert v['retenue'] is bool(ok) and v['parametre'] in TR.GRILLE, (d, p)
    assert 'etude_treve_foot' not in (R / 'foot/chaine_foot.py').read_text(encoding='utf-8')


def test_1242_verdict_lisible_dans_le_journal(tmp_path):
    import etude_compositions_foot as ET
    ET.main(["--sortie", str(tmp_path / "s"), "--archive", str(tmp_path / "vide")])
    v = (tmp_path / "s" / "verdict.txt").read_text(encoding='utf-8')
    assert v.startswith("étude 1105 : verdict pas_assez_de_donnees") and "raisons : " in v
    y = (R / '.github/workflows/foot_rattrapage_compos.yml').read_text(encoding='utf-8')
    assert 'cat /tmp/etude_1105/verdict.txt || true' in y and 'cat /tmp/bilan_1105.txt || true' in y and 'cat /tmp/rapport_1105.txt || true' in y
    src = (R / 'foot/etude_compositions_foot.py').read_text(encoding='utf-8')
    assert 'écart de Brier 1N2 (option − actuel)' in src.split('verdict.txt')[1]
