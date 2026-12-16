"""1042 (16/12/2026, Lucas : « la même carte pour le basket », qui « s'allume toute seule » quand il y a assez de matchs) —
règle : basket/bilan_prix_basket.py. Le bilan de chaque équipe de basket face à ses prix de fin (relevés privés du coffre
+ feuilles du dépôt), mêmes tranches et même forme de case que le tennis ; rattachement prudent (même paire à 1 jour
près, sinon rien) ; fichier privé servi à l'accès Plus seulement (/bc/basket.json) ; carte « Leur passé à ce prix » de
la fiche d'un match (verdict à partir de 30 matchs et hors du hasard ; absente sous 10 matchs ; 🔒 sans Plus).
Tout est isolé dans tmp_path : aucun fichier du dépôt n'est écrit."""
import ast
import datetime as dt
import fnmatch
import gzip
import json
import pathlib
import re
import shutil
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'scripts'))
import bilan_cotes as BC  # noqa: E402
import bilan_prix_basket as BP  # noqa: E402

UTC = dt.timezone.utc
SRC = (R / 'basket' / 'bilan_prix_basket.py').read_text(encoding='utf-8')
PAGE = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')
WORKER = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
FLUX = (R / '.github' / 'workflows' / 'basket_cotes.yml').read_text(encoding='utf-8')
INTERDITS = (r'(?i)(?<![\wÀ-ÿ])cotes?(?![\wÀ-ÿ])', r'(?i)(?<![\wÀ-ÿ])march[ée]s?(?![\wÀ-ÿ])', r'(?i)pinnacle', r'(?i)(?<![\wÀ-ÿ.])value(?![\wÀ-ÿ])',
             r'(?i)bookmakers?', r'(?i)(?<![\wÀ-ÿ])pari(?:s|er|ez)?(?![\wÀ-ÿ])', r'(?i)(?<![\wÀ-ÿ])mises?(?![\wÀ-ÿ])', r'(?i)oddspapi')


def _iso(q):
    return q.strftime('%Y-%m-%dT%H:%M:%SZ')


def _e(comp, debut, home, away, ph, pa, avant=12):
    """Une entrée du coffre : un relevé 6 h avant, et le dernier `avant` minutes avant le début."""
    return {'comp': comp, 'commence_time': _iso(debut), 'home': home, 'away': away,
            'history': [{'t': _iso(debut - dt.timedelta(hours=6)), 'home': round(ph + 0.05, 2), 'away': round(pa - 0.1, 2)},
                        {'t': _iso(debut - dt.timedelta(minutes=avant)), 'home': ph, 'away': pa}],
            'fr': {'un_book': [{'t': _iso(debut - dt.timedelta(hours=6)), 'home': 9.9, 'away': 9.9}]}}


def _r(c, quand, dom, ext, gagne_dom, noms=None):
    noms = noms or {dom: BP.NOMS_NBA.get(dom, (dom,)), ext: BP.NOMS_NBA.get(ext, (ext,))}
    return {'c': c, 'quand': quand, 'dom': dom, 'ext': ext, 'noms': noms, 'gagne_dom': gagne_dom}


def _serie(n=12, gagnes=9, ph=1.40, pa=3.10, depart=dt.datetime(2026, 12, 14, 0, 30, tzinfo=UTC)):
    """n matchs Boston (à domicile) - Miami, un soir sur deux : Boston en gagne `gagnes`."""
    E, RES = [], []
    for i in range(n):
        q = depart + dt.timedelta(days=2 * i)
        E.append((f'f{i}', _e('nba', q, 'Boston Celtics', 'Miami Heat', ph, pa)))
        RES.append(_r('N', q, 'BOS', 'MIA', i < gagnes))
    return E, RES


# ------------------------------------------------------------------------------------------------- noms d'équipes
def test_noms_prudents():
    eq = {'TEL': ('MACCABI RAPYD TEL AVIV',), 'HTA': ('HAPOEL IBI TEL AVIV',), 'ULK': ('FENERBAHCE TARFIN ISTANBUL',), 'IST': ('ANADOLU EFES ISTANBUL',),
          'MIL': ('ARMANI OLIMPIA MILAN',), 'RED': ('CRVENA ZVEZDA MERIDIANBET BELGRADE',), 'PAR': ('PARTIZAN MOZZART BET BELGRADE',),
          'PRS': ('PARIS BASKETBALL',), 'OLY': ('OLYMPIACOS PIRAEUS',), 'MUN': ('FC BAYERN MUNICH',), 'ZAL': ('ZALGIRIS KAUNAS',)}
    ok = {'Maccabi Tel Aviv': 'TEL', 'Maccabi Playtika Tel-Aviv BC': 'TEL', 'Hapoel Tel Aviv': 'HTA', 'Fenerbahce': 'ULK', 'Fenerbahçe Beko Istanbul': 'ULK',
          'Anadolu Efes SK': 'IST', 'Olimpia Milano': 'MIL', 'EA7 Emporio Armani Milan': 'MIL', 'Red Star Belgrade': 'RED', 'KK Crvena zvezda': 'RED',
          'Partizan Belgrade': 'PAR', 'Paris Basketball': 'PRS', 'Olympiakos BC': 'OLY', 'Bayern München': 'MUN', 'Žalgiris': 'ZAL'}
    for nom, code in ok.items():
        assert BP.code_de(nom, eq) == code, nom
    for nom in ('Tel Aviv', 'Istanbul', 'Belgrade', 'BC', '', None, 'AS Monaco', 'Real Madrid',
                'Hapoel Jerusalem',            # un seul mot commun, et pas tout le nom : rien
                'Zalgiris Vilnius Rytas'):     # idem
        assert BP.code_de(nom, eq) is None, nom
    # NBA : les 30 franchises par leur nom entier ; « Los Angeles » ou « New York » seuls ne désignent personne
    for code, noms in BP.NOMS_NBA.items():
        for n in noms:
            assert BP.code_de(n, BP.NOMS_NBA) == code, n
    assert len(BP.NOMS_NBA) == 30 and BP.code_de('Los Angeles', BP.NOMS_NBA) is None and BP.code_de('LA', BP.NOMS_NBA) is None
    assert BP.code_de('Knicks', BP.NOMS_NBA) == 'NY' and BP.code_de('New', BP.NOMS_NBA) is None
    # deux équipes de la même ville : le nom exact désigne la sienne, la ville seule ne désigne personne
    rome = {'BCR': ('ROMA BASKETBALL',), 'MRO': ('MAXIMA ROMA',), 'VIR': ('VIRTUS BOLOGNA',)}
    assert BP.code_de('Roma Basketball', rome) == 'BCR' and BP.code_de('Maxima Roma', rome) == 'MRO' and BP.code_de('Virtus Roma', rome) is None
    # les mêmes codes que les feuilles NBA du dépôt (basket/nba/etude_nba.NOMS_EQUIPES), lus sans importer le module
    s = (R / 'basket' / 'nba' / 'etude_nba.py').read_text(encoding='utf-8')
    officiel = ast.literal_eval(re.search(r'^NOMS_EQUIPES = (\{.*?\})\n', s, re.S | re.M).group(1))
    assert set(officiel.values()) == set(BP.NOMS_NBA)
    for nom, code in officiel.items():
        assert nom in BP.NOMS_NBA[code], nom


# ------------------------------------------------------------------------------------------------- résultats du dépôt
def test_resultats_lus_dans_un_dossier_isole(tmp_path):
    brut, nba = tmp_path / 'basket' / 'brut', tmp_path / 'basket' / 'nba' / 'brut'
    brut.mkdir(parents=True)
    nba.mkdir(parents=True)
    with gzip.open(brut / 'E2026.json.gz', 'wt', encoding='utf-8') as f:
        json.dump({'resultats': [
            {'date': 'Dec 15, 2026', 'time': '20:45', 'hometeam': 'REAL MADRID', 'homecode': 'MAD', 'homescore': '90', 'awayteam': 'ZALGIRIS KAUNAS',
             'awaycode': 'ZAL', 'awayscore': '84', 'played': 'true'},
            {'date': 'Dec 16, 2026', 'time': '20:00', 'hometeam': 'FC BARCELONA', 'homecode': 'BAR', 'homescore': '', 'awayteam': 'PARIS BASKETBALL',
             'awaycode': 'PRS', 'awayscore': '', 'played': 'false'},                                       # pas joué
            {'date': 'pas une date', 'time': '20:00', 'hometeam': 'A', 'homecode': 'A', 'homescore': '80', 'awayteam': 'B', 'awaycode': 'B',
             'awayscore': '70', 'played': 'true'}]}, f)
    with gzip.open(nba / 'NBA2026.json.gz', 'wt', encoding='utf-8') as f:
        json.dump({'saison': 2026, 'matchs': {'1': {'date': '2026-12-16T00:30Z', 'dom': 'BOS', 'ext': 'MIA', 'pd': 101, 'pe': 110},
                                              '2': {'date': '2026-12-16T03:00Z', 'dom': 'LAL', 'ext': 'DEN', 'pd': 0, 'pe': 0}}}, f)
    (brut / 'pbp_E2026.json.gz').write_bytes(b'illisible')                                                # un autre fichier : pas lu
    RES = BP.lire_resultats(str(brut))
    assert [(r['c'], r['dom'], r['ext'], r['gagne_dom']) for r in RES] == [('E', 'MAD', 'ZAL', True), ('N', 'BOS', 'MIA', False)]
    assert RES[0]['quand'] == dt.datetime(2026, 12, 15, 19, 45, tzinfo=UTC) and RES[0]['noms']['ZAL'] == ('ZALGIRIS KAUNAS',)
    assert RES[1]['quand'] == dt.datetime(2026, 12, 16, 0, 30, tzinfo=UTC) and RES[1]['noms']['BOS'] == ('Boston Celtics',)
    assert BP.lire_resultats(str(tmp_path / 'absent')) == []


def test_vraies_feuilles_copiees(tmp_path):
    """Les feuilles de la saison en cours, COPIÉES dans tmp_path : les noms usuels y retrouvent leur équipe."""
    brut, nba = tmp_path / 'basket' / 'brut', tmp_path / 'basket' / 'nba' / 'brut'
    brut.mkdir(parents=True)
    nba.mkdir(parents=True)
    for src, dst in ((R / 'basket' / 'brut' / 'E2026.json.gz', brut), (R / 'basket' / 'brut' / 'U2026.json.gz', brut),
                     (R / 'basket' / 'nba' / 'brut' / 'NBA2026.json.gz', nba)):
        shutil.copy(src, dst / src.name)
    RES = BP.lire_resultats(str(brut))
    assert {r['c'] for r in RES} == {'E', 'U', 'N'} and len(RES) > 300
    eq = {c: BP._equipes([r for r in RES if r['c'] == c]) for c in 'EUN'}
    assert len(eq['N']) == 30 and len(eq['E']) >= 18
    for nom, code in {'Maccabi Tel Aviv': 'TEL', 'Hapoel Tel Aviv': 'HTA', 'Olimpia Milano': 'MIL', 'Red Star Belgrade': 'RED', 'Fenerbahce Istanbul': 'ULK',
                      'Real Madrid': 'MAD', 'Barcelona': 'BAR', 'Paris Basketball': 'PRS', 'Zalgiris Kaunas': 'ZAL', 'Panathinaikos': 'PAN'}.items():
        assert BP.code_de(nom, eq['E']) == code, nom
    assert BP.code_de('Istanbul', eq['E']) is None and BP.code_de('Los Angeles Lakers', eq['N']) == 'LAL' and BP.code_de('LA Clippers', eq['N']) == 'LAC'


# ------------------------------------------------------------------------------------------------- rattachement
def test_prix_de_fin_fiable_seulement():
    q = dt.datetime(2026, 12, 16, 0, 30, tzinfo=UTC)
    assert BP.prix_de_fin(_e('nba', q, 'A', 'B', 1.40, 3.10)) == (1.40, 3.10)
    assert BP.prix_de_fin(_e('nba', q, 'A', 'B', 1.40, 3.10, avant=50)) is None          # dernier relevé trop loin du début
    assert BP.prix_de_fin(_e('nba', q, 'A', 'B', 1.91, 1.95)) == (1.91, 1.95)
    assert BP.prix_de_fin(_e('nba', q, 'A', 'B', 1.40, 1.50)) is None                    # somme des inverses trop haute : pas ce prix-là
    assert BP.prix_de_fin(_e('nba', q, 'A', 'B', 3.10, 3.40)) is None                    # … ou sous 1
    casse = _e('nba', q, 'A', 'B', 1.40, 3.10)
    casse['history'][-1]['home'] = 'x'
    assert BP.prix_de_fin(casse) is None and BP.prix_de_fin({'commence_time': _iso(q)}) is None and BP.prix_de_fin({}) is None
    assert BP.dernier_releve(_e('nba', q, 'A', 'B', 1.40, 3.10, avant=50)) == (1.40, 3.10)   # le prix du moment, lui, n'attend pas la fin
    assert BP.entrees([{'a': _e('nba', q, 'A', 'B', 2, 2), 'b': _e('wnba', q, 'A', 'B', 2, 2), 'c': 'x', 'd': {'comp': 'nba'}}, None, []])[0][0] == 'a'
    assert len(BP.entrees([{'a': _e('nba', q, 'A', 'B', 2, 2), 'b': _e('wnba', q, 'A', 'B', 2, 2), 'c': 'x', 'd': {'comp': 'nba'}}])) == 1


def test_rattachement_meme_paire_a_un_jour_pres_sinon_rien():
    q = dt.datetime(2026, 12, 16, 0, 30, tzinfo=UTC)
    j = dt.timedelta(days=1)
    RES = [_r('N', q, 'BOS', 'MIA', False), _r('N', q, 'NY', 'LAL', True), _r('N', q + 3 * j, 'DEN', 'PHX', True),
           _r('E', q, 'ULK', 'IST', True, {'ULK': ('FENERBAHCE TARFIN ISTANBUL',), 'IST': ('ANADOLU EFES ISTANBUL',)})]
    E = [('a', _e('nba', q, 'Boston Celtics', 'Miami Heat', 1.40, 3.10)),                      # rattaché : Miami gagne à 3,10
         ('b', _e('nba', q, 'Los Angeles Lakers', 'New York Knicks', 2.60, 1.52)),             # ordre inversé chez le fournisseur : la paire suffit
         ('c', _e('nba', q + j, 'Denver Nuggets', 'Phoenix Suns', 1.80, 2.05)),                # résultat à 2 jours : rien
         ('d', _e('nba', q, 'Boston Celtics', 'New York Knicks', 1.80, 2.05)),                 # pas la même paire : rien
         ('e', _e('nba', q, 'Chicago Bulls', 'Miami Heat', 1.80, 2.05)),                       # Chicago ne joue pas ce jour-là : nom non reconnu
         ('f', _e('nba', q, 'Boston Celtics', 'Miami Heat', 1.45, 2.90)),                      # doublon du même match : le résultat ne sert qu'une fois
         ('g', _e('nba', q, 'Boston Celtics', 'Miami Heat', 1.40, 3.10, avant=90)),            # prix de fin pas fiable : rien
         ('h', _e('euroleague', q - dt.timedelta(hours=5), 'Fenerbahce Istanbul', 'Anadolu Efes', 1.30, 3.70)),
         ('i', _e('eurocup', q, 'Fenerbahce Istanbul', 'Anadolu Efes', 1.30, 3.70)),           # autre compétition : aucun résultat
         ('k', _e('euroleague', q, 'Istanbul', 'Anadolu Efes', 1.30, 3.70))]                   # « Istanbul » : deux équipes, personne
    L, compte = BP.rattacher(E, RES)
    assert L == [(dt.date(2026, 12, 15), 'E', 'ULK', 'IST', 1.30, 3.70), (dt.date(2026, 12, 16), 'N', 'MIA', 'BOS', 3.10, 1.40),
                 (dt.date(2026, 12, 16), 'N', 'NY', 'LAL', 1.52, 2.60)] or \
        L == [(dt.date(2026, 12, 16), 'E', 'ULK', 'IST', 1.30, 3.70), (dt.date(2026, 12, 16), 'N', 'MIA', 'BOS', 3.10, 1.40),
              (dt.date(2026, 12, 16), 'N', 'NY', 'LAL', 1.52, 2.60)]
    assert compte['entrees'] == 10 and compte['fiables'] == 9 and dict(compte['rattaches']) == {'N': 2, 'E': 1}
    assert ('N', 'Chicago Bulls') in compte['inconnus'] and ('E', 'Istanbul') in compte['inconnus'] and ('N', 'Denver Nuggets') not in compte['inconnus']


def test_deux_soirs_de_suite_ne_se_confondent_pas():
    q = dt.datetime(2026, 12, 16, 0, 30, tzinfo=UTC)
    j = dt.timedelta(days=1)
    RES = [_r('N', q, 'BOS', 'MIA', True), _r('N', q + j, 'BOS', 'MIA', False)]
    E = [('a', _e('nba', q, 'Boston Celtics', 'Miami Heat', 1.40, 3.10)), ('b', _e('nba', q + j, 'Boston Celtics', 'Miami Heat', 1.60, 2.45))]
    L, _ = BP.rattacher(E, RES)
    assert L == [(dt.date(2026, 12, 16), 'N', 'BOS', 'MIA', 1.40, 3.10), (dt.date(2026, 12, 17), 'N', 'MIA', 'BOS', 2.45, 1.60)]
    # le second soir est relevé, mais son résultat n'est pas encore là : il n'est PAS collé au match de la veille
    L, _ = BP.rattacher(E[1:], RES[:1])
    assert L == []
    # un résultat à quelques heures (heure des feuilles approximative) reste rattaché
    L, _ = BP.rattacher(E[:1], [_r('N', q + dt.timedelta(hours=3), 'BOS', 'MIA', True)])
    assert len(L) == 1


# ------------------------------------------------------------------------------------------------- bilans
def test_bilans_memes_tranches_et_meme_case_que_le_tennis():
    assert BP.BC is BC and BC.NOMS_TRANCHES == ('1,01–1,25', '1,25–1,50', '1,50–1,80', '1,80–2,20', '2,20–3,00', '3,00–5,00', '5,00+')
    E, RES = _serie(12, 9)
    L, _ = BP.rattacher(E, RES)
    B = BP.calculer(L)
    p = (1 / 1.40) / (1 / 1.40 + 1 / 3.10)
    bos, mia = B['N']['BOS'], B['N']['MIA']
    assert bos['tranches'] == [['1,25–1,50', 12, 9, 75.0, round(100 * p, 1)]] and bos['favori'] == [12, 9, 75.0, round(100 * p, 1)] and bos['outsider'] is None
    assert mia['tranches'] == [['3,00–5,00', 12, 3, 25.0, round(100 * (1 - p), 1)]] and mia['outsider'][:2] == [12, 3] and mia['favori'] is None
    assert bos['n'] == 12 and bos['depuis'] == '2026-12-14' and bos['jusqu'] == '2027-01-05'
    assert bos['tranches'][0][1:] == BC._case([(1, p)] * 9 + [(0, p)] * 3)                    # la case du tennis, à l'identique
    # sous 10 matchs : aucune case, donc aucune équipe écrite — la carte reste éteinte
    E, RES = _serie(9, 7)
    assert BP.calculer(BP.rattacher(E, RES)[0]) == {}
    # 9 matchs dans une tranche + 3 dans une autre : aucune tranche, mais le bilan en favori (12) est écrit
    E, RES = _serie(9, 7)
    E2, RES2 = _serie(3, 1, ph=1.60, pa=2.45, depart=dt.datetime(2027, 2, 1, 0, 30, tzinfo=UTC))
    B = BP.calculer(BP.rattacher(E + [(f'x{i}', e) for i, (_, e) in enumerate(E2)], RES + RES2)[0])
    assert B['N']['BOS']['tranches'] == [] and B['N']['BOS']['favori'][:2] == [12, 8]


def test_prix_du_moment_la_tranche_jamais_le_prix():
    E, RES = _serie(12, 9)
    maintenant = dt.datetime(2027, 1, 6, 12, 0, tzinfo=UTC)
    futur = [('v1', _e('nba', maintenant + dt.timedelta(hours=12), 'Miami Heat', 'Boston Celtics', 3.40, 1.33, avant=300)),   # dans 12 h
             ('v2', _e('nba', maintenant + dt.timedelta(hours=36), 'Boston Celtics', 'Miami Heat', 1.90, 1.92, avant=300)),   # et le lendemain
             ('v3', _e('nba', maintenant + dt.timedelta(hours=100), 'Boston Celtics', 'Miami Heat', 1.40, 3.10, avant=300)),  # trop loin
             ('v4', _e('nba', maintenant + dt.timedelta(hours=10), 'Seattle Sonics', 'Miami Heat', 1.40, 3.10, avant=300)),   # équipe inconnue
             ('v5', _e('nba', maintenant - dt.timedelta(hours=100), 'Boston Celtics', 'Miami Heat', 1.40, 3.10))]               # fini depuis trop longtemps
    doc, compte = BP.construire([dict(E), dict(futur)], RES, maintenant)
    d1, d2 = (maintenant + dt.timedelta(hours=12)).strftime('%Y-%m-%dT%H:%MZ'), (maintenant + dt.timedelta(hours=36)).strftime('%Y-%m-%dT%H:%MZ')
    dernier = '2027-01-05T00:30Z'                                                              # le 12e match de la série, commencé il y a 35 h 30 : gardé, figé
    assert doc['actuel'] == {'N|BOS|MIA': sorted([[dernier, '1,25–1,50', '3,00–5,00'], [d1, '1,25–1,50', '3,00–5,00'], [d2, '1,80–2,20', '1,80–2,20']]),
                             'N|MIA|BOS': sorted([[dernier, '3,00–5,00', '1,25–1,50'], [d1, '3,00–5,00', '1,25–1,50'], [d2, '1,80–2,20', '1,80–2,20']])}
    assert doc['n'] == {'E': 0, 'N': 12, 'U': 0} and doc['paquet'] == 1042 and doc['min_case'] == 10 and doc['fiable'] == 30
    assert doc['tranches'] == list(BC.NOMS_TRANCHES) and doc['maj'] == '2027-01-06T12:00Z'
    # la partie libre : oui ou non, et les noms des tranches écrites — ni bilan, ni tranche du moment
    assert doc['libre'] == {'pret': {'N|BOS|MIA': sorted([[dernier, 1], [d1, 1], [d2, 0]]), 'N|MIA|BOS': sorted([[dernier, 1], [d1, 1], [d2, 0]])},
                            'cases': {'N:BOS': ['1,25–1,50'], 'N:MIA': ['3,00–5,00']}}
    # aucun prix dans le fichier : seulement des tranches, des nombres de matchs et des %
    t = json.dumps(doc, ensure_ascii=False)
    for prix in ('1.4', '3.1', '1.33', '3.4', '1.92', '9.9', 'history', 'un_book'):
        assert prix not in t, prix
    for motif in INTERDITS:
        assert not re.search(motif, t), motif


# ------------------------------------------------------------------------------------------------- script entier
class CF:
    def __init__(self, o=None): self.o = dict(o or {})
    def get(self, k): return self.o.get(k)
    def put(self, k, v): self.o[k] = v
    def list(self, prefixe): return [(k, len(v)) for k, v in sorted(self.o.items()) if k.startswith(prefixe)]


def _depot(tmp_path, RES):
    brut, nba = tmp_path / 'basket' / 'brut', tmp_path / 'basket' / 'nba' / 'brut'
    brut.mkdir(parents=True)
    nba.mkdir(parents=True)
    with gzip.open(nba / 'NBA2026.json.gz', 'wt', encoding='utf-8') as f:
        json.dump({'matchs': {str(i): {'date': r['quand'].strftime('%Y-%m-%dT%H:%MZ'), 'dom': r['dom'], 'ext': r['ext'],
                                       'pd': 110 if r['gagne_dom'] else 100, 'pe': 100 if r['gagne_dom'] else 110} for i, r in enumerate(RES)}}, f)
    return brut


def test_script_coffre_journal_sans_prix(tmp_path, capsys):
    E, RES = _serie(12, 9)
    E.append(('z', _e('nba', dt.datetime(2026, 12, 14, 0, 30, tzinfo=UTC), 'Seattle Sonics', 'Miami Heat', 1.40, 3.10)))
    brut = _depot(tmp_path, RES)
    cf = CF({'prive/basket/cotes/2026-12.json': json.dumps(dict(e for e in E if e[1]['commence_time'] < '2027')).encode(),
             'prive/basket/cotes/2027-01.json': json.dumps(dict(e for e in E if e[1]['commence_time'] >= '2027')).encode(),
             'prive/basket/cotes/config.json': b'{"book":"x"}', 'prive/basket/cotes/debuts.json': b'{"debuts":[]}',
             'prive/basket/cotes/2027-02.json': b'pas du json'})
    avant = sorted(cf.o)
    assert BP.main([str(brut)], maintenant=dt.datetime(2027, 1, 6, 12, 0, tzinfo=UTC), cf=cf) == 0
    assert sorted(cf.o) == sorted(avant + [BP.CLE_SORTIE]) and BP.CLE_SORTIE == 'prive/site/bilan_cotes/basket.json'
    doc = json.loads(cf.o[BP.CLE_SORTIE])
    assert doc['equipes']['N']['BOS']['tranches'][0][:3] == ['1,25–1,50', 12, 9] and doc['n']['N'] == 12
    sortie = capsys.readouterr().out
    assert '13 matchs relevés, 13 prix de fin fiables' in sortie and '12 rattachés (NBA 12, EuroLeague 0, EuroCup 0)' in sortie
    assert '2 équipes avec au moins une case, 2 tranches écrites' in sortie and 'Seattle Sonics' in sortie
    assert not re.search(r'\d[.,]\d', sortie)                                                  # aucun prix, aucune tranche dans le journal
    for motif in INTERDITS:
        assert not re.search(motif, sortie), motif
    # sans coffre : un avertissement, rien d'écrit ; en local : relevés d'un dossier, sortie dans un fichier (hors dépôt)
    local = tmp_path / 'releves'
    local.mkdir()
    (local / '2026-12.json').write_text(json.dumps(dict(E)), encoding='utf-8')
    (local / 'config.json').write_text('{}', encoding='utf-8')
    f = tmp_path / 'sortie.json'
    assert BP.main([str(brut), '--local', str(local), '--sortie', str(f)], maintenant=dt.datetime(2027, 1, 6, 12, 0, tzinfo=UTC)) == 0
    assert json.loads(f.read_text(encoding='utf-8'))['equipes'] == doc['equipes']
    assert BP.lire_coffre(CF()) == [] and BP.lire_local(str(tmp_path / 'absent')) == []


def test_regle_ecrite_et_vocabulaire():
    assert 'RÈGLE ÉCRITE AVANT LE CODE' in SRC and 'jamais un conseil' in SRC and "CLE_SORTIE = 'prive/site/bilan_cotes/basket.json'" in SRC
    assert BP.PAQUET == 1042 and BP.JOURS_MAX == 1 and BP.PREFIXE == 'prive/basket/cotes/' and BP.COMPS == {'nba': 'N', 'euroleague': 'E', 'eurocup': 'U'}
    for motif in (r'(?i)pinnacle', r'(?i)march[ée]s?(?![\wÀ-ÿ])', r'(?i)(?<![\w.])value(?!\w)', r'(?i)bookmaker', r'(?i)oddspapi', r'(?i)\bodds\b'):
        assert not re.search(motif, SRC), motif
    assert not re.search(r'^\s*(?:import|from)\s+(?:yaml|PIL|sklearn|scipy|numpy)', SRC, re.M)   # bibliothèque standard seulement
    assert 'journal_changements' not in SRC and (R / 'algo' / 'tableau_journal.json').read_text(encoding='utf-8').strip() == '{}'


# ------------------------------------------------------------------------------------------------- branchements
def test_workflow_sous_discret():
    assert 'python scripts/discret.py -- python basket/bilan_prix_basket.py basket/brut' in FLUX
    assert not re.search(r'^\s*run:.*(?<!discret\.py -- python )basket/bilan_prix_basket\.py', FLUX, re.M)     # jamais sans discret
    pas = FLUX[FLUX.index('- name: Bilan des équipes face à leurs prix'):]
    assert 'continue-on-error: true' in pas and 'RAPIDAPI_KEY' not in pas and 'secrets.R2_ACCESS_KEY_ID' in pas
    motifs = [l_.strip() for l_ in FLUX[FLUX.index('sparse-checkout: |'):FLUX.index('sparse-checkout-cone-mode')].splitlines()[1:]]
    for f in ('/scripts/discret.py', '/scripts/bilan_cotes.py', '/scripts/cotes_basket.py', '/scripts/r2_io.py', '/basket/bilan_prix_basket.py',
              '/simulateur/telegram_envoi.py'):
        assert f in motifs, f
    present = lambda chemin: any(fnmatch.fnmatchcase(chemin, m) for m in motifs)   # noqa: E731
    for f in ('/basket/brut/E2026.json.gz', '/basket/brut/U2026.json.gz', '/basket/nba/brut/NBA2026.json.gz', '/basket/brut/E2027.json.gz',
              '/basket/brut/U2031.json.gz', '/basket/nba/brut/NBA2040.json.gz'):
        assert present(f), f
    for f in ('/basket/brut/pbp_E2026.json.gz', '/basket/brut/E2025.json.gz', '/basket/nba/brut/a_venir.json'):
        assert not present(f), f
    # le script n'importe rien d'autre du dépôt que ce que le workflow rapatrie
    assert set(re.findall(r'^import (\w+) as \w+  # noqa: E402', SRC, re.M)) == {'bilan_cotes', 'cotes_basket'}
    for ligne in FLUX.splitlines():
        m = re.match(r'\s*(?:- )?name:\s*(.+)$', ligne)
        assert not m or ': ' not in m.group(1), ligne


def test_worker_acces_plus_seulement():
    assert "export const BILAN_BASKET = '/bc/basket.json';" in WORKER and "depuisR2(env, 'prive/site/bilan_cotes/basket.json')" in WORKER
    assert "if (chemin === BILAN_BASKET) return bilanBasket(req, env);" in WORKER
    i = WORKER.index('export async function bilanBasket(req, env) {')
    f = WORKER[i:WORKER.index('\n}\n', i)]
    assert "if (!(await accesPlus(req, env))) return new Response(req.method === 'HEAD' ? null : await appelBasket(env), { status: 403, headers: h });" in f
    assert "'Cache-Control': 'private, no-store'" in f
    # le tennis n'est pas touché (tests/test_prix_direct_1037.py lit ces deux lignes)
    assert '(?:[a-z0-9]|actuel|circuit|direct)\\.json$/' in WORKER
    assert "if (!(await accesPlus(req, env))) return new Response('{\"plus\":false}', { status: 403" in WORKER
    assert (R / 'workers' / 'algo' / 'test_bilan_prix_basket_1042.mjs').exists()
    assert 'site/algo/bilan' not in WORKER                                                     # jamais dans le dossier public


# ------------------------------------------------------------------------------------------------- la page
def _bloc_page():
    i = PAGE.index('// 1042 (16/12/2026, Lucas : « la même carte pour le basket »')
    return PAGE[i:PAGE.index('const LEADERS874', i)]


def test_page_branchement_et_vocabulaire():
    b = _bloc_page()
    assert "${fini ? '' : bonASavoir(m, dir)}${cartePrix1042(m, p)}${carteProfil889(m)}" in PAGE
    assert "fetch('/bc/basket.json', {credentials: 'same-origin', cache: 'no-store'})" in b and PAGE.count("'/bc/basket.json'") == 1
    assert 'Leur passé à ce prix' in b and 'Their record at this price' in b and 'Peu de matchs : rien de conclu' in b and 'Pas d’écart net' in b
    assert 'Information, pas un conseil ; le % de l’algo n’en dépend pas.' in b and '🔒' in b and 'if (n < 30)' in b and 'Math.abs(z) < 2' in b
    assert "'co' + 'te'" in b and "'co' + 'té'" in b and '<section class="carte bp">' in b       # le mot coupé, comme au tennis ; pas de 📸
    assert BP.BC.NOMS_TRANCHES == tuple(json.loads(re.search(r"BP_NOMS = (\[.*?\]);", b).group(1).replace("'", '"')))
    assert list(BC.TRANCHES) == json.loads(re.search(r'BP_BORNES = (\[.*?\]),', b).group(1))
    css = PAGE[PAGE.index('/* 1042 : la carte « Leur passé à ce prix »'):PAGE.index('</style>', PAGE.index('/* 1042 : la carte'))]
    for txt in (b, css):
        for motif in INTERDITS + (r'(?i)\bodds\b', r'(?i)\bbet(?:s|ting)?\b'):
            assert not re.search(motif, txt), motif
    # thème clair comme sombre : aucune couleur écrite en dur, seulement les variables du thème
    assert not re.search(r'#[0-9a-fA-F]{3,8}\b', css) and not re.search(r'rgba?\((?!var\(--wv\))', css) and css.count('var(--') >= 12
    # sous les bouchons node : rien au chargement ne touche à la page (document, fetch, matchMedia, addEventListener)
    hors_fonctions = re.sub(r'(?ms)^function .*?^}\n', '', b)
    for x in ('document.', 'fetch(', 'matchMedia', 'addEventListener', 'localStorage', 'window.'):
        assert x not in hors_fonctions, x


def test_page_carte_sous_node(tmp_path):
    stubs = """
const EN = false, tx = (a, b) => EN ? b : a;
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const nq = x => x, fin = h => h, dec = (v, d = 1) => Number(v).toFixed(d).replace('.', ',');
const APPELS = []; let REPONSE = null;
globalThis.fetch = async (u, o) => { APPELS.push([u, o && o.credentials, o && o.cache]); return REPONSE; };
"""
    script = """
const T = '2099-01-10T00:30Z', eq = (c, n) => ({code: c, nom: n});
const M = (dom, ext, p, debut = T) => ({comp: 'N', debut, dom: eq(dom, dom + ' nom'), ext: eq(ext, ext + ' nom'), p});
const PLUS = {equipes: {N: {
    BOS: {tranches: [['1,25–1,50', 40, 34, 85, 70]], favori: [40, 34, 85, 70], outsider: null},
    MIA: {tranches: [['3,00–5,00', 12, 3, 25, 30]]},
    NY: {tranches: [['1,80–2,20', 35, 18, 51.4, 50]]},
    LAL: {tranches: [['1,25–1,50', 40, 20, 50, 70]]},
    DEN: {tranches: [], favori: [14, 9, 64.3, 60]}}},
  actuel: {'N|BOS|MIA': [['2099-01-09T00:30Z', '5,00+', '1,01–1,25'], [T, '1,25–1,50', '3,00–5,00']]}};
const LIBRE = {plus: false, pret: {'N|BOS|MIA': [[T, 1]], 'N|NY|LAL': [[T, 0]]}, cases: {'N:NY': ['1,80–2,20']}};
(async () => {
  const o = {};
  // pas encore chargé : un emplacement, et une seule demande
  REPONSE = {status: 200, ok: true, json: async () => PLUS};
  o.attente = cartePrix1042(M('BOS', 'MIA', 71), 71); cartePrix1042(M('BOS', 'MIA', 71), 71);
  await BP1042.att;
  o.appels = APPELS.slice();
  o.moment = cartePrix1042(M('BOS', 'MIA', 71), 71);                 // tranche du prix du moment
  o.juste = cartePrix1042(M('NY', 'LAL', 52), 52);                   // pas de relevé : tranche du prix juste de l'algo
  o.moins = cartePrix1042(M('LAL', 'DEN', 75), 75);
  o.rien = cartePrix1042(M('DEN', 'PHX', 60), 60);                   // aucune case dans la tranche : pas de carte
  o.loin = cartePrix1042(M('BOS', 'MIA', null, '2099-01-12T00:30Z'), null);   // relevé d'un autre soir, pas de % : rien
  o.sansP = cartePrix1042(M('NY', 'LAL', undefined));
  o.verdicts = [[['t', 29, 29, 100, 50]], [['t', 30, 21, 70, 50]], [['t', 30, 20, 66.7, 50]], [['t', 30, 9, 30, 50]]].map(x => bpVerdict(x[0]));
  o.tranches = [1.01, 1.249, 1.25, 1.79, 2.2, 4.99, 5, 12].map(bpTranche);
  // sans accès Plus : 403 et la partie libre → la ligne d'appel, seulement là où la carte existe
  REPONSE = {status: 403, ok: false, json: async () => LIBRE};
  BP1042.att = null; BP1042.d = null; await chargerBP1042();
  o.plus = BP1042.d.plus;
  o.appel = cartePrix1042(M('BOS', 'MIA', 71), 71);
  o.appelNon = cartePrix1042(M('NY', 'LAL', 52), 52);                // relevé connu, rien à montrer : pas de ligne
  o.appelJuste = cartePrix1042(M('NY', 'DEN', 52), 52);              // pas de relevé : d'après la tranche du prix juste
  o.appelRien = cartePrix1042(M('DEN', 'PHX', 60), 60);
  // réseau en panne ou fichier absent : rien, sans erreur
  REPONSE = {status: 404, ok: false, json: async () => ({})};
  BP1042.att = null; BP1042.d = null; await chargerBP1042();
  o.absent = cartePrix1042(M('BOS', 'MIA', 71), 71);
  globalThis.fetch = async () => { throw new Error('réseau'); };
  BP1042.att = null; BP1042.d = null; await chargerBP1042();
  o.panne = cartePrix1042(M('BOS', 'MIA', 71), 71);
  console.log(JSON.stringify(o));
})();
"""
    f = tmp_path / 't.js'
    f.write_text(stubs + _bloc_page() + script, encoding='utf-8')
    o = json.loads(subprocess.run(['node', str(f)], capture_output=True, text=True, check=True).stdout)
    assert o['attente'].startswith('<div data-bp1042="{') and 'BOS' in o['attente']
    assert o['appels'] == [['/bc/basket.json', 'same-origin', 'no-store']]                     # deux cartes en attente, une seule demande
    m = o['moment']
    assert m.startswith('<section class="carte bp">') and '🏷️ Leur passé à ce prix' in m and '<small>prix du moment</small>' in m
    assert 'BOS nom<span>coté 1,25–1,50</span>' in m and 'MIA nom<span>coté 3,00–5,00</span>' in m      # le relevé du bon soir, pas celui de la veille
    assert 'width:85%' in m and 'left:calc(70% - 1px)' in m and 'Gagnés <b>85 %</b> · 34 sur 40' in m and 'Annoncé <b>70 %</b>' in m
    assert '<span class="bp-v p">▲ Gagne plus souvent que son prix ne l’annonçait</span>' in m                # 40 matchs, z = 2,07
    assert '<span class="bp-v g">Peu de matchs : rien de conclu</span>' in m and 'width:25%' in m           # Miami : 12 matchs
    assert 'Toutes tranches : en favori 34 sur 40 (annoncé 70 %).' in m
    assert 'Information, pas un conseil ; le % de l’algo n’en dépend pas.' in m and 'bp-b a' in m and 'bp-b b' in m
    j = o['juste']
    assert '<small>tranche du prix juste de l’algo</small>' in j and 'NY nom<span>coté 1,80–2,20</span>' in j and '= Pas d’écart net' in j
    assert 'LAL nom<span>coté 1,80–2,20</span>' in j and 'Pas encore 10 matchs terminés dans cette tranche.' in j
    assert '▼ Gagne moins souvent que son prix ne l’annonçait' in o['moins'] and 'bp-v m' in o['moins']
    assert o['rien'] == '' and o['loin'] == '' and o['sansP'] == ''
    assert [v[0] for v in o['verdicts']] == ['g', 'p', 'g', 'm'] and o['verdicts'][0][1] == 'Peu de matchs : rien de conclu'
    assert o['tranches'] == ['1,01–1,25', '1,01–1,25', '1,25–1,50', '1,50–1,80', '2,20–3,00', '3,00–5,00', '5,00+', '5,00+']
    assert o['tranches'] == [BC.NOMS_TRANCHES[BC.tranche(c)] for c in (1.01, 1.249, 1.25, 1.79, 2.2, 4.99, 5, 12)]   # comme le script
    a = o['appel']
    assert o['plus'] is False and a.startswith('<p class="bp-appel">🔒 Plus : ') and 'href="/#plus"' in a and '85' not in a and 'section' not in a
    assert o['appelNon'] == '' and o['appelJuste'].startswith('<p class="bp-appel">🔒') and o['appelRien'] == ''
    assert o['absent'] == '' and o['panne'] == ''
    for txt in (m, j, o['moins'], a):
        for motif in INTERDITS[1:]:
            assert not re.search(motif, txt), motif
