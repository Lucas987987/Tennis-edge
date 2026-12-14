"""984 (14/12/2026, Lucas : « Il faut que l'on arrive à trouver quelque chose qui trouve les meilleurs matchs à jouer »,
puis « Construis le radar ») — le radar de valeur PRIVÉ, règle : simulateur/radar_valeur.py.
Un book français (ANJ) qui paie plus que le prix juste de Pinnacle au même relevé ; signal figé la première fois, jamais
modifié ; jugé sur la CLV seule (clôture Pinnacle juste) ; rien avant 30 ; un témoin du hasard ; jamais d'ITF ; aucun
prix, aucun nom de joueur ni de book dans ce qui sort du coffre et du Telegram privé."""
import datetime as dt
import json
import pathlib
import re
import sys

R_ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R_ / 'simulateur'))
sys.path.insert(0, str(R_ / 'scripts'))
import radar_valeur as R  # noqa: E402
import cotes_basket as C  # noqa: E402

T0 = dt.datetime(2026, 12, 15, 12, 0)                      # un relevé
DEBUT = dt.datetime(2026, 12, 15, 18, 0)                   # le match commence 6 h après


def _match(pin=(1.95, 1.95), fr=None, t=T0, t_pin=None, debut=DEBUT, tournoi='ATP Brisbane', sport='tennis'):
    """Pinnacle (1,95 / 1,95 → p juste 0,5 de chaque côté) et des books : {book: (prix home, prix away)}."""
    m = R.nouveau_match('m1', sport, 'ATP', debut, {'home': 'Joueur A', 'away': 'Joueur B'}, tournoi)
    for i, c in zip(R.ISSUES_2, pin):
        R.ajouter(m, 'pinnacle', i, [(t_pin or t, c)])
    for b, (h, a) in (fr or {}).items():
        R.ajouter(m, b, 'home', [(t, h)])
        R.ajouter(m, b, 'away', [(t, a)])
    return m


# ------------------------------------------------------------------------------------------------ la règle
def test_regle_ecrite_avant_le_code():
    src = (R_ / 'simulateur' / 'radar_valeur.py').read_text(encoding='utf-8')
    assert src.index('RÈGLE ÉCRITE AVANT LE CODE') < src.index('\nimport ')
    doc = R.__doc__
    for mot in ('VALEUR ATTENDUE = prix français × p − 1', 'CLV = prix français pris × p juste de CLÔTURE Pinnacle − 1',
                'SEULE validation', 'FIGÉ', 'TÉMOIN', 'jamais d\'ITF', 'JAMAIS jugé', 'n ≥ 30', 'REJEU'):
        assert mot in doc, mot
    G = R.REGLE
    assert (G['valeur_min'], G['valeur_max'], G['prix_min'], G['prix_max']) == (0.02, 0.08, 1.30, 4.00)
    assert (G['fraicheur_fr_min'], G['fraicheur_pinnacle_min'], G['ecart_temps_max_min']) == (10, 15, 10)
    assert (G['delai_min_min'], G['delai_max_h'], G['cloture_max_min'], G['ecarte_jours'], G['n_min'], G['z']) == (5, 48, 35, 7, 30, 1.96)
    assert G['tennis'] == ['ATP', 'WTA', 'Challenger', 'Grand Chelem'] and 'ITF' not in json.dumps(G)
    # la règle ne change plus : toute retouche change cette empreinte (et ouvre un nouveau bilan)
    assert R.empreinte() == '1ccddf097da2c2acfa30256b114d47b4ceb621a33ecf53627141243b7324c584'
    assert R.PREFIXE == 'prive/radar/' and R.CLE_JOURNAL == 'prive/radar/journal.json'


def test_prix_juste_methode_puissance():
    p = R.p_justes([1.95, 1.95])
    assert abs(p[0] - 0.5) < 1e-9 and abs(sum(p) - 1) < 1e-9
    p = R.p_justes([1.5, 2.6])                              # la méthode du Lab (books.fair_close), pas une copie
    assert abs(1 / p[0] - R.books.fair_close(1.5, 2.6)) < 1e-9 and abs(sum(p) - 1) < 1e-9
    prop = (1 / 2.6) / (1 / 1.5 + 1 / 2.6)
    assert p[1] < prop                                      # l'outsider porte plus de marge qu'en proportion
    q = R.p_justes([2.1, 3.4, 3.6])                         # foot : trois issues
    assert abs(sum(q) - 1) < 1e-6 and q[0] > q[1] > q[2]
    assert R.p_justes([1.5, None]) is None and R.p_justes([1.01, 1.01]) is None and R.p_justes([9, 9]) is None


def test_books_francais_seulement():
    for b in ('winamax.fr', 'unibet.fr', 'pmu'):
        assert R.book_francais(b)
    for b in ('bet365.fr', 'unibet', 'bwin', 'pinnacle', 'betfair-ex', '1xbet'):
        assert not R.book_francais(b)                       # pas agréés ANJ (ou version internationale)
    m = _match(fr={'bet365.fr': (2.10, 1.80), '1xbet': (2.12, 1.80)})
    assert R.signaux(m, T0) == []


# ------------------------------------------------------------------------------------------------ valeur et signal
def test_valeur_et_seuils():
    m = _match(fr={'winamax.fr': (2.10, 1.75)})
    S = R.signaux(m, T0)
    assert len(S) == 1
    s = S[0]
    assert s['book'] == 'winamax.fr' and s['issue'] == 'home' and s['nom'] == 'Joueur A' and s['contre'] == 'Joueur B'
    assert abs(s['valeur'] - (2.10 * 0.5 - 1)) < 1e-4 and abs(s['p'] - 0.5) < 1e-4 and s['prix'] == 2.10
    assert s['delai_min'] == 360 and s['debut'] == '2026-12-15T18:00:00Z' and s['regle'] == R.empreinte()[:12]
    assert R.signaux(_match(fr={'winamax.fr': (2.03, 1.75)}), T0) == []          # +1,5 % : sous le seuil
    assert len(R.signaux(_match(fr={'winamax.fr': (2.04, 1.75)}), T0)) == 1      # +2 % : signal
    assert R.signaux(_match(fr={'winamax.fr': (2.16, 1.75)}), T0) == []          # +8 % : prix douteux, écarté
    # tranche de prix : 1,30 à 4,00
    assert R.signaux(_match(pin=(1.22, 4.60), fr={'winamax.fr': (1.29, 3.0)}), T0) == []
    assert R.signaux(_match(pin=(4.80, 1.20), fr={'winamax.fr': (4.30, 1.1)}), T0) == []
    # le meilleur book français, un seul signal par issue
    S = R.signaux(_match(fr={'winamax.fr': (2.06, 1.7), 'pmu': (2.10, 1.7), 'unibet.fr': (2.05, 1.7)}), T0)
    assert [(x['book'], x['prix']) for x in S] == [('pmu', 2.10)]
    # les deux issues peuvent chacune donner un signal, classés par valeur
    S = R.signaux(_match(fr={'winamax.fr': (2.06, 2.12)}), T0)
    assert [x['issue'] for x in S] == ['away', 'home']


def test_garde_fous_de_temps():
    fr = {'winamax.fr': (2.10, 1.75)}
    assert len(R.signaux(_match(fr=fr), T0 + dt.timedelta(minutes=9))) == 1
    assert R.signaux(_match(fr=fr), T0 + dt.timedelta(minutes=11)) == []          # relevé français trop vieux
    assert R.signaux(_match(fr=fr, t_pin=T0 - dt.timedelta(minutes=11)), T0) == []  # écart Pinnacle / book > 10 min
    m = _match(fr=fr, t_pin=T0 - dt.timedelta(minutes=8))
    assert len(R.signaux(m, T0)) == 1 and R.signaux(m, T0 + dt.timedelta(minutes=8)) == []   # Pinnacle > 15 min
    assert R.signaux(_match(fr=fr, debut=T0 + dt.timedelta(minutes=4)), T0) == []   # trop près du début
    assert len(R.signaux(_match(fr=fr, debut=T0 + dt.timedelta(minutes=5)), T0)) == 1
    assert R.signaux(_match(fr=fr, debut=T0 + dt.timedelta(hours=49)), T0) == []    # trop loin
    # Pinnacle doit coter TOUTES les issues
    m = R.nouveau_match('m2', 'tennis', 'ATP', DEBUT, {'home': 'A', 'away': 'B'})
    R.ajouter(m, 'pinnacle', 'home', [(T0, 1.95)])
    R.ajouter(m, 'winamax.fr', 'home', [(T0, 2.10)])
    assert R.signaux(m, T0) == []
    # un relevé pris après le début n'entre jamais
    R.ajouter(m, 'pinnacle', 'away', [(DEBUT + dt.timedelta(minutes=1), 1.95)])
    assert 'away' not in m['cotes']['pinnacle']


# ------------------------------------------------------------------------------------------------ figer, juger
def test_figer_une_fois_jamais_modifie():
    J = {'entrees': {}}
    s1 = R.signaux(_match(fr={'winamax.fr': (2.10, 1.75)}), T0)
    assert [x['id'] for x in R.figer(J, s1)] == ['tennis|m1|home']
    avant = json.dumps(J, sort_keys=True)
    t1 = T0 + dt.timedelta(minutes=30)
    s2 = R.signaux(_match(fr={'pmu': (2.14, 1.75)}, t=t1), t1)                   # plus tard, un autre prix, un autre book
    assert s2 and R.figer(J, s2) == [] and json.dumps(J, sort_keys=True) == avant
    e = J['entrees']['tennis|m1|home']
    assert (e['book'], e['prix'], e['t']) == ('winamax.fr', 2.10, '2026-12-15T12:00:00Z') and abs(e['p'] - 0.5) < 1e-4


def _avec_cloture(m, quand, pin):
    for i, c in zip(R.ISSUES_2, pin):
        m['cotes']['pinnacle'][i].append((quand, c))
    return m


def test_juger_clv_contre_la_cloture_juste():
    m = _match(fr={'winamax.fr': (2.10, 1.75)})
    J = {'entrees': {}}
    R.figer(J, R.signaux(m, T0))
    assert R.juger(J, {'m1': m}, T0 + dt.timedelta(hours=1)) == (0, 0)             # pas commencé : rien
    _avec_cloture(m, DEBUT - dt.timedelta(minutes=10), (1.80, 2.12))               # Pinnacle a baissé sur ce joueur
    assert R.juger(J, {'m1': m}, DEBUT + dt.timedelta(hours=3), {'m1': 'away'}) == (1, 0)
    e = J['entrees']['tennis|m1|home']
    pc = R.p_justes([1.80, 2.12])[0]
    assert abs(e['juge']['clv'] - (2.10 * pc - 1)) < 1e-4 and e['juge']['clv'] > 0.1
    assert e['resultat'] == {'gagne': False, 'gain': -1.0}                         # affiché…
    B = R.bilan(J['entrees'].values(), tirages=0)
    assert B['sports']['tennis']['total']['moy'] > 0.1                             # …jamais jugé : la CLV seule compte
    fige = (e['prix'], e['book'], e['p'], e['t'])
    assert R.juger(J, {'m1': m}, DEBUT + dt.timedelta(days=2)) == (0, 0)           # jugé une fois
    assert (e['prix'], e['book'], e['p'], e['t']) == fige


def test_cloture_fiable_sinon_ecarte():
    m = _match(fr={'winamax.fr': (2.10, 1.75)})
    J = {'entrees': {}}
    R.figer(J, R.signaux(m, T0))
    # dernier relevé Pinnacle 6 h avant le début : pas une clôture ; et pas après le signal
    assert R.cloture(m, T0) is None
    assert R.juger(J, {'m1': m}, DEBUT + dt.timedelta(days=1)) == (0, 0) and 'ecarte' not in J['entrees']['tennis|m1|home']
    assert R.juger(J, {'m1': m}, DEBUT + dt.timedelta(days=7)) == (0, 1)
    assert 'juge' not in J['entrees']['tennis|m1|home'] and R.bilan(J['entrees'].values(), 0)['ecartes'] == 1
    # un signal pris dans la dernière demi-heure n'est pas jugé contre son propre relevé
    t = DEBUT - dt.timedelta(minutes=20)
    m2 = _match(fr={'winamax.fr': (2.10, 1.75)}, t=t)
    J2 = {'entrees': {}}
    R.figer(J2, R.signaux(m2, t))
    assert R.cloture(m2, t) is None and R.cloture(m2, t - dt.timedelta(minutes=1)) is not None
    # un passage tennis ne juge ni n'écarte jamais un signal d'un autre sport
    J3 = {'entrees': {'basket|b1|home': {'id': 'basket|b1|home', 'sport': 'basket', 'match': 'b1', 'issue': 'home',
                                         'debut': '2026-12-01T19:00:00Z', 't': '2026-12-01T12:00:00Z', 'prix': 2.1}}}
    assert R.juger(J3, {'m1': m}, DEBUT + dt.timedelta(days=30), sports=('tennis',)) == (0, 0)
    assert 'ecarte' not in J3['entrees']['basket|b1|home']


# ------------------------------------------------------------------------------------------------ bilan, verdict, témoin
def _entree(i, clv, sport='tennis', comp='ATP', book='winamax.fr', prix=1.9, valeur=0.03, delai=300, gain=None):
    e = {'id': f'{sport}|x{i}|home', 'sport': sport, 'comp': comp, 'book': book, 'prix': prix, 'valeur': valeur,
         'delai_min': delai, 'debut': f'2026-11-{1 + i % 28:02d}T12:00:00Z', 'regle': R.empreinte()[:12],
         'juge': {'clv': clv}}
    if gain is not None:
        e['resultat'] = {'gagne': gain > 0, 'gain': gain}
    return e


def test_rien_avant_30_puis_verdict_sur_l_intervalle():
    assert R.verdict(R.mesure([0.05] * 29, None)) == 'rien à conclure'
    E = [_entree(i, 0.03 + 0.01 * (i % 3)) for i in range(29)]
    t = R.bilan(E, 0)['sports']['tennis']['total']
    assert t['n'] == 29 and t['verdict'] == 'rien à conclure' and t['moy'] > 0
    E.append(_entree(29, 0.04))
    t = R.bilan(E, 0)['sports']['tennis']['total']
    assert t['n'] == 30 and t['verdict'] == 'tient' and t['ic'][0] > 0
    neg = R.bilan([_entree(i, -0.05 - 0.01 * (i % 3)) for i in range(40)], 0)['sports']['tennis']['total']
    assert neg['verdict'] == 'ne tient pas' and neg['ic'][1] < 0
    flou = R.bilan([_entree(i, 0.06 if i % 2 else -0.05) for i in range(40)], 0)['sports']['tennis']['total']
    assert flou['verdict'] == "pas d'écart net" and flou['ic'][0] < 0 < flou['ic'][1]
    # le gain réel ne change jamais le verdict
    perdants = R.bilan([_entree(i, 0.03 + 0.01 * (i % 3), gain=-1.0) for i in range(40)], 0)['sports']['tennis']['total']
    assert perdants['verdict'] == 'tient' and perdants['gain_moy'] == -1.0 and perdants['resultats'] == 40


def test_intervalle_prudent_jours_et_cases():
    # 60 signaux sur 2 jours seulement : les jours se ressemblent → intervalle plus large que si tout était indépendant
    vals = [0.04] * 30 + [-0.01] * 30
    large = R.mesure(vals, ['j1'] * 30 + ['j2'] * 30)
    etroit = R.mesure(vals, None)
    assert large['ic'][1] - large['ic'][0] > 3 * (etroit['ic'][1] - etroit['ic'][0])
    B = R.bilan([_entree(i, 0.03, comp='ATP' if i % 2 else 'WTA', prix=1.4 + (i % 4) * 0.7, valeur=0.02 + (i % 4) * 0.015,
                         delai=30 + (i % 4) * 400) for i in range(80)], 0)
    dims = {(c['dim'], c['valeur']) for c in B['sports']['tennis']['cases']}
    assert {('comp', 'ATP'), ('comp', 'WTA'), ('book', 'winamax.fr'), ('prix', '1,30–1,60'), ('prix', '2,50–4,00'),
            ('niveau', '2–3 %'), ('niveau', '6–8 %'), ('delai', '< 1 h'), ('delai', '6–24 h')} <= dims
    assert R.tranche_prix(4.0) == '2,50–4,00' and R.tranche_prix(4.01) is None and R.niveau_valeur(0.079) == '6–8 %'
    assert R.tranche_delai(59) == '< 1 h' and R.tranche_delai(2000) == '24–48 h'


def test_temoin_monde_ou_la_case_ne_compte_pas():
    # une vraie case : la WTA à +5 %, l'ATP à −5 % ; total nul
    E = [_entree(i, (0.05 if i % 2 else -0.05) + 0.004 * ((i // 2) % 5 - 2), comp='WTA' if i % 2 else 'ATP') for i in range(120)]
    B = R.bilan(E, tirages=60)
    wta = next(c for c in B['sports']['tennis']['cases'] if c['dim'] == 'comp' and c['valeur'] == 'WTA')
    assert wta['verdict'] == 'tient' and B['cases_qui_tiennent'] >= 1
    assert B['temoin'] is not None and B['temoin'] < 0.5                           # mélangée, la case ne tient plus
    assert R.bilan(E, tirages=60)['temoin'] == B['temoin']                         # tirage fixé : même témoin
    # mélanger ne change pas le total du sport
    assert abs(B['sports']['tennis']['total']['moy']) < 0.01
    # les CLV restent dans leur sport
    E2 = E + [_entree(1000 + i, 0.2, sport='basket', comp='nba') for i in range(40)]
    assert abs(R.bilan(E2, tirages=20)['sports']['basket']['total']['moy'] - 0.2) < 1e-9   # 985 : arrondi flottant selon la machine


def test_regle_retouchee_nouveau_bilan():
    J = {'entrees': {e['id']: e for e in [_entree(i, 0.03) for i in range(5)]}}
    J['entrees']['tennis|x0|home']['regle'] = 'autre_regle_'
    assert R.bilan_journal(J, 0)['figes'] == 4


# ------------------------------------------------------------------------------------------------ jamais d'ITF
def _ligne(uid, book, tournoi, home=((T0, 1.95),), away=((T0, 1.95),), debut=DEBUT):
    f = lambda pts: [[t.isoformat(), c] for t, c in pts]
    return json.dumps({'uid': uid, 'book': book, 'commence_time': debut.isoformat() + 'Z', 'home': 'Joueur A', 'away': 'Joueur B',
                       'tournament': tournoi, 'home_curve': f(home), 'away_curve': f(away)})


def test_jamais_d_itf_ni_de_double():
    for t in ('ITF Men Monastir', 'ITF Women W35 Solarino', 'itf m15', 'UTR Pro Tennis Series', 'ATP Brisbane Doubles',
              'Exhibition', '', None):
        assert R.circuit_tennis(t) is None, t
    assert [R.circuit_tennis(t) for t in ('ATP Brisbane', 'WTA Auckland', 'Challenger Canberra', 'Australian Open Men')] == \
        ['ATP', 'WTA', 'Challenger', 'Grand Chelem']
    L = []
    for uid, t in (('a', 'ATP Brisbane'), ('i', 'ITF Men Monastir'), ('d', 'WTA Auckland Doubles')):
        L += [_ligne(uid, 'pinnacle', t), _ligne(uid, 'winamax.fr', t, home=((T0, 2.10),)), _ligne(uid, 'bet365', t)]
    M = R.matchs_tennis(L)
    assert set(M) == {'a'} and set(M['a']['cotes']) == {'pinnacle', 'winamax.fr'}  # ni ITF, ni double, ni book étranger
    assert [s['id'] for m in M.values() for s in R.signaux(m, T0)] == ['tennis|a|home']
    assert len(list(R.utiles(L))) == 6                                             # tri rapide : Pinnacle et books français


# ------------------------------------------------------------------------------------------------ le rejeu
def test_rejeu_tennis_premier_releve_et_prix_tenu():
    t1, t2, t3 = T0, T0 + dt.timedelta(minutes=5), T0 + dt.timedelta(minutes=20)
    clo = DEBUT - dt.timedelta(minutes=5)
    L = [_ligne('a', 'pinnacle', 'ATP Brisbane', home=((t1, 1.95), (t2, 1.95), (t3, 1.95), (clo, 1.85)),
                away=((t1, 1.95), (t2, 1.95), (t3, 1.95), (clo, 2.05))),
         _ligne('a', 'winamax.fr', 'ATP Brisbane', home=((t1, 1.90), (t2, 2.08), (t3, 2.12)), away=((t1, 1.80), (t2, 1.75), (t3, 1.72))),
         _ligne('a', 'winamax.fr', 'ATP Brisbane', home=((t1, 9.0),), away=((t1, 9.0),))]      # doublon : ignoré
    M = R.matchs_tennis(L)
    E = R.rejeu_match(M['a'], 'home')
    assert len(E) == 1
    e = E[0]
    assert (e['t'], e['prix'], e['tenu']) == ('2026-12-15T12:05:00Z', 2.08, True)   # le PREMIER relevé qui remplit la règle
    assert abs(e['juge']['clv'] - (2.08 * R.p_justes([1.85, 2.05])[0] - 1)) < 1e-4 and e['resultat']['gain'] == 1.08
    D = R.rejeu_matchs(M, {'a': 'home'}, tirages=5)
    assert D['donnees']['avec_un_book_francais'] == 1 and D['donnees']['books_francais'] == ['winamax.fr']
    assert D['bilan']['juges'] == 1 and D['bilan']['sports']['tennis']['total']['verdict'] == 'rien à conclure'
    X = D['ecarts']['books']
    assert list(X)[0] == 'tous' and X['winamax.fr']['releves'] == 6 and 0 < X['winamax.fr']['au_moins_2pct'] < 1
    txt = R.texte_rejeu({'tennis': D})
    assert 'rien à conclure avant 30' in txt and 'Winamax' in txt
    pub = R.texte_rejeu({'tennis': D}, avec_books=False, html=False)
    assert 'inamax' not in pub and 'Joueur' not in pub and '2,08' not in pub


CSV_FOOT = '\n'.join([
    'Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,FTR,B365H,B365D,B365A,PSH,PSD,PSA,MaxH,MaxD,MaxA,AvgH,AvgD,AvgA,PSCH,PSCD,PSCA',
    'F1,14/08/2026,20:00,Dom,Ext,2,1,H,2.20,3.40,3.50,2.10,3.50,3.70,2.25,3.60,3.80,2.08,3.40,3.55,1.95,3.60,4.10',
    'F1,15/08/2026,20:00,Trois,Quatre,0,0,D,2.00,3.30,3.60,2.10,3.50,3.70,2.12,3.55,3.75,2.02,3.35,3.60,2.10,3.50,3.70',
    'E0,15/08/2026,15:00,Autre,Div,1,0,H,2.20,3.40,3.50,2.10,3.50,3.70,2.25,3.60,3.80,2.08,3.40,3.55,1.95,3.60,4.10',
    'F1,16/08/2026,20:00,Sans,Cloture,1,0,H,2.20,3.40,3.50,2.10,3.50,3.70,2.25,3.60,3.80,2.08,3.40,3.55,,,'])


def test_rejeu_foot_indicatif_trois_issues():
    L = R.lire_foot(CSV_FOOT, 'F1', '2627')
    assert [x['id'] for x in L] == ['F1:2026-08-14:Dom:Ext', 'F1:2026-08-15:Trois:Quatre']   # autre division, sans clôture : écartés
    S = R.signaux_foot(L)
    p, pc = R.p_justes([2.10, 3.50, 3.70]), R.p_justes([1.95, 3.60, 4.10])
    e = next(x for x in S['grand book étranger'] if x['issue'] == 'home')
    assert abs(e['valeur'] - (2.20 * p[0] - 1)) < 1e-9 and 0.02 <= e['valeur'] < 0.08
    assert abs(e['juge']['clv'] - (2.20 * pc[0] - 1)) < 1e-9 and e['resultat'] == {'gagne': True, 'gain': 2.20 - 1}
    assert e['sport'] == 'foot · grand book étranger' and e['delai_min'] is None
    assert all(x['match'] != 'F1:2026-08-15:Trois:Quatre' for x in S['grand book étranger'])    # sous le prix juste : rien
    vus = []
    D = R.rejeu_foot(telecharger=lambda url: vus.append(url) or (CSV_FOOT if url.endswith('2627/F1.csv') else ''),
                     tirages=0, saisons=('2627',), journal=lambda *_: None)
    assert len(vus) == 7 and D['donnees']['matchs'] == 2 and D['donnees']['books_francais'] == []
    assert 'INDICATIF' in D['donnees']['note'] and set(D['bilan']['sports']) <= {'foot · ' + n for n, _ in R.COLONNES_FOOT}
    assert 'aucun book français' in R.texte_rejeu({'foot': D})


# ------------------------------------------------------------------------------------------------ basket
class CF:
    def __init__(self, o=None): self.o = dict(o or {})
    def get(self, k): return self.o.get(k)
    def put(self, k, v): self.o[k] = v


def _fx(fid, h, prix):
    """prix : {book: (home, away)} — marché vainqueur 201."""
    odds = {b: {'a': {'marketId': 201, 'outcomeId': 2011, 'bookmakerOutcomeId': 'home', 'price': ph},
                'b': {'marketId': 201, 'outcomeId': 2012, 'bookmakerOutcomeId': 'away', 'price': pa}} for b, (ph, pa) in prix.items()}
    return {'fixtureId': fid, 'startTime': int(dt.datetime(2026, 12, 15, h, 0, tzinfo=dt.timezone.utc).timestamp()),
            'tournament': {'tournamentId': 132}, 'participants': {'participant1Name': 'Boston Celtics', 'participant2Name': 'Miami Heat'},
            'odds': odds}


CFG = {'book': 'pinnacle', 'tournois': {'nba': 132}, 'marche': {'id': 201, 'home': 2011, 'away': 2012}}


def test_basket_books_francais_dans_la_meme_requete():
    assert set(C.BOOKS_FR) <= R.books.ANJ_FR and 'pinnacle' not in C.BOOKS_FR
    now = dt.datetime(2026, 12, 15, 12, 0, tzinfo=dt.timezone.utc)
    cf, vus = CF({C.CLE_CONFIG: json.dumps(CFG).encode()}), []

    def api(chemin, p):
        vus.append(dict(p))
        return [_fx('f1', 18, {'pinnacle': (1.95, 1.95), 'winamax.fr': (2.10, 1.70)}), _fx('f2', 19, {'pinnacle': (1.5, 2.7)})], 200
    assert C.programme(cf, api, now, journal=lambda *_: None) == 'ok'
    assert len(vus) == 1 and vus[0]['bookmakers'] == 'pinnacle,winamax.fr,unibet.fr,pmu'       # UNE requête, pas une de plus
    M = json.loads(cf.o[C.PREFIXE + '2026-12.json'])
    assert M['f1']['history'] == [{'t': '2026-12-15T12:00:00Z', 'home': 1.95, 'away': 1.95}]     # la référence ne change pas de forme
    assert M['f1']['fr'] == {'winamax.fr': [{'t': '2026-12-15T12:00:00Z', 'home': 2.1, 'away': 1.7}]} and 'fr' not in M['f2']
    # le radar lit ces relevés : même heure, donc comparables
    RM = R.matchs_basket([M])
    S = R.signaux(RM['f1'], T0)
    assert [(s['id'], s['book'], s['comp'], s['tournoi']) for s in S] == [('basket|f1|home', 'winamax.fr', 'nba', 'NBA')]
    assert R.signaux(RM['f2'], T0) == []                                                          # pas de prix français : rien


def test_basket_garde_fou_demande_elargie():
    now = dt.datetime(2026, 12, 15, 17, 45, tzinfo=dt.timezone.utc)
    debuts = {'fixtures': {'f1': {'t': '2026-12-15T18:00:00Z', 'comp': 'nba'}}}
    cf, vus = CF({C.CLE_CONFIG: json.dumps(CFG).encode(), C.CLE_DEBUTS: json.dumps(debuts).encode()}), []

    def api(chemin, p):
        vus.append(p['bookmakers'])
        return ([] if ',' in p['bookmakers'] else [_fx('f1', 18, {'pinnacle': (1.9, 2.0)})]), 200
    assert C.avant(cf, api, now, journal=lambda *_: None) == 'ok'
    assert vus == ['pinnacle,winamax.fr,unibet.fr,pmu', 'pinnacle']                    # une seconde requête, une seule fois
    assert json.loads(cf.o[C.PREFIXE + '2026-12.json'])['f1']['history'][-1]['home'] == 1.9   # la clôture n'est pas perdue
    assert json.loads(cf.o[C.CLE_BOOKS_FR])['coupe_jusqua'] == '2026-12-22T17:45:00Z'
    C.avant(cf, api, now + dt.timedelta(minutes=3), journal=lambda *_: None)
    assert vus[2:] == ['pinnacle']                                                     # coupés 7 jours : plus de demande élargie
    assert C.books_demandes(CFG, {'coupe_jusqua': '2026-12-22T17:45:00Z'}, now + dt.timedelta(days=8)) == 'pinnacle,winamax.fr,unibet.fr,pmu'


# ------------------------------------------------------------------------------------------------ passage, journal, message
def test_passage_fige_juge_et_message(tmp_path):
    cf = R.Dossier(str(tmp_path))
    msgs, lignes = [], []
    m = _match(fr={'winamax.fr': (2.10, 1.75), 'pmu': (2.05, 2.06)})
    txt = R.passage(cf, {'m1': m}, T0, 'tennis', envoyer=msgs.append, journal_txt=lignes.append)
    assert txt and msgs == [txt]
    assert txt.index('Winamax') < txt.index('PMU')                                # classés par valeur attendue (+5 % puis +3 %)
    for mot in ('Radar de valeur (privé)', '+5,0 %', '<b>2,10</b>', 'Joueur A', 'contre Joueur B', 'ATP Brisbane',
                'mar. 15/12 19:00', 'dans 6 h 00', 'prix juste 2,00', 'Bilan CLV', 'rien à conclure avant 30', 'Ne pas diffuser'):
        assert mot in txt, mot
    J = json.loads((tmp_path / 'prive' / 'radar' / 'journal.json').read_text(encoding='utf-8'))
    assert set(J['entrees']) == {'tennis|m1|home', 'tennis|m1|away'}
    # passage suivant, mêmes prix : rien de nouveau → aucun message
    t1 = T0 + dt.timedelta(minutes=5)
    assert R.passage(cf, {'m1': _match(fr={'winamax.fr': (2.12, 1.75)}, t=t1)}, t1, 'tennis', envoyer=msgs.append,
                     journal_txt=lignes.append) is None and len(msgs) == 1
    # aucun signal : rien n'est envoyé
    assert R.message([], R.bilan([], 0), T0) is None
    # après le match : jugé, le bilan en une ligne suit
    _avec_cloture(m, DEBUT - dt.timedelta(minutes=10), (1.80, 2.12))
    R.passage(cf, {'m1': m}, DEBUT + dt.timedelta(hours=2), 'tennis', {'m1': 'home'}, journal_txt=lignes.append)
    J2 = json.loads((tmp_path / 'prive' / 'radar' / 'journal.json').read_text(encoding='utf-8'))
    e = J2['entrees']['tennis|m1|home']
    assert e['juge']['clv'] > 0 and e['resultat']['gagne'] is True and (e['prix'], e['book']) == (2.10, 'winamax.fr')
    B = json.loads((tmp_path / 'prive' / 'radar' / 'bilan.json').read_text(encoding='utf-8'))['bilan']
    assert B['juges'] == 2 and 'tennis 2 jugés' in R.ligne_bilan(B)
    # le journal du run (public) : des nombres seulement
    for l in lignes:
        assert 'inamax' not in l and 'Joueur' not in l and '2,1' not in l and '2.1' not in l


def test_journal_partage_fusion_sans_perte():
    notre = {'entrees': {'a': {'prix': 2.0, 'juge': {'clv': 0.01}}, 'b': {'prix': 3.0}}}
    autre = {'entrees': {'a': {'prix': 2.5}, 'c': {'prix': 1.5}}}
    F = R.fusionner(notre, autre)
    assert set(F['entrees']) == {'a', 'b', 'c'}
    assert F['entrees']['a'] == {'prix': 2.5, 'juge': {'clv': 0.01}}               # le signal figé du coffre ne change pas

    class Occupe(R.Dossier):
        """Un coffre où quelqu'un d'autre écrit entre notre lecture et notre écriture (une fois)."""
        n = 0

        def put(self, cle, data, if_match=None, create_only=False, **k):
            if cle == R.CLE_JOURNAL and self.n == 0:
                self.n = 1
                super().put(cle, json.dumps(autre).encode())
                raise type('PreconditionFailed', (Exception,), {})(cle)
            super().put(cle, data)
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        cf = Occupe(d)
        out = R.ecrire_journal(cf, notre, None)
        assert set(out['entrees']) == {'a', 'b', 'c'} and json.loads(cf.get(R.CLE_JOURNAL))['entrees']['a']['prix'] == 2.5


# ------------------------------------------------------------------------------------------------ rien de privé ne sort
def test_agregats_publics_sans_prix_ni_nom_ni_book():
    E = [_entree(i, 0.03 + 0.01 * (i % 3), book='winamax.fr' if i % 2 else 'pmu') for i in range(40)]
    for e in E:
        e.update({'nom': 'Joueur Secret', 'contre': 'Adversaire Secret', 'pin': 1.87})
    B = R.bilan(E, 5)
    P = json.dumps(R.public(B), ensure_ascii=False)
    for interdit in ('winamax', 'pmu', 'Secret', '1.87', '"prix": 1.9', 'book'):
        assert interdit not in P, interdit
    assert R.public(B)['sports']['tennis']['total'] == {'n': 40, 'clv_pct': 3.98, 'ic_pct': R.public(B)['sports']['tennis']['total']['ic_pct'],
                                                        'verdict': 'tient'}
    t = R.texte_bilan(B, 'Bilan', avec_books=False, html=False)
    assert 'inamax' not in t and 'PMU' not in t and 'Secret' not in t and 'Book' not in t
    assert 'Winamax' in R.texte_bilan(B, 'Bilan')                                  # la version privée, elle, nomme les books


def test_rien_dans_le_depot_ni_sur_le_site():
    src = (R_ / 'simulateur' / 'radar_valeur.py').read_text(encoding='utf-8')
    assert 'site/' not in src.replace('prive/', '') and 'TELEGRAM_PUBLIC' not in src
    # aucune écriture de fichier hors du coffre (R2 ou dossier --local)
    assert re.findall(r"""['"][wa]b?['"]\)""", src) == ["'wb')"] and "open(self._p(cle), 'wb')" in src
    hors_demande = src.replace('trouve les meilleurs matchs à\n  jouer', '')          # la phrase de Lucas, citée dans la docstring
    for mot in ('à jouer', 'pari sûr', 'mise conseillée', 'misez', 'RAPIDAPI', 'api_get'):   # ni conseil, ni requête au fournisseur
        assert mot not in hors_demande.replace('matchs à jouer »', ''), mot
    assert not list((R_ / 'simulateur').glob('radar*.json')) and not (R_ / 'site' / 'radar').exists()


def test_workflows():
    W = R_ / '.github' / 'workflows'
    r = (W / 'radar_valeur.yml').read_text(encoding='utf-8')
    for y in (r, (W / 'basket_cotes.yml').read_text(encoding='utf-8')):
        for ligne in y.splitlines():
            m = re.match(r'\s*(?:- )?name:\s*(.+)$', ligne)
            assert not m or ': ' not in m.group(1), ligne
    assert r.splitlines()[0] == 'name: Radar de valeur - rejeu (paquet 984)'
    assert 'python simulateur/radar_valeur.py --rejeu "$SPORTS" --telegram .' in r and 'workflow_dispatch' in r
    assert "cron: '37 9 * * 1'" in r and 'contents: read' in r and 'git push' not in r and 'git add' not in r
    assert 'RAPIDAPI_KEY' not in r                                                 # 0 requête au fournisseur de cotes
    for y in (r, (W / 'basket_cotes.yml').read_text(encoding='utf-8')):
        assert 'TELEGRAM_PUBLIC' not in y
        for s in re.findall(r'(?:TOKEN|KEY|SECRET\w*|ENDPOINT|CHAT_ID): *(\S+)', y):
            assert s.startswith('${{') or s.startswith("'"), s                     # aucun secret écrit
    c = (W / 'courbes_alertes.yml').read_text(encoding='utf-8')
    assert ('CURVES=book_curves_live.jsonl python scripts/discret.py -- python simulateur/radar_valeur.py --direct tennis '
            '--telegram || true') in c
    assert c.index('scripts/h14_signal.py || true') < c.index('radar_valeur.py --direct tennis') < c.index('scripts/direct_matchs.py')
    b = (W / 'basket_cotes.yml').read_text(encoding='utf-8')
    assert 'python simulateur/radar_valeur.py --direct basket --telegram' in b and 'continue-on-error: true' in b
    for f in ('/simulateur/radar_valeur.py', '/simulateur/carte_valeur.py', '/simulateur/telegram_envoi.py',
              '/Tennis_Edge_Lab/books.py', '/Tennis_Edge_Lab/tennis_meta.py', '/scripts/r2_io.py'):
        assert f in b, f


def test_usage_sans_mode():
    assert R.main(['radar_valeur.py']) == 2
