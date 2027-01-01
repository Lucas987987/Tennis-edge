# 1260 (01/01/2027, Lucas : « il faut qu'on décolle », angles 6 à 10) — étude tennis des points à défendre et du décalage
# horaire (règle écrite avant tout calcul, chaque circuit seul), et la note « lignes calculées » remise à jour (angle 8).
import datetime as dt
import importlib.util
import math
import re
from pathlib import Path

R = Path(__file__).resolve().parent.parent


def _mod():
    spec = importlib.util.spec_from_file_location('etude_defendre_voyage', R / 'simulateur' / 'etude_defendre_voyage.py')
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def _m(g, p, tb, ed, tc, niveau='A', tournoi='Adelaide', tour=6, fin=None, tid=None):
    fin = fin or dt.date(ed, 1, 15)
    return {'gagnant': g, 'perdant': p, 'tournoi_base': tb, 'edition': ed, 'tour_code': tc, 'niveau': niveau,
            'tournoi': tournoi, 'tour': tour, 'num': 1, 'fin': fin, 'date': fin - dt.timedelta(days=8),
            'tournoi_id': tid or f'{ed}-{tb}'}


def test_regle_ecrite_avant():
    X = _mod()
    doc = X.__doc__
    assert 'RÈGLE ÉCRITE LE 01/01/2027, AVANT TOUT CALCUL' in doc and 'au moins 1 000 matchs jugés' in doc
    assert 'CHAQUE CIRCUIT SEUL' in doc and 'CHAQUE FAMILLE SEULE' in doc and "Rien n'entre dans l'algo" in doc
    assert X.FAMILLES == {'points_a_defendre': ['defendre_log', 'defendre_titre'],
                          'decalage_horaire': ['decalage_premier_match', 'decalage_tournoi']}
    assert X.CATEGORIE['G'] == 2000 and X.CATEGORIE_AUTRE == 375 and X.FENETRE_J == 28


def test_points_a_defendre():
    X = _mod()
    M = [_m('a', 'b', 'T1', 2024, 'F'), _m('c', 'a', 'T1', 2024, 'SF'), _m('b', 'd', 'T1', 2024, 'SF'),
         _m('a', 'b', 'T1', 2025, 'R32')]
    T = X.tour_atteint(M)
    assert T[('T1', 2024, 'a')][0] == 'W' and T[('T1', 2024, 'b')][0] == 'F' and T[('T1', 2024, 'c')][0] == 'SF'
    v = X.valeurs_defendre(M[3], 'a', T)
    assert v == (math.log1p(375.0), 1.0)
    assert X.valeurs_defendre(M[3], 'b', T) == (math.log1p(375 * 0.65), 0.0)
    assert X.valeurs_defendre(M[3], 'z', T) == (0.0, 0.0)          # absent l'an dernier


def test_decalage_horaire():
    X = _mod()
    L = {'Adelaide': {'lon': 138.6}, 'Doha': {'lon': 51.5}, 'Paris': {'lon': 2.35}}
    assert X.fuseaux(L['Adelaide'], L['Doha']) == min(abs(138.6 - 51.5) / 15, 12) / 12
    assert X.fuseaux({'lon': 170}, {'lon': -170}) == (20 / 15) / 12 and X.fuseaux(None, L['Paris']) is None
    t1 = _m('a', 'b', 'A', 2025, 'R32', tournoi='Adelaide', fin=dt.date(2025, 1, 12), tid='t1')
    t2a = _m('a', 'c', 'D', 2025, 'R32', tournoi='Doha', tour=6, fin=dt.date(2025, 1, 26), tid='t2')
    t2b = _m('a', 'd', 'D', 2025, 'R16', tournoi='Doha', tour=7, fin=dt.date(2025, 1, 26), tid='t2')
    t3 = _m('a', 'e', 'P', 2025, 'R32', tournoi='Paris', fin=dt.date(2025, 4, 1), tid='t3')   # plus de 28 jours après
    DEC, cov = X.valeurs_decalage([t1, t2a, t2b, t3], L)
    f = X.fuseaux(L['Adelaide'], L['Doha'])
    assert DEC[id(t2a)]['a'] == (f, f) and DEC[id(t2b)]['a'] == (0.0, f)
    assert DEC[id(t1)]['a'] == (0.0, 0.0) and DEC[id(t3)]['a'] == (0.0, 0.0)
    assert cov['enchainements_de_tournois'] >= 1 and cov['lieux_connus_des_deux'] >= 1


def test_workflow_et_journal():
    y = (R / '.github' / 'workflows' / 'etude_defendre_voyage.yml').read_text(encoding='utf-8')
    nom = re.search(r'^name:\s*(.+)$', y, re.M).group(1)
    assert ': ' not in nom and "paths: ['simulateur/etude_defendre_voyage.py']" in y and 'workflow_dispatch:' in y
    assert 'python simulateur/etude_defendre_voyage.py /tmp/sackmann .' in y and 'pip install --quiet numpy' in y
    I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
    assert 'corrigé dès que la correction en cours de jugement' not in I and "n'est plus net : dernier contrôle sur 2 208 matchs" in I
