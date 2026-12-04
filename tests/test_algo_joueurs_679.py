"""679 : la rubrique « Les joueurs et l'algo » (scripts/algo_joueurs.py → algo/algo_joueurs.json, page /joueurs-algo).
Nos pronostics publiés seulement, chaque circuit séparément, 20 matchs minimum pour les classements par joueur."""
import json
import os
import sys
import tempfile

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import algo_joueurs as AJ  # noqa: E402


def _ecrire(d, matchs):
    os.makedirs(os.path.join(d, 'Tennis_Edge_Lab', 'live'))
    with open(os.path.join(d, AJ.SOURCE), 'w', encoding='utf-8') as f:
        json.dump({'matchs': matchs}, f)


def _m(i, h, a, p, gagnant, c='CH', interrompu=None):
    return {'uid': f'u{i}', 'debut': f'2026-11-{1 + i // 4:02d}T10:00', 'home': h, 'away': a, 'circuit': c, 'tournoi': 'T',
            'p_affiche': p, 'reel': {'gagnant': gagnant, 'interrompu': interrompu}, 'pin_cotes': {'x': 1}}


def test_classements():
    M = [_m(i, 'Alpha', f'B{i}', 0.7, 'home') for i in range(18)] + [_m(18, 'Alpha', 'B18', 0.7, 'away'),
         _m(19, 'Alpha', 'B19', 0.7, 'home'), _m(20, 'Alpha', 'B20', 0.7, 'home'),
         _m(21, 'Gamma', 'Delta', 0.03, 'home'), _m(22, 'Gamma', 'Delta', 0.5, 'home', interrompu='abandon'),
         _m(23, 'Xa', 'Ya', 0.6, 'home', c='ITF')]
    with tempfile.TemporaryDirectory() as d:
        _ecrire(d, M)
        doc = AJ.construire(d)
    T = doc['circuits']['CH']['tops']
    assert T['lisible'][0]['nom'] == 'Alpha' and T['lisible'][0]['m'] == 21 and T['lisible'][0]['bons'] == 20
    assert T['serie'][0]['nom'] == 'Alpha' and T['serie'][0]['val'] == 18 and not T['serie'][0]['en_cours']
    assert 'serie_cours' not in T                                                    # série en cours de 2 : sous 3
    assert T['exploit'][0] == dict(T['exploit'][0], nom='Gamma', val=3.0, adv='Delta')
    assert 'croit_trop' not in T or all(x['nom'] != 'Gamma' for x in T['croit_trop'])     # Gamma : 1 match, sous 20
    assert doc['circuits']['ATP']['tops'] == {} and doc['circuits']['CH']['joueurs_20'] == 1
    assert 'pin' not in json.dumps(doc)                                              # rien de privé


def test_page_et_branchements():
    p = open(os.path.join(R, 'algo', 'algo_joueurs.html'), encoding='utf-8').read()
    assert "fetch('/algo_joueurs.json'" in p and 'Au moins 20 matchs' in p
    for mot in ('marché', 'Pinnacle', 'cote'):
        assert mot not in p
    w = open(os.path.join(R, 'workers', 'algo', 'worker.js'), encoding='utf-8').read()
    assert "'/joueurs-algo': 'algo_joueurs.html'" in w and "'/algo_joueurs.json': 'algo_joueurs.json'" in w
    y = open(os.path.join(R, '.github', 'workflows', 'tops.yml'), encoding='utf-8').read()
    assert 'python scripts/algo_joueurs.py /tmp/algo_joueurs.json .' in y and '/Tennis_Edge_Lab/live/pronostics_resultats.json' in y
    g = open(os.path.join(R, '.github', 'workflows', 'pages.yml'), encoding='utf-8').read()
    assert 'cp algo/algo_joueurs.html _site/algo/' in g
    i = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()
    assert 'href="/joueurs-algo" data-t="mn_algo_joueurs"' in i
    doc = json.load(open(os.path.join(R, 'algo', 'algo_joueurs.json'), encoding='utf-8'))
    assert set(doc['circuits']) == {'ATP', 'WTA', 'CH'} and doc['min_matchs'] == 20


def test_erreur_de_donnees_pas_un_exploit():
    uid = '2026-11-16_sebastian_dominko_zachary_viiala'
    assert uid in AJ.ERREURS_DONNEES
    M = [dict(_m(0, 'Dom', 'Vii', 0.99, 'away'), uid=uid), _m(1, 'Aaa', 'Bbb', 0.9, 'away')]
    with tempfile.TemporaryDirectory() as d:
        _ecrire(d, M)
        ex = AJ.construire(d)['circuits']['CH']['tops']['exploit']
    assert [x['nom'] for x in ex] == ['Bbb']


def test_doublons_et_noms_relies():
    M = [dict(_m(0, 'Aaron Funk', 'Tugra Duran', 0.88, 'home'), matchs_joues=[118, 33], uid='a'),
         dict(_m(0, 'Aaron Funk', 'Tugra Duran', 0.92, 'home'), matchs_joues=[118, 0], uid='b')]
    with tempfile.TemporaryDirectory() as d:
        _ecrire(d, M)
        L = AJ.matchs_publies(d)
    assert len(L) == 1 and L[0][4] == 0.88                    # le même match une seule fois : le mieux documenté
