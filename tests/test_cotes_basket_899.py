"""899 (12/12/2026, Lucas : « Pourquoi pas pour la collecte ») — règle : scripts/cotes_basket.py.
Collecte privée des clôtures du basket : la sonde reconnaît le sport, les compétitions et le marché vainqueur, et n'écrit
la config que si tout est clair ; sans config, rien n'est dépensé ; la clôture est le dernier point avant le début."""
import datetime as dt
import json
import pathlib
import sys

R_ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R_ / 'scripts'))
import cotes_basket as C  # noqa: E402

UTC = dt.timezone.utc
T0 = dt.datetime(2026, 12, 15, 18, 0, tzinfo=UTC)
TS = lambda h, m=0: int(dt.datetime(2026, 12, 15, h, m, tzinfo=UTC).timestamp())


class CF:
    def __init__(self, o=None): self.o = dict(o or {})
    def get(self, k): return self.o.get(k)
    def put(self, k, v): self.o[k] = v


def _fx(fid, tid, h, ph, pa, m=0):
    """Un match : marché 201 (vainqueur), 202 (handicap, ~1,9/1,9), 203 (totaux, étiquettes over/under)."""
    o = {'a': {'marketId': 201, 'outcomeId': 2011, 'bookmakerOutcomeId': 'home', 'price': ph},
         'b': {'marketId': 201, 'outcomeId': 2012, 'bookmakerOutcomeId': 'away', 'price': pa},
         'c': {'marketId': 202, 'outcomeId': 2021, 'bookmakerOutcomeId': 'home', 'price': 1.91},
         'd': {'marketId': 202, 'outcomeId': 2022, 'bookmakerOutcomeId': 'away', 'price': 1.95},
         'e': {'marketId': 203, 'outcomeId': 2031, 'bookmakerOutcomeId': 'over', 'price': 1.9},
         'f': {'marketId': 203, 'outcomeId': 2032, 'bookmakerOutcomeId': 'under', 'price': 1.94}}
    return {'fixtureId': fid, 'startTime': TS(h, m), 'tournament': {'tournamentId': tid},
            'participants': {'participant1Name': 'Boston Celtics', 'participant2Name': 'Miami Heat'}, 'odds': {'pinnacle': o}}


FX = [_fx('f1', 132, 19, 1.35, 3.30), _fx('f2', 132, 19, 2.60, 1.52), _fx('f3', 132, 20, 1.15, 6.0), _fx('f4', 138, 19, 1.80, 2.05)]


def test_reconnaissance():
    assert C.trouver_sport([{'sportId': 10, 'sportName': 'Soccer'}, {'sportId': 11, 'sportName': 'Basketball'}]) == 11
    T = C.trouver_tournois([{'tournamentId': 132, 'tournamentName': 'NBA', 'categoryName': 'USA'},
                            {'tournamentId': 133, 'tournamentName': 'NBA G League'}, {'tournamentId': 134, 'tournamentName': 'WNBA'},
                            {'tournamentId': 138, 'tournamentName': 'EuroLeague'}, {'tournamentId': 139, 'tournamentName': 'Euroleague, Women'},
                            {'tournamentId': 141, 'tournamentName': 'Eurocup'}, {'tournamentId': 142, 'tournamentName': 'NBA Summer League'}])
    assert [t[0] for t in T['nba']] == [132] and [t[0] for t in T['euroleague']] == [138] and [t[0] for t in T['eurocup']] == [141]
    cands = C.marches_candidats(FX)
    assert cands[201]['home'] == 2011 and cands[201]['away'] == 2012 and cands[201]['ecart'] > 0.5
    assert 203 in cands and cands[203]['ecart'] < 0.05                     # totaux : 2 issues mais écart nul
    assert C.choisir_marche(cands, {201: 'Moneyline', 202: 'Handicap'})[:3] == (201, 2011, 2012)
    assert C.choisir_marche(cands, {})[0] == 201                          # sans nom : par la forme des cotes
    deux = {201: dict(cands[201]), 299: dict(cands[201], ecart=cands[201]['ecart'] / 2)}
    assert C.choisir_marche(deux, {}) is None                             # ambigu : rien
    assert C.choisir_marche(cands, {201: 'Moneyline', 299: 'Moneyline 1st Half'})[0] == 201


def test_sonde_ecrit_la_config_seulement_si_claire():
    msgs = []

    def api(chemin, p):
        return {'/sports': ([{'sportId': 11, 'sportName': 'Basketball'}], 200),
                '/tournaments': ([{'tournamentId': 132, 'tournamentName': 'NBA'}, {'tournamentId': 138, 'tournamentName': 'EuroLeague'}], 200),
                '/markets': ([{'marketId': 201, 'marketName': 'Moneyline'}], 200)}.get(chemin) or (
                    [f for f in FX if str(f['tournament']['tournamentId']) == str(p['tournamentId'])], 200)
    cf = CF()
    cfg = C.sonde(cf, api, T0, envoyer=msgs.append, journal=lambda *_: None)
    assert cfg['sport_id'] == 11 and cfg['tournois'] == {'nba': 132, 'euroleague': 138} and cfg['marche']['id'] == 201
    assert json.loads(cf.o[C.CLE_CONFIG])['marche']['home'] == 2011 and '✅' in msgs[0]
    cf2 = CF()
    assert C.sonde(cf2, lambda c, p: ([], 200), T0, envoyer=msgs.append, journal=lambda *_: None) is None
    assert C.CLE_CONFIG not in cf2.o and 'introuvable' in msgs[-1]
    cf3 = CF()                                                              # sport et compétitions vus, mais aucun match coté
    api3 = lambda c, p: api(c, p) if c in ('/sports', '/tournaments', '/markets') else ([], 200)
    assert C.sonde(cf3, api3, T0, envoyer=msgs.append, journal=lambda *_: None) is None
    assert C.CLE_CONFIG not in cf3.o and C.CLE_SONDE in cf3.o and '⚠️' in msgs[-1]
    for m in msgs:
        assert 'key' not in m.lower() and 'rapidapi' not in m.lower()


def test_sans_config_rien_n_est_depense():
    def api(*_): raise AssertionError('aucune requête sans config')
    assert C.programme(CF(), api, T0, journal=lambda *_: None) == 'sans_config'
    assert C.avant(CF(), api, T0, journal=lambda *_: None) == 'sans_config'


def test_programme_puis_cloture():
    cfg = {'book': 'pinnacle', 'tournois': {'nba': 132, 'euroleague': 138}, 'marche': {'id': 201, 'home': 2011, 'away': 2012}}
    cf = CF({C.CLE_CONFIG: json.dumps(cfg).encode()})
    vus = []

    def api(chemin, p):
        vus.append(p)
        if 'tournamentId' in p:
            return [f for f in FX if str(f['tournament']['tournamentId']) == str(p['tournamentId'])], 200
        ids = p['fixtureIds'].split(',')
        return [dict(f, odds={'pinnacle': {**f['odds']['pinnacle'], 'a': dict(f['odds']['pinnacle']['a'], price=1.30)}}) for f in FX if f['fixtureId'] in ids], 200
    assert C.programme(cf, api, T0, journal=lambda *_: None) == 'ok' and len(vus) == 2
    D = json.loads(cf.o[C.CLE_DEBUTS])
    assert D['debuts'] == ['2026-12-15T19:00:00Z', '2026-12-15T20:00:00Z'] and set(D['fixtures']) == {'f1', 'f2', 'f3', 'f4'}
    M = json.loads(cf.o[C.PREFIXE + '2026-12.json'])
    assert M['f4']['comp'] == 'euroleague' and M['f1']['history'] == [{'t': '2026-12-15T18:00:00Z', 'home': 1.35, 'away': 3.3}]
    assert not C.fiable(M['f1'])                                           # pris 60 min avant : pas une clôture
    t1 = T0 + dt.timedelta(minutes=47)
    assert C.a_capturer(D, t1) == ['f1', 'f2', 'f4']                       # 20 h : pas encore
    assert C.avant(cf, api, t1, journal=lambda *_: None) == 'ok' and vus[-1]['fixtureIds'] == 'f1,f2,f4'
    M = json.loads(cf.o[C.PREFIXE + '2026-12.json'])
    assert M['f1']['history'][-1] == {'t': '2026-12-15T18:47:00Z', 'home': 1.3, 'away': 3.3} and C.fiable(M['f1'])
    assert len(M['f3']['history']) == 1
    C.enregistrer(M, FX, cfg, T0 + dt.timedelta(hours=2))                  # commencé : la clôture ne bouge plus
    assert M['f1']['history'][-1]['t'] == '2026-12-15T18:47:00Z'


def test_workflow_et_vocabulaire():
    w = (R_ / '.github' / 'workflows' / 'basket_cotes.yml').read_text(encoding='utf-8')
    nom = w.splitlines()[0]
    assert nom.startswith('name:') and ': ' not in nom[len('name: '):]
    assert '/scripts/cotes_basket.py' in w and '/scripts/oddspapi_v5.py' in w and "'programme' || inputs.mode" in w
    s = (R_ / 'scripts' / 'cotes_basket.py').read_text(encoding='utf-8')
    assert "PREFIXE = 'prive/basket/cotes/'" in s and 'site/' not in s.replace('prive/', '')
    k = (R_ / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert 'basketCotesAvant(env, (event && event.scheduledTime) || Date.now())' in k
