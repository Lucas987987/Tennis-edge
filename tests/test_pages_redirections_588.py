"""Paquet 588 — un joueur écrit de deux façons n'a plus qu'une page ; ses anciennes adresses redirigent."""
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))

import elo as E  # noqa: E402
import pages_seo as PS  # noqa: E402


def test_un_joueur_une_page():
    M = [{'home': 'Matias Olivero', 'away': 'A B'}, {'home': 'C D', 'away': 'Matias Olivero'},
         {'home': 'Matias Olivero Vidal', 'away': 'E F'}, {'home': 'Alexandra Gliga', 'away': 'G H'},
         {'home': 'Alexandru Gliga', 'away': 'I J'}, {'home': 'Seul Nom', 'away': 'K L'}]
    alias = {E.cle('Matias Olivero Vidal'): E.cle('Matias Olivero'), E.cle('Alexandru Gliga'): E.cle('Alexandra Gliga')}
    vers = PS.noms_unifies(M, alias)
    assert vers == {'Matias Olivero Vidal': 'Matias Olivero', 'Alexandru Gliga': 'Alexandra Gliga'}   # égalité : nom du classement
    assert M[2]['home'] == 'Matias Olivero' and M[5]['home'] == 'Seul Nom'


def test_redirections_seulement_vers_une_page_existante():
    class S:
        slugs_j = {'Matias Olivero': 'matias-olivero', 'Bruno Oliveira': 'bruno-oliveira'}
    R = PS.redirections({'Matias Olivero Vidal': 'Matias Olivero', 'Bruno (2002) Oliveira': 'Bruno Oliveira',
                         'Inconnu X': 'Sans Page', 'Matias Olivero': 'Matias Olivero'}, S)
    assert R == {'/joueur/bruno-2002-oliveira': '/joueur/bruno-oliveira', '/en/joueur/bruno-2002-oliveira': '/en/joueur/bruno-oliveira',
                 '/joueur/matias-olivero-vidal': '/joueur/matias-olivero', '/en/joueur/matias-olivero-vidal': '/en/joueur/matias-olivero'}


def test_construit_et_publie():
    src = open(os.path.join(ICI, '..', 'scripts', 'pages_seo.py'), encoding='utf-8').read()
    assert "_ecrire(dossier, 'redirections.json'" in src and 'noms_unifies(doc.get(' in src
    w = open(os.path.join(ICI, '..', '.github', 'workflows', 'pages.yml'), encoding='utf-8').read()
    assert '            simulateur/elo.py\n            simulateur/elo_etat.json\n' in w
