// Paquet 642 — notification gratuite des matchs offerts du jour : comptes gratuits confirmés et Plus, une fois par jour,
// de 8 h à 13 h (Paris), seulement quand le match du jour du jour est publié ; les favoris restent réservés à Plus.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { cookieSession } from './comptes.js';
import * as N from './notifs.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com';
const ID = 'a'.repeat(64), ID2 = 'b'.repeat(64);
function r2() {
  const m = new Map(), v = new Map();
  return {
    m,
    get: async (k) => (m.has(k) ? { body: m.get(k), etag: 'e' + (v.get(k) || 0), text: async () => m.get(k) } : null),
    put: async (k, x, o = {}) => {
      if (o.onlyIf && o.onlyIf.etagMatches && o.onlyIf.etagMatches !== 'e' + (v.get(k) || 0)) return null;
      m.set(k, String(x)); v.set(k, (v.get(k) || 0) + 1); return { key: k };
    },
    delete: async (k) => { m.delete(k); v.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }),
  };
}
// Un « téléphone » : ses clés de réception, et le déchiffrement du message (RFC 8291) pour vérifier ce qui part.
async function telephone(n = 1) {
  const p = await crypto.subtle.generateKey({ name: 'ECDH', namedCurve: 'P-256' }, true, ['deriveBits']);
  const pub = new Uint8Array(await crypto.subtle.exportKey('raw', p.publicKey)), auth = crypto.getRandomValues(new Uint8Array(16));
  return { prive: p.privateKey, pub, auth, appareil: { endpoint: `https://fcm.googleapis.com/fcm/send/tel${n}`, keys: { p256dh: N.b64u(pub), auth: N.b64u(auth) } } };
}
async function hkdf(sel, ikm, info, n) {
  const k = await crypto.subtle.importKey('raw', ikm, 'HKDF', false, ['deriveBits']);
  return new Uint8Array(await crypto.subtle.deriveBits({ name: 'HKDF', hash: 'SHA-256', salt: sel, info }, k, n * 8));
}
async function dechiffrer(tel, corps) {
  const te = new TextEncoder(), sel = corps.slice(0, 16), rs = new DataView(corps.buffer, corps.byteOffset + 16, 4).getUint32(0);
  const idlen = corps[20], asPub = corps.slice(21, 21 + idlen), ct = corps.slice(21 + idlen);
  assert.equal(rs, 4096); assert.equal(idlen, 65);
  const asCle = await crypto.subtle.importKey('raw', asPub, { name: 'ECDH', namedCurve: 'P-256' }, false, []);
  const partage = new Uint8Array(await crypto.subtle.deriveBits({ name: 'ECDH', public: asCle }, tel.prive, 256));
  const ikm = await hkdf(tel.auth, partage, N.concat(te.encode('WebPush: info\0'), tel.pub, asPub), 32);
  const cek = await hkdf(sel, ikm, te.encode('Content-Encoding: aes128gcm\0'), 16), nonce = await hkdf(sel, ikm, te.encode('Content-Encoding: nonce\0'), 12);
  const aes = await crypto.subtle.importKey('raw', cek, 'AES-GCM', false, ['decrypt']);
  const clair = new Uint8Array(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: nonce }, aes, ct));
  assert.equal(clair[clair.length - 1], 2);
  return JSON.parse(new TextDecoder().decode(clair.slice(0, -1)));
}
function monde() {
  N.viderVapidMemoire(); N.viderSiteMemoire();
  const C = r2(), envois = [], tels = new Map();
  let refus = new Set();
  globalThis.fetch = async (u, o) => {
    u = String(u);
    if (u.startsWith('https://fcm.googleapis.com/')) {
      envois.push({ u, o, corps: new Uint8Array(o.body) });
      return new Response('', { status: refus.has(u) ? 410 : 201 });
    }
    if (u.startsWith('https://api.brevo.com/')) return new Response('{}', { status: 201 });
    return new Response('x', { status: 404 });
  };
  return { env: { CLE_PRIVEE: CLE, COFFRE: C }, C, envois, tels, refuser: (u) => refus.add(u) };
}
async function compte(env, id, plus = true, extra = {}) {
  const u = { id, email: id.slice(0, 3) + '@x.fr', verifie: true, v: 0, lang: 'fr', acces: plus ? { formule: 'illimite', jusqu_au: null } : { formule: null, jusqu_au: null }, ...extra };
  await env.COFFRE.put(`comptes/u/${id}.json`, JSON.stringify(u));
  return (await cookieSession(env, u)).split(';')[0];
}
const post = (chemin, corps, c) => new Request(SITE + chemin, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE, Cookie: c }, body: JSON.stringify(corps) });
const lireR2 = async (C, k) => JSON.parse(C.m.get(k));

const SITEO = { match_du_jour: { jour: '2026-11-26', uid: 'm1' }, match_offert: { jour: '2026-11-26', uid: 'm2' },
  matchs: [{ uid: 'm1', home: 'Jannik Sinner', away: 'Carlos Alcaraz', debut_utc: '2026-11-26T14:00:00+00:00', meilleur_des: 3, p_home: 0.62 },
    { uid: 'm2', home: 'Iga Swiatek', away: 'Coco Gauff', debut_utc: '2026-11-26T18:30:00+00:00', meilleur_des: 3, p_home: 0.6 },
    { uid: 'm3', home: 'Xavier Un', away: 'Yann Deux', debut_utc: '2026-11-26T15:00:00+00:00', meilleur_des: 3, p_home: 0.5 }] };

test('642 : compte gratuit confirmé — abonnement accepté, message du matin des matchs offerts, favoris jamais', async () => {
  const { env, C, envois } = monde();
  C.m.set('site/algo/site.json', JSON.stringify(SITEO));
  const tel = await telephone(1), tel2 = await telephone(2);
  const libre = await compte(env, ID2, false, { favoris: { joueurs: ['Carlos Alcaraz'], matchs: [] } });
  let r = await worker.fetch(post('/compte/api/push', { appareil: tel.appareil }, libre), env);
  assert.equal(r.status, 200);
  assert.equal((await dechiffrer(tel, envois[0].corps)).texte, 'Notifications activées : chaque matin, les matchs offerts du jour.');
  const plus = await compte(env, ID, true, { lang: 'en' });
  await worker.fetch(post('/compte/api/push', { appareil: tel2.appareil }, plus), env);
  envois.length = 0;
  await N.notifsMatin(env, Date.parse('2026-11-26T07:17:00Z'));                 // favori d'un compte gratuit : rien
  assert.equal(envois.length, 0);
  assert.equal((await N.notifsOfferts(env, Date.parse('2026-11-26T06:07:00Z'))).heure, true);   // 7 h à Paris : trop tôt
  const x = await N.notifsOfferts(env, Date.parse('2026-11-26T08:07:00Z'));
  assert.equal(x.envoyes, 2);
  const fr = await dechiffrer(tel, envois.find((e) => e.u.endsWith('tel1')).corps);
  assert.equal(fr.titre, '🎁 Les 2 matchs offerts du jour');
  assert.equal(fr.texte, "Jannik Sinner – Carlos Alcaraz à 15 h 00 · Iga Swiatek – Coco Gauff à 19 h 30. Le % de l'algo est ouvert à tous.");
  assert.equal(fr.tag, 'gsa-offerts');
  assert.equal(fr.libre, undefined);
  const en = await dechiffrer(tel2, envois.find((e) => e.u.endsWith('tel2')).corps);
  assert.equal(en.titre, "🎁 Today's 2 free matches");
  assert.ok(en.texte.includes('at 15:00') && !en.texte.includes('Xavier'));
  assert.equal((await N.notifsOfferts(env, Date.parse('2026-11-26T09:07:00Z'))).deja, true);   // une fois par jour
});

test('642 : attend que le match du jour soit publié ; matchs commencés écartés ; compte non confirmé jamais', async () => {
  const { env, C, envois } = monde();
  C.m.set('site/algo/site.json', JSON.stringify({ ...SITEO, match_du_jour: { jour: '2026-11-25', uid: 'm1' } }));
  const tel = await telephone(1);
  const c = await compte(env, ID2, false);
  await worker.fetch(post('/compte/api/push', { appareil: tel.appareil }, c), env);
  envois.length = 0;
  assert.equal((await N.notifsOfferts(env, Date.parse('2026-11-26T08:07:00Z'))).attente, true);
  C.m.set('site/algo/site.json', JSON.stringify(SITEO));
  N.viderSiteMemoire();
  const u = JSON.parse(C.m.get(`comptes/u/${ID2}.json`)); u.verifie = false; C.m.set(`comptes/u/${ID2}.json`, JSON.stringify(u));
  assert.equal((await N.notifsOfferts(env, Date.parse('2026-11-26T14:30:00Z'))).heure, true);   // 15 h 30 : trop tard
  const r = await N.notifsOfferts(env, Date.parse('2026-11-26T12:07:00Z'));
  assert.equal(r.envoyes, 0);                                                    // plus confirmé : rien
  u.verifie = true; C.m.set(`comptes/u/${ID2}.json`, JSON.stringify(u));
  const E = JSON.parse(C.m.get(N.ETAT_R2)); delete E.offerts; C.m.set(N.ETAT_R2, JSON.stringify(E));
  const S2 = JSON.parse(JSON.stringify(SITEO)); S2.matchs[0].debut_utc = '2026-11-26T10:00:00+00:00';   // match du jour déjà commencé
  C.m.set('site/algo/site.json', JSON.stringify(S2));
  await N.notifsOfferts(env, Date.parse('2026-11-26T12:07:00Z'));
  assert.equal(envois.length, 1);
  const m = await dechiffrer(tel, envois[0].corps);
  assert.equal(m.titre, '🎁 Le match offert du jour');
  assert.equal(m.texte, "Iga Swiatek – Coco Gauff à 19 h 30. Le % de l'algo est ouvert à tous.");
});
