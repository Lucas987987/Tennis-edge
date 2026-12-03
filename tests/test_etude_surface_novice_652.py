"""652 : étude « joueurs presque jamais vus sur la surface » — cas, mesures, candidat et verdict sur des données fictives."""
import datetime as dt
import os
import random
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_surface_novice as N  # noqa: E402


def test_cas():
    assert N.cas_de(0.7, 2, 30) == 'favori_novice'          # le vainqueur est favori et novice
    assert N.cas_de(0.3, 2, 30) == 'outsider_novice'        # le vainqueur est outsider et novice
    assert N.cas_de(0.6, 1, 3) == 'deux_novices'
    assert N.cas_de(0.6, 10, 30) is None


def test_mesure_et_correction():
    m = N.mesurer([0.7, 0.7, 0.3, 0.8])
    assert m['matchs'] == 4 and m['favori_annonce_pct'] == 72.5 and m['favori_reel_pct'] == 75.0
    assert abs(N.corrige(0.7, 1.0) - 0.7) < 1e-12 and N.corrige(0.7, 0.6) < 0.7 < N.corrige(0.7, 1.4)


def test_verdict_trop_sur():
    random.seed(1)
    def tirage(n):                                          # annoncé 75 %, réel 62 % : l'algo est trop sûr de lui
        return [0.75 if random.random() < 0.62 else 0.25 for _ in range(n)]
    v = N.juger(tirage(3000), tirage(2500))
    assert v['candidat']['a'] < 1 and v['retenu'] is True
    w = N.juger(tirage(300), tirage(200))
    assert w['retenu'] is False and any('1000' in r for r in w['raisons'])


def test_regle_et_workflow():
    s = open(os.path.join(R, 'simulateur', 'etude_surface_novice.py'), encoding='utf-8').read()
    assert 'RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL' in s and 'import etude_poids_surface_experience' in s
    y = open(os.path.join(R, '.github', 'workflows', 'etude_surface_novice.yml'), encoding='utf-8').read()
    assert "paths: ['simulateur/etude_surface_novice.py']" in y and 'python simulateur/etude_surface_novice.py /tmp/sackmann .' in y
    assert y.startswith('name: "')
