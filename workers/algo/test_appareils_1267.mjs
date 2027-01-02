// Paquet 1267 (02/01/2027, Lucas : « est-ce qu'on a des comptes créés plusieurs fois avec le même appareil ? ») : la liste
// de l'admin « 📱 Comptes du même appareil » — groupes d'au moins deux comptes, adresses masquées, empreinte tronquée.
// À lancer avec : node workers/algo/test_appareils_1267.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { comptesMemeAppareil } from './comptes.js';

function coffre(objets) {
  const m = new Map(Object.entries(objets).map(([k, v]) => [k, JSON.stringify(v)]));
  return { get: async (k) => (m.has(k) ? { text: async () => m.get(k), json: async () => JSON.parse(m.get(k)) } : null),
    put: async (k, v) => { m.set(k, String(v)); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter(k => k.startsWith(prefix)).sort().map(key => ({ key })), truncated: false }) };
}

test('1267 : groupes de plusieurs comptes, adresses masquées, supprimés signalés', async () => {
  const env = { COFFRE: coffre({
    'comptes/reseau/ABCDEFGHIJKLMNOP.json': [{ id: 'u1', email: 'a***@x.fr', essai_le: '2026-12-20T10:00:00Z', le: '2026-12-20T10:00:00Z' },
                                             { id: 'u2', email: 'b***@y.fr', essai_le: null, le: '2026-12-22T10:00:00Z' },
                                             { id: 'u3', email: 'c***@z.fr', essai_le: null, le: '2026-12-23T10:00:00Z' }],
    'comptes/reseau/SEUL000000000000.json': [{ id: 'u4', email: 'd***@x.fr', essai_le: '2026-12-21T10:00:00Z', le: '2026-12-21T10:00:00Z' }],
    'comptes/u/u1.json': { id: 'u1', email: 'alice@exemple.fr', cree: '2026-12-20T09:00:00Z', verifie: true, essai_le: '2026-12-20T10:00:00Z' },
    'comptes/u/u2.json': { id: 'u2', email: 'bob@exemple.fr', cree: '2026-12-22T09:00:00Z', verifie: true, factures: [{ n: 1 }] },
  }) };
  const r = await comptesMemeAppareil(env);
  assert.equal(r.empreintes, 2);
  assert.equal(r.groupes.length, 1);
  assert.equal(r.comptes_concernes, 3);
  const g = r.groupes[0];
  assert.equal(g.groupe, 'ABCDEF');
  assert.deepEqual(g.comptes.map(c => c.supprime), [false, false, true]);
  assert.ok(g.comptes[0].essai && !g.comptes[1].essai && g.comptes[1].paye);
  const texte = JSON.stringify(r);
  assert.ok(!texte.includes('alice@exemple.fr') && !texte.includes('bob@exemple.fr') && !texte.includes('ABCDEFGHIJKLMNOP'));
});
