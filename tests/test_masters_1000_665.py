"""665 : DÉCISION DE LUCAS — gros favori (Elo ≥ 70 %) en Masters 1000 ATP ramené de β = 0,15 vers 50 % (part de l'Elo),
suivi et retiré par la règle cumulée s'il fait perdre. Circuits analysés séparément."""
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import nos_resultats as NR  # noqa: E402
import fantomes_circuits as FC  # noqa: E402
import pronostics_du_jour as P  # noqa: E402


def test_reconnaissance():
    for t in ('ATP Paris', 'ATP Indian Wells', 'ATP Miami', 'ATP Monte Carlo', 'ATP Madrid', 'ATP Rome', 'ATP Canada',
              'ATP Toronto', 'ATP Cincinnati', 'ATP Shanghai'):
        assert NR.masters_1000(t), t
    for t in ('ATP Vienna', 'ATP Basel', 'French Open Men Singles', 'ATP Challenger Paris', 'WTA Madrid', 'ITF Rome'):
        assert not NR.masters_1000(t), t


def test_controle():
    P.MASTERS_1000 = P.charger_masters_1000(R)
    assert P.MASTERS_1000 == {'beta': {'ATP': 0.15}, 'seuil': 0.70}
    w = float((P.poids_de('ATP') or {}).get('elo', 1.0))
    x = P.controle_masters_1000(0.82, 0.85, 'ATP', 'ATP Paris', 'Round of 32')
    assert x and abs(x['decalage'] + w * 0.15) < 1e-4 and x['p_home'] < 0.82
    y = P.controle_masters_1000(0.2, 0.2, 'ATP', 'ATP Paris', 'QF')           # favori = l'autre joueur
    assert y and y['decalage'] > 0
    assert P.controle_masters_1000(0.6, 0.65, 'ATP', 'ATP Paris', 'R32') is None      # sous 70 %
    assert P.controle_masters_1000(0.8, 0.85, 'ATP', 'ATP Paris', 'Qualification') is None
    assert P.controle_masters_1000(0.8, 0.85, 'ATP', 'ATP Paris', None) is None       # tour inconnu
    assert P.controle_masters_1000(0.8, 0.85, 'WTA', 'WTA Madrid', 'R32') is None
    assert P.controle_masters_1000(0.8, 0.85, 'ATP', 'ATP Vienna', 'R32') is None
    P.SIGNAUX_CIRCUIT = {'masters_1000': ['ATP']}
    sh = P.signaux_du_match('ATP', 0.82, None, None, None, None, ms_ctl=x)
    assert sh == {'masters_1000': x['decalage']}
    assert P.signaux_du_match('WTA', 0.82, None, None, None, None, ms_ctl=x) == {}
    P.SIGNAUX_CIRCUIT = {}


def test_suivi_et_retrait():
    assert 'masters_1000' in FC.SIGNAUX and 'masters_1000' in FC.REGLE_CUMULEE
    assert FC.lire(R).get('masters_1000') == ['ATP']
    doc = json.load(open(os.path.join(R, 'simulateur', 'masters_1000.json'), encoding='utf-8'))
    assert 'DÉCISION DE LUCAS' in doc['decision'] and '300 matchs' in doc['retrait']
    s = open(os.path.join(R, 'simulateur', 'apres_match.py'), encoding='utf-8').read()
    assert "E['fantome_masters_1000']" in s
