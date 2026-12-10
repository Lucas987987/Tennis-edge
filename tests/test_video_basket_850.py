"""850 : la vidéo basket « L'ALGO REJOUE LE MATCH » (basket/video_basket.py, basket/video_scene.html).

Règle : le match type est gagné par le favori de l'algo et colle au score attendu publié ; le % de la fin est le % publié ;
la même vidéo à chaque lancement ; aucun mot interdit ; la scène ne charge rien de l'extérieur ; le workflow n'envoie
que sur le Telegram privé."""
import datetime as dt
import os
import re
import sys

import numpy as np
import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'basket'))
import video_basket as V  # noqa: E402

SCENE = open(os.path.join(RACINE, 'basket', 'video_scene.html'), encoding='utf-8').read()
WF = open(os.path.join(RACINE, '.github', 'workflows', 'basket_video.yml'), encoding='utf-8').read()


def joueur(nom, t3, t2, lf):
    return {'nom': nom, 's': {'t3_reussis': [t3, 0, 0, 0], 't2_reussis': [t2, 0, 0, 0], 'lf_reussis': [lf, 0, 0, 0],
                              'points': [3 * t3 + 2 * t2 + lf, 0, 0, 0], 't3_tentes': [t3 * 2.7, 0, 0, 0], 't2_tentes': [t2 * 1.9, 0, 0, 0]}}


def match(p=44.5, sd=85.0, se=87.0, comp='E', mid='E2026_142', debut='2026-12-11T17:30Z', offert=False):
    return {'id': mid, 'comp': comp, 'statut': 'a_venir', 'debut': debut, 'p_dom': p, 'score_dom': sd, 'score_ext': se, 'offert': offert,
            'dom': {'code': 'IST', 'nom': 'ANADOLU EFES ISTANBUL'}, 'ext': {'code': 'PAM', 'nom': 'VALENCIA BASKET'},
            'joueurs': {'dom': [joueur('PAYNE, CAMERON', 1.8, 3.0, 2.2), joueur('STRAZEL, MATTHEW', 1.2, 3.1, 2.1),
                                joueur('LARKIN, SHANE', 2.0, 2.0, 2.5)],
                        'ext': [joueur('SHORTS, TJ', 1.0, 5.0, 3.4), joueur('BROOKS, ARMONI', 2.8, 1.5, 3.0)]}}


@pytest.fixture(scope='module')
def S():
    return V.scenario(match(), 'fr', n_sim=4000)


def test_le_match_type_est_gagne_par_le_favori_et_colle_au_score_attendu(S):
    assert S['final'][1] > S['final'][0]                        # 44,5 % pour le domicile : Valence est le favori
    assert abs(S['final'][0] - 85) <= 6 and abs(S['final'][1] - 87) <= 6
    assert S['p_dom'] == 44.5 and S['score_attendu'] == [85, 87]
    assert len(S['ev']) == 2 * V.N_POSS['E'] and len(S['quarts']) == 4 and S['quarts'][3] == S['final']
    assert sum(x['pts'] for x in S['ev'] if x['e'] == 0) == S['final'][0]
    assert S['noms'] == ['Anadolu Efes', 'Valence']


def test_meme_video_a_chaque_lancement(S):
    S2 = V.scenario(match(), 'fr', n_sim=4000)
    assert S2['ev'] == S['ev'] and S2['final'] == S['final']


def test_chronologie(S):
    T = [x['t'] for x in S['ev']]
    assert T == sorted(T) and T[0] >= S['intro'] and T[-1] <= S['fin_jeu']
    assert 28 <= S['duree'] <= 36                                  # ~32 s : le format des Shorts et de X
    segs = S['segs']
    assert segs[0][0] == S['intro'] and all(abs(a[1] - b[0]) < 1e-3 for a, b in zip(segs, segs[1:]))
    assert all(0 <= x['p'] <= 100 for x in S['ev']) and S['ev'][-1]['p'] in (0.0, 100.0)
    lents = [x for x in S['ev'] if x['lent']]
    assert lents and all(x['t'] >= S['lent_debut'] for x in lents)


def test_le_pourcentage_de_depart_est_le_pourcentage_publie():
    S = V.scenario(match(p=80.0, sd=90.0, se=80.0), 'fr', n_sim=3000)
    assert abs(S['ev'][0]['p'] - 80.0) < 8                         # le premier panier ne fait que bouger le % publié


def test_marqueurs_et_noms():
    assert V.nom_court_joueur('WASHINGTON JR., TYTY') == 'Washington'
    assert V.nom_court_joueur('Victor Wembanyama') == 'Wembanyama'
    assert V.nom_joueur('DE COLO, NANDO') == 'Nando De Colo'
    S = V.scenario(match(), 'en', n_sim=2000)
    assert S['noms'] == ['Anadolu Efes', 'Valencia'] and S['txt']['qt'] == 'Q'
    assert {x['qui'] for x in S['ev'] if x['qui']} <= {'Payne', 'Strazel', 'Larkin', 'Shorts', 'Brooks'}


def test_aucun_mot_interdit(S):
    for t in V.textes(S) + V.textes(V.scenario(match(), 'en', n_sim=2000)):
        assert not V.MOTS_INTERDITS.search(t), t
    assert V.MOTS_INTERDITS.search('la co' + 'te du match') and not V.MOTS_INTERDITS.search('Paris Basketball (heure de Paris)')
    visibles = re.sub(r'<!--.*?-->', '', SCENE, flags=re.S)
    assert not V.MOTS_INTERDITS.search(visibles)


def test_choix_du_match():
    maintenant = dt.datetime(2026, 12, 11, 9, 0, tzinfo=dt.timezone.utc)
    nba = {'matchs': [match(comp='N', mid='N2026_1', debut='2026-12-12T00:30Z', offert=True)]}
    eu = {'matchs': [match(mid='E2026_2', debut='2026-12-11T19:45Z'), match(mid='E2026_3', debut='2026-12-11T20:00Z', offert=True)]}
    assert V.choisir([eu, nba], None, maintenant)['id'] == 'E2026_3'             # l'offert du jour d'abord
    assert V.choisir([eu, nba], 'N2026_1', maintenant)['id'] == 'N2026_1'
    assert V.choisir([{'matchs': []}], None, maintenant) is None


def test_scene_autonome():
    assert 'window.charger' in SCENE and 'window.image' in SCENE
    assert not re.search(r'https?://', re.sub(r'<!--.*?-->', '', SCENE, flags=re.S))   # rien de l'extérieur
    assert '../algo/polices/' in SCENE and 'noindex' in SCENE
    assert 'Math.random' not in SCENE                                                  # tout vient du scénario


def test_bande_son():
    S = V.scenario(match(), 'fr', n_sim=1500)
    S = dict(S, duree=6.0, ev=[x for x in S['ev'] if x['t'] < 6])
    a = V.bande_son(S)
    assert a.shape[1] == 2 and np.isfinite(a).all() and float(np.abs(a).max()) <= 0.951


def test_workflow():
    nom = re.search(r'^name:\s*(.+)$', WF, re.M).group(1)
    assert ': ' not in nom
    for f in ('/basket/video_basket.py', '/basket/video_scene.html', '/basket/pages_basket.py', '/algo/polices/', '/scripts/r2_io.py'):
        assert f in WF
    assert 'workflow_dispatch' in WF and 'schedule' not in WF and 'upload-artifact' not in WF
    assert 'api.telegram.org' in WF and 'TELEGRAM_CHAT_ID' in WF and 'echo "${TELEGRAM' not in WF
