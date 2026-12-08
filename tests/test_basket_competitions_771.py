"""769 : EuroLeague et EuroCup analysées séparément — descriptif + étude « réglages séparés », règle écrite avant."""
import datetime as dt
import json
import pathlib
import sys

import numpy as np

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import etude_competitions as C  # noqa: E402


# ------------------------------------------------------------------------------------------------- petit faux jeu
def _stats(pts, t3=20, to=12):
    return {'Minutes': '200:00', 'Points': pts, 'FieldGoalsMade2': 20, 'FieldGoalsAttempted2': 40, 'FieldGoalsMade3': 8,
            'FieldGoalsAttempted3': t3, 'FreeThrowsMade': 15, 'FreeThrowsAttempted': 20, 'OffensiveRebounds': 10,
            'DefensiveRebounds': 25, 'TotalRebounds': 35, 'Turnovers': to, 'FoulsCommited': 20}


def _joueurs(code, n_long, pts):
    """n_long joueurs à 25 minutes, 2 joueurs à 5 minutes."""
    L = []
    for k in range(n_long + 2):
        v = np.zeros(18)
        v[0], v[1] = (25.0, pts) if k < n_long else (5.0, 0.0)
        L.append((f'{code}{k}', v, f'JOUEUR {code}{k}'))
    return L


def _match(comp, saison, jour, dom, ext, pd, pe, tour='RS', prol=False, num=1):
    return {'comp': comp, 'saison': saison, 'date': dt.date(saison, 10, 1) + dt.timedelta(days=jour), 'num': num,
            'tour': tour, 'dom': dom, 'ext': ext, 'pd': pd, 'pe': pe, 'stats': (_stats(pd), _stats(pe, t3=30)),
            'prol': prol, 'affluence': 9000 if comp == 'E' else 3000,
            'joueurs': {dom: _joueurs(dom, 9 if comp == 'E' else 8, 10 + jour % 3), ext: _joueurs(ext, 9 if comp == 'E' else 8, 8)}}


def _jeu():
    M = []
    for s in (2021, 2022):
        # EuroLeague : 6 matchs de saison régulière (domicile gagne 4 fois), enchaînements à 2 jours, puis un Final Four
        for k, (d, e, a, b) in enumerate([('AAA', 'BBB', 90, 70), ('BBB', 'AAA', 80, 75), ('AAA', 'CCC', 85, 80),
                                          ('CCC', 'BBB', 70, 90), ('BBB', 'CCC', 88, 60), ('CCC', 'AAA', 77, 79)]):
            M.append(_match('E', s, 2 * k, d, e, a, b, num=k + 1))
        M.append(_match('E', s, 200, 'AAA', 'BBB', 81, 80, tour='FF', prol=True, num=7))
        # EuroCup : 3 matchs, un par semaine ; XXX n'arrive qu'en 2022 (et AAA y jouait en 2021 : elle « monte » ensuite)
        clubs = ('DDD', 'EEE', 'AAA' if s == 2021 else 'XXX')
        for k, (d, e, a, b) in enumerate([(clubs[0], clubs[1], 100, 70), (clubs[1], clubs[2], 60, 90), (clubs[2], clubs[0], 85, 84)]):
            M.append(_match('U', s, 7 * k + 1, d, e, a, b, num=k + 1))
    M.sort(key=lambda m: (m['date'], m['comp'], m['num']))
    return M


# ------------------------------------------------------------------------------------------------- la règle
def test_regle_dans_l_en_tete():
    s = (R / 'basket/etude_competitions.py').read_text(encoding='utf-8')
    tete = s[:s.index('import datetime')]
    for x in ('AVANT tout calcul', '2015-16 → 2019-20', '2020-21 + 2021-22 → 2025-26', 'UNE SEULE FOIS', 'DÉJÀ servi',
              'plus de 3 erreurs types au lieu de 2', 'au moins 1 000 matchs', 'au moins 1 000 cas', 'on ne baisse pas le seuil',
              'gain ≥ 0,001', 'PAS contre le témoin', 'Chaque compétition est décidée séparément', 'NON réduite',
              "basket/previsions.py n'est pas touché", 'Aucune cote'):
        assert x in tete, x
    assert tete.index('RÈGLE') < tete.index('Usage')


def test_constantes_de_la_regle():
    assert C.JUGER_B == (2020, 2025) and C.VALIDATION == (2015, 2019)
    assert C.SEUIL_N == 1000 and C.SEUIL_GAIN == 0.001 and C.SEUIL_ERREURS_TYPES == 3
    assert C.COMMUN_EQUIPE == (24, 0.5, 5, 0.02, 1.2)
    assert len(C.GRILLE_EQUIPE) * len(C.PENTES) == 400 and C.COMMUN_EQUIPE[:4] in C.GRILLE_EQUIPE      # grille du 747
    assert len(C.GRILLE_JOUEURS) == 12                                                                # grille du 748
    assert 2020 not in C.DESCRIPTIF and C.DESCRIPTIF[0] == 2015 and C.DESCRIPTIF[-1] == 2025


def test_verdict_suit_la_regle():
    bon = {'n': 1500, 'gain': 0.004, 'erreur_type': 0.001}
    val = {'n': 900, 'gain': 0.002}
    assert C.verdict(False, bon, val)[0] is True
    assert C.verdict(True, bon, val)[0] is False                                       # mêmes réglages : rien à juger
    assert C.verdict(False, dict(bon, n=999), val)[0] is False                         # sous 1000 : jamais retenu
    assert C.verdict(False, dict(bon, erreur_type=0.0015), val)[0] is False            # 2,7 erreurs types : pas assez
    assert C.verdict(False, dict(bon, gain=0.0009, erreur_type=0.0001), val)[0] is False
    assert C.verdict(False, bon, {'n': 900, 'gain': -0.001})[0] is False               # sens contraire sur la validation
    j = {'n': 5000, 'gain_pct': 0.3, 'erreur_type_pct': 0.05}
    assert C.verdict_joueurs(False, j, {'gain_pct': 0.1})[0] is True
    assert C.verdict_joueurs(False, dict(j, gain_pct=0.09), {'gain_pct': 0.1})[0] is False      # < 0,1 % d'EAM
    assert C.verdict_joueurs(False, dict(j, erreur_type_pct=0.11), {'gain_pct': 0.1})[0] is False


def test_gains():
    g = C.gain_paires([0.01, 0.03, 0.02, 0.02])
    assert g['n'] == 4 and abs(g['gain'] - 0.02) < 1e-9 and g['erreur_type'] > 0
    assert C.gain_paires([]) == {'n': 0}
    ec, es = np.array([2.0, 2.0, 2.0, 2.0], dtype=np.float32), np.array([1.0, 2.0, 2.0, 1.0], dtype=np.float32)
    e = C.gain_eam(ec, es, np.array([7, 7, 9, 9]))
    assert e['n'] == 4 and e['matchs'] == 2 and abs(e['gain_pct'] - 25.0) < 1e-6 and e['eam_commun'] == 2.0
    assert e['erreur_type_pct'] == 0.0                                                 # les deux matchs gagnent autant


# ------------------------------------------------------------------------------------------------- descriptif
def test_mesures_d_un_match():
    m = _match('E', 2021, 0, 'AAA', 'BBB', 90, 70)
    d = C.mesures(m)
    assert d['victoire_domicile_pct'] == 100.0 and d['ecart_domicile'] == 20 and d['points_match'] == 160
    assert d['plus_de_15_points_pct'] == 100.0 and d['prolongation_pct'] == 0.0
    # possessions : (40+20) + 0,44×20 − 10 + 12 = 70,8 et (40+30) + 8,8 − 10 + 12 = 80,8 → moyenne 75,8
    assert abs(d['possessions_40min'] - 75.8) < 1e-9
    assert abs(d['part_tirs_3_pct'] - 100 * 50 / 130) < 1e-9
    assert abs(d['rebonds_offensifs_pct'] - 100 * 20 / 70) < 1e-9
    assert abs(d['pertes_100_possessions'] - 100 * 24 / (2 * 75.8)) < 1e-9
    assert d['rotation_plus_10min'] == 9 and d['affluence'] == 9000
    neutre = C.mesures(_match('E', 2021, 0, 'AAA', 'BBB', 90, 70, tour='FF'))
    assert 'victoire_domicile_pct' not in neutre and neutre['points_match'] == 160    # terrain neutre : pas d'avantage


def test_descriptif_par_competition():
    M = _jeu()
    D = C.decrire(M, saisons=(2021, 2022))
    e, u = D['E']['total'], D['U']['total']
    assert e['victoire_domicile_pct'][2] == 12 and e['points_match'][2] == 14          # Final Four hors avantage du terrain
    assert abs(e['victoire_domicile_pct'][0] - 100 * 4 / 6) < 0.01
    assert abs(e['prolongation_pct'][0] - 100 / 7) < 0.01 and u['prolongation_pct'][0] == 0
    assert e['rotation_plus_10min'][0] == 9 and u['rotation_plus_10min'][0] == 8
    assert e['affluence'][0] == 9000 and u['affluence'][0] == 3000
    assert set(D['E']['par_saison']) == {'2021', '2022'}
    assert D['E']['par_saison']['2021']['points_match'][2] == 7
    assert e['ecart_type_des_ecarts'][0] > 0
    x = D['difference_E_moins_U']['points_match']
    assert abs(x['difference'] - (x['E'] - x['U'])) < 2e-3 and 'z' in x
    assert C.resume([]) == [None, None, 0] and C.resume([1, 3]) == [2.0, 1.0, 2]


def test_phases_et_calendrier():
    M = _jeu()
    PH = C.phases(M)
    e21 = [p for m, p in zip(M, PH) if m['comp'] == 'E' and m['saison'] == 2021]
    assert e21 == ['debut', 'debut', 'milieu', 'milieu', 'fin', 'fin', 'finales']
    rep = C.repos(M)
    premier = next(r for m, r in zip(M, rep) if m['comp'] == 'E' and m['saison'] == 2021)
    assert premier == (None, None)
    cal = C.calendrier(M, saisons=(2021, 2022))
    assert cal['E']['moins_de_3_jours_pct'][0] > 30 and cal['U']['moins_de_3_jours_pct'][0] == 0     # EuroLeague enchaîne
    assert cal['U']['jours_mediane'] >= 7
    assert 'les_deux_enchainent' in cal['E']['resultat_domicile_selon_enchainement']


def test_regularite_et_passages():
    M = _jeu()
    reg = C.regularite(M, saisons=(2021, 2022), min_matchs=2, min_minutes=10)
    assert reg['E']['total']['ecart_type_minutes'][0] == 0                            # toujours 25 minutes
    assert reg['E']['total']['ecart_type_points'][0] > 0                              # les points, eux, varient
    assert reg['E']['total']['minutes_moyennes'][0] == 25
    P = [0.6] * len(M)
    pas = C.passages(M, P, saisons=(2022,), juge=(2021, 2022))
    assert pas['U']['clubs_saisons'] == 3 and pas['U']['clubs_arrivants_pct'] == 33.3  # XXX arrive en EuroCup en 2022
    assert pas['E']['clubs_arrivants_pct'] == 0.0
    assert pas['U']['algo_actuel_avec_un_club_arrivant']['log_loss'][2] == 2
    assert pas['U']['algo_actuel_sans_club_arrivant']['log_loss'][2] == 1
    fil = C.au_fil_de_la_saison(M, P, saisons=(2021, 2022), juge=(2021, 2022))
    assert fil['E']['finales']['matchs'] == 2 and fil['E']['finales']['victoire_domicile_pct'] is None
    assert fil['E']['debut']['algo_actuel']['log_loss'][2] == 4
    assert abs(fil['E']['ensemble']['algo_actuel']['domicile_annonce_pct'] - 60) < 1e-9


def test_etude_equipe_sur_le_faux_jeu(monkeypatch):
    """La mécanique de la partie B tourne (grille réduite ici pour la vitesse du test seulement)."""
    monkeypatch.setattr(C, 'GRILLE_EQUIPE', [(24, 0.5, 5, 0.02), (8, 0.75, 2, 0.04)])
    monkeypatch.setattr(C, 'VALIDATION', (2021, 2021))
    monkeypatch.setattr(C, 'JUGER_B', (2022, 2022))
    out, P = C.etude_equipe(_jeu(), journal=lambda *a, **k: None)
    assert len(P) == len(_jeu()) and out['commun']['demi_vie'] == 24
    for c in ('E', 'U'):
        x = out['par_competition'][c]
        assert x['retenu'] is False and x['juge']['n'] < 1000                         # 7 matchs : jamais retenu
        assert x['validation'].get('gain', 0) >= 0                                    # le séparé est le meilleur en validation
        if not x['identique_au_commun']:
            assert 'moins de 1000' in x['raison']


def test_ecriture_compacte(tmp_path):
    f = tmp_path / 'x.json'
    C.ecrire({'a': {'b': [1.5, None, 3]}, 'c': ['x', 'y']}, str(f))
    s = f.read_text(encoding='utf-8')
    assert json.loads(s) == {'a': {'b': [1.5, None, 3]}, 'c': ['x', 'y']} and '[1.5, null, 3]' in s


# ------------------------------------------------------------------------------------------------- la sortie
def test_sortie_coherente():
    f = R / 'basket/etude_competitions.json'
    r = json.loads(f.read_text(encoding='utf-8'))
    assert f.stat().st_size < 200_000 and r['paquet'] == 769
    A, B = r['descriptif'], r['etude']
    assert '2020-21' not in A['saisons'] and A['saisons'][0] == '2015-16' and A['saisons'][-1] == '2025-26'
    for c in ('E', 'U'):
        t = A['matchs'][c]['total']
        assert 40 < t['victoire_domicile_pct'][0] < 80 and 60 < t['possessions_40min'][0] < 85
        assert t['points_match'][2] == sum(x['points_match'][2] for x in A['matchs'][c]['par_saison'].values())
        assert set(A['au_fil_de_la_saison'][c]) == {'debut', 'milieu', 'fin', 'finales', 'ensemble'}
        assert A['calendrier'][c]['moins_de_3_jours_pct'][2] > 1000
        x = B['modele_equipe']['par_competition'][c]
        ok, _ = C.verdict(x['identique_au_commun'], x['juge'], x['validation'])
        assert ok == x['retenu']                                                      # le verdict écrit = la règle
        assert x['validation']['gain'] >= 0
        if x['identique_au_commun']:
            assert x['juge']['gain'] == 0 and x['separe'] == B['modele_equipe']['commun']
        assert (c in B['retenus']['modele_equipe']) == x['retenu']
    assert B['modele_equipe']['commun'] == {'demi_vie': 24, 'reduction': 0.5, 'poids_moyenne': 5, 'avantage': 0.02, 'pente': 1.2}
    commun = json.loads((R / 'basket/etude_joueurs.json').read_text(encoding='utf-8'))['stats']
    assert set(B['modele_joueurs']) == set(commun) and len(commun) == 18
    retenus = {(x['statistique'], x['competition']) for x in B['retenus']['modele_joueurs']}
    for s, x in B['modele_joueurs'].items():
        assert x['commun'] == {k: commun[s]['reglage'][k] for k in ('demi_vie', 'poids_minutes', 'adversaire')}
        assert x['utilise_par_le_site'] == commun[s]['retenu']
        for c in ('E', 'U'):
            y = x['par_competition'][c]
            assert C.verdict_joueurs(y['identique_au_commun'], y['juge'], y['validation'])[0] == y['retenu']
            assert ((s, c) in retenus) == y['retenu']
            if y['retenu']:
                assert y['juge']['n'] >= 1000 and y['juge']['gain_pct'] > 3 * y['juge']['erreur_type_pct']
    assert 'cote' not in json.dumps(A, ensure_ascii=False).replace('cote_', '')       # aucune cote dans le descriptif
