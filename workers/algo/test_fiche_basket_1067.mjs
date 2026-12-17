// Paquet 1067 (17/12/2026, Lucas : « que la fiche joueur basket dépasse celle d'un concurrent ») : la fiche joueur du
// basket (basket/fiche_plus.py → site/algo/nba_fiche.json, basket_fiche.json et leurs versions libres) est servie sous
// /nba_fiche.json et /basket_fiche.json avec le MÊME contrôle d'accès que /nba.json et /basket.json : le complet avec
// l'accès Plus, sinon la version libre (joueurs des seuls matchs ouverts), jamais en cache.
// À lancer avec : node workers/algo/test_fiche_basket_1067.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { publique, RESERVES, LIBRES, COMPTES } from './worker.js';
import { cookieSession } from './comptes.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com';
function env(objets = {}) {
  const m = new Map(Object.entries(objets));
  return { CLE_PRIVEE: CLE, COFFRE: {
    get: async (k) => (m.has(k) ? { size: m.get(k).length, body: m.get(k), etag: 'e0', text: async () => m.get(k), json: async () => JSON.parse(m.get(k)) } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; } } };
}
const PLEIN = { paquet: 1067, j: { 'N:1': { occ: { '2026-12-15': 31 } }, 'N:2': { a: { BOS: { fl: [[20, 5]], fd: 2015 } } } } };
const LIBRE = { paquet: 1067, j: { 'N:1': { occ: { '2026-12-15': 31 } } }, acces: 'libre' };
const O = { 'site/algo/nba_fiche.json': JSON.stringify(PLEIN), 'site/algo/nba_fiche_libre.json': JSON.stringify(LIBRE),
  'site/algo/basket_fiche.json': JSON.stringify(PLEIN), 'site/algo/basket_fiche_libre.json': JSON.stringify(LIBRE) };
async function compte(E, id, plus) {
  const u = { id, email: id.slice(0, 3) + '@x.fr', verifie: true, v: 0, lang: 'fr', acces: plus ? { formule: 'illimite', jusqu_au: null } : { formule: null, jusqu_au: null } };
  await E.COFFRE.put(`comptes/u/${id}.json`, JSON.stringify(u));
  return (await cookieSession(E, u)).split(';')[0];
}

test('1067 : deux adresses réservées, chacune avec sa version libre (pas de version « compte »)', () => {
  assert.equal(RESERVES['/nba_fiche.json'], 'nba_fiche.json');
  assert.equal(RESERVES['/basket_fiche.json'], 'basket_fiche.json');
  assert.equal(LIBRES['/nba_fiche.json'], 'nba_fiche_libre.json');
  assert.equal(LIBRES['/basket_fiche.json'], 'basket_fiche_libre.json');
  assert.ok(!('/nba_fiche.json' in COMPTES) && !('/basket_fiche.json' in COMPTES));
  assert.equal(RESERVES['/nba.json'], 'nba_plus.json');   // l'existant ne bouge pas
});

test('1067 : sans Plus (sans compte, compte gratuit) → version libre ; avec Plus → complet ; jamais en cache', async () => {
  const E = env(O);
  const cg = await compte(E, 'b'.repeat(64), false), cp = await compte(E, 'a'.repeat(64), true);
  for (const chemin of ['/nba_fiche.json', '/basket_fiche.json']) {
    for (const h of [{}, { Cookie: cg }]) {
      const r = await publique(new Request(SITE + chemin, { headers: h }), chemin, E);
      assert.equal(r.status, 200, chemin);
      assert.equal(r.headers.get('X-Acces'), 'libre');
      assert.equal(r.headers.get('Cache-Control'), 'private, no-store');
      assert.deepEqual(JSON.parse(await r.text()), LIBRE);
    }
    const p = await publique(new Request(SITE + chemin, { headers: { Cookie: cp } }), chemin, E);
    assert.equal(p.status, 200);
    assert.equal(p.headers.get('X-Acces'), 'plus');
    assert.equal(p.headers.get('Vary'), 'Cookie');
    assert.deepEqual(JSON.parse(await p.text()), PLEIN);
  }
});

test('1067 : sans fichier au coffre, jamais le complet à un visiteur sans accès', async () => {
  const E = env({ 'site/algo/nba_fiche.json': JSON.stringify(PLEIN) });
  const r = await publique(new Request(SITE + '/nba_fiche.json'), '/nba_fiche.json', E);
  assert.notEqual(r.status, 200);
  assert.ok(!(await r.text()).includes('"N:2"'));
});
