"""Paquet 583 — les paires « prénoms proches » validées par Lucas (lots 1 à 4 du contrôle des doublons)."""
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))

import elo as E  # noqa: E402
import identites as ID  # noqa: E402


def test_vingt_huit_fusions_et_aucune_paire_separee():
    lid, _ = ID.liens_valides()
    assert len(ID.VALIDES) == 34 and len(lid) == 34
    assert lid[E.cle('Darya Khomutsianskaya')] == E.cle('Daria Khomutsianskaya')
    assert lid[E.cle('Anna Hertel')] == E.cle('Ania Hertel')
    assert lid[E.cle('Mako Ninomiya')] == E.cle('Makoto Ninomiya')
    separes = [('Su Wei Hsieh', 'Shu Ying Hsieh'), ('Peyton Stearns', 'Preston Stearns'), ('Yosuke Watanuki', 'Yusuke Watanuki'),
               ('Yuki Naito', 'Yuka Naito'), ('Maria Timofeeva', 'Marina Timofeeva'), ('Nika Radisic', 'Nikola Radišić'),
               ('Victoria Kalaitzis', 'Victor Kalaitzis'), ('Elie Azoulay', 'E. Azoulay'), ('Maximiliano Roca', 'M. Roca')]
    for a, b in separes:
        assert E.cle(a) not in lid and E.cle(b) not in lid, a


def test_jamais_de_chaine_ni_de_boucle():
    lid, _ = ID.liens_valides()
    assert not set(lid) & set(lid.values())
    assert len({E.cle(a) for a, _ in ID.VALIDES}) == len(ID.VALIDES)
