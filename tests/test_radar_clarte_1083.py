"""1083 (19/12/2026, Lucas : « chaque repère doit dire en une ligne, en tête, ce qu'il signifie » ; « une analyse plus
précise » ; « les repères dont le seuil est la moyenne de la saison font perdre en fiabilité ») — basket/radar_clarte.py
et son branchement dans les radars PRIVÉS (basket/nba/radar_reperes_nba.py, basket/radar_reperes_europe.py) et la page
de l'admin (basket/radar_joueurs.py) : ligne de tête, type de seuil, séries dans le sens du repère, analyse tirée des
données présentes (rien d'inventé, aucun conseil), sections « vraie ligne » puis « moyenne », bilan par type de seuil,
règle de bascule pré-enregistrée et désactivée. Les règles figées et leurs empreintes ne bougent pas.
Sans réseau, horloge fixée dans chaque appel (aucune lecture de l'heure réelle), tout dans tmp_path, aucun fichier du
dépôt écrit."""
import datetime as dt
import json
import pathlib
import re
import sys

R_ = pathlib.Path(__file__).resolve().parents[1]
for p in (R_ / 'basket', R_ / 'basket' / 'nba'):
    sys.path.insert(0, str(p))
import radar_clarte as RC  # noqa: E402
import radar_reperes_nba as RN  # noqa: E402
import radar_reperes_europe as RE  # noqa: E402
import radar_joueurs as RJ  # noqa: E402

UTC = dt.timezone.utc
T0 = dt.datetime(2026, 12, 18, 22, 50, tzinfo=UTC)          # après le rapport des blessures (passage du soir)
DEBUT = '2026-12-19T00:30Z'                                 # DET – CLE, le 18/12 à New York
JOUR = '2026-12-18'
MID = 'N2026_DETCLE'
INTERDITS = (r'\bcotes?\b', r'\bodds\b', r'\bvalue\b', r'pinnacle', r'march[ée]', r'\bparis?\b', r'\bbet', r'bookmaker',
             r'closing', r'clôture', r'oddspapi', r'conseil', r'à jouer', r'\bmise\b')

# --- l'exemple de la capture de Lucas : Peyton Watson, CLE à DET, passes, seuil 2,5 (moyenne 2,2), projection 1,2 (0–3)
PASSES = [1, 2, 3, 2, 1, 4, 2, 3, 1, 2, 3, 2, 4, 1, 3, 2, 3, 0, 3, 2, 3, 1, 2]       # 23 matchs, le plus récent d'abord
MINUTES = [22, 24, 23, 25, 22, 28, 29, 30, 27, 28] + [28] * 13
ADV = ['ORL', 'SA', 'GS', 'MIA', 'ORL', 'CHI', 'IND', 'MIA', 'CHI', 'NY', 'IND', 'CHI', 'MIA', 'NY', 'CHI', 'MIA', 'NY',
       'CHA', 'NY', 'PHI', 'MIL', 'ATL', 'WSH']
LIEUX = ['E', 'D', 'D', 'E', 'D', 'E', 'D', 'E', 'D', 'E', 'D', 'D', 'E', 'E', 'D', 'E', 'D', 'E', 'D', 'D', 'E', 'E', 'D']


def v18(mi=30, pts=12, reb=4, pas=2, t3=1):
    v = [0] * 18
    v[0], v[1], v[4], v[10], v[11] = mi, pts, t3, reb, pas
    return v


def jeux(pas, mi=None, adv=None, lieux=None, pts=None):
    n = len(pas)
    jours = [(dt.date(2026, 12, 17) - dt.timedelta(days=2 * k)).isoformat() for k in range(n)]
    return [[jours[k], (adv or ['XXX'] * n)[k], (lieux or ['D'] * n)[k]]
            + v18((mi or [30] * n)[k], (pts or [12] * n)[k], 4, pas[k]) for k in range(n)]


def watson(**k):
    s = {'minutes': [21.0, 15.0, 27.0, 1], 'points': [9.0, 4.0, 15.0, 1], 'rebonds': [4.0, 1.0, 7.0, 1],
         'passes': [1.2, 0.0, 3.0, 1], 't3_reussis': [1.0, 0.0, 3.0, 1]}
    h2h = [['2026-04-01', 'E'] + v18(pas=4), ['2026-01-10', 'D'] + v18(pas=3), ['2025-11-02', 'E'] + v18(pas=1),
           ['2025-03-03', 'D'] + v18(pas=2), ['2024-12-01', 'E'] + v18(pas=2)]
    return dict({'id': 'N:4576087', 'nom': 'Peyton Watson', 's': s, 'c': {'pts_reb_pas': [14.2, 8.0, 21.0, 1]},
                 'presence': [5, 5], 'h2h': h2h}, **k)


def meneur(pid='N:9001', nom='Alban Testeur', pts=(30.1, 22.0, 38.0)):
    s = {'minutes': [34.0, 30.0, 38.0, 1], 'points': list(pts) + [1], 'rebonds': [5.0, 2.0, 8.0, 1],
         'passes': [7.0, 4.0, 10.0, 1], 't3_reussis': [2.0, 0.0, 4.0, 1]}
    return {'id': pid, 'nom': nom, 's': s, 'c': {'pts_reb_pas': [42.0, 30.0, 54.0, 1]}, 'presence': [5, 5], 'h2h': []}


PTS_MENEUR = [27, 25, 31, 24, 28, 22, 26, 30, 21, 27, 25, 29, 23, 26, 28, 24, 30, 22, 27, 25, 26, 24]


def doc(maintenant=T0, joueurs_ext=None, joueurs_dom=None, termines=(), **plus):
    d = {'genere_le': (maintenant - dt.timedelta(minutes=8)).isoformat(), 'saison': 2026, 'comp': 'N',
         'matchs': [{'id': MID, 'comp': 'N', 'date': JOUR, 'debut': DEBUT, 'statut': 'a_venir', 'avec_absences': True,
                     'dom': {'code': 'DET'}, 'ext': {'code': 'CLE'},
                     'absents': {'dom': [], 'ext': [['N:77', 'Ailier Fictif', 'Out', 'cheville', 'ankle']]},
                     'incertains': {'dom': [['N:78', 'Pivot Fictif', 'Questionable', '', '']], 'ext': []},
                     'joueurs': {'dom': joueurs_dom if joueurs_dom is not None else [meneur()],
                                 'ext': joueurs_ext if joueurs_ext is not None else [watson()]}}] + list(termines),
         'joueurs': {'N:4576087': {'nom': 'Peyton Watson', 'comp': 'N', 'poste': 'ailiers',
                                   'jeux': jeux(PASSES, MINUTES, ADV, LIEUX)},
                     'N:9001': {'nom': 'Alban Testeur', 'comp': 'N', 'poste': 'exterieurs',
                                'jeux': jeux([6] * 22, [34] * 22, ['XXX'] * 22, ['D'] * 22, PTS_MENEUR)}},
         'defense_postes': {'N': {'n_equipes': 30, 'equipes': {
             'DET': {'ailiers': {'passes': [4.1, 3]}}, 'CHI': {'ailiers': {'passes': [4.3, 5]}},
             'MIA': {'ailiers': {'passes': [4.0, 2]}}, 'NY': {'ailiers': {'passes': [5.9, 22]}},
             'CLE': {'exterieurs': {'points': [24.0, 12]}}}}},
         'questions_comp': {'N': {'passes': {'loi': 'empirique', 'table': [[1.0, 0.8, 0.4, 0.1], [2.0, 0.95, 0.7, 0.5]]}}}}
    d.update(plus)
    return d


FICHE = {'eq': {'N:DET': {'p': ['lent'], 'm': {'rythme': [97.8, 26, 30]}}, 'N:CLE': {'p': [], 'm': {'rythme': [100.1, 12, 30]}}}}


def coffre(tmp_path, d=None, lignes=None, surcouche=None):
    cf = RN.Dossier(str(tmp_path / 'coffre'))
    cf.put(RN.CLE_DOC, json.dumps(d or doc()).encode())
    cf.put(RN.CLE_FICHE, json.dumps(FICHE).encode())
    if lignes is not None:
        cf.put(RN.CLE_LIGNES, json.dumps(lignes).encode())
    if surcouche is not None:
        cf.put(RN.CLE_SURCOUCHE, json.dumps(surcouche).encode())
    return cf


def repere_watson():
    d = doc()
    m = d['matchs'][0]
    H = RN.historique_doc(d)
    _, ret = RN.examiner(d, m, H)
    r = [x for x in ret if x['joueur'] == 'N:4576087' and x['stat'] == 'passes'][0]
    r['analyse'] = RC.donnees_analyse(d, m, r, 'N', FICHE, H)
    return r


def propre(t):
    for motif in INTERDITS:
        assert not re.search(motif, t, re.I), (motif, t)


# ================================================================================================ 1. la ligne de tête
def test_ligne_de_tete_unites_et_type_de_seuil():
    r = repere_watson()
    assert r['seuil'] == 2.5 and r['source_seuil'] == 'moyenne_saison' and r['sens'] == 'moins'
    assert r['projection'] == 1.2 and r['ecart'] == -1.3 and r['ecart_relatif'] == 0.722
    assert RC.tete(r) == "▼ Peyton Watson : moins de 2,5 passes · l'algo attend 1,2 passe (fourchette 0–3)"
    assert RC.type_seuil(r) == 'seuil = moyenne de la saison (pas de ligne) · moy. 2,2 → seuil 2,5'
    # unités : singulier sous 2, pluriel à partir de 2 ; une vraie ligne se dit
    x = dict(r, sens='plus', seuil=18.5, projection=22.4, bas80=15.0, haut80=30.0, stat='points', source_seuil='ligne', moyenne=19.6)
    assert RC.tete(x) == "▲ Peyton Watson : plus de 18,5 points · l'algo attend 22,4 points (fourchette 15–30)"
    assert RC.type_seuil(x) == 'seuil = vraie ligne · moyenne de la saison 19,6'
    assert RC.unite('passes', 1.9) == 'passe' and RC.unite('passes', 2) == 'passes' and RC.unite('passes', 0) == 'passe'
    assert RC.unite('t3_reussis', 0.5) == 'tir à 3 points réussi' and RC.unite('t3_reussis', 2.5) == 'tirs à 3 points réussis'
    assert RC.unite('rebonds', 1) == 'rebond' and RC.unite('evaluation', 12.5) == "points d'évaluation (PIR)"


def test_series_dans_le_sens_du_repere():
    r = repere_watson()
    c = r['contexte']
    assert c['d5'] == [1, 5] and c['d10'] == [3, 10] and c['d20'] == [8, 20] and c['saison'] == [9, 23] and c['face'] == [2, 5]
    # « moins » : combien de fois il est resté SOUS le seuil (plus jamais « au-dessus : 9/23 » pour un « moins »)
    assert RC.series(r) == ('sous 2,5 : 4 des 5 derniers · 7 des 10 derniers · 12 des 20 derniers · 14 des 23 cette saison'
                            ' · face à DET 3 des 5')
    assert RC.mot_seuil(r) == 'sous 2,5' and RC.des([1, 5], r) == '4 des 5'
    plus = dict(r, sens='plus')
    assert RC.series(plus).startswith('au-dessus de 2,5 : 1 des 5 derniers · 3 des 10 derniers')
    entier = dict(r, seuil=3.0)                                 # une vraie ligne entière : l'égalité va avec « moins »
    assert RC.mot_seuil(entier) == 'pas au-dessus de 3'
    assert RC.table_txt(r) == 'table « au moins 3 » : 18 % (sous 2,5 : 82 %)'


# ================================================================================================ 2. l'analyse
def test_analyse_watson_tiree_des_donnees_presentes():
    r = repere_watson()
    a = r['analyse']
    assert a['min_proj'] == 21.0 and a['min5'] == 23.2 and a['min10'] == 25.8 and a['lieu'] == 'extérieur'
    assert a['p36_rec'] == round(36 * sum(PASSES[:10]) / sum(MINUTES[:10]), 1) and a['rythme'] == [97.8, 26, 30]
    assert a['absents'] == {'equipe': [['Ailier Fictif', 'absent']], 'adversaire': [['Pivot Fictif', 'incertain']]}
    P, K = RC.analyse(r)
    t = ' '.join(P)
    assert 2 <= len(P) <= 3
    assert "L'algo lui donne 21 minutes, contre 23 en moyenne sur ses 5 derniers matchs (rôle en baisse)" in t
    assert 'par 36 minutes, la projection fait 2,1 passes contre 2,9 sur ses 10 derniers' in t
    assert 'temps de jeu et rendement par minute vont dans le même sens' in t
    assert 'DET concède peu de passes aux ailiers (3e sur 30, 1er = concède le moins)' in t
    assert 'DET joue lentement (rythme 26e sur 30)' in t
    assert 'match à l’extérieur (sous 2,5 sur ' in t and 'chez CLE : Ailier Fictif (absent)' in t
    assert '(la projection en tient compte)' in t and 'Les séries vont dans le même sens' in t
    assert K == [] and RC.contre_txt(K) == 'Rien dans ces données ne va contre le repère.'
    propre(t)
    # aucun pronom de genre ni conseil dans les phrases produites
    assert not re.search(r'\b(il|elle)\b', t)


def test_ce_qui_va_contre_le_repere():
    r = repere_watson()
    r['contexte']['face'] = [3, 5]                              # face à DET : au-dessus de 2,5 trois fois sur cinq
    r['analyse'] = dict(r['analyse'], min_proj=27.0, rythme=[103.0, 2, 30])
    P, K = RC.analyse(r)
    assert K[0] == 'face à DET : au-dessus de 2,5 passes 3 fois sur 5'
    assert 'plus de minutes attendues que sa moyenne récente' in K and 'DET joue vite (plus de possessions)' in K
    assert 'rôle en hausse' in ' '.join(P)
    assert RC.contre_txt(K).startswith('Contre le repère : face à DET : au-dessus de 2,5 passes 3 fois sur 5 ;')
    # un « plus » contre une défense qui concède peu, et une série des 5 derniers à rebours
    x = dict(r, sens='plus', contexte=dict(r['contexte'], d5=[1, 5]))
    _, K = RC.analyse(x, {})
    assert any(k.startswith('défense de DET solide') for k in K) and '5 derniers : sous 2,5 passes 4 fois sur 5' in K
    # le joueur annoncé absent après la projection (worker, 1081) passe en tête de ce qui va contre
    _, K = RC.analyse(r, dict(r['analyse'], lui_annonce='incertain'))
    assert K[0] == 'Peyton Watson annoncé incertain après la projection (worker)'


def test_rien_n_est_affiche_qui_n_existe_pas():
    r = repere_watson()
    nu = dict(r, contexte={'saison': [9, 23], 'd10': [3, 10]}, analyse={})
    P, K = RC.analyse(nu, {})
    t = ' '.join(P)
    for absent in ('minutes', 'rythme', 'défense', 'concède', 'absents', 'domicile', 'extérieur', 'table'):
        assert absent not in t, absent
    assert P == ['Les séries vont dans le même sens (10 derniers, saison).']
    assert 'face à' not in RC.series(nu) and RC.table_txt(nu) == ''
    # minutes de l'algo absentes (moyenne affichée faute de mieux, indicateur 0) : pas de « rôle »
    d = doc(joueurs_ext=[watson(s=dict(watson()['s'], minutes=[25.0, 20.0, 30.0, 0]))])
    a = RC.donnees_analyse(d, d['matchs'][0], r, 'N', None, RN.historique_doc(d))
    assert 'min_proj' not in a and 'rôle' not in ' '.join(RC.analyse(r, a)[0])
    # un repère figé hier : l'historique s'arrête AVANT sa date (jamais un match d'après)
    vieux = dict(r, jour='2026-12-10')
    a = RC.donnees_analyse(d, None, vieux, 'N')
    assert a['min5'] == round(sum(MINUTES[4:9]) / 5, 1) and 'lieu' not in a


def test_absents_lus_ensuite_par_le_worker():
    r = repere_watson()
    d = doc()
    sc = {'absents': {'ext': [['N:55', 'Arrière Fictif', 'Out']], 'dom': []}, 'incertains': {'ext': [['N:4576087', 'Peyton Watson', 'Questionable']]}}
    a = RC.donnees_analyse(d, d['matchs'][0], r, 'N', FICHE, RN.historique_doc(d), sc)
    assert a['absents_apres'] == {'equipe': [['Arrière Fictif', 'absent']], 'adversaire': []} and a['lui_annonce'] == 'incertain'
    P, K = RC.analyse(r, a)
    assert 'annoncés ensuite, pas dans la projection : chez CLE : Arrière Fictif (absent)' in ' '.join(P)
    assert K[0].startswith('Peyton Watson annoncé incertain')


def test_equipe_affichee_celle_de_la_feuille_du_match():
    """Point 4 : l'équipe d'un joueur est celle du côté de la feuille du match où il figure (CLE, à l'extérieur à DET) ;
    le match est écrit « CLE (extérieur) face à DET », l'équipe du joueur d'abord."""
    r = repere_watson()
    assert r['equipe'] == 'CLE' and r['adversaire'] == 'DET' and r['match'] == MID
    assert RC.match_txt(r) == 'CLE (extérieur) face à DET'
    d = doc(joueurs_ext=[], joueurs_dom=[dict(watson(), id='N:4576087')])           # le même joueur listé à domicile
    _, ret = RN.examiner(d, d['matchs'][0], RN.historique_doc(d))
    x = [y for y in ret if y['joueur'] == 'N:4576087'][0]
    assert x['equipe'] == 'DET' and x['adversaire'] == 'CLE'


# ================================================================================================ 3. passage NBA
def _lignes_meneur():
    return {'N:9001': {'debut': DEBUT, 'points': 25.5}, '_meta': {}}


def test_passage_nba_sections_analyse_et_temoin_par_type(tmp_path):
    cf = coffre(tmp_path, lignes=_lignes_meneur())
    envois, pub = [], []
    assert RN.passage(cf, T0, envoyer=lambda t: envois.append(t) or True, journal=pub.append) == 'envoye'
    L = RN.lire_journal(cf)[1]
    R = [l for l in L if l['type'] == 'repere']
    w = [r for r in R if r['joueur'] == 'N:4576087' and r['stat'] == 'passes'][0]
    m = [r for r in R if r['joueur'] == 'N:9001' and r['stat'] == 'points'][0]
    assert w['source_seuil'] == 'moyenne_saison' and m['source_seuil'] == 'ligne' and m['seuil'] == 25.5
    assert w['analyse']['min_proj'] == 21.0 and w['analyse']['rythme'] == [97.8, 26, 30]          # notée à la détection
    assert all(r['regle'] == RN.empreinte() == '8948191fa58b' for r in R)                           # la règle ne bouge pas
    T = [l for l in L if l['type'] == 'temoin'][0]
    assert T['cas_ligne'] == [['N:9001', 'points']] and ['N:9001', 'points', 25.5] in T['cas']
    t = envois[0]
    # vraie ligne d'abord, puis la section moyenne ; la tête dit ce que signifie le repère
    i, j = t.index('━━ Seuil = vraie ligne (1) ━━'), t.index('━━ Seuil = moyenne de la saison, non vérifiable par la CLV (')
    assert i < t.index("▲ Alban Testeur : plus de 25,5 points · l'algo attend 30,1 points (fourchette 22–38)") < j
    assert j < t.index("▼ Peyton Watson : moins de 2,5 passes · l'algo attend 1,2 passe (fourchette 0–3)")
    assert 'seuil = vraie ligne' in t and 'seuil = moyenne de la saison (pas de ligne)' in t
    assert 'sous 2,5 : 4 des 5 derniers · 7 des 10 derniers' in t and 'CLE (extérieur) face à DET' in t
    assert 'Seuil = vraie ligne — ' in t and 'Seuil = moyenne de la saison — ' in t
    assert 'ne peut pas être validé par la CLV' in t and 'Règle de bascule' in t and 'désactivée (RADAR_BASCULE_MOYENNE=off)' in t
    assert RN.mots_interdits(t, RC.noms_cites(R)) == []
    propre(t.replace('Alban Testeur', '').replace('Peyton Watson', ''))
    # le journal public : des nombres seulement
    assert pub and all('Watson' not in x and 'Testeur' not in x and 'Fictif' not in x and '2,5' not in x for x in pub)
    # bilan au coffre : par type de seuil et la règle de bascule (désactivée)
    B = json.loads(cf.get(RN.CLE_BILAN))
    assert B['bilan_par_seuil']['ligne']['figes'] >= 1 and B['bilan_par_seuil']['moyenne']['figes'] >= 1
    assert B['bascule']['active'] is False and B['bascule']['condition'] == 'non évaluable' and len(B['bascule']['empreinte']) == 12
    # après le match : le témoin par type est jugé (« n » d'avant identique, « n_ligne » en plus)
    reels = {'N:4576087': v18(pas=1), 'N:9001': v18(mi=34, pts=28)}
    L2 = [{'id': pid, 'nom': 'x', 'r': r} for pid, r in reels.items()] + [{'id': f'N:f{k}', 'nom': 'f', 'r': v18()} for k in range(12)]
    fini = {'id': MID, 'comp': 'N', 'date': JOUR, 'statut': 'termine', 'joueurs': {'dom': L2, 'ext': []}}
    d = doc(maintenant=T0 + dt.timedelta(hours=14))
    d['matchs'] = [fini]
    cf.put(RN.CLE_DOC, json.dumps(d).encode())
    avant = cf.get('prive/basket/radar/reperes_2026-12.jsonl')
    assert RN.passage(cf, T0 + dt.timedelta(hours=14), envoyer=lambda t: True, journal=lambda x: None) == 'juge'
    assert cf.get('prive/basket/radar/reperes_2026-12.jsonl').startswith(avant)                      # ajout seulement
    tj = [l for l in RN.lire_journal(cf)[1] if l['type'] == 'temoin_juge'][0]
    assert tj['n_ligne'] == {'points': [1, 0, 0]} and tj['n']['points'] == [1, 1, 0] and tj['n']['passes'] == [0, 2, 0]
    BS = json.loads(cf.get(RN.CLE_BILAN))['bilan_par_seuil']
    assert BS['ligne']['temoin_n'] == 1 and BS['moyenne']['temoin_n'] == sum(sum(c[:2]) for c in tj['n'].values()) - 1


def test_section_moyenne_limitee_a_5_et_bascule_qui_retire(tmp_path):
    def rep(k, ligne=False):
        return {'type': 'repere', 'id': f'm|N:{k}|points', 'nom': f'Joueur {k}', 'joueur': f'N:{k}', 'equipe': 'AAA', 'adversaire': 'BBB',
                'stat': 'points', 'seuil': 20.5, 'source_seuil': 'ligne' if ligne else 'moyenne_saison', 'moyenne': 20.1,
                'projection': 24.0, 'bas80': 17.0, 'haut80': 31.0, 'sens': 'plus', 'ecart': 3.5, 'ecart_relatif': 0.5 + k / 100,
                'rang': k, 'contexte': {'saison': [12, 22], 'd10': [6, 10]}}
    R = [rep(k) for k in range(1, 10)] + [rep(20, True)]
    L = RC.sections_telegram(R)
    t = '\n'.join(L)
    assert t.index('Seuil = vraie ligne (1)') < t.index('Seuil = moyenne de la saison, non vérifiable par la CLV (9)')
    assert t.count('▲ Joueur') == 6 and '+ 4 autres sur la page admin.' in t
    noms = [x.split(' : ')[0] for x in L if x.startswith('▲ ')]
    assert noms == ['▲ Joueur 20', '▲ Joueur 9', '▲ Joueur 8', '▲ Joueur 7', '▲ Joueur 6', '▲ Joueur 5']   # écart relatif, par section
    t = '\n'.join(RC.sections_telegram(R, {'retire': True}))
    assert 'Section retirée du message par la règle de bascule' in t and t.count('▲ Joueur') == 1 and 'Joueur 9' not in t


# ================================================================================================ 4. bilan par type
def _journal(n_l, k_l, n_m, k_m, tem_l=(50, 50), tem_m=(45, 55), anciens=0):
    L = []
    for g, n, k in (('ligne', n_l, k_l), ('moyenne_saison', n_m, k_m)):
        for i in range(n):
            L.append({'type': 'repere', 'id': f'{g}{i}', 'sens': 'plus' if i % 2 else 'moins', 'stat': 'points', 'source_seuil': g})
            L.append({'type': 'jugement', 'id': f'{g}{i}', 'issue': 'reussi' if i < k else 'manque'})
    L.append({'type': 'temoin_juge', 'id': 't1', 'n': {'points': [tem_l[0] + tem_m[0], tem_l[1] + tem_m[1], 0]},
              'n_ligne': {'points': [tem_l[0], tem_l[1], 0]}})
    if anciens:
        L.append({'type': 'temoin_juge', 'id': 't0', 'n': {'points': [anciens, anciens, 0]}})     # avant 1083 : type non noté
    return L


def test_bilan_par_type_de_seuil_rien_avant_30():
    BS = RC.bilan_par_seuil(_journal(12, 9, 20, 15))
    assert BS['ligne']['n'] == 12 and BS['moyenne']['n'] == 20
    for g in ('ligne', 'moyenne'):
        assert "rien n'est conclu (moins de 30 cas)" == BS[g]['verdict']
    BS = RC.bilan_par_seuil(_journal(40, 30, 40, 20, anciens=7))
    L, M = BS['ligne'], BS['moyenne']
    assert L['reussis'] == 30 and L['taux'] == 75.0 and L['temoin'] == 50.0 and L['temoin_n'] == 100 and L['verdict'] == 'au-dessus du témoin'
    assert M['temoin_n'] == 100 and M['temoin'] == 50.0 and M['verdict'] == "pas d'écart net"      # 45 % / 55 % pondérés à parts égales
    assert BS['temoin_non_type'] == 14                                                                 # dit, hors des témoins par type
    assert [s['sens'] for s in L['sens']] == ['plus', 'moins'] and L['sens'][0]['temoin'] == 50.0 and M['sens'][1]['temoin'] == 55.0
    lignes = RC.lignes_bilan_seuil(BS)
    assert lignes[0].startswith('Seuil = vraie ligne — 40 figés, 40 jugés') and any('CLV : seulement pour ces repères' in x for x in lignes)
    assert any('Un repère sur moyenne ne peut pas être validé par la CLV' in x for x in lignes)
    assert any('14 cas figés avant 1083 sans type de seuil' in x for x in lignes)
    # Europe : tout est « moyenne », témoins d'avant compris
    E = [dict(x, type='signal') if x.get('type') == 'repere' else x for x in _journal(0, 0, 35, 30, anciens=10)]
    BE = RC.bilan_par_seuil(E, 'signal', sans_type='moyenne')
    assert BE['ligne']['n'] == 0 and BE['moyenne']['n'] == 35 and BE['moyenne']['temoin_n'] == 120 and BE['temoin_non_type'] == 0
    le = RC.lignes_bilan_seuil(BE, europe=True, mots=('signal', 'signaux'))
    assert le[0].startswith('Seuil = moyenne de la saison') and 'aucun en Europe' in le[-1] and 'Un signal sur moyenne' in ' '.join(le)


def test_regle_de_bascule_preenregistree_et_desactivee():
    assert 'RÈGLE DE BASCULE PRÉ-ENREGISTRÉE' in RC.__doc__ and 'RÈGLE DE BASCULE PRÉ-ENREGISTRÉE' in RN.__doc__
    assert RC.BASCULE['defaut'] == 'off' and RC.BASCULE['min_juges'] == 30 and len(RC.empreinte_bascule()) == 12
    remplie = RC.bilan_par_seuil(_journal(40, 32, 40, 20))
    b = RC.bascule(remplie, {})
    assert b == {'active': False, 'condition': 'remplie', 'retire': False, 'texte': b['texte']} and 'désactivée' in b['texte']
    b = RC.bascule(remplie, {'RADAR_BASCULE_MOYENNE': 'on'})
    assert b['active'] and b['retire'] and 'section moyenne retirée du Telegram' in b['texte']
    assert RC.bascule(RC.bilan_par_seuil(_journal(40, 32, 40, 36)), {'RADAR_BASCULE_MOYENNE': 'on'})['condition'] == 'non remplie'
    assert RC.bascule(RC.bilan_par_seuil(_journal(20, 18, 40, 20)), {'RADAR_BASCULE_MOYENNE': 'on'})['condition'] == 'non évaluable'
    assert not RC.bascule(remplie, {'RADAR_BASCULE_MOYENNE': 'OFF'})['retire']
    # NBA : la bascule active retire la section moyenne du message (la page la garde)
    R = [{'type': 'repere', 'id': 'x', 'nom': 'Joueur Un', 'joueur': 'N:1', 'equipe': 'AAA', 'adversaire': 'BBB', 'stat': 'passes',
          'seuil': 4.5, 'source_seuil': 'moyenne_saison', 'moyenne': 4.8, 'projection': 3.0, 'bas80': 1.0, 'haut80': 6.0,
          'sens': 'moins', 'ecart': -1.5, 'ecart_relatif': 0.5, 'contexte': {'saison': [8, 22], 'd10': [3, 10]}}]
    B = RN.bilan(_journal(40, 32, 40, 20))
    t = RN.message(R, 5, 1, [], B, T0, remplie, RC.bascule(remplie, {'RADAR_BASCULE_MOYENNE': 'on'}))
    assert 'Section retirée du message' in t and 'Joueur Un :' not in t


# ================================================================================================ 5. Europe
def test_europe_section_moyenne_seule_5_premiers():
    sys.path.insert(0, str(R_ / 'tests'))
    import test_radar_joueurs_1076 as T
    R = []
    for k in range(7):
        r = {'type': 'signal', 'id': f'E|E:{k}|points', 'comp': 'E', 'nom': f'Joueur {k}', 'joueur': f'E:{k}', 'equipe': 'AAA',
             'adversaire': 'BBB', 'lieu': 'domicile', 'stat': 'points', 'seuil': 12.5, 'source_seuil': 'moyenne_saison', 'moyenne': 12.9,
             'projection': 15.5, 'bas80': 9.0, 'haut80': 22.0, 'sens': 'plus', 'ecart': 3.0, 'ecart_relatif': 0.4 + k / 100, 'rang': k + 1,
             'contexte': {'saison': [7, 12], 'd10': [6, 10], 'd5': [4, 5], 'face': {'serie': [2, 3], 'depuis': 2023},
                          'lieu': {'ici': 'domicile', 'serie': [5, 6]}, 'absents': {'equipe': [], 'adversaire': ['Absent Adverse']}}}
        R.append(r)
    t = RE.message(R, 20, 1, [], RE.bilan([]), T.T0, RC.bilan_par_seuil([], 'signal', sans_type='moyenne'))
    assert 'Seuil = vraie ligne' not in t.split('Bilan :')[0] and 'non vérifiable par la CLV (7)' in t
    assert "L'Europe n'a aucune vraie ligne joueur" in t and t.count('▲ Joueur') == 5 and '+ 2 autres sur la page admin.' in t
    assert 'AAA (domicile) face à BBB · EuroLeague' in t and 'face à BBB 2 des 3 (depuis 2023)' in t
    assert 'absents récents (2 dernières feuilles) chez BBB : Absent Adverse' in t
    assert RE.empreinte() == '9dcf63e4b5f7' and RE.mots_interdits(t, [r['nom'] for r in R] + ['Absent Adverse']) == []


# ================================================================================================ 6. la page de l'admin
def test_page_admin_sections_bilan_par_type_et_ancien_repere(tmp_path):
    cf = coffre(tmp_path, lignes=_lignes_meneur())
    assert RN.passage(cf, T0, envoyer=lambda t: True, journal=lambda x: None) == 'envoye'
    # un repère figé AVANT 1083 (sans « analyse ») et un témoin sans type : la page relit le document, rien ne casse
    ancien = {'type': 'repere', 'id': 'N2026_old|N:4576087|rebonds', 'match': 'N2026_old', 'jour': '2026-12-16', 'debut': '2026-12-17T00:30Z',
              'joueur': 'N:4576087', 'nom': 'Peyton Watson', 'equipe': 'CLE', 'adversaire': 'ORL', 'stat': 'rebonds', 'seuil': 4.5,
              'source_seuil': 'moyenne_saison', 'moyenne': 4.6, 'projection': 3.1, 'bas80': 1.0, 'haut80': 5.0, 'sens': 'moins',
              'ecart': -1.4, 'ecart_relatif': 0.7, 'rang': 1, 'montre': True, 'regle': RN.empreinte(),
              'contexte': {'saison': [10, 22], 'd5': [1, 5], 'd10': [3, 10]}}
    brut = cf.get('prive/basket/radar/reperes_2026-12.jsonl')
    cf.put('prive/basket/radar/reperes_2026-12.jsonl', brut + (json.dumps(ancien) + '\n' + json.dumps(
        {'type': 'temoin_juge', 'id': 'temoin|N2026_old', 'n': {'rebonds': [3, 5, 0]}}) + '\n').encode())
    pub = []
    RJ.construire(cf, T0, journal=pub.append)
    p = cf.get(RJ.CLE_PAGE).decode('utf-8')
    n = p[p.index('id="p-n"'):p.index('id="p-e"')]
    i = n.index('Seuil = vraie ligne (1)')
    j = n.index('<details class="sec"><summary>Seuil = moyenne (non vérifiable par la CLV) (')   # repliée : il y a des lignes
    assert i < n.index('Alban Testeur : plus de 25,5 points · l&#x27;algo attend 30,1 points') < j
    assert j < n.index('Peyton Watson : moins de 2,5 passes · l&#x27;algo attend 1,2 passe (fourchette 0–3)')
    assert 'seuil = moyenne de la saison (pas de ligne) · moy. 2,2 → seuil 2,5' in n and 'CLE (extérieur) face à DET' in n
    assert 'sous 2,5 : 4 des 5' in n and 'sous 2,5 : 14 des 23 · moy. 2,2' in n
    assert 'Contre le repère' in n or 'Rien dans ces données' in n
    assert 'rôle en baisse' in n and 'DET joue lentement' in n
    for mot in ('Seuil = vraie ligne', 'Seuil = moyenne de la saison', 'ne peut pas être validé par la CLV', 'Règle de bascule',
                'Détail tous types confondus', '8 cas figés avant le paquet 1083'):
        assert mot in n, mot
    # l'ancien repère (sans « analyse ») : ligne de tête et séries dans son sens, dans la liste des 7 jours
    assert 'Peyton Watson : moins de 4,5 rebonds · l&#x27;algo attend 3,1 rebonds (fourchette 1–5) · moyenne' in n
    e = p[p.index('id="p-e"'):]
    assert 'Seuil = vraie ligne : aucun signal en Europe' in e
    assert not re.search(r'(?<![\wÀ-ÿ])value(?![\wÀ-ÿ])', p, re.I) and 'pinnacle' not in p.lower() and '<script' not in p
    assert pub and all('Watson' not in x and 'Testeur' not in x for x in pub)
    assert all(k.startswith(('prive/', 'site/')) for k, _ in cf.list(''))
    assert not [k for k, _ in cf.list('site/') if k not in (RN.CLE_DOC, RN.CLE_FICHE)]               # le site : lu, jamais écrit


def test_page_europe_section_moyenne_ouverte(tmp_path):
    sys.path.insert(0, str(R_ / 'tests'))
    import test_radar_joueurs_1076 as T
    cf = T.coffre(tmp_path, T.cas_simple())
    assert RE.passage(cf, T.T0, envoyer=lambda t: True, journal=lambda x: None) == 'envoye'
    s = [l for l in RE.lire_journal(cf)[1] if l['type'] == 'signal'][0]
    assert s['analyse']['min_proj'] == 28.0 and s['analyse']['lieu'] == 'domicile' and s['regle'] == RE.empreinte()
    RJ.construire(cf, T.T0, journal=lambda x: None)
    p = cf.get(RJ.CLE_PAGE).decode('utf-8')
    e = p[p.index('id="p-e"'):]
    assert '<details class="sec" open><summary>Seuil = moyenne (non vérifiable par la CLV) (1)</summary>' in e
    assert 'Marco Essai : plus de 12,5 points · l&#x27;algo attend 15,5 points (fourchette 9–22)' in e
    assert 'au-dessus de 12,5 : 4 des 5' in e and 'AAA (domicile) face à BBB · EuroLeague' in e


# ================================================================================================ 7. garde-fous
def test_module_prive_sans_reseau_sans_ecriture_et_regles_intactes():
    src = (R_ / 'basket' / 'radar_clarte.py').read_text(encoding='utf-8')
    code = src[src.index('\nimport '):]
    assert not re.search(r'urllib|requests|http://|https://|\.put\(|open\(', code)
    assert 'itf' not in code.lower() and not re.search(r'\bdatetime\.now|\.now\(|time\.time', code)   # aucune heure réelle
    assert RN.empreinte() == '8948191fa58b' and RE.empreinte() == '9dcf63e4b5f7'
    for t in (RC.contre_txt([]), RC.type_seuil({'source_seuil': 'ligne', 'seuil': 2.5}), ' '.join(RC.lignes_bilan_seuil(RC.bilan_par_seuil([])))):
        propre(t)
    # cotes_basket.py (relevé des lignes) lit radar_reperes_nba sans le reste du dossier : import paresseux du module 1083
    nba = (R_ / 'basket' / 'nba' / 'radar_reperes_nba.py').read_text(encoding='utf-8')
    assert 'import radar_clarte' not in nba[:nba.index('def _RC')] and '\nimport radar_clarte' not in nba


def test_workflows_variable_de_bascule_par_defaut_off():
    for f, etapes in (('basket_nba_collecte.yml', ('python basket/nba/radar_reperes_nba.py --brut basket/nba/brut', 'python basket/radar_joueurs.py')),
                      ('basket_quotidien.yml', ('python basket/radar_reperes_europe.py',))):
        y = (R_ / '.github' / 'workflows' / f).read_text(encoding='utf-8')
        for cmd in etapes:
            j = y.index(cmd)
            etape = y[y.rindex('- name:', 0, j):j]
            assert "RADAR_BASCULE_MOYENNE: ${{ vars.RADAR_BASCULE_MOYENNE || 'off' }}" in etape, (f, cmd)
        for ligne in y.splitlines():
            m = re.match(r'^\s*(?:-\s+)?name:\s+(.*)$', ligne)
            assert not m or ': ' not in m.group(1).split(' #')[0], ligne
        assert '/basket/' in y[:y.index('sparse-checkout-cone-mode')]                     # radar_clarte.py est bien récupéré
