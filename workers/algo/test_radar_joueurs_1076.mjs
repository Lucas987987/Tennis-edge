// 1076 (18/12/2026, Lucas : « une rubrique, privée pour le moment ») — la rubrique 🎯 Radar joueurs : page privée du
// coffre servie par le worker sous /lab/radar_joueurs.html avec la clé privée seulement (un non-admin est refusé),
// jamais sur gamesetalgo.com, et la carte qui l'ouvre dans /compte/admin.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker, { radarJoueurs, RADAR_JOUEURS, RADAR_JOUEURS_CLE } from './worker.js';
import { pageAdmin } from './comptes.js';

const CLE = 'k'.repeat(40);
const PAGE = '<!doctype html><html><body><h1>🎯 Radar joueurs</h1><p>Marco Essai</p></body></html>';
function monde(avec = true) {
  const m = new Map();
  if (avec) m.set(RADAR_JOUEURS_CLE, PAGE);
  const C = { m, get: async (k) => (m.has(k) ? { body: m.get(k), size: m.get(k).length, etag: 'e', text: async () => m.get(k) } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; }, delete: async (k) => { m.delete(k); },
    list: async () => ({ objects: [], truncated: false }) };
  return { CLE_PRIVEE: CLE, COFFRE: C };
}
const DEV = 'https://algo.tennis-edge.workers.dev', SITE = 'https://gamesetalgo.com';
const U = DEV + '/lab/radar_joueurs.html';

test('1076 : la route et la clé du coffre', () => {
  assert.equal(RADAR_JOUEURS, '/lab/radar_joueurs.html');
  assert.equal(RADAR_JOUEURS_CLE, 'prive/site/Tennis_Edge_Lab/radar_joueurs.html');
});

test('1076 : un non-admin est refusé (sans clé, mauvaise clé, faux cookie), rien ne fuit', async () => {
  const env = monde();
  for (const h of [{}, { 'X-Cle': 'mauvaise-cle-mauvaise-cle-mauvaise' }, { Cookie: 'te_acces=faux; session=abonne' }]) {
    const r = await worker.fetch(new Request(U, { headers: { ...h, Accept: 'text/html' } }), env);
    assert.equal(r.status, 303);
    assert.equal(r.headers.get('Location'), '/connexion?suite=' + encodeURIComponent('/lab/radar_joueurs.html'));
    const r2 = await radarJoueurs(new Request(U, { headers: h }), env, new URL(U));
    assert.equal(r2.status, 401);
    assert.ok(!(await r2.text()).includes('Marco'));
  }
  // jamais sur gamesetalgo.com, même avec la clé
  const r3 = await worker.fetch(new Request(SITE + '/lab/radar_joueurs.html', { headers: { 'X-Cle': CLE } }), env);
  assert.equal(r3.status, 404);
  assert.ok(!(await r3.text()).includes('Marco'));
});

test('1076 : avec la clé privée → la page du coffre, jamais en cache, sans script', async () => {
  const env = monde();
  const r = await worker.fetch(new Request(U, { headers: { 'X-Cle': CLE } }), env);
  assert.equal(r.status, 200);
  assert.equal(await r.text(), PAGE);
  assert.equal(r.headers.get('Cache-Control'), 'private, no-store');
  assert.match(r.headers.get('X-Robots-Tag'), /noindex/);
  assert.ok(!/script-src/.test(r.headers.get('Content-Security-Policy')));
  const p = await radarJoueurs(new Request(U, { method: 'POST', headers: { 'X-Cle': CLE } }), env, new URL(U));
  assert.equal(p.status, 405);
  const vide = await radarJoueurs(new Request(U, { headers: { 'X-Cle': CLE } }), monde(false), new URL(U));
  assert.equal(vide.status, 200);
  assert.match(await vide.text(), /Pas encore de page/);
});

test('1076 : la carte 🎯 Radar joueurs de /compte/admin ouvre la page privée', () => {
  const h = pageAdmin();
  const i = h.indexOf('id="rdj"');
  assert.ok(i > 0);
  const carte = h.slice(i, h.indexOf('</div>', i));
  assert.match(carte, /🎯 Radar joueurs/);
  assert.match(carte, /href="\/lab\/radar_joueurs\.html"/);
  assert.match(carte, /Rien n’est conclu avant 30 cas/);
  assert.ok(!/\bvalue\b/i.test(carte));
});
