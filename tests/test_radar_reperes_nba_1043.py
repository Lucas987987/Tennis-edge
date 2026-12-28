"""1043 (16/12/2026, Lucas : « un radar privé qui recherche chaque jour les repères joueurs NBA ») — règle :
basket/nba/radar_reperes_nba.py. Classement par ÉCART entre la projection de l'algo et le seuil (jamais par taux de
réussite) ; seuil = moyenne de la saison au demi-point, une vraie ligne la remplace ; projection ET historique dans le
même sens ; 20 matchs et minutes stables ; figé puis jugé ; témoin ; rien avant 30 cas ; 100 % privé ; le journal
public ne reçoit que des nombres."""
import datetime as dt
import gzip
import json
import pathlib
import re
import sys

R_ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R_ / 'basket' / 'nba'))
import radar_reperes_nba as R  # noqa: E402

T0 = dt.datetime(2026, 12, 16, 22, 50, tzinfo=dt.timezone.utc)      # après le rapport des blessures
DEBUT = '2026-12-17T00:30Z'
JOUR = '2026-12-16'
MID = 'N2026_1'


def v18(mi=30, pts=20, reb=5, pas=5, t3=2):
    v = [0] * 18
    v[0], v[1], v[4], v[10], v[11] = mi, pts, t3, reb, pas
    return v


def jeux(pts, mi=None, reb=None, pas=None, t3=None, adv=None):
    """Historique « jeux » du document (le plus récent d'abord) : [jour, adversaire, lieu] + 18 valeurs."""
    n = len(pts)
    return [[f'2026-11-{28 - k:02d}' if k < 28 else f'2026-10-{59 - k:02d}', (adv or ['XXX'] * n)[k], 'D']
            + v18((mi or [30] * n)[k], pts[k], (reb or [5] * n)[k], (pas or [5] * n)[k], (t3 or [2] * n)[k]) for k in range(n)]


def joueur(pid='N:1', nom='Alban Testeur', pts_proj=(26.0, 20.0, 34.0), algo=1, **k):
    s = {'minutes': [30.0, 24.0, 36.0, 1], 'points': list(pts_proj) + [algo], 'rebonds': [5.4, 2.0, 9.0, 1],
         'passes': [5.4, 2.0, 9.0, 1], 't3_reussis': [2.4, 0.2, 5.0, 1]}
    return dict({'id': pid, 'nom': nom, 's': s, 'c': {'pts_reb_pas': [30.6 + pts_proj[0] - 20, 20.0, 45.0, 1]},
                 'presence': [5, 5], 'h2h': []}, **k)


def doc(joueurs_dom, historiques, maintenant=T0, avec_absences=True, debut=DEBUT, termines=(), **plus):
    d = {'genere_le': (maintenant - dt.timedelta(minutes=8)).isoformat(), 'saison': 2026, 'comp': 'N',
         'matchs': [{'id': MID, 'comp': 'N', 'date': JOUR, 'debut': debut, 'statut': 'a_venir', 'avec_absences': avec_absences,
                     'dom': {'code': 'AAA'}, 'ext': {'code': 'BBB'}, 'joueurs': {'dom': joueurs_dom, 'ext': []}}] + list(termines),
         'joueurs': {pid: {'nom': 'x', 'comp': 'N', 'jeux': h} for pid, h in historiques.items()}}
    d.update(plus)
    return d


def termine(reels, mid=MID):
    """Le match joué : la feuille « r » de chaque joueur (complétée par des figurants : une vraie feuille a 10 joueurs)."""
    L = [{'id': pid, 'nom': 'x', 'r': r} for pid, r in reels.items()]
    L += [{'id': f'N:f{k}', 'nom': 'figurant', 'r': v18()} for k in range(12)]
    return {'id': mid, 'comp': 'N', 'date': JOUR, 'statut': 'termine', 'joueurs': {'dom': L, 'ext': []}}


# une saison régulière autour de 20 points : 13 matchs sur 24 au-dessus de 20,5 ; 6 des 10 derniers
PTS = [24, 22, 18, 25, 23, 17, 26, 16, 22, 15, 24, 23, 15, 22, 16, 25, 14, 23, 15, 24, 16, 21, 14, 20]


def cas_simple(**k):
    return doc([joueur(**k)], {'N:1': jeux(PTS)})


def coffre(tmp_path, d):
    cf = R.Dossier(str(tmp_path / 'coffre'))
    cf.put(R.CLE_DOC, json.dumps(d).encode())
    return cf


def lignes_journal(cf):
    return R.lire_journal(cf)[1]


# ------------------------------------------------------------------------------------------------ la règle
def test_regle_ecrite_avant_le_code_et_dans_l_en_tete():
    src = (R_ / 'basket' / 'nba' / 'radar_reperes_nba.py').read_text(encoding='utf-8')
    assert src.index('RÈGLE ÉCRITE AVANT LE CODE') < src.index('\nimport ')
    for mot in ('LE PIÈGE', 'PAR\nHASARD', 'NE CLASSE DONC PAS par taux de réussite', 'ÉCART entre la PROJECTION', 'CONTEXTE',
                'MOYENNE DE\n     LA SAISON', 'circularité', 'CROCHET', '`ligne`', 'au moins 20 matchs', 'minutes stables',
                'FIGÉ', 'JUGÉ', 'TÉMOIN', 'avant 30 cas', '100 % PRIVÉ', 'NOMBRES', "jamais d'ITF", 'Aucun conseil'):
        assert mot in R.__doc__, mot
    assert R.STATS == ('points', 'rebonds', 'passes', 'pts_reb_pas', 't3_reussis')
    assert R.REGLE['matchs_saison_min'] == 20 and R.REGLE['conclusion_min'] == 30
    assert len(R.empreinte()) == 12 and R.empreinte() != R.empreinte(dict(R.REGLE, matchs_saison_min=21))


def test_rien_de_tennis_ni_de_public():
    src = (R_ / 'basket' / 'nba' / 'radar_reperes_nba.py').read_text(encoding='utf-8')
    code = src[src.index('\nimport '):]
    assert not re.search(r'tennis(?!_edge_lab/radar)', code.replace('Tennis_Edge_Lab/radar_reperes_nba.html', ''), re.I)
    assert 'itf' not in code.lower()
    for cle in (R.PREFIXE, R.CLE_PAGE, R.CLE_BILAN, R.CLE_LIGNES, R.PREFIXE_JOURNAL):
        assert cle.startswith('prive/')
    assert R.CLE_DOC == 'site/algo/nba.json' and "cf.put(CLE_DOC" not in src       # lu, jamais écrit


def test_seuil_moyenne_au_demi_point_et_crochet_ligne():
    assert R.seuil_de(20.4) == (20.5, 'moyenne_saison')
    assert R.seuil_de(20.9) == (20.5, 'moyenne_saison')
    assert R.seuil_de(21.0) == (21.5, 'moyenne_saison')
    assert R.seuil_de(0.3) == (0.5, 'moyenne_saison')
    assert R.seuil_de(20.4, 23.5) == (23.5, 'ligne')            # une vraie ligne remplace le seuil
    assert R.seuil_de(20.4, None) == (20.5, 'moyenne_saison')


# ------------------------------------------------------------------------------------------------ détection
def test_repere_retenu_quand_projection_et_historique_vont_dans_le_meme_sens():
    d = cas_simple()
    ex, ret = R.examiner(d, d['matchs'][0], R.historique_doc(d))
    assert [x[1] for x in ex] == list(R.STATS)                 # les 5 statistiques examinées (témoin)
    pts = [r for r in ret if r['stat'] == 'points']
    assert len(pts) == 1
    r = pts[0]
    assert r['seuil'] == 20.5 and r['source_seuil'] == 'moyenne_saison' and r['ligne'] is None
    assert r['sens'] == 'plus' and r['projection'] == 26.0 and r['ecart'] == 5.5
    assert r['ecart_relatif'] == round(5.5 / 6.0, 3)           # distance au bord bas de la fourchette « 8 sur 10 »
    assert r['contexte']['saison'] == [13, 24] and r['contexte']['d10'] == [6, 10] and r['contexte']['d5'] == [4, 5]
    assert r['contexte']['d20'] == [sum(1 for x in PTS[:20] if x > 20.5), 20] and r['matchs'] == 24
    assert r['nom'] == 'Alban Testeur' and r['equipe'] == 'AAA' and r['adversaire'] == 'BBB'


def test_le_piege_un_dix_sur_dix_sans_ecart_de_projection_n_est_pas_retenu():
    """10/10 au-dessus du seuil sur les 10 derniers matchs, mais la projection est au seuil : pas un repère."""
    pts = [22] * 10 + [19] * 14                                 # moyenne 20,25 → seuil 20,5 ; 10/10 récents
    d = doc([joueur(pts_proj=(21.0, 14.0, 30.0))], {'N:1': jeux(pts)})
    ex, ret = R.examiner(d, d['matchs'][0], R.historique_doc(d))
    assert ex and not [r for r in ret if r['stat'] == 'points']


def test_classement_par_ecart_jamais_par_taux_de_reussite():
    chaud = [22] * 13 + [19] * 11                               # 13/24, 10/10 récents ; projection juste au-dessus
    d = doc([joueur('N:1', 'Série Chaude', pts_proj=(23.0, 15.0, 31.0)),
             joueur('N:2', 'Gros Écart', pts_proj=(27.0, 21.0, 33.0))],
            {'N:1': jeux(chaud), 'N:2': jeux(PTS)})
    _, ret = R.examiner(d, d['matchs'][0], R.historique_doc(d))
    C = [r for r in R.classer(ret) if r['stat'] == 'points']
    assert [r['nom'] for r in C] == ['Gros Écart', 'Série Chaude']      # 6/10 devant 10/10 : c'est l'écart qui classe
    assert C[0]['contexte']['d10'] == [6, 10] and C[1]['contexte']['d10'] == [10, 10]
    assert C[0]['ecart_relatif'] > C[1]['ecart_relatif'] and C[0]['rang'] < C[1]['rang']


def test_historique_contraire_pas_de_repere():
    froid = [15, 16, 14, 17, 15, 16, 14, 15, 16, 15] + [26] * 14       # 14/24 sur la saison mais 0/10 récents
    d = doc([joueur()], {'N:1': jeux(froid)})
    _, ret = R.examiner(d, d['matchs'][0], R.historique_doc(d))
    assert not [r for r in ret if r['stat'] == 'points']               # projection « plus », 10 derniers contre


def test_sens_moins():
    d = doc([joueur(pts_proj=(15.0, 8.0, 21.0))], {'N:1': jeux(PTS)})
    _, ret = R.examiner(d, d['matchs'][0], R.historique_doc(d))
    assert not [x for x in ret if x['stat'] == 'points']        # projection « moins », historique « plus » : rien
    bas = [18, 22, 17, 19, 16, 23, 18, 17, 24, 19] + [18, 25] * 7     # moyenne 20,2 → seuil 20,5 ; 10/24 ; 3/10
    d = doc([joueur(pts_proj=(15.0, 8.0, 21.0))], {'N:1': jeux(bas)})
    _, ret = R.examiner(d, d['matchs'][0], R.historique_doc(d))
    r = [x for x in ret if x['stat'] == 'points'][0]
    assert r['sens'] == 'moins' and r['ecart'] == -5.5 and r['ecart_relatif'] == round(5.5 / 6.0, 3)
    assert r['contexte']['saison'] == [10, 24] and r['contexte']['d10'] == [3, 10]


def test_echantillon_20_matchs_minutes_stables_incertain_presence():
    def retenus(d):
        return R.examiner(d, d['matchs'][0], R.historique_doc(d))
    assert retenus(cas_simple())[0]
    assert retenus(doc([joueur()], {'N:1': jeux(PTS[:19])})) == ([], [])                    # 19 matchs : pas examiné
    assert retenus(doc([joueur()], {'N:1': jeux(PTS[:20])}))[0]                             # 20 : examiné
    assert retenus(cas_simple(incertain=1)) == ([], [])                                     # annoncé incertain
    assert retenus(cas_simple(presence=[4, 5])) == ([], [])                                 # a manqué une feuille récente
    instable = [38, 14, 36, 12, 38, 15, 37, 13, 36, 14] + [30] * 14                         # écart-type > 6
    assert retenus(doc([joueur()], {'N:1': jeux(PTS, mi=instable)})) == ([], [])
    peu = [15] * 24                                                                         # moins de 20 minutes
    assert retenus(doc([joueur()], {'N:1': jeux(PTS, mi=peu)})) == ([], [])
    hist = jeux(PTS)
    hist.insert(0, ['2026-12-10', 'ZZZ', 'D'] + v18(mi=0, pts=0))                           # un match sans jouer : ignoré
    d = doc([joueur()], {'N:1': hist})
    assert [r['matchs'] for r in retenus(d)[1] if r['stat'] == 'points'] == [24]


def test_projection_qui_n_est_que_la_moyenne_de_la_saison_pas_examinee():
    d = cas_simple(algo=0)
    ex, ret = R.examiner(d, d['matchs'][0], R.historique_doc(d))
    assert 'points' not in [x[1] for x in ex] and not [r for r in ret if r['stat'] == 'points']


def test_points_rebonds_passes_lus_dans_les_combinaisons():
    d = cas_simple()                                            # pts+reb+pas : moyenne 30 → seuil 30,5 ; projection 36,6
    _, ret = R.examiner(d, d['matchs'][0], R.historique_doc(d))
    r = [x for x in ret if x['stat'] == 'pts_reb_pas'][0]
    assert r['seuil'] == 30.5 and r['projection'] == 36.6 and r['sens'] == 'plus'
    assert R.valeur(v18(pts=20, reb=7, pas=4), 'pts_reb_pas') == 31.0 and R.valeur(v18(t3=3), 't3_reussis') == 3.0


def test_crochet_ligne_remplace_le_seuil():
    d = cas_simple()
    ex, ret = R.examiner(d, d['matchs'][0], R.historique_doc(d), {'N:1': {'points': 19.5}})
    r = [x for x in ret if x['stat'] == 'points'][0]
    assert r['seuil'] == 19.5 and r['source_seuil'] == 'ligne' and r['ligne'] == 19.5 and r['ecart'] == 6.5
    assert r['moyenne'] == round(sum(PTS) / 24, 2)              # la moyenne reste notée, le seuil est la ligne
    assert r['contexte']['saison'] == [14, 24]                  # les séries sont comptées contre la ligne
    assert ['N:1', 'points', 19.5] in ex
    # une ligne plus haute : l'historique ne suit plus (8 sur 24 au-dessus) — plus de repère, la règle reste la même
    _, ret = R.examiner(d, d['matchs'][0], R.historique_doc(d), {'N:1': {'points': 23.5}})
    assert not [x for x in ret if x['stat'] == 'points']


def test_contexte_face_a_l_adversaire_defense_par_poste_et_table():
    adv = ['CCC', 'DDD', 'EEE'] * 8
    j = joueur(h2h=[['2026-11-01', 'D'] + v18(pts=25), ['2026-03-01', 'E'] + v18(pts=12), ['2025-12-01', 'D'] + v18(pts=30)])
    d = doc([j], {'N:1': jeux(PTS, adv=adv)},
            defense_postes={'N': {'n_equipes': 6, 'equipes': {
                'BBB': {'ailiers': {'points': [70.0, 6]}}, 'CCC': {'ailiers': {'points': [69.0, 5]}},
                'DDD': {'ailiers': {'points': [60.0, 3]}}, 'EEE': {'ailiers': {'points': [50.0, 1]}}}}},
            questions_comp={'N': {'points': {'loi': 'empirique', 'table': [[20.0] + [0.9] * 20 + [0.5] * 30,
                                                                            [30.0] + [0.99] * 20 + [0.9] * 30]}}})
    d['joueurs']['N:1']['poste'] = 'ailiers'
    _, ret = R.examiner(d, d['matchs'][0], R.historique_doc(d))
    c = [x for x in ret if x['stat'] == 'points'][0]['contexte']
    assert c['face'] == [2, 3]
    assert c['defense']['rang'] == 6 and c['defense']['equipes'] == 6 and c['defense']['tiers'] == 2
    assert c['defense']['serie'] == [sum(1 for k, x in enumerate(PTS) if adv[k] == 'CCC' and x > 20.5), 8]   # même tiers : CCC
    assert c['au_dessus_pct'] == 74.0                           # P(au moins 21) lue entre les centres 20 et 30
    t = R.ligne_repere([x for x in ret if x['stat'] == 'points'][0])
    # 1083 (19/12/2026, Lucas : « sous 2,5 : 4 des 5 derniers ») : les séries se lisent dans le sens du repère
    assert 'face à BBB 2 des 3' in t and '6e sur 6' in t and 'table « au moins 21 » : 74 %' in t


def test_table_decalee_comme_la_page():
    Q = {'loi': 'empirique_decalee', 'table': [[1.0, 0.6, 0.3, 0.1], [2.0, 0.8, 0.5, 0.2]]}
    assert R.p_au_moins(Q, 1.5, 1) == 0.7
    assert abs(R.p_au_moins(Q, 3.0, 2) - 0.8) < 1e-9            # au-delà du dernier centre : la dernière ligne décalée
    assert R.p_au_moins({'loi': 'autre', 'table': []}, 1.0, 1) is None


def test_montres_huit_au_plus_et_deux_par_joueur():
    R_ = [{'id': f'm|N:{k // 3}|s{k}', 'joueur': f'N:{k // 3}', 'ecart_relatif': 1 - k / 100, 'ecart': 3.0} for k in range(30)]
    C = R.classer(R_)
    M = [r for r in C if r['montre']]
    assert len(M) == 8 and [r['rang'] for r in C] == list(range(1, 31))
    assert max(sum(1 for r in M if r['joueur'] == p) for p in {r['joueur'] for r in M}) == 2


# ------------------------------------------------------------------------------------------------ moment
def test_un_match_est_examine_apres_le_rapport_ou_a_90_minutes():
    assert [m['id'] for m in R.a_examiner(cas_simple(), T0, set())] == [MID]
    assert R.a_examiner(cas_simple(), T0, {MID}) == []                                      # déjà fait : jamais deux fois
    sans = doc([joueur()], {'N:1': jeux(PTS)}, avec_absences=False)
    assert R.a_examiner(sans, T0, set()) == []                                              # rapport pas encore pris en compte
    tard = dt.datetime(2026, 12, 16, 23, 5, tzinfo=dt.timezone.utc)
    sans['genere_le'] = (tard - dt.timedelta(minutes=5)).isoformat()
    assert [m['id'] for m in R.a_examiner(sans, tard, set())] == [MID]                      # à 85 minutes du début
    vieux = cas_simple()
    vieux['genere_le'] = (T0 - dt.timedelta(hours=4)).isoformat()
    assert R.a_examiner(vieux, T0, set()) == []                                             # prévisions trop vieilles
    assert R.a_examiner(cas_simple(), dt.datetime(2026, 12, 17, 0, 31, tzinfo=dt.timezone.utc), set()) == []   # commencé


# ------------------------------------------------------------------------------------------------ passage
def test_passage_fige_envoie_et_ne_montre_que_des_nombres_au_journal(tmp_path):
    cf = coffre(tmp_path, cas_simple())
    envois, pub = [], []
    assert R.passage(cf, T0, envoyer=lambda t: envois.append(t) or True, journal=pub.append) == 'envoye'
    L = lignes_journal(cf)
    reperes = [l for l in L if l['type'] == 'repere']
    assert {r['stat'] for r in reperes} >= {'points', 'pts_reb_pas'}
    for r in reperes:                                           # figé : joueur, stat, seuil, projection, sens, contexte
        for k in ('joueur', 'nom', 'stat', 'seuil', 'projection', 'sens', 'contexte', 'fige_le', 'regle', 'rang', 'montre', 'match'):
            assert k in r, k
        assert r['regle'] == R.empreinte() and r['paquet'] == 1043
    T = [l for l in L if l['type'] == 'temoin']
    assert len(T) == 1 and len(T[0]['cas']) == 5 and T[0]['match'] == MID
    # privé : tout ce qui est écrit est sous prive/ ; le journal du mois, la page du Lab, le bilan
    ecrits = sorted(k for k, _ in cf.list('') if k != R.CLE_DOC)
    assert ecrits == ['prive/basket/radar/bilan.json', 'prive/basket/radar/reperes_2026-12.jsonl',
                      'prive/site/Tennis_Edge_Lab/radar_reperes_nba.html']
    # le message : le joueur, la projection, le seuil ; aucun mot de conseil
    assert len(envois) == 1 and 'Alban Testeur' in envois[0] and 'projection 26' in envois[0] and 'seuil 20,5' in envois[0]
    assert 'Information seulement' in envois[0] and 'repère' in envois[0]
    assert R.mots_interdits(envois[0]) == []
    for mot in ('à jouer', 'value', 'pari', 'conseil', 'cote', 'sûr'):
        assert not re.search(r'(?<![\wÀ-ÿ])' + mot + r'(?![\wÀ-ÿ])', envois[0], re.I), mot
    # le journal public : des nombres de repères, jamais un nom ni un chiffre de joueur
    assert pub and all('Testeur' not in x and 'Alban' not in x and '20,5' not in x and '26' not in x for x in pub)
    assert re.search(r'1 match\(s\) examiné\(s\), 5 cas, \d+ repère\(s\) figé\(s\)', pub[-1])
    page = cf.get(R.CLE_PAGE).decode('utf-8')
    assert 'noindex' in page and 'Alban Testeur' in page and 'en attente' in page


def test_un_repere_fige_n_est_jamais_modifie_ni_refait(tmp_path):
    cf = coffre(tmp_path, cas_simple())
    assert R.passage(cf, T0, envoyer=lambda t: True, journal=lambda x: None) == 'envoye'
    avant = cf.get('prive/basket/radar/reperes_2026-12.jsonl')
    # passage suivant : la projection a bougé — le match est déjà examiné, rien ne change, rien n'est renvoyé
    d = cas_simple(pts_proj=(31.0, 25.0, 38.0))
    d['genere_le'] = (T0 + dt.timedelta(minutes=25)).isoformat()
    cf.put(R.CLE_DOC, json.dumps(d).encode())
    envois = []
    assert R.passage(cf, T0 + dt.timedelta(minutes=30), envoyer=lambda t: envois.append(t) or True, journal=lambda x: None) == 'rien'
    assert cf.get('prive/basket/radar/reperes_2026-12.jsonl') == avant and envois == []
    # après le match : le jugement est AJOUTÉ, les lignes figées restent octet pour octet
    d = doc([], {}, maintenant=T0 + dt.timedelta(hours=14), termines=[termine({'N:1': v18(pts=27, reb=4, pas=3)})])
    d['matchs'] = d['matchs'][1:]
    cf.put(R.CLE_DOC, json.dumps(d).encode())
    pub = []
    assert R.passage(cf, T0 + dt.timedelta(hours=14), envoyer=lambda t: envois.append(t) or True, journal=pub.append) == 'juge'
    apres = cf.get('prive/basket/radar/reperes_2026-12.jsonl')
    assert apres.startswith(avant) and len(apres) > len(avant) and envois == []
    L = lignes_journal(cf)
    J = {l['id']: l for l in L if l['type'] == 'jugement'}
    assert J[f'{MID}|N:1|points']['issue'] == 'reussi' and J[f'{MID}|N:1|points']['reel'] == 27.0
    assert J[f'{MID}|N:1|pts_reb_pas']['issue'] == 'reussi' and J[f'{MID}|N:1|pts_reb_pas']['reel'] == 34.0
    tj = [l for l in L if l['type'] == 'temoin_juge'][0]
    assert tj['n']['points'] == [1, 0, 0] and tj['n']['rebonds'] == [0, 1, 0] and tj['n']['t3_reussis'] == [0, 1, 0]
    assert all('Testeur' not in x for x in pub) and re.search(r'\d+ jugé\(s\)', pub[-1])
    # et un passage de plus ne rejuge rien
    assert R.passage(cf, T0 + dt.timedelta(hours=15), envoyer=lambda t: True, journal=lambda x: None) == 'rien'
    assert cf.get('prive/basket/radar/reperes_2026-12.jsonl') == apres


def test_jugement_manque_egal_ecarte_et_attente():
    rep = {'type': 'repere', 'id': 'a', 'match': MID, 'jour': JOUR, 'joueur': 'N:1', 'stat': 'points', 'sens': 'plus', 'seuil': 20.5}
    moins = dict(rep, id='b', sens='moins')
    ligne = dict(rep, id='c', seuil=21.0)
    absent = dict(rep, id='d', joueur='N:9')
    L = [rep, moins, ligne, absent]
    quand = T0 + dt.timedelta(hours=14)
    J = {j['id']: j for j in R.juger(L, {'matchs': [termine({'N:1': v18(pts=21)})]}, quand)}
    assert J['a']['issue'] == 'reussi' and J['b']['issue'] == 'manque'
    assert J['c']['issue'] == 'egal'                            # une ligne entière peut être égalée : comptée à part
    assert J['d']['issue'] == 'ecarte' and J['d']['raison'] == "n'a pas joué"
    assert R.juger(L, {'matchs': [termine({'N:1': v18(mi=0, pts=0)})]}, quand)[0]['issue'] == 'ecarte'   # 0 minute
    assert R.juger(L + list(J.values()), {'matchs': [termine({'N:1': v18(pts=21)})]}, quand) == []       # jamais deux fois
    # feuille pas encore collectée (match terminé sans joueurs) : on attend, on n'écarte pas
    vide = {'id': MID, 'comp': 'N', 'date': JOUR, 'statut': 'termine', 'joueurs': {'dom': [], 'ext': []}}
    assert R.juger(L, {'matchs': [vide]}, quand) == []
    assert R.juger(L, {'matchs': []}, quand) == []
    tard = T0 + dt.timedelta(days=14)
    assert {j['issue'] for j in R.juger(L, {'matchs': []}, tard)} == {'ecarte'}
    assert R.juger(L, {'matchs': []}, tard)[0]['raison'] == 'match introuvable'


def _journal_fictif(n, reussis, temoin=(480, 520), sens='plus', stat='points'):
    L = []
    for k in range(n):
        L.append({'type': 'repere', 'id': f'r{k}', 'sens': sens, 'stat': stat, 'montre': k % 2 == 0})
        L.append({'type': 'jugement', 'id': f'r{k}', 'issue': 'reussi' if k < reussis else 'manque'})
    L.append({'type': 'temoin_juge', 'id': 't', 'n': {stat: [temoin[0], temoin[1], 0]}})
    return L


def test_bilan_rien_avant_30_cas_puis_contre_le_temoin():
    B = R.bilan(_journal_fictif(29, 29))
    c = [x for x in B['cases'] if x['stat'] == 'points'][0]
    assert c['n'] == 29 and c['reussis'] == 29 and 'rien n\'est conclu' in c['verdict']    # 29 sur 29 : toujours rien
    B = R.bilan(_journal_fictif(40, 30))
    c = [x for x in B['cases'] if x['stat'] == 'points' and not x['montres']][0]
    assert c['temoin'] == 48.0 and c['temoin_n'] == 1000 and c['taux'] == 75.0 and c['verdict'] == 'au-dessus du témoin'
    assert [x['n'] for x in B['cases'] if x['stat'] == 'toutes'] == [40, 20]                # tous, puis les mis en avant
    c = [x for x in R.bilan(_journal_fictif(40, 22))['cases'] if x['stat'] == 'points'][0]
    assert c['verdict'] == "pas d'écart net"
    c = [x for x in R.bilan(_journal_fictif(40, 8))['cases'] if x['stat'] == 'points'][0]
    assert c['verdict'] == 'en dessous du témoin'
    # « moins » se lit contre la part du témoin SOUS le seuil (52 %) : 24 sur 40 ne s'en détache pas
    c = [x for x in R.bilan(_journal_fictif(40, 24, sens='moins'))['cases'] if x['stat'] == 'points'][0]
    assert c['temoin'] == 52.0 and c['verdict'] == "pas d'écart net"
    # sans témoin de 30 cas : rien non plus
    c = [x for x in R.bilan(_journal_fictif(40, 30, temoin=(10, 10)))['cases'] if x['stat'] == 'points'][0]
    assert 'rien n\'est conclu' in c['verdict']
    B = R.bilan(_journal_fictif(3, 3) + [{'type': 'repere', 'id': 'x', 'sens': 'plus', 'stat': 'points'},
                                          {'type': 'repere', 'id': 'y', 'sens': 'plus', 'stat': 'points'},
                                          {'type': 'jugement', 'id': 'y', 'issue': 'ecarte'}])
    assert (B['figes'], B['juges'], B['ecartes'], B['en_attente']) == (5, 3, 1, 1)


def test_wilson():
    bas, haut = R.wilson(30, 40)
    assert 0.59 < bas < 0.61 and 0.85 < haut < 0.87
    assert R.wilson(0, 0) == (0.0, 1.0)


def test_message_suivant_rappelle_les_jugements(tmp_path):
    cf = coffre(tmp_path, cas_simple())
    R.passage(cf, T0, envoyer=lambda t: True, journal=lambda x: None)
    # le lendemain soir : le match de la veille est joué, un nouveau match est prêt
    t1 = T0 + dt.timedelta(days=1)
    d = doc([joueur()], {'N:1': jeux(PTS)}, maintenant=t1, debut='2026-12-18T00:30Z',
            termines=[termine({'N:1': v18(pts=12, reb=5, pas=5)})])
    d['matchs'][0].update(id='N2026_2', date='2026-12-17')
    cf.put(R.CLE_DOC, json.dumps(d).encode())
    envois = []
    assert R.passage(cf, t1, envoyer=lambda t: envois.append(t) or True, journal=lambda x: None) == 'envoye'
    assert '❌ Alban Testeur · points ▲ 20,5 → 12' in envois[0]
    assert 'Jugés depuis le dernier passage : 0 dans le sens du repère' in envois[0]
    assert "Rien n'est conclu" in envois[0] or "rien n'est conclu" in envois[0]
    assert R.mots_interdits(envois[0]) == []


def test_mots_interdits_retiennent_le_message(tmp_path):
    assert R.mots_interdits('Un repère, une information.') == []
    assert R.mots_interdits('À jouer ce soir, un pari sûr, de la value') == ['pari', 'sûr', 'value', 'à jouer']
    assert R.mots_interdits('▲ Jean Value (AAA – BBB)', ['Jean Value']) == []          # un nom de joueur n'est pas un mot
    cf = coffre(tmp_path, cas_simple(nom='Marc Banco'))
    envois, pub = [], []
    assert R.passage(cf, T0, envoyer=lambda t: envois.append(t) or True, journal=pub.append) == 'envoye'   # nom : pas retenu
    assert len(envois) == 1


def test_envoi_impossible_les_reperes_restent_figes(tmp_path):
    cf = coffre(tmp_path, cas_simple())
    pub = []
    assert R.passage(cf, T0, envoyer=lambda t: False, journal=pub.append) == 'echec'
    assert any(x.startswith('::warning::') for x in pub) and [l for l in lignes_journal(cf) if l['type'] == 'repere']


def test_sans_previsions_ou_sans_match_pret_rien(tmp_path):
    cf = R.Dossier(str(tmp_path / 'vide'))
    assert R.passage(cf, T0, envoyer=lambda t: True, journal=lambda x: None) == 'attente'
    cf = coffre(tmp_path, doc([joueur()], {'N:1': jeux(PTS)}, avec_absences=False))
    assert R.passage(cf, T0, envoyer=lambda t: True, journal=lambda x: None) == 'rien'
    assert [k for k, _ in cf.list('prive/')] == []


def test_lignes_du_coffre_lues_par_le_crochet(tmp_path):
    cf = coffre(tmp_path, cas_simple())
    debut = cas_simple()['matchs'][0]['debut']                  # 1046 : la ligne porte l'heure de début de SON match
    cf.put(R.CLE_LIGNES, json.dumps({'N:1': {'debut': debut, 'points': 19.5}, 'N:9': {'points': 1.5}}).encode())
    R.passage(cf, T0, envoyer=lambda t: True, journal=lambda x: None)
    r = [l for l in lignes_journal(cf) if l['type'] == 'repere' and l['stat'] == 'points'][0]
    assert r['seuil'] == 19.5 and r['source_seuil'] == 'ligne' and r['ligne'] == 19.5


def test_historique_complet_lu_dans_les_feuilles_collectees(tmp_path):
    def feuille(pid, mi, pts):
        return [pid, 'Nom', 1, mi, pts, 0, 0, 3, 0, 0, 0, 0, 0, 6, 4, 0, 0, 0, 0, 0]
    M = {str(k): {'date': f'2026-11-{k + 1:02d}T01:00Z', 'dom': 'AAA', 'ext': 'BBB', 'pd': 100, 'pe': 90,
                  'joueurs': {'AAA': [feuille('1', 30, 20 + k)], 'BBB': [feuille('2', 0, 0)]}} for k in range(3)}
    M['e'] = {'date': '2026-11-20T01:00Z', 'dom': 'AAA', 'ext': 'BBB', 'pd': 1, 'pe': 2, 'etoiles': True,
              'joueurs': {'AAA': [feuille('1', 30, 99)], 'BBB': []}}
    M['v'] = {'date': '2026-11-21T01:00Z', 'dom': 'AAA', 'ext': 'BBB', 'pd': None, 'pe': None, 'joueurs': {}}
    with gzip.open(tmp_path / 'NBA2026.json.gz', 'wt', encoding='utf-8') as f:
        json.dump({'saison': 2026, 'matchs': M}, f)
    H = R.historique_brut(str(tmp_path), 2026)
    assert list(H) == ['N:1']                                   # 0 minute : pas un match joué ; match des étoiles ignoré
    assert [(j, a, R.valeur(v, 'points'), R.valeur(v, 'pts_reb_pas'), R.valeur(v, 't3_reussis')) for j, a, v in H['N:1']] == [
        ('2026-11-02', 'BBB', 22.0, 32.0, 3.0), ('2026-11-01', 'BBB', 21.0, 31.0, 3.0), ('2026-10-31', 'BBB', 20.0, 30.0, 3.0)]
    assert R.historique_brut(str(tmp_path / 'absent'), 2026) == {}


def test_journal_illisible_jamais_ecrase(tmp_path):
    cf = coffre(tmp_path, cas_simple())
    cf.put('prive/basket/radar/reperes_2026-12.jsonl', b'{pas du json\n')
    try:
        R.passage(cf, T0, envoyer=lambda t: True, journal=lambda x: None)
        assert False, 'aurait dû s\'arrêter'
    except SystemExit as x:
        assert 'illisible' in str(x)
    assert cf.get('prive/basket/radar/reperes_2026-12.jsonl') == b'{pas du json\n'


def test_ligne_de_commande_locale_sans_reseau_et_journal_sans_nom(tmp_path, capsys, monkeypatch):
    # --local : un dossier à la place du coffre ; document d'un autre jour → rien examiné, rien écrit, code 0
    coffre(tmp_path, cas_simple())
    for k in ('TELEGRAM_TOKEN', 'TELEGRAM_CHAT_ID', 'R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        monkeypatch.delenv(k, raising=False)
    assert R.main(['radar', '--local', str(tmp_path), '--sans-telegram']) == 0
    sortie = capsys.readouterr().out
    assert 'radar des repères NBA' in sortie and 'Testeur' not in sortie
    assert [k for k, _ in R.Dossier(str(tmp_path)).list('prive/')] == []
    # sans coffre (aucune variable R2) : un avertissement, jamais un échec ; et aucun appel réseau dans le code
    monkeypatch.setattr(R.PO, '_coffre', lambda: None)
    assert R.main(['radar']) == 0 and 'coffre R2 indisponible' in capsys.readouterr().out
    src = (R_ / 'basket' / 'nba' / 'radar_reperes_nba.py').read_text(encoding='utf-8')
    assert 'AUCUN APPEL API' in R.__doc__ and not re.search(r'urllib|requests|http://|https://', src)


# ------------------------------------------------------------------------------------------------ branchement
def test_branche_apres_les_previsions_nba_avec_le_telegram_prive():
    y = (R_ / '.github' / 'workflows' / 'basket_nba_collecte.yml').read_text(encoding='utf-8')
    i, j = y.index('python basket/nba/previsions_nba.py'), y.index('python basket/nba/radar_reperes_nba.py --brut basket/nba/brut')
    assert i < j                                                # après les prévisions du passage (donc après le rapport)
    etape = y[y.rindex('- name:', 0, j):j]
    assert 'continue-on-error: true' in etape                   # un échec ne bloque jamais la collecte
    for secret in ('TELEGRAM_TOKEN', 'TELEGRAM_CHAT_ID', 'R2_ACCESS_KEY_ID', 'R2_SECRET_ACCESS_KEY', 'R2_ENDPOINT'):
        assert f'{secret}: ${{{{ secrets.{secret} }}}}' in etape.replace('secrets.TELEGRAM_SITE_CHAT_ID || ', ''), secret
    assert '/simulateur/telegram_envoi.py' in y[:y.index('sparse-checkout-cone-mode')]
    # rien de public : ni le site, ni le dépôt
    src = (R_ / 'basket' / 'nba' / 'radar_reperes_nba.py').read_text(encoding='utf-8')
    assert not re.search(r"put\(\s*['\"]site/", src) and 'git ' not in src[src.index('\nimport '):]
