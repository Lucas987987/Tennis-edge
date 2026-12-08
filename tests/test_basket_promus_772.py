"""772 : clubs arrivants — héritage des notes d'une compétition à l'autre, règle écrite avant."""
import datetime as dt
import json
import pathlib
import sys

import numpy as np
import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import etude_possessions as EP  # noqa: E402
import etude_promus as P  # noqa: E402


# ------------------------------------------------------------------------------------------------- petit faux jeu
def _stats(pts, m3=8, lf=15, to=12):
    return {'Minutes': '200:00', 'Points': pts, 'FieldGoalsMade2': 20, 'FieldGoalsAttempted2': 40, 'FieldGoalsMade3': m3,
            'FieldGoalsAttempted3': 22, 'FreeThrowsMade': lf, 'FreeThrowsAttempted': 20, 'OffensiveRebounds': 10,
            'DefensiveRebounds': 25, 'Turnovers': to}


def _match(comp, saison, jour, dom, ext, pd, pe, num=1, tour='RS'):
    return {'comp': comp, 'saison': saison, 'date': dt.date(saison, 10, 1) + dt.timedelta(days=jour), 'num': num,
            'tour': tour, 'dom': dom, 'ext': ext, 'pd': pd, 'pe': pe, 'stats': (_stats(pd), _stats(pe, m3=10, to=14))}


def _jeu():
    """EuroCup 2015 : FOR (très fort) bat tout le monde. EuroLeague 2015 : AAA, BBB, CCC. En 2016, FOR monte en
    EuroLeague ; NEU (jamais vu) y arrive aussi ; BBB descend en EuroCup ; en 2018, FOR revient en EuroCup."""
    M = []
    n = 0
    for k in range(8):
        for d, e, a, b in (('FOR', 'DDD', 99, 70), ('EEE', 'FOR', 68, 95), ('DDD', 'EEE', 80, 78)):
            n += 1
            M.append(_match('U', 2015, 3 * k, d, e, a, b, num=n))
        for d, e, a, b in (('AAA', 'BBB', 85, 80), ('BBB', 'CCC', 79, 83), ('CCC', 'AAA', 82, 81)):
            n += 1
            M.append(_match('E', 2015, 3 * k + 1, d, e, a, b, num=n))
    for s in (2016, 2017):
        for k in range(4):
            for d, e, a, b in (('FOR', 'AAA', 88, 80), ('CCC', 'FOR', 79, 84), ('NEU', 'AAA', 70, 86), ('CCC', 'NEU', 90, 75)):
                n += 1
                M.append(_match('E', s, 3 * k, d, e, a, b, num=n))
            for d, e, a, b in (('BBB', 'DDD', 86, 80), ('EEE', 'BBB', 77, 85)):
                n += 1
                M.append(_match('U', s, 3 * k + 1, d, e, a, b, num=n))
    for k in range(3):
        n += 1
        M.append(_match('U', 2018, 3 * k, 'FOR', 'DDD', 90, 80, num=n))
        n += 1
        M.append(_match('E', 2018, 3 * k, 'AAA', 'CCC', 84, 80, num=n))
    M.sort(key=lambda m: (m['date'], m['comp'], m['num']))
    return M


# ------------------------------------------------------------------------------------------------- la règle
def test_regle_dans_l_en_tete():
    s = (R / 'basket/etude_promus.py').read_text(encoding='utf-8')
    tete = s[:s.index('import datetime')]
    for x in ('AVANT tout calcul', 'elle ne bouge plus', 'DERNIÈRES notes connues', "compétition d'ORIGINE", "compétition d'ARRIVÉE",
              'Décalage de niveau', 'k = 0,5, 0,75, 1,0 × w = 2, 5, 10', '2015-16 → 2019-20 SEULEMENT',
              '2020-21 + 2021-22 → 2025-26', 'UNE SEULE FOIS', 'DÉJÀ servi', 'plus de 3 erreurs types au lieu', 'au moins 250 matchs concernés',
              'ne sera pas baissé', 'gain ≥ 0,01', 'gain ≥ −0,0005', 'plus de la moitié des clubs',
              'Chaque compétition est décidée séparément', 'aucune cote', "previsions.py n'est pas touché", 'CALENDRIER'):
        assert x in tete, x
    assert tete.index('RÈGLE') < tete.index('Usage')
    assert 'cote' not in s[s.index('import datetime'):] and 'marché' not in s


def test_constantes_de_la_regle():
    assert P.COMMUN == (24, 0.5, 5, 0.02, 1.2)
    assert P.VALIDATION == (2015, 2019) and P.JUGER == (2020, 2025)
    assert P.GRILLE_K == (0.5, 0.75, 1.0) and P.GRILLE_W == (2, 5, 10)
    assert P.N_PREMIERS is None and P.SEUIL_N == 250 and P.SEUIL_GAIN == 0.01
    assert P.SEUIL_ERREURS_TYPES == 3 and P.SEUIL_ENSEMBLE == -0.0005


def test_verdict_suit_la_regle():
    bon = {'n': 280, 'gain': 0.02, 'erreur_type': 0.005}
    val = {'n': 400, 'gain': 0.01}
    ens = {'n': 2000, 'gain': 0.003}
    assert P.verdict(bon, val, ens, 6, 8)[0] is True
    assert P.verdict(dict(bon, n=249), val, ens, 6, 8)[0] is False                 # sous 250 : jamais retenu
    assert P.verdict(dict(bon, gain=0.009, erreur_type=0.001), val, ens, 6, 8)[0] is False
    assert P.verdict(dict(bon, erreur_type=0.007), val, ens, 6, 8)[0] is False     # pas 3 erreurs types
    assert P.verdict(bon, dict(val, gain=0.0), ens, 6, 8)[0] is False              # validation : même sens exigé
    assert P.verdict(bon, val, ens, 4, 8)[0] is False                              # la moitié des clubs ne suffit pas
    assert P.verdict(bon, val, dict(ens, gain=-0.001), 6, 8)[0] is False           # perte sur l'ensemble
    assert P.verdict(bon, val, dict(ens, gain=-0.0004), 6, 8)[0] is True
    assert P.verdict({'n': 0}, val, ens, 0, 0)[0] is False


# ------------------------------------------------------------------------------------------------- conversion
LO = {'ppp': 1.00, 'rythme': 70.0, 'parts': np.array([0.30, 0.50, 0.20])}
LA = {'ppp': 1.10, 'rythme': 77.0, 'parts': np.array([0.36, 0.44, 0.20])}
NOTES = {'att': 1.10, 'def': 0.95, 'rythme': 73.5, 'parts': np.array([0.33, 0.47, 0.20])}


def test_conversion_a_l_echelle_d_arrivee():
    d = P.convertir(NOTES, LO, LA, 1.0)
    assert d['att'] == pytest.approx(1.10 * 1.10) and d['def'] == pytest.approx(1.10 * 0.95)
    assert d['rythme'] == pytest.approx(77.0 * 1.05)
    brut = LA['parts'] * NOTES['parts'] / LO['parts']
    assert np.allclose(d['parts'], brut / brut.sum()) and d['parts'].sum() == pytest.approx(1.0)


def test_conversion_k_ramene_vers_la_moyenne_et_decalage():
    d = P.convertir(NOTES, LO, LA, 0.5)
    assert d['att'] == pytest.approx(1.10 * 1.05) and d['def'] == pytest.approx(1.10 * 0.975)
    assert d['rythme'] == pytest.approx(77.0 * 1.025)
    z = P.convertir(NOTES, LO, LA, 0.0)                                            # k = 0 : la moyenne d'arrivée
    assert z['att'] == pytest.approx(1.10) and z['rythme'] == pytest.approx(77.0) and np.allclose(z['parts'], LA['parts'])
    d = P.convertir(NOTES, LO, LA, 0.5, (-0.04, 0.03))                             # un club d'EuroCup pèse moins en EuroLeague
    assert d['att'] == pytest.approx(1.10 * (1.05 - 0.04)) and d['def'] == pytest.approx(1.10 * (0.975 + 0.03))
    m = P.convertir({'att': 1.0, 'def': 1.0, 'rythme': 70.0, 'parts': LO['parts']}, LO, LO, 1.0)   # club moyen, même ligue
    assert m['att'] == pytest.approx(1.0) and np.allclose(m['parts'], LO['parts'])


# ------------------------------------------------------------------------------------------------- héritage
def test_sans_heritage_rien_ne_change():
    M = _jeu()
    a = EP.possessions_simulees(M, 24, 0.5, 5, 0.02)
    b = EP.possessions_simulees(M, 24, 0.5, 5, 0.02, heritage=None)
    J = []
    c = EP.possessions_simulees(M, 24, 0.5, 5, 0.02, heritage=P.heritage(1.0, 5, journal=J, appliquer=False))
    for x, y_, z in zip(a, b, c):
        assert (x is None) == (y_ is None) == (z is None)
        if x is not None:
            assert x[:3] == y_[:3] == z[:3]
    assert J


def test_arrivees_et_sources():
    M = _jeu()
    J = []
    EP.possessions_simulees(M, 24, 0.5, 5, 0.02, heritage=P.heritage(1.0, 5, journal=J, appliquer=False))
    A = {(a['comp'], a['saison'], a['club']): a for a in J if a['saison'] >= 2016}
    assert set(A) == {('E', 2016, 'FOR'), ('E', 2016, 'NEU'), ('U', 2016, 'BBB'), ('U', 2018, 'FOR')}
    assert A[('E', 2016, 'FOR')]['source'] == 'U' and A[('E', 2016, 'FOR')]['source_saison'] == 2015
    assert A[('E', 2016, 'FOR')]['rel_att'] > 1.05 and A[('E', 2016, 'FOR')]['rel_def'] < 0.95
    assert A[('E', 2016, 'NEU')]['source'] is None                                 # jamais vu : rien à hériter
    assert A[('U', 2016, 'BBB')]['source'] == 'E'
    assert A[('U', 2018, 'FOR')]['source'] == 'E' and A[('U', 2018, 'FOR')]['source_saison'] == 2017   # la plus récente
    c = P.compter(M, J, (2016, 2018))
    assert c['E']['2016-17'] == [4, 2, 1, 0, 1] and c['U']['2016-17'] == [3, 1, 1, 0, 0]
    assert c['U']['2018-19'] == [2, 1, 1, 0, 0]


def test_heritage_donne_un_depart_au_club_qui_monte():
    M = _jeu()
    T = EP.possessions_simulees(M, 24, 0.5, 5, 0.02)
    H = EP.possessions_simulees(M, 24, 0.5, 5, 0.02, heritage=P.heritage(1.0, 10))
    i = next(k for k, m in enumerate(M) if m['comp'] == 'E' and m['saison'] == 2016 and m['dom'] == 'FOR')
    assert T[i] is None                                                            # le témoin n'a aucune note pour FOR
    assert H[i] is not None and H[i][0] > 0.6                                      # P reprend sa note d'EuroCup : favori
    j = next(k for k, m in enumerate(M) if m['comp'] == 'E' and m['saison'] == 2016 and m['ext'] == 'FOR')
    assert H[j][0] < T[j][0]                                                       # FOR à l'extérieur : domicile moins favori
    # avec un gros décalage défavorable, le même club n'est plus favori
    D = EP.possessions_simulees(M, 24, 0.5, 5, 0.02, heritage=P.heritage(1.0, 10, {('U', 'E'): (-0.3, 0.3)}))
    assert D[i][0] < 0.5 < H[i][0]
    # les matchs sans club héritier sont inchangés (EuroLeague 2015, et NEU–AAA / CCC–NEU avant que FOR ne les croise… non : tout 2015)
    for k, m in enumerate(M):
        if m['saison'] == 2015:
            assert (T[k] is None and H[k] is None) or T[k][:3] == H[k][:3]
    # poids plus faible = départ plus près de la moyenne
    H2 = EP.possessions_simulees(M, 24, 0.5, 5, 0.02, heritage=P.heritage(1.0, 2))
    assert 0.5 < H2[i][0] < H[i][0]


def test_notes_posees_valent_la_conversion():
    """Les notes de départ posées dans le modèle = convertir(...) avec le poids w."""
    eq = {('U', 'XXX'): {n: EP.Moy() for n in ('att', 'def', 'rythme', 'parts')}}
    lg = {c: {'ppp': EP.Moy(), 'rythme': EP.Moy(), 'parts': EP.Moy()} for c in 'EU'}
    for c, L in ((('U'), LO), ('E', LA)):
        lg[c]['ppp'].ajouter(L['ppp'], 1.0)
        lg[c]['rythme'].ajouter(L['rythme'], 1.0)
        lg[c]['parts'].ajouter(L['parts'], 1.0)
    S = eq[('U', 'XXX')]
    for _ in range(10):
        S['att'].ajouter(1.2, 1.0)
        S['def'].ajouter(0.9, 1.0)
        S['rythme'].ajouter(77.0, 1.0)
        S['parts'].ajouter([0.36, 0.44, 0.20], 1.0)
    P.heritage(0.5, 5, {('U', 'E'): (-0.02, 0.01)})(eq, lg, {'U': 2016, 'E': 2017}, {('U', 'XXX'): 2016}, 'E', 'XXX', 2017, 0.5, 5)
    # note source : 10 matchs × 0,5 (une saison écoulée) = poids 5, mélangés à 5 de moyenne → à mi-chemin
    att_src, def_src = (1.2 + 1.0) / 2, (0.9 + 1.0) / 2
    E = eq[('E', 'XXX')]
    assert E['att'].w == 5.0 and float(E['att'].s) / 5 == pytest.approx(1.10 * (1 + 0.5 * (att_src - 1) - 0.02))
    assert float(E['def'].s) / 5 == pytest.approx(1.10 * (1 + 0.5 * (def_src - 1) + 0.01))
    assert float(E['rythme'].s) / 5 == pytest.approx(77.0 * (1 + 0.5 * (73.5 / 70 - 1)))
    assert (E['parts'].s / 5).sum() == pytest.approx(1.0)
    assert S['att'].w == 10.0                                                      # la source n'est pas modifiée


def test_decalage_appris():
    arr = [{'comp': 'E', 'saison': 2016, 'club': 'A', 'source': 'U', 'rel_att': 1.10, 'rel_def': 0.90},
           {'comp': 'E', 'saison': 2017, 'club': 'B', 'source': 'U', 'rel_att': 1.00, 'rel_def': 1.00},
           {'comp': 'E', 'saison': 2021, 'club': 'C', 'source': 'U', 'rel_att': 1.50, 'rel_def': 0.50},   # hors validation
           {'comp': 'E', 'saison': 2016, 'club': 'D', 'source': 'E', 'rel_att': 1.50, 'rel_def': 0.50},   # retour : pas de décalage
           {'comp': 'E', 'saison': 2016, 'club': 'F', 'source': None}]
    reel = {('E', 2016, 'A'): (1.02, 1.00, 30), ('E', 2017, 'B'): (0.96, 1.04, 10), ('E', 2021, 'C'): (2.0, 2.0, 30),
            ('E', 2016, 'D'): (2.0, 2.0, 30)}
    dec, nb = P.apprendre_decalage(arr, reel, 0.5)
    assert nb == {('U', 'E'): 2}
    assert dec[('U', 'E')][0] == pytest.approx((30 * (0.02 - 0.05) + 10 * -0.04) / 40)
    assert dec[('U', 'E')][1] == pytest.approx((30 * (0.00 + 0.05) + 10 * 0.04) / 40)


def test_concernes_et_gain():
    M = _jeu()
    J = []
    EP.possessions_simulees(M, 24, 0.5, 5, 0.02, heritage=P.heritage(1.0, 5, journal=J, appliquer=False))
    C = P.concernes(M, J)
    for m, L in zip(M, C):
        if m['saison'] == 2017 or (m['comp'] == 'E' and 'FOR' not in (m['dom'], m['ext'])):
            assert L == [] or m['saison'] == 2015                                  # NEU n'hérite pas ; 2017 n'est plus une arrivée
        if m['comp'] == 'E' and m['saison'] == 2016 and 'FOR' in (m['dom'], m['ext']):
            assert L == ['FOR']
    assert sum(bool(L) for m, L in zip(M, P.concernes(M, J, 2)) if m['saison'] == 2016 and m['comp'] == 'E') == 2
    g = P.gain([0.1, 0.3, float('nan')])
    assert g['n'] == 2 and g['gain'] == pytest.approx(0.2) and g['erreur_type'] == pytest.approx(0.1)


# ------------------------------------------------------------------------------------------------- sortie
def test_sortie_coherente():
    f = R / 'basket/etude_promus.json'
    assert f.stat().st_size < 60_000
    d = json.loads(f.read_text(encoding='utf-8'))
    assert d['paquet'] == 772 and d['temoin']['demi_vie'] == 24
    assert len(d['grille']) == 9 and d['choisi']['k'] in P.GRILLE_K and d['choisi']['w'] in P.GRILLE_W
    best = max(d['grille'], key=lambda e: e['validation_concernes']['gain'])
    assert (best['k'], best['w']) == (d['choisi']['k'], d['choisi']['w'])
    for c in ('E', 'U'):
        x = d['par_competition'][c]
        ok, raison = P.verdict(x['juge_concernes'], x['validation_concernes'], x['juge_ensemble'],
                               x['clubs_gain_positif'], x['clubs_arrivants_juges'])
        assert x['retenu'] is ok and x['raison'] == raison
        assert (c in d['retenus']) == ok
        assert x['juge_concernes']['n'] <= x['juge_ensemble']['n']
        j = x['juge_concernes']
        assert j['gain'] == pytest.approx(j['log_loss_temoin'] - j['log_loss_heritage'], abs=2e-5)
        for s, ligne in d['clubs_arrivants']['par_competition'][c].items():
            assert len(ligne) == 5 and ligne[1] == ligne[2] + ligne[3] + ligne[4] and ligne[1] <= ligne[0], s
    assert 'cote' not in json.dumps(d, ensure_ascii=False)
