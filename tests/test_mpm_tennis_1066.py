"""1066 (17/12/2026, Lucas : « construire pour de bon, RÉSERVÉ À L'ACCÈS PLUS, la carte tennis 📈 Match par match »,
maquette validée) — le générateur scripts/mpm_tennis.py (derniers matchs des joueurs des matchs à venir ATP, WTA et
Challenger, jamais ITF ; classement et Elo de l'adversaire au moment du match ; % de l'algo seulement depuis ce qu'il
publie déjà), son branchement dans pages.yml (coffre privé, journal discret), et la carte dans algo/index.html (chargée
à l'ouverture, pour un compte Plus seulement). Aucun réseau ; tout s'écrit dans tmp_path."""
import datetime as dt
import gzip
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'scripts'))
sys.path.insert(0, str(R / 'simulateur'))
import mpm_tennis as T  # noqa: E402
import elo as E  # noqa: E402

I = (R / 'algo' / 'index.html').read_text(encoding='utf-8')
MAINTENANT = dt.datetime(2026, 12, 17, 6, 0, tzinfo=dt.timezone.utc)
INTERDITS = (r'(?i)\bcotes?\b', r'(?i)\bodds\b', r'(?i)\bvalue\b', r'(?i)pinnacle', r'(?i)march[ée]', r'(?i)\bparis?\b',
             r'(?i)\bparier\b', r'(?i)\bbet', r'(?i)\bprix\b', r'(?i)bookmaker')


# ------------------------------------------------------------------ un faux dépôt
def stats(ace_h, df_h, ace_a, df_a, bp_h=(2, 4), bp_a=(1, 3)):
    """stats['ALL'] TennisApi : [home, total home, away, total away] ; bp_x = (sauvées, subies) par le joueur x."""
    return {'ALL': {'aces': [ace_h, None, ace_a, None], 'doubleFaults': [df_h, None, df_a, None],
                    'firstServeAccuracy': [40, 64, 38, 60], 'firstServePointsAccuracy': [30, 40, 27, 38],
                    'secondServePointsAccuracy': [12, 24, 11, 22], 'breakPointsSaved': [bp_h[0], bp_h[1], bp_a[0], bp_a[1]],
                    'serviceGamesTotal': [10, None, 10, None]}}


def fiche(i, jour, h, a, sh, sa, v, st=None, cat='Challenger', surface='Hardcourt indoor', statut='Ended', court=None):
    return {'id': i, 'jour': jour, 'categorie': cat, 'surface': surface, 'tour': 'Round of 32', 'tournoi': 'Essai',
            'home': {'nom': h, 'court': court and court[0]}, 'away': {'nom': a, 'court': court and court[1]},
            'score_home': {'sets': sh}, 'score_away': {'sets': sa}, 'vainqueur': v, 'stats': st,
            'statut': {'code': 100 if statut == 'Ended' else 92, 'texte': statut, 'type': 'finished'}}


def ecrire_gz(p, lignes):
    p.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(p, 'wt', encoding='utf-8') as f:
        for x in lignes:
            f.write(json.dumps(x) + '\n')


def depot(tmp_path):
    F = [fiche(1, '2026-12-01', 'Margaux Laurent', 'Ines Duval', [6, 6], [4, 3], 1, stats(5, 1, 2, 3), court=('M. Laurent', 'I. Duval')),
         fiche(2, '2026-12-03', 'Margaux Laurent', 'Chloe Morel', [6, 3, 7], [3, 6, 6], 1, stats(2, 0, 1, 2), surface='Red clay'),
         fiche(3, '2026-12-05', 'Julie Faure', 'Margaux Laurent', [6, 6], [2, 1], 1, stats(9, 0, 0, 4)),
         fiche(4, '2026-12-06', 'Margaux Laurent', 'Sara Blanc', [3, 1], [6, 2], 2, stats(1, 1, 1, 1), statut='Retired'),
         fiche(5, '2026-12-08', 'Margaux Laurent', 'Ines Duval', [6, 4, 10], [4, 6, 7], 1, None, cat='ITF Women'),
         fiche(6, '2026-12-09', 'Ines Duval', 'Margaux Laurent', [7, 6], [6, 4], 1, stats(3, 2, 6, 0), court=('I. Duval', 'M. Laurent'))]
    ecrire_gz(tmp_path / 'feuilles' / '2026-12-01.jsonl.gz', F[:3])
    ecrire_gz(tmp_path / 'feuilles' / '2026-12-06.jsonl.gz', F[3:])
    ecrire_gz(tmp_path / 'historique' / 'feuilles' / '2025-03-01.jsonl.gz',
              [fiche(7, '2025-03-01', 'Margaux Laurent', 'Ines Duval', [6, 6], [1, 1], 1, stats(4, 0, 0, 1)), F[0]])   # doublon : une fois
    (tmp_path / 'feuilles' / 'classements').mkdir(parents=True)
    (tmp_path / 'feuilles' / 'classements' / '2026-11-30.json').write_text(json.dumps(
        {'WTA': {E.cle('Ines Duval'): [61, 900, 'Ines Duval'], E.cle('Chloe Morel'): [140, 400, 'Chloe Morel']}}), encoding='utf-8')
    return F


def etat():
    J = {E.cle(n): {'nom': n, 'elo': e, 'matchs': 80} for n, e in (('Margaux Laurent', 1750.0), ('Ines Duval', 1700.0), ('Chloe Morel', 1500.0),
                                                                   ('Julie Faure', 1900.0), ('Sara Blanc', 1650.0))}
    return {'dernier_match': '2026-12-10', 'options': {'poids_surface': 0.3, 'welo': 'norme'}, 'alias': {}, 'joueurs': J}


def donnees():
    sv = lambda *x: list(x)  # noqa: E731
    m = {'uid': 'u1', 'debut': '2026-12-18T10:30', 'debut_utc': '2026-12-18T10:30:00+00:00', 'circuit': 'WTA', 'tournoi': 'WTA Essai',
         'surface': 'Hard', 'en_salle': True, 'meilleur_des': 3, 'home': 'Margaux Laurent', 'away': 'Ines Duval',
         'lignes_algo': {'jeux_moyen': 21.4}, 'sets': {'2-0': 0.4, '2-1': 0.2, '1-2': 0.15, '0-2': 0.25},
         'questions': {'total': sv(0.99, 0.97, 0.9, 0.8, 0.7, 0.62, 0.55, 0.5, 0.45, 0.4, 0.3, 0.2, 0.1, 0.05, 0.01), 'total_debut': 12,
                       'j': [{'jeux_j': sv(1, 1, .99, .97, .9, .8, .7, .55, .4, .3, .2, .1, .05, 0)}, {'jeux_j': sv(1, .99, .95, .9, .8, .6, .45, .3, .2, .1, .05, .01, 0)}]},
         'feuille_prevue': [{'aces': 3.9, 'doubles_fautes': 2.8, 'breaks': 3.5}, {'aces': 2.1, 'doubles_fautes': 3.1, 'breaks': 3.0}],
         'stats_plus': {'aces': {'j': [sv(.97, .88, .7, .48, .3, .15, .06, .02, .004), sv(.8, .55, .3, .12, .04, .01)]}},
         'distribution_scores': [{'score': [[6, 0], [6, 0]], 'vainqueur': 0, 'probabilite': 0.9}]}
    itf = dict(m, uid='itf', circuit='ITF', tournoi='ITF W35 Essai', home='Chloe Morel', away='Julie Faure')
    vieux = dict(m, uid='vieux', debut_utc='2026-12-15T10:30:00+00:00', home='Chloe Morel', away='Sara Blanc')
    return {'matchs': [m, itf, vieux], 'bilan_lignes': {'lignes': {'total_plus_21.5': {'n': 2016, 'prevu_pct': 44.7, 'reel_pct': 46.8, 'conclusion_possible': True},
                                                                 'total_plus_99.5': {'n': 12, 'prevu_pct': 1, 'reel_pct': 0, 'conclusion_possible': False},
                                                                 'set_decisif': {'n': 2016, 'prevu_pct': 32.2, 'reel_pct': 33.0, 'conclusion_possible': True}}}}


# ------------------------------------------------------------------ le générateur
def test_matchs_lignes_et_jamais_itf(tmp_path):
    depot(tmp_path)
    doc = T.construire(str(tmp_path), MAINTENANT, donnees(), etat())
    assert list(doc['matchs']) == ['u1']                              # ni le match ITF, ni le match commencé depuis 2 jours
    a, b = E.cle('Margaux Laurent'), E.cle('Ines Duval')
    assert set(doc['joueurs']) == {a, b}
    L = doc['joueurs'][a]
    assert [x[0] for x in L] == ['2026-12-09', '2026-12-08', '2026-12-05', '2026-12-03', '2026-12-01']   # abandon écarté ; 2025 : hors fenêtre
    m9, m8, m5, m3 = L[0], L[1], L[2], L[3]
    # 1068 : une ligne gagne 4 cases (potentiel et profil, tests/test_mpm_tennis_1068.py) — on lit ici les 12 premières
    assert m9[1] == 'Duva' and m9[6:12] == [23, 10, 6, 0, 2, 2]       # vue de Laurent (away) ; breaks = balles subies − sauvées par Duval
    assert m8[6:12] == [21, 11, None, None, None, 3]                  # ITF : super tie-break = 1 jeu, aucune stat inventée
    assert m5[1] == 'Faur' and m5[6:8] == [15, 3] and m5[4:6] == ['d', 1]
    assert m3[4:6] == ['t', 0] and m3[11] == 3
    assert m9[2] == 61 and L[3][2] == 140                              # classement juste avant le match (photo du 30/11)
    M = doc['matchs']['u1']
    vieux = M['h'][0][-1]
    assert vieux[0] == '2025-03-01' and vieux[2] is None and vieux[3] is None and isinstance(m9[3], int)   # face-à-face : depuis 2018, sans classement ni Elo trop anciens
    assert M['k'] == [a, b] and M['salle'] == 1 and M['surf'] == 'd' and M['e'] == [1750, 1700] and M['c4'] == ['Laur', 'Duva']
    assert [len(x) for x in M['h']] == [4, 4] and M['h'][0][0][0] == '2026-12-09' and M['h'][1][0][6:8] == [23, 13]
    assert doc['n_niveau'] == 100 and doc['suivi'] == {'jm': {'21.5': [2016, 44.7, 46.8]}, 'st': [2016, 32.2, 33.0]}
    t = json.dumps(doc, ensure_ascii=False)
    for mot in INTERDITS:
        assert not re.search(mot, t), mot


def test_previsions_seulement_publiees():
    p = T.previsions(donnees()['matchs'][0])
    assert p['jm'][0] == 21.4 and p['jm'][1][0] == 12 and p['jm'][1][1][7] == 50     # plus de 19,5 jeux : 50 %
    assert abs(p['st'][0] - 2.35) < 0.06 and p['st'][1] == [2, [35], 0]                # 3e set : 0,2 + 0,15
    assert p['jg'][0][0] == 7.97 or p['jg'][0][0] == 8.0
    assert p['ac'][0] == [3.9, [0, [97, 88, 70, 48, 30, 15, 6, 2], 0]] and p['ac'][1][1][1][:2] == [80, 55]
    assert p['df'] == [[2.8, None], [3.1, None]] and p['br'] == [[3.5, None], [3.0, None]]   # aucun % publié : prévu seul
    assert T.survie([1, 1, 0.9, 0.4, 0.1]) == [2, [90, 40, 10], 1]                     # liste coupée : pas de % au-delà
    assert T.previsions({'distribution_scores': [{'score': [[6, 0], [6, 0]], 'probabilite': 1}]}) == {}   # la distribution coupée du site n'est jamais relue


def test_elo_a_rebours_rend_l_elo_d_avant():
    el = E.Elo(poids_surface=0.3, welo='norme')
    el.g = {'a': 1600.0, 'b': 1500.0}
    el.n = {'a': 20, 'b': 5}
    el.maj('b', 'a', 'Hard', False, E.part_jeux([(6, 4), (7, 5)]))
    et = {'dernier_match': '2026-12-10', 'options': {'welo': 'norme'}, 'joueurs': {k: {'elo': el.g[k], 'matchs': el.n[k]} for k in 'ab'}}
    M = [{'id': 1, 'date': '2026-12-01', 'ordre': 6, 'h': 'a', 'a': 'b', 'sets': [(4, 6), (5, 7)], 'v': 2}]
    pre = T.elo_a_rebours(M, et, lambda n: n)
    assert abs(pre[1][0] - 1600) < 0.01 and abs(pre[1][1] - 1500) < 0.01
    M2 = [dict(M[0], id=2, date='2026-12-12')]                         # après la date de l'Elo : celui du jour
    assert T.elo_a_rebours(M2, et, lambda n: n)[2] == (el.g['a'], el.g['b'])


def test_niveau_et_noms_courts():
    assert T.N_NIVEAU == 100 and T.MAX_MATCHS == 40 and T.RANG_FRAIS_J == 21
    assert T.nom_court4('R. Carballés Baena') == 'Carb' and T.nom_court4('', 'Alex de Minaur') == 'Mina'
    assert T.nom_court4('A. Van de Zandschulp') == 'Zand'
    src = (R / 'scripts' / 'mpm_tennis.py').read_text(encoding='utf-8')
    assert 'RÈGLES ÉCRITES AVANT LE CODE' in src and '« niveau proche »' in src and 'JAMAIS un match ITF' in src


def test_main_journal_sans_nom(tmp_path, capsys):
    depot(tmp_path)
    (tmp_path / 'algo').mkdir()
    (tmp_path / 'algo' / 'donnees.json').write_text(json.dumps(donnees()), encoding='utf-8')
    (tmp_path / 'simulateur').mkdir()
    (tmp_path / 'simulateur' / 'elo_etat.json').write_text(json.dumps(etat()), encoding='utf-8')
    sortie = tmp_path / '_site' / 'bilan_cotes' / 'mpm_tennis.json'
    real = T.construire
    T.construire = lambda racine: real(racine, MAINTENANT)
    try:
        assert T.main(['x', str(tmp_path), str(sortie)]) == 0
    finally:
        T.construire = real
    out = capsys.readouterr().out
    assert 'Match par match (1068) : 1 matchs, 2 joueurs' in out      # 1068 : même journal, numéro du paquet qui l'écrit
    for nom in ('Laurent', 'Duval', 'Margaux', 'Ines'):
        assert nom not in out
    assert json.loads(sortie.read_text(encoding='utf-8'))['paquet'] == 1068


# ------------------------------------------------------------------ branchements
def test_workflow_coffre_prive_et_journal_discret():
    y = (R / '.github' / 'workflows' / 'pages.yml').read_text(encoding='utf-8')
    i = y.index('- name: Match par match du tennis, accès Plus (paquet 1066)')
    assert i < y.index('- name: Envoyer le site à Cloudflare R2 (public et privé)') < y.index('rm -rf _site/bilan_cotes')
    assert 'python3 scripts/discret.py -- python3 scripts/mpm_tennis.py . _site/bilan_cotes/mpm_tennis.json' in y[i:i + 600]
    for f in ('scripts/mpm_tennis.py', 'simulateur/feuilles.py', 'simulateur/donnees.py', 'simulateur/classements.py',
              'simulateur/classements_sackmann.json', 'feuilles_points', 'historique/feuilles_points', 'simulateur/elo.py',
              'simulateur/elo_etat.json', 'historique/feuilles', 'resultats_itf/'):
        assert f'\n            {f}\n' in y, f
    for l in y.splitlines():
        if l.strip().startswith('- name:') or l.startswith('name:'):
            assert ': ' not in l.split('name:', 1)[1], l
    assert 'scripts/mpm_tennis.py' in (R / 'scripts' / 'discret_scripts.txt').read_text(encoding='utf-8').split()
    d = (R / '.github' / 'workflows' / 'deploy_algo.yml').read_text(encoding='utf-8')
    assert 'workers/algo/test_mpm_tennis_1066.mjs' in d
    w = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "export const MPM_TENNIS = '/bc/mpm_tennis.json';" in w
    assert 'if (chemin === MPM_TENNIS) return bilanCotes(req, chemin, env);' in w
    assert '(?:[a-z0-9]|actuel|circuit|direct)\\.json$/' in w                 # la règle du tennis ne change pas


def test_page_garde_fous():
    assert 'capture' not in I and I.count('href="methode.html"') == 2
    i = I.index('// 877 (Lucas'); j = I.index('function rendAvantMatch(m){')
    assert 'mpm' not in I[i:j].lower()                                   # la carte n'est pas dans le bloc 877
    k = I.index('// 1066 (17/12/2026, Lucas'); bloc = I[k:I.index('function majLive(){', k)]
    for mot in INTERDITS:
        assert not re.search(mot, bloc), mot
    assert bloc.count("fetch('/bc/mpm_tennis.json'") == 1 and I.count('/bc/mpm_tennis.json') == bloc.count('/bc/mpm_tennis.json')
    assert '      ${rendMpm(m)}\n      <div class="panel cles-app"' in I   # 1258 : juste sous le bloc du match
    assert "if (!mpmPlus()) { mettre(403); return; }" in bloc            # jamais chargé sans accès Plus
    assert "['ATP', 'WTA', 'CH'].includes(m.circuit)" in bloc             # jamais l'ITF
    assert '<style id="mpm-1066">' in I


JS = r"""
const fs=require('fs'), vm=require('vm');
process.on('unhandledRejection',()=>{}); process.on('uncaughtException',()=>{});
const code=fs.readFileSync(process.argv[1],'utf8'), DOC=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const mk=()=>{const f=function(){return P;};const P=new Proxy(f,{get:(t,k)=>{if(k===Symbol.toPrimitive)return()=>'';if(k==='then'||(typeof k==='string'&&k.startsWith('__')))return undefined;if(k==='length')return 0;if(k===Symbol.iterator)return function*(){};return P;},set:()=>true,apply:()=>P,construct:()=>P});return P;};
const S=mk(), vus=[]; let PLUS=false;
const rep=(st,j)=>Promise.resolve({ok:st===200,status:st,json:()=>Promise.resolve(j)});
const fetchStub=u=>{u=String(u); vus.push(u); if(u==='/bc/mpm_tennis.json')return PLUS?rep(200,DOC):rep(403,{plus:false}); return rep(200,{});};
const ctx={console,setTimeout:(f,ms)=>{if((ms||0)<1000)setTimeout(()=>{try{f()}catch(e){}},2);return 0;},clearTimeout(){},setInterval(){return 0},clearInterval(){},Promise,JSON,Math,Date,Intl,Object,Array,String,Number,Boolean,Set,Map,RegExp,Error,Symbol,parseInt,parseFloat,isFinite,encodeURIComponent,decodeURIComponent,URL,URLSearchParams,
 document:S,window:S,navigator:{language:'fr-FR',userAgent:'node'},location:{search:'',hash:'',pathname:'/',href:'https://x/',hostname:'x'},history:{replaceState(){}},localStorage:{getItem:()=>null,setItem(){},removeItem(){}},sessionStorage:{getItem:()=>null,setItem(){}},
 fetch:fetchStub,performance:{now:()=>1},matchMedia:()=>({matches:false,addEventListener(){}}),requestAnimationFrame(){},addEventListener(){},getComputedStyle:()=>S,screen:S,innerWidth:400,innerHeight:800,devicePixelRatio:1,crypto:{getRandomValues:a=>a},TextEncoder,atob:x=>x,btoa:x=>x};
ctx.globalThis=ctx; vm.createContext(ctx);
let erreur=null; try { vm.runInContext(code,ctx); } catch(e) { erreur=String(e); }
const X=ctx.__X, tic=()=>new Promise(r=>setTimeout(r,30));
const M={uid:'u1',home:'Margaux Laurent',away:'Ines Duval',circuit:'WTA',surface:'Hard',debut:'2026-12-18T10:30'};
const nb=()=>vus.filter(u=>u.includes('mpm')).length;
(async()=>{ const out={erreur}; await tic(); await tic();
  out.auChargement=nb(); X.setD({matchs:[M,{...M,uid:'itf',circuit:'ITF'}]}); X.setL('fr');
  out.libre=X.rendMpm(M); out.itf=X.rendMpm({...M,uid:'itf',circuit:'ITF'});
  X.MPM.o.u1=true; X.majMpm('u1'); await tic(); out.libreOuvert=nb();
  X.setCompte({abonne:true}); out.plus=X.rendMpm(M); out.avantOuverture=nb();
  PLUS=true; X.majMpm('u1'); await tic(); out.ouvert=nb();
  out.c0=X.mpmCarte(M,DOC);                                           // par défaut : jeux du match
  X.MPM.s.u1='ac'; out.ac=X.mpmCarte(M,DOC);
  X.MPM.l[X.MPM.cle.u1]=6.5; out.ac65=X.mpmCarte(M,DOC);
  X.MPM.n.u1=2; out.niv=X.mpmCarte(M,DOC); X.MPM.n.u1=0;
  X.MPM.s.u1='df'; out.df=X.mpmCarte(M,DOC);
  X.MPM.j.u1=1; X.MPM.s.u1='ac'; out.autre=X.mpmCarte(M,DOC);
  X.setL('en'); X.MPM.j.u1=0; X.MPM.s.u1='jm'; out.en=X.mpmCarte(M,DOC); X.setL('fr');
  out.vide=X.mpmCarte({...M,uid:'zz'},DOC);
  console.log(JSON.stringify(out)); })();
"""


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_carte_dans_les_bouchons_node(tmp_path):
    depot(tmp_path)
    doc = T.construire(str(tmp_path), MAINTENANT, donnees(), etat())
    (tmp_path / 'doc.json').write_text(json.dumps(doc), encoding='utf-8')
    big = max(re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', I, re.S), key=len)
    i = big.rstrip().rfind('})();')
    big = big[:i] + ('\n;globalThis.__X={mpmCarte,rendMpm,majMpm,MPM,setL:v=>{L=v},setD:v=>{D=v},setCompte:v=>{COMPTE=v}};\n') + big[i:]
    (tmp_path / 'page.js').write_text(big, encoding='utf-8')
    out = subprocess.run(['node', '-e', JS, str(tmp_path / 'page.js'), str(tmp_path / 'doc.json')], capture_output=True, text=True, timeout=120)
    r = json.loads(out.stdout.strip().splitlines()[-1])
    assert r['erreur'] is None, r['erreur']
    assert r['auChargement'] == 0                                     # jamais au chargement de la page
    assert '🔒' in r['libre'] and 'data-mpm-o' not in r['libre'] and r['itf'] == ''
    assert r['libreOuvert'] == 0                                      # sans Plus : rien n'est demandé
    assert 'data-mpm-o' in r['plus'] and r['avantOuverture'] == 0 and r['ouvert'] == 1   # Plus : à l'ouverture seulement
    c0 = r['c0']
    assert 'Laurent · Jeux du match' in c0 and '<b>21,5</b>' in c0       # ligne de départ : 21,4 prévus → 21,5
    assert 'Plus de 21,5 : 2 fois sur 5' in c0 and 'médiane 21' in c0
    assert "Suivi de l'algo à 21,5 : annoncé 44,7 %, arrivé 46,8 % sur 2" in c0 and '40 %' in c0
    assert 'stroke-dasharray="4 3"' in c0 and '#61' in c0 and 'algo</text>' in c0
    assert 'Face à Duval' in c0 and 'En salle' in c0 and 'Les deux joueuses' in c0 and 'Mieux classées' in c0
    assert 'Les fréquences racontent ses matchs passés.' in c0
    ac = r['ac']
    assert '<b>3,5</b>' in ac and 'L&#39;algo' not in ac and "L'algo · plus de 3,5" in ac and '48 %' in ac
    assert "Plus de 6,5" in r['ac65'] and '6 %' in r['ac65']
    assert 'Contre les mieux classées : ' in r['niv'] and 'opacity="0.22"' in r['niv']
    df = r['df']
    assert "L'algo prévoit" in df and 'plus de 2,5</span>' not in df     # aucun % publié pour les doubles fautes : prévu seul
    assert 'Duval · Aces' in r['autre'] and "L'algo · plus de 2,5" in r['autre']
    assert 'Total games' in r['en'] and 'Over 21,5' not in r['en'] and 'Both players' in r['en']
    assert 'Pas encore assez de matchs' in r['vide']
    for k in ('c0', 'ac', 'niv', 'df', 'autre', 'en', 'plus', 'libre'):
        for x in ('undefined', 'NaN', 'null'):
            assert x not in r[k], (k, x)
        for mot in INTERDITS:
            assert not re.search(mot, r[k]), (k, mot)
