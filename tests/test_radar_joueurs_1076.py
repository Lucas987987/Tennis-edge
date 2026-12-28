"""1076 (18/12/2026, Lucas : « une rubrique, privée pour le moment, qui d'après les stats des joueurs comme dans la fiche
détecte […] par rapport aux 5 et 10 derniers matchs, à l'équipe qu'il affronte + tous critères ») — le radar joueurs
EUROPE (basket/radar_reperes_europe.py, règle écrite avant le code), la ligne de fin des repères NBA « ligne »
(scripts/cotes_basket.py, lignes_fin_nba) et la CLV des lignes, la rubrique privée 🎯 Radar joueurs
(basket/radar_joueurs.py, worker, carte de l'admin). 100 % privé ; le journal public ne reçoit que des nombres. Sans
réseau, tout dans tmp_path."""
import datetime as dt
import json
import pathlib
import re
import sys

R_ = pathlib.Path(__file__).resolve().parents[1]
for p in (R_ / 'basket', R_ / 'basket' / 'nba', R_ / 'scripts'):
    sys.path.insert(0, str(p))
import radar_reperes_europe as RE  # noqa: E402
import radar_reperes_nba as RN  # noqa: E402
import radar_joueurs as RJ  # noqa: E402
import cotes_basket as CB  # noqa: E402

UTC = dt.timezone.utc
T0 = dt.datetime(2026, 12, 18, 16, 40, tzinfo=UTC)          # passage de fin d'après-midi
DEBUT = '2026-12-18T19:45Z'
MID = 'E2026_101'
ST_FICHE = ['points', 'rebonds', 'passes', 't3_reussis', 'minutes', 'interceptions', 'contres', 'pertes', 'evaluation']
# 12 matchs autour de 12,5 points : 7 sur 12 au-dessus de 12,5, 6 des 10 derniers
PTS = [16, 14, 11, 15, 13, 10, 14, 9, 13, 12, 15, 8]


def v18(mi=28, pts=12, reb=4, pas=3, t3=1, ev=12):
    v = [0] * 18
    v[0], v[1], v[4], v[10], v[11], v[17] = mi, pts, t3, reb, pas, ev
    return v


def jeux(pts, mi=None, adv=None):
    n = len(pts)
    return [[f'2026-12-{17 - k:02d}' if k < 17 else f'2026-11-{47 - k:02d}', (adv or ['CCC'] * n)[k], 'D' if k % 2 == 0 else 'E']
            + v18((mi or [28] * n)[k], pts[k]) for k in range(n)]


def joueur(pid='E:P1', nom='Marco Essai', algo=1, **k):
    s = {'minutes': [28.0, 22.0, 33.0, 1], 'points': [15.5, 9.0, 22.0, algo], 'rebonds': [4.0, 1.0, 7.5, 1],
         'passes': [3.0, 1.0, 6.0, 1], 't3_reussis': [1.2, 0.0, 3.0, 0], 'evaluation': [14.0, 4.0, 24.0, 1]}
    return dict({'id': pid, 'nom': nom, 's': s, 'presence': [5, 5], 'h2h': []}, **k)


def doc(joueurs_dom, historiques, maintenant=T0, debut=DEBUT, termines=(), comp='E'):
    return {'genere_le': (maintenant - dt.timedelta(minutes=10)).isoformat(), 'saison': 2026,
            'matchs': [{'id': MID, 'comp': comp, 'date': '2026-12-18', 'debut': debut, 'statut': 'a_venir',
                        'dom': {'code': 'AAA'}, 'ext': {'code': 'BBB'},
                        'joueurs': {'dom': joueurs_dom, 'ext': [dict(joueur('E:X9', 'Absent Adverse'), incertain=1)]}}] + list(termines),
            'joueurs': {pid: {'nom': 'x', 'comp': comp, 'jeux': h} for pid, h in historiques.items()}}


def fiche():
    return {'st': ST_FICHE,
            'eq': {'E:BBB': {'p': ['trois', 'rapide'], 's': 2026,
                             'm': {'rythme': [74.1, 3, 20], 'trois_c': [10.2, 2, 20], 'deux_c': [52.0, 9, 20], 'reb_c': [36.0, 11, 20]}}},
            'j': {'E:P1': {'a': {'BBB': {'fl': [[18, 4, 3, 2, 30, 1, 0, 2, 17], [11, 3, 2, 1, 25, 0, 0, 1, 8],
                                                [14, 5, 4, 2, 29, 1, 0, 2, 15]], 'fd': 2023,
                                         'pr': [[1, 15, 4, 3, 2, 28, 1, 0, 2, 14], [2, 10, 3, 2, 1, 27, 0, 0, 1, 9]], 'pd': 2025}}}}}


def termine(reels):
    L = [{'id': pid, 'nom': 'x', 'r': r} for pid, r in reels.items()] + [{'id': f'E:f{k}', 'nom': 'figurant', 'r': v18()} for k in range(12)]
    return {'id': MID, 'comp': 'E', 'date': '2026-12-18', 'statut': 'termine', 'joueurs': {'dom': L, 'ext': []}}


def coffre(tmp_path, d, avec_fiche=True):
    cf = RE.Dossier(str(tmp_path / 'coffre'))
    cf.put(RE.CLE_DOC, json.dumps(d).encode())
    if avec_fiche:
        cf.put(RE.CLE_FICHE, json.dumps(fiche()).encode())
    return cf


def cas_simple(**k):
    return doc([joueur(**k)], {'E:P1': jeux(PTS)})


# ================================================================================================ 1. la règle Europe
def test_regle_europe_ecrite_avant_le_code_sans_toucher_a_la_regle_nba():
    src = (R_ / 'basket' / 'radar_reperes_europe.py').read_text(encoding='utf-8')
    assert src.index('RÈGLE EUROPE ÉCRITE AVANT LE CODE') < src.index('\nimport ')
    for mot in ('LE PIÈGE', 'NE CLASSE DONC PAS par taux de réussite', 'CONTEXTE', 'au moins 10 matchs', 'minutes stables',
                'au moins 4\n     des 5 dernières feuilles', '18 minutes', 'évaluation (PIR)', 'FIGÉ', 'JUGÉ', 'TÉMOIN',
                'avant 30 cas', '100 % PRIVÉ', 'NOMBRES', "jamais d'ITF", 'Aucun conseil', 'AUCUN APPEL API',
                'face\n     à l\'adversaire sur tout notre historique', "profil de l'adversaire", 'absents'):
        assert mot in RE.__doc__, mot
    assert RE.STATS == ('points', 'rebonds', 'passes', 't3_reussis', 'evaluation')
    assert RE.REGLE['matchs_saison_min'] == 10 and RE.REGLE['conclusion_min'] == 30 and RE.REGLE['competitions'] == ['E', 'U']
    assert len(RE.empreinte()) == 12 and RE.empreinte() != RN.empreinte()
    assert RE.empreinte() != RE.empreinte(dict(RE.REGLE, matchs_saison_min=11))
    assert RN.empreinte() == '8948191fa58b'                       # la règle NBA (1043) et son empreinte ne bougent pas
    code = src[src.index('\nimport '):]
    assert not re.search(r'urllib|requests|http://|https://', code) and 'itf' not in code.lower()
    for cle in (RE.PREFIXE, RE.PREFIXE_JOURNAL, RE.CLE_BILAN, RJ.CLE_PAGE, RJ.CLE_BILAN_CLV, RJ.PREFIXE_CLV, CB.PREFIXE_CLV_NBA):
        assert cle.startswith('prive/'), cle
    assert "cf.put(CLE_DOC" not in src and "cf.put(CLE_FICHE" not in src             # lus, jamais écrits


def test_signal_europe_avec_tout_le_contexte():
    ex, ret = RE.examiner(cas_simple(), cas_simple()['matchs'][0], RE.historique_doc(cas_simple()), fiche())
    assert sorted(s for _, s, _ in ex) == ['evaluation', 'passes', 'points', 'rebonds']   # t3 : pas une projection de l'algo
    assert [r['stat'] for r in ret] == ['points']
    r = ret[0]
    assert r['seuil'] == 12.5 and r['source_seuil'] == 'moyenne_saison' and r['sens'] == 'plus' and r['ligne'] is None
    assert r['ecart'] == 3.0 and r['ecart_relatif'] == round(3.0 / 6.5, 3) and r['comp'] == 'E' and r['lieu'] == 'domicile'
    c = r['contexte']
    assert c['saison'] == [7, 12] and c['d5'] == [4, 5] and c['d10'] == [6, 10] and c['moy5'] == 13.8
    assert c['face'] == {'serie': [2, 3], 'moyenne': 14.33, 'depuis': 2023, 'source': 'historique'}   # h2h long (fiche)
    assert c['profil']['profils'] == ['concède à 3 points', 'rythme rapide'] and c['profil']['serie'] == [1, 2]
    assert c['profil']['mesures']['trois_c'] == [10.2, 2, 20]
    assert c['lieu']['ici'] == 'domicile' and c['lieu']['serie'] == [5, 6]               # ses matchs à domicile
    assert c['absents'] == {'equipe': [], 'adversaire': ['Absent Adverse']}
    # sans fiche : les 6 derniers face-à-face du document
    d = doc([joueur(h2h=[['2026-10-01', 'E'] + v18(pts=20), ['2025-03-01', 'D'] + v18(pts=9)])], {'E:P1': jeux(PTS)})
    _, ret = RE.examiner(d, d['matchs'][0], RE.historique_doc(d), {})
    assert ret[0]['contexte']['face'] == {'serie': [1, 2], 'moyenne': 14.5, 'depuis': None, 'source': 'document'}
    assert 'profil' not in ret[0]['contexte']


def test_le_piege_et_l_echantillon_europe():
    H = {'E:P1': jeux(PTS)}
    m = lambda d: (d, d['matchs'][0])                                # noqa: E731
    for d in (doc([joueur()], {'E:P1': jeux(PTS[:9])}),                                     # 9 matchs : trop peu
              doc([joueur(presence=[3, 5])], H),                                            # 3 des 5 dernières feuilles
              doc([joueur(incertain=1)], H),                                                # incertain
              doc([joueur()], {'E:P1': jeux(PTS, mi=[34, 12] * 6)}),                       # minutes instables
              doc([joueur()], {'E:P1': jeux(PTS, mi=[15] * 12)})):                          # moins de 18 minutes
        dd, mm = m(d)
        assert RE.examiner(dd, mm, RE.historique_doc(dd), fiche()) == ([], []), d['matchs'][0]['joueurs']['dom'][0]
    d = doc([joueur(algo=0)], H)                                       # la moyenne affichée faute de mieux : pas examinée
    ex, ret = RE.examiner(d, d['matchs'][0], RE.historique_doc(d), fiche())
    assert 'points' not in [s for _, s, _ in ex] and ret == []
    # un « 10 sur 10 » sans écart de projection n'est pas retenu ; un historique contraire non plus
    d = doc([joueur()], {'E:P1': jeux([16] * 12)})
    d['matchs'][0]['joueurs']['dom'][0]['s']['points'] = [16.2, 10.0, 22.0, 1]
    assert RE.examiner(d, d['matchs'][0], RE.historique_doc(d), fiche())[1] == []
    d = doc([joueur()], {'E:P1': jeux([8, 9, 10, 9, 8, 30, 10, 9, 8, 30, 9, 10])})
    assert [r for r in RE.examiner(d, d['matchs'][0], RE.historique_doc(d), fiche())[1] if r['stat'] == 'points'] == []


def test_un_match_europeen_examine_une_fois_avant_son_debut():
    d = cas_simple()
    assert [m['id'] for m in RE.a_examiner(d, T0, set())] == [MID]
    assert RE.a_examiner(d, T0, {MID}) == []                                               # déjà au journal
    assert RE.a_examiner(d, T0 - dt.timedelta(hours=2), set()) == []                        # plus de 4 h 30 avant
    assert RE.a_examiner(d, dt.datetime(2026, 12, 18, 19, 46, tzinfo=UTC), set()) == []     # commencé
    vieux = dict(d, genere_le=(T0 - dt.timedelta(hours=4)).isoformat())
    assert RE.a_examiner(vieux, T0, set()) == []                                            # document trop vieux
    nba = doc([joueur()], {'E:P1': jeux(PTS)}, comp='N')
    assert RE.a_examiner(nba, T0, set()) == []                                              # la NBA a son propre radar


# ================================================================================================ 2. passage Europe
def test_passage_europe_fige_envoie_et_journal_en_nombres(tmp_path):
    cf = coffre(tmp_path, cas_simple())
    envois, pub = [], []
    assert RE.passage(cf, T0, envoyer=lambda t: envois.append(t) or True, journal=pub.append) == 'envoye'
    L = RE.lire_journal(cf)[1]
    S = [l for l in L if l['type'] == 'signal']
    assert len(S) == 1 and S[0]['regle'] == RE.empreinte() and S[0]['paquet'] == 1076 and S[0]['rang'] == 1 and S[0]['montre']
    T = [l for l in L if l['type'] == 'temoin']
    assert len(T) == 1 and len(T[0]['cas']) == 4 and T[0]['comp'] == 'E'
    ecrits = sorted(k for k, _ in cf.list('') if k not in (RE.CLE_DOC, RE.CLE_FICHE))
    assert ecrits == ['prive/basket/radar_europe/bilan.json', 'prive/basket/radar_europe/signaux_2026-12.jsonl']
    t = envois[0]
    assert '🎯 Radar joueurs Europe' in t and 'Marco Essai' in t and 'projection 15,5' in t and 'seuil 12,5' in t
    # 1083 (19/12/2026, Lucas : « sous 2,5 : 4 des 5 derniers ») : les séries se lisent dans le sens du signal
    assert 'face à BBB 2 des 3 (depuis 2023)' in t and 'concède à 3 points' in t and 'Absent Adverse' in t
    assert 'signal' in t and 'Information seulement' in t and RE.mots_interdits(t, ['Marco Essai', 'Absent Adverse']) == []
    for mot in ('value', 'pari', 'cote', 'conseil', 'à jouer', 'mise', 'bookmaker', 'pinnacle'):
        assert not re.search(r'(?<![\wÀ-ÿ])' + mot + r'(?![\wÀ-ÿ])', t, re.I), mot
    assert pub and all('Marco' not in x and 'Essai' not in x and '12,5' not in x and '15,5' not in x for x in pub)
    assert re.search(r'1 match\(s\) examiné\(s\), 4 cas, 1 signal\(aux\) figé\(s\)', pub[-1])
    # le passage suivant ne refait rien ; après le match, le jugement est AJOUTÉ (lignes figées octet pour octet)
    avant = cf.get('prive/basket/radar_europe/signaux_2026-12.jsonl')
    assert RE.passage(cf, T0 + dt.timedelta(minutes=30), envoyer=lambda t: True, journal=lambda x: None) == 'rien'
    d = doc([], {}, maintenant=T0 + dt.timedelta(hours=6), termines=[termine({'E:P1': v18(pts=17)})])
    d['matchs'] = d['matchs'][1:]
    cf.put(RE.CLE_DOC, json.dumps(d).encode())
    pub = []
    assert RE.passage(cf, T0 + dt.timedelta(hours=6), envoyer=lambda t: True, journal=pub.append) == 'juge'
    apres = cf.get('prive/basket/radar_europe/signaux_2026-12.jsonl')
    assert apres.startswith(avant) and len(apres) > len(avant)
    L = RE.lire_journal(cf)[1]
    J = [l for l in L if l['type'] == 'jugement']
    assert len(J) == 1 and J[0]['issue'] == 'reussi' and J[0]['reel'] == 17.0
    tj = [l for l in L if l['type'] == 'temoin_juge'][0]
    assert tj['n']['points'] == [1, 0, 0] and tj['n']['rebonds'] == [0, 1, 0]
    B = json.loads(cf.get(RE.CLE_BILAN))['bilan']
    assert B['juges'] == 1 and all("rien n'est conclu" in c['verdict'] for c in B['cases'])
    assert all('Marco' not in x for x in pub)


def test_bilan_europe_rien_avant_30_puis_contre_le_temoin():
    L = []
    for k in range(40):
        L.append({'type': 'signal', 'id': f's{k}', 'sens': 'plus', 'stat': 'points', 'montre': k < 8})
        L.append({'type': 'jugement', 'id': f's{k}', 'issue': 'reussi' if k < 32 else 'manque'})
    L.append({'type': 'temoin_juge', 'id': 't', 'n': {'points': [100, 100, 0]}})
    B = RE.bilan(L)
    cas = {(c['sens'], c['stat'], c['montres']): c for c in B['cases']}
    assert cas[('plus', 'toutes', False)]['n'] == 40 and cas[('plus', 'toutes', False)]['verdict'] == 'au-dessus du témoin'
    assert "rien n'est conclu" in cas[('plus', 'toutes', True)]['verdict']                # 8 mis en avant : < 30
    assert RE.bilan(L[:10])['cases'][0]['verdict'].startswith("rien n'est conclu")


def test_journal_europe_illisible_jamais_ecrase(tmp_path):
    cf = coffre(tmp_path, cas_simple())
    cf.put('prive/basket/radar_europe/signaux_2026-12.jsonl', b'{abime\n')
    try:
        RE.passage(cf, T0, envoyer=lambda t: True, journal=lambda x: None)
        assert False
    except SystemExit as x:
        assert 'illisible' in str(x)
    assert cf.get('prive/basket/radar_europe/signaux_2026-12.jsonl') == b'{abime\n'


def test_ligne_de_commande_europe_sans_reseau(tmp_path, capsys, monkeypatch):
    for k in ('TELEGRAM_TOKEN', 'TELEGRAM_CHAT_ID', 'R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        monkeypatch.delenv(k, raising=False)
    coffre(tmp_path, cas_simple())
    assert RE.main(['radar', '--local', str(tmp_path / 'coffre'), '--sans-telegram']) == 0
    sortie = capsys.readouterr().out
    assert 'radar joueurs Europe' in sortie and 'Marco' not in sortie
    monkeypatch.setattr(RE.PO, '_coffre', lambda: None)
    assert RE.main(['radar']) == 0 and 'coffre R2 indisponible' in capsys.readouterr().out


# ================================================================================================ 3. CLV des lignes
def fin(sens='plus', det=24.5, fin_=25.5, pdet=(1.80, 2.05), pfin=(1.90, 1.90), alt=(1.62, 2.30), **k):
    return dict({'type': 'ligne_fin', 'id': 'r1', 'sens': sens, 'ligne_det': det, 'ligne_fin': fin_, 'prix_det': list(pdet) if pdet else None,
                 'prix_fin': list(pfin) if pfin else None, 'prix_fin_ligne_det': list(alt) if alt else None,
                 'fige_le': '2026-12-16T22:50:00+00:00', 'releve_le': '2026-12-16T23:38:00Z'}, **k)


def test_clv_ligne_et_probabilite_sans_marge():
    c = RJ.clv(fin())
    assert c['issue'] == 'favorable' and c['clv_ligne'] == 1.0 and c['clv_prob'] == 5.43      # la ligne est montée
    assert RJ.clv(fin(sens='moins'))['issue'] == 'defavorable' and RJ.clv(fin(sens='moins'))['clv_prob'] == -5.43
    assert RJ.clv(fin(fin_=23.5, alt=None))['issue'] == 'defavorable' and RJ.clv(fin(fin_=23.5, alt=None))['clv_prob'] is None
    # à ligne égale : le prix du sens a baissé → favorable ; monté → défavorable ; rien n'a bougé → nulle
    assert RJ.clv(fin(fin_=24.5, pfin=(1.70, 2.20)))['issue'] == 'favorable'
    assert RJ.clv(fin(fin_=24.5, pfin=(1.70, 2.20)))['clv_prob'] > 0
    assert RJ.clv(fin(sens='moins', fin_=24.5, pfin=(1.70, 2.20)))['issue'] == 'defavorable'
    assert RJ.clv(fin(fin_=24.5, pfin=(1.80, 2.05)))['issue'] == 'nulle'
    assert RJ.clv(fin(fin_=24.5, pdet=None, pfin=None))['issue'] == 'nulle'
    # pas de ligne de fin, ou relevée avant la détection : rien à mesurer
    assert RJ.clv(fin(fin_=None))['issue'] is None
    assert RJ.clv(fin(releve_le='2026-12-16T22:40:00Z'))['issue'] is None
    assert RJ.sans_marge([2.0, 2.0]) == (0.5, 0.5) and RJ.sans_marge([None, 2.0]) is None and RJ.sans_marge([1.0, 3.0]) is None


def test_bilan_clv_separe_rien_avant_30():
    N = dt.datetime(2026, 12, 17, 12, tzinfo=UTC)
    rep = lambda k, **x: dict({'type': 'repere', 'id': f'r{k}', 'sens': 'plus', 'stat': 'points', 'source_seuil': 'ligne',  # noqa: E731
                               'debut': '2026-12-17T00:30Z'}, **x)
    R = [rep(k) for k in range(35)] + [rep(99, source_seuil='moyenne_saison')] + [rep(98, debut='2026-12-18T00:30Z')]
    F = [fin(id=f'r{k}') for k in range(32)] + [fin(id='r32', ligne_fin=None)]
    C = RJ.bilan_clv(R, F, N)
    assert C['avec_ligne'] == 36 and C['mesures'] == 32 and C['plus_proposes'] == 1 and C['en_attente'] == 1
    assert C['sans_ligne_de_fin'] == 2
    t = [c for c in C['cases'] if c['stat'] == 'toutes'][0]
    assert t['favorables'] == 32 and t['n'] == 32 and t['verdict'] == 'favorable' and t['clv_prob_moy'] == 5.43
    C = RJ.bilan_clv(R[:10], F[:10], N)
    assert all("rien n'est conclu" in c['verdict'] for c in C['cases'])


MARCHES = [{'marketId': 111678, 'marketName': 'Player Points', 'playerProp': True, 'handicap': 24.5, 'period': 'result',
            'outcomes': [{'outcomeId': 1, 'outcomeName': 'Over'}, {'outcomeId': 2, 'outcomeName': 'Under'}]},
           {'marketId': 111679, 'marketName': 'Player Points', 'playerProp': True, 'handicap': 25.5, 'period': 'result',
            'outcomes': [{'outcomeId': 1, 'outcomeName': 'Over'}, {'outcomeId': 2, 'outcomeName': 'Under'}]}]


def _e(pid, mid, oid, prix, **k):
    return dict({'outcomeId': oid, 'playerId': pid, 'price': prix, 'active': True, 'bookmaker': CB.BOOK, 'marketId': mid}, **k)


def odds_fin():
    return {'fixtureId': 'f1', 'odds': {CB.BOOK: {'a': _e(7, 111678, 1, 1.62), 'b': _e(7, 111678, 2, 2.30),
                                                 'c': _e(7, 111679, 1, 1.90, mainLine=True), 'd': _e(7, 111679, 2, 1.90)}}}


def coffre_nba(tmp_path):
    cf = RN.Dossier(str(tmp_path / 'coffre'))
    put = lambda k, v: cf.put(k, json.dumps(v).encode())             # noqa: E731
    put(CB.CLE_CONFIG, {'sport_id': 11})
    put(CB.CLE_DEBUTS, {'fixtures': {'f1': {'t': '2026-12-17T00:30:00Z', 'comp': 'nba'}, 'f2': {'t': '2026-12-17T03:00:00Z', 'comp': 'nba'}}})
    put(CB.CLE_MARCHES_NBA, CB.catalogue_nba(MARCHES))
    put(CB.CLE_NOMS_NBA, {'7': 'Tatum, Jayson'})
    put(RN.CLE_DOC, {'matchs': [{'id': 'm1', 'comp': 'N', 'debut': '2026-12-17T00:30Z', 'dom': {'code': 'BOS'}, 'ext': {'code': 'NYK'},
                                 'joueurs': {'dom': [{'id': 'N:1', 'nom': 'Jayson Tatum'}, {'id': 'N:5', 'nom': 'Blessé Fictif', 'incertain': 1}],
                                             'ext': []}}]})
    put(CB.CLE_LIGNES_NBA, {'N:1': {'debut': '2026-12-17T00:30:00Z', 'fixture': 'f1', 'points': 24.5, 'prix': {'points': [1.80, 2.05]}},
                            '_meta': {'fixtures': {'f1': '2026-12-16T22:07:00Z'}}})
    rep = {'type': 'repere', 'id': 'm1|N:1|points', 'match': 'm1', 'jour': '2026-12-16', 'debut': '2026-12-17T00:30Z', 'joueur': 'N:1',
           'nom': 'Jayson Tatum', 'equipe': 'BOS', 'adversaire': 'NYK', 'stat': 'points', 'sens': 'plus', 'seuil': 24.5,
           'source_seuil': 'ligne', 'ligne': 24.5, 'moyenne': 26.1, 'projection': 28.4, 'bas80': 20.0, 'haut80': 36.0,
           'ecart': 3.9, 'ecart_relatif': 0.464, 'rang': 1, 'montre': True, 'fige_le': '2026-12-16T22:50:00+00:00',
           'contexte': {'saison': [15, 24], 'd5': [4, 5], 'd10': [7, 10], 'd20': [12, 20], 'face': [2, 3],
                        'defense': {'groupe': 'ailier', 'moyenne': 21.0, 'rang': 4, 'equipes': 30, 'tiers': 2, 'serie': [5, 8]}}}
    cf.put('prive/basket/radar/reperes_2026-12.jsonl', (json.dumps(rep, ensure_ascii=False) + '\n').encode())
    return cf


def api_factice(appels):
    def api(c, p):
        appels.append((c, p))
        return (odds_fin(), 200) if c == '/fixtures/odds' else (None, 404)
    return api


def test_ligne_de_fin_nba_une_requete_par_match_et_une_seule_fois(tmp_path):
    cf, appels, pub = coffre_nba(tmp_path), [], []
    N = dt.datetime(2026, 12, 16, 23, 38, tzinfo=UTC)                 # 52 minutes avant le début
    assert CB.lignes_fin_nba(cf, api_factice(appels), N - dt.timedelta(hours=1), journal=pub.append)['requetes'] == 0   # 112 min : trop tôt
    st = CB.lignes_fin_nba(cf, api_factice(appels), N, journal=pub.append)
    assert appels == [('/fixtures/odds', {'fixtureId': 'f1'})] and st['releves'] == 1 and st['requetes'] == 1
    x = [json.loads(l) for l in cf.get('prive/basket/radar/clv_2026-12.jsonl').decode().splitlines()][0]
    assert x['type'] == 'ligne_fin' and x['id'] == 'm1|N:1|points' and x['ligne_det'] == 24.5 and x['prix_det'] == [1.80, 2.05]
    assert x['ligne_fin'] == 25.5 and x['prix_fin'] == [1.90, 1.90] and x['prix_fin_ligne_det'] == [1.62, 2.30]
    assert x['releve_det_le'] == '2026-12-16T22:07:00Z' and x['releve_le'] == '2026-12-16T23:38:00Z'
    assert RJ.clv(x)['issue'] == 'favorable'
    for t in pub:                                                    # journal public : des nombres seulement
        for interdit in ('Tatum', '24,5', '24.5', '25.5', '1.9', 'pinnacle', CB.BOOK):
            assert interdit not in t, interdit
    # relancé : déjà relevé, aucune requête ; le journal n'est jamais réécrit autrement qu'en ajout
    avant = cf.get('prive/basket/radar/clv_2026-12.jsonl')
    appels.clear()
    CB.lignes_fin_nba(cf, api_factice(appels), N + dt.timedelta(minutes=10), journal=pub.append)
    assert appels == [] and cf.get('prive/basket/radar/clv_2026-12.jsonl') == avant


def test_ligne_de_fin_sous_le_quota_commun_et_sans_configuration(tmp_path):
    class Garde:
        def peut(self, n=1):
            return False

        def ligne(self, qui):
            return f'{qui} : part basket épuisée, 0 requête'
    cf, appels, pub = coffre_nba(tmp_path), [], []
    N = dt.datetime(2026, 12, 16, 23, 38, tzinfo=UTC)
    st = CB.lignes_fin_nba(cf, api_factice(appels), N, journal=pub.append, garde=Garde())
    assert appels == [] and st['requetes'] == 0 and cf.get('prive/basket/radar/clv_2026-12.jsonl') is None
    assert any('part basket épuisée' in t for t in pub)
    vide = RN.Dossier(str(tmp_path / 'vide'))
    assert CB.lignes_fin_nba(vide, api_factice(appels), N, journal=pub.append)['requetes'] == 0 and appels == []


def test_lignes_nba_garde_le_match_du_fournisseur_et_proche_relance_la_ligne_de_fin():
    src = (R_ / 'scripts' / 'cotes_basket.py').read_text(encoding='utf-8')
    assert "e['fixture'] = fid" in src
    i = src.index("    if mode == 'proche':                                        # 1076")
    assert 'lignes_fin_nba(cf, api, maintenant, garde=garde)' in src[i:i + 300] and i < src.index('    garder_quota(cf, q, maintenant)')
    assert CB.FIN_FENETRE_MIN == (15, 75)
    q = (R_ / 'scripts' / 'quota_oddspapi.py').read_text(encoding='utf-8')
    assert "'basket': (3.0, 1500, False, 'basket')" in q                    # même part : aucune collecte ni compte de plus


# ================================================================================================ 4. la rubrique
def test_rubrique_privee_page_et_bilans(tmp_path):
    cf = coffre_nba(tmp_path)
    cf.put(RE.CLE_DOC, json.dumps(cas_simple()).encode())
    cf.put(RE.CLE_FICHE, json.dumps(fiche()).encode())
    cf.put(RJ.CLE_FICHE_NBA, json.dumps({'eq': {'N:NYK': {'p': ['lent', 'deux']}}}).encode())
    assert RE.passage(cf, T0, envoyer=lambda t: True, journal=lambda x: None) == 'envoye'
    CB.lignes_fin_nba(cf, api_factice([]), dt.datetime(2026, 12, 16, 23, 38, tzinfo=UTC), journal=lambda x: None)
    pub = []
    C = RJ.construire(cf, T0, journal=pub.append)
    assert C['avec_ligne'] == 1 and C['mesures'] == 1
    p = cf.get(RJ.CLE_PAGE).decode('utf-8')
    assert 'noindex' in p and '🎯 Radar joueurs' in p and 'id="o-n"' in p and 'id="o-e"' in p and '<script' not in p
    assert 'Marco Essai' in p and 'Jayson Tatum' in p and 'Signaux du jour (1)' in p
    assert 'Derniers signaux (2026-12-16)' in p                         # NBA : la veille, à défaut de signaux du jour
    for mot in ('Seuil', 'Projection', 'Écart', '5 derniers', '10 derniers', 'Saison', "Face à l&#x27;adversaire",
                'Profil adversaire', 'Lieu', 'Absents', 'Bilan de réussite', 'CLV des lignes', 'Ligne de fin'):
        assert mot in p, mot
    assert 'rythme lent, solide à 2 points' in p and 'Blessé Fictif' in p and 'domicile' in p
    assert '25,5 · CLV ▲ favorable' in p and 'Pas de CLV en Europe' in p
    assert "Rien n&#x27;est conclu avant 30 cas" in p or "rien n&#x27;est conclu" in p
    assert not re.search(r'(?<![\wÀ-ÿ])value(?![\wÀ-ÿ])', p, re.I) and 'pinnacle' not in p.lower()
    assert json.loads(cf.get(RJ.CLE_BILAN_CLV))['bilan']['mesures'] == 1
    assert pub and all('Marco' not in t and 'Tatum' not in t for t in pub)
    ecrits = [k for k, _ in cf.list('') if not k.startswith('site/')]
    assert all(k.startswith('prive/') for k in ecrits)


def test_rubrique_vide_et_ligne_de_commande(tmp_path, capsys):
    cf = RN.Dossier(str(tmp_path / 'c'))
    RJ.construire(cf, T0, journal=lambda x: None)
    p = cf.get(RJ.CLE_PAGE).decode('utf-8')
    assert "Aucun signal pour l'instant" in p and 'aucune CLV mesurée' in p
    assert RJ.main(['x', '--local', str(tmp_path / 'c')]) == 0
    assert 'radar joueurs (rubrique privée)' in capsys.readouterr().out


# ================================================================================================ 5. branchements
def _noms_sans_deux_points(y):
    for ligne in y.splitlines():
        m = re.match(r'^\s*(?:-\s+)?name:\s+(.*)$', ligne)
        assert not m or ': ' not in m.group(1).split(' #')[0], ligne


def test_branche_apres_les_previsions_europeennes_et_nba():
    y = (R_ / '.github' / 'workflows' / 'basket_quotidien.yml').read_text(encoding='utf-8')
    i, j = y.index('python basket/previsions.py basket/brut'), y.index('python basket/radar_reperes_europe.py')
    assert i < j < y.index('python basket/radar_joueurs.py') < y.index('python basket/pages_basket.py')
    etape = y[y.rindex('- name:', 0, j):y.index('- name:', j)]
    assert 'continue-on-error: true' in etape
    for s in ('TELEGRAM_TOKEN', 'TELEGRAM_CHAT_ID', 'R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        assert f'{s}: ${{{{ secrets.{s} }}}}' in etape.replace('secrets.TELEGRAM_SITE_CHAT_ID || ', ''), s
    assert 'RAPIDAPI' not in etape and '/simulateur/telegram_envoi.py' in y[:y.index('sparse-checkout-cone-mode')]
    _noms_sans_deux_points(y)
    n = (R_ / '.github' / 'workflows' / 'basket_nba_collecte.yml').read_text(encoding='utf-8')
    a, b = n.index('python basket/nba/radar_reperes_nba.py --brut basket/nba/brut'), n.index('python basket/radar_joueurs.py')
    assert a < b and 'continue-on-error: true' in n[n.rindex('- name:', 0, b):b] and 'RAPIDAPI' not in n[n.rindex('- name:', 0, b):b]
    _noms_sans_deux_points(n)
    for f in ('pages.yml', 'lab_quotidien.yml', 'lab_gel.yml'):
        assert 'rapidapi' not in (R_ / '.github' / 'workflows' / f).read_text(encoding='utf-8').lower()
    for f in ('radar_reperes_europe.py', 'radar_joueurs.py'):
        s = (R_ / 'basket' / f).read_text(encoding='utf-8')
        assert not re.search(r"put\(\s*['\"]site/", s) and 'git ' not in s[s.index('\nimport '):]


def test_worker_et_carte_de_l_admin():
    w = (R_ / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "export const RADAR_JOUEURS = '/lab/radar_joueurs.html', RADAR_JOUEURS_CLE = 'prive/site/Tennis_Edge_Lab/radar_joueurs.html'" in w
    assert w.index('if (url.pathname === RADAR_JOUEURS) return radarJoueurs(req, env, url);') < w.index('return sitePrive(req, env, url);')
    c = (R_ / 'workers' / 'algo' / 'comptes.js').read_text(encoding='utf-8')
    i = c.index('id="rdj"')
    carte = c[i:c.index('</div>', i)]
    assert '🎯 Radar joueurs' in carte and 'href="/lab/radar_joueurs.html"' in carte
    assert not re.search(r'(?<![\wÀ-ÿ])value(?![\wÀ-ÿ])', carte, re.I)
    d = (R_ / '.github' / 'workflows' / 'deploy_algo.yml').read_text(encoding='utf-8')
    assert 'workers/algo/test_radar_joueurs_1076.mjs' in d
