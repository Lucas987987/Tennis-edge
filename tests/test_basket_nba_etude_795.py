"""795 : première étude NBA — tests rapides, hors réseau, sur des données fabriquées (et sur le JSON produit, s'il existe)."""
import json
import pathlib
import re
import sys

import numpy as np

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
import etude_nba as E  # noqa: E402

JSON = R / 'basket' / 'nba' / 'etude_nba.json'


def ligne(pid, nom, mn, pts, tit=0, fga=10, fta=4, oreb=1, to=2):
    # [id, nom, titulaire, min, pts, fgm, fga, tpm, tpa, ftm, fta, oreb, dreb, reb, ast, stl, blk, to, pf, pm]
    return [pid, nom, tit, mn, pts, pts // 2, fga, 0, 2, 0, fta, oreb, 3, oreb + 3, 2, 1, 0, to, 2, 0]


def match_brut(dom='BOS', ext='NY', pd=110, pe=100, date='2021-11-02T00:30Z', minutes=48, vide=False):
    def equipe(code, score):
        if vide:
            return [ligne(f'{code}{k}', f'Joueur {code}{"abcde"[k]}', 0, 0) for k in range(5)]
        return [ligne(f'{code}{k}', f'Joueur {code}{"abcde"[k]}', minutes, score // 5 + (score % 5 if k == 0 else 0)) for k in range(5)]
    return {'date': date, 'type': 'reguliere', 'dom': dom, 'ext': ext, 'pd': pd, 'pe': pe, 'prol': 0,
            'joueurs': {dom: equipe(dom, pd), ext: equipe(ext, pe)}, 'absents': {}, 'blesses': {}}


# ------------------------------------------------------------------------------------------------- règle et fichier
def test_regle_ecrite_avant_et_sans_mots_interdits():
    src = (R / 'basket' / 'nba' / 'etude_nba.py').read_text(encoding='utf-8')
    assert src.index('RÈGLE (écrite ici AVANT tout calcul') < src.index('import numpy')
    for mot in (r'\bcotes?\b', r'march[ée]', r'\bparis?\b', r'bookmaker'):
        assert not re.search(mot, src, re.I), mot
    assert E.APPRENTISSAGE == (2016, 2017, 2018, 2019) and E.VALIDATION == (2018, 2019) and E.A_PART == (2020,)
    assert E.JUGEMENT == (2021, 2022, 2023, 2024, 2025) and E.EN_COURS == 2026
    assert E.ABS_APPRENTISSAGE == (2021, 2022) and E.ABS_JUGEMENT == (2023, 2024, 2025)
    assert E.MIN_CAS == 1000 and E.SEUIL_Z == 3.0 and len(E.FRANCHISES) == 30
    assert set(E.NOMS_EQUIPES.values()) == set(E.FRANCHISES)
    assert E.NOMS_STATS[:5] == ('minutes', 'points', 'rebonds', 'passes', 't3_reussis')


# ------------------------------------------------------------------------------------------------- qualité
def test_preparer_match():
    m = E.preparer_match('1', match_brut(), 2021)
    assert m['exploitable'] and m['prol'] == 0 and m['jour'] == '2021-11-01' and m['heure_ny'] == 20 * 60 + 30
    assert abs(m['poss'] - (50 - 5 + 10 + 0.44 * 20)) < 1e-9 and not m['bulle']
    assert E.preparer_match('2', match_brut(dom='EAST', ext='WEST'), 2021) is None            # All-Star
    assert E.preparer_match('3', match_brut(minutes=53), 2021)['prol'] == 1                   # 265 minutes : une prolongation
    v = E.preparer_match('4', match_brut(vide=True), 2016)
    assert not v['exploitable'] and 'joueurs' not in v
    b = match_brut()
    b['joueurs']['BOS'][0][4] += 9                                                             # points des joueurs ≠ score
    assert not E.preparer_match('5', b, 2021)['exploitable']
    assert E.preparer_match('6', match_brut(date='2020-08-05T22:30Z'), 2019)['bulle']
    assert not E.preparer_match('7', match_brut(date='2020-03-05T00:30Z'), 2019)['bulle']
    assert E.new_york('2022-01-15T00:30Z').hour == 19 and E.new_york('2022-07-15T00:30Z').hour == 20


# ------------------------------------------------------------------------------------------------- outils
def test_mesures():
    p = np.array([0.15] * 300 + [0.85] * 300)
    y = np.array([1] * 45 + [0] * 255 + [1] * 255 + [0] * 45)
    cal, ok, pire = E.calibration(p, y)
    assert ok and pire == 0.0 and [c['n'] for c in cal] == [300, 300]
    y2 = y.copy()
    y2[:300] = [1] * 60 + [0] * 240                                                            # 20 % réels pour 15 % annoncés
    assert not E.calibration(p, y2)[1]
    assert E.calibration(p[:150], y2[:150])[1]                                                 # tranche trop petite : pas jugée
    g, e, z = E.gain_z([0.01, 0.03] * 50)
    assert abs(g - 0.02) < 1e-12 and z > 3
    d = np.array([1.0, 1.0, -1.0, -1.0] * 50)
    assert E.gain_grappes(d, np.arange(200) // 4)[1] < 1e-9                                    # chaque match se compense
    assert E.gain_grappes(d, np.arange(200) // 2)[1] > 0.05                                    # grappes : erreur type plus grande
    x = np.random.default_rng(0).normal(size=4000)
    yy = (np.random.default_rng(1).random(4000) < E.sig(0.7 * x)).astype(float)
    assert abs(E.pente_logistique(x, yy) - 0.7) < 0.1
    assert abs(E.pente_decalage(np.full(4000, 0.5), x, yy) - 0.7) < 0.1
    assert E.cle_nom('Luka Dončić') == 'luka doncic' and E.cle_nom('Derrick Jones Jr.') == 'derrick jones'
    assert E.cle_nom("De'Anthony Melton") == 'deanthony melton' and E.cle_nom('Jimmy Butler III') == 'jimmy butler'


# ------------------------------------------------------------------------------------------------- équipes
def saison_fabriquee(n=400, graine=0):
    rng = np.random.default_rng(graine)
    force = {c: f for c, f in zip(E.FRANCHISES[:6], (8, 4, 0, 0, -4, -8))}
    M = []
    for k in range(n):
        a, b = rng.choice(6, size=2, replace=False)
        h, e = E.FRANCHISES[a], E.FRANCHISES[b]
        ecart = force[h] - force[e] + 3 + rng.normal(0, 8)
        pd, pe = int(round(105 + ecart / 2)), int(round(105 - ecart / 2))
        if pd == pe:
            pd += 1
        jour = f'2021-{11 + k // 200:02d}-{1 + (k % 200) // 8:02d}'
        M.append(E.preparer_match(str(k), match_brut(h, e, pd, pe, date=f'{jour}T{(k % 8):02d}:10Z'), 2021))
    for m in M:
        m['veille_dom'] = m['veille_ext'] = 0
    return M, force


def test_elo_et_possessions_sans_regard_vers_l_avenir():
    M, force = saison_fabriquee()
    assert all(m is not None and m['exploitable'] for m in M)
    p, d = E.elo(M, 20, 60, 0.6)
    P = E.possessions(M, 0.05, 0.05, 0.65, ('fixe', 2.5))
    mu = E.ecart_attendu(P)
    vrai = np.array([force[m['dom']] - force[m['ext']] for m in M])
    assert np.corrcoef(d[200:], vrai[200:])[0, 1] > 0.7 and np.corrcoef(mu[200:], vrai[200:])[0, 1] > 0.7
    assert abs(p[0] - 1 / (1 + 10 ** (-60 / 400))) < 1e-12 and abs(P['eff_dom'][0] - P['eff_ext'][0] - 2.5) < 1e-9
    M2 = [dict(m) for m in M]
    M2[-1]['pd'], M2[-1]['pe'] = M2[-1]['pe'] + 40, M2[-1]['pd']                               # le dernier résultat change…
    p2, _ = E.elo(M2, 20, 60, 0.6)
    P2 = E.possessions(M2, 0.05, 0.05, 0.65, ('fixe', 2.5))
    assert np.allclose(p, p2) and np.allclose(mu, E.ecart_attendu(P2))                         # … aucune prévision ne bouge
    Mb = [dict(m, bulle=True) for m in M[:3]]
    assert E.elo(Mb, 20, 60, 0.6)[0][0] == 0.5 and E.possessions(Mb, 0.05, 0.05, 0.65, ('fixe', 2.5))['terrain'][0] == 0
    Mv = [dict(m) for m in M]
    Mv[5]['exploitable'] = False                                                               # feuille vide : le score sert quand même
    assert np.isfinite(E.ecart_attendu(E.possessions(Mv, 0.05, 0.05, 0.65, ('suivi', 0.005)))).all()
    t = E.total_temoin(M)
    assert t[0] == 205.0 and 190 < t[-1] < 230


# ------------------------------------------------------------------------------------------------- joueurs
def test_passe_joueurs_temoin_et_candidat():
    M, _ = saison_fabriquee(60)
    P = E.possessions(M, 0.05, 0.05, 0.65, ('fixe', 2.5))
    C = E.passe_joueurs(M, P)
    n = len(C['match'])
    assert n > 300 and C['y'].shape == (n, E.S) and len(C['nom']) == n
    k = int(np.nonzero(C['deja'] == 3)[0][0])                                                  # 4e match d'un joueur cette saison
    pid, i = C['pid'][k], int(C['match'][k])
    avant = [j for m in M[:i] for J in m['joueurs'].values() for j in J if j[0] == pid]
    assert len(avant) == 3 and abs(C['temoin'][k, 1] - np.mean([j[4] for j in avant])) < 1e-4  # moyenne des matchs d'AVANT
    assert abs(C['temoin'][k, 0] - 48) < 1e-4 and abs(C['minutes'][k, 0] - 48) < 1e-4
    reg = {'minutes': {'demi_vie': 4, 'melange': 0.75}}
    reg.update({s: {'demi_vie': 30, 'poids_ligue': 0, 'contexte': 'rien'} for s in E.NOMS_STATS[1:]})
    cand = E.previsions_joueurs(C, reg)
    assert np.allclose(cand[:, 0], 48, atol=1e-3) and np.isfinite(cand).all()
    assert abs(float((cand[:, 1] - C['temoin'][:, 1]).mean())) < 2.0                           # même ordre de grandeur


def test_fourchettes_et_tables():
    rng = np.random.default_rng(3)
    centre = rng.uniform(2, 25, 40000)
    y = rng.poisson(centre).astype(float)
    F = E.apprendre_fourchettes(centre[:20000], y[:20000])
    c = E.couverture(F, centre[20000:], y[20000:])
    assert c['bonne_80'] and 75 <= c['couverture_80'] <= 85 and 45 <= c['couverture_50'] <= 55
    assert len(F['bornes']) == 9 and len(F['quantiles']) == 10
    T = E.apprendre_table(centre[:20000], y[:20000])
    assert len(T['centres']) == 20
    p = E.proba_au_moins(T, np.array([10.0, 10.0, 10.0, 10.0]), np.array([0, 5, 10, 500]))
    assert p[0] == 1.0 and p[3] == 0.0 and p[1] > p[2] and 0.45 < p[2] < 0.65
    j = E.juger_table(T, centre[20000:], y[20000:], False)
    assert j['calibree'] and j['questions'] > 100000
    faux = E.juger_table(T, centre[20000:], y[20000:] + 2, False)                              # réel décalé : pas calibrée
    assert not faux['calibree']


# ------------------------------------------------------------------------------------------------- rapports de blessures
ANCIEN = """Injury Report: 12/04/25 05:30 PM
Game Date Game Time Matchup Team Player Name Current Status Reason
12/04/2025 07:00 (ET) WAS@PHI Washington Wizards NOT YET SUBMITTED
Philadelphia 76ers Embiid, Joel Out Injury/Illness - Left Knee; Injury
Recovery
McCain, Jared Available Injury/Illness - Right Thumb; Surgery
08:00 (ET) MIN@NOP Minnesota Timberwolves Freeman, Enrique Available Injury/Illness - Face; Face Mask
Zikarsky, Rocco Out G League - Two-Way
New Orleans Pelicans Jones Jr., Derrick Questionable Injury/Illness - Right Knee; Sprain
Page 2 of 9
Holiday, Jrue Out Rest
12/05/2025 07:30 (ET) LAL@BOS Los Angeles Lakers James, LeBron Probable Injury/Illness - Left Foot; Soreness
Jones Garcia, David Doubtful Injury/Illness - Illness"""


def test_lire_rapport_deux_formes():
    connus = {'david jones garcia', 'joel embiid'}
    a = E.lire_rapport(ANCIEN, connus)
    b = E.lire_rapport('\n'.join(ANCIEN.split()), connus)                                      # depuis mai 2023 : un mot par ligne
    assert a == b
    assert a['heure'] == 17 * 60 + 30 and a['non_transmis'] == [['2025-12-04', 'WSH']]
    L = a['lignes']
    assert len(L) == 8
    assert L[0] == ['2025-12-04', 'PHI', 'Joel Embiid', 'joel embiid', 'Out', 'Injury/Illness - Left Knee; Injury Recovery']
    assert L[1][2:5] == ['Jared McCain', 'jared mccain', 'Available']
    assert L[2][1:5] == ['MIN', 'Enrique Freeman', 'enrique freeman', 'Available']
    assert L[3][2:] == ['Rocco Zikarsky', 'rocco zikarsky', 'Out', 'G League - Two-Way']
    assert L[4][1:5] == ['NO', 'Derrick Jones Jr.', 'derrick jones', 'Questionable']
    assert L[5][1:] == ['NO', 'Jrue Holiday', 'jrue holiday', 'Out', 'Rest']                   # l'en-tête de page est sauté
    assert L[6][:5] == ['2025-12-05', 'LAL', 'LeBron James', 'lebron james', 'Probable']
    assert L[7][2:5] == ['David Jones Garcia', 'david jones garcia', 'Doubtful']               # nom de famille en deux mots
    assert L[6][5] == 'Injury/Illness - Left Foot; Soreness'
    assert E.lire_rapport('') == {'heure': None, 'lignes': [], 'non_transmis': []}


def test_passe_absences_minutes_perdues():
    brut = []
    for k in range(12):
        m = match_brut('BOS', 'NY', 110, 100, date=f'2021-11-{2 + 2 * k:02d}T00:30Z')
        if k == 11:
            m['joueurs']['BOS'] = m['joueurs']['BOS'][1:]                                      # « Joueur BOSa » ne joue pas le dernier
            m['joueurs']['BOS'][0][4] += 110 - sum(j[4] for j in m['joueurs']['BOS'])
            for j in m['joueurs']['BOS']:
                j[3] = 60
        brut.append(m)
    M = [E.preparer_match(str(k), m, 2021) for k, m in enumerate(brut)]
    assert all(m['exploitable'] for m in M)
    jour = M[-1]['jour']
    R_ = {jour: {'heure': 17 * 60 + 30, 'non_transmis': [],
                 'lignes': [[jour, 'BOS', 'Joueur BOSa', E.cle_nom('Joueur BOSa'), 'Out', 'Injury/Illness - Knee'],
                            [jour, 'NY', 'Joueur NYb', E.cle_nom('Joueur NYb'), 'Probable', 'Injury/Illness - Toe']]}}
    C = {'match': np.array([11, 11], dtype=np.int32), 'camp': np.array([0, 1], dtype=np.int8)}
    annonces, matchs, equipes, bilan = E.passe_absences(M, R_, C, None, None)
    assert bilan['matchs'] == 12 and bilan['matchs_utilisables'] == 1 and bilan['sans_rapport_lisible'] == 11
    assert matchs[0][:2] == (11, 2021) and abs(matchs[0][2] - 48) < 1e-9 and matchs[0][3] == 0.0    # 48 minutes de moyenne, annoncé Out
    par_statut = {a[1]: a for a in annonces if a[1] in E.STATUTS}
    assert par_statut['Out'][2] == 1 and par_statut['Probable'][2] == 0                        # n'a pas joué / a joué
    assert sum(1 for a in annonces if a[1] == 'non_cite_rotation') == 8 and abs(equipes[0][2] - 48) < 1e-9
    tot = dict(R_[jour], heure=21 * 60)                                                        # rapport APRÈS le coup d'envoi : écarté
    assert E.passe_absences(M, {jour: tot}, C, None, None)[3].get('commence_avant_le_rapport') == 1


# ------------------------------------------------------------------------------------------------- le JSON produit
def test_json_produit():
    if not JSON.exists():
        return
    brut = JSON.read_text(encoding='utf-8')
    assert len(brut.encode('utf-8')) < 400 * 1024
    for mot in (r'\bcotes?\b', r'march[ée]', r'\bparis?\b', r'bookmaker'):
        assert not re.search(mot, brut, re.I), mot
    d = json.loads(brut)
    assert d['paquet'] == 795 and d['juge'] is True and d['regle'].startswith('RÈGLE')
    assert d['decoupage']['jugement'] == [2021, 2022, 2023, 2024, 2025] and d['decoupage']['en_cours_jamais_jugee'] == 2026
    e = d['equipes']
    v, j = e['verdict'], e['juge']
    assert v['retenu'] == (v['n'] >= 1000 and j['gain_sur_elo']['z'] > 3 and j['candidat']['calibre'])
    assert j['candidat']['calibre'] == all(abs(c['annonce'] - c['reel']) <= 3.0 for c in j['candidat']['calibration'] if c['n'] >= 200)
    assert sum(c['n'] for c in j['candidat']['calibration']) == j['candidat']['n'] >= 1000
    assert j['candidat']['log_loss'] < j['elo']['log_loss'] < j['terrain_seul']['log_loss']
    assert set(d['joueurs']['stats']) == set(E.NOMS_STATS)
    for nom, s in d['joueurs']['stats'].items():
        g = s['juge']
        assert g['retenu'] == (g['n'] >= 1000 and g['gain_pct'] >= 2.0 and g['z'] > 3), nom
        assert s['centre_a_afficher'] == ('candidat' if g['retenu'] else 'temoin')
        for c in ('temoin', 'candidat'):
            f = s['fourchettes_jugees'][c]
            assert f['bonne_80'] == (75 <= f['couverture_80'] <= 85) and f['bonne_50'] == (45 <= f['couverture_50'] <= 55)
            assert len(s['fourchettes'][c]['quantiles']) == 10 and s['tables_jugees'][c]['questions'] >= 1000
    a = d['absences']
    assert a['equipes']['juge']['retenu'] == (a['equipes']['juge']['n'] >= 1000 and a['equipes']['juge']['z'] > 3)
    c = a['coequipiers']['juge']
    assert c['retenu'] == (c['n'] >= 1000 and c['gain_pct'] >= 2.0 and c['z'] > 3)
    assert a['qui_ne_joue_pas']['Out']['juge']['ne_joue_pas_pct'] > 95
    assert all(q.get('champ_prol_renseigne', 0) == 0 for q in d['qualite'].values())          # constat : « prol » jamais rempli
    assert len(d['exemples_2026_27_non_juges']) >= 1 and '2026' not in d['equipes'].get('juge_par_saison_info', {})
