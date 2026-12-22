// Paquet 806 (Lucas, 08/12/2026 : « les pages Google NBA, comme l'Europe ») : le worker sert /nba/match/…, /nba/equipe/…,
// /nba/joueur/… et leurs index depuis le coffre R2 (site/algo/nba/…), les mêmes en anglais sous /en/nba/…
// (site/algo/en/nba/…), renvoie /nba et /en/nba vers l'appli du basket filtrée sur la NBA, sert /sitemap-nba.xml et
// l'annonce dans robots.txt. Une page absente (NBA pas encore publiée) répond 404, sans secours hors du coffre.
// Sans réseau. À lancer avec : node --test workers/algo/test_nba_pages_806.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import * as W from './worker.js';

const ICI = path.dirname(fileURLToPath(import.meta.url));
const worker = W.default;

function env(objets = {}) {
  const lus = [];
  return { lus, COFFRE: { get: async (k) => { lus.push(k); return k in objets ? { size: objets[k].length, body: objets[k], text: async () => objets[k], json: async () => JSON.parse(objets[k]) } : null; } } };
}
const HTML = '<!doctype html><html lang="fr"><title>page nba</title></html>';
const EN = '<!doctype html><html lang="en"><title>nba page</title></html>';
const get = (chemin, E, init) => worker.fetch(new Request('https://gamesetalgo.com' + chemin, init), E, { waitUntil() {} });

test('806 : la règle des adresses de la NBA, en français et en anglais', () => {
  for (const ok of ['/nba/match/pelicans-warriors-2026-12-08', '/nba/match/trail-blazers-76ers-2027-01-03', '/nba/match/pelicans-warriors-2026-12-08-401937106',
    '/nba/equipe/los-angeles-lakers', '/nba/equipe/philadelphia-76ers', '/nba/joueur/zion-williamson', '/nba/joueur/stephen-curry-3975',
    '/nba/equipes', '/nba/matchs', '/nba/joueurs']) {
    assert.ok(W.PAGES_NBA.test(ok), ok);
    assert.ok(W.PAGES_NBA.test('/en' + ok), '/en' + ok);
    assert.ok(!W.PAGES_BASKET.test(ok), ok);                                   // les pages de l'Europe restent à part
  }
  for (const ko of ['/nba', '/nba/', '/en/nba', '/en/nba/', '/nba.json', '/nba/match/pelicans-warriors-2026-12-08.html', '/nba/match/',
    '/nba/match/../../prive/nba/pages', '/nba/match/a/b', '/nba/joueur/Zion', '/nba/joueur/', '/nba/pages.json', '/nba/euroleague', '/nba/nba',
    '/fr/nba/matchs', '/en/en/nba/matchs', '/EN/nba/matchs', '/nba/matchs/', '/nba/matchs.html', '/nba/match/x_y', '/nba/equipe/' + 'a'.repeat(81),
    '/basket/nba/matchs', '/nba/prive/x']) assert.ok(!W.PAGES_NBA.test(ko), ko);
});

test('806 : une page NBA est servie depuis le coffre R2, dans sa langue, avec la CSP des pages', async () => {
  globalThis.fetch = async () => { throw new Error('aucun appel sortant attendu'); };
  const E = env({ 'site/algo/nba/match/pelicans-warriors-2026-12-08.html': HTML, 'site/algo/nba/equipe/los-angeles-lakers.html': HTML,
    'site/algo/nba/joueur/zion-williamson.html': HTML, 'site/algo/nba/matchs.html': HTML, 'site/algo/nba/equipes.html': HTML, 'site/algo/nba/joueurs.html': HTML,
    'site/algo/en/nba/match/pelicans-warriors-2026-12-08.html': EN, 'site/algo/en/nba/equipe/los-angeles-lakers.html': EN,
    'site/algo/en/nba/joueur/zion-williamson.html': EN, 'site/algo/en/nba/matchs.html': EN, 'site/algo/en/nba/equipes.html': EN, 'site/algo/en/nba/joueurs.html': EN });
  for (const p of ['/nba/match/pelicans-warriors-2026-12-08', '/nba/equipe/los-angeles-lakers', '/nba/joueur/zion-williamson', '/nba/matchs', '/nba/equipes', '/nba/joueurs']) {
    for (const [pre, corps] of [['', HTML], ['/en', EN]]) {
      const r = await get(pre + p, E);
      assert.equal(r.status, 200, pre + p);
      assert.equal(r.headers.get('Content-Type'), 'text/html; charset=utf-8');
      assert.match(r.headers.get('Content-Security-Policy'), /default-src 'self'/);
      assert.equal(r.headers.get('X-Content-Type-Options'), 'nosniff');
      assert.match(r.headers.get('Cache-Control'), /^public, max-age=\d+$/);
      assert.equal(r.headers.get('X-Robots-Tag'), null);                       // indexable sur l'adresse officielle
      assert.equal(await r.text(), corps);
      assert.ok(E.lus.includes('site/algo' + pre + p + '.html'), pre + p);
    }
  }
  const h = await get('/en/nba/joueur/zion-williamson', E, { method: 'HEAD' });
  assert.equal(h.status, 200); assert.equal(await h.text(), '');
});

test('806 : NBA pas encore publiée ou page inconnue → 404 propre, sans secours hors du coffre', async () => {
  let appels = 0;
  globalThis.fetch = async () => { appels++; return new Response('x', { status: 200 }); };
  const vide = env();
  for (const p of ['/nba/matchs', '/nba/equipes', '/nba/joueurs', '/nba/match/pelicans-warriors-2026-12-08', '/nba/equipe/los-angeles-lakers',
    '/nba/joueur/zion-williamson', '/en/nba/matchs', '/en/nba/joueur/zion-williamson']) {
    const r = await get(p, vide);
    assert.equal(r.status, 404, p);
    assert.equal(r.headers.get('X-Content-Type-Options'), 'nosniff');
  }
  const E = env({ 'site/algo/nba/joueur/zion-williamson.html': HTML });        // la page française seule ne sert pas l'anglaise
  assert.equal((await get('/en/nba/joueur/zion-williamson', E)).status, 404);
  for (const p of ['/nba/joueur/inconnu', '/nba/match/Pelicans_Warriors', '/nba/', '/nba/pages.json', '/nba/match/a/b']) assert.equal((await get(p, E)).status, 404, p);
  assert.ok(!E.lus.some(k => k.startsWith('prive/')));                         // jamais le coffre privé
  assert.equal(appels, 0);                                                     // ces pages ne sont jamais dans le dépôt
  const t = await worker.fetch(new Request('https://algo.tennis-edge.workers.dev/nba/joueur/zion-williamson'), E, { waitUntil() {} });
  assert.equal(t.headers.get('X-Robots-Tag'), 'noindex, nofollow');            // adresse technique : jamais indexée
});

test('806 : /nba et /en/nba mènent à l\'appli du basket, filtre NBA présélectionné (302)', async () => {
  let appels = 0;
  globalThis.fetch = async () => { appels++; return new Response('x', { status: 200 }); };
  const E = env();
  for (const [p, vers] of [['/nba', '/basket?comp=N'], ['/en/nba', '/basket?lang=en&comp=N']]) {
    const r = await get(p, E);
    assert.equal(r.status, 302, p);
    assert.equal(r.headers.get('Location'), vers);
    assert.equal(await r.text(), '');
  }
  assert.equal(appels, 0);
  assert.deepEqual(E.lus, []);                                                 // rien n'est lu au coffre pour une redirection
  const b = await get('/basket?lang=en', E);                                   // 1112 : COMPORTEMENT VOULU CHANGÉ — l'appli anglaise à son adresse propre
  assert.equal(b.status, 301); assert.equal(b.headers.get('Location'), '/en/basket');
});

test('806 : robots.txt annonce le plan de la NBA ; /sitemap-nba.xml vient du coffre', async () => {
  const E = env({ 'site/algo/sitemap-nba.xml': '<?xml version="1.0"?><urlset><!-- nba --></urlset>', 'site/algo/sitemap-basket.xml': '<?xml version="1.0"?><urlset><!-- europe --></urlset>' });
  const t = await (await get('/robots.txt', E)).text();
  for (const s of ['sitemap.xml', 'sitemap-tt.xml', 'sitemap-bad.xml', 'sitemap-basket.xml', 'sitemap-nba.xml']) assert.ok(t.includes(`Sitemap: https://gamesetalgo.com/${s}\n`), s);
  assert.ok(!/Disallow: \/nba/.test(t));
  assert.equal(W.robotsTxt(false), 'User-agent: *\nDisallow: /\n');
  const r = await get('/sitemap-nba.xml', E);
  assert.equal(r.status, 200);
  assert.equal(r.headers.get('Content-Type'), 'application/xml; charset=utf-8');
  assert.match(await r.text(), /<!-- nba -->/);
  assert.match(await (await get('/sitemap-basket.xml', E)).text(), /<!-- europe -->/);   // chacun son plan
  assert.equal((await get('/sitemap-nba.xml', env())).status, 404);            // pas encore publié : 404, robots.txt reste valide
});

test('806 : la page /basket, ses données et les pages de l\'Europe restent servies comme avant', async () => {
  globalThis.fetch = async () => new Response('x', { status: 404 });
  const E = env({ 'site/algo/basket.html': '<html>basket</html>', 'site/algo/basket_libre.json': '{"acces":"libre"}',
    'site/algo/basket/match/e2026-17.html': HTML, 'site/algo/nba_libre.json': '{"acces":"libre","nba":1}' });
  const r = await get('/basket?comp=N', E);
  assert.equal(r.status, 200);
  assert.equal(await r.text(), '<html>basket</html>');
  assert.equal((await (await get('/basket.json', E)).json()).acces, 'libre');
  assert.equal((await get('/basket/match/e2026-17', E)).status, 200);
  assert.equal((await (await get('/nba.json', E)).json()).nba, 1);             // /nba.json (802) n'est pas pris pour une page
});

test('806 : /basket?comp=N présélectionne le filtre NBA seulement si la NBA est dans les données', () => {
  const h = fs.readFileSync(path.join(ICI, '..', '..', 'algo', 'basket.html'), 'utf8');
  const debut = h.indexOf('let COMP_URL'), fin = h.indexOf('\n}', h.indexOf('function filtreURL()')) + 2;
  assert.ok(debut > 0 && fin > debut);
  const essai = (search, D) => {
    const E = { comp: '' };
    new Function('location', 'D', 'E', h.slice(debut, fin) + '\nfiltreURL(); filtreURL();')({ search }, D, E);
    return E.comp;
  };
  const europe = { matchs: [{ comp: 'E' }, { comp: 'U' }] }, avecNBA = { matchs: [{ comp: 'E' }, { comp: 'N' }] };
  assert.equal(essai('?comp=N', avecNBA), 'N');
  assert.equal(essai('?lang=en&comp=N', avecNBA), 'N');
  assert.equal(essai('?comp=N', europe), '');                                  // NBA absente : paramètre ignoré
  assert.equal(essai('?comp=N', null), '');
  assert.equal(essai('?comp=N', {}), '');
  assert.equal(essai('', avecNBA), '');                                        // sans paramètre : rien ne change
  assert.equal(essai('?comp=X', avecNBA), '');
  assert.equal(essai('?comp=n', avecNBA), '');
  // une seule fois : après la présélection, le visiteur reste libre de changer de filtre
  const E = { comp: '' };
  const f = new Function('location', 'D', 'E', h.slice(debut, fin) + '\nfiltreURL(); E.comp = "E"; filtreURL(); return E.comp;');
  assert.equal(f({ search: '?comp=N' }, avecNBA, E), 'E');
});
