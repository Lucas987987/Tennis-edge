// Paquet 1051 (16/12/2026, Lucas : « pousse la même chose pour le basket ») : la courbe du prix de chaque équipe de basket
// en direct (basket/prix_direct_basket.py). /bc/basket_direct.json : à l'accès Plus seulement (coffre
// prive/site/bilan_cotes/basket_direct.json) ; /bc/basket_mdj.json : les seuls matchs de basket offerts du jour, servis à
// TOUT LE MONDE, sans compte, avec un cache court. Le tennis et le bilan du basket (1042) ne changent pas.
// À lancer avec : node workers/algo/test_prix_basket_1051.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { publique, basketPrixDirect, basketCourbeMdj, BASKET_DIRECT, BASKET_MDJ, BILAN_COTES, BILAN_BASKET, BC_MDJ } from './worker.js';
import { cookieSession } from './comptes.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com';
function env(objets = {}) {
  const m = new Map(Object.entries(objets));
  return { CLE_PRIVEE: CLE, COFFRE: {
    get: async (k) => (m.has(k) ? { size: 10, body: m.get(k), etag: 'e0', text: async () => m.get(k), json: async () => JSON.parse(m.get(k)) } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; } } };
}
const C1 = [['2026-12-15T10:41Z', 1.45], ['2026-12-16T14:11Z', 1.38]], C2 = [['2026-12-15T10:41Z', 2.9], ['2026-12-16T14:11Z', 3.2]];
const DIRECT = { paquet: 1051, genere_le: '2026-12-16T14:12Z', matchs: {
  E2026_150: { d: '2026-12-16T19:00Z', maj: '2026-12-16T14:11Z', fige: false, o: '2026-12-15T10:41Z', j: [{ tr: '1,25–1,50', mv: -4.8, c: C1 }, { tr: '3,00–5,00', mv: 10.3, c: C2 }] },
  N2026_401: { d: '2026-12-17T00:30Z', maj: '2026-12-16T14:11Z', fige: false, o: '2026-12-15T10:41Z', j: [{ tr: '1,80–2,20', mv: 0, c: C2 }, { tr: '1,80–2,20', mv: 0, c: C1 }] } } };
const MDJ = { genere_le: '2026-12-16T14:12Z', matchs: { E2026_150: { d: '2026-12-16T19:00Z', maj: '2026-12-16T14:11Z', fige: false, j: [{ c: C1 }, { c: C2 }] } } };
const O = { 'prive/site/bilan_cotes/basket_direct.json': JSON.stringify(DIRECT), 'prive/site/bilan_cotes/basket_mdj.json': JSON.stringify(MDJ),
  'prive/site/bilan_cotes/mdj.json': '{"matchs":{"tennis|ici":{}}}', 'prive/site/bilan_cotes/direct.json': '{"matchs":{"tennis|plus":{}}}' };
async function compte(E, id, plus) {
  const u = { id, email: id.slice(0, 3) + '@x.fr', verifie: true, v: 0, lang: 'fr', acces: plus ? { formule: 'illimite', jusqu_au: null } : { formule: null, jusqu_au: null } };
  await E.COFFRE.put(`comptes/u/${id}.json`, JSON.stringify(u));
  return (await cookieSession(E, u)).split(';')[0];
}

test('1051 : les deux adresses, à part de la règle du tennis et du bilan du basket', () => {
  assert.equal(BASKET_DIRECT, '/bc/basket_direct.json');
  assert.equal(BASKET_MDJ, '/bc/basket_mdj.json');
  assert.equal(BILAN_COTES.test(BASKET_DIRECT), false);
  assert.equal(BILAN_COTES.test(BASKET_MDJ), false);
  assert.ok(BILAN_COTES.test('/bc/direct.json') && BC_MDJ === '/bc/mdj.json' && BILAN_BASKET === '/bc/basket.json');
});

test('1051 : basket_direct.json — 403 sans compte et avec un compte gratuit, le fichier avec Plus, jamais en cache', async () => {
  const E = env(O);
  const cg = await compte(E, 'b'.repeat(64), false), cp = await compte(E, 'a'.repeat(64), true);
  for (const h of [{}, { Cookie: cg }]) {
    const r = await publique(new Request(SITE + BASKET_DIRECT, { headers: h }), BASKET_DIRECT, E);
    assert.equal(r.status, 403);
    assert.equal(await r.text(), '{"plus":false}');
    assert.equal(r.headers.get('Cache-Control'), 'private, no-store');
    assert.equal(r.headers.get('Vary'), 'Cookie');
  }
  const p = await publique(new Request(SITE + BASKET_DIRECT, { headers: { Cookie: cp } }), BASKET_DIRECT, E);
  assert.equal(p.status, 200);
  assert.equal(p.headers.get('Cache-Control'), 'private, no-store');
  assert.match(p.headers.get('Content-Type'), /application\/json/);
  assert.deepEqual(JSON.parse(await p.text()), DIRECT);
  const hd = await basketPrixDirect(new Request(SITE + BASKET_DIRECT, { method: 'HEAD' }), E);
  assert.equal(hd.status, 403);
  assert.equal(await hd.text(), '');
  // avec Plus, fichier pas encore écrit : 404 et un objet vide
  const E2 = env(), cp2 = await compte(E2, 'c'.repeat(64), true);
  const v = await publique(new Request(SITE + BASKET_DIRECT, { headers: { Cookie: cp2 } }), BASKET_DIRECT, E2);
  assert.equal(v.status, 404);
  assert.equal(await v.text(), '{}');
});

test('1051 : basket_mdj.json — pour tous, le fichier tel quel, cache court public, rien du fichier Plus', async () => {
  const E = env(O);
  const cg = await compte(E, 'd'.repeat(64), false), cp = await compte(E, 'e'.repeat(64), true);
  for (const h of [{}, { Cookie: cg }, { Cookie: cp }]) {
    const r = await publique(new Request(SITE + BASKET_MDJ, { headers: h }), BASKET_MDJ, E);
    assert.equal(r.status, 200);
    assert.equal(r.headers.get('Cache-Control'), 'public, max-age=120');
    assert.equal(r.headers.get('Vary'), null);
    const t = await r.text();
    assert.deepEqual(JSON.parse(t), MDJ);
    assert.ok(!t.includes('"tr"') && !t.includes('"mv"') && !t.includes('N2026_401') && !t.includes('tennis'));
  }
  const hd = await basketCourbeMdj(new Request(SITE + BASKET_MDJ, { method: 'HEAD' }), E);
  assert.equal(hd.status, 200);
  assert.equal(await hd.text(), '');
});

test('1051 : fichier public pas encore écrit → 200 et aucun match', async () => {
  const r = await publique(new Request(SITE + BASKET_MDJ), BASKET_MDJ, env());
  assert.equal(r.status, 200);
  assert.deepEqual(JSON.parse(await r.text()), { matchs: {} });
  assert.deepEqual(JSON.parse(await (await basketCourbeMdj(new Request(SITE + BASKET_MDJ), {})).text()), { matchs: {} });
});

test('1051 : aucune autre adresse n’ouvre le fichier Plus ; le tennis répond comme avant', async () => {
  const E = env(O);
  for (const c of ['/bc/basket_direct', '/bc/basket_direct.json.gz', '/bc/Basket_direct.json', '/bc/basket_direct2.json', '/bc/basketdirect.json', '/bc/basket_mdj']) {
    const r = await publique(new Request(SITE + c), c, E);
    const t = await r.text();
    assert.ok(!t.includes('N2026_401') && !t.includes('1,25–1,50'), c);
  }
  const t1 = await publique(new Request(SITE + '/bc/mdj.json'), '/bc/mdj.json', E);
  assert.equal(await t1.text(), O['prive/site/bilan_cotes/mdj.json']);
  const t2 = await publique(new Request(SITE + '/bc/direct.json'), '/bc/direct.json', E);
  assert.equal(t2.status, 403);
});
