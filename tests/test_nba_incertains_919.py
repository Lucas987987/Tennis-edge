"""919 : les Questionable pondérés dans la correction 914 — règle écrite avant, verdict à la lettre, rien de branché si non
retenu."""
import json
import pathlib

R = pathlib.Path(__file__).resolve().parents[1]
J = json.loads((R / 'basket' / 'nba' / 'etude_incertains_nba.json').read_text(encoding='utf-8'))


def test_verdict():
    assert J['paquet'] == 919 and 'AVANT tout calcul' in J['regle'] and J['poids_questionable'] == 0.588
    j, a = J['juge'], J['apprentissage']
    attendu = (j['tenant']['n'] >= 1000 and j['gain_log_loss'] >= 0.001 and a['gain_log_loss'] > 0
               and j['candidat']['pire_ecart_tranche_pts'] <= j['tenant']['pire_ecart_tranche_pts'])
    assert J['verdict']['retenu'] == attendu


def test_rien_de_branche_si_non_retenu():
    src = (R / 'basket' / 'nba' / 'previsions_nba.py').read_text(encoding='utf-8')
    if not J['verdict']['retenu']:
        assert 'etude_incertains_nba' not in src
