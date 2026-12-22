// Paquet 766 (Lucas, 08/12/2026 : « des pages Google pour chaque match, chaque équipe (et joueur) du basket ») : le
// worker sert /basket/match/…, /basket/equipe/…, /basket/joueur/… et leurs index depuis le coffre R2 (site/algo/basket/…),
// annonce /sitemap-basket.xml dans robots.txt, et laisse /basket et /basket.json comme avant.
// Les ajouts du worker sont livrés en patch (PATCHS_766/worker.js.diff) : s'il n'est pas encore appliqué, ce test
// l'applique sur une copie temporaire. À lancer avec : node --test workers/algo/test_basket_pages_766.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ICI = path.dirname(fileURLToPath(import.meta.url));
const RACINE = path.resolve(ICI, '..', '..');
const PATCH = path.join(RACINE, 'PATCHS_766', 'worker.js.diff');

async function charger() {
  if (fs.readFileSync(path.join(ICI, 'worker.js'), 'utf8').includes('export const PAGES_BASKET')) return import('./worker.js');
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'worker766-'));
  const dest = path.join(tmp, 'workers', 'algo');
  fs.mkdirSync(dest, { recursive: true });
  for (const f of fs.readdirSync(ICI)) if (f.endsWith('.js')) fs.copyFileSync(path.join(ICI, f), path.join(dest, f));
  execFileSync('patch', ['-p1', '-s', '-i', PATCH], { cwd: tmp });
  process.on('exit', () => fs.rmSync(tmp, { recursive: true, force: true }));
  return import(pathToFileURL(path.join(dest, 'worker.js')).href);
}
const W = await charger();
const worker = W.default;

function env(objets = {}) {
  const lus = [];
  return { lus, COFFRE: { get: async (k) => { lus.push(k); return k in objets ? { size: objets[k].length, body: objets[k], text: async () => objets[k], json: async () => JSON.parse(objets[k]) } : null; } } };
}
const HTML = '<!doctype html><html lang="fr"><title>page</title></html>';
const get = (chemin, E, init) => worker.fetch(new Request('https://gamesetalgo.com' + chemin, init), E, { waitUntil() {} });

test('766 : la règle des adresses du basket', () => {
  for (const ok of ['/basket/match/e2026-17', '/basket/match/u2026-128', '/basket/equipe/euroleague-real-madrid',
    '/basket/equipe/eurocup-cosea-jl-bourg-en-bresse', '/basket/joueur/nando-de-colo', '/basket/joueur/gary-browne-p009911',
    '/basket/equipes', '/basket/matchs', '/basket/joueurs', '/basket/euroleague', '/basket/eurocup']) assert.ok(W.PAGES_BASKET.test(ok), ok);   // 775 : + compétitions
  for (const ko of ['/basket', '/basket/', '/basket.json', '/basket/match/e2026-17.html', '/basket/match/x2026-1', '/basket/match/../../prive/x',
    '/basket/equipe/nba-lakers', '/basket/joueur/', '/basket/joueur/Nando', '/basket/joueur/a/b', '/fr/basket/joueur/nando-de-colo', '/en/en/basket/matchs',
    '/en/basket', '/en/basket/', '/en/basket.json', '/en/basket/match/e2026-17.html', '/en/basket/equipe/nba-lakers', '/en/basket/match/../../prive/x', '/EN/basket/matchs',
    '/basket/pages.json', '/basket/match/e2026-17?x', '/basket/nba', '/basket/euroleague/', '/basket/euroleague.html']) assert.ok(!W.PAGES_BASKET.test(ko), ko);
});

test('766 : une page du basket est servie depuis le coffre R2, avec la CSP des pages', async () => {
  globalThis.fetch = async () => { throw new Error('aucun appel sortant attendu'); };
  const E = env({ 'site/algo/basket/match/e2026-17.html': HTML, 'site/algo/basket/equipe/euroleague-real-madrid.html': HTML,
    'site/algo/basket/joueur/nando-de-colo.html': HTML, 'site/algo/basket/equipes.html': HTML });
  for (const p of ['/basket/match/e2026-17', '/basket/equipe/euroleague-real-madrid', '/basket/joueur/nando-de-colo', '/basket/equipes']) {
    const r = await get(p, E);
    assert.equal(r.status, 200, p);
    assert.equal(r.headers.get('Content-Type'), 'text/html; charset=utf-8');
    assert.match(r.headers.get('Content-Security-Policy'), /default-src 'self'/);
    assert.equal(r.headers.get('X-Content-Type-Options'), 'nosniff');
    assert.match(r.headers.get('Cache-Control'), /^public, max-age=\d+$/);
    assert.equal(r.headers.get('X-Robots-Tag'), null);                       // indexable sur l'adresse officielle
    assert.equal(await r.text(), HTML);
  }
  assert.ok(E.lus.includes('site/algo/basket/match/e2026-17.html'));
  const h = await get('/basket/match/e2026-17', E, { method: 'HEAD' });
  assert.equal(h.status, 200); assert.equal(await h.text(), '');
});

test('766 : page absente → 404, sans secours hors du coffre ; adresse technique jamais indexée', async () => {
  let appels = 0;
  globalThis.fetch = async () => { appels++; return new Response('x', { status: 200 }); };
  const E = env({ 'site/algo/basket/match/e2026-17.html': HTML });
  for (const p of ['/basket/match/e2026-999', '/basket/joueur/inconnu', '/basket/equipe/euroleague-inconnue', '/basket/match/E2026_17']) {
    const r = await get(p, E);
    assert.equal(r.status, 404, p);
  }
  assert.equal(appels, 0);                                                     // ces pages ne sont jamais dans le dépôt
  const t = await worker.fetch(new Request('https://algo.tennis-edge.workers.dev/basket/match/e2026-17'), E, { waitUntil() {} });
  assert.equal(t.status, 200);
  assert.equal(t.headers.get('X-Robots-Tag'), 'noindex, nofollow');
});

test('766 : robots.txt annonce le plan du basket ; /sitemap-basket.xml vient du coffre', async () => {
  const E = env({ 'site/algo/sitemap-basket.xml': '<?xml version="1.0"?><urlset></urlset>' });
  const t = await (await get('/robots.txt', E)).text();
  for (const s of ['sitemap.xml', 'sitemap-tt.xml', 'sitemap-bad.xml', 'sitemap-basket.xml']) assert.ok(t.includes(`Sitemap: https://gamesetalgo.com/${s}\n`), s);
  assert.equal(W.robotsTxt(false), 'User-agent: *\nDisallow: /\n');
  const r = await get('/sitemap-basket.xml', E);
  assert.equal(r.status, 200);
  assert.equal(r.headers.get('Content-Type'), 'application/xml; charset=utf-8');
  assert.match(await r.text(), /<urlset>/);
  assert.equal((await get('/sitemap-basket.xml', env())).status, 404);
});

test('766 : la page /basket et ses données restent servies comme avant', async () => {
  globalThis.fetch = async () => new Response('x', { status: 404 });
  const E = env({ 'site/algo/basket.html': '<html>basket</html>', 'site/algo/basket_libre.json': '{"acces":"libre"}', 'site/algo/basket.json': '{"acces":"plus"}' });
  const r = await get('/basket', E);
  assert.equal(r.status, 200);
  assert.equal(await r.text(), '<html>basket</html>');
  const j = await get('/basket.json', E);
  assert.equal(j.status, 200);
  assert.equal((await j.json()).acces, 'libre');                               // sans compte : la version libre
});

// Paquet 777 (Lucas : « Fais les pages en anglais ») : les mêmes pages sous /en/basket/…, au coffre site/algo/en/basket/…
test('777 : la règle des adresses accepte /en/basket/… (mêmes adresses, mêmes slugs)', () => {
  for (const ok of ['/en/basket/match/e2026-17', '/en/basket/match/u2026-128', '/en/basket/equipe/euroleague-real-madrid',
    '/en/basket/equipe/eurocup-cosea-jl-bourg-en-bresse', '/en/basket/joueur/nando-de-colo', '/en/basket/equipes', '/en/basket/matchs',
    '/en/basket/joueurs', '/en/basket/euroleague', '/en/basket/eurocup']) assert.ok(W.PAGES_BASKET.test(ok), ok);
});

test('777 : une page anglaise du basket est servie depuis le coffre R2 (site/algo/en/basket/…)', async () => {
  globalThis.fetch = async () => { throw new Error('aucun appel sortant attendu'); };
  const EN = '<!doctype html><html lang="en"><title>page</title></html>';
  const E = env({ 'site/algo/en/basket/match/e2026-17.html': EN, 'site/algo/en/basket/equipe/euroleague-real-madrid.html': EN,
    'site/algo/en/basket/joueur/nando-de-colo.html': EN, 'site/algo/en/basket/euroleague.html': EN, 'site/algo/basket/match/e2026-17.html': HTML });
  for (const p of ['/en/basket/match/e2026-17', '/en/basket/equipe/euroleague-real-madrid', '/en/basket/joueur/nando-de-colo', '/en/basket/euroleague']) {
    const r = await get(p, E);
    assert.equal(r.status, 200, p);
    assert.equal(r.headers.get('Content-Type'), 'text/html; charset=utf-8');
    assert.match(r.headers.get('Content-Security-Policy'), /default-src 'self'/);
    assert.equal(r.headers.get('X-Robots-Tag'), null);
    assert.equal(await r.text(), EN);                                          // la page anglaise, pas la française
    assert.ok(E.lus.includes('site/algo' + p + '.html'), p);
  }
  assert.equal(await (await get('/basket/match/e2026-17', E)).text(), HTML);   // le français reste à sa place
  const h = await get('/en/basket/match/e2026-17', E, { method: 'HEAD' });
  assert.equal(h.status, 200); assert.equal(await h.text(), '');
});

test('777 : page anglaise absente → 404 sans secours ; /en/basket → l\'appli en anglais', async () => {
  let appels = 0;
  globalThis.fetch = async () => { appels++; return new Response('x', { status: 200 }); };
  const E = env({ 'site/algo/basket/joueur/nando-de-colo.html': HTML });       // la page française seule ne sert pas l'anglaise
  for (const p of ['/en/basket/joueur/nando-de-colo', '/en/basket/match/e2026-999', '/en/basket/equipe/euroleague-inconnue']) {
    assert.equal((await get(p, E)).status, 404, p);
  }
  assert.equal(appels, 0);
  // 1112 (22/12/2026) : COMPORTEMENT VOULU CHANGÉ — /en/basket est l'adresse anglaise propre de l'appli (servie en
  // anglais, plus redirigée vers /basket?lang=en) ; c'est /basket?lang=en qui redirige vers elle
  const r = await get('/basket?lang=en', E);
  assert.equal(r.status, 301);
  assert.equal(r.headers.get('Location'), '/en/basket');
  assert.equal(appels, 0);
  const E2 = env({ 'site/algo/basket.html': '<html lang="fr"><head><link rel="canonical" href="https://gamesetalgo.com/basket"></head><body></body></html>' });
  const p = await get('/en/basket', E2);
  assert.equal(p.status, 200);
  const t = await p.text();
  assert.ok(t.includes('<html lang="en">') && t.includes('<link rel="canonical" href="https://gamesetalgo.com/en/basket">'));
  assert.equal(appels, 0);
});
