"""661 : l'attendu des tops vient du modèle de l'algo (ajustement.py, profils_service.json['ajuste']) — joueur moyen
face à chaque adversaire, sur ce circuit et cette surface — recentré par circuit ; repli 659 si l'adversaire est inconnu."""
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import tops as TP  # noqa: E402


class Faux:
    """Modèle factice : 'fort' sert très bien, 'faible' mal ; les autres sont inconnus."""
    NIV = {'fort': 0.72, 'faible': 0.56}

    def connu(self, k):
        return k in self.NIV

    def taux(self, serveur, relanceur, circuit, surface):
        p = self.NIV.get(serveur, 0.63)
        return {'f': 0.6, 'a': 0.1, 'w1': p + 0.08, 'd': 0.08, 'w2j': p - 0.08}


def joueur(nom, adv_nom, **k):
    a = {'nom': nom, 'pays': 'FRA', 'mt': 30, 'vt': 15, 'm': 30, 'v': 15, 'ace': 0, 'ace_r': 0, 'df': 0, 'svpt': 2000,
         'in1': 1200, 'w1': 840, 'w2': 400, 'sg': 300, 'sg_perdus': 60, 'bpf': 100, 'bps': 60, 'br': 60, 'r_pts': 2000,
         'r_gagnes': 700, 'tbg': 0, 'tbp': 0, 'r1_pts': 1200, 'r1_gagnes': 360, 'rg': 300, 'bpo': 100, 'adv': []}
    a.update(k)
    a['adv'] = [(adv_nom, 40, 10, 66, 3, 10, adv_nom, 'Hard')] * 30
    return a


def test_tenue():
    assert abs(TP.tenue(0.5) - 0.5) < 1e-9
    assert TP.tenue(0.6) < TP.tenue(0.65) < TP.tenue(0.7) and TP.tenue(0.65) > 0.8


def test_retour_face_aux_bons_serveurs_devant():
    J = {'a': joueur('Face au fort', 'fort'), 'b': joueur('Face au faible', 'faible'),
         'fort': joueur('Fort', 'x'), 'faible': joueur('Faible', 'x')}
    out = TP.classer(J, 'ATP', Faux(), lambda n: n)
    ret = {x['nom']: x for x in out['ret']}
    assert ret['Face au fort']['brut'] == ret['Face au faible']['brut']
    assert ret['Face au fort']['att'] < ret['Face au faible']['att']
    assert ret['Face au fort']['val'] > ret['Face au faible']['val']


def test_recentre_et_repli():
    J = {'a': joueur('A', 'fort'), 'b': joueur('B', 'inconnu'), 'fort': joueur('Fort', 'x')}
    st = {}
    out = TP.classer(J, 'ATP', Faux(), lambda n: n, st)
    assert st == {'adversaires': 90, 'au_modele': 30}             # 'inconnu' et 'x' : repli 659
    L = out['ret']
    tot = sum((x['brut'] - x['att']) for x in L)                    # mêmes dénominateurs : écart moyen nul
    assert abs(tot) < 0.2
    A, cle = TP.charger_modele('/nexiste/pas')
    assert A is None and cle is None


def test_modele_reel_et_sortie():
    A, cle = TP.charger_modele(R)
    if A is not None:
        assert cle('Jannik Sinner') and A.connu(cle('Jannik Sinner'))
        t = A.taux('__moyen__', cle('Jannik Sinner'), 'ATP', 'Hard')
        assert 0.5 < TP.p_service(t) < 0.75
    doc = json.load(open(os.path.join(R, 'algo', 'tops.json'), encoding='utf-8'))
    assert doc.get('attendu') == 'modele_algo'
    s = open(os.path.join(R, 'scripts', 'tops.py'), encoding='utf-8').read()
    assert "A.taux('__moyen__', k, c, surf)" in s and 'import yaml' not in s
    p = open(os.path.join(R, 'algo', 'top.html'), encoding='utf-8').read()
    assert 'mesuré par le modèle de l’algo' in p and 'as measured by the algo’s model' in p
    for mot in ('marché', 'Pinnacle'):
        assert mot not in p
