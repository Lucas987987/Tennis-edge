"""1037 (Lucas, 16/12/2026 : « construis la carte, la courbe », « en direct ») — le prix de chaque joueur en direct pour
la carte « Son passé à ce prix » (accès Plus) : courbe de la référence de l'ouverture au dernier relevé avant le début,
tranche du moment, mouvement ; écrit hors du dépôt, servi à l'accès Plus seulement ; la page n'écrit aucun mot interdit."""
import datetime as dt
import json
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import prix_direct as PD  # noqa: E402

N = dt.datetime(2026, 12, 16, 9, 0, tzinfo=dt.timezone.utc)


def ligne(book, h, a, debut='2026-12-16T13:00:00Z', uid='u1', home='Juan Cruz Martin Manzano', away='Andrea Colombo', tour='ATP Challenger Guanzate'):
    return json.dumps({'uid': uid, 'book': book, 'home': home, 'away': away, 'tournament': tour, 'commence_time': debut,
                       'home_curve': h, 'away_curve': a})


def pts(vals, depart='2026-12-15T17:00:00Z', pas=15):
    t = dt.datetime.fromisoformat(depart.replace('Z', '+00:00'))
    return [[(t + dt.timedelta(minutes=pas * i)).isoformat().replace('+00:00', 'Z'), v] for i, v in enumerate(vals)]


def test_courbe_tranche_mouvement():
    h = pts([1.58, 1.58, 1.60, 1.62, 1.65, 1.71])
    a = pts([2.40, 2.40, 2.35, 2.30, 2.25, 2.18])
    L = [ligne('pinnacle', h, a), ligne('bet365', pts([1.6] * 6), pts([2.3] * 6)),
         ligne('pinnacle', h, a, uid='u2', debut='2026-12-16T08:00:00Z'),                 # 1041 : commencé, gardé (figé)
         ligne('pinnacle', h, a, uid='u3', debut='2026-12-30T08:00:00Z'),                 # trop loin
         ligne('pinnacle', h, a, uid='u4', tour='ATP Challenger Guanzate Doubles')]
    C = PD.courbes(L, N)
    assert sorted(C) == ['u1', 'u2']
    doc = PD.construire({'u1': C['u1']}, N)
    k = 'juan cruz martin manzano|andrea colombo'
    assert set(doc['matchs']) == {k, 'andrea colombo|juan cruz martin manzano'}
    e = doc['matchs'][k]
    assert e['d'] == '2026-12-16T13:00Z' and e['j'][0]['tr'] == '1,50–1,80' and e['j'][1]['tr'] == '1,80–2,20'
    assert e['j'][0]['mv'] == 8.2 and e['j'][1]['mv'] == -9.2
    assert e['j'][0]['c'][0] == ['2026-12-15T17:00Z', 1.58] and e['j'][0]['c'][-1][1] == 1.71
    assert doc['matchs']['andrea colombo|juan cruz martin manzano']['j'][0] == e['j'][1]


def test_points_apres_le_debut_ignores_et_reduction():
    h = pts([1.5 + 0.01 * i for i in range(120)], depart='2026-12-15T00:00:00Z', pas=10)   # jusqu'à 19 h 50 le 15/12
    h.append(['2026-12-16T13:30:00Z', 1.2])                                                   # en jeu : jamais
    C = PD.courbes([ligne('pinnacle', h, h)], N)
    c = PD.construire(C, N)['matchs']['juan cruz martin manzano|andrea colombo']['j'][0]['c']
    assert len(c) <= PD.POINTS and c[0][1] == 1.5 and c[-1][1] == round(1.5 + 0.01 * 119, 2)
    assert all(x[1] != 1.2 for x in c)
    assert PD.reduire([(1, 2.0), (2, 2.0), (3, 2.0)]) == [(1, 2.0), (3, 2.0)]


def test_hors_du_depot_et_plus_seulement():
    y = (R / '.github' / 'workflows' / 'courbes_alertes.yml').read_text(encoding='utf-8')
    assert 'python scripts/discret.py -- python scripts/prix_direct.py . /tmp/gsa_bc_direct.json || true' in y
    assert "('/tmp/gsa_bc_direct.json', 'prive/site/bilan_cotes/direct.json')" in (R / 'scripts' / 'cotes_privees.py').read_text(encoding='utf-8')
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert '(?:[a-z0-9]|actuel|circuit|direct)\\.json$/' in w and "if (!(await accesPlus(req, env))) return new Response('{\"plus\":false}', { status: 403" in w
    src = (R / 'scripts' / 'prix_direct.py').read_text(encoding='utf-8')
    assert 'print(f\'prix en direct : {len(doc["matchs"]) // 2} match(s)\')' in src        # le journal : un nombre de matchs


def test_carte_de_la_fiche():
    I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
    for x in ("fetch('/bc/direct.json', {credentials: 'same-origin', cache: 'no-store'})", 'function pdxCarte(m, R, cles, dx)',
              'function pdxCourbe(e, tr)', 'function pdxVerdict(x)', "if (n < 30) return ['g'", 'if (Math.abs(z) < 2)',
              "concat([get('actuel'), lireDirect()])", 'if (dx && Array.isArray(dx.j) && dx.j.length === 2) {', '}, 240000);', 'pas un conseil'):
        assert x in I, x
    i = I.index('// 1037 (Lucas'); j = I.index('function remplirBCJ() {')
    bloc = I[i:j]
    for mot in (r'(?i)\bcotes?\b', r'(?i)\bodds\b', r'(?i)pinnacle', r'(?i)\bvalue\b', r'(?i)march[ée]', r'(?i)\bparier\b', r'(?i)\broi\b', r'(?i)\bclv\b'):
        assert not re.search(mot, bloc), mot
    assert 'capture' not in I
