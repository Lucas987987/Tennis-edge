"""787 : fourchettes vraies par compétition (« 8 fois sur 10 » pour les 18 stats, « 1 fois sur 2 » quand calibrée)."""
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
F = json.loads((R / 'basket/fourchettes_787.json').read_text(encoding='utf-8'))['stats']
B = (R / 'algo/basket.html').read_text(encoding='utf-8')


def test_regle():
    import fourchettes_787 as F7
    assert F7.APPRENDRE == (2015, 2019) and F7.JUGER == (2021, 2025) and F7.EXCLUE == 2020
    assert F7.CIBLE_80 == (75.0, 85.0) and F7.CIBLE_50 == (45.0, 55.0) and F7.NIVEAUX == (0.10, 0.25, 0.75, 0.90)


def test_couvertures_jugees():
    assert len(F) == 18
    for s, x in F.items():
        for c in ('E', 'U'):
            y = x[c]
            assert len(y['table']) == 10 and y['n_juge'] >= 1000
            assert y['affiche_80'] == (75 <= y['couverture_80'] <= 85)
            assert y['affiche_50'] == (45 <= y['couverture_50'] <= 55)
            assert y['affiche_80'], (s, c)                    # les 18 passent en « 8 fois sur 10 »
    assert F['points']['E']['affiche_50'] and F['points']['U']['affiche_50']
    assert not F['contres']['U']['affiche_50']                 # petits nombres : pas de « 1 fois sur 2 »
    assert F['points']['E']['largeur_mediane_80'] > 12        # plus large que l'ancienne (9,5), mais vraie


def test_stats_ligne():
    import previsions as P
    eq, J = P.regles()
    d = {s: 5.0 for s in J}
    d['temoin'] = [20.0, 14.0] + [2.0] * 16
    st = P.stats_ligne(J, d, [[20, 30] + [2] * 16, [20, 1] + [2] * 16], 'E')
    p = st['points']
    assert p[0] == 14.0 and p[3] == 0 and len(p) == 6         # moyenne de la saison, 80 % et 50 %
    assert p[1] < p[4] < p[0] < p[5] < p[2]
    assert len(st['contres']) in (4, 6)
    vieux = P.stats_ligne(J, d, [[20, 30] + [2] * 16, [20, 1] + [2] * 16])   # sans compétition : l'ancien calcul
    assert len(vieux['points']) == 4


def test_fiabilite_affichee():
    import previsions as P
    j = P.fiabilite()['joueurs']
    assert 79 <= j['couverture_min'] <= j['couverture_max'] <= 85
    assert 45 <= j['couverture_50_min'] <= j['couverture_50_max'] <= 55


def test_page():
    assert "const c5 = s.length > 5 ?" in B and '.rg .f5{' in B
    assert "1 fois sur 2 :" in B and "1 time in 2:" in B
    assert "sa partie foncée 1 fois sur 2" in B
