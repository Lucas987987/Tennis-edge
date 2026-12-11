"""887 (11/12/2026, Lucas : « 3-4 ») : (3) dans la fiche d'un match de Grand Chelem, leur Grand Chelem (24 mois, set
décisif, ce tournoi : victoires, défaites, meilleur résultat), lu dans /pm/<lettre>.json ; (4) sur /records, les
curiosités des 24 derniers mois tirées du profil des matchs (joueurs actifs du circuit principal)."""
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import pages_seo as P  # noqa: E402
import profil_matchs as PM  # noqa: E402

I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
INTERDITS = (r'(?i)\bcotes?\b', r'(?i)\bodds\b', r'(?i)\bvalue\b', r'(?i)pinnacle', r'(?i)march[ée]', r'(?i)\bparis?\b', r'(?i)\bbet',
             r'(?i)bookmaker')


def _x(j, tn, tour, g, sc='6-4 6-4 6-4', niv='A', adv='adv'):
    return (j, niv, tn, tour, 'd', adv, adv, g, sc)


def test_profil_chelems():
    H = [_x('2026-01-20', 'Australian Open', 'R128', 1), _x('2025-06-08', 'French Open', 'F', 1),
         _x('2026-06-01', 'Roland Garros', 'R32', 0, '6-4 3-6 6-4 3-6 6-7'), _x('2026-07-01', 'Wimbledon', 'R64', 1)]
    H.sort(reverse=True)
    x = PM.profil_chelems(H)
    assert x['gc'] == [4, 3] and x['dec'] == [1, 0]
    assert x['ao'] == [1, 1, 'R128', '2026'] and x['rg'] == [2, 1, 'W', '2025'] and x['wb'] == [1, 1, 'R64', '2026'] and 'uo' not in x
    assert PM.profil_chelems([_x('2026-02-10', 'Rotterdam', 'QF', 1)]) == {}


class _R:
    def __init__(self):
        a = [_x(f'2026-{1 + i // 25:02d}-{1 + i % 25:02d}', 'T', 'R32', int(i % 4 > 0), '4-6 6-3 6-4' if i % 2 else '6-4 6-4', adv='o%d' % i) for i in range(50)]
        a += [_x('2026-01-20', 'Australian Open', 'F', 1)]
        b = [_x(f'2026-{1 + i // 25:02d}-{1 + i % 25:02d}', 'T', 'R32', int(i % 3 > 0), '4-6 6-3 6-4', adv='p%d' % i) for i in range(50)]
        c = [_x(f'2026-{1 + i // 25:02d}-{1 + i % 25:02d}', 'T', 'R32', 1, '4-6 6-3 6-4', niv='C', adv='q%d' % i) for i in range(50)]   # Challenger : pas actif ATP
        self.hist = {k: sorted(v, reverse=True) for k, v in (('adam alpha', a), ('bob beta', b), ('carl gamma', c))}
        self.femmes, self.bio = set(), {}
        self.noms = {'adam alpha': 'Adam Alpha', 'bob beta': 'Bob Beta', 'carl gamma': 'Carl Gamma'}


def test_fichier_pm_et_curiosites():
    vieux, vp = P.TOUS[0], P.PROFILS_M[0]
    try:
        P.TOUS[0] = _R()
        J = P.profils_json(P.TOUS[0])
        assert J['a']['adam alpha']['gs']['ao'] == [1, 1, 'W', '2026'] and 'gs' not in J['b']['bob beta']
        C = P.curiosites(P.TOUS[0], '2026-03-01')
        assert set(C) == {'ATP', 'WTA'} and not C['WTA']
        r1 = C['ATP']['r1']
        assert [z[0] for z in r1] == ['bob beta', 'adam alpha'] or [z[0] for z in r1] == ['adam alpha', 'bob beta']
        assert all(z[0] != 'carl gamma' for t in C['ATP'].values() for z in t)          # pas assez de matchs du circuit principal
        assert all(z[2] >= P.CUR_MIN[t] for t, L_ in C['ATP'].items() for z in L_)
    finally:
        P.TOUS[0], P.PROFILS_M[0] = vieux, vp
    src = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert "S.curiosites = curiosites(TOUS[0], jour) if TOUS[0] is not None else {}" in src
    assert 'id="curiosites-{c.lower()}"' in src and 'Curiosités des 24 derniers mois' in src and 'Curiosities of the last 24 months' in src


def test_fiche_grand_chelem():
    i = I.index("// 887 (Lucas : « 3-4 »)"); j = I.index('el.innerHTML', i)
    bloc = I[i:j]
    for x in ("'ao'", "'rg'", "'wb'", "'uo'", "En Grand Chelem", "Set décisif en Grand Chelem", "À Melbourne", "!/qualif/i.test("):
        assert x in bloc, x
    assert '${gsRows}${rows}' in I
    for mot in INTERDITS:
        assert not re.search(mot, bloc), mot


def test_journal():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in J if str(x.get('paquet')) == '887']
    assert e and e[-1]['statut'] == 'site'
    for mot in ('cote', 'marché', 'pinnacle', 'value', 'clôture'):
        assert mot not in e[-1]['quoi'].lower()
