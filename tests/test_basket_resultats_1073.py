"""1073 (18/12/2026, Lucas : « après chaque match terminé, le résultat et les stats des joueurs avec ce que l'algo avait
annoncé », et « un bouton Brouillon X des résultats basket, NBA ou Europe ») — la feuille de match complète (fichiers du
site, fiche de l'appli, pages Google « match joué ») et le brouillon X des résultats. Sans réseau ; tmp_path ; rien
n'est écrit dans le dépôt."""
import datetime as dt
import gzip
import html
import json
import pathlib
import re
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'basket' / 'nba'))
import feuille_match as FM  # noqa: E402
import brouillon_resultats_x as BR  # noqa: E402
import pages_basket as P  # noqa: E402
import pages_nba as PN  # noqa: E402
import post_offerts as PO  # noqa: E402

B = (R / 'algo/basket.html').read_text(encoding='utf-8')
INTERDITS = r'(?i)\b(cotes?|pari|parier|march[ée]s?|pinnacle|value|mises?|bookmakers?|odds|bet)\b'
NOMS18 = FM.NOMS18


# ------------------------------------------------------------------------------------------------ données d'essai
def ligne_off(pid, nom, code, mn, pts, tit=0, pm=0, t2=(3, 6), t3=(1, 4), lf=(2, 2), reb=(1, 3), pas=2, f=2):
    return {'Player_ID': pid + '   ', 'Team': code, 'Player': nom, 'Minutes': mn, 'Points': pts, 'IsStarter': tit,
            'FieldGoalsMade2': t2[0], 'FieldGoalsAttempted2': t2[1], 'FieldGoalsMade3': t3[0], 'FieldGoalsAttempted3': t3[1],
            'FreeThrowsMade': lf[0], 'FreeThrowsAttempted': lf[1], 'OffensiveRebounds': reb[0], 'DefensiveRebounds': reb[1],
            'TotalRebounds': sum(reb), 'Assistances': pas, 'Steals': 1, 'Turnovers': 2, 'BlocksFavour': 0, 'BlocksAgainst': 0,
            'FoulsCommited': f, 'FoulsReceived': 3, 'Valuation': pts, 'Plusminus': pm}


def r18(mn, pts, reb=4, pas=2, t2=(3, 6), t3=(1, 4), lf=(2, 2), nba=False):
    return [mn, pts, t2[0], t2[1], t3[0], t3[1], lf[0], lf[1], 1, reb - 1, reb, pas, 1, 2, 0, 2, None if nba else 3, None if nba else pts]


def s_(c, lo, hi):
    return [c, lo, hi, 1]


def brut_europe(tmp_path):
    d = tmp_path / 'brut'
    d.mkdir()
    fe = {'Stats': [{'PlayersStats': [ligne_off('P1', 'CAMPAZZO, FACUNDO', 'MAD', '30:10', 18, 1, 9),
                                      ligne_off('P2', 'NDIAYE, ELI', 'MAD', '03:00', 0, 0, -2),
                                      ligne_off('P3', 'KRAMER, DAVID', 'MAD', 'DNP', 0, 0, 0)]},
                    {'PlayersStats': [ligne_off('F1', 'HALL, DEVON', 'ULK', '28:00', 12, 1, -9)]}]}
    doc = {'saison': 'E2026', 'resultats': [], 'feuilles': {'15': fe}}
    with gzip.open(d / 'E2026.json.gz', 'wt', encoding='utf-8') as f:
        json.dump(doc, f)
    return str(d)


# ------------------------------------------------------------------------------------------------ fichiers du site
def test_feuille_europe_complete(tmp_path):
    b = {'id': 'E2026_15', 'comp': 'E', 'statut': 'termine', 'dom': {'code': 'MAD'}, 'ext': {'code': 'ULK'},
         'joueurs': {'dom': [{'id': 'E:P1', 'nom': 'CAMPAZZO, FACUNDO', 's': {}, 'r': r18(30, 18)}],
                     'ext': [{'id': 'E:F1', 'nom': 'HALL, DEVON', 's': {}, 'r': r18(28, 12)}]}}
    a_venir = {'id': 'E2026_16', 'statut': 'a_venir', 'dom': {'code': 'MAD'}, 'ext': {'code': 'ULK'}, 'joueurs': {}}
    assert FM.completer_europe([b, a_venir], brut_europe(tmp_path)) == 1
    j = b['joueurs']['dom'][0]
    assert j['tit'] == 1 and j['pm'] == 9 and b['joueurs']['ext'][0]['pm'] == -9
    H = b['hors_proj']['dom']
    assert len(H) == 1 and H[0]['id'] == 'E:P2' and H[0]['r'][0] == 3 and len(H[0]['r']) == 18 and H[0]['pm'] == -2
    assert b['dnp'] == {'dom': [{'nom': 'KRAMER, DAVID'}]}
    assert 'hors_proj' not in a_venir and 'dnp' not in a_venir
    assert FM.completer_europe([dict(b, id='E2026_99')], str(tmp_path / 'absent')) == 0          # jamais bloquant


def test_feuille_nba_complete(tmp_path):
    d = tmp_path / 'nba'
    d.mkdir()
    brut = {'matchs': {'401': {'dom': 'BOS', 'ext': 'NY',
                               'joueurs': {'BOS': [['1', 'Jayson Tatum', 1, 37, 34, 14, 24, 4, 10, 6, 7, 1, 8, 9, 6, 1, 1, 3, 2, 12],
                                                   ['9', 'Neemias Queta', 0, 4, 2, 1, 1, 0, 0, 0, 0, 1, 0, 1, 0, 0, 0, 0, 1, 1]],
                                           'NY': [['11', 'Jalen Brunson', 1, 38, 31, 11, 22, 3, 7, 6, 6, 0, 3, 3, 8, 1, 0, 3, 2, -6]]},
                               'absents': {'BOS': [['7', 'Xavier Tillman', "COACH'S DECISION"]], 'NY': []}}}}
    with gzip.open(d / 'NBA2026.json.gz', 'wt', encoding='utf-8') as f:
        json.dump(brut, f)
    b = {'id': 'N2026_401', 'comp': 'N', 'statut': 'termine', 'dom': {'code': 'BOS'}, 'ext': {'code': 'NY'},
         'joueurs': {'dom': [{'id': 'N:1', 'nom': 'Jayson Tatum', 's': {}, 'r': [37, 34]}], 'ext': [{'id': 'N:11', 'nom': 'Jalen Brunson', 's': {}}]}}
    assert FM.completer_nba_doc([b], str(d)) == 1
    assert b['joueurs']['dom'][0]['tit'] == 1 and b['joueurs']['dom'][0]['pm'] == 12 and b['joueurs']['ext'][0]['pm'] == -6
    q = b['hors_proj']['dom'][0]
    assert q['id'] == 'N:9' and q['r'][:4] == [4, 2, 1, 1] and q['r'][16] is None and q['pm'] == 1 and 'tit' not in q
    # 1075 : la raison ESPN est traduite (« COACH'S DECISION » ne part plus tel quel dans le fichier public)
    assert b['dnp'] == {'dom': [{'nom': 'Xavier Tillman', 'raison': "choix de l'entraîneur", 'raison_en': "coach's decision"}]}


def test_branchements_previsions_et_workflows():
    PE = (R / 'basket/previsions.py').read_text(encoding='utf-8')
    PNB = (R / 'basket/nba/previsions_nba.py').read_text(encoding='utf-8')
    assert "FM.completer_europe(doc.get('matchs'), brut)" in PE and "FM.completer_nba_doc(doc.get('matchs'), brut)" in PNB
    for w in ('basket_quotidien.yml', 'basket_nba_collecte.yml'):          # /basket/ entier dans le checkout
        assert '/basket/\n' in (R / '.github/workflows' / w).read_text(encoding='utf-8')
    Y = (R / '.github/workflows/basket_brouillon_resultats.yml').read_text(encoding='utf-8')
    assert not Y.split('\n')[0][6:].count(': ') and Y.startswith('name: ')
    assert '/basket/brouillon_resultats_x.py' in Y and '/basket/bilan_joueurs_x.py' in Y and '/basket/post_offerts.py' in Y
    assert 'ZONE: ${{ inputs.zone }}' in Y and not re.search(r'run:[^\n]*\$\{\{', Y)
    assert 'rapidapi' not in Y.lower()


# ------------------------------------------------------------------------------------------------ pages Google
def _m_europe():
    m = {'id': 'e2026-15', 'comp': 'E', 'saison': 2026, 'num': 15, 'date': dt.date(2026, 12, 17), 'heure': '20:00', 'tour': 'RS',
         'groupe': '', 'dom': 'MAD', 'ext': 'ULK', 'nom_dom': 'Real Madrid', 'off_dom': 'Real Madrid', 'nom_ext': 'Fenerbahçe',
         'off_ext': 'Fenerbahçe', 'pd': 21, 'pe': 12, 'quarts': None, 'joueurs': {}, 'dnp': {'MAD': ['David Kramer']}}

    def v(mn, pts, t2, t2a, t3, t3a, lf, lfa):
        return {'min': mn, 'pts': pts, 't2r': t2, 't2t': t2a, 't3r': t3, 't3t': t3a, 'lfr': lf, 'lft': lfa, 'ro': 1, 'rd': 3, 'reb': 4,
                'pd': 5, 'int': 1, 'bp': 2, 'ctr': 0, 'eval': 15, 'pf': 3}
    m['joueurs'] = {'MAD': [{'pid': 'P4', 'nom': 'Sergio Llull', 'v': v(12, 3, 0, 1, 1, 3, 0, 0), 'titulaire': False, 'pm': -3},
                            {'pid': 'P1', 'nom': 'Facundo Campazzo', 'v': v(30.2, 18, 3, 6, 2, 5, 6, 7), 'titulaire': True, 'pm': 9}],
                    'ULK': [{'pid': 'F1', 'nom': 'Devon Hall', 'v': v(28, 12, 3, 9, 2, 6, 0, 0), 'titulaire': True, 'pm': -9}]}
    return m


def test_page_europe_feuille_complete_et_projections():
    m = _m_europe()
    RS = [['CAMPAZZO, FACUNDO', 13.5, 8.0, 20.0, 18.0], ['HALL, DEVON', 15.5, 9.0, 23.0, 7.0]]
    fr = html.unescape(P.page_match(m, {}, {}, 63.4, 'fr', resume=RS))
    assert '<th>Joueur</th><th>Min</th><th>Pts</th><th>Reb</th><th>Passes</th><th>Éval</th><th>Int</th><th>Ctr</th><th>BP</th><th>Tirs</th><th>3 pts</th><th>LF</th><th>F</th><th>+/−</th>' in fr
    assert fr.index('Facundo Campazzo') < fr.index('Sergio Llull')                         # triés par minutes
    assert 'Facundo Campazzo*</td><td>30</td><td><b>18</b></td><td>4</td><td>5</td><td>15</td><td>1</td><td>0</td><td>2</td><td>5/11</td><td>2/5</td><td>6/7</td><td>3</td><td>+9</td>' in fr
    assert '<td>−3</td>' in fr and '<tr class="tot"><td>Total</td><td>42</td><td><b>21</b></td>' in fr and '<td>6/15</td><td>3/8</td><td>6/7</td>' in fr
    assert 'N’ont pas joué : David Kramer.' in fr and '* dans le cinq de départ' in fr
    assert "Les projections de l'algo, publiées avant le match" in fr
    assert 'Facundo Campazzo</b> : 18 points (projection 13,5, fourchette 8 à 20) — <span class="ok">✅ dans la fourchette' in fr
    assert 'Devon Hall</b> : 7 points (projection 15,5, fourchette 9 à 23) — <span class="ko">❌ en dessous de la fourchette' in fr
    assert 'Real Madrid gagnant à 63 %' in fr
    sans = html.unescape(P.page_match(m, {}, {}, None, 'fr'))                               # sans % publié : aucun « N % »
    assert not re.search(r'\d\s*%', re.sub(r'<style>.*?</style>', '', sans, flags=re.S)) and 'projections de l' not in sans
    en = html.unescape(P.page_match(m, {}, {}, 63.4, 'en', resume=RS))
    assert '<th>Ast</th><th>PIR</th><th>Stl</th><th>Blk</th><th>TO</th><th>FG</th><th>3P</th><th>FT</th><th>PF</th>' in en
    assert 'Did not play: David Kramer.' in en and '* starter' in en and 'Facundo Campazzo:</b> 18 points (projection 13.5, range 8 to 20)' in en
    t = re.sub(r'<[^>]+>', ' ', re.sub(r'<(style|script)[^>]*>.*?</\1>', ' ', en, flags=re.S))
    for motif in (r'(?i)\bpasses\b', r'(?i)\bÉval\b', r'(?i)\bfeuille\b', r"(?i)\bl'algo\b", r'\d,\d', r'\d \%', r' [:;?!]', r'(?i)\bjoueurs?\b'):
        assert not re.search(motif, t), motif
    for p in (fr, en):
        assert not re.search(INTERDITS, re.sub(r'(?i)cote juste|fair odds|Ce site ne donne aucun conseil de pari\.?|no betting advice|Sports betting', '', p))


def test_resume_publie_regles():
    ok = {'debut': '2026-12-15T19:00Z', 'fige_le': '2026-12-15T10:00Z', 'resume': [['A, B', 10, 5, 15, 12]]}
    assert P.resume_publie(ok) == [['A, B', 10, 5, 15, 12]]
    assert P.resume_publie(dict(ok, debut='2026-12-13T19:00Z')) is None                      # avant le suivi des projections
    assert P.resume_publie(dict(ok, fige_le='2026-12-15T20:00Z')) is None                     # figé après le début : refusé
    assert P.resume_publie(dict(ok, resume=[['A', 'x', 1, 2, 3]])) is None and P.resume_publie(None) is None


def test_page_nba_feuille_complete():
    v = {k: 0.0 for k in PN.COLONNES}
    v.update({'min': 37, 'pts': 34, 't3r': 4, 't3t': 10, 'lfr': 6, 'lft': 7, 'reb': 9, 'pd': 6, 'int': 1, 'ctr': 1, 'bp': 3, 'pf': 2,
              't2r': 10, 't2t': 14, 'eval': 0.0})
    m = {'id': 'celtics-knicks-2026-12-18', 'espn': '401', 'comp': 'N', 'saison': 2026, 'date': dt.date(2026, 12, 18), 'heure': '01:30',
         'type': 'reguliere', 'dom': 'BOS', 'ext': 'NY', 'nom_dom': 'Boston Celtics', 'nom_ext': 'New York Knicks', 'pd': 34, 'pe': 30,
         'prol': 0, 'quarts': None, 'dnp': {'BOS': ['Xavier Tillman']},
         'joueurs': {'BOS': [{'pid': '1', 'nom': 'Jayson Tatum', 'titulaire': True, 'v': v, 'pm': 12}],
                     'NY': [{'pid': '11', 'nom': 'Jalen Brunson', 'titulaire': True, 'v': dict(v, pts=30), 'pm': -6}]}}
    fr = html.unescape(PN.page_match(m, {}, {}, 'fr', 61.8, resume=[['Jayson Tatum', 27.5, 19.0, 37.0, 34.0]]))
    assert '<th>Int</th><th>Ctr</th><th>BP</th>' in fr and 'Éval' not in fr and '<td>14/24</td><td>4/10</td><td>6/7</td>' in fr
    assert '<td>+12</td>' in fr and 'N’ont pas joué : Xavier Tillman.' in fr and 'Jayson Tatum</b> : 34 points (projection 27,5' in fr
    en = html.unescape(PN.page_match(m, {}, {}, 'en', 61.8))
    assert 'PIR' not in en and 'Did not play: Xavier Tillman.' in en
    # la collecte : +/− et absents lus
    x = PN.ligne_joueur(['1', 'Jayson Tatum', 1, 37, 34, 14, 24, 4, 10, 6, 7, 1, 8, 9, 6, 1, 1, 3, 2, 12])
    assert x['pm'] == 12 and x['titulaire'] is True


# ------------------------------------------------------------------------------------------------ brouillon X
MAINTENANT = dt.datetime(2026, 12, 18, 9, 30, tzinfo=dt.timezone.utc)


def joueur(pid, nom, pts, proj, mn=30, reb=4, pas=3, nba=False, comp='E'):
    j = {'id': f'{comp}:{pid}', 'nom': nom, 'r': r18(mn, pts, reb, pas, nba=nba)}
    if proj:
        j['s'] = {'points': s_(*proj)}
    return j


def match(mid, comp, dom, ext, pd, pe, p, debut, jd=(), je=(), **kw):
    return dict({'id': mid, 'comp': comp, 'statut': 'termine', 'debut': debut, 'dom': dom, 'ext': ext, 'pd': pd, 'pe': pe,
                 'p_dom': p, 'p_publie': p, 'joueurs': {'dom': list(jd), 'ext': list(je)}}, **kw)


def doc_europe():
    rm, fe = {'code': 'MAD', 'nom': 'REAL MADRID', 'usuel': 'Real Madrid'}, {'code': 'ULK', 'nom': 'FENERBAHCE', 'usuel': 'Fenerbahçe'}
    pa, pr = {'code': 'PAN', 'nom': 'PANATHINAIKOS', 'usuel': 'Panathinaikos'}, {'code': 'PRS', 'nom': 'PARIS BASKETBALL', 'usuel': 'Paris Basketball'}
    return {'matchs': [
        match('E2026_15', 'E', rm, fe, 96, 78, 63.4, '2026-12-17T19:00:00Z',
              [joueur('P1', 'HEZONJA, MARIO', 22, (14, 8, 21)), joueur('P2', 'CAMPAZZO, FACUNDO', 18, (13.5, 8, 20))],
              [joueur('F1', 'HALL, DEVON', 16, (12.5, 7, 19)), joueur('F2', 'MELLI, NICOLO', 2, (11, 5, 17))]),
        match('E2026_16', 'E', pa, pr, 81, 93, 71.2, '2026-12-17T19:30:00Z',
              [joueur('A1', 'NUNN, KENDRICK', 12, (18.5, 12, 26))], [joueur('B1', 'HIFI, NADIR', 31, (14, 8, 21))]),
        match('U2026_9', 'U', {'code': 'BOU', 'nom': 'JL BOURG', 'usuel': 'Bourg-en-Bresse'}, {'code': 'ULM', 'nom': 'ULM', 'usuel': 'Ulm'},
              88, 80, None, '2026-12-17T18:00:00Z'),
        dict(match('E2026_17', 'E', rm, pr, 0, 0, 55.0, '2026-12-17T20:00:00Z'), statut='a_venir'),
        match('E2026_10', 'E', rm, pr, 70, 60, 50.0, '2026-12-16T19:00:00Z')]}


def test_brouillon_europe():
    t, n, attente = BR.texte(doc_europe(), 'europe', '2026-12-17')
    assert n == 3 and attente == 1
    L = t.split('\n')
    assert L[0] == "🏀 EuroLeague & EuroCup, soirée du 17/12 · l'algo face aux résultats"
    assert "Vainqueurs trouvés par l'algo : 1 sur 2." in L                     # le match sans % figé n'est pas compté
    assert '• Bourg-en-Bresse 88-80 Ulm (EuroCup)' in L                       # dans l'ordre des horaires, sans %
    assert '✅ Real Madrid 96-78 Fenerbahçe (EuroLeague) · 63 %' in L
    assert '❌ Paris Basketball 93-81 Panathinaikos (EuroLeague) · 29 %' in L   # le % donné AU VAINQUEUR
    assert L.index('• Bourg-en-Bresse 88-80 Ulm (EuroCup)') < L.index('✅ Real Madrid 96-78 Fenerbahçe (EuroLeague) · 63 %')
    J = L[L.index('Les joueurs :') + 1:]
    # 1) meilleur marqueur ; 2) le plus au-dessus ; 3) attendu à 10+ le plus en dessous ; 4) le plus attendu resté dedans
    assert J[0].startswith('⚠️ Hifi (Paris Basketball) : 31 pts, 4 reb, 3 passes en 30 min (projection 14 pts). Il explose la fourchette (8–21)')
    assert J[1].startswith('⚠️ Hezonja (Real Madrid) : 22 pts') and "l'algo l'avait sous-estimé" in J[1]
    assert J[2].startswith('❌ Melli (Fenerbahçe) : 2 pts') and "Sous la fourchette (5–17) : l'algo l'avait surestimé." in J[2]
    assert J[3].startswith('✅ Nunn (Panathinaikos) : 12 pts') and "un peu en dessous, mais dans la fourchette de l'algo" in J[3]
    msg, statut = BR.message(doc_europe(), 'europe', '2026-12-17')
    assert statut == 'ok' and msg.startswith('📝 Brouillon X (Europe, résultats du 17/12) — à copier-coller\n⏳ 1 match de cette date pas encore terminé')
    post, rep = msg.split('↪️ En réponse sous ton post (le lien) :')
    assert 'http' not in post and post.rstrip().endswith("Quel résultat t'a le plus surpris ?")
    assert 'https://gamesetalgo.com/basket?source=x' in rep
    assert PO.longueur_x(post.split('\n\n', 1)[1]) <= 1000 and not PO.mots_interdits(msg)


def doc_nba(n=5):
    eq = lambda c, nom: {'code': c, 'nom': nom}   # noqa: E731
    M = [match('N2026_1', 'N', eq('BOS', 'Boston Celtics'), eq('NY', 'New York Knicks'), 123, 97, 61.8, '2026-12-18T00:30:00Z',
               [joueur('1', 'Jayson Tatum', 34, (27.5, 19, 37), nba=True, comp='N')],
               [joueur('12', 'Karl-Anthony Towns', 13, (24.5, 17, 33), nba=True, comp='N')]),
         match('N2026_2', 'N', eq('HOU', 'Houston Rockets'), eq('OKC', 'Oklahoma City Thunder'), 109, 104, 34.6, '2026-12-18T01:00:00Z',
               [joueur('41', 'Alperen Sengun', 35, (19, 12, 27), nba=True, comp='N')], [], hors_proj={'ext': [{'id': 'N:99', 'nom': 'Rookie Inconnu', 'r': r18(40, 44, nba=True)}]})]
    for i in range(n - 2):
        M.append(match(f'N2026_{10 + i}', 'N', eq('MIA', 'Miami Heat'), eq('ORL', 'Orlando Magic'), 98 if i == 0 else 104 + i, 103, 47.9, f'2026-12-18T0{2 + i % 7}:00:00Z'))
    M.append(match('N2026_9', 'N', eq('MIA', 'Miami Heat'), eq('ORL', 'Orlando Magic'), 98, 103, 47.9, '2026-12-17T10:00:00Z'))   # avant midi : la veille
    return {'matchs': M}


def test_brouillon_nba_fenetre_et_raccourci():
    t, n, attente = BR.texte(doc_nba(5), 'nba', '2026-12-17')
    assert n == 5 and attente == 0 and t.startswith("🏀 NBA, nuit du 17 au 18/12 · l'algo face aux résultats")
    assert '✅ Celtics 123-97 Knicks · 62 %' in t and '❌ Rockets 109-104 Thunder · 35 %' in t and '✅ Magic 103-98 Heat · 52 %' in t
    J = t.split('Les joueurs :\n')[1].split('\n\n')[0].split('\n')
    assert J[0] == "⭐ Inconnu (Thunder) : 44 pts, 4 reb, 2 passes en 40 min, sans projection de l'algo."   # meilleur marqueur, hors projection
    assert J[1].startswith('⚠️ Sengun') and J[2].startswith('❌ Towns') and J[3].startswith('✅ Tatum')
    # une nuit très chargée : plus court (3 joueurs, puis seulement les matchs où l'algo s'est trompé)
    t2, n2, _ = BR.texte(doc_nba(15), 'nba', '2026-12-17')
    post, _ = PO.scinder_x(t2, BR.QUESTION, BR.LIMITE)
    assert n2 == 15 and PO.longueur_x(post) <= BR.LIMITE
    assert ('autres vainqueurs trouvés ✅' in t2) or t2.count('\n✅ ') + t2.count('\n❌ ') >= 15


def test_brouillon_rien_validation_et_envoi():
    msg, statut = BR.message({'matchs': []}, 'nba', '2026-12-17')
    assert statut == 'rien' and msg == '📝 Brouillon X (NBA) : aucun match terminé pour le 17/12 dans le fichier du site.'
    assert BR.valider('NBA', '', MAINTENANT) == ('nba', '2026-12-17')               # par défaut : la veille (Paris)
    assert BR.valider('europe', '2026-12-10', MAINTENANT) == ('europe', '2026-12-10')
    for z, d in (('lnb', ''), ('nba', '2026-12-19'), ('nba', '2026-11-01'), ('nba', '17/12/2026'), ('nba', '2026-02-30'), ('nba', '2026-12-17;rm')):
        assert BR.valider(z, d, MAINTENANT) == (None, None), (z, d)

    class Coffre:
        def __init__(self, o):
            self.o = o

        def get(self, k):
            return json.dumps(self.o[k]).encode() if k in self.o else None
    envois, journal = [], []
    cf = Coffre({'site/algo/basket.json': doc_europe(), 'site/algo/nba.json': doc_nba(3)})
    ok = lambda t: envois.append(t) or True   # noqa: E731
    assert BR.passage(cf, 'nba', '', MAINTENANT, ok, journal.append) == 'envoye'
    assert len(envois) == 1 and 'Celtics' in envois[0]
    assert BR.passage(cf, 'nba', '2026-12-01', MAINTENANT, ok, journal.append) == 'rien'
    assert BR.passage(cf, 'zz', '', MAINTENANT, ok, journal.append) == 'invalide'
    assert BR.passage(Coffre({}), 'nba', '', MAINTENANT, ok, journal.append) == 'sans_fichier'
    assert BR.passage(cf, 'nba', '', MAINTENANT, lambda t: False, journal.append) == 'echec'
    # le journal (public) : ni nom, ni équipe, ni texte
    for ligne in journal:
        assert not re.search(r'Celtics|Knicks|Tatum|Sengun|Real|Madrid|Hifi|%|\d+-\d+', ligne), ligne
    # garde-fou : un mot interdit retient le brouillon
    d = doc_europe()
    d['matchs'][0]['ext']['usuel'] = 'Cote Basket'
    assert BR.message(d, 'europe', '2026-12-17') == (None, 'interdit')


def test_brouillon_essai_ne_touche_a_rien(tmp_path):
    f = tmp_path / 'basket.json'
    f.write_text(json.dumps(doc_europe()), encoding='utf-8')
    o = subprocess.run([sys.executable, '-I', str(R / 'basket/brouillon_resultats_x.py'), '--zone', 'europe', '--date', '2026-12-17', '--essai', str(f)],
                       capture_output=True, text=True, check=True, env={'PYTHONDONTWRITEBYTECODE': '1', 'PATH': '/usr/bin:/bin'}).stdout
    assert 'Real Madrid 96-78' in o and '↪️ En réponse sous ton post' in o


# ------------------------------------------------------------------------------------------------ l'appli
def _rendu_feuille(m, en=False):
    bloc = B[B.index("// 1073 (18/12/2026, Lucas : « après chaque match terminé"):B.index('function vueMatch() {')]
    stubs = """
const NOMS = %s; const D = {stats: NOMS.map(c => ({cle: c})), joueurs: {'E:P1': {}}}; const EN = %s;
const iStat = k => NOMS.indexOf(k); const tx = (a, b) => EN ? b : a;
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const titre = s => String(s || '').toLowerCase().replace(/(^|[\\s\\-'’.])\\S/g, c => c.toUpperCase());
const nomJ = n => { const p = String(n || '').split(','); return p.length > 1 ? titre(p[1].trim()) + ' ' + titre(p[0].trim()) : titre(p[0]); };
const nq = n => n; const dec = (x, n = 1) => x == null || isNaN(x) ? '—' : Number(x).toFixed(n).replace('.', EN ? '.' : ',');
const labEval = comp => comp === 'N' ? (EN ? 'EFF' : 'ÉVAL') : 'PIR';
function evalDe(comp, row, off) { return comp !== 'N' ? row[off + iStat('evaluation')] : 7; }
""" % (json.dumps(NOMS18), 'true' if en else 'false')
    js = stubs + bloc + f"console.log(JSON.stringify(carteFeuille1073({json.dumps(m)})));"
    return json.loads(subprocess.run(['node', '-e', js], capture_output=True, text=True, check=True).stdout)


def test_appli_feuille_du_match_termine():
    m = {'id': 'E2026_15', 'comp': 'E', 'statut': 'termine', 'pd': 20, 'pe': 12, 'p_publie': 63.4, 'p_dom': 60, 'score_dom': 84, 'score_ext': 79,
         'dom': {'code': 'MAD', 'nom': 'REAL MADRID'}, 'ext': {'code': 'ULK', 'nom': 'FENERBAHCE'},
         'joueurs': {'dom': [{'id': 'E:P2', 'nom': 'LLULL, SERGIO', 'r': r18(12, 2), 's': {'points': s_(7.5, 3, 13)}, 'pm': -3},
                             {'id': 'E:P1', 'nom': 'HEZONJA, MARIO', 'r': r18(31, 18), 's': {'points': s_(14, 8, 17), 'minutes': [26, 18, 33, 1]}, 'tit': 1, 'pm': 9},
                             {'id': 'E:P5', 'nom': 'DECK, GABRIEL', 's': {'points': s_(9, 4, 15)}}],
                     'ext': [{'id': 'E:F1', 'nom': 'HALL, DEVON', 'r': r18(30, 12), 's': {'points': s_(12.5, 7, 19)}}]},
         'hors_proj': {'dom': [{'id': 'E:P9', 'nom': 'NDIAYE, ELI', 'r': r18(3, 0)}]},
         'dnp': {'dom': [{'nom': 'KRAMER, DAVID'}], 'ext': [{'nom': 'X, Y', 'raison': "COACH'S DECISION"}]}}
    h = _rendu_feuille(m)
    assert '📋 La feuille de match' in h and "✅ L'algo donnait <b>REAL MADRID</b> gagnant à <b>63 %</b> (figé avant le match)" in h
    assert 'Score attendu 84–79 · réel <b>20–12</b>' in h
    assert h.index('M. Hezonja') < h.index('S. Llull') < h.index('E. Ndiaye')              # triés par minutes
    assert '<tr data-j="E:P1"><td class="fm-n">M. Hezonja<sup>*</sup></td><td class="fm-in">31</td><td class="fm-up"><b>18<i>▲</i></b></td>' in h
    assert '<td>+9</td>' in h and '<td>−3</td>' in h and "pas de projection de l'algo pour lui" in h
    assert '<tr><td class="fm-n">S. Llull</td>' in h                                       # pas de fiche joueur connue : pas de lien
    assert '<td>26<small>18–33</small></td><td>14,0<small>8–17</small></td>' in h           # projection et fourchette
    assert '<tr class="fm-tot"><td>Total</td><td>46</td><td><b>20</b></td>' in h and 'algo : score attendu' in h
    assert "N'ont pas joué : Gabriel Deck <small>(algo : 9,0 pts s'il jouait)</small>, David Kramer." in h
    assert "(choix de l'entraîneur)" in h and 'Adresse : ' in h and '<th>PIR</th>' in h
    assert not re.search(INTERDITS, h)
    en = _rendu_feuille(m, en=True)
    assert '📋 Box score' in en and 'Did not play: ' in en and "(coach's decision)" in en and 'winning at <b>63%</b>' in en
    assert _rendu_feuille(dict(m, statut='a_venir')) == ''                                  # seulement un match terminé


def test_appli_branchement_et_scripts_valides(tmp_path):
    assert "corps = (fini ? carteFeuille1073(m) : '') + puceStats(m.comp)" in B
    js = '\n'.join(re.findall(r'<script>(.*?)</script>', B, re.S))
    f = tmp_path / 'basket.js'
    f.write_text(js, encoding='utf-8')
    subprocess.run(['node', '--check', str(f)], check=True)
    I = (R / 'algo/index.html').read_text(encoding='utf-8')
    assert 'capture' not in I and I.count('href="methode.html"') == 2
