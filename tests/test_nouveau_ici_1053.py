# -*- coding: utf-8 -*-
"""1053 (16/12/2026, Lucas : « parcours "Nouveau ici ?" au premier passage d'un visiteur ») — trois écrans courts en
surimpression (le % de l'algo, on montre tout, Plus au prix envoyé par le serveur), pour un visiteur sans compte, jamais
pour un robot ni en même temps que la boîte du compte, « Qui veux-tu suivre ? » ou sa notification ; passé, fermé ou
terminé : plus jamais (localStorage) ; rouvert par « Comment ça fonctionne ? » ; compteurs nv_* déclarés au worker."""
import json
import pathlib
import re
import shutil
import subprocess

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
H = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
V = (R / 'workers' / 'algo' / 'ventes.js').read_text(encoding='utf-8')
BLOC = H[H.index('// 1053 (16/12/2026, Lucas : « parcours "Nouveau ici ?" au premier passage'):H.index('function brancherCompte(){')]


def test_morceaux_de_page():
    assert ".nv{position:fixed;" in H and ".nv[hidden]{display:none}" in H        # en surimpression : rien ne bouge dessous
    assert "@media (max-width:760px){.nv{bottom:84px}}" in H                        # au-dessus de la barre du bas (téléphone)
    assert "document.body.appendChild(z)" in BLOC and "z.className = 'nv'" in BLOC
    assert 'data-nv="ouvrir" data-t="nv_lien">Comment ça fonctionne ?</button>' in H and '"nv_lien":"How does it work?"' in H
    assert "try { return !!localStorage.getItem(NV_CLE); } catch (e) { return true; }" in BLOC
    assert "try { localStorage.setItem(NV_CLE, String(Date.now())); } catch (e)" in BLOC
    assert "Google-InspectionTool" in BLOC and "navigator.webdriver" in BLOC
    assert "try { nvPlanifier(o); } catch (e)" in H                                  # après la réponse du compte
    i = H.index('function ouvrirCompte(vue, msg, ok, jeton){')
    assert 'nvCacher()' in H[i:i + 200]                                              # jamais deux fenêtres à la fois
    for k in ('nv_ouvert', 'nv_suivant', 'nv_passer', 'nv_plus'):
        assert f"stat('{k}')" in BLOC, k
    assert "nvAller('bilan-h')" in BLOC and "nvAller('plus')" in BLOC
    for k in ('nv_t1', 'nv_t2', 'nv_t3', 'nv_1', 'nv_2', 'nv_3', 'nv_prix', 'nv_passer'):
        assert H.count(k + ':') == 2, k                                              # FR et EN


def test_prix_jamais_ecrit_en_dur():
    assert 'TARIFS_SITE' in BLOC and 'LANC_SITE' in BLOC
    assert '€' not in BLOC and not re.search(r'\d+[,.]\d\d', BLOC)
    for k in ('nv_3:', 'nv_prix:'):
        for seg in re.findall(re.escape(k) + r'.{0,400}', H):
            assert '€' not in seg and not re.search(r'\d+[,.]\d\d', seg), seg


def test_evenements_declares_au_worker():
    j = V.index('export const EVENEMENTS'), V.index('const UID_OK')
    liste = V[j[0]:j[1]]
    lib = V[V.index('const LIB_EV'):V.index('const titreUid')]
    for k in ('nv_ouvert', 'nv_suivant', 'nv_passer', 'nv_plus'):
        assert f"'{k}'" in liste and f"{k}:" in lib, k


def test_regles_du_depot():
    assert 'capture' not in H and H.count('href="methode.html"') == 2
    b = BLOC.lower()
    for mot in (r'march[ée]', r'pinnacle', r'\bvalue\b', r'\bparier\b', r'oddspapi'):
        assert not re.search(mot, b), mot
    for seg in re.findall(r"nv_[a-z0-9_]+:.{0,300}", H):
        assert not re.search(r'march[ée]|pinnacle|\bvalue\b|\bparier\b|\bbet\b', seg.lower()), seg


JS = r"""
const fs=require('fs'), vm=require('vm');
process.on('unhandledRejection',()=>{}); process.on('uncaughtException',()=>{});
const code=fs.readFileSync(process.argv[1],'utf8');
const mk=()=>{const f=function(){return P;};const P=new Proxy(f,{get:(t,k)=>{if(k===Symbol.toPrimitive)return()=>'';if(k==='then'||(typeof k==='string'&&k.startsWith('__')))return undefined;if(k==='length')return 0;if(k===Symbol.iterator)return function*(){};return P;},set:()=>true,apply:()=>P,construct:()=>P});return P;};
const S=mk();
const rep=(st,j)=>Promise.resolve({ok:st===200,status:st,json:()=>Promise.resolve(j)});
const els={}, fond={hidden:true}, ecoute={}, out={focus:0};
const mkEl=()=>({id:'',className:'',hidden:false,innerHTML:'',attrs:{},setAttribute(k,v){this.attrs[k]=v},getAttribute(k){return this.attrs[k]}});
const body=new Proxy({appendChild(e){els[e.id]=e;return e;}},{get:(t,k)=>k in t?t[k]:S[k],set:()=>true});
const docBase={body,createElement:()=>mkEl(),
  getElementById:id=>id==='compte-fond'?fond:(id==='nv'||id==='onb-toast')?(els[id]||null):S,
  querySelector:s=>s==='#nv .btn.go'?(els.nv&&!els.nv.hidden?{focus(){out.focus++}}:null):s==='.live-match.plein'?null:S,
  addEventListener:(t,f)=>{(ecoute[t]=ecoute[t]||[]).push(f);}};
const doc=new Proxy(docBase,{get:(t,k)=>k in t?t[k]:S[k]});
let store={};
const LS={getItem:k=>k in store?store[k]:null,setItem:(k,v)=>{store[k]=String(v)},removeItem:k=>{delete store[k]}};
const ctx={console,setTimeout:(f,ms)=>{if((ms||0)<1000)setTimeout(()=>{try{f()}catch(e){}},2);return 0;},clearTimeout(){},setInterval(){return 0},clearInterval(){},Promise,JSON,Math,Date,Intl,Object,Array,String,Number,Boolean,Set,Map,RegExp,Error,Symbol,parseInt,parseFloat,isFinite,encodeURIComponent,decodeURIComponent,URL,URLSearchParams,
 document:doc,window:S,navigator:{language:'fr-FR',userAgent:'Mozilla/5.0 (Linux; Android 14) Mobile'},location:{search:'',hash:'',pathname:'/',href:'https://x/',hostname:'x'},history:{replaceState(){}},localStorage:LS,sessionStorage:{getItem:()=>null,setItem(){}},
 fetch:()=>rep(200,{}),performance:{now:()=>1},matchMedia:()=>({matches:false,addEventListener(){}}),requestAnimationFrame(){},addEventListener(){},getComputedStyle:()=>S,screen:S,innerWidth:400,innerHeight:800,devicePixelRatio:1,crypto:{getRandomValues:a=>a},TextEncoder,atob:x=>x,btoa:x=>x};
ctx.globalThis=ctx; vm.createContext(ctx);
let erreur=null; try { vm.runInContext(code,ctx); } catch(e) { erreur=String(e); }
const X=ctx.__X;
const tic=()=>new Promise(r=>setTimeout(r,30));
const clic=(k,dans=true)=>{ const b={dataset:{nv:k},closest:s=>s==='#nv'?(dans?{}:null):null};
  const ev={target:{closest:s=>s==='[data-nv]'?b:null},preventDefault(){}};
  for (const f of ecoute.click||[]) { try { f(ev); } catch(e) {} } };
const touche=k=>{ for (const f of ecoute.keydown||[]) { try { f({key:k}); } catch(e) {} } };
const vu=()=>els.nv?{h:els.nv.innerHTML,hidden:els.nv.hidden}:null;
const raz=()=>{ store={}; delete els.nv; };
const essai=(nom,o,avant)=>{ raz(); if (avant) avant(); X.nvPlanifier(o); out[nom]=vu(); };
(async()=>{ out.erreur=erreur; await tic(); await tic();
  ctx.setTimeout=(f)=>{ f(); return 0; };                          // l'attente de 2,5 s passe tout de suite
  out.apresChargement=vu();                                        // rien tout seul au chargement (attente de 2,5 s)
  const st0=JSON.stringify(X.stats());
  raz(); X.setTarifs({mois:9.99,trimestre:26.99,annee:99.99},null);
  X.nvPlanifier({ok:true,compte:null}); out.e1=vu(); out.attrs=els.nv&&els.nv.attrs;
  clic('suivant'); out.e2=vu();
  clic('bilan'); out.e3=vu();
  clic('plus'); out.fin=vu(); out.store={...store};
  X.nvPlanifier({ok:true,compte:null}); out.deja=vu();               // déjà vu : plus jamais tout seul
  clic('ouvrir',false); out.rouvert=vu();                            // le lien du bas de page, lui, le rouvre
  clic('passer'); out.passe=vu();
  out.stats={...X.stats()}; out.st0=JSON.parse(st0);
  essai('compte',{ok:true,compte:{email:'a@b.c'}});
  essai('admin',{ok:true,compte:null,admin:true});
  essai('robot',{ok:true,compte:null},()=>{ctx.navigator.userAgent='Mozilla/5.0 (compatible; Googlebot/2.1)';});
  essai('inspection',{ok:true,compte:null},()=>{ctx.navigator.userAgent='Mozilla/5.0 Google-InspectionTool/1.0';});
  essai('pilote',{ok:true,compte:null},()=>{ctx.navigator.userAgent='Mozilla/5.0 Mobile';ctx.navigator.webdriver=true;});
  ctx.navigator.webdriver=false;
  essai('fond',{ok:true,compte:null},()=>{fond.hidden=false;}); fond.hidden=true;
  essai('onb',{ok:true,compte:null},()=>{X.setONB(true);}); X.setONB(false);
  essai('toast',{ok:true,compte:null},()=>{els['onb-toast']={};}); delete els['onb-toast'];
  essai('legal',{ok:true,compte:null},()=>{ctx.location.hash='#cgv';}); ctx.location.hash='';
  essai('sansStockage',{ok:true,compte:null},()=>{ctx.localStorage={getItem(){throw new Error('x')},setItem(){throw new Error('x')}};}); ctx.localStorage=LS;
  ctx.location.hostname='gamesetalgo.com';
  essai('siteSansReponse',{ok:false,erreur:'defaut'});
  essai('siteSansCompte',{ok:true,compte:null});
  ctx.location.hostname='x';
  essai('secours',{ok:false,erreur:'defaut'});                       // copie de secours sans comptes
  raz(); X.nvPlanifier({ok:true,compte:null}); touche('Escape'); out.echap=vu(); out.echapStore={...store};
  raz(); X.nvPlanifier({ok:true,compte:null}); X.nvCacher(); out.cache=vu(); out.cacheStore={...store};
  raz(); X.setTarifs(null,null); X.nvOuvrir(); clic('suivant'); clic('suivant'); out.sansPrix=vu();
  raz(); X.setTarifs({mois:9.99,trimestre:26.99,annee:99.99},{annee:49.99}); X.nvOuvrir(); clic('suivant'); clic('suivant'); out.lancement=vu();
  X.setL('en'); raz(); X.nvOuvrir(); out.en1=vu(); clic('suivant'); clic('suivant'); out.en3=vu();
  console.log(JSON.stringify(out)); })();
"""


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_page_dans_les_bouchons_node(tmp_path):
    big = max(re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', H, re.S), key=len)
    i = big.rstrip().rfind('})();')
    big = big[:i] + ('\n;globalThis.__X={nvPlanifier,nvOuvrir,nvCacher,stats:()=>STAT.e,setL:v=>{L=v},setONB:v=>{ONB.ouvert=v},'
                     'setTarifs:(a,b)=>{TARIFS_SITE=a;LANC_SITE=b}};\n') + big[i:]
    (tmp_path / 'page.js').write_text(big, encoding='utf-8')
    out = subprocess.run(['node', '-e', JS, str(tmp_path / 'page.js')], capture_output=True, text=True, timeout=120)
    r = json.loads(out.stdout.strip().splitlines()[-1].replace('\u202f', ' ').replace('\xa0', ' '))
    assert r['erreur'] is None, r['erreur']
    assert r['apresChargement'] is None
    e1, e2, e3 = r['e1'], r['e2'], r['e3']
    assert not e1['hidden'] and 'Nouveau ici ? · 1/3' in e1['h'] and 'Le % de l’algo' in e1['h']
    assert '20 000 fois, point par point' in e1['h'] and 'Aucune cote' in e1['h'] and 'data-nv="passer"' in e1['h']
    assert r['attrs'] == {'role': 'dialog', 'aria-modal': 'false', 'aria-labelledby': 'nv-t'}
    assert 'On montre tout' in e2['h'] and 'erreurs comprises' in e2['h'] and 'data-nv="bilan"' in e2['h'] and '2/3' in e2['h']
    assert '3/3' in e3['h'] and 'Tous les matchs en entier' in e3['h'] and 'La courbe des prix' in e3['h']
    assert '« Son passé à ce prix »' in e3['h'] and 'Les alertes' in e3['h'] and 'data-nv="plus"' in e3['h']
    assert '9,99 € par mois · 99,99 € l’année' in e3['h']
    assert r['fin']['hidden'] and 'gsa_nv_vu' in r['store']
    assert r['deja']['hidden'] and not r['rouvert']['hidden'] and r['passe']['hidden']
    st, st0 = r['stats'], r['st0']
    d = {k: st.get(k, 0) - st0.get(k, 0) for k in ('nv_ouvert', 'nv_suivant', 'nv_passer', 'nv_plus')}
    assert d == {'nv_ouvert': 2, 'nv_suivant': 2, 'nv_passer': 1, 'nv_plus': 1}, d
    for k in ('compte', 'admin', 'robot', 'inspection', 'pilote', 'fond', 'onb', 'toast', 'legal', 'sansStockage', 'siteSansReponse'):
        assert r[k] is None, k
    assert not r['siteSansCompte']['hidden'] and not r['secours']['hidden']
    assert r['echap']['hidden'] and 'gsa_nv_vu' in r['echapStore']
    assert r['cache']['hidden'] and r['cacheStore'] == {}                 # caché par la boîte du compte : rien de retenu
    assert 'nv-prix' not in r['sansPrix']['h'] and '€' not in r['sansPrix']['h'] and 'Découvrir Plus' in r['sansPrix']['h']
    assert '9,99 € par mois · 49,99 € l’année' in r['lancement']['h']
    assert 'New here? · 1/3' in r['en1']['h'] and 'point by point' in r['en1']['h']
    assert '€49.99 a year' in r['en3']['h'] and 'Discover Plus' in r['en3']['h']
    for k, v in r.items():
        if isinstance(v, dict) and 'h' in v:
            assert 'undefined' not in v['h'] and 'NaN' not in v['h'], k
