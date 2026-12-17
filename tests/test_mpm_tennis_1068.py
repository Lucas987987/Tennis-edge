"""1068 (17/12/2026, Lucas : « le potentiel derrière la barre, le profil de style de l'adversaire, la saison précédente
en pâle ») — carte tennis 📈 Match par match (accès Plus) : scripts/mpm_tennis.py (balles de break obtenues, jeux et
points de service lus comme l'algo, jamais inventés ; profil de style de chaque adversaire sur ses matchs ANTÉRIEURS,
8 au moins, seuils figés par circuit ; main depuis feuilles/joueurs.json) et la carte dans algo/index.html (partie pâle
en pointillés, ligne du potentiel, badge et filtre de style, tuile, saison précédente en pâle). Aucun réseau ; tout
s'écrit dans tmp_path."""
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
def stats(ace_h, ace_a, sg_h, sg_a, bp_h=(2, 4), bp_a=(1, 3), df_h=1, df_a=2):
    """stats['ALL'] TennisApi ; bp_x = (sauvées, subies) par le joueur x ; sg_x = jeux de service joués."""
    return {'ALL': {'aces': [ace_h, None, ace_a, None], 'doubleFaults': [df_h, None, df_a, None],
                    'firstServeAccuracy': [40, 64, 38, 60], 'firstServePointsAccuracy': [30, 40, 27, 38],
                    'secondServePointsAccuracy': [12, 24, 11, 22], 'breakPointsSaved': [bp_h[0], bp_h[1], bp_a[0], bp_a[1]],
                    'serviceGamesTotal': [sg_h, None, sg_a, None]}}


def fiche(i, jour, h, a, sh, sa, v, st=None, cat='WTA', ids=(None, None)):
    return {'id': i, 'jour': jour, 'categorie': cat, 'surface': 'Hardcourt outdoor', 'tour': 'Round of 32', 'tournoi': 'Essai',
            'home': {'nom': h, 'id': ids[0]}, 'away': {'nom': a, 'id': ids[1]},
            'score_home': {'sets': sh}, 'score_away': {'sets': sa}, 'vainqueur': v, 'stats': st,
            'statut': {'code': 100, 'texte': 'Ended', 'type': 'finished'}}


def ecrire_gz(p, lignes):
    p.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(p, 'wt', encoding='utf-8') as f:
        for x in lignes:
            f.write(json.dumps(x) + '\n')


ID = {'Margaux Laurent': 11, 'Ines Duval': 12, 'Julie Faure': 13}


def ids(h, a):
    return (ID.get(h), ID.get(a))


def depot(tmp_path):
    F = []
    # Julie Faure : 8 matchs du 10/11 au 03/12 (6 aces en 10 jeux de service : 0,6 ≥ 0,32 WTA → « gros serveur »)
    for n in range(8):
        j = (dt.date(2026, 11, 10) + dt.timedelta(days=3 * n)).isoformat()
        F.append(fiche(100 + n, j, 'Julie Faure', f'Zoe Petit{n}', [6, 6], [3, 4], 1, stats(6, 1, 10, 9), ids=ids('Julie Faure', '')))
    # le 05/12, un autre match de Faure le même jour (jamais compté pour le match de ce jour)
    F.append(fiche(120, '2026-12-05', 'Julie Faure', 'Zoe Autre', [6, 6], [0, 0], 1, stats(9, 0, 6, 6), ids=ids('Julie Faure', '')))
    # Margaux Laurent : contre Faure avant ses 8 matchs (profil inconnu) et le 05/12 (gros serveur) ; une saison 2025
    F.append(fiche(200, '2026-11-01', 'Margaux Laurent', 'Julie Faure', [6, 6], [4, 3], 1, stats(2, 5, 10, 9), ids=ids('Margaux Laurent', 'Julie Faure')))
    F.append(fiche(201, '2026-12-05', 'Julie Faure', 'Margaux Laurent', [6, 6], [2, 1], 1, stats(8, 0, 8, 7, bp_a=(1, 5)), ids=ids('Julie Faure', 'Margaux Laurent')))
    F.append(fiche(202, '2026-12-09', 'Ines Duval', 'Margaux Laurent', [7, 6], [6, 4], 1, stats(3, 6, 12, 10, bp_h=(2, 3), bp_a=(0, 2)), ids=ids('Ines Duval', 'Margaux Laurent')))
    F.append(fiche(203, '2026-12-10', 'Margaux Laurent', 'Chloe Morel', [6, 6], [4, 3], 1, stats(4, 1, 10, 10)))   # 20 ≠ 19 jeux : rien
    F.append(fiche(204, '2026-12-11', 'Margaux Laurent', 'Ines Duval', [6, 4, 10], [4, 6, 8], 1, None, cat='ITF Women'))
    for n in range(5):                                   # Laurent : assez de matchs pour un profil (vu par Duval)
        j = (dt.date(2026, 8, 1) + dt.timedelta(days=5 * n)).isoformat()
        F.append(fiche(300 + n, j, 'Margaux Laurent', f'Lea Roux{n}', [6, 6], [3, 4], 1, stats(1, 1, 10, 9, bp_a=(0, 5)), ids=ids('Margaux Laurent', '')))
    ecrire_gz(tmp_path / 'feuilles' / '2026-11-01.jsonl.gz', F)
    ecrire_gz(tmp_path / 'historique' / 'feuilles' / '2025-12-20.jsonl.gz',
              [fiche(400, '2025-12-20', 'Margaux Laurent', 'Ines Duval', [6, 6], [1, 1], 1, stats(4, 0, 7, 7), ids=ids('Margaux Laurent', 'Ines Duval'))])
    (tmp_path / 'feuilles' / 'joueurs.json').write_text(json.dumps(
        {'13': {'nom': 'Julie Faure', 'main': 'gauche'}, '12': {'nom': 'Ines Duval', 'main': 'droite'}, '11': {'nom': 'Margaux Laurent', 'main': None}}),
        encoding='utf-8')
    return F


def etat():
    J = {E.cle(n): {'nom': n, 'elo': e, 'matchs': 80} for n, e in (('Margaux Laurent', 1750.0), ('Ines Duval', 1700.0), ('Julie Faure', 1900.0))}
    return {'dernier_match': '2026-12-10', 'options': {'welo': 'norme'}, 'alias': {}, 'joueurs': J}


def donnees():
    m = {'uid': 'u1', 'debut': '2026-12-18T10:30', 'debut_utc': '2026-12-18T10:30:00+00:00', 'circuit': 'WTA', 'tournoi': 'WTA Essai',
         'surface': 'Hard', 'en_salle': False, 'meilleur_des': 3, 'home': 'Margaux Laurent', 'away': 'Ines Duval',
         'lignes_algo': {'jeux_moyen': 21.4}, 'feuille_prevue': [{'aces': 3.9, 'doubles_fautes': 2.8, 'breaks': 3.5}, {'aces': 2.1, 'doubles_fautes': 3.1, 'breaks': 3.0}]}
    return {'matchs': [m]}


def construire(tmp_path):
    depot(tmp_path)
    return T.construire(str(tmp_path), MAINTENANT, donnees(), etat())


# ------------------------------------------------------------------ le générateur
def test_potentiel_lu_comme_l_algo_jamais_invente(tmp_path):
    doc = construire(tmp_path)
    L = {r[0]: r for r in doc['joueurs'][E.cle('Margaux Laurent')]}
    assert all(len(r) == 16 for r in L.values())
    r = L['2026-12-05']                                   # vue de Laurent (away) : balles obtenues = subies par Faure
    assert r[8:11] == [0, 2, 2] and r[12:15] == [4, 7, 60]   # 4 balles obtenues (subies par Faure), 2 breaks
    r = L['2026-12-09']                                   # 7-6 6-4 : 23 jeux, 1 tie-break → 22 jeux de service
    assert r[12:15] == [3, 10, 60] and r[10] == 1
    assert L['2026-12-10'][8] == 4 and L['2026-12-10'][12:15] == [None, None, None]   # jeux de service faux : rien
    assert L['2026-12-11'][8:11] == [None] * 3 and L['2026-12-11'][12:15] == [None] * 3   # ITF : ni feuille ni potentiel
    st = stats(1, 1, 10, 10)
    super_tb = fiche(1, '2026-12-01', 'A B', 'C D', [6, 4, 10], [4, 6, 8], 1, st, cat='WTA')
    assert T.service(super_tb, None) == [(10, 64), (10, 60)]   # super tie-break : aucun jeu de service
    assert T.service(fiche(2, '2026-12-01', 'A B', 'C D', [6, 6], [4, 3], 1, st), None) is None


def test_profil_sans_regarder_le_futur(tmp_path):
    doc = construire(tmp_path)
    L = {r[0]: r for r in doc['joueurs'][E.cle('Margaux Laurent')]}
    assert L['2026-12-05'][15] == 'Sg'                    # 8 matchs de Faure AVANT le 05/12 : gros serveur, gauchère
    assert L['2026-11-01'][15] == '?g'                    # avant ses 8 matchs : profil inconnu (la main, elle, ne change pas)
    assert L['2026-12-09'][15] == '?d'
    depot(tmp_path)
    M = [x for x in (T.normaliser(r, T.points(str(tmp_path)), __import__('feuilles')) for r in T.lire_brut(str(tmp_path), '2018-01-01')) if x]
    P = T.Profils(M, E.cle)
    f = E.cle('Julie Faure')
    assert P.mesures(f, '2026-12-05')[0] == 9 and P.mesures(f, '2026-12-06')[0] == 11   # le jour même : jamais compté
    assert P.mesures(f, '2026-11-20') is None                                              # 5 matchs seulement
    n, ref, ace, brk, jps = P.mesures(f, '2026-12-05')
    assert ref == 'WTA' and abs(ace - 53 / 89) < 0.001 and abs(brk - 18 / 82) < 0.001 and jps == 9.5
    assert P.mesures(f, '2027-12-20') is None                                              # plus de 365 jours : oublié
    M_ = doc['matchs']['u1']
    assert M_['pf'][1] == '?d' and M_['pm'][1] is None and M_['pf'][0] == 'R'    # Laurent : 9 matchs, bonne relanceuse, main inconnue
    assert M_['pm'][0][0] == 9 and M_['pm'][0][1] == 'WTA'
    assert doc['profil'] == {'min': 8, 'jours': 365, 'seuils': T.SEUILS} and doc['paquet'] == 1068
    t = json.dumps(doc, ensure_ascii=False)
    for mot in INTERDITS:
        assert not re.search(mot, t), mot


def test_regles_ecrites_et_seuils():
    assert T.PROFIL_MIN == 8 and T.PROFIL_J == 365
    assert T.SEUILS == {'ATP': {'S': 0.63, 'R': 0.23, 'Z': 10.1}, 'CH': {'S': 0.48, 'R': 0.29, 'Z': 9.9}, 'WTA': {'S': 0.32, 'R': 0.39, 'Z': 9.6}}
    src = (R / 'scripts' / 'mpm_tennis.py').read_text(encoding='utf-8')
    d = src[:src.index('"""', src.index('"""') + 3)]
    for x in ('1068 (17/12/2026', 'POTENTIEL', 'PROFIL DE STYLE', '« gros serveur »', '« bon relanceur »', '« gaucher »',
              '« matchs serrés »', 'ATP 0,63', 'Challenger 0,48', 'WTA 0,32', 'ATP 0,23', 'WTA 0,39', 'jamais le futur', 'SAISON'):
        assert x in d, x
    P = T.Profils([], E.cle, {'x': 'g'})
    assert P.code('x', '2026-12-01') == '?g' and P.code('y', '2026-12-01') == '?'
    assert P.code('z', '2026-12-01', [12, 'ATP', 0.7, 0.2, 10.2]) == 'SZ'
    assert P.code('z', '2026-12-01', [12, 'CH', 0.3, 0.3, 9.0]) == 'R'


def test_journal_sans_nom(tmp_path, capsys):
    depot(tmp_path)
    (tmp_path / 'algo').mkdir()
    (tmp_path / 'algo' / 'donnees.json').write_text(json.dumps(donnees()), encoding='utf-8')
    (tmp_path / 'simulateur').mkdir()
    (tmp_path / 'simulateur' / 'elo_etat.json').write_text(json.dumps(etat()), encoding='utf-8')
    real = T.construire
    T.construire = lambda racine: real(racine, MAINTENANT)
    try:
        assert T.main(['x', str(tmp_path), str(tmp_path / 'o' / 'm.json')]) == 0
    finally:
        T.construire = real
    out = capsys.readouterr().out
    assert 'Match par match (1068) : 1 matchs, 2 joueurs' in out and '1 profils du jour connus' in out
    for nom in ('Laurent', 'Duval', 'Faure', 'Margaux', 'Ines', 'Julie'):
        assert nom not in out


# ------------------------------------------------------------------ la page
def test_page_garde_fous():
    assert 'capture' not in I and I.count('href="methode.html"') == 2
    i = I.index('// 877 (Lucas'); j = I.index('function rendAvantMatch(m){')
    assert 'mpm' not in I[i:j].lower()
    k = I.index('// 1066 (17/12/2026, Lucas'); bloc = I[k:I.index('function majLive(){', k)]
    assert '// 1068 (17/12/2026, Lucas' in bloc and '<style id="mpm-1068">' in I
    for mot in INTERDITS:
        assert not re.search(mot, bloc), mot
    assert "else if (a === 'y') MPM.y[uid]" in bloc and 'MPM_POT = { br: 12, ac: 13, df: 13 }' in bloc


JS = r"""
const fs=require('fs'), vm=require('vm');
process.on('unhandledRejection',()=>{}); process.on('uncaughtException',()=>{});
const code=fs.readFileSync(process.argv[1],'utf8'), DOC=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
const mk=()=>{const f=function(){return P;};const P=new Proxy(f,{get:(t,k)=>{if(k===Symbol.toPrimitive)return()=>'';if(k==='then'||(typeof k==='string'&&k.startsWith('__')))return undefined;if(k==='length')return 0;if(k===Symbol.iterator)return function*(){};return P;},set:()=>true,apply:()=>P,construct:()=>P});return P;};
const S=mk();
const ctx={console,setTimeout:(f,ms)=>{if((ms||0)<1000)setTimeout(()=>{try{f()}catch(e){}},2);return 0;},clearTimeout(){},setInterval(){return 0},clearInterval(){},Promise,JSON,Math,Date,Intl,Object,Array,String,Number,Boolean,Set,Map,RegExp,Error,Symbol,parseInt,parseFloat,isFinite,encodeURIComponent,decodeURIComponent,URL,URLSearchParams,
 document:S,window:S,navigator:{language:'fr-FR',userAgent:'node'},location:{search:'',hash:'',pathname:'/',href:'https://x/',hostname:'x'},history:{replaceState(){}},localStorage:{getItem:()=>null,setItem(){},removeItem(){}},sessionStorage:{getItem:()=>null,setItem(){}},
 fetch:()=>Promise.resolve({ok:false,status:404,json:()=>Promise.resolve({})}),performance:{now:()=>1},matchMedia:()=>({matches:false,addEventListener(){}}),requestAnimationFrame(){},addEventListener(){},getComputedStyle:()=>S,screen:S,innerWidth:400,innerHeight:800,devicePixelRatio:1,crypto:{getRandomValues:a=>a},TextEncoder,atob:x=>x,btoa:x=>x};
ctx.globalThis=ctx; vm.createContext(ctx);
let erreur=null; try { vm.runInContext(code,ctx); } catch(e) { erreur=String(e); }
const X=ctx.__X, tic=()=>new Promise(r=>setTimeout(r,30));
const M={uid:'u1',home:'Margaux Laurent',away:'Ines Duval',circuit:'WTA',surface:'Hard',debut:'2026-12-18T10:30'};
(async()=>{ const out={erreur}; await tic(); X.setL('fr'); X.setCompte({abonne:true});
  X.MPM.s.u1='br'; out.br=X.mpmCarte(M,DOC);
  X.MPM.s.u1='ac'; out.ac=X.mpmCarte(M,DOC);
  X.MPM.s.u1='df'; out.df=X.mpmCarte(M,DOC);
  X.MPM.s.u1='jm'; out.jm=X.mpmCarte(M,DOC);
  X.MPM.s.u1='ac'; X.MPM.y.u1=1; out.sty=X.mpmCarte(M,DOC);
  X.MPM.n.u1=2; out.deux=X.mpmCarte(M,DOC); X.MPM.n.u1=0;
  X.MPM.y.u1=3; out.gau=X.mpmCarte(M,DOC); X.MPM.y.u1=0;
  X.MPM.j.u1=1; out.vuDuval=X.mpmCarte(M,DOC);
  const d2=JSON.parse(JSON.stringify(DOC)); d2.matchs.u1.pf[0]='d'; out.aucun=X.mpmCarte(M,d2); X.MPM.j.u1=0;
  X.setL('en'); X.MPM.s.u1='br'; out.en=X.mpmCarte(M,DOC); X.setL('fr');
  const vieux=JSON.parse(JSON.stringify(DOC)); for (const c in vieux.joueurs) vieux.joueurs[c]=vieux.joueurs[c].map(r=>r.slice(0,12));
  for (const u in vieux.matchs) { delete vieux.matchs[u].pf; delete vieux.matchs[u].pm; }
  X.MPM.s.u1='br'; out.vieux=X.mpmCarte(M,vieux);
  console.log(JSON.stringify(out)); })();
"""


@pytest.mark.skipif(not shutil.which('node'), reason='node absent')
def test_carte_dans_les_bouchons_node(tmp_path):
    doc = construire(tmp_path)
    (tmp_path / 'doc.json').write_text(json.dumps(doc), encoding='utf-8')
    big = max(re.findall(r'<script(?![^>]*src)[^>]*>(.*?)</script>', I, re.S), key=len)
    i = big.rstrip().rfind('})();')
    big = big[:i] + ('\n;globalThis.__X={mpmCarte,MPM,setL:v=>{L=v},setCompte:v=>{COMPTE=v}};\n') + big[i:]
    (tmp_path / 'page.js').write_text(big, encoding='utf-8')
    out = subprocess.run(['node', '-e', JS, str(tmp_path / 'page.js'), str(tmp_path / 'doc.json')], capture_output=True, text=True, timeout=120)
    r = json.loads(out.stdout.strip().splitlines()[-1])
    assert r['erreur'] is None, r['erreur']
    br = r['br']
    assert 'stroke-dasharray="3 3"' in br and 'balles de break par match' in br and 'converties' in br
    assert 'Partie pâle en pointillés : les balles de break obtenues.' in br
    assert 'Barres pâles : saison précédente.' in br and '>2026</text>' in br          # le match de 2025 en pâle, séparateur
    assert 'opacity="0.36"' in br
    ac = r['ac']
    assert 'par jeu de service' in ac and 'pour 100 points de service' in ac and 'les jeux de service joués' in ac
    assert 'double' in r['df'] and 'par jeu de service' in r['df']
    assert 'balles de break par match' not in r['jm'] and 'par jeu de service</p>' not in r['jm'] and 'Partie pâle' not in r['jm']
    assert 'Style de Duval' in br and 'profil inconnu' in br and 'moins de 8 matchs connus avec feuille' in br
    assert 'Grosses serveuses' in br and 'Gauchères' in br and 'Matchs serrés' in br
    s = r['sty']
    assert 'Contre les grosses serveuses : 1 fois sur 1 · peu de matchs' in s or 'Contre les grosses serveuses : 0 fois sur 1 · peu de matchs' in s
    assert 'opacity="0.22"' in s and 'peu de matchs (1)' in s                          # tuile : rien sous 3 matchs
    assert 'Les deux filtres : ' in r['deux']
    assert 'Contre les gauchères : ' in r['gau']
    assert 'Style de Laurent' in r['vuDuval'] and '<i>Bonne relanceuse</i>' in r['vuDuval'] and '9 matchs en 12 mois' in r['vuDuval']
    assert 'jeu de relance' in r['vuDuval'] and 'Bonnes relanceuses' in r['vuDuval']             # la tuile : le trait de l'adversaire
    assert 'aucun trait marqué' in r['aucun']
    assert 'break points per match' in r['en'] and 'Pale bars: previous season.' in r['en'] and 'All' in r['en']
    v = r['vieux']                                                                     # ancien fichier : comme avant
    assert 'Partie pâle' not in v and 'Style de' not in v and 'data-mpm-a="y"' not in v and 'Plus de' in v
    for k_, h in r.items():
        if k_ == 'erreur':
            continue
        for x in ('undefined', 'NaN', 'null'):
            assert x not in h, (k_, x)
        for mot in INTERDITS:
            assert not re.search(mot, h), (k_, mot)
