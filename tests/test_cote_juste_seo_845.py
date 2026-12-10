"""845 (10/12/2026, Lucas : « on devrait parler des cotes même si on ne donne pas de conseil dessus ») : les pages lues
par Google disent « cote juste » / « fair odds » — la cote juste de l'algo (1 / probabilité), comme l'appli. Jamais de
cote de bookmaker ; aucun % ni cote juste chiffrée sur une page de match à venir."""
import os
import re
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'scripts'))
import pages_seo as PS  # noqa: E402

SRC = open(os.path.join(R, 'scripts', 'pages_seo.py'), encoding='utf-8').read()
BK = open(os.path.join(R, 'basket', 'pages_basket.py'), encoding='utf-8').read()


def test_valeur():
    assert PS.cote_juste(0.57) == '1,75' and PS.cote_juste(0.57, 'en') == '1.75'
    assert PS.cote_juste(0.25) == '4,00' and PS.cote_juste(0) == '—'


def test_titres_et_descriptions():
    for L in ('fr', 'en'):
        mot = 'cote juste' if L == 'fr' else 'fair odds'
        assert mot in PS.T[L]['titre_match'] and '({c})' not in PS.T[L]['titre_match']
        assert '{c}' in PS.T[L]['desc_match'] and mot in PS.T[L]['desc_match']
        V = PS.T[L]['venir']
        assert mot in V['titre'] and mot in V['desc'] and '{c}' not in V['titre'] + V['desc']   # à venir : le mot, sans chiffre


def test_basket_joue_seulement():
    assert BK.count('(cote juste {cj})') == 2 and BK.count('(fair odds {cj})') == 2
    i = BK.index('def page_a_venir'); j = BK.index('\ndef ', i + 10)
    assert 'cote juste' not in BK[i:j] and 'fair odds' not in BK[i:j]


def test_aucun_bookmaker():
    for t in (SRC, BK):
        assert not re.search(r'(?i)pinnacle|bet365|winamax|betclic|unibet|bookmaker', t.replace("Aucune donnée de bookmaker", ''))
