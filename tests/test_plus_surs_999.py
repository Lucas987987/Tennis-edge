"""Paquet 999 — « Les plus sûrs du jour » (simulateur/plus_surs.py) : cases de réussite mesurée sur des pronostics figés
avant le match, borne basse de Wilson, calibration saine, un pronostic par match, équilibre entre sports, journal figé et
jugé, bilan public, accès (Plus / compte gratuit / visiteur), partie privée (prix français, prix juste, « fiable ET bien
payé », CLV). Tout est isolé des données réelles (documents fabriqués, coffre dans tmp_path)."""
import datetime as dt
import json
import os
import re
import sys

import pytest

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.join(ICI, '..')
sys.path.insert(0, os.path.join(RACINE, 'simulateur'))

import plus_surs as P  # noqa: E402

T0 = dt.datetime(2026, 12, 15, 8, 0, tzinfo=dt.timezone.utc)
APRES = T0 + dt.timedelta(days=1)


def iso(d):
    return d.strftime('%Y-%m-%dT%H:%M:%SZ')


# ------------------------------------------------------------------ fabriques
def res_tennis(n, ok, p=0.82, circuit='CH', fragile=False, prefixe='h'):
    """n matchs passés où le favori (home) était annoncé à p ; ok gagnés."""
    return [{'uid': f'{prefixe}{i}', 'circuit': circuit, 'tournoi': 'ATP Challenger Test', 'home': 'A', 'away': 'B',
             'p_affiche': p, 'fiabilite': {'niveau': 'fragile' if fragile else 'normal'},
             'reel': {'gagnant': 'home' if i < ok else 'away', 'score': '6-3 6-4' if i < ok else '3-6 4-6', 'interrompu': None}}
            for i in range(n)]


def match_tennis(uid, p_home=0.82, debut=None, circuit='CH', tournoi='ATP Challenger Test', **plus):
    return {'uid': uid, 'circuit': circuit, 'tournoi': tournoi, 'home': 'Alpha Un', 'away': 'Beta Deux', 'p_home': p_home,
            'debut_utc': iso(debut or T0 + dt.timedelta(hours=5)), 'fiabilite': {'niveau': 'normal'}, **plus}


def suivi_foot(n, ok, p=0.72, div='F1', marche='plus1.5', prefixe='f'):
    return {f'{div}:{prefixe}{i}': {'div': div, 'dom': 'X', 'ext': 'Y', 'p': {marche: p}, 'fiab': 80,
                                    'score': [2, 1] if i < ok else [0, 0]} for i in range(n)}


def suivi_basket(n, ok, p_dom=78, comp='E', prefixe='b'):
    return {f'{prefixe}{i}': {'comp': comp, 'p_dom': p_dom, 'pd': 90 if i < ok else 70, 'pe': 80} for i in range(n)}


def sources(**k):
    S = {'tennis_doc': None, 'tennis_res': None, 'tennis_lignes': {}, 'tennis_fiches': {}, 'foot_doc': None, 'foot_suivi': None,
         'basket': []}
    S.update(k)
    return S


@pytest.fixture
def coffre(tmp_path):
    return P.Dossier(str(tmp_path / 'coffre'))


# ------------------------------------------------------------------ la règle
def test_regle_ecrite_avant_le_code_et_figee():
    src = open(os.path.join(RACINE, 'simulateur', 'plus_surs.py'), encoding='utf-8').read()
    assert src.index('RÈGLE ÉCRITE AVANT LE CODE') < src.index('import datetime')
    for mot in ('borne basse de l\'intervalle de Wilson', 'au moins 100 cas', '− 2 points', 'JAMAIS d\'ITF', 'FIGÉS AVANT LE MATCH',
                'RIEN n\'est conclu avant 30', 'fiable ET bien payé', 'Une information, pas un conseil'):
        assert mot in src, mot
    R = P.REGLE
    assert (R['n_min'], R['tolerance_pts'], R['tranche_pts'], R['fenetre_h'], R['max_affiches'], R['n_conclure']) == (100, 2.0, 5, 36, 10, 30)
    assert R['tennis'] == ['ATP', 'WTA', 'CH'] and 0.5 < R['borne_min'] < 1 and R['max_par_sport'] < R['max_affiches']
    assert len(P.empreinte()) == 64 and P.empreinte() != P.empreinte({**R, 'n_min': 50})


def test_wilson_et_tranches():
    assert P.wilson_bas(0, 0) == 0.0
    assert P.wilson_bas(80, 100) == pytest.approx(0.7112, abs=1e-3)           # valeur de référence connue
    assert P.wilson_bas(800, 1000) > P.wilson_bas(80, 100) > P.wilson_bas(8, 10)   # la borne punit les petites cases
    assert P.wilson_bas(100, 100) < 1
    assert [P.tranche(p) for p in (0.50, 0.549, 0.55, 0.60, 0.799, 0.80, 0.999, 1.0)] == [10, 10, 11, 12, 15, 16, 19, 19]


def test_cases_niveaux_et_un_match_une_fois_par_case():
    C = P.Cases()
    for i in range(120):
        C.ajouter(f'm{i}', 'tennis', 'CH', 'normale', 'vainqueur', 'favori', 0.82, i < 100)
    for i in range(40):
        C.ajouter(f'w{i}', 'tennis', 'WTA', 'normale', 'vainqueur', 'favori', 0.83, i < 20)
    c = C.mesure('tennis', 'CH', 'normale', 'vainqueur', 'favori', 0.81)
    assert c['niveau'] == 'competition+fiabilite' and c['n'] == 120 and c['ok'] == 100
    assert c['annonce'] == pytest.approx(0.82) and c['realise'] == pytest.approx(100 / 120)
    assert c['borne'] == pytest.approx(P.wilson_bas(100, 120))
    # classe de fiabilité sans 100 cas → on remonte au circuit ; circuit sans 100 cas → tout le sport ; sinon rien
    assert C.mesure('tennis', 'CH', 'fragile', 'vainqueur', 'favori', 0.82)['niveau'] == 'competition'
    w = C.mesure('tennis', 'WTA', 'normale', 'vainqueur', 'favori', 0.82)
    assert w['niveau'] == 'sport' and w['n'] == 160 and w['ok'] == 120
    assert C.mesure('tennis', 'CH', 'normale', 'vainqueur', 'favori', 0.72) is None        # autre tranche : aucun cas
    assert C.mesure('foot', 'CH', None, 'vainqueur', 'favori', 0.82) is None               # autre sport
    # six lignes de jeux du même match dans la même case : un seul cas
    D = P.Cases()
    for _ in range(6):
        D.ajouter('m1', 'tennis', 'CH', None, 'jeux', 'plus', 0.77, True)
    assert D.t[('tennis', 'sport', None, None, 'jeux', 'plus', 15)][0] == 1


def test_calibration_saine_a_deux_points():
    assert P.saine({'annonce': 0.80, 'realise': 0.78})
    assert P.saine({'annonce': 0.80, 'realise': 0.90})
    assert not P.saine({'annonce': 0.80, 'realise': 0.779})


# ------------------------------------------------------------------ tennis
def test_tennis_cas_figes_lignes_et_itf_jamais():
    R = {'matchs': res_tennis(120, 100) + res_tennis(50, 50, circuit='ITF', prefixe='i')
         + [{'uid': 'ab', 'circuit': 'CH', 'p_affiche': 0.82, 'reel': {'gagnant': 'home', 'interrompu': 'abandon'}},
            {'uid': 'itf2', 'circuit': 'CH', 'tournoi': 'ITF M25 Test', 'p_affiche': 0.82, 'reel': {'gagnant': 'home', 'score': '6-1 6-1'}}]}
    lignes = {f'h{i}': {'favori': 'home', 'meilleur_des': 3, 'total_plus_18.5': 0.77, 'total_plus_19.5': 0.76, 'total_plus_22.5': 0.30,
                        'handicap_favori_1.5': 0.81, 'tie_break': 0.22, 'set_decisif': 0.31, 'set1_home': 0.71, 'jeux_moyen': 21.0}
              for i in range(120)}
    C = P.Cases()
    P.cas_tennis(C, R, lignes, {})
    v = C.t[('tennis', 'sport', None, None, 'vainqueur', 'favori', 16)]
    assert v[0] == 120 and v[2] == 100 and v[1] == pytest.approx(120 * 0.82)        # ni ITF, ni abandon
    assert not any(k[2] == 'ITF' for k in C.t)
    # 6-3 6-4 = 19 jeux (favori +5) ; 3-6 4-6 = 19 jeux (favori −5)
    assert C.t[('tennis', 'sport', None, None, 'jeux', 'plus', 15)] == [120, pytest.approx(120 * 0.77), 120]   # 18,5 et 19,5 : une fois
    assert C.t[('tennis', 'sport', None, None, 'jeux', 'moins', 14)][2] == 120       # « moins de 22,5 » annoncé à 70 %
    assert C.t[('tennis', 'sport', None, None, 'handicap', 'oui', 16)][2] == 100
    assert C.t[('tennis', 'sport', None, None, 'tie_break', 'non', 15)][2] == 120
    assert C.t[('tennis', 'sport', None, None, 'set_decisif', 'non', 13)][2] == 120
    assert C.t[('tennis', 'sport', None, None, 'set1', 'favori', 14)][2] == 100


def test_tennis_candidats_fenetre_verrou_itf_et_un_par_match():
    C = P.Cases()
    P.cas_tennis(C, {'matchs': res_tennis(150, 135)}, {}, {})
    doc = {'matchs': [match_tennis('ok'), match_tennis('tard', debut=T0 + dt.timedelta(hours=40)),
                      match_tennis('commence', debut=T0 - dt.timedelta(minutes=5)), match_tennis('verrou', verrou=True),
                      match_tennis('itf', circuit='ITF'), match_tennis('itf_nom', tournoi='ITF W35 Test'),
                      match_tennis('away', p_home=0.18), match_tennis('autre_tranche', p_home=0.62)]}
    L = P.candidats_tennis(C, doc, T0)
    assert sorted(x['match'] for x in L) == ['away', 'ok']
    x = next(x for x in L if x['match'] == 'ok')
    assert x['id'] == 'tennis|ok' and x['cote'] == 'home' and x['texte'] == {'fr': 'Alpha Un gagne le match', 'en': 'Alpha Un wins the match'}
    assert x['n'] == 150 and x['ok'] == 135 and x['p'] == pytest.approx(0.82) and x['realise'] == pytest.approx(0.9)
    assert x['borne'] == pytest.approx(P.wilson_bas(135, 150), abs=1e-4) and x['comp_nom'] == 'Challenger'
    y = next(x for x in L if x['match'] == 'away')
    assert y['cote'] == 'away' and y['texte']['fr'] == 'Beta Deux gagne le match'
    # plusieurs pronostics du même match : un seul gardé, la borne la plus haute
    a = {**x, 'marche': 'jeux', 'borne': 0.70}
    assert P.un_par_match([a, x]) == [x]


def test_candidat_ecarte_si_peu_de_cas_mal_calibre_ou_borne_trop_basse():
    for n, ok, attendu in ((99, 95, 0), (150, 110, 0), (150, 135, 1)):      # < 100 cas ; 73 % pour 82 % annoncés ; sain
        C = P.Cases()
        P.cas_tennis(C, {'matchs': res_tennis(n, ok)}, {}, {})
        assert len(P.candidats_tennis(C, {'matchs': [match_tennis('m')]}, T0)) == attendu, (n, ok)
    C = P.Cases()                                                            # 56 % annoncés, 58 % réalisés : sain mais pas « sûr »
    P.cas_tennis(C, {'matchs': res_tennis(300, 174, p=0.56)}, {}, {})
    assert P.candidats_tennis(C, {'matchs': [match_tennis('m', p_home=0.56)]}, T0) == []


def test_jugement_tennis_tous_les_pronostics():
    reels = {'m': {'uid': 'm', 'reel': {'gagnant': 'home', 'score': '7-6(4) 3-6 6-2', 'feuille': [{'aces': 6}, {'aces': 5}]}},
             'ab': {'uid': 'ab', 'reel': {'gagnant': 'home', 'interrompu': 'abandon'}}}
    e = lambda **k: {'match': 'm', 'sport': 'tennis', **k}  # noqa: E731
    assert P.juger_tennis(e(marche='vainqueur', cote='home'), reels) is True
    assert P.juger_tennis(e(marche='vainqueur', cote='away'), reels) is False
    assert P.juger_tennis(e(marche='jeux', issue='plus', ligne='22.5'), reels) is True         # 30 jeux
    assert P.juger_tennis(e(marche='jeux', issue='moins', ligne='22.5'), reels) is False
    assert P.juger_tennis(e(marche='tie_break', issue='oui'), reels) is True
    assert P.juger_tennis(e(marche='set_decisif', issue='non', meilleur_des=3), reels) is False
    assert P.juger_tennis(e(marche='set1', cote='home'), reels) is True
    assert P.juger_tennis(e(marche='handicap', issue='oui', ligne='2.5', favori='home'), reels) is False   # écart de +2
    assert P.juger_tennis(e(marche='handicap', issue='non', ligne='2.5', favori='home'), reels) is True
    assert P.juger_tennis(e(marche='aces', issue='plus', ligne='10.5'), reels) is True
    assert P.juger_tennis(e(marche='aces', issue='moins', ligne='10.5'), reels) is False
    assert P.juger_tennis({'match': 'ab', 'marche': 'vainqueur', 'cote': 'home'}, reels) == ('ecarte', 'abandon')
    assert P.juger_tennis({'match': 'inconnu', 'marche': 'vainqueur', 'cote': 'home'}, reels) is None


# ------------------------------------------------------------------ foot et basket
def test_foot_issues_coupes_a_90_minutes_et_textes():
    v = {'div': 'F1', 'score': [2, 1], 'details': {'mt': [1, 0], 'corners': [6, 3]}}
    assert P.issue_foot('1n2', v) == '1' and P.issue_foot('plus2.5', v) is True and P.issue_foot('btts', v) is True
    assert P.issue_foot('mt_1n2', v) == '1' and P.issue_foot('mt_plus1.5', v) is False and P.issue_foot('corners_plus8.5', v) is True
    assert P.issue_foot('jaunes_plus3.5', v) is None and P.issue_foot('qualif', v) is None
    coupe = {'div': 'CL', 'score': [2, 1], 'details': {'fin': 'ap', 's90': [1, 1]}}
    assert P.issue_foot('1n2', coupe) == 'N' and P.issue_foot('plus2.5', coupe) is False       # jugé à 90 minutes
    assert P.issue_foot('1n2', {'div': 'CL', 'score': [2, 1], 'details': {'fin': 'tab'}}) is None   # 90 minutes inconnues : écarté
    assert P.annonce_foot('1n2', {'1': 0.62, 'N': 0.22, '2': 0.16}) == ('1', 0.62)
    assert P.annonce_foot('plus2.5', 0.30) == ('non', pytest.approx(0.70)) and P.annonce_foot('btts', 0.5) is None
    assert P.annonce_foot('score_exact', {'1-0': 0.2}) is None and P.annonce_foot('qualif', 0.8) is None
    assert P.texte_foot('1n2', '1', 'Lens', 'Nice') == {'fr': 'Lens gagne', 'en': 'Lens win'}
    assert P.texte_foot('plus1.5', 'oui', 'a', 'b')['fr'] == 'Plus de 1,5 but dans le match'
    assert P.texte_foot('plus2.5', 'non', 'a', 'b') == {'fr': 'Moins de 2,5 buts dans le match', 'en': 'Fewer than 2.5 goals in the match'}
    assert P.texte_foot('1N', 'non', 'a', 'b') is None                                        # ne se dit pas simplement : pas candidat


def test_foot_et_basket_cas_candidats_jugement():
    S = suivi_foot(130, 110)
    C = P.Cases()
    P.cas_foot(C, S)
    P.cas_basket(C, suivi_basket(140, 120))
    doc = {'championnats': {'F1': {'nom': 'Ligue 1'}},
           'matchs': [{'id': 'F1:x', 'div': 'F1', 'comp': 'Ligue 1', 'dom': 'Lens', 'ext': 'Nice', 'debut': '2026-12-15T19:00Z', 'fiab': 85,
                       'p': {'plus1.5': 0.73, '1n2': {'1': 0.45, 'N': 0.28, '2': 0.27}, 'btts': 0.51}},
                      {'id': 'F1:fini', 'div': 'F1', 'fini': True, 'debut': '2026-12-15T19:00Z', 'p': {'plus1.5': 0.73}}]}
    L = P.candidats_foot(C, doc, T0)
    assert len(L) == 1 and L[0]['id'] == 'foot|F1:x' and L[0]['marche'] == 'plus1.5' and L[0]['issue'] == 'oui'
    assert L[0]['niveau'] == 'competition+fiabilite' and L[0]['n'] == 130 and L[0]['comp_nom'] == 'Ligue 1'
    assert P.juger_foot(L[0], {'F1:x': {'div': 'F1', 'score': [1, 1]}}) is True
    assert P.juger_foot(L[0], {'F1:x': {'div': 'F1', 'score': [1, 0]}}) is False
    assert P.juger_foot(L[0], {'F1:x': {'div': 'F1'}}) is None
    bdoc = {'matchs': [{'id': 'E1', 'comp': 'E', 'statut': 'a_venir', 'p_dom': 22, 'debut': '2026-12-15T19:00Z',
                        'dom': {'nom': 'Paris Basketball', 'usuel': 'Paris'}, 'ext': {'nom': 'Real Madrid'}},
                       {'id': 'E2', 'comp': 'E', 'statut': 'termine', 'p_dom': 78, 'debut': '2026-12-15T19:00Z', 'dom': {}, 'ext': {}}]}
    B = P.candidats_basket(C, bdoc, T0)
    assert len(B) == 1 and B[0]['cote'] == 'away' and B[0]['texte']['fr'] == 'Real Madrid gagne le match' and B[0]['comp_nom'] == 'EuroLeague'
    assert P.juger_basket(B[0], {'E1': {'pd': 70, 'pe': 88}}) is True and P.juger_basket(B[0], {'E1': {'pd': 90, 'pe': 88}}) is False
    assert P.juger_basket(B[0], {}) is None


# ------------------------------------------------------------------ choisir, figer, juger, bilan
def cand(sport, i, borne, debut_h=5):
    return {'id': f'{sport}|{i}', 'sport': sport, 'comp': 'c', 'comp_nom': 'C', 'match': str(i), 'home': 'H', 'away': 'A',
            'debut': iso(T0 + dt.timedelta(hours=debut_h)), 'marche': 'vainqueur', 'issue': 'favori', 'ligne': None,
            'texte': {'fr': 'H gagne', 'en': 'H wins'}, 'p': 0.8, 'n': 200, 'ok': 170, 'annonce': 0.8, 'realise': 0.85,
            'borne': borne, 'niveau': 'competition', 'cote': 'home'}


def test_choisir_dix_au_plus_et_equilibre_entre_sports():
    tennis = [cand('tennis', i, 0.90 - i / 1000) for i in range(12)]
    foot = [cand('foot', i, 0.70 - i / 1000) for i in range(3)]
    L = P.choisir([], tennis + foot)
    assert len(L) == 10 and sum(x['sport'] == 'tennis' for x in L) == 7 and sum(x['sport'] == 'foot' for x in L) == 3   # 6 + la place restante
    assert len(L) == 10 and [x['id'] for x in L[:6]] == [f'tennis|{i}' for i in range(6)]
    assert L[-1]['id'] == 'tennis|6'                                   # la place que le foot ne remplit pas revient au tennis
    assert len(P.choisir([], tennis)) == 10                           # un seul sport : il prend tout
    deja = [cand('tennis', 100 + i, 0.8) for i in range(9)]
    reste = P.choisir(deja, tennis + foot)
    assert [x['id'] for x in reste] == ['foot|0']                     # une place libre, le tennis est déjà à 6 ou plus
    assert P.choisir(deja + [cand('foot', 50, 0.7)], tennis) == []    # complet
    assert all(x['id'] != 'tennis|100' for x in P.choisir(deja, [cand('tennis', 100, 0.99)]))   # jamais deux fois le même match


def test_passage_complet_fige_publie_juge(coffre):
    S = sources(tennis_doc={'matchs': [match_tennis('m1'), match_tennis('m2', debut=T0 + dt.timedelta(hours=2))]},
                tennis_res={'matchs': res_tennis(150, 135)},
                foot_doc={'matchs': [{'id': 'F1:x', 'div': 'F1', 'comp': 'Ligue 1', 'dom': 'Lens', 'ext': 'Nice',
                                      'debut': '2026-12-15T19:00Z', 'p': {'plus1.5': 0.73}}]},
                foot_suivi=suivi_foot(130, 110))
    lignes = []
    V = P.passage(coffre, S, T0, journal_txt=lignes.append, prix={})
    J = json.loads(coffre.get(P.CLE_JOURNAL))
    assert set(J['entrees']) == {'tennis|m1', 'tennis|m2', 'foot|F1:x'}
    e = J['entrees']['tennis|m1']
    assert e['fige_le'] == iso(T0) and e['regle'] == P.empreinte()[:12] and e['n'] == 150 and e['ok'] == 135
    # le journal public du run : des nombres, aucun nom
    assert 'Alpha' not in ' '.join(lignes) and 'Lens' not in ' '.join(lignes) and '3 figé(s)' in lignes[-1]
    # les trois documents du site
    for nom in ('jour', 'libre', 'visiteur'):
        assert json.loads(coffre.get(P.PREFIXE_SITE + nom + '.json')) == V[nom]
    assert [c['sport'] for c in V['jour']['liste']] == ['tennis', 'tennis', 'foot']        # du plus sûr au moins sûr
    c = V['jour']['liste'][0]
    assert c['p'] == pytest.approx(82.0) and c['realise'] == pytest.approx(90.0) and c['cote_juste'] == pytest.approx(1.22, abs=0.005)
    assert c['n'] == 150 and c['texte']['fr'] == 'Alpha Un gagne le match' and c['borne'] == pytest.approx(100 * P.wilson_bas(135, 150), abs=0.06)
    # compte gratuit : un offert en entier (le premier à commencer), le nombre et les sports des autres, jamais leur détail
    Lb = V['libre']
    assert Lb['offert']['uid'] == 'm2' and Lb['total'] == 3 and Lb['autres'] == {'tennis': 1, 'foot': 1} and 'liste' not in Lb
    assert 'Lens' not in json.dumps(Lb, ensure_ascii=False)
    Vi = V['visiteur']
    assert Vi['compte'] is False and Vi['total'] == 3 and Vi['sports'] == {'tennis': 2, 'foot': 1} and 'liste' not in Vi and 'offert' not in Vi
    assert 'Alpha' not in json.dumps(Vi, ensure_ascii=False)
    assert V['jour']['bilan']['n'] == 0 and V['jour']['bilan']['figes'] == 3 and V['jour']['bilan']['n_conclure'] == 30

    # second passage, le % a bougé : le pronostic figé ne change jamais
    S2 = dict(S, tennis_doc={'matchs': [match_tennis('m1', p_home=0.84)]})
    P.passage(coffre, S2, T0 + dt.timedelta(minutes=30), journal_txt=lignes.append, prix={})
    assert json.loads(coffre.get(P.CLE_JOURNAL))['entrees']['tennis|m1'] == e and '0 figé(s)' in lignes[-1]

    # après les matchs : jugés sur le résultat réel, bilan public, plus rien à l'affiche
    S3 = dict(S, tennis_doc={'matchs': []}, foot_doc={'matchs': []},
              tennis_res={'matchs': res_tennis(150, 135) + [
                  {'uid': 'm1', 'circuit': 'CH', 'p_affiche': 0.82, 'reel': {'gagnant': 'home', 'score': '6-4 6-4'}},
                  {'uid': 'm2', 'circuit': 'CH', 'p_affiche': 0.82, 'reel': {'gagnant': 'away', 'score': '4-6 4-6'}}]},
              foot_suivi={**suivi_foot(130, 110), 'F1:x': {'div': 'F1', 'p': {'plus1.5': 0.73}, 'score': [3, 0]}})
    V3 = P.passage(coffre, S3, APRES, journal_txt=lignes.append, prix={})
    J3 = json.loads(coffre.get(P.CLE_JOURNAL))['entrees']
    assert J3['tennis|m1']['juge']['ok'] is True and J3['tennis|m2']['juge']['ok'] is False and J3['foot|F1:x']['juge']['ok'] is True
    assert {k: v for k, v in J3['tennis|m1'].items() if k != 'juge'} == e
    B = V3['jour']['bilan']
    assert V3['jour']['liste'] == [] and B['n'] == 3 and B['tous']['ok'] == 2 and B['tous']['realise'] == pytest.approx(66.7, abs=0.05)
    assert B['tous']['conclu'] is False and B['sports']['tennis']['n'] == 2 and B['sports']['foot']['realise'] == pytest.approx(100.0)
    assert B['tous']['annonce'] == pytest.approx((82 + 82 + 73) / 3, abs=0.06) and B['tous']['promis'] < B['tous']['mesure']
    assert V3['visiteur']['bilan'] == B                                 # le bilan est public : le visiteur le reçoit aussi


def test_abandon_et_resultat_jamais_connu_sont_ecartes_et_comptes():
    J = {'entrees': {'tennis|ab': {**cand('tennis', 'ab', 0.8), 'debut': iso(T0)},
                     'tennis|rien': {**cand('tennis', 'rien', 0.8), 'debut': iso(T0)},
                     'foot|f': {**cand('foot', 'f', 0.8), 'debut': iso(T0)}}}
    reels = {'ab': {'reel': {'gagnant': 'home', 'interrompu': 'abandon'}}}
    assert P.juger(J, T0 + dt.timedelta(days=1), tennis=reels) == (0, 1)
    assert J['entrees']['tennis|ab']['ecarte']['raison'] == 'abandon' and 'ecarte' not in J['entrees']['tennis|rien']
    assert P.juger(J, T0 + dt.timedelta(days=8), tennis=reels) == (0, 1)             # 7 jours sans résultat
    assert J['entrees']['tennis|rien']['ecarte']['raison'] == 'sans_resultat'
    assert 'ecarte' not in J['entrees']['foot|f'] and 'juge' not in J['entrees']['foot|f']   # source du foot absente : on attend
    B = P.bilan(J)
    assert B['ecartes'] == 2 and B['n'] == 0 and 'tous' not in B


def test_bilan_rien_avant_30():
    def j(n, ok):
        return {'entrees': {f'tennis|{i}': {**cand('tennis', i, 0.75), 'fige_le': '2026-12-14T10:00:00Z', 'juge': {'ok': i < ok}} for i in range(n)}}
    assert P.bilan(j(29, 20))['tous']['conclu'] is False
    B = P.bilan(j(30, 24))
    assert B['tous'] == {'n': 30, 'ok': 24, 'annonce': 80.0, 'promis': 75.0, 'mesure': 85.0, 'realise': 80.0, 'conclu': True}
    assert B['depuis'] == '2026-12-14'


def test_journal_fusion_et_journal_illisible(coffre):
    a = {'entrees': {'x': {'p': 0.8, 'juge': {'ok': True}}, 'y': {'p': 0.7}}}
    b = {'entrees': {'x': {'p': 0.9, 'prix': {'prix': 1.3}}, 'z': {'p': 0.6}}}
    F = P.fusionner(a, b)
    assert F['entrees']['x'] == {'p': 0.9, 'prix': {'prix': 1.3}, 'juge': {'ok': True}}      # le figé du coffre gagne, les blocs s'ajoutent
    assert set(F['entrees']) == {'x', 'y', 'z'}
    coffre.put(P.CLE_JOURNAL, b'pas du json')
    with pytest.raises(SystemExit):
        P.lire_journal(coffre)
    assert coffre.get(P.CLE_JOURNAL) == b'pas du json'                                         # jamais écrasé


def test_sans_coffre_rien_n_est_fait(monkeypatch, capsys):
    monkeypatch.setattr(P, '_coffre', lambda argv: None)
    assert P.main(['plus_surs.py', '.']) == 0
    assert 'coffre R2 indisponible' in capsys.readouterr().out


# ------------------------------------------------------------------ le site : aucun prix, aucun mot interdit
def test_cartes_publiques_sans_prix_ni_mots_interdits():
    e = {**cand('tennis', 1, 0.8), 'uid': 'u', 'tournoi': 'T', 'prix': {'book': 'winamax', 'prix': 1.4, 'ref': 'pinnacle', 'p_ref': 0.75, 'ecart': 0.05},
         'clv': {'valeur': 0.02}, 'fige_le': iso(T0)}
    V = P.vues({'entrees': {e['id']: e}}, T0)
    txt = json.dumps(V, ensure_ascii=False).lower()
    for mot in ('winamax', 'pinnacle', 'prix', 'clv', '"ecart"', 'book', 'marché', 'value', 'pari', 'mise', 'gain'):
        assert mot not in txt, mot
    assert set(V['jour']['liste'][0]) <= {'sport', 'comp_nom', 'tournoi', 'home', 'away', 'debut', 'texte', 'n', 'ok', 'uid', 'p',
                                          'realise', 'annonce', 'borne', 'cote_juste', 'large'}
    for f in (P.texte_tennis, ):
        for m, i in (('vainqueur', 'favori'), ('set1', 'favori'), ('jeux', 'plus'), ('jeux', 'moins'), ('aces', 'plus'), ('aces', 'moins'),
                     ('handicap', 'oui'), ('handicap', 'non'), ('tie_break', 'oui'), ('tie_break', 'non'), ('set_decisif', 'oui'), ('set_decisif', 'non')):
            t = f(m, i, '21.5', 'Nom', 'Fav')
            assert t['fr'] and t['en'] and not re.search(r'pari|cote|mise|odds|bet', (t['fr'] + t['en']).lower()), (m, i)
    assert P.texte_tennis('jeux', 'plus', '21.5', None, None) == {'fr': 'Plus de 21,5 jeux dans le match', 'en': 'More than 21.5 games in the match'}


def test_page_worker_et_workflows_branches():
    h = open(os.path.join(RACINE, 'algo', 'index.html'), encoding='utf-8').read()
    assert '<section id="surs" class="bcx" aria-labelledby="surs-h" hidden><div id="surs-corps"></div></section>' in h
    assert h.index('id="mdj-offert"') < h.index('<section id="surs"') < h.index('<div class="cartes-bas">')   # juste après le match du jour
    assert "fetch('/surs/jour.json', { credentials: 'same-origin', cache: 'no-store' })" in h and 'try { chargerSurs(); } catch (e)' in h
    assert '<a href="#surs" data-surs-aller="menu" data-t="mn_surs">✅ Les plus sûrs du jour</a>' in h
    assert "mn_surs:'✅ Les plus sûrs du jour'" in h and "mn_surs:'✅ Today’s most reliable forecasts'" in h and '"mn_surs":"✅ Today’s most reliable forecasts"' in h
    assert h.count('data-nav="') == 5                                    # la barre du bas n'est pas touchée
    bloc = h[h.index('// 999 : LES PLUS SÛRS DU JOUR'):h.index('// 999 : fin des plus sûrs')]
    assert 'Une information, pas un conseil.' in bloc and 'Information, not advice.' in bloc and 'Les plus sûrs tiennent-ils ?' in bloc
    for mot in ('marché', 'Pinnacle', 'value', 'pari sûr', 'à jouer', 'bookmaker', 'odds'):
        assert mot not in bloc, mot
    assert 'cote' not in bloc.replace("t('cote_juste')", '').replace('e.cote_juste', '')
    w = open(os.path.join(RACINE, 'workers', 'algo', 'worker.js'), encoding='utf-8').read()
    assert "export const SURS = '/surs/jour.json';" in w and "if (chemin === SURS) return SURS_PUBLIC ? sursJour(req, env)" in w
    assert "dossier = 'prive/site/surs/'" in w and 'prive/surs/journal' not in w
    v = open(os.path.join(RACINE, 'workers', 'algo', 'ventes.js'), encoding='utf-8').read()
    for k in re.findall(r"stat\('(surs_[a-z]+)'\)", bloc):
        assert f"'{k}'" in v, k
    q = open(os.path.join(RACINE, '.github', 'workflows', 'pronostics_quotidien.yml'), encoding='utf-8').read()
    i = q.index('- name: Les plus sûrs du jour (paquet 999)')
    assert q.index('selection_du_jour.py . --telegram') < i < q.index('- name: Publier')
    pas = q[i:q.index('- name: Publier')]
    assert 'continue-on-error: true' in pas and 'run: python simulateur/plus_surs.py . --telegram' in pas
    assert '/Tennis_Edge_Lab/tennis_meta.py' in q
    c = open(os.path.join(RACINE, '.github', 'workflows', 'courbes_alertes.yml'), encoding='utf-8').read()
    assert 'python scripts/discret.py -- python simulateur/plus_surs.py --prix tennis --telegram || true' in c
    for y in (q, c):
        for l in y.splitlines():
            m = re.match(r'\s*(?:- )?name:\s*(.*)$', l)
            if m and '999' in m.group(1):
                assert ': ' not in m.group(1).strip('\'"')


# ------------------------------------------------------------------ privé : prix français, prix juste, « fiable ET bien payé », CLV
def _radar_match(RV, mid, sport, comp, debut, home, away, cotes):
    m = RV.nouveau_match(mid, sport, comp, debut, {'home': home, 'away': away})
    for book, pts in cotes.items():
        for issue in ('home', 'away'):
            RV.ajouter(m, book, issue, [(t, c[0 if issue == 'home' else 1]) for t, c in pts])
    return m


@pytest.fixture
def RV():
    return pytest.importorskip('radar_valeur')


def test_prix_du_moment_meilleur_book_francais_face_a_pinnacle(RV, monkeypatch):
    monkeypatch.setattr(RV, 'book_francais', lambda b: b in ('winamax', 'betclic'))
    debut = dt.datetime(2026, 12, 15, 13, 0)
    t = dt.datetime(2026, 12, 15, 7, 50)
    m = _radar_match(RV, 'u1', 'tennis', 'Challenger', debut, 'Alpha Un', 'Beta Deux',
                     {'pinnacle': [(t, (1.25, 4.00))], 'winamax': [(t, (1.27, 3.60))], 'betclic': [(t + dt.timedelta(minutes=2), (1.30, 3.40))],
                      'bet365': [(t, (1.50, 2.50))]})                 # un book étranger ne compte jamais
    p = P.prix_du_moment(RV, m, 'home', T0, borne=0.70)
    juste = RV.p_justes([1.25, 4.00])[0]
    assert p['book'] == 'betclic' and p['prix'] == pytest.approx(1.30) and p['ref'] == 'pinnacle'
    assert p['p_ref'] == pytest.approx(juste, abs=1e-4) and p['ecart'] == pytest.approx(1.30 * juste - 1, abs=1e-4)
    # sans Pinnacle au même relevé : le prix juste est celui de la réussite mesurée (1 / borne basse)
    m2 = _radar_match(RV, 'u2', 'tennis', 'Challenger', debut, 'Alpha Un', 'Beta Deux', {'winamax': [(t, (1.50, 2.50))]})
    q = P.prix_du_moment(RV, m2, 'home', T0, borne=0.70)
    assert q['ref'] == 'mesure' and q['p_ref'] == pytest.approx(0.70) and q['ecart'] == pytest.approx(0.05) and 'pin' not in q
    vieux = _radar_match(RV, 'u3', 'tennis', 'Challenger', debut, 'A', 'B',
                         {'pinnacle': [(t - dt.timedelta(hours=3), (1.25, 4.00))], 'winamax': [(t, (1.50, 2.50))]})
    assert P.prix_du_moment(RV, vieux, 'home', T0, borne=0.70)['ref'] == 'mesure'      # Pinnacle trop ancien : pas « au même relevé »
    assert P.prix_du_moment(RV, m2, 'home', T0, borne=None) is None                    # ni Pinnacle ni borne : rien d'inventé
    seul = _radar_match(RV, 'u4', 'tennis', 'Challenger', debut, 'A', 'B', {'pinnacle': [(t, (1.25, 4.00))]})
    assert P.prix_du_moment(RV, seul, 'home', T0, borne=0.7) is None                   # aucun book français
    assert P.prix_du_moment(RV, m, 'home', dt.datetime(2026, 12, 15, 14, 0, tzinfo=dt.timezone.utc), borne=0.7) is None   # match commencé


def test_trouver_match_tennis_et_basket(RV):
    debut = dt.datetime(2026, 12, 15, 13, 0)
    e = {**cand('tennis', 'u1', 0.8), 'home': 'Alpha Un', 'away': 'Beta Deux', 'debut': '2026-12-15T13:00:00Z', 'cote': 'home'}
    M = {'x9': _radar_match(RV, 'x9', 'tennis', 'Challenger', debut, 'Beta Deux', 'Alpha Un', {})}
    m, issue = P.trouver_match(e, M)
    assert m['id'] == 'x9' and issue == 'away'                                           # courbes orientées à l'envers
    assert P.trouver_match({**e, 'home': 'Autre Nom'}, M) is None
    b = {**cand('basket', 'E1', 0.8), 'comp': 'E', 'home': 'Paris', 'away': 'Real Madrid', 'debut': '2026-12-15T19:00:00Z', 'cote': 'away'}
    d = dt.datetime(2026, 12, 15, 19, 30)
    MB = {'f1': _radar_match(RV, 'f1', 'basket', 'euroleague', d, 'Paris Basketball', 'Real Madrid Baloncesto', {}),
          'f2': _radar_match(RV, 'f2', 'basket', 'euroleague', d, 'Monaco', 'Olympiacos', {}),
          'f3': _radar_match(RV, 'f3', 'basket', 'eurocup', d, 'Paris Basketball', 'Real Madrid Baloncesto', {})}
    m, issue = P.trouver_match(b, MB)
    assert m['id'] == 'f1' and issue == 'away'
    MB['f4'] = _radar_match(RV, 'f4', 'basket', 'euroleague', d, 'Paris Basketball', 'Real Madrid', {})
    assert P.trouver_match(b, MB) is None                                                # deux matchs possibles : on ne devine pas


def test_prix_notes_une_fois_bien_payes_classes_et_clv(RV, monkeypatch, coffre):
    monkeypatch.setattr(RV, 'book_francais', lambda b: b in ('winamax', 'betclic'))
    debut = dt.datetime(2026, 12, 15, 13, 0)
    t = dt.datetime(2026, 12, 15, 7, 50)
    juste = RV.p_justes([1.25, 4.00])[0]
    S = sources(tennis_doc={'matchs': [match_tennis('m1'), match_tennis('m2'), match_tennis('m3')]}, tennis_res={'matchs': res_tennis(150, 135)})
    M = {'m1': _radar_match(RV, 'm1', 'tennis', 'Challenger', debut, 'Alpha Un', 'Beta Deux', {'pinnacle': [(t, (1.25, 4.00))], 'winamax': [(t, (1.30, 3.4))]}),
         'm2': _radar_match(RV, 'm2', 'tennis', 'Challenger', debut, 'Alpha Un', 'Beta Deux', {'pinnacle': [(t, (1.25, 4.00))], 'betclic': [(t, (1.22, 4.2))]}),
         'm3': _radar_match(RV, 'm3', 'tennis', 'Challenger', debut, 'Alpha Un', 'Beta Deux', {'winamax': [(t, (1.40, 2.9))]})}
    envois = []
    P.passage(coffre, S, T0, envoyer=envois.append, journal_txt=lambda *_: None, prix={'tennis': M})
    J = json.loads(coffre.get(P.CLE_JOURNAL))
    e1, e2, e3 = (J['entrees'][f'tennis|m{i}'] for i in (1, 2, 3))
    borne = e3['borne']
    assert e1['prix']['book'] == 'winamax' and e1['prix']['ecart'] == pytest.approx(1.30 * juste - 1, abs=1e-4) and e1['prix']['ecart'] > 0
    assert e2['prix']['ecart'] == pytest.approx(1.22 * juste - 1, abs=1e-4) and e2['prix']['ecart'] < 0
    assert e3['prix']['ref'] == 'mesure' and e3['prix']['ecart'] == pytest.approx(1.40 * borne - 1, abs=1e-4)
    # la seconde liste privée : seulement les écarts positifs, du plus grand au plus petit
    BP = P.bien_payes(J, T0)
    assert [x['id'] for x in BP] == ['tennis|m3', 'tennis|m1'] and BP[0]['prix']['ecart'] > BP[1]['prix']['ecart']
    msg = envois[0]
    assert '💎 Fiable ET bien payé' in msg and 'winamax' in msg and 'Pinnacle juste' in msg and 'prix juste mesuré' in msg
    assert msg.index('💎 Fiable ET bien payé') < msg.rindex('Alpha Un') and 'Sans prix relevé : foot' in msg
    # rien de tout cela dans les documents du site
    for nom in ('jour', 'libre', 'visiteur'):
        pub = coffre.get(P.PREFIXE_SITE + nom + '.json').decode().lower()
        assert 'winamax' not in pub and 'pinnacle' not in pub and '"ecart"' not in pub and 'prix' not in pub and 'clv' not in pub
    # le prix noté ne change plus, même si le book bouge
    M['m1']['cotes']['winamax']['home'].append((t + dt.timedelta(minutes=20), 1.10))
    P.passage_prix(coffre, M, T0 + dt.timedelta(minutes=40), 'tennis', journal_txt=lambda *_: None)
    assert json.loads(coffre.get(P.CLE_JOURNAL))['entrees']['tennis|m1']['prix'] == e1['prix']
    # après le début : CLV = prix français noté × probabilité juste de clôture − 1 ; résultat réel affiché, jamais jugé
    for k, cl in (('m1', (1.20, 4.60)), ('m3', (1.50, 2.60))):
        for issue, c in zip(('home', 'away'), cl):
            M[k]['cotes'].setdefault('pinnacle', {}).setdefault(issue, []).append((debut - dt.timedelta(minutes=10), c))
    apres = dt.datetime(2026, 12, 15, 14, 0, tzinfo=dt.timezone.utc)
    P.passage_prix(coffre, M, apres, 'tennis', journal_txt=lambda *_: None)
    J2 = json.loads(coffre.get(P.CLE_JOURNAL))
    clv1 = J2['entrees']['tennis|m1']['clv']['valeur']
    assert clv1 == pytest.approx(1.30 * RV.p_justes([1.20, 4.60])[0] - 1, abs=1e-4) and clv1 > 0
    assert J2['entrees']['tennis|m3']['clv']['valeur'] == pytest.approx(1.40 * RV.p_justes([1.50, 2.60])[0] - 1, abs=1e-4)
    assert 'clv' not in J2['entrees']['tennis|m2']                       # pas de clôture relevée : pas de CLV inventée
    Q = P.bilan_bien_payes(J2)
    assert Q['n'] == 2 and Q['clv_n'] == 2 and Q['conclu'] is False and Q['resultats'] == {'n': 0, 'ok': 0}
    assert Q['clv_moyenne_pct'] == pytest.approx(100 * (clv1 + J2['entrees']['tennis|m3']['clv']['valeur']) / 2, abs=0.01)
    J2['entrees']['tennis|m1']['juge'] = {'ok': False}
    assert P.bilan_bien_payes(J2)['resultats'] == {'n': 1, 'ok': 0}      # affiché à côté, ne change pas la CLV
    assert P.bilan_bien_payes(J2)['clv_moyenne_pct'] == Q['clv_moyenne_pct']
