# -*- coding: utf-8 -*-
"""1126 (26/12/2026, Lucas : « l'algo avait dit 70 %, c'est arrivé, là la cote elle était à 1,30 »)."""
import os
import random
import re
import sys

sys.dont_write_bytecode = True
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'scripts'))
import etude_tennis_face_cloture as TF  # noqa: E402
import preuve_apres_coup as PA  # noqa: E402


def lire(*p):
    return open(os.path.join(R, *p), encoding='utf-8').read()


def test_les_cotes_sont_retrouvees():
    for ch, ca in ((1.30, 3.60), (2.0, 1.85), (6.5, 1.11)):
        h, a = PA.cotes_de(TF.ligne('figes', '2026-12-01', 'CH', 0.7, True, (ch, ca)))
        assert abs(h - ch) < 0.002 and abs(a - ca) < 0.002


def test_l_exemple_de_lucas():
    # 70 % de réussite à 1,30 : 9 € perdus pour 100 €
    L = [TF.ligne('figes', '2026-12-01', 'CH', 0.72, i < 70, (1.30, 3.60)) for i in range(100)]
    x = PA.par_tranche(PA.cotes_cotes(L))['70-80 %']
    assert x['n'] == 100 and x['arrive'] == 70.0 and x['cote'] == 1.30 and x['pour100'] == -9.0


def test_le_favori_exterieur_est_bien_oriente():
    L = [TF.ligne('figes', '2026-12-01', 'WTA', 0.2, False, (4.0, 1.25))]
    x = PA.par_tranche(PA.cotes_cotes(L))['80-90 %']
    assert x['arrive'] == 100.0 and x['cote'] == 1.25 and x['pour100'] == 25.0


def test_radar_un_seul_choix_par_jour_et_circuit():
    L = [TF.ligne('rejeu', '2026-12-01', 'CH', p, True, (1.50, 2.70)) for p in (0.6, 0.8, 0.7)] \
        + [TF.ligne('rejeu', '2026-12-02', 'CH', 0.9, True, (1.50, 2.70))]
    x = PA.radar(PA.cotes_cotes(L))['1,50']
    assert x['radar']['n'] == 1 and x['radar']['annonce'] == 80.0 and x['tous']['n'] == 4


def test_verdict_prudent():
    ok, petit, ko = {'n': 300, 'ic': [1, 9]}, {'n': 199, 'ic': [1, 9]}, {'n': 300, 'ic': [-9, -1]}
    assert PA.verdict([ok, ok]) == 'prouvé'
    assert PA.verdict([ok, petit]) == 'pas de preuve' and PA.verdict([ok, None]) == 'pas de preuve'
    assert PA.verdict([ok, ko]) == 'contre nous'


def test_calcul_complet_et_message():
    g = random.Random(1126)
    L = []
    for i in range(900):
        q = g.uniform(0.2, 0.8)
        L.append(TF.ligne('figes', f'2026-12-{1 + i % 25:02d}', TF.CIRCUITS[i % 3], min(max(q + g.uniform(-.1, .1), .05), .95),
                          g.random() < q, (0.97 / q, 0.97 / (1 - q))))
    d = PA.calculer({'figes': L, 'rejeu': L})
    assert d['echantillons']['figes'][TF.TOUS]['matchs'] == 900
    assert sum(x['n'] for x in d['echantillons']['figes'][TF.TOUS]['tranches'].values()) == 900
    assert sum(x['n'] for x in d['echantillons']['figes'][TF.TOUS]['desaccord'].values()) == 900
    m = PA.message(d)
    assert 'pour 100 €' in m and 'Rien ne va sur le site' in m and '≥' not in m
    assert PA.message(PA.calculer({}))                                      # sans données : pas d'erreur


def test_workflow_prive():
    w = lire('.github', 'workflows', 'preuve_apres_coup.yml')
    assert "paths: ['scripts/preuve_apres_coup.py']" in w and 'contents: read' in w and 'git push' not in w
    assert 'cotes_privees.py pull' in w and 'clv_prive.py tirer' in w and 'scripts/discret.py --pouls 5 --' in w
    assert 'scripts/preuve_apres_coup.py' in lire('scripts', 'discret_scripts.txt').split()
    for l in w.splitlines():
        m = re.match(r'^\s*(?:-\s+)?name:\s+(.*)$', l)
        assert not (m and ': ' in m.group(1))


def test_accueil_la_preuve_sans_prix():
    h = lire('algo', 'index.html')
    assert h.count('id="surs-preuve"') == 1
    b = h[h.index('// 1126 (Lucas'):h.index('// 1126 fin')]
    assert '/accuracy' in b and '/en/accuracy' in b and 'x7.n>=100' in b and '/foot/bilan' in b and '/en/foot/bilan' in b   # 1133 : tennis et foot
    assert not re.search(r'\bcotes?\b|marché|\bodds\b|\bpari', b, re.I)
