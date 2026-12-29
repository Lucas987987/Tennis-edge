"""1162 : filtre par statistique sur la page privée du radar joueurs (sans JavaScript)."""
import os
import re
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'basket'))
import radar_joueurs as RJ  # noqa: E402


def test_1162_filtres():
    S = [{'stat': 'rebonds'}, {'stat': 'points'}, {'stat': 'rebonds'}, {'stat': 'pts_reb_pas'}]
    h = RJ.filtres('e', S, {'rebonds': 'rebonds', 'points': 'points', 'pts_reb_pas': 'points + rebonds + passes'})
    assert re.findall(r'<label for="[^"]+">([^<]+)</label>', h) == ['Tout (4)', 'rebonds (2)', 'points (1)', 'points + rebonds + passes (1)']
    assert 'id="fe-tout" checked' in h and h.count('type="radio"') == 4
    assert '#fe-rebonds:checked~.s:not(.st-rebonds)' in h and '#fe-rebonds:checked~* .s:not(.st-rebonds)' in h
    assert '#fe-pts-reb-pas:checked' in h and '<script' not in h
    assert RJ.filtres('e', [{'stat': 'points'}], {}) == '', 'une seule statistique : pas de filtre'


def test_1162_carte_porte_sa_statistique():
    s = open(os.path.join(R, 'basket', 'radar_joueurs.py'), encoding='utf-8').read()
    assert '<article class="s st-{_cle_stat(r["stat"])}">' in s and "cartes = (filtres(cle, S, lib) +" in s
