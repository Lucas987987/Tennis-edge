"""878 (11/12/2026, Lucas : mouvement de la cote, marge des books, ouverture contre résultat, surcoté / sous-coté) : les
infos de cotes de chaque joueur (accès Plus) — cote de référence jamais nommée, marge = moyenne des books sans nom ;
le fichier des matchs reste privé (coffre). Sans réseau."""
import datetime as dt
import gzip
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import bilan_cotes as BC  # noqa: E402
import marche_matchs as MM  # noqa: E402


def lignes():
    out = []
    for i in range(40):
        g = i % 4 != 0
        cw, cl = (1.40, 3.00) if g else (3.00, 1.40)
        ex = {'ow': 1.60 if g else 2.80, 'ol': 2.40 if g else 1.30, 'm': 6.0 if i % 2 else 4.0}   # Alpha : 1,60 → 1,40 (gagne), 1,30 → 1,40 (perd)
        out.append((dt.date(2026, 7, 1) + dt.timedelta(days=i), 'adam alpha' if g else 'bob beta', 'bob beta' if g else 'adam alpha',
                    cw, cl, 'Clay', 'C', ex))
    out.append((dt.date(2026, 9, 1), 'zed', 'yan', 1.9, 1.9, 'Hard', 'C', {'m': 2.0}))       # repère de marge du niveau
    return out


def test_infos_de_cotes():
    B = BC.calculer_cles(lignes(), dt.date(2026, 12, 1))
    a = B['adam alpha']
    mv = a['mouvement']
    assert mv['n'] == 40 and mv['baisse_pct'] == 75.0 and mv['hausse_pct'] == 25.0
    assert mv['baisse_forte'][:3] == [30, 30, 100.0] and mv['hausse_forte'][:3] == [10, 0, 0.0]
    o = a['ouverture']
    assert o[0] == 40 and o[1] == 30 and o[2] == 75.0 and o[3] < o[4]                  # annoncé ouverture < clôture
    n, moy, ref = a['marge']
    assert n == 40 and moy == 5.0 and ref < moy                                          # plus margé que le niveau
    e = a['ecart']
    assert e['n'] == 40 and e['v'] == 30 and e['pts'] > 0 and e['z'] > 0
    assert 'ecart' not in BC.calculer_cles(lignes()[:20], dt.date(2026, 12, 1))['adam alpha']   # moins de 30 : rien


def test_marche_matchs(tmp_path):
    (tmp_path / 'closing_lines').mkdir()
    (tmp_path / 'parts').mkdir()
    e = {'home': 'A', 'away': 'B', 'commence_time': '2026-07-10T12:00:00Z',
         'history': [{'t': '2026-07-09T10:00:00Z', 'home': 1.7, 'away': 2.2}, {'t': '2026-07-10T11:00:00Z', 'home': 1.5, 'away': 2.6}]}
    (tmp_path / 'closing_lines' / 'closing_lines_2026-07.jsonl').write_text(json.dumps({'uid': 'u1', 'entry': e}) + '\n')
    cb = lambda b, h, a: {'uid': 'u1', 'book': b, 'home': 'A', 'commence_time': '2026-07-10 12:00:00',   # noqa: E731
                          'home_curve': [['2026-07-10 10:00:00', h], ['2026-07-10 13:00:00', 9.0]], 'away_curve': [['2026-07-10 10:00:00', a]]}
    with open(tmp_path / 'parts' / 'hist_book_2026-07.jsonl', 'w') as f:
        for r in (cb('winamax.fr', 1.45, 2.50), cb('unibet.fr', 1.40, 2.60), cb('pinnacle', 1.50, 2.70), cb('betfair_ex_eu', 1.52, 2.80),
                  cb('bet365', 1.0, 1.0)):
            f.write(json.dumps(r) + '\n')
    doc = MM.construire(str(tmp_path))
    x = doc['u1']
    assert x['o'] == [1.7, 2.2] and x['nb'] == 2
    attendu = ((1 / 1.45 + 1 / 2.5 - 1) + (1 / 1.4 + 1 / 2.6 - 1)) / 2
    assert abs(x['m'] - 100 * attendu) < 0.01
    assert MM.main(['x', str(tmp_path)]) == 0
    with gzip.open(tmp_path / 'simulateur' / 'marche_matchs.json.gz', 'rt') as f:
        assert json.load(f) == doc
    assert BC.lire_marche(str(tmp_path)) == doc


def test_affichage_sans_nom():
    sys.path.insert(0, str(R / 'simulateur'))
    import pages_seo as PS
    I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
    i = I.index('// 877 (Lucas'); j = I.index('function rendAvantMatch(m){')
    for js in (PS.BC_JS, I[i:j]):
        for x in ('mouvement', 'ouverture', 'marge', 'ecart'):
            assert 'b.' + x in js, x
        bloc = js.split('\n', 4)[-1] if js is not PS.BC_JS else js
        for mot in (r'(?i)pinnacle', r'(?i)winamax', r'(?i)\bunibet', r'(?i)\bcotes?\b', r'(?i)\bodds\b', r'(?i)\bvalue\b', r'(?i)march[ée]'):
            assert not re.search(mot, bloc), mot


def test_branchements():
    c = (R / '.github' / 'workflows' / 'carte_valeur.yml').read_text(encoding='utf-8')
    assert 'python scripts/marche_matchs.py .' in c and 'coffre.py push --groupe marche' in c and 'coffre.py retirer --groupe marche' in c
    assert c.index('restore_curves.py') < c.index('marche_matchs.py')
    p = (R / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
    assert 'coffre.py pull --groupe marche' in p and p.index('coffre.py pull --groupe marche') < p.index('pages_seo.py . _site/algo')
    co = (R / 'scripts' / 'coffre.py').read_text(encoding='utf-8')
    assert "GROUPES['marche'] = ['simulateur/marche_matchs.json.gz']" in co
    m = (R / 'scripts' / 'maj_tennis_data.py').read_text(encoding='utf-8')
    assert "'avgw', 'avgl'" in m


def test_journal():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in J if str(x.get('paquet')) == '878']
    assert e and e[-1]['statut'] == 'site'
    for mot in ('cote', 'marché', 'pinnacle', 'value', 'clôture'):
        assert mot not in e[-1]['quoi'].lower()
