"""663 : partir des erreurs — gros favoris (≥ 70 %) qui perdent, caractéristiques repérées sur 2018–2022 et confirmées
une fois sur 2023 → 2026 (étude seule)."""
import datetime as dt
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_grosses_erreurs as EG  # noqa: E402


def test_outils():
    d = dt.date(2025, 3, 3)
    assert EG.jour_du({'date': d, 'tour': 10, 'fin': d + dt.timedelta(days=6)}) == d + dt.timedelta(days=6)
    su = EG.Suivi()
    m = {'sets': [(6, 4), (4, 6), (7, 5)], 'bo': 3, 'minutes': 160}
    for i in range(3):
        su.jouer('a', d + dt.timedelta(days=i), True, m, 1500 + 10 * i, 't1', False, i == 2)
    assert su.victoires_7j('a', d + dt.timedelta(days=3)) == 3 and su.victoires_7j('a', d + dt.timedelta(days=12)) == 0
    assert su.dernier['a']['decisif'] and su.titre['a'] == d + dt.timedelta(days=2)
    assert su.tournoi['a'] == ('t1', False, 3)
    su.jouer('b', d, True, m, 1500, 't2', True, False)
    assert su.tournoi['b'] == ('t2', True, 0)                      # qualifs jouées, aucun match du tableau


def test_analyse_et_regle():
    rows = []
    for an, d in ((2019, dt.date(2019, 5, 1)), (2024, dt.date(2024, 5, 1))):
        for i in range(1000):
            rows.append({'c': 'ATP', 'd': d, 'p': 0.8, 'gagne': int(i % 10 < 7), 'k': ['masters_1000']})   # 70 % réel
            rows.append({'c': 'ATP', 'd': d, 'p': 0.8, 'gagne': int(i % 10 < 8), 'k': ['dur']})            # 80 % réel
    out = EG.analyser(rows)                                     # 03/12 : tout par circuit, jamais mélangé
    m = out['circuits']['ATP']['caracteristiques']['masters_1000']
    assert m['reperee'] and m['confirmee'] and m['2018_2022']['ecart_pts'] == -10.0
    assert not out['circuits']['ATP']['caracteristiques']['dur']['reperee']
    assert out['pistes'] == {'ATP': ['masters_1000'], 'WTA': [], 'CH': []}
    assert 'circuit_ATP' not in out['circuits']['ATP']['caracteristiques']
    assert set(EG.CARACTERISTIQUES) >= {'grand_chelem', 'F_repos_21j', 'O_qualifie', 'F_invite'}


def test_rapport():
    rap = json.load(open(os.path.join(R, 'simulateur', 'rapport_grosses_erreurs.json'), encoding='utf-8'))
    assert rap['paquet'] == 663 and 'rien n' in rap['nature'] and rap['matchs_gros_favoris'] > 20000
    assert 'masters_1000' in rap['resultats']['pistes']['ATP'] and set(rap['resultats']['circuits']) == {'ATP', 'WTA', 'CH'}
    t = json.dumps(rap, ensure_ascii=False)
    for mot in ('marché', 'Pinnacle'):
        assert mot not in t
