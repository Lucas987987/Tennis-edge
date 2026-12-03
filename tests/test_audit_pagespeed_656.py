"""656 : audit PageSpeed — mise en page stable (textes fixes pré-remplis, places réservées, polices demandées tôt, résumé du
bilan dans site.json), accessibilité (onglets, listes, repère principal, titres, contrastes) et formats Intl gardés."""
import json
import os
import re
import shutil
import subprocess
import sys

import pytest

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(R, 'scripts'))
S = open(os.path.join(R, 'algo', 'index.html'), encoding='utf-8').read()


def _textes():
    """T.fr et T.en (chaînes seulement), lus par node dans l'objet T de la page."""
    i = S.index('const T = {')
    j = i + len('const T = ')
    d, k, ins = 0, j, None
    while True:
        ch = S[k]
        if ins:
            if ch == '\\':
                k += 2
                continue
            if ch == ins:
                ins = None
        elif ch in '"\'`':
            ins = ch
        elif ch == '/' and S[k + 1] == '/':
            k = S.index('\n', k)
            continue
        elif ch == '{':
            d += 1
        elif ch == '}':
            d -= 1
            if d == 0:
                break
        k += 1
    js = ('const T = ' + S[j:k + 1] + ';const f=x=>Object.fromEntries(Object.entries(x).filter(([,v])=>typeof v==="string"));'
          'console.log(JSON.stringify({fr:f(T.fr),en:f(T.en)}));')
    import tempfile
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
        f.write(js)
    try:
        return json.loads(subprocess.run(['node', f.name], capture_output=True, text=True, check=True).stdout)
    finally:
        os.unlink(f.name)


def _statique():
    a = S.index('<body>')
    return S[a:S.index('<script>\n(function(){', a)]


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_textes_fixes_pre_remplis_et_anglais_avant_affichage():
    T = _textes()
    st = _statique()
    els = re.findall(r'<[a-z0-9]+\b[^>]*?\bdata-t="([^"]+)"[^>]*>([^<]*)<', st)
    assert len(els) >= 70
    import html
    for cle, txt in els:
        assert html.unescape(txt) == T['fr'][cle], cle            # même texte que le script principal
    m = re.search(r"var E=(\{.*?\});document\.documentElement\.lang='en'", st)
    assert m, 'script anglais avant le premier affichage'
    E = json.loads(m.group(1))
    for cle, v in E.items():
        assert v == T['en'][cle], cle
    assert {c for c, _ in els} <= set(E)


def test_places_reservees_et_polices():
    assert '#b-compte[hidden]{display:inline-block;visibility:hidden}' in S
    assert '<div class="preuve" id="preuve">' in S and 'id="preuve" hidden' not in S
    assert '#mdj-zone:empty{min-height:245px}' in S and '#mdj-zone:empty{min-height:1000px}' in S
    assert '<a class="atouts-band" id="atouts-band" href="apropos.html"><span>' in S
    for f in ('barlow-condensed-700', 'barlow-400', 'barlow-600', 'bungee-400'):
        assert f'<link rel="preload" href="polices/{f}.woff2" as="font" type="font/woff2" crossorigin>' in S
        assert os.path.isfile(os.path.join(R, 'algo', 'polices', f + '.woff2'))
    assert 'D && (D.bilan || D.bilan_resume)' in S


def test_accessibilite():
    assert not re.search(r'role="tab"[^>]*aria-pressed', S) and "b.setAttribute('aria-pressed', String(k === statutListe))" not in S
    assert '.seg button[role="tab"][aria-selected="true"]' in S
    assert 'class="jour-l" role="presentation"' not in S
    assert S.count('<main id="contenu">') == 1 and S.index('<main id="contenu">') < S.index('</main>') < S.index('<footer>')
    assert '<div class="rt"><h3 class="rt-h">' in S and '.rt h4,.rt h3{' in S
    assert '.tiroir>.panel>h3:first-child{display:none}' not in S
    assert '--p1:#08718F;' in S and '--ok:#0B7A4C;' in S


def test_formats_intl_gardes():
    assert "function fmt(n){ return nfDe(undefined).format(Number(n)); }" in S
    for f in ('dateLong', 'dateHeure', 'heure', 'jourCourt'):
        corps = S[S.index(f'function {f}(s){{'):].split('\n', 1)[0]
        assert 'dtFmt(' in corps and 'toLocale' not in corps, f


def test_resume_du_bilan_dans_site_json():
    import site_leger as SL
    doc = {'matchs': [], 'bilan': {'global': {'n': 2069, 'pct': 67.4, 'brier': .2}, 'top_confiance': {'haut': {'n': 621, 'pct': 84.7, 'x': 1}}}}
    site, plus = SL.decouper(doc)
    assert site['bilan_resume'] == {'global': {'n': 2069, 'pct': 67.4}, 'top_confiance': {'haut': {'n': 621, 'pct': 84.7}}}
    assert 'bilan' not in site and 'bilan' in plus
    assert SL.libre(site)['bilan_resume'] == site['bilan_resume']
    assert 'bilan_resume' not in SL.decouper({'matchs': []})[0]
