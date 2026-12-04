# -*- coding: utf-8 -*-
"""04/12/2026 (paquet 683, Lucas : « on met plus en avant Demande à l'algo » ; « l'enrichir de d'autres données, tout ce
que l'on peut mettre ») — six thèmes, une vingtaine de questions de plus, questions rapides, bouton en haut de l'accueil."""
import json
import pathlib
import re
import shutil
import subprocess

import pytest

R = pathlib.Path(__file__).resolve().parent.parent
P = (R / 'algo' / 'index.html').read_text(encoding='utf-8')


def _cat():
    i = P.index('function qaCatalogue(m){')
    return P[i:P.index('\n// 683 : classements', i)]


def test_six_themes():
    for th in ("['match',", "['jeux',", "['stats',", "['joueurs', {fr:'Joueurs'", "['cond', {fr:'Conditions'", "['histo',"):
        assert th in P, th
    assert "add('pays', 'cond'" in _cat()


def test_nouvelles_questions():
    c = _cat()
    for q in ('scores', 'score_j', 'fiab', 'modeles', 'evol', 'duel', 'pts_marques', 'vigil', 'carte', 'forces', 'fatigue',
              'service_moment', 'entree', 'habitudes', 'classements', 'court', 'meteo', 'cond_j'):
        assert f"add('{q}'," in c, q
    # descriptif : jamais de vocabulaire de pari, l'historique le dit
    for mot in ('marché', 'Pinnacle', 'value', 'pari'):
        assert mot not in c, mot
    assert 'la météo n’entre pas dans le %' in c


def test_questions_rapides_et_mise_en_avant():
    assert 'function qaRapides(Q)' in P and '${qaRapides(Q)}' in P and "data-qa-go" in P
    assert 'id="qa-cta"' in P and 'function majQaCta()' in P and 'function allerQa()' in P
    assert 'data-mdjc="qa"' in P and "stat('qa_accueil')" in P
    # jamais vers un match réservé à l'accès Plus
    i = P.index('function matchQaAccueil(){')
    assert '!x.verrou' in P[i:i + 400]
    V = (R / 'workers' / 'algo' / 'ventes.js').read_text(encoding='utf-8')
    assert "'qa_accueil'" in V and "qa_accueil: 'bouton « Demande à l’algo » de l’accueil'" in V


def test_vigilance_partagee():
    assert 'function vigilanceOutils(m)' in P and 'const { stat, lig, items } = vigilanceOutils(m);' in P


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_catalogue_sur_les_matchs_publies(tmp_path):
    """Chaque question répond sans erreur, en français et en anglais, sur les matchs ouverts du fichier du site."""
    don = R / 'algo' / 'donnees.json'
    if not don.exists():
        pytest.skip('donnees.json absent')
    data = json.loads(don.read_text(encoding='utf-8'))
    if not any(m.get('simulation') and m.get('p_home') is not None for m in data.get('matchs', [])):
        pytest.skip('aucun match ouvert')
    import sys
    sys.path.insert(0, str(R / 'scripts'))
    import site_leger as SL
    site, _ = SL.decouper(data)                       # le fichier réellement servi aux visiteurs
    (tmp_path / 'site.json').write_text(json.dumps(site), encoding='utf-8')
    big = max(re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', P, re.S), key=len)
    i = big.rstrip().rfind('})();')
    big = big[:i] + '\n;globalThis.__X={qaCatalogue,setL:v=>{L=v},setD:v=>{D=v},rendQuestion};\n' + big[i:]
    (tmp_path / 'page.js').write_text(big, encoding='utf-8')
    js = r"""
const fs=require('fs'), vm=require('vm'), racine=process.argv[1];
const code=fs.readFileSync(process.argv[2],'utf8');
const mk=()=>{const f=function(){return P;};const P=new Proxy(f,{get:(t,k)=>{if(k===Symbol.toPrimitive)return()=>'';if(k==='then'||(typeof k==='string'&&k.startsWith('__')))return undefined;if(k==='length')return 0;if(k===Symbol.iterator)return function*(){};return P;},set:()=>true,apply:()=>P,construct:()=>P});return P;};
const S=mk(), data=JSON.parse(fs.readFileSync(process.argv[3],'utf8'));
const lire=u=>{const p=racine+'/algo/'+String(u).split('?')[0].replace(/^\//,'');return fs.existsSync(p)?JSON.parse(fs.readFileSync(p,'utf8')):{};};
const ctx={console,setTimeout:(f)=>setTimeout(()=>{try{f()}catch(e){}},2),clearTimeout(){},setInterval(){return 0},clearInterval(){},Promise,JSON,Math,Date,Intl,Object,Array,String,Number,Boolean,Set,Map,RegExp,Error,Symbol,parseInt,parseFloat,isFinite,encodeURIComponent,decodeURIComponent,URL,URLSearchParams,
 document:S,window:S,navigator:{language:'fr-FR',userAgent:'node'},location:{search:'',hash:'',pathname:'/',href:'https://x/',hostname:'x'},history:{replaceState(){}},localStorage:{getItem:()=>null,setItem(){},removeItem(){}},sessionStorage:{getItem:()=>null,setItem(){}},
 fetch:u=>Promise.resolve({ok:true,json:()=>Promise.resolve(lire(u))}),performance:{now:()=>1},matchMedia:()=>({matches:false,addEventListener(){}}),requestAnimationFrame(){},addEventListener(){},getComputedStyle:()=>S,screen:S,innerWidth:400,innerHeight:800,devicePixelRatio:1,crypto:{getRandomValues:a=>a},TextEncoder,atob:x=>x,btoa:x=>x};
ctx.globalThis=ctx; vm.createContext(ctx);
try { vm.runInContext(code,ctx); } catch(e) {}
const X=ctx.__X; X.setD(data); const err=[]; let nq=0, scores=0;
(async()=>{ for (const L of ['fr','en']) { X.setL(L);
  for (const m of data.matchs.filter(x=>x.simulation && x.p_home!=null)) { X.rendQuestion(m); const Q=X.qaCatalogue(m); nq=Math.max(nq,Q.length); if (Q.some(q=>q.id==='scores')) scores++;
    for (const q of Q) for (const j of (q.sansJ?[0]:[0,1])) { try { let o=q.rep(j, q.n?q.n[2]:0, false); if (o&&o.attente) o=await o.attente;
      const s=o?String(o.txt||''):''; if (/undefined|NaN/.test(s)) err.push(q.id+':'+s.slice(0,80)); } catch(e) { err.push(q.id+':'+e.message); } } } }
  console.log(JSON.stringify({err,nq,scores})); })();
"""
    out = subprocess.run(['node', '-e', js, str(R), str(tmp_path / 'page.js'), str(tmp_path / 'site.json')], capture_output=True, text=True, timeout=120)
    r = json.loads(out.stdout.strip().splitlines()[-1])
    assert r['err'] == [], r['err']
    assert r['nq'] >= 40 and r['scores'] > 0


def test_scores_qa():
    import sys
    sys.path.insert(0, str(R / 'scripts'))
    import site_leger as SL
    D = [{'score': [[6, 4], [6, 4]], 'vainqueur': 0, 'probabilite': .05}, {'score': [[4, 6], [4, 6]], 'vainqueur': 1, 'probabilite': .04}]
    D += [{'score': [[6, k], [6, 3]], 'vainqueur': 0, 'probabilite': .03 - k / 1000} for k in range(5)]
    D += [{'score': [[3, 6], [k, 6]], 'vainqueur': 1, 'probabilite': .001 * (k + 1)} for k in range(5)]
    q = SL.scores_qa({'distribution_scores': D})
    assert q[0] == ['6-4 6-4', 0, 0.05] and q[1] == ['4-6 4-6', 1, 0.04]
    assert len(q) == 5 + 2 and sum(1 for x in q if x[1] == 1) == 3          # 5 au total + les 3 du joueur 2 (2 de plus)
    site, _ = SL.decouper({'matchs': [{'uid': 'a', 'distribution_scores': D}]})
    assert 'distribution_scores' not in site['matchs'][0] and site['matchs'][0]['scores_qa'] == q
