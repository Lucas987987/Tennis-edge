"""761 : lancement du basket — deux matchs offerts par jour (règle fixe), version libre, % publiés figés."""
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import previsions as P  # noqa: E402


def M(i, comp, debut, p=60.0, statut='a_venir', dom='A', ext='B', **kw):
    return {'id': i, 'comp': comp, 'debut': debut, 'p_dom': p, 'score_dom': 80, 'score_ext': 75, 'statut': statut,
            'dom': {'code': dom, 'nom': dom}, 'ext': {'code': ext, 'nom': ext}, 'joueurs': {'dom': [{'id': 'x', 's': {}}], 'ext': []}, **kw}


def doc():
    return {'matchs': [M('U1', 'U', '2026-12-09T16:00Z', dom='C', ext='D'), M('E1', 'E', '2026-12-09T19:00Z', 90.0),
                       M('E2', 'E', '2026-12-09T19:45Z', 52.0, dom='C', ext='D'), M('E3', 'E', '2026-12-10T19:00Z'),
                       M('E0', 'E', '2026-12-07T19:00Z', statut='termine', pd=80, pe=70)],
            'equipes': {'E:A': {'v': 2, 'n': 10}, 'E:B': {'v': 3, 'n': 10}, 'E:C': {'v': 9, 'n': 10}, 'E:D': {'v': 8, 'n': 10}}}


def test_offerts_regle_fixe():
    d = doc()
    o = P.choisir_offerts(d, '2026-12-09T08:00Z')
    assert o == ['E2', 'E1']                                    # EuroLeague d'abord, plus belle affiche (C–D), jour le plus proche
    d['matchs'][2]['p_dom'] = 99.0                              # la confiance de l'algo ne change rien
    assert P.choisir_offerts(d, '2026-12-09T08:00Z') == ['E2', 'E1']
    assert P.choisir_offerts(d, '2026-12-09T20:00Z') == ['E3']  # plus de match ce jour-là → le suivant


def test_version_libre():
    d = doc()
    L = P.version_libre(d, ['E1', 'E2'])
    v = {m['id']: m for m in L['matchs']}
    assert L['acces'] == 'libre' and v['U1']['verrou'] and v['E3']['verrou']
    assert 'p_dom' not in v['U1'] and 'score_dom' not in v['E3'] and v['U1']['joueurs'] == {'dom': [], 'ext': []}
    assert v['E1']['p_dom'] == 90.0 and not v['E1'].get('verrou') and v['E0']['p_dom'] == 60.0   # offerts et matchs joués : tout
    assert d['matchs'][0]['p_dom'] == 60.0                      # le fichier complet n'est pas touché


def test_suivi_fige_et_bilan():
    d = doc()
    S = P.suivre(d, {}, '2026-12-09T08:00Z')
    assert {k for k in S if not k.startswith('_')} == {'U1', 'E1', 'E2', 'E3'} and S['E1']['p_dom'] == 90.0       # E0 joué avant le lancement : pas compté
    # le lendemain : E1 joué (le % recalculé a bougé, le % publié reste), E2 perdu par le favori
    d2 = doc()
    d2['matchs'][1].update(statut='termine', pd=85, pe=80, p_dom=70.0)
    d2['matchs'][2].update(statut='termine', pd=70, pe=80)
    S2 = P.suivre(d2, S, '2026-12-10T08:00Z')
    assert S2['E1']['p_dom'] == 90.0 and d2['matchs'][1]['p_publie'] == 90.0
    assert d2['bilan_direct'] == {'depuis': P.LANCEMENT, 'E': {'n': 2, 'ok': 1, 'annonce': 71.0}}


def test_page_libre():
    h = (R / 'algo/basket.html').read_text(encoding='utf-8')
    for x in ("D.acces === 'libre'", '🎁 Offert', '🔒 Score attendu et joueurs : Plus', '🔓 % gratuit avec un compte', "href=\"/#plus\"", 'Depuis le lancement', 'm.p_publie',
              '09 74 75 13 13', 'NOUVEAU'):
        assert x in h, x
    assert 'PRIVÉ' not in h


def test_offerts_stables_762():
    d = doc()
    S = {}
    assert sorted(P.offerts_stables(d, S, '2026-12-09T08:00Z')) == ['E1', 'E2']
    # 20 h 10 : E1 et E2 ont commencé ; ils restent offerts, et le lendemain a ses propres matchs offerts
    o = P.offerts_stables(d, S, '2026-12-09T20:10Z')
    assert set(o) == {'E1', 'E2', 'E3'} and S['_offerts']['2026-12-09'] == ['E2', 'E1']
    assert P.offerts_stables(d, S, '2026-12-14T08:00Z') == [] and S['_offerts'] == {}   # gardés 3 jours
    S2 = P.suivre(d, S, '2026-12-09T08:00Z')
    assert 'pd' not in S2.get('_offerts', {}) and set(d['bilan_direct']) == {'depuis'}


def test_commence_plus_verrouille_762():
    d = doc()
    L = P.version_libre(d, ['E1'], '2026-12-09T17:00Z')
    v = {m['id']: m for m in L['matchs']}
    assert not v['U1'].get('verrou') and v['U1']['p_dom'] == 60.0       # commencé à 16 h : le % d'avant-match se montre
    assert v['E2']['verrou'] and v['E3']['verrou']


def test_quatre_passages_762():
    w = (R / '.github/workflows/basket_quotidien.yml').read_text(encoding='utf-8')
    assert "cron: '23 6,12,16,22 * * *'" in w and 'group: basket-collecte' in w


def test_cote_juste_763():
    h = (R / 'algo/basket.html').read_text(encoding='utf-8')
    assert "const cj = pc => pc > 0.5 && pc < 99.5 ? dec(100 / pc, 2) : '—';" in h
    assert "const CJ = tx('cote juste', 'fair odds')" in h and h.count('${CJ} ${cj(') >= 6   # carte (×2), en-tête (×2), qui gagne, au moins N, liste (764 : bilingue)
