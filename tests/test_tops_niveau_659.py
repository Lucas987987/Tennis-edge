"""659 : tops en % et breaks par match classés selon l'écart à l'attendu vu les adversaires (le vrai chiffre affiché),
minimum 25 matchs ; liste des matchs : cote juste, fiabilité et flèche sur une seule ligne."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import tops as TP  # noqa: E402


def joueur(nom, adv, **k):
    a = {'nom': nom, 'pays': 'FRA', 'mt': 30, 'vt': 15, 'm': 30, 'v': 15, 'ace': 0, 'ace_r': 0, 'df': 0, 'svpt': 2000,
         'in1': 1200, 'w1': 840, 'w2': 400, 'sg': 300, 'sg_perdus': 60, 'bpf': 100, 'bps': 60, 'br': 60, 'r_pts': 2000,
         'r_gagnes': 700, 'tbg': 0, 'tbp': 0, 'r1_pts': 1200, 'r1_gagnes': 360, 'rg': 300, 'bpo': 100, 'adv': []}
    a.update(k)
    a['adv'] = [(adv, 40, 10, 66, 3, 10)] * 30
    return a


def test_meme_retour_brut_mais_adversaires_differents():
    J = {'fort': joueur('Fort', 's_fort'), 'faible': joueur('Faible', 's_faible'),
         's_fort': joueur('Serveur fort', 'x', w1=900, w2=500), 's_faible': joueur('Serveur faible', 'x', w1=700, w2=300)}
    out = TP.classer(J)
    ret = {x['nom']: x for x in out['ret']}
    assert ret['Fort']['brut'] == ret['Faible']['brut'] == 35.0                      # même vrai %
    assert ret['Fort']['att'] < ret['Faible']['att'] and ret['Fort']['val'] > ret['Faible']['val']   # face aux bons serveurs : devant
    assert out['ret'].index(ret['Fort']) < out['ret'].index(ret['Faible'])
    for k in ('p1', 'js', 'bs', 'breaks_pm'):
        assert all('brut' in x and 'att' in x for x in out[k]), k
    assert all('brut' not in x for x in out['aces'] + out['victoires'] + out['pct_v'])  # totaux et % de victoires : bruts


def test_minimum_25_et_page():
    assert TP.MIN_MATCHS == 25 and TP.MIN_MATCHS_PCT_V == 25 and set(TP.AJUSTES) == {'p1', 'js', 'ret', 'bs', 'breaks_pm'}
    p = open(os.path.join(R, 'algo', 'top.html'), encoding='utf-8').read()
    assert "if(x.brut!=null)return k==='breaks_pm'?sg_(x.val,2)+L.parM:sg_(x.val,1)+' pts';" in p
    assert 'écart à l’attendu vu les adversaires affrontés' in p and 'Au moins 15 matchs' not in p


def test_liste_une_ligne():
    I = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()
    lm = I[I.index('const ligneMatch = m=>{'):I.index('let dernierJour = null;')]
    assert '${pastilleFiab(m.fiabilite)}' in lm and 'rendFiabilite(m.fiabilite)' not in lm
    assert "${selection ? '●' : '→'}" in lm and "t('voir_simulation')" in lm      # le libellé reste pour les lecteurs d'écran
