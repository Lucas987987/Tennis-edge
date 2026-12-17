"""599 : section « Confiance du jour » — la sélection privée rangée dans site/algo/selection_admin.json, servie au seul
administrateur (/selection.json) ; textes écrits côté Python, la page publique n'en contient aucun ; états des paris."""
import datetime as dt
import json
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(ICI, '..')
sys.path.insert(0, os.path.join(R, 'simulateur'))
import selection_du_jour as SD  # noqa: E402

T = dt.datetime(2026, 12, 1, 15, 0, tzinfo=dt.timezone.utc)


def _x(rub, uid, pari, debut='2026-12-01T14:00:00+00:00', **kw):
    x = {'rubrique': rub, 'uid': uid, 'debut': debut, 'circuit': 'CH', 'tournoi': 'T', 'home': 'Ana A', 'away': 'Bob B',
         'pari': pari, 'p_algo': 0.6, 'reussite': 0.61, 'n_reussite': 223, 'cote_juste': 1.64}
    x.update(kw)
    return x


def _S(jour='2026-12-01'):
    return {'jour': jour, 'victoire': [_x('victoire', 'a', 'Ana A gagne', cote_pinnacle=1.76, p_pinnacle=0.54)],
            'jeux': [_x('jeux', 'b', 'moins de 21,5 jeux', debut='2026-12-01T18:00:00+00:00')],
            'aces': [], 'combine': {'jambes': [_x('aces', 'a', 'plus de 3,5 aces dans le match', score=0.8, aces_prevus=6.1),
                                               _x('jeux', 'b', 'moins de 21,5 jeux', score=0.8,
                                                  debut='2026-12-01T18:00:00+00:00')],
                                    'reussite': 0.64, 'cote_juste': 1.56}}


RES = {'matchs': [{'uid': 'a', 'home': 'Ana A', 'away': 'Bob B', 'debut': '2026-12-01T14:00', 'circuit': 'CH',
                   'reel': {'gagnant': 'home', 'score': '6-4 6-3', 'interrompu': None, 'feuille': [{'aces': 3}, {'aces': 4}]}}]}


class FauxR2:
    def __init__(self):
        self.m = {}

    def put(self, k, data, **kw):
        self.m[k] = data


def test_vue_etats_textes_et_historique():
    hier = dict(_S('2026-11-30'), combine=None)
    V = SD.vue_site(_S(), {'victoire': {'n': 3, 'reussis': 2, 'annonce_pct': 60.0, 'reel_pct': 66.7, 'clv_moyenne_pct': 1.5,
                                        'conclusion_possible': False}}, True, [hier, _S()], RES, {}, T)
    assert V['figee'] and V['titre'].startswith("🎯 Sélection privée de l'algo — 01/12")
    vic, jeux, aces, comb = V['blocs']
    # 1055 (17/12/2026, Lucas : « les cotes s'affichent ici ») : « cote 1,76 », le nom de la référence n'est plus affiché
    assert vic['lignes'][0]['etat'] == 'ok' and vic['lignes'][0]['chips'][2:] == ['cote 1,76', '54 % sans marge']
    assert vic['lignes'][0]['jauge'] == {'pct': 61, 'texte': '61 %', 'legende': 'réussite'} and vic['compte'] == '1 choix'
    assert jeux['lignes'][0]['etat'] == 'attente' and aces['vide'] and not aces['lignes']
    assert [l['etat'] for l in comb['lignes']] == ['ok', 'attente'] and comb['etat'] == 'attente'
    assert comb['total']['texte'] == '64 %' and comb['total']['valeur'] == 'cote juste 1,56' and comb['combine']
    assert [r['texte'] for r in V['resume']] == ['1 réussi', '2 à venir']             # victoire réussie ; jeux et combiné à venir
    sv = V['suivi'][0]
    assert sv['score'] == '2/3' and sv['reel'] == 66.7 and sv['annonce'] == 60.0 and sv['clv'] == 'CLV +1,50 %'
    assert sv['note'] == '3/30 avant de conclure'
    assert len(V['historique']) == 1 and V['historique'][0]['jour'] == '30/11'          # aujourd'hui exclu
    hj = V['historique'][0]
    assert hj['resume'] == '1/1 réussis · 1 non jugés' and (hj['ok'], hj['ko'], hj['nul'], hj['score']) == (1, 0, 1, '1/1')


def test_publier_vue_montre_la_selection_figee():
    r2, actuelle = FauxR2(), dict(_S(), victoire=[])
    assert SD.publier_vue(r2, actuelle, {}, [_S()], RES, {}, T)
    V = json.loads(r2.m[SD.CLE_VUE])
    assert V['figee'] and V['blocs'][0]['lignes']                      # la figée, pas la sélection recalculée
    SD.publier_vue(r2, actuelle, {}, [], RES, {}, T)
    assert not json.loads(r2.m[SD.CLE_VUE])['figee']
    assert SD.CLE_VUE == 'site/algo/selection_admin.json'


def test_worker_administrateur_seul():
    w = open(os.path.join(R, 'workers', 'algo', 'worker.js'), encoding='utf-8').read()
    assert "'/selection.json': 'selection_admin.json'" in w
    assert "chemin === '/site_admin.json' || chemin === '/selection.json' ? (admin ? RESERVES[chemin] : null)" in w
    assert "'selection_admin.json'" not in w.split('export const PUBLICS')[1].split('};')[0]


def test_page_sans_vocabulaire_des_paris():
    h = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()
    assert 'id="confiance" aria-labelledby="cf-h" class="interne" hidden' in h
    i = h.index('// 01/12/2026 (paquet 599, Lucas)')
    bout = h[i:h.index('// 23/11/2026 (paquet 380)', i)].lower()
    for mot in ('pinnacle', 'cote', 'marché', 'pari', 'odds', 'mise'):
        assert mot not in bout.replace('paquet', ''), mot
    for k in ('cf_titre:', 'cf_sous:'):
        for seg in h.split(k)[1:3]:
            assert 'cote' not in seg[:160].lower() and 'pinnacle' not in seg[:160].lower()
    assert 'chargerSelection();' in h[h.index('function chargerInterne(){'):h.index('function chargerInterne(){') + 900]


def test_604_resultat_et_lien():
    res = {'matchs': [
        {'uid': 'a', 'home': 'Ana A', 'away': 'Bob B', 'debut': '2026-12-01T14:00',
         'reel': {'gagnant': 'home', 'score': '6-4 6-3', 'interrompu': None, 'feuille': [{'aces': 3}, {'aces': 4}]}},
        {'uid': 'b', 'home': 'Ana A', 'away': 'Bob B', 'debut': '2026-12-01T18:00', 'reel': {'gagnant': 'away', 'score': '6-4 2-1', 'interrompu': 'abandon'}}]}
    S = _S()
    S['aces'] = [_x('aces', 'a', 'plus de 5,5 aces dans le match')]
    V = SD.vue_site(S, {}, True, [S], res, {}, T)
    vic, jeux, aces, comb = V['blocs']
    assert vic['lignes'][0]['uid'] == 'a' and vic['lignes'][0]['resultat'] == 'Ana A gagne · 6-4 6-3'
    assert aces['lignes'][0]['resultat'] == '7 aces (3 + 4) · 6-4 6-3' and aces['lignes'][0]['etat'] == 'ok'
    assert jeux['lignes'][0]['resultat'] == 'Abandon · 6-4 2-1' and jeux['lignes'][0]['etat'] == 'nul'
    assert V['lien'] == 'Voir le match →'
    x = _x('jeux', 'a', 'moins de 21,5 jeux')
    assert SD.resultat_du_pari(x, {m['uid']: m for m in res['matchs']}) == ('19 jeux · 6-4 6-3', False)
    assert SD.resultat_du_pari(_x('jeux', 'zz', 'moins de 21,5 jeux'), {}) is None
    h = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()
    assert 'data-cfuid="${esc(l.uid)}"' in h and "a[data-cfuid]" in h and 'class="cf-res' in h


def test_606_variante_algo_sous_pinnacle():
    import selection_du_jour as S6
    cand = [dict(_x('victoire', 'a', 'Ana A gagne', cote_pinnacle=1.7, p_pinnacle=0.58), p_algo=0.55, score=0.6),
            dict(_x('victoire', 'b', 'Ana A gagne', cote_pinnacle=1.6, p_pinnacle=0.60), p_algo=0.66, score=0.62)]
    vieux = S6.candidats_victoire
    S6.candidats_victoire = lambda M, R, idx, bande=True: cand
    try:
        v = S6.variante([], None, {})
    finally:
        S6.candidats_victoire = vieux
    assert [x['uid'] for x in v] == ['a'] and v[0]['rubrique'] == 'variante'           # algo ≤ Pinnacle seulement
    sel = dict(_S(), variante=v)
    J = SD.juger(sel, RES, {})
    assert [(j['rubrique'], j['gagne']) for j in J if j['rubrique'] == 'variante'] == [('variante', True)]
    B = SD.bilan(J)
    assert B['variante']['n'] == 1 and not B['variante']['conclusion_possible']
    V = SD.vue_site(sel, B, True, [sel], RES, {}, T)
    bv = V['blocs'][-1]
    assert bv['titre'].startswith('🧪 Variante') and bv['a_part'] and bv['lignes'][0]['etat'] == 'ok'
    assert 'variante' not in [r['etat'] for r in V['resume']] and [r['texte'] for r in V['resume']] == ['1 réussi', '2 à venir']
    assert any(s['titre'] == '🧪 Variante' for s in V['suivi'])
    txt = SD.message(sel, B, T)
    assert '🧪 Variante « algo sous Pinnacle »' in txt and 'algo 55 %' in txt
    src = open(os.path.join(R, 'simulateur', 'selection_du_jour.py'), encoding='utf-8').read()
    assert 'RÈGLE FIGÉE AVANT TOUT' in src and 'plus de variante à part' in src          # 609 : devenue la règle


def test_609_victoire_sans_les_cas_algo_au_dessus_de_pinnacle():
    R_ = SD.Reussite()
    for b, reel in ((0.57, 0.60), (0.62, 0.62), (0.67, 0.64)):
        for i in range(100):
            R_.ajouter('victoire', 'CH', b, i < reel * 100)
    def m(uid, p):
        return {'uid': uid, 'home': uid + ' A', 'away': uid + ' B', 'p_home': p, 'circuit': 'CH', 'tournoi': 'T',
                'debut_utc': '2026-12-01T14:00:00+00:00'}
    clo = {k: {'commence_time': '2026-12-01T14:00:00Z', 'home': k + ' A', 'away': k + ' B',
               'history': [{'home': 1.62, 'away': 2.45}]} for k in ('haut', 'bas')}   # Pinnacle ≈ 60 % pour A
    idx = SD.index_pinnacle(clo)
    C = SD.candidats_victoire([m('haut', 0.665), m('bas', 0.58)], R_, idx)
    assert [x['uid'] for x in C] == ['bas']                       # 66,5 % > Pinnacle : écarté ; 58 % ≤ Pinnacle : gardé
    src = open(os.path.join(R, 'simulateur', 'selection_du_jour.py'), encoding='utf-8').read()
    assert "if pf > q:" in src and "L'ÉTUDE A TRANCHÉ" in src


def test_filtres_victoire_644():
    """644 : la rubrique Victoire vide dit combien de matchs chaque filtre a écartés."""
    k = {}
    SD.candidats_victoire([], None, {}, compte=k)
    assert k == {'matchs': 0}
    assert SD.filtres_txt(k).startswith('Aucun match éligible')
    t = SD.filtres_txt({'matchs': 12, 'sans_cote': 7, 'algo_dessus': 3, 'hors_bande': 2})
    assert t == "12 matchs éligibles : 7 sans cote Pinnacle, 3 l'algo au-dessus de Pinnacle, 2 cote hors 1,50–2,00."
    assert SD.filtres_txt({'matchs': 1}) == '1 match éligible : aucun écarté.'
    R_ = SD.Reussite()
    for i in range(100):
        R_.ajouter('victoire', 'CH', 0.67, i < 64)
        R_.ajouter('victoire', 'CH', 0.57, i < 60)
    clo = {'haut': {'commence_time': '2026-12-01T14:00:00Z', 'home': 'haut A', 'away': 'haut B', 'history': [{'home': 1.62, 'away': 2.45}]}}
    M = [{'uid': u, 'home': u + ' A', 'away': u + ' B', 'p_home': p, 'circuit': 'CH', 'tournoi': 'T', 'debut_utc': '2026-12-01T14:00:00+00:00'}
         for u, p in (('haut', 0.665), ('sans', 0.58))]
    k = {}
    assert SD.candidats_victoire(M, R_, SD.index_pinnacle(clo), compte=k) == []
    assert k == {'matchs': 2, 'algo_dessus': 1, 'sans_cote': 1}


def test_aces_comptes_dans_les_simulations_648():
    """648 : P(total d'aces > X,5) = part des simulations au-dessus (stats_plus) ; la loi ne sert plus qu'à défaut."""
    sv = [0.99, 0.95, 0.9, 0.8, 0.65, 0.5, 0.35, 0.22, 0.12, 0.05]
    loi = SD.loi_aces([{'aces': 3.0}, {'aces': 3.0}], [{'aces': [1, 6]}, {'aces': [1, 6]}])
    assert SD.p_aces(sv, loi, 5.5) == 0.5 and SD.p_aces(sv, loi, 12.5) == 1e-6 and SD.p_aces(sv, loi, -0.5) == 1 - 1e-6
    assert SD.p_aces(None, loi, 5.5) == SD.p_plus(loi, 5.5)
    R_ = SD.Reussite()
    for b in (0.5, 0.55, 0.6, 0.65, 0.7):
        for i in range(120):
            R_.ajouter('aces', 'CH', b + 0.01, i < (b + 0.03) * 120)
    m = {'uid': 'u', 'home': 'A', 'away': 'B', 'circuit': 'CH', 'tournoi': 'T', 'debut_utc': '2026-12-03T14:00:00+00:00',
         'feuille_prevue': [{'aces': 3.0}, {'aces': 3.0}], 'feuille_fourchette': [{'aces': [1, 6]}, {'aces': [1, 6]}],
         'stats_plus': {'aces': {'match': sv}}}
    C = SD.candidats_aces([m], R_, filtre=lambda p: True)
    assert C and C[0]['source_aces'] == 'simulations'
    assert 'aces_plus' in open(os.path.join(R, 'simulateur', 'apres_match.py'), encoding='utf-8').read()
