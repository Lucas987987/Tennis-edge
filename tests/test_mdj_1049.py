"""1049 (16/12/2026, Lucas : « montrer la courbe sans nom de book sur le match du jour à tout le monde », vitrine de
l'accès Plus) — un petit fichier PUBLIC, à part de direct.json : la seule courbe du match du jour (ni tranche, ni
mouvement, ni bilan, ni nom de book, aucun autre match), servi à tous par le worker (/bc/mdj.json) ; sur la page, les
mini courbes de la carte du match du jour de l'accueil et, sans accès Plus, la courbe complète sur sa fiche."""
import datetime as dt
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
sys.path.insert(0, str(R / 'tests'))
import prix_direct as PD  # noqa: E402
from test_prix_direct_1037 import N, ligne, pts  # noqa: E402

I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
UID = '2026-12-16_juan_cruz_martin_manzano_andrea_colombo'


def site(tmp_path, uid=UID, home='Juan Cruz Martin Manzano', away='Andrea Colombo'):
    (tmp_path / 'algo').mkdir(exist_ok=True)
    doc = {'match_du_jour': {'jour': '2026-12-16', 'uid': uid},
           'matchs': [{'uid': UID, 'home': home, 'away': away}, {'uid': 'autre', 'home': 'Rafael Nadal', 'away': 'Roger Federer'}]}
    (tmp_path / 'algo' / 'donnees.json').write_text(json.dumps(doc), encoding='utf-8')


def deux_matchs():
    h, a = pts([1.58, 1.60, 1.71]), pts([2.40, 2.30, 2.18])
    return PD.courbes([ligne('pinnacle', a, h, uid='u1', home='Andrea Colombo', away='Juan Cruz Martin Manzano'),   # ordre inverse du site
                       ligne('pinnacle', h, a, uid='u2', home='Rafael Nadal', away='Novak Djokovic')], N)


def test_seulement_le_match_du_jour_sans_les_cles_privees(tmp_path):
    site(tmp_path)
    cles = PD.match_du_jour(str(tmp_path))
    assert cles == ('juan cruz martin manzano', 'andrea colombo')
    doc = PD.construire(deux_matchs(), N)
    assert len(doc['matchs']) == 4                                   # direct.json : les deux matchs, dans les deux ordres
    pub = PD.public_mdj(doc, cles)
    assert set(pub) == {'genere_le', 'matchs'}
    assert list(pub['matchs']) == ['juan cruz martin manzano|andrea colombo']      # l'ordre du site, et lui seul
    e = pub['matchs']['juan cruz martin manzano|andrea colombo']
    assert set(e) == {'d', 'maj', 'fige', 'j'} and e['fige'] is False and e['d'] == '2026-12-16T13:00Z'
    assert [set(x) for x in e['j']] == [{'c'}, {'c'}]
    assert e['j'][0]['c'][0] == ['2026-12-15T17:00Z', 1.58] and e['j'][1]['c'][-1][1] == 2.18   # joueur du site d'abord
    t = json.dumps(pub, ensure_ascii=False)
    for interdit in ('"tr"', '"mv"', '"o"', '–', 'tranches', 'pinnacle', 'nadal', 'djokovic', 'bet365'):
        assert interdit not in t.lower(), interdit


def test_pas_de_courbe_ou_pas_de_match_du_jour(tmp_path):
    doc = PD.construire(deux_matchs(), N)
    assert PD.public_mdj(doc, None) == {'genere_le': doc['genere_le'], 'matchs': {}}
    assert PD.public_mdj(doc, ('rafael nadal', 'roger federer'))['matchs'] == {}
    assert PD.match_du_jour(str(tmp_path)) is None                   # pas de fichier du site
    site(tmp_path, uid='inconnu')
    assert PD.match_du_jour(str(tmp_path)) is None
    (tmp_path / 'algo' / 'donnees.json').write_text('pas du json', encoding='utf-8')
    assert PD.match_du_jour(str(tmp_path)) is None
    bad = {'genere_le': 'x', 'matchs': {'a|b': {'d': 'x', 'j': [{'tr': '1', 'c': [['t', 1.5]]}]}}}
    assert PD.public_mdj(bad, ('a', 'b'))['matchs'] == {}            # une courbe incomplète : rien


def test_meme_passage_que_direct(tmp_path, monkeypatch):
    """main écrit direct.json ET, à côté, le fichier public ; le journal ne montre ni nom ni prix."""
    site(tmp_path)
    now = dt.datetime.now(dt.timezone.utc).replace(second=0, microsecond=0)
    iso = lambda d: d.strftime('%Y-%m-%dT%H:%M:%SZ')
    h = [[iso(now - dt.timedelta(hours=5 - i)), v] for i, v in enumerate([1.58, 1.60, 1.71])]
    a = [[iso(now - dt.timedelta(hours=5 - i)), v] for i, v in enumerate([2.40, 2.30, 2.18])]
    L = [ligne('pinnacle', h, a, debut=iso(now + dt.timedelta(hours=6))),
         ligne('pinnacle', h, a, uid='u2', home='Rafael Nadal', away='Novak Djokovic', debut=iso(now + dt.timedelta(hours=6)))]
    import direct_matchs as DM
    monkeypatch.setattr(DM, 'lignes', lambda p: iter(L))
    monkeypatch.setenv('CURVES', str(tmp_path / 'x.jsonl'))
    out = []
    monkeypatch.setattr('builtins.print', lambda *x, **k: out.append(' '.join(map(str, x))))
    sortie = tmp_path / 'gsa_bc_direct.json'
    assert PD.main(['x', str(tmp_path), str(sortie)]) == 0
    full = json.loads(sortie.read_text(encoding='utf-8'))
    pub = json.loads((tmp_path / PD.MDJ).read_text(encoding='utf-8'))
    assert len(full['matchs']) == 4 and list(pub['matchs']) == ['juan cruz martin manzano|andrea colombo']
    assert 'tr' not in json.dumps(pub) and 'nadal' not in json.dumps(pub)
    assert out[0] == 'match du jour : courbe offerte' and out[-1] == 'prix en direct : 2 match(s)'
    assert not any(re.search(r'\d,\d|\d\.\d|juan|colombo|nadal', l, re.I) for l in out)
    # le match du jour change et n'a pas de courbe : le fichier public se vide (la courbe de la veille ne reste pas)
    site(tmp_path, uid='autre')
    autre = tmp_path / 'mdj_autre.json'
    assert PD.main(['x', str(tmp_path), str(sortie), str(autre)]) == 0
    assert json.loads(autre.read_text(encoding='utf-8'))['matchs'] == {}


def test_envoi_workflow_et_worker():
    import cotes_privees as CP
    assert ('/tmp/gsa_bc_mdj.json', 'prive/site/bilan_cotes/mdj.json') in CP.SITE_LAB
    assert ('/tmp/gsa_bc_direct.json', 'prive/site/bilan_cotes/direct.json') in CP.SITE_LAB
    assert PD.MDJ == 'gsa_bc_mdj.json'                                # à côté de /tmp/gsa_bc_direct.json (workflow)
    y = (R / '.github' / 'workflows' / 'courbes_alertes.yml').read_text(encoding='utf-8')
    assert y.index('prix_direct.py . /tmp/gsa_bc_direct.json') < y.index('python3 scripts/cotes_privees.py site')
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "export const BC_MDJ = '/bc/mdj.json';" in w and "'Cache-Control': 'public, max-age=120'" in w
    assert 'if (chemin === BC_MDJ) return courbeMdj(req, env);' in w
    regle = re.compile(re.search(r'export const BILAN_COTES = /(.+?)/;', w).group(1).replace('\\/', '/'))
    assert not regle.match('/bc/mdj.json') and regle.match('/bc/direct.json')       # la règle Plus ne prend pas mdj
    f = re.search(r'export async function courbeMdj\(req, env\) \{[\s\S]*?\n\}', w).group(0)
    assert 'accesPlus' not in f and "'prive/site/bilan_cotes/mdj.json'" in f
    d = (R / '.github' / 'workflows' / 'deploy_algo.yml').read_text(encoding='utf-8')
    assert 'workers/algo/test_mdj_1049.mjs' in d


def test_morceaux_de_page():
    for x in ("fetch('/bc/mdj.json', {cache: 'no-cache'})", 'function pdxOffert(m, dx)', 'function majSpkMdj(m)',
              '<i class="spk" data-spk-mdj="0"></i><b>${pc0(m.p_home)}</b>', '<i class="spk" data-spk-mdj="1"></i><b>${pc0(1-m.p_home)}</b>',
              "${spk ? '<i class=\"spk\" data-spk-mdj=\"0\"></i>' : ''}<span class=\"pc\">${pc0(p)}</span>",
              'majSpkMdj(m);                                                   // 1049', 'if (spk) majSpkMdj(m);',
              'Courbe offerte sur le match du jour · avec Plus : sur tous les matchs, et son passé à ce prix',
              'Free chart on the match of the day · with Plus: on every match, and his record at this price',
              'if (estCourbeOfferte(m.uid)) {', '.duelx .ligne.a-spk{grid-template-columns:1fr auto auto}'):
        assert x in I, x
    f = re.search(r'function pdxOffert\(m, dx\) \{[\s\S]*?\n\}', I).group(0)
    for x in ('pdxVerdict', 'tranches', '.tr', 'Gagnés', 'pdx-b', 'mouvement'):          # aucun bilan dans la courbe offerte
        assert x not in f, x
    assert 'data-pdx-cta' in f and 'pdxCourbe({c}, null)' in f
    i = I.index('// 877 (Lucas'); j = I.index('function rendAvantMatch(m){')
    bloc = I[i:j].split('\n', 4)[-1]
    for mot in (r'\bcotes?\b', r'odds', r'value', r'pinnacle', r'march[ée]', r'\bbet', r'(?i)\bcotes?\b', r'(?i)\bodds\b',
                r'(?i)\bvalue\b', r'(?i)pinnacle', r'(?i)march[ée]', r'(?i)\bparier\b', r'(?i)\bbet'):
        assert not re.search(mot, bloc), mot
    k = I.index('// 1049 (16/12/2026'); bloc49 = I[k:I.index('function pdxBornes(tr)', k)]
    assert not re.search(r'(?i)\bparis?\b', bloc49)
    assert 'capture' not in I and I.count('href="methode.html"') == 2


JS = r"""
const fs=require('fs'), vm=require('vm');
process.on('unhandledRejection',()=>{}); process.on('uncaughtException',()=>{});
const code=fs.readFileSync(process.argv[1],'utf8');
const mk=()=>{const f=function(){return P;};const P=new Proxy(f,{get:(t,k)=>{if(k===Symbol.toPrimitive)return()=>'';if(k==='then'||(typeof k==='string'&&k.startsWith('__')))return undefined;if(k==='length')return 0;if(k===Symbol.iterator)return function*(){};return P;},set:()=>true,apply:()=>P,construct:()=>P});return P;};
const S=mk();
const now=Date.now(), iso=t=>new Date(t).toISOString().slice(0,16)+'Z';
const C=v=>v.map((x,i)=>[iso(now-(5-i)*3600e3),x]);
const MDJ={genere_le:iso(now),matchs:{'juan cruz martin manzano|andrea colombo':{d:iso(now+6*3600e3),maj:iso(now-600e3),fige:false,j:[{c:C([1.58,1.6,1.71])},{c:C([2.4,2.3,2.18])}]}}};
let PLUS=false;
const rep=(st,j)=>Promise.resolve({ok:st===200,status:st,json:()=>Promise.resolve(j)});
const fetchStub=u=>{u=String(u);
  if(u==='/bc/mdj.json')return rep(200,MDJ);
  if(u==='/bc/direct.json')return PLUS?rep(200,{matchs:{'juan cruz martin manzano|andrea colombo':{d:MDJ.matchs['juan cruz martin manzano|andrea colombo'].d,maj:iso(now),j:[{tr:'1,50–1,80',mv:8.2,c:C([1.58,1.71])},{tr:'1,80–2,20',mv:-9.2,c:C([2.4,2.18])}]}}}):rep(403,{plus:false});
  if(u.startsWith('/bc/'))return PLUS?rep(200,{}):rep(403,{plus:false});
  return rep(200,{});};
const ctx={console,setTimeout:(f,ms)=>{if((ms||0)<1000)setTimeout(()=>{try{f()}catch(e){}},2);return 0;},clearTimeout(){},setInterval(){return 0},clearInterval(){},Promise,JSON,Math,Date,Intl,Object,Array,String,Number,Boolean,Set,Map,RegExp,Error,Symbol,parseInt,parseFloat,isFinite,encodeURIComponent,decodeURIComponent,URL,URLSearchParams,
 document:S,window:S,navigator:{language:'fr-FR',userAgent:'node'},location:{search:'',hash:'',pathname:'/',href:'https://x/',hostname:'x'},history:{replaceState(){}},localStorage:{getItem:()=>null,setItem(){},removeItem(){}},sessionStorage:{getItem:()=>null,setItem(){}},
 fetch:fetchStub,performance:{now:()=>1},matchMedia:()=>({matches:false,addEventListener(){}}),requestAnimationFrame(){},addEventListener(){},getComputedStyle:()=>S,screen:S,innerWidth:400,innerHeight:800,devicePixelRatio:1,crypto:{getRandomValues:a=>a},TextEncoder,atob:x=>x,btoa:x=>x};
ctx.globalThis=ctx; vm.createContext(ctx);
let erreur=null; try { vm.runInContext(code,ctx); } catch(e) { erreur=String(e); }
const X=ctx.__X, M={uid:'u-mdj',home:'Juan Cruz Martin Manzano',away:'Andrea Colombo',circuit:'CH',surface:'Clay',cotes_justes:[1.6,2.6],p_home:.62};
const el=()=>({attrs:{},innerHTML:'',hidden:true,isConnected:true,title:'',classList:{l:[],add(c){this.l.push(c)}},getAttribute(k){return this.attrs[k]},setAttribute(k,v){this.attrs[k]=v}});
const tic=()=>new Promise(r=>setTimeout(r,30));
(async()=>{ const out={erreur}; await tic(); await tic();          // le chargement de la page d'abord
  X.setD({matchs:[M,{...M,uid:'autre'}],match_du_jour:{uid:'u-mdj'}});
  for (const L of ['fr','en']) { X.setL(L); out['offert_'+L]=X.pdxOffert(M, X.mdjDe(MDJ, M)); }
  X.setL('fr');
  const fiche=el(); fiche.attrs['data-bcj']='u-mdj';
  const sp=[el(),el()]; sp[0].attrs['data-spk-mdj']='0'; sp[1].attrs['data-spk-mdj']='1';
  const doc={querySelector:s=>s==='[data-bcj]'?fiche:null,querySelectorAll:s=>s==='#mdj-zone [data-spk-mdj]'?sp:[]};
  ctx.document=new Proxy(doc,{get:(t,k)=>k in t?t[k]:S[k]});      // le reste de la page : les bouchons habituels
  X.remplirBCJ(); await tic(); out.sansPlus=fiche.innerHTML; out.sansPlusCache=fiche.hidden;
  X.majSpkMdj(M); await tic(); out.spk=sp.map(s=>[s.innerHTML,s.classList.l,s.title]);
  const autre=el(); autre.attrs['data-bcj']='autre'; doc.querySelector=s=>s==='[data-bcj]'?autre:null;
  X.remplirBCJ(); await tic(); out.autre=autre.innerHTML;
  const sp2=[el()]; sp2[0].attrs['data-spk-mdj']='0'; doc.querySelectorAll=()=>sp2; X.majSpkMdj({...M,uid:'autre'}); await tic(); out.spkAutre=sp2[0].innerHTML;
  PLUS=true; X.viderBC(); const f2=el(); f2.attrs['data-bcj']='u-mdj'; doc.querySelector=s=>s==='[data-bcj]'?f2:null;
  X.remplirBCJ(); await tic(); out.plus=f2.innerHTML;
  console.log(JSON.stringify(out)); })();
"""


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_page_dans_les_bouchons_node(tmp_path):
    """Le script de la page tourne dans les bouchons node ; sans Plus, la fiche du match du jour montre les deux courbes
    et l'appel, sans bilan ; un autre match garde l'appel 🔒 ; un abonné Plus garde sa carte « Son passé à ce prix »."""
    big = max(re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', I, re.S), key=len)
    i = big.rstrip().rfind('})();')
    big = big[:i] + ('\n;globalThis.__X={pdxOffert,mdjDe,majSpkMdj,remplirBCJ,setL:v=>{L=v},setD:v=>{D=v},'
                     'viderBC:()=>{for(const k in BCK)delete BCK[k];PDX.d=null;PDX.t=0}};\n') + big[i:]
    (tmp_path / 'page.js').write_text(big, encoding='utf-8')
    out = subprocess.run(['node', '-e', JS, str(tmp_path / 'page.js')], capture_output=True, text=True, timeout=120)
    r = json.loads(out.stdout.strip().splitlines()[-1])
    assert r['erreur'] is None, r['erreur']
    fr, en = r['offert_fr'], r['offert_en']
    assert fr.count('<svg') == 2 and en.count('<svg') == 2
    assert 'Courbe offerte sur le match du jour · avec Plus : sur tous les matchs, et son passé à ce prix' in fr
    assert 'Free chart on the match of the day' in en and 'Up 8% since opening.' in en and 'Leur co' + 'te en direct' in fr and 'Their od' + 'ds live' in en
    assert '1,58 ouverture' in fr and 'En hausse de 8 %' in fr and 'En baisse de 9 %' in fr and 'Challenger' in fr
    for x in ('Gagnés', 'Annoncé', 'tranche', 'pdx-v', 'undefined', 'NaN'):
        assert x not in fr, x
    assert r['sansPlus'] == fr and r['sansPlusCache'] is False
    assert [s[0].startswith('<svg') for s in r['spk']] == [True, True] and r['spk'][0][1] == ['up'] and r['spk'][1][1] == ['dn']
    assert r['spk'][0][2].endswith('1,58 → 1,71')
    assert '🔒' in r['autre'] and '<svg' not in r['autre']           # un autre match : l'appel seulement
    assert r['spkAutre'] == ''
    assert 'Son passé à ce prix' in r['plus'] and 'Courbe offerte' not in r['plus']   # abonné Plus : rien ne change
