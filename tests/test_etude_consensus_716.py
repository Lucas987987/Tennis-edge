"""Paquet 716 — étude du consensus des books (privé ; l'algo n'est pas concerné)."""
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_consensus as EC  # noqa: E402


def test_shin_reduit_l_outsider():
    h, a = 1.20, 4.50                                          # favori / outsider, marge ~ 5,5 %
    pj, ps = EC.juste(h, a), EC.shin(h, a)
    assert 0 < pj < 1 and ps > pj                              # Shin rend un peu au favori (biais favori-outsider)
    assert abs(EC.shin(2.0, 2.0) - 0.5) < 1e-9 and abs(EC.shin(1.95, 1.95) - 0.5) < 1e-9


def test_estimations_exigent_pinnacle_et_assez_de_books():
    b = {'pinnacle': (1.9, 1.95), 'x1': (1.85, 1.9), 'x2': (1.8, 1.95), 'x3': (1.9, 1.85)}
    assert EC.estimations(b) is None                           # 3 books en plus : pas assez
    b['x4'] = (1.88, 1.88)
    E = EC.estimations(b)
    assert set(E) == set(EC.ESTIMATIONS) and all(0 < v < 1 for v in E.values())


def _l(jour, y, p_pin, p_autres):
    books = {'pinnacle': (1 / p_pin, 1 / (1 - p_pin))}
    for i, p in enumerate(p_autres):
        books[f'x{i}'] = (1 / p, 1 / (1 - p))
    return {'jour': jour, 'circuit': 'CH', 'y': y, 'E': EC.estimations(books), 'books': books}


def test_regle_des_deux_moities():
    L = []
    for i in range(2400):                                      # le consensus voit juste, Pinnacle se trompe un peu
        y = i % 2
        L.append(_l(f'2026-{9 + (i >= 1200):02d}-{1 + i % 28:02d}', y, 0.5, [0.6 if y else 0.4] * 5))
    r = EC.comparer(L)['CH']['estimations']
    assert r['moyenne']['remplace_pinnacle'] and r['moyenne']['ecart_pinnacle'] < 0
    assert not r['pinnacle']['remplace_pinnacle']
    peu = EC.comparer(L[:1500])['CH']['estimations']            # une moitié sous 1 000 matchs : rien
    assert not peu['moyenne']['remplace_pinnacle']


def test_books_francais_et_message():
    L = [_l('2026-11-01', 1, 0.5, [0.5] * 4)]
    L[0]['books']['winamax.fr'] = (2.10, 1.75)                  # paie plus que la cote juste sur home
    e = EC.ecarts_fr(L, 'pinnacle')['winamax.fr']
    assert e['cotes'] == 2 and e['au_dessus_pct'] == 50.0 and e['gain_reel_pct'] is None   # moins de 30 : pas de gain
    doc = {'matchs': 1, 'comparaison': EC.comparer(L), 'reference': 'pinnacle', 'books_fr': EC.ecarts_fr(L, 'pinnacle')}
    t = EC.message(doc)
    assert 'privé' in t and 'indépendant des cotes' in t


def test_workflow_prive():
    w = open(os.path.join(R, '.github', 'workflows', 'etude_consensus.yml'), encoding='utf-8').read()
    assert 'contents: read' in w and '--telegram' in w and 'git push' not in w and 'schedule' not in w
    assert 'journal_public' in open(os.path.join(R, 'simulateur', 'etude_consensus.py'), encoding='utf-8').read()


def test_cote_ancienne_separee():
    L = [_l('2026-11-01', 1, 0.5, [0.5] * 4)]
    L[0]['books']['bet365.fr'] = (2.40, 1.60)
    L[0]['age'] = {'bet365.fr': 240, 'pinnacle': 2}
    d = EC.ecarts_fr(L, 'pinnacle')['bet365.fr']['detail']
    assert 'ancienne' in d and 'fraiche' not in d and 'ancienne · cote 1,6–2,5' in d
    L[0]['age'] = {'bet365.fr': 5, 'pinnacle': 2}
    assert 'fraiche' in EC.ecarts_fr(L, 'pinnacle')['bet365.fr']['detail']
