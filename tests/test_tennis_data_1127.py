# -*- coding: utf-8 -*-
"""1127 (26/12/2026) : la source tennis-data refusait tout sans que ça se voie."""
import os

W = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.github', 'workflows', 'tennis_data_maj.yml')


def test_la_panne_se_voit():
    t = open(W, encoding='utf-8').read()
    assert 'for proto in https http' in t and "-w '%{http_code}'" in t and '"PK"' in t
    assert 'source des cotes injoignable' in t and 'exit 1' in t
    assert t.index('source des cotes injoignable') < t.index('for y in $annees') < t.index('maj_tennis_data.py "$D"')
