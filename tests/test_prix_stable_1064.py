"""1064 (17/12/2026, Lucas : « quand la variation arrondit à 0 %, afficher Prix stable ») — partout où la variation du
prix depuis l'ouverture est écrite (accueil et fiches du tennis : carte offerte, carte Plus, mini courbes ; fiche d'un
match de basket ; pages des joueurs générées par scripts/pages_seo.py), une variation qui s'affiche « 0 % » (moins de
0,5 % en valeur absolue, l'affichage arrondit à l'unité) s'écrit « Prix stable » (« Stable price » en anglais), et plus
« En hausse de 0 % ». Pas de réseau ; rien n'est écrit dans le dépôt (tmp_path)."""
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
B = (R / 'algo' / 'basket.html').read_text(encoding='utf-8')
INTERDITS_BLOC = (r'\bcotes?\b', r'odds', r'value', r'pinnacle', r'march[ée]', r'\bparis?\b', r'\bbet')
NODE = shutil.which('node')

# ------------------------------------------------------------------------------------------ accueil (index.html)
JS_ACCUEIL = r"""
const fs=require('fs'), vm=require('vm');
process.on('unhandledRejection',()=>{}); process.on('uncaughtException',()=>{});
const code=fs.readFileSync(process.argv[1],'utf8');
const mk=()=>{const f=function(){return P;};const P=new Proxy(f,{get:(t,k)=>{if(k===Symbol.toPrimitive)return()=>'';if(k==='then'||(typeof k==='string'&&k.startsWith('__')))return undefined;if(k==='length')return 0;if(k===Symbol.iterator)return function*(){};return P;},set:()=>true,apply:()=>P,construct:()=>P});return P;};
const S=mk();
const now=Date.now(), iso=t=>new Date(t).toISOString().slice(0,16)+'Z';
const C=v=>v.map((x,i)=>[iso(now-(5-i)*3600e3),x]);
const CLE='alpha beta|gamma delta';
// joueur 1 : 1,58 → 1,585 (+0,3 %, arrondi 0 %) ; joueur 2 : 2,40 → 2,40 (0 %)
const MDJ={genere_le:iso(now),matchs:{[CLE]:{d:iso(now+6*3600e3),maj:iso(now-600e3),fige:false,j:[{c:C([1.58,1.6,1.585])},{c:C([2.4,2.3,2.4])}]}}};
const rep=(st,j)=>Promise.resolve({ok:st===200,status:st,json:()=>Promise.resolve(j)});
const fetchStub=u=>{u=String(u); if(u==='/bc/mdj.json')return rep(200,MDJ); if(u.startsWith('/bc/'))return rep(403,{plus:false}); return rep(200,{});};
const ctx={console,setTimeout:(f,ms)=>{if((ms||0)<1000)setTimeout(()=>{try{f()}catch(e){}},2);return 0;},clearTimeout(){},setInterval(){return 0},clearInterval(){},Promise,JSON,Math,Date,Intl,Object,Array,String,Number,Boolean,Set,Map,RegExp,Error,Symbol,parseInt,parseFloat,isFinite,encodeURIComponent,decodeURIComponent,URL,URLSearchParams,
 document:S,window:S,navigator:{language:'fr-FR',userAgent:'node'},location:{search:'',hash:'',pathname:'/',href:'https://x/',hostname:'x'},history:{replaceState(){}},localStorage:{getItem:()=>null,setItem(){},removeItem(){}},sessionStorage:{getItem:()=>null,setItem(){}},
 fetch:fetchStub,performance:{now:()=>1},matchMedia:()=>({matches:false,addEventListener(){}}),requestAnimationFrame(){},addEventListener(){},getComputedStyle:()=>S,screen:S,innerWidth:400,innerHeight:800,devicePixelRatio:1,crypto:{getRandomValues:a=>a},TextEncoder,atob:x=>x,btoa:x=>x};
ctx.globalThis=ctx; vm.createContext(ctx);
let erreur=null; try { vm.runInContext(code,ctx); } catch(e) { erreur=String(e); }
const X=ctx.__X, M={uid:'u-mdj',home:'Alpha Beta',away:'Gamma Delta',circuit:'ATP',surface:'Hard',cotes_justes:[1.6,2.6],p_home:.62};
const el=()=>({attrs:{},innerHTML:'',hidden:true,isConnected:true,title:'',classList:{l:[],add(c){this.l.push(c)}},getAttribute(k){return this.attrs[k]},setAttribute(k,v){this.attrs[k]=v}});
const tic=()=>new Promise(r=>setTimeout(r,30));
(async()=>{ const out={erreur}; await tic(); await tic();
  X.setD({matchs:[M],match_du_jour:{uid:'u-mdj'}});
  out.notes={};
  for (const L of ['fr','en']) { X.setL(L); out.notes[L]=[0,0.3,-0.3,0.49,-0.49,0.5,-0.5,0.8,-1.2,8.2,-9.2,null,'x'].map(v=>X.pdxNote(v)); out['offert_'+L]=X.pdxOffert(M, X.mdjDe(MDJ, M)); }
  out.stable=[0,0.49,-0.49,0.5,-0.5,3].map(v=>X.pdxStable(v));
  out.sens=[0,0.4,-0.4,0.5,-0.5,7,-7].map(v=>X.pdxSens(v));
  X.setL('fr');
  const B={tranches:[['1,50–1,80',40,24,60,58]]};
  out.joueur=X.pdxJoueur('Alpha Beta',B,{tr:'1,50–1,80',mv:0.3,c:C([1.58,1.6,1.585])},M);
  out.joueurBouge=X.pdxJoueur('Alpha Beta',B,{tr:'1,50–1,80',mv:-0.6,c:C([1.6,1.59])},M);
  const sp=[el(),el()]; sp[0].attrs['data-spk-mdj']='0'; sp[1].attrs['data-spk-mdj']='1';
  const doc={querySelector:()=>null,querySelectorAll:s=>s==='#mdj-zone [data-spk-mdj]'?sp:[]};
  ctx.document=new Proxy(doc,{get:(t,k)=>k in t?t[k]:S[k]});
  X.majSpkMdj(M); await tic(); out.spk=sp.map(s=>[s.classList.l,s.title]);
  console.log(JSON.stringify(out)); })();
"""


@pytest.mark.skipif(NODE is None, reason='node absent')
def test_accueil_prix_stable_sous_node(tmp_path):
    """Le script de la page tourne dans les bouchons node ; « Prix stable » sous 0,5 %, « En hausse de 1 % » à 0,5 %."""
    big = max(re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', I, re.S), key=len)
    i = big.rstrip().rfind('})();')
    big = big[:i] + ('\n;globalThis.__X={pdxNote,pdxStable,pdxSens,pdxOffert,pdxJoueur,mdjDe,majSpkMdj,setL:v=>{L=v},setD:v=>{D=v}};\n') + big[i:]
    (tmp_path / 'page.js').write_text(big, encoding='utf-8')
    out = subprocess.run([NODE, '-e', JS_ACCUEIL, str(tmp_path / 'page.js')], capture_output=True, text=True, timeout=120)
    r = json.loads(out.stdout.strip().splitlines()[-1])
    assert r['erreur'] is None, r['erreur']
    fr, en = r['notes']['fr'], r['notes']['en']
    assert fr[:5] == ['= Prix stable depuis l’ouverture.'] * 5 and en[:5] == ['= Stable price since opening.'] * 5
    assert fr[5] == '▲ En hausse de 1 % depuis l’ouverture.' and fr[6] == '▼ En baisse de 1 % depuis l’ouverture.'
    assert fr[7] == '▲ En hausse de 1 % depuis l’ouverture.' and fr[8] == '▼ En baisse de 1 % depuis l’ouverture.'
    assert fr[9] == '▲ En hausse de 8 % depuis l’ouverture.' and fr[10] == '▼ En baisse de 9 % depuis l’ouverture.'
    assert en[5] == '▲ Up 1% since opening.' and en[10] == '▼ Down 9% since opening.'
    assert fr[11] == fr[12] == '= Prix stable depuis l’ouverture.'                      # valeur absente : rien d'inventé
    for x in fr + en:
        assert not re.search(r'\b0 ?%', x), x                                           # jamais « 0 % »
    assert r['stable'] == [True, True, True, False, False, False]
    assert r['sens'] == ['eq', 'eq', 'eq', 'up', 'dn', 'up', 'dn']
    # la carte offerte : les deux joueurs stables (0,3 % et 0 %)
    o = r['offert_fr']
    assert o.count('= Prix stable depuis l’ouverture.') == 2 and 'En hausse' not in o and 'de 0 %' not in o and o.count('<svg') == 2
    assert r['offert_en'].count('= Stable price since opening.') == 2 and 'Up 0' not in r['offert_en']
    # la carte Plus d'un joueur : stable, ou bien le vrai sens
    assert '= Prix stable depuis l’ouverture.' in r['joueur'] and 'En hausse' not in r['joueur']
    assert '▼ En baisse de 1 % depuis l’ouverture.' in r['joueurBouge']
    # les mini courbes du match du jour : couleur neutre, et le titre le dit
    assert [s[0] for s in r['spk']] == [['eq'], ['eq']] and all(s[1].endswith(' · Prix stable') for s in r['spk'])


def test_accueil_source():
    """Plus aucune écriture « En hausse de » hors de pdxNote ; le bloc 877 reste propre ; règles du fichier."""
    i, j = I.index('// 877 (Lucas'), I.index('function rendAvantMatch(m){')
    bloc = I[i:j].split('\n', 4)[-1]
    for motif in INTERDITS_BLOC:                                                        # la règle du bloc (comme 1049)
        assert not re.search(motif, bloc), motif
    for motif in INTERDITS_BLOC[:-2] + (r'\bparier\b', r'\bbet'):
        assert not re.search(motif, bloc, re.I), motif
    k = I.index('function pdxNote(mv) {')
    note = I[k:I.index('\n}\n', k)]
    assert "if (pdxStable(mv)) return" in note and 'Prix stable' in note and 'Stable price' in note
    assert I.count("'En hausse de'") == 1 and I.count("'En baisse de'") == 1 and "'En hausse'" not in I
    assert 'mv >= 0 ?' not in bloc                                                       # « ▲ … 0 % » n'existe plus
    assert "function pdxStable(mv) { return Math.round(Math.abs(Number(mv) || 0)) === 0; }" in I
    assert I.count('pdxSens(') >= 5 and "(mv > 0 ? 'up' : mv < 0 ? 'dn' : 'eq')" not in I and "(e.mv > 0 ? 'up'" not in I
    assert I.count('const note = pdxNote(mv);') == 1 and I.count('let note = pdxNote(mv);') == 1
    assert 'capture' not in I and I.count('href="methode.html"') == 2


# ------------------------------------------------------------------------------------------------ basket.html
def _bdx_bloc(en):
    k = B.index('const bdxNum = s =>')
    morceau = B[k:B.index('function bdxOffert(o, dx)', k)]
    pre = (f"const EN = {'true' if en else 'false'}; const tx = (f, e) => EN ? e : f; const LOC = EN ? 'en-GB' : 'fr-FR';\n"
           "const esc = s => String(s == null ? '' : s).replace(/[&<>\"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c]));\n"
           "const dec = (x, n = 1) => x == null || isNaN(x) ? '—' : Number(x).toLocaleString(LOC, {minimumFractionDigits: n, maximumFractionDigits: n});\n")
    post = r"""
const t0 = Date.UTC(2026, 11, 17, 8), C = v => v.map((x, i) => [new Date(t0 + i * 3 * 3600e3).toISOString(), x]);
const dx = {j: [{c: C([1.80, 1.805, 1.808])}, {c: C([2.10, 2.099])}]}, dy = {j: [{c: C([1.80, 1.809])}, {c: C([2.10, 2.0895])}]},
  dz = {j: [{c: C([1.80, 1.98])}, {c: C([2.10, 1.89])}]};
console.log(JSON.stringify([bdxBloc(dx, 0), bdxBloc(dx, 1), bdxBloc(dy, 0), bdxBloc(dy, 1), bdxBloc(dz, 0), bdxBloc(dz, 1)]));
"""
    return pre + morceau + post


@pytest.mark.skipif(NODE is None, reason='node absent')
def test_basket_prix_stable_sous_node(tmp_path):
    for en in (False, True):
        f = tmp_path / f'b{int(en)}.js'
        f.write_text(_bdx_bloc(en), encoding='utf-8')
        o = json.loads(subprocess.run([NODE, str(f)], capture_output=True, text=True, check=True).stdout)
        if not en:
            assert o[0].endswith('<p>= Prix stable depuis l’ouverture.</p></div>') and o[1].endswith('<p>= Prix stable depuis l’ouverture.</p></div>')
            assert '▲ En hausse de 1 % depuis l’ouverture.' in o[2] and '▼ En baisse de 1 % depuis l’ouverture.' in o[3]   # 0,5 % : 1 %
            assert '▲ En hausse de 10 % depuis l’ouverture.' in o[4] and '▼ En baisse de 10 % depuis l’ouverture.' in o[5]
        else:
            assert o[0].endswith('<p>= Stable price since opening.</p></div>') and 'Up 1% since opening.' in o[2] and 'Down 10% since opening.' in o[5]
        for x in o:
            assert not re.search(r'\b0 ?%', x) and 'Stable depuis' not in x and 'Steady' not in x


# ---------------------------------------------------------------------------------- pages des joueurs (pages_seo)
@pytest.mark.skipif(NODE is None, reason='node absent')
def test_pages_joueurs_prix_stable_sous_node(tmp_path):
    import pages_seo as PS
    harnais = r"""
const now = Date.now(), iso = t => new Date(t).toISOString().slice(0, 16) + 'Z', C = v => v.map((x, i) => [iso(now - (4 - i) * 3600e3), x]);
const MV = Number(process.argv[2]), LANG = process.argv[3];
const D = {matchs: {'alpha beta|gamma delta': {d: iso(now + 5 * 3600e3), j: [{tr: '1,50–1,80', mv: MV, c: C([1.60, 1.61, 1.605])}, {c: []}]}}};
const z = {getAttribute: () => 'alpha beta', nextSibling: null, parentNode: {insertBefore(s) { console.log(JSON.stringify(s.innerHTML)); }}};
globalThis.window = {fetch: 1};
globalThis.navigator = {};
globalThis.location = {hostname: 'x'};
globalThis.document = {documentElement: {lang: LANG}, querySelector: s => s === '.fj-bc[data-bc]' ? z : null, createElement: () => ({})};
globalThis.fetch = () => Promise.resolve({ok: true, json: () => Promise.resolve(D)});
"""
    f = tmp_path / 'p.js'
    f.write_text(harnais + PS.PDX_JS, encoding='utf-8')
    sortie = {}
    for mv, lang in ((0.3, 'fr'), (-0.4, 'en'), (0, 'fr'), (0.5, 'fr'), (-2.6, 'en')):
        r = subprocess.run([NODE, str(f), str(mv), lang], capture_output=True, text=True, check=True, timeout=60)
        sortie[(mv, lang)] = json.loads(r.stdout.strip().splitlines()[-1])
    assert '<p>= Prix stable depuis l’ouverture · tranche du moment\xa0: 1,50–1,80.</p>' in sortie[(0.3, 'fr')]
    assert '<p>= Prix stable depuis l’ouverture' in sortie[(0, 'fr')]
    assert '<p>= Stable price since opening · current range: 1,50–1,80.</p>' in sortie[(-0.4, 'en')]
    assert 'a monté de 1 % depuis l’ouverture' in sortie[(0.5, 'fr')] and '▲ ' in sortie[(0.5, 'fr')]
    assert '▼ His od' + 'ds shortened by 3% since opening' in sortie[(-2.6, 'en')]
    for x in sortie.values():
        assert not re.search(r'de 0 %|by 0%', x)


def test_pages_seo_blocs_publics():
    import pages_seo as PS
    for nom in ('PDX_JS', 'BC_JS'):
        texte = getattr(PS, nom)
        for motif in INTERDITS_BLOC:
            assert not re.search(motif, texte, re.I), (nom, motif)
    assert 'Math.round(Math.abs(mv))===0' in PS.PDX_JS and 'Prix stable' in PS.PDX_JS and 'Stable price' in PS.PDX_JS
    assert "timeZone:'Europe/Brussels'" in PS.PDX_JS
