"""749 : importance du match au basket (enjeu au classement, élimination, charge), règle écrite avant le calcul."""
import datetime as dt
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import etude_enjeu as EE  # noqa: E402


def test_regle():
    s = (R / 'basket/etude_enjeu.py').read_text(encoding='utf-8')
    tete = s[:s.index('import collections')]
    for x in ('connue AVANT le match', 'plus d\'enjeu', 'au plus 2 jours', '2008-09 → 2014-15', 'UNE SEULE FOIS'):
        assert x in tete


def test_lignes():
    assert EE.lignes_de('E', 2023, 18) == [6, 10] and EE.lignes_de('E', 2018, 16) == [8]
    assert EE.lignes_de('U', 2024, 10) == [2, 6] and EE.lignes_de('U', 2021, 10) == [8]
    assert EE.lignes_de('U', 2010, 6) == [3]
    assert EE.rang_rotation(30) == 'cle' and EE.rang_rotation(15) == 'rotation' and EE.rang_rotation(5) == 'banc'


def test_resultat():
    r = json.loads((R / 'basket/etude_enjeu.json').read_text(encoding='utf-8'))
    assert 'retenu' in r['equipes'] and 'retenu' in r['minutes'] and r['absences_reguliers']
