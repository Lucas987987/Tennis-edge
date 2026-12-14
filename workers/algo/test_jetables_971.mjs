// Paquet 971 — adresses jetables : grande liste au coffre, DeBounce (adresse factice), inscription et confirmation
// refusées, balayage quotidien qui désactive les comptes déjà créés (sessions coupées, place fondateur rendue).
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { estJetable, domaines, desactiver, balayerJetables, balayageQuotidien, CLE_JETABLES, CLE_BALAYAGE } from './comptes.js';

const CLE = 'k'.repeat(40);
function r2() {
  const m = new Map(), v = new Map(), up = new Map();
  return {
    m,
    get: async (k) => (m.has(k) ? { body: m.get(k), size: m.get(k).length, etag: 'e' + (v.get(k) || 0), text: async () => m.get(k) } : null),
    put: async (k, x, o = {}) => {
      if (o.onlyIf && o.onlyIf.etagMatches && o.onlyIf.etagMatches !== 'e' + (v.get(k) || 0)) return null;
      m.set(k, String(x)); v.set(k, (v.get(k) || 0) + 1); return { key: k };
    },
    head: async (k) => (m.has(k) ? { uploaded: up.get(k) || new Date('2026-01-01T00:00Z') } : null),
    up: (k, d) => up.set(k, new Date(d)),
    delete: async (k) => { m.delete(k); v.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }),
  };
}
function monde() {
  const C = r2();
  C.m.set('site/algo/site.json', '{"plein":true}');
  C.m.set('site/algo/donnees.json', '{"plein":true,"tout":1}');
  C.m.set('site/algo/site_libre.json', '{"libre":true}');
  C.m.set('site/algo/site_admin.json', '{"interne":true}');
  const mails = [];
  globalThis.fetch = async (u, o) => {
    if (String(u).startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    return new Response('x', { status: 404 });
  };
  return { env: { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b' }, mails, C };
}
const SITE = 'https://gamesetalgo.com', DEV = 'https://algo.tennis-edge.workers.dev';
const post = (chemin, corps, h = {}, base = SITE) => new Request(base + chemin, { method: 'POST',
  headers: { 'Content-Type': 'application/json', Origin: base, ...h }, body: JSON.stringify(corps) });
const get = (chemin, h = {}, base = SITE) => new Request(base + chemin, { headers: h });
const cookie = (r) => (r.headers.get('Set-Cookie') || '').split(';')[0];
const lienDe = (mail, cle) => new URL(mail.htmlContent.match(/href="([^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get(cle);


test('971 : liste fixe, grande liste au coffre, DeBounce avec une adresse factice', async () => {
  const { env, C } = monde();
  assert.deepEqual(domaines('a@x.securemail.edu.pl'), ['x.securemail.edu.pl', 'securemail.edu.pl', 'edu.pl']);
  const nul = async () => { throw new Error('pas de réseau'); };
  assert.equal(await estJetable(env, 'h4@securemail.edu.pl', { f: nul }), true);          // liste fixe
  assert.equal(await estJetable(env, 'p@uw.edu.pl', { f: nul }), false);                  // vraie université : jamais tout .edu.pl
  C.m.set(CLE_JETABLES, JSON.stringify({ domaines: ['jetable-inconnu.xyz'] }));
  assert.equal(await estJetable(env, 'a@jetable-inconnu.xyz', { externe: false }), false); // la liste est relue au plus une fois par heure
  const vus = [];
  const deb = async (u) => { vus.push(String(u)); return new Response(JSON.stringify({ disposable: String(u).includes('bizarre') ? 'true' : 'false' })); };
  assert.equal(await estJetable(env, 'moi@bizarre.io', { f: deb }), true);
  assert.equal(await estJetable(env, 'moi@normal.io', { f: deb }), false);
  assert.ok(vus.every((u) => u.includes('verification%40')) && !vus.some((u) => u.includes('moi%40')));   // jamais l'adresse de la personne
  const lent = () => new Promise(() => {});                                                   // pas de réponse : on laisse passer
  assert.equal(await estJetable(env, 'a@lent.io', { f: lent }), false);
});

test('971 : inscription refusée et alerte ; désactivation : sessions, accès offert, place fondateur', async () => {
  const { env } = monde();
  globalThis.fetch = async (u) => new Response(String(u).includes('debounce') ? '{"disposable":"false"}' : '{}', { status: 200 });
  const r = await worker.fetch(post('/compte/api/inscription', { email: 'h4@securemail.edu.pl', mdp: 'motdepasse1' }), env);
  assert.equal(r.status, 400);
  assert.equal((await r.json()).erreur, 'email_jetable');
  const u = { id: 'x', email: 'a@b.c', v: 3, acces: { formule: 'offert', jusqu_au: '2099-01-01' }, fondateur_place: 24, fondateur: { le: 'x' }, fondateur_calcule: 'x' };
  desactiver(u, 'adresse jetable', 0);
  assert.equal(u.v, 4);
  assert.deepEqual(u.acces, { formule: null, jusqu_au: null });
  assert.ok(!u.fondateur_place && !u.fondateur && !u.fondateur_calcule && u.desactive.raison === 'adresse jetable');
  const p = { id: 'y', email: 'a@b.c', v: 1, acces: { formule: 'mois', jusqu_au: '2099-01-01', paye: true } };
  desactiver(p, 'test', 0);
  assert.equal(p.acces.paye, true);                                                           // un accès payé n'est pas effacé
});

test('971 : balayage — désactive les comptes jetables, laisse les payants actifs, une fois par jour', async () => {
  const { env, C } = monde();
  const alertes = [];
  globalThis.fetch = async (u, o) => { if (String(u).includes('telegram')) alertes.push(String(o && o.body)); return new Response('{"disposable":"false"}'); };
  env.TELEGRAM_TOKEN = 't'; env.TELEGRAM_CHAT_ID = 'c';
  const put = (u) => C.m.set(`comptes/u/${u.id}.json`, JSON.stringify(u));
  put({ id: 'a1', email: 'h4@securemail.edu.pl', verifie: true, v: 0, acces: { formule: 'offert', jusqu_au: '2099-01-01' }, fondateur_place: 24 });
  put({ id: 'a2', email: 'riche@yopmail.com', verifie: true, v: 0, acces: { formule: 'mois', jusqu_au: '2099-01-01', paye: true } });
  put({ id: 'a3', email: 'vrai@orange.fr', verifie: true, v: 0, acces: { formule: null } });
  const n = await balayerJetables(env, Date.parse('2026-12-14T06:00Z'), globalThis.fetch);
  assert.equal(n, 1);
  const a1 = JSON.parse(C.m.get('comptes/u/a1.json')), a2 = JSON.parse(C.m.get('comptes/u/a2.json')), a3 = JSON.parse(C.m.get('comptes/u/a3.json'));
  assert.ok(a1.desactive && !a1.fondateur_place && a1.v === 1);
  assert.ok(!a2.desactive && !a3.desactive);
  assert.ok(alertes.some((x) => x.includes('désactivé')));
  assert.equal(await balayageQuotidien(env, Date.parse('2026-12-14T06:00Z')), 0);             // premier passage : tout de suite
  assert.ok(C.m.has(CLE_BALAYAGE));
  assert.equal(await balayageQuotidien(env, Date.parse('2026-12-14T12:00Z')), null);          // pas deux fois dans la journée
  C.m.set(CLE_JETABLES, JSON.stringify(['securemail.edu.pl'])); C.up(CLE_JETABLES, '2026-12-14T13:00Z');   // 975 : liste renvoyée
  assert.equal(await balayageQuotidien(env, Date.parse('2026-12-14T13:07Z')), 0);             // → balayage tout de suite
  assert.equal(await balayageQuotidien(env, Date.parse('2026-12-14T14:07Z')), null);          // puis plus avant 20 h
  const r = await worker.fetch(post('/compte/api/connexion', { email: 'h4@securemail.edu.pl', mdp: 'x' }), env);
  assert.notEqual(r.status, 200);
});
