# -*- coding: utf-8 -*-
"""04/12/2026 (paquet 684, Lucas : « 87 % en direct, ce sont des personnes qui ont mis le site en application ? ») —
la provenance marquée dans le lien : ?source=appli (appli installée), ?source=partage (bouton Partager), ?source=x
(posts X générés par le site). Comptée comme les autres provenances : une par visiteur et par jour, anonyme."""
import json
import pathlib
import shutil
import subprocess
import sys

import pytest

R = pathlib.Path(__file__).resolve().parent.parent
P = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
V = (R / 'workers' / 'algo' / 'ventes.js').read_text(encoding='utf-8')


def test_appli_installee_marquee():
    m = json.loads((R / 'algo' / 'manifest.webmanifest').read_text(encoding='utf-8'))
    assert m['start_url'] == './?source=appli'


def test_page_envoie_la_source():
    assert 'const SOURCE_LIEN = ' in P and 'if (SOURCE_LIEN) b.s = SOURCE_LIEN;' in P
    assert "+ '?source=partage'" in P and "'/?source=partage'" in P
    assert P.count('gamesetalgo.com/?source=x') >= 8
    for f in ('tennis-de-table.html', 'badminton.html'):
        assert "get('source')" in (R / 'algo' / f).read_text(encoding='utf-8'), f
    sys.path.insert(0, str(R / 'scripts'))
    import pages_seo as PS
    assert "get('source')" in PS.HUMAIN_JS and "searchParams.set('source','partage')" in PS.PARTAGE_JS


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_serveur_et_bilan(tmp_path):
    js = tmp_path / 't.mjs'
    js.write_text("""const V = await import(process.argv[2]);
const a = V.nettoyerEvenements({ e: { fiche: 1 }, r: 't.co', s: 'appli' }), b = V.nettoyerEvenements({ e: {}, r: 't.co', s: 'pas bon !' });
const l = V.lignesEvenements({ e: {}, minutes: 1, actifs: 1, sources: { direct: 5, '#appli': 3, '#partage': 2, '#x': 1, 't.co': 1 } });
console.log(JSON.stringify({ a: a.r, b: b.r, l: l.find(x => x.startsWith('Provenance')) }));""", encoding='utf-8')
    out = subprocess.run(['node', str(js), str(R / 'workers' / 'algo' / 'ventes.js')], capture_output=True, text=True, timeout=60)
    r = json.loads(out.stdout.strip().splitlines()[-1])
    assert r['a'] == '#appli' and r['b'] == 't.co'
    assert 'appli installée' in r['l'] and 'liens partagés' in r['l'] and 'X (liens des posts)' in r['l'] and 't.co' in r['l']
