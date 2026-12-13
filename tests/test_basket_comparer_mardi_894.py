"""894 (12/12/2026, Lucas : « 1-2-3-4-5 ») :
3. /basket/comparer et /nba/comparer : deux équipes côte à côte (profil des matchs, titres, phase finale, face-à-face).
   NBA : jamais de « % » (« 41 sur 51 »). Données de la page en JSON (non exécuté), script commun (CSP : inline permis).
4. Post X basket du mardi : une curiosité (3 premiers), un thème par semaine ; NBA sans %, ≤ 280, aucun mot interdit."""
import datetime as dt
import pathlib
import re
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'basket'))
import post_offerts as PO  # noqa: E402
import profil_basket as PB  # noqa: E402


def _m(d, dom, ext, pd, pe, c='E'):
    return {'c': c, 'saison': 2025, 'date': d, 'dom': dom, 'ext': ext, 'pd': pd, 'pe': pe, 'q': None, 'phase': 'RS', 'groupe': ''}


def test_face_a_face():
    M = [_m('2026-01-0%d' % i, 'AAA', 'BBB', 80, b) for i, b in enumerate((72, 74, 76, 78, 79, 82), 1)] + [_m('2026-02-01', 'BBB', 'AAA', 90, 70),
                                                                                       _m('2026-02-02', 'AAA', 'ZZZ', 90, 70)]
    F = PB.face_a_face(M, {('E', 'AAA'), ('E', 'BBB')})
    f = F['E']['AAA|BBB']
    assert f[:2] == [5, 2]                                         # 80-82 au 6e match : B gagne ; puis B à domicile
    assert f[2] == [['2026-01-05', 80, 79, 1], ['2026-01-06', 80, 82, 1], ['2026-02-01', 70, 90, 0]]   # les 3 derniers, vus de A
    assert 'AAA|ZZZ' not in F['E']


def test_script_et_corps():
    pct, nba = PB.comparer_js(True), PB.comparer_js(False)
    assert 'FORMAT' not in pct and 'FORMAT' not in nba
    assert '%' not in nba and not re.search(r'\d\s*%', nba)
    for js in (pct, nba):
        assert not re.search(r'(?i)\b(value|cotes?|paris?|mises?|tips?|favori)\b', js)
    D = {'c': {'E': {'nom': 'EuroLeague', 't': [['AAA', 'Alpha <A>', '/basket/equipe/a'], ['BBB', 'Beta', '/basket/equipe/b']],
                     'h2h': {}, 'debut': '2007-08', 'phase': 'Phase finale'}}}
    h = PB.comparer_corps(D, 'fr', '<h1>T</h1>', 'pied')
    assert 'id="cmp-a"' in h and 'id="cmp-b"' in h and 'id="cmp-c"' not in h          # une seule compétition : pas de choix
    assert '<script type="application/json" id="cmp-d">' in h and 'Alpha &lt;A&gt;' in h   # liste lisible sans script


def test_route_et_liens():
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert '|curiosites|bilan-tranches|comparer|' in w and '|curiosites|comparer|bilan-projections|equipe-type|defense-par-poste)$/' in w   # 940
    for f in ('basket/pages_basket.py', 'basket/nba/pages_nba.py'):
        assert "'/comparer?c=" in (R / f).read_text(encoding='utf-8')


CX = {'c': {'E': {'mt_r': [['Olympiacos', 9, 20], ['Dubai', 8, 18], ['Hapoel', 11, 27]],
                  'serre': [['Fenerbahçe', 17, 25], ['Olympiacos', 17, 27], ['Maccabi', 15, 26]]},
            'N': {'mt_r': [['Oklahoma City Thunder', 36, 68], ['New York Knicks', 38, 84], ['Minnesota Timberwolves', 32, 77]]}}}


def test_post_mardi():
    assert PO.post_mardi(CX, '2026-12-16') is None                  # un mercredi
    vus = set()
    for k in range(6):
        j = (dt.date(2026, 12, 15) + dt.timedelta(weeks=k)).isoformat()
        t = PO.post_mardi(CX, j)
        assert t and PO.longueur_x(t) <= 280 and not PO.mots_interdits(t)
        if 'NBA' in t:
            assert '%' not in t and '/nba/curiosites' in t
        else:
            assert re.search(r'\(\d+ %\)', t) and '/basket/curiosites' in t
        vus.add(t.split('\n')[0])
    assert len(vus) == 3                                           # les 3 thèmes disponibles, à tour de rôle
    assert PO.post_mardi({}, '2026-12-15') is None and PO.post_mardi(None, '2026-12-15') is None


class Coffre:
    def __init__(self, o):
        self.o = dict(o)

    def get(self, k):
        return self.o.get(k)

    def put(self, k, v):
        self.o[k] = v


def test_passage_mardi_sans_match():
    import json
    mardi = dt.datetime(2026, 12, 15, 8, 30, tzinfo=dt.timezone.utc)
    cf = Coffre({PO.CLE_CURIO_X: json.dumps(CX).encode(), PO.CLE_DOC: json.dumps({'genere_le': '2026-12-15T07:00:00Z', 'matchs': []}).encode()})
    envois = []
    assert PO.passage(cf, mardi, envoyer=lambda t: envois.append(t) or True, journal=lambda *_: None) == 'envoye'
    assert len(envois) == 1 and envois[0].startswith('📝 Brouillon X du mardi')
    assert PO.passage(cf, mardi + dt.timedelta(hours=1), envoyer=lambda t: envois.append(t) or True, journal=lambda *_: None) == 'deja'
    assert len(envois) == 1
