# -*- coding: utf-8 -*-
"""04/12/2026 (paquet 685, Lucas) — paiement par carte affiché, police plus compacte au téléphone, « Trouve-moi des
matchs » (critères ; jamais de combiné ni de cote) et barre de boutons en bas (téléphone, comptée)."""
import json
import pathlib
import re
import shutil
import subprocess

import pytest

R = pathlib.Path(__file__).resolve().parent.parent
P = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
V = (R / 'workers' / 'algo' / 'ventes.js').read_text(encoding='utf-8')


def test_paiement_carte_affiche():
    assert "Paiement par virement · crée ton compte" not in P and 'Payment by bank transfer · create' not in P
    assert P.count('💳 Carte bancaire ou virement') == 2 and P.count('💳 Card or bank transfer') == 2   # page + textes (+ anglais d'avance)
    assert 'class="soon pay-modes" id="plus-bientot"' in P and '.plus .pay-modes[hidden]{display:none}' in P


def test_police_telephone():
    i = P.index("notre police d'écriture n'est pas trop grande")
    bloc = P[i:i + 900]
    assert '@media (max-width:520px)' in bloc and '.btn.go{font-size:.78rem' in bloc and '.lede{font-size:.98rem' in bloc
    assert 'html{font-size:16px' in P                                   # le texte courant ne bouge pas


def _bloc():
    i = P.index('const TR = {')
    return P[i:P.index('function brancherNavBas(){', i)]


def test_trouve_criteres_sans_pari():
    b = _bloc()
    for c in ("['fiable',", "['long',", "['tb',", "['decisif',", "['forme',", "['enchaine',", "['retour',", "['gaucher',", "['ts',",
              "['serre',", "['net',", "['SALLE',", "['3h',", "['auj',", "['dem',"):
        assert c in b, c
    for mot in ('marché', 'Pinnacle', 'value', 'combiné', 'cote', 'odds', 'pari '):
        assert mot not in b.replace('aucun conseil de pari', '').replace('no betting advice', ''), mot
    # rien n'est lu d'un match verrouillé au-delà de l'affiche (circuit, date, surface, salle)
    assert "ouverts = pool.filter(m => m.p_home != null && (!m.verrou || !TR.crit.size))" in b and 'ouverts.map(m => [m, trAlgoTest(m)])' in b
    assert 'id="trouve"' in P and 'brancherTrouve(); rendTrouve();' in P


def test_barre_du_bas():
    assert 'id="nav-bas"' in P and P.count('data-nav="') == 5
    for k in ('accueil', 'matchs', 'plus', 'foot', 'basket'):   # 1025 : la même barre que le foot et le basket (Demande dans la fiche, bilan et Arena en tuiles)
        assert f'data-nav="{k}"' in P and f"'nav_{k}'" in V
    assert "stat('nav_' + k)" in P and '.nav-bas{display:none}' in P and '@media (max-width:760px){\n  .nav-bas{display:grid' in P
    assert "if (MODE_IMAGE) { const nb_ = document.getElementById('nav-bas'); if (nb_) nb_.remove(); }" in P
    for k in ('trouve', 'trouve_ouvert', 'trouve_plus'):
        assert f"'{k}'" in V


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_trouve_sur_les_donnees(tmp_path):
    big = max(re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', P, re.S), key=len)
    i = big.rstrip().rfind('})();')
    big = big[:i] + '\n;globalThis.__X={trAlgoTest,trBase,TR,setL:v=>{L=v}};\n' + big[i:]
    (tmp_path / 'page.js').write_text(big, encoding='utf-8')
    m = {'uid': 'x', 'debut': '2099-01-01T12:00:00Z', 'circuit': 'ATP', 'surface': 'Hard', 'en_salle': True, 'home': 'Aa Bb', 'away': 'Cc Dd',
         'meilleur_des': 3, 'p_home': 0.55, 'lignes_algo': {'tie_break': 0.62, 'set_decisif': 0.45}, 'fiabilite': {'note': 85},
         'rythme': {'prevision': {'minutes': 130}}, 'activite': [{'m30': 7, 'repos': 2}, {'m30': 1, 'repos': 60}],
         'cartes': {'joueurs': [{'main': 'droite'}, {'main': 'gauche'}]}, 'entree': ['3', None],
         'avant_match': {'home': {'serie': {'type': 'victoires', 'n': 5}}, 'away': {}}}
    js = r"""
const fs=require('fs'), vm=require('vm');
const mk=()=>{const f=function(){return P;};const P=new Proxy(f,{get:(t,k)=>{if(k===Symbol.toPrimitive)return()=>'';if(k==='then'||(typeof k==='string'&&k.startsWith('__')))return undefined;if(k==='length')return 0;if(k===Symbol.iterator)return function*(){};return P;},set:()=>true,apply:()=>P,construct:()=>P});return P;};
const S=mk();
const ctx={console,setTimeout:()=>0,clearTimeout(){},setInterval(){return 0},Promise,JSON,Math,Date,Intl,Object,Array,String,Number,Boolean,Set,Map,RegExp,Error,Symbol,parseInt,parseFloat,isFinite,encodeURIComponent,decodeURIComponent,URL,URLSearchParams,
 document:S,window:S,navigator:{language:'fr-FR',userAgent:'node'},location:{search:'',hash:'',pathname:'/',href:'https://x/',hostname:'x'},history:{replaceState(){}},localStorage:{getItem:()=>null,setItem(){}},sessionStorage:{getItem:()=>null,setItem(){}},
 fetch:()=>new Promise(()=>{}),performance:{now:()=>1},matchMedia:()=>({matches:false,addEventListener(){}}),requestAnimationFrame(){},addEventListener(){},getComputedStyle:()=>S,screen:S,crypto:{getRandomValues:a=>a},TextEncoder,atob:x=>x,btoa:x=>x};
ctx.globalThis=ctx; vm.createContext(ctx); try { vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),ctx); } catch(e) {}
const X=ctx.__X, m=JSON.parse(process.argv[2]); X.setL('fr'); const out={};
X.TR.pct='serre'; for (const c of ['fiable','long','tb','decisif','forme','enchaine','retour','gaucher','ts']) X.TR.crit.add(c);
out.tout=X.trAlgoTest(m); X.TR.pct='net'; out.net=X.trAlgoTest(m); X.TR.pct=''; X.TR.crit.clear();
X.TR.surf='SALLE'; out.salle=X.trBase(m); X.TR.surf='Clay'; out.terre=X.trBase(m); X.TR.surf='TOUTES'; X.TR.circ='WTA'; out.wta=X.trBase(m);
m.p_home=null; X.TR.crit.add('tb'); out.sans_p=X.trAlgoTest(m);
console.log(JSON.stringify(out));"""
    out = subprocess.run(['node', '-e', js, str(tmp_path / 'page.js'), json.dumps(m)], capture_output=True, text=True, timeout=60)
    r = json.loads(out.stdout.strip().splitlines()[-1])
    assert isinstance(r['tout'], list) and len(r['tout']) == 10, r['tout']
    assert any('tie-break 62' in x for x in r['tout']) and any('5 victoires de suite' in x for x in r['tout'])
    assert any('gaucher' in x for x in r['tout']) and any('tête de série n° 3' in x for x in r['tout'])
    assert r['net'] is None and r['salle'] is True and r['terre'] is False and r['wta'] is False and r['sans_p'] is None


def test_workflow_charting_installe_numpy_687():
    """687 : le 1er lancement du workflow Match Charting par circuit s'arrêtait (« No module named 'numpy' »)."""
    w = (R / '.github' / 'workflows' / 'etude_charting_par_circuit.yml').read_text(encoding='utf-8')
    assert 'pip install --quiet numpy' in w and w.index('pip install --quiet numpy') < w.index('python simulateur/etude_charting_par_circuit.py')
