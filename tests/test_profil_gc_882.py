"""882 (11/12/2026, Lucas : « 1-2-3-4 ») : (1) le bilan de chaque joueur en Grand Chelem (accès Plus) et le Grand
Chelem dans le tableau de tout le circuit ; (2) les jeux du 1er set (accès Plus) ; (3) le profil des matchs, public
(1er set gagné ou perdu, tie-breaks, set décisif, lendemain d'un long match), des résultats seulement."""
import collections
import datetime as dt
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import bilan_cotes as BC  # noqa: E402
import bilan_derives as BD  # noqa: E402
import pages_seo as P  # noqa: E402
import profil_matchs as PM  # noqa: E402

INTERDITS = (r'(?i)\bcotes?\b', r'(?i)\bodds\b', r'(?i)\bvalue\b', r'(?i)pinnacle', r'(?i)march[ée]', r'(?i)\bparis?\b', r'(?i)\bbet',
             r'(?i)bookmaker')


def test_grand_chelem_reconnu():
    for t in ('Australian Open', 'French Open', 'Roland Garros', 'US Open', 'Wimbledon'):
        assert BC.est_gc(t), t
    assert not BC.est_gc('US Open', 'Q') and not BC.est_gc('Australian Open Asia-Pacific Wildcard Playoff')
    assert not BC.est_gc('BNP Paribas Open') and not BC.est_gc('')


def test_bilan_en_grand_chelem():
    L = []
    for i in range(12):
        L.append((dt.date(2025, 1, 15 + i % 10), 'adam alpha', 'x%d' % i, 1.3, 3.5, 'Hard', 'A', {'gc': True}))
    for i in range(12):
        L.append((dt.date(2025, 3, 1 + i), 'adam alpha', 'y%d' % i, 1.6, 2.4, 'Hard', 'A', {}))
    L.append((dt.date(2025, 3, 20), 'z', 'adam alpha', 1.2, 4.5, 'Hard', 'A', {'gc': True}))
    b = BC.calculer_cles(L, dt.date(2026, 12, 11))['adam alpha']
    G = b['grand_chelem']
    assert G['n'] == 13 and G['favori'][:3] == [12, 12, 100.0] and G['outsider'] is None
    assert G['tranches'] == [['1,25–1,50'] + G['favori']]
    assert G['hors']['favori'][:2] == [12, 12]
    assert 'grand_chelem' not in BC.calculer_cles(L[12:], dt.date(2026, 12, 11))['adam alpha']


def test_source_et_circuit(tmp_path):
    import csv
    import gzip
    h = tmp_path / 'historique'
    h.mkdir()
    with gzip.open(h / 'tennis_data.csv.gz', 'wt', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(['date', 'circuit', 'vainqueur', 'perdant', 'psw', 'psl', 'tournoi', 'surface'])
        for i in range(12):
            w.writerow(['2025-01-%02d' % (i + 13), 'ATP', 'Alpha A.', 'Beta B.', '1.3', '3.6', 'Australian Open', 'Hard'])
        w.writerow(['2025-02-01', 'ATP', 'Alpha A.', 'Beta B.', '1.3', '3.6', 'Rotterdam', 'Hard'])
    S = BC.lire_source(str(h / 'tennis_data.csv.gz'))
    assert S[0][8] == 'Australian Open' and S[0][:4] == (dt.date(2025, 1, 13), 'ATP', 'Alpha A.', 'Beta B.')
    A = BC.lignes_source(S, {'adam alpha': 'Adam Alpha'}, set())
    assert A[0][7] == {'gc': True} and A[-1][7] == {}
    b = BC.depuis_racine(str(tmp_path), {'adam alpha': 'Adam Alpha'}, set())
    assert b['adam alpha']['grand_chelem']['n'] == 12
    c = BC.depuis_racine.circuit
    assert c['ATP Grand Chelem'][0][:3] == ['1,25–1,50', 12, 12] and c['ATP'][0][:2] == ['1,25–1,50', 13] and 'WTA Grand Chelem' not in c


def test_jeux_du_1er_set():
    M = {'total_jeux_set1 9.5': {'Over': {'cloture': 1.8, 'principale': True}, 'Under': {'cloture': 2.0, 'principale': True}},
         'total_jeux_set1 10': {'Over': {'cloture': 2.5}, 'Under': {'cloture': 1.5}}}
    ev = BD.evenements(M, [(7, 6), (6, 2)])
    assert ev['set1'][0] == 1 and ev['set1'][3] == 9.5 and ev['set1'][4] == 13
    assert BD.evenements(M, [(6, 3), (6, 2)])['set1'][0] == 0
    M = {'total_jeux_set1 9': {'Over': {'cloture': 1.9, 'principale': True}, 'Under': {'cloture': 1.9, 'principale': True}}}
    assert 'set1' not in BD.evenements(M, [(6, 3), (6, 2)])          # ligne entière tombée pile
    assert 'set1' in BD.TYPES and 'set1' in BD._cote({'set1': (1, 0.5, 1.9, 9.5, 10)}, 'a')


def _h(j, g, sc):
    return (j, 'C', 'T', 'R32', 'd', 'Adv', 'adv', g, sc)


def test_profil():
    H = []
    for i in range(12):                                   # 1er set gagné : 10 victoires sur 12
        H.append(_h(f'2026-0{1 + i // 6}-{1 + 2 * (i % 6):02d}', int(i < 10), '6-4 6-4' if i < 10 else '6-4 3-6 6-7'))
    for i in range(10):                                   # 1er set perdu : 3 retours sur 10, tous en 3 sets
        H.append(_h(f'2026-05-{1 + 2 * i:02d}', int(i < 3), '4-6 6-3 6-2' if i < 3 else '4-6 2-6'))
    H.append(_h('2026-05-02', 1, '6-1 6-1'))              # le lendemain d'un set décisif (05-01)
    H.append(_h('2026-06-01', 1, '6-1 2-0 ab.'))          # abandon : écarté
    H.append(_h('2023-01-01', 1, '6-1 6-1'))              # hors de la fenêtre de 24 mois
    H.sort(reverse=True)
    x = PM.profil(H)
    assert x['n'] == 23 and x['depuis'] == '2026-01-01'
    assert x['p1'] == [13, 11] and x['r1'] == [10, 3]
    assert 'dec' not in x and 'tb' not in x and 'lend' not in x      # 5, 2 et 1 cas : sous MIN
    assert PM.decisif([(6, 4), (3, 6), (7, 6)]) and PM.decisif([(6, 4), (3, 6), (6, 4), (4, 6), (7, 5)])
    assert not PM.decisif([(6, 4), (6, 3)]) and not PM.decisif([(6, 4), (3, 6), (6, 4), (6, 1)])
    assert PM.sets_du('6-4 2-1 ab.') is None and PM.profil([]) is None


class _R:
    def __init__(self, H, fem=False):
        self.hist = {'eve eta': H}
        self.femmes = {'eve eta'} if fem else set()
        self.noms = {'eve eta': 'Eve Eta'}


def test_bloc_public():
    H = [_h(f'2026-{1 + i // 20:02d}-{1 + i % 20:02d}', int(i % 3 > 0), ('6-4 3-6 7-6' if i % 2 else '7-6 6-4') if i % 3 else '4-6 6-7')
         for i in range(60)]
    H.sort(reverse=True)
    vieux = P.TOUS[0]
    try:
        P.TOUS[0] = _R(H, fem=True)
        fr, en = P.bloc_profil_matchs('eve eta', 'fr'), P.bloc_profil_matchs('eve eta', 'en')
        assert 'Le profil de ses matchs' in fr and 'Combien de fois Eve Eta gagne-t-elle le match après avoir gagné le 1er set ?' in fr and 'tie-break' in fr
        assert 'How her matches go' in en and 'Her 60 matches' in en and 'How often does Eve Eta win the match after winning the first set?' in en
        for h in (fr, en):
            for mot in INTERDITS:
                assert not re.search(mot, h), mot
        assert P.bloc_profil_matchs('personne', 'fr') == ''
        P.TOUS[0] = None
        assert P.bloc_profil_matchs('eve eta', 'fr') == ''
    finally:
        P.TOUS[0] = vieux
    src = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert 'scripts/profil_matchs.py' in (R / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
    assert '{bloc_cotes(PSA.cle(nom), L)}{bloc_profil_matchs(PSA.cle(nom), L, nom)}' in src and '{bloc_cotes(k, L)}{bloc_profil_matchs(k, L, nom)}' in src


def test_js_plus():
    js = P.BC_JS
    assert 'var GC=b.grand_chelem;' in js and 'En Grand Chelem, tranche par tranche' in js and "'ATP Grand Chelem','WTA Grand Chelem'" in js
    assert "D.set1?li(fr?'1er set : plus de jeux que la ligne'" in js
    I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
    i = I.index('// 882 : un match de Grand Chelem'); j = I.index('function remplirBC()', i)
    assert 'b.grand_chelem' in I[i:j] and 'Dv.set1' in I[i:j]
    for mot in INTERDITS:
        assert not re.search(mot, I[i:j].split('\n', 1)[1]), mot


def test_journal():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in J if str(x.get('paquet')) == '882']
    assert e and e[-1]['statut'] == 'site'
    for mot in ('cote', 'marché', 'pinnacle', 'value', 'clôture'):
        assert mot not in e[-1]['quoi'].lower()
