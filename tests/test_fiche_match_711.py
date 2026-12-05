"""Paquet 711 — bouton « Les clés du match » sur la carte du match ; sonde de l'historique des classements."""
import os

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lire = lambda p: open(os.path.join(R, p), encoding='utf-8').read()  # noqa: E731


def test_bouton_vers_la_page_du_match():
    s = lire('algo/index.html')
    f = s[s.index('function pageMatch(m){'):s.index('function lienMatch(m){')]
    assert "['ATP', 'WTA', 'CH'].includes(m.circuit)" in f and "'/match/' + m.uid + '?source=fiche'" in f
    assert 'id="b-cles"' in s and "'Les clés du match'" in s and "'Fiche du match'" in s
    assert s.index('id="b-cles"') < s.index('id="b-qa"')


def test_sonde_lecture_seule():
    s = lire('scripts/sonde_historique_classements.py')
    assert 'budget=12' in s and 'open(' not in s
    w = lire('.github/workflows/sonde_historique_classements.yml')
    assert 'workflow_dispatch' in w and 'contents: read' in w and 'git push' not in w and 'schedule' not in w
