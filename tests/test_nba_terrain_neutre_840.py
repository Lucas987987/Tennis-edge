"""840 (10/12/2026, Lucas : finale de la NBA Cup sur terrain neutre) : un terrain neutre annoncé par ESPN est traité
comme la bulle d'Orlando — aucun avantage du terrain, nulle part dans le modèle ; la page le dit."""
import os
import re
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'basket', 'nba'))
import modele_nba as V  # noqa: E402

SRC = open(os.path.join(R, 'basket/nba/modele_nba.py'), encoding='utf-8').read()


def test_terrain_neutre():
    assert V.terrain_neutre({'bulle': True}) and V.terrain_neutre({'neutre': True})
    assert not V.terrain_neutre({}) and not V.terrain_neutre({'neutre': False}) and not V.terrain_neutre({'bulle': False})


def test_partout_dans_le_modele():
    # plus aucun « bulle » seul pour l'avantage du terrain : seuls restent le lieu (Orlando), l'enjeu et le bilan
    restes = [l.strip() for l in SRC.splitlines() if "m.get('bulle')" in l and 'def ' not in l]
    assert len(restes) == 5, restes
    assert all(re.search(r"if m\.get\('bulle'\):|or m\.get\('bulle'\)|not m\.get\('bulle'\)|m.get\('neutre'\) is True", l)
               for l in restes), restes
    assert SRC.count('terrain_neutre(m)') == 7                      # la définition + 6 usages
    assert "x[7] = 0.0" in SRC


def test_elo_temoin_sans_terrain():
    et = {'notes': {'BOS': 1550.0, 'SA': 1550.0}, 'saison': 2026, 'H': 60, 'r': 0.6}
    m = {'dom': 'BOS', 'ext': 'SA', 'saison': 2026}
    assert V.prevoir_elo(et, m) > 55
    assert V.prevoir_elo(et, dict(m, neutre=True)) == 50.0


def test_bloc_et_page():
    P = open(os.path.join(R, 'basket/nba/previsions_nba.py'), encoding='utf-8').read()
    assert "if m.get('neutre') is True:\n            b['neutre'] = True" in P
    H = open(os.path.join(R, 'algo/basket.html'), encoding='utf-8').read()
    assert "if (m.neutre) L.push(tx(`🏟️ Terrain neutre" in H and 'else if (R.terrain_pts != null)' in H
    F = open(os.path.join(R, 'basket/nba/fantome_nba.py'), encoding='utf-8').read()
    assert 'le modèle le traite comme le rejeu (à domicile)' not in F
