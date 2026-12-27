# -*- coding: utf-8 -*-
"""1135 (27/12/2026, Lucas : « met en avant nos réussites […] Il faut dire pourquoi prendre un abonnement »)."""
import os
import re
import subprocess

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def lire(*p):
    return open(os.path.join(R, *p), encoding='utf-8').read()


P = lire('algo', 'pourquoi-plus.html')


def test_positif_mais_vrai():
    t = P.lower()
    for mot in ('marché', 'pinnacle', 'value bet', 'pari sûr', 'gagner de l', 'rentable', 'bénéfice', 'garanti', 'illimit', 'unlimited', 'win money', 'profit'):
        assert mot not in t, mot
    assert 'Une information, pas un conseil de pari.' in P and 'Information, not betting advice.' in P
    assert 'rejoués comme en direct' in P and 'replayed as if live' in P and 'href="/accuracy"' in P      # d'où viennent les chiffres, et le bilan entier
    assert '[.9,.8,.7].map' in P and 'x.n>=100' in P and 'C[k].coupe' in P                                # tranches fixes, jamais choisies selon le résultat


def test_prix_du_serveur_seulement():
    assert not re.search(r'\d+[.,]99', P) and "lire('/compte/api/moi')" in P and 'V.lanc.jusqu_au' in P


def test_script_valide_et_anglais_complet():
    js = P[P.index('<script>\n(function(){'):]
    js = js[len('<script>'):js.index('</script>')]
    r = subprocess.run(['node', '--check', '-'], input=js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    dico = js[js.index('T=en?{'):js.index('}:null')]
    for c in set(re.findall(r'data-t="(\w+)"', P)):
        assert re.search(r'[{,\s]' + c + ':', dico), c
    assert P[P.index('<ul id="av">'):P.index('</ul>')].count('<li>') == 6 == js[js.index('AV=['):js.index('var NB')].count("['")


def test_branchee():
    i, w = lire('algo', 'index.html'), lire('workers', 'algo', 'worker.js')
    assert 'href="/pourquoi-plus" data-tuile="plus"' in i and 'href="/pourquoi-plus" data-t="mn_pp"' in i and 'data-t="pp_lien"' in i
    assert len(re.findall(r'\bpp_lien:', i)) == 2 and len(re.findall(r'\bmn_pp:', i)) == 2
    assert "'/pourquoi-plus': 'pourquoi-plus.html'" in w and "'/en/pourquoi-plus': { f: 'pourquoi-plus.html', fr: '/pourquoi-plus'" in w
    assert 'cp algo/pourquoi-plus.html _site/algo/' in lire('.github', 'workflows', 'pages.yml')
    assert all(f"'{x}'" in lire('workers', 'algo', 'ventes.js') for x in ('pp_vu', 'pp_essai', 'pp_formules'))


def test_on_ne_vend_plus_ce_qui_est_retire():
    i = lire('algo', 'index.html')
    for zone in (i[i.index('const PLUS_AV = '):i.index('const PLUS_IC')], *re.findall(r'plus_comp:\[.*', i)):
        assert 'écalages' not in zone and 'gaps' not in zone and 'icket' in zone
