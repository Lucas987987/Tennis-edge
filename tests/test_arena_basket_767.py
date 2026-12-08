"""767 : le basket dans l'Arena — le petit fichier arena/basket.json (basket/arena_basket.py) et son branchement."""
import json
import pathlib
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import arena_basket as A  # noqa: E402


def M(i, comp, debut, p=60.0, statut='a_venir', dom='A', ext='B', **kw):
    return {'id': i, 'comp': comp, 'debut': debut, 'p_dom': p, 'score_dom': 80, 'score_ext': 75, 'statut': statut,
            'dom': {'code': dom, 'nom': 'Club ' + dom}, 'ext': {'code': ext, 'nom': 'Club ' + ext},
            'joueurs': {'dom': [{'id': 'x', 's': {}}], 'ext': []}, **kw}


def doc():
    return {'matchs': [M('U1', 'U', '2026-12-09T16:00Z', dom='C', ext='D'), M('E1', 'E', '2026-12-09T19:00Z', 90.0),
                       M('E2', 'E', '2026-12-09T19:45Z', 52.0, dom='C', ext='D'), M('E3', 'E', '2026-12-10T19:00Z'),
                       M('E4', 'E', '2026-12-10T19:30Z', dom='C', ext='D'), M('E5', 'E', '2026-12-10T20:00Z', dom='A', ext='D'),
                       M('E0', 'E', '2026-12-07T19:00Z', 55.0, statut='termine', pd=80, pe=91),
                       M('E9', 'E', '2026-12-06T19:00Z', 70.0, statut='termine', pd=77, pe=77)],
            'equipes': {'E:A': {'v': 2, 'n': 10}, 'E:B': {'v': 3, 'n': 10}, 'E:C': {'v': 9, 'n': 10}, 'E:D': {'v': 8, 'n': 10}}}


def test_forme_du_fichier_arena():
    d = doc()
    avant = json.dumps(d, sort_keys=True)
    suivi = {'E0': {'comp': 'E', 'debut': '2026-12-07T19:00Z', 'p_dom': 48.5, 'pd': 80, 'pe': 91}, '_offerts': {'2026-12-09': ['E2', 'E1']}}
    F = A.version_arena(d, suivi, ['E2', 'E1'], '2026-12-09T08:00Z')
    assert json.dumps(d, sort_keys=True) == avant                # le fichier complet n'est pas touché
    v = {m['id']: m for m in F['matchs']}
    e1 = v['E1']
    assert e1 == {'id': 'E1', 'comp': 'E', 't': 1796842800, 'h': 'Club A', 'a': 'Club B', 'tournoi': 'EuroLeague',
                  'statut': 'a_venir', 'niveau': 0.5, 'p_h': 0.9, 'offert': True}
    assert v['U1']['tournoi'] == 'EuroCup' and 'offert' not in v['U1'] and v['U1']['niveau'] == 1.0   # U:C, U:D inconnues : 0,5 + 0,5
    # joué : vainqueur du score, % PUBLIÉ avant le match (suivi), score
    assert (v['E0']['statut'], v['E0']['g'], v['E0']['score'], v['E0']['p_h']) == ('termine', 2, '80-91', 0.485)
    # score à égalité (erreur de source) : jamais de vainqueur ; sans suivi : le % d'avant-match recalculé
    assert 'g' not in v['E9'] and 'score' not in v['E9'] and v['E9']['p_h'] == 0.7
    # rien de lourd ni de privé : ni joueurs ni scores attendus
    assert all(set(m) <= {'id', 'comp', 't', 'h', 'a', 'tournoi', 'statut', 'niveau', 'p_h', 'offert', 'g', 'score'} for m in F['matchs'])
    assert len(json.dumps(F)) < 3000


def test_offerts_prevus_meme_regle_que_le_basket():
    d = doc()
    # le 9 est décidé (E2, E1) ; le 10 ne l'est pas encore : la même règle fixe désigne E4 (C–D) puis E5 (A–D)
    assert A.offerts_prevus(d, ['E2', 'E1'], '2026-12-09T08:00Z') == {'E2', 'E1', 'E4', 'E5'}
    v = {m['id']: m for m in A.version_arena(d, {}, ['E2', 'E1'], '2026-12-09T08:00Z')['matchs']}
    assert v['E4'].get('offert') and v['E5'].get('offert') and 'offert' not in v['E3']
    for m in d['matchs']:                                        # la confiance de l'algo n'y change rien
        m['p_dom'] = 99.0 if m['id'] == 'E3' else 50.0
    assert A.offerts_prevus(d, ['E2', 'E1'], '2026-12-09T08:00Z') == {'E2', 'E1', 'E4', 'E5'}
    np = pytest.importorskip('numpy')                            # previsions.py a besoin de numpy
    assert np is not None
    import previsions as P
    assert A.N_OFFERTS == P.N_OFFERTS
    d = doc()
    assert set(P.choisir_offerts(d, '2026-12-09T20:00Z')) == A.offerts_prevus(d, [], '2026-12-09T20:00Z')   # le 10 seul reste
    assert set(P.choisir_offerts(d, '2026-12-09T08:00Z')) <= A.offerts_prevus(d, [], '2026-12-09T08:00Z')


def test_envoi_au_coffre_jamais_bloquant():
    class Coffre:
        def __init__(self):
            self.x = {}

        def put(self, k, data, content_type=None):
            self.x[k] = (data, content_type)

    c = Coffre()
    assert A.envoyer(c, doc(), {}, ['E2', 'E1'], '2026-12-09T08:00Z') is True
    assert list(c.x) == ['arena/basket.json'] and not A.CLE_ARENA.startswith('site/')   # hors de site/ : jamais public
    assert len(json.loads(c.x['arena/basket.json'][0])['matchs']) == 8

    class Casse:
        def put(self, *a, **k):
            raise RuntimeError('coffre')

    assert A.envoyer(Casse(), doc(), {}, [], '2026-12-09T08:00Z') is False


def test_branchement():
    js = (R / 'workers' / 'algo' / 'arena.js').read_text(encoding='utf-8')
    assert "['basket', 'arena/basket.json']" in js and 'export function candidatsBasket' in js and 'BASKET_N = 2' in js
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "'arena/basket.json'" not in w and '/arena/basket.json' not in w      # aucune route publique vers ce fichier
    html = (R / 'algo' / 'arena.html').read_text(encoding='utf-8')
    assert '🏀' in html and "basket les soirs d'EuroLeague" in html and 'basketball on EuroLeague' in html


def test_previsions_envoie_le_fichier_arena():
    """basket/previsions.py envoie le petit fichier de l'Arena à chaque passage."""
    assert 'arena_basket.envoyer(r2, doc, suivi, offerts, maintenant)' in (R / 'basket' / 'previsions.py').read_text(encoding='utf-8')
