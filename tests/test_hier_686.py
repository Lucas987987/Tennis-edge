# -*- coding: utf-8 -*-
"""04/12/2026 (paquet 686, Lucas : « 1-4 ») — « Hier, l'algo… » sur l'accueil (même règle que le bilan public : pronostic
figé au début du match, aucun tri), et le % de l'algo dans la notification du matin des favoris."""
import json
import pathlib
import re
import shutil
import subprocess

import pytest

R = pathlib.Path(__file__).resolve().parent.parent
P = (R / 'algo' / 'index.html').read_text(encoding='utf-8')


def test_bloc_et_branchements():
    assert 'id="hier"' in P and 'function journeeAlgo()' in P and 'function rendHier()' in P
    assert 'rendHier(); } catch (e) { /* 685' in P and "majBoutonTop(); try { rendHier(); }" in P
    i = P.index('function journeeAlgo()'); b = P[i:P.index('function rendHier()', i)]
    for mot in ('cote', 'odds', 'marché', 'Pinnacle', r'\bvalue\b'):
        assert not re.search(mot, b), mot
    assert "'hier'" in (R / 'workers' / 'algo' / 'ventes.js').read_text(encoding='utf-8')
    N = (R / 'workers' / 'algo' / 'notifs.js').read_text(encoding='utf-8')
    assert '(algo : ${p} %)' in N and 'fj === m.home ? m.p_home : 1 - m.p_home' in N


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_journee(tmp_path):
    big = max(re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', P, re.S), key=len)
    i = big.rstrip().rfind('})();')
    big = big[:i] + '\n;globalThis.__X={journeeAlgo,texteJournee,setD:v=>{D=v},setL:v=>{L=v}};\n' + big[i:]
    (tmp_path / 'page.js').write_text(big, encoding='utf-8')
    js = r"""
const fs=require('fs'), vm=require('vm');
const mk=()=>{const f=function(){return P;};const P=new Proxy(f,{get:(t,k)=>{if(k===Symbol.toPrimitive)return()=>'';if(k==='then'||(typeof k==='string'&&k.startsWith('__')))return undefined;if(k==='length')return 0;if(k===Symbol.iterator)return function*(){};return P;},set:()=>true,apply:()=>P,construct:()=>P});return P;};
const S=mk();
const ctx={console,setTimeout:()=>0,clearTimeout(){},setInterval(){return 0},Promise,JSON,Math,Date,Intl,Object,Array,String,Number,Boolean,Set,Map,RegExp,Error,Symbol,parseInt,parseFloat,isFinite,encodeURIComponent,decodeURIComponent,URL,URLSearchParams,
 document:S,window:S,navigator:{language:'fr-FR',userAgent:'node'},location:{search:'',hash:'',pathname:'/',href:'https://x/',hostname:'x'},history:{replaceState(){}},localStorage:{getItem:()=>null,setItem(){}},sessionStorage:{getItem:()=>null,setItem(){}},
 fetch:()=>new Promise(()=>{}),performance:{now:()=>1},matchMedia:()=>({matches:false,addEventListener(){}}),requestAnimationFrame(){},addEventListener(){},getComputedStyle:()=>S,screen:S,crypto:{getRandomValues:a=>a},TextEncoder,atob:x=>x,btoa:x=>x};
ctx.globalThis=ctx; vm.createContext(ctx); try { vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),ctx); } catch(e) {}
const X=ctx.__X, A={}, hier=new Date(Date.now()-86400e3), avant=new Date(Date.now()-3*86400e3);
const h=d=>new Intl.DateTimeFormat('en-CA',{timeZone:'Europe/Paris'}).format(d)+'T12:00:00.000Z';   // 753 : jour de PARIS (le test échouait de minuit à 1 h)
for (let i=0;i<10;i++) A['h'+i]={uid:'h'+i,debut:h(hier),circuit:i===2?'WTA':'CH',home:'H'+i,away:'A'+i,prevu:{p_home:i===9?0.8:0.65},reel:{gagnant:i<8?'home':'away',score:'4-6 3-6'}};
for (let i=0;i<10;i++) A['v'+i]={uid:'v'+i,debut:h(avant),circuit:'ATP',home:'X'+i,away:'Y'+i,prevu:{p_home:0.6},reel:{gagnant:'home',score:'6-1 6-1'}};
A['peu']={uid:'peu',debut:new Date().toISOString(),circuit:'ATP',home:'Z',away:'W',prevu:{p_home:0.6},reel:{gagnant:'home',score:'6-1 6-1'}};
X.setD({apres_match:A,matchs:[]}); X.setL('fr');
const J=X.journeeAlgo(), T=X.texteJournee(J), P=X.texteJournee(J,true);
console.log(JSON.stringify({n:J.n,ok:J.ok,estHier:J.estHier,T,P}));"""
    out = subprocess.run(['node', '-e', js, str(tmp_path / 'page.js')], capture_output=True, text=True, timeout=60)
    r = json.loads(out.stdout.strip().splitlines()[-1].replace('\\u202f', ' ').replace('\u202f', ' '))
    assert r['n'] == 10 and r['ok'] == 8 and r['estHier'] is True          # la dernière journée terminée, pas aujourd'hui
    assert r['T']['titre'] == 'Hier, l’algo a trouvé 8 vainqueurs sur 10 (80 %)'
    assert r['T']['bon'].startswith('Vu juste : H2 donnée à 65 % contre A2')      # WTA/ATP d'abord
    assert r['T']['err'] == 'Plus grosse erreur : H9 donné à 80 %, battu par A9 6-4 6-3'   # score lu du côté du vainqueur
    assert 'gamesetalgo.com/?source=x' in r['P'] and 'défaites comprises' in r['P']
