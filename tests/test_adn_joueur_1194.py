"""1194 : « Son ADN de jeu » sur la page joueur (ses armes, là où ça coince, en ce moment) et dans Comparer."""
import datetime as dt
import os
import random
import subprocess
import sys

R0 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(R0, 'scripts'), os.path.join(R0, 'simulateur')]


class FauxResultats:
    def __init__(self):
        self.hist, self.femmes = {}, set()


def _monde():
    rng = random.Random(4)
    R, P = FauxResultats(), {}
    jour = dt.date(2026, 12, 1)
    for i in range(60):
        k = f'joueur {i}'
        H = []
        for j in range(80):
            d = (jour - dt.timedelta(days=5 * j)).isoformat()
            s = 't' if j % 2 else 'd'
            force = 0.85 if (i == 0 and s == 't') else 0.3 if i == 0 else 0.5
            g = int(rng.random() < force)
            sets = ['6-3', '4-6', '7-6'] if g else ['6-7', '3-6']
            H.append((d, 'A', 'Tournoi', 'R32', s, 'X', 'x', g, ' '.join(sets)))
        R.hist[k] = H
        P[k] = {'tout': {'m': 20, 'pr': 55 + i * 0.3, 'p1': 70, 'p2': 50, 'ac': 2 + i / 10, 'df': 3 - i / 40, 'bs': 60, 'bc': 40}}
    return R, P, jour


def test_lignes_et_notes():
    import adn_joueur as A
    R, P, jour = _monde()
    ref = A.Reference(R, P, jour)
    assert ref.note('h', 'ac', 1.0) == 0 and ref.note('h', 'ac', 99) == 100
    assert ref.note('h', 'df', 0.1) == 100                           # moins de doubles fautes, c'est mieux
    l = ref.lignes('joueur 0')
    assert l['armes'][0][0] == 'surf' and l['armes'][0][1] == 't'   # nettement meilleur sur terre battue
    assert any(r[0] == 'ac' for r in l['coince'])                   # le moins d'aces du groupe
    assert len(l['armes']) <= A.MAX_ARMES and len(l['coince']) <= A.MAX_COINCE
    assert [m[0] for m in l['moment']] == ['forme', 'saison']
    h = A.bloc(l, 'fr')
    assert 'Son ADN de jeu' in h and 'Ses armes' in h and 'Là où ça coince' in h and 'id="fj-adn"' in h
    assert 'points forts' not in h.lower() and 'faiblesse' not in h.lower()
    for mot in ('Elo', 'calibr', 'cote', 'pari'):
        assert mot not in h
    assert 'Game DNA' in A.bloc(l, 'en')


def test_sets_decisifs_et_abandons():
    import adn_joueur as A
    c, s = A.chiffres_resultats([('2026-11-01', 'A', 'T', 'R1', 'd', 'X', 'x', 1, '6-4 6-4 6-4'),
                                 ('2026-11-02', 'A', 'T', 'R1', 'd', 'X', 'x', 1, '6-4 4-6 6-3'),
                                 ('2026-11-03', 'A', 'T', 'R1', 'd', 'X', 'x', 0, '6-4 2-1 ab.'),
                                 ('2026-11-04', 'I', 'T', 'R1', 'd', 'X', 'x', 0, '6-7 6-7')], dt.date(2026, 12, 1))
    assert c['dec'] == (1, 1) and c['s1'] == (2, 2) and 'tb' not in c and s['d'] == (2, 3)


def test_branche_sur_les_pages_et_comparer():
    src = open(os.path.join(R0, 'scripts', 'pages_seo.py'), encoding='utf-8').read()
    assert src.count('{bloc_adn(') == 2 and 'ADNJ.Reference(TOUS[0], PROFILS)' in src
    import pages_seo as PS
    assert "getElementById('fj-adn')" in PS.CMP_JS and 'function adn(p)' in PS.CMP_JS


def test_comparer_js_valide(tmp_path):
    import shutil
    import pages_seo as PS
    if not shutil.which('node'):
        return
    f = tmp_path / 'c.js'
    f.write_text(PS.CMP_JS, encoding='utf-8')
    assert subprocess.run(['node', '--check', str(f)], capture_output=True).returncode == 0
