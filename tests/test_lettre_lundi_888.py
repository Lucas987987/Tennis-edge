"""888 (11/12/2026, Lucas : « ok pour le mail du lundi ») : le contenu de la lettre du lundi écrit par le site
(_site/hebdo.json → coffre privé, jamais sur GitHub Pages), et son branchement dans le worker (workers/algo/hebdo.js,
testé par workers/algo/test_hebdo_888.mjs)."""
import json
import pathlib
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import pages_seo as P  # noqa: E402


class _R:
    femmes = {'aryna sabalenka'}
    noms = {'carlos alcaraz': 'Carlos Alcaraz', 'aryna sabalenka': 'Aryna Sabalenka'}
    hist = {}


class _S:
    curiosites = {'ATP': {'dec': [('carlos alcaraz', 0.8, 30, 24)]}, 'WTA': {'tb': [('aryna sabalenka', 0.8, 44, 35)]}}
    a_venir = [{'uid': 'u1', 'home': 'A', 'away': 'B', 'tournoi': 'Challenger X', 'circuit': 'CH', 'debut': '2026-12-15T10:00'},
               {'uid': 'u2', 'home': 'Jannik Sinner', 'away': 'C', 'tournoi': 'Exhibition', 'circuit': 'ATP', 'debut': '2026-12-16T10:00'},
               {'uid': 'u3', 'home': 'D', 'away': 'E', 'tournoi': 'Loin', 'circuit': 'ATP', 'debut': '2026-12-30T10:00'},
               {'uid': 'u4', 'home': 'F', 'away': 'G', 'tournoi': 'Sans %', 'circuit': 'ATP', 'debut': '2026-12-15T10:00'}]


def test_hebdo_json():
    vieux, vj = P.TOUS[0], list(P.JOUEURS_JEU)
    try:
        P.TOUS[0] = _R()
        P.JOUEURS_JEU[:] = [{'n': 'Jannik Sinner', 'c': 'ATP'}]
        d = {'matchs': [{'uid': 'u1', 'p_home': 0.3}, {'uid': 'u2', 'p_home': 0.72}, {'uid': 'u3', 'p_home': 0.6}]}
        H = P.hebdo_json(_S(), d, '2026-12-14')
        assert H['semaine'] == '2026-W51'
        assert [m['home'] for m in H['a_suivre']] == ['Jannik Sinner', 'A']           # ATP d'abord ; plus de 7 jours et sans % : non
        assert H['a_suivre'][0]['fav'] == 'Jannik Sinner' and H['a_suivre'][0]['pct'] == 72 and H['a_suivre'][1]['fav'] == 'B' and H['a_suivre'][1]['pct'] == 70
        c = H['curiosite']
        assert c['fr'] and c['en'] and c['url'].startswith('/records#curiosites-')
        # thème de la semaine 51 : (51 % 12 = 3) → WTA r1 absent → ATP tb absent → WTA dec absent → … → ATP dec ou WTA tb
        assert 'Sabalenka' in c['fr'] or 'Alcaraz' in c['fr']
        if 'Sabalenka' in c['fr']:
            assert 'la meilleure du circuit WTA' in c['fr'] and 'her tie-breaks' in c['en']
        P.TOUS[0] = None
        assert P.hebdo_json(_S(), d, '2026-12-14')['curiosite'] is None
    finally:
        P.TOUS[0] = vieux
        P.JOUEURS_JEU[:] = vj


def test_branchements():
    src = (R / 'scripts' / 'pages_seo.py').read_text(encoding='utf-8')
    assert "open(os.path.join(dossier, '..', 'hebdo.json'), 'w', encoding='utf-8')" in src
    y = (R / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
    assert 'rm -rf _site/bilan_cotes _site/hebdo.json' in y
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "import { adminHebdo, envoiHebdo } from './hebdo.js';" in w and 'envoiHebdo(env).catch(() => null)' in w
    assert '(await adminHebdo(req, env, url))' in w
    c = (R / 'workers' / 'algo' / 'comptes.js').read_text(encoding='utf-8')
    assert '<b>Lettre du lundi</b>' in c and "fetch('/compte/admin/api/hebdo'" in c


def test_journal():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in J if str(x.get('paquet')) == '888']
    assert e and e[-1]['statut'] == 'site'
    for mot in ('cote', 'marché', 'pinnacle', 'value', 'clôture'):
        assert mot not in e[-1]['quoi'].lower()
