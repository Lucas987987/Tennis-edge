"""642 : pages /tennis-predictions-today (matchs du jour, deux offerts avec leur %) et /accuracy (l'algo tient-il
ses % ?), en français et en anglais, refaites à chaque passage."""
import os
import re
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import pages_seo as P  # noqa: E402


def _m(uid, debut, p, g, c='ATP'):
    return {'uid': uid, 'debut': debut, 'circuit': c, 'home': 'Aaa Bbb', 'away': 'Ccc Ddd', 'tournoi': 'ATP X',
            'p_affiche': p, 'p_home': p, 'reel': {'gagnant': g, 'score': '6-4 6-4'}}


def test_calibration_par_tranche():
    ms = [_m(f'2026-11-2{i % 9}_a{i}_b{i}', '2026-11-20T10:00', .72, 'home' if i < 7 else 'away') for i in range(10)]
    ms += [_m('2026-11-20_z_y', '2026-11-20T10:00', .2, 'away')]          # favori à l'extérieur, 80 %, gagné
    rows = {a: (n, pm, re_) for a, n, pm, re_ in P.calibration(ms)}
    n, pm, re_ = rows[(0.70, 0.75)]
    assert n == 10 and abs(pm - .72) < 1e-9 and abs(re_ - .7) < 1e-9
    assert rows[(0.80, 0.85)][0] == 1 and rows[(0.80, 0.85)][2] == 1.0
    assert rows[(0.90, 1.0)][0] == 0


def _site():
    S = P.Site([_m('2026-12-01_aa_bb', '2026-12-01T10:00', .7, 'home')])
    S.donnees = {'match_du_jour': {'jour': '2026-12-02', 'uid': '2026-12-02_o1_o1'},
                 'match_offert': {'jour': '2026-12-02', 'uid': '2026-12-02_o2_o2'},
                 'matchs': [
                     {'uid': '2026-12-02_o1_o1', 'debut_utc': '2026-12-02T14:00:00+00:00', 'circuit': 'ATP', 'home': 'Jannik Sinner', 'away': 'Carlos Alcaraz', 'p_home': .62, 'tournoi': 'ATP Finals'},
                     {'uid': '2026-12-02_o2_o2', 'debut_utc': '2026-12-02T18:00:00+00:00', 'circuit': 'WTA', 'home': 'Iga Swiatek', 'away': 'Coco Gauff', 'p_home': .41, 'tournoi': 'WTA Finals'},
                     {'uid': '2026-12-02_v1_v1', 'debut_utc': '2026-12-02T19:00:00+00:00', 'circuit': 'CH', 'home': 'Xavier Un', 'away': 'Yann Deux', 'verrou': True, 'tournoi': 'ATP Challenger Y'},
                     {'uid': '2026-12-02_c1_c1', 'debut_utc': '2026-12-02T09:00:00+00:00', 'circuit': 'CH', 'home': 'Paul Trois', 'away': 'Remi Quatre', 'verrou': True, 'p_home': .3, 'tournoi': 'ATP Challenger Y'},
                     {'uid': '2026-12-03_d_d', 'debut_utc': '2026-12-03T10:00:00+00:00', 'circuit': 'ATP', 'home': 'Demain A', 'away': 'Demain B', 'verrou': True},
                     {'uid': '2026-12-02_itf_x', 'debut_utc': '2026-12-02T10:00:00+00:00', 'circuit': 'ITF', 'home': 'Itf A', 'away': 'Itf B'}]}
    return S


def test_page_du_jour():
    S = _site()
    en = P.page_du_jour(S, 'en', '2026-12-02T08:00')
    assert "<title>Tennis predictions today (December 2, 2026): ATP, WTA &amp; Challenger</title>" in en
    assert "Today&#x27;s 2 free matches" in en or "Today's 2 free matches" in en
    assert '<b>Jannik Sinner</b> 62% – 38% <b>Carlos Alcaraz</b>' in en and '<b>Iga Swiatek</b> 41% – 59% <b>Coco Gauff</b>' in en
    assert '🔒 Pre-match %: Plus' in en and 'Xavier Un – Yann Deux' in en                  # à venir verrouillé : pas de %
    assert '70% for Remi Quatre before the match' in en                                   # commencé : % public
    assert 'Demain A' not in en and 'Itf A' not in en
    assert 'found the winner of 1 matches out of 1' in en
    fr = P.page_du_jour(S, 'fr', '2026-12-02T08:00')
    assert 'Les 2 matchs offerts du jour' in fr and '<link rel="canonical" href="https://gamesetalgo.com/tennis-predictions-today">' in fr
    for h in (en, fr):
        texte = re.sub(r'<script.*?</script>', '', h, flags=re.S).lower()
        for mot in ('marché', 'market', 'pinnacle', 'odds', 'cote', 'value', 'bet on'):
            assert mot not in texte, mot


def test_page_calibration_et_branchements():
    ms = [_m(f'2026-11-2{i % 9}_a{i}_b{i}', '2026-11-20T10:00', .66, 'home', c='WTA') for i in range(40)]
    h = P.page_calibration(P.Site(ms), 'fr')
    assert "L'algo tient-il ses % ?" in h and '<td>65–70 %</td><td>40</td>' in h and 'trop peu de matchs' not in h
    assert '"@type": "Dataset"' in h
    w = open(os.path.join(R, 'workers', 'algo', 'worker.js'), encoding='utf-8').read()
    assert "'tennis-predictions-today', 'accuracy', 'bilan-saison', 'actus', 'alternative-tennisexplorer', 'resultats-tennis', 'comparer', 'classement-algo', 'records', 'tranches-favoris'].map(n =>" in w
    s = open(os.path.join(R, 'scripts', 'pages_seo.py'), encoding='utf-8').read()
    assert "_ecrire(d, 'tennis-predictions-today.html'" in s and "_ecrire(d, 'accuracy.html'" in s
    assert '{p}/tennis-predictions-today' in s and '{p}/accuracy' in s
