// Paquet 978 — page des comptes : les comptes désactivés (adresse jetable) ne sont plus listés ni comptés ;
// « payant » = au moins une facture (un test « sans facture » ne compte pas).
import test from 'node:test';
import assert from 'node:assert/strict';
import { listeComptes } from './comptes.js';

function r2() {
  const m = new Map();
  return {
    m,
    get: async (k) => (m.has(k) ? { text: async () => m.get(k), etag: 'e', size: m.get(k).length } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; },
    delete: async (k) => { m.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }),
  };
}

test('978 : désactivés retirés de la liste, payant = facture', async () => {
  const C = r2();
  const env = { COFFRE: C, CLE_PRIVEE: 'k'.repeat(40) };
  const put = (u) => C.m.set(`comptes/u/${u.id}.json`, JSON.stringify(u));
  const cree = new Date().toISOString();
  put({ id: 'a1', email: 'h4@securemail.edu.pl', verifie: true, cree, desactive: { le: cree, raison: 'adresse jetable' } });
  put({ id: 'a2', email: 'vrai@gmail.com', verifie: true, cree, factures: ['2026-001'], acces: { formule: 'mois', jusqu_au: '2099-01-01', paye: true } });
  put({ id: 'a3', email: 'test@gmail.com', verifie: true, cree, acces: { formule: 'mois', jusqu_au: '2099-01-01', paye: true, sans_facture: true } });
  put({ id: 'a4', email: 'gratuit@gmail.com', verifie: true, cree });
  const info = {};
  const L = await listeComptes(env, info);
  assert.equal(info.desactives, 1);
  assert.deepEqual(L.map((c) => c.email).sort(), ['gratuit@gmail.com', 'test@gmail.com', 'vrai@gmail.com']);
  assert.deepEqual(L.filter((c) => c.paye_reel).map((c) => c.email), ['vrai@gmail.com']);
  assert.ok(C.m.has('comptes/u/a1.json'));                       // gardé au coffre : réinscription toujours refusée
});
