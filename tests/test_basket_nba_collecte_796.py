"""796 : collecte NBA — matchs à venir (a_venir.json), prolongations, matchs des étoiles ; lecteur du tableau ESPN
défensif. Hors réseau, avec de fausses réponses à la forme d'ESPN (celle que lit déjà collecte_nba.py)."""
import datetime as dt
import gzip
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
import collecte_nba as C  # noqa: E402

UTC = dt.timezone.utc
MAINTENANT = dt.datetime(2026, 12, 8, 21, 0, tzinfo=UTC)


def evenement(eid, date, dom, ext, etat='pre', type_saison=2, fini=False, nom_etat='STATUS_SCHEDULED', **comp):
    return {'id': eid, 'date': date, 'name': f'{ext} at {dom}', 'season': {'year': 2027, 'type': type_saison},
            'competitions': [{'date': date, 'competitors': [{'homeAway': 'home', 'team': {'abbreviation': dom}, 'score': '0'},
                                                             {'homeAway': 'away', 'team': {'abbreviation': ext}, 'score': '0'}],
                              'status': {'period': 0, 'type': {'completed': fini, 'state': etat, 'name': nom_etat}}, **comp}]}


def test_matchs_a_venir():
    j = {'events': [
        evenement('1', '2026-12-09T00:30Z', 'BOS', 'NY'),
        evenement('2', '2026-12-09T03:00Z', 'LAL', 'GS', neutralSite=False),
        evenement('3', '2026-12-08T18:00Z', 'MIA', 'ORL', etat='in', nom_etat='STATUS_IN_PROGRESS'),      # en cours : sauté
        evenement('4', '2026-12-08T00:00Z', 'DEN', 'UTAH', etat='post', fini=True, nom_etat='STATUS_FINAL'),
        evenement('5', '2026-12-09T01:00Z', 'CHI', 'DET', etat='post', nom_etat='STATUS_POSTPONED'),       # reporté : sauté
        evenement('6', '2026-12-09T01:00Z', 'ATL', 'CLE', type_saison=1),                                  # présaison : sauté
        evenement('7', '2026-12-10T01:30Z', 'OKC', 'SA', type_saison=3, neutralSite=True),
        evenement('8', '2026-12-10T00:00Z', 'PHI', 'MIL', type_saison=5)]}
    A = C.lire_a_venir(j, MAINTENANT)
    assert [m['id'] for m in A] == ['1', '2', '7', '8']
    assert A[0] == {'id': '1', 'date': '2026-12-09T00:30Z', 'dom': 'BOS', 'ext': 'NY', 'saison': 2026, 'type': 'reguliere', 'etoiles': False}
    assert A[1]['neutre'] is False and A[2]['neutre'] is True and A[2]['type'] == 'finales' and A[3]['type'] == 'play_in'
    assert 'neutre' not in A[0]                                         # pas dit par ESPN : pas inventé


def test_lecture_defensive():
    assert C.lire_tableau(None) == [] and C.lire_tableau({}) == [] and C.lire_tableau({'events': 'x'}) == []
    assert C.lire_tableau([1, 2]) == [] and C.lire_a_venir({'events': [None, 3, 'x', {}]}, MAINTENANT) == []
    casses = [
        {'id': '1'},                                                     # sans saison
        {'id': '2', 'season': {'year': 'x', 'type': 2}},                 # année illisible
        {'id': '3', 'season': {'year': 2027, 'type': 2}},                # sans compétition : ni équipes ni date
        {'id': '4', 'season': {'year': 2027, 'type': 2}, 'date': '2026-12-09T00:30Z', 'competitions': 'x'},
        {'id': '5', 'season': {'year': 2027, 'type': 2}, 'date': 'demain',
         'competitions': [{'competitors': [{'homeAway': 'home', 'team': {'abbreviation': 'BOS'}}, {'homeAway': 'away', 'team': {'abbreviation': 'NY'}}]}]},
        {'id': '6', 'season': {'year': 2027, 'type': 2}, 'date': '2026-12-09T00:30Z',
         'competitions': [{'competitors': [{'homeAway': 'home', 'team': None}, None, {'homeAway': 'away'}], 'status': None, 'notes': 'x'}]},
        {'season': {'year': 2027, 'type': 2}, 'date': '2026-12-09T00:30Z'},                                # sans id
        {'id': '8', 'season': {'year': 2027, 'type': 2}, 'date': '2026-12-09T00:30Z',                     # sans statut : la date décide
         'competitions': [{'competitors': [{'homeAway': 'home', 'team': {'abbreviation': 'BOS'}}, {'homeAway': 'away', 'team': {'abbreviation': 'NY'}}]}]},
        {'id': '9', 'season': {'year': 2027, 'type': 2}, 'date': '2026-12-08T20:00Z',                     # sans statut, heure passée
         'competitions': [{'competitors': [{'homeAway': 'home', 'team': {'abbreviation': 'BOS'}}, {'homeAway': 'away', 'team': {'abbreviation': 'NY'}}]}]}]
    T = C.lire_tableau({'events': casses})
    assert [e['id'] for e in T] == ['3', '4', '5', '6', '8', '9'] and all(not e['fini'] for e in T)       # 769 : forme gardée
    assert [m['id'] for m in C.lire_a_venir({'events': casses}, MAINTENANT)] == ['8']
    assert C.date_utc('2026-12-09T00:30Z') == dt.datetime(2026, 12, 9, 0, 30, tzinfo=UTC) and C.date_utc(None) is None


def test_fichier_a_venir(tmp_path, monkeypatch):
    monkeypatch.setattr(C, 'BRUT', str(tmp_path))
    reponses = {'20261207': {'events': []},
                '20261208': {'events': [evenement('1', '2026-12-09T00:30Z', 'BOS', 'NY'), evenement('0', '2026-12-08T18:00Z', 'MIA', 'ORL', etat='in')]},
                '20261209': {'events': [evenement('2', '2026-12-10T03:00Z', 'LAL', 'GS')]},
                '20261210': {'events': [evenement('3', '2026-12-11T00:00Z', 'EAST', 'WEST')]}}
    panne, vus = set(), []

    def get(url):
        vus.append(url)
        d = url[-8:]
        return (500, '') if d in panne else (200, json.dumps(reponses[d]))
    journal = []
    doc = C.collecter_a_venir(dt.date(2026, 12, 8), MAINTENANT, get, journal.append)
    assert [u[-8:] for u in vus] == ['20261207', '20261208', '20261209', '20261210']                       # veille → J+2
    lu = json.loads((tmp_path / 'a_venir.json').read_text(encoding='utf-8'))
    assert lu == doc and (lu['du'], lu['au']) == ('2026-12-08', '2026-12-10')
    assert [(m['id'], m['date'], m['dom'], m['ext'], m['etoiles']) for m in lu['matchs']] == [
        ('1', '2026-12-09T00:30Z', 'BOS', 'NY', False), ('2', '2026-12-10T03:00Z', 'LAL', 'GS', False),
        ('3', '2026-12-11T00:00Z', 'EAST', 'WEST', True)]
    assert 'Matchs à venir (2026-12-08 → 2026-12-10) : 3' in journal[-1] and 'étoiles' in journal[-1]
    # un tableau illisible : les matchs à venir déjà connus sont gardés ; tous illisibles : fichier intact
    panne.add('20261209')
    assert [m['id'] for m in C.collecter_a_venir(dt.date(2026, 12, 8), MAINTENANT, get, journal.append)['matchs']] == ['1', '2', '3']
    panne.update(reponses)
    octets = (tmp_path / 'a_venir.json').read_bytes()
    assert C.collecter_a_venir(dt.date(2026, 12, 8), MAINTENANT, get, journal.append) is None
    assert (tmp_path / 'a_venir.json').read_bytes() == octets
    # le lendemain soir : le match 1 est joué, il sort du fichier
    panne.clear()
    reponses['20261208'] = {'events': [evenement('1', '2026-12-09T00:30Z', 'BOS', 'NY', etat='post', fini=True)]}
    reponses['20261211'] = {'events': []}
    doc = C.collecter_a_venir(dt.date(2026, 12, 9), MAINTENANT + dt.timedelta(days=1), get, journal.append)
    assert [m['id'] for m in doc['matchs']] == ['2', '3']


def feuille(minutes_dom, minutes_ext, dom='GS', ext='CHI', periode=None, periodes_jouees=0):
    """Résumé ESPN minimal : 5 joueurs par équipe, minutes données, 20 points chacun."""
    joueurs = lambda base, mn: [{'athlete': {'id': str(base + k), 'displayName': f'J{base + k}'}, 'starter': True,
                                 'stats': [str(mn // 5 + (1 if k < mn % 5 else 0)), '20']} for k in range(5)]
    cpt = lambda cote, code: {'homeAway': cote, 'team': {'abbreviation': code}, 'score': '100',
                              **({'linescores': [{'displayValue': '25'}] * periodes_jouees} if periodes_jouees else {})}
    return {'header': {'competitions': [{'date': '2026-12-05T00:30Z', **({'status': {'period': periode}} if periode is not None else {}),
                                         'competitors': [cpt('home', dom), cpt('away', ext)]}]},
            'boxscore': {'players': [{'team': {'abbreviation': c}, 'statistics': [{'labels': ['MIN', 'PTS'], 'athletes': joueurs(b, mn)}]}
                                     for c, b, mn in ((dom, 10, minutes_dom), (ext, 20, minutes_ext))]}}


def test_prolongations():
    assert C.lire_resume(feuille(240, 240))['prol'] == 0
    assert C.lire_resume(feuille(265, 265))['prol'] == 1                 # sans période chez ESPN : les minutes
    assert C.lire_resume(feuille(290, 289))['prol'] == 2
    assert C.lire_resume(feuille(264, 266))['prol'] == 1                 # minutes arrondies joueur par joueur
    assert C.lire_resume(feuille(274, 240))['prol'] == 0                 # une seule équipe gonflée : pas une prolongation
    assert C.lire_resume(feuille(239, 224))['prol'] == 0
    assert C.lire_resume(feuille(240, 240, periode=6))['prol'] == 2      # le statut le dit
    assert C.lire_resume(feuille(100, 100, periodes_jouees=5))['prol'] == 1   # scores par période, feuille sans minutes
    assert C.lire_resume(feuille(100, 100))['prol'] == 0 and C.prol_minutes(C.lire_resume(feuille(100, 100))) is None
    m = C.lire_resume(feuille(240, 240))
    assert coherent_et_sans_etoiles(m)


def coherent_et_sans_etoiles(m):
    return C.coherent(m) and 'etoiles' not in m and 'neutre' not in m


def test_matchs_des_etoiles():
    m = C.lire_resume(feuille(265, 265, dom='EAST', ext='WEST'))
    assert m['etoiles'] is True and m['prol'] == 0                       # pas de « prolongation » déduite des minutes
    assert C.est_etoiles('STARS', 'STRIPES') and C.est_etoiles('LEB', 'GIA') and not C.est_etoiles('BOS', 'UTAH')
    assert C.est_etoiles('BOS', 'NY', 'ALLSTAR') and C.est_etoiles('', '', None, 'Rising Stars Final') and not C.est_etoiles('', '')
    assert len(C.FRANCHISES) == 30
    T = C.lire_tableau({'events': [evenement('1', '2027-02-15T01:00Z', 'EAST', 'WEST'), evenement('2', '2027-02-15T01:00Z', 'BOS', 'NY')]})
    assert [e['etoiles'] for e in T] == [True, False]


def test_completer_les_saisons_deja_collectees(tmp_path, monkeypatch):
    monkeypatch.setattr(C, 'BRUT', str(tmp_path))
    brut = lambda **k: {**C.lire_resume(feuille(**k)), 'prol': 0, 'type': 'reguliere'}
    etoiles = brut(minutes_dom=240, minutes_ext=240, dom='LEB', ext='DUR')
    etoiles.pop('etoiles')
    C.ecrire_saison({'saison': 2024, 'matchs': {'1': brut(minutes_dom=240, minutes_ext=241), '2': brut(minutes_dom=265, minutes_ext=264),
                                                '3': etoiles, '4': brut(minutes_dom=0, minutes_ext=0)}})
    journal = []
    assert C.completer_tout(journal.append) == {2024: 2}
    M = C.lire_saison(2024)['matchs']
    assert [M[i]['prol'] for i in '1234'] == [0, 1, 0, 0] and M['3']['etoiles'] is True and 'etoiles' not in M['1']
    assert '1 avec prolongation, 1 des étoiles, 1 feuilles sans minutes' in journal[0]
    octets = (tmp_path / 'NBA2024.json.gz').read_bytes()
    assert C.completer_tout(journal.append) == {2024: 0} and (tmp_path / 'NBA2024.json.gz').read_bytes() == octets
    # la collecte normale le fait aussi (reparer), sans rien demander à ESPN pour ces matchs
    C.ecrire_saison({'saison': 2024, 'matchs': {'2': brut(minutes_dom=265, minutes_ext=264)}})
    sais, mod = {}, set()
    C.reparer(sais, mod, 10 ** 12, lambda u: 1 / 0, lambda *_: None)
    assert sais[2024]['matchs']['2']['prol'] == 1 and mod == {2024}


def test_collecte_complete_796(tmp_path, monkeypatch):
    """Un passage entier : a_venir.json écrit, match fini rangé avec ses prolongations (périodes du tableau), match
    des étoiles marqué."""
    monkeypatch.setattr(C, 'BRUT', str(tmp_path))
    fini = evenement('10', '2026-12-07T00:30Z', 'GS', 'CHI', etat='post', fini=True)
    fini['competitions'][0]['status']['period'] = 5
    etoiles = evenement('11', '2026-12-07T01:00Z', 'EAST', 'WEST', etat='post', fini=True)

    def get(url):
        if 'scoreboard' in url:
            d = url[-8:]
            return 200, json.dumps({'events': [fini, etoiles] if d == '20261206' else
                                    [evenement('20', '2026-12-09T00:30Z', 'BOS', 'NY')] if d == '20261208' else []})
        return 200, json.dumps(feuille(100, 100, dom='EAST', ext='WEST') if url.endswith('=11') else feuille(100, 100))
    n = C.collecter(5, aujourd_hui=dt.date(2026, 12, 8), get=get, journal=lambda *_: None, depuis=dt.date(2026, 12, 1),
                    echantillon=str(tmp_path / 'ech'))
    assert n == 2
    M = json.load(gzip.open(tmp_path / 'NBA2026.json.gz', 'rt'))['matchs']
    assert M['10']['prol'] == 1 and 'etoiles' not in M['10'] and M['11']['etoiles'] is True and M['11']['prol'] == 0
    av = json.loads((tmp_path / 'a_venir.json').read_text(encoding='utf-8'))
    assert [m['id'] for m in av['matchs']] == ['20'] and '20' not in M
    ech = json.loads((tmp_path / 'ech' / 'formes_espn.json').read_text(encoding='utf-8'))
    assert ech['a_venir']['lu']['id'] == '20' and 'competitors' in ech['a_venir']['competition']


def test_workflow_796():
    w = (R / '.github/workflows/basket_nba_collecte.yml').read_text(encoding='utf-8')
    # 801 : les secrets R2 ne servent qu'à l'étape « fantôme et prévisions préparées » ; la collecte n'en a aucun
    assert 'secrets.' not in w.split('- name: Fantôme NBA et prévisions préparées')[0] and "cron: '37 */3 * * *'" in w
    assert 'blessures_nba.py --relire' in w and 'collecte_nba.py --minutes' in w
    assert 'find /tmp/nba_brut -maxdepth 1 -type f -exec cp {} basket/nba/brut/' in w and 'git add -- basket/nba/brut basket/nba/blessures' in w   # a_venir.json part avec
    assert w.index('--relire') < w.index('pip install')                  # la relecture n'a pas besoin du lecteur PDF
    src = (R / 'basket/nba/blessures_nba.py').read_text(encoding='utf-8')
    assert 'etude_nba' not in src and 'import numpy' not in src                    # ne dépend pas de l'étude
