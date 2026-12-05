// Paquet 702 — e-mail d'ouverture fondateurs avec paiement par carte ; suppression d'un compte non confirmé depuis 7 jours.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { mailOuverture } from './ventes.js';
import { idCompte } from './comptes.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com', DEV = 'https://algo.tennis-edge.workers.dev';
function r2() {
  const m = new Map();
  return { m, get: async (k) => (m.has(k) ? { body: m.get(k), size: m.get(k).length, etag: 'e', text: async () => m.get(k) } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; }, delete: async (k) => { m.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }) };
}
function monde() {
  const C = r2(), mails = [];
  globalThis.fetch = async (u, o) => { if (String(u).startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); } return new Response('x', { status: 404 }); };
  return { env: { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b' }, C, mails };
}
const post = (chemin, corps, h = {}, base = SITE) => new Request(base + chemin, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: base, ...h }, body: JSON.stringify(corps) });

test('702 : e-mail fondateurs — la carte d’abord, le virement en second ; sans coordonnées, la carte seule', () => {
  const u = { id: 'x', email: 'a@b.fr', lang: 'fr', cree: '2026-11-01T00:00:00Z' };
  const c = { titulaire: 'Game Set Algo', iban: 'FR76 0000', bic: 'BNPAFRPP' };
  const sans = mailOuverture(u, 3, c, 'https://gamesetalgo.com');
  assert.doesNotMatch(sans.html, /Payer par carte/);
  const avec = mailOuverture(u, 3, c, 'https://gamesetalgo.com', true);
  assert.match(avec.html, /Payer par carte/);
  assert.match(avec.texte, /Par carte \(le plus simple\)/);
  assert.ok(avec.texte.indexOf('Par carte') < avec.texte.indexOf('IBAN'));            // la carte avant le virement
  const carteSeule = mailOuverture(u, 3, null, 'https://gamesetalgo.com', true);
  assert.doesNotMatch(carteSeule.html + carteSeule.texte, /IBAN|virement/);
  assert.match(mailOuverture({ ...u, lang: 'en' }, 3, c, 'https://gamesetalgo.com', true).html, /Pay by card/);
});

test('702 : l’ouverture part avec la carte seule (sans coordonnées bancaires)', async () => {
  const { env } = monde();
  env.FACTURE_VENDEUR = JSON.stringify({ nom: 'Lucas Test EI', adresse: '1 rue du Court', siret: '123 456 789 00012' });
  let r = await (await worker.fetch(post('/compte/admin/api/ouverture', { mode: 'apercu' }, { 'X-Cle': CLE }, DEV), env)).json();
  assert.equal(r.erreur, 'coordonnees_absentes');
  env.STRIPE_SECRET_KEY = 'sk_test_x'; env.STRIPE_WEBHOOK_SECRET = 'whsec_x';
  r = await (await worker.fetch(post('/compte/admin/api/ouverture', { mode: 'apercu' }, { 'X-Cle': CLE }, DEV), env)).json();
  assert.notEqual(r.erreur, 'coordonnees_absentes');
});

test('702 : supprimer un compte non confirmé — seulement après 7 jours, jamais un compte confirmé', async () => {
  const { env, C, mails } = monde();
  await worker.fetch(post('/compte/api/inscription', { email: 'vieux@exemple.fr', mdp: 'motdepasse1' }), env);
  const id = await idCompte('vieux@exemple.fr'), k = `comptes/u/${id}.json`;
  assert.ok(C.m.has(k));
  const sup = (email, h = { 'X-Cle': CLE }) => worker.fetch(post('/compte/admin/api/supprimer_non_confirme', { email }, h, DEV), env);
  assert.equal((await sup('vieux@exemple.fr', {})).status, 303);                    // sans la clé : refus
  let r = await sup('vieux@exemple.fr');
  assert.equal(r.status, 400); assert.match((await r.json()).erreur, /moins de 7 jours/);
  const u = JSON.parse(C.m.get(k)); u.cree = new Date(Date.now() - 8 * 864e5).toISOString(); C.m.set(k, JSON.stringify(u));
  r = await sup('Vieux@Exemple.fr');
  assert.equal((await r.json()).ok, true);
  assert.equal(C.m.has(k), false);
  assert.equal((await sup('vieux@exemple.fr')).status, 404);
  // un compte confirmé, même ancien : jamais
  await worker.fetch(post('/compte/api/inscription', { email: 'ok@exemple.fr', mdp: 'motdepasse1' }), env);
  const jeton = new URL(mails.at(-1).htmlContent.match(/href="([^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get('verifier');
  await worker.fetch(post('/compte/api/verifier', { jeton }), env);
  const k2 = `comptes/u/${await idCompte('ok@exemple.fr')}.json`, u2 = JSON.parse(C.m.get(k2));
  u2.cree = new Date(Date.now() - 30 * 864e5).toISOString(); C.m.set(k2, JSON.stringify(u2));
  r = await sup('ok@exemple.fr');
  assert.equal(r.status, 400); assert.equal(C.m.has(k2), true);
  // la page d'administration affiche le bouton (deux appuis)
  const page = await (await worker.fetch(new Request(DEV + '/compte/admin', { headers: { 'X-Cle': CLE } }), env)).text();
  assert.match(page, /data-sup=/); assert.match(page, /Confirmer la suppression de /);
});
