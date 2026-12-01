"""Paquet 589 — sélection privée de l'algo : réussite mesurée, garde-fou Pinnacle, bandes de cote, combiné, suivi."""
import datetime as dt
import os
import sys

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, '..', 'simulateur'))

import selection_du_jour as SD  # noqa: E402

T0 = dt.datetime(2026, 12, 1, 9, 0, tzinfo=dt.timezone.utc)


def _R():
    R = SD.Reussite()
    for rub in ('victoire', 'jeux', 'aces'):
        for b, reel in ((0.52, 0.50), (0.57, 0.60), (0.62, 0.62), (0.67, 0.64), (0.72, 0.74), (0.77, 0.77), (0.82, 0.86)):
            for i in range(100):
                R.ajouter(rub, 'CH', b, i < reel * 100)
    return R


def _m(uid, h, a, p, heure=14, **kw):
    m = {'uid': uid, 'home': h, 'away': a, 'p_home': p, 'circuit': 'CH', 'tournoi': 'T',
         'debut_utc': f'2026-12-01T{heure}:00:00+00:00', 'fiabilite': {'niveau': 'normal'},
         'lignes_algo': {'total_plus_20.5': 0.62, 'total_plus_21.5': 0.55},
         'feuille_prevue': [{'aces': 4.0}, {'aces': 3.0}], 'feuille_fourchette': [{'aces': [1, 8]}, {'aces': [1, 6]}]}
    m.update(kw)
    return m


def _closing(h, a, ch, ca):
    return {'commence_time': '2026-12-01T14:00:00Z', 'home': h, 'away': a, 'history': [{'home': ch, 'away': ca}]}


def test_reussite_mesuree_et_seuil_de_100_cas():
    R = _R()
    assert R.mesuree('victoire', 'CH', 0.58) == (0.6, 100)
    assert R.mesuree('victoire', 'ATP', 0.58) == (0.6, 100)        # repli tous circuits
    assert R.mesuree('victoire', 'CH', 0.97) is None


def test_victoire_garde_fou_pinnacle_et_bande():
    R = _R()
    doc = {'matchs': [_m('a', 'Ana A', 'Bob B', 0.60), _m('b', 'Cid C', 'Dan D', 0.62), _m('c', 'Eva E', 'Fay F', 0.58),
                      _m('d', 'Gus G', 'Hal H', 0.61, fiabilite={'niveau': 'fragile'}), _m('e', 'Ivy I', 'Joy J', 0.64, verrou=True)]}
    closing = {'1': _closing('Ana A', 'Bob B', 1.60, 2.45),            # même favori, prix dans la bande, algo ≤ Pinnacle (609) : gardé
               '2': _closing('Cid C', 'Dan D', 2.10, 1.75),            # Pinnacle a l'autre favori : écarté
               '3': _closing('Eva E', 'Fay F', 1.30, 3.80)}            # cote 1,30 : hors bande
    S = SD.selectionner(doc, R, closing, T0)
    assert [x['uid'] for x in S['victoire']] == ['a'] and S['victoire'][0]['pari'] == 'Ana A gagne'
    assert S['matchs_eligibles'] == 3                                   # fragile et commencé exclus


def test_peu_de_matchs_exclu_et_jeux_aces_dans_la_bande():
    R = _R()
    doc = {'matchs': [_m('a', 'Ana A', 'Bob B', 0.60), _m('b', 'Cid C', 'Dan D', 0.62)]}
    S = SD.selectionner(doc, R, {}, T0, documentation={'b': [200, 12]})
    assert S['matchs_eligibles'] == 1 and not S['victoire']
    for x in S['jeux'] + S['aces']:
        assert 1.5 <= x['cote_juste'] <= 2.0


def test_combine_deux_matchs_cote_vers_2():
    R = _R()
    doc = {'matchs': [_m('a', 'Ana A', 'Bob B', 0.72, lignes_algo={}, feuille_prevue=None),
                      _m('b', 'Cid C', 'Dan D', 0.72, lignes_algo={}, feuille_prevue=None)]}
    # 609 : Pinnacle ≈ 72,5 %, au-dessus de l'algo (72 %) : les jambes Victoire restent possibles
    closing = {'1': _closing('Ana A', 'Bob B', 1.35, 3.55), '2': _closing('Cid C', 'Dan D', 1.35, 3.55)}
    c = SD.selectionner(doc, R, closing, T0)['combine']
    assert c and {x['uid'] for x in c['jambes']} <= {'a', 'b'} and len({x['uid'] for x in c['jambes']}) == 2
    assert 1.85 <= c['cote_juste'] <= 2.3


def test_aces_loi_et_lignes():
    loi = SD.loi_aces([{'aces': 4.0}, {'aces': 3.0}], [{'aces': [1, 8]}, {'aces': [1, 6]}])
    assert abs(loi[0] - 7.0) < 1e-9 and loi[1] > loi[0]
    assert 0.4 < SD.p_plus(loi, 6.5) < 0.7 and SD.p_plus(loi, 2.5) > SD.p_plus(loi, 10.5)


def test_suivi_juge_et_clv():
    sel = {'victoire': [{'rubrique': 'victoire', 'uid': 'a', 'home': 'Ana A', 'away': 'Bob B', 'pari': 'Ana A gagne',
                         'reussite': 0.6, 'cote_pinnacle': 1.80}],
           'jeux': [{'rubrique': 'jeux', 'uid': 'a', 'home': 'Ana A', 'away': 'Bob B', 'pari': 'plus de 20,5 jeux', 'reussite': 0.62}],
           'aces': [{'rubrique': 'aces', 'uid': 'a', 'home': 'Ana A', 'away': 'Bob B', 'pari': 'moins de 7,5 aces dans le match',
                     'reussite': 0.6}]}
    res = {'matchs': [{'uid': 'a', 'home': 'Ana A', 'away': 'Bob B', 'debut': '2026-12-01T14:00', 'circuit': 'CH',
                       'reel': {'gagnant': 'home', 'score': '6-4 3-6 6-3', 'interrompu': None,
                                'feuille': [{'aces': 5}, {'aces': 4}]}}]}
    J = SD.juger(sel, res, {'1': _closing('Ana A', 'Bob B', 1.60, 2.45)})
    assert [(j['rubrique'], j['gagne']) for j in J] == [('victoire', True), ('jeux', True), ('aces', False)]
    assert J[0]['clv'] == round(1.80 / 1.60 - 1, 4)
    B = SD.bilan(J)
    assert B['victoire']['n'] == 1 and not B['victoire']['conclusion_possible']


def test_prive_et_journal_en_comptes():
    src = open(os.path.join(ICI, '..', 'simulateur', 'selection_du_jour.py'), encoding='utf-8').read()
    assert "PREFIXE = 'prive/selection/'" in src and 'create_only=True' in src
    assert 'print(txt' not in src                                       # le détail ne passe jamais par le journal Actions
    w = open(os.path.join(ICI, '..', '.github', 'workflows', 'pronostics_quotidien.yml'), encoding='utf-8').read()
    assert w.index('selection_du_jour.py . --telegram') < w.index('pronostics_prives.py public .')
