# 1264 (01/01/2027, Lucas : « intégrer la NHL », « c'est parti ») — la collecte NHL (hockey/collecte_nhl.py) sur un faux
# service : lecture défensive du calendrier et des feuilles, stockage reprenable, journal en chiffres. Aucun réseau ;
# tmp_path seulement.
import datetime as dt
import gzip
import importlib.util
import io
import json
import re
from pathlib import Path

R = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('collecte_nhl', R / 'hockey' / 'collecte_nhl.py')
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)


def semaine(jour, matchs, suivant):
    return {'nextStartDate': suivant, 'gameWeek': [{'date': jour, 'games': matchs}]}


def match(gid, etat='OFF', bd=3, be=2, fin='REG', typ=2, dom='MTL', ext='TOR', saison=20252026):
    return {'id': gid, 'season': saison, 'gameType': typ, 'startTimeUTC': '2026-12-30T00:00:00Z', 'gameState': etat,
            'homeTeam': {'abbrev': dom, 'score': bd}, 'awayTeam': {'abbrev': ext, 'score': be}, 'gameOutcome': {'lastPeriodType': fin}}


FEUILLE = {'homeTeam': {'abbrev': 'MTL', 'score': 3, 'sog': 31}, 'awayTeam': {'abbrev': 'TOR', 'score': 2, 'sog': 28},
           'periodDescriptor': {'number': 3, 'periodType': 'REG'},
           'playerByGameStats': {'homeTeam': {'goalies': [{'playerId': 1, 'name': {'default': 'A. Gardien'}, 'starter': True, 'toi': '60:00', 'saveShotsAgainst': '26/28'}]},
                                 'awayTeam': {'goalies': [{'playerId': 2, 'name': {'default': 'B. Gardien'}, 'starter': True, 'toi': '58:30', 'shotsAgainst': 31, 'saves': 28},
                                                          {'playerId': 3, 'name': {'default': 'C. Gardien'}, 'starter': False, 'toi': '0:00'}]}}}


def test_lire_semaine_et_feuille():
    j = semaine('2026-12-29', [match(1), match(2, etat='FUT', bd=None, be=None), match(3, typ=1), match(4, dom='XXX'),
                               match(5, fin='SO', bd=4, be=3), match(6, bd=2, be=2)], '2027-01-05')
    finis, venir, suivant = C.lire_semaine(j)
    assert [m['id'] for m in finis] == [1, 5] and finis[1]['fin'] == 'SO' and [m['id'] for m in venir] == [2]
    assert suivant == '2027-01-05' and C.lire_semaine({}) == ([], [], None) and C.lire_semaine(None) == ([], [], None)
    f = C.lire_feuille(FEUILLE)
    assert f['tirs'] == [31, 28] and f['fin'] == 'REG'
    assert f['gardiens']['dom'] == [[1, 'A. Gardien', True, 28, 26, 3600]]
    assert f['gardiens']['ext'][0] == [2, 'B. Gardien', True, 31, 28, 3510] and f['gardiens']['ext'][1][2] is False
    assert C.lire_feuille({}) == {} and C.lire_feuille({'homeTeam': 'x'}) == {}


class Faux:
    def __init__(self, reponses):
        self.r, self.vus = reponses, []

    def __call__(self, url):
        self.vus.append(url)
        for motif, rep in self.r:
            if re.search(motif, url):
                return io.BytesIO(json.dumps(rep).encode())
        return io.BytesIO(json.dumps({'gameWeek': []}).encode())


def test_passage_reprenable(tmp_path):
    jour = dt.date(2027, 1, 1)
    faux = Faux([(r'/schedule/2026-12-28', semaine('2026-12-29', [match(2025020501), match(2025020502, fin='OT', bd=2, be=1)], '2027-01-04')),
                 (r'/schedule/2027-01-01', semaine('2027-01-02', [match(2025020600, etat='FUT', bd=None, be=None)], '2027-01-08')),
                 (r'/schedule/2015-', semaine('2015-10-08', [match(2015020001, saison=20152016)], '2016-07-01')),
                 (r'/gamecenter/2025020502/boxscore', FEUILLE)])
    cli = C.Client(pause=0, ouvrir=faux)
    C.MIN_SAISON = 1
    lignes = []
    b = C.passage(str(tmp_path), 0.5, 2015, jour, client=cli, journal=lignes.append)
    d = json.load(gzip.open(tmp_path / 'hockey' / 'brut' / 'NHL2025.json.gz', 'rt'))
    assert set(d['matchs']) == {'2025020501', '2025020502'} and d['matchs']['2025020502']['fin'] == 'OT'
    assert d['matchs']['2025020502']['gardiens']['dom'][0][2] is True and d['matchs']['2025020501']['essais_feuille'] == 1
    av = json.loads((tmp_path / 'hockey' / 'brut' / 'a_venir.json').read_text())
    assert [m['id'] for m in av['matchs']] == [2025020600]
    e = json.loads((tmp_path / 'hockey' / 'brut' / 'etat.json').read_text())
    assert '2015' in e['saisons_completes'] and b['par_saison']['2025-2026'] == [2, 1]
    assert not any(re.search(r'Gardien|MTL|TOR', l) for l in lignes)             # le journal : des comptes seulement
    n = len(faux.vus)
    C.passage(str(tmp_path), 0.5, 2015, jour, client=cli, journal=lambda *_: None)   # une saison complète n'est plus relue
    assert not any('/schedule/2015-' in u for u in faux.vus[n:])
    C.MIN_SAISON = 800
    e2 = tmp_path / 'b'
    C.passage(str(e2), 0.5, 2016, jour, client=C.Client(pause=0, ouvrir=Faux([])), journal=lambda *_: None)
    assert json.loads((e2 / 'hockey' / 'brut' / 'etat.json').read_text())['saisons_completes'] == []   # service muet : rien de « complet »


def test_workflow():
    y = (R / '.github' / 'workflows' / 'hockey_collecte.yml').read_text(encoding='utf-8')
    nom = re.search(r'^name:\s*(.+)$', y, re.M).group(1)
    assert ': ' not in nom and 'python hockey/collecte_nhl.py --sonde' in y and 'git add -- hockey/brut' in y
    assert "/hockey/" in y and 'TELEGRAM' not in y
