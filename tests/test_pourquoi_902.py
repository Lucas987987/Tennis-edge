"""902 (12/12/2026, Lucas : « Pourquoi ce % ? ») — sur la fiche du match : d'où vient le % de l'algo, étape par étape,
vu du favori (niveau Elo, match simulé, mélange appris, chaque facteur du circuit en points, reste, % final). Rien n'est
recalculé : on lit m.modeles et m.controle.signaux_circuit. Aperçu flouté sur un match réservé."""
import json
import pathlib
import shutil
import subprocess

import pytest

I = (pathlib.Path(__file__).resolve().parent.parent / 'algo/index.html').read_text(encoding='utf-8')


def test_branchements():
    assert '${rendPourquoi(m)}\n      ${rendEssentiel(m)}' in I and 'function libSignaux(){' in I and 'const lib = libSignaux();' in I
    assert "${pourquoiTeaser()}` : `<p style=\"margin:12px 0 0\">" in I
    bloc = I[I.index('// 12/12/2026 (paquet 902'):I.index('function essentielListe(m){')]
    for mot in ('cote', 'marché', 'odds', 'pari', 'value'):
        assert mot not in bloc.lower().replace('pq-', ''), mot


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_les_etapes_tombent_juste(tmp_path):
    bloc = I[I.index('// 12/12/2026 (paquet 902'):I.index('function essentielListe(m){')]
    js = ("let L='fr'; const SURF={fr:{Hard:'dur'}}; const esc=x=>String(x), court=n=>n.split(' ').pop(), "
          "dec=(v,n)=>Number(v).toFixed(n), pc0=p=>Math.round(p*100)+' %';\n" + bloc + """
const m={home:'A B',away:'C D',surface:'Hard',p_home:0.79,modeles:{p_elo:0.78,p_simulation:0.70},
 controle:{signaux_circuit:{p_home_sans:0.75,decalages:{changement_surface:0.18,age:-0.04,rien:0}}}};
const E=pourquoiEtapes(m), s=E.base+E.F.reduce((a,x)=>a+x.ef,0)+E.reste;
const o={E, s, h:rendPourquoi(m), sans:rendPourquoi({p_home:.6}), out:pourquoiEtapes({...m,p_home:0.3,controle:{}})};
console.log(JSON.stringify(o));""")
    f = tmp_path / 'p.js'
    f.write_text(js, encoding='utf-8')
    o = json.loads(subprocess.run(['node', str(f)], capture_output=True, text=True, check=True).stdout)
    E = o['E']
    assert E['fav'] == 'A B' and [x['k'] for x in E['F']] == ['changement_surface', 'age']   # du plus fort au plus faible
    assert abs(o['s'] - 0.79) < 1e-9 and E['reste'] > 0                                       # la somme tombe juste
    assert 'Pourquoi ce % ?' in o['h'] and '79 %' in o['h'] and 'Changement de surface' in o['h']
    assert o['sans'] == ''
    assert o['out']['fav'] == 'C D' and abs(o['out']['elo'] - 0.22) < 1e-9 and o['out']['F'] == []   # vu du favori
