// Paquet 1064 (17/12/2026, Lucas : « les courbes de prix pour le foot, comme au tennis et au basket ») : le prix de
// référence 1 N 2 de chaque match de foot (foot/prix_direct_foot.py). /bc/foot_direct.json : à l'accès Plus seulement
// (coffre prive/site/bilan_cotes/foot_direct.json, même contrôle que /bc/direct.json) ; /bc/foot_mdj.json : les seuls
// matchs de foot offerts du jour, servis à TOUT LE MONDE, sans compte, avec un cache court. Tennis et basket inchangés.
// À lancer avec : node workers/algo/test_prix_foot_1064.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { publique, footPrixDirect, footCourbeMdj, FOOT_PRIX_DIRECT, FOOT_PRIX_MDJ, BILAN_COTES, BASKET_DIRECT, BASKET_MDJ, BC_MDJ } from './worker.js';
import { cookieSession } from './comptes.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com';
function env(objets = {}) {
  const m = new Map(Object.entries(objets));
  return { CLE_PRIVEE: CLE, COFFRE: {
    get: async (k) => (m.has(k) ? { size: 10, body: m.get(k), etag: 'e0', text: async () => m.get(k), json: async () => JSON.parse(m.get(k)) } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; } } };
}
const C1 = [['2026-12-16T06:41Z', 1.62], ['2026-12-17T12:41Z', 1.55]], CN = [['2026-12-16T06:41Z', 4.1], ['2026-12-17T12:41Z', 4.1]],
  C2 = [['2026-12-16T06:41Z', 5.4], ['2026-12-17T12:41Z', 6.0]];
const ID = 'F1:2026-12-19:Paris SG:Lens', ID2 = 'E0:2026-12-20:Arsenal:Chelsea';
const DIRECT = { paquet: 1064, genere_le: '2026-12-17T12:42Z', matchs: {
  [ID]: { d: '2026-12-19T20:00Z', maj: '2026-12-17T12:41Z', fige: false, o: '2026-12-16T06:41Z', j: [{ tr: '1,50–1,80', mv: -4.3, c: C1 }, { tr: '3,00–5,00', mv: 0, c: CN }, { tr: '5,00+', mv: 11.1, c: C2 }] },
  [ID2]: { d: '2026-12-20T16:30Z', maj: '2026-12-17T12:41Z', fige: false, o: '2026-12-16T06:41Z', j: [{ tr: '1,80–2,20', mv: 0, c: C1 }, { tr: '3,00–5,00', mv: 0, c: CN }, { tr: '3,00–5,00', mv: 0, c: C2 }] } } };
const MDJ = { genere_le: '2026-12-17T12:42Z', matchs: { [ID]: { d: '2026-12-19T20:00Z', maj: '2026-12-17T12:41Z', fige: false, j: [{ c: C1 }, { c: CN }, { c: C2 }] } } };
const O = { 'prive/site/bilan_cotes/foot_direct.json': JSON.stringify(DIRECT), 'prive/site/bilan_cotes/foot_mdj.json': JSON.stringify(MDJ),
  'prive/site/bilan_cotes/basket_mdj.json': '{"matchs":{"E2026_1":{}}}', 'prive/site/bilan_cotes/mdj.json': '{"matchs":{"tennis|ici":{}}}' };
async function compte(E, id, plus) {
  const u = { id, email: id.slice(0, 3) + '@x.fr', verifie: true, v: 0, lang: 'fr', acces: plus ? { formule: 'illimite', jusqu_au: null } : { formule: null, jusqu_au: null } };
  await E.COFFRE.put(`comptes/u/${id}.json`, JSON.stringify(u));
  return (await cookieSession(E, u)).split(';')[0];
}

test('1064 : deux adresses à part, que la règle du tennis ne prend pas', () => {
  assert.equal(FOOT_PRIX_DIRECT, '/bc/foot_direct.json');
  assert.equal(FOOT_PRIX_MDJ, '/bc/foot_mdj.json');
  assert.equal(BILAN_COTES.test(FOOT_PRIX_DIRECT), false);
  assert.equal(BILAN_COTES.test(FOOT_PRIX_MDJ), false);
  assert.ok(BILAN_COTES.test('/bc/direct.json') && BC_MDJ === '/bc/mdj.json' && BASKET_DIRECT === '/bc/basket_direct.json' && BASKET_MDJ === '/bc/basket_mdj.json');
});

test('1064 : foot_direct.json — 403 sans compte et avec un compte gratuit, le fichier avec Plus, jamais en cache', async () => {
  const E = env(O);
  const cg = await compte(E, 'b'.repeat(64), false), cp = await compte(E, 'a'.repeat(64), true);
  for (const h of [{}, { Cookie: cg }]) {
    const r = await publique(new Request(SITE + FOOT_PRIX_DIRECT, { headers: h }), FOOT_PRIX_DIRECT, E);
    assert.equal(r.status, 403);
    assert.equal(await r.text(), '{"plus":false}');
    assert.equal(r.headers.get('Cache-Control'), 'private, no-store');
    assert.equal(r.headers.get('Vary'), 'Cookie');
  }
  const p = await publique(new Request(SITE + FOOT_PRIX_DIRECT, { headers: { Cookie: cp } }), FOOT_PRIX_DIRECT, E);
  assert.equal(p.status, 200);
  assert.equal(p.headers.get('Cache-Control'), 'private, no-store');
  assert.match(p.headers.get('Content-Type'), /application\/json/);
  assert.deepEqual(JSON.parse(await p.text()), DIRECT);
  const hd = await footPrixDirect(new Request(SITE + FOOT_PRIX_DIRECT, { method: 'HEAD' }), E);
  assert.equal(hd.status, 403);
  assert.equal(await hd.text(), '');
  const E2 = env(), cp2 = await compte(E2, 'c'.repeat(64), true);
  const v = await publique(new Request(SITE + FOOT_PRIX_DIRECT, { headers: { Cookie: cp2 } }), FOOT_PRIX_DIRECT, E2);
  assert.equal(v.status, 404);
  assert.equal(await v.text(), '{}');
});

test('1064 : foot_mdj.json — pour tous, le fichier tel quel, cache court public, rien du fichier Plus', async () => {
  const E = env(O);
  const cg = await compte(E, 'd'.repeat(64), false), cp = await compte(E, 'e'.repeat(64), true);
  for (const h of [{}, { Cookie: cg }, { Cookie: cp }]) {
    const r = await publique(new Request(SITE + FOOT_PRIX_MDJ, { headers: h }), FOOT_PRIX_MDJ, E);
    assert.equal(r.status, 200);
    assert.equal(r.headers.get('Cache-Control'), 'public, max-age=120');
    assert.equal(r.headers.get('Vary'), null);
    const t = await r.text();
    assert.deepEqual(JSON.parse(t), MDJ);
    assert.ok(!t.includes('"tr"') && !t.includes('"mv"') && !t.includes('Arsenal') && !t.includes('E2026'));
  }
  const hd = await footCourbeMdj(new Request(SITE + FOOT_PRIX_MDJ, { method: 'HEAD' }), E);
  assert.equal(hd.status, 200);
  assert.equal(await hd.text(), '');
  const vide = await publique(new Request(SITE + FOOT_PRIX_MDJ), FOOT_PRIX_MDJ, env());
  assert.deepEqual(JSON.parse(await vide.text()), { matchs: {} });
  assert.deepEqual(JSON.parse(await (await footCourbeMdj(new Request(SITE + FOOT_PRIX_MDJ), {})).text()), { matchs: {} });
});

test('1064 : aucune autre adresse n’ouvre le fichier Plus ; tennis et basket répondent comme avant', async () => {
  const E = env(O);
  for (const c of ['/bc/foot_direct', '/bc/foot_direct.json.gz', '/bc/Foot_direct.json', '/bc/foot_direct2.json', '/bc/footdirect.json', '/bc/foot_mdj']) {
    const t = await (await publique(new Request(SITE + c), c, E)).text();
    assert.ok(!t.includes('Arsenal') && !t.includes('1,50–1,80'), c);
  }
  assert.equal(await (await publique(new Request(SITE + '/bc/mdj.json'), '/bc/mdj.json', E)).text(), O['prive/site/bilan_cotes/mdj.json']);
  assert.equal(await (await publique(new Request(SITE + BASKET_MDJ), BASKET_MDJ, E)).text(), O['prive/site/bilan_cotes/basket_mdj.json']);
  assert.equal((await publique(new Request(SITE + '/bc/direct.json'), '/bc/direct.json', E)).status, 403);
});
