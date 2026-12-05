"""658 : petites icônes des tops de la saison à côté des noms (liste, fiche, carte du match du jour) et une ligne
qui les explique sous les noms de la fiche ; seulement les tops « flatteurs »."""
import os
import re

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
I = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()
P = open(os.path.join(R, 'algo', 'top.html'), encoding='utf-8').read()


def test_badges_partout():
    assert I.count('${badgesTop(m.home)}') == 4 and I.count('${badgesTop(m.away)}') == 4   # liste, verrou, fiche, carte
    assert '${ligneTopsFiche(m)}' in I
    assert 'else { chargerTops(); rendTout();' in I and "fetch('tops.json', { cache:'no-store' })" in I


def test_categories_et_icones():
    m = re.search(r"const TOPS_ICO = \{([^}]*)\}", I)
    cles = set(re.findall(r'(\w+):', m.group(1)))
    assert cles == {'aces', 'aces_pm', 'p1', 'js', 'ret', 'bs', 'breaks_pm', 'victoires', 'pct_v', 'tb', 'nerfs'}   # 710
    assert 'aces_recus' not in cles and 'df_pm' not in cles                        # pas de badge « négatif »
    assert "var ICO={nerfs:'🧠',aces:'🚀',aces_pm:'🚀',p1:'🎯',js:'🛡️',ret:'🧲',bs:'🧱',breaks_pm:'⚡',victoires:'🏆',pct_v:'📈',tb:'🧊'};" in P
    for k, ic in re.findall(r"(\w+):'([^']+)'", m.group(1)):
        assert f"{k}:'{ic}'" in P, k                                                # mêmes icônes sur /top


def test_rien_ne_casse_avant_chargement():
    f = I[I.index('function badgesTop(nom){'):I.index('function ligneTopsFiche(m){')]
    assert 'if (!TOPS_J) return `<span class="tj" data-tj="${esc(nom)}"></span>`;' in f and 'ics.slice(0, 3)' in f
    r = I[I.index('function remplirTops(){'):I.index('function ligneVerrou(m){')]
    assert "querySelectorAll('[data-tj]')" in r and "querySelectorAll('[data-topsf]')" in r
