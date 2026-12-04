// Paquet 689 — « Humains contre l'algo » : la majorité des joueurs contre l'algo sur les mêmes matchs du défi, chaque mois.
import test from 'node:test';
import assert from 'node:assert/strict';
import { humainsContreAlgo, majHumains, texteHumainsMois, cleHumains, cleFoule, classer } from './arena.js';

test('689 : majorité contre algo, 50/50 et matchs sans vote mis à part', () => {
  const L = [{ gagnant: 'home', algo: 'home', f: { h: 3, a: 1 } }, { gagnant: 'away', algo: 'home', f: { h: 1, a: 4 } },
    { gagnant: 'home', algo: 'away', f: { h: 2, a: 2 } }, { gagnant: 'home', algo: 'home', f: null }, { gagnant: 'home', algo: 'home', annule: true, f: { h: 1, a: 0 } }];
  assert.deepEqual(humainsContreAlgo(L), { matchs: 2, votes: 9, foule: 2, algo: 1, egalites: 1 });
});

test('689 : calcul du mois depuis les fichiers de foule, et le post du canal', async () => {
  const m = new Map([[cleFoule('a'), JSON.stringify({ h: 5, a: 1 })], [cleFoule('b'), JSON.stringify({ h: 0, a: 3 })]]);
  const env = { COFFRE: { get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, x) => { m.set(k, String(x)); } } };
  const passes = { a: { jour: '2026-12-02', gagnant: 'home', algo: 'away' }, b: { jour: '2026-12-03', gagnant: 'home', algo: 'home' }, c: { jour: '2026-11-30', gagnant: 'home', algo: 'home' } };
  const H = await majHumains(env, passes, '2026-12', Date.parse('2026-12-04T08:00:00Z'));
  assert.equal(H.matchs, 2); assert.equal(H.foule, 1); assert.equal(H.algo, 1); assert.equal(H.defi, 2);
  assert.ok(m.has(cleHumains('2026-12')));
  const t = texteHumainsMois(H, { en_course: 4, battent_tous: 1, algo: { bons: 7, n: 10 } });
  assert.match(t, /Humains contre l'algo · décembre/); assert.match(t, /La majorité des joueurs : 1\/2 · l'algo : 1\/2/); assert.match(t, /arena\?source=x/);
  const vide = texteHumainsMois({ mois: '2026-11', matchs: 0 }, { algo: { bons: 7, n: 10 } });
  assert.match(vide, /Personne ne l'a encore défié/); assert.match(vide, /L'algo : 7\/10/);
  for (const x of [t, vide]) for (const mot of ['cote', 'pari', 'marché', 'value']) assert.ok(!x.includes(mot), mot);
});

test('689 : « battent_tous » compte aussi les joueurs sous le seuil', () => {
  const passes = { u1: { jour: '2026-12-01', gagnant: 'home', algo: 'away' }, u2: { jour: '2026-12-01', gagnant: 'away', algo: 'away' } };
  const J = [{ id: 'x', choix: { u1: { c: 'home' }, u2: { c: 'away' } } }, { id: 'y', choix: { u1: { c: 'away' } } }];
  const c = classer(J, passes, '2026-12');
  assert.equal(c.battent_tous, 1); assert.equal(c.battent, 0);
});

test('690 : les IA sont classées mais ni gagnantes du lot, ni comptées parmi les humains', () => {
  const passes = {}; const ch = {}; const chh = {};
  for (let i = 0; i < 30; i++) { passes['u' + i] = { jour: '2026-12-01', gagnant: 'home', algo: i < 20 ? 'home' : 'away' }; ch['u' + i] = { c: 'home' }; chh['u' + i] = { c: i < 25 ? 'home' : 'away' }; }
  const c = classer([{ id: 'ia_haiku', ia: true, pseudo: '🤖 Haiku', choix: ch }, { id: 'h', choix: chh }], passes, '2026-12');
  assert.equal(c.joueurs.length, 2); assert.equal(c.joueurs[0].ia, true);      // l'IA est classée (30/30)
  assert.equal(c.gagnant.id, 'h');                                             // le lot va au meilleur humain qui bat l'algo
  assert.equal(c.en_course, 1); assert.equal(c.battent, 1); assert.equal(c.battent_tous, 1);
});
