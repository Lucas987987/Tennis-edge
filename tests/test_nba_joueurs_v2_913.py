"""913 : joueurs NBA « v2 » (basket/nba/etude_joueurs_v2_nba.py) — la règle écrite avant, les verdicts appliqués à la
lettre, aucune fuite (les caractéristiques d'un match ne lisent pas sa propre feuille), le site ne montre que ce qui
est retenu ou affichable, aucun mot de pari sur la page."""
import copy
import json
import pathlib
import re
import sys

import numpy as np

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'tests'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
sys.path.insert(0, str(R / 'basket'))
import etude_joueurs_v2_nba as W  # noqa: E402
import etude_nba as E  # noqa: E402
import previsions_nba as N  # noqa: E402

J = json.loads((R / 'basket' / 'nba' / 'etude_joueurs_v2_nba.json').read_text(encoding='utf-8'))
PAGE = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')


def test_regle_ecrite_et_decoupage():
    assert J['paquet'] == 913 and J['regle'].startswith('RÈGLE') and 'AVANT tout calcul' in J['regle']
    assert J['decoupage']['apprendre'] == [2016, 2017, 2018, 2019, 2021, 2022] and J['decoupage']['juger'] == [2023, 2024, 2025]
    assert 'JOURNAL' in J['journal'] and 'une seule fois' in J['journal']
    assert J['cas']['juges'] >= 1000 and J['cas']['apprentissage'] > J['cas']['juges']
    assert len(J['coefficients']['minutes']) == len(W.NOMS_MIN)
    assert all(len(J['coefficients'][s]) == len(W.NOMS_STAT) for s in E.NOMS_STATS[1:])


def test_verdicts_appliques_a_la_lettre():
    for s, b in J['stats'].items():
        j = b['juge']
        attendu = j['n'] >= 1000 and j['gain_pct'] >= 1.0 and j['z'] > 3.0
        assert b['retenu'] == attendu, s
        assert 45 <= j['reel_au_dessous_v2_pct'] <= 55, s          # une valeur centrale : la moitié des matchs en dessous
    for k, b in J['combinaisons'].items():
        assert b['affichee'] == (b['fourchettes_jugees']['n'] >= 1000 and b['fourchettes_jugees']['bonne_80']), k
    for k, b in J['doubles'].items():
        assert b['affiche'] == (b['juge_modele']['n'] >= 1000 and b['juge_modele']['calibre'] and b['z'] > 3.0), k
    assert J['doubles']['dd']['affiche'] is False                   # double-double : pas calibré, donc pas affiché


def test_regles_du_site_suivent_les_verdicts():
    Rg = N.regles_nba()
    assert Rg['v2']['coefs'] == J['coefficients']
    for s, x in Rg['stats'].items():
        b = J['stats'][s]
        assert bool(x.get('v2')) == b['retenu']
        if b['retenu']:
            assert x['fourchettes'] == b['fourchettes'] and x['affiche_80'] == b['fourchettes_jugees']['bonne_80']
            assert (x['table'] is not None) == b['table_jugee']['calibree']
    assert set(Rg['combos']) == {k for k, b in J['combinaisons'].items() if b['affichee']}
    d918 = set((Rg.get('doubles_918') or {}).get('a_b') or {})                   # 918 : la version par les tables remplace 913
    assert set(Rg['doubles']) | d918 == {k for k, b in J['doubles'].items() if b['affiche']} | d918
    # sans l'étude v2 : 795 seul, rien de nouveau
    R0 = N.regles_nba(chemin_v2=False)
    assert 'v2' not in R0 and not any(x.get('v2') for x in R0['stats'].values())
    assert N.regles_nba(chemin_v2=str(R / 'n_existe_pas.json')).get('v2') is None


def _match(i, jour, dom, ext, joueurs, rythme=100.0):
    return {'id': str(i), 'saison': 2025, 'jour': jour, 'date': jour + 'T23:00Z', 'dom': dom, 'ext': ext,
            'exploitable': True, 'poss': 100.0, 'rythme': rythme, 'joueurs': joueurs, 'veille_dom': 0, 'veille_ext': 0}


def _ligne(pid, mn, pts, tit=1):
    x = [pid, 'J' + pid, tit] + [0] * 17
    x[3], x[4], x[13], x[14] = mn, pts, 5, 3
    return x


def _monde():
    M = []
    for k in range(6):
        M.append(_match(k, f'2025-11-{10 + 2 * k:02d}', 'AAA', 'BBB',
                        {'AAA': [_ligne('a1', 34, 20 + k), _ligne('a2', 30, 12)], 'BBB': [_ligne('b1', 36, 25), _ligne('b2', 28, 8)]}))
    return M


def test_aucune_fuite_et_match_a_venir_sans_mise_a_jour():
    M = _monde()
    P = {'rythme': np.full(len(M), 100.0)}
    mu = np.zeros(len(M))
    F1 = W.passe_v2(M, P, mu)
    M2 = copy.deepcopy(M)
    M2[-1]['joueurs']['AAA'][0][4] = 99                              # on change la feuille du DERNIER match…
    F2 = W.passe_v2(M2, P, mu)
    assert np.array_equal(F1[(5, 'a1')]['dernier'], F2[(5, 'a1')]['dernier'])   # … ses caractéristiques ne bougent pas
    assert F1[(5, 'a1')]['dernier'][1] == 24 and F1[(1, 'a1')]['dernier'][1] == 20
    # a2 absent : ses minutes habituelles comptent comme perdues pour a1
    M3 = copy.deepcopy(M)
    M3[-1]['joueurs']['AAA'] = [M3[-1]['joueurs']['AAA'][0]]
    F3 = W.passe_v2(M3, P, mu)
    assert F3[(5, 'a1')]['min_perdues'] > 20 and F1[(5, 'a1')]['min_perdues'] == 0
    assert 0.3 < F3[(5, 'a1')]['part_perdue'][1] < 0.5               # part des points de l'équipe qui manque
    # une feuille fictive (match à venir) ne met rien à jour
    faux = dict(_match(9, '2025-11-30', 'AAA', 'BBB', {'AAA': [_ligne('a1', 0, 0)], 'BBB': [_ligne('b1', 0, 0)]}), faux=True)
    nxt = _match(10, '2025-12-02', 'AAA', 'BBB', {'AAA': [_ligne('a1', 30, 10)], 'BBB': [_ligne('b1', 30, 10)]})
    P2 = {'rythme': np.full(len(M) + 2, 100.0)}
    Fa = W.passe_v2(M + [faux, nxt], P2, np.zeros(len(M) + 2))
    assert Fa[(7, 'a1')]['dernier'][1] == 25                          # le dernier VRAI match, pas la feuille fictive


def test_veille_des_matchs_a_venir():
    L = N.avec_veille([{'jour': '2025-12-01', 'dom': 'A', 'ext': 'B', 'veille_dom': 0, 'veille_ext': 0},
                       {'jour': '2025-12-02', 'dom': 'C', 'ext': 'A'}, {'jour': '2025-12-04', 'dom': 'B', 'ext': 'C'}])
    assert (L[1]['veille_dom'], L[1]['veille_ext']) == (0, 1) and (L[2]['veille_dom'], L[2]['veille_ext']) == (0, 0)


def test_document_joueurs_combinaisons_et_triple_double():
    import test_basket_nba_previsions_801 as T
    d = T.monde()['doc']
    Rg = N.regles_nba()
    vus = 0
    for m in d['matchs']:
        for c in ('dom', 'ext'):
            for j in m['joueurs'][c]:
                assert set(j['c']) == set(Rg['combos'])
                for k, v in j['c'].items():
                    assert len(v) in (4, 6) and v[3] == 1 and 0 <= v[1] <= v[0] + 0.05 and v[0] - 0.05 <= v[2]
                    parts = sum(j['s'][p][0] for p in Rg['combos'][k]['parts'])
                    assert abs(parts - v[0]) <= 0.06 * len(Rg['combos'][k]['parts'])
                assert ('td' in j) == ('td' in Rg['doubles'] or 'td' in ((Rg.get('doubles_918') or {}).get('a_b') or {})) and (
                        'dd' not in j or 'dd' in ((Rg.get('minutes_1182') or {}).get('branches') or []))   # 1182 : double-double « minutes d'abord »
                assert 0 <= j.get('td', 0) <= 100
                vus += 1
    assert vus > 20


def test_page_combinaisons_sans_mot_de_pari():
    assert 'function combosJoueur(j)' in PAGE and '${combos}' in PAGE and 'COMBOS_LIB' in PAGE
    bloc = PAGE[PAGE.index('/* 913'):PAGE.index('function combosJoueur')]
    bloc += PAGE[PAGE.index('function combosJoueur'):PAGE.index('function combosJoueur') + 1400]
    assert not re.search(r'\b(pari|paris|parier|cote|cotes|mise|bookmaker|bet|odds|value)\b', bloc, re.I)


def test_match_a_venir_apres_un_autre_match_a_venir():
    """Relecture 913 : BOS joue le jour J (à venir) puis J+1 (à venir, autre couche) — la veille et le repos du 2e
    match se lisent sur le 1er, pas sur le dernier match joué."""
    import test_basket_nba_previsions_801 as T
    c = T.monde()
    vus = []
    orig = W.passe_v2

    def espion(L, P, mu, garder=None, presents=None):
        F_ = orig(L, P, mu, garder, presents)
        vus.append((L, F_))
        return F_
    W.passe_v2 = espion
    try:
        N.construire(c['M'], c['A'], c['R'], c['maintenant'])
    finally:
        W.passe_v2 = orig
    trouve = False
    for L, F_ in vus:
        for (i, pid), x in F_.items():
            g = L[i]
            if g.get('faux') and g['id'] == '9002' and not x['domicile']:          # BOS à l'extérieur, le lendemain
                assert g['veille_ext'] == 1 and x['veille'] == 1 and x['repos'] == 1 and x['retour'] == 0
                trouve = True
    assert trouve


def test_combinaisons_choisies_dans_la_liste_du_match():
    """913 : les combinaisons se choisissent comme une statistique dans la liste des joueurs d'un match NBA."""
    assert 'function puceCombos(m)' in PAGE and 'puceStats(m.comp) + puceCombos(m)' in PAGE
    assert "const sJ = (j, k) => estCombo(k) ? (j.c || {})[k] : (j.s || {})[k];" in PAGE
    assert ".filter(j => sJ(j, k))" in PAGE and 'reelJ(j, k)' in PAGE
    assert "if (!dispo(compJ, E.stat) || estCombo(E.stat)) E.stat = 'points';" in PAGE      # fiche joueur : une stat à la fois
    for k, parts in {'pts_reb_pas': ['points', 'rebonds', 'passes'], 'con_int': ['contres', 'interceptions']}.items():
        assert f"{k}: {parts}".replace("'", "'") in PAGE.replace('"', "'") or f"{k}: ['" in PAGE
    assert set(json.loads((R / 'basket' / 'nba' / 'etude_joueurs_v2_nba.json').read_text(encoding='utf-8'))['combinaisons']) <= set(
        re.findall(r"(\w+): \['", PAGE[PAGE.index('const COMBO_PARTS'):PAGE.index('const COMBOS_COURT')]))
