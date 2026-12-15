// 1010 : un seul essai offert par appareil et connexion (empreinte HMAC de l'IP et du navigateur, jamais stockés en clair).
import assert from 'node:assert/strict';
import { empreinteReseau, essaiDejaPris, noterReseau, lireReseau, ESSAI_RESEAU_J } from './comptes.js';

const store = new Map();
const env = { CLE_PRIVEE: 'cle-de-test', COFFRE: {
  async get(k) { return store.has(k) ? { text: async () => store.get(k) } : null; },
  async put(k, v) { store.set(k, v); } } };
const req = (ip, ua) => ({ headers: new Map([['CF-Connecting-IP', ip], ['User-Agent', ua]].filter(([, v]) => v != null)) });

const a = await empreinteReseau(req('203.0.113.7', 'Mozilla/5.0 (Android 14)'), env);
const b = await empreinteReseau(req('203.0.113.7', 'Mozilla/5.0 (Android 14)'), env);
const c = await empreinteReseau(req('203.0.113.8', 'Mozilla/5.0 (Android 14)'), env);
assert.ok(a && a.length === 16 && a === b && a !== c);
assert.ok(!a.includes('203') && !JSON.stringify(a).includes('Android'));
assert.equal(await empreinteReseau(req(null, 'x'), env), null);

const u1 = { id: 'u1', email: 'jean.dupont@example.com', reseau: a, essai_le: new Date().toISOString() };
await noterReseau(env, u1);
const u2 = { id: 'u2', email: 'jean2@example.com', reseau: a };
const d = await essaiDejaPris(env, u2);
assert.ok(d && d.id === 'u1');
assert.ok(!JSON.stringify(await lireReseau(env, a)).includes('jean.dupont@example.com'));   // e-mail masqué
assert.equal(await essaiDejaPris(env, { id: 'u3', reseau: c }), null);                       // autre connexion
assert.equal(await essaiDejaPris(env, u1), null);                                           // soi-même
assert.equal(await essaiDejaPris({ ...env, ESSAI_PAR_APPAREIL: '0' }, u2), null);           // interrupteur
const vieux = { id: 'u4', email: 'x@example.com', reseau: c, essai_le: new Date(Date.now() - (ESSAI_RESEAU_J + 1) * 864e5).toISOString() };
await noterReseau(env, vieux);
assert.equal(await essaiDejaPris(env, { id: 'u5', reseau: c }), null);                       // essai trop ancien
console.log('test_essai_reseau_1010 : ok');
