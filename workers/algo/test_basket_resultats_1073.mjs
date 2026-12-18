// Paquet 1073 (18/12/2026, Lucas : « un bouton Brouillon X des résultats basket, NBA ou Europe, avec la date ») — POST
// /brouillon/basket lance le workflow basket_brouillon_resultats.yml (administrateur seulement), comme /video/basket.
// À lancer avec : node workers/algo/test_basket_resultats_1073.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import worker, { brouillonBasket, BROUILLON_DATE, BROUILLON_ZONES } from './worker.js';
import { pageAdmin, cookieSession } from './comptes.js';

const CLE = 'x'.repeat(30), SITE = 'https://gamesetalgo.com';
function coffre(objets = {}) {
  const m = new Map(Object.entries(objets));
  return { m, get: async (k) => (m.has(k) ? { body: m.get(k), text: async () => m.get(k), json: async () => JSON.parse(m.get(k)) } : null),
    put: async (k, v) => { m.set(k, String(v)); return { key: k }; } };
}
const req = (corps, entetes = { 'X-Cle': CLE }) => new Request(SITE + '/brouillon/basket', {
  method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE, ...entetes }, body: JSON.stringify(corps) });

test('1073 : zones et dates acceptées', () => {
  assert.deepEqual(BROUILLON_ZONES, ['nba', 'europe']);
  for (const d of ['2026-12-17', '2027-01-01', '2026-02-28']) assert.ok(BROUILLON_DATE.test(d), d);
  for (const d of ['2026-13-01', '17/12/2026', '2026-12-17;x', '', '2026-12-1']) assert.ok(!BROUILLON_DATE.test(d), d);
});

test('1073 : l’administrateur lance le workflow avec la zone et la date (vide = la veille), 20 s entre deux demandes', async () => {
  const appels = [];
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body), auth: o.headers.Authorization }); return new Response(null, { status: 204 }); };
  const env = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  let r = await brouillonBasket(req({ zone: 'nba', date: '2026-12-17' }), env);
  assert.equal(r.status, 202);
  assert.match((await r.json()).message, /Telegram privé/);
  assert.match(appels[0].u, /\/actions\/workflows\/basket_brouillon_resultats\.yml\/dispatches$/);
  assert.deepEqual(appels[0].corps, { ref: 'main', inputs: { zone: 'nba', date: '2026-12-17' } });
  assert.equal(appels[0].auth, 'Bearer g');
  r = await brouillonBasket(req({ zone: 'europe', date: '' }), env);
  assert.equal(r.status, 429);                                                 // double clic
  const env2 = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  r = await brouillonBasket(req({ zone: 'europe' }), env2);
  assert.equal(r.status, 202);
  assert.deepEqual(appels[1].corps.inputs, { zone: 'europe', date: '' });
  // GitHub refuse : rien n'est noté, on peut réessayer
  globalThis.fetch = async () => new Response(null, { status: 422 });
  const env3 = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  assert.equal((await brouillonBasket(req({ zone: 'nba' }), env3)).status, 502);
  assert.equal(env3.COFFRE.m.size, 0);
});

test('1073 : un non-administrateur est refusé (sans clé, compte gratuit, compte Plus), comme une autre origine ou une demande douteuse', async () => {
  let n = 0;
  globalThis.fetch = async () => { n++; return new Response(null, { status: 204 }); };
  const env = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  assert.equal((await brouillonBasket(req({ zone: 'nba' }, {}), env)).status, 403);
  for (const [id, acces] of [['b'.repeat(64), { formule: null, jusqu_au: null }], ['a'.repeat(64), { formule: 'illimite', jusqu_au: null }]]) {
    const u = { id, email: id.slice(0, 3) + '@x.fr', verifie: true, v: 0, lang: 'fr', acces };
    await env.COFFRE.put(`comptes/u/${id}.json`, JSON.stringify(u));
    const cookie = (await cookieSession(env, u)).split(';')[0];
    assert.equal((await brouillonBasket(req({ zone: 'nba' }, { Cookie: cookie }), env)).status, 403, acces.formule || 'gratuit');
  }
  // le compte « admin » est accepté (même règle que /video/basket : accesAdmin)
  const ida = 'c'.repeat(64), ua = { id: ida, email: 'adm@x.fr', verifie: true, v: 0, lang: 'fr', acces: { formule: 'admin', jusqu_au: null } };
  await env.COFFRE.put(`comptes/u/${ida}.json`, JSON.stringify(ua));
  const ca = (await cookieSession(env, ua)).split(';')[0];
  assert.equal((await brouillonBasket(req({ zone: 'nba' }, { Cookie: ca }), env)).status, 202);
  assert.equal(n, 1);
  const env2 = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  assert.equal((await brouillonBasket(req({ zone: 'nba' }, { 'X-Cle': CLE, Origin: 'https://exemple.com' }), env2)).status, 403);
  assert.equal((await brouillonBasket(req({ zone: 'lnb' }), env2)).status, 400);
  assert.equal((await brouillonBasket(req({ zone: 'nba', date: '2026-12-17 && x' }), env2)).status, 400);
  assert.equal((await brouillonBasket(new Request(SITE + '/brouillon/basket'), env2)).status, 405);
  assert.equal((await brouillonBasket(req({ zone: 'nba' }), { CLE_PRIVEE: CLE, COFFRE: coffre() })).status, 503);
  assert.equal(n, 1);
});

test('1073 : la route du worker (POST /brouillon/basket) et le refus sans être administrateur', async () => {
  let n = 0;
  globalThis.fetch = async () => { n++; return new Response(null, { status: 204 }); };
  const env = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  const ctx = { waitUntil() {} };
  assert.equal((await worker.fetch(req({ zone: 'europe', date: '2026-12-17' }, {}), env, ctx)).status, 403);
  assert.equal((await worker.fetch(req({ zone: 'europe', date: '2026-12-17' }), env, ctx)).status, 202);
  assert.equal(n, 1);
});

test('1073 : le bouton de la page d’administration (zone, date par défaut hier, appel au worker), script valide', () => {
  const p = pageAdmin();
  assert.ok(p.includes('📝 Brouillon X des résultats basket'));
  assert.ok(p.includes('<option value="nba">') && p.includes('<option value="europe">') && p.includes('id="bxd" type="date"'));
  const s = p.split('<script>')[1].split('</script>')[0];
  assert.doesNotThrow(() => new Function(s));
  assert.ok(s.includes("fetch('/brouillon/basket',{method:'POST'") && s.includes('zone:$(\'bxz\').value,date:$(\'bxd\').value'));
  assert.ok(s.includes('Date.now()-864e5'));                                   // par défaut : hier
});

test('1073 : workflow (nom sans « : », entrées passées par l’environnement), jeton jamais au journal, test dans le déploiement', () => {
  const w = fs.readFileSync(new URL('./worker.js', import.meta.url), 'utf8');
  assert.ok(w.includes("if (url.pathname === '/brouillon/basket') return brouillonBasket(req, env);"));
  assert.ok(!/GH_TOKEN[^\n]*console\.log|console\.log[^\n]*GH_TOKEN/.test(w));
  const y = fs.readFileSync(new URL('../../.github/workflows/basket_brouillon_resultats.yml', import.meta.url), 'utf8');
  const nom = y.split('\n')[0];
  assert.ok(nom.startsWith('name: ') && !nom.slice(6).includes(': '));
  assert.ok(y.includes('workflow_dispatch:') && y.includes("options: ['nba', 'europe']"));
  assert.ok(y.includes('ZONE: ${{ inputs.zone }}') && y.includes('DATE_BROUILLON: ${{ inputs.date }}'));
  assert.ok(!/run:[^\n]*\$\{\{/.test(y));                                     // jamais une entrée recopiée dans une commande
  assert.ok(y.includes('run: python basket/brouillon_resultats_x.py'));
  const d = fs.readFileSync(new URL('../../.github/workflows/deploy_algo.yml', import.meta.url), 'utf8');
  assert.ok(d.includes('workers/algo/test_basket_resultats_1073.mjs'));
});
