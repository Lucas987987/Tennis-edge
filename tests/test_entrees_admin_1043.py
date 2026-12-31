"""Paquet 1043 — matchs absents du site : sol pris chez TennisApi pour la liste principale, sols donnés dans l'admin,
relevé privé pour l'admin et alerte Telegram (scripts/entrees_admin.py)."""
import datetime as dt
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / 'scripts'))
sys.path.insert(0, str(RACINE / 'simulateur'))
import entrees_admin as EA  # noqa: E402
import pronostics_du_jour as PDJ  # noqa: E402

WF = (RACINE / '.github' / 'workflows' / 'pronostics_quotidien.yml').read_text(encoding='utf-8')
SRC = (RACINE / 'scripts' / 'entrees_admin.py').read_text(encoding='utf-8')
MAINT = dt.datetime(2026, 12, 16, 8, 0, tzinfo=dt.timezone.utc)


def _ecrire(d, odds, secours):
    (d / 'matches_oddspapi.json').write_text(json.dumps(odds), encoding='utf-8')
    (d / 'matchs_tennisapi.json').write_text(json.dumps(secours), encoding='utf-8')


def test_sol_tennisapi_donne_au_meme_match_de_la_liste_principale(tmp_path):
    _ecrire(tmp_path, [{'commence_time': '2026-12-16T15:00:00Z', 'home_team': 'Juan Pablo Ficovich',
                        'away_team': 'Lucas Andrade Da Silva', 'sport_title': 'ATP Challenger La Paz'}],
            [{'commence_time': '2026-12-16T14:30:00Z', 'home_team': 'Lucas Andrade Da Silva',
              'away_team': 'Juan Pablo Ficovich', 'sport_title': 'ATP La Paz', 'surface_tennisapi': 'Red clay'}])
    L = PDJ.matchs_a_venir(str(tmp_path), dt.datetime(2026, 12, 16, 8))
    assert len(L) == 1
    assert L[0]['surface_secours'] == 'Red clay'


def test_sol_par_titre_de_tournoi(tmp_path):
    _ecrire(tmp_path, [{'commence_time': '2026-12-16T15:00:00Z', 'home_team': 'Un Joueur', 'away_team': 'Deux Joueur',
                        'sport_title': 'ATP Challenger Copenhagen'}],
            [{'commence_time': '2026-12-15T12:00:00Z', 'home_team': 'Trois', 'away_team': 'Quatre',   # déjà joué : sert au sol
              'sport_title': 'ATP Challenger Copenhagen', 'surface_tennisapi': 'Hardcourt indoor'}])
    L, cv = PDJ.matchs_a_venir(str(tmp_path), dt.datetime(2026, 12, 16, 8), avec_couverture=True)
    assert [x['surface_secours'] for x in L] == ['Hardcourt indoor']
    assert cv['secours_tennisapi']['sols_par_titre'] == 1


def test_sols_donnes_dans_l_admin(tmp_path, monkeypatch):
    f = tmp_path / 's.json'
    f.write_text(json.dumps({'ATP Challenger La Paz': 'Clay', 'x': 'Carpet'}), encoding='utf-8')
    assert PDJ.surfaces_donnees(str(f)) == {'atp_challenger_la_paz': 'Clay'}
    monkeypatch.delenv('SURFACES_DONNEES', raising=False)
    assert PDJ.surfaces_donnees() == {}
    assert PDJ.surfaces_donnees(str(tmp_path / 'absent.json')) == {}
    src = (RACINE / 'simulateur' / 'pronostics_du_jour.py').read_text(encoding='utf-8')
    # 1231 : le sol donné dans l'admin reste prioritaire, puis le sol de TennisApi, puis le vote par mots
    assert "SURFACES_DONNEES.get(NR.slug(x['tournoi'])) or surface_du_match(" in src


def _flux():
    m = lambda h, a, heures, t, src='principale', sol=None: {  # noqa: E731
        'home': h, 'away': a, 'debut': MAINT + dt.timedelta(hours=heures), 'source': src, 'tournoi': t,
        'autres_noms': [None, None], 'sol_annonce': sol}
    return [m('A Un', 'B Deux', 3, 'ATP Challenger La Paz', sol='Red clay'),
            m('C Trois', 'D Quatre', 4, 'ATP Challenger La Paz'),
            m('E Cinq', 'F Six', 5, 'ATP Next Gen Finals'),
            m('G Sept', 'R16P6', 6, 'ATP Finals'),
            m('H Huit', 'I Neuf', 7, 'WTA Doha'),
            m('Site Un', 'Site Deux', 8, 'ATP Brisbane'),
            m('Vieux', 'Match', -2, 'ATP Brisbane'),
            m('Loin', 'Futur', 100, 'ATP Brisbane')]


def test_construire_raisons_et_courbes():
    doc = {'matchs': [{'home': 'Site Un', 'away': 'Site Deux', 'debut_utc': '2026-12-16T16:00:00+00:00', 'tournoi': 'ATP Brisbane'},
                      {'home': 'Avec Courbe', 'away': 'Autre', 'debut_utc': '2026-12-16T17:00:00+00:00', 'tournoi': 'ATP Brisbane'}],
           'rejets_entrees': [{'home': 'A Un', 'away': 'B Deux', 'tournoi': 'ATP Challenger La Paz', 'raison': 'surface_inconnue'},
                              {'home': 'C Trois', 'away': 'D Quatre', 'tournoi': 'ATP Challenger La Paz', 'raison': 'surface_inconnue'}]}
    direct = {'matchs': {'avec courbe|autre': {'d': '2026-12-16T17:00Z'}, 'autre|avec courbe': {'d': '2026-12-16T17:00Z'},
                         'x y|z w': {'d': '2026-12-16T18:00Z'}, 'z w|x y': {'d': '2026-12-16T18:00Z'}}}
    o = EA.construire(doc, _flux(), direct, MAINT)
    assert o['par_raison'] == {'surface_inconnue': 2, 'hors_algo': 1, 'adversaire_a_venir': 1, 'non_retenu': 1}
    assert o['absents_total'] == 5 and o['sur_site'] == 2
    assert o['surfaces_inconnues'] == [{'tournoi': 'ATP Challenger La Paz', 'cle': 'atp_challenger_la_paz', 'matchs': 2,
                                        'sol_annonce': 'Red clay'}]
    assert o['courbes'] == {'present': True, 'matchs': 2, 'site_sans_courbe': 1, 'courbes_sans_site': 1}
    assert o['site_sans_courbe'][0]['home'] == 'Site Un'
    assert o['courbes_sans_site'][0]['noms'] in ('x y|z w', 'z w|x y')


def test_cle_comme_le_site():
    assert EA.cle('Juan Pablo Ficovich') == 'juan pablo ficovich'
    assert EA.cle('Stan Wawrinka-Ö') == 'stan wawrinka o'
    assert EA.slug('ATP Challenger La Paz') == PDJ.NR.slug('ATP Challenger La Paz')


class FauxR2:
    def __init__(self, d=None):
        self.d = dict(d or {})

    def get(self, k):
        return self.d.get(k)

    def put(self, k, data, **kw):
        self.d[k] = bytes(data)


def test_pousser_et_alerte_une_fois_par_jour(tmp_path):
    (tmp_path / 'Tennis_Edge_Lab' / 'live').mkdir(parents=True)
    (tmp_path / 'Tennis_Edge_Lab' / 'live' / 'pronostics.json').write_text(json.dumps({
        'matchs': [], 'rejets_entrees': [{'home': 'A Un', 'away': 'B Deux', 'tournoi': 'ATP Challenger La Paz',
                                          'raison': 'surface_inconnue'}]}), encoding='utf-8')
    _ecrire(tmp_path, [{'commence_time': '2026-12-16T15:00:00Z', 'home_team': 'A Un', 'away_team': 'B Deux',
                        'sport_title': 'ATP Challenger La Paz'}], [])
    r2, envois = FauxR2(), []
    env = lambda t: envois.append(t) or 1  # noqa: E731
    EA.pousser(str(tmp_path), telegram=True, r2=r2, maintenant=MAINT, envoyer=env)
    o = json.loads(r2.d[EA.CLE_ENTREES])
    assert o['par_raison'] == {'surface_inconnue': 1}
    assert len(envois) == 1 and 'ATP Challenger La Paz' in envois[0]
    EA.pousser(str(tmp_path), telegram=True, r2=r2, maintenant=MAINT + dt.timedelta(hours=1), envoyer=env)
    assert len(envois) == 1                                    # déjà signalé aujourd'hui
    EA.pousser(str(tmp_path), telegram=True, r2=r2, maintenant=MAINT + dt.timedelta(hours=1), envoyer=env)
    assert json.loads(r2.d[EA.CLE_ALERTES]) == {'atp_challenger_la_paz': '2026-12-16'}


def test_journal_public_sans_noms(tmp_path, capsys):
    (tmp_path / 'Tennis_Edge_Lab' / 'live').mkdir(parents=True)
    (tmp_path / 'Tennis_Edge_Lab' / 'live' / 'pronostics.json').write_text(json.dumps({'matchs': [], 'rejets_entrees': [
        {'home': 'Joueur Secret', 'away': 'Autre Secret', 'tournoi': 'Tournoi Secret', 'raison': 'surface_inconnue'}]}),
        encoding='utf-8')
    _ecrire(tmp_path, [{'commence_time': '2026-12-16T15:00:00Z', 'home_team': 'Joueur Secret',
                        'away_team': 'Autre Secret', 'sport_title': 'Tournoi Secret'}], [])
    EA.pousser(str(tmp_path), telegram=True, r2=FauxR2(), maintenant=MAINT, envoyer=lambda t: 1)
    sortie = capsys.readouterr().out
    assert 'Secret' not in sortie
    assert 'surface_inconnue : 1' in sortie


def test_tirer(tmp_path):
    r2 = FauxR2({EA.CLE_SURFACES: json.dumps({'atp_x': 'Clay', 'atp_y': 'Carpet'}).encode()})
    EA.tirer(str(tmp_path / 's.json'), r2=r2)
    assert json.loads((tmp_path / 's.json').read_text()) == {'atp_x': 'Clay'}


def test_workflow():
    assert '/scripts/entrees_admin.py' in WF
    assert 'python scripts/entrees_admin.py tirer /tmp/gsa_surfaces.json' in WF
    assert 'SURFACES_DONNEES: /tmp/gsa_surfaces.json' in WF
    assert 'python scripts/entrees_admin.py pousser . --telegram' in WF
    assert WF.index('entrees_admin.py tirer') < WF.index('simulateur/pronostics_du_jour.py .') < WF.index('entrees_admin.py pousser')
    for mot in ('RAPIDAPI', 'CLE_PRIVEE'):
        assert mot not in SRC
