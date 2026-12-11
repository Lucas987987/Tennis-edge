"""883 (11/12/2026, Lucas : « beaucoup mieux, fais ça », d'après la maquette) : les tableaux du bilan face aux prix
(page du joueur et fiche du match de l'appli) deviennent une ligne par cas : % réel, barre (arrivé), trait (annoncé),
pastille d'écart (bleue au-dessus, orange en dessous, grise sous 30 matchs), tuiles favori / outsider et onglets."""
import json
import pathlib
import re
import subprocess
import sys

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
import pages_seo as P  # noqa: E402

I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
INTERDITS = (r'(?i)\bcotes?\b', r'(?i)\bodds\b', r'(?i)\bvalue\b', r'(?i)pinnacle', r'(?i)march[ée]', r'(?i)\bparis?\b', r'(?i)\bbet',
             r'(?i)bookmaker')


def test_page_joueur():
    js = P.BC_JS
    for x in ("role=\"tablist\"", "data-o=\"'+x[0]+'\"", "['v',fr?'Vainqueur':'Winner']", "['c',fr?'Circuit':'Tour']",
              'bcx-tg', 'bcx-lg', 'function barre(c)', 'function chip(c)', 'moins de 30 matchs : rien à conclure', "if(o==='c')circuit();"):
        assert x in js, x
    assert 'BCX_CSS' not in js and json.dumps(P.BCX_CSS) in js                   # la feuille est injectée une fois
    for mot in INTERDITS:
        assert not re.search(mot, js.replace("'co'+'te'", '').replace("'od'+'ds'", '')), mot


def test_meme_feuille_dans_l_appli():
    for l_ in P.BCX_CSS.split('\n'):
        assert l_ in I, l_
    assert '<div class="bcx bcx-lg">' in I and 'class="am-itf-j bcx bcx-j"' in I


def _node(js):
    r = subprocess.run(['node', '-e', js], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_pastilles():
    i = I.index('function bcxChip(c)'); j = I.index('function bcxBarre(c)')
    out = _node("var L='fr';" + I[i:j] + "console.log(JSON.stringify([bcxChip([40,30,75,70]),bcxChip([40,30,65,70]),bcxChip([40,30,71,70]),bcxChip([12,8,67,50])]));")
    assert out == [['h', '+5 pts', '+5 pts'], ['b', '−5 pts', '−5 pts'], ['g', 'comme annoncé', '+1 pts'],
                   ['g', 'peu de matchs', '+17 pts']]
    k = P.BC_JS.index('function chip(c)'); m = P.BC_JS.index('function barre(c)')
    out = _node("var fr=true,PEU='peu de matchs';" + P.BC_JS[k:m] + "console.log(JSON.stringify([chip([40,30,75,70]),chip([12,8,67,50])]));")
    assert out == [['h', '+5 pts', '+5 pts'], ['g', 'peu de matchs', '+17 pts']]


def test_appli_sans_mot_en_clair():
    i = I.index('// 883 (Lucas'); j = I.index('function remplirBC() {')
    bloc = I[i:j].split('\n', 2)[-1]
    for mot in INTERDITS:
        assert not re.search(mot, bloc), mot
    assert "'Tranche par tranche'" in bloc and "'Sets et jeux'" in bloc and 'b.grand_chelem' in bloc


def test_journal():
    J = json.loads((R / 'simulateur' / 'journal_changements.json').read_text(encoding='utf-8'))['changements']
    e = [x for x in J if str(x.get('paquet')) == '883']
    assert e and e[-1]['statut'] == 'site'
    for mot in ('cote', 'marché', 'pinnacle', 'value', 'clôture'):
        assert mot not in e[-1]['quoi'].lower()
