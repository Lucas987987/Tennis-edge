// Paquet 624 — connexion avec Google (OpenID Connect, flux « code ») et relance de la confirmation d'adresse.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { lireJetonGoogle, relancesVerif, idCompte } from './comptes.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com', DEV = 'https://algo.tennis-edge.workers.dev', CID = 'client-123.apps.googleusercontent.com';
function r2() {
  const m = new Map();
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k), body: m.get(k) } : null), put: async (k, x) => { m.set(k, String(x)); return { key: k }; },
    delete: async (k) => { m.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }) };
}
const b64 = (o) => Buffer.from(JSON.stringify(o)).toString('base64url');
const jeton = (c) => `${b64({ alg: 'RS256' })}.${b64(c)}.sig`;
function monde(google = true) {
  const C = r2(), mails = [], alertes = [], echanges = [];
  let reponse = null;
  globalThis.fetch = async (u, o) => {
    u = String(u);
    if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    if (u.startsWith('https://api.telegram.org/')) { alertes.push(JSON.parse(o.body).text); return new Response('{"ok":true}'); }
    if (u === 'https://oauth2.googleapis.com/token') { echanges.push(new URLSearchParams(o.body)); return new Response(JSON.stringify(reponse()), { status: 200 }); }
    return new Response('x', { status: 404 });
  };
  const env = { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b', TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1', SITE_URL: SITE, ESSAI_JOURS: '3' };
  if (google) Object.assign(env, { GOOGLE_CLIENT_ID: CID, GOOGLE_CLIENT_SECRET: 'secret-xyz' });
  return { env, C, mails, alertes, echanges, repondre: (f) => { reponse = f; } };
}
async function aller(env, q = '') {
  const r = await worker.fetch(new Request(SITE + '/compte/google' + q), env);
  const loc = new URL(r.headers.get('Location'));
  const ck = r.headers.get('Set-Cookie').split(';')[0];
  return { r, loc, ck, etat: loc.searchParams.get('state'), nonce: loc.searchParams.get('nonce') };
}
const retour = (env, ck, q) => worker.fetch(new Request(SITE + '/compte/google/retour?' + q, { headers: { Cookie: ck } }), env);

test('624 : le jeton d\'identité est vérifié champ par champ', () => {
  const ok = { iss: 'https://accounts.google.com', aud: CID, exp: Date.now() / 1000 + 300, nonce: 'n', email: 'a@gmail.com', email_verified: true, sub: '42' };
  assert.deepEqual(lireJetonGoogle(jeton(ok), CID, 'n'), { email: 'a@gmail.com', sub: '42' });
  for (const mauvais of [{ iss: 'https://evil.com' }, { aud: 'autre' }, { exp: Date.now() / 1000 - 1 }, { nonce: 'x' }, { email_verified: false }])
    assert.equal(lireJetonGoogle(jeton({ ...ok, ...mauvais }), CID, 'n'), null, JSON.stringify(mauvais));
  assert.equal(lireJetonGoogle('pas.un.jeton', CID, 'n'), null);
});

test('624 : aller chez Google — état, nonce, portées minimales, cookie signé de 10 min', async () => {
  const { env } = monde();
  const { r, loc, ck } = await aller(env, '?lang=en&parrain=ABCDEFGH');
  assert.equal(r.status, 302);
  assert.equal(loc.origin + loc.pathname, 'https://accounts.google.com/o/oauth2/v2/auth');
  assert.equal(loc.searchParams.get('scope'), 'openid email');
  assert.equal(loc.searchParams.get('redirect_uri'), SITE + '/compte/google/retour');
  assert.equal(loc.searchParams.get('client_id'), CID);
  assert.match(r.headers.get('Set-Cookie'), /HttpOnly; Secure; SameSite=Lax; Max-Age=600/);
  assert.ok(ck.includes('ABCDEFGH'));
  const { env: e2 } = monde(false);
  const r2_ = await worker.fetch(new Request(SITE + '/compte/google'), e2);
  assert.match(r2_.headers.get('Location'), /\?google=indisponible/);
});

test('624 : nouveau compte avec Google — confirmé, 3 jours offerts, parrain retenu, session, bienvenue', async () => {
  const w = monde();
  const { ck, etat, nonce } = await aller(w.env, '?parrain=ABCDEFGH');
  w.repondre(() => ({ id_token: jeton({ iss: 'accounts.google.com', aud: CID, exp: Date.now() / 1000 + 300, nonce, email: 'Neo@Gmail.com', email_verified: true, sub: '777' }) }));
  const r = await retour(w.env, ck, `state=${etat}&code=abc`);
  assert.equal(r.status, 302);
  assert.equal(r.headers.get('Location'), SITE + '/?bienvenue=essai');
  const cookies = r.headers.getSetCookie();
  assert.ok(cookies.some((c) => c.startsWith('gsa_compte=') && /Max-Age=\d{6,}/.test(c)));
  assert.ok(cookies.some((c) => c.startsWith('gsa_google=;') && /Max-Age=0/.test(c)));
  assert.equal(w.echanges[0].get('client_secret'), 'secret-xyz');
  assert.equal(w.echanges[0].get('redirect_uri'), SITE + '/compte/google/retour');
  const u = JSON.parse(w.C.m.get(`comptes/u/${await idCompte('neo@gmail.com')}.json`));
  assert.equal(u.verifie, true); assert.equal(u.google, '777'); assert.equal(u.parrain_de, 'ABCDEFGH'); assert.ok(!u.hash);
  assert.equal(u.acces.formule, 'offert');
  assert.ok(w.mails.some((m) => /Bienvenue sur Game Set Algo/.test(m.subject)));
  assert.ok(w.alertes.some((t) => /nouveau compte avec Google/.test(t)) && w.alertes.some((t) => /adresse confirmée avec Google/.test(t)));
  // moi : compte sans mot de passe, bouton Google proposé
  const moi = await (await worker.fetch(new Request(SITE + '/compte/api/moi', { headers: { Cookie: cookies.find((c) => c.startsWith('gsa_compte=')).split(';')[0] } }), w.env)).json();
  assert.equal(moi.google, true); assert.equal(moi.compte.sans_mdp, true);
  // suppression : l'adresse retapée remplace le mot de passe
  const sc = cookies.find((c) => c.startsWith('gsa_compte=')).split(';')[0];
  const sup = await worker.fetch(new Request(SITE + '/compte/api/supprimer', { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE, Cookie: sc }, body: JSON.stringify({ email: 'neo@gmail.com' }) }), w.env);
  assert.equal((await sup.json()).ok, true);
});

test('624 : compte existant — connexion simple, pas de second essai ; erreurs sans compte', async () => {
  const w = monde();
  const id = await idCompte('old@exemple.fr');
  w.C.m.set(`comptes/u/${id}.json`, JSON.stringify({ id, email: 'old@exemple.fr', verifie: true, essai_le: '2026-11-30T00:00:00Z', cree: '2026-11-01T00:00:00Z', acces: { formule: null } }));
  let a = await aller(w.env);
  w.repondre(() => ({ id_token: jeton({ iss: 'https://accounts.google.com', aud: CID, exp: Date.now() / 1000 + 300, nonce: a.nonce, email: 'old@exemple.fr', email_verified: true, sub: '9' }) }));
  let r = await retour(w.env, a.ck, `state=${a.etat}&code=abc`);
  assert.equal(r.headers.get('Location'), SITE + '/?bienvenue=google');
  // état faux, cookie absent, annulation, jeton refusé : jamais de session
  a = await aller(w.env);
  r = await retour(w.env, a.ck, 'state=autre&code=abc');
  assert.match(r.headers.get('Location'), /\?google=expire/); assert.ok(!r.headers.getSetCookie().some((c) => c.startsWith('gsa_compte=')));
  r = await retour(w.env, '', `state=${a.etat}&code=abc`);
  assert.match(r.headers.get('Location'), /\?google=expire/);
  r = await retour(w.env, a.ck, `state=${a.etat}&error=access_denied`);
  assert.match(r.headers.get('Location'), /\?google=annule/);
  w.repondre(() => ({ id_token: jeton({ iss: 'https://accounts.google.com', aud: CID, exp: Date.now() / 1000 + 300, nonce: 'faux', email: 'x@y.fr', email_verified: true }) }));
  r = await retour(w.env, a.ck, `state=${a.etat}&code=abc`);
  assert.match(r.headers.get('Location'), /\?google=refuse/);
});

test('624 : relance de la confirmation — bouton admin, et une fois automatiquement entre 20 et 48 h', async () => {
  const w = monde();
  const mk = async (email, h, extra = {}) => { const id = await idCompte(email); w.C.m.set(`comptes/u/${id}.json`, JSON.stringify({ id, email, v: 0, verifie: false, cree: new Date(Date.now() - h * 3600e3).toISOString(), acces: {}, ...extra })); return id; };
  const a = await mk('a@exemple.fr', 30), b = await mk('b@exemple.fr', 5), c = await mk('c@exemple.fr', 30, { relance_verif: '2026-12-01T00:00:00Z' });
  await mk('d@exemple.fr', 60);
  assert.equal(await relancesVerif(w.env), 1);
  assert.equal(w.mails.length, 1); assert.equal(w.mails[0].to[0].email, 'a@exemple.fr');
  assert.ok(JSON.parse(w.C.m.get(`comptes/u/${a}.json`)).relance_verif);
  assert.equal(await relancesVerif(w.env), 0);                               // une seule fois
  const r = await worker.fetch(new Request(DEV + '/compte/admin/api/relance_verif', { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: DEV, 'X-Cle': CLE }, body: JSON.stringify({ email: 'b@exemple.fr' }) }), w.env);
  assert.equal((await r.json()).ok, true);
  assert.equal(w.mails.at(-1).to[0].email, 'b@exemple.fr');
  assert.ok(c && b);
  const page = await (await worker.fetch(new Request(DEV + '/compte/admin', { headers: { 'X-Cle': CLE } }), w.env)).text();
  assert.match(page, /data-rv=/);
});
