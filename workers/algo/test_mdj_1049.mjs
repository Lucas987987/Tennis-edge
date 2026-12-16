// Paquet 1049 (Lucas, 16/12/2026 : « montrer la courbe sans nom de book sur le match du jour à tout le monde », vitrine
// de l'accès Plus) : /bc/mdj.json — la seule courbe du match du jour (coffre prive/site/bilan_cotes/mdj.json), servie à
// TOUT LE MONDE, sans compte, avec un cache court. Les autres /bc/*.json (direct.json compris) restent à l'accès Plus.
// À lancer avec : node workers/algo/test_mdj_1049.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { publique, courbeMdj, BC_MDJ, BILAN_COTES } from './worker.js';
import { cookieSession } from './comptes.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com';
function env(objets = {}) {
  const m = new Map(Object.entries(objets));
  return { CLE_PRIVEE: CLE, COFFRE: {
    get: async (k) => (m.has(k) ? { size: 10, body: m.get(k), etag: 'e0', text: async () => m.get(k), json: async () => JSON.parse(m.get(k)) } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; } } };
}
const MDJ = { genere_le: '2026-12-16T09:00Z', matchs: { 'sergi perez contri|pavel lagutin': { d: '2026-12-16T13:00Z', maj: '2026-12-16T08:45Z', fige: false,
  j: [{ c: [['2026-12-15T17:00Z', 2.6], ['2026-12-16T08:45Z', 2.4]] }, { c: [['2026-12-15T17:00Z', 1.52], ['2026-12-16T08:45Z', 1.6]] }] } } };
const DIRECT = { genere_le: '2026-12-16T09:00Z', matchs: { 'a|b': { d: '2026-12-16T13:00Z', j: [{ tr: '1,50–1,80', mv: 2, c: [] }, { tr: '1,80–2,20', mv: -2, c: [] }] } } };
const O = { 'prive/site/bilan_cotes/mdj.json': JSON.stringify(MDJ), 'prive/site/bilan_cotes/direct.json': JSON.stringify(DIRECT) };
async function compte(E, id, plus) {
  const u = { id, email: id.slice(0, 3) + '@x.fr', verifie: true, v: 0, lang: 'fr', acces: plus ? { formule: 'illimite', jusqu_au: null } : { formule: null, jusqu_au: null } };
  await E.COFFRE.put(`comptes/u/${id}.json`, JSON.stringify(u));
  return (await cookieSession(E, u)).split(';')[0];
}

test('1049 : l’adresse, à part de la règle Plus des autres /bc/*.json', () => {
  assert.equal(BC_MDJ, '/bc/mdj.json');
  assert.equal(BILAN_COTES.test(BC_MDJ), false);
  assert.ok(BILAN_COTES.test('/bc/direct.json') && BILAN_COTES.test('/bc/a.json') && BILAN_COTES.test('/bc/actuel.json'));
});

test('1049 : sans compte, compte gratuit ou Plus → 200, le fichier tel quel, cache court public', async () => {
  const E = env(O);
  const cg = await compte(E, 'b'.repeat(64), false), cp = await compte(E, 'a'.repeat(64), true);
  for (const h of [{}, { Cookie: cg }, { Cookie: cp }, { 'X-Cle': CLE }]) {
    const r = await publique(new Request(SITE + BC_MDJ, { headers: h }), BC_MDJ, E);
    assert.equal(r.status, 200);
    assert.equal(r.headers.get('Cache-Control'), 'public, max-age=120');
    assert.equal(r.headers.get('Vary'), null);
    assert.match(r.headers.get('Content-Type'), /application\/json/);
    const t = await r.text();
    assert.deepEqual(JSON.parse(t), MDJ);
    assert.ok(!t.includes('"tr"') && !t.includes('1,50–1,80'));          // rien de direct.json
  }
  const hd = await courbeMdj(new Request(SITE + BC_MDJ, { method: 'HEAD' }), E);
  assert.equal(hd.status, 200);
  assert.equal(await hd.text(), '');
});

test('1049 : fichier pas encore écrit → 200 et aucun match', async () => {
  const r = await publique(new Request(SITE + BC_MDJ), BC_MDJ, env());
  assert.equal(r.status, 200);
  assert.deepEqual(JSON.parse(await r.text()), { matchs: {} });
  const r2 = await courbeMdj(new Request(SITE + BC_MDJ), {});
  assert.deepEqual(JSON.parse(await r2.text()), { matchs: {} });
});

test('1049 : direct.json reste à l’accès Plus — 403 sans compte et sans Plus, le fichier avec Plus', async () => {
  const E = env(O);
  const cg = await compte(E, 'c'.repeat(64), false);
  for (const h of [{}, { Cookie: cg }]) {
    const r = await publique(new Request(SITE + '/bc/direct.json', { headers: h }), '/bc/direct.json', E);
    assert.equal(r.status, 403);
    assert.equal(await r.text(), '{"plus":false}');
    assert.match(r.headers.get('Cache-Control'), /private, no-store/);
  }
  const cp = await compte(E, 'd'.repeat(64), true);
  const p = await publique(new Request(SITE + '/bc/direct.json', { headers: { Cookie: cp } }), '/bc/direct.json', E);
  assert.equal(p.status, 200);
  assert.deepEqual(JSON.parse(await p.text()), DIRECT);
  for (const c of ['/bc/mdj', '/bc/mdj.json.gz', '/bc/Mdj.json', '/bc/mdj2.json']) {   // aucune autre adresse n'ouvre le fichier
    const r = await publique(new Request(SITE + c), c, E);
    assert.ok(!(await r.text()).includes('pavel lagutin'), c);
  }
});
