// 1112 (22/12/2026, Lucas : « Oui fais-le ») — les pages de l'APPLI en anglais à leur adresse propre (/en/, /en/basket,
// /en/foot, /en/tennis-de-table, /en/badminton, /en/methode, /en/apropos, /en/top, /en/joueurs-algo, /en/arena,
// /en/recherche) :
//   — ?lang=en → 301 vers l'adresse /en/… (source, p, utm_* et autres paramètres gardés ; lang retiré) ; ?lang=fr sur une
//     adresse anglaise → la française ; anciennes variantes (/en, /en/methode.html…) → l'adresse propre ; jamais pour le
//     rendu des vidéos ni sur l'adresse technique ;
//   — HTML de départ en anglais (lang="en", titre, description, textes fixes, liens internes vers /en/…), canonical vers
//     elle-même, hreflang fr / en / x-default réciproques sur les deux versions ; la page française inchangée ;
//   — fichiers lus en chemin relatif sous /en/ : la même route qu'à la racine (aucun accès ne dépend de l'adresse) ;
//   — plan de secours avec les adresses anglaises, aucune page du plan en noindex ; robots.txt et llms.txt ;
//   — entonnoir 1108 : une arrivée par ?lang=en&source=x&p=… est comptée UNE seule fois (la 301 ne compte pas), source et
//     post gardés, cookie de provenance posé sur la page d'arrivée seulement.
// Horloge FIXÉE ; bouchons R2 et réseau ; lit seulement workers/algo et algo/*.html (copiés par le déploiement).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const MAINTENANT = Date.parse('2026-12-22T10:00:00Z');
const D0 = Date;
class DateFixe extends D0 {
  constructor(...a) { if (a.length) super(...a); else super(MAINTENANT); }
  static now() { return MAINTENANT; }
}
globalThis.Date = DateFixe;
let APPELS = 0;
globalThis.fetch = async () => { APPELS++; return new Response('absent', { status: 404 }); };   // aucun réseau : le secours GitHub Pages répond 404

const { default: worker, ...W } = await import('./worker.js');
const E = await import('./entonnoir.js');

const SITE = 'https://gamesetalgo.com', DEV = 'https://algo.tennis-edge.workers.dev';
const UA = 'Mozilla/5.0 (Linux; Android 14; Pixel) AppleWebKit/537.36 Chrome/131 Mobile NavEssai1112';
const lire = (f) => fs.readFileSync(new URL(`../../algo/${f}`, import.meta.url), 'utf8');
const PAGES = { 'index.html': lire('index.html'), 'basket.html': lire('basket.html'), 'foot.html': lire('foot.html'),
  'tennis-de-table.html': lire('tennis-de-table.html'), 'badminton.html': lire('badminton.html'), 'methode.html': lire('methode.html'),
  'apropos.html': lire('apropos.html'), 'top.html': lire('top.html'), 'algo_joueurs.html': lire('algo_joueurs.html'),
  'arena.html': lire('arena.html'), 'recherche.html': lire('recherche.html') };
// adresse anglaise → [fichier, adresse française canonique]
const PAIRES = { '/en/': ['index.html', '/'], '/en/basket': ['basket.html', '/basket'], '/en/foot': ['foot.html', '/foot'],
  '/en/tennis-de-table': ['tennis-de-table.html', '/tennis-de-table'], '/en/badminton': ['badminton.html', '/badminton'],
  '/en/methode': ['methode.html', '/methode.html'], '/en/apropos': ['apropos.html', '/apropos.html'], '/en/top': ['top.html', '/top'],
  '/en/joueurs-algo': ['algo_joueurs.html', '/joueurs-algo'], '/en/arena': ['arena.html', '/arena'], '/en/recherche': ['recherche.html', '/recherche'] };

function r2() {
  const m = new Map(), v = new Map(), lus = [];
  return { m, lus,
    get: async (k) => { lus.push(k); return m.has(k) ? { body: m.get(k), size: m.get(k).length, etag: 'e' + (v.get(k) || 0), text: async () => m.get(k), json: async () => JSON.parse(m.get(k)) } : null; },
    put: async (k, x, o = {}) => {
      if (o.onlyIf && o.onlyIf.etagMatches && o.onlyIf.etagMatches !== 'e' + (v.get(k) || 0)) return null;
      m.set(k, String(x)); v.set(k, (v.get(k) || 0) + 1); return { key: k };
    },
    delete: async (k) => { m.delete(k); v.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).sort().map((key) => ({ key })), truncated: false }) };
}
function monde() {
  const C = r2();
  for (const [f, h] of Object.entries(PAGES)) C.m.set('site/algo/' + f, h);
  C.m.set('site/algo/site_libre.json', '{"version":"libre"}');
  C.m.set('site/algo/site.json', '{"version":"complete"}');
  C.m.set('site/algo/polices/barlow-400.woff2', 'police');
  return { env: { CLE_PRIVEE: 'k'.repeat(40), COFFRE: C }, C };
}
async function ouvrir(M, url, h = {}, methode = 'GET') {
  const att = [], ctx = { waitUntil: (p) => att.push(p) };
  const r = await worker.fetch(new Request(url.startsWith('http') ? url : SITE + url, { method: methode, headers: { 'User-Agent': UA, Accept: 'text/html',
    'Sec-Fetch-Dest': 'document', 'Sec-Fetch-Mode': 'navigate', ...h } }), M.env, ctx);
  await Promise.all(att);
  return r;
}
const jour = (M) => JSON.parse(M.C.m.get(E.PREFIXE_JOURS + new D0(MAINTENANT).toISOString().slice(0, 10) + '.json') || 'null');
const horsScripts = (h) => h.replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, '');
const alternates = (h) => Object.fromEntries([...h.matchAll(/<link rel="alternate" hreflang="([a-zA-Z-]+)" href="([^"]+)">/g)].map((m) => [m[1], m[2]]));
const canonical = (h) => (h.match(/<link rel="canonical" href="([^"]+)">/) || [])[1];

// ------------------------------------------------------------------------------------------------ redirections
test('1112 : ?lang=en sur une page de l\'appli → 301 vers son adresse anglaise, paramètres gardés, lang retiré', async () => {
  const M = monde();
  const attendus = [
    ['/?lang=en', '/en/'], ['/index.html?lang=en', '/en/'], ['/basket?lang=en&comp=N', '/en/basket?comp=N'],
    ['/foot?lang=en&m=F1%3A2099-01-01%3AParis+SG%3ALens', '/en/foot?m=F1%3A2099-01-01%3AParis+SG%3ALens'],
    ['/tennis-de-table?lang=en', '/en/tennis-de-table'], ['/table-tennis?lang=en', '/en/tennis-de-table'], ['/badminton.html?lang=en', '/en/badminton'],
    ['/methode.html?lang=en&source=x&p=abc-12', '/en/methode?source=x&p=abc-12'], ['/comment-ca-marche?lang=en', '/en/methode'],
    ['/apropos.html?utm_source=newsletter&lang=en&utm_campaign=noel', '/en/apropos?utm_source=newsletter&utm_campaign=noel'],
    ['/top?lang=en', '/en/top'], ['/joueurs-algo?lang=en', '/en/joueurs-algo'], ['/arena?lang=en&ligue=ABC&source=ligue', '/en/arena?ligue=ABC&source=ligue'],
    ['/recherche?lang=en&q=nadal', '/en/recherche?q=nadal'], ['/?lang=en&compte=inscription&parrain=ABCDEFGH', '/en/?compte=inscription&parrain=ABCDEFGH'],
    // ?lang=fr sur une adresse anglaise : la française, le français forcé
    ['/en/basket?lang=fr&comp=N', '/basket?lang=fr&comp=N'], ['/en/?lang=fr', '/?lang=fr'],
    // ?lang=en déjà anglais, anciennes variantes : l'adresse propre
    ['/en/?lang=en&source=x', '/en/?source=x'], ['/en', '/en/'], ['/en/index.html', '/en/'], ['/en/methode.html?source=yt', '/en/methode?source=yt'],
    ['/en/table-tennis', '/en/tennis-de-table'], ['/en/comment-ca-marche', '/en/methode'], ['/en/notre-projet', '/en/apropos'], ['/en/algo_joueurs.html', '/en/joueurs-algo'],
  ];
  for (const [de, vers] of attendus) for (const methode of ['GET', 'HEAD']) {
    const r = await ouvrir(M, de, {}, methode);
    assert.equal(r.status, 301, de);
    assert.equal(r.headers.get('Location'), vers, de);
    assert.equal(r.headers.get('Set-Cookie'), null, de);                  // une redirection ne pose jamais le cookie de provenance
  }
  assert.deepEqual([...M.C.m.keys()].filter((k) => k.startsWith('stats/')), []);   // et ne compte rien
  // pas de redirection : page française sans ?lang=en, ?lang=fr sur une page française, pages Google, rendu des vidéos
  for (const p of ['/', '/basket', '/basket?comp=N', '/?lang=fr', '/methode.html', '/en/', '/en/basket?comp=N'])
    assert.equal((await ouvrir(M, p)).status, 200, p);
  for (const p of ['/match/2026-12-20_aaa_bbb?lang=en', '/basket/matchs?lang=en'])
    assert.notEqual((await ouvrir(M, p)).status, 301, p);
  assert.ok(APPELS <= 2);                                                 // seulement le secours des pages Google absentes du coffre
  assert.equal(W.redirectionLangue(new URL(SITE + '/?lang=en&video=1')), null);
  assert.equal(W.redirectionLangue(new URL(SITE + '/?export3d=1&lang=en')), null);
  // adresse technique : jamais la redirection de langue (une page y part vers gamesetalgo.com, chemin et paramètres gardés)
  const t = await ouvrir(M, DEV + '/basket?lang=en');
  assert.equal(t.status, 302);
  assert.equal(t.headers.get('Location'), SITE + '/basket?lang=en');
});

// ------------------------------------------------------------------------------------------------ pages anglaises
test('1112 : chaque page anglaise — HTML de départ en anglais, canonical vers elle-même, hreflang réciproques', async () => {
  const M = monde();
  for (const [en, [f, fr]] of Object.entries(PAIRES)) {
    const rf = await ouvrir(M, fr), re = await ouvrir(M, en);
    assert.equal(rf.status, 200, fr); assert.equal(re.status, 200, en);
    const hf = await rf.text(), he = await re.text();
    assert.equal(hf, PAGES[f], fr);                                          // la page française : le fichier tel quel
    assert.ok(/^<!doctype html>\n<html lang="en"/i.test(he), en);
    assert.ok(!he.includes('<html lang="fr"'), en);
    assert.match(he, /<title>[^<]*<\/title>/);
    assert.equal(he.match(/<title>([^<]*)<\/title>/)[1], W.APPLI_EN[en].titre.replace(/&/g, '&amp;'), en);
    assert.notEqual(he.match(/<title>([^<]*)<\/title>/)[1], hf.match(/<title>([^<]*)<\/title>/)[1], en);
    assert.ok(he.includes(`<meta name="description" content="${W.APPLI_EN[en].desc.replace(/&/g, '&amp;').replace(/"/g, '&quot;')}">`), en);
    if (f === 'recherche.html') {                                            // noindex dans les deux langues, sans canonical ni hreflang
      assert.ok(hf.includes('<meta name="robots" content="noindex, follow">') && he.includes('<meta name="robots" content="noindex, follow">'));
      continue;
    }
    assert.equal(canonical(hf), SITE + fr, fr);
    assert.equal(canonical(he), SITE + en, en);
    const af = alternates(hf), ae = alternates(he);
    assert.deepEqual(af, { fr: SITE + fr, en: SITE + en, 'x-default': SITE + fr }, fr);
    assert.deepEqual(ae, af, en);                                            // réciproques : les mêmes sur les deux versions
    assert.ok(!/noindex/i.test(he) && !re.headers.get('X-Robots-Tag'), en);
    const og = he.match(/<meta property="og:url" content="([^"]+)">/);
    if (og) assert.equal(og[1], SITE + en, en);
    if (hf.includes('<meta property="og:locale" content="fr_FR">')) assert.ok(he.includes('<meta property="og:locale" content="en_GB">'), en);
    // liens internes du HTML de départ (hors scripts) : en anglais, jamais ?lang=en
    const liens = [...horsScripts(he).matchAll(/<a\b[^>]*?\shref="([^"]+)"/g)].map((m) => m[1].replace(/&amp;/g, '&'));
    for (const l of liens) {
      assert.ok(!/[?&]lang=en/.test(l), `${en} : ${l}`);
      const p = l.split(/[?#]/)[0];
      if (l.startsWith('/') && p in W.APPLI_FR_EN) assert.fail(`${en} : lien français ${l}`);
    }
    assert.ok(he.includes("/* 1112 : adresse anglaise — les liens vers une page de l'appli mènent à sa version anglaise */"), en);
    assert.ok(!he.includes('<template data-en-pour='), en);
  }
});

test('1112 : textes fixes en anglais côté serveur (robots) — accueil, basket, foot, ping, badminton, notre projet, tops', async () => {
  const M = monde();
  const page = async (p) => (await ouvrir(M, p)).text();
  // accueil : chaque texte fixe data-t = la traduction anglaise de la page (dictionnaire du script d'avant affichage)
  const he = await page('/en/'), hf = PAGES['index.html'];
  const Edico = JSON.parse(/var E=(\{.*?\});document\.documentElement\.lang='en';/s.exec(hf)[1]);
  const ent = (s) => s.replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"');
  const fixes = [...horsScripts(he).matchAll(/<[a-z0-9]+\b[^>]*?\bdata-t="([^"]+)"[^>]*>([^<]*)</g)];
  assert.ok(fixes.length >= 70);
  let vus = 0;
  for (const [, k, t] of fixes) if (k in Edico) { assert.equal(ent(t), Edico[k], k); vus++; }
  assert.ok(vus >= 70);
  assert.ok(horsScripts(he).includes('href="/en/methode"') && horsScripts(he).includes('href="/en/methode#fiables"') && horsScripts(he).includes('href="/en/apropos"'));
  assert.ok(he.includes('<link rel="manifest" href="/manifest.webmanifest?v=860">') && hf.includes('<link rel="manifest" href="manifest.webmanifest?v=860">'));   // une seule appli installée
  assert.ok(hf.includes("navigator.serviceWorker.register(CHEMIN_EN ? '/sw.js' : 'sw.js')"));                      // un seul service worker
  // basket et foot : le bloc lisible sans script en anglais, visible (la règle qui cachait le français est retirée)
  const b = await page('/en/basket');
  assert.ok(b.includes('<div id="seo"><h1>NBA, EuroLeague and EuroCup basketball predictions by algorithm</h1>') && !b.includes('Questions fréquentes'));
  assert.ok(!b.includes('html[lang="en"] #seo{display:none}') && b.includes('href="/en/basket/matchs"') && b.includes('href="/en/#plus"'));
  assert.ok(PAGES['basket.html'].includes('html[lang="en"] #seo{display:none}'));          // la page française n'a pas changé de règle
  const f = await page('/en/foot');
  assert.ok(f.includes('<div id="seo"><h1>Football predictions by algorithm</h1>') && f.includes('href="/en/foot/bilan"') && !f.includes('Le bilan public de l'));
  // ping, badminton : titre, sous-titre et liens du pied
  const tt = await page('/en/tennis-de-table'), bad = await page('/en/badminton');
  assert.ok(tt.includes('<h1 id="titre">The <b>table tennis</b> algorithm</h1>') && tt.includes('<p class="sous" id="sous">Win % and most likely game score'));
  assert.ok(bad.includes('<h1 id="titre">The <b>badminton</b> algorithm</h1>') && bad.includes('<a href="/en/badminton/matchs">Finished matches</a>'));
  assert.ok(tt.includes('<a class="btn" href="/en/" id="l-tennis">Tennis</a>') && bad.includes('href="/en/tennis-de-table" id="l-tt"'));
  // notre projet, tops, joueurs et l'algo, recherche
  assert.ok((await page('/en/apropos')).includes('<h2 id="bref-h">Game Set Algo at a glance</h2>'));
  assert.ok((await page('/en/top')).includes('<h1 id="titre">🏆 Season leaders</h1>'));
  assert.ok((await page('/en/joueurs-algo')).includes('<h1 id="titre">🔮 Players and the algo</h1>'));
  assert.ok((await page('/en/recherche')).includes('<h1 id="titre">Find a player</h1>'));
  // HEAD : en-têtes seulement
  const h = await ouvrir(M, '/en/basket', {}, 'HEAD');
  assert.equal(h.status, 200); assert.equal(await h.text(), '');
});

test('1112 : fichiers lus en chemin relatif sous /en/ — la même route qu\'à la racine (aucun accès ne dépend de l\'adresse)', async () => {
  const M = monde();
  for (const p of ['/site.json', '/polices/barlow-400.woff2']) {
    const a = await worker.fetch(new Request(SITE + p), M.env, { waitUntil() {} });
    const b = await worker.fetch(new Request(SITE + '/en' + p), M.env, { waitUntil() {} });
    assert.equal(b.status, a.status, p);
    assert.equal(await b.text(), await a.text(), p);
    assert.equal(b.headers.get('X-Acces'), a.headers.get('X-Acces'), p);
  }
  const r = await worker.fetch(new Request(SITE + '/en/site.json'), M.env, { waitUntil() {} });
  assert.equal(r.headers.get('X-Acces'), 'libre'); assert.equal(await r.text(), '{"version":"libre"}');   // jamais la version complète sans accès
  assert.equal(W.fichierSousEn('/en/partage/match/x.png'), null);         // les images de partage anglaises restent à part
  assert.equal(W.fichierSousEn('/en/methode.html'), null);
  assert.equal(W.fichierSousEn('/en/app-0123456789ab.js'), '/app-0123456789ab.js');
  assert.equal(W.fichierSousEn('/en/basket'), null);
});

// ------------------------------------------------------------------------------------------------ plan, robots, llms
test('1112 : plan de secours avec les adresses anglaises, aucune page du plan en noindex ; robots.txt et llms.txt', async () => {
  const M = monde();
  const plan = W.sitemapXml('2026-12-22');
  const adresses = [...plan.matchAll(/<loc>https:\/\/gamesetalgo\.com([^<]*)<\/loc>/g)].map((m) => m[1]);
  for (const a of ['/en/', '/en/methode', '/en/apropos', '/en/tennis-de-table', '/en/badminton', '/', '/methode.html']) assert.ok(adresses.includes(a), a);
  assert.ok(!adresses.includes('/en/recherche') && !adresses.includes('/recherche'));
  for (const a of adresses) {
    const r = await ouvrir(M, a);
    assert.equal(r.status, 200, a);
    const h = await r.text();
    assert.ok(!/<meta name="robots" content="[^"]*noindex/i.test(h) && !(r.headers.get('X-Robots-Tag') || '').includes('noindex'), a);
    assert.equal(canonical(h), SITE + a, a);                                // chaque adresse du plan est sa propre canonique
  }
  // le plan servi sans plan publié au coffre
  const s = await ouvrir(M, '/sitemap.xml', { Accept: 'application/xml' });
  assert.equal(s.status, 200); assert.ok((await s.text()).includes('<loc>https://gamesetalgo.com/en/</loc>'));
  // robots.txt : rien ne ferme /en/ ; llms.txt : les adresses anglaises propres, plus aucun ?lang=en
  const rb = W.robotsTxt(true);
  assert.ok(!/Disallow: \/en/.test(rb) && rb.includes('Allow: /'));
  for (const a of ['/en/', '/en/methode', '/en/apropos', '/en/basket', '/en/foot', '/en/tennis-de-table', '/en/badminton'])
    assert.ok(W.LLMS_TXT.includes(`(https://gamesetalgo.com${a})`), a);
  assert.ok(!W.LLMS_TXT.includes('lang=en'));
});

// ------------------------------------------------------------------------------------------------ entonnoir 1108
test('1112 : un lien ?lang=en&source=x&p=… est compté UNE seule fois après la 301 (source et post gardés)', async () => {
  const M = monde();
  const h = { Referer: 'https://t.co/abc', 'Sec-Fetch-Site': 'cross-site' };
  const r1 = await ouvrir(M, '/?lang=en&source=x&p=post-1112', h);
  assert.equal(r1.status, 301);
  assert.equal(r1.headers.get('Location'), '/en/?source=x&p=post-1112');
  assert.equal(r1.headers.get('Set-Cookie'), null);
  assert.equal(jour(M), null);                                              // la 301 ne compte rien
  const r2 = await ouvrir(M, r1.headers.get('Location'), h);                 // le navigateur suit (mêmes en-têtes de provenance)
  assert.equal(r2.status, 200);
  assert.match(r2.headers.get('Set-Cookie') || '', /^gsa_source=x\.post-1112; Path=\/compte;/);
  const j = jour(M);
  assert.deepEqual(j.v, { x: 1 });                                          // une visite, source x
  assert.deepEqual(j.e, { accueil: 1 });                                    // page d'entrée : l'accueil (le préfixe /en ne change rien)
  assert.deepEqual(j.pv, { accueil: 1 });
  assert.deepEqual(j.posts, { 'x:post-1112': 1 });
  // une navigation interne ensuite (sélecteur de langue → la page française) : page vue, aucune nouvelle visite
  await ouvrir(M, '/basket', { Referer: SITE + '/en/', 'Sec-Fetch-Site': 'same-origin' });
  const j2 = jour(M);
  assert.deepEqual(j2.v, { x: 1 }); assert.deepEqual(j2.pv, { accueil: 1, basket: 1 });
  // même règle pour un lien utm_* vers une autre page de l'appli
  const r3 = await ouvrir(M, '/basket?utm_source=telegram&utm_content=canal&lang=en', { Referer: '' });
  assert.equal(r3.headers.get('Location'), '/en/basket?utm_source=telegram&utm_content=canal');
  await ouvrir(M, r3.headers.get('Location'));
  assert.deepEqual(jour(M).v, { x: 1, telegram: 1 });
  assert.deepEqual(jour(M).posts, { 'x:post-1112': 1, 'telegram:canal': 1 });
});

// ------------------------------------------------------------------------------------------------ pages : langue et sélecteur
test('1112 : les pages lisent l\'adresse anglaise et leur sélecteur mène à l\'autre adresse ; règles d\'algo/index.html', () => {
  const I = PAGES['index.html'];
  assert.equal(I.split('href="methode.html"').length - 1, 2);
  assert.ok(!I.includes('capture'));
  assert.ok(I.includes("const CHEMIN_EN = /^\\/en(\\/|$)/.test(location.pathname);") && I.includes("L = (CHEMIN_EN ? 'en' : '') || Q.get('lang')"));
  assert.ok(I.includes("u.pathname = L === 'en' ? '/en/' : '/'; u.searchParams.delete('lang'); location.assign(u.href);"));
  assert.ok(I.includes("var l=(/^\\/en(\\/|$)/.test(location.pathname)?'en':'')||q.get('lang')"));
  for (const [f, fr, en] of [['basket.html', '/basket', '/en/basket'], ['foot.html', '/foot', '/en/foot']]) {
    assert.ok(PAGES[f].includes("l=(/^\\/en\\//.test(location.pathname)?'en':'')||q.get('lang')"), f);
    assert.ok(PAGES[f].includes(`u.pathname = l === 'en' ? '${en}' : '${fr}'`), f);
  }
  for (const [f, fr, en] of [['tennis-de-table.html', '/tennis-de-table', '/en/tennis-de-table'], ['badminton.html', '/badminton', '/en/badminton']]) {
    assert.ok(PAGES[f].includes("lang=(/^\\/en\\//.test(location.pathname)?'en':'')||q||"), f);
    assert.ok(PAGES[f].includes(`u_.pathname=lang==='en'?'${en}':'${fr}'`), f);
  }
  for (const [f, fr, en] of [['top.html', '/top', '/en/top'], ['algo_joueurs.html', '/joueurs-algo', '/en/joueurs-algo'], ['arena.html', '/arena', '/en/arena'], ['recherche.html', '/recherche', '/en/recherche']]) {
    assert.ok(PAGES[f].includes("lang=(/^\\/en\\//.test(location.pathname)?'en':'')||Q.get('lang')"), f);
    assert.ok(PAGES[f].includes(`u_.pathname=lang==='en'?'${en}':'${fr}'`), f);
  }
  for (const f of ['methode.html', 'apropos.html']) assert.ok(PAGES[f].includes("L = (/^\\/en\\//.test(location.pathname) ? 'en' : '') || Q.get('lang')"), f);
  // plus aucun lien « ?lang=en » vers l'accueil ou une page de l'appli dans les pages modifiées (hors liens gardés par 572 et 621)
  for (const f of ['top.html', 'algo_joueurs.html', 'recherche.html', 'methode.html', 'apropos.html']) assert.ok(!PAGES[f].includes("'/?lang=en'") && !PAGES[f].includes('?lang=en#plus'), f);
  // les moteurs voient toujours la version française aux adresses françaises (paquet 1111)
  for (const f of Object.keys(PAGES)) if (f !== 'recherche.html') assert.ok(PAGES[f].includes('bot|crawler|spider|Google-InspectionTool'), f);
});
