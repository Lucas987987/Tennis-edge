// 1087 (19/12/2026, Lucas : « un réel duel », « que tu puisses choisir par rapport aux stats les bons duels », puis
// l'EuroLeague « et le reste des matchs ») — le duel de la soirée lancé par le WORKER (cron de la minute) : NBA le matin
// (8 h 31 → 11 h 31, Paris), Europe le soir (23 h 31 → 1 h 31), une seule fois par soirée et par compétition (état au
// coffre), quand les matchs de la soirée sont terminés. Horloge FIXÉE ; ne lit que worker.js (copie partielle du
// déploiement : workers/algo seulement).
import test from 'node:test';
import assert from 'node:assert/strict';
import { videoDuelAuto, zoneDuelAuto, matchsSoireeDuel, DUEL_AUTO } from './worker.js';

const _Date = Date, FIXE = _Date.parse('2026-12-19T07:31:00Z');       // 8 h 31 à Paris (heure d'hiver)
globalThis.Date = class extends _Date { constructor(...a) { if (a.length) super(...a); else super(FIXE); } static now() { return FIXE; } };

function coffre(init = {}) {
  const m = new Map(Object.entries(init));
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => { m.set(k, v); } };
}
const NBA = (statuts) => JSON.stringify({ matchs: statuts.map((s, i) => ({ id: `N2026_40199990${i}`, comp: 'N', debut: '2026-12-19T01:00:00Z', statut: s })) });
const EUR = (statuts) => JSON.stringify({ matchs: [
  ...statuts.map((s, i) => ({ id: `E2026_99${i}`, comp: i % 2 ? 'U' : 'E', debut: '2026-12-18T19:00:00Z', statut: s })),
  { id: 'E2026_900', comp: 'E', debut: '2026-12-17T19:00:00Z', statut: 'termine' },          // la veille : pas de cette soirée
  { id: 'L2026_1', comp: 'L', debut: '2026-12-18T19:00:00Z', statut: 'a_venir' }] });          // autre compétition : ignorée
const T = (iso) => _Date.parse(iso);

test('1087 : créneaux (Paris) — :01 et :31, NBA 8 h 31 → 11 h 31, Europe 23 h 31 → 1 h 31', () => {
  assert.deepEqual(zoneDuelAuto(T('2026-12-19T07:31:00Z')), { zone: 'nba', dernier: false, soiree: '2026-12-19' });
  assert.deepEqual(zoneDuelAuto(T('2026-12-19T10:31:00Z')), { zone: 'nba', dernier: true, soiree: '2026-12-19' });
  assert.equal(zoneDuelAuto(T('2026-12-19T07:30:00Z')), null);                              // pas la bonne minute
  assert.equal(zoneDuelAuto(T('2026-12-19T07:01:00Z')), null);                              // 8 h 01 : trop tôt
  assert.equal(zoneDuelAuto(T('2026-12-19T11:01:00Z')), null);                              // 12 h 01 : trop tard
  assert.deepEqual(zoneDuelAuto(T('2026-12-18T22:31:00Z')), { zone: 'europe', dernier: false, soiree: '2026-12-18' });
  assert.deepEqual(zoneDuelAuto(T('2026-12-19T00:31:00Z')), { zone: 'europe', dernier: true, soiree: '2026-12-18' });   // 1 h 31 : encore la soirée du 18
  assert.equal(zoneDuelAuto(T('2026-12-19T01:01:00Z')), null);
  // heure d'été : 8 h 31 à Paris = 6 h 31 UTC
  assert.equal(zoneDuelAuto(T('2026-05-12T06:31:00Z')).zone, 'nba');
  assert.equal(zoneDuelAuto(T('2026-05-12T07:31:00Z')).zone, 'nba');
  assert.equal(zoneDuelAuto(T('2026-05-12T09:31:00Z')).dernier, true);                     // 11 h 31 en été = 9 h 31 UTC : le dernier créneau
  assert.equal(zoneDuelAuto(T('2026-05-12T10:01:00Z')), null);
});

test('1087 : les matchs de la soirée (NBA : début + 12 h ; Europe : le jour même, E et U)', () => {
  const n = matchsSoireeDuel(JSON.parse(NBA(['termine', 'a_venir'])), 'nba', '2026-12-19');
  assert.equal(n.length, 2);
  assert.equal(matchsSoireeDuel(JSON.parse(NBA(['termine'])), 'nba', '2026-12-18').length, 0);
  const e = matchsSoireeDuel(JSON.parse(EUR(['termine', 'termine'])), 'europe', '2026-12-18');
  assert.deepEqual(e.map((m) => m.id), ['E2026_990', 'E2026_991']);
  assert.deepEqual(matchsSoireeDuel(null, 'europe', '2026-12-18'), []);
});

test('1087 : la NBA du matin — lancé une seule fois par soirée (état au coffre)', async () => {
  const appels = [];
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body) }); return new Response(null, { status: 204 }); };
  const env = { GH_TOKEN: 'g', COFFRE: coffre({ 'site/algo/nba.json': NBA(['termine', 'termine']) }) };
  assert.equal(await videoDuelAuto(env, T('2026-12-19T07:31:00Z')), 'lancee');
  assert.match(appels[0].u, /\/actions\/workflows\/basket_duel\.yml\/dispatches$/);
  assert.deepEqual(appels[0].corps, { ref: 'main', inputs: { match: '', joueur1: '', joueur2: '', auto: 'nba', soiree: '2026-12-19' } });
  assert.deepEqual(JSON.parse(env.COFFRE.m.get(DUEL_AUTO)).nba.soiree, '2026-12-19');
  assert.equal(await videoDuelAuto(env, T('2026-12-19T08:01:00Z')), 'deja');
  assert.equal(await videoDuelAuto(env, T('2026-12-19T10:31:00Z')), 'deja');
  assert.equal(appels.length, 1);
  // le lendemain : une nouvelle soirée
  assert.equal(await videoDuelAuto(env, T('2026-12-20T07:31:00Z')), 'pas_de_match');
  assert.equal(await videoDuelAuto(env, Date.now()), 'deja');                              // l'horloge fixée : 19/12, 8 h 31
});

test('1087 : Europe le soir — on attend que tous les matchs soient finis, sauf au dernier créneau', async () => {
  const appels = [];
  globalThis.fetch = async (u, o) => { appels.push(JSON.parse(o.body)); return new Response(null, { status: 204 }); };
  const env = { GH_TOKEN: 'g', COFFRE: coffre({ 'site/algo/basket.json': EUR(['termine', 'a_venir']) }) };
  assert.equal(await videoDuelAuto(env, T('2026-12-18T22:31:00Z')), 'attente');
  assert.equal(await videoDuelAuto(env, T('2026-12-18T23:31:00Z')), 'attente');
  assert.equal(appels.length, 0);
  assert.equal(await videoDuelAuto(env, T('2026-12-19T00:31:00Z')), 'lancee');            // 1 h 31 : le dernier créneau
  assert.deepEqual(appels[0].inputs, { match: '', joueur1: '', joueur2: '', auto: 'europe', soiree: '2026-12-18' });
  // la NBA garde son propre état
  env.COFFRE.m.set('site/algo/nba.json', NBA(['termine']));
  assert.equal(await videoDuelAuto(env, T('2026-12-19T07:31:00Z')), 'lancee');
  const e = JSON.parse(env.COFFRE.m.get(DUEL_AUTO));
  assert.equal(e.europe.soiree, '2026-12-18');
  assert.equal(e.nba.soiree, '2026-12-19');
  // aucun match fini : rien
  const env2 = { GH_TOKEN: 'g', COFFRE: coffre({ 'site/algo/basket.json': EUR(['a_venir', 'a_venir']) }) };
  assert.equal(await videoDuelAuto(env2, T('2026-12-19T00:31:00Z')), 'pas_fini');
});

test('1087 : sans jeton rien ne part ; un refus de GitHub ne note pas la soirée', async () => {
  let n = 0;
  globalThis.fetch = async () => { n++; return new Response('non', { status: 422 }); };
  assert.equal(await videoDuelAuto({ COFFRE: coffre() }, T('2026-12-19T07:31:00Z')), 'sans_jeton');
  assert.equal(n, 0);
  const env = { GH_TOKEN: 'g', COFFRE: coffre({ 'site/algo/nba.json': NBA(['termine']) }) };
  assert.equal(await videoDuelAuto(env, T('2026-12-19T07:31:00Z')), 'refus_422');
  assert.equal(env.COFFRE.m.has(DUEL_AUTO), false);
  globalThis.fetch = async () => { n++; return new Response(null, { status: 204 }); };
  assert.equal(await videoDuelAuto(env, T('2026-12-19T08:01:00Z')), 'lancee');            // réessayé 30 minutes plus tard
  assert.equal(await videoDuelAuto(env, T('2026-12-19T07:45:00Z')), 'hors_creneau');
});
