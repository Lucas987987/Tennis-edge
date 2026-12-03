"""674 : forme du service corrigée rejouée circuit par circuit (étude seule)."""
import datetime as dt
import json
import os
import random
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_forme_service_corrigee_par_circuit as P  # noqa: E402

CHEMIN = os.path.join(R, 'simulateur', 'rapport_forme_service_corrigee_par_circuit.json')


def _rows(n, effet, graine=1):
    rnd, out, j0 = random.Random(graine), [], dt.date(2026, 8, 3)
    for i in range(n):
        p, x = rnd.uniform(0.3, 0.7), rnd.gauss(0, 0.3)
        vrai = P._sg(P._lg(p) + effet * x)
        out.append({'jour': (j0 + dt.timedelta(days=i * 84 // n)).isoformat(), 'c': 'ATP', 'y': int(rnd.random() < vrai),
                    'p': p, 'pm': P._sg(P._lg(p) + 0.2 * x), 'x': x})
    return out


def test_regle_ecrite_en_tete_et_fonctions_importees():
    doc = P.__doc__
    assert 'RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL' in doc and 'CHAQUE CIRCUIT SEUL' in doc
    assert P.ll is P.EF.ll and P.EC.FormeCorrigee
    src = open(os.path.join(R, 'simulateur', 'etude_forme_service_corrigee_par_circuit.py'), encoding='utf-8').read()
    for mot in ('marché', 'Pinnacle'):
        assert mot not in src


def test_erreur_type_par_grappes():
    rows = [{'jour': '2026-08-03', 'y': 1, 'p': 0.5, 'q': 0.6}] * 50 + [{'jour': '2026-08-10', 'y': 1, 'p': 0.5, 'q': 0.4}] * 50
    b = P.bilan(rows, 'q')
    # deux semaines qui se contredisent : l'erreur type par grappes est bien plus large que la naïve
    assert b['matchs'] == 100 and b['semaines'] == 2 and b['erreur_type'] > 5 * b['erreur_type_sans_grappes']


def test_effet_fort_retenu_effet_nul_refuse():
    fort = P.juger_circuit(_rows(4000, 2.0))['appris']
    assert fort['retenu'] and fort['beta_final'] > 1 and fort['jugement']['erreurs_types'] > 2
    assert fort['jugement']['matchs'] < 4000                      # les 3 premières semaines ne sont pas jugées
    nul = P.juger_circuit(_rows(4000, 0.0, graine=2))
    assert not nul['appris']['retenu'] and not nul['mecanique']['retenu']
    petit = P.juger_circuit(_rows(600, 2.0, graine=3))['appris']
    assert not petit['retenu'] and any('1000' in r for r in petit['raisons'])


def test_rapport():
    rap = json.load(open(CHEMIN, encoding='utf-8'))
    assert rap['paquet'] == 674 and rap['nature'] == "étude seule : rien ne change dans l'algo"
    assert set(rap['resultats']) == {'ATP', 'WTA', 'CH'} and 'CHAQUE CIRCUIT SEUL' in rap['regle']
    for v in rap['resultats'].values():
        for nom in ('mecanique', 'appris'):
            t = v[nom]
            b = t['jugement']
            assert b['matchs'] > 0 and b['erreur_type'] > 0 and isinstance(t['retenu'], bool)
            assert t['retenu'] == (not t['raisons'])
            if t['retenu']:
                assert b['matchs'] >= 1000 and b['gain'] >= 0.001 and b['erreurs_types'] > 2
        assert v['appris']['jugement']['matchs'] < v['mecanique']['jugement']['matchs'] == v['matchs']
    t = json.dumps(rap, ensure_ascii=False)
    for mot in ('marché', 'Pinnacle', 'cote_', '"nom"'):
        assert mot not in t
