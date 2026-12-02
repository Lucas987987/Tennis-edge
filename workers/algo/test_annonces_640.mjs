// Paquet 640 — annonce du concours de l'Open d'Australie par e-mail : test d'abord, puis envoi par lots, désinscription.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { envoiAnnonces, lienStop, PAR_PASSAGE } from './annonces.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com', DEV = 'https://algo.tennis-edge.workers.dev';
function r2() {
  const m = new Map();
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k), body: m.get(k) } : null), put: async (k, x) => { m.set(k, String(x)); return { key: k }; },
    delete: async (k) => { m.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).sort().map((key) => ({ key })), truncated: false }) };
}
function monde(n = 3) {
  const C = r2(), mails = [], alertes = [];
  globalThis.fetch = async (u, o) => {
    u = String(u);
    if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    if (u.startsWith('https://api.telegram.org/')) { alertes.push(JSON.parse(o.body).text); return new Response('{"ok":true}'); }
    return new Response('x', { status: 404 });
  };
  for (let i = 0; i < n; i++) {
    const id = 'id' + String(i).padStart(3, '0');
    C.m.set(`comptes/u/${id}.json`, JSON.stringify({ id, email: `u${i}@exemple.fr`, verifie: i !== 1, lang: i === 2 ? 'en' : 'fr' }));
  }
  const env = { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b', TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1', SITE_URL: SITE, ADMIN_EMAIL: 'lucas@exemple.fr' };
  return { env, C, mails, alertes };
}
const T0 = Date.parse('2026-12-03T10:07:00Z');
const ACTIF = { skip: Date.now() >= Date.parse('2027-01-17T00:00:00Z') ? 'annonce terminée' : false };   // l'administration suit l'horloge
const admin = (env, corps) => worker.fetch(new Request(DEV + '/compte/admin/api/annonce', corps
  ? { method: 'POST', headers: { 'X-Cle': CLE, 'Content-Type': 'application/json' }, body: JSON.stringify(corps) } : { headers: { 'X-Cle': CLE } }), env);

test('640 : rien ne part sans lancement, ni lancement sans test', ACTIF, async () => {
  const { env, mails } = monde();
  assert.equal(await envoiAnnonces(env, T0), null);
  assert.equal(mails.length, 0);
  const r = await (await admin(env, { action: 'lancer' })).json();
  assert.equal(r.ok, false);
  const t = await (await admin(env, { action: 'test' })).json();
  assert.equal(t.ok, true);
  assert.deepEqual(mails.map((m) => m.to[0].email), ['lucas@exemple.fr', 'lucas@exemple.fr']);
  assert.ok(mails[0].subject.startsWith('[TEST] Concours'));
  assert.ok(mails[1].subject.startsWith('[TEST] Australian Open contest'));
});

test('640 : envoi aux comptes confirmés, une fois chacun, dans leur langue, avec désinscription', ACTIF, async () => {
  const { env, mails, C, alertes } = monde();
  await admin(env, { action: 'test' });
  assert.equal((await (await admin(env, { action: 'lancer' })).json()).ok, true);
  mails.length = 0;
  const x = await envoiAnnonces(env, T0);
  assert.deepEqual(x, { envoyes: 2, reste: false });
  assert.deepEqual(mails.map((m) => m.to[0].email), ['u0@exemple.fr', 'u2@exemple.fr']);   // u1 non confirmé
  assert.ok(mails[0].subject.includes("Open d'Australie") && mails[1].subject.includes('Australian Open'));
  assert.match(mails[0].headers['List-Unsubscribe'], /^<https:\/\/gamesetalgo\.com\/compte\/stop-annonces\?i=id000&s=/);
  assert.ok(mails[0].htmlContent.includes('/compte/stop-annonces?i=id000'));
  assert.ok(mails[1].htmlContent.includes(SITE + '/en/arena'));
  for (const m of mails) for (const mot of ['cote', 'odds', 'marché', 'Pinnacle']) assert.ok(!m.textContent.includes(mot), mot);
  assert.ok(alertes.some((a) => a.includes('envoyée à tous : 2')));
  assert.equal(await envoiAnnonces(env, T0 + 3600e3), null);                                    // terminé
  assert.ok(JSON.parse(C.m.get('comptes/u/id000.json')).annonces['concours-ao-2027']);
});

test('640 : lots par heure, désinscription respectée, lien signé', ACTIF, async () => {
  const { env, mails, C } = monde(PAR_PASSAGE + 5);
  await admin(env, { action: 'test' });
  await admin(env, { action: 'lancer' });
  const u3 = JSON.parse(C.m.get('comptes/u/id003.json'));
  const stop = await lienStop(env, u3);
  const mauvais = await worker.fetch(new Request(stop.replace(/s=.*/, 's=faux')), env);
  assert.equal(mauvais.status, 400);
  const r = await worker.fetch(new Request(stop), env);
  assert.equal(r.status, 200);
  assert.ok((await r.text()).includes('tu ne recevras plus les annonces'));
  assert.ok(JSON.parse(C.m.get('comptes/u/id003.json')).sans_annonces);
  mails.length = 0;
  assert.deepEqual(await envoiAnnonces(env, T0), { envoyes: PAR_PASSAGE, reste: true });
  assert.deepEqual(await envoiAnnonces(env, T0 + 3600e3), { envoyes: PAR_PASSAGE + 5 - 2 - PAR_PASSAGE, reste: false });   // − non confirmé − désinscrit
  assert.ok(!mails.some((m) => m.to[0].email === 'u3@exemple.fr'));
  assert.equal(new Set(mails.map((m) => m.to[0].email)).size, mails.length);
  const etat = await (await admin(env)).json();
  assert.equal(etat.desinscrits, 1);
  assert.equal(etat.a_envoyer, 0);
});

test('640 : pause, et plus rien après la date limite', ACTIF, async () => {
  const { env, mails } = monde();
  await admin(env, { action: 'test' });
  await admin(env, { action: 'lancer' });
  await admin(env, { action: 'pause' });
  mails.length = 0;
  assert.equal(await envoiAnnonces(env, T0), null);
  await admin(env, { action: 'lancer' });
  assert.equal(await envoiAnnonces(env, Date.parse('2027-01-17T10:00:00Z')), null);
  assert.equal(mails.length, 0);
});
