"""1045 (Lucas : « je n'ai toujours pas les cotes en live ») — la carte « Son passé à ce prix » lit les courbes COMPLÈTES
(reconstruites depuis parts/), pas le fichier des alertes filtré par prematch_guard (25 dernières minutes seulement)."""
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
sys.path.insert(0, str(R / 'tests'))
import prix_direct as PD  # noqa: E402
from test_prix_direct_1037 import N, ligne, pts  # noqa: E402


def test_source_complete_par_rebuild(monkeypatch):
    monkeypatch.delenv('CURVES', raising=False)
    vus = []
    assert PD.source_courbes(rebuild=lambda m, out_file: vus.append((m, out_file))) == PD.BRUT
    assert vus == [('match', PD.BRUT)]
    assert PD.BRUT.startswith('/tmp/')                      # jamais dans le dépôt


def test_repli_et_forcage(monkeypatch):
    monkeypatch.delenv('CURVES', raising=False)
    def casse(m, out_file):
        raise OSError('x')
    assert PD.source_courbes(rebuild=casse) == 'book_curves_live.jsonl'
    monkeypatch.setenv('CURVES', '/tmp/x.jsonl')
    assert PD.source_courbes(rebuild=casse) == '/tmp/x.jsonl'


def test_courbe_relevee_il_y_a_deux_heures_gardee():
    """Le cas qui manquait : match du lendemain, dernier relevé (passe étendue) 2 h avant → la carte l'a."""
    h = pts([1.80, 1.76, 1.74], depart='2026-12-16T03:00:00Z', pas=120)
    a = pts([2.05, 2.10, 2.12], depart='2026-12-16T03:00:00Z', pas=120)
    C = PD.courbes([ligne('pinnacle', h, a, debut='2026-12-17T10:00:00Z')], N)
    doc = PD.construire(C, N)
    assert 'juan cruz martin manzano|andrea colombo' in doc['matchs']


def test_main_utilise_la_source_complete():
    src = (R / 'scripts' / 'prix_direct.py').read_text(encoding='utf-8')
    assert 'C = courbes(DM.lignes(source_courbes()), maintenant)' in src
    assert "os.environ.get('CURVES', 'book_curves_live.jsonl')" not in src
    json.dumps({})
