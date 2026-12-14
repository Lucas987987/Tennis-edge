// Paquet 988 : scores en direct des Coupes d'Europe (noms ESPN gardés tels quels, comme les ids de foot/previsions_foot.py).
import test from 'node:test';
import assert from 'node:assert/strict';
import { lireTableauFoot, LIGUES_ESPN_FOOT, COUPES_FOOT } from './worker.js';

const ev = (h, a, sh, sa, state = 'in') => ({ competitions: [{ date: '2026-12-09T20:00Z', status: { type: { state, shortDetail: "67'" } },
  competitors: [{ homeAway: 'home', score: String(sh), team: { displayName: h } }, { homeAway: 'away', score: String(sa), team: { displayName: a } }] }] });

test('988 : coupes — noms ESPN tels quels, sans table', () => {
  assert.equal(LIGUES_ESPN_FOOT.CL, 'uefa.champions');
  assert.ok(COUPES_FOOT.has('ECL'));
  const o = lireTableauFoot({ events: [ev('Paris Saint-Germain', 'Bayern Munich', 1, 0)] }, 'CL', null);
  assert.deepEqual(o['CL:2026-12-09:Paris Saint-Germain:Bayern Munich'], { a: 1, b: 0, etat: 'live', detail: "67'" });
});

test('988 : championnat — toujours par la table des noms', () => {
  const o = lireTableauFoot({ events: [ev('Paris Saint-Germain', 'Lens', 2, 2, 'post')] }, 'F1', { F1: { 'Paris Saint-Germain': 'Paris SG', Lens: 'Lens' } });
  assert.deepEqual(Object.keys(o), ['F1:2026-12-09:Paris SG:Lens']);
  assert.deepEqual(lireTableauFoot({ events: [ev('Inconnu', 'Lens', 1, 1)] }, 'F1', { F1: { Lens: 'Lens' } }), {});
});
