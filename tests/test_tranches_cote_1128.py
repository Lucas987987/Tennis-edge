# -*- coding: utf-8 -*-
"""1128 (26/12/2026, Lucas : « analyser par tranche de cote. 1.1 1.2 1.3 »)."""
import os
import random
import sys

sys.dont_write_bytecode = True
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(R, 'scripts'))
import etude_tennis_face_cloture as TF  # noqa: E402
import preuve_apres_coup as PA  # noqa: E402


def test_bornes():
    noms = list(PA.par_cote([]))
    assert noms[0] == '1,00-1,10' and noms[1] == '1,10-1,20' and noms[9] == '1,90-2,00' and noms[-1] == '4,00 et plus' and len(noms) == 14
    for c, k in ((1.10, '1,10-1,20'), (1.19, '1,10-1,20'), (1.20, '1,20-1,30'), (1.30, '1,30-1,40'), (2.0, '2,00-2,50'), (4.0, '4,00 et plus')):
        P = PA.cotes_cotes([TF.ligne('figes', '2026-12-01', 'CH', 0.9, True, (c, 9.0))])
        assert PA.par_cote(P)[k]['favori']['n'] == 1, (c, k)


def test_tous_et_favori():
    P = PA.cotes_cotes([TF.ligne('figes', '2026-12-01', 'CH', 0.4, True, (1.55, 2.60))])   # l'algo préfère l'autre
    x = PA.par_cote(P)
    assert x['1,50-1,60']['tous']['n'] == 1 and x['1,50-1,60']['favori']['n'] == 0
    assert x['2,50-3,00']['favori']['n'] == 1 and x['2,50-3,00']['favori']['pour100'] == -100.0


def test_chaque_cote_une_seule_fois_et_message():
    g = random.Random(1128)
    L = []
    for i in range(1200):
        q = g.uniform(0.1, 0.9)
        L.append(TF.ligne('figes', f'2026-12-{1 + i % 25:02d}', TF.CIRCUITS[i % 3], min(max(q + g.uniform(-.1, .1), .05), .95),
                          g.random() < q, (max(0.97 / q, 1.02), max(0.97 / (1 - q), 1.02))))
    d = PA.calculer({'figes': L, 'rejeu': L})
    x = d['echantillons']['figes'][TF.TOUS]['cotes']
    assert sum(v['tous']['n'] for v in x.values()) == 2400 and sum(v['favori']['n'] for v in x.values()) == 1200
    m = PA.message_cotes(d)
    assert '1,10-1,20' in m and len(m) < 4000 and 'cote 1,' not in PA.message(d).split('Prouvé')[1]
    assert PA.message_cotes(PA.calculer({}))


def test_workflow_envoie_les_deux():
    w = open(os.path.join(R, '.github', 'workflows', 'preuve_apres_coup.yml'), encoding='utf-8').read()
    assert 'for f in resume cotes; do' in w and "/tmp/preuve/$f.txt" in w
