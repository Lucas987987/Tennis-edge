"""678 : DÉCISION DE LUCAS — arbres « points » appris sur le Challenger SEUL pour le Challenger, retirés si le contrôle
« toute la saison » les donne moins bons que les arbres communs de plus de 2 erreurs types sur 300 matchs."""
import json
import os
import sys
import tempfile

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import entrainement_progressif as EP  # noqa: E402
import pronostics_du_jour as P  # noqa: E402


def test_regle_de_retrait():
    assert EP.MODELES_PROPRES == {'modele_arbres_points': ('CH',)}
    assert EP.garder_modele_propre({'gain_du_circuit_sur_communs': 0.003, 'erreur_type': 0.0009, 'n_juge': 3892})[0]
    assert not EP.garder_modele_propre({'gain_du_circuit_sur_communs': -0.003, 'erreur_type': 0.001, 'n_juge': 400})[0]
    assert EP.garder_modele_propre({'gain_du_circuit_sur_communs': -0.003, 'erreur_type': 0.001, 'n_juge': 200})[0]
    assert EP.garder_modele_propre(None)[0]


def test_production_prend_le_modele_du_circuit():
    commun, propre = {'arbres': ['commun']}, {'arbres': ['propre']}
    choix = {'modele_arbres_points': {'adopte': True, 'modele': commun, 'poids': {'elo': 0.6, 'simulation': 0.4},
                                      'circuits': {'CH': {'adopte': True}, 'ATP': {'adopte': True}},
                                      'circuits_adoptes': ['CH', 'ATP'],
                                      'par_circuit': {'CH': {'gain': 0.001}, 'ATP': {'gain': 0.001}},
                                      'modele_par_circuit': {'CH': propre}}}
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, 'simulateur'))
        with open(os.path.join(d, 'simulateur', 'choix_simulation.json'), 'w', encoding='utf-8') as f:
            json.dump(choix, f)
        out = P.charger_ajustements(d)
    ac = out.get('arbres_candidats') or {}
    assert ac['CH']['modele'] == propre and ac['CH']['propre_au_circuit']
    assert ac['ATP']['modele'] == commun and not ac['ATP']['propre_au_circuit']


def test_branchements():
    s = open(os.path.join(R, 'simulateur', 'facteurs.py'), encoding='utf-8').read()
    assert "'modele_par_circuit', 'modele_propre_note')" in s
