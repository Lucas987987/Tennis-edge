# -*- coding: utf-8 -*-
"""1133 (27/12/2026, Lucas : « si on enlève […] les grosses pertes, on peut peut-être être gagnant ») + recalage glissant + preuve publique."""
import json
import os
import re
import sys

sys.dont_write_bytecode = True
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
for d in ('scripts', 'foot'):
    sys.path.insert(0, os.path.join(R, d))
import analyse_algo_cotes as AC  # noqa: E402
import chaine_foot as CF  # noqa: E402
import collecte_foot as CO  # noqa: E402
import etude_recalage_glissant_foot as RG  # noqa: E402
import etude_tennis_face_cloture as TF  # noqa: E402
import sans_les_pertes as SL  # noqa: E402


def lire(*p):
    return open(os.path.join(R, *p), encoding='utf-8').read()


def serie(s, style, p, q, cote, n, gagnes, div='E0', cmax=None):
    return [dict(AC.cas(style, f'20{s[:2]}-10-01', f'{s}|{style}|{p}|{i}', p, q, cote, i < gagnes, div=div), cote_max=cmax or cote) for i in range(n)]


def test_le_filtre_apprend_sur_le_debut_et_compte_sur_la_suite():
    # zone perdante au début, gagnante ensuite : elle doit rester enlevée ; zone gagnante au début, perdante ensuite : comptée quand même
    L = serie('2223', 'Victoire', .5, .5, 2.0, 200, 60) + serie('2425', 'Victoire', .5, .5, 2.0, 300, 270) \
        + serie('2324', 'Match nul', .3, .3, 3.0, 200, 80) + serie('2526', 'Match nul', .3, .3, 3.0, 300, 60) + serie('2627', 'Match nul', .3, .3, 3.0, 50, 25)
    x = SL.essayer_foot(L)
    for f in SL.FILTRES[1:]:
        assert x[f]['zones'] == ['Match nul, 30-35 %, d’accord']
        assert x[f]['choix']['pour100'] == 20.0 and x[f]['suite']['prix']['pour100'] == -40.0 and x[f]['suite']['prix']['verdict'] == 'pas gagnant'
        assert x[f]['en_cours']['prix']['verdict'] == 'trop tôt'
    assert x['tout']['zones'] is None and x['tout']['suite']['prix']['n'] == 600


def test_seuils_des_deux_filtres_et_petites_zones():
    L = serie('2223', 'Victoire', .5, .5, 2.0, 100, 49) + serie('2223', 'Match nul', .3, .3, 3.0, 99, 60) + serie('2223', 'Pas de nul', .7, .7, 1.25, 100, 76)
    g = SL.choisir(L, SL.zone_foot)
    assert g['sans les grosses pertes'] == {'Victoire, 50-55 %, d’accord'} and g['zones gagnantes seulement'] == set()     # -2 € ; -5 € pile : enlevée


def test_meilleur_prix_pose_sur_le_bon_pari():
    csv = ('Div,Date,HomeTeam,AwayTeam,PSCH,PSCD,PSCA,PC>2.5,PC<2.5,MaxCH,MaxCD,MaxCA,MaxC>2.5,MaxC<2.5\n'
           'E0,27/12/2025,A,B,2.00,3.50,4.00,1.90,2.00,2.10,3.70,4.40,1.98,2.08\n')
    l = [{'s': '2526', 'dom': 'A', 'ext': 'B', 'r': '2', 'tot': 2, 'p': {'1': .5, 'N': .3, '2': .2, 'plus': {2.5: .55}}}]
    ref = AC.cas_foot(l, {'2526': AC.cotes_saison(csv, CO.date_iso)}, 'E0')
    L = SL.joindre(ref, AC.cas_foot(l, {'2526': SL.cotes_max(csv, CO.date_iso)}, 'E0'))
    v = [(x['cote'], x['cote_max']) for x in L if x['style'] == 'Victoire']
    assert v == [(2.0, 2.1), (4.0, 4.4)] and all(x['cote_max'] > x['cote'] for x in L)
    m = SL.au_meilleur_prix(L)
    assert [x['retour'] for x in m if x['style'] == 'Victoire'] == [0.0, 4.4]
    assert SL.joindre(ref, [])[0]['cote_max'] is None and SL.au_meilleur_prix(SL.joindre(ref, [])) == []


def test_tennis_bundesliga_et_message():
    T = SL.cas_tennis([TF.ligne('rejeu', f'2026-{1 + i // 100:02d}-{1 + i % 28:02d}', 'CH', .7, i % 10 < 7, (1.40, 3.10)) for i in range(900)])
    x = SL.essayer_tennis(T)
    assert x['tout']['choix']['matchs'] == 450 and x['tout']['suite']['prix']['matchs'] == 450 and x['tout']['suite']['meilleur_prix']['n'] == 0
    L = serie('2627', 'Gagne ou nul', .6, .7, 1.4, 90, 70, 'D1') + serie('2526', 'Gagne ou nul', .6, .7, 1.4, 90, 70, 'D1') + serie('2627', 'Gagne ou nul', .6, .7, 1.4, 90, 70, 'I1')
    b = SL.bundesliga(L)
    assert b['prix']['matchs'] == 90 and b['prix']['verdict'] == 'trop tôt'
    m = SL.message(SL.essayer_foot(L), x, b)
    assert 'rien pour le moment' in m and '90 matchs' in m
    assert SL.message(SL.essayer_foot([]), SL.essayer_tennis([]), SL.bundesliga([]))


def test_workflow_prive():
    w = lire('.github', 'workflows', 'sans_les_pertes.yml')
    assert "paths: ['scripts/sans_les_pertes.py']" in w and 'contents: read' in w and 'git push' not in w and '/foot/' in w
    assert 'scripts/discret.py --pouls 5 -- python scripts/sans_les_pertes.py' in w and 'preuve' not in w.split('jobs:')[1]
    assert 'scripts/sans_les_pertes.py' in lire('scripts', 'discret_scripts.txt').split()


# ── recalage glissant
def test_recalage_seulement_la_ou_il_est_retenu():
    d = json.loads(lire('foot', 'etude_recalage_glissant_foot.json'))
    for v in d['championnats'].values():
        ok = v['n'] >= 1000 and v['gain'] >= 0.001 and min(v['gain_moities']) > 0
        assert v['statut'] == ('retenu' if ok and v['saison_en_cours'] > 0 else 'a_l_essai' if ok else 'refuse')
    reg = CF.reglages()
    assert {k for k, r in reg.items() if r.get('glissant')} == {k for k, v in d['championnats'].items() if v['statut'] == 'retenu'} == {'SP1'}
    assert 'APRÈS avoir vu' in d['regle']


def test_recalage_applique_une_seule_fois():
    r = CF.reglages()['SP1']
    p = {'1': .60, 'N': .24, '2': .16, 'plus': {1.5: .75, 2.5: .52, 3.5: .3}, 'btts': .5}
    q = CF.recaler(p, r, '2526')
    att = RG.appliquer(p, r['glissant']['2526'])
    assert all(abs(q[k] - att[k]) < 1e-12 for k in '1N2') and abs(sum(q[k] for k in '1N2') - 1) < 1e-9 and q['1'] > p['1']
    sans = CF.recaler(p, {k: v for k, v in r.items() if k != 'glissant'})
    assert {k: v for k, v in q.items() if k not in '1N2'} == {k: v for k, v in sans.items() if k not in '1N2'}
    assert CF.recaler(p, r) == CF.recaler(p, r, '2627') == CF.recaler(p, r, '2728')       # saison inconnue : la dernière connue


# ── preuve publique
def test_preuve_publique_meme_tranche_partout():
    a, f = lire('algo', 'index.html'), lire('algo', 'foot.html')
    b = a[a.index('// 1126 (Lucas'):a.index('// 1126 fin')]
    c = f[f.index('// 1133 (27/12/2026'):f.index('// 1102 (21/12/2026, Lucas : « Créer un radar foot')]
    for x in (b, c):
        assert "'70-80'" in x and 'c.coupe' in x and '4 dernières saisons, rejoués comme en direct' in x and 'replayed as if live' in x
        assert not re.search(r'\bcotes?\b|marché|\bodds\b|\bpari|gagner|\bwin\b', x, re.I)
    assert '===70' in b and '${liste}${preuveFoot()}' in f


def test_preuve_foot_en_pourcent():
    import subprocess
    a = lire('algo', 'index.html')
    f = a[a.index('function preuveFoot(d){'):a.index('function surPreuve(){')]
    h = lambda n, r: {'historique': {'calibration_1n2': [{'tranche': '60-70', 'n': 999, 'realise': 1}, {'tranche': '70-80', 'n': n, 'realise': r}]}}   # noqa: E731
    d = json.dumps({'championnats': {'A': h(100, 80), 'B': h(300, 76), 'CL': dict(h(500, 10), coupe=True)}})
    x = subprocess.run(['node', '-e', f + f'console.log(JSON.stringify([preuveFoot({d}), preuveFoot(null)]))'], capture_output=True, text=True).stdout
    assert json.loads(x) == [{'n': 400, 'reel': 77}, None]
