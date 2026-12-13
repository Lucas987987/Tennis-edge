"""921 : le direct « vérifié » (807, 810) rétabli pour les statistiques passées en v2 (916) : il part de l'ancien centre
(j['s0']) et de la table commune, avec lesquels il a été appris et jugé."""
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import previsions as PV  # noqa: E402

PAGE = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')
SRC = (R / 'basket' / 'previsions.py').read_text(encoding='utf-8')


def test_centres_direct():
    regle = {s: {'retenu': s in ('points', 'minutes')} for s in PV.EJ.NOMS}
    d = {'temoin': [float(i) for i in range(18)], 'points': 14.26, 'minutes': 22.04}
    out = PV.centres_direct(regle, d, ['points', 'rebonds', 'minutes'])
    assert out == {'points': 14.3, 'rebonds': 10.0, 'minutes': 22.0}


def test_branchement():
    assert "'direct_810': direct_810(bool(p783))," in SRC and "direct_807(bool(p783))))" in SRC
    assert "if not fini and pv2.get((i, pid)):" in SRC and "e['s0'] = s0" in SRC
    f = PAGE[PAGE.index('const CD = ((D.direct_corr || {})[m.comp] || {})[k]'):PAGE.index('if (v8 != null) rep =')]
    assert 'const A0 = j.s0 && j.s0[k] != null, c0 = A0 ? j.s0[k] : s[0]' in f
    assert "QL = A0 ? tableCommune(k) : Q" in f and 'const tableCommune = k => (D.questions || {})[k] || (D.questions2 || {})[k] || null;' in PAGE
    assert 'pDirect810(M8.min, S8, k, E.dn, c0, m0, cur,' in f and 'c0 * rr' in f


def test_series_v2():
    import json
    J = json.loads((R / 'basket' / 'etude_series_v2_europe.json').read_text(encoding='utf-8'))
    assert J['paquet'] == 921 and 'AVANT tout calcul' in J['regle']
    for comp, S in J['stats'].items():
        for s, r in S.items():
            j = r['juge']
            attendu = j['lignes'] >= 1000 and j['erreur_type'] > 0 and j['gain_log_loss'] > 3 * j['erreur_type'] \
                and r['validation'][r['variante']] > 0 and j['calibre']
            assert r['retenu'] == attendu, (comp, s)
            assert (s in J['retenus'].get(comp, {})) == r['retenu']
    V = PV.series_v2_europe()
    assert V == {c: {s: [float(a), float(b)] for s, (a, b) in X.items()} for c, X in J['retenus'].items()}
    assert PV.series_v2_europe(str(R / 'absent.json')) == {}
    assert "for s_, a_ in (series_v2_europe().get(c_) or {}).items():" in SRC and 'if s_ in L_:' in SRC
