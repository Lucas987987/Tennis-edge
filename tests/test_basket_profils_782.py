"""782 : profils de joueurs et d'équipes, carte des effets d'appariement, test jugé une fois — règle écrite avant.
Sans réseau ; ni yaml, ni Pillow, ni scikit-learn (l'étude n'en dépend pas non plus : k-moyennes maison, en numpy)."""
import datetime as dt
import json
import pathlib
import re
import sys

import numpy as np
import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import etude_possessions as EP  # noqa: E402
import etude_joueurs as EJ  # noqa: E402
import etude_profils as P  # noqa: E402

SRC = (R / 'basket/etude_profils.py').read_text(encoding='utf-8')
SORTIE = R / 'basket/etude_profils.json'


# ------------------------------------------------------------------------------------------------- la règle
def test_regle_ecrite_en_tete_avant_tout_calcul():
    tete = SRC[:SRC.index('import datetime')]
    for mot in ('AVANT tout calcul', 'elle ne bouge plus', 'UNE SEULE FOIS', '2020-21 + 2021-22 → 2025-26',
                'plus de 3 erreurs types', 'au moins 1 000 matchs', 'on ne baisse pas le seuil', 'gain ≥ 2 %',
                'EFFET RÉEL MAIS PETIT', 'Sans fuite du futur', 'stabilité + silhouette', 'K = 500, 2 000 ou 8 000',
                'K = 50, 200 ou 800', '100, 1 000 ou 10 000', 'Aucune cote', 'jamais par la raquette', '79–82 %'):
        assert mot in tete, mot


def test_constantes_conformes_a_la_regle():
    assert P.APPRENDRE == (2008, 2019) and P.SOUS_APPRENDRE == (2008, 2014) and P.VALIDATION == (2015, 2019)
    assert P.JUGER == (2020, 2025) and P.COMMUN_EQUIPE == (24, 0.5, 5, 0.02, 1.2)
    assert P.K_JOUEURS == (5, 6, 7, 8, 9, 10) and P.K_EQUIPES == (3, 4, 5, 6)
    assert P.K_J == (500, 2000, 8000) and P.K_E == (50, 200, 800) and P.RIDGE_E == (100, 1000, 10000)
    assert P.SEUIL_N == 1000 and P.SEUIL_ET == 3 and P.SEUIL_GAIN_EQUIPE == 0.001 and P.SEUIL_GAIN_JOUEUR == 2.0
    assert len(P.CONFIGS_J) == 6 and len(P.CONFIGS_E) == 6
    assert len(P.CAR_J) == 18 and len(P.CAR_OFF) == 8 and len(P.CAR_DEF) == 6


def test_aucune_dependance_interdite_et_rien_de_branche():
    for src in (SRC, pathlib.Path(__file__).read_text(encoding='utf-8')):
        imports = re.findall(r'^\s*(?:import|from)\s+([\w.]+)', src, flags=re.M)
        assert not {i.split('.')[0] for i in imports} & {'yaml', 'PIL', 'sklearn', 'requests', 'urllib'}
    # 785 : le profil est AFFICHÉ (fiche joueur) ; il n'entre dans aucune prévision
    prev = (R / 'basket/previsions.py').read_text(encoding='utf-8')
    hors = prev[:prev.index('def profils_joueurs(')] + prev[prev.index('def fiabilite('):]
    assert 'etude_profils' not in hors.replace("PRO = profils_joueurs(M, saison)", '')
    assert not re.search(r'bookmaker|marché', SRC, flags=re.I)


# ------------------------------------------------------------------------------------------------- caractéristiques
def _ligne(mn=20.0, pts=10, m2=2, a2=4, m3=1, a3=3, lfm=3, lfa=4, ro=1, rd=3, pas=2, inter=1, per=2, ctr=0, fau=2, fpr=3):
    return np.array([mn, pts, m2, a2, m3, a3, lfm, lfa, ro, rd, ro + rd, pas, inter, per, ctr, fau, fpr, 9.0])


def test_caracteristiques_joueur():
    v = _ligne()
    acc = np.concatenate([[2 * v[0], 2.0], 2 * v[1:], [2 * 28.0]])        # 2 matchs identiques ; 28 tirs d'équipe à sa portée
    c = dict(zip(P.CAR_J, P.caracteristiques_joueur(acc)))
    assert c['minutes_par_match'] == pytest.approx(20.0)
    assert c['points_40'] == pytest.approx(20.0)
    assert c['t3_tentes_40'] == pytest.approx(6.0) and c['passes_40'] == pytest.approx(4.0)
    assert c['part_tirs_a_3'] == pytest.approx(3 / 7)
    assert c['part_tirs_equipe'] == pytest.approx(7 / 28)
    assert P.caracteristiques_joueur(np.zeros(P.NA_J)) is None


def _tot(pts=80, m2=20, a2=40, m3=8, a3=24, lfm=16, lfa=20, ro=10, rd=25, pas=18, per=12):
    return {'Minutes': '200:00', 'Points': pts, 'FieldGoalsMade2': m2, 'FieldGoalsAttempted2': a2, 'FieldGoalsMade3': m3,
            'FieldGoalsAttempted3': a3, 'FreeThrowsMade': lfm, 'FreeThrowsAttempted': lfa, 'OffensiveRebounds': ro,
            'DefensiveRebounds': rd, 'Assistances': pas, 'Turnovers': per}


def test_style_equipe():
    a, b = _tot(), _tot(pts=70, m2=17, a2=36, m3=7, a3=30, lfm=15, lfa=18, ro=8, rd=28, pas=12, per=15)
    po = (EP.possessions(a) + EP.possessions(b)) / 2
    off, de = P.style_equipe(P.ligne_equipe(a, b, po, 40.0))
    o, d = dict(zip(P.CAR_OFF, off)), dict(zip(P.CAR_DEF, de))
    assert o['rythme'] == pytest.approx(po) and o['part_tirs_a_3'] == pytest.approx(24 / 64)
    assert o['part_points_a_2'] == pytest.approx(40 / 80) and o['lancers_obtenus'] == pytest.approx(20 / 64)
    assert o['rebond_offensif'] == pytest.approx(10 / (10 + 28)) and o['passes_par_panier'] == pytest.approx(18 / 28)
    assert d['tirs_a_3_concedes'] == pytest.approx(30 / 66) and d['points_a_2_concedes'] == pytest.approx(34 / po)
    assert d['rebonds_off_concedes'] == pytest.approx(8 / (8 + 25)) and d['pertes_provoquees'] == pytest.approx(15 / po)
    assert d['points_concedes_par_possession'] == pytest.approx(70 / po)
    assert P.style_equipe(np.zeros(len(P.TOT))) is None


# ------------------------------------------------------------------------------------------------- sans fuite du futur
def _match(saison, jour, dom, ext, num, bonus=0):
    st = (_tot(pts=80 + bonus), _tot(pts=74))
    J = {}
    for code in (dom, ext):
        J[code] = [(f'{code}{k}', _ligne(mn=30.0 - 5 * k, pts=12 - 2 * k + (bonus if k == 0 else 0), pas=1 + k), f'NOM{k}, {code}')
                   for k in range(5)]
    return {'comp': 'E', 'saison': saison, 'date': dt.date(saison, 10, 1) + dt.timedelta(days=jour), 'num': num, 'tour': 'RS',
            'dom': dom, 'ext': ext, 'pd': 80 + bonus, 'pe': 74, 'stats': st, 'joueurs': J}


def _jeu(bonus_dernier=0):
    M, n = [], 0
    for s in (2007, 2008):
        for k in range(8):
            for d, e in (('AAA', 'BBB'), ('CCC', 'DDD'), ('AAA', 'CCC'), ('BBB', 'DDD')):
                n += 1
                M.append(_match(s, 3 * k + (n % 2), d, e, n))
    M[-1] = _match(2008, 3 * 7 + 1, 'BBB', 'DDD', n, bonus=bonus_dernier)
    M.sort(key=lambda m: (m['date'], m['comp'], m['num']))
    return M


def test_parcourir_ne_voit_que_le_passe():
    A, B = _jeu(0), _jeu(30)                                  # seul le DERNIER match diffère
    a1, sj1, se1, f1 = P.parcourir(A)
    a2, sj2, se2, f2 = P.parcourir(B)
    for x, y in zip(a1, a2):                                  # tout ce qui est su AVANT chaque match est identique
        for code in x['eq']:
            for u, v in zip(x['eq'][code], y['eq'][code]):
                assert (u is None and v is None) or np.allclose(u, v)
        for pid in x['jo']:
            u, v = x['jo'][pid][0], y['jo'][pid][0]
            assert (u is None and v is None) or np.allclose(u, v)
    # … alors que l'état APRÈS le dernier match, lui, diffère
    assert not np.allclose(f1['jo'][('E', 'BBB0')][0], f2['jo'][('E', 'BBB0')][0])
    # premier match : personne n'a de profil ; un joueur à 30 minutes par match en a un à partir de son 5e match
    assert all(v[0] is None for v in a1[0]['jo'].values()) and all(v[0] is None for v in a1[0]['eq'].values())
    vus = [x['jo']['AAA0'][0] is not None for x in a1 if 'AAA0' in x['jo']]
    assert vus[:4] == [False] * 4 and vus[4] is True         # 4 × 30 = 120 minutes ≥ 100 avant le 5e match
    # nouvelle saison : le passé du joueur pèse moitié moins (16 matchs de 30 minutes → 240 minutes de poids)
    premier_2008 = next(x for m, x in zip(A, a1) if m['saison'] == 2008 and 'AAA0' in x['jo'])
    assert premier_2008['jo']['AAA0'][0][0] == pytest.approx(30.0)


def test_reference_de_la_saison_precedente_seulement():
    ref = {('E', 2010): (np.zeros(2), np.ones(2)), ('E', 2012): (np.ones(2), np.ones(2)), ('U', 2011): (5 * np.ones(2), np.ones(2))}
    assert P.reference_avant(ref, 'E', 2010) is None                       # jamais sa propre saison
    assert P.reference_avant(ref, 'E', 2011)[0][0] == 0
    assert P.reference_avant(ref, 'E', 2012)[0][0] == 0                    # 2012 n'est pas connue pendant 2012
    assert P.reference_avant(ref, 'E', 2013)[0][0] == 1
    assert P.standardiser(None, ref[('E', 2010)]) is None and P.standardiser(np.ones(2), None) is None
    assert P.standardiser(np.array([10.0, -10.0]), ref[('E', 2010)]).tolist() == [P.BORNE_Z, -P.BORNE_Z]
    r = P.references({('E', 2010): [[1.0, 2.0]] * 3})                      # trop peu d'unités : pas de référence
    assert r == {}


# ------------------------------------------------------------------------------------------------- regroupement
def _taches(n=60, graine=1):
    rng = np.random.default_rng(graine)
    C = np.array([[0.0, 0.0], [6.0, 0.0], [0.0, 6.0]])
    X = np.vstack([c + 0.4 * rng.standard_normal((n, 2)) for c in C])
    return X, np.repeat(np.arange(3), n)


def test_kmoyennes_retrouve_les_groupes_et_reste_deterministe():
    X, y = _taches()
    C1, i1 = P.kmoyennes(X, 3)
    C2, i2 = P.kmoyennes(X, 3)
    assert np.allclose(C1, C2) and i1 == pytest.approx(i2)
    lab = P.affecter(X, C1)
    assert P.rand_ajuste(lab, y) == pytest.approx(1.0)
    assert P.silhouette(X, lab) > 0.8
    assert P.affecter(np.array([5.9, 0.1]), C1)[0] == lab[60]


def test_rand_ajuste_et_silhouette():
    a = np.array([0, 0, 1, 1, 2, 2])
    assert P.rand_ajuste(a, np.array([2, 2, 0, 0, 1, 1])) == pytest.approx(1.0)     # les numéros ne comptent pas
    rng = np.random.default_rng(0)
    assert abs(P.rand_ajuste(rng.integers(0, 3, 3000), rng.integers(0, 3, 3000))) < 0.02
    assert P.silhouette(np.zeros((5, 2)), np.zeros(5)) == 0.0


def test_choix_du_nombre_de_profils():
    det = {5: {'score': 0.90}, 6: {'score': 0.95}, 7: {'score': 0.93}, 8: {'score': 0.80}}
    assert P.choix_k(det) == 7                               # le plus grand k à moins de 0,03 du meilleur
    assert P.choix_k({3: {'score': 0.6}, 4: {'score': 0.5}}) == 3
    X, _ = _taches(80)
    k, d = P.choisir_k(X[::2], X[1::2], (2, 3, 4))
    assert k == 3 and d[3]['stabilite'] == pytest.approx(1.0)


def test_noms_des_profils():
    def centre(car, **kw):
        return np.array([kw.get(n, 0.0) for n in car])
    C = [centre(P.CAR_J, passes_40=2.0, pertes_40=1.0, rebonds_off_40=-1.0),
         centre(P.CAR_J, part_tirs_a_3=2.0, t3_tentes_40=1.5, t3_reussis_40=1.5, t2_tentes_40=-1.0, lf_tentes_40=-1.0),
         centre(P.CAR_J, contres_40=2.0, rebonds_off_40=1.5, part_tirs_a_3=-1.5, fautes_40=1.0),
         centre(P.CAR_J, minutes_par_match=-2.0, points_40=-1.0, fautes_40=1.0)]
    noms = P.nommer(C, P.CAR_J, P.ARCH_J)
    assert noms == ['meneur passeur', 'shooteur à 3 points', 'pivot contreur', 'rotation peu utilisée']
    assert len(set(P.nommer(np.ones((12, len(P.CAR_J))), P.CAR_J, P.ARCH_J))) == 12   # jamais deux fois le même nom
    d = P.nommer([centre(P.CAR_DEF, tirs_a_3_concedes=-2.0), centre(P.CAR_DEF, points_concedes_par_possession=2.0, points_a_2_concedes=1.0)],
                 P.CAR_DEF, P.ARCH_DEF)
    assert d == ['défense qui ferme la ligne à 3 points', 'défense perméable']
    assert P.traits(np.array([0.1, -2.0, 1.0]), ['a', 'b', 'c'], 2) == [['b', -2.0], ['c', 1.0]]


# ------------------------------------------------------------------------------------------------- mesures
def test_moyenne_par_case_et_erreur_type_par_match():
    x = np.array([1.0, 3.0, 2.0, 2.0, 10.0])
    n, moy, se = P.moyenne_grappes(x, np.array([0, 0, 0, 0, 1]), np.array([1, 1, 2, 2, 3]), 2)
    assert n.tolist() == [4, 1] and moy.tolist() == [2.0, 10.0]
    assert se[0] == pytest.approx(0.0)                       # les deux matchs ont la même moyenne : erreur type nulle
    n, moy, se = P.moyenne_grappes(np.array([1.0, 1.0, 3.0, 3.0]), np.zeros(4, dtype=int), np.array([1, 1, 2, 2]), 1)
    assert se[0] == pytest.approx(np.sqrt(8) / 4)            # deux matchs entiers, pas quatre lignes indépendantes


def test_gain_eam():
    v = np.array([10.0, 0.0, 5.0, 5.0])
    g = P.gain_eam(v, np.array([8.0, 2.0, 5.0, 5.0]), np.array([9.0, 1.0, 5.0, 5.0]), np.array([1, 1, 2, 2]))
    assert g['n'] == 4 and g['eam_temoin'] == 1.0 and g['eam_candidat'] == 0.5 and g['gain_pct'] == 50.0
    assert g['erreur_type_pct'] == pytest.approx(100 * np.std([2.0, 0.0], ddof=1) * np.sqrt(2) / 4, abs=1e-3)
    assert P.gain_eam([], [], [], []) == {'n': 0}


def test_gain_log_loss():
    g = P.gain_log_loss([True, False], [0.5, 0.5], [0.8, 0.2])
    assert g['n'] == 2 and g['gain'] == pytest.approx(np.log(0.8 / 0.5), abs=1e-5) and g['erreur_type'] == 0.0


def test_tiers_et_couverture():
    assert P.tiers([0.5, 1.0, 1.5, np.nan], [0.9, 1.1]).tolist() == [0, 1, 2, -1]
    b = P.bornes_tiers(np.arange(1, 10, dtype=float))
    assert b[0] == pytest.approx(3 + 2 / 3) and b[1] == pytest.approx(6 + 1 / 3)
    Q = [[0, 5, -2, 2], [5, 99, -4, 6]]
    assert P.couverture(Q, [4.0, 4.0, 10.0, 10.0], [2.0, 6.5, 6.0, 17.0]) == 50.0
    assert P.couverture(Q, [1.0], [0.0]) == 100.0            # borne basse ramenée à 0
    assert P.couverture(Q, [], []) is None


# ------------------------------------------------------------------------------------------------- candidat J
def test_table_d_appariement():
    rng = np.random.default_rng(3)
    n = 6000
    a, b = rng.integers(0, 2, n), rng.integers(0, 3, n)
    p = rng.uniform(5, 15, n)
    v = p * 1.3                                              # tout le monde fait 30 % de mieux que prévu : aucun effet adversaire
    F = P.table_appariement(v, p, a, b, 2, 3, 0)
    assert np.allclose(F, 1.0)                               # le biais moyen d'un profil n'est PAS un effet d'appariement
    v2 = p * np.where((a == 0) & (b == 2), 1.2, 1.0)         # le profil 0 fait 20 % de mieux contre la catégorie 2
    F0 = P.table_appariement(v2, p, a, b, 2, 3, 0)
    assert F0[0, 2] > 1.1 and F0[0, 0] < 1.0 and np.allclose(F0[1], 1.0)
    FK = P.table_appariement(v2, p, a, b, 2, 3, 1000)
    assert 1.0 < FK[0, 2] < F0[0, 2]                         # rétréci vers 1
    n02 = int(((a == 0) & (b == 2)).sum())
    assert FK[0, 2] == pytest.approx(1 + (F0[0, 2] - 1) * n02 / (n02 + 1000))
    assert np.allclose(P.table_appariement(v2, p, a, b, 2, 3, 1e12), 1.0)
    G = P.table_appariement(v2, p, a, b, 2, 3, 0, par_profil=False)
    assert G.shape == (2, 3) and np.allclose(G[0], G[1])     # « adversaire général » : la même ligne pour tous
    a2 = a.copy()
    a2[:100] = -1                                            # profil inconnu : ligne ignorée, jamais une erreur
    assert P.table_appariement(v2, p, a2, b, 2, 3, 0).shape == (2, 3)


def test_facteur_a_brancher():
    T = [[0.9, 1.0, 1.1], [1.0, 1.0, 1.0]]
    assert P.facteur_appariement(T, 0, 2) == 1.1 and P.facteur_appariement(T, 1, 0) == 1.0
    for a, b in ((-1, 0), (0, -1), (None, 0), (0, None), (9, 0), (0, 9)):
        assert P.facteur_appariement(T, a, b) == 1.0
    assert P.facteur_appariement(None, 0, 0) == 1.0
    out = P.appliquer_table(np.array([10.0, 10.0, 10.0]), np.array([0, -1, 1]), np.array([2, 2, -1]), np.array(T))
    assert out.tolist() == [11.0, 10.0, 10.0]


# ------------------------------------------------------------------------------------------------- candidat E
def test_interaction_seule():
    rng = np.random.default_rng(5)
    a, b = rng.integers(0, 3, 4000), rng.integers(0, 2, 4000)
    y = 0.05 * a - 0.03 * b + 0.01                           # lignes + colonnes seulement : aucune interaction
    inter, n = P.interaction_centree(y, a, b, 3, 2)
    assert np.allclose(inter, 0.0, atol=1e-9) and n.sum() == 4000
    y2 = y + np.where((a == 2) & (b == 1), 0.04, 0.0)
    inter2, _ = P.interaction_centree(y2, a, b, 3, 2)
    assert inter2[2, 1] > 0.01 and inter2[2, 0] < 0
    T = P.table_equipes(y2 * 100, a, b, 3, 2, 0)
    assert np.abs(T).max() <= P.BORNE_G + 1e-12              # borné à ±0,05
    assert np.abs(P.table_equipes(y2, a, b, 3, 2, 1e9)).max() < 1e-6


def test_forme_lineaire():
    rng = np.random.default_rng(7)
    X = rng.standard_normal((3000, 5))
    beta = np.array([0.01, -0.02, 0.0, 0.005, 0.0])
    y = X @ beta
    assert np.allclose(P.ridge(X, y, 1e-9), beta, atol=1e-6)
    assert np.abs(P.ridge(X, y, 1e9)).max() < 1e-6
    zo, zd = np.ones(len(P.CAR_OFF)), np.ones(len(P.CAR_DEF))
    assert P.produits(zo * 2, zd * 3).tolist() == [6.0] * 5
    assert P.ajustement_equipes('L', beta, -1, -1, zo, zd) == pytest.approx(beta.sum())
    assert P.ajustement_equipes('L', beta * 1000, -1, -1, zo, zd) == -P.BORNE_G
    assert P.ajustement_equipes('L', beta, 0, 0, None, zd) == 0.0
    assert P.ajustement_equipes('T', [[0.01, -0.02]], 0, 1, None, None) == -0.02
    assert P.ajustement_equipes('T', [[0.01, -0.02]], -1, 1, None, None) == 0.0


def test_proba_ajustee():
    q = np.array([0.3, 0.5, 0.2])
    p, ec, tot = EP.proba_victoire(1.08, q, 1.04, q, 72.0)
    r = (p, ec, tot, (1.08, q, 1.04, q, 72.0))
    assert P.proba_ajustee(r, 0.0, 0.0) == pytest.approx(EP.pente(p, 1.2))          # sans ajustement : le modèle 747, au bit près
    assert P.proba_ajustee(r, 0.03, 0.0) > P.proba_ajustee(r, 0.0, 0.0) > P.proba_ajustee(r, 0.0, 0.03)


def test_joueur_a_15_points():
    rng = np.random.default_rng(11)
    n = 4000
    prevu = rng.uniform(10, 20, n)
    durete = rng.standard_normal(n)
    reel = prevu + 2.0 * durete + rng.standard_normal(n)     # défense tendre (durete haute) : plus de points
    d = P.joueur_a_15_points(reel, prevu, durete, np.arange(n))
    assert d['n'] == int(((prevu >= 13) & (prevu <= 17)).sum())
    S = {x['adversaire']: x for x in d['selon_la_defense']}
    assert S['tiers le plus dur']['ecart'] < -1 < 1 < S['tiers le plus tendre']['ecart']
    assert S['10 % de défenses les plus dures']['ecart'] < S['tiers le plus dur']['ecart']
    assert P.joueur_a_15_points([15.0], [15.0], [0.0], [1]) == {'n': 1}


def test_joli_nom():
    assert P.joli_nom('DIAKITE, MAMADI') == 'Mamadi Diakite' and P.joli_nom('') == '' and P.joli_nom(None) == ''


# ------------------------------------------------------------------------------------------------- la sortie
@pytest.fixture(scope='module')
def rap():
    if not SORTIE.exists():
        pytest.skip('basket/etude_profils.json absent (étude non lancée)')
    return json.loads(SORTIE.read_text(encoding='utf-8'))


def test_sortie_petite_et_complete(rap):
    assert SORTIE.stat().st_size < 200_000
    assert rap['paquet'] == 782
    for cle in ('regle', 'limites', 'profils_joueurs', 'profils_equipes', 'carte_des_effets', 'test', 'tables',
                'ce_que_ca_changerait', 'retenus'):
        assert cle in rap, cle


def test_profils_de_joueurs(rap):
    pj = rap['profils_joueurs']
    assert 5 <= pj['k'] <= 10 and len(pj['profils']) == pj['k']
    det = {int(k): v for k, v in pj['selection'].items()}
    assert set(det) == set(P.K_JOUEURS) and P.choix_k(det) == pj['k']       # le k écrit est bien celui du critère
    noms = [p['nom'] for p in pj['profils']]
    assert len(set(noms)) == len(noms) and all(n and not n.startswith('profil ') for n in noms)
    for p in pj['profils']:
        assert len(p['centre']) == len(P.CAR_J) and set(p['moyennes']) == set(P.CAR_J)
        assert max(abs(x) for x in p['centre']) <= P.BORNE_Z
        for c in P.COMPS:
            assert p['exemples'][c], (p['nom'], c)                           # des exemples 2025-26 / 2026-27
            assert set(p['exemples'][c]) <= {'2025-26', '2026-27'}
    for c in P.COMPS:
        assert sum(p['part_pct'][c] for p in pj['profils']) == pytest.approx(100, abs=0.6)
    # la règle de nommage redonne les noms écrits
    assert P.nommer([p['centre'] for p in pj['profils']], P.CAR_J, P.ARCH_J) == noms


def test_profils_d_equipes_par_competition(rap):
    for c in P.COMPS:
        for cote, car, arch in (('attaque', P.CAR_OFF, P.ARCH_OFF), ('defense', P.CAR_DEF, P.ARCH_DEF)):
            x = rap['profils_equipes'][c][cote]
            assert 3 <= x['k'] <= 6 and len(x['profils']) == x['k'] and x['caracteristiques'] == car
            det = {int(k): v for k, v in x['selection'].items() if k.isdigit()}
            assert P.choix_k(det) == x['k']
            noms = [p['nom'] for p in x['profils']]
            assert len(set(noms)) == len(noms)
            assert P.nommer([p['centre'] for p in x['profils']], car, arch) == noms
            assert sum(p['part_pct'] for p in x['profils']) == pytest.approx(100, abs=0.6)
            assert any(p['exemples'].get('2026-27') for p in x['profils'])


def test_carte_des_effets(rap):
    C = rap['carte_des_effets']
    k = rap['profils_joueurs']['k']
    for c in P.COMPS:
        assert set(C['joueurs'][c]) == set(EJ.NOMS)
        for s in EJ.NOMS:
            x = C['joueurs'][c][s]
            assert len(x['biais_du_profil']) == k
            if s != 'minutes':
                assert np.array(x['effet']).shape == (k, 3) == np.array(x['erreur_type']).shape == np.array(x['n']).shape
                assert (np.array(x['erreur_type']) > 0).all()
        nets = C['plus_nets'][c]['joueurs']
        assert nets and all(d['n'] >= 300 and d['erreur_type'] > 0 for d in nets)
        assert [abs(d['rapport']) for d in nets] == sorted((abs(d['rapport']) for d in nets), reverse=True)
        assert C['plus_nets'][c]['cases_regardees'] > 1000 and C['plus_nets'][c]['attendues_par_hasard'] > 0
        e = C['equipes'][c]
        ka, kb = len(e['lignes_styles_offensifs']), len(e['colonnes_styles_defensifs'])
        for cle in ('n', 'points_reel_moins_prevu', 'points_erreur_type', 'interaction_pct', 'ecart_reel_moins_prevu', 'log_loss'):
            assert np.array(e[cle]).shape == (ka, kb), cle
        j = C['joueur_a_15_points'][c]
        assert j['n'] > 1000 and len(j['selon_la_defense']) == 5
        assert set(C['points_selon_la_defense'][c]) == set(P.CAR_DEF)


def test_verdicts_conformes_a_la_regle(rap):
    T = rap['test']
    for c in P.COMPS:
        e = T['equipes'][c]
        g = e['juge']
        attendu = (g['n'] >= 1000 and g['gain'] >= 0.001 and g['gain'] > 3 * g['erreur_type'] and e['validation']['gain'] > 0)
        assert e['retenu'] == attendu and e['assez_de_matchs'] == (g['n'] >= 1000)
        assert (e['forme'], e['reglage']) in P.CONFIGS_E
        assert (c in rap['retenus']['equipes']) == e['retenu']
        assert set(T['joueurs'][c]) == set(EJ.NOMS)                          # les 18 statistiques, une par une
        for s in EJ.NOMS:
            x = T['joueurs'][c][s]
            g, v = x['juge'], x['validation']
            assert (x['forme'], x['K']) in P.CONFIGS_J and not (s == 'minutes' and x['forme'] == 'C')
            base = g['n'] >= 1000 and g['gain_pct'] > 3 * g['erreur_type_pct'] and v['gain_pct'] > 0
            assert x['retenu'] == bool(base and g['gain_pct'] >= 2.0), (c, s)
            assert x['effet_reel_mais_petit'] == bool(base and 0.1 <= g['gain_pct'] < 2.0), (c, s)
            assert (s in rap['retenus']['joueurs'][c]) == x['retenu']
            assert (s in rap['retenus']['effets_reels_mais_petits'][c]) == x['effet_reel_mais_petit']
            for cle in ('info_adversaire_general', 'info_profil_au_dela_du_general', 'info_2020_21_seule', 'info_2021_26_seule'):
                assert 'n' in x[cle]
            assert x['info_2020_21_seule']['n'] + x['info_2021_26_seule']['n'] == g['n']
            if 'couverture_80_pct' in x:
                cv = x['couverture_80_pct']['avec_facteur']
                assert x['fourchettes_a_reapprendre'] == (not 79.0 <= cv <= 82.0)


def test_tables_pretes_a_brancher(rap):
    k = rap['profils_joueurs']['k']
    for c in P.COMPS:
        kd = rap['profils_equipes'][c]['defense']['k']
        for s in EJ.NOMS:
            t = rap['tables']['joueurs'][c][s]
            F = np.array(t['table'])
            assert F.shape == (k, 3 if t['forme'] == 'C' else kd)
            assert 0.8 < F.min() and F.max() < 1.25                          # des facteurs proches de 1, jamais 15 → 10 ou 20
            assert (t['bornes_tiers'] is None) == (t['forme'] == 'P')
            assert P.facteur_appariement(t['table'], 0, 0) == F[0, 0] and P.facteur_appariement(t['table'], -1, 0) == 1.0
        e = rap['tables']['equipes'][c]
        par = np.array(e['parametre'])
        assert par.shape == ((5,) if e['forme'] == 'L' else (rap['profils_equipes'][c]['attaque']['k'], kd))


def test_exemples_concrets(rap):
    for c in P.COMPS:
        L = rap['ce_que_ca_changerait'][c]
        assert L
        for d in L:
            assert d['joueur'] and d['profil'] and 'points' in d['stats']
            for s, x in d['stats'].items():
                assert x['au_plus_bas'][0] <= x['prevision_actuelle'] + 0.05 and x['au_plus_haut'][0] >= x['prevision_actuelle'] - 0.05
                assert x['signalee_par_le_test'] == (s in rap['retenus']['joueurs'][c] + rap['retenus']['effets_reels_mais_petits'][c])
