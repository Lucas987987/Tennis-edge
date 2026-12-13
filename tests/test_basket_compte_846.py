"""846 (10/12/2026, Lucas : « comme pour le tennis, on affiche le % » ; « il faut que l'on voie clairement compte
gratuit ») : le % de chaque match de basket est gratuit avec un compte confirmé ; les pages Google des matchs à venir le
montrent à ce visiteur (jamais dans le HTML) ; les pages NBA des matchs joués montrent le % publié, figé, et le verdict."""
import datetime as dt
import os
import re
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'basket'))
sys.path.insert(0, os.path.join(R, 'basket', 'nba'))
import previsions as PV  # noqa: E402
import previsions_nba as PVN  # noqa: E402
import pages_basket as PB  # noqa: E402
import pages_nba as PN  # noqa: E402

DOC = {'matchs': [
    {'id': 'E2026_1', 'statut': 'a_venir', 'debut': '2026-12-11T19:00Z', 'p_dom': 62.0, 'score_dom': 80, 'score_ext': 75,
     'joueurs': {'dom': [{'x': 1}], 'ext': []}},
    {'id': 'E2026_2', 'statut': 'a_venir', 'debut': '2026-12-11T19:00Z', 'p_dom': 40.0, 'score_dom': 70, 'score_ext': 74,
     'joueurs': {'dom': [{'x': 1}], 'ext': []}}]}


def test_version_compte_le_pourcentage_seulement():
    c = PV.version_compte(DOC, {'E2026_2'}, '2026-12-10T12:00Z')
    a, b = c['matchs']
    assert c['acces'] == 'compte' and a['verrou'] is True and a['p_dom'] == 62.0
    assert 'score_dom' not in a and 'score_ext' not in a and a['joueurs'] == {'dom': [], 'ext': []}
    assert b['score_dom'] == 70 and not b.get('verrou')                   # le match offert, en entier
    assert PV.version_libre(DOC, {'E2026_2'}, '2026-12-10T12:00Z')['matchs'][0].get('p_dom') is None
    assert DOC['matchs'][0]['score_dom'] == 80                             # le document complet n'est pas touché
    n = PVN.version_compte(dict(DOC, matchs=[dict(DOC['matchs'][0], absents=['x'])]), set(), '2026-12-10T12:00Z')
    assert n['matchs'][0]['p_dom'] == 62.0 and 'absents' not in n['matchs'][0]


def test_worker_compte_confirme():
    W = open(os.path.join(R, 'workers', 'algo', 'worker.js'), encoding='utf-8').read()
    assert "export const COMPTES = Object.freeze({ '/basket.json': 'basket_compte.json', '/nba.json': 'nba_compte.json', '/foot.json': 'foot_compte.json' });" in W   # 949 : + foot
    assert "chemin in COMPTES)) { const u = await utilisateur(req, env); compte = !!(u && u.verifie); }" in W


def test_appli_dit_compte_gratuit():
    H = open(os.path.join(R, 'algo', 'basket.html'), encoding='utf-8').read()
    for x in ("Le % de l'algo est GRATUIT avec un compte", '🎁 Créer mon compte gratuit · 3 jours offerts', "🔓 <b>Compte gratuit</b>",
              "const COMPTE = () => D && D.acces === 'compte';", '&& p != null && !m.verrou;', '🔒 Score attendu et joueurs : Plus'):
        assert x in H, x


def test_page_a_venir_panneau_sans_chiffre():
    html = PB.panneau_compte('E2026_1', '/basket.json', 'Real Madrid', 'Paris Basketball')
    assert 'data-id="E2026_1"' in html and 'gratuit avec un compte' in html and '/?compte=inscription' in html
    assert not re.search(r'\d\s*%', html)
    assert "fetch(z.getAttribute('data-src')" in PB.VENIR_JS and 'x.p_dom' in PB.VENIR_JS


def test_nba_joue_pourcentage_publie():
    j = [{'id': 'a-b-2026-12-10', 'saison': 2026, 'espn': '9', 'pd': 100, 'pe': 90, 'nom_dom': 'A', 'nom_ext': 'B'}]
    S = {'N2026_9': {'p_dom': 65.0, 'debut': '2026-12-10T00:00Z', 'fige_le': '2026-12-09T20:00Z'}}
    assert PN.publies(S, j) == {'a-b-2026-12-10': 65.0}
    assert PN.publies({'N2026_9': dict(S['N2026_9'], fige_le='2026-12-10T00:30Z')}, j) == {}     # figé après le début : non
    assert PN.publies({'N2026_9': dict(S['N2026_9'], debut='2026-12-01T00:00Z')}, j) == {}      # avant le lancement : non
    h, d = PN.bloc_algo(j[0], 65.0)
    assert 'gagnant à 65 % (cote juste 1,54)' in h and 'vu juste' in h and 'rodage' in h and 'cote juste 1,54' in d
    assert 'fair odds 1.54' in PN.bloc_algo(j[0], 65.0, 'en')[0]
