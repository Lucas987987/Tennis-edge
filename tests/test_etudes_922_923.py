"""922 : recalage de saison NBA (règle écrite, jugement le 17/01/2027, rien de branché) ; 923 : absents d'Europe (non retenu)."""
import json
import pathlib

R = pathlib.Path(__file__).resolve().parents[1]


def test_922_rien_de_branche_avant_jugement():
    d = json.loads((R / 'basket/nba/etude_recalage_saison_nba.json').read_text(encoding='utf-8'))
    assert d['juge'] is False and d['regle']
    assert d['decalages_a_ce_jour']['cas'] > 0
    src = (R / 'basket/nba/previsions_nba.py').read_text(encoding='utf-8')
    assert 'etude_recalage_saison_nba' not in src                              # branché seulement si retenu au jugement
    doc = (R / 'basket/nba/etude_recalage_saison_nba.py').read_text(encoding='utf-8')
    assert '2026-12-14' in doc and '2027-01-15' in doc and '--juger' in doc


def test_923_verdicts_coherents_et_rien_de_branche():
    d = json.loads((R / 'basket/etude_absents_europe.json').read_text(encoding='utf-8'))
    for c, x in d['competitions'].items():
        J = x['juge']
        gain = round(J['avant'] - J['apres'], 5)
        assert abs(gain - x['gain_log_loss']) < 2e-5, c
        ok = gain >= 0.001 and J['n'] >= 1000 and J['pire_tranche_apres'] <= J['pire_tranche_avant'] + 0.5
        assert x['retenu'] is False and not ok, c
    assert 'etude_absents_europe' not in (R / 'basket/previsions.py').read_text(encoding='utf-8')
