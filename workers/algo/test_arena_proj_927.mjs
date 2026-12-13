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

// 931 : index des choix, jugement du mois, notifications, classement
import { quotidienProj, classementProj, majIndexProj, cleProjChoix, PROJ_SEUIL, pseudoParDefaut as pseudoParDefautT } from './arena.js';
function coffreEtag(init = {}) {
  const m = new Map(Object.entries(init).map(([k, v]) => [k, JSON.stringify(v)]));
  let n = 0; const et = new Map();
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k), etag: et.get(k) || 'e0' } : null),
    put: async (k, v, o) => { if (o && o.onlyIf && o.onlyIf.etagMatches !== (et.get(k) || 'e0')) return null; m.set(k, String(v)); et.set(k, 'e' + (++n)); return {}; } };
}
test('931 : jugement une seule fois, bilan du mois, notifications seulement le jour', async () => {
  const C = coffreEtag({ [CLE_PROJ]: { questions: Q } });
  await majIndexProj({ COFFRE: C }, 'pj:B:N:2', 'u1', { c: 'plus', v: 20.3, p: 'Ana' });
  await majIndexProj({ COFFRE: C }, 'pj:B:N:2', 'u2', { c: 'moins', v: 20.3, p: 'Bob' });
  await majIndexProj({ COFFRE: C }, 'pj:C:N:3', 'u1', { c: 'plus', v: 18, p: 'Ana' });
  assert.deepEqual(Object.keys(JSON.parse(C.m.get(cleProjChoix('pj:B:N:2')))), ['u1', 'u2']);
  const envoyes = [];
  const pousser = async (env, E) => { envoyes.push(...E); return E.length; };
  const midi = Date.UTC(2026, 11, 14, 11);
  const r = await quotidienProj({ COFFRE: C }, midi, pousser);
  assert.equal(r.envois, 3);
  assert.deepEqual(envoyes.map((x) => [x.id, x.msg.titre.slice(0, 1)]), [['u1', '✅'], ['u2', '❌'], ['u1', '=']]);
  assert.ok(envoyes[0].msg.texte.startsWith('J2 : 25 points (ta ligne : 20,3, tu avais dit plus)'));
  const M = JSON.parse(C.m.get('arena/proj_mois/2026-12.json'));
  assert.deepEqual(M.joueurs, { u1: { p: 'Ana', n: 1, bons: 1 }, u2: { p: 'Bob', n: 1, bons: 0 } });   // égalité : ne compte pas
  assert.deepEqual(M.q, ['pj:B:N:2', 'pj:C:N:3']);
  envoyes.length = 0;
  assert.equal((await quotidienProj({ COFFRE: C }, midi, pousser)).envois, 0);                  // jamais deux fois
  const C2 = coffreEtag({ [CLE_PROJ]: { questions: Q }, [cleProjChoix('pj:B:N:2')]: { u1: { c: 'plus', v: 20.3 } } });
  const r2 = await quotidienProj({ COFFRE: C2 }, Date.UTC(2026, 11, 14, 2), pousser);           // 3 h à Paris : rien (ni jugé, ni perdu)
  assert.equal(r2.nuit, true); assert.equal(envoyes.length, 0); assert.ok(!C2.m.has('arena/proj_etat.json'));
  const r3 = await quotidienProj({ COFFRE: C2 }, Date.UTC(2026, 11, 14, 8), pousser);           // 9 h : jugé et notifié
  assert.equal(r3.envois, 1); assert.equal(envoyes.length, 1);
  C2.m.set('arena/proj_etat.json', JSON.stringify({ faits: {} }));                                // état perdu : jamais compté deux fois
  await quotidienProj({ COFFRE: C2 }, Date.UTC(2026, 11, 14, 9), pousser);
  assert.deepEqual(JSON.parse(C2.m.get('arena/proj_mois/2026-12.json')).joueurs.u1, { p: pseudoParDefautT('u1'), n: 1, bons: 1 });
});
test('931 : classement du mois, seuil', () => {
  const J = {};
  for (let i = 0; i < 12; i++) J['u' + i] = { p: 'P' + i, n: PROJ_SEUIL + (i % 3), bons: i };
  J.petit = { p: 'Petit', n: 3, bons: 3 };
  const c = classementProj({ joueurs: J }, 'u11');
  assert.equal(c.top.length, 10); assert.equal(c.top[0].p, 'P11'); assert.equal(c.moi.rang, 1);
  assert.ok(!c.top.some((x) => x.p === 'Petit')); assert.equal(c.joueurs, 13);
  assert.equal(classementProj(null).top.length, 0);
});
