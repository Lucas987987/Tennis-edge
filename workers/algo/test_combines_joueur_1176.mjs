// 1176 : les combinés NBA lisent le % « au moins N » propre au joueur (j.t), comme sa fiche ; sinon la table commune.
// Horloge FIXÉE (règle des tests node du dépôt).
import assert from 'node:assert/strict';
import * as C from './combines.js';

const vraiNow = Date.now;
Date.now = () => Date.parse('2026-12-27T18:00:00Z');
const Q = { points: { loi: 'empirique', table: [[10, 0.99, 0.98, 0.97, 0.95, 0.93, 0.9, 0.87, 0.83, 0.78, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1], [20, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0.97, 0.95, 0.92, 0.9, 0.86, 0.82, 0.78, 0.74, 0.7, 0.62, 0.5, 0.42, 0.35, 0.27, 0.2, 0.15]] } };
const t = Array.from({ length: 45 }, (_, i) => Math.max(0, 1 - i / 40));
const M = { id: 'N2026_1', statut: 'a_venir', debut: '2026-12-28T00:30:00Z', p_dom: 62, dom: { code: 'OKC', nom: 'A' }, ext: { code: 'DET', nom: 'B' },
  joueurs: { dom: [{ id: 'N:1', nom: 'Joueur A', s: { minutes: [34, 30, 38, 1], points: [20, 14, 27, 1] }, t: { points: t } },
                   { id: 'N:2', nom: 'Joueur B', s: { minutes: [34, 30, 38, 1], points: [20, 14, 27, 1] } }], ext: [] } };
const a = C.elementNba(M, { t: 'joueur', camp: 0, id: 'N:1', s: 'points', n: 20 }, Q);
assert.equal(a.p, t[19], 'table propre au joueur');
const a2 = C.elementNba(M, { t: 'joueur', camp: 0, id: 'N:1', s: 'points', n: 20, sens: -1 }, Q);
assert.ok(Math.abs(a2.p - (1 - t[19])) < 1e-12, 'moins de');
const b = C.elementNba(M, { t: 'joueur', camp: 0, id: 'N:2', s: 'points', n: 20 }, Q);
assert.ok(Math.abs(b.p - 0.5) < 1e-12, 'sans table propre : la table commune');
const c = C.elementNba(M, { t: 'joueur', camp: 0, id: 'N:1', s: 'points', n: 99 }, Q);
assert.ok(c && c.p !== undefined, 'au-delà de la table propre : la table commune');
Date.now = vraiNow;
console.log('test_combines_joueur_1176 : ok');
