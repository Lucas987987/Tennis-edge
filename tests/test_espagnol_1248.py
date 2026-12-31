# 1248 (31/12/2026, Lucas : « Et l'application aussi complète. » / « En espagnol. ») : l'application tennis en espagnol
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[1]
INDEX = (RACINE / 'algo' / 'index.html').read_text(encoding='utf-8')


def _bloc_t():
    debut = INDEX.index('const T = {')
    fin = INDEX.index('for (const k in T.en) if (!(k in T.es)) T.es[k] = T.en[k];')
    return INDEX[debut:fin]


def test_bouton_es_et_detection():
    assert '<button type="button" data-lang="es" aria-pressed="false">ES</button>' in INDEX
    assert "startsWith('es') ? 'es' : 'en'" in INDEX
    assert "L === 'es' ? 'es-ES' : 'en-GB'" in INDEX
    assert "\n es:{\n" in INDEX
    # les adresses anglaises restent réservées à l'anglais
    assert "if ((L === 'en') !== CHEMIN_EN)" in INDEX


def test_dictionnaire_es_coherent(tmp_path):
    if not shutil.which('node'):
        pytest.skip('node absent')
    code = ("const fmt=x=>String(x),dec=x=>String(x),pc=x=>String(x),pc0=x=>String(x),dateLong=x=>String(x),"
            "dateHeure=x=>String(x),hm=x=>String(x),dfStat=x=>String(x);let L='es';\n"
            + _bloc_t() +
            "\nconst E=T.en,S=T.es,out={manque:[],trop:[],arite:[],erreur:[],n:Object.keys(S).length};"
            "for(const k in S){if(!(k in E))out.trop.push(k);}"
            "for(const k in E){if(!(k in S)){out.manque.push(k);continue;}"
            "if(typeof E[k]==='function'){if(typeof S[k]!=='function'||S[k].length!==E[k].length)out.arite.push(k);"
            "else{const a=Array.from({length:S[k].length},()=>3);let ok=true;try{E[k](...a);}catch(e){ok=false;}"
            "if(ok){try{const r=S[k](...a);if(typeof r!=='string'&&!Array.isArray(r))out.erreur.push(k);}catch(e){out.erreur.push(k+': '+e.message);}}}}}"
            "console.log(JSON.stringify(out));")
    f = tmp_path / 't.js'
    f.write_text(code, encoding='utf-8')
    r = subprocess.run(['node', str(f)], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-800:]
    o = json.loads(r.stdout)
    assert o['trop'] == [] and o['arite'] == [] and o['erreur'] == [], o
    assert o['n'] >= 1000
    # seules les rubriques privées (administrateur) restent en anglais
    assert all(k.startswith(('cf_', 'df_', 'ds_')) for k in o['manque']), o['manque']


def test_textes_es_sans_mots_interdits():
    debut = _bloc_t().index('\n es:{\n')
    es = _bloc_t()[debut:]
    assert not re.search(r'mercado|pinnacle|value|oddspapi', es, re.I)
    assert 'cuota justa' in es


def test_basket_foot_et_page_es():
    for p in ('basket.html', 'foot.html'):
        s = (RACINE / 'algo' / p).read_text(encoding='utf-8')
        assert "if(l==='es'){document.documentElement.lang='es';" in s   # 1249 : traduites à leur tour
    assert "APP = '/?lang=es'" in (RACINE / 'scripts' / 'pages_es.py').read_text(encoding='utf-8')
