"""797 : modèle NBA « vivant » — tests rapides, hors réseau, sur des données fabriquées (et sur le JSON produit, s'il existe)."""
import datetime as dt
import json
import pathlib
import re
import sys

import numpy as np

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
import etude_nba as E  # noqa: E402
import etude_nba_vivant as S  # noqa: E402
import modele_nba as V  # noqa: E402

JSON = R / 'basket' / 'nba' / 'etude_nba_vivant.json'
EQUIPES = ('BOS', 'NY', 'DEN', 'LAL', 'MIA', 'TOR')
FORCE = {'BOS': 6, 'NY': 2, 'DEN': 4, 'LAL': 0, 'MIA': -3, 'TOR': -6}


def ligne(pid, nom, mn, pts, pm=0):
    # [id, nom, titulaire, min, pts, fgm, fga, tpm, tpa, ftm, fta, oreb, dreb, reb, ast, stl, blk, to, pf, pm]
    return [pid, nom, 1, mn, pts, pts // 2, 17, 0, 2, 0, 4, 2, 6, 8, 4, 1, 0, 3, 2, pm]


def fabrique(n=420, terrain=lambda k: 3.0, graine=7, debut=dt.date(2021, 10, 19), saison=2021, absent=None):
    """n matchs préparés (comme etude_nba.charger), un jour sur deux équipes tournantes ; `absent(k, code)` → noms retirés."""
    rng = np.random.default_rng(graine)
    M, veille = [], {}
    for k in range(n):
        dom, ext = EQUIPES[k % 6], EQUIPES[(k * 5 + 1 + k // 6) % 6]
        if dom == ext:
            ext = EQUIPES[(EQUIPES.index(dom) + 1) % 6]
        jour = debut + dt.timedelta(days=k // 3)
        ecart = int(round(FORCE[dom] - FORCE[ext] + terrain(k) + rng.normal(0, 11)))
        ecart = ecart or 1
        pd_, pe_ = 110 + ecart // 2 + ecart % 2, 110 - ecart // 2
        brut = {'date': f'{jour.isoformat()}T23:30Z', 'type': 'reguliere', 'dom': dom, 'ext': ext, 'pd': pd_, 'pe': pe_, 'joueurs': {}}
        for code, sc, signe in ((dom, pd_, 1), (ext, pe_, -1)):
            noms = [f'Joueur {code}{c}' for c in 'abcde']
            hors = set(absent(k, code)) if absent else set()
            presents = [x for x in noms if x not in hors] or noms[:1]
            mn = 240 // len(presents)
            brut['joueurs'][code] = [ligne(f'{code}{i}', x, mn + (240 - mn * len(presents) if i == 0 else 0),
                                           sc // len(presents) + (sc % len(presents) if i == 0 else 0), signe * ecart)
                                     for i, x in enumerate(presents)]
        m = E.preparer_match(str(k), brut, saison)
        j = dt.date.fromisoformat(m['jour'])
        for camp, code in (('veille_dom', dom), ('veille_ext', ext)):
            m[camp] = int(veille.get(code) == j - dt.timedelta(days=1))
            veille[code] = j
        M.append(m)
    return M


# ------------------------------------------------------------------------------------------------- règle et fichiers
def test_regle_ecrite_avant_second_regard_et_sans_mots_interdits():
    src = (R / 'basket' / 'nba' / 'etude_nba_vivant.py').read_text(encoding='utf-8')
    mod = (R / 'basket' / 'nba' / 'modele_nba.py').read_text(encoding='utf-8')
    assert src.index('RÈGLE (écrite ici AVANT tout calcul') < src.index('import numpy')
    assert 'SECOND REGARD' in src and 'JOURNAL' in src and 'FANTÔME 2026-27' in src
    for texte in (src, mod):
        for mot in (r'\bcotes?\b', r'march[ée]', r'\bparis?\b', r'bookmaker'):
            assert not re.search(mot, texte, re.I), mot
    for interdit in ('requests', 'urllib', 'boto', 'yaml', 'sklearn', 'PIL'):
        assert interdit not in mod
    assert S.AMORCAGE == 2015 and S.DEVELOPPEMENT == (2016, 2017, 2018, 2019, 2020)
    assert S.JUGEMENT == (2021, 2022, 2023, 2024, 2025) and S.EN_COURS == 2026
    assert S.MIN_CAS == 1000 and S.SEUIL_Z == 3.0 and S.SEUIL_Z_DEV == 1.0
    assert set(V.LIEUX) == set(E.FRANCHISES) and V.FANTOME_NBA_MIN >= 1000
    assert V.POIDS_STATUT == {'Out': 1.0, 'Doubtful': 1.0, 'Questionable': 0.5}


def test_reglages_figes():
    r, a = V.REGLAGES, V.REGLAGES_AVEC_ABSENCES
    assert r['terrain_moteur'][0] == 'suivi' and r['pente'][0] == 'vivante' and r['total'][0] == 'vivant'
    assert r['etage1']['demi_vie'] and r['etage1']['colonnes'][:4] == list(V.BASE) and r['absences'] is None
    assert a['absences'] == 'rapport' and set(V.ABSENCES['plus_minus']) <= set(a['etage1']['colonnes'])
    assert {k: v for k, v in a.items() if k not in ('etage1', 'absences')} == {k: v for k, v in r.items() if k not in ('etage1', 'absences')}
    assert all(c in V.COLONNES for c in a['etage1']['colonnes'])
    assert (V.FIGE_795['ke'], V.FIGE_795['kt'], V.FIGE_795['r']) == (0.03, 0.05, 0.65)


# ------------------------------------------------------------------------------------------------- moteur
def test_le_moteur_fige_redonne_le_795():
    M = fabrique(150) + fabrique(150, graine=8, debut=dt.date(2022, 10, 18), saison=2022)   # deux saisons : retour vers la moyenne
    P, _ = V.rejouer(M, None, V.FIGE_795)
    ref = S.references(M)['fige_795']
    assert np.abs(P['p'] - ref['p']).max() < 1e-12 and np.abs(P['mu'] - ref['mu']).max() < 1e-9
    assert np.abs(P['total'] - ref['total']).max() < 1e-9


def test_au_fil_de_l_eau_le_futur_ne_change_pas_le_passe():
    M = fabrique(260)
    M2 = [dict(m) for m in M]
    for m in M2[200:]:
        m['pd'], m['pe'] = m['pe'] + 31, m['pd']
    for reg in (V.REGLAGES, dict(V.REGLAGES_AVEC_ABSENCES, absences='oracle')):
        A, _ = V.rejouer(M, None, reg)
        B, _ = V.rejouer(M2, None, reg)
        for k in ('p', 'mu', 'total'):
            assert np.array_equal(A[k][:201], B[k][:201]), k              # le match 200 lui-même est prévu AVANT son score
        assert not np.array_equal(A['p'][201:], B['p'][201:])


def test_terrain_vivant_suit_la_baisse():
    M = fabrique(3000, terrain=lambda k: 5.0 if k < 1500 else 0.0, graine=3)
    reg = V.reglages(terrain_moteur=('suivi', 0.01), etage1={'demi_vie': 300, 'colonnes': list(V.BASE)}, pente=('vivante', 300))
    P, et = V.rejouer(M, None, reg)
    assert P['terrain_pts'][1300:1500].mean() > 3.5 and P['terrain_pts'][2800:].mean() < 1.5
    assert et['HA'] < 2.0 and 0.03 < et['pente'] < 0.4
    fige, _ = V.rejouer(M, None, V.FIGE_795)
    y = np.array([1.0 if m['pd'] > m['pe'] else 0.0 for m in M])
    assert abs(P['p'][2500:].mean() - y[2500:].mean()) < abs(fige['p'][2500:].mean() - y[2500:].mean())
    assert V.etat_vivant(et)['terrain_pts'] == round(float(et['e1'].beta[0]), 2)


def test_prevoir_ne_touche_pas_l_etat_et_redonne_le_rejeu():
    M = fabrique(400)
    P, _ = V.rejouer(M, None, V.REGLAGES)
    _, et = V.rejouer(M[:-1], None, V.REGLAGES)
    der = M[-1]
    avant = (et['n'], dict(et['O']), dict(et['elo']), et['e1'].beta.copy(), et['HA'], dict(et['dernier']))
    r = V.prevoir(et, {'saison': der['saison'], 'jour': der['jour'], 'heure_ny': der['heure_ny'], 'dom': der['dom'], 'ext': der['ext']})
    assert abs(r['p_dom'] - 100 * P['p'][-1]) < 0.051 and abs(r['ecart'] - P['mu'][-1]) < 0.051 and abs(r['total'] - P['total'][-1]) < 0.051
    assert abs(r['score_dom'] - r['score_ext'] - r['ecart']) < 0.11 and not r['rapport_utilise']
    apres = (et['n'], dict(et['O']), dict(et['elo']), et['e1'].beta.copy(), et['HA'], dict(et['dernier']))
    assert avant[0] == apres[0] and avant[1] == apres[1] and avant[2] == apres[2] and np.array_equal(avant[3], apres[3])
    assert avant[4] == apres[4] and avant[5] == apres[5]
    ev = V.etat_vivant(et)
    assert ev['matchs_vus'] == 399 and set(ev['ecart_coefficients']) == set(V.REGLAGES['etage1']['colonnes'])
    assert max(ev['forces_pts_pour_100'], key=ev['forces_pts_pour_100'].get) == 'BOS'


# ------------------------------------------------------------------------------------------------- absences
def test_lignes_du_match_rapport_a_temps_et_transmis():
    m = {'jour': '2024-01-05', 'heure_ny': 19 * 60 + 30, 'dom': 'BOS', 'ext': 'NY'}
    L = [['2024-01-05', 'BOS', 'Joueur BOSa', 'joueur bosa', 'Out', 'Genou'], ['2024-01-05', 'LAL', 'X Y', 'x y', 'Out', ''],
         ['2024-01-06', 'NY', 'Z', 'z', 'Out', '']]
    r = {'heure': 17 * 60 + 30, 'lignes': L, 'non_transmis': []}
    out = V.lignes_du_match(m, r)
    assert out == {'BOS': [L[0]], 'NY': []}
    assert V.lignes_du_match(dict(m, heure_ny=15 * 60), r) is None            # le match commence avant le rapport
    assert V.lignes_du_match(m, dict(r, non_transmis=[['2024-01-05', 'NY']])) is None
    assert V.lignes_du_match(m, None) is None and V.lignes_du_match(m, dict(r, heure=None)) is None


def test_absences_annoncees_corrigent_l_ecart():
    # la vedette de BOS manque un match sur quatre : sans elle, BOS perd 12 points de plus
    def absent(k, code):
        return ['Joueur BOSa'] if (code == 'BOS' and k % 4 == 0 and k > 30) else []
    M = fabrique(900, graine=11, absent=absent)
    for k, m in enumerate(M):
        for code, signe in ((m['dom'], 1), (m['ext'], -1)):
            if absent(k, code):
                m['pd' if signe == 1 else 'pe'] -= 12
                for j in m['joueurs'][code][:1]:
                    j[4] -= 12
                if m['pd'] == m['pe']:
                    m['pd'] += 1
                    m['joueurs'][m['dom']][0][4] += 1
    rapports = {}
    for k, m in enumerate(M):
        r = rapports.setdefault(m['jour'], {'heure': 17 * 60, 'lignes': [[m['jour'], 'UTAH', 'A B', 'a b', 'Out', '']], 'non_transmis': []})
        for code in (m['dom'], m['ext']):
            for nom in absent(k, code):
                r['lignes'].append([m['jour'], code, nom, E.cle_nom(nom), 'Out', 'Genou'])
    reg = V.reglages(etage1={'demi_vie': None, 'colonnes': list(V.BASE + V.ABSENCES['minutes'])}, pente=('vivante', None), absences='rapport')
    sans = dict(reg, absences=None)
    A, et = V.rejouer(M, rapports, reg)
    B, _ = V.rejouer(M, rapports, sans)
    y = np.array([1.0 if m['pd'] > m['pe'] else 0.0 for m in M])
    ecart = np.array([m['pd'] - m['pe'] for m in M], dtype=float)
    assert A['rapport'].all() and not B['rapport'].any()
    assert V.etat_vivant(et)['ecart_coefficients']['abs_minutes'] > 3                  # un titulaire perdu coûte des points
    s = slice(300, None)
    assert np.abs(A['mu'][s] - ecart[s]).mean() < np.abs(B['mu'][s] - ecart[s]).mean()
    assert E.log_loss(A['p'][s], y[s]).mean() < E.log_loss(B['p'][s], y[s]).mean()
    i = max(k for k in range(len(M)) if k % 4 == 0 and M[k]['dom'] == 'BOS')
    _, avant = V.rejouer(M[:i], rapports, reg)
    m = M[i]
    r = V.prevoir(avant, {'saison': m['saison'], 'jour': m['jour'], 'heure_ny': m['heure_ny'], 'dom': 'BOS', 'ext': m['ext']}, rapports[m['jour']])
    r0 = V.prevoir(avant, {'saison': m['saison'], 'jour': m['jour'], 'heure_ny': m['heure_ny'], 'dom': 'BOS', 'ext': m['ext']}, None)
    assert r['rapport_utilise'] and not r0['rapport_utilise'] and r['p_dom'] < r0['p_dom']
    assert r['absents_comptes']['BOS'][0][0] == 'joueur bosa'


# ------------------------------------------------------------------------------------------------- outils
def test_calendrier_lieux_et_enjeu():
    assert 3900 < V._km(V.LIEUX['BOS'][:2], V.LIEUX['LAL'][:2]) < 4300 and V._km(V.LIEUX['LAL'][:2], V.LIEUX['LAC'][:2]) < 1
    assert V.lieu({'dom': 'TOR', 'saison': 2020}) == V.TAMPA and V.lieu({'dom': 'TOR', 'saison': 2021}) == V.LIEUX['TOR'][:2]
    assert V.lieu({'dom': 'LAL', 'saison': 2019, 'bulle': True}) == V.LIEUX['ORL'][:2]
    et = V.etat_initial(V.FIGE_795)
    j = dt.date(2024, 1, 10)
    et['dernier']['BOS'] = (j - dt.timedelta(days=1), V.LIEUX['MIA'][:2], 2023)
    et['jours']['BOS'] = [j - dt.timedelta(days=3), j - dt.timedelta(days=1)]
    jours, veille, trois, km = V._repos(et, 'BOS', j, V.LIEUX['BOS'][:2], 2023)
    assert (jours, veille, trois) == (1, 1, 1) and 1.9 < km < 2.2
    assert V._repos(et, 'BOS', j, V.LIEUX['BOS'][:2], 2024) == (4, 0, 0, 0.0)       # nouvelle saison : reposé
    assert V._repos(et, 'NY', j, V.LIEUX['NY'][:2], 2023) == (4, 0, 0, 0.0)
    est = [c for c in V.LIEUX if V.LIEUX[c][2] == 'E']
    assert len(est) == 15
    for k, c in enumerate(est):
        et['bilan'][c] = [70 - 4 * k, 80]                                           # 2 matchs restants chacun
    m = {'saison': 2023, 'type': 'reguliere', 'dom': est[0], 'ext': est[14]}
    en = V._enjeu(et, m)
    assert en[0] == [0, 1] and en[1] == [1, 0]                                      # 1er : rang acquis ; 15e : éliminé
    assert V._enjeu(et, dict(m, type='finales')) == [[0, 0], [0, 0]]


def test_pente_ponderee_et_carres():
    rng = np.random.default_rng(1)
    x = rng.normal(0, 7, 20000)
    y = (rng.random(20000) < 1 / (1 + np.exp(-0.14 * x))).astype(float)
    assert abs(V.pente_ponderee(x, y, np.ones(20000)) - 0.14) < 0.01
    C = V._Carres(2, 50)
    for k in range(600):
        v = np.array([1.0, rng.normal()])
        C.apprendre(v, (2.0 if k < 300 else -1.0) + 3.0 * v[1] + rng.normal(0, 0.1))
    assert abs(C.beta[0] + 1.0) < 0.1 and abs(C.beta[1] - 3.0) < 0.1                # l'oubli suit le changement


def test_bilan_fantome_nba():
    rng = np.random.default_rng(5)
    S_ = {}
    for k in range(1200):
        p = float(rng.uniform(0.2, 0.8))
        gagne = rng.random() < p
        S_[str(k)] = {'debut': '2026-12-20T00:30Z' if k >= 100 else '2026-12-01T00:30Z', 'p_vivant': 100 * p, 'p_elo': 50.0,
                      'pd': 110 if gagne else 100, 'pe': 105}
    S_['_note'] = {'x': 1}
    S_['a_venir'] = {'debut': '2027-01-02T00:30Z', 'p_vivant': 60.0, 'p_elo': 55.0}
    b = V.bilan_fantome_nba(S_)
    assert b['n'] == 1100 and b['z'] > 2 and b['verdict'].startswith('PUBLIABLE') and b['erreur_calibration_moyenne_pts'] <= 3
    c = V.bilan_fantome_nba({k: v for k, v in S_.items() if k.isdigit() and int(k) < 600})
    assert c['n'] == 500 and c['verdict'] == 'en cours (500/1000 matchs)'
    assert V.bilan_fantome_nba({})['n'] == 0 and V.bilan_fantome_nba(S_, 'p_vivant_absences')['n'] == 0


def test_etapes_du_developpement_sur_donnees_fabriquees():
    M = fabrique(200)
    for m in M:
        m['saison'] = 2016
    bilan, cand, avec, etapes = S.developpement(M, journal=lambda *_: None)
    assert [e['etape'] for e in etapes] == list(range(1, 9)) and all(e['gardee'] for e in etapes[:3])
    assert cand['pente'][0] == 'vivante' and cand['etage1'] and cand['terrain_moteur'][0] == 'suivi'
    assert avec['absences'] == 'rapport' and cand['absences'] is None and bilan['n'] == 200
    assert S.avec_colonnes(V.reglages(), V.ELO, 615)['etage1'] == {'demi_vie': 615, 'colonnes': list(V.BASE + V.ELO)}


# ------------------------------------------------------------------------------------------------- le JSON produit
def test_json_produit():
    if not JSON.exists():
        return
    assert JSON.stat().st_size < 400_000
    texte = JSON.read_text(encoding='utf-8')
    for mot in (r'\bcotes?\b', r'march[ée]', r'\bparis?\b', r'bookmaker'):
        assert not re.search(mot, texte, re.I), mot
    d = json.loads(texte)
    assert d['paquet'] == 797 and d['juge'] and d['reglages_du_module_conformes_au_developpement']
    assert d['regle'].startswith('RÈGLE') and 'SECOND REGARD' in d['regle'] and d['journal'].startswith('JOURNAL')
    dev = d['developpement']
    assert dev['saisons_mesurees'] == [2016, 2017, 2018, 2019, 2020] and len(dev['etapes']) == 8
    assert json.dumps(dev['reglages_candidat'], sort_keys=True) == S.cle(V.REGLAGES)
    assert json.dumps(dev['reglages_avec_absences'], sort_keys=True) == S.cle(V.REGLAGES_AVEC_ABSENCES)
    j, v = d['juge'], d['verdict']
    assert j['vivant']['n'] >= 1000 and v['second_regard'] is True
    for nom, bloc in (('vivant', v['J1_vivant']), ('vivant_absences', v['J1_vivant_absences'])):
        m, g = j[nom], j[f'gain_{nom}_sur_elo']
        attendu = bool(g['z'] > 3 and m['calibre'])
        assert bloc.get('retenu', bloc.get('remplit_J1')) == attendu
        pire = max(abs(t['annonce'] - t['reel']) for t in m['calibration'] if t['n'] >= 200)
        assert m['calibre'] == (pire <= 3.0 + 1e-9) or abs(pire - 3.0) < 0.15       # arrondis des tranches
    assert v['J2_absences']['retenu'] == bool(v['J2_absences']['z'] > 3 and v['J1_vivant_absences']['remplit_J1'])
    assert v['modele_retenu'] == ('vivant_absences' if v['J2_absences']['retenu'] else ('vivant' if v['J1_vivant']['retenu'] else None))
    assert len(d['familles']) == 8 and all(f['confirmee'] == (f['juge']['z'] > 3) for f in d['familles'])
    assert abs(j['fige_795']['log_loss'] - 0.62003) < 1e-4 and abs(j['elo']['log_loss'] - 0.62644) < 1e-4   # le 795, retrouvé
    assert d['fantome']['matchs_minimum'] >= 1000 and d['fantome_rejoue_2026_27_info']['verdict'].startswith('information')
    assert d['info_2026_27_jamais_jugee']['vivant']['n'] < 1000


# ------------------------------------------------------------------------------------------------- 801
def test_garde_des_absences_et_elo_temoin_801():
    """801 : coefficients des absences tenus à 0 sous ABSENCES_MIN_RAPPORTS matchs avec rapport ; Elo témoin exposé.
    (Tests détaillés : tests/test_basket_nba_fantome_801.py.)"""
    assert V.ABSENCES_MIN_RAPPORTS == 200 and 'absences_min_rapports' not in V.REGLAGES_AVEC_ABSENCES
    M = fabrique(120)
    P, et = V.rejouer(M, None, V.REGLAGES_AVEC_ABSENCES)
    assert et['n_rapport'] == 0 and not V.absences_actives(et) and len(et['abs_pos']) == 3
    Q, et2 = V.rejouer(M, None, V.REGLAGES)
    assert et2['abs_pos'] == [] and np.allclose(P['p'], Q['p'])            # sans rapport : exactement le modèle vivant
    assert V.absences_actives(V.etat_initial(V.reglages(absences='oracle', etage1=V.REGLAGES_AVEC_ABSENCES['etage1'])))
    p, etat = V.elo_temoin(M)
    assert np.allclose(p, E.elo(M, 20, 60, 0.6)[0]) and set(etat) == {'notes', 'saison', 'H', 'r'}
    assert 0 < V.prevoir_elo(etat, dict(M[-1])) < 100

