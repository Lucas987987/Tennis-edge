"""886 (11/12/2026, Lucas : « 1-4-5 ») : (1) la page de l'Open d'Australie 2027 — leur Grand Chelem en chiffres (24 mois,
set décisif, tous leurs matchs connus à Melbourne et leur meilleur résultat) et la cote juste de l'algo en Grand Chelem ;
(4) la cote juste tournoi par tournoi (page du tournoi, liste sur /tranches-favoris) ; (5) le contrôle des nouveautés
dans le journal de « Deploy Pages »."""
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import pages_seo as P  # noqa: E402
import profil_matchs as PM  # noqa: E402

INTERDITS = (r'(?i)\bcotes?\b', r'(?i)\bodds\b', r'(?i)\bvalue\b', r'(?i)pinnacle', r'(?i)march[ée]', r'(?i)\bparis?\b', r'(?i)\bbet',
             r'(?i)bookmaker')


def _x(j, tn, tour, g, sc='6-4 6-4 6-4'):
    return (j, 'A', tn, tour, 'd', 'Adv', 'adv', g, sc)


def test_profil_gc():
    H = [_x('2026-01-20', 'Australian Open', 'R128', 1), _x('2026-01-22', 'Australian Open', 'R64', 1),
         _x('2026-01-24', 'Australian Open', 'SF', 0, '6-4 3-6 6-4 3-6 4-6'),
         _x('2025-01-20', 'Australian Open', 'R128', 1), _x('2025-02-01', 'Australian Open', 'F', 1),
         _x('2026-05-30', 'Roland Garros', 'R32', 0, '6-4 3-6 6-4 3-6 6-7'), _x('2026-01-10', 'Australian Open', 'Q', 1),
         _x('2026-02-10', 'Rotterdam', 'QF', 1), _x('2026-06-30', 'Wimbledon', 'R64', 1, '6-4 2-1 ab.'),
         _x('2019-01-20', 'Australian Open', 'R32', 0)]
    H.sort(reverse=True)
    x = PM.profil_gc(H)
    assert x['gc'] == [6, 4] and x['dec'] == [2, 0]                       # 24 mois, qualifications et abandon écartés
    assert x['t'] == [6, 4] and x['best'] == 'W' and x['best_an'] == '2025'
    assert PM.profil_gc([]) == {} and 'best' not in PM.profil_gc([_x('2026-02-10', 'Rotterdam', 'QF', 1)])


class _R:
    def __init__(self):
        H = [_x('2026-01-20', 'Australian Open', 'R128', 1), _x('2025-02-01', 'Australian Open', 'F', 1)]
        self.hist = {'adam alpha': H}
        self.femmes, self.noms, self.bio = set(), {'adam alpha': 'Adam Alpha'}, {}


class _S:
    slugs_j = {}
    matchs = []


def test_bloc_open_australie():
    vieux, vj = P.TOUS[0], list(P.JOUEURS_JEU)
    try:
        P.TOUS[0] = _R()
        P.JOUEURS_JEU[:] = [{'n': 'Adam Alpha', 'c': 'ATP', 'r': 1, 'm': 2}]
        g = P.GRANDS_CHELEMS[0]
        assert g['tn_cle'] == 'australianopen' and g['ville']['fr'] == 'À Melbourne'
        h = P.bloc_gc_chiffres(g, _S(), 'fr')
        assert 'Leur Grand Chelem en chiffres' in h and 'Adam Alpha' in h and '<small>titre 2025</small>' in h and 'À Melbourne (meilleur)' in h
        assert 'In Melbourne (best)' in P.bloc_gc_chiffres(g, _S(), 'en') and 'title 2025' in P.bloc_gc_chiffres(g, _S(), 'en')
        for mot in INTERDITS:
            assert not re.search(mot, re.sub(r'(?i)cote juste|fair odds', '', h)), mot
    finally:
        P.TOUS[0] = vieux
        P.JOUEURS_JEU[:] = vj
    src = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert "{suivre}{bloc_gc_chiffres(g, S, L)}{bloc_gc_cote_juste(S, L)}" in src


def _m(uid, p, g, tn='T', d='2026-11-10T12:00'):
    return {'uid': uid, 'home': 'A' + uid, 'away': 'B' + uid, 'circuit': 'CH', 'debut': d, 'tournoi': tn, 'surface': 'Hard',
            'premier': {'combinaison': {'p_home': p}}, 'reel': {'gagnant': g, 'interrompu': False}}


def test_tournoi():
    ms = [_m(str(i), 0.7, 'home' if i % 4 else 'away') for i in range(24)]
    r = P.resume_cj(ms)
    assert r[0] == 24 and abs(r[1] - 18 / 24) < 1e-9 and abs(r[2] - 0.7) < 1e-9
    h = P.bloc_tournoi_cj(ms, 'fr')
    assert "La cote juste de l'algo a-t-elle tenu dans ce tournoi ?" in h and '75 %' in h and '/tranches-favoris' in h
    assert P.bloc_tournoi_cj(ms[:10], 'fr') == ''                           # sous 20 matchs jugés
    for mot in INTERDITS:
        assert not re.search(mot, re.sub(r'(?i)cote juste|fair odds', '', h)), mot
    S = P.Site(ms + [_m('x%d' % i, 0.6, 'home', tn='Autre', d='2026-11-20T12:00') for i in range(25)])
    page = P.page_tranches_favoris(S, 'fr')
    i, j = page.index('Tournoi par tournoi'), page.index('<footer')
    liste = page[i:j]
    assert liste.count('/tournoi/') == 2 and liste.index('Autre') < liste.index('>T 2026<')         # le plus récent d'abord
    src = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert "</b></p></div>{bloc_tournoi_cj(ms, L)}{blocs}" in src


def test_ao_cote_juste():
    S = P.Site([_m(str(i), 0.8, 'home', tn='Australian Open') for i in range(5)] + [_m('z', 0.8, 'home', tn='Rotterdam')])
    h = P.bloc_gc_cote_juste(S, 'fr')
    assert "En Grand Chelem, la cote juste de l'algo a-t-elle tenu ?" in h and '<td>5</td>' in h
    assert P.bloc_gc_cote_juste(P.Site([_m('z', 0.8, 'home', tn='Rotterdam')]), 'fr') == ''


def test_controle_sante(tmp_path):
    d = tmp_path / 'algo'
    (d / 'pm').mkdir(parents=True)
    (d / 'pm' / 'a.json').write_text('{"adam alpha": {"n": 12}, "abe": {"n": 10}}', encoding='utf-8')
    vieux = dict(P.SANTE), dict(P.BC), dict(P.EXTERNES), P.TOUS[0]
    try:
        P.SANTE.clear(); P.SANTE.update({'tennis_data': 100, 'lab': 0, 'sets_jeux': 3})
        P.BC.clear(); P.BC['x'] = {'grand_chelem': {'n': 1}}
        P.EXTERNES.clear(); P.TOUS[0] = None
        L = P.controle_sante(str(d))
        assert L[0].startswith('Contrôle des nouveautés : bilan face aux cotes 1 joueurs (tennis-data 100 lignes, nos relevés 0)')
        assert 'profil des matchs 2 joueurs dans 1 fichiers /pm' in L[0] and 'Grand Chelem 1 joueurs' in L[0] and 'tout le circuit non' in L[0]
        av = '\n'.join(L[1:])
        assert 'nos relevés ne sont reliés à aucun joueur' in av and 'circuit.json' in av and 'aucun script commun' in av
        assert all(x.startswith('::warning::') for x in L[1:])
        P.SANTE['lab'] = 50
        (tmp_path / 'bilan_cotes').mkdir()
        (tmp_path / 'bilan_cotes' / 'circuit.json').write_text('{}', encoding='utf-8')
        P.EXTERNES['js-0123456789ab.js'] = 'x'
        assert P.controle_sante(str(d))[1:] == []
    finally:
        P.SANTE.clear(); P.SANTE.update(vieux[0]); P.BC.clear(); P.BC.update(vieux[1]); P.EXTERNES.clear(); P.EXTERNES.update(vieux[2]); P.TOUS[0] = vieux[3]
    src = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert 'for l_ in controle_sante(dossier):' in src


def test_journal():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in J if str(x.get('paquet')) == '886']
    assert e and e[-1]['statut'] == 'site'
    for mot in ('cote', 'marché', 'pinnacle', 'value', 'clôture'):
        assert mot not in e[-1]['quoi'].lower()
