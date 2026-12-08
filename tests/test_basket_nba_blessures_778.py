"""778 : rapport officiel des blessures NBA — lecture du texte (sans PDF ni réseau), noms de fichiers, collecte simulée.
796 : les deux formes de texte (une ligne par joueur / un mot par ligne), texte brut toujours gardé, relecture."""
import datetime as dt
import gzip
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
import blessures_nba as B  # noqa: E402

TEXTE = """Injury Report: 12/04/25 05:30 PM
Game Date Game Time Matchup Team Player Name Current Status Reason
12/04/2025 07:00 (ET) WAS@PHI Washington Wizards NOT YET SUBMITTED
Philadelphia 76ers Embiid, Joel Out Injury/Illness - Left Knee; Injury
Recovery
McCain, Jared Available Injury/Illness - Right Thumb; Surgery
08:00 (ET) MIN@NOP Minnesota Timberwolves Freeman, Enrique Available Injury/Illness - Face; Face Mask
Zikarsky, Rocco Out G League - Two-Way
New Orleans Pelicans Jones Jr., Derrick Questionable Injury/Illness - Right Knee; Sprain
Page 2 of 9
Holiday, Jrue Out Rest"""


def test_analyser():
    a = B.analyser(TEXTE)
    assert a['non_transmis'] == [['12/04/2025', '07:00', 'WAS@PHI', 'Washington Wizards']]
    L = a['lignes']
    assert L[0] == ['12/04/2025', '07:00', 'WAS@PHI', 'Philadelphia 76ers', 'Joel Embiid', 'Out', 'Injury/Illness - Left Knee; Injury Recovery']
    assert L[2][2:6] == ['MIN@NOP', 'Minnesota Timberwolves', 'Enrique Freeman', 'Available']
    assert L[3][4:] == ['Rocco Zikarsky', 'Out', 'G League - Two-Way']
    assert L[4][3:6] == ['New Orleans Pelicans', 'Derrick Jones Jr.', 'Questionable']
    assert L[5][3:6] == ['New Orleans Pelicans', 'Jrue Holiday', 'Out'] and L[5][6] == 'Rest'
    assert len(L) == 6


def test_noms_et_saisons():
    from zoneinfo import ZoneInfo
    ny = ZoneInfo('America/New_York')
    assert B.nom_rapport(dt.datetime(2025, 12, 4, 17, 0, tzinfo=ny)) == 'Injury-Report_2025-12-04_05PM.pdf'
    assert B.nom_rapport(dt.datetime(2026, 1, 30, 15, 15, tzinfo=ny)) == 'Injury-Report_2026-01-30_03_15PM.pdf'
    assert B.nom_rapport(dt.datetime(2026, 12, 8, 0, 45, tzinfo=ny)) == 'Injury-Report_2026-12-08_12_45AM.pdf'
    L = B.derniers_rapports('<a href="x/Injury-Report_2026-12-08_12_45AM.pdf"> <a href="x/Injury-Report_2026-12-07_11_30PM.pdf"> '
                            '<a href="x/Injury-Report_2026-12-08_01PM.pdf">')
    assert L == ['Injury-Report_2026-12-07_11_30PM.pdf', 'Injury-Report_2026-12-08_12_45AM.pdf', 'Injury-Report_2026-12-08_01PM.pdf']
    assert B.saison_de(dt.date(2026, 12, 8)) == 2026 and B.saison_de(dt.date(2027, 4, 2)) == 2026


def test_collecte_simulee(tmp_path, monkeypatch):
    monkeypatch.setattr(B, 'DOSSIER', str(tmp_path / 'blessures'))
    monkeypatch.setattr(B, 'BRUT', str(tmp_path / 'brut'))
    monkeypatch.setattr(B, 'texte_pdf', lambda octets: TEXTE)
    (tmp_path / 'brut').mkdir()
    with gzip.open(tmp_path / 'brut' / 'NBA2025.json.gz', 'wt', encoding='utf-8') as f:
        json.dump({'saison': 2025, 'matchs': {'1': {'date': '2025-12-05T00:30Z'}, '2': {'date': '2025-12-06T01:00Z'}}}, f)
    vus = []

    def get(url, binaire=False):
        vus.append(url)
        if url.endswith('-season/'):
            return 200, '<a href="https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-12-08_01PM.pdf">'
        if url.endswith('2026-12-08_01PM.pdf') or url.endswith('2025-12-04_05_30PM.pdf'):
            return 200, b'%PDF'
        return 404, b''
    n = B.collecter(5, maintenant=dt.datetime(2026, 12, 8, 19, 0, tzinfo=dt.timezone.utc), get=get, journal=lambda *_: None,
                    depuis=dt.date(2025, 10, 1))
    assert n == 1                                                   # 04/12 trouvé (05_30PM), 05/12 introuvable
    d26 = json.load(gzip.open(tmp_path / 'blessures' / 'NBA2026_blessures.json.gz', 'rt'))
    assert d26['jours']['2026-12-08']['dernier'] == 'Injury-Report_2026-12-08_01PM.pdf'
    inst = d26['jours']['2026-12-08']['instantanes']['Injury-Report_2026-12-08_01PM.pdf']
    assert inst['texte'] == TEXTE and len(inst['lignes']) == 6        # 796 : le texte brut est gardé, aussi pour le jour même
    d25 = json.load(gzip.open(tmp_path / 'blessures' / 'NBA2025_blessures.json.gz', 'rt'))
    assert d25['jours']['2025-12-04']['historique']['rapport'] == 'Injury-Report_2025-12-04_05_30PM.pdf'
    assert d25['introuvables'] == ['2025-12-05']
    vus.clear()
    B.collecter(5, maintenant=dt.datetime(2026, 12, 8, 19, 0, tzinfo=dt.timezone.utc), get=get, journal=lambda *_: None,
                depuis=dt.date(2025, 10, 1))
    assert not any('2025-12-0' in u for u in vus)                   # jamais redemandé


# ------------------------------------------------------------------------------------------------- paquet 796
# La forme « un mot par ligne » (depuis mai 2023) : mots coupés après un trait d'union, lettre accentuée isolée,
# en-tête de page au milieu d'une équipe, nom à suffixe, prénom en deux mots, nom de famille en deux mots.
MOTS = """Injury
Report:
10/27/24
05:30
PM
Page
1
of
2
Game
Date
Game
Time
Matchup
Team
Player
Name
Current
Status
Reason
10/27/2024
03:30
(ET)
PHI@IND
Philadelphia
76ers
Embiid,
Joel
Out
Injury/Illness
-
Left
Knee;
Injury
Management
George,
Paul
Questionable
Injury/Illness
-
Left
Knee;
Bone
Bruise
Indiana
Pacers
Newton,
Tristen
Out
G
League
-
Two-
Way
Finney-
Smith,
Dorian
Probable
Rest
06:00
(ET)
NOP@POR
New
Orleans
Pelicans
Boston
Jr.,
Brandon
Out
G
League
-
On
Assignment

Injury
Report:
10/27/24
05:30
PM
Page
2
of
2
Murphy
III,
Trey
Doubtful
Injury/Illness
-
Right
Hamstring;
Strain
L
ó
pez,
Karim
Available
Personal
Reasons
Da
Silva,
Tristan
Out
Not
With
Team
Lu,
Juan
Carlos
Out
Rest
Portland
Trail
Blazers
NOT
YET
SUBMITTED
10/28/2024
07:00
(ET)
MIL@BOS
Milwaukee
Bucks
Antetokounmpo,
Giannis
Available
Injury/Illness
-
Right
Patella;
Tendinitis
"""


def test_forme_un_mot_par_ligne_796():
    assert B.forme_texte(MOTS) == 'mots' and B.forme_texte(TEXTE) == 'lignes'
    assert B.analyser_lignes(MOTS)['lignes'] == []                       # la panne : l'ancien lecteur n'y lit rien
    a = B.analyser(MOTS, connus={B.cle_joueur('Tristan Da Silva')})
    L = a['lignes']
    assert [x[4:6] for x in L] == [['Joel Embiid', 'Out'], ['Paul George', 'Questionable'], ['Tristen Newton', 'Out'],
                                   ['Dorian Finney-Smith', 'Probable'], ['Brandon Boston Jr.', 'Out'],
                                   ['Trey Murphy III', 'Doubtful'], ['Karim López', 'Available'], ['Tristan Da Silva', 'Out'],
                                   ['Juan Carlos Lu', 'Out'], ['Giannis Antetokounmpo', 'Available']]
    assert L[0] == ['10/27/2024', '03:30', 'PHI@IND', 'Philadelphia 76ers', 'Joel Embiid', 'Out', 'Injury/Illness - Left Knee; Injury Management']
    assert L[2][3] == 'Indiana Pacers' and L[2][6] == 'G League - Two-Way' and L[3][6] == 'Rest'
    assert L[4][:4] == ['10/27/2024', '06:00', 'NOP@POR', 'New Orleans Pelicans'] and L[4][6] == 'G League - On Assignment'
    assert L[5][3] == 'New Orleans Pelicans' and L[5][6] == 'Injury/Illness - Right Hamstring; Strain'   # après l'en-tête de page 2
    assert L[6][6] == 'Personal Reasons' and L[7][6] == 'Not With Team' and L[8][6] == 'Rest'
    assert L[9][:4] == ['10/28/2024', '07:00', 'MIL@BOS', 'Milwaukee Bucks']
    assert a['non_transmis'] == [['10/27/2024', '06:00', 'NOP@POR', 'Portland Trail Blazers']]
    assert {x[5] for x in L} == set(B.STATUTS)
    # sans les noms des feuilles ESPN : même nombre de lignes, seul le nom en deux mots est coupé trop court
    sans = B.analyser(MOTS)['lignes']
    assert len(sans) == 10 and sans[7][4] == 'Tristan Silva' and sans[6][6] == 'Personal Reasons Da'


def test_les_deux_formes_donnent_les_memes_lignes_796():
    a = B.analyser(TEXTE)
    b = B.analyser_mots('\n'.join(TEXTE.split()))                        # le même rapport, un mot par ligne
    assert a['lignes'] == b['lignes'] and len(b['lignes']) == 6 and a['non_transmis'] == b['non_transmis']
    assert B.analyser_mots(TEXTE) == b                                   # le lecteur mot à mot lit aussi l'ancienne forme
    assert B.analyser('') == {'lignes': [], 'non_transmis': []} and B.analyser(None)['lignes'] == []


def test_pied_de_page_hors_de_la_raison_796():
    t = TEXTE.replace('Page 2 of 9', 'Page 2 of \n9') + '\nPage 3 of \n9'
    L = B.analyser(t)['lignes']
    assert len(L) == 6 and L[4][6] == 'Injury/Illness - Right Knee; Sprain' and L[5][6] == 'Rest'


def test_relire_remplit_les_lignes_manquantes_796(tmp_path, monkeypatch):
    monkeypatch.setattr(B, 'DOSSIER', str(tmp_path / 'blessures'))
    monkeypatch.setattr(B, 'BRUT', str(tmp_path / 'brut'))
    vieux = {'saison': 2024, 'introuvables': ['2024-10-30'], 'jours': {
        '2024-10-27': {'historique': {'rapport': 'Injury-Report_2024-10-27_05PM.pdf', 'lignes': [], 'non_transmis': [], 'texte': MOTS}},
        '2024-10-28': {'instantanes': {'a.pdf': {'lignes': [], 'non_transmis': []},                     # sans texte : gardé tel quel
                                       'b.pdf': {'lignes': [], 'non_transmis': [], 'texte': TEXTE}}, 'dernier': 'b.pdf'}}}
    B.ecrire(vieux)
    journal = []
    r = B.relire(journal.append)
    assert r[2024][0]['lignes'] == 0 and r[2024][1]['lignes'] == 16 and r[2024][1]['sans_texte'] == 1
    doc = B.lire(2024)
    assert doc['lecteur'] == B.LECTEUR and doc['introuvables'] == ['2024-10-30']
    h = doc['jours']['2024-10-27']['historique']
    assert len(h['lignes']) == 10 and h['texte'] == MOTS and h['rapport'] == 'Injury-Report_2024-10-27_05PM.pdf'
    assert len(doc['jours']['2024-10-28']['instantanes']['b.pdf']['lignes']) == 6
    assert doc['jours']['2024-10-28']['instantanes']['a.pdf'] == {'lignes': [], 'non_transmis': []}
    assert 'Relecture 2024-25 : 0 → 16 lignes' in journal[0]
    octets = pathlib.Path(B.chemin(2024)).read_bytes()
    assert B.relire(journal.append) == {}                                # déjà à jour : plus rien à faire
    assert set(B.relire(journal.append, force=True)) == {2024} and pathlib.Path(B.chemin(2024)).read_bytes() == octets


def test_collecte_relit_et_rattrape_les_instantanes_796(tmp_path, monkeypatch):
    monkeypatch.setattr(B, 'DOSSIER', str(tmp_path / 'blessures'))
    monkeypatch.setattr(B, 'BRUT', str(tmp_path / 'brut'))
    monkeypatch.setattr(B, 'texte_pdf', lambda octets: MOTS)
    B.ecrire({'saison': 2026, 'introuvables': [], 'jours': {
        '2026-12-07': {'historique': {'rapport': 'x.pdf', 'lignes': [], 'non_transmis': [], 'texte': MOTS}},
        '2026-12-08': {'instantanes': {'Injury-Report_2026-12-08_11AM.pdf': {'lignes': [], 'non_transmis': []},
                                       'Injury-Report_2026-12-08_10AM.pdf': {'lignes': [], 'non_transmis': []}}}}})
    vus = []

    def get(url, binaire=False):
        vus.append(url)
        if url.endswith('-season/'):
            return 200, '<a href="x/Injury-Report_2026-12-08_01PM.pdf">'
        return (404, b'') if url.endswith('10AM.pdf') else (200, b'%PDF')
    B.collecter(5, maintenant=dt.datetime(2026, 12, 8, 19, 0, tzinfo=dt.timezone.utc), get=get, journal=lambda *_: None)
    doc = B.lire(2026)
    assert len(doc['jours']['2026-12-07']['historique']['lignes']) == 10          # relu sans réseau
    I = doc['jours']['2026-12-08']['instantanes']
    assert I['Injury-Report_2026-12-08_01PM.pdf']['texte'] == MOTS and len(I['Injury-Report_2026-12-08_01PM.pdf']['lignes']) == 10
    assert I['Injury-Report_2026-12-08_11AM.pdf']['texte'] == MOTS and len(I['Injury-Report_2026-12-08_11AM.pdf']['lignes']) == 10
    assert I['Injury-Report_2026-12-08_10AM.pdf'].get('texte_introuvable') == 1 and 'texte' not in I['Injury-Report_2026-12-08_10AM.pdf']
    vus.clear()
    B.collecter(5, maintenant=dt.datetime(2026, 12, 8, 19, 0, tzinfo=dt.timezone.utc), get=get, journal=lambda *_: None)
    assert not any(u.endswith('10AM.pdf') or u.endswith('11AM.pdf') for u in vus)   # jamais redemandés


def test_noms_connus_des_feuilles_796(tmp_path, monkeypatch):
    monkeypatch.setattr(B, 'BRUT', str(tmp_path))
    with gzip.open(tmp_path / 'NBA2024.json.gz', 'wt', encoding='utf-8') as f:
        json.dump({'saison': 2024, 'matchs': {'1': {'date': '2024-10-28T00:30Z', 'joueurs': {'ORL': [['9', 'Tristan da Silva', 0, 12]]},
                                                    'absents': {'ORL': [['8', 'Dāvis Bertāns', 'DNP']]}}}}, f)
    jours, connus = B.lire_brut(dt.date(2024, 10, 1))
    assert jours == [dt.date(2024, 10, 27)] and connus == {'tristan da silva', 'davis bertans'}
    assert B.cle_joueur('Derrick Jones Jr.') == 'derrick jones' and B.CODES_EQUIPES['Utah Jazz'] == 'UTAH'
