// Paquet 863 — la case « Que te manque-t-il de TennisExplorer ? » : rangée dans le coffre privé, limitée, jamais d'IP.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { RETOURS_R2, RETOUR_PAR_VISITEUR, nettoyer } from './retours.js';

function r2() {
  const m = new Map();
  return { m, get: async (k) => (m.has(k) ? { etag: 'e' + m.get(k).length, json: async () => JSON.parse(m.get(k)) } : null),
    put: async (k, x, o) => { if (o && o.onlyIf && m.has(k) && o.onlyIf.etagMatches !== 'e' + m.get(k).length) return null; m.set(k, String(x)); return { key: k }; } };
}
const post = (hote, corps, ip = '203.0.113.7') => new Request(`https://${hote}/retour`, { method: 'POST',
  headers: { 'Content-Type': 'application/json', 'CF-Connecting-IP': ip }, body: JSON.stringify(corps) });

test('863 : un retour est gardé (sans IP), le piège et les autres adresses ne gardent rien', async () => {
  const C = r2(), env = { COFFRE: C };
  let tg = 0;
  globalThis.fetch = async () => { tg++; return new Response('{}'); };
  const r = await worker.fetch(post('gamesetalgo.com', { t: '  Les tableaux ITF complets  ', l: 'en' }), env);
  assert.equal(r.status, 200);
  assert.deepEqual(await r.json(), { ok: true });
  const k = RETOURS_R2(new Date().toISOString().slice(0, 10));
  const L = JSON.parse(C.m.get(k));
  assert.equal(L.length, 1);
  assert.equal(L[0].t, 'Les tableaux ITF complets');
  assert.equal(L[0].l, 'en');
  assert.ok(!JSON.stringify(L).includes('203.0.113.7') && /^[0-9a-f]{12}$/.test(L[0].v));
  assert.equal(tg, 0);                                    // sans TELEGRAM_TOKEN : pas d'envoi
  assert.equal((await worker.fetch(post('gamesetalgo.com', { t: 'spam', site: 'x' }), env)).status, 200);
  assert.equal((await worker.fetch(post('algo.tennis-edge.workers.dev', { t: 'bonjour' }), env)).status, 403);
  assert.equal((await worker.fetch(post('gamesetalgo.com', { t: 'a' }), env)).status, 400);
  assert.equal((await worker.fetch(new Request('https://gamesetalgo.com/retour'), env)).status, 405);
  assert.equal(JSON.parse(C.m.get(k)).length, 1);
});

test('863 : au plus RETOUR_PAR_VISITEUR messages par visiteur et par jour ; Telegram reçoit le texte', async () => {
  const C = r2(), env = { COFFRE: C, TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1' };
  const envoyes = [];
  globalThis.fetch = async (u, o) => { envoyes.push(JSON.parse(o.body).text); return new Response('{}'); };
  for (let i = 0; i < RETOUR_PAR_VISITEUR; i++)
    assert.equal((await worker.fetch(post('gamesetalgo.com', { t: `idée ${i}` }), env)).status, 200);
  assert.equal((await worker.fetch(post('gamesetalgo.com', { t: 'encore' }), env)).status, 429);
  assert.equal((await worker.fetch(post('gamesetalgo.com', { t: 'autre visiteur' }, '198.51.100.1'), env)).status, 200);
  assert.equal(envoyes.length, RETOUR_PAR_VISITEUR + 1);
  assert.ok(envoyes[0].includes('TennisExplorer') && envoyes[0].includes('idée 0'));
  assert.equal(nettoyer('a\u0000b'.padEnd(900, 'x')).length, 600);
});
