"""1044 — bilan face aux cotes : un « Nom I. » porté par deux joueurs du site (Maria / Marina Timofeeva, Daniil /
Dmytryi Medvedev) est départagé match par match par nos résultats, au lieu d'être laissé de côté."""
import datetime as dt
import sys
from pathlib import Path

R_ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R_ / 'scripts'))
import bilan_cotes as BC  # noqa: E402

D = dt.date(2024, 5, 10)
NOMS = {'maria timofeeva': 'Maria Timofeeva', 'marina timofeeva': 'Marina Timofeeva', 'greet minnen': 'Greet Minnen',
        'daniil medvedev': 'Daniil Medvedev', 'dmytryi medvedev': 'Dmytryi Medvedev', 'casper ruud': 'Casper Ruud'}
FEMMES = {'maria timofeeva', 'marina timofeeva', 'greet minnen'}


class Res:
    def __init__(self):
        self.noms = dict(NOMS)
        self.hist = {'maria timofeeva': [('2024-05-11', 'A', 'Rabat', 'R32', 't', 'Greet Minnen', 'greet minnen', 1, '')],
                     'marina timofeeva': [('2024-05-10', 'I', 'ITF', 'R32', 't', 'Autre Joueuse', 'autre joueuse', 1, '')],
                     'daniil medvedev': [('2024-05-10', 'A', 'Rome', 'R64', 't', 'Casper Ruud', 'casper ruud', 0, '')]}


def ligne(w, l, circ='WTA'):
    return (D, circ, w, l, 1.8, 2.0, 'Clay', None, 'Rabat')


def test_sans_resultats_rien_ne_change():
    A = BC.lignes_source([ligne('Timofeeva M.', 'Minnen G.')], NOMS, FEMMES)
    assert A[0][1] is None and A[0][2] == 'greet minnen'


def test_departage_par_le_match():
    A = BC.lignes_source([ligne('Timofeeva M.', 'Minnen G.'), ligne('Ruud C.', 'Medvedev D.', 'ATP')], NOMS, FEMMES, Res())
    assert A[0][1] == 'maria timofeeva' and A[0][2] == 'greet minnen'
    assert A[1][1] == 'casper ruud' and A[1][2] == 'daniil medvedev'
    assert BC.lignes_source.departages == 2


def test_pas_de_match_ou_mauvaise_issue_personne():
    R = Res()
    assert BC.departager({'maria timofeeva', 'marina timofeeva'}, D + dt.timedelta(days=5), ('minnen', 'g'), 1, R) is None
    assert BC.departager({'maria timofeeva', 'marina timofeeva'}, D, ('minnen', 'g'), 0, R) is None


def test_deux_candidats_qui_repondent_personne():
    R = Res()
    R.hist['marina timofeeva'] = [('2024-05-10', 'A', 'Rabat', 'R32', 't', 'Greet Minnen', 'greet minnen', 1, '')]
    assert BC.departager({'maria timofeeva', 'marina timofeeva'}, D, ('minnen', 'g'), 1, R) is None


def test_depuis_racine_passe_les_resultats():
    src = (R_ / 'scripts' / 'bilan_cotes.py').read_text(encoding='utf-8')
    assert 'A = lignes_source(brut, noms, femmes, R)' in src
    assert "'departages': getattr(lignes_source, 'departages', 0)" in src
