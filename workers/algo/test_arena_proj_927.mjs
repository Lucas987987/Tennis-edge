// Paquet 927 — « Bats la projection » : jugement, bilan, vue (question ouverte, en cours, récents).
import test from 'node:test';
import assert from 'node:assert/strict';
import { jugerProj, bilanProj, vueProj, apiArena, CLE_PROJ } from './arena.js';

const T0 = Date.UTC(2026, 11, 14, 12);
const Q = [
  { id: 'pj:A:N:1', jour: '2026-12-15', debut: '2026-12-15T00:30Z', nom: 'J1', equipe: 'E1', adv: 'E2', stat: 'points', v: 24.5 },
  { id: 'pj:B:N:2', jour: '2026-12-13', debut: '2026-12-13T01:00Z', nom: 'J2', v: 20.3, reel: 25 },
  { id: 'pj:C:N:3', jour: '2026-12-12', debut: '2026-12-12T01:00Z', nom: 'J3', v: 18, reel: 18 },
  { id: 'pj:D:N:4', jour: '2026-12-11', debut: '2026-12-11T01:00Z', nom: 'J4', v: 18, annule: true },
  { id: 'pj:E:N:5', jour: '2026-12-14', debut: '2026-12-14T11:00Z', nom: 'J5', v: 12 }];

test('927 : jugement sur la valeur montrée au choix', () => {
  assert.equal(jugerProj({ c: 'plus', v: 20.3 }, Q[1]), 'bon');
  assert.equal(jugerProj({ c: 'moins', v: 20.3 }, Q[1]), 'rate');
  assert.equal(jugerProj({ c: 'plus', v: 26 }, Q[1]), 'rate');                // la projection avait bougé : sa valeur à lui
  assert.equal(jugerProj({ c: 'plus', v: 18 }, Q[2]), 'egal');
  assert.equal(jugerProj({ c: 'plus', v: 18 }, Q[3]), null);
  assert.equal(jugerProj({ c: 'plus', v: 24.5 }, Q[0]), null);
  assert.deepEqual(bilanProj({ 'pj:B:N:2': { c: 'plus', v: 20.3 }, 'pj:C:N:3': { c: 'moins', v: 18 }, 'pj:D:N:4': { c: 'plus', v: 18 } }, Q), { n: 1, bons: 1 });
});

test('927 : vue', () => {
  const V = vueProj({ questions: Q }, { 'pj:E:N:5': { c: 'moins', v: 12 }, 'pj:B:N:2': { c: 'plus', v: 20.3 } }, T0);
  assert.equal(V.question.id, 'pj:A:N:1');
  assert.equal(V.question.v, 24.5);
  assert.deepEqual(V.en_cours.map((x) => x.id), ['pj:E:N:5']);
  assert.deepEqual(V.recents.map((x) => x.id), ['pj:B:N:2', 'pj:C:N:3', 'pj:D:N:4']);
  assert.equal(V.recents[0].resultat, 'bon');
  assert.deepEqual(vueProj(null, {}, T0), { question: null, en_cours: [], recents: [], bilan: { n: 0, bons: 0 } });
});

test('927 : GET sans compte, la question seulement', async () => {
  const m = new Map([[CLE_PROJ, JSON.stringify({ questions: Q })]]);
  const env = { COFFRE: { get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async () => null } };
  const r = await apiArena(new Request('https://gamesetalgo.com/arena/api/proj'), env, new URL('https://gamesetalgo.com/arena/api/proj'));
  const o = await r.json();
  assert.equal(o.ok, true);
  assert.equal(o.connecte, false);
  assert.ok(o.question === null || ['pj:A:N:1', 'pj:E:N:5'].includes(o.question.id));            // selon l'heure réelle
});
