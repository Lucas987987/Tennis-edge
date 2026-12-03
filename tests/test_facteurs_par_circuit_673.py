"""673 : audit « circuits indépendants » — facteurs du match : le modèle complet (appris sur les trois circuits) n'est
appliqué que sur les circuits où il tient seul ; un circuit trop petit n'hérite jamais de la décision mélangée."""
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
import pronostics_du_jour as P  # noqa: E402


def _doc(circuits):
    return {'adoptes': ['forme_fatigue'], 'coefs': {'aces': {'x': 1}, '_arbres_service': {'arbres': []}},
            'modele_complet': {'adopte': True, 'circuits': circuits},
            'par_circuit': {'ATP': {'adoptes': ['matchup'], 'coefs': {'service': {'mu_srv': 0.1}}, 'groupes': {}},
                            'WTA': {'adoptes': [], 'coefs': {}, 'groupes': {}, 'note': 'trop peu de matchs'}}}


def test_modele_complet_par_circuit():
    avant = P.FACTEURS
    try:
        P.FACTEURS = _doc(['CH'])
        assert P.facteurs_en_place('CH') == (['forme_fatigue'], P.FACTEURS['coefs'])         # complet en place ici
        assert P.facteurs_en_place('ATP') == (['matchup'], {'service': {'mu_srv': 0.1}})     # facteurs de l'ATP seule
        assert P.facteurs_en_place('WTA') == ([], {})                                        # rien de mélangé
        P.FACTEURS = _doc(None)                                                              # ancien fichier : comme avant
        assert P.facteurs_en_place('ATP') == (['forme_fatigue'], P.FACTEURS['coefs'])
    finally:
        P.FACTEURS = avant


def test_code_facteurs():
    s = open(os.path.join(R, 'simulateur', 'facteurs.py'), encoding='utf-8').read()
    assert 'jamais de décision mélangée' in s and "fenêtre étendue" in s
    assert "f'facteur:modele_complet|{circ_}'" in s and "rc['circuits']" in s
    assert ': décision globale"' not in s
