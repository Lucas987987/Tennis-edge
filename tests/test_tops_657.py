"""657 : les tops de la saison (scripts/tops.py, algo/top.html) ; en-tête sur deux lignes au téléphone ; « Pourquoi » et
l'offre Plus remontées, bilans détaillés repliés."""
import json
import os
import re
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
import tops as TP  # noqa: E402


def lire(*p):
    return open(os.path.join(R, *p), encoding='utf-8').read()


def compteur(**k):
    a = {'nom': 'X', 'pays': 'FRA', 'mt': 0, 'vt': 0, 'm': 0, 'v': 0, 'ace': 0, 'ace_r': 0, 'df': 0, 'svpt': 0, 'in1': 0,
         'w1': 0, 'w2': 0, 'sg': 0, 'sg_perdus': 0, 'bpf': 0, 'bps': 0, 'br': 0, 'r_pts': 0, 'r_gagnes': 0, 'tbg': 0, 'tbp': 0,
         'r1_pts': 0, 'r1_gagnes': 0, 'rg': 0, 'bpo': 0, 'adv': []}
    a.update(k)
    return a


def test_tableau_principal_et_tie_breaks():
    assert TP.principal({'tour': 'Round of 32'}) and not TP.principal({'tour': 'Qualification Round 1'})
    r = {'score_home': {'sets': [7, 6, 4]}, 'score_away': {'sets': [6, 7, 6]}}
    assert TP.tie_breaks(r) == [True, False]


def test_valeurs_et_minimums():
    a = compteur(mt=28, vt=21, m=26, v=12, ace=260, ace_r=52, df=32, in1=1000, w1=760, sg=200, sg_perdus=20, bpf=60, bps=40,
                 br=52, r_pts=1600, r_gagnes=640, tbg=7, tbp=3)
    v = TP.valeurs(a)
    assert v['aces'] == (260, {'m': 26, 'pm': 10.0}) and v['aces_recus'][0] == 52
    assert v['p1'][0] == 76.0 and v['js'][0] == 90.0 and v['ret'][0] == 40.0 and v['bs'][0] == 66.7
    assert v['pct_v'][0] == 75.0 and v['tb'] == (70.0, {'vd': [7, 3]}) and v['victoires'] == (21, {'mt': 28, 'd': 7})
    peu = TP.valeurs(compteur(mt=20, vt=5, m=20, ace=50, tbg=2, tbp=1, bpf=20, in1=100, w1=70))   # 659 : minimum 25
    assert 'aces' in peu and not {'aces_pm', 'p1', 'bs', 'pct_v', 'tb'} & set(peu)


def test_classement_top_15():
    J = {i: compteur(nom=f'J{i:02d}', mt=20, vt=i % 20, m=16, ace=100 + i) for i in range(30)}
    out = TP.classer(J)
    assert len(out['aces']) == 15 and out['aces'][0]['val'] == 129 and out['aces'][0]['nom'] == 'J29'


def test_donnees_publiees_et_page():
    d = json.loads(lire('algo', 'tops.json'))
    assert d['descriptif_seulement'] is True and set(d['circuits']) == {'ATP', 'WTA', 'CH'}
    for c in d['circuits'].values():
        for k, L in c['tops'].items():
            assert k in TP.CATEGORIES and len(L) <= 15
    p = lire('algo', 'top.html')
    for k in TP.CATEGORIES:
        assert f"'{k}'" in p, k
    assert "fetch('/tops.json'" in p and 'image()' in p and 'qualifications exclues' in p
    assert not re.search(r'(?i)\bcotes?\b(?! que)|pinnacle|march[ée]\b|value|\bpari', re.sub(r'indépendant des cotes', '', p))


def test_branchements():
    w = lire('workers', 'algo', 'worker.js')
    assert "'/top': 'top.html', '/en/top': 'top.html', '/top.html': 'top.html', '/tops.json': 'tops.json'" in w
    assert "'google', 'tops', 'tops_cat', 'tops_image'" in lire('workers', 'algo', 'ventes.js')   # 679 : + joueurs et algo
    y = lire('.github', 'workflows', 'pages.yml')
    assert 'cp algo/top.html _site/algo/' in y and 'cp algo/tops.json _site/algo/' in y
    t = lire('.github', 'workflows', 'tops.yml')
    assert t.startswith('name: "') and "python scripts/tops.py /tmp/tops.json ." in t and '/historique/archive_feuilles/' in t
    assert 'entrees.append((f"{p}/top", jour))' in lire('scripts', 'pages_seo.py')


def test_index_menu_entete_et_ordre():
    I = lire('algo', 'index.html')
    assert '<a href="/top" data-t="mn_tops">' in I and 'id="mn-regl" data-t="mn_regl"' in I
    assert '@media (max-width:520px){.menu-sp .mn-regl{display:block}#b-regl{display:none}#b-arena .ab-long{display:none}#b-arena .ab-court{display:inline}}' in I
    assert I.index('<section aria-labelledby="list-h">') < I.index('<section id="pourquoi"') < I.index('<section id="plus"') < I.index('<section aria-labelledby="bilan-h">')
    b = I[I.index('<section aria-labelledby="bilan-h">'):I.index('<section aria-labelledby="fs-h">')]
    assert b.index('id="bilan-facts"') < b.index('<details class="pli" id="bilan-pli">') < b.index('id="bilan-res"') < b.index('</details>')
    f = I[I.index('<section aria-labelledby="fs-h">'):I.index('<section aria-labelledby="journal-h"')]
    assert '<details class="pli" id="fs-pli">' in f and f.index('id="fiab-stats"') < f.index('</details>')
