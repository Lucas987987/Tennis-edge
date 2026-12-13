// Paquets 949-953 (13/12/2026) : le foot dans le worker — /foot et /foot.json (Plus, compte, libre), pages Google
// /foot/…, /sitemap-foot.xml, et le direct /foot/direct.json (tableau ESPN traduit avec la table des noms au coffre).
// Sans réseau : fetch est remplacé. À lancer avec : node --test workers/algo/test_foot_953.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as W from './worker.js';

const worker = W.default;
function env(objets = {}) {
  return { COFFRE: { get: async (k) => k in objets ? { size: objets[k].length, body: objets[k], text: async () => objets[k], json: async () => JSON.parse(objets[k]) } : null } };
}
const get = (chemin, E) => worker.fetch(new Request('https://gamesetalgo.com' + chemin), E, { waitUntil() {} });

const TABLEAU = { events: [
  { id: '1', date: '2026-12-14T20:00Z', competitions: [{ date: '2026-12-14T20:00Z', status: { type: { state: 'in', shortDetail: "67'" } },
    competitors: [{ homeAway: 'home', score: '2', team: { displayName: 'Paris Saint-Germain' } }, { homeAway: 'away', score: '1', team: { displayName: 'Le Mans' } }] }] },
  { id: '2', date: '2026-12-14T23:30Z', competitions: [{ status: { type: { state: 'pre' } },
    competitors: [{ homeAway: 'home', score: '0', team: { displayName: 'Lyon' } }, { homeAway: 'away', score: '0', team: { displayName: 'Inconnu FC' } }] }] }] };
const NOMS = { F1: { 'Paris Saint-Germain': 'Paris SG', 'Le Mans': 'Le Mans', Lyon: 'Lyon' } };

test('953 : lecture du tableau ESPN, noms traduits, matchs pas commencés ignorés', () => {
  const r = W.lireTableauFoot(TABLEAU, 'F1', NOMS);
  assert.deepEqual(Object.keys(r), ['F1:2026-12-14:Paris SG:Le Mans']);
  assert.deepEqual(r['F1:2026-12-14:Paris SG:Le Mans'], { a: 2, b: 1, etat: 'live', detail: "67'" });
  assert.equal(W.jourLondres('2026-07-14T23:30Z'), '2026-07-15');   // été : Londres = UTC+1
  assert.deepEqual(W.lireTableauFoot(null, 'F1', NOMS), {});
});

test('953 : /foot/direct.json ne lit ESPN que pour un championnat avec un match en cours', async () => {
  const debut = new Date(Date.now() - 3600e3).toISOString().slice(0, 16) + 'Z';
  const libre = JSON.stringify({ matchs: [{ id: 'x', div: 'F1', debut }, { id: 'y', div: 'E0', debut: '2099-01-01T12:00Z' }] });
  const vus = [], fetchAvant = globalThis.fetch;
  globalThis.fetch = async (u) => { vus.push(String(u)); return new Response(JSON.stringify(TABLEAU)); };
  try {
    const r = await get('/foot/direct.json', env({ 'site/algo/foot_libre.json': libre, 'site/algo/foot_noms.json': JSON.stringify(NOMS) }));
    const j = await r.json();
    assert.equal(r.status, 200);
    assert.deepEqual(vus, [`${W.ESPN_FOOT}/fra.1/scoreboard`]);
    assert.equal(j.matchs['F1:2026-12-14:Paris SG:Le Mans'].a, 2);
  } finally { globalThis.fetch = fetchAvant; }
});

test('949-951 : la page, les données et les pages Google du foot', async () => {
  assert.equal(W.PUBLICS['/foot'], 'foot.html');
  assert.equal(W.RESERVES['/foot.json'], 'foot.json');
  assert.equal(W.LIBRES['/foot.json'], 'foot_libre.json');
  assert.equal(W.COMPTES['/foot.json'], 'foot_compte.json');
  for (const ok of ['/foot/ligue-1', '/foot/bilan', '/foot/match/ligue-1-2026-12-14-paris-sg-le-mans', '/foot/equipe/ligue-1-paris-sg']) assert.ok(W.PAGES_FOOT.test(ok), ok);
  for (const ok of ['/en/foot/ligue-1', '/en/foot/equipe/premier-league-arsenal']) assert.ok(W.PAGES_FOOT.test(ok), ok);
  for (const ko of ['/foot/match/ligue-9-2026-12-14-a-b', '/foot/prive', '/foot/direct.json', '/en/foot/equipe/x']) assert.ok(!W.PAGES_FOOT.test(ko), ko);
  const E = env({ 'site/algo/foot/bilan.html': '<!doctype html><title>bilan</title>', 'site/algo/sitemap-foot.xml': '<?xml version="1.0"?><urlset/>' });
  assert.equal((await get('/foot/bilan', E)).status, 200);
  assert.equal((await get('/foot/ligue-1', E)).status, 404);
  assert.equal((await get('/sitemap-foot.xml', E)).status, 200);
  assert.ok(W.robotsTxt(true).includes('Sitemap: https://gamesetalgo.com/sitemap-foot.xml\n'));
});
