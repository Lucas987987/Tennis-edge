"""927 : la question « Bats la projection » (basket/nba/arena_proj_nba.py)."""
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket' / 'nba'))
import arena_proj_nba as AP  # noqa: E402


def j(i, pts, **k):
    return dict({'id': f'N:{i}', 'nom': f'J{i}', 's': {'points': [pts, pts - 8, pts + 8]}}, **k)


def doc(statut='a_venir', r=None, sans3=False):
    return {'matchs': [
        {'id': 'M1', 'statut': statut, 'offert': True, 'debut': '2026-12-15T00:30Z', 'dom': {'nom': 'Boston'}, 'ext': {'nom': 'Miami'},
         'joueurs': {'dom': ([] if sans3 else [dict(j(3, 26.4), **({'r': r} if r else {}))]) + [j(4, 30.0, incertain=1)], 'ext': [j(5, 22.0)]}},
        {'id': 'M2', 'statut': 'a_venir', 'debut': '2026-12-15T01:00Z', 'dom': {'nom': 'X'}, 'ext': {'nom': 'Y'},   # pas offert
         'joueurs': {'dom': [j(6, 35.0)], 'ext': []}}]}


def test_choix_regle_fixe():
    d = AP.construire(doc(), '2026-12-14T12:00Z')
    assert [(q['id'], q['jour'], q['v'], q['equipe'], q['adv']) for q in d['questions']] == [('pj:M1:N:3', '2026-12-15', 26.4, 'Boston', 'Miami')]


def test_suivi_puis_resultat():
    d = AP.construire(doc(), '2026-12-14T12:00Z')
    D = doc()
    D['matchs'][0]['joueurs']['dom'][0]['s']['points'][0] = 29.1                 # le rapport des blessures fait bouger
    d = AP.construire(D, '2026-12-14T23:50Z', d)
    assert len(d['questions']) == 1 and d['questions'][0]['v'] == 29.1
    d2 = AP.construire(doc('termine', r=[34, 31] + [0] * 16), '2026-12-15T05:00Z', d)
    assert d2['questions'][0]['reel'] == 31.0 and d2['questions'][0]['v'] == 29.1
    d3 = AP.construire(doc('termine', r=[0, 0] + [0] * 16), '2026-12-15T05:00Z', d)
    assert d3['questions'][0].get('annule') is True                            # pas entré en jeu
    d4 = AP.construire(doc(sans3=True), '2026-12-14T23:50Z', d)
    assert d4['questions'][0].get('annule') is True                            # annoncé absent ; pas de nouvelle question ce jour-là ?
    assert [q['id'] for q in d4['questions']] == ['pj:M1:N:3', 'pj:M1:N:5']      # une autre question remplace l'annulée


def test_vieilles_questions_retirees():
    vieux = {'questions': [{'id': 'pj:Z:N:1', 'jour': '2026-11-01', 'match': 'Z', 'joueur': 'N:1', 'v': 10, 'reel': 12}]}
    assert [q['id'] for q in AP.construire({'matchs': []}, '2026-12-14T12:00Z', vieux)['questions']] == []


def test_remplacante_jamais_dans_un_match_commence():
    D = doc()
    D['matchs'][0]['statut'] = 'annule'
    D['matchs'][1]['offert'] = True
    D['matchs'][1]['debut'] = '2026-12-15T03:00Z'
    ancien = {'questions': [{'id': 'pj:M1:N:3', 'jour': '2026-12-15', 'match': 'M1', 'joueur': 'N:3', 'v': 26.4}]}
    d = AP.construire(D, '2026-12-15T01:00Z', ancien)                          # M1 annulé ; M2 pas commencé : il remplace
    assert [q['id'] for q in d['questions']] == ['pj:M1:N:3', 'pj:M2:N:6']
    D['matchs'][1]['debut'] = '2026-12-15T00:45Z'                               # M2 déjà commencé : aucune remplaçante
    assert [q['id'] for q in AP.construire(D, '2026-12-15T01:00Z', ancien)['questions']] == ['pj:M1:N:3']


def test_931_brouillon_x():
    import datetime as dt
    sys.path.insert(0, str(R / 'basket'))
    import post_nba_joueurs as PJ
    A = {'questions': [{'id': 'pj:M1:N:3', 'jour': '2026-12-15', 'debut': '2026-12-15T00:30Z', 'nom': 'Jayson Tatum', 'equipe': 'Boston',
                        'adv': 'Miami', 'v': 27.5},
                       {'id': 'pj:M0:N:1', 'jour': '2026-12-14', 'debut': '2026-12-13T00:30Z', 'nom': 'X', 'v': 10, 'reel': 12}]}
    t = PJ.texte_arena(A, dt.datetime(2026, 12, 14, 16, tzinfo=dt.timezone.utc))
    assert 'Tatum (Boston) contre Miami' in t and '27,5 points' in t and '/arena?source=x' in t
    assert not PJ.PO.mots_interdits(t)
    assert PJ.texte_arena(A, dt.datetime(2026, 12, 15, 1, tzinfo=dt.timezone.utc)) is None    # commencé
    assert PJ.texte_arena({}, dt.datetime(2026, 12, 14, 16, tzinfo=dt.timezone.utc)) is None
