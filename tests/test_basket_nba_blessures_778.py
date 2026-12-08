"""778 : rapport officiel des blessures NBA — lecture du texte (sans PDF ni réseau), noms de fichiers, collecte simulée."""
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
    d25 = json.load(gzip.open(tmp_path / 'blessures' / 'NBA2025_blessures.json.gz', 'rt'))
    assert d25['jours']['2025-12-04']['historique']['rapport'] == 'Injury-Report_2025-12-04_05_30PM.pdf'
    assert d25['introuvables'] == ['2025-12-05']
    vus.clear()
    B.collecter(5, maintenant=dt.datetime(2026, 12, 8, 19, 0, tzinfo=dt.timezone.utc), get=get, journal=lambda *_: None,
                depuis=dt.date(2025, 10, 1))
    assert not any('2025-12-0' in u for u in vus)                   # jamais redemandé
