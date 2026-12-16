"""1048 (Lucas : « la courbe entre le nom et le % sur la petite carte du match ») — la mini courbe du prix dans la liste
des matchs, à l'accès Plus seulement, lue dans /bc/direct.json (aucune requête sans accès Plus)."""
import json
import pathlib
import re
import subprocess

R = pathlib.Path(__file__).resolve().parents[1]
H = (R / 'algo' / 'index.html').read_text(encoding='utf-8')


def test_place_entre_le_nom_et_le_pourcentage():
    assert '<i class="spk" data-spk="${esc(cleBC(m.home))}|${esc(cleBC(m.away))}|0"></i><b>${pc0(p)}</b>' in H
    assert '<i class="spk" data-spk="${esc(cleBC(m.home))}|${esc(cleBC(m.away))}|1"></i><b>${pc0(1-p)}</b>' in H
    assert 'majLive();\n  majSpk();' in H and '.list .pl .spk:empty{display:none}' in H


def test_rien_sans_acces_plus():
    f = re.search(r'function majSpk\(\) \{[\s\S]*?\n\}', H).group(0)
    assert "(D.matchs || []).some(m => m.verrou)) return;" in f
    assert f.index('some(m => m.verrou)') < f.index('lireDirect()')
    for mot in (r'\bcotes?\b', 'odds', 'pinnacle', r'march[ée]'):
        assert not re.search(mot, f + re.search(r'function pdxMini\(c\) \{[\s\S]*?\n\}', H).group(0), re.I), mot


def test_dessin(tmp_path):
    fn = re.search(r'function pdxMini\(c\) \{[\s\S]*?\n\}', H).group(0)
    js = ("const pdxNum = s => Number(String(s).replace(',', '.'));\n" + fn +
          "\nconsole.log(JSON.stringify([pdxMini([['a', 1.5], ['b', 1.6], ['c', '1,7']]), pdxMini([['a', 2]]), pdxMini(null)]));")
    p = tmp_path / 't.js'
    p.write_text(js, encoding='utf-8')
    a, b, c = json.loads(subprocess.run(['node', str(p)], capture_output=True, text=True, check=True).stdout)
    assert a.startswith('<svg') and len(re.search(r'points="([^"]+)"', a).group(1).split()) == 3 and 'circle' in a
    assert b == '' and c == ''
