"""618 (Lucas : « la fiche face-à-face est très pauvre en données, il les faut toutes ») : toutes leurs rencontres
(feuilles TennisApi, analysées ou non, ITF exclu), le score vu du vainqueur, leurs moyennes dans ces duels (balles de
break converties = celles que l'adversaire n'a pas sauvées), leur saison comparée ; jamais de cote."""
import gzip
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import pages_seo as PS  # noqa: E402
from test_face_a_face_550 import _doc  # noqa: E402


def feuille(i, jour, h, a, g, sets_h, sets_a, cat='ATP', surface='Hardcourt outdoor', stats=True):
    st = {'aces': [7, None, 2, None], 'doubleFaults': [4, None, 1, None], 'firstServeAccuracy': [60, 100, 50, 80],
          'firstServePointsAccuracy': [45, 60, 30, 50], 'secondServePointsAccuracy': [20, 40, 15, 30],
          'breakPointsSaved': [3, 5, 6, 10], 'gamesWon': [13, None, 9, None]}
    return {'id': i, 'jour': jour, 'categorie': cat, 'home': {'nom': h}, 'away': {'nom': a}, 'vainqueur': g,
            'score_home': {'sets': sets_h}, 'score_away': {'sets': sets_a}, 'statut': {'type': 'finished'},
            'surface': surface, 'tour': 'Final', 'tournoi': 'Paris, France', 'stats': {'ALL': st} if stats else {}}


def ecrire(d, nom, lignes):
    os.makedirs(d, exist_ok=True)
    with gzip.open(os.path.join(d, nom), 'wt', encoding='utf-8') as f:
        for x in lignes:
            f.write(json.dumps(x) + '\n')


def test_score_stats_couverture():
    r = feuille(1, '2026-11-08', 'Ben Shelton', 'Carlos Alcaraz', 2, [6, 5], [7, 7])
    assert PS.score_gagnant(r) == '7-6 7-5'
    s = PS.stats_rencontre(r['stats']['ALL'], 'home')
    assert s['ac'] == 7 and s['pr'] == (60, 100) and s['bc'] == (4, 10)        # 10 balles de break, 6 sauvées par l'adversaire
    assert PS.stats_rencontre(r['stats']['ALL'], 'away')['bc'] == (2, 5)
    assert PS.debut_couverture({'2019-05': 70, '2024-07': 300, '2024-08': 900, '2024-09': 500, '2024-10': 40}) == '2024-07-01'
    assert PS.debut_couverture({}) is None


def test_lire_rencontres(tmp_path):
    ecrire(str(tmp_path / 'historique' / 'feuilles'), '2025-06-01.jsonl.gz', [
        feuille(1, '2025-06-01', 'Carlos Alcaraz', 'Jannik Sinner', 1, [6, 6], [4, 3], surface='Red clay'),
        feuille(2, '2025-06-01', 'A Itf', 'B Itf', 1, [6, 6], [0, 0], cat='ITF Men')])
    ecrire(str(tmp_path / 'feuilles'), '2026-11-08.jsonl.gz', [
        feuille(3, '2026-11-08', 'Jannik Sinner', 'Carlos Alcaraz', 1, [7, 6], [6, 4]),
        feuille(1, '2025-06-01', 'Carlos Alcaraz', 'Jannik Sinner', 1, [6, 6], [4, 3], surface='Red clay')])   # même feuille : une fois
    R = PS.lire_rencontres(str(tmp_path))
    k = frozenset(('carlos alcaraz', 'jannik sinner'))
    assert list(R) == [k] and [x['jour'] for x in R[k]] == ['2026-11-08', '2025-06-01']
    assert R[k][0]['g'] == 'jannik sinner' and R[k][1]['surface'] == 'Clay' and R[k][1]['score'] == '6-4 6-3'


def test_page_face_complete(tmp_path):
    ecrire(str(tmp_path / 'feuilles'), '2026-11-15.jsonl.gz', [
        feuille(10, '2026-11-15', 'Jannik Sinner', 'Carlos Alcaraz', 2, [4, 4], [6, 6]),
        feuille(11, '2026-11-08', 'Carlos Alcaraz', 'Jannik Sinner', 1, [6, 6], [3, 4]),
        feuille(12, '2025-09-07', 'Jannik Sinner', 'Carlos Alcaraz', 2, [2, 6], [6, 3], stats=False)])
    avant = dict(PS.RENCONTRES), list(PS.RENCONTRES_DEPUIS)
    try:
        PS.RENCONTRES.clear(); PS.RENCONTRES.update(PS.lire_rencontres(str(tmp_path)))
        PS.RENCONTRES_DEPUIS[0] = '2024-07-01'
        S = PS.Site(PS.matchs_publiables(_doc(), '2026-11-24T12:00'))
        h = PS.page_face('carlos-alcaraz-vs-jannik-sinner', S, 'fr').replace('&#x27;', "'")
        en = PS.page_face('carlos-alcaraz-vs-jannik-sinner', S, 'en')
    finally:
        PS.RENCONTRES.clear(); PS.RENCONTRES.update(avant[0]); PS.RENCONTRES_DEPUIS[:] = avant[1]
    assert 'Toutes leurs rencontres' in h and 'depuis juillet 2024' in h and 'All their meetings' in en
    assert '<b>3 – 0</b>' in h                                         # 3 rencontres, toutes gagnées par Alcaraz
    assert 'href="/match/2026-11-15_js_ca">✓ Carlos Alcaraz</a>' in h  # analysée par l'algo : le lien
    assert 'Dans leurs duels' in h and 'sur leurs 2 rencontres avec statistiques' in h
    assert 'Balles de break converties' in h and "Ce que l'algo annonçait" in h
    for mot in ('cote', 'marché', 'Pinnacle', 'odds'):
        assert mot not in h + en, mot


def test_construction_et_workflow():
    p = open(os.path.join(R, '.github/workflows/pages.yml'), encoding='utf-8').read()
    assert '            historique/feuilles\n            feuilles\n' in p
    s = open(os.path.join(R, 'scripts/pages_seo.py'), encoding='utf-8').read()
    assert 'RENCONTRES.update(lire_rencontres(racine))' in s


def test_pages_des_2_rencontres(tmp_path):
    """618 bis (Lucas : « créé dès 2 rencontres au total ») : une page dès 2 rencontres, analysées ou non ; une seule
    page par paire ; sans match analysé, pas de section « Ce que l'algo annonçait »."""
    ecrire(str(tmp_path / 'feuilles'), '2026-10-01.jsonl.gz', [
        feuille(20, '2026-10-01', 'Zed Un', 'Yan Deux', 1, [6, 6], [2, 2]),
        feuille(21, '2025-08-21', 'Yan Deux', 'Zed Un', 1, [6, 6], [3, 4]),
        feuille(22, '2025-08-21', 'Xavier Seul', 'Yan Deux', 1, [6, 6], [3, 4]),          # une seule rencontre : rien
        feuille(23, '2026-11-15', 'Jannik Sinner', 'Carlos Alcaraz', 2, [4, 4], [6, 6]),
        feuille(24, '2026-11-08', 'Carlos Alcaraz', 'Jannik Sinner', 1, [6, 6], [3, 4])])
    avant = dict(PS.RENCONTRES)
    try:
        PS.RENCONTRES.clear(); PS.RENCONTRES.update(PS.lire_rencontres(str(tmp_path)))
        S = PS.Site(PS.matchs_publiables(_doc(), '2026-11-24T12:00'))
        n0 = len(S.faces)
        S.ajouter_rencontres(PS.RENCONTRES)
        assert len(S.faces) == n0 + 1 and 'yan-deux-vs-zed-un' in S.faces           # Sinner – Alcaraz : déjà là
        assert S.faces['yan-deux-vs-zed-un']['matchs'] == [] and PS.n_face(S.faces['yan-deux-vs-zed-un']) == 2
        h = PS.page_face('yan-deux-vs-zed-un', S, 'fr').replace('&#x27;', "'")
        assert 'Toutes leurs rencontres' in h and "Ce que l'algo annonçait" not in h and '<b>1 – 1</b>' in h
        assert 'leurs 2 rencontres (1 – 1)' in h                                     # description de la page
        PS.construire(_doc(), str(tmp_path / 'site'), maintenant='2026-11-24T12:00')
        assert (tmp_path / 'site' / 'face-a-face' / 'yan-deux-vs-zed-un.html').exists()
        assert '2 rencontres' in (tmp_path / 'site' / 'face-a-face.html').read_text(encoding='utf-8')
    finally:
        PS.RENCONTRES.clear(); PS.RENCONTRES.update(avant)
