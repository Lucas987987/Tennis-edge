// Paquet 615 — 3 jours d'accès Plus offerts à la confirmation d'un compte (une seule fois), et une fois à tous les
// comptes fondateurs déjà confirmés (cron horaire, marqueur, e-mail). Jamais « payé » : le tarif fondateur n'est pas
// touché, un accès payé en cours est prolongé sans perdre ce qui a été payé. ESSAI_JOURS absent ou « 0 » : rien.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { essaiFondateurs, offrirEssai, joursEssai, lire, ESSAI_FONDATEURS } from './comptes.js';
import { fondateurPerdu } from './ventes.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com', J = 86400e3;
function r2() {
  const m = new Map(), v = new Map();
  return { m,
    get: async (k) => (m.has(k) ? { body: m.get(k), size: m.get(k).length, etag: 'e' + (v.get(k) || 0), text: async () => m.get(k) } : null),
    put: async (k, x, o = {}) => {
      if (o.onlyIf && o.onlyIf.etagMatches && o.onlyIf.etagMatches !== 'e' + (v.get(k) || 0)) return null;
      m.set(k, String(x)); v.set(k, (v.get(k) || 0) + 1); return { key: k };
    },
    delete: async (k) => { m.delete(k); v.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }) };
}
function monde(jours) {
  const C = r2(), mails = [], alertes = [];
  globalThis.fetch = async (u, o) => {
    u = String(u);
    if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    if (u.startsWith('https://api.telegram.org/')) { alertes.push(JSON.parse(o.body).text); return new Response('{"ok":true}', { status: 200 }); }
    return new Response('x', { status: 404 });
  };
  const env = { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b', TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1' };
  if (jours != null) env.ESSAI_JOURS = String(jours);
  return { env, mails, alertes, C };
}
const post = (chemin, corps, h = {}) => new Request(SITE + chemin, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE, ...h }, body: JSON.stringify(corps) });
const get = (chemin, h = {}) => new Request(SITE + chemin, { headers: h });
const cookie = (r) => (r.headers.get('Set-Cookie') || '').split(';')[0];
const lienDe = (mail, cle) => new URL(mail.htmlContent.match(/href="([^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get(cle);
async function client(env, mails, email) {
  await worker.fetch(post('/compte/api/inscription', { email, mdp: 'motdepasse1' }), env);
  const jeton = lienDe(mails.at(-1), 'verifier');
  const r = await worker.fetch(post('/compte/api/verifier', { jeton }), env);
  return { c: cookie(r), r: await r.json(), jeton };
}
const idDe = async (C, email) => { for (const k of C.m.keys()) if (k.startsWith('comptes/u/') && JSON.parse(C.m.get(k)).email === email) return k.slice(10, -5); return null; };

test('615 : la durée vient de ESSAI_JOURS (0 à 30), absente = pas d\'essai', () => {
  assert.equal(joursEssai({}), 0);
  assert.equal(joursEssai({ ESSAI_JOURS: '3' }), 3);
  assert.equal(joursEssai({ ESSAI_JOURS: '0' }), 0);
  assert.equal(joursEssai({ ESSAI_JOURS: '400' }), 30);
  assert.equal(offrirEssai({ verifie: false }, 3), false);
});

test('615 : confirmation → 3 jours de Plus, une seule fois, alerte privée', async () => {
  const { env, mails, alertes } = monde(3);
  const t0 = Date.now();
  const { c, r, jeton } = await client(env, mails, 'a@exemple.fr');
  assert.equal(r.ok, true); assert.equal(r.essai, true);
  assert.equal(r.compte.abonne, true); assert.equal(r.compte.formule, 'offert'); assert.equal(r.compte.paye, false);
  const fin = Date.parse(r.compte.jusqu_au);
  assert.ok(fin >= t0 + 3 * J - 5000 && fin <= Date.now() + 3 * J + 5000);
  assert.ok(r.compte.essai);
  assert.ok(alertes.some((t) => /adresse confirmée .* · 3 jours offerts/.test(t)));
  const moi = await (await worker.fetch(get('/compte/api/moi', { Cookie: c }), env)).json();
  assert.equal(moi.compte ? moi.compte.abonne : moi.abonne, true);
  // le même lien ne sert qu'une fois ; une reconfirmation ne redonne rien
  const r2_ = await (await worker.fetch(post('/compte/api/verifier', { jeton }), env)).json();
  assert.notEqual(r2_.essai, true);
});

test('615 : sans ESSAI_JOURS, la confirmation ne donne rien (comme avant)', async () => {
  const { env, mails } = monde(null);
  const { r } = await client(env, mails, 'b@exemple.fr');
  assert.equal(r.ok, true); assert.equal(r.essai, false); assert.equal(r.compte.abonne, false);
});

test('615 : fondateurs déjà confirmés — 3 jours + e-mail, une seule fois ; un accès payé est prolongé, rien perdu', async () => {
  const { env, mails, alertes, C } = monde(null);
  await client(env, mails, 'f1@exemple.fr');
  await client(env, mails, 'f2@exemple.fr');
  await worker.fetch(post('/compte/api/inscription', { email: 'nc@exemple.fr', mdp: 'motdepasse1' }), env);   // jamais confirmé
  const id2 = await idDe(C, 'f2@exemple.fr');
  const u2 = JSON.parse(C.m.get(`comptes/u/${id2}.json`));
  const finPayee = new Date(Date.now() + 2 * J).toISOString();
  u2.acces = { formule: 'mois', jusqu_au: finPayee, paye: true, fondateur_tarif: true };
  C.m.set(`comptes/u/${id2}.json`, JSON.stringify(u2));
  assert.equal(await essaiFondateurs(env), null);                       // ESSAI_JOURS absent : rien, pas de marqueur
  assert.equal(C.m.has(ESSAI_FONDATEURS), false);
  env.ESSAI_JOURS = '3';
  const avant = mails.length;
  const res = await essaiFondateurs(env);
  assert.deepEqual(res, { comptes: 2, mails: 2 });
  const envoyes = mails.slice(avant);
  assert.ok(envoyes.every((m) => /3 jours d'accès Plus offerts/.test(m.subject)));
  assert.ok(envoyes.every((m) => !/cote|marché|pari/i.test(m.htmlContent)));
  assert.ok(alertes.some((t) => /essai 3 jours offert à 2 comptes fondateurs \(2 e-mails envoyés\)/.test(t)));
  const v2 = await lire(env, id2);
  assert.equal(v2.acces.paye, true); assert.equal(v2.acces.fondateur_tarif, true);
  assert.equal(Date.parse(v2.acces.jusqu_au), Date.parse(finPayee) + 3 * J);
  assert.equal(fondateurPerdu(v2), false);
  const nc = await lire(env, await idDe(C, 'nc@exemple.fr'));
  assert.ok(!nc.essai_le && !(nc.acces && nc.acces.jusqu_au));
  assert.equal(await essaiFondateurs(env), null);                       // marqueur : jamais deux fois
  assert.equal(mails.length, avant + 2);
});
