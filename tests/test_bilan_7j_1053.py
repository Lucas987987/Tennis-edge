# -*- coding: utf-8 -*-
"""1053 (16/12/2026, Lucas : « 7 derniers jours » et « même choix de période pour tous les sports ») — le tableau des
scores : période « 7 derniers jours » (tennis : bilan_7j de vitrine.py, publié dans site_plus.json) ; le chiffre principal
et chaque ligne de sport (foot, EuroLeague·EuroCup, NBA) suivent la période choisie (bilan_periodes des fichiers publiés,
sinon recompté sur les résultats match par match déjà publiés) ; sous 30 matchs : « X sur N », jamais de %."""
import datetime as dt
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
for d in ('simulateur', 'scripts', 'basket', 'basket/nba', 'foot'):
    sys.path.insert(0, str(R / d))
import site_leger as SL  # noqa: E402
import previsions as PE  # noqa: E402
import previsions_foot as PV  # noqa: E402

H = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
VIT = (R / 'simulateur' / 'vitrine.py').read_text(encoding='utf-8')
NBA = (R / 'basket' / 'nba' / 'previsions_nba.py').read_text(encoding='utf-8')
FOOT = (R / 'foot' / 'previsions_foot.py').read_text(encoding='utf-8')


# ------------------------------------------------------------------------------------------------ côté Python
def test_tennis_bilan_7j_publie_comme_30j():
    assert "'bilan_7j': bilan(resultats, max(DEBUT_BILAN, (maintenant - dt.timedelta(days=6))" in VIT
    doc = {'matchs': [], 'bilan': {'depuis': '2026-10-21', 'calibration': [1]},
           'bilan_30j': {'depuis': '2026-11-17', 'calibration': [1], 'global': {}},
           'bilan_7j': {'depuis': '2026-12-10', 'calibration': [1], 'global': {'n': 12, 'vainqueurs': 8}}}
    site, plus = SL.decouper(doc)
    assert 'bilan_7j' not in site and plus['bilan_7j'] == {'depuis': '2026-12-10', 'global': {'n': 12, 'vainqueurs': 8}}
    assert 'bilan_7j' not in SL.libre(site)                  # rien de plus dans la version sans compte


def _s(debut, p, pd, pe, comp='E'):
    return {'comp': comp, 'debut': debut, 'p_dom': p, 'fige_le': debut, 'pd': pd, 'pe': pe}


def test_basket_bilan_periodes_jours_de_paris():
    S = {'_offerts': {}, 'a': _s('2026-12-16T19:00Z', 60, 80, 70),          # juste
         'b': _s('2026-12-10T23:30Z', 40, 80, 70),                           # 11/12 à Paris : dans les 7 jours, raté
         'c': _s('2026-12-09T22:00Z', 70, 80, 70),                           # 09/12 à Paris (23 h) : hors des 7 jours
         'd': _s('2026-11-20T19:00Z', 55, 60, 70),                           # dans les 30 jours, raté
         'e': _s('2026-11-10T19:00Z', 55, 90, 70),                           # hors des 30 jours
         'f': _s('2026-12-15T19:00Z', 55, 70, 70),                           # égalité : jamais jugé
         'g': {'comp': 'E', 'debut': '2026-12-16T20:00Z', 'p_dom': 50}}      # pas encore joué
    B = PE.bilan_periodes(S, '2026-12-16T21:00Z')
    assert B == {'7': {'depuis': '2026-12-10', 'n': 2, 'ok': 1}, '30': {'depuis': '2026-11-17', 'n': 4, 'ok': 2}}
    json.dumps(B, allow_nan=False)


def test_basket_et_nba_ecrivent_bilan_periodes_au_suivi():
    d = {'matchs': [{'id': 'E1', 'comp': 'E', 'debut': '2026-12-15T19:00Z', 'statut': 'termine', 'p_dom': 61.0,
                     'pd': 80, 'pe': 70, 'dom': {'code': 'A'}, 'ext': {'code': 'B'}, 'joueurs': {}}]}
    S = {'E1': {'comp': 'E', 'debut': '2026-12-15T19:00Z', 'p_dom': 61.0, 'fige_le': '2026-12-15T10:00Z'}}
    PE.suivre(d, S, '2026-12-16T08:00Z')
    src = (R / 'basket' / 'previsions.py').read_text(encoding='utf-8')
    assert "doc['bilan_periodes'] = bilan_periodes(S, maintenant_iso)" in src
    assert "doc['bilan_periodes'] = PE.bilan_periodes(S, maintenant_iso)" in NBA
    assert d['bilan_periodes']['7'] == {'depuis': '2026-12-10', 'n': 1, 'ok': 1}


def test_foot_bilan_periodes_et_favori_ok():
    p = {"1n2": {"1": .5, "N": .3, "2": .2}}
    s = {"F1:a": {"div": "F1", "date": "2026-12-15", "debut": "2026-12-15T20:00Z", "p": p, "score": [2, 1]},   # juste
         "F1:b": {"div": "F1", "date": "2026-12-12", "debut": "2026-12-12T20:00Z", "p": p, "score": [1, 1]},   # raté
         "F1:c": {"div": "F1", "date": "2026-11-30", "debut": "2026-11-30T20:00Z", "p": p, "score": [3, 0]},   # 30 jours
         "F1:d": {"div": "F1", "date": "2026-12-16", "debut": "2026-12-16T20:00Z", "p": p},                    # pas joué
         "F1:e": {"div": "F1", "date": "2026-12-14", "debut": "2026-12-14T20:00Z", "p": {"plus2.5": .6}, "score": [0, 0]},
         "_x": {}}
    B = PV.bilan_periodes(s, "2026-12-16T21:00Z")
    assert B == {"7": {"depuis": "2026-12-10", "n": 2, "ok": 1}, "30": {"depuis": "2026-11-17", "n": 3, "ok": 2}}
    b = PV.bilan_direct({k: v for k, v in s.items() if not k.startswith("_")})["F1"]
    assert b["favori_ok"] == 2 and b["n_1n2"] == 3                        # le compte exact, pour « X sur N »
    assert 'x["bilan_periodes"] = bp' in FOOT


# ------------------------------------------------------------------------------------------------ page
def test_morceaux_de_page():
    assert '<button type="button" data-bp="7" aria-pressed="false" data-t="bp_7" hidden>7 derniers jours</button>' in H
    assert H.index('class="seg bilan-per"') < H.index('id="bilan-un"')         # la période règle aussi le chiffre
    assert "bp_7:'7 derniers jours'" in H and "bp_7:'Last 7 days'" in H and '"bp_7":"Last 7 days"' in H
    assert ".bilan-per[hidden],.bilan-per button[hidden]{display:none}" in H
    seg = H[H.index('function bpDepuis(per)'):H.index('function rendBilan()')]
    assert 'bilan_periodes' in seg and 'BP_N_MIN = 30' in H and "t('bu_sur'" in seg and "t('bu_peu')" in seg
    assert "D.bilan_7j" in seg and "D.bilan_30j" in seg
    assert "bpTennis(perBilan) || D.bilan" in H
    for k in ('bu_peu', 'bu_sur', 'bu_nd', 'bu_aucun', 'bu_sous_per', 'bu_foot', 'bu_nba'):
        assert H.count(k + ':') == 2, k                                            # FR et EN
    assert "Peu de matchs : rien n’est conclu." in H and "Few matches: nothing is concluded." in H


def test_regles_du_depot():
    assert 'capture' not in H and H.count('href="methode.html"') == 2
    i = H.index('// 1053 (16/12/2026, Lucas : « 7 derniers jours » et « même choix')
    bloc = H[i:H.index('function rendBilan()')].lower()
    for mot in (r'march[ée]', r'pinnacle', r'\bvalue\b', r'\bparier\b', r'oddspapi', r'\bcotes?\b'):
        assert not re.search(mot, bloc), mot


JS = r"""
const fs=require('fs'), vm=require('vm');
process.on('unhandledRejection',()=>{}); process.on('uncaughtException',()=>{});
const code=fs.readFileSync(process.argv[1],'utf8');
const mk=()=>{const f=function(){return P;};const P=new Proxy(f,{get:(t,k)=>{if(k===Symbol.toPrimitive)return()=>'';if(k==='then'||(typeof k==='string'&&k.startsWith('__')))return undefined;if(k==='length')return 0;if(k===Symbol.iterator)return function*(){};return P;},set:()=>true,apply:()=>P,construct:()=>P});return P;};
const S=mk();
const rep=(st,j)=>Promise.resolve({ok:st===200,status:st,json:()=>Promise.resolve(j)});
const ctx={console,setTimeout:(f,ms)=>{if((ms||0)<1000)setTimeout(()=>{try{f()}catch(e){}},2);return 0;},clearTimeout(){},setInterval(){return 0},clearInterval(){},Promise,JSON,Math,Date,Intl,Object,Array,String,Number,Boolean,Set,Map,RegExp,Error,Symbol,parseInt,parseFloat,isFinite,encodeURIComponent,decodeURIComponent,URL,URLSearchParams,
 document:S,window:S,navigator:{language:'fr-FR',userAgent:'node'},location:{search:'',hash:'',pathname:'/',href:'https://x/',hostname:'x'},history:{replaceState(){}},localStorage:{getItem:()=>null,setItem(){},removeItem(){}},sessionStorage:{getItem:()=>null,setItem(){}},
 fetch:()=>rep(200,{}),performance:{now:()=>1},matchMedia:()=>({matches:false,addEventListener(){}}),requestAnimationFrame(){},addEventListener(){},getComputedStyle:()=>S,screen:S,innerWidth:400,innerHeight:800,devicePixelRatio:1,crypto:{getRandomValues:a=>a},TextEncoder,atob:x=>x,btoa:x=>x};
ctx.globalThis=ctx; vm.createContext(ctx);
let erreur=null; try { vm.runInContext(code,ctx); } catch(e) { erreur=String(e); }
const X=ctx.__X;
const z={innerHTML:'',hidden:true};
ctx.document=new Proxy({getElementById:id=>id==='bilan-un'?z:null},{get:(t,k)=>k in t?t[k]:S[k]});
const jour=k=>new Date(Date.now()-k*864e5).toISOString().slice(0,10)+'T18:00Z';
const tic=()=>new Promise(r=>setTimeout(r,30));
(async()=>{ const out={erreur}; await tic(); await tic();
  const D={matchs:[],apres_match:{},
    bilan:{depuis:'2026-10-21',global:{n:2373,vainqueurs:1623,pct:68.4}},
    bilan_30j:{depuis:'2026-11-17',global:{n:250,vainqueurs:180,pct:72.0}},
    bilan_7j:{depuis:'2026-12-10',global:{n:12,vainqueurs:8,pct:66.7}}};
  // foot : bilan_direct (n_1n2, favori_gagne, favori_ok) ; bilan_periodes absent → recompté sur les matchs finis (14 jours)
  const pf={'1n2':{'1':.5,'N':.3,'2':.2}};
  const FOOT={championnats:{F1:{direct:{n:60,n_1n2:60,favori_gagne:50.0,favori_ok:30}},E0:{direct:{n:10,n_1n2:10,favori_gagne:70.0}}},
    matchs:[{fini:true,debut:jour(1),p:pf,score:[2,0]},{fini:true,debut:jour(2),p:pf,score:[0,0]},{fini:true,debut:jour(3),p:pf,score:[1,0],prol:'ap',s90:[1,1]},
            {fini:true,debut:jour(4),p:pf,score:[3,1],prol:'ap'},{attente:true,debut:jour(0),p:pf},{fini:true,debut:jour(12),p:pf,score:[1,0]}]};
  // EuroLeague : bilan_periodes publié ; NBA : rien par période, matchs de 10 jours
  const EURO={bilan_direct:{depuis:'2026-12-08',E:{n:40,ok:26},U:{n:20,ok:12}},bilan_periodes:{'7':{depuis:'x',n:9,ok:6},'30':{depuis:'y',n:60,ok:39}},matchs:[]};
  const NBA={bilan_direct:{depuis:'2026-12-08',N:{n:25,ok:15}},matchs:[
    {statut:'termine',debut:jour(1),p_publie:62,pd:100,pe:90},{statut:'termine',debut:jour(2),p_publie:45,pd:100,pe:90},
    {statut:'termine',debut:jour(3),p_publie:55,pd:90,pe:90},{statut:'a_venir',debut:jour(-1),p_dom:60},{statut:'termine',debut:jour(9),p_publie:70,pd:80,pe:70}]};
  X.setD(D); X.setOJ(FOOT,EURO,NBA);
  for (const L of ['fr','en']) for (const p of ['tout','30','7']) { X.setL(L); X.setPer(p); X.rendBilanUn(); out[L+'_'+p]={h:z.innerHTML,hidden:z.hidden}; }
  X.setL('fr');
  out.foot7=X.bpSport(FOOT,'7',true); out.foot30=X.bpSport(FOOT,'30',true); out.footTout=X.bpSport(FOOT,'tout',true);
  out.nba7=X.bpSport(NBA,'7',false); out.nba30=X.bpSport(NBA,'30',false); out.euro30=X.bpSport(EURO,'30',false);
  X.setD({...D,bilan_7j:undefined}); X.setPer('7'); X.rendBilanUn(); out.sans7=z.innerHTML;
  console.log(JSON.stringify(out)); })();
"""


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_page_dans_les_bouchons_node(tmp_path):
    big = max(re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', H, re.S), key=len)
    i = big.rstrip().rfind('})();')
    big = big[:i] + ('\n;globalThis.__X={rendBilanUn,bpSport,setL:v=>{L=v},setD:v=>{D=v},setPer:v=>{perBilan=v},'
                     'setOJ:(f,b,n)=>{OJ_FOOT=f;OJ_BASKET=b;OJ_NBA=n}};\n') + big[i:]
    (tmp_path / 'page.js').write_text(big, encoding='utf-8')
    out = subprocess.run(['node', '-e', JS, str(tmp_path / 'page.js')], capture_output=True, text=True, timeout=120)
    r = json.loads(out.stdout.strip().splitlines()[-1].replace('\u202f', ' ').replace('\xa0', ' '))
    assert r['erreur'] is None, r['erreur']
    # foot : 7 jours recomptés sur les matchs finis (le 0-0 raté, la prolongation jugée à 90 minutes, sans s90 : écartée)
    assert r['foot7'] == {'n': 3, 'ok': 1} and r['foot30'] is None and r['footTout'] == {'n': 70, 'ok': 37}
    assert r['nba7'] == {'n': 2, 'ok': 1} and r['nba30'] is None and r['euro30'] == {'n': 60, 'ok': 39}
    tout, m30, m7 = r['fr_tout']['h'], r['fr_30']['h'], r['fr_7']['h']
    assert not r['fr_tout']['hidden'] and '68,4 %' in tout and 'depuis le 21 octobre' in tout
    assert '52,9 %' in tout                                                  # foot : 37 sur 70 (favori_ok, sinon favori_gagne)
    assert '63,3 %' in tout and '15 sur 25' in tout                          # EuroLeague·EuroCup 38/60 ; NBA sous 30 : pas de %
    assert '72,0 %' in m30 and 'ces 30 derniers jours' in m30 and '65,0 %' in m30
    assert 'Pas encore calculé sur cette période' in m30                    # foot et NBA : rien de publié sur 30 jours
    # 7 jours : tennis 12 matchs → « 8 sur 12 », jamais de %, « peu de matchs : rien n'est conclu »
    assert '<b class="peu">8 sur 12</b>' in m7 and 'Peu de matchs : rien n’est conclu.' in m7 and '66,7' not in m7
    assert '1 sur 3' in m7 and '6 sur 9' in m7 and '1 sur 2' in m7
    assert m7.count('Peu de matchs') == 5                                    # chiffre principal + 4 lignes
    en7 = r['en_7']['h']
    assert '8 of 12' in en7 and 'Few matches: nothing is concluded.' in en7 and 'in the last 7 days' in en7
    assert 'Football (most likely outcome)' in en7 and 'NBA (learning)' in en7
    assert 'Not computed for this period yet' in r['en_30']['h']
    assert '68,4 %' in r['sans7']                                           # pas de bilan_7j : « tout »
    for k, v in r.items():
        if isinstance(v, dict) and 'h' in v:
            assert 'undefined' not in v['h'] and 'NaN' not in v['h'], k
