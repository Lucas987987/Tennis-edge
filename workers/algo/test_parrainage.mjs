// Paquet 573 — parrainage : code au hasard pour chaque compte confirmé, lien /?parrain=…, une semaine Plus pour chacun
// quand le filleul confirme son adresse, jamais soi-même, au plus 5 récompenses par mois, code effacé avec le compte.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { PARRAIN_MAX_MOIS, offrirJours, CODE_PARRAIN } from './comptes.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com';
function r2() {
  const m = new Map();
  return { m, get: async (k) => (m.has(k) ? { body: m.get(k), size: m.get(k).length, text: async () => m.get(k) } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; }, delete: async (k) => { m.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }) };
}
function monde() {
  const C = r2(), mails = [];
  globalThis.fetch = async (u, o) => {
    u = String(u);
    if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    return new Response('{"ok":true}', { status: 200 });
  };
  return { env: { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b' }, mails, C };
}
const post = (chemin, corps, h = {}) => new Request(SITE + chemin, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE, ...h }, body: JSON.stringify(corps) });
const get = (chemin, h = {}) => new Request(SITE + chemin, { headers: h });
const cookie = (r) => (r.headers.get('Set-Cookie') || '').split(';')[0];
const lienDe = (mail, cle) => new URL(mail.htmlContent.match(/href="([^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get(cle);
async function compte(env, mails, email, parrain) {
  await worker.fetch(post('/compte/api/inscription', { email, mdp: 'motdepasse1', ...(parrain ? { parrain } : {}) }), env);
  const r = await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails.at(-1), 'verifier') }), env);
  return { c: cookie(r), o: await r.json() };
}
const moi = async (env, c) => (await (await worker.fetch(get('/compte/api/moi', { Cookie: c }), env)).json()).compte;

test('573 : parrainage — une semaine chacun, une seule fois, jamais soi-même', async () => {
  const { env, mails, C } = monde();
  const p = await compte(env, mails, 'parrain@exemple.fr');
  const code = (await moi(env, p.c)).parrainage.code;
  assert.match(code, CODE_PARRAIN);
  assert.ok(C.m.has(`parrainage/codes/${code}.json`));
  assert.equal((await moi(env, p.c)).abonne, false);
  const f = await compte(env, mails, 'ami@exemple.fr', code);
  assert.equal(f.o.compte.abonne, true);                                     // le filleul : une semaine tout de suite
  const jf = Date.parse(f.o.compte.jusqu_au) - Date.now();
  assert.ok(jf > 6.9 * 864e5 && jf < 7.1 * 864e5);
  const mp = await moi(env, p.c);
  assert.equal(mp.abonne, true);
  assert.deepEqual([mp.parrainage.filleuls, mp.parrainage.semaines], [1, 1]);
  // un code inconnu ou mal formé : rien
  const x = await compte(env, mails, 'autre@exemple.fr', 'ZZZZZZZZ');
  assert.equal(x.o.compte.abonne, false);
  const y = await compte(env, mails, 'bizarre@exemple.fr', '<script>');
  assert.equal(y.o.compte.abonne, false);
  // effacer le compte efface son code
  await worker.fetch(post('/compte/api/supprimer', { mdp: 'motdepasse1' }, { Cookie: p.c }), env);
  assert.equal(C.m.has(`parrainage/codes/${code}.json`), false);
});

test('573 : au plus ' + PARRAIN_MAX_MOIS + ' récompenses par mois ; un accès en cours est prolongé', async () => {
  const { env, mails } = monde();
  const p = await compte(env, mails, 'p2@exemple.fr');
  const code = (await moi(env, p.c)).parrainage.code;
  for (let i = 0; i < PARRAIN_MAX_MOIS + 1; i++) await compte(env, mails, `f${i}@exemple.fr`, code);
  const mp = await moi(env, p.c);
  assert.deepEqual([mp.parrainage.filleuls, mp.parrainage.semaines], [PARRAIN_MAX_MOIS + 1, PARRAIN_MAX_MOIS]);
  const j = (Date.parse(mp.jusqu_au) - Date.now()) / 864e5;
  assert.ok(j > 7 * PARRAIN_MAX_MOIS - 0.2 && j < 7 * PARRAIN_MAX_MOIS + 0.2);
  const u = { acces: { formule: 'illimite' } };
  assert.equal(offrirJours(u, 7, 't'), false);                               // l'illimité ne bouge pas
  const v = { acces: { formule: 'mois', jusqu_au: new Date(Date.now() + 10 * 864e5).toISOString(), paye: true } };
  offrirJours(v, 7, 't');
  assert.equal(v.acces.formule, 'mois'); assert.equal(v.acces.paye, true);
  assert.ok(Math.abs((Date.parse(v.acces.jusqu_au) - Date.now()) / 864e5 - 17) < 0.01);
});
