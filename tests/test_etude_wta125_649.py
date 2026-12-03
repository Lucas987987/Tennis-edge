"""649 : étude WTA 125 — règle écrite avant, groupes par catégorie TennisApi, mesures et verdict (sans données réelles)."""
import datetime as dt
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_wta125 as W  # noqa: E402


def test_groupes_et_periodes():
    assert W.groupe('WTA', 'WTA 125') == 'WTA 125' and W.groupe('WTA', 'WTA') == 'WTA' and W.groupe('CH', 'Challenger') == 'CH'
    assert W.groupe('ATP', 'ATP') is None
    assert W.periode(dt.date(2024, 3, 1)) == 'P1' and W.periode(dt.date(2025, 6, 1)) == 'P2' and W.periode(dt.date(2023, 5, 1)) is None


def test_mesures():
    v = W.mesurer([0.7, 0.7, 0.3, 0.6, 0.5])
    assert v['n'] == 5 and v['vainqueurs_trouves'] == 0.7
    assert v['favorite_annoncee'] == round((0.7 + 0.7 + 0.7 + 0.6) / 4, 4) and v['favorite_reelle'] == 0.75
    assert v['calibration'][0]['tranche'] == '60–65'


def test_verdict():
    m = lambda n, e: {'n': n, 'ecart': e}  # noqa: E731
    base = {'WTA': {}, 'CH': {}}
    R_ = lambda a, b: {'P1': dict(base, **{'WTA 125': a}), 'P2': dict(base, **{'WTA 125': b})}  # noqa: E731
    assert W.decider(R_(m(400, -0.01), m(500, 0.015))) == 'les % tiennent sur les WTA 125'
    assert W.decider(R_(m(400, -0.03), m(500, -0.025))).startswith('trop sûr de lui')
    assert W.decider(R_(m(400, -0.03), m(500, 0.0))).startswith('pas net')
    assert W.decider(R_(m(100, 0.0), m(500, 0.0))).startswith('pas assez')


def test_regle_et_workflow():
    s = open(os.path.join(R, 'simulateur', 'etude_wta125.py'), encoding='utf-8').read()
    assert 'RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL' in s
    y = open(os.path.join(R, '.github', 'workflows', 'etude_wta125.yml'), encoding='utf-8').read()
    assert 'python simulateur/etude_wta125.py /tmp/sackmann .' in y and 'rapport_wta125.json' in y and 'workflow_dispatch' in y


def test_noms_de_workflow_valides_650():
    """650 : « name: Étude WTA 125 : les % … » — un « : » suivi d'une espace dans une valeur sans guillemets rend le
    fichier YAML invalide (GitHub refuse le workflow). Contrôle simple de la ligne name de tous les workflows."""
    import glob
    for f in glob.glob(os.path.join(R, '.github', 'workflows', '*.yml')):
        for l in open(f, encoding='utf-8'):
            if l.startswith('name:'):
                v = l[5:].strip()
                assert not (': ' in v and v[:1] not in '"\''), f
                break
