"""734 : le choix des champions ouvre dès le tirage — le tableau incomplet publie les joueurs placés, sans aucun %."""
import datetime as dt
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'simulateur'))
sys.path.insert(0, os.path.join(R, 'tests'))
import tableau_tournoi as TT  # noqa: E402
from test_tableau_tournoi_573 import wikitext  # noqa: E402


def _remplacer(texte, indices):
    """Met « Qualifier » aux places données (comme Wikipédia avant la fin des qualifications)."""
    L = texte.split('\n')
    # places du 1er tour : sections 1 à 8, 16 places chacune, dans l'ordre
    places = [i for i, x in enumerate(L) if x.startswith('| RD1-team') and i > L.index('===Section 1===')]
    for p in indices:
        L[places[p]] = "| RD1-team" + L[places[p]].split('=')[0][len('| RD1-team'):] + "={{flagicon|AUS}} ''Qualifier''"
    return '\n'.join(L)


def _bloc(texte):
    return TT.un_circuit(R, 'ATP', {'tournoi': 'X'}, texte, {}, dt.datetime(2027, 1, 14), 10,
                         p_elo=lambda a, b: .5, algo=lambda *a: {})[0]


def test_inscrits_publies_sans_pourcentage():
    b = _bloc(_remplacer(wikitext(), range(0, 128, 8)))          # 16 qualifiés en attente
    assert b['statut'] == 'incomplet' and b['connus'] == 112
    assert len(b['inscrits']) == 112 and b['inscrits'] == sorted(b['inscrits'], key=lambda n: (TT._sans_accents(n).lower(), n))
    assert set(b) == {'statut', 'connus', 'inscrits', 'places', 'avance'}   # aucun % ; 1001 : + le tirage officiel (public)
    assert len(b['places']) == 128 and sum(1 for x in b['places'] if x) == 112 and not any(b['avance'])
    L = TT.libre({'circuits': {'ATP': b}})
    assert L['circuits']['ATP']['inscrits'] == b['inscrits']


def test_trop_de_places_vides_rien():
    b = _bloc(_remplacer(wikitext(), range(0, 128, 4)))          # 32 places vides : pas encore le vrai tableau
    assert b['connus'] == 96 and 'inscrits' not in b


def test_seuil_et_journal():
    assert TT.INSCRITS_ATTENTE_MAX == 24
    s = open(os.path.join(R, 'simulateur/tableau_tournoi.py'), encoding='utf-8').read()
    assert "b.get('connus')" in s                                  # republié quand un qualifié s'ajoute
