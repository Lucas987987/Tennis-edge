// Paquet 1042 (Lucas, 16/12/2026 : « la même carte pour le basket », qui « s'allume toute seule ») : /bc/basket.json —
// le bilan de chaque équipe de basket face à ses prix de fin (coffre privé prive/site/bilan_cotes/basket.json), servi par
// sa propre route (bilanBasket), à côté de celle du tennis. Accès Plus : le fichier entier. Sans accès Plus : toujours 403, avec la seule partie
// « libre » (si la carte a quelque chose à montrer, les noms des tranches écrites) — aucun bilan, aucune tranche du moment.
// À lancer avec : node workers/algo/test_bilan_prix_basket_1042.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { publique, bilanBasket, appelBasket, BILAN_COTES, BILAN_BASKET } from './worker.js';
import { cookieSession } from './comptes.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com';
function env(objets = {}) {
  const m = new Map(Object.entries(objets));
  return { CLE_PRIVEE: CLE, COFFRE: {
    get: async (k) => (m.has(k) ? { size: 10, body: m.get(k), etag: 'e0', text: async () => m.get(k), json: async () => JSON.parse(m.get(k)) } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; } } };
}
const DOC = { paquet: 1042, equipes: { N: { BOS: { n: 12, tranches: [['1,25–1,50', 12, 9, 75, 71.4]], favori: [12, 9, 75, 71.4], outsider: null } } },
  actuel: { 'N|BOS|MIA': [['2026-12-17T00:30Z', '1,25–1,50', '3,00–5,00']], 'N|MIA|BOS': [['2026-12-17T00:30Z', '3,00–5,00', '1,25–1,50']] },
  libre: { pret: { 'N|BOS|MIA': [['2026-12-17T00:30Z', 1]], 'N|MIA|BOS': [['2026-12-17T00:30Z', 1]] }, cases: { 'N:BOS': ['1,25–1,50'] } } };
const O = { 'prive/site/bilan_cotes/basket.json': JSON.stringify(DOC), 'prive/site/bilan_cotes/a.json': '{"alcaraz carlos":{"n":40}}' };
async function compte(E, id, plus) {
  const u = { id, email: id.slice(0, 3) + '@x.fr', verifie: true, v: 0, lang: 'fr', acces: plus ? { formule: 'illimite', jusqu_au: null } : { formule: null, jusqu_au: null } };
  await E.COFFRE.put(`comptes/u/${id}.json`, JSON.stringify(u));
  return (await cookieSession(E, u)).split(';')[0];
}

test('1042 : l’adresse, à part de celles du tennis, sans rien ouvrir d’autre', async () => {
  assert.equal(BILAN_BASKET, '/bc/basket.json');
  assert.equal(BILAN_COTES.test(BILAN_BASKET), false);                    // la règle du tennis ne change pas
  assert.ok(BILAN_COTES.test('/bc/a.json') && BILAN_COTES.test('/bc/direct.json'));
  const E = env(O);
  for (const c of ['/bc/basket', '/bc/basket.json.gz', '/bc/basket2.json', '/bc/foot.json', '/bc/Basket.json']) {
    const r = await publique(new Request(SITE + c, { headers: { 'X-Cle': CLE } }), c, E);
    assert.ok(!(await r.text()).includes('1,25–1,50'), c);
  }
});

test('1042 : accès Plus (clé, puis abonné connecté) → le fichier entier, jamais en cache public', async () => {
  const E = env(O);
  const r = await bilanBasket(new Request(SITE + BILAN_BASKET, { headers: { 'X-Cle': CLE } }), E);
  assert.equal(r.status, 200);
  assert.match(r.headers.get('Cache-Control'), /private, no-store/);
  assert.deepEqual(JSON.parse(await r.text()), DOC);
  const cp = await compte(E, 'a'.repeat(64), true);
  const rp = await publique(new Request(SITE + BILAN_BASKET, { headers: { Cookie: cp } }), BILAN_BASKET, E);
  assert.equal(rp.status, 200);
  assert.deepEqual(JSON.parse(await rp.text()).equipes.N.BOS.tranches[0], ['1,25–1,50', 12, 9, 75, 71.4]);
});

test('1042 : sans accès Plus (visiteur, compte gratuit) → 403 et la partie libre seulement', async () => {
  const E = env(O);
  const cg = await compte(E, 'b'.repeat(64), false);
  for (const h of [{}, { Cookie: cg }]) {
    const r = await publique(new Request(SITE + BILAN_BASKET, { headers: h }), BILAN_BASKET, E);
    assert.equal(r.status, 403);
    assert.match(r.headers.get('Cache-Control'), /private, no-store/);
    const t = await r.text(), j = JSON.parse(t);
    assert.deepEqual(j, { plus: false, pret: DOC.libre.pret, cases: DOC.libre.cases });
    assert.ok(!t.includes('equipes') && !t.includes('actuel') && !t.includes('3,00–5,00') && !t.includes('71.4'));   // ni bilan ni tranche du moment
  }
});

test('1042 : fichier absent, illisible ou sans partie libre → 403 nu ; Plus sans fichier → 404', async () => {
  assert.equal(await appelBasket(env()), '{"plus":false}');
  assert.equal(await appelBasket(env({ 'prive/site/bilan_cotes/basket.json': 'pas du json' })), '{"plus":false}');
  assert.equal(await appelBasket(env({ 'prive/site/bilan_cotes/basket.json': '{"equipes":{},"libre":{"pret":[1]}}' })), '{"plus":false}');
  assert.equal(await appelBasket({}), '{"plus":false}');
  const r = await bilanBasket(new Request(SITE + BILAN_BASKET, { headers: { 'X-Cle': CLE } }), env());
  assert.equal(r.status, 404);
});

test('1042 : le tennis n’est pas touché — sans Plus 403 {"plus":false}, avec Plus le fichier', async () => {
  const E = env(O);
  const r = await publique(new Request(SITE + '/bc/a.json'), '/bc/a.json', E);
  assert.equal(r.status, 403);
  assert.equal(await r.text(), '{"plus":false}');
  const p = await publique(new Request(SITE + '/bc/a.json', { headers: { 'X-Cle': CLE } }), '/bc/a.json', E);
  assert.deepEqual(JSON.parse(await p.text()), { 'alcaraz carlos': { n: 40 } });
});
