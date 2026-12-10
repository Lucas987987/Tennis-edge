// 29/11/2026 (paquet 561) : la mascotte « Algo » servie par le site (/mascotte/<pose>.svg), depuis R2 puis GitHub Pages.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import worker, { MASCOTTE } from './worker.js';

const coffre = { 'site/algo/mascotte/hero.svg': '<svg xmlns="http://www.w3.org/2000/svg"></svg>' };
const env = { CLE_PRIVEE: 'k'.repeat(40), COFFRE: { get: async (k) => (k in coffre ? { body: coffre[k], size: coffre[k].length } : null) } };
const req = (chemin) => new Request('https://gamesetalgo.com' + chemin, { headers: { Accept: 'image/svg+xml,image/*' } });

test('mascotte : chaque pose est servie en image SVG, sans script possible', async () => {
  globalThis.fetch = async () => new Response('<svg/>', { status: 200 });
  const r = await worker.fetch(req('/mascotte/hero.svg'), env);
  assert.equal(r.status, 200);
  assert.equal(r.headers.get('Content-Type'), 'image/svg+xml');
  assert.match(r.headers.get('Cache-Control'), /max-age=86400/);
  assert.equal(r.headers.get('Content-Security-Policy'), "default-src 'none'; style-src 'unsafe-inline'");
  assert.match(await r.text(), /<svg/);
});

test('mascotte : seuls des noms simples en .svg', async () => {
  for (const c of ['/mascotte/hero.svg', '/mascotte/pingpong.svg', '/mascotte/logo-duo.svg', '/mascotte/logo-basket.svg']) assert.ok(MASCOTTE.test(c), c);   // 847
  for (const c of ['/mascotte/../sw.js', '/mascotte/hero.png', '/mascotte/HERO.svg', '/mascotte/a.svg', '/mascotte/', '/mascotte/x/y.svg',
                   '/mascotte/logo--duo.svg', '/mascotte/logo-duo-x.svg', '/mascotte/-logo.svg'])
    assert.ok(!MASCOTTE.test(c), c);
  globalThis.fetch = async () => new Response('x', { status: 200 });
  assert.equal((await worker.fetch(req('/mascotte/hero.png'), env)).status, 404);
});

test('mascotte : les fichiers du dépôt existent et ne contiennent ni script ni adresse extérieure', () => {
  for (const n of ['hero', 'logo', 'marque', 'icone', 'smash', 'victoire', 'analyse', 'revanche', 'pingpong', 'badminton']) {
    const s = fs.readFileSync(new URL(`../../algo/mascotte/${n}.svg`, import.meta.url), 'utf8');
    assert.ok(s.startsWith('<svg xmlns="http://www.w3.org/2000/svg"'), n);
    assert.ok(!/<script|href=|on[a-z]+=/i.test(s), n);
    assert.equal((s.match(/https?:/g) || []).length, 1, n);   // seulement l'espace de noms SVG
  }
});
