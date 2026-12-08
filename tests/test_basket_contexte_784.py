"""784 : contexte des matchs au basket (statut des clubs, écart attendu, calendrier, enjeu, domicile), descriptif puis
test jugé une fois — règle écrite avant. Sans réseau ; ni yaml, ni Pillow, ni scikit-learn."""
import datetime as dt
import gzip
import json
import math
import pathlib
import random
import re
import sys

import numpy as np
import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import etude_contexte as C  # noqa: E402

SRC = (R / 'basket/etude_contexte.py').read_text(encoding='utf-8')
SORTIE = R / 'basket/etude_contexte.json'


# ------------------------------------------------------------------------------------------------- la règle
def test_regle_ecrite_en_tete_avant_tout_calcul():
    tete = SRC[:SRC.index('import collections')]
    for mot in ('AVANT tout calcul', 'elle ne bouge plus', 'UNE SEULE FOIS', '2020-21 + 2021-22 → 2025-26',
                'plus de 3 erreurs types', 'au moins 1 000 matchs', 'on ne baisse pas le seuil', 'gain de log loss ≥ 0,001',
                '≥ 0,5 %', 'AU PLUS LES 3 familles', 'sans fuite du futur', 'TOUJOURS séparées', 'Aucune cote',
                'tiers du haut', 'serré < 3', 'long ≥ 2 000 km', 'K = 500 ou 2 000', 'AUCUNE grille',
                'déjà été jugés au 749', 'RIEN n\'est retenu'):
        assert mot in tete, mot


def test_constantes_conformes_a_la_regle():
    assert C.APPRENDRE == (2008, 2019) and C.SOUS_APPRENDRE == (2008, 2014) and C.VALIDATION == (2015, 2019)
    assert C.JUGER == (2020, 2025) and C.COMMUN_EQUIPE == (24, 0.5, 5, 0.02, 1.2) and C.MINUTES_748 == (5, 20)
    assert C.SEUIL_N == 1000 and C.SEUIL_ET == 3 and C.SEUIL_GAIN_EQUIPE == 0.001 and C.SEUIL_GAIN_MINUTES == 0.5
    assert C.MAX_FAMILLES == 3 and len(C.FAMILLES) == 9 and C.K_TRANCHES == (500, 2000)
    assert C.GRILLE_A[0] == -0.15 and C.GRILLE_A[-1] == 0.15 and len(C.GRILLE_A) == 61 and 0.0 in C.GRILLE_A
    assert C.TRANCHES == (3.0, 6.0, 10.0) and C.VOYAGE_LONG == 2000.0 and C.MIN_CASE == 30


def test_aucune_dependance_interdite_et_rien_de_branche():
    for src in (SRC, pathlib.Path(__file__).read_text(encoding='utf-8')):
        imports = re.findall(r'^\s*(?:import|from)\s+([\w.]+)', src, flags=re.M)
        assert not {i.split('.')[0] for i in imports} & {'yaml', 'PIL', 'sklearn', 'requests', 'urllib'}
    # 786 : la page lit les repères DESCRIPTIFS de etude_contexte.json ; aucune prévision n'en dépend
    prev = (R / 'basket/previsions.py').read_text(encoding='utf-8')
    assert 'import etude_contexte' not in prev and 'etude_contexte as' not in prev
    hors = prev[:prev.index('def reperes_contexte(')] + prev[prev.index('def fiabilite('):]
    assert 'etude_contexte' not in hors
    assert not re.search(r'bookmaker|marché', SRC, flags=re.I)


# ------------------------------------------------------------------------------------------------- fonctions pures
def test_pays_derby_distance():
    assert C.pays('MAD') == 'ES' and C.pays('CAN') == 'IC' and C.pays('???') is None
    assert C.derby('MAD', 'BAR') and C.derby('CAN', 'MAD') and not C.derby('MAD', 'OLY') and not C.derby('MAD', '???')
    assert C.distance_km('MAD', 'BAR') == 0.0 and C.distance_km('MAD', '???') is None
    assert 2200 < C.distance_km('MAD', 'OLY') < 2500 and 1700 < C.distance_km('CAN', 'MAD') < 1900
    assert C.distance_km('MAD', 'TEL') == pytest.approx(C.distance_km('TEL', 'MAD')) and C.distance_km('MAD', 'TEL') > C.VOYAGE_LONG
    codes = [c for v in C.PAYS.values() for c in v.split()]
    assert len(codes) == len(set(codes)) == 176 and set(C.PAYS) == set(C.POINT)


def test_tranches_et_rang():
    assert [C.tranche_ecart(e) for e in (0, -2.9, 3, -5.99, 6, 9.9, -10, 25)] == [0, 0, 1, 1, 2, 2, 3, 3]
    assert [C.tranche_finale(e) for e in (1, -5, 6, 10, -11, 15, 16, 20, -21)] == [0, 0, 1, 1, 2, 2, 3, 3, 4]
    assert C.rang_rotation(30) == 'cle' and C.rang_rotation(15) == 'rotation' and C.rang_rotation(5) == 'banc'
    assert len(C.NOMS_TRANCHES) == 4 and len(C.NOMS_FINALES) == 5


def test_statuts_par_tiers():
    s = C.statuts({'A': 90, 'B': 80, 'C': 50, 'D': 40, 'E': 10, 'F': 0})
    assert s == {'A': 'gros', 'B': 'gros', 'C': 'moyen', 'D': 'moyen', 'E': 'petit', 'F': 'petit'}
    s = C.statuts({'A': 5, 'B': 0, 'C': 0, 'D': 0})                    # une note nulle n'est jamais « gros » ni « moyen »
    assert s == {'A': 'gros', 'B': 'petit', 'C': 'petit', 'D': 'petit'}
    s = C.statuts({k: 10 - i for i, k in enumerate('ABCDEFG')})        # 7 clubs : 3 / 1 / 3
    assert list(s.values()).count('gros') == 3 and list(s.values()).count('petit') == 3


def test_statuts_saison_ne_regarde_que_les_5_saisons_d_avant():
    vic = {('E', 2012, 'A'): 20, ('E', 2013, 'A'): 20, ('E', 2014, 'B'): 5, ('E', 2015, 'C'): 99, ('E', 2008, 'C'): 99,
           ('U', 2014, 'C'): 30, ('E', 2014, 'D'): 12}
    s = C.statuts_saison(vic, {'A', 'B', 'C', 'D', 'X', 'Y'}, 'E', 2015)
    assert s['A'] == 'gros' and s['D'] == 'gros' and s['B'] == 'moyen' and s['C'] == 'petit' and s['X'] == 'petit'
    s = C.statuts_saison(vic, {'A', 'B', 'C', 'D', 'X', 'Y'}, 'U', 2015)   # EuroCup : 2 × EuroLeague + EuroCup
    assert s['A'] == 'gros' and s['C'] == 'gros' and s['D'] == 'moyen'
    assert C.statuts_saison(vic, {'A'}, 'E', 2009) is None                # moins de 3 saisons d'historique


def test_proba_ajustee():
    assert C.ajuster_proba(0.6, 0, 0.3) == 0.6 and C.ajuster_proba(0.6, 1, 0) == 0.6
    q = C.ajuster_proba(0.6, 1, 0.2)
    assert math.log(q / (1 - q)) == pytest.approx(math.log(0.6 / 0.4) + 0.2)
    assert C.ajuster_proba(0.6, -1, 0.2) < 0.6 < q
    assert 1 - C.ajuster_proba(0.6, 1, 0.2) == pytest.approx(C.ajuster_proba(0.4, -1, 0.2))   # symétrique


def test_facteurs_minutes():
    table = {('cle', True, 3): 0.95, ('banc', False, 3): 1.2}
    assert C.facteur_minutes_tranches(table, 'cle', True, 12.0) == 0.95
    assert C.facteur_minutes_tranches(table, 'cle', True, -12.0) == 0.95       # la tranche lit la valeur absolue
    assert C.facteur_minutes_tranches(table, 'cle', True, 2.0) == 1.0
    assert C.facteur_minutes_tranches(table, 'banc', False, None) == 1.0
    pentes = {('cle', True): -0.04, ('banc', False): 0.1}
    assert C.facteur_minutes_continu(pentes, 'cle', True, 10.0) == pytest.approx(0.96)
    assert C.facteur_minutes_continu(pentes, 'banc', False, -50.0) == pytest.approx(1.2)   # borné à 20 points
    assert C.facteur_minutes_continu(pentes, 'rotation', True, 10.0) == 1.0
    assert C.facteur_minutes_continu(pentes, 'cle', True, None) == 1.0


def test_mediane_ponderee_minimise_l_erreur_absolue():
    rng = np.random.default_rng(3)
    p = rng.uniform(5, 30, 400)
    y = p * rng.lognormal(0.05, 0.3, 400)
    f = C.mediane_ponderee(y / p, p)
    err = lambda g: float(np.abs(y - g * p).sum())  # noqa: E731
    assert err(f) <= min(err(f - 0.01), err(f + 0.01), err(1.0)) + 1e-9
    assert C.mediane_ponderee([], []) == 1.0


def test_coefficient_retrouve_un_effet_connu():
    rng = np.random.default_rng(5)
    n = 40000
    z = rng.normal(0.4, 0.8, n)
    x = rng.choice([-1.0, 0.0, 1.0], n)
    y = (rng.random(n) < 1 / (1 + np.exp(-(z + 0.3 * x)))).astype(float)
    assert C.coefficient(x, z, y) == pytest.approx(0.3, abs=0.04)
    assert C.coefficient(np.zeros(10), z[:10], y[:10]) == 0.0


def test_cle_entraineur():
    assert C.cle_entraineur('PASCUAL VIVES, XAVIER') == C.cle_entraineur('Pascual, Xavi') == 'PASCUAL'
    assert C.cle_entraineur('ITOUDIS DIMITRIOS') == C.cle_entraineur('ITOUDIS, DIMITROS')
    assert C.cle_entraineur('') is None and C.cle_entraineur(None) is None


def test_dans_fourchette_comme_previsions():
    Q = [[0.0, 10.0, -5.0, 10.0], [10.0, 20.0, -8.0, 8.0], [20.0, 44.0, -9.0, 5.0]]
    prevu = np.array([3.0, 10.0, 15.0, 30.0, 60.0])
    reel = np.array([0.0, 21.0, 6.9, 35.0, 52.0])
    assert list(C.dans_fourchette(Q, prevu, reel)) == [1.0, 0.0, 0.0, 1.0, 1.0]


def test_verdicts():
    ok = {'n': 1500, 'gain': 0.004, 'erreur_type': 0.001}
    assert C.verdict_equipe({'gain': 0.001}, ok)
    assert not C.verdict_equipe({'gain': -0.001}, ok)                              # sens contraire sur la validation
    assert not C.verdict_equipe({'gain': 0.001}, dict(ok, n=999))                  # moins de 1 000 matchs
    assert not C.verdict_equipe({'gain': 0.001}, dict(ok, erreur_type=0.002))      # moins de 3 erreurs types
    assert not C.verdict_equipe({'gain': 0.001}, dict(ok, gain=0.0009, erreur_type=0.0001))
    okm = {'n': 5000, 'gain_pct': 0.6, 'erreur_type_pct': 0.1}
    assert C.verdict_minutes({'gain_pct': 0.1}, okm)
    assert not C.verdict_minutes({'gain_pct': 0.1}, dict(okm, gain_pct=0.4))       # réel mais sous 0,5 %
    assert not C.verdict_minutes({'gain_pct': -0.1}, okm)
    assert not C.verdict_minutes({'gain_pct': 0.1}, dict(okm, erreur_type_pct=0.3))


def _X(n=6000, effet=0.4, graine=1):
    rng = np.random.default_rng(graine)
    z = rng.normal(0.3, 0.7, n)
    x = rng.choice([-1.0, 0.0, 1.0], n)
    y = (rng.random(n) < 1 / (1 + np.exp(-(z + effet * x)))).astype(float)
    X = {'z': z, 'y': y, 'comp': np.zeros(n), 'saison': np.repeat(np.arange(2008, 2020), n // 12).astype(float)}
    for f in C.FAMILLES:
        X[f] = np.zeros(n)
    X['statut'] = x
    X['derby'] = rng.choice([0.0, 1.0], n)                                         # sans effet
    return X


def test_choix_mecanique_des_familles_sur_la_validation():
    X = _X()
    val, choisies = C.choisir_familles(X, 'E')
    assert choisies[0] == 'statut' and len(choisies) <= C.MAX_FAMILLES
    assert val['statut']['gain'] > 0.002 and val['statut']['b'] == pytest.approx(0.4, abs=0.12)
    assert all(val[f]['gain'] > 0 for f in choisies)
    assert val['voyage']['b'] == 0.0 and 'voyage' not in choisies                  # famille sans aucun cas : jamais jugée
    g = C.gain_equipe(X, 'statut', 'E', C.SOUS_APPRENDRE, C.VALIDATION)
    assert g == val['statut'] and g['n'] == 2500 and g['matchs_touches'] <= g['n']
    assert C.gain_equipe(X, 'statut', 'U', C.SOUS_APPRENDRE, C.VALIDATION)['n'] == 0   # compétitions séparées


def _J(n=24000, graine=2):
    """Joueurs fictifs : le banc de l'outsider joue 30 % de plus que prévu quand l'écart attendu est ≥ 10."""
    rng = np.random.default_rng(graine)
    p = rng.uniform(4, 34, n)
    E = rng.normal(0, 7, n)
    rang = np.where(p >= 24, 0, np.where(p >= 12, 1, 2))
    y = p * rng.lognormal(0, 0.15, n)
    y = np.where((rang == 2) & (E <= -10), y * 1.3, y)
    return {'y': y, 'p': p, 'E': E, 'rang': rang, 'i': np.arange(n) // 20, 'comp': np.zeros(n),
            'saison': np.repeat(np.arange(2008, 2020), n // 12).astype(float)}


def test_minutes_tranches_et_continu_sur_un_effet_connu():
    J = _J()
    tout = np.ones(len(J['y']), dtype=bool)
    table = C.apprendre_tranches(J, tout, 500)
    assert 1.10 < table[('banc', False, 3)] < 1.3 and abs(table[('cle', True, 0)] - 1) < 0.03   # rétréci par n / (n + 500)
    assert set(k[0] for k in table) == set(C.RANGS) and len(table) == 24
    pentes = C.apprendre_continu(J, tout)
    assert pentes[('banc', False)] > 0.03 and abs(pentes[('cle', True)]) <= 0.02
    f = C.facteurs(J, 'tranches', table)
    g = C.gain_minutes(J, f, tout)
    assert g['n'] == len(J['y']) and g['gain_pct'] > 0 and g['eam_candidat'] < g['eam_actuelle']
    J['E'][:100] = np.nan                                                           # écart inconnu : facteur 1
    assert np.all(C.facteurs(J, 'continu', pentes)[:100] == 1.0)
    r = C.test_minutes_comp(J, 'E', juger=False)
    assert set(r) == {'tranches', 'continu'} and r['tranches']['K'] in C.K_TRANCHES and 'juge' not in r['tranches']


def test_outils_du_descriptif():
    assert C.moy([1.0] * 10) == [None, None, 10]                                    # moins de 30 cas : l'effectif seul
    m = C.moy(list(range(40)))
    assert m[0] == 19.5 and m[2] == 40 and m[1] == pytest.approx(np.std(range(40), ddof=1) / math.sqrt(40), abs=0.01)
    n = 200
    T = {'p': np.full(n, 0.6), 'gagne': np.r_[np.ones(140), np.zeros(60)], 'marge': np.full(n, 5.0), 'E': np.full(n, 3.0)}
    c = C.case_equipe(T, np.ones(n, dtype=bool))
    assert c['n'] == 200 and c['vic'] == 70.0 and c['ann'] == 60.0 and c['diff'] == 10.0 and c['ecart'] == 2.0
    assert c['diff_et'] == pytest.approx(100 * math.sqrt(0.7 * 0.3 / 200), abs=0.05)
    assert C.case_equipe(T, np.arange(n) < 10) == {'n': 10}
    J = {'i': np.repeat(np.arange(50), 4)}
    y, p = np.full(200, 11.0), np.full(200, 10.0)
    r = C.grappe(J, np.ones(200, dtype=bool), y, p)
    assert r[0] == 1.1 and r[1] == 0.0 and r[2] == 200


# ------------------------------------------------------------------------------------------------- bout en bout (fictif)
CLUBS = {'E': ['MAD', 'BAR', 'OLY', 'PAN', 'MIL', 'ASV'], 'U': ['PAM', 'JOV', 'ULM', 'VNC', 'LMG', 'BUD']}
CHAMPS = ('FieldGoalsMade2', 'FieldGoalsAttempted2', 'FieldGoalsMade3', 'FieldGoalsAttempted3', 'FreeThrowsMade',
          'FreeThrowsAttempted', 'OffensiveRebounds', 'DefensiveRebounds', 'TotalRebounds', 'Assistances', 'Steals',
          'Turnovers', 'BlocksFavour', 'BlocksAgainst', 'FoulsCommited', 'FoulsReceived', 'Valuation')


def _feuille(rng, dom, ext, pd, pe):
    stats, fin = [], []
    for code, pts in ((dom, pd), (ext, pe)):
        joueurs, reste = [], pts
        mins = [30, 28, 26, 24, 22, 18, 16, 14, 12, 10]
        for k in range(10):
            p = reste if k == 9 else min(reste, pts // 10 + rng.randint(-3, 3))
            reste -= p
            ligne = {'Player_ID': f'P{code}{k:02d}  ', 'IsStarter': 1 if k < 5 else 0, 'Team': code, 'Player': f'J{k}, {code}',
                     'Minutes': f'{mins[k]}:00', 'Points': p}
            ligne.update({c: 1 for c in CHAMPS})
            joueurs.append(ligne)
        tot = {'Minutes': '200:00', 'Points': pts, 'FieldGoalsMade2': 20, 'FieldGoalsAttempted2': 40, 'FieldGoalsMade3': 8,
               'FieldGoalsAttempted3': 24, 'FreeThrowsMade': pts - 64, 'FreeThrowsAttempted': 22, 'OffensiveRebounds': 10,
               'DefensiveRebounds': 24, 'TotalRebounds': 34, 'Assistances': 17, 'Steals': 6, 'Turnovers': 12,
               'BlocksFavour': 2, 'BlocksAgainst': 2, 'FoulsCommited': 20, 'FoulsReceived': 20, 'Valuation': 90}
        stats.append({'Team': code, 'Coach': f'COACH, {code}', 'PlayersStats': joueurs, 'totr': tot})
        fin.append({'Team': code, 'Quarter1': pts // 4, 'Quarter2': pts // 2, 'Quarter3': 3 * pts // 4, 'Quarter4': pts})
    return {'Attendance': '5000', 'Stats': stats, 'EndOfQuarter': fin,
            'ByQuarter': [{'Team': f['Team'], 'Quarter1': 20, 'Quarter2': 20, 'Quarter3': 20, 'Quarter4': 20} for f in fin]}


def _brut(dossier, dernier_score=None):
    """5 saisons fictives (2007 → 2011), 6 clubs par compétition, aller-retour ; MAD et PAM gagnent presque toujours."""
    rng = random.Random(7)
    force = {c: 8 - 3 * k for comp in CLUBS for k, c in enumerate(CLUBS[comp])}
    for comp, clubs in CLUBS.items():
        for saison in range(2007, 2012):
            res, feuilles, num = [], {}, 0
            jour = dt.date(saison, 10, 1)
            for a in clubs:
                for b in clubs:
                    if a == b:
                        continue
                    num += 1
                    jour += dt.timedelta(days=rng.choice((2, 5, 7)))
                    pd = 80 + force[a] + 3 + rng.randint(-9, 9)
                    pe = 80 + force[b] + rng.randint(-9, 9)
                    if pd == pe:
                        pd += 1
                    if dernier_score and saison == 2011 and comp == 'E' and num == 30:
                        pd, pe = dernier_score
                    res.append({'round': 'RS', 'gameday': str(num), 'date': jour.strftime('%b %d, %Y'), 'time': '20:30',
                                'gamenumber': str(num), 'group': 'Regular Season', 'hometeam': a, 'homecode': a,
                                'homescore': str(pd), 'awayteam': b, 'awaycode': b, 'awayscore': str(pe), 'played': 'true'})
                    feuilles[str(num)] = _feuille(rng, a, b, pd, pe)
            with gzip.open(dossier / f'{comp}{saison}.json.gz', 'wt', encoding='utf-8') as h:
                json.dump({'saison': f'{comp}{saison}', 'resultats': res, 'feuilles': feuilles}, h)


@pytest.fixture(scope='module')
def fictif(tmp_path_factory):
    d = tmp_path_factory.mktemp('brut')
    _brut(d)
    return d, C.preparer(str(d))


def test_preparer_bout_en_bout(fictif):
    _, (M, T, J, X, info) = fictif
    n = len(M)
    assert n == 2 * 5 * 30 and all(len(T[k]) == 2 * n for k in T) and len(X['z']) == n
    assert set(X) >= set(C.FAMILLES) and all(len(X[f]) == n for f in C.FAMILLES)
    # les deux lignes d'un match se répondent
    assert np.all(T['gagne'][0::2] + T['gagne'][1::2] == 1) and np.all(T['marge'][0::2] == -T['marge'][1::2])
    ok = ~np.isnan(T['p'][0::2])
    assert np.allclose(T['p'][0::2][ok] + T['p'][1::2][ok], 1) and np.allclose(T['E'][0::2][ok], -T['E'][1::2][ok])
    # statut : inconnu avant 2010-11, puis MAD gros en EuroLeague, PAM gros en EuroCup (compétitions séparées)
    assert info['statuts'][('E', 2009)] is None
    assert info['statuts'][('E', 2011)]['MAD'] == 'gros' and info['statuts'][('E', 2011)]['ASV'] == 'petit'
    assert info['statuts'][('U', 2011)]['PAM'] == 'gros' and 'MAD' not in info['statuts'][('U', 2011)]
    assert np.all(np.isnan(T['statut'][T['saison'] < 2010]))
    # derby et voyage, titulaires, mi-temps, repos
    i = next(k for k, m in enumerate(M) if m['comp'] == 'E' and m['dom'] == 'MAD' and m['ext'] == 'BAR')
    assert T['derby'][2 * i] == 1 and T['km'][2 * i] == 0 and X['derby'][i] == 1 and X['voyage'][i] == 0
    i = next(k for k, m in enumerate(M) if m['comp'] == 'E' and m['dom'] == 'MAD' and m['ext'] == 'OLY')
    assert T['derby'][2 * i] == 0 and T['km'][2 * i] > 2000 and X['voyage'][i] == 1
    assert np.nanmax(T['tit']) == pytest.approx(130.0) and np.nanmax(np.abs(T['dtit'][~np.isnan(T['dtit'])])) < 1e-9
    assert np.all(np.isnan(T['repos'][T['premier'] == 1])) and np.nanmin(T['repos']) >= 0
    assert set(np.unique(T['enj'])) <= {0.0, 1.0, 2.0, 3.0}
    # joueurs : chaque ligne renvoie à sa bonne équipe-match, écart attendu vu de son équipe
    assert len(J['y']) > 1000 and np.all(J['k'] // 2 == J['i']) and set(np.unique(J['rang'])) <= {0, 1, 2}
    assert np.all((J['tit'] == 1) | (J['tit'] == 0))
    a = int(np.nonzero(~np.isnan(J['E']))[0][-1])
    assert J['E'][a] == T['E'][J['k'][a]]
    # familles : antisymétrie du statut et de la revanche, bornes du repos
    assert set(np.unique(X['statut'])) <= {-2.0, -1.0, 0.0, 1.0, 2.0} and set(np.unique(X['revanche'])) <= {-1.0, 0.0, 1.0}
    assert X['repos'].min() >= -6 and X['repos'].max() <= 6


def test_aucune_fuite_du_futur(fictif, tmp_path):
    """Changer le score du DERNIER match d'EuroLeague ne change rien de ce qui est connu avant lui ni avant les autres."""
    _, (M, T, J, X, _) = fictif
    _brut(tmp_path, dernier_score=(140, 60))
    M2, T2, J2, X2, _ = C.preparer(str(tmp_path))
    i = max(k for k, m in enumerate(M) if m['comp'] == 'E')
    assert (M2[i]['pd'], M2[i]['pe']) == (140, 60) and (M[i]['pd'], M[i]['pe']) != (140, 60)
    avant = ('p', 'E', 'statut', 'statut_adv', 'repos', 'serie', 'enj', 'rev', 'forme', 'terrain', 'marge_prec', 'derby', 'km')
    for k in avant:
        assert np.array_equal(T[k], T2[k], equal_nan=True), k
    for f in C.FAMILLES + ('z',):
        assert np.array_equal(X[f], X2[f], equal_nan=True), f
    assert np.array_equal(J['p'], J2['p']) and np.array_equal(J['E'], J2['E'], equal_nan=True)
    assert T2['marge'][2 * i] == 80 and T['marge'][2 * i] != 80                      # seul le constaté a changé


def test_descriptif_et_programme_sans_jugement(fictif, capsys):
    d, (M, T, J, X, info) = fictif
    Q = {'dans_min': np.ones(len(J['y'])), 'dans_pts': np.ones(len(J['y']))}
    tout_T, tout_J = np.ones(len(T['p']), dtype=bool), np.ones(len(J['y']), dtype=bool)
    desc = C.descriptif(T, J, Q, 'E', tout_T, tout_J)
    assert list(desc) == ['1_statut_des_clubs', '2_ecart_attendu_et_scenario', '3_calendrier_et_fatigue', '4_enjeu',
                          '5_domicile', '6_autres_angles']
    assert desc['5_domicile']['ensemble']['n'] > 100 and desc['5_domicile']['ensemble']['vic'] > 50
    assert set(desc['2_ecart_attendu_et_scenario']['fiabilite_du_pourcentage_selon_ecart_attendu']) == set(C.NOMS_TRANCHES)
    leger = C.descriptif(T, J, Q, 'E', tout_T, tout_J, detail_joueurs=False)
    assert 'garbage_time_selon_ecart_final_constate' not in leger['2_ecart_attendu_et_scenario']
    dl = C.domicile_long(T, 'E', 2011, info['codes'], {})
    assert '2008-09_a_2011-12' in dl['par_periode'] and '2020-21_huis_clos' not in dl['par_periode']
    sortie = pathlib.Path(d) / 'ne_doit_pas_exister.json'
    A, B = C.main(['x', str(d), str(sortie), '--sans-jugement'])
    assert not sortie.exists()                                                      # --sans-jugement n'écrit rien
    assert set(A) == set(B) == {'E', 'U'} and list(A['E'])[0] == 'apprentissage_2008-09_a_2019-20'
    assert 'recent_2021-22_a_2025-26' not in A['E'] and B['E']['equipes']['jugements'] == {}
    assert 'juge' not in B['E']['minutes']['tranches']


# ------------------------------------------------------------------------------------------------- la sortie
@pytest.fixture(scope='module')
def rap():
    return json.loads(SORTIE.read_text(encoding='utf-8'))


def test_sortie_petite_et_complete(rap):
    assert SORTIE.stat().st_size < 260_000
    assert rap['paquet'] == 784 and set(rap['descriptif']) == set(rap['test']) == {'EuroLeague', 'EuroCup'}
    assert rap['donnees']['matchs'] > 9000 and rap['donnees']['lignes_joueurs'] > 150000
    for cle in ('regle', 'lecture', 'limites', 'notes'):
        assert rap[cle]
    assert not re.search(r'\bcotes?\b', json.dumps(rap['descriptif'], ensure_ascii=False))
    for c in ('EuroLeague', 'EuroCup'):
        A = rap['descriptif'][c]
        assert set(A) == {'apprentissage_2008-09_a_2019-20', 'recent_2021-22_a_2025-26', 'ensemble_hors_2020-21',
                          'domicile_dans_le_temps', 'statuts_2026-27', 'clubs_saisons_par_statut_2010-11_a_2025-26'}
        for lecture in list(A)[:3]:
            assert len(A[lecture]) == 6
        assert '2020-21_huis_clos' in A['domicile_dans_le_temps']['par_periode']
        assert set(A['statuts_2026-27']) == {'gros', 'moyen', 'petit'} and A['statuts_2026-27']['gros']
    assert 'Real Madrid' in rap['descriptif']['EuroLeague']['statuts_2026-27']['gros']


def _cases(o):
    if isinstance(o, dict):
        if 'n' in o and ('vic' in o or len(o) == 1 or 'titulaires_minutes_vs_habitude' in o):
            yield o
        for v in o.values():
            yield from _cases(v)


def test_aucune_case_de_moins_de_30_cas_ne_donne_un_chiffre(rap):
    vues = 0
    for c in _cases(rap['descriptif']):
        vues += 1
        if c['n'] < C.MIN_CASE:
            assert 'vic' not in c and 'diff' not in c
        else:
            assert c['diff'] == pytest.approx(c['vic'] - c['ann'], abs=0.02) and c['diff_et'] > 0

    def listes(o):
        if isinstance(o, list) and len(o) == 3 and isinstance(o[2], int) and not isinstance(o[0], (list, dict, str)):
            yield o
        elif isinstance(o, dict):
            for v in o.values():
                yield from listes(v)
    for v in listes(rap['descriptif']):
        assert (v[0] is None) == (v[2] < C.MIN_CASE), v
    assert vues > 500


def test_constats_principaux(rap):
    e = rap['descriptif']['EuroLeague']['ensemble_hors_2020-21']
    u = rap['descriptif']['EuroCup']['ensemble_hors_2020-21']
    gp = e['1_statut_des_clubs']['gros_contre_petit_tous_lieux']
    assert gp['n'] > 900 and gp['diff'] > 3 * gp['diff_et']                         # EuroLeague : le gros fait mieux qu'annoncé
    gu = u['1_statut_des_clubs']['gros_contre_petit_tous_lieux']
    assert abs(gu['diff']) < 2 * gu['diff_et']                                      # EuroCup : rien de tel
    for d in (e, u):
        gt = d['2_ecart_attendu_et_scenario']['garbage_time_selon_ecart_final_constate']
        for cote in ('vainqueur', 'perdant'):
            large, serre = gt[f'ecart_final_21_et_plus/{cote}'], gt[f'ecart_final_1_a_5/{cote}']
            assert large['cle']['minutes_reel_sur_prevu'][0] < 0.92 < 0.98 < serre['cle']['minutes_reel_sur_prevu'][0]
            assert large['banc']['minutes_reel_sur_prevu'][0] > 1.25
            assert large['equipe']['titulaires_minutes_vs_habitude'][0] < -4
        sj = d['2_ecart_attendu_et_scenario']['stats_joueurs_selon_ecart_attendu']
        fav = sj['desequilibre_10_et_plus/favori/cle']['minutes_reel_sur_prevu']
        ser = sj['serre_moins_de_3/favori/cle']['minutes_reel_sur_prevu']
        assert fav[0] < ser[0] - 3 * math.hypot(fav[1], ser[1])                     # visible AVANT le match
        cal = d['2_ecart_attendu_et_scenario']['fiabilite_du_pourcentage_selon_ecart_attendu']
        assert cal['serre_moins_de_3']['log_loss'] > 0.66 > 0.4 > cal['desequilibre_10_et_plus']['log_loss']
    dom = e['5_domicile']['ensemble']
    assert dom['diff'] > 3 * dom['diff_et']                                         # EuroLeague : domicile sous-annoncé
    hc = rap['descriptif']['EuroLeague']['domicile_dans_le_temps']['par_periode']['2020-21_huis_clos']
    assert hc['vic'] < 60 < dom['vic']


def test_verdicts_conformes_a_la_regle(rap):
    retenus = []
    for c in ('EuroLeague', 'EuroCup'):
        t = rap['test'][c]
        eq = t['equipes']
        assert set(eq['validation_des_9_familles']) == set(C.FAMILLES)
        val = {f: v.get('gain', -9) for f, v in eq['validation_des_9_familles'].items()}
        attendu = [f for f in sorted(C.FAMILLES, key=lambda f: (-val[f], C.FAMILLES.index(f))) if val[f] > 0][:C.MAX_FAMILLES]
        assert eq['familles_jugees'] == attendu and list(eq['jugements']) == attendu and len(attendu) <= 3
        for f, o in eq['jugements'].items():
            assert o['juge']['n'] >= C.SEUIL_N and o['retenu'] == C.verdict_equipe(o['validation'], o['juge'])
            assert set(o['pour_information']) == {'2020-21_seule', '2021-22_a_2025-26'}
            if o['retenu']:
                retenus.append(f'{c} : {f}')
        assert set(t['minutes']) == {'tranches', 'continu'}
        for f, o in t['minutes'].items():
            assert o['juge']['n'] >= 20000 and o['retenu'] == C.verdict_minutes(o['validation'], o['juge'])
            assert o['modele'] and all(0.5 < 1 + v < 2.5 or 0.5 < v < 1.5 for v in o['modele'].values())
            if o['retenu']:
                retenus.append(f'{c} : minutes {f}')
    assert rap['retenus'] == retenus == []                                          # rien ne passe la règle
    assert rap['test']['EuroLeague']['equipes']['familles_jugees'] == ['statut', 'desequilibre', 'terrain']
    assert rap['test']['EuroLeague']['equipes']['jugements']['statut']['juge']['gain'] < 0
    assert rap['test']['EuroCup']['equipes']['familles_jugees'] == ['voyage', 'revanche']
    m = rap['test']['EuroLeague']['minutes']['tranches']['juge']
    assert 0 < m['gain_pct'] < C.SEUIL_GAIN_MINUTES and m['gain_pct'] > 3 * m['erreur_type_pct']   # réel mais minuscule
