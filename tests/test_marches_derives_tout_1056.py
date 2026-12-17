"""1056 (17/12/2026, Lucas : « On doit garder toutes les informations que l'on relève sur les côtes..ça peut toujours
servir ») — scripts/marches_derives.resumer garde TOUS les marchés de la réponse historique : clés historiques inchangées
(total_sets, handicap_sets, total_jeux, handicap_jeux, total_jeux_set1), slug stable du nom pour les autres (total_aces,
participant_1_total_games, total_tie_breaks, tie_break_first_set…), marketId inconnu gardé sous marche_<id>. Les
lecteurs (bilan_derives, etude_marches_derives, rattrapage, fetch_book_curves) donnent les mêmes résultats qu'avant."""
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'scripts'))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))
import marches_derives as MD  # noqa: E402

DEBUT = dt.datetime(2026, 12, 17, 14, 0)
ms = lambda d: str(int(d.replace(tzinfo=dt.timezone.utc).timestamp() * 1000))  # noqa: E731
with open(os.path.join(ICI, '..', 'marches_oddspapi.json'), encoding='utf-8') as f:
    TABLE = json.load(f)                      # la vraie table /markets (lue seulement)


def _mid(nom, h, period=None):
    for k, v in TABLE.items():
        if v['marketName'] == nom and v['handicap'] == h and (period is None or v.get('period') == period):
            return k, v
    raise KeyError((nom, h))


def serie(mid, oid, pts):
    return {ms(DEBUT - dt.timedelta(minutes=m)): {'marketId': int(mid), 'outcomeId': int(oid), 'price': p, 'mainLine': ml}
            for m, p, ml in pts}


def _issue(nom, h, i=0, period=None):
    k, v = _mid(nom, h, period)
    return k, sorted(v['outcomes'], key=int)[i]


def _donnees():
    S = {}

    def ajoute(nom, h, i, pts, period=None):
        k, o = _issue(nom, h, i, period)
        S[f"{k}-{o}"] = serie(k, o, pts)
    ajoute('Total Games Over Under', 22.5, 0, [(600, 1.90, True), (400, 1.88, True), (100, 1.85, True)])
    ajoute('Total Games Over Under', 22.5, 1, [(600, 1.92, True), (100, 1.97, True)])
    ajoute('Total Games First Set', 9.5, 0, [(300, 1.80, True)])
    ajoute('Game Handicap', 0.0, 0, [(300, 1.95, False)])
    ajoute('Total Aces', 6.5, 0, [(500, 1.83, True), (-30, 4.0, True)])           # -30 : après le début, jamais compté
    ajoute('Total Aces', 6.5, 1, [(500, 1.95, True)])
    ajoute('Participant 1 Total Games', 10.5, 0, [(200, 2.10, False)])
    ajoute('Total Tie Breaks', 0.5, 0, [(200, 1.70, True)])
    ajoute('Tie Break First Set', 0.0, 0, [(200, 3.10, True)])
    ajoute('Game Handicap First Set', 0.0, 1, [(200, 1.90, True)])
    ajoute('Winner', 0.0, 0, [(800, 1.72, True)])
    k1, _ = next((k, v) for k, v in TABLE.items() if v['marketName'] == 'Correct Score' and '12883' in v['outcomes'])
    S['cs1'] = serie(k1, '12883', [(200, 3.5, True)])                               # 2:0 (deux sets gagnants)
    S['cs2'] = serie('12887', '12887', [(200, 5.0, True)])                          # 3:0 (trois sets gagnants)
    S['inconnu'] = serie('99999991', '424242', [(100, 1.5, True)])                  # marketId hors table : gardé
    return {'odds': {'pinnacle': S}}


def test_tous_les_marches_gardes_cles_historiques_inchangees():
    r = MD.resumer(_donnees(), 'pinnacle', TABLE, DEBUT)
    # clés historiques : exactement les mêmes qu'avant le 1056
    for k in ('total_jeux 22.5', 'total_jeux_set1 9.5', 'handicap_jeux 0'):
        assert k in r, k
    assert r['total_jeux 22.5']['Over']['cloture'] == 1.85 and r['total_jeux 22.5']['Under']['a_6h'] == 1.92 == r['total_jeux 22.5']['Under']['a_2h']
    assert r['total_jeux 22.5']['Under']['cloture'] == 1.97
    # nouveaux marchés : slug stable + ligne
    attendu = {'total_aces 6.5', 'participant_1_total_games 10.5', 'total_tie_breaks 0.5', 'tie_break_first_set',
               'game_handicap_first_set 0', 'winner', 'correct_score', 'marche_99999991'}
    assert attendu <= set(r), set(r) - attendu
    a = r['total_aces 6.5']
    assert a['Over']['cloture'] == 1.83 and a['Over']['points'] == 2 and a['Under']['a_2h'] == 1.95
    assert set(r['correct_score']) == {'2:0', '3:0'}                                 # deux tables, issues distinctes
    assert r['marche_99999991'] == {'424242': {'ouverture': 1.5, 'ouverture_t': '2026-12-17T12:20:00Z', 'a_6h': None,
                                               'a_2h': None, 'a_30min': 1.5, 'cloture': 1.5, 'points': 1,
                                               'principale': True}}
    assert set(r['winner']) == {'1'}
    json.dumps(MD.ligne('u', 'f', 'pinnacle', {'home': 'A'}, DEBUT, r))             # sérialisable
    assert MD.a_derives(r) and MD.n_derives(r) == 3
    assert not MD.a_derives({'total_aces 6.5': {}, 'winner': {}}) and MD.n_derives({'winner': {}}) == 0


def test_cle_marche_periode_collision_et_inconnus():
    T = {'1': {'marketName': 'Total Games Over Under', 'handicap': 22.5, 'outcomes': {'1': 'Over', '2': 'Under'}},
         '3': {'marketName': 'Odd Even', 'handicap': 0.0, 'period': 'result', 'outcomes': {'3': 'Odd'}},
         '5': {'marketName': 'Odd Even', 'handicap': 0.0, 'period': 'p1', 'outcomes': {'5': 'Odd'}},
         '7': {'marketName': 'Total Aces', 'handicap': 6.5, 'outcomes': {'7': 'Over'}},
         '9': {'marketName': 'Exact Sets', 'handicap': 0.0, 'outcomes': {'9': '2'}}}
    assert MD.cle_marche(T, 1, 2) == ('total_jeux 22.5', 'Under')
    assert MD.cle_marche(T, 3, 3) == ('odd_even', 'Odd')                              # même nom sur deux périodes
    assert MD.cle_marche(T, 5, 5) == ('odd_even_p1', 'Odd')
    assert MD.cle_marche(T, 7, 8) == ('total_aces 6.5', '8')                          # issue inconnue : son identifiant
    assert MD.cle_marche(T, 9, 9) == ('exact_sets', '2')                              # ligne nulle unique : pas de ligne
    assert MD.cle_marche(T, 404, 1) == ('marche_404', '1')
    assert MD.slug_marche('Participant 1 Total Games') == 'participant_1_total_games'
    # deux marketId qui tombent sur la même clé et la même issue : le second est gardé à part, jamais écrasé
    T2 = {'1': {'marketName': 'Foo', 'handicap': 0.0, 'outcomes': {'1': 'Yes'}},
          '2': {'marketName': 'Foo', 'handicap': 0.0, 'outcomes': {'2': 'Yes'}}}
    d = {'odds': {'b': {'x': serie('1', '1', [(100, 1.5, True)]), 'y': serie('2', '2', [(100, 2.5, True)])}}}
    r = MD.resumer(d, 'b', T2, DEBUT)
    assert sorted(r) == ['foo', 'foo~2'] and r['foo']['Yes']['cloture'] == 1.5 and r['foo~2']['Yes']['cloture'] == 2.5


def test_lecteurs_inchanges(tmp_path):
    """bilan_derives : mêmes événements, et pour un même match la ligne gardée reste la plus riche en marchés HISTORIQUES ;
    etude_marches_derives : mêmes événements avec ou sans les nouvelles clés."""
    import bilan_derives as BD
    import etude_marches_derives as EM
    r = MD.resumer(_donnees(), 'pinnacle', TABLE, DEBUT)
    hist = {k: v for k, v in r.items() if MD.a_derives({k: 1})}
    sets = [(6, 4), (7, 6)]
    assert BD.evenements(r, sets) == BD.evenements(hist, sets)
    # deux lignes du même match : A (3 marchés historiques), B (2 historiques + beaucoup d'autres) → A, comme avant
    A = {'uid': 'u1', 'book': 'pinnacle', 'commence_time': '2026-12-17T14:00:00Z', 'home': 'A', 'away': 'B', 'marches': hist}
    autres = {f'total_aces {i}.5': {} for i in range(40)}
    B = dict(A, marches=dict({k: hist[k] for k in list(hist)[:2]}, **autres))
    (tmp_path / 'parts').mkdir()
    (tmp_path / 'parts' / 'hist_derives_2026-W51.jsonl').write_text(json.dumps(A) + '\n' + json.dumps(B) + '\n',
                                                                   encoding='utf-8')
    assert BD.lire(str(tmp_path))['u1']['marches'] == hist
    # étude des marchés dérivés : seules les clés historiques sont lues
    D = {'u1': {'commence_time': '2026-12-17T14:00:00Z', 'marches': r}}
    D2 = {'u1': {'commence_time': '2026-12-17T14:00:00Z', 'marches': hist}}
    J = {'u1': ('2026-12-17T14:00:00Z', 'A', 'B', {'2-0': 0.4, '2-1': 0.2, '1-2': 0.2, '0-2': 0.2}, '2026-12-17T08:00:00Z')}
    L = {'u1': {'lignes': {'total_plus_22.5': 0.48, 'handicap_favori_1.5': 0.5, 'favori': 'home'}, 'fige_le': 'x'}}
    sans_fn = lambda E: [tuple(v for v in e if not callable(v)) for e in E]  # noqa: E731
    avec, sans = sans_fn(EM.evenements(D, J, L)), sans_fn(EM.evenements(D2, J, L))
    assert avec == sans and any(e[3] for e in avec)                                 # total_jeux 22.5 bien lu


def test_fetch_et_rattrapage_comptent_comme_avant():
    src = open(os.path.join(ICI, '..', 'scripts', 'fetch_book_curves.py'), encoding='utf-8').read()
    assert 'if marches_derives.a_derives(md):' in src
    src = open(os.path.join(ICI, '..', 'scripts', 'rattrapage_derives.py'), encoding='utf-8').read()
    assert 'if md.a_derives(res):' in src
    src = open(os.path.join(ICI, '..', 'scripts', 'marches_derives.py'), encoding='utf-8').read()
    assert "'Total Aces': 'total_aces'" in src and '1056 (17/12/2026' in src
