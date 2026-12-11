"""881 (11/12/2026, Lucas : « 1-2 ») : (1) les sets et les jeux de chaque joueur face à ce qu'annonçaient les prix
(2-0, 0-2, 3 sets, total et handicap de jeux), accès Plus, et tout le circuit pour comparer ; (2) une page publique
/tranches-favoris : la cote juste de l'algo tranche par tranche, et combien de fois le favori a vraiment gagné."""
import collections
import gzip
import json
import os
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import bilan_cotes as BC  # noqa: E402
import bilan_derives as BD  # noqa: E402
import pages_seo as P  # noqa: E402

INTERDITS = (r'(?i)\bcotes?\b', r'(?i)\bodds\b', r'(?i)\bvalue\b', r'(?i)pinnacle', r'(?i)march[ée]', r'(?i)\bparis?\b', r'(?i)\bbet',
             r'(?i)bookmaker', r'(?i)cl[ôo]ture')


def _o(c, princ=False):
    return {'ouverture': c, 'cloture': c, 'a_30min': c, 'points': 5, 'principale': princ}


def _marches(h20=2.5, a20=4.0, over3=2.6, ligne_j=21.5, ligne_h=-3.5):
    return {'handicap_sets -1.5': {'1': _o(h20), '2': _o(1.5)},
            'handicap_sets 1.5': {'1': _o(1.2), '2': _o(a20)},
            'total_sets 2.5': {'Over': _o(over3), 'Under': _o(1.45)},
            f'total_jeux {ligne_j:g}': {'Over': _o(1.9, True), 'Under': _o(1.9, True)},
            'total_jeux 25.5': {'Over': _o(3.2), 'Under': _o(1.3)},
            f'handicap_jeux {ligne_h:g}': {'1': _o(1.9, True), '2': _o(1.9, True)}}


def test_score():
    assert BD.score('6-4 6-3') == [(6, 4), (6, 3)]
    assert BD.score('6-4 3-6 7-6') == [(6, 4), (3, 6), (7, 6)]
    assert BD.score('4-6 6-3 2-6') == [(4, 6), (6, 3), (2, 6)]
    for s in ('6-4 2-1 ab.', '6-4 2-1 RET', '6-4 6-4 6-4', '6-4', '', None, '6-4 6-3 6-2 6-1 6-0'):
        assert BD.score(s) is None, s


def test_evenements_et_conventions():
    ev = BD.evenements(_marches(), [(6, 4), (6, 3)])                  # joueur 1 gagne 2-0, 19 jeux, +5
    assert ev['v20_h'][0] == 1 and ev['v20_a'][0] == 0 and ev['trois'][0] == 0
    assert abs(ev['v20_h'][1] - (1 / 2.5) / (1 / 2.5 + 1 / 1.5)) < 1e-9 and ev['v20_h'][2] == 2.5
    assert ev['v20_a'][2] == 4.0 and abs(ev['v20_a'][1] - (1 / 4.0) / (1 / 4.0 + 1 / 1.2)) < 1e-9
    assert ev['jeux'][:1] == (0,) and ev['jeux'][3] == 21.5 and ev['jeux'][4] == 19     # ligne principale, pas 25,5
    assert ev['hand_h'][0] == 1 and ev['hand_h'][3] == -3.5 and ev['hand_a'][0] == 0 and ev['hand_a'][3] == 3.5
    ev = BD.evenements(_marches(), [(4, 6), (6, 3), (3, 6)])          # joueur 2 gagne en 3 sets
    assert ev['v20_h'][0] == 0 and ev['v20_a'][0] == 0 and ev['trois'][0] == 1 and ev['jeux'][0] == 1
    ev = BD.evenements(_marches(ligne_j=20, ligne_h=-4), [(6, 4), (6, 4)])   # lignes entières tombées pile : écartées
    assert 'jeux' not in ev and 'hand_h' not in ev and 'v20_h' in ev


def test_prix_retenu():
    assert BD.prix({'cloture': None, 'a_30min': 1.8}) == 1.8 and BD.prix({'cloture': 2.0, 'a_30min': 1.8}) == 2.0
    assert BD.prix({'ouverture': 2.0}) is None and BD.prix(None) is None


class _R:
    def __init__(self):
        self.hist = collections.defaultdict(list)
        self.femmes = {'zoe zeta'}


def _ajoute(Rr, jour, h, a, niv, sc_h):
    kh, ka = h.lower(), a.lower()
    inv = ' '.join('-'.join(reversed(s.split('-'))) for s in sc_h.split())
    g = sum(1 for s in sc_h.split() if int(s.split('-')[0]) > int(s.split('-')[1])) == 2
    Rr.hist[kh].append((jour, niv, 'T', 'R1', 'd', a, ka, int(g), sc_h))
    Rr.hist[ka].append((jour, niv, 'T', 'R1', 'd', h, kh, int(not g), inv))


def _jeu(tmp, n=12, niv='C'):
    Rr, lignes_ = _R(), []
    for i in range(n):
        j = f'2026-11-{i + 1:02d}'
        adv = f'Opp {chr(97 + i)}x'
        sc = '6-3 6-2' if i % 3 else '3-6 6-4 6-4'
        _ajoute(Rr, j, 'Adam Alpha', adv, niv, sc)
        lignes_.append({'uid': f'u{i}', 'book': 'pinnacle', 'commence_time': j + 'T10:00:00Z', 'home': 'Adam Alpha', 'away': adv,
                        'marches': _marches()})
    _ajoute(Rr, '2026-11-20', 'Zoe Zeta', 'Ida Iota', 'I', '6-1 6-1')               # ITF : jamais
    lignes_.append({'uid': 'itf', 'book': 'pinnacle', 'commence_time': '2026-11-20T10:00:00Z', 'home': 'Zoe Zeta', 'away': 'Ida Iota', 'marches': _marches()})
    lignes_.append(dict(lignes_[0], book='autre', uid='u0b'))                         # autre book : jamais
    os.makedirs(tmp / 'parts', exist_ok=True)
    with gzip.open(tmp / 'parts' / 'hist_derives_2026-W45.jsonl.gz', 'wt', encoding='utf-8') as f:
        f.write('\n'.join(json.dumps(x) for x in lignes_[:6]) + '\n{pas du json\n')
    (tmp / 'parts' / 'hist_derives_2026-W46.jsonl').write_text('\n'.join(json.dumps(x) for x in lignes_[6:]), encoding='utf-8')
    return Rr


def test_par_joueur_et_circuit(tmp_path):
    Rr = _jeu(tmp_path)
    E = BD.lire(str(tmp_path))
    assert set(E) == {f'u{i}' for i in range(12)} | {'itf'}
    J, C = BD.depuis_racine(str(tmp_path), Rr)
    assert BD.depuis_racine.n == 12                                     # l'ITF est écartée
    a = J['adam alpha']
    assert a['n'] == 12 and a['depuis'] == '2026-11-01' and a['jusqu'] == '2026-11-12'
    assert a['v20']['c'][:3] == [12, 8, 66.7] and a['p02']['c'][:2] == [12, 0] and a['trois']['c'][:2] == [12, 4]
    assert a['v20']['tranches'] == [['2,20–3,00'] + a['v20']['c']]
    assert a['jeux']['ligne'] == 21.5 and 'tranches' not in a['jeux'] and a['hand']['ligne'] == -3.5
    assert 'zoe zeta' not in J and 'opp ax' not in J                    # un seul match : sous MIN_CASE
    assert set(C) == {'Challenger'} and C['Challenger']['v20']['c'][0] == 24 and C['Challenger']['trois']['c'][0] == 12
    assert C['Challenger']['hand']['ligne'] == -3.5                     # le côté qui rend des jeux


def test_fusionner():
    BCd = {'x': {'depuis': 2015, 'n': 40, 'tranches': [['1,25–1,50', 10, 7, 70.0, 68.0]]}}
    D = {'x': {'n': 12, 'depuis': '2026-10-21', 'jusqu': '2026-12-01'}, 'y': {'n': 11, 'depuis': '2026-10-25', 'jusqu': '2026-11-30'}}
    BD.fusionner(BCd, D)
    assert BCd['x']['derives']['n'] == 12 and BCd['x']['n'] == 40
    assert BCd['y']['n'] == 0 and BCd['y']['tranches'] == [] and BCd['y']['depuis'] == 2026 and BCd['y']['derives']['n'] == 11
    P.BC.clear(); P.BC.update(BCd)
    try:
        h = P.bloc_cotes('y', 'fr')
        assert '(11 matchs)' in h and 'en 2 sets, en 3 sets, sur les jeux' in h
    finally:
        P.BC.clear()


def test_circuit_vainqueurs():
    rows = [('ATP', 1.4, 2.9)] * 8 + [('ATP', 2.9, 1.4)] * 4 + [('WTA', 1.9, 1.9)] * 3
    c = BC.circuit_ml(rows)
    assert set(c) == {'ATP'}
    assert c['ATP'] == [['1,25–1,50', 12, 8, 66.7, round(100 * (1 / 1.4) / (1 / 1.4 + 1 / 2.9), 1)],
                        ['2,20–3,00', 12, 4, 33.3, round(100 * (1 / 2.9) / (1 / 1.4 + 1 / 2.9), 1)]]


def test_branchements_serveur():
    src = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert 'BDM.fusionner(BC, D_)' in src and "CIRCUIT_BC['vainqueurs'] = getattr(BCM.depuis_racine, 'circuit', {})" in src
    assert "os.path.join(dossier, '..', 'bilan_cotes', 'circuit.json')" in src
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    m = re.search(r'export const BILAN_COTES = /(.+?)/;', w)
    rx = re.compile(m.group(1).replace('\\/', '/'))
    for ok in ('/bc/a.json', '/bc/actuel.json', '/bc/circuit.json'):
        assert rx.match(ok), ok
    for ko in ('/bc/circuits.json', '/bc/ab.json', '/bc/../x.json'):
        assert not rx.match(ko), ko
    y = (R / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
    assert 'scripts/bilan_derives.py' in y and 'parts/hist_derives_*' in y


def test_page_joueur_js():
    js = P.BC_JS
    assert "fetch('/bc/circuit.json'" in js and 'var D=b.derives;if(D)' in js and 'Gagne 2-0' in js and 'Tout le circuit' in js
    for mot in INTERDITS[:-1]:                                          # « clôture » : déjà permis à l'accès Plus (875)
        assert not re.search(mot, js.replace("'co'+'te'", '').replace("'od'+'ds'", '')), mot


def test_carte_de_l_appli():
    I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
    i = I.index('// 881 : les sets et les jeux'); j = I.index('function remplirBC()', i)
    bloc = I[i:j]
    assert 'const Dv = b.derives;' in bloc and "dl(fr ? 'Gagne 2-0' : 'Wins 2-0', Dv.v20)" in bloc
    for mot in INTERDITS:
        assert not re.search(mot, bloc.split('\n', 1)[1]), mot


def _m(uid, h, a, p, g, c='CH', s='Hard', d='2026-11-10T12:00'):
    return {'uid': uid, 'home': h, 'away': a, 'circuit': c, 'debut': d, 'tournoi': 'T', 'surface': s,
            'premier': {'combinaison': {'p_home': p}}, 'reel': {'gagnant': g, 'interrompu': False}}


def test_tranches_cote_juste():
    M = [_m('1', 'A', 'B', 0.85, 'home'), _m('2', 'A', 'C', 0.30, 'home'), _m('3', 'B', 'C', 0.62, 'away'),
         _m('4', 'B', 'D', 0.51, 'home'), _m('5', 'C', 'D', 0.75, 'home')]
    T = P.tranches_cj(P.Site(M).matchs)
    assert [(x[0], x[2]) for x in T] == [('1,01–1,25', 1), ('1,25–1,50', 2), ('1,50–1,80', 1), ('1,80–2,00', 1)]
    assert T[1][4] == 0.5 and abs(T[1][3] - 0.725) < 1e-9               # 70 % (perdu) et 75 % (gagné)
    assert [x[1] for x in T] == ['1.01–1.25', '1.25–1.50', '1.50–1.80', '1.80–2.00']


def test_page_publique():
    M = [_m(str(i), 'A%d' % (i % 5), 'B%d' % (i % 7), 0.6 + 0.3 * (i % 2), 'home' if i % 3 else 'away',
            c=('ATP', 'WTA', 'CH')[i % 3], s=('Hard', 'Clay')[i % 2]) for i in range(90)]
    S = P.Site(M)
    for L in ('fr', 'en'):
        h = P.page_tranches_favoris(S, L)
        b = h[h.index('<h1>'):h.index('<footer')]
        assert ('La cote juste tient-elle ?' if L == 'fr' else 'Do the fair odds hold?') in b
        assert 'Challenger' in b and ('Terre battue' if L == 'fr' else 'Clay') in b and ('1,50–1,80' if L == 'fr' else '1.50–1.80') in b
        t = re.sub(r'(?i)cote juste|fair odds', '', b)
        for mot in INTERDITS:
            assert not re.search(mot, t), (L, mot)
    src = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert "_ecrire(d, 'tranches-favoris.html', page_tranches_favoris(S, L))" in src and 'f"{p}/tranches-favoris"' in src
    assert '/tranches-favoris\\"><b>{e(CJ[L][\'h1\'])}' in src
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "'records', 'tranches-favoris']" in w
    assert BC.NOMS_TRANCHES[:3] == tuple(x[2] for x in P.CJ_TRANCHES[:3])          # mêmes tranches que le bilan Plus


def test_journal():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in J if str(x.get('paquet')) == '881']
    assert e and e[-1]['statut'] == 'site'
    for mot in ('cote', 'marché', 'pinnacle', 'value', 'clôture'):
        assert mot not in e[-1]['quoi'].lower()
