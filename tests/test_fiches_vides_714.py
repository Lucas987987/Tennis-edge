"""Paquet 714 — moins de fiches vides : identifiants au programme, collecte avant le match, clés du match à un côté."""
import collections
import datetime as dt
import json
import os
import re
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import collecte_stats_annee as SA  # noqa: E402
import pages_seo as P  # noqa: E402

lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()  # noqa: E731


def test_programme_garde_les_identifiants():
    assert "'ids': [f_['home'].get('id'), f_['away'].get('id')]" in lire('scripts/feuilles_match.py')


def test_joueurs_au_programme_collectes_en_premier(tmp_path):
    (tmp_path / 'programme').mkdir()
    auj = dt.date(2026, 12, 5)
    (tmp_path / 'programme' / '2026-12-06.json').write_text(json.dumps({'jour': '2026-12-06', 'matchs': {
        '1': {'home': 'Kunanan Pantaratorn', 'away': 'Josip Simundza', 'ids': [11, 22]},
        '2': {'home': 'Sans Id', 'away': 'Autre'}}}))
    assert SA.a_venir(auj, str(tmp_path)) == {11: 'Kunanan Pantaratorn', 22: 'Josip Simundza'}
    assert {11, 22} <= SA.actifs(auj, str(tmp_path))
    assert 'for i, nom in a_venir(aujourdhui).items():' in lire('scripts/collecte_stats_annee.py')


def test_cles_avec_un_seul_joueur_documente():
    S = type('S', (), {})()
    S.duels, S.par_joueur = collections.defaultdict(list), collections.defaultdict(list)
    prof = {P.PSA.cle('Josip Simundza'): {'tout': {'m': 7, 'ps': 59.0}, 'cl': {'rang': 717}}}
    b = P.bloc_cles({'home': 'Kunanan Pantaratorn', 'away': 'Josip Simundza', 'circuit': 'CH', 'uid': 'u'}, S, 'fr', prof, {})
    t = re.sub('<[^>]+>', '', b)
    assert 'Josip Simundza (717e mondial) affronte Kunanan Pantaratorn' in t
    assert 'Josip Simundza gagne 59 % des points au service cette saison (7 matchs avec statistiques)' in t
    assert 'pas encore de statistiques de saison pour Kunanan Pantaratorn' in t
    assert P.bloc_cles({'home': 'A B', 'away': 'C D', 'circuit': 'CH', 'uid': 'u'}, S, 'fr', {}, {}) == ''
