"""654 : vérification du novice sur la surface — groupes, malus, jugement et calibration sur des données fictives."""
import math
import os
import random
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import etude_novice_verification as N  # noqa: E402


def test_groupes_et_x():
    assert N.groupe_de(2, 80) == 'rode' and N.groupe_de(2, 10) == 'nouveau' and N.groupe_de(5, 80) is None
    r = {'ns_v': 1, 'nt_v': 100, 'ns_p': 40, 'nt_p': 200}
    assert N.x_de(r, 'rode') == 1 and N.x_de(r, 'nouveau') == 0
    r = {'ns_v': 40, 'nt_v': 100, 'ns_p': 0, 'nt_p': 3}
    assert N.x_de(r, 'nouveau') == -1 and N.x_de(r, 'rode') == 0


def tirage(n, decalage, seed):
    """Le novice est surestimé de `decalage` (logit) : x = ±1 un match sur deux, z = ce que l'algo annonce."""
    rnd = random.Random(seed)
    out = []
    for _ in range(n):
        z_vrai = rnd.uniform(-1.5, 1.5)
        nov_a = rnd.random() < 0.5                       # le joueur A est le novice
        z_ann = z_vrai + (decalage if nov_a else -decalage)
        gagne_a = rnd.random() < 1 / (1 + math.exp(-z_vrai))
        z = z_ann if gagne_a else -z_ann                 # du point de vue du vainqueur
        x = (1 if nov_a else -1) * (1 if gagne_a else -1)
        out.append((z, x))
    return out


def test_malus_retrouve_et_retenu():
    v = N.juger(tirage(6000, 0.5, 1), tirage(4000, 0.5, 2))
    assert 0.3 <= v['delta'] <= 0.7 and v['lecture'] == 'malus contre le novice'
    assert v['retenu'] is True and v['jugement']['gain'] > 0.001
    c = v['calibration_2023_2026']
    assert c['favori_novice']['matchs'] and c['outsider_novice']['matchs']
    assert c['favori_novice']['favori_corrige_pct'] < c['favori_novice']['favori_annonce_pct']


def test_sans_effet_ou_trop_peu():
    v = N.juger(tirage(6000, 0.0, 3), tirage(4000, 0.0, 4))
    assert v['retenu'] is False
    w = N.juger(tirage(800, 0.5, 5), tirage(500, 0.5, 6))
    assert w['retenu'] is False and any('1000' in r for r in w['raisons'])


def test_base_avec_changement_de_surface_et_regle():
    assert N.BETA_CHANGEMENT == {'ATP': -0.172, 'WTA': -0.114, 'CH': -0.171}
    s = open(os.path.join(R, 'simulateur', 'etude_novice_verification.py'), encoding='utf-8').read()
    assert 'RÈGLE ÉCRITE LE 03/12/2026, AVANT TOUT CALCUL' in s and 'CS.Suivi()' in s
    assert 'Pinnacle' not in s and 'cote' not in s.replace('Aucune cote', '')
    y = open(os.path.join(R, '.github', 'workflows', 'etude_novice_verification.yml'), encoding='utf-8').read()
    assert y.startswith('name: "') and "paths: ['simulateur/etude_novice_verification.py']" in y
    assert 'python simulateur/etude_novice_verification.py /tmp/sackmann .' in y and 'group: simulateur' in y
