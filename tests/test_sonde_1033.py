"""1033 — la sonde des tableaux : un titre de rechange absent (404) ne laisse plus de ligne anonyme ; les autres erreurs
disent quel titre et quel code."""
import io
import os
import sys
import urllib.error
from contextlib import redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'simulateur'))
import tableau_tournoi as TT  # noqa: E402


def _lire(monkeypatch, erreur):
    def brut(titre, timeout):
        raise erreur
    monkeypatch.setattr(TT, '_brut', brut)
    f = io.StringIO()
    with redirect_stdout(f):
        assert TT.lire_tableau('2026 Shanghai Masters – Singles') is None
    return f.getvalue()


def test_404_silencieux(monkeypatch):
    assert _lire(monkeypatch, urllib.error.HTTPError('u', 404, 'Not Found', {}, None)) == ''


def test_autre_erreur_attribuee(monkeypatch):
    s = _lire(monkeypatch, urllib.error.HTTPError('u', 429, 'Too Many', {}, None))
    assert '« 2026 Shanghai Masters – Singles »' in s and 'HTTPError 429' in s
    s = _lire(monkeypatch, TimeoutError())
    assert '« 2026 Shanghai Masters – Singles » (TimeoutError)' in s
