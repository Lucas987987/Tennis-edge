"""911 (13/12/2026, Lucas : « pourquoi on n'a pas de calibration sur la NBA ? » → l'étude de correction et le tableau ;
« le classement NBA est coupé en haut et à droite »). Règle de l'étude : basket/nba/etude_calibration_nba.py."""
import json
import math
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / 'basket' / 'nba'))
sys.path.insert(0, str(R / 'basket'))
import etude_calibration_nba as K  # noqa: E402
import previsions_nba as PN  # noqa: E402

B = (R / 'algo/basket.html').read_text(encoding='utf-8')


def test_apprendre_retrouve_une_correction_connue():
    import random
    rnd = random.Random(7)
    P, Y = [], []
    for _ in range(4000):
        p = rnd.uniform(.1, .9)
        vrai = K.sig(0.7 * K.logit(p) - 0.2)                 # le « vrai » % : plus prudent, moins de domicile
        P.append(p)
        Y.append(1 if rnd.random() < vrai else 0)
    a, b = K.apprendre(P, Y)
    assert abs(a - 0.7) < 0.12 and abs(b + 0.2) < 0.12
    cal, pire = K.calibration([.55, .56, .85], [1, 0, 1])
    assert cal[0]['tranche'] == '50-60 %' and cal[0]['n'] == 2 and pire == 0.0          # tranches < 200 : pas de verdict


def test_resultat_publie_et_branche():
    d = json.loads((R / 'basket/nba/etude_calibration_nba.json').read_text(encoding='utf-8'))
    assert d['paquet'] == 911 and d['juge']['avant']['n'] >= 1000 and 'RETENUE si' in d['regle']
    assert d['verdict']['retenue'] is False and 'figee' not in d                        # non retenue : rien de figé
    f = PN.fiabilite_nba()
    assert f['correction'] == {'paquet': 911, 'retenue': False, 'n': d['juge']['avant']['n'], 'gain_log_loss': d['juge']['gain_log_loss']}
    assert len(f['equipes']['N']['tranches']) == 5


def test_page():
    assert 'function tableNBA(F) {' in B and '${tableNBA(F)}' in B and 'Vu du favori, les % tombent juste.' in B
    assert '.puces.sous-cl{flex-wrap:wrap;overflow:visible}' in B and '<div class="puces sous-cl" style="margin:8px 0">' in B
    assert '.carte:has(> table.t){overflow-x:auto}' in B
    bloc = B[B.index('function tableNBA(F) {'):B.index('function bilanNBA() {')].lower()
    for mot in ('cote', 'pari', 'marché', 'odds', 'bet '):
        assert mot not in bloc, mot
