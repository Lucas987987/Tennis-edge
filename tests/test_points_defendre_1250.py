# 1250 (31/12/2026) : les points à défendre (simulateur/points_defendre.py), affichés sur les pages joueurs et les classements
import gzip
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / 'simulateur'))
sys.path.insert(0, str(RACINE / 'scripts'))
import points_defendre as PD  # noqa: E402


def _m(jour, cat, circuit, tour, g, p, tournoi='Brisbane, Australia', tu=1):
    return {'jour': jour, 'categorie': circuit, 'points_tournoi': cat, 'tour': tour, 'tournoi': tournoi, 'tournoi_unique': tu,
            'home': {'nom': g}, 'away': {'nom': p}, 'vainqueur': 1}


def _ecrire(racine, jour, L):
    d = racine / 'historique' / 'feuilles'
    d.mkdir(parents=True, exist_ok=True)
    with gzip.open(d / f'{jour}.jsonl.gz', 'wt', encoding='utf-8') as f:
        for x in L:
            f.write(json.dumps(x) + '\n')


def _tableau_250(racine):
    # un 250 WTA à 32 : R32, R16, QF, SF, F ; Anna gagne tout, Bea perd en finale, Cleo en quart, Dana au 1er tour
    _ecrire(racine, '2026-01-05', [_m('2026-01-05', 250, 'WTA', 'Round of 32', 'Anna A', 'Dana D')])
    _ecrire(racine, '2026-01-07', [_m('2026-01-07', 250, 'WTA', 'Round of 16', 'Anna A', 'Eva E')])
    _ecrire(racine, '2026-01-08', [_m('2026-01-08', 250, 'WTA', 'Quarterfinals', 'Bea B', 'Cleo C')])
    _ecrire(racine, '2026-01-09', [_m('2026-01-09', 250, 'WTA', 'Semifinals', 'Anna A', 'Fay F')])
    _ecrire(racine, '2026-01-11', [_m('2026-01-11', 250, 'WTA', 'Final', 'Anna A', 'Bea B')])


def test_bareme_et_fenetre(tmp_path):
    _tableau_250(tmp_path)
    d = PD.calculer(str(tmp_path), '2026-12-31')
    J = d['joueurs']
    assert J['anna a'] == [['2026-01-11', 'Brisbane', 'W', 250]]
    assert J['bea b'][0][2:] == ['F', 163] and J['cleo c'][0][2:] == ['QF', 54] and J['fay f'][0][2:] == ['SF', 98]
    assert J['eva e'][0][2:] == ['R16', 30] and J['dana d'][0][2:] == ['R32', 1]          # 1er tour d'un 250 WTA : 1 point
    # hors fenêtre (un an + 35 jours plus tard) : plus rien à défendre
    assert PD.calculer(str(tmp_path), '2027-03-15')['joueurs'] == {}


def test_qualifications_ignorees(tmp_path):
    _ecrire(tmp_path, '2026-01-12', [_m('2026-01-12', 2000, 'ATP', 'Qualification Round 1', 'Gus G', 'Hal H',
                                        tournoi='Australian Open, Melbourne, Australia, Qualifying', tu=2)])
    assert PD.calculer(str(tmp_path), '2026-12-31')['joueurs'] == {}


def test_ecrit_le_fichier(tmp_path):
    _tableau_250(tmp_path)
    (tmp_path / 'simulateur').mkdir()
    assert PD.main(['x', str(tmp_path), '--jour', '2026-12-31']) == 0
    doc = json.loads((tmp_path / 'simulateur' / 'points_defendre.json').read_text(encoding='utf-8'))
    assert doc['jour'] == '2026-12-31' and doc['fenetre_j'] == 35 and 'anna a' in doc['joueurs']


def test_pages_joueur_et_classements():
    import pages_seo as PS
    PS.charger_points_defendre({'jour': '2026-12-31', 'fenetre_j': 35, 'joueurs': {'anna a': [['2026-01-11', 'Brisbane', 'W', 250]]}})
    b = PS.bloc_points_defendre('anna a', 'fr')
    assert '🛡️ Points à défendre' in b and '250 points à défendre' in b and 'Brisbane 2026 · titre' in b and '5 prochaines semaines' in b
    assert 'Points to defend' in PS.bloc_points_defendre('anna a', 'en')
    assert PS.bloc_points_defendre('inconnu', 'fr') == '' and PS.points_a_defendre('anna a') == 250
    s = (RACINE / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert '{bloc_adn(PSA.cle(nom), L)}{bloc_points_defendre(PSA.cle(nom), L)}' in s
    assert "simulateur/points_defendre.json" in (RACINE / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
    w = (RACINE / '.github' / 'workflows' / 'pronostic.yml').read_text(encoding='utf-8')
    assert 'python simulateur/points_defendre.py .' in w and 'simulateur/points_defendre.json' in w
    PS.PTS_DEF[0] = None
