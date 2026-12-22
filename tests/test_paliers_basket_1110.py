"""1110 (21/12/2026, Lucas : « des paliers total du match, écart et points de chaque équipe, avec le % de l'algo et sa
cote juste ; rien ne s'affiche tant qu'une étude n'a pas validé ») — loi des paliers, monotonie, P(≥ ligne) ≈ 50 %,
ancrage de l'écart sur le %, calibration, règle de validation, absence de fuite, champ conforme au contrat, cj = 1/p,
contrôle d'accès (Plus). Synthétique, sans réseau ; rien n'est écrit dans le dépôt (tmp_path)."""
import json
import math
import pathlib
import re
import sys

import numpy as np
import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
sys.path.insert(0, str(R / 'scripts'))
import paliers_basket as PB  # noqa: E402
import etude_paliers_basket as EPB  # noqa: E402

INTERDITS = r'\b(cotes?|paris?|parier|march[ée]|value|odds|bet|bookmakers?|pinnacle)\b'


def survie_normale(x, sigma):
    return 0.5 * math.erfc(x / (sigma * math.sqrt(2)))


def table_normale(sigma=10.0, n=20000, graine=1):
    return PB.apprendre_quantiles(np.random.default_rng(graine).normal(0, sigma, n))


def etude_jouet(valide=True):
    """Un fichier d'étude minimal : une compétition, tables normales, verdicts au choix."""
    Qt, Qe, Qp = table_normale(17), table_normale(13), table_normale(11)
    return {'regle_id': PB.REGLE, 'competitions': {'N': {
        'bornes_total': [210.0, 220.0],
        'tables': {'total': [Qt] * 3, 'ecart': [Qe] * 3, 'pts_dom': [Qp] * 3, 'pts_ext': [Qp] * 3},
        'valide': {'total': valide, 'ecart': valide, 'pts': valide}}}}


# ------------------------------------------------------------------------------------------------ la loi
def test_loi_quantiles_rend_la_normale_avec_correction_de_continuite():
    Q = table_normale(10.0)
    assert len(Q) == 101 and all(a <= b for a, b in zip(Q, Q[1:]))
    for s in (95, 100, 105, 110):
        attendu = survie_normale(s - 0.5 - 100.0, 10.0)
        assert abs(float(PB.p_au_moins(Q, 100.0, s)) - attendu) < 0.015
    assert PB.apprendre_quantiles([1.0] * 29) is None          # moins de 30 résidus : pas de table


def test_monotonie_et_nombre_de_seuils():
    Q = table_normale(17.0)
    for centre, ligne in ((221.3, 221), (160.2, 160), (199.9, 200)):
        S = PB.seuils(Q, centre, ligne, 5)
        ps = [x['p'] for x in S]
        assert 7 <= len(S) <= 9
        assert [x['s'] for x in S] == sorted(x['s'] for x in S)
        assert all(a >= b for a, b in zip(ps, ps[1:]))           # P décroît avec le seuil
        assert all(PB.P_MIN <= p <= PB.P_MAX for p in ps)
        assert all(x['s'] % 5 == 0 for x in S)


def test_p_au_moins_ligne_proche_de_50():
    Q = table_normale(12.0)
    for c in (80.0, 104.4, 112.7):
        p = float(PB.p_au_moins(Q, c, round(c)))
        assert 0.45 <= p <= 0.56


def test_ecart_ancre_sur_le_pourcentage_et_sans_zero():
    Q = table_normale(13.0)
    for p_dom in (0.12, 0.38, 0.5, 0.627, 0.91):
        d = PB.ancrer(Q, p_dom)
        assert abs(float(PB.p_au_moins(Q, d, 1)) - p_dom) < 0.005
    G = PB.grille(-1, 3, ecart=True)
    assert 0 not in G and 1 in G
    S = PB.seuils(Q, PB.ancrer(Q, 0.6), 2, 3, ecart=True)
    assert 0 not in [x['s'] for x in S]
    assert next(x['p'] for x in S if x['s'] == 1) == 60


# ------------------------------------------------------------------------------------------------ le champ
def test_champ_conforme_au_contrat_et_cote_juste():
    P = PB.paliers('N', 112.4, 108.9, 0.61, 112, 109, etude=etude_jouet())
    assert set(P) == {'regle', 'total', 'ecart', 'pts_dom', 'pts_ext'}
    assert '1110' in P['regle'] and '21/12/2026' in P['regle']
    assert P['total']['ligne_algo'] == 221 and P['ecart']['ligne_algo'] == 3
    assert P['pts_dom']['ligne_algo'] == 112 and P['pts_ext']['ligne_algo'] == 109
    for f in PB.FAMILLES:
        b = P[f]
        assert set(b) == {'ligne_algo', 'seuils', 'valide'} and b['valide'] is True
        assert 7 <= len(b['seuils']) <= 9
        for x in b['seuils']:
            assert set(x) == {'s', 'p', 'cj'}
            assert isinstance(x['s'], int) and isinstance(x['p'], int)
            assert x['cj'] == round(100.0 / x['p'], 2)               # cj = 1/p (du % affiché), 2 décimales
    assert not re.search(INTERDITS, json.dumps(P, ensure_ascii=False), re.I)


def test_bloc_non_valide_rien_a_afficher():
    P = PB.paliers('N', 112.4, 108.9, 0.61, 112, 109, etude=etude_jouet(valide=False))
    for f in PB.FAMILLES:
        assert P[f]['valide'] is False and P[f]['seuils'] == []
        assert not re.search(INTERDITS, P[f]['raison'], re.I)
    assert PB.paliers('E', 80, 78, 0.6, 80, 78, etude=etude_jouet()) is None       # compétition sans table
    assert PB.paliers('N', None, 78, 0.6, 80, 78, etude=etude_jouet()) is None
    assert PB.paliers('N', 80, 78, 1.0, 80, 78, etude=etude_jouet()) is None
    assert PB.paliers('N', 80, 78, 0.6, 80, 78, etude={}) is None


def test_ajouter_seulement_aux_matchs_a_venir_jamais_bloquant():
    b = {'statut': 'a_venir', 'score_dom': 112.0, 'score_ext': 109.0}
    assert PB.ajouter(b, 'N', 112.4, 108.9, 0.61, etude=etude_jouet()) and 'paliers' in b
    t = {'statut': 'termine', 'score_dom': 112.0, 'score_ext': 109.0}
    assert not PB.ajouter(t, 'N', 112.4, 108.9, 0.61, etude=etude_jouet()) and 'paliers' not in t
    x = {'statut': 'a_venir'}
    assert not PB.ajouter(x, 'N', 'a', None, 0.61, etude=etude_jouet()) and 'paliers' not in x


def test_controle_d_acces_plus_seulement():
    import previsions as PE
    m = lambda i, o: {'id': i, 'statut': 'a_venir', 'debut': '2099-01-01T19:00Z', 'p_dom': 61.0, 'score_dom': 112.0,  # noqa: E731
                      'score_ext': 109.0, 'joueurs': {}, 'offert': o,
                      'paliers': PB.paliers('N', 112.4, 108.9, 0.61, 112, 109, etude=etude_jouet())}
    doc = {'matchs': [m('a', True), m('b', False)]}
    L = PE.version_libre(doc, ['a'], '2026-12-21T10:00Z')
    assert 'paliers' in L['matchs'][0] and 'paliers' not in L['matchs'][1]      # offert : tout ; verrouillé : rien
    C = PE.version_compte(doc, ['a'], '2026-12-21T10:00Z')
    assert C['matchs'][1].get('p_dom') == 61.0 and 'paliers' not in C['matchs'][1]   # compte gratuit : le % seul
    assert 'paliers' in doc['matchs'][1]                                            # le complet (Plus) garde tout


def test_branchement_dans_les_generateurs():
    E = (R / 'basket/previsions.py').read_text(encoding='utf-8')
    N = (R / 'basket/nba/previsions_nba.py').read_text(encoding='utf-8')
    assert 'PAL.ajouter(bloc, m[' in E and "'enjeu_proj', 'paliers'" in E
    assert 'PAL.ajouter(b, COMP, pv[' in N


# ------------------------------------------------------------------------------------------------ l'étude (synthétique)
def matchs_jouets(comp='N', sigma_juge=11.0, saisons=range(2014, 2027), n=160, graine=7):
    """Des matchs dont la vraie loi est connue : points = centre + normale (σ = 11), % cohérent avec l'écart."""
    rng = np.random.default_rng(graine)
    L = []
    for s in saisons:
        sig = sigma_juge if s >= EPB.JUGER[0] else 11.0
        for k in range(n):
            cd, ce = rng.normal(110, 4), rng.normal(107, 4)
            pd_, pe = int(round(cd + rng.normal(0, sig))), int(round(ce + rng.normal(0, sig)))
            if pd_ == pe:
                continue
            p = survie_normale(0.5 - (cd - ce), 11.0 * math.sqrt(2))
            L.append(EPB.ligne_match(comp, s, f'{s}-11-{1 + k % 28:02d}T{k:03d}', p, cd, ce, pd_, pe))
    return L


@pytest.fixture(scope='module')
def etude_bonne():
    return EPB.etude(matchs_jouets(n=450), np.random.default_rng(1))['N']


def test_etude_juge_juste_une_loi_juste(etude_bonne):
    """Vraie loi connue : gain de Brier significatif, cohérence ; le verdict suit la règle écrite (la calibration fine
    est vérifiée sur un grand échantillon dans test_loi_apprise_calibree_grand_echantillon)."""
    x = etude_bonne
    for f in EPB.FAMS:
        j = x['juge'][f]
        assert j['n_matchs'] >= 30 and j['gain_brier'] > 0 and j['ic95_gain_brier'][0] > 0
        assert j['non_decroissant'] == 0
        l50 = None if f == 'ecart' else {'obs': j['ligne_algo']['observe_pct'], 'pred': j['ligne_algo']['annonce_pct']}
        anc = [j['ancrage_max_ecart_pts']] if f == 'ecart' else []
        assert x['valide'][f] == EPB.verdict(f, j, l50, 0, anc)[0]
    assert x['juge']['ecart']['ancrage_max_ecart_pts'] <= 1.0
    assert 45 <= x['juge']['total']['ligne_algo']['observe_pct'] <= 55
    assert 45 <= x['juge']['pts']['ligne_algo']['observe_pct'] <= 55
    assert len(x['tables']['total']) == 3 and all(len(q) == 101 for q in x['tables']['total'])


def test_loi_apprise_calibree_grand_echantillon():
    """Tables apprises (EPB.apprendre) sur 6 000 matchs, jugées sur 40 000 matchs neufs, un seuil tiré au hasard par
    match et par famille : calibration à 3 points près (la tolérance de la règle) sur chaque tranche bien remplie."""
    A = matchs_jouets(saisons=range(2016, 2020), n=1500, graine=11)
    T = EPB.apprendre(A)
    rng = np.random.default_rng(12)
    n = 40000
    cd, ce = rng.normal(110, 4, n), rng.normal(107, 4, n)
    pd_, pe = np.round(cd + rng.normal(0, 11, n)), np.round(ce + rng.normal(0, 11, n))
    tot = cd + ce
    tr = np.array([PB.tranche(T['bornes_total'], t) for t in tot])
    for f, centre, reel, pas in (('total', tot, pd_ + pe, 5), ('pts_dom', cd, pd_, 3), ('pts_ext', ce, pe, 3)):
        s = np.round(centre) + pas * rng.integers(-3, 4, n)
        p = np.empty(n)
        for i in range(3):
            k = tr == i
            p[k] = 1 - np.interp(s[k] - 0.5 - centre[k], T['tables'][f][i], PB.NIV, left=0.0, right=1.0)
        y = reel >= s
        b = np.minimum((p * 10).astype(int), 9)
        for t in range(10):
            k = b == t
            if k.sum() >= 2000:
                assert abs(100 * (p[k].mean() - y[k].mean())) <= 3.0, (f, t, p[k].mean(), y[k].mean())


def test_etude_refuse_une_loi_trop_etroite():
    x = EPB.etude(matchs_jouets(sigma_juge=18.0), np.random.default_rng(1))['N']
    assert x['valide']['total'] is False and 'calibration' in x['raisons']['total']
    assert x['valide']['pts'] is False


def test_aucune_fuite_les_saisons_jugees_ne_changent_pas_les_tables():
    L1 = matchs_jouets()
    L2 = [dict(m) for m in L1]
    for m in L2:
        if m['saison'] >= EPB.A_PART:                # 2020-21 et la période jugée : résultats bouleversés
            m['pd'], m['pe'] = m['pd'] + 30, m['pe'] - 5
    a = EPB.etude(L1, np.random.default_rng(1))['N']
    b = EPB.etude(L2, np.random.default_rng(1))['N']
    assert a['bornes_total'] == b['bornes_total'] and a['tables'] == b['tables']
    assert a['n_apprentissage'] == b['n_apprentissage']
    assert b['valide']['total'] is False                         # et le jugement le voit


def test_repere_naif_n_utilise_que_les_jours_d_avant():
    L = [EPB.ligne_match('N', 2016, f'2016-11-{1 + k // 10:02d}', 0.6, 110, 105, 100 + k % 10, 90) for k in range(60)]
    rep = EPB.reperes_naifs(L)
    assert all(r is None for r in rep[:30])
    k = 40                                          # jour 5 : moyenne des 40 matchs des jours 1 à 4 seulement
    attendu = np.mean([[m['pd'] + m['pe'], m['pd'] - m['pe'], m['pd'], m['pe']] for m in L[:40]], axis=0)
    assert np.allclose(rep[k], attendu)
    assert rep[40] == rep[49]                        # même jour : même repère (aucun résultat du jour)


def test_regle_de_validation():
    bon = {'n_matchs': 100, 'calibration': [{'tranche': '40-50 %', 'n': 200, 'ecart': 1.0}], 'gain_brier': 0.01,
           'ic95_gain_brier': [0.004, 0.02]}
    l50 = {'obs': 51.0, 'pred': 50.0}
    assert EPB.verdict('total', bon, l50, 0, [])[0] is True
    assert EPB.verdict('total', dict(bon, n_matchs=29), l50, 0, [])[0] is False                     # n < 30
    assert EPB.verdict('total', dict(bon, calibration=[{'tranche': 'x', 'n': 30, 'ecart': -3.2}]), l50, 0, [])[0] is False
    assert EPB.verdict('total', dict(bon, calibration=[{'tranche': 'x', 'n': 29, 'ecart': -9.0}]), l50, 0, [])[0] is True
    assert EPB.verdict('total', dict(bon, ic95_gain_brier=[-0.001, 0.02]), l50, 0, [])[0] is False   # IC95 touche 0
    assert EPB.verdict('total', dict(bon, gain_brier=-0.001), l50, 0, [])[0] is False
    assert EPB.verdict('total', bon, l50, 2, [])[0] is False                                         # non décroissant
    assert EPB.verdict('total', bon, {'obs': 56.0, 'pred': 55.0}, 0, [])[0] is False                 # ligne hors 45-55
    assert EPB.verdict('pts', bon, {'obs': 50.0, 'pred': 53.5}, 0, [])[0] is False
    assert EPB.verdict('ecart', bon, None, 0, [0.2, 0.4])[0] is True
    assert EPB.verdict('ecart', bon, None, 0, [1.5])[0] is False


def test_mesure_bootstrap_par_match():
    rng = np.random.default_rng(3)
    n = 200
    j = np.repeat(np.arange(n), 5)
    p = np.tile([0.15, 0.35, 0.5, 0.65, 0.85], n)
    y = (rng.random(len(p)) < p).astype(float)
    D = {'j': j, 'p': p, 'pn': np.full(len(p), 0.5), 'y': y}
    m = EPB.mesurer(D, n, np.random.default_rng(4))
    assert m['n_matchs'] == n and m['n_paires'] == 5 * n
    assert m['gain_brier'] > 0 and m['ic95_gain_brier'][0] <= m['gain_brier'] <= m['ic95_gain_brier'][1]
    assert sum(c['n'] for c in m['calibration']) == 5 * n


def test_ecrit_seulement_ou_on_lui_dit(tmp_path, monkeypatch):
    L = matchs_jouets(saisons=range(2014, 2024), n=60)
    monkeypatch.setattr(EPB, 'matchs_europe', lambda brut: [])
    monkeypatch.setattr(EPB, 'matchs_nba', lambda brut, bl: L)
    monkeypatch.setattr(EPB, 'B_BOOT', 50)
    sortie = tmp_path / 'etude.json'
    assert EPB.main([str(sortie)]) == 0
    d = json.loads(sortie.read_text(encoding='utf-8'))
    assert d['regle_id'] == PB.REGLE and 'ÉCRITE AVANT' not in d['regle'] and '21 décembre 2026' in d['regle']
    assert 'N' in d['competitions']


# ------------------------------------------------------------------------------------------------ le fichier commité
def test_fichier_de_l_etude_commite():
    d = json.loads((R / 'basket/etude_paliers_basket.json').read_text(encoding='utf-8'))
    assert d['paquet'] == 1110 and d['regle_id'] == PB.REGLE
    assert d['decoupage']['juger'] == [2021, 2025] and d['decoupage']['a_part'] == 2020
    for c in ('E', 'U', 'N'):
        x = d['competitions'][c]
        assert set(x['valide']) == {'total', 'ecart', 'pts'}
        for f in PB.FAMILLES:
            assert len(x['tables'][f]) == 3
            for q in x['tables'][f]:
                assert len(q) == 101 and all(a <= b for a, b in zip(q, q[1:]))
        for f in EPB.FAMS:                                   # le verdict suit bien les chiffres jugés
            j = x['juge'][f]
            assert x['valide'][f] == j['valide']
            if j['valide']:
                assert j['n_matchs'] >= 30 and j['ic95_gain_brier'][0] > 0
                assert all(abs(t['ecart']) <= 3 for t in j['calibration'] if t['n'] >= 30)
    assert not re.search(INTERDITS, json.dumps(d, ensure_ascii=False), re.I)
