"""Paquet 705 — hors saison, un fichier inchangé au coffre n'est plus déclaré « périmé » si son rédacteur passe."""
import os
import sys

RACINE = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(RACINE, 'scripts'))
sys.path.insert(0, os.path.dirname(__file__))
import coffre as C  # noqa: E402
import controle_prive as CPV  # noqa: E402
from test_controle_prive import FauxR2, INV, _site  # noqa: E402


def test_marque_vu_rajeunit(monkeypatch):
    monkeypatch.setattr(CPV, 'suivis', lambda c: set())
    base = {'chaud/closing_lines.json': (10, 1), 'prive/book_lag_report.json': (10, 500), **_site()}
    r2 = FauxR2(dict(base, **{'prive/moves_detail_hist.csv': (10, 50)}))
    etats = {L['fichier']: L['etat'] for L in CPV.controler(r2, 'prive', INV)['fichiers']}
    assert etats['moves_detail_hist.csv'].startswith('périmé')
    r2 = FauxR2(dict(base, **{'prive/moves_detail_hist.csv': (10, 50), 'prive/_vu/moves_detail_hist.csv': (25, 2)}))
    d = CPV.controler(r2, 'prive', INV)
    assert {L['fichier']: L['etat'] for L in d['fichiers']}['moves_detail_hist.csv'] == 'ok'
    assert d['problemes'] == []


class R2:
    def __init__(self, o):
        self.o, self.puts = o, []

    def get_with_etag(self, k):
        return (self.o[k], 'e') if k in self.o else None

    def put(self, k, data, **kw):
        self.puts.append(k)
        self.o[k] = data


def test_push_identique_pose_la_marque(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / 'resultats_oddspapi.json').write_bytes(b'{"a": 1}')
    r2 = R2({C.cle('resultats_oddspapi.json'): b'{"a": 1}'})
    assert C.push(['resultats_oddspapi.json'], r2) == 0
    assert r2.puts == ['prive/_vu/resultats_oddspapi.json']
    (tmp_path / 'resultats_oddspapi.json').write_bytes(b'{"a": 2}')
    C.push(['resultats_oddspapi.json'], r2)
    assert r2.puts[-1] == C.cle('resultats_oddspapi.json')
