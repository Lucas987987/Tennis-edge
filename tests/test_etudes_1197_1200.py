"""1197 : scénario du match NBA (aucun critère retenu) ; 1198 : combinaisons Europe (aucune affichée) ; 1200 : fantôme des
joueurs EuroLeague / EuroCup (coffre privé, journal en nombres)."""
import datetime as dt
import json
import os
import sys

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ('basket', 'basket/nba'):
    if os.path.join(R, d) not in sys.path:
        sys.path.insert(0, os.path.join(R, d))


def test_1197_verdict_suit_la_regle():
    import etude_scenario_match_nba as S
    import etude_tables_joueur_nba as T
    X = json.load(open(S.SORTIE, encoding='utf-8'))
    assert X['paquet'] == 1197 and X['regle'].startswith('RÈGLE') and X['retenus'] == []
    for k, v in X['jugement_1'].items():
        assert v['passe_1'] is bool(T.passe(v)), k
    assert len(X['site']['scenarios']) == 15 and S.case([0, 4], [3.0, -9.0]).tolist() == [0, 14]


def test_1198_verdict_suit_la_regle():
    import etude_combinaisons_europe as C
    X = json.load(open(C.SORTIE, encoding='utf-8'))
    assert X['paquet'] == 1198 and X['regle'].startswith('RÈGLE')
    for comp, Rc in X['jugement_1'].items():
        for k, v in Rc.items():
            ok = (v['n'] >= C.MIN_JUGE and v['gain'] >= 0.002 and v['z'] > 2 and v['pire_tranche_candidat'] <= 3.0
                  and 0.75 <= v['couverture_80'] <= 0.85 and 0.45 <= v['couverture_50'] <= 0.55)
            assert v['affichee'] is ok, (comp, k)
    assert X['affichees'] == {'E': [], 'U': []}
    # décision de Lucas (30/12/2026) : affichées quand même, sauf EuroCup rebonds + passes
    A = C.actifs()
    assert {c: sorted(v['combos']) for c, v in A.items()} == {'E': sorted(C.COMBOS), 'U': ['pts_pas', 'pts_reb', 'pts_reb_pas']}


def test_1198_joueur_et_site():
    import numpy as np
    import etude_combinaisons_europe as C
    import etude_lois_joueur_europe as LE
    A = C.actifs()
    v2 = np.zeros(18)
    for k, x in dict(minutes=26, t2_tentes=7, t3_tentes=5, lf_tentes=3, rebonds=5, passes=3, points=15).items():
        v2[LE.IXE[k]] = x
    t, l = C.site_joueur(A['U'], v2, {'t3': 0.37, 't2': 0.53, 'lf': 0.78})
    assert set(t) == set(l) == {'pts_reb_pas', 'pts_reb', 'pts_pas'}
    for k, tab in t.items():
        assert all(0 <= p <= 1 for p in tab) and all(b <= a for a, b in zip(tab, tab[1:]))
        c, b8, h8, un, b5, h5 = l[k]
        assert un == 1 and b8 <= b5 <= h5 <= h8 and b8 <= c <= h8
    src = open(os.path.join(R, 'basket', 'previsions.py'), encoding='utf-8').read()
    assert 'C98.site_joueur(' in src and "e['c'] = t1173[(i, pid)]['_c']" in src


class Coffre:
    def __init__(self):
        self.d = {}

    def get(self, k):
        return self.d.get(k)

    def put(self, k, v, content_type=None):
        self.d[k] = v


def _joueur(i, pts):
    return {'id': f'E:{i}', 'nom': 'X', 's': {'points': [pts, pts - 5, pts + 5, 1, pts - 2, pts + 2]},
            't': {'points': [round(max(0.0, 1 - n / (2 * pts)), 4) for n in range(1, 40)]}}


def test_1200_fantome_europe_fige_puis_juge():
    import fantome_joueurs_europe as F
    import radar_reperes_nba as RN
    t0 = dt.datetime(2027, 1, 8, 15, 0, tzinfo=dt.timezone.utc)
    debut = (t0 + dt.timedelta(hours=3)).isoformat()
    J = [_joueur(i, 10 + i) for i in range(12)]
    doc = {'genere_le': t0.isoformat(), 'questions_comp': {},
           'matchs': [{'id': 'E-1', 'comp': 'E', 'statut': 'a_venir', 'debut': debut, 'joueurs': {'dom': J[:6], 'ext': J[6:]}}]}
    cf = Coffre()
    cf.put(F.RE.CLE_DOC, json.dumps(doc).encode())
    lignes = []
    assert F.passage(cf, t0, journal=lignes.append) == 'ok'
    mois = json.loads(cf.get(f'{F.PREFIXE}2027-01.json'))
    assert list(mois) == ['E-1'] and mois['E-1']['comp'] == 'E' and len(mois['E-1']['j']) == 12
    # le match est joué : feuille (18 valeurs), jugé au passage suivant
    v18 = lambda p: [30, p] + [0] * 16  # noqa: E731
    for c, L in (('dom', J[:6]), ('ext', J[6:])):
        for j in L:
            j['r'] = v18(int(j['s']['points'][0]) + 1)
    doc['matchs'][0].update(statut='termine')
    doc['genere_le'] = (t0 + dt.timedelta(hours=6)).isoformat()
    cf.put(F.RE.CLE_DOC, json.dumps(doc).encode())
    lignes = []
    F.passage(cf, t0 + dt.timedelta(hours=6), journal=lignes.append)
    B = json.loads(cf.get(F.CLE_BILAN))['bilan']
    assert B['E']['points']['n'] == 12 and B['E']['points']['dans_80'] == 12 and B['U']['points']['n'] == 0
    assert any(l.startswith('Fantôme joueurs EuroLeague · points : 12 joueurs') for l in lignes)
    for l in lignes:                                         # journal public : aucun « x,y % », aucun nom
        assert '%' not in l and 'X' not in l.split(':')[0][-3:]
    assert RN is not None


def test_1200_workflow_et_stats_nba_intactes():
    import fantome_joueurs_nba as FN
    src = open(os.path.join(R, '.github', 'workflows', 'basket_quotidien.yml'), encoding='utf-8').read()
    assert 'python basket/fantome_joueurs_europe.py' in src
    assert 'pts_reb_pas' in FN.STATS                          # le bilan Europe ne laisse pas ses statistiques au NBA
