"""674 : part Elo de la fourchette rejouée circuit par circuit (étude seule)."""
import datetime as dt
import json
import math
import os
import random
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_fourchette_par_circuit as P  # noqa: E402

CHEMIN = os.path.join(R, 'simulateur', 'rapport_fourchette_par_circuit.json')


def _matchs(n, annee, alpha, beta, graine):
    rnd, out = random.Random(graine), []
    for i in range(n):
        na, nb = rnd.randrange(0, 400), rnd.randrange(0, 400)
        v = 1 / (na + 5) + 1 / (nb + 5)
        out.append({'date': dt.date(annee + i % 3, 1 + (i // 3) % 12, 10), 'circuit': 'ATP', 'v': v, 'na': na, 'nb': nb,
                    'd': rnd.gauss(0, math.sqrt(alpha + beta * v))})
    return out


def test_regle_ecrite_en_tete_et_fonctions_importees():
    doc = P.__doc__
    assert 'RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL' in doc and 'CHAQUE CIRCUIT SEUL' in doc
    assert P.EF.ajuster and P.EF.JUGEMENT[0] == dt.date(2023, 1, 1) and P.EF.COUVERTURE_MIN == 78.0
    src = open(os.path.join(R, 'simulateur', 'etude_fourchette_par_circuit.py'), encoding='utf-8').read()
    for mot in ('marché', 'Pinnacle'):
        assert mot not in src


def test_ecarts_gaussiens_bien_cales_retenus():
    # la règle actuelle (RD ≥ 45) est bien trop large pour ces écarts : les α, β appris retombent sur 80 %
    v = P.juger_circuit(_matchs(6000, 2018, 0.01, 0.5, 1), _matchs(6000, 2023, 0.01, 0.5, 2))
    b = v['jugement_2023_2026']
    assert abs(b['couverture_nouvelle_pct'] - 80) < 2 and b['couverture_actuelle_pct'] > 90
    assert b['erreur_type'] > 0 and b['mois'] == 36 and v['retenue'] and not v['raisons']


def test_refus():
    peu = P.juger_circuit(_matchs(6000, 2018, 0.01, 0.5, 1), _matchs(600, 2023, 0.01, 0.5, 2))
    assert not peu['retenue'] and any('1000' in r for r in peu['raisons'])
    # niveau qui a changé entre les deux périodes : appris trop étroit → couverture sous 78 %
    etroit = P.juger_circuit(_matchs(6000, 2018, 0.01, 0.5, 1), _matchs(6000, 2023, 0.05, 2.5, 2))
    assert not etroit['retenue'] and 'couverture sous 78 %' in etroit['raisons']


def test_rapport():
    rap = json.load(open(CHEMIN, encoding='utf-8'))
    assert rap['paquet'] == 674 and rap['nature'] == "étude seule : rien ne change dans l'algo"
    assert set(rap['resultats']) == {'ATP', 'WTA', 'CH'} and 'CHAQUE CIRCUIT SEUL' in rap['regle']
    for v in rap['resultats'].values():
        b = v['jugement_2023_2026']
        assert b['n'] >= 1000 and v['alpha'] >= 0 and v['beta'] >= 0 and b['erreur_type'] > 0
        assert v['retenue'] == (not v['raisons'])
        if v['retenue']:
            assert b['couverture_nouvelle_pct'] >= 78 and b['rapprochement'] >= 1 and b['erreurs_types'] > 2
    t = json.dumps(rap, ensure_ascii=False)
    for mot in ('marché', 'Pinnacle', 'cote_', '"nom"'):
        assert mot not in t
