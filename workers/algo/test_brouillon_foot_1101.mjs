// Paquet 1101 (20/12/2026, Lucas : « Je veux la possibilité d'avoir les posts X résultats du foot et d'avoir le taux de
// réussite ») — POST /brouillon/foot lance le workflow foot_brouillon_resultats.yml (administrateur seulement), comme
// /brouillon/basket (1073), avec une clé anti double-clic à part. Horloge fixée, fetch et coffre bouchonnés, sans réseau.
// À lancer avec : node workers/algo/test_brouillon_foot_1101.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import worker, { brouillonFoot, brouillonBasket, BROUILLON_FOOT_ZONES, CLE_BROUILLON_FOOT, BROUILLON_DATE } from './worker.js';
import { pageAdmin, cookieSession } from './comptes.js';

const CLE = 'x'.repeat(30), SITE = 'https://gamesetalgo.com';
const T0 = Date.UTC(2026, 11, 20, 9, 0, 0);                                  // horloge FIXÉE : 20/12/2026, 10 h à Paris
const vraiNow = Date.now;
function horloge(t) { Date.now = () => t; }
function coffre(objets = {}) {
  const m = new Map(Object.entries(objets));
  return { m, get: async (k) => (m.has(k) ? { body: m.get(k), text: async () => m.get(k), json: async () => JSON.parse(m.get(k)) } : null),
    put: async (k, v) => { m.set(k, String(v)); return { key: k }; } };
}
const req = (corps, entetes = { 'X-Cle': CLE }, chemin = '/brouillon/foot') => new Request(SITE + chemin, {
  method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE, ...entetes }, body: JSON.stringify(corps) });

test.after(() => { Date.now = vraiNow; });

test('1101 : zones acceptées (liste fermée) et clé anti double-clic à part de celle du basket', () => {
  assert.deepEqual(BROUILLON_FOOT_ZONES, ['tout', 'coupes', 'F1', 'E0', 'D1', 'I1', 'SP1', 'F2', 'E1', 'CL', 'EL', 'ECL']);
  assert.equal(CLE_BROUILLON_FOOT, 'prive/brouillon_foot_dernier.json');
  assert.notEqual(CLE_BROUILLON_FOOT, 'prive/brouillon_basket_dernier.json');
  assert.ok(BROUILLON_DATE.test('2026-12-19') && !BROUILLON_DATE.test('19/12/2026'));
});

test('1101 : l’administrateur lance le workflow avec la zone et la date ; 20 s entre deux demandes (horloge fixée)', async () => {
  const appels = [];
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body), auth: o.headers.Authorization }); return new Response(null, { status: 204 }); };
  const env = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  horloge(T0);
  let r = await brouillonFoot(req({ zone: 'F1', date: '2026-12-19' }), env);
  assert.equal(r.status, 202);
  assert.match((await r.json()).message, /Telegram privé/);
  assert.match(appels[0].u, /\/actions\/workflows\/foot_brouillon_resultats\.yml\/dispatches$/);
  assert.deepEqual(appels[0].corps, { ref: 'main', inputs: { zone: 'F1', date: '2026-12-19' } });
  assert.equal(appels[0].auth, 'Bearer g');
  assert.deepEqual(JSON.parse(env.COFFRE.m.get(CLE_BROUILLON_FOOT)), { t: T0, zone: 'F1', date: '2026-12-19' });
  horloge(T0 + 19 * 1000);
  r = await brouillonFoot(req({ zone: 'tout', date: '' }), env);
  assert.equal(r.status, 429);                                                 // double clic
  assert.equal(appels.length, 1);
  horloge(T0 + 21 * 1000);
  r = await brouillonFoot(req({ zone: 'tout' }), env);                         // date absente = la veille (le script la calcule)
  assert.equal(r.status, 202);
  assert.deepEqual(appels[1].corps.inputs, { zone: 'tout', date: '' });
  // la clé du foot ne bloque pas le basket, et inversement
  horloge(T0 + 22 * 1000);
  assert.equal((await brouillonBasket(req({ zone: 'nba' }, { 'X-Cle': CLE }, '/brouillon/basket'), env)).status, 202);
  const env2 = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre({ 'prive/brouillon_basket_dernier.json': JSON.stringify({ t: T0 }) }) };
  horloge(T0 + 1000);
  assert.equal((await brouillonFoot(req({ zone: 'CL' }), env2)).status, 202);
  // GitHub refuse : rien n'est noté, on peut réessayer
  globalThis.fetch = async () => new Response(null, { status: 422 });
  const env3 = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  assert.equal((await brouillonFoot(req({ zone: 'E0' }), env3)).status, 502);
  assert.equal(env3.COFFRE.m.size, 0);
});

test('1101 : un non-administrateur est refusé (sans clé, compte gratuit, compte Plus), comme une autre origine ou une demande douteuse', async () => {
  let n = 0;
  globalThis.fetch = async () => { n++; return new Response(null, { status: 204 }); };
  horloge(T0);
  const env = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  assert.equal((await brouillonFoot(req({ zone: 'F1' }, {}), env)).status, 403);
  for (const [id, acces] of [['b'.repeat(64), { formule: null, jusqu_au: null }], ['a'.repeat(64), { formule: 'illimite', jusqu_au: null }]]) {
    const u = { id, email: id.slice(0, 3) + '@x.fr', verifie: true, v: 0, lang: 'fr', acces };
    await env.COFFRE.put(`comptes/u/${id}.json`, JSON.stringify(u));
    const cookie = (await cookieSession(env, u)).split(';')[0];
    assert.equal((await brouillonFoot(req({ zone: 'F1' }, { Cookie: cookie }), env)).status, 403, acces.formule || 'gratuit');
  }
  const ida = 'c'.repeat(64), ua = { id: ida, email: 'adm@x.fr', verifie: true, v: 0, lang: 'fr', acces: { formule: 'admin', jusqu_au: null } };
  await env.COFFRE.put(`comptes/u/${ida}.json`, JSON.stringify(ua));
  const ca = (await cookieSession(env, ua)).split(';')[0];
  assert.equal((await brouillonFoot(req({ zone: 'F1' }, { Cookie: ca }), env)).status, 202);      // le compte « admin »
  assert.equal(n, 1);
  const env2 = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  assert.equal((await brouillonFoot(req({ zone: 'F1' }, { 'X-Cle': CLE, Origin: 'https://exemple.com' }), env2)).status, 403);
  for (const z of ['nba', 'f1', 'Ligue 1', 'tout;x', '']) assert.equal((await brouillonFoot(req({ zone: z }), env2)).status, 400, z);
  assert.equal((await brouillonFoot(req({ zone: 'F1', date: '2026-12-19 && x' }), env2)).status, 400);
  assert.equal((await brouillonFoot(new Request(SITE + '/brouillon/foot'), env2)).status, 405);
  assert.equal((await brouillonFoot(req({ zone: 'F1' }), { CLE_PRIVEE: CLE, COFFRE: coffre() })).status, 503);
  assert.equal(n, 1);
});

test('1101 : la route du worker (POST /brouillon/foot) et le refus sans être administrateur', async () => {
  let n = 0;
  globalThis.fetch = async () => { n++; return new Response(null, { status: 204 }); };
  horloge(T0);
  const env = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  const ctx = { waitUntil() {} };
  assert.equal((await worker.fetch(req({ zone: 'tout', date: '2026-12-19' }, {}), env, ctx)).status, 403);
  assert.equal((await worker.fetch(req({ zone: 'tout', date: '2026-12-19' }), env, ctx)).status, 202);
  assert.equal(n, 1);
});

test('1101 : le bouton de la page d’administration (zones, date par défaut hier, appel au worker), à côté du basket, script valide', () => {
  const p = pageAdmin();
  assert.ok(p.includes('📝 Brouillon X des résultats foot') && p.includes('📝 Brouillon X des résultats basket'));
  assert.ok(p.indexOf('id="fxr"') > p.indexOf('id="bxr"') && p.indexOf('id="fxr"') - p.indexOf('id="bxr"') < 3000);   // juste après le basket
  for (const z of BROUILLON_FOOT_ZONES) assert.ok(p.includes(`<option value="${z}">`), z);
  assert.ok(p.includes('id="fxd" type="date"'));
  const s = p.split('<script>')[1].split('</script>')[0];
  assert.doesNotThrow(() => new Function(s));
  assert.ok(s.includes("fetch('/brouillon/foot',{method:'POST'") && s.includes("zone:$('fxz').value,date:$('fxd').value"));
  assert.ok(s.includes("$('fxd').value=loc(d)") && s.includes('Date.now()-864e5'));
  assert.ok(s.includes("$('fxb').disabled=true"));                             // bouton désactivé pendant la demande
});

test('1101 : workflow (nom sans « : », entrées par l’environnement, lanceur discret), jeton jamais au journal, test dans le déploiement', () => {
  const w = fs.readFileSync(new URL('./worker.js', import.meta.url), 'utf8');
  assert.ok(w.includes("if (url.pathname === '/brouillon/foot') return brouillonFoot(req, env);"));
  assert.ok(!/GH_TOKEN[^\n]*console\.log|console\.log[^\n]*GH_TOKEN/.test(w));
  const y = fs.readFileSync(new URL('../../.github/workflows/foot_brouillon_resultats.yml', import.meta.url), 'utf8');
  const nom = y.split('\n')[0];
  assert.ok(nom.startsWith('name: ') && !nom.slice(6).includes(': '));
  assert.ok(y.includes('workflow_dispatch:') && y.includes("options: ['tout', 'coupes', 'F1', 'E0', 'D1', 'I1', 'SP1', 'F2', 'E1', 'CL', 'EL', 'ECL']"));
  assert.ok(y.includes('ZONE: ${{ inputs.zone }}') && y.includes('DATE_BROUILLON: ${{ inputs.date }}'));
  assert.ok(!/run:[^\n]*\$\{\{/.test(y));
  assert.ok(y.includes('run: python scripts/discret.py -- python foot/brouillon_resultats_x.py'));
  assert.ok(!/rapidapi/i.test(y));
  const d = fs.readFileSync(new URL('../../.github/workflows/deploy_algo.yml', import.meta.url), 'utf8');
  assert.ok(d.includes('workers/algo/test_brouillon_foot_1101.mjs') && d.includes('.github/workflows/foot_brouillon_resultats.yml'));
});
