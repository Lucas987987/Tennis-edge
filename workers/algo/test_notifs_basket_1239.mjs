// 1239 : basket — alertes « début » et « résultat final » des équipes suivies (cron horaire), comme le foot (961).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import * as N from './notifs.js';

const M = [
  { id: 'E2026_150', comp: 'E', debut: '2026-12-30T19:45:00Z', statut: 'a_venir', dom: { code: 'PAR', nom: 'PARIS BASKETBALL', usuel: 'Paris' }, ext: { code: 'RED', nom: 'CRVENA ZVEZDA', usuel: 'Crvena Zvezda' } },
  { id: 'N2026_401', comp: 'N', debut: '2026-12-30T00:30:00Z', statut: 'a_venir', dom: { code: 'BOS', nom: 'Boston Celtics' }, ext: { code: 'NYK', nom: 'New York Knicks' } },
  { id: 'U2026_77', comp: 'U', debut: '2026-12-29T18:00:00Z', statut: 'termine', pd: 88, pe: 80, score_dom: 90, score_ext: 79, dom: { code: 'BOU', nom: 'Bourg' }, ext: { code: 'TUR', nom: 'Turk Telekom' } },
];
function coffre(docs = {}) {
  const m = new Map(Object.entries(docs).map(([k, v]) => [k, JSON.stringify(v)]));
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k), body: m.get(k), etag: 'e' } : null), put: async (k, v) => { m.set(k, String(v)); return { key: k }; } };
}
async function telephone(n) {
  const p = await crypto.subtle.generateKey({ name: 'ECDH', namedCurve: 'P-256' }, true, ['deriveBits']);
  return { e: `https://fcm.googleapis.com/fcm/send/tel${n}`, k: N.b64u(new Uint8Array(await crypto.subtle.exportKey('raw', p.publicKey))), s: N.b64u(crypto.getRandomValues(new Uint8Array(16))) };
}

test('1239 : événements — début dans la fenêtre, fin = score réel (pd, pe), jamais le score attendu ; NBA fini au direct ; Europe jamais devinée', () => {
  const t = Date.parse('2026-12-30T19:30:00Z');
  let ev = N.evenementsBasketMatchs(M, null, {}, t);
  assert.deepEqual(ev.debut.map((m) => m.id), ['E2026_150']);
  assert.deepEqual(ev.fin, [[M[2], [88, 80]]]);                                   // pd / pe, pas score_dom / score_ext
  // NBA : fini au direct (live false) → résultat ; l'Europe avec un en-tête « pas en direct » n'est pas déclarée finie
  const t2 = Date.parse('2026-12-30T03:00:00Z');
  ev = N.evenementsBasketMatchs(M, { N2026_401: { a: 110, b: 104, live: false }, E2026_150: { a: 70, b: 60, live: false } }, {}, t2);
  assert.deepEqual(ev.fin.map(([m, s]) => [m.id, s]), [['U2026_77', [88, 80]], ['N2026_401', [110, 104]]]);
  ev = N.evenementsBasketMatchs(M, { N2026_401: { a: 50, b: 44, live: true } }, {}, t2);
  assert.deepEqual(ev.fin.map(([m]) => m.id), ['U2026_77']);
  // déjà fait : rien ; doublon : une fois
  ev = N.evenementsBasketMatchs([M[0], M[0]], null, { faits: { 'd|E2026_150': t } }, t);
  assert.deepEqual([ev.debut.length, ev.fin.length], [0, 0]);
  // lignes : seulement les équipes suivies, aucun %
  const L = N.lignesBasketMatchs('debut', [M[0]], new Set(['bk:eq:E:RED']), 'fr', t);
  assert.deepEqual(L, ['Paris – Crvena Zvezda : début à 20 h 45']);
  assert.deepEqual(N.lignesBasketMatchs('fin', [[M[2], [88, 80]]], new Set(['bk:eq:U:BOU']), 'en', t), ['Bourg 88-80 Turk Telekom']);
  assert.deepEqual(N.lignesBasketMatchs('debut', [M[0]], new Set(['bk:eq:E:XXX', 'bk:j:1']), 'fr', t), []);
  assert.ok(!/%|cote|value/i.test(JSON.stringify(N.TXT_BK_M.fr) + N.lignesBasketMatchs('fin', [[M[2], [88, 80]]], new Set(['bk:eq:U:BOU']), 'fr', t)));
});

test('1239 : notifsBasketMatchs — compte confirmé servi, état écrit avant l\'envoi, jamais deux fois, branché au cron horaire', async () => {
  const tA = await telephone('A'), tB = await telephone('B');
  const C = coffre({
    [N.BASKET_R2[0]]: { matchs: M.filter((m) => m.comp !== 'N') }, [N.BASKET_R2[1]]: { matchs: M.filter((m) => m.comp === 'N') },
    [N.INDEX_R2]: { v: 1, u: { a: { j: ['bk:eq:E:PAR', 'bk:eq:N:NYK'], m: [], a: [tA], lang: 'fr' }, b: { j: ['bk:eq:E:PAR'], m: [], a: [tB], lang: 'fr' } } },
    'comptes/u/a.json': { id: 'a', email: 'a@exemple.fr', verifie: true, acces: { formule: null, jusqu_au: null }, push: [tA] },
    'comptes/u/b.json': { id: 'b', email: 'b@exemple.fr', verifie: false, acces: { formule: null, jusqu_au: null }, push: [tB] },
  });
  const env = { COFFRE: C, CLE_PRIVEE: 'k'.repeat(40) }, envois = [], vraiFetch = globalThis.fetch;
  globalThis.fetch = async (u) => { envois.push(String(u)); return new Response('', { status: 201 }); };
  try {
    let lectures = 0;
    const direct = async () => { lectures++; return { N2026_401: { a: 101, b: 99, live: false } }; };
    const t = Date.parse('2026-12-30T19:30:00Z');
    let r = await N.notifsBasketMatchs(env, direct, t);                           // début de Paris – Zvezda (+ résultat Bourg, personne ne suit)
    assert.deepEqual([r.envoyes, envois.length, lectures], [1, 1, 0]);             // NBA pas en cours : direct pas lu ; b non confirmé : rien
    assert.equal(envois[0], tA.e);
    assert.equal((await N.notifsBasketMatchs(env, direct, t + 60e3)).calme, true);
    const t2 = Date.parse('2026-12-30T03:00:00Z') + 86400e3 * 0;
    r = await N.notifsBasketMatchs(env, direct, Date.parse('2026-12-30T02:40:00Z'));   // la NBA finie au direct
    assert.deepEqual([r.envoyes, lectures], [1, 1]);
    const etat = JSON.parse(C.m.get(N.ETAT_BK_MATCHS_R2));
    assert.ok(etat.faits['d|E2026_150'] && etat.faits['f|N2026_401'] && etat.faits['f|U2026_77']);
    assert.equal((await N.notifsBasketMatchs({ COFFRE: coffre() }, null, t)).rien, true);
    void t2;
  } finally { globalThis.fetch = vraiFetch; }
  const w = fs.readFileSync(new URL('./worker.js', import.meta.url), 'utf8');
  assert.ok(w.includes('notifsBasketMatchs(env, async () => ((await (await basketDirect(env)).json()) || {}).matchs).catch(() => null)'));
});
