"""1051 (16/12/2026, Lucas : « pousse la même chose pour le basket ») — la courbe du prix de chaque équipe de basket en
direct, comme au tennis (1037, 1041, 1048, 1049, 1050). Règles : scripts/cotes_basket.py (mode suivi : plus de points,
au moindre coût, sous garde-fou de quota) et basket/prix_direct_basket.py (les courbes par match du site ; fichier Plus
et fichier public des seuls matchs offerts). Worker : /bc/basket_direct.json (Plus), /bc/basket_mdj.json (tous).
Pages : algo/basket.html (fiche, liste) et algo/index.html (tuile « Offerts aujourd'hui »).
Aucun réseau ; tout est isolé dans tmp_path : aucun fichier du dépôt n'est écrit."""
import datetime as dt
import fnmatch
import gzip
import json
import pathlib
import re
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
sys.path.insert(0, str(R / 'scripts'))
import bilan_prix_basket as BP  # noqa: E402
import cotes_basket as C  # noqa: E402
import prix_direct_basket as PB  # noqa: E402

UTC = dt.timezone.utc
SRC = (R / 'basket' / 'prix_direct_basket.py').read_text(encoding='utf-8')
SRC_C = (R / 'scripts' / 'cotes_basket.py').read_text(encoding='utf-8')
PAGE = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')
ACCUEIL = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
WORKER = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
FLUX = (R / '.github' / 'workflows' / 'basket_cotes.yml').read_text(encoding='utf-8')
INTERDITS = (r'(?i)(?<![\wÀ-ÿ])cotes?(?![\wÀ-ÿ])', r'(?i)(?<![\wÀ-ÿ])march[ée]s?(?![\wÀ-ÿ])', r'(?i)pinnacle', r'(?i)(?<![\wÀ-ÿ.])value(?![\wÀ-ÿ])',
             r'(?i)bookmakers?', r'(?i)(?<![\wÀ-ÿ])pari(?:s|er|ez)?(?![\wÀ-ÿ])', r'(?i)(?<![\wÀ-ÿ])mises?(?![\wÀ-ÿ])', r'(?i)oddspapi',
             r'(?i)\bodds\b', r'(?i)\bbet(?:s|ting)?\b')
N = dt.datetime(2026, 12, 16, 14, 12, tzinfo=UTC)                   # « maintenant »


def _iso(q):
    return q.strftime('%Y-%m-%dT%H:%M:%SZ')


# ================================================================================================= 1. le mode suivi
class CF:
    def __init__(self, o=None): self.o = dict(o or {})
    def get(self, k): return self.o.get(k)
    def put(self, k, v, **_): self.o[k] = v
    def list(self, prefixe): return [(k, 1) for k in sorted(self.o) if k.startswith(prefixe)]


CFG = {'book': C.BOOK, 'tournois': {'nba': 132, 'euroleague': 138, 'eurocup': 141}, 'marche': {'id': 201, 'home': 2011, 'away': 2012}}


def _fx(fid, tid, debut, ph, pa, home='Boston Celtics', away='Miami Heat'):
    o = {'a': {'marketId': 201, 'outcomeId': 2011, 'bookmakerOutcomeId': 'home', 'price': ph},
         'b': {'marketId': 201, 'outcomeId': 2012, 'bookmakerOutcomeId': 'away', 'price': pa}}
    return {'fixtureId': fid, 'startTime': int(debut.timestamp()), 'tournament': {'tournamentId': tid},
            'participants': {'participant1Name': home, 'participant2Name': away}, 'odds': {C.BOOK: o}}


def _coffre(debuts, quota=None):
    o = {C.CLE_CONFIG: json.dumps(CFG).encode(),
         C.CLE_DEBUTS: json.dumps({'fixtures': {f: {'t': _iso(t), 'comp': c} for f, (t, c) in debuts.items()}}).encode()}
    if quota is not None:
        o[C.CLE_QUOTA] = json.dumps(quota).encode()
    return CF(o)


def _api(FX, vus, restes=None):
    def api(chemin, p):
        vus.append(dict(p, chemin=chemin))
        if restes is not None:
            restes['r'] = restes['suite'].pop(0)
        return [f for f in FX if str(f['tournament']['tournamentId']) == str(p.get('tournamentId'))], 200
    return api


def test_suivi_seulement_les_competitions_des_24_h():
    h = lambda n: N + dt.timedelta(hours=n)   # noqa: E731
    D = {'fixtures': {'a': {'t': _iso(h(3)), 'comp': 'nba'}, 'b': {'t': _iso(h(23.9)), 'comp': 'eurocup'}, 'c': {'t': _iso(h(24.1)), 'comp': 'euroleague'},
                      'd': {'t': _iso(h(-1)), 'comp': 'euroleague'}, 'e': {'t': 'illisible', 'comp': 'euroleague'}}}
    assert C.competitions_proches(D, N) == ['nba', 'eurocup']                # ordre fixe ; ni commencé, ni au-delà de 24 h
    assert C.competitions_proches({}, N) == [] and C.competitions_proches(None, N) == [] and C.SUIVI_H == 24
    FX = [_fx('f1', 132, h(3), 1.40, 3.10), _fx('f2', 132, h(30), 1.90, 1.95), _fx('f9', 138, h(40), 2.0, 1.85)]
    cf, vus, lignes = _coffre({'f1': (h(3), 'nba'), 'f9': (h(40), 'euroleague')}), [], []
    assert C.suivi(cf, _api(FX, vus), N, journal=lignes.append) == 'ok'
    assert [v['tournamentId'] for v in vus] == [132] and vus[0]['chemin'] == '/fixtures/odds/main'     # UNE requête : la NBA seule
    M = json.loads(cf.o[C.PREFIXE + '2026-12.json'])
    assert M['f1']['history'] == [{'t': _iso(N), 'home': 1.4, 'away': 3.1}] and M['f2']['history'][0]['home'] == 1.9   # tous les matchs de la compétition
    assert 'f9' not in M
    # un second passage ajoute un point, comme le programme ; les débuts déjà connus (autre compétition) sont gardés
    t2 = N + dt.timedelta(hours=2)
    FX[0] = _fx('f1', 132, h(9), 1.36, 3.30)                                 # match décalé : l'heure de début suit
    assert C.suivi(cf, _api(FX, vus), t2, journal=lignes.append) == 'ok'
    M = json.loads(cf.o[C.PREFIXE + '2026-12.json'])
    assert [p['home'] for p in M['f1']['history']] == [1.4, 1.36] and M['f1']['history'][-1]['t'] == _iso(t2)
    D2 = json.loads(cf.o[C.CLE_DEBUTS])['fixtures']
    assert D2['f9'] == {'t': _iso(h(40)), 'comp': 'euroleague'} and D2['f1']['t'] == _iso(h(9))
    # journal public : des nombres et des noms de compétitions, jamais une équipe ni un prix
    txt = '\n'.join(lignes)
    assert 'Boston' not in txt and 'Miami' not in txt and '1.4' not in txt and '3.1' not in txt and 'nba' in txt


def test_suivi_rien_dans_les_24_h_ou_sans_config_zero_requete():
    def api(*_): raise AssertionError('aucune requête')
    assert C.suivi(CF(), api, N, journal=lambda *_: None) == 'sans_config'
    cf = _coffre({'f1': (N + dt.timedelta(hours=30), 'nba'), 'f2': (N - dt.timedelta(hours=2), 'eurocup')})
    avant = dict(cf.o)
    assert C.suivi(cf, api, N, journal=lambda *_: None) == 'rien' and cf.o == avant
    cfg = dict(CFG, tournois={'nba': 132})                                    # compétition proche mais absente de la config : rien
    cf = _coffre({'f1': (N + dt.timedelta(hours=3), 'eurocup')})
    cf.o[C.CLE_CONFIG] = json.dumps(cfg).encode()
    assert C.suivi(cf, api, N, journal=lambda *_: None) == 'rien'


def test_suivi_garde_fou_de_quota():
    h3 = N + dt.timedelta(hours=3)
    deb = {'f1': (h3, 'nba'), 'f2': (h3, 'euroleague'), 'f3': (h3, 'eurocup')}
    FX = [_fx('f1', 132, h3, 1.4, 3.1), _fx('f2', 138, h3, 1.5, 2.7), _fx('f3', 141, h3, 1.6, 2.4)]
    assert C.RESERVE_DEFAUT == 1500 and C.reserve({}) == 1500 and C.reserve({'COTES_BASKET_RESERVE': '900'}) == 900
    assert C.reserve({'COTES_BASKET_RESERVE': ''}) == 1500 and C.reserve({'COTES_BASKET_RESERVE': 'abc'}) == 1500 and C.reserve({'COTES_BASKET_RESERVE': '-5'}) == 1500
    # 1. le dernier quota connu est déjà sous la réserve : AUCUNE requête, rien d'écrit
    def interdit(*_): raise AssertionError('aucune requête sous la réserve')
    cf = _coffre(deb, {'remaining': 1499, 'reset_s': 86400 * 10, 'le': _iso(N - dt.timedelta(hours=4))})
    avant, lignes = dict(cf.o), []
    assert C.suivi(cf, interdit, N, journal=lignes.append, environ={}) == 'reserve' and cf.o == avant
    assert lignes[-1].startswith('::warning::') and '1499' in lignes[-1] and '1500' in lignes[-1]
    # … la réserve se règle : à 1 000, le même quota laisse passer
    vus = []
    assert C.suivi(cf, _api(FX, vus), N, journal=lambda *_: None, environ={'COTES_BASKET_RESERVE': '1000'}) == 'ok' and len(vus) == 3
    # 2. le quota passe sous la réserve en cours de route (lu dans les en-têtes après chaque réponse) : arrêt net
    cf, vus, restes = _coffre(deb, {'remaining': 1502, 'reset_s': 86400, 'le': _iso(N - dt.timedelta(hours=1))}), [], {'suite': [1501, 1499, 1498]}
    assert C.suivi(cf, _api(FX, vus, restes), N, journal=lignes.append, quota=lambda: restes['r'], environ={}) == 'ok'
    assert [v['tournamentId'] for v in vus] == [132, 138]                     # la 3e compétition n'est pas demandée
    M = json.loads(cf.o[C.PREFIXE + '2026-12.json'])
    assert set(M) == {'f1', 'f2'} and 'arrêt après 2 compétition(s)' in lignes[-2]      # ce qui a été payé est rangé
    # 3. quota inconnu (jamais lu) : le suivi passe, et s'arrête dès qu'une réponse le dit trop bas
    cf, vus, restes = _coffre(deb), [], {'suite': [800, 799, 798]}
    assert C.suivi(cf, _api(FX, vus, restes), N, journal=lambda *_: None, quota=lambda: restes['r'], environ={}) == 'ok' and len(vus) == 1
    # 4. un relevé d'avant le renouvellement du quota, ou trop vieux sans heure de renouvellement, n'est plus cru
    assert C.quota_garde(_coffre(deb, {'remaining': 12, 'reset_s': 3600, 'le': _iso(N - dt.timedelta(hours=2))}), N) is None
    assert C.quota_garde(_coffre(deb, {'remaining': 12, 'reset_s': 3600 * 3, 'le': _iso(N - dt.timedelta(hours=2))}), N) == 12
    assert C.quota_garde(_coffre(deb, {'remaining': 12, 'le': _iso(N - dt.timedelta(hours=13))}), N) is None
    assert C.quota_garde(_coffre(deb, {'remaining': 12, 'le': _iso(N - dt.timedelta(hours=11))}), N) == 12
    assert C.quota_garde(_coffre(deb, {'remaining': '12', 'le': _iso(N)}), N) is None and C.quota_garde(_coffre(deb), N) is None
    # 5. après chaque mode, le quota lu dans les en-têtes est rangé au coffre
    cf = CF()
    assert C.garder_quota(cf, {'remaining': 2771, 'limit': 20000, 'reset_s': 1296000, 'brut': {'x': 'y'}}, N) is True
    assert json.loads(cf.o[C.CLE_QUOTA]) == {'remaining': 2771, 'limit': 20000, 'reset_s': 1296000, 'le': _iso(N)}
    assert C.garder_quota(CF(), {}, N) is False and C.garder_quota(CF(), None, N) is False
    assert C.CLE_QUOTA == 'prive/basket/cotes/quota.json'


def test_suivi_branche_dans_le_script():
    # 1072 (18/12/2026) : l'appel du suivi reçoit en plus la garde du quota commun (garde=garde, scripts/quota_oddspapi.py)
    assert "if mode == 'suivi':" in SRC_C and "suivi(cf, api, maintenant, quota=lambda: (ov.QUOTA or {}).get('remaining'), garde=garde)" in SRC_C
    assert 'garder_quota(cf, q, maintenant)' in SRC_C
    assert "1051 (16/12/2026, Lucas : « pousse la même chose pour le basket »)" in SRC_C
    assert 'COÛT ESTIMÉ' in SRC_C and 'environ 200 par mois' in SRC_C and 'COTES_BASKET_RESERVE' in SRC_C
    i = SRC_C.index('def suivi(')
    f = SRC_C[i:SRC_C.index('\ndef avant(', i)]
    assert f.count('demander(') == 1 and 'avec_debuts=True' in f           # la même requête et le même rangement que le programme


# ================================================================================================= 2. les courbes
def _e(comp, debut, home, away, pts, fr=True):
    """Une entrée du coffre ; pts : [(heures avant le début, prix home, prix away)]."""
    e = {'comp': comp, 'commence_time': _iso(debut), 'home': home, 'away': away,
         'history': [{'t': _iso(debut - dt.timedelta(hours=h)), 'home': a, 'away': b} for h, a, b in pts]}
    if fr:
        e['fr'] = {'un_book': [{'t': _iso(debut - dt.timedelta(hours=30)), 'home': 9.9, 'away': 9.8}]}
    return e


def _res(c, quand, dom, ext, noms=None):
    noms = noms or {dom: BP.NOMS_NBA.get(dom, (dom,)), ext: BP.NOMS_NBA.get(ext, (ext,))}
    return {'c': c, 'quand': quand, 'dom': dom, 'ext': ext, 'noms': noms, 'gagne_dom': True}


PASSE = dt.datetime(2026, 11, 20, 0, 30, tzinfo=UTC)
RES = [_res('N', PASSE, 'BOS', 'MIA'), _res('N', PASSE, 'NY', 'LAL'), _res('N', PASSE, 'DEN', 'PHX'),
       _res('E', PASSE, 'MAD', 'OLY', {'MAD': ('Real Madrid',), 'OLY': ('Olympiacos Piraeus',)}),
       _res('E', PASSE, 'IST', 'ULK', {'IST': ('Anadolu Efes Istanbul',), 'ULK': ('Fenerbahce Beko Istanbul',)})]


def _m(mid, comp, debut, dom, ext, offert=False, statut='a_venir'):
    m = {'id': mid, 'comp': comp, 'debut': _iso(debut), 'dom': {'code': dom, 'nom': dom + ' nom'}, 'ext': {'code': ext, 'nom': ext + ' nom'}, 'statut': statut}
    if offert:
        m['offert'] = True
    return m


def _scene():
    d1, d2, d3, d4 = N + dt.timedelta(hours=10), N + dt.timedelta(hours=5), N - dt.timedelta(hours=20), N + dt.timedelta(hours=30)
    docs = [{'f1': _e('nba', d1, 'Boston Celtics', 'Miami Heat', [(27.5, 1.45, 2.90), (20.5, 1.45, 2.90), (10.5, 1.38, 3.20)]),
             # le fournisseur donne ce match dans l'autre sens que le site
             'f2': _e('euroleague', d2, 'Olympiacos', 'Real Madrid', [(26, 2.10, 1.80), (6, 2.30, 1.68)]),
             # commencé il y a 20 h : le relevé pris après le début (h négatif) ne compte pas
             'f3': _e('nba', d3, 'New York Knicks', 'LA Lakers', [(30, 1.90, 1.95), (0.2, 1.80, 2.06), (-1, 1.20, 5.0)]),
             # un seul relevé : pas encore une courbe
             'f4': _e('nba', d4, 'Denver Nuggets', 'Phoenix Suns', [(40, 1.50, 2.70)]),
             'f5': _e('euroleague', d1, 'Istanbul', 'Fenerbahce', [(20, 1.9, 1.9), (11, 1.8, 2.0)])}]      # « Istanbul » seul : personne
    sites = [{'matchs': [_m('E2026_150', 'E', d2, 'MAD', 'OLY', offert=True), _m('E2026_151', 'E', d1, 'IST', 'ULK'),
                         _m('E2026_100', 'E', N - dt.timedelta(days=9), 'MAD', 'OLY')]},
             {'matchs': [_m('N2026_1', 'N', d1, 'BOS', 'MIA'), _m('N2026_3', 'N', d3 + dt.timedelta(minutes=10), 'NY', 'LAL', offert=True),
                         _m('N2026_4', 'N', d4, 'DEN', 'PHX', offert=True), _m('N2026_9', 'N', N + dt.timedelta(hours=80), 'BOS', 'MIA')]}]
    return docs, sites, (d1, d2, d3, d4)


def test_construire_forme_du_tennis_par_identifiant_du_site():
    docs, sites, (d1, d2, d3, d4) = _scene()
    plus, pub, compte = PB.construire(docs, RES, sites, N)
    assert plus['paquet'] == 1051 and plus['genere_le'] == '2026-12-16T14:12Z' == pub['genere_le']
    assert set(plus['matchs']) == {'E2026_150', 'N2026_1', 'N2026_3'}                  # ni un seul relevé, ni un nom douteux, ni hors fenêtre
    a = plus['matchs']['N2026_1']
    assert set(a) == {'d', 'maj', 'fige', 'o', 'j'} and a['d'] == PB.PD._iso(d1) and a['fige'] is False
    assert a['o'] == PB.PD._iso(d1 - dt.timedelta(hours=27.5)) and a['maj'] == PB.PD._iso(d1 - dt.timedelta(hours=10.5))
    assert [set(j) for j in a['j']] == [{'tr', 'mv', 'c'}] * 2
    assert a['j'][0]['tr'] == '1,25–1,50' and a['j'][1]['tr'] == '3,00–5,00' and a['j'][0]['mv'] == -4.8 and a['j'][1]['mv'] == 10.3
    assert [p[1] for p in a['j'][0]['c']] == [1.45, 1.38] and [p[1] for p in a['j'][1]['c']] == [2.9, 3.2]      # répétitions fusionnées
    assert re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\dZ', a['j'][0]['c'][0][0])
    # ordre du site (domicile, extérieur), même si le fournisseur donne l'autre sens
    b = plus['matchs']['E2026_150']
    assert [p[1] for p in b['j'][0]['c']] == [1.8, 1.68] and [p[1] for p in b['j'][1]['c']] == [2.1, 2.3] and b['j'][0]['tr'] == '1,50–1,80'
    # commencé : figé à son dernier relevé d'AVANT le début
    c = plus['matchs']['N2026_3']
    assert c['fige'] is True and [p[1] for p in c['j'][0]['c']] == [1.9, 1.8] and c['maj'] == PB.PD._iso(d3 - dt.timedelta(hours=0.2))
    # jamais les autres relevés de l'entrée (9,9 / 9,8), ni le nom de la source
    txt = json.dumps([plus, pub], ensure_ascii=False)
    assert '9.9' not in txt and '9.8' not in txt and 'un_book' not in txt and C.BOOK not in txt.lower() and 'Boston' not in txt
    assert compte == {'site': 5, 'releves': 5, 'rattaches': 4, 'courbes': 3, 'offerts': 3, 'offerts_courbe': 2}
    j = PB.journal(compte)
    assert not re.search(r'[A-Z]{2,}\d|Boston|Madrid|\d[.,]\d', j) and '3 courbe(s)' in j           # des nombres seulement


def test_fichier_public_seulement_les_matchs_offerts():
    docs, sites, _ = _scene()
    plus, pub, _c = PB.construire(docs, RES, sites, N)
    assert set(pub) == {'genere_le', 'matchs'} and set(pub['matchs']) == {'E2026_150', 'N2026_3'}     # offerts, avec une courbe
    for mid, x in pub['matchs'].items():
        assert set(x) == {'d', 'maj', 'fige', 'j'} and [set(j) for j in x['j']] == [{'c'}] * 2
        assert x['j'][0]['c'] == plus['matchs'][mid]['j'][0]['c'] and x['d'] == plus['matchs'][mid]['d']
    t = json.dumps(pub)
    assert '"tr"' not in t and '"mv"' not in t and '"o"' not in t and 'N2026_1' not in t
    # un match offert terminé, ou commencé depuis plus de 24 h, sort du fichier public (il reste dans le fichier Plus)
    sites[1]['matchs'][1]['statut'] = 'termine'
    assert set(PB.construire(docs, RES, sites, N)[1]['matchs']) == {'E2026_150'}
    sites[1]['matchs'][1]['statut'] = 'a_venir'
    tard = N + dt.timedelta(hours=5)
    p2, pub2, _ = PB.construire(docs, RES, sites, tard)
    assert 'N2026_3' in p2['matchs'] and 'N2026_3' not in pub2['matchs'] and PB.OFFERT_GARDE_H == 24
    # aucun match offert : le fichier existe, vide (la courbe de la veille ne reste pas en ligne)
    for d in sites:
        for m in d['matchs']:
            m.pop('offert', None)
    assert PB.construire(docs, RES, sites, N)[1]['matchs'] == {}
    assert PB.construire([], RES, [], N)[0]['matchs'] == {} and PB.construire(None, [], None, N)[1]['matchs'] == {}


def test_rattachement_prudent():
    d = N + dt.timedelta(hours=10)
    site = [{'matchs': [_m('N2026_1', 'N', d, 'BOS', 'MIA'), _m('N2026_2', 'N', d + dt.timedelta(hours=24), 'BOS', 'MIA')]}]
    pts = [(20, 1.4, 3.1), (12, 1.5, 2.8)]
    # deux soirs de suite, la même paire : chacun son relevé
    docs = [{'a': _e('nba', d, 'Boston Celtics', 'Miami Heat', pts), 'b': _e('nba', d + dt.timedelta(hours=24), 'Boston Celtics', 'Miami Heat', [(40, 2.0, 1.9), (35, 2.1, 1.8)])}]
    M = PB.construire(docs, RES, site, N)[0]['matchs']
    assert M['N2026_1']['j'][0]['c'][0][1] == 1.4 and M['N2026_2']['j'][0]['c'][0][1] == 2.0
    # un relevé à égale distance de deux matchs du site : rien
    site2 = [{'matchs': [_m('N2026_1', 'N', d - dt.timedelta(hours=6), 'BOS', 'MIA'), _m('N2026_2', 'N', d + dt.timedelta(hours=6), 'BOS', 'MIA')]}]
    assert PB.construire([{'a': docs[0]['a']}], RES, site2, N)[0]['matchs'] == {}
    # plus de 18 h d'écart, autre compétition, autre paire : rien
    assert PB.construire([{'a': docs[0]['a']}], RES, [{'matchs': [_m('N2026_1', 'N', d + dt.timedelta(hours=19), 'BOS', 'MIA')]}], N)[0]['matchs'] == {}
    assert PB.construire([{'a': docs[0]['a']}], RES, [{'matchs': [_m('E2026_1', 'E', d, 'BOS', 'MIA')]}], N)[0]['matchs'] == {}
    assert PB.construire([{'a': docs[0]['a']}], RES, [{'matchs': [_m('N2026_1', 'N', d, 'BOS', 'NY')]}], N)[0]['matchs'] == {}
    # sans résultat connu pour reconnaître les noms : rien (jamais deviné)
    assert PB.construire([{'a': docs[0]['a']}], [], site, N)[0]['matchs'] == {}
    # un relevé dont les prix ne sont pas ceux d'un vainqueur de match est écarté
    e = _e('nba', d, 'Boston Celtics', 'Miami Heat', [(20, 1.4, 3.1), (15, 1.9, 1.2), (12, 1.5, 2.8)])
    assert [p[1] for p in PB.construire([{'a': e}], RES, site, N)[0]['matchs']['N2026_1']['j'][0]['c']] == [1.4, 1.5]
    assert PB.HEURES_MAX == 18 and PB.HORIZON_H == 72 and PB.GARDE_H == 72 and PB.POINTS == 40


def test_au_plus_40_points_premier_et_dernier_gardes():
    d = N + dt.timedelta(hours=1)
    pts = [(100 - i, round(1.5 + i * 0.01, 2), round(1 / (1.04 - 1 / (1.5 + i * 0.01)), 2)) for i in range(90)]
    c = PB.construire([{'a': _e('nba', d, 'Boston Celtics', 'Miami Heat', pts)}], RES, [{'matchs': [_m('N2026_1', 'N', d, 'BOS', 'MIA')]}], N)[0]['matchs']['N2026_1']['j'][0]['c']
    assert len(c) == 40 and c[0][1] == 1.5 and c[-1][1] == 2.39


def _depot(tmp):
    """Un faux dépôt : les feuilles NBA (pour reconnaître les noms), les relevés et les fichiers du site."""
    (tmp / 'basket' / 'brut').mkdir(parents=True)
    (tmp / 'basket' / 'nba' / 'brut').mkdir(parents=True)
    with gzip.open(tmp / 'basket' / 'nba' / 'brut' / 'NBA2026.json.gz', 'wt', encoding='utf-8') as f:
        json.dump({'matchs': {'1': {'date': '2026-11-20T00:30:00Z', 'pd': 110, 'pe': 100, 'dom': 'BOS', 'ext': 'MIA'}}}, f)
    d = N + dt.timedelta(hours=10)
    releves = {'f1': _e('nba', d, 'Boston Celtics', 'Miami Heat', [(20, 1.45, 2.90), (12, 1.38, 3.20)])}
    site = {'matchs': [_m('N2026_1', 'N', d, 'BOS', 'MIA', offert=True)]}
    return releves, site


def test_main_hors_depot_et_au_coffre(tmp_path, capsys):
    releves, site = _depot(tmp_path)
    (tmp_path / 'releves').mkdir()
    (tmp_path / 'releves' / '2026-12.json').write_text(json.dumps(releves), encoding='utf-8')
    (tmp_path / 'site').mkdir()
    (tmp_path / 'site' / 'nba.json').write_text(json.dumps(site), encoding='utf-8')            # basket.json absent : toléré
    s, p = tmp_path / 'direct.json', tmp_path / 'mdj.json'
    assert PB.main([str(tmp_path / 'basket' / 'brut'), '--local', str(tmp_path / 'releves'), '--site', str(tmp_path / 'site'),
                    '--sortie', str(s), '--mdj', str(p)], maintenant=N) == 0
    D, M = json.loads(s.read_text(encoding='utf-8')), json.loads(p.read_text(encoding='utf-8'))
    assert list(D['matchs']) == ['N2026_1'] == list(M['matchs']) and 'tr' in D['matchs']['N2026_1']['j'][0] and 'tr' not in M['matchs']['N2026_1']['j'][0]
    sortie = capsys.readouterr().out
    assert sortie.count('\n') == 1 and 'Boston' not in sortie and '1.38' not in sortie and '1 courbe(s)' in sortie
    # au coffre : lecture des relevés et des fichiers du site, écriture des deux fichiers privés — rien d'autre
    cf = CF({'prive/basket/cotes/2026-12.json': json.dumps(releves).encode(), 'prive/basket/cotes/config.json': b'{}',
             'site/algo/nba.json': json.dumps(site).encode()})
    avant = set(cf.o)
    assert PB.main([str(tmp_path / 'basket' / 'brut')], maintenant=N, cf=cf) == 0
    assert set(cf.o) - avant == {'prive/site/bilan_cotes/basket_direct.json', 'prive/site/bilan_cotes/basket_mdj.json'}
    assert json.loads(cf.o[PB.CLE_DIRECT])['matchs'] == D['matchs'] and json.loads(cf.o[PB.CLE_MDJ]) == M
    assert PB.CLE_DIRECT.startswith('prive/') and PB.CLE_MDJ.startswith('prive/') and PB.CLES_SITE == ('site/algo/basket.json', 'site/algo/nba.json')


def test_source_et_vocabulaire():
    assert "1051 (16/12/2026, Lucas : « pousse la même chose pour le basket »)" in SRC
    for motif in (r'(?i)pinnacle', r'(?i)march[ée]s?(?![\wÀ-ÿ])', r'(?i)(?<![\w.])value(?!\w)', r'(?i)bookmaker', r'(?i)oddspapi', r'(?i)\bodds\b'):
        assert not re.search(motif, SRC), motif
    assert not re.search(r'^\s*(?:import|from)\s+(?:yaml|PIL|sklearn|scipy|numpy)', SRC, re.M)
    assert "e.get('history')" in SRC and "'fr'" not in SRC and '.get("fr")' not in SRC          # la référence seulement
    assert 'journal_changements' not in SRC and 'cf.put(' in SRC and SRC.count('cf.put(') == 1
    assert set(re.findall(r'^import (\w+) as \w+  # noqa: E402', SRC, re.M)) == {'bilan_cotes', 'bilan_prix_basket', 'prix_direct'}


# ================================================================================================= 3. workflow et worker
def test_workflow():
    assert "    - cron: '11 0,8,14,21 * * *'\n" in FLUX and "    - cron: '41 10,17 * * *'\n" in FLUX and '          - suivi\n' in FLUX
    assert ("startsWith(github.event.schedule, '7 ') && 'lignes_nba' || startsWith(github.event.schedule, '11 ') && 'suivi' || "
            "github.event_name == 'schedule' && 'programme' || inputs.mode") in FLUX
    assert 'COTES_BASKET_RESERVE: ${{ vars.COTES_BASKET_RESERVE }}' in FLUX
    assert 'python scripts/discret.py -- python basket/prix_direct_basket.py basket/brut' in FLUX
    assert not re.search(r'^\s*run:.*(?<!discret\.py -- python )basket/prix_direct_basket\.py', FLUX, re.M)     # jamais sans discret
    pas = FLUX[FLUX.index('- name: Prix en direct des équipes'):]
    assert 'continue-on-error: true' in pas and 'RAPIDAPI_KEY' not in pas and 'secrets.R2_ACCESS_KEY_ID' in pas     # 0 requête au fournisseur
    assert "if: github.event_name == 'schedule' || inputs.mode == 'programme' || inputs.mode == 'avant' || inputs.mode == 'suivi'" in pas
    # le radar privé garde ses passages d'avant : pas après le suivi
    radar = FLUX[FLUX.index('- name: Radar de valeur'):FLUX.index('- name: Bilan des équipes')]
    assert "!startsWith(github.event.schedule, '11 ')" in radar and "inputs.mode == 'suivi'" not in radar
    motifs = [l_.strip() for l_ in FLUX[FLUX.index('sparse-checkout: |'):FLUX.index('sparse-checkout-cone-mode')].splitlines()[1:]]
    present = lambda chemin: any(fnmatch.fnmatchcase(chemin, m) for m in motifs)   # noqa: E731
    for f in ('/basket/prix_direct_basket.py', '/scripts/prix_direct.py', '/basket/bilan_prix_basket.py', '/scripts/bilan_cotes.py',
              '/scripts/cotes_basket.py', '/scripts/r2_io.py', '/scripts/discret.py', '/basket/nba/brut/NBA2026.json.gz', '/basket/brut/E2026.json.gz'):
        assert present(f), f
    for ligne in FLUX.splitlines():
        m = re.match(r'\s*(?:- )?name:\s*(.+)$', ligne)
        assert not m or ': ' not in m.group(1), ligne
    # les heures du suivi tombent entre les passages du programme : pas deux requêtes à la même heure
    assert not {0, 8, 14, 21} & {10, 17}
    d = (R / '.github' / 'workflows' / 'deploy_algo.yml').read_text(encoding='utf-8')
    assert 'workers/algo/test_prix_basket_1051.mjs' in d and 'workers/algo/test_mdj_1049.mjs' in d
    assert (R / 'workers' / 'algo' / 'test_prix_basket_1051.mjs').exists()


def test_worker():
    assert "export const BASKET_DIRECT = '/bc/basket_direct.json', BASKET_MDJ = '/bc/basket_mdj.json';" in WORKER
    assert "if (chemin === BASKET_DIRECT) return basketPrixDirect(req, env);" in WORKER and "if (chemin === BASKET_MDJ) return basketCourbeMdj(req, env);" in WORKER
    i = WORKER.index('export async function basketPrixDirect(req, env) {')
    f = WORKER[i:WORKER.index('\n}\n', i)]
    assert "if (!(await accesPlus(req, env))) return new Response(req.method === 'HEAD' ? null : '{\"plus\":false}', { status: 403, headers: h });" in f
    assert "'Cache-Control': 'private, no-store'" in f and "depuisR2(env, 'prive/site/bilan_cotes/basket_direct.json')" in f
    i = WORKER.index('export async function basketCourbeMdj(req, env) {')
    g = WORKER[i:WORKER.index('\n}\n', i)]
    assert "'Cache-Control': 'public, max-age=120'" in g and 'accesPlus' not in g and "depuisR2(env, 'prive/site/bilan_cotes/basket_mdj.json')" in g
    # le tennis et le bilan du basket ne sont pas touchés
    assert '(?:[a-z0-9]|actuel|circuit|direct)\\.json$/' in WORKER and "export const BC_MDJ = '/bc/mdj.json';" in WORKER
    assert "if (chemin === BILAN_BASKET) return bilanBasket(req, env);" in WORKER


# ================================================================================================= 4. les pages
def _bloc():
    i = PAGE.index('// 1051 (16/12/2026, Lucas : « pousse la même chose pour le basket ») — LA COURBE DU PRIX')
    return PAGE[i:PAGE.index('const LEADERS874', i)]


def _bloc_1051():
    b = _bloc()
    return b[:b.index('// 1042 (16/12/2026, Lucas : « la même carte pour le basket »')]


def test_page_basket_branchement_et_vocabulaire():
    b = _bloc_1051()
    assert PAGE.count("'/bc/basket_direct.json'") == 1 and PAGE.count("'/bc/basket_mdj.json'") == 1
    assert "bdxLire(BDX, '/bc/basket_direct.json', true)" in b and "bdxLire(BDXO, '/bc/basket_mdj.json', false)" in b
    assert "if (!m || !m.id || !bdxPlus()) return null;" in b                      # sans accès Plus : aucune requête du fichier Plus
    assert "if (!m || !m.id || !m.offert) return null;" in b                       # fichier public : seulement pour un match offert
    assert 'figée au début du match' in b and '● en direct · il y a ${Math.max(0, age)} min' in b
    assert 'Courbe offerte sur ce match offert · avec Plus : sur tous les matchs, et leur passé à ce prix' in b
    assert 'Information, pas un conseil. Le % de l’algo n’en dépend pas.' in b and "'co' + 'te'" in b
    # la carte 1042 reçoit la courbe ; la liste reçoit la mini courbe
    assert "const dx = typeof bdxDe === 'function' ? bdxDe(o) : null;" in PAGE and "const om = typeof bdxOffertDe === 'function' ? bdxOffertDe(o) : null;" in PAGE
    assert "const o = { id: m.id, offert: !!m.offert, comp: m.comp," in PAGE and "if (!X[0] && !X[1] && !dx) return '';" in PAGE
    assert "const sp = fini ? null : bdxSpk(m);" in PAGE and '<div class="eqs${sp ? \' s3\' : \'\'}">' in PAGE
    assert '</span>${spk(0)}<span class="v ${vd[0]}">' in PAGE and '</span>${spk(1)}<span class="v ${vd[1]}">' in PAGE     # entre le nom et le %
    css = PAGE[PAGE.index('/* 1051 : la courbe du prix de chaque équipe'):PAGE.index('.bp-appel{', PAGE.index('/* 1051 : la courbe du prix'))]
    for txt in (b, css):
        for motif in INTERDITS:
            assert not re.search(motif, txt), motif
    assert not re.search(r'#[0-9a-fA-F]{3,8}\b', css) and not re.search(r'rgba?\((?!var\(--wv\))', css)      # couleurs du thème seulement
    hors_fonctions = re.sub(r'(?ms)^function .*?^}\n', '', b)
    for x in ('document.', 'fetch(', 'matchMedia', 'addEventListener', 'localStorage', 'window.'):
        assert x not in hors_fonctions, x


STUBS = """
const EN = false, tx = (a, b) => EN ? b : a;
const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const nq = x => x, fin = h => h, dec = (v, d = 1) => Number(v).toFixed(d).replace('.', ',');
let D = null, RENDUS = 0; const APPELS = [], REP = {};
function rend() { RENDUS++; }
const pxOuverte = () => false;
globalThis.document = {querySelector: () => null, querySelectorAll: () => []};
globalThis.fetch = async (u, o) => { APPELS.push([u, o && o.credentials || null, o && o.cache]); const r = REP[u]; if (!r) throw new Error('réseau'); return r; };
const rep = (statut, j) => ({status: statut, ok: statut === 200, json: async () => j});
const attendre = async () => { if (BP1042.att) await BP1042.att; for (let i = 0; i < 5; i++) for (const S of [BDX, BDXO]) if (S.att) await S.att; };
"""

SCRIPT = """
const T0 = Date.now(), iso = ms => new Date(T0 + ms).toISOString().slice(0, 16) + 'Z', H = 3600e3;
const T = iso(6 * H), eq = (c, n) => ({code: c, nom: n});
const M = (id, dom, ext, p, x = {}) => Object.assign({id, comp: 'N', debut: T, dom: eq(dom, dom + ' nom'), ext: eq(ext, ext + ' nom'), p}, x);
const c1 = [[iso(-40 * H), 1.45], [iso(-20 * H), 1.41], [iso(-0.3 * H), 1.38]], c2 = [[iso(-40 * H), 2.9], [iso(-20 * H), 3.05], [iso(-0.3 * H), 3.2]];
const DIRECT = {genere_le: 'g1', matchs: {
  N1: {d: T, maj: iso(-0.3 * H), fige: false, o: iso(-40 * H), j: [{tr: '1,25–1,50', mv: -4.8, c: c1}, {tr: '3,00–5,00', mv: 10.3, c: c2}]},
  N2: {d: T, maj: iso(-5 * H), fige: false, o: iso(-40 * H), j: [{tr: '1,80–2,20', mv: 0, c: [[iso(-40 * H), 1.9], [iso(-5 * H), 1.9]]}, {tr: '1,80–2,20', mv: 0, c: [[iso(-40 * H), 1.95], [iso(-5 * H), 1.95]]}]},
  N3: {d: iso(-2 * H), maj: iso(-2.2 * H), fige: true, o: iso(-40 * H), j: [{tr: '1,25–1,50', mv: -4.8, c: c1}, {tr: '3,00–5,00', mv: 10.3, c: c2}]},
  N4: {d: T, maj: iso(-1 * H), j: [{tr: '1,25–1,50', c: [[iso(-1 * H), 1.4]]}, {tr: '3,00–5,00', c: c2}]}}};
const MDJ = {genere_le: 'g1', matchs: {N1: {d: T, maj: iso(-0.3 * H), fige: false, j: [{c: c1}, {c: c2}]}}};
const BILAN = {equipes: {N: {BOS: {tranches: [['1,25–1,50', 40, 34, 85, 70]], favori: [40, 34, 85, 70]}}}, actuel: {}};
(async () => {
  const o = {};
  // ---------- accès Plus
  D = {matchs: []};
  REP['/bc/basket.json'] = rep(200, BILAN); REP['/bc/basket_direct.json'] = rep(200, DIRECT); REP['/bc/basket_mdj.json'] = rep(200, MDJ);
  o.attente = cartePrix1042(M('N1', 'BOS', 'MIA', 71), 71);
  await attendre();
  o.avant = cartePrix1042(M('N1', 'BOS', 'MIA', 71), 71);              // le bilan est là, la courbe est demandée
  await attendre();
  o.rendus = RENDUS;
  o.plus = cartePrix1042(M('N1', 'BOS', 'MIA', 71), 71);
  o.sansBilan = cartePrix1042(M('N2', 'NY', 'LAL', 52), 52);            // aucune case : la carte existe quand même, avec la courbe
  o.fige = cartePrix1042(M('N3', 'BOS', 'MIA', 71, {debut: iso(-2 * H)}), 71);
  o.unPoint = cartePrix1042(M('N4', 'DEN', 'PHX', 60), 60);            // un seul point pour une équipe : pas de courbe, pas de carte
  o.inconnu = cartePrix1042(M('N9', 'DEN', 'PHX', 60), 60);
  o.spk = bdxSpk(M('N1', 'BOS', 'MIA', 71)); o.spkRien = bdxSpk(M('N9', 'DEN', 'PHX', 60));
  o.appelsPlus = APPELS.slice();
  await attendre(); o.rendusFin = RENDUS;                              // déjà lu : pas de nouvelle demande, pas de boucle
  const ex = ms => new Date(T0 + ms).toISOString();
  o.frais = [bdxFrais({d: T, maj: ex(-12 * 60e3)}), bdxFrais({d: T, maj: ex(-90 * 60e3)}), bdxFrais({d: T, maj: ex(-5 * H)}), bdxFrais({d: ex(-60e3), maj: ex(-30 * 60e3)})];
  // ---------- sans accès Plus (visiteur, puis compte gratuit) : jamais le fichier Plus
  for (const acces of ['libre', 'compte']) {
    D = {acces, matchs: []}; APPELS.length = 0;
    for (const S of [BP1042, BDX, BDXO]) { S.d = null; S.att = null; S.t = 0; }
    REP['/bc/basket.json'] = rep(403, {plus: false, pret: {}, cases: {}});
    cartePrix1042(M('N1', 'BOS', 'MIA', 71, {offert: true}), 71); await attendre();
    cartePrix1042(M('N1', 'BOS', 'MIA', 71, {offert: true}), 71); await attendre();
    o['offert_' + acces] = cartePrix1042(M('N1', 'BOS', 'MIA', 71, {offert: true}), 71);
    o['nonOffert_' + acces] = cartePrix1042(M('N2', 'NY', 'LAL', 52), 52);
    o['offertSansCourbe_' + acces] = cartePrix1042(M('N2', 'NY', 'LAL', 52, {offert: true}), 52);
    o['spk_' + acces] = bdxSpk(M('N1', 'BOS', 'MIA', 71, {offert: true}));
    await attendre();
    o['appels_' + acces] = APPELS.slice();
  }
  // un match non offert, sans accès Plus : aucune requête de courbe du tout
  D = {acces: 'libre', matchs: []}; APPELS.length = 0;
  for (const S of [BDX, BDXO]) { S.d = null; S.att = null; S.t = 0; }
  cartePrix1042(M('N2', 'NY', 'LAL', 52), 52); bdxSpk(M('N2', 'NY', 'LAL', 52)); await attendre();
  o.appelsNonOffert = APPELS.slice();
  // ---------- panne du réseau : rien, sans erreur
  D = {matchs: []}; delete REP['/bc/basket_direct.json'];
  for (const S of [BDX, BDXO]) { S.d = null; S.att = null; S.t = 0; }
  bdxSpk(M('N1', 'BOS', 'MIA', 71)); await attendre();
  o.panne = bdxSpk(M('N1', 'BOS', 'MIA', 71));
  console.log(JSON.stringify(o));
})();
"""


def test_page_basket_sous_node(tmp_path):
    f = tmp_path / 't.js'
    f.write_text(STUBS + _bloc() + SCRIPT, encoding='utf-8')
    o = json.loads(subprocess.run(['node', str(f)], capture_output=True, text=True, check=True).stdout)
    # accès Plus : la courbe de chaque équipe dans la carte « Leur passé à ce prix »
    assert o['attente'].startswith('<div data-bp1042="{') and '"id":"N1"' in o['attente'].replace('&quot;', '"')
    assert o['rendus'] == 1                                                    # la page est redessinée une fois, à l'arrivée du fichier
    p = o['plus']
    assert p.startswith('<section class="carte bp">') and '🏷️ Leur passé à ce prix' in p and p.count('<div class="bdx-c"><svg') == 2
    assert re.search(r'<small>● en direct · il y a 1[89] min</small>', p)
    assert 'BOS nom<span>coté 1,25–1,50</span></p><div class="bdx-c">' in p and 'MIA nom<span>coté 3,00–5,00</span></p><div class="bdx-c">' in p
    assert 'stroke="var(--p1)"' in p and 'stroke="var(--p2)"' in p and '1,45 ouverture' in p and '>1,38</text>' in p and '>3,20</text>' in p
    assert '▼ En baisse de 5 % depuis l’ouverture.' in p and '▲ En hausse de 10 % depuis l’ouverture.' in p
    assert 'Gagnés <b>85 %</b> · 34 sur 40' in p and 'Pas encore 10 matchs terminés dans cette tranche.' in p      # le bilan reste, sous la courbe
    assert 'La courbe : le prix de chaque équipe depuis l’ouverture, jusqu’au début du match.' in p and 'qu’ici' in p
    assert 'Information, pas un conseil ; le % de l’algo n’en dépend pas.' in p
    s = o['sansBilan']
    assert s.startswith('<section class="carte bp">') and s.count('<div class="bdx-c">') == 2 and s.count('Pas encore 10 matchs') == 2
    assert '= Prix stable depuis l’ouverture.' in s and 'Stable depuis' not in s and 'dernier relevé il y a 5 h' in s and 'coté 1,80–2,20' in s
    assert '<small>figée au début du match</small>' in o['fige'] and o['fige'].count('<div class="bdx-c">') == 2
    assert o['unPoint'] == '' and o['inconnu'] == ''
    assert len(o['spk']) == 2 and all(x.startswith('<svg viewBox="0 0 46 16"') for x in o['spk']) and o['spkRien'] is None
    assert o['appelsPlus'] == [['/bc/basket.json', 'same-origin', 'no-store'], ['/bc/basket_direct.json', 'same-origin', 'no-store']]
    assert o['rendusFin'] == 1
    assert o['frais'] == ['● en direct · il y a 12 min', 'dernier relevé il y a 90 min', 'dernier relevé il y a 5 h', 'figée au début du match']
    # sans accès Plus : la courbe du seul match offert (fichier public), avec l'appel ; jamais le fichier Plus
    for acces in ('libre', 'compte'):
        x = o['offert_' + acces]
        assert x.startswith('<section class="carte bp bdx-of">') and '📈 Leur prix en direct' in x and x.count('<div class="bdx-c"><svg') == 2
        assert '<a href="/#plus">🎁 Courbe offerte sur ce match offert · avec Plus : sur tous les matchs, et leur passé à ce prix</a>' in x
        assert 'Information, pas un conseil. Le % de l’algo n’en dépend pas.' in x and re.search(r'● en direct · il y a 1[89] min', x)
        assert 'coté' not in x and '1,25–1,50' not in x and 'Gagnés' not in x                 # ni tranche ni bilan
        assert o['nonOffert_' + acces] == '' and o['offertSansCourbe_' + acces] == '' and o['spk_' + acces] is None
        assert o['appels_' + acces] == [['/bc/basket.json', 'same-origin', 'no-store'], ['/bc/basket_mdj.json', None, 'no-cache']]
    assert o['appelsNonOffert'] == []
    assert o['panne'] is None
    for x in (o['plus'], o['sansBilan'], o['offert_libre']):
        for motif in (r'(?i)pinnacle', r'(?i)(?<![\wÀ-ÿ])march[ée]s?(?![\wÀ-ÿ])', r'(?i)(?<![\wÀ-ÿ.])value(?![\wÀ-ÿ])', r'(?i)bookmakers?', r'(?i)(?<![\wÀ-ÿ])conseillé'):
            assert not re.search(motif, x), motif


def test_accueil_tuile_offerts():
    i = ACCUEIL.index('// 1051 (16/12/2026, Lucas : « pousse la même chose pour le basket ») — les mini courbes du prix des matchs de basket offerts')
    b = ACCUEIL[i:ACCUEIL.index('function rendOffertsJour(){', i)]
    assert "fetch('/bc/basket_mdj.json', {cache: 'no-cache'})" in b and ACCUEIL.count("'/bc/basket_mdj.json'") == 1
    assert "document.querySelectorAll('#oj-g [data-oj-b]')" in b and "j.matchs[b.getAttribute('data-oj-b')]" in b
    assert 'if (!bs.length) return;' in b and 'pdxMini(c)' in b and "l.insertBefore(sp, l.querySelector('b'));" in b
    assert 'basket_direct' not in ACCUEIL                                          # l'accueil ne lit jamais le fichier Plus du basket
    assert "  if (h) majSpkOj();                                               // 1050 : mini courbes des matchs offerts\n  if (h) majSpkOjB();" in ACCUEIL
    assert 'ojCarte(`data-oj-b="${esc(m.id)}"`' in ACCUEIL                         # la clé du fichier : l'identifiant du match du site
    for motif in (r'\bcotes?\b', 'odds', 'value', 'pinnacle', 'march[ée]', r'\bparis?\b', r'\bbet'):
        assert not re.search(motif, b, re.I), motif
    # le bloc 877 (tennis) n'a pas bougé de place et reste propre ; règles du fichier
    j = ACCUEIL.index('// 877 (Lucas')
    assert i < j < ACCUEIL.index('function rendAvantMatch(m){')
    assert ACCUEIL.count('href="methode.html"') == 2 and 'capture' not in ACCUEIL


def test_accueil_sous_node(tmp_path):
    i = ACCUEIL.index('const OJ_BDX = { t: 0, d: null, att: null };')
    b = ACCUEIL[i:ACCUEIL.index('function rendOffertsJour(){', i)]
    k = ACCUEIL.index('function pdxMini(c) {')
    mini = ACCUEIL[k:ACCUEIL.index('\n}\n', k) + 3]
    k = ACCUEIL.index('function pdxMv(c) {')
    mv = ACCUEIL[k:ACCUEIL.index('\n}\n', k) + 3]
    script = """
const pdxNum = s => Number(String(s).replace(',', '.'));
const APPELS = [];
const ligne = () => { const l = {enfants: [{tag: 'span'}, {tag: 'b'}], querySelector(s) { return this.enfants.find(e => s === '.spk' ? /spk/.test(e.className || '') : e.tag === s) || null; },
  insertBefore(n, ref) { this.enfants.splice(this.enfants.indexOf(ref), 0, n); } }; return l; };
const carte = id => ({id, lignes: [ligne(), ligne(), {enfants: [], querySelector: () => null, insertBefore() { throw new Error('3e ligne'); }}],
  getAttribute() { return this.id; }, querySelectorAll() { return this.lignes; }});
let CARTES = [];
globalThis.document = {querySelectorAll: () => CARTES, createElement: () => ({tag: 'i', className: '', attrs: {}, setAttribute(k, v) { this.attrs[k] = v; }, innerHTML: ''})};
globalThis.fetch = async (u, o) => { APPELS.push([u, o.cache, o.credentials || null]); return {ok: true, json: async () => ({matchs: {E2026_150: {j: [{c: [['a', 1.8], ['b', 1.68]]}, {c: [['a', 2.1], ['b', 2.3]]}]}, N1: {j: [{c: [['a', 2]]}, {c: [['a', 2], ['b', 2]]}]}}})}; };
(async () => {
  const o = {};
  majSpkOjB(); o.sansCarte = APPELS.length;                       // aucune carte de basket : aucune requête
  CARTES = [carte('E2026_150'), carte('N1'), carte('E2026_999')];
  majSpkOjB(); majSpkOjB(); await lireOjBasket(); await new Promise(r => setTimeout(r, 5));
  o.appels = APPELS.slice();
  o.cartes = CARTES.map(c => c.lignes.slice(0, 2).map(l => l.enfants.map(e => e.tag + (e.className ? '.' + e.className : ''))));
  o.svg = CARTES[0].lignes[0].enfants[1].innerHTML.slice(0, 24);
  console.log(JSON.stringify(o));
})();
"""
    f = tmp_path / 'a.js'
    f.write_text(mini + mv + b + script, encoding='utf-8')
    o = json.loads(subprocess.run(['node', str(f)], capture_output=True, text=True, check=True).stdout)
    assert o['sansCarte'] == 0 and o['appels'] == [['/bc/basket_mdj.json', 'no-cache', None]]          # une seule demande, sans identifiants
    assert o['cartes'][0] == [['span', 'i.spk dn', 'b'], ['span', 'i.spk up', 'b']]                    # entre le nom et le %, une fois
    assert o['cartes'][1] == [['span', 'b'], ['span', 'b']] and o['cartes'][2] == [['span', 'b'], ['span', 'b']]   # courbe incomplète ou absente : rien
    assert o['svg'] == '<svg viewBox="0 0 46 16"'
