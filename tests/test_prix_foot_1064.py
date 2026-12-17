"""1064 (17/12/2026, Lucas : « les courbes de prix pour le foot, comme au tennis et au basket ») — le prix de référence
1 N 2 de chaque match de foot (foot/prix_direct_foot.py) : relevé gratuit (le fichier des matchs à venir de
football-data, lu en mémoire), un point seulement quand un prix change, coffre privé ; foot_direct.json (Plus) et
foot_mdj.json (les seuls matchs offerts du jour) ; servis par le worker ; affichés sur la fiche d'un match (algo/foot.html).
Pas de réseau ; rien n'est écrit dans le dépôt (tmp_path) ; ni yaml, ni PIL, ni sklearn, ni scipy."""
import datetime as dt
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

R = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / 'foot'))
sys.path.insert(0, str(R / 'scripts'))
import prix_direct_foot as PF  # noqa: E402

F = (R / 'algo' / 'foot.html').read_text(encoding='utf-8')
UTC = dt.timezone.utc
T0 = dt.datetime(2026, 12, 17, 6, 41, tzinfo=UTC)
ENTETE = 'Div,Date,Time,HomeTeam,AwayTeam,B365H,B365D,B365A,PSH,PSD,PSA,AvgH,AvgD,AvgA,MaxH,MaxD,MaxA\n'
INTERDITS = ('marché', 'marche', 'pinnacle', 'value', 'bookmaker', 'b365', 'bet365', 'parier', 'clôture', 'closing', 'oddspapi')


def csv(lignes):
    return ENTETE + ''.join(l + '\n' for l in lignes)


def ligne(div, date, heure, dom, ext, ps, autres=(1.5, 4.0, 6.0)):
    a = ','.join(str(x) for x in autres)
    return f'{div},{date},{heure},{dom},{ext},{a},{ps[0]},{ps[1]},{ps[2]},{a},{a}'


ID = 'F1:2026-12-19:Paris SG:Lens'
ID2 = 'E0:2026-12-19:Arsenal:Chelsea'


def site(offerts=(ID,), debut='2026-12-19T20:00Z', autres=()):
    return {'offerts': list(offerts), 'matchs': [
        {'id': ID, 'div': 'F1', 'dom': 'Paris SG', 'ext': 'Lens', 'debut': debut},
        {'id': ID2, 'div': 'E0', 'dom': 'Arsenal', 'ext': 'Chelsea', 'debut': '2026-12-19T15:00Z'},
        *autres]}


# ------------------------------------------------------------------------------------------------- relevé
def test_lecture_de_la_reference_seule():
    t = csv([ligne('F1', '19/12/2026', '20:00', 'Paris SG', 'Lens', (1.55, 4.2, 6.1)),
             ligne('E0', '19/12/2026', '15:00', 'Arsenal', 'Chelsea', (2.05, 3.5, 3.7)),
             ligne('P1', '19/12/2026', '18:00', 'Porto', 'Braga', (1.6, 4.0, 5.5)),          # championnat non publié
             ligne('F1', '20/12/2026', '', 'Nice', 'Lyon', ('', 3.3, 2.9)),                  # un prix manque
             ligne('F1', '20/12/2026', '', 'Nantes', 'Brest', (1.0, 3.3, 2.9)),             # prix impossible
             ligne('F1', '20/12/2026', '', 'Lille', 'Lille', (2.0, 3.3, 2.9)),              # même équipe
             ligne('F1', '20/12/2026', '', 'Metz', 'Reims', (9.0, 9.0, 9.0)),               # somme des inverses trop basse
             'F1,pas une date,,Auxerre,Lorient,1,1,1,1.9,3.4,4.1,1,1,1,1,1,1'])
    L = PF.lire_fixtures('\ufeff' + t)
    assert set(L) == {ID, ID2}
    assert L[ID] == (dt.datetime(2026, 12, 19, 20, 0, tzinfo=UTC), [1.55, 4.2, 6.1])     # heure de Londres = UTC en hiver
    assert L[ID2][1] == [2.05, 3.5, 3.7]                                                 # jamais les autres colonnes
    assert PF.lire_fixtures('') == {} and PF.lire_fixtures('n,importe\nquoi,1') == {}
    assert PF.COLONNES == ('PSH', 'PSD', 'PSA')


def test_un_point_seulement_quand_un_prix_change():
    g = {}
    deb = dt.datetime(2026, 12, 19, 20, tzinfo=UTC)
    rel = {ID: (deb, [1.55, 4.2, 6.1])}
    assert PF.ajouter(g, rel, T0) == (1, 1)
    assert PF.ajouter(g, rel, T0 + dt.timedelta(hours=6)) == (0, 1)                     # même photo : aucun point
    e = g['matchs'][ID]
    assert e['h'] == [['2026-12-17T06:41Z', 1.55, 4.2, 6.1]] and e['vu'] == '2026-12-17T12:41Z' and e['d'] == '2026-12-19T20:00Z'
    assert PF.ajouter(g, {ID: (deb, [1.50, 4.2, 6.4])}, T0 + dt.timedelta(hours=12)) == (1, 1)
    assert len(e['h']) == 2 and e['h'][1] == ['2026-12-17T18:41Z', 1.5, 4.2, 6.4]
    # au coup d'envoi ou après : rien
    assert PF.ajouter(g, {ID: (deb, [1.40, 4.6, 7.5])}, deb) == (0, 0)
    assert len(e['h']) == 2 and e['vu'] == '2026-12-17T18:41Z'
    # un match ancien est oublié
    vieux = {'matchs': {'F1:2026-11-01:A:B': {'d': '2026-11-01T20:00Z', 'h': []}, 'x': 'abimé'}}
    PF.ajouter(vieux, {}, T0)
    assert vieux['matchs'] == {} and vieux['paquet'] == 1064


# ------------------------------------------------------------------------------------------------- courbes
def garde_type():
    return {'matchs': {
        ID: {'d': '2026-12-19T20:00Z', 'vu': '2026-12-18T12:41Z',
             'h': [['2026-12-16T06:41Z', 1.62, 4.1, 5.4], ['2026-12-17T12:41Z', 1.55, 4.11, 6.0]]},
        ID2: {'d': '2026-12-19T15:00Z', 'vu': '2026-12-18T06:41Z', 'h': [['2026-12-16T06:41Z', 2.05, 3.5, 3.7]]},   # une seule photo
    }}


def test_construire_plus_et_public():
    now = dt.datetime(2026, 12, 18, 13, 0, tzinfo=UTC)
    plus, pub, compte = PF.construire(garde_type(), site(), now)
    assert list(plus['matchs']) == [ID] and plus['paquet'] == 1064
    x = plus['matchs'][ID]
    assert set(x) == {'d', 'maj', 'fige', 'o', 'j'} and x['fige'] is False and x['d'] == '2026-12-19T20:00Z'
    assert x['o'] == '2026-12-16T06:41Z' and x['maj'] == '2026-12-18T12:41Z'
    un, nul, deux = x['j']
    assert un == {'tr': '1,50–1,80', 'mv': -4.3, 'c': [['2026-12-16T06:41Z', 1.62], ['2026-12-17T12:41Z', 1.55], ['2026-12-18T12:41Z', 1.55]]}
    assert nul['mv'] == 0.2 and nul['tr'] == '3,00–5,00' and deux['mv'] == 11.1 and deux['tr'] == '5,00+'
    assert list(pub['matchs']) == [ID] and set(pub) == {'genere_le', 'matchs'}
    p = pub['matchs'][ID]
    assert set(p) == {'d', 'maj', 'fige', 'j'} and [set(e) for e in p['j']] == [{'c'}] * 3 and p['j'][0]['c'] == un['c']
    assert compte == {'site': 2, 'gardes': 2, 'courbes': 1, 'offerts': 1, 'offerts_courbe': 1}
    t = json.dumps(pub, ensure_ascii=False).lower()
    for mot in ('"tr"', '"mv"', '"o"', 'arsenal') + INTERDITS:
        assert mot not in t, mot
    # match non offert : seulement le fichier Plus ; match commencé : figé, plus de point d'après le début
    plus2, pub2, _ = PF.construire(garde_type(), site(offerts=()), now)
    assert list(plus2['matchs']) == [ID] and pub2['matchs'] == {}
    g = garde_type()
    g['matchs'][ID]['h'].append(['2026-12-19T20:00Z', 1.3, 5.0, 9.0])
    g['matchs'][ID]['vu'] = '2026-12-19T21:00Z'
    apres = dt.datetime(2026, 12, 19, 22, tzinfo=UTC)
    plus3, pub3, _ = PF.construire(g, site(), apres)
    assert plus3['matchs'][ID]['fige'] is True and plus3['matchs'][ID]['j'][0]['c'][-1] == ['2026-12-17T12:41Z', 1.55]
    assert list(pub3['matchs']) == [ID]                                               # un offert commencé reste 24 h
    plus4, pub4, _ = PF.construire(g, site(), apres + dt.timedelta(hours=25))
    assert list(plus4['matchs']) == [ID] and pub4['matchs'] == {}
    assert PF.construire(g, site(), apres + dt.timedelta(hours=73))[0]['matchs'] == {}   # hors de la fenêtre
    fini = site(autres=())
    fini['matchs'][0]['score'] = [2, 0]
    assert PF.construire(g, fini, apres)[1]['matchs'] == {}                              # un offert terminé quitte le public
    # rien à montrer : documents vides, sans erreur
    assert PF.construire({}, {}, now)[0]['matchs'] == {} and PF.construire(None, {'matchs': 'x'}, now)[1]['matchs'] == {}


def test_main_local_et_journal(tmp_path, capsys):
    (tmp_path / 'site').mkdir()
    (tmp_path / 'site' / 'foot.json').write_text(json.dumps(site()), encoding='utf-8')
    f1, f2 = tmp_path / 'a.csv', tmp_path / 'b.csv'
    f1.write_text(csv([ligne('F1', '19/12/2026', '20:00', 'Paris SG', 'Lens', (1.62, 4.1, 5.4))]), encoding='utf-8')
    f2.write_text(csv([ligne('F1', '19/12/2026', '20:00', 'Paris SG', 'Lens', (1.62, 4.1, 5.4))]), encoding='utf-8')
    loc = tmp_path / 'coffre'
    args = ['--site', str(tmp_path / 'site'), '--local', str(loc)]
    assert PF.main(['--csv', str(f1)] + args, maintenant=T0) == 0
    assert json.loads((loc / 'foot_direct.json').read_text(encoding='utf-8'))['matchs'] == {}       # une seule photo
    assert PF.main(['--csv', str(f2)] + args, maintenant=T0 + dt.timedelta(hours=6)) == 0
    assert json.loads((loc / 'foot_direct.json').read_text(encoding='utf-8'))['matchs'] == {}       # toujours la même : pas de « stable » inventé
    f2.write_text(csv([ligne('F1', '19/12/2026', '20:00', 'Paris SG', 'Lens', (1.60, 4.1, 5.6))]), encoding='utf-8')
    assert PF.main(['--csv', str(f2)] + args, maintenant=T0 + dt.timedelta(hours=12)) == 0
    d = json.loads((loc / 'foot_direct.json').read_text(encoding='utf-8'))
    p = json.loads((loc / 'foot_mdj.json').read_text(encoding='utf-8'))
    assert list(d['matchs']) == [ID] and list(p['matchs']) == [ID] and d['matchs'][ID]['j'][1]['mv'] == 0
    garde = json.loads((loc / 'prix.json').read_text(encoding='utf-8'))
    assert len(garde['matchs'][ID]['h']) == 2
    sortie = capsys.readouterr().out
    lignes = [l for l in sortie.splitlines() if l.strip()]
    assert len(lignes) == 6 and all(l.startswith('prix foot : ') for l in lignes)
    for l in lignes:
        assert not re.search(r'\d[.,]\d|paris|lens|arsenal', l, re.I), l                    # ni prix, ni équipe
        for mot in INTERDITS:
            assert mot not in l.lower(), mot
    # construction seule, sans relevé ; panne du relevé : la construction suit
    assert PF.main(['--construire'] + args, maintenant=T0 + dt.timedelta(hours=13)) == 0
    assert PF.main(['--csv', str(tmp_path / 'absent.csv')] + args, maintenant=T0 + dt.timedelta(hours=14)) == 0
    s2 = capsys.readouterr().out
    assert '::warning::prix foot : relevé impossible (FileNotFoundError)' in s2 and 'relevé indisponible' in s2
    assert list(json.loads((loc / 'foot_direct.json').read_text(encoding='utf-8'))['matchs']) == [ID]


class Coffre:
    def __init__(self, objets=None):
        self.o = dict(objets or {})
        self.mis = []

    def get(self, k):
        return self.o.get(k)

    def put(self, k, b, content_type=None):
        self.o[k] = b
        self.mis.append((k, content_type))


def test_main_coffre(capsys):
    cf = Coffre({PF.CLE_SITE: json.dumps(site()).encode(), PF.CLE_GARDE: json.dumps(garde_type()).encode()})
    vus = []

    def tele(url):
        vus.append(url)
        return csv([ligne('F1', '19/12/2026', '20:00', 'Paris SG', 'Lens', (1.5, 4.2, 6.4))])
    assert PF.main([], maintenant=dt.datetime(2026, 12, 18, 13, tzinfo=UTC), cf=cf, telecharger=tele) == 0
    assert vus == ['https://www.football-data.co.uk/fixtures.csv']                             # le fichier gratuit, une fois
    assert [k for k, _ in cf.mis] == [PF.CLE_GARDE, PF.CLE_DIRECT, PF.CLE_MDJ]
    assert all(c == 'application/json; charset=utf-8' for _, c in cf.mis)
    d = json.loads(cf.o[PF.CLE_DIRECT])
    assert d['matchs'][ID]['j'][0]['c'][-1] == ['2026-12-18T13:00Z', 1.5]
    assert PF.CLE_DIRECT == 'prive/site/bilan_cotes/foot_direct.json' and PF.CLE_MDJ == 'prive/site/bilan_cotes/foot_mdj.json'
    assert PF.CLE_GARDE.startswith('prive/') and not PF.CLE_GARDE.startswith('prive/site/')    # la garde n'est jamais servie
    # une garde illisible au coffre n'est jamais remplacée par du vide
    cf2 = Coffre({PF.CLE_GARDE: b'{pas du json'})
    assert PF.main([], maintenant=T0, cf=cf2, telecharger=tele) == 0 and cf2.mis == []
    assert '::warning::prix foot : garde illisible au coffre, rien fait' in capsys.readouterr().out


# ------------------------------------------------------------------------------------------ workflow et worker
def test_workflow_foot_quotidien():
    w = (R / '.github' / 'workflows' / 'foot_quotidien.yml').read_text(encoding='utf-8')
    for l in w.splitlines():
        if re.match(r'\s*(- )?name:', l):
            assert ': ' not in l.split('name:', 1)[1].strip(), l
    a = w.index('- name: Prix en direct du foot (1064)')
    b = w.index('- name:', a + 5)
    etape = w[a:b]
    assert w.index('- name: Prévisions (coffre R2)') < a
    assert 'run: python scripts/discret.py -- python foot/prix_direct_foot.py --site /tmp/foot' in etape
    assert 'continue-on-error: true' in etape and 'timeout-minutes:' in etape and 'R2_ACCESS_KEY_ID' in etape
    assert 'RAPIDAPI' not in etape.upper() and 'TELEGRAM' not in etape and 'git ' not in etape and 'foot/brut' not in etape.split('run:')[1]
    for f in ('/scripts/discret.py', '/scripts/prix_direct.py', '/scripts/bilan_cotes.py', '/foot/'):
        assert f'            {f}\n' in w, f
    src = (R / 'foot' / 'prix_direct_foot.py').read_text(encoding='utf-8')
    for module in ('numpy', 'yaml', 'PIL', 'sklearn', 'scipy', 'requests', 'oddspapi', 'rapidapi'):
        assert f'import {module}' not in src
    assert 'RAPIDAPI' not in src and 'foot/brut' not in re.sub(r'(?s)""".*?"""', '', src)          # aucune écriture dans foot/brut
    assert 'brut' not in re.sub(r'(?s)""".*?"""|#.*', '', src)


def test_worker_et_deploiement():
    wk = (R / 'workers' / 'algo' / 'worker.js').read_text(encoding='utf-8')
    assert "export const FOOT_PRIX_DIRECT = '/bc/foot_direct.json', FOOT_PRIX_MDJ = '/bc/foot_mdj.json';" in wk
    assert 'if (chemin === FOOT_PRIX_DIRECT) return footPrixDirect(req, env);' in wk and 'if (chemin === FOOT_PRIX_MDJ) return footCourbeMdj(req, env);' in wk
    f = re.search(r'export async function footPrixDirect\(req, env\) \{[\s\S]*?\n\}', wk).group(0)
    assert 'accesPlus' in f and "'prive/site/bilan_cotes/foot_direct.json'" in f and "'private, no-store'" in f
    g = re.search(r'export async function footCourbeMdj\(req, env\) \{[\s\S]*?\n\}', wk).group(0)
    assert 'accesPlus' not in g and "'prive/site/bilan_cotes/foot_mdj.json'" in g and "'public, max-age=120'" in g
    regle = re.compile(re.search(r'export const BILAN_COTES = /(.+?)/;', wk).group(1).replace('\\/', '/'))
    assert not regle.match('/bc/foot_direct.json') and not regle.match('/bc/foot_mdj.json')
    assert (R / 'workers' / 'algo' / 'test_prix_foot_1064.mjs').exists()
    d = (R / '.github' / 'workflows' / 'deploy_algo.yml').read_text(encoding='utf-8')
    assert 'workers/algo/test_prix_foot_1064.mjs' in d


# --------------------------------------------------------------------------------------------- la fiche foot
BLOC = F[F.index('/* ------------------------------------------------------------------ 1064 :'):F.index('/* 1064-fin */')]


def test_page_source():
    assert "if (vu('prono')) h += prixFoot(m);" in F
    assert "fetch(adresse, prive ? { credentials: 'same-origin', cache: 'no-store' } : { cache: 'no-cache' })" in BLOC
    assert "'/bc/foot_direct.json', true" in BLOC and "'/bc/foot_mdj.json', false" in BLOC
    assert "timeZone: 'Europe/Brussels'" in BLOC and 'function pxfStable(mv) { return Math.round(Math.abs(Number(mv) || 0)) === 0; }' in BLOC
    bas = BLOC.lower()
    for mot in INTERDITS + ('cote', 'odds', 'book', 'conseillé', 'mise', 'à jouer'):
        assert mot not in bas, mot
    assert not re.search(r'\bparis?\b', BLOC, re.I) and not re.search(r'\bbet', BLOC, re.I)
    assert not re.search(r'marché|pinnacle', F, re.I)                                     # règle de toute la page (961)
    for script in re.findall(r'<script>(.*?)</script>', F, flags=re.S):
        assert '</script' not in script


HARNAIS = r"""
import fs from 'node:fs';
const html = fs.readFileSync(process.argv[2], 'utf8');
const js = html.slice(html.lastIndexOf('<script>') + 8, html.lastIndexOf('</script>'));
const DOCS = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const el = () => ({ innerHTML: '', remove() {}, setAttribute() {}, dataset: {}, parentNode: { dataset: {} }, textContent: '' });
const demandes = [];
const rep = (st, j) => Promise.resolve({ ok: st === 200, status: st, json: () => Promise.resolve(j) });
const env = { document: { documentElement: { lang: process.argv[4] || 'fr', getAttribute: () => 'dark', setAttribute() {} }, querySelector: () => el(), querySelectorAll: () => [], addEventListener() {} },
  fetch: (u, o) => { u = String(u); if (u.startsWith('/bc/')) { demandes.push([u, (o && o.credentials) || null, (o && o.cache) || null]);
      return u === '/bc/foot_direct.json' ? (DOCS.plus_ok ? rep(200, DOCS.direct) : rep(403, { plus: false })) : u === '/bc/foot_mdj.json' ? rep(200, DOCS.mdj) : rep(404, {}); }
    return new Promise(() => {}); },
  localStorage: { getItem: () => null, setItem() {} }, navigator: {}, window: {}, location: { hash: '', search: '', pathname: '/foot' }, setInterval() {}, scrollTo() {},
  atob: s => s, Notification: {}, history: { pushState() {}, replaceState() {} }, addEventListener() {} };
const f = new Function(...Object.keys(env), js + `;return { set(d) { D = d; }, E, prixFoot, pxfNote, pxfStable, vueMatch, vider() { for (const S of [PXF, PXFO]) { S.d = null; S.t = 0; S.att = null; } } };`);
const P = f(...Object.values(env));
const tic = () => new Promise(r => setTimeout(r, 15));
(async () => {
  const out = { notes: [0, 0.3, -0.49, 0.5, -0.5, 4.3, -11.1].map(v => P.pxfNote(v)), stable: [0, 0.49, -0.49, 0.5].map(v => P.pxfStable(v)) };
  for (const [nom, doc] of Object.entries(DOCS.sites)) {
    P.vider(); P.set(doc); demandes.length = 0;
    const r = {};
    r.avant = doc.matchs.map(m => P.prixFoot(m));
    await tic();
    r.apres = doc.matchs.map(m => P.prixFoot(m));
    P.E.vue = 'match'; P.E.match = doc.matchs[0].id; P.E.mo = 'tout'; r.fiche = P.vueMatch();
    r.demandes = demandes.slice();
    out[nom] = r;
  }
  console.log(JSON.stringify(out));
})();
"""


@pytest.mark.skipif(shutil.which('node') is None, reason='node absent')
def test_fiche_sous_node(tmp_path):
    futur = (dt.datetime.now(UTC) + dt.timedelta(hours=30)).strftime('%Y-%m-%dT%H:%MZ')
    ancien = (dt.datetime.now(UTC) - dt.timedelta(days=5)).strftime('%Y-%m-%dT%H:%MZ')
    t = lambda h: (dt.datetime.now(UTC) - dt.timedelta(hours=h)).strftime('%Y-%m-%dT%H:%MZ')
    C1, CN, C2 = [[t(30), 1.62], [t(10), 1.55]], [[t(30), 4.1], [t(10), 4.11]], [[t(30), 5.4], [t(10), 6.0]]
    x = {'d': futur, 'maj': t(10), 'fige': False, 'o': t(30), 'j': [{'tr': '1,50–1,80', 'mv': -4.3, 'c': C1}, {'tr': '3,00–5,00', 'mv': 0.2, 'c': CN}, {'tr': '5,00+', 'mv': 11.1, 'c': C2}]}
    m = lambda i, **k: {'id': i, 'div': 'F1', 'comp': 'Ligue 1', 'date': futur[:10], 'heure': '20:00', 'debut': futur, 'dom': 'Paris SG', 'ext': 'Lens',
                        'p': {'1n2': {'1': .6, 'N': .25, '2': .15}}, **k}
    autre = 'F1:2099-01-01:Nice:Lyon'
    champs = {'F1': {'nom': 'Ligue 1', 'publiables': ['1n2']}}
    docs = {'direct': {'matchs': {ID: x, autre: x}}, 'mdj': {'matchs': {ID: {k: v for k, v in x.items() if k != 'o'} | {'j': [{'c': e['c']} for e in x['j']]}}},
            'plus_ok': True,
            'sites': {'plus': {'acces': 'plus', 'championnats': champs, 'matchs': [m(ID), m('F1:x:ancien', debut=ancien)]},
                      'libre_offert': {'acces': 'libre', 'championnats': champs, 'matchs': [m(ID, offert=True, verrou=False), m(autre, verrou=True)]},
                      'libre_rien': {'acces': 'compte', 'championnats': champs, 'matchs': [m(autre, verrou=True)]}}}
    (tmp_path / 'd.json').write_text(json.dumps(docs), encoding='utf-8')
    (tmp_path / 'h.mjs').write_text(HARNAIS, encoding='utf-8')
    res = {}
    for lang in ('fr', 'en'):
        r = subprocess.run(['node', str(tmp_path / 'h.mjs'), str(R / 'algo' / 'foot.html'), str(tmp_path / 'd.json'), lang],
                           capture_output=True, text=True, timeout=120)
        assert r.returncode == 0, r.stderr[-2000:]
        res[lang] = json.loads(r.stdout.strip().splitlines()[-1])
    fr, en = res['fr'], res['en']
    assert fr['notes'][:3] == ['= Prix stable depuis notre premier relevé.'] * 3
    assert fr['notes'][3:] == ['▲ En hausse de 1 % depuis notre premier relevé.', '▼ En baisse de 1 % depuis notre premier relevé.',
                               '▲ En hausse de 4 % depuis notre premier relevé.', '▼ En baisse de 11 % depuis notre premier relevé.']
    assert en['notes'][0] == '= Stable price since our first reading.' and en['notes'][5] == '▲ Up 4% since our first reading.'
    assert fr['stable'] == [True, True, True, False]
    # accès Plus : le fichier Plus (avec identifiants), une seule fois ; la courbe arrive, sans appel « offert »
    p = fr['plus']
    assert p['avant'] == ['', ''] and p['demandes'] == [['/bc/foot_direct.json', 'same-origin', 'no-store']]
    c = p['apres'][0]
    assert c.startswith('<div class="carte pxf">') and c.count('<svg') == 3 and '📈 Leur prix en direct' in c and 'dernier relevé il y a 10 h' in c
    assert '1 · Paris SG' in c and '2 · Lens' in c and '<p class="pxf-n">Nul</p>' in c
    assert '▼ En baisse de 4 % depuis notre premier relevé.' in c and '= Prix stable depuis notre premier relevé.' in c and '▲ En hausse de 11 %' in c
    assert '1,62' in c and '6,00' in c and 'Courbe offerte' not in c and "Information, pas un conseil. Le % de l'algo n'en dépend pas." in c
    assert p['apres'][1] == ''                                                            # match ancien : rien, aucune requête
    assert c in p['fiche']
    # sans Plus, match offert : le fichier public (sans identifiants) ; l'autre match : rien
    o = fr['libre_offert']
    assert o['demandes'] == [['/bc/foot_mdj.json', None, 'no-cache']] and o['apres'][1] == ''
    assert o['apres'][0].count('<svg') == 3 and '🎁 Courbe offerte sur ce match offert · avec Plus : sur tous les matchs' in o['apres'][0]
    assert fr['libre_rien']['demandes'] == [] and fr['libre_rien']['apres'] == ['']
    e = en['plus']['apres'][0]
    assert '📈 Their price, live' in e and '= Stable price since our first reading.' in e and '1.62' in e and 'last reading 10 h ago' in e
    for lang in ('fr', 'en'):
        for k in ('plus', 'libre_offert'):
            for h in res[lang][k]['apres']:
                bas = h.lower()
                for mot in INTERDITS + ('cote', 'odds', 'book', 'undefined', 'nan'):
                    assert mot not in bas, (lang, k, mot)
                assert not re.search(r'\b0 ?%', h)
