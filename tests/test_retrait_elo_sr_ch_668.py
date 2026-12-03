"""668 : DÉCISION DE LUCAS — l'Elo service / retour retiré du Challenger (rejoué sur ce circuit seul, sous la règle)."""
import os
import sys
import tempfile

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import fantomes_circuits as FC  # noqa: E402


def test_retire_et_non_readoptable():
    assert ('elo_service_retour', 'CH') in FC.ECARTES_MANUELS
    assert 'CH' not in (FC.lire(R).get('elo_service_retour') or [])
    with tempfile.TemporaryDirectory() as d:
        assert ('elo_service_retour', 'CH') in FC.ecartes_tous(d)
        assert FC.reappris(d) == (set(), set())


def test_controle_par_circuit_du_backtest():
    import datetime as dt
    import json
    import backtest_match_simule as B
    L = []
    for c in ('ATP', 'WTA'):
        for i in range(700):
            p = 0.55 + 0.3 * ((i * 37) % 100) / 100
            L.append({'circuit': c, 'date': dt.date(2024, 5, 1) if i < 350 else dt.date(2025, 5, 1), 'elo': p,
                      'simulation_pure_ajustee': p, 'simulation_pure': p, 's': p, 'grille': {'0|0|1|0': p, '0|0.15|1|0': 0.6}})
    out = B.controle_par_circuit(L, 's', '0|0|1|0')
    assert set(out) == {'ATP', 'WTA'} and out['ATP']['reglage']['choix_commun'] == '0|0|1|0'
    assert 'gain_propres_sur_communs_2025' in out['WTA']['poids']
    rap = json.load(open(os.path.join(R, 'simulateur', 'rapport_poids_melange_par_circuit.json'), encoding='utf-8'))
    assert rap['paquet'] == 668 and rap['resultats']['ATP']['propres_preferables'] and not rap['resultats']['WTA']['propres_preferables']
