# -*- coding: utf-8 -*-
"""Paquet 833 — l'Elo et le Brier expliqués : section « Les mots de l'algo » (page méthode) et « ? » dans l'appli."""
import math
import pathlib
import re

R = pathlib.Path(__file__).resolve().parent.parent
M = (R / 'algo/methode.html').read_text(encoding='utf-8')
I = (R / 'algo/index.html').read_text(encoding='utf-8')


def test_section_methode():
    assert '<h3 id="mots">${T.mots_t}</h3>' in M and M.index('id="mots"') < M.index('id="fiables"')
    for k in ('elo', 'brier', 'calibration', 'fiabilite'):
        assert M.count(f"['{k}', ") == 2, k          # FR et EN
    assert "yt11_id: 'nZGbrjWIi-w'" in M and "yt11_id: 'k1x1-Uzeh3w'" in M


def test_chiffres_elo_justes():
    p = lambda d: 1 / (1 + 10 ** (-d / 400))          # la formule de simulateur/elo.py
    for d, v in ((100, 64), (200, 76), (400, 91), (800, 99)):
        assert round(100 * p(d)) == v
        assert f"≈ {v} %" in I or f"{d} points" in M
    assert abs((1 - 0.70) ** 2 - 0.09) < 1e-9 and abs(0.70 ** 2 - 0.49) < 1e-9


def test_boutons_appli():
    assert I.count('motAide(') >= 5 and 'function motAide(k)' in I
    assert "<th>Brier${motAide('brier')}</th>" in I and "<th>Elo${motAide('elo')}</th>" in I
    assert '#mot-${b.dataset.mot}' in I and 'id="mot-${id}"' in M


def test_pas_de_mot_interdit():
    blocs = re.findall(r"const MOTS_AIDE = \{.*?\n\};", I, re.S)[0] + M[M.index('mots_t:'):M.index('yt17_id')]
    for mot in ('cote', 'pari ', 'marché', 'pinnacle', 'value'):
        assert mot not in blocs.lower(), mot
