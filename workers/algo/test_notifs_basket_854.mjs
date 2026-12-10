// Paquet 854 — alertes des équipes et joueurs suivis au basket (favoris « bk: »), une fois par jour de Paris.
import test from 'node:test';
import assert from 'node:assert/strict';
import { lignesBasket, notifsBasket, nomJoueurBk, ETAT_BASKET_R2, INDEX_R2 } from './notifs.js';

const T0 = Date.UTC(2026, 11, 11, 9, 7);                                       // 10 h 07 à Paris
const M = [
  { id: 'E2026_150', comp: 'E', statut: 'a_venir', debut: '2026-12-11T19:15Z', p_dom: 93.6,
    dom: { code: 'OLY', nom: 'OLYMPIACOS PIRAEUS', usuel: 'Olympiacos' }, ext: { code: 'ASV', nom: 'LDLC ASVEL VILLEURBANNE', usuel: 'ASVEL' },
    joueurs: { dom: [{ id: 'E:P003469', nom: 'VEZENKOV, SASHA', s: { points: [20.2, 10, 26.8, 0] } }], ext: [] } },
  { id: 'N2026_1', comp: 'N', statut: 'a_venir', debut: '2026-12-12T00:30Z', p_dom: 41.0,
    dom: { code: 'BOS', nom: 'Boston Celtics' }, ext: { code: 'SA', nom: 'San Antonio Spurs' }, joueurs: { dom: [], ext: [] } },
  { id: 'E2026_160', comp: 'E', statut: 'a_venir', debut: '2026-12-16T19:15Z', p_dom: 50, dom: { code: 'OLY', nom: 'X' }, ext: { code: 'MAD', nom: 'Y' } },
  { id: 'E2026_140', comp: 'E', statut: 'termine', debut: '2026-12-11T08:00Z', p_dom: 50, dom: { code: 'OLY', nom: 'X' }, ext: { code: 'MAD', nom: 'Y' } },
];

test('854 : les lignes du message (équipes avec le %, joueurs ; points attendus pour Plus)', () => {
  const favs = new Set(['bk:eq:E:ASV', 'bk:eq:N:SA', 'bk:j:E:P003469', 'Sinner']);
  const L = lignesBasket(M, favs, false, 'fr', T0);
  assert.deepEqual(L, ["ASVEL – Olympiacos à 20 h 15 (l'algo : ASVEL 6 %)", 'Sasha Vezenkov (Olympiacos) contre ASVEL à 20 h 15',
    "San Antonio Spurs – Boston Celtics à 01 h 30 (l'algo : San Antonio Spurs 59 %)"]);
  const P = lignesBasket(M, new Set(['bk:j:E:P003469']), true, 'en', T0);
  assert.deepEqual(P, ['Sasha Vezenkov (Olympiacos) vs ASVEL at 20:15: 20.2 points expected']);
  assert.deepEqual(lignesBasket(M, new Set(['bk:eq:E:MAD']), true, 'fr', T0), []);   // le 16/12 : hors des 20 heures ; le terminé : non
  assert.equal(nomJoueurBk('DE COLO, NANDO'), 'Nando De Colo');
  for (const l of [...L, ...P]) assert.ok(!/co[t]e|pa[r]i\b|march[ée]/i.test(l), l);
});

function coffre(docs = {}) {
  const m = new Map(Object.entries(docs).map(([k, v]) => [k, JSON.stringify(v)]));
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k), etag: 'e' } : null), put: async (k, v) => { m.set(k, String(v)); } };
}

test('854 : une fois par jour, de 9 h à 14 h, seulement si quelqu\'un suit le basket, après la page du matin', async () => {
  assert.equal((await notifsBasket({ COFFRE: coffre() }, Date.UTC(2026, 11, 11, 6, 0))).heure, true);
  assert.equal((await notifsBasket({ COFFRE: coffre({ [INDEX_R2]: { u: { a: { j: ['Sinner'], a: [{}] } } } }) }, T0)).rien, true);
  const idx = { [INDEX_R2]: { u: { a: { j: ['bk:eq:E:ASV'], a: [{}], lang: 'fr' } } } };
  assert.equal((await notifsBasket({ COFFRE: coffre({ ...idx, [ETAT_BASKET_R2]: { jour: '2026-12-11' } }) }, T0)).deja, true);
  const vieux = { 'site/algo/basket.json': { genere_le: '2026-12-10T06:30Z', matchs: M } };
  assert.equal((await notifsBasket({ COFFRE: coffre({ ...idx, ...vieux }) }, T0)).attente, true);
});
