"""746 : catégorie du tournoi sur les derniers matchs, bilan par niveau (ATP / Challenger / ITF × principal / qualifs)."""
import datetime as dt
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'simulateur'))
sys.path.insert(0, str(R / 'scripts'))
import infos_avant_match as I  # noqa: E402


def test_etiquettes():
    assert I.etiquette_archive({'circuit': 'ATP', 'niveau': 'G'}) == 'GC'
    assert I.etiquette_archive({'circuit': 'ATP', 'niveau': 'M'}) == 'ATP 1000'
    assert I.etiquette_archive({'circuit': 'CH', 'niveau': 'C'}) == 'CH'
    assert I.etiquette_archive({'circuit': 'CH', 'niveau': 'A'}) == 'ATP'        # qualifs d'un tournoi ATP
    assert I.etiquette_archive({'circuit': 'ITF', 'niveau': '50+H'}) == 'W50'
    assert I.etiquette_archive({'circuit': 'ITF', 'niveau': 'C'}) == 'WTA 125'
    assert I.etiquette_archive({'circuit': 'WTA', 'niveau': 'PM'}) == 'WTA 1000'
    assert I.etiquette_tennisapi('Challenger', 75, 'Lisbon, Portugal') == 'CH 75'
    assert I.etiquette_tennisapi('Challenger', None, 'Trnava') == 'CH'
    assert I.etiquette_tennisapi('ATP', 2000, 'X') == 'GC' and I.etiquette_tennisapi('ATP', None, 'Wimbledon') == 'GC'
    assert I.etiquette_tennisapi('WTA', 500, 'Adelaide') == 'WTA 500'
    assert I.etiquette_tennisapi('Davis Cup', None, 'Davis Cup') == 'Coupe'
    assert I.etiquette_itf('ITF M15+H Yanagawa Men') == 'M15' and I.etiquette_itf('M25 Vic') == 'M25'
    assert [I.niveau_de(c) for c in ('GC', 'ATP 250', 'CH 75', 'WTA 125', 'M25', 'W35', 'ITF', 'Coupe')] == \
        ['tour', 'tour', 'ch', 'ch', 'itf', 'itf', 'itf', None]


def m_(d, g, p, src, cat, tour=6, tn='T'):
    return {'date': d, 'circuit': 'CH', 'surface': 'Hard', 'nom_g': g, 'nom_p': p, 'sets': [(6, 3), (6, 4)], 'complet': True,
            'niveau': '', 'tour': tour, 'num': 0, 'source': src, '_cat': cat, '_tn': tn, 'tournoi': tn}


def test_derniers_et_niveaux():
    d0 = dt.date(2026, 11, 1)
    L = [m_(d0, 'Alpha One', 'B1', 'tennisapi', 'CH 75', tour=0),            # qualif gagnée
         m_(d0 + dt.timedelta(days=1), 'Alpha One', 'B2', 'tennisapi', 'CH 75'),
         m_(d0 + dt.timedelta(days=2), 'B3', 'Alpha One', 'tennisapi', 'CH 75'),
         dict(m_(d0 + dt.timedelta(days=5), 'Alpha One', 'B4', 'itf', 'M25', tn='Vic'), tour_itf='Final'),
         m_(d0 + dt.timedelta(days=6), 'Alpha One', 'B5', 'tennisapi', 'Coupe')]
    der = {}
    H, F, k = I.rejouer(L, der=der)
    D = I.derniers(der[k('Alpha One')])
    assert [x['cat'] for x in D] == ['Coupe', 'M25', 'CH 75', 'CH 75', 'CH 75']
    assert D[-1]['q'] is True and D[2] == {'date': '2026-11-03', 'cat': 'CH 75', 'q': False, 'tournoi': 'T', 'adv': 'B3',
                                           'g': 0, 'score': '3-6 4-6'}
    N = I.niveaux(der[k('Alpha One')], dt.date(2026, 12, 1))
    assert N == {'ch': {'p': [1, 1], 'q': [1, 0]}, 'itf': {'p': [1, 0], 'q': [0, 0]}}       # équipes hors bilan
    assert I.niveaux_compacts(N) == [0, 0, 0, 0, 1, 1, 1, 0, 1, 0, 0, 0]
    doc = I.construire([{'uid': 'u', 'home': 'Alpha One', 'away': 'B3', 'circuit': 'CH'}], H, F, k, dt.date(2026, 12, 1), {}, der)
    assert doc['u']['home']['niveaux'] == N and len(doc['u']['home']['derniers']) == 5


def test_fichier_et_page_joueur(tmp_path, monkeypatch):
    d0 = dt.date(2026, 11, 1)
    der = {}
    H, F, k = I.rejouer([m_(d0, 'Alpha One', 'Beta Two', 'tennisapi', 'CH')], der=der)
    monkeypatch.setattr(I, 'NIVEAUX_SORTIE', str(tmp_path / 'simulateur' / 'niveaux_joueurs.json'))
    (tmp_path / 'simulateur').mkdir()
    I.ecrire_niveaux_joueurs(str(tmp_path), der, H, dt.date(2026, 12, 1))
    doc = json.loads((tmp_path / 'simulateur' / 'niveaux_joueurs.json').read_text())
    assert doc['ordre'][0] == 'tour_p' and doc['joueurs'][k('Alpha One')] == [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0]
    import pages_seo as P
    P.NIVEAUX_J.clear()
    P.NIVEAUX_J.update(P.lire_niveaux(str(tmp_path), {}))

    class S:
        par_joueur = {'Alpha One': [{'circuit': 'CH'}]}
    h = P.bloc_niveaux_joueur('Alpha One', S, 'fr')
    assert 'Bilan par niveau' in h and '<td>Challenger</td><td>1–0</td><td>—</td>' in h and '<td>ATP</td>' not in h
    P.NIVEAUX_J.clear()


def test_branchements():
    s = (R / 'simulateur/infos_avant_match.py').read_text(encoding='utf-8')
    assert 'etiqueter(tout, index_feuilles(racine))' in s and 'ecrire_niveaux_joueurs(racine, der, H' in s
    h = (R / 'algo/index.html').read_text(encoding='utf-8')
    assert "am_nv_p:'Tableau principal'" in h and "am_nv_p:'Main draw'" in h and 'class="am-cat' in h
    w = (R / '.github/workflows/pronostics_quotidien.yml').read_text(encoding='utf-8')
    assert 'git add -- simulateur/niveaux_joueurs.json' in w
    assert 'simulateur/niveaux_joueurs.json' in (R / '.github/workflows/pages.yml').read_text(encoding='utf-8')
    assert '{bloc_niveaux_joueur(nom, S, L)}' in (R / 'scripts/pages_seo.py').read_text(encoding='utf-8')
