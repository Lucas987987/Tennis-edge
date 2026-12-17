// Paquet 1065 (17/12/2026, Lucas : « retirer de Google les pages trop minces, en les laissant accessibles sur le site »).
// Les pages ITF d'un tournoi et d'un jour (scripts/seo_qualite.py, règle R3) restent servies telles quelles, avec
// l'en-tête « X-Robots-Tag: noindex, follow » ; /itf, /resultats-itf et les autres pages ne le reçoivent pas ; les plans
// du site sont servis tels que les générateurs les écrivent (déjà sans les pages retirées).
import test from 'node:test';
import assert from 'node:assert/strict';
import worker, { RETIREES_GOOGLE, PAGES_SEO } from './worker.js';

const PAGE = '<!doctype html><html><head><meta name="robots" content="noindex, follow"></head><body>ITF M15 Test</body></html>';
const lus = [];
const env = { COFFRE: { get: async (k) => { lus.push(k); return k.endsWith('.xml') || k.endsWith('.html') ? { size: PAGE.length, body: new Response(k.endsWith('.xml') ? '<urlset></urlset>' : PAGE).body } : null; } } };
globalThis.fetch = async () => new Response('x', { status: 404 });
const ctx = { waitUntil() {} };
const get = (u) => worker.fetch(new Request(u, { headers: { Accept: 'text/html' } }), env, ctx);

test('1065 : les pages ITF d\'un tournoi et d\'un jour — servies, avec X-Robots-Tag noindex, follow', async () => {
  for (const c of ['/itf/tournoi/m15-testville-2026', '/en/itf/tournoi/w35-villefemme-2026', '/itf/jour/2026-12-16', '/en/itf/jour/2026-12-17']) {
    assert.ok(PAGES_SEO.test(c) && RETIREES_GOOGLE.test(c), c);
    const r = await get('https://gamesetalgo.com' + c);
    assert.equal(r.status, 200, c);
    assert.equal(r.headers.get('X-Robots-Tag'), 'noindex, follow', c);
    assert.ok((await r.text()).includes('ITF M15 Test'), c);                       // le visiteur voit la page, inchangée
  }
});

test('1065 : rien ne change pour /itf, /resultats-itf et les pages gardées', async () => {
  for (const c of ['/itf', '/en/itf', '/resultats-itf', '/en/resultats-itf', '/match/2026-12-16_aa_bb', '/joueur/jannik-sinner',
    '/face-a-face/carlos-alcaraz-vs-jannik-sinner', '/tournoi/atp-finals-2026', '/tennis-predictions-today']) {
    assert.ok(!RETIREES_GOOGLE.test(c), c);
    const r = await get('https://gamesetalgo.com' + c);
    assert.equal(r.status, 200, c);
    assert.equal(r.headers.get('X-Robots-Tag'), null, c);
  }
  for (const c of ['/itfx/tournoi/a', '/itf/tournois', '/en/itf', '/fr/itf/jour/2026-12-16']) assert.ok(!RETIREES_GOOGLE.test(c), c);
});

test('1065 : l\'adresse technique reste « noindex, nofollow » ; les plans du site sont servis depuis le coffre', async () => {
  const r = await worker.fetch(new Request('https://algo.tennis-edge.workers.dev/itf/jour/2026-12-16'), env, ctx);
  assert.equal(r.headers.get('X-Robots-Tag'), 'noindex, nofollow');
  for (const p of ['/sitemap.xml', '/sitemap-tt.xml', '/sitemap-bad.xml', '/sitemap-basket.xml', '/sitemap-nba.xml', '/sitemap-foot.xml']) {
    lus.length = 0;
    const s = await worker.fetch(new Request('https://gamesetalgo.com' + p), env, ctx);
    assert.equal(s.status, 200, p);
    assert.deepEqual(lus, ['site/algo' + p], p);
    assert.equal(s.headers.get('X-Robots-Tag'), null, p);
  }
});
