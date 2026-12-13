"""783 : précision des statistiques de joueurs — valeur centrale, fourchettes personnalisées (régularité), valeurs sûres,
séries. Règle écrite avant ; jugé une seule fois. Sans réseau ; ni yaml, ni Pillow, ni scikit-learn."""
import copy
import datetime as dt
import json
import pathlib
import re
import sys

import numpy as np
import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import etude_joueurs as EJ  # noqa: E402
import etude_precision as P  # noqa: E402

SRC = (R / 'basket/etude_precision.py').read_text(encoding='utf-8')
SORTIE = R / 'basket/etude_precision.json'


# ------------------------------------------------------------------------------------------------- la règle
def test_regle_ecrite_en_tete_avant_tout_calcul():
    tete = SRC[:SRC.index('import datetime')]
    for mot in ('AVANT tout calcul', 'elle ne bouge plus', 'UNE SEULE FOIS', '2020-21 + 2021-22 → 2025-26',
                'plus de 3 erreurs types', '1 000 cas', 'on ne baisse pas le seuil', 'gain ≥ 2 %', 'GAIN RÉEL MAIS SOUS LE SEUIL',
                'Sans fuite du futur', 'TOUJOURS SÉPARÉMENT', '79 % et', '48 % et', 'K 0, 2, 5, 10, 20', 'K0 3, 10, 30',
                '200, 1 000 ou 5 000', 'w = 3, 5 ou 10', '500, 2 000 ou 8 000', 'Pénalité 1, 100 ou 10 000',
                'demi-vie 10 ou 30 matchs × K 5, 15 ou 40', 'moins de 150 cas', 'LA SÉRIE AJOUTE QUELQUE CHOSE',
                'VAUT QUELQUE CHOSE', 'Aucune cote', 'NOTES D\'EXÉCUTION', 'HONNÊTETÉ'):
        assert mot in tete, mot
    assert tete.index('RÈGLE') < tete.index('NOTES D\'EXÉCUTION')


def test_constantes_conformes_a_la_regle():
    assert P.APPRENDRE == (2007, 2019) and P.SOUS_APPRENDRE == (2007, 2014) and P.VALIDATION == (2015, 2019)
    assert P.JUGER == (2020, 2025) and P.EXEMPLES == 2026
    assert P.SEUIL_N == 1000 and P.SEUIL_ET == 3 and P.SEUIL_GAIN == 2.0 and P.SEUIL_PETIT == 0.5
    assert P.CIBLE_80 == (79.0, 82.0) and P.CIBLE_50 == (48.0, 52.0)
    assert P.A_K == (0, 2, 5, 10, 20) and P.A_K0 == (3, 10, 30) and P.A_BASES == ('T', 'A') and P.A_FORMES == ('M', 'P')
    assert P.B_K == (200, 1000, 5000) and P.C_W == (3, 5, 10) and P.D_LAMBDA == (1.0, 100.0)
    assert P.E_K == (500, 2000, 8000) and P.F_LAMBDA == (1.0, 100.0, 10000.0)
    assert P.R_DEMI_VIES == (10, 30) and P.R_K == (5, 15, 40) and P.R_FORMES == ('R', 'RM') and P.MIN_CASE == 150
    assert len(P.GRILLE['a']) == 60 and len(P.GRILLE['e']) == 6 and P.FAMILLES == ('a', 'b', 'c', 'd', 'e', 'f')
    assert P.NIVEAUX == (0.10, 0.25, 0.75, 0.90) and P.SERIES_L == (10, 5) and len(P.SERIES) == 8
    assert len(P.VAR_COMBINE) == 32 and len(P.VAR_MINUTES) == 24
    # le nombre de profils est celui de l'étude 782
    assert P.K_PROFILS == json.loads((R / 'basket/etude_profils.json').read_text(encoding='utf-8'))['profils_joueurs']['k']
    # le seuil de gain est bien celui de l'étude 748
    assert 'gain ≥ 2 %' in (R / 'basket/etude_joueurs.py').read_text(encoding='utf-8')


def test_aucune_dependance_interdite_et_rien_de_branche():
    """L'étude 783 elle-même ne branche rien. Mis à jour au paquet 788 (décision de Lucas) : basket/previsions.py appelle
    maintenant prevoir_783, mais SEULEMENT à travers centres_783 (jamais bloquant, tout ou rien) et seulement pour les
    (compétition, statistique) validées par basket/calibration_788.py. La page, elle, ne connaît toujours pas l'étude."""
    for src in (SRC, pathlib.Path(__file__).read_text(encoding='utf-8')):
        imports = re.findall(r'^\s*(?:import|from)\s+([\w.]+)', src, flags=re.M)
        assert not {i.split('.')[0] for i in imports} & {'yaml', 'PIL', 'sklearn', 'requests', 'urllib'}
    prev = (R / 'basket/previsions.py').read_text(encoding='utf-8')
    assert prev.count('import etude_precision') == 1 and prev.count('EPR.prevoir_783(') == 1
    assert prev.index('def centres_783(') < prev.index('import etude_precision') < prev.index('def stats_ligne(')
    assert 'etude_precision' not in (R / 'algo/basket.html').read_text(encoding='utf-8')
    assert not re.search(r'bookmaker|marché', SRC, flags=re.I)


# ------------------------------------------------------------------------------------------------- mesures
def test_gain_eam_et_erreur_type_par_match():
    y = np.array([10.0, 12, 8, 10, 11, 9])
    g = P.gain_eam(y, y + 2, y + 1, np.array([1, 1, 2, 2, 3, 3]))
    assert g['n'] == 6 and g['eam_temoin'] == 2 and g['eam_candidat'] == 1 and g['gain_pct'] == 50
    assert g['erreur_type_pct'] == 0                                   # même gain dans chaque match
    assert g['biais_temoin'] == -2 and g['biais_candidat'] == -1
    g2 = P.gain_eam(y, y + 2, y + np.array([0, 0, 2, 2, 4, 4]), np.array([1, 1, 2, 2, 3, 3]))
    assert g2['gain_pct'] == 0 and g2['erreur_type_pct'] > 0
    assert P.gain_eam([], [], [], [])['n'] == 0
    assert P.gain_simple(y, y + 2, y + 1) == pytest.approx(50)


def test_moyenne_grappes():
    m, se = P.moyenne_grappes(np.array([1.0, 1, 3, 3]), np.array([1, 1, 2, 2]))
    assert m == 2 and se == pytest.approx(np.sqrt(8) / 4)
    m, se = P.moyenne_grappes(np.array([2.0, 2, 2, 2]), np.array([1, 1, 2, 2]))
    assert m == 2 and se == 0


def test_verdict_centre():
    j = lambda g, se, n=5000: {'n': n, 'gain_pct': g, 'erreur_type_pct': se}
    assert P.verdict_centre(j(2.5, 0.3), 1.0) == 'retenu'
    assert P.verdict_centre(j(1.9, 0.3), 1.0) == 'petit'               # réel mais sous le seuil de 2 %
    assert P.verdict_centre(j(0.4, 0.05), 1.0) == 'non'                # sous 0,5 %
    assert P.verdict_centre(j(2.5, 0.9), 1.0) == 'non'                 # moins de 3 erreurs types
    assert P.verdict_centre(j(2.5, 0.3), -0.1) == 'non'                # négatif sur la validation
    assert P.verdict_centre(j(2.5, 0.3, n=999), 1.0) == 'non'          # moins de 1 000 cas
    assert P.verdict_centre({'n': 0}, 1.0) == 'non'


# ------------------------------------------------------------------------------------------------- familles
def _X(n=4000, graine=3):
    """Des lignes synthétiques avec tout ce que lisent les familles de candidats."""
    g = np.random.default_rng(graine)
    T = np.abs(g.normal(8, 4, (n, P.NS))) + 0.5
    T[:, 0] = np.clip(g.normal(20, 7, n), 3, 36)
    A = T * g.normal(1, 0.1, (n, P.NS))
    ret = np.zeros(P.NS, dtype=bool)
    ret[[0, 9, 10]] = True
    ns = g.integers(0, 30, n).astype(float)
    X = {'T': T, 'A': A, 'P0': np.where(ret[None, :], A, T), 'mnA': np.tile(A[:, [0]], (1, P.NS)),
         'ns': ns, 'Np': g.integers(0, 3, n) * 10.0, 'prev': T * g.normal(1, 0.2, (n, P.NS)),
         'm3': T + g.normal(0, 2, (n, P.NS)), 'm5': T + g.normal(0, 1.5, (n, P.NS)), 'm10': T + g.normal(0, 1, (n, P.NS)),
         'dernier_min': T[:, 0] + g.normal(0, 4, n), 'tit5': g.integers(0, 6, n) / 5, 'tits': g.random(n),
         'manques': g.integers(0, 3, n).astype(float), 'charge': g.integers(0, 2, n).astype(float),
         'ecart': g.normal(0, 6, n), 'dom': g.integers(0, 2, n).astype(float), 'phase': g.integers(0, 4, n),
         'prof_fin': g.integers(-1, P.K_PROFILS, n), 'i': np.arange(n) // 20, 'pid': [f'J{k % 150}' for k in range(n)],
         'futur': np.zeros(n, dtype=bool)}
    X['mnref'] = np.where(ret[None, :], X['mnA'], T[:, [0]])
    for w in P.C_W:
        X[f'd{w}'] = np.where((ns >= 2 * w)[:, None], g.normal(0, 2, (n, P.NS)), 0.0)
    X['prev'][X['Np'] == 0] = np.nan
    X['rang'] = np.where(A[:, 0] >= 24, 2, np.where(A[:, 0] >= 12, 1, 0))
    X['tr_min'] = np.searchsorted(np.array(P.COUPES_MINUTES), A[:, 0], side='right')
    X['cl_ecart'] = np.searchsorted(np.array(P.COUPES_ECART), X['ecart'], side='right')
    # réel : un mélange de la saison (d'autant plus que n est grand), du passé, des 5 derniers matchs et de la phase
    w = (ns / (ns + 5))[:, None]
    vrai = w * T + (1 - w) * np.nan_to_num(X['prev'], nan=8.0) + 0.3 * X['d5'] - 0.5 * (X['phase'] == 3)[:, None]
    X['v'] = np.maximum(vrai + g.normal(0, 2, (n, P.NS)), 0)
    X['v'][:, 0] = np.clip(0.5 * T[:, 0] + 0.5 * X['dernier_min'] + 3 * X['tit5'] + g.normal(0, 3, n), 0, 40)
    return X


def test_ridge_retrouve_les_coefficients():
    g = np.random.default_rng(1)
    A = g.normal(0, 1, (3000, 4))
    A[:, 3] = 5.0                                                     # colonne constante : coefficient 0, pas d'erreur
    y = 2 * A[:, 0] - 3 * A[:, 1] + 0.5 + g.normal(0, 0.01, 3000)
    coef, b0 = P.ridge(A, y, 1e-6)
    assert coef[:3] == pytest.approx([2, -3, 0], abs=0.01) and coef[3] == 0 and b0 == pytest.approx(0.5, abs=0.01)
    assert abs(P.ridge(A, y, 1e6)[0][0]) < 0.1                         # forte pénalité : coefficients écrasés


def test_retrecissement_bayesien_empirique():
    X = _X()
    fit = np.ones(len(X['ns']), dtype=bool)
    j = 1
    # K = 0 : la base elle-même dès qu'un match est joué ; sans match cette saison : l'a priori
    p, par = P.fam_a(X, j, fit, ('T', 0, 10, 'M'), 'prof_fin')
    joue = X['ns'] > 0
    assert p[joue] == pytest.approx(X['T'][joue, j])
    G, _ = P.groupe_a(X, j, fit, 'M', 'prof_fin')
    sans = (~joue) & (X['Np'] == 0)
    assert sans.any() and p[sans] == pytest.approx(G[sans])            # ni saison ni passé : la moyenne du groupe
    # K grand : la prévision se rapproche de l'a priori quand n est petit
    p20, _ = P.fam_a(X, j, fit, ('T', 20, 10, 'M'), 'prof_fin')
    peu = X['ns'] == 1
    prior = (X['Np'] * np.nan_to_num(X['prev'][:, j]) + 10 * G) / (X['Np'] + 10)
    assert p20[peu] == pytest.approx(prior[peu] + (X['T'][peu, j] - prior[peu]) / 21)
    # sur ces données (le réel revient vers le passé quand n est petit), le rétrécissement gagne
    assert P.gain_simple(X['v'][:, j], X['T'][:, j], P.fam_a(X, j, fit, ('T', 5, 3, 'M'), 'prof_fin')[0]) > 2
    # forme P : une case de moins de 300 cas prend la moyenne de son rang
    _, tab = P.groupe_a(X, j, fit, 'P', 'prof_fin')
    assert len(tab['table']) == (P.K_PROFILS + 1) * 3


@pytest.mark.parametrize('fam', P.FAMILLES)
def test_chaque_famille_s_applique_a_partir_de_ses_parametres(fam):
    """Ce qui est écrit dans la sortie (paramètres) suffit à redonner la prévision : c'est ce qui se branche."""
    X = _X()
    fit = np.arange(len(X['ns'])) < 3000                               # appris sur 3 000 lignes, appliqué à toutes
    ctx = {}
    for j in (0, 1, P.J_EVAL):
        for cfg in (P.GRILLE[fam][0], P.GRILLE[fam][-1]):
            p, par = P.FAM[fam](X, j, fit, cfg, 'prof_fin', ctx)
            par = json.loads(json.dumps({'famille': fam, **par}))      # comme relu du json
            Mh = P.minutes_modele(X, fit, P.D_LAMBDA[0], ctx)[0]
            q = P.appliquer_centre(X, j, par, 'prof_fin', Mh)
            assert np.allclose(p, q, atol=5e-3), (fam, j, cfg, float(np.abs(p - q).max()))
            assert np.isfinite(p).all() and (j == P.J_EVAL or (p >= 0).all())


def test_tendance_moment_contexte_et_combinaison_voient_ce_qu_on_y_a_mis():
    X = _X()
    n = len(X['ns'])
    fit, val = np.arange(n) < 3000, np.arange(n) >= 3000
    y, p0 = X['v'][val, 5], X['P0'][val, 5]
    ctx = {}
    assert P.gain_simple(y, p0, P.fam_c(X, 5, fit, 5, 'prof_fin')[0][val]) > 0.5          # tendance (d5 pèse 0,3)
    pb, par = P.fam_b(X, 5, fit, 200, 'prof_fin')
    f = np.array(par['facteur']).reshape(4, 3)
    assert (f[3] < f[1]).all()                                                             # phases suivantes : −0,5
    assert P.gain_simple(y, p0, P.fam_f(X, 5, fit, 1.0, 'prof_fin', ctx)[0][val]) > 3      # la combinaison prend tout
    # modèle de minutes : mieux que la moyenne de la saison sur ces données
    assert P.gain_simple(X['v'][val, 0], X['P0'][val, 0], P.fam_d(X, 0, fit, 1.0, 'prof_fin', ctx)[0][val]) > 5
    ch = P.choisir_centre(X, 5, fit, val, 'prof_fin', ctx)
    assert ch['famille'] in P.FAMILLES and set(ch['reglages']) == set(P.FAMILLES)
    assert ch['gains_validation'][ch['famille']] == max(ch['gains_validation'].values())


# ------------------------------------------------------------------------------------------------- régularité
def test_deciles_et_ecart_standardise():
    c = np.arange(1000) / 10.0
    b = P.bornes_deciles(c)
    assert len(b) == 9 and P.decile(0.0, b) == 0 and P.decile(99.9, b) == 9 and P.decile(b[0], b) == 0
    e = np.where(c < 50, 1.0, -4.0)
    ech = P.echelle(c, e, np.ones(1000, dtype=bool))
    assert ech['echelle'][0] == pytest.approx(1) and ech['echelle'][9] == pytest.approx(4)
    z = P.ecart_standardise(c, e, ech)
    assert z[:400] == pytest.approx(1) and z[600:] == pytest.approx(1)  # 1 en moyenne dans chaque décile
    assert P.ecart_standardise(np.array([5.0]), np.array([3.0]), {'bornes': list(b), 'echelle': [0.0] * 10})[0] == 1


def test_regularite_ne_voit_que_le_passe():
    cles = ['a', 'b', 'a', 'a', 'b', 'a']
    z = np.array([2.0, 0.5, 2.0, 2.0, 0.5, 9.0])
    S, W = P.regularites(cles, z, [False] * 6, demi_vie=1)             # demi-vie 1 match : λ = 0,5
    assert list(W) == [0, 0, 1, 1.5, 1, 1.75] and list(S) == [0, 0, 2, 3, 0.5, 3.5]
    r = P.regularite(S, W, 5)
    assert r[0] == 1 and r[1] == 1                                     # sans passé : 1 (son groupe)
    assert r[3] == pytest.approx((3 + 5) / (1.5 + 5)) and r[3] > 1 and r[4] < 1
    # changer le dernier match ne change rien avant lui ; une ligne « futur » lit sans rien ajouter
    z2 = z.copy()
    z2[5] = 0
    assert np.array_equal(P.regularites(cles, z2, [False] * 6, 1)[0], S)
    S3, W3 = P.regularites(cles, z, [False, False, True, False, False, False], 1)
    assert S3[3] == 2 and W3[3] == 1                                   # le match « futur » de a n'a rien ajouté
    # plusieurs statistiques à la fois
    S2, W2 = P.regularites(cles, np.column_stack([z, 2 * z]), [False] * 6, 1)
    assert np.array_equal(S2[:, 0], S) and np.array_equal(S2[:, 1], 2 * S)
    assert P.regularite(S2, W2, 5).shape == (6, 2)


def _jeu_regularite(n=30000, graine=5):
    """Deux sortes de joueurs au même niveau attendu : des réguliers (écart type 2) et des irréguliers (écart type 5)."""
    g = np.random.default_rng(graine)
    joueur = g.integers(0, 300, n)
    sd = np.where(joueur % 2 == 0, 2.0, 5.0)
    c = 8 + (joueur % 7).astype(float) + g.random(n)
    y = c + g.normal(0, 1, n) * sd
    return joueur, c, y


def test_fourchettes_personnalisees_plus_courtes_pour_les_reguliers_et_justes_partout():
    joueur, c, y = _jeu_regularite()
    n = len(c)
    fit, test = np.arange(n) < 20000, np.arange(n) >= 20000
    ech = P.echelle(c, y - c, fit)
    z = P.ecart_standardise(c, y - c, ech)
    S, W = P.regularites(list(joueur), z, np.zeros(n, dtype=bool), 30)
    r = P.regularite(S, W, 5)
    tr, coupes = P.tranches_r(r, fit)
    t0 = P.apprendre_fourchettes(c, y - c, None, None, fit, 'U')
    t1 = P.apprendre_fourchettes(c, y - c, r, r, fit, 'R')
    assert np.array(t0['q']).shape == (10, 1, 4) and np.array(t1['q']).shape == (10, 5, 4)
    m0 = P.mesurer_fourchettes(P.appliquer_fourchettes(t0, c[test]), y[test], tr[test])
    m1 = P.mesurer_fourchettes(P.appliquer_fourchettes(t1, c[test], r[test], r[test]), y[test], tr[test])
    # la méthode actuelle est juste en moyenne, mais trop large pour les réguliers et trop courte pour les irréguliers
    assert 78 <= m0['couverture_80'] <= 82
    assert m0['couverture_80_tranches'][0] > 90 and m0['couverture_80_tranches'][2] < 72
    # la fourchette personnalisée est juste dans chaque tranche, plus courte pour les réguliers, plus large pour les autres
    assert all(76 <= x <= 84 for x in m1['couverture_80_tranches']) and all(45 <= x <= 55 for x in m1['couverture_50_tranches'])
    assert m1['largeur_mediane_80_tranches'][0] < 0.7 * m0['largeur_mediane_80_tranches'][0]
    assert m1['largeur_mediane_80_tranches'][2] > 1.1 * m0['largeur_mediane_80_tranches'][2]
    assert m1['largeur_moyenne_80'] < m0['largeur_moyenne_80']
    assert m1['largeur_mediane_50'] < m1['largeur_mediane_80']
    assert P.ecart_cible(m0) > 5 and not P.dans_cible(m0)
    # forme RM : 3 classes de r × 2 de régularité des minutes
    t2 = P.apprendre_fourchettes(c, y - c, r, 2 - r, fit, 'RM')
    assert np.array(t2['q']).shape == (10, 6, 4) and 'coupe_minutes' in t2
    F2 = P.appliquer_fourchettes(t2, c[test], r[test], (2 - r)[test])
    assert F2.shape == (int(test.sum()), 4) and (np.diff(F2, axis=1) >= 0).all()


def test_fourchette_783_fonction_pure():
    joueur, c, y = _jeu_regularite(12000)
    fit = np.ones(len(c), dtype=bool)
    r = np.where(joueur % 2 == 0, 0.6, 1.4)
    tab = json.loads(json.dumps(P.table_json(P.apprendre_fourchettes(c, y - c, r, None, fit, 'R'))))   # comme relue du json
    lo, hi = P.fourchette_783(tab, 12.0, r=0.6)
    lo2, hi2 = P.fourchette_783(tab, 12.0, r=1.4)
    assert hi - lo < 0.6 * (hi2 - lo2) and lo < 12 < hi
    lo50, hi50 = P.fourchette_783(tab, 12.0, r=0.6, niveau=50)
    assert lo < lo50 < hi50 < hi
    # borne à 0 (sauf l'évaluation)
    bas = P.fourchette_783(tab, 0.5, r=1.4)
    assert bas[0] == 0 and P.fourchette_783(tab, 0.5, r=1.4, negatif=True)[0] < 0
    # une case trop petite prend les quantiles de son décile
    t = P.apprendre_fourchettes(c[:400], (y - c)[:400], r[:400], None, np.ones(400, dtype=bool), 'R')
    assert all(t['q'][a][b] == t['q'][a][0] for a in range(10) for b in range(5))


def test_verdict_fourchette():
    m = {'n': 5000, 'couverture_80': 80.5, 'couverture_80_tranches': [80.9, 80.2, 79.4]}
    assert P.verdict_fourchette(m, None, 0.2, 0.01, True)
    assert not P.verdict_fourchette(m, None, 0.2, 0.01, False)                    # pas plus courte sur la validation
    assert not P.verdict_fourchette(m, None, -0.1, 0.01, True)                    # plus large
    assert not P.verdict_fourchette(m, None, 0.02, 0.01, True)                    # moins de 3 erreurs types
    assert not P.verdict_fourchette({**m, 'couverture_80_tranches': [80.9, 80.2, 78.9]}, None, 0.2, 0.01, True)
    assert not P.verdict_fourchette({**m, 'couverture_80': 82.4}, None, 0.2, 0.01, True)
    assert not P.verdict_fourchette({**m, 'n': 900}, None, 0.2, 0.01, True)


def test_fourchette_affichee_aujourd_hui():
    X = _X(200)
    X['q10s'], X['q90s'] = X['T'] - 2, X['T'] + 3
    X['q10s'][0], X['q90s'][0] = np.nan, np.nan
    regle = json.loads((R / 'basket/etude_joueurs.json').read_text(encoding='utf-8'))['stats']
    lo, hi = P.fourchette_affichee(X, P.IDX['points'], regle)                     # non retenue : quantiles de sa saison
    assert not regle['points']['retenu'] and hi[1] - lo[1] == pytest.approx(5) and lo[0] == hi[0] == X['P0'][0, 1]
    lo, hi = P.fourchette_affichee(X, P.IDX['rebonds'], regle)                    # retenue : la table du paquet 748
    assert regle['rebonds']['retenu'] and (hi > lo).all()
    sys.path.insert(0, str(R / 'scripts'))
    import previsions as PV
    a, b = PV.fourchette(regle['rebonds']['fourchettes'], float(X['P0'][3, P.IDX['rebonds']]))
    assert (lo[3], hi[3]) == pytest.approx((a, b))


# ------------------------------------------------------------------------------------------------- partie 4
def test_loi_et_series():
    g = np.random.default_rng(2)
    n = 6000
    c = g.uniform(4, 16, n)
    e = g.normal(0, 3, n)
    fit = np.ones(n, dtype=bool)
    b, Q = P.table_loi(c, e, np.zeros(n, dtype=int), 1, fit)
    p = P.p_au_moins(b, Q, 10.0, 0, 10)
    assert 0.5 < p < 0.62                                              # « au moins 10 » pour 10 attendus : seuil 9,5
    assert P.p_au_moins(b, Q, 10.0, 0, 3) > 0.97 and P.p_au_moins(b, Q, 10.0, 0, 20) < 0.03
    # des joueurs en série dont la série ne dit rien de plus : réel ≈ annoncé
    X = {'P0': np.zeros((n, P.NS)), 'v': np.zeros((n, P.NS)), 'i': np.arange(n) // 10}
    j = P.IDX['points']
    X['P0'][:, j], X['v'][:, j] = c, np.round(c + e)
    for L in P.SERIES_L:
        X[f'min{L}'] = np.full((n, len(P.SERIES_STATS)), np.nan)
        X[f'min{L}'][:, 0] = np.where(g.random(n) < 0.3, 10.0, 2.0)
    lois = {'loi_par_decile': {s: (b, Q, np.zeros(n, dtype=int)) for s in P.SERIES_STATS}}
    S = P.etude_series(X, fit, fit, lois)
    assert len(S) == len(P.SERIES) * len(P.SERIES_L)
    a = next(x for x in S if x['stat'] == 'points' and x['seuil'] == 10 and x['longueur'] == 10)
    assert a['n'] > 1000 and abs(a['loi_par_decile']['ecart_pts']) < 3 * a['loi_par_decile']['erreur_type_pts'] + 1
    k = a['controle_sans_serie']
    assert k['n'] > 1000 and abs(k['effet_propre_pts']) < 3 * k['erreur_type_pts'] + 1
    assert next(x for x in S if x['stat'] == 'rebonds')['n'] == 0


def test_etiquettes_valeurs_sures():
    joueur, c, y = _jeu_regularite(20000)
    n = len(c)
    j = P.IDX['points']
    X = {'P0': np.zeros((n, P.NS)), 'v': np.zeros((n, P.NS)), 'i': np.arange(n) // 10,
         'cv15': np.where(joueur % 2 == 0, 0.3, 0.7) + np.random.default_rng(1).normal(0, 0.02, n), 'n15': np.full(n, 15.0)}
    X['P0'][:, j], X['v'][:, j] = c, y
    fit, test = np.arange(n) < 12000, np.arange(n) >= 12000
    ech = P.echelle(c, y - c, fit)
    r_bruit = np.random.default_rng(3).normal(1, 0.1, n)               # une étiquette qui ne vaut rien
    E = P.etude_etiquettes(X, fit, test, r_bruit, ech)
    assert E['cv']['ecart_inconstants_moins_surs'] > 0.5 and E['cv']['ecart_inconstants_moins_surs'] > 3 * E['cv']['erreur_type']
    assert abs(E['r']['ecart_inconstants_moins_surs']) < 4 * E['r']['erreur_type']
    assert [t['tiers'] for t in E['cv']['tiers']] == ['valeurs sûres', 'moyens', 'inconstants']


# ------------------------------------------------------------------------------------------------- sans fuite du futur
def _ligne(mn=20.0, pts=10, m2=2, a2=4, m3=1, a3=3, lfm=3, lfa=4, ro=1, rd=3, pas=2, inter=1, per=2, ctr=0, fau=2, fpr=3):
    return np.array([mn, pts, m2, a2, m3, a3, lfm, lfa, ro, rd, ro + rd, pas, inter, per, ctr, fau, fpr, 9.0])


def _tot(pts=80):
    return {'Minutes': '200:00', 'Points': pts, 'FieldGoalsMade2': 20, 'FieldGoalsAttempted2': 40, 'FieldGoalsMade3': 8,
            'FieldGoalsAttempted3': 24, 'FreeThrowsMade': 16, 'FreeThrowsAttempted': 20, 'OffensiveRebounds': 10,
            'DefensiveRebounds': 25, 'Assistances': 18, 'Turnovers': 12}


def _match(saison, jour, dom, ext, num, bonus=0, tour='RS', sans=()):
    g = np.random.default_rng(num)
    J = {}
    for code in (dom, ext):
        J[code] = [(f'{code}{k}', _ligne(mn=30.0 - 3 * k + g.integers(-3, 4), pts=14 - 2 * k + g.integers(-4, 5) + bonus,
                                         pas=1 + k % 3 + g.integers(0, 3)), f'NOM{k}, {code}')
                   for k in range(7) if f'{code}{k}' not in sans]
    return {'comp': 'E', 'saison': saison, 'date': dt.date(saison, 10, 1) + dt.timedelta(days=jour), 'num': num, 'tour': tour,
            'dom': dom, 'ext': ext, 'pd': 80, 'pe': 74, 'stats': (_tot(80), _tot(74)), 'joueurs': J}


def _saisons(bonus_dernier=0):
    M, n = [], 0
    for s in (2007, 2008):
        for k in range(9):
            for d, e in (('AAA', 'BBB'), ('CCC', 'DDD'), ('AAA', 'CCC'), ('BBB', 'DDD')):
                n += 1
                M.append(_match(s, 3 * k + (n % 2), d, e, n, tour='PO' if (s == 2008 and k == 8) else 'RS',
                                sans=('AAA3',) if (s == 2008 and k in (4, 5)) else ()))
    M[-1] = _match(2008, 3 * 8 + 1, 'BBB', 'DDD', n, bonus=bonus_dernier, tour='PO')
    M.sort(key=lambda m: (m['date'], m['comp'], m['num']))
    return M


def _complements(M):
    rs, tit = {}, {}
    for m in M:
        if m['tour'] == 'RS':
            for code in (m['dom'], m['ext']):
                rs[('E', m['saison'], code)] = rs.get(('E', m['saison'], code), 0) + 1
        tit[('E', m['saison'], m['num'])] = {f'{code}{k}' for code in (m['dom'], m['ext']) for k in range(5)}
    return {'tit': tit, 'rs': rs}


@pytest.fixture(scope='module')
def regle_j():
    return json.loads((R / 'basket/etude_joueurs.json').read_text(encoding='utf-8'))['stats']


def _lignes(M, regle_j):
    B = P.bases(M, regle_j)
    P.contexte(M, B, _complements(M), None)
    return B


def test_bases_et_contexte_ne_voient_que_le_passe(regle_j):
    A, B = _lignes(_saisons(0), regle_j), _lignes(_saisons(25), regle_j)
    assert len(A['i']) == len(B['i']) > 300
    dernier = A['i'] == A['i'].max()
    assert dernier.sum() >= 10
    for k, x in A.items():
        if isinstance(x, np.ndarray) and x.shape[:1] == (len(dernier),):
            egal = np.isclose(x, B[k], equal_nan=True) if x.dtype.kind == 'f' else (x == B[k])
            egal = egal.reshape(len(dernier), -1).all(axis=1)
            if k == 'v':
                assert egal[~dernier].all() and not egal[dernier].all()         # seul le réel du dernier match change
            else:
                assert egal.all(), k                                             # rien d'autre ne bouge, nulle part


def test_contexte_ce_qu_on_sait_avant_le_match(regle_j):
    M = _saisons()
    B = _lignes(M, regle_j)
    # prévision actuelle : l'algo pour les statistiques retenues par le 748, la moyenne de la saison sinon
    ret = np.array([bool(regle_j[s].get('retenu')) for s in EJ.NOMS])
    assert np.array_equal(B['P0'][:, ret], B['A'][:, ret]) and np.array_equal(B['P0'][:, ~ret], B['T'][:, ~ret])
    t = [k for k in range(len(B['i'])) if B['pid'][k] == 'AAA0']
    s8 = [k for k in t if B['saison'][k] == 2008]
    # nombre de matchs de la saison avant le match ; moyenne de la saison = le témoin du 748
    assert [int(B['ns'][k]) for k in s8][:4] == [0, 1, 2, 3]
    assert B['Np'][s8[0]] == pytest.approx(0.5 * 18)                              # la saison passée pèse moitié moins
    k = s8[5]
    avant = [m for m in M[:B['i'][k]] if m['saison'] == 2008 and 'AAA' in (m['dom'], m['ext'])]
    vals = np.array([v for m in avant for pid, v, _ in m['joueurs']['AAA'] if pid == 'AAA0'])
    assert B['T'][k] == pytest.approx(vals.mean(axis=0))
    assert B['m3'][k] == pytest.approx(vals[-3:].mean(axis=0)) and B['dernier_min'][k] == vals[-1, 0]
    assert B['q10s'][k] == pytest.approx(np.quantile(vals, 0.1, axis=0))
    assert B['tit5'][k] == 1 and B['tits'][k] == 1                                # AAA0 est titulaire
    k6 = next(k for k in range(len(B['i'])) if B['pid'][k] == 'AAA6' and B['ns'][k] > 0)
    assert B['tit5'][k6] == 0
    # phases : tiers de la saison régulière au calendrier, puis « phases suivantes »
    ph = [int(B['phase'][k]) for k in s8]
    assert ph[0] == 0 and 1 in ph and 2 in ph and ph[-1] == 3 and ph == sorted(ph)
    # retour d'absence : AAA3 a manqué 4 matchs de son équipe (2 journées × 2 matchs)
    r3 = [k for k in range(len(B['i'])) if B['pid'][k] == 'AAA3' and B['saison'][k] == 2008]
    assert max(B['manques'][k] for k in r3) == 4 and sum(B['manques'][k] > 0 for k in r3) == 1
    # domicile, équipe, enchaînement, tendance définie à partir de 2w matchs
    assert set(np.unique(B['dom'])) <= {0.0, 1.0} and B['code'][t[0]] == 'AAA'
    assert B['charge'].max() == 1 and B['charge'].min() == 0
    assert (B['d5'][B['ns'] < 10] == 0).all() and (B['d5'][B['ns'] >= 10] != 0).any()
    assert set(np.unique(B['rang'])) <= {0, 1, 2} and B['tr_min'].max() <= len(P.COUPES_MINUTES)
    # séries : minimum des 10 (ou 5) derniers matchs
    kk = s8[-1]
    hist = np.array([v for m in M[:B['i'][kk]] for pid, v, _ in m['joueurs'].get('AAA', []) if pid == 'AAA0'])
    assert B['min10'][kk, 0] == hist[-10:, 1].min() and B['min5'][kk, 2] == hist[-5:, P.IDX['passes']].min()
    assert B['n15'][kk] == 15 and B['cv15'][kk] == pytest.approx((40 * hist[-15:, 1] / hist[-15:, 0]).std(ddof=1)
                                                               / (40 * hist[-15:, 1] / hist[-15:, 0]).mean())


def test_prevoir_783_pret_a_brancher_avec_un_match_a_venir(regle_j):
    M = _saisons()
    eq = json.loads((R / 'basket/etude_possessions.json').read_text(encoding='utf-8'))['candidat']
    futur = {'comp': 'E', 'saison': 2008, 'date': M[-1]['date'] + dt.timedelta(days=3), 'num': 999, 'tour': 'PO',
             'dom': 'AAA', 'ext': 'DDD', 'pd': 0, 'pe': 0, 'stats': None, 'futur': True,
             'joueurs': {c: [(f'{c}{k}', np.zeros(P.NS), f'NOM{k}, {c}') for k in range(7)] for c in ('AAA', 'DDD')}}
    tout = M + [futur]
    # une petite sortie fabriquée : un centre (rétrécissement) et sa fourchette pour les points, une fourchette autour
    # de la valeur actuelle pour les rebonds (forme RM : elle lit aussi la régularité des minutes)
    B = _lignes(M, regle_j)
    B['prof_fin'] = np.full(len(B['i']), -1)
    fit = np.ones(len(B['i']), dtype=bool)
    j, jr = P.IDX['points'], P.IDX['rebonds']
    c, par = P.fam_a(B, j, fit, ('T', 5, 3, 'M'), 'prof_fin')
    z = P.ecart_standardise(c, B['v'][:, j] - c, P.echelle(c, B['v'][:, j] - c, fit))
    r = P.regularite(*P.regularites(B['pid'], z, B['futur'], 10), 5)
    tab = P.apprendre_fourchettes(c, B['v'][:, j] - c, r, None, fit, 'R')
    p0 = B['P0'][:, jr]
    em = P.echelle(B['P0'][:, 0], B['v'][:, 0] - B['P0'][:, 0], fit)
    er = P.echelle(p0, B['v'][:, jr] - p0, fit)
    rr = P.regularite(*P.regularites(B['pid'], P.ecart_standardise(p0, B['v'][:, jr] - p0, er), B['futur'], 10), 5)
    rm = P.regularite(*P.regularites(B['pid'], P.ecart_standardise(B['P0'][:, 0], B['v'][:, 0] - B['P0'][:, 0], em), B['futur'], 10), 5)
    tabr = P.apprendre_fourchettes(p0, B['v'][:, jr] - p0, rr, rm, fit, 'RM')
    mh = P.minutes_modele(B, fit, 1.0, {})
    doc = json.loads(json.dumps({'profils_centres': np.zeros((P.K_PROFILS, 18)).tolist(), 'brancher': {'E': {
        'minutes': {'modele': {'coef': list(mh[1]), 'constante': mh[2]}, 'centre_nouveau': {'famille': 'd', 'penalite': 1.0,
                    'coef': list(mh[1]), 'constante': mh[2]}, 'echelle_actuel': em, 'echelle_nouveau': em},
        'centres': {'points': {'famille': 'a', **par}},
        'fourchettes': {'points': {'centre': 'nouveau', 'demi_vie': 10, 'K': 5, 'echelle': P.echelle(c, B['v'][:, j] - c, fit),
                                   'table': P.table_json(tab), 'affichable_50': True},
                        'rebonds': {'centre': 'actuel', 'demi_vie': 10, 'K': 5, 'echelle': er, 'table': P.table_json(tabr),
                                    'affichable_50': True}}}, 'U': {}}}))
    i_f = len(tout) - 1
    out = P.prevoir_783(tout, regle_j, eq, _complements(M), doc, matchs={i_f})
    assert out and all(k[0] == i_f for k in out) and len(out) == 14       # les 14 joueurs du match à venir
    for (i, pid), d in out.items():
        assert set(d) == {'points', 'rebonds'}
        v, b80, h80, b50, h50, reg, nouveau = d['points']
        assert 0 <= b80 <= b50 <= h50 <= h80 and b80 <= v <= h80 and nouveau == 1 and 0.3 < reg < 3
        assert d['rebonds'][6] == 0 and d['rebonds'][1] <= d['rebonds'][3] <= d['rebonds'][4] <= d['rebonds'][2]
    # le match à venir ne change rien aux lignes d'avant, et tout redonne l'étude : mêmes valeurs que le calcul direct
    tous = P.prevoir_783(tout, regle_j, eq, _complements(M), doc)
    k = max(t for t in range(len(B['i'])) if B['pid'][t] == 'AAA0')
    x = tous[(int(B['i'][k]), 'AAA0')]
    assert x['points'][0] == pytest.approx(c[k], abs=1e-3) and x['points'][5] == pytest.approx(r[k], abs=1e-3)
    F = P.appliquer_fourchettes(tabr, p0[[k]], rr[[k]], rm[[k]])[0]
    assert x['rebonds'][0] == pytest.approx(p0[k]) and x['rebonds'][1:5] == pytest.approx([F[0], F[3], F[1], F[2]], abs=1e-3)
    # sans la clé demandée (compétition sans rien de retenu) : rien
    assert P.prevoir_783(tout, regle_j, eq, _complements(M), {'profils_centres': doc['profils_centres'], 'brancher': {}}) == {}


def test_previsions_inchange_et_ce_que_stats_ligne_rend():
    """Avant le paquet 788, ce test vérifiait que le centre 783 n'était branché nulle part ('prevoir_783' absent de
    previsions.py). Le paquet 788 l'a branché pour les seules (compétition, statistique) validées par
    basket/calibration_788.py : stats_ligne reçoit en plus p783 (la ligne du joueur rendue par prevoir_783). Ce qui
    reste vrai et vérifié ici : sans p783, stats_ligne rend exactement l'affichage d'avant (787 : [valeur, bas, haut,
    0/1] + « 1 fois sur 2 » quand calibrée), et l'ancien calcul existe toujours."""
    src = (R / 'basket/previsions.py').read_text(encoding='utf-8')
    assert 'def stats_ligne(regle_j, d, lignes_saison, comp=None, p783=None, v2=None):' in src and 'def fourchette(Q, c, negatif=False):' in src
    assert "st[s] = [arrondi(d[s]), arrondi(lo), arrondi(hi), 1]" in src
    import previsions as PV
    _, J = PV.regles()
    d = {s: 5.0 for s in J}
    d['temoin'] = [20.0, 14.0] + [2.0] * 16
    L = [[20, 30] + [2] * 16, [20, 1] + [2] * 16]
    for comp in ('E', 'U', None):
        assert PV.stats_ligne(J, d, L, comp) == PV.stats_ligne(J, d, L, comp, None) == PV.stats_ligne(J, d, L, comp, {})


# ------------------------------------------------------------------------------------------------- la sortie
@pytest.fixture(scope='module')
def rap():
    assert SORTIE.exists(), 'basket/etude_precision.json manque : lancer python basket/etude_precision.py'
    return json.loads(SORTIE.read_text(encoding='utf-8'))


def test_sortie_petite_et_complete(rap):
    assert SORTIE.stat().st_size < 300_000
    assert rap['paquet'] == 783 and set(rap['stats']) == {'E', 'U'}
    for c in ('E', 'U'):
        assert list(rap['stats'][c]) == EJ.NOMS
        for s, st in rap['stats'][c].items():
            assert st['centre']['juge']['n'] >= P.SEUIL_N and set(st['fourchettes']) == {'actuel', 'nouveau'}
            assert set(st['centre']['pour_information_familles_sur_la_periode_jugee']) == set(P.FAMILLES)
            assert st['centre']['famille'] in P.FAMILLES
            assert not any(k.startswith('_') for k in st) and not any(k.startswith('_') for k in st['centre'])
    assert rap['donnees']['lignes'] > 150_000


def test_verdicts_conformes_a_la_regle(rap):
    """Chaque verdict écrit se recalcule à partir des mesures écrites, avec la règle (rien d'arrangé à la main)."""
    res = {k: set(v) for k, v in rap['resume'].items()}
    for c in ('E', 'U'):
        for s, st in rap['stats'][c].items():
            ce = st['centre']
            assert ce['verdict'] == P.verdict_centre(ce['juge'], ce['validation'].get('gain_pct')), (c, s)
            # le candidat jugé est bien la famille au meilleur gain de validation
            gv = ce['gains_validation_par_famille']
            assert gv[ce['famille']] == max(gv.values())
            assert (f'{c}:{s}' in res['centre_retenu']) == (ce['verdict'] == 'retenu')
            assert (f'{c}:{s}' in res['centre_petit']) == (ce['verdict'] == 'petit')
            if ce['verdict'] == 'retenu':
                assert ce['juge']['gain_pct'] >= 2 and ce['juge']['gain_pct'] > 3 * ce['juge']['erreur_type_pct']
                assert abs(ce['juge']['biais_candidat']) < 0.3            # le gain ne vient pas d'une valeur visée trop bas
            for nomc, f in st['fourchettes'].items():
                a = f['juge']
                attendu = P.verdict_fourchette(a['candidat'], a['temoin'], a['gain_largeur_moyenne'], a['erreur_type'],
                                               f['validation']['plus_courte'])
                assert f['retenue_80'] == attendu, (c, s, nomc)
                assert (f'{c}:{s}' in res['fourchette_' + nomc]) == f['retenue_80']
                assert f['affichable_50'] == P.dans_cible(a['candidat'], P.CIBLE_50, 'couverture_50')
                if f['retenue_80']:
                    v = [a['candidat']['couverture_80']] + a['candidat']['couverture_80_tranches']
                    assert all(79 <= x <= 82 for x in v) and a['candidat']['largeur_moyenne_80'] < a['temoin']['largeur_moyenne_80']
                assert f['reglage']['demi_vie'] in P.R_DEMI_VIES and f['reglage']['K'] in P.R_K and f['reglage']['forme'] in P.R_FORMES
            # ce qui se branche : la règle à la lettre
            fo = st['fourchettes']
            choix = ('nouveau' if ce['verdict'] == 'retenu' and fo['nouveau']['retenue_80']
                     else 'actuel' if fo['actuel']['retenue_80'] else None)
            assert st['a_brancher'] == {'centre': choix == 'nouveau', 'fourchette': choix}


def test_tables_pretes_a_brancher(rap):
    for c in ('E', 'U'):
        br = rap['brancher'][c]
        attendu_f = {s for s, st in rap['stats'][c].items() if st['a_brancher']['fourchette']}
        attendu_c = {s for s, st in rap['stats'][c].items() if st['a_brancher']['centre']}
        assert set(br.get('fourchettes', {})) == attendu_f and set(br.get('centres', {})) == attendu_c
        assert len(br['minutes']['modele']['coef']) == len(P.VAR_MINUTES)
        for s, fo in br.get('fourchettes', {}).items():
            t = fo['table']
            assert fo['centre'] == rap['stats'][c][s]['a_brancher']['fourchette']
            ncl = 5 if t['forme'] == 'R' else 6
            assert len(t['bornes']) == 9 and np.array(t['q']).shape == (10, ncl, 4) and len(fo['echelle']['echelle']) == 10
            assert (np.diff(np.array(t['q']), axis=2) >= 0).all()
            lo, hi = P.fourchette_783(t, 10.0, 1.0, 1.0, negatif=s == 'evaluation')
            assert lo <= hi
        for s, par in br.get('centres', {}).items():
            assert par['famille'] == rap['stats'][c][s]['centre']['famille']
            if par['famille'] == 'f':
                assert len(par['coef']) == len(P.VAR_COMBINE) and len(par['groupe']) == len(P.COUPES_MINUTES) + 1
        # l'étage « sous le seuil » ne contient que des gains réels mais petits : rien de retenu par la règle
        for s in rap['brancher_si_seuil_0_5'][c].get('centres', {}):
            assert rap['stats'][c][s]['centre']['verdict'] == 'petit' and rap['stats'][c][s]['fourchettes']['nouveau']['retenue_80']
    assert np.array(rap['profils_centres']).shape == (P.K_PROFILS, 18)
    assert rap['variables'] == {'minutes': P.VAR_MINUTES, 'combinaison': P.VAR_COMBINE}


def test_valeurs_sures_series_descriptif_exemples(rap):
    for c in ('E', 'U'):
        vs = rap['valeurs_sures'][c]
        for nom in ('cv', 'r'):
            a, b = vs['juge'][nom], vs['validation'][nom]
            attendu = (a['ecart_inconstants_moins_surs'] >= P.SEUIL_ETIQUETTE
                       and a['ecart_inconstants_moins_surs'] > 3 * a['erreur_type'] and b['ecart_inconstants_moins_surs'] > 0)
            assert a['vaut_quelque_chose'] == attendu and len(a['tiers']) == 3
        S = rap['series'][c]['juge']
        assert len(S) == len(P.SERIES) * len(P.SERIES_L)
        for a, b in zip(S, rap['series'][c]['validation']):
            assert (a['stat'], a['seuil'], a['longueur']) == (b['stat'], b['seuil'], b['longueur'])
            if 'loi_par_decile' in a:
                x, xv = a['loi_par_decile'], b.get('loi_par_decile')
                attendu = bool(a['n'] >= P.SEUIL_SERIE_N and abs(x['ecart_pts']) >= P.SEUIL_SERIE_PTS
                               and abs(x['ecart_pts']) > 3 * x['erreur_type_pts'] and xv is not None
                               and xv['ecart_pts'] * x['ecart_pts'] > 0)
                assert x['la_serie_ajoute'] == attendu
        d = rap['descriptif'][c]
        assert set(d['juge']['phases']['points']) <= {'début de saison régulière', 'milieu', 'fin', 'phases suivantes'}
        assert len(d['juge']['progression']) == 3 and 'tous' in d['juge']['annonces_13_17']
        pl = d['si_les_minutes_etaient_connues']['points']
        assert pl['minutes_connues']['largeur_mediane_80'] < pl['actuelle']['largeur_mediane_80']
        assert 4 <= len(rap['exemples'][c]) <= 7
        for e in rap['exemples'][c]:
            lo, hi = e['fourchette_personnalisee_80']
            l5, h5 = e['fourchette_personnalisee_50']
            assert lo <= l5 <= h5 <= hi and e['tranche'] in rap['lecture']['tranches']
