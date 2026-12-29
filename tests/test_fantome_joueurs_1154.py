"""1154 : fantôme des joueurs NBA (figé une fois, jugé sur la feuille, journal public sans joueur) et les 4 études."""
import datetime as dt
import json
import pathlib
import re
import sys

R0 = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R0 / 'basket' / 'nba'))
import fantome_joueurs_nba as FJ  # noqa: E402
import radar_reperes_nba as R  # noqa: E402

T0 = dt.datetime(2026, 12, 29, 23, 0, tzinfo=dt.timezone.utc)
Q = {'points': {'loi': 'empirique', 'table': [[5, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1],
                                             [25] + [1.0] * 15 + [0.95, 0.9, 0.85, 0.8, 0.75, 0.7, 0.62, 0.55, 0.5, 0.45, 0.4, 0.35]]}}


def joueur(pid, nom, c):
    return {'id': pid, 'nom': nom, 's': {'points': [c, c - 8, c + 8, 1, c - 4, c + 4], 'rebonds': [5.0, 2.0, 8.0, 0]}}


def v18(mn, pts):
    r = [0] * 18
    r[R.IX['minutes']], r[R.IX['points']] = mn, pts
    return r


def doc(statut, maj):
    j = {'dom': [joueur('N:1', 'Joueur Un', 20.0), joueur('N:2', 'Joueur Deux', 12.0)], 'ext': [joueur('N:3', 'Joueur Trois', 18.0)]}
    m = {'id': 'N2026_1', 'comp': 'N', 'debut': '2026-12-30T00:30:00Z', 'statut': statut, 'avec_absences': True, 'joueurs': j}
    if statut == 'termine':
        for c, L in j.items():
            for k, x in enumerate(L):
                x['r'] = v18(30 if x['id'] != 'N:2' else 0, [25, 0, 18][int(x['id'][-1]) - 1])
        for k in range(10):
            j['ext'].append({'id': f'N:9{k}', 'r': v18(10, 2)})
    return {'genere_le': maj.isoformat(), 'matchs': [m], 'questions_comp': {'N': Q}}


def test_1154_fige_puis_juge(tmp_path):
    cf = R.Dossier(str(tmp_path))
    cf.put(R.CLE_DOC, json.dumps(doc('a_venir', T0)).encode())
    J = []
    assert FJ.passage(cf, T0, journal=J.append) == 'ok'
    D = json.loads(cf.get('prive/nba/fantome_joueurs/2026-12.json'))
    f = D['N2026_1']
    assert set(f['j']) == {'N:1', 'N:2', 'N:3'} and set(f['j']['N:1']) == {'points'}, 'rebonds = moyenne de saison : pas figé'
    c, b80, h80, b50, h50, T, src = f['j']['N:1']['points']   # 1176 : + la source du %
    assert src == 'table'
    assert (c, b80, h80, b50, h50) == (20.0, 12.0, 28.0, 16.0, 24.0) and [n for n, _ in T] == [18, 19, 20, 21, 22]
    # second passage avant le match : rien de plus n'est figé (une seule fois)
    FJ.passage(cf, T0 + dt.timedelta(minutes=20), journal=J.append)
    assert json.loads(cf.get('prive/nba/fantome_joueurs/2026-12.json'))['N2026_1']['fige'] == f['fige']
    # après le match
    t1 = T0 + dt.timedelta(hours=4)
    cf.put(R.CLE_DOC, json.dumps(doc('termine', t1)).encode())
    J = []
    FJ.passage(cf, t1, journal=J.append)
    f = json.loads(cf.get('prive/nba/fantome_joueurs/2026-12.json'))['N2026_1']
    assert f['juge'] and set(f['reel']) == {'N:1', 'N:3'}, "N:2 n'a pas joué : écarté"
    B = json.loads(cf.get(FJ.CLE_BILAN))['bilan']['points']
    assert B['n'] == 2 and B['dans_80'] == 2 and B['dans_50'] == 1 and B['verdict'] == 'en cours (2/300)'
    texte = '\n'.join(J)
    assert 'Joueur' not in texte and 'N:1' not in texte and not re.search(r'\d+[.,]\d+ ?%', texte)
    assert 'Fantôme joueurs NBA · points : 2 joueurs · fourchette 8/10 : 2/2 · fourchette 1/2 : 1/2' in texte


def test_1154_verdict_apres_300():
    f = {'j': {f'p{i}': {'points': [10.0, 5.0, 15.0, None, None, []]} for i in range(400)},
         'reel': {f'p{i}': {'points': 10.0 if i < 200 else 30.0} for i in range(400)}, 'juge': 'x'}
    b = FJ.bilan([f])['points']
    assert b['n'] == 400 and b['dans_80'] == 200 and b['verdict'].startswith('écart net : fourchette 8/10')


def test_1154_workflow_et_etudes():
    y = (R0 / '.github/workflows/basket_nba_collecte.yml').read_text(encoding='utf-8')
    assert 'python basket/nba/fantome_joueurs_nba.py' in y
    assert y.index('radar_reperes_nba.py --brut') < y.index('fantome_joueurs_nba.py')
    d = json.loads((R0 / 'basket/nba/etude_ameliorations_nba.json').read_text(encoding='utf-8'))
    assert d['paquet'] == 1154 and d['regle'].startswith('RÈGLES') and d['retenus'] == []
    for k in ('A_meilleurs', 'C_defense_poste', 'D_absences_poste'):
        assert not any(v['retenu'] for v in d[k].values())
    assert d['B_occasions_rebond']['retenu'] is False
    assert 'etude_ameliorations_nba' not in (R0 / 'basket/nba/previsions_nba.py').read_text(encoding='utf-8')


def test_1176_table_propre_au_joueur_et_bilan():
    import sys
    import os
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'basket', 'nba'))
    import fantome_joueurs_nba as FJ
    j = {'id': 'N:9', 's': {'points': [20.0, 14, 27, 1]}, 't': {'points': [0.99] * 17 + [0.7, 0.6, 0.5, 0.4, 0.3, 0.2]}}
    L = FJ.ligne_du_joueur(j, {}, 'points')
    assert L[6] == 'joueur' and L[5][0] == [18, 0.7] and L[5][2] == [20, 0.5]
    f = {'j': {'N:9': {'points': L}}, 'reel': {'N:9': {'points': 21.0}}}
    b = FJ.bilan([f])['points']
    assert b['n'] == 1 and b['tables_joueur']['n'] == 5
    assert 't2_reussis' in FJ.STATS and 'rebonds_def' in FJ.STATS
