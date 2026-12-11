"""890 (11/12/2026, Lucas : « Je suis sur la fiche d'Alcaraz. Pourquoi j'ai de la WTA et du Challenger sur sa fiche ? ») :
l'onglet Circuit du bilan (accès Plus) ne montre que le circuit du joueur (ATP ou WTA) et son Grand Chelem, plus le
Challenger s'il y a joué au moins MIN_CH_CIRCUIT matchs. data-t sur la section dit le circuit ; sans data-t (ancienne
page en cache), tout le circuit comme avant."""
import pathlib
import sys
import types

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import pages_seo as S  # noqa: E402


def test_data_t():
    S.BC['alcaraz'] = {'depuis': 2020, 'n': 300}
    S.BC['swiatek'] = {'depuis': 2020, 'n': 300}
    old = S.TOUS[0]
    try:
        S.TOUS[0] = types.SimpleNamespace(femmes={'swiatek'})
        assert 'data-t="A"' in S.bloc_cotes('alcaraz', 'fr')
        assert 'data-t="W"' in S.bloc_cotes('swiatek', 'en')
    finally:
        S.TOUS[0] = old
        S.BC.pop('alcaraz', None)
        S.BC.pop('swiatek', None)


def test_script():
    js = S.BC_JS
    assert "tr==='W'?['WTA','WTA Grand Chelem']" in js and "tr==='A'?['ATP','ATP Grand Chelem']" in js
    assert f'>={S.MIN_CH_CIRCUIT})K.push(\'Challenger\')' in js and 'MIN_CH)' not in js
    assert 'Son circuit, pour comparer' in js and 'Tout le circuit, pour comparer' in js


def test_journal():
    import json
    d = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))
    L = d if isinstance(d, list) else next(v for v in d.values() if isinstance(v, list))
    assert any(str(x.get('paquet')) == '890' for x in L)
