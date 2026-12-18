# -*- coding: utf-8 -*-
"""1076 (18/12/2026, Lucas : « lorsqu'un % de matchs comme le 53-47, que ça ne fasse pas égalité sur le score
proposé ») — le score attendu affiché, en entiers : jamais d'égalité, toujours le vainqueur du %.
Sans réseau ; rien n'est écrit dans le dépôt (tmp_path seulement)."""
import gzip
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys

import pytest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, 'basket'))
sys.path.insert(0, os.path.join(RACINE, 'scripts'))
import score_affiche as SA  # noqa: E402

PAGE = open(os.path.join(RACINE, 'algo', 'basket.html'), encoding='utf-8').read()


def lire(chemin):
    with open(os.path.join(RACINE, chemin), encoding='utf-8') as f:
        return f.read()


def vainqueur(p, sd, se):
    if p is not None and p != 0.5:
        return 1 if p > 0.5 else -1
    return -1 if sd - se < 0 else 1


# ------------------------------------------------------------------------------------------------- la règle
def test_exemples_de_la_regle():
    assert SA.score_entier(87.2, 86.9, 0.53) == (88, 87)          # l'exemple de Lucas : total 174,1 → 175
    assert SA.score_entier(87.0, 87.0, 0.53) == (88, 87)          # total 174 pile : les deux impairs à égale distance → le plus haut
    assert SA.score_entier(87.1, 87.3, 0.47) == (87, 88)          # l'extérieur favori
    assert SA.score_entier(86.0, 81.0, 0.41) == (83, 84)          # sens contraire au % : corrigé, total gardé
    assert SA.score_entier(112.8, 113.4, 0.522) == (114, 113)     # NBA : % corrigé par les joueurs (914), cas réel
    assert SA.score_entier(84.4, 79.2, 0.6) == (84, 79)           # déjà cohérent : rien ne change
    assert SA.score_entier(84, 79, 0.6) == (84, 79)
    assert SA.score_entier(110.5, 109.5, 0.55) == (111, 110)      # ,5 vers le pair donnait 110 – 110
    assert SA.score_entier(112.5, 105.5, 0.7) == (112, 106)       # ,5 vers le pair, comme avant
    assert SA.score_entier(80.2, 80.4, 0.5) == (80, 81)           # 50 % pile : l'écart non arrondi départage
    assert SA.score_entier(80.0, 80.0, 0.5) == (81, 80)           # 50 % pile, écart nul : le domicile
    assert SA.score_entier(80.0, 80.0, None) == (81, 80)
    assert SA.score_entier(None, 80, 0.6) is None and SA.score_entier(80, float('nan'), 0.6) is None


def test_garanties_sur_une_grille():
    rnd = random.Random(1076)
    for _ in range(20000):
        sd = rnd.uniform(60, 130)
        se = sd + rnd.choice([rnd.uniform(-1.5, 1.5), rnd.uniform(-12, 12), rnd.choice([0.0, 0.5, -0.5, 1.0])])
        p = rnd.choice([rnd.uniform(0.3, 0.7), 0.5, rnd.uniform(0.49, 0.51)])
        a, b = SA.score_entier(sd, se, p)
        s = vainqueur(p, sd, se)
        assert isinstance(a, int) and isinstance(b, int)
        assert s * (a - b) >= 1                                    # jamais d'égalité, le vainqueur du %
        if s * (round(sd) - round(se)) >= 1:
            assert (a, b) == (round(sd), round(se))                # un score déjà cohérent ne bouge pas
        else:
            assert abs((a + b) - (sd + se)) <= 1 + 1e-9            # total attendu gardé au plus près
            assert abs(a - b) == 1
        assert SA.score_entier(a, b, p) == (a, b)                  # idempotent (fichiers déjà corrigés)


def test_score_du_match_suit_le_pourcentage_affiche():
    m = {'statut': 'termine', 'p_dom': 40.0, 'p_publie': 53.0, 'score_dom': 85.0, 'score_ext': 86.0}
    assert SA.score_match(m) == (86, 85) and SA.texte(m) == '86-85'          # le % PUBLIÉ (celui de la carte)
    m2 = {'statut': 'a_venir', 'p_dom': 53.0, 'score_dom': 87.0, 'score_ext': 87.0}
    assert SA.aligner(m2) and m2['score_dom'] == 88.0 and m2['score_ext'] == 87.0 and isinstance(m2['score_dom'], float)
    assert not SA.aligner(m2)
    assert SA.texte({'statut': 'a_venir', 'p_dom': 53.0}) is None


def test_module_sans_dependance():
    src = lire('basket/score_affiche.py')
    imports = re.findall(r'^\s*(?:import|from)\s+(\S+)', src, re.M)
    assert imports == ['math']


# ------------------------------------------------------------------------------------------------- génération
def test_generation_europe_et_nba_branchee():
    pe = lire('basket/previsions.py')
    assert "sc = SA.score_entier((r[2] + marge) / 2, (r[2] - marge) / 2, p)" in pe
    assert "'score_dom': arrondi((r[2] + marge) / 2, 0)" not in pe
    pn = lire('basket/nba/previsions_nba.py')
    assert "SA.score_entier((P['total'][i] + P['mu'][i]) / 2, (P['total'][i] - P['mu'][i]) / 2, P['p'][i])" in pn
    assert "sc = SA.score_entier(pv['score_dom'], pv['score_ext'], p_pub / 100.0)" in pn
    assert "arrondi(pv['score_dom'], 0)" not in pn and "arrondi((P['total'][i] + P['mu'][i]) / 2, 0)" not in pn
    for src in (pe, pn):
        assert src.count('SA.aligner(m)') == 1


def test_suivre_aligne_les_matchs_termines_sur_le_pourcentage_publie():
    import previsions as P
    m = lambda i, statut, p, sd, se, **kw: dict({'id': i, 'comp': 'E', 'debut': '2026-12-20T19:00Z', 'p_dom': p, 'statut': statut,  # noqa: E731
                                                'score_dom': sd, 'score_ext': se, 'dom': {'code': 'A', 'nom': 'A'},
                                                'ext': {'code': 'B', 'nom': 'B'}, 'joueurs': {'dom': [], 'ext': []}}, **kw)
    d = {'matchs': [m('E1', 'a_venir', 53.0, 88.0, 87.0)], 'equipes': {}}
    S = P.suivre(d, {}, '2026-12-20T08:00Z')
    assert S['E1']['p_dom'] == 53.0
    d2 = {'matchs': [m('E1', 'termine', 44.0, 84.0, 85.0, pd=80, pe=70)], 'equipes': {}}   # recalculé : 44 % ; publié : 53 %
    S2 = P.suivre(d2, S, '2026-12-21T08:00Z')
    x = d2['matchs'][0]
    assert x['p_publie'] == 53.0 and (x['score_dom'], x['score_ext']) == (85.0, 84.0)
    assert d2['bilan_direct']['E'] == {'n': 1, 'ok': 1, 'annonce': 53.0}                  # le bilan ne change pas


def test_textes_x_et_video():
    import post_offerts as PO
    import video_basket as VB
    m = {'id': 'E2026_150', 'comp': 'E', 'statut': 'a_venir', 'p_dom': 53.0, 'score_dom': 87.0, 'score_ext': 87.0}
    assert PO.score_attendu(m) == '88-87'
    assert PO.score_attendu(dict(m, p_dom=47.0)) == '87-88'
    assert PO.score_attendu({'p_dom': 60.0}) is None
    assert VB.score_affiche(m) == [88, 87]
    assert "'score_attendu': score_affiche(m)," in lire('basket/video_basket.py')
    # importé à l'appel seulement : post_offerts garde zéro dépendance au chargement (checkouts partiels)
    po = lire('basket/post_offerts.py')
    assert 'import score_affiche' not in po.split('def score_attendu(')[0]


def test_workflows_portent_le_module():
    for wf in ('basket_post_matin', 'video_question', 'basket_video'):
        y = lire(f'.github/workflows/{wf}.yml')
        sc = y.split('sparse-checkout: |')[1].split('sparse-checkout-cone-mode')[0]
        assert '/basket/score_affiche.py' in sc, wf


# ------------------------------------------------------------------------------------------------- données réelles
def test_donnees_reelles_europe_zero_egalite():
    import etude_joueurs as EJ
    import etude_possessions as EP
    import previsions as P
    brut = os.path.join(RACINE, 'basket', 'brut')
    if not os.path.isfile(os.path.join(brut, 'E2026.json.gz')):
        pytest.skip('feuilles absentes')
    M = EJ.charger_joueurs(brut)
    eq, _ = P.regles()
    R = EP.possessions_simulees(M, eq['demi_vie'], eq['reduction'], eq['poids_moyenne'], eq['avantage'])
    n = avant = 0
    for i, mt in enumerate(M):
        r = R[i]
        if not r:
            continue
        p = EP.pente(r[0], eq['pente'])
        cas = [(p, r[1])]
        if mt['saison'] >= 2025:                                         # aussi le chemin « à venir » (recalage 928)
            p1 = P.pct_a_venir(p, mt['comp'])
            cas.append((p1, P.marge_coherente(r[1], p, p1) if p1 != p else r[1]))
        for pp, mg in cas:
            sd, se = (r[2] + mg) / 2, (r[2] - mg) / 2
            n += 1
            avant += round(sd) == round(se)
            a, b = SA.score_entier(sd, se, pp)
            assert vainqueur(pp, sd, se) * (a - b) >= 1
    assert n > 9000 and avant > 100                                       # l'égalité arrivait bien (≈ 6 % des matchs)


def test_donnees_reelles_nba_zero_egalite():
    sys.path.insert(0, os.path.join(RACINE, 'basket', 'nba'))
    brut = os.path.join(RACINE, 'basket', 'nba', 'brut')
    if not os.path.isfile(os.path.join(brut, 'NBA2026.json.gz')):
        pytest.skip('feuilles absentes')
    import etude_nba as E
    import fantome_nba as F
    M, _ = E.charger(brut)
    Pv = F.rejouer_tout(M, {})['vivant'][0]
    n = avant = 0
    for i in range(len(M)):
        p, t, mu = Pv['p'][i], Pv['total'][i], Pv['mu'][i]
        if p is None or t is None or mu is None or not math.isfinite(t):
            continue
        sd, se = (t + mu) / 2, (t - mu) / 2
        n += 1
        avant += round(sd) == round(se)
        a, b = SA.score_entier(sd, se, p)
        assert vainqueur(p, sd, se) * (a - b) >= 1
    assert n > 10000 and avant > 100


# ------------------------------------------------------------------------------------------------- l'appli (JS)
def bloc_js():
    i = PAGE.index('const pxP = m =>')
    j = PAGE.index('\n', PAGE.index('function scoreFinAffiche1076(m, d)')) + 1
    return PAGE[i:j]


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_js_meme_regle_que_python(tmp_path):
    rnd = random.Random(76)
    cas = [[87.2, 86.9, 0.53], [87, 87, 0.53], [110.5, 109.5, 0.55], [112.5, 105.5, 0.7], [80.2, 80.4, 0.5], [80, 80, 0.5],
           [80, 80, None], [86, 81, 0.41], [84, 79, 0.6]]
    for _ in range(3000):
        sd = round(rnd.uniform(60, 130), rnd.choice([0, 1, 2, 6]))
        se = round(sd + rnd.uniform(-3, 3), rnd.choice([0, 1, 2, 6]))
        cas.append([sd, se, rnd.choice([0.5, round(rnd.uniform(0.4, 0.6), 3)])])
    f = tmp_path / 'cas.json'
    f.write_text(json.dumps(cas), encoding='utf-8')
    code = bloc_js() + f"""
const C = JSON.parse(require('fs').readFileSync({json.dumps(str(f))}, 'utf8'));
const L = [{{statut: 'a_venir', p_dom: 53, score_dom: 87, score_ext: 87}},
           {{statut: 'termine', p_dom: 40, p_publie: 53, score_dom: 85, score_ext: 86, pd: 80, pe: 70}},
           {{statut: 'a_venir', p_dom: 47, score_dom: 86, score_ext: 86}}, {{statut: 'a_venir', p_dom: 60}}, {{statut: 'a_venir'}}];
scoresAffiches1076(L);
const scoreFin = (m, d) => d;
console.log(JSON.stringify({{r: C.map(c => scoreEntier1076(c[0], c[1], c[2])), L: L.map(m => [m.score_dom, m.score_ext]),
  f: [scoreFinAffiche1076({{}}, [90.2, 89.9]), scoreFinAffiche1076({{}}, [90.0, 90.0]), scoreFinAffiche1076({{}}, [101.4, 101.6]), scoreFinAffiche1076({{}}, null)]}}));
"""
    o = json.loads(subprocess.run(['node', '-e', code], capture_output=True, text=True, check=True).stdout)
    for c, r in zip(cas, o['r']):
        assert tuple(r) == SA.score_entier(*c), c
    assert o['L'] == [[88, 87], [86, 85], [86, 87], [None, None], [None, None]]
    assert o['f'] == [[91, 90], [91, 90], [101, 102], None]      # 180,1 → 181 ; 180 pile → le plus haut


def test_js_branchements_dans_la_page():
    assert PAGE.count('scoresAffiches1076(D.matchs);') == 2                  # au chargement et à la fusion NBA
    i = PAGE.index("fetch('/basket.json'")
    assert PAGE.index('scoresAffiches1076(D.matchs);', i) < PAGE.index('fusionNBA();', i)
    assert 'sf = dir ? scoreFinAffiche1076(m, dir) : null;' in PAGE                  # fiche du match, en direct
    assert 'const sf = scoreFinAffiche1076(m, d);' in PAGE                           # post X en direct
    assert 'dec(scoreFinAffiche1076(m, dirM)[0], 0)' in PAGE and 'scoreFin(m, dirM)' not in PAGE   # Demande à l'algo
    # le reste de l'affichage lit score_dom / score_ext, réécrits au chargement : aucun autre arrondi du score attendu
    assert 'Math.round(m.score_dom' not in PAGE and 'Math.round(sf[0])' in PAGE
