"""912 (13/12/2026, Lucas : « fais le ») — un avantage du terrain NBA qui suit plus vite : règle dans
basket/nba/etude_terrain_nba.py ; non retenu, donc le modèle ne change pas."""
import json
import pathlib

R = pathlib.Path(__file__).resolve().parent.parent


def test_resultat_et_modele_inchange():
    d = json.loads((R / 'basket/nba/etude_terrain_nba.json').read_text(encoding='utf-8'))
    assert d['paquet'] == 912 and set(d['grille_log_loss_2021_2023']) == {'0.002', '0.004', '0.008', '0.016', '0.032'}
    assert d['juge']['actuel']['n'] >= 1000 and d['verdict']['retenu'] is False and 'RETENU si' in d['regle']
    m = (R / 'basket/nba/modele_nba.py').read_text(encoding='utf-8')
    assert m.count("terrain_moteur=('suivi', 0.002)") == 2                    # non retenu : rien ne bouge
