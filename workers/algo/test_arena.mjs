// Paquet 556 — Arena « Défie l'algo » : choix d'un compte confirmé, verrouillé au début du match (heure du serveur),
// aucun % avant le début, notation contre l'algo sur les mêmes matchs, classement à partir de 30 choix, gagnant du mois.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { classer, noter, gagnantDuMois, SEUIL } from './arena.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com';
function r2() {
  const m = new Map(), v = new Map();
  return { m,
    get: async (k) => (m.has(k) ? { body: m.get(k), size: m.get(k).length, etag: 'e' + (v.get(k) || 0), text: async () => m.get(k) } : null),
    put: async (k, x, o = {}) => { if (o.onlyIf && o.onlyIf.etagMatches && o.onlyIf.etagMatches !== 'e' + (v.get(k) || 0)) return null; m.set(k, String(x)); v.set(k, (v.get(k) || 0) + 1); return { key: k }; },
    delete: async (k) => { m.delete(k); v.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }) };
}
const iso = (t) => new Date(t).toISOString().slice(0, 16);
function monde() {
  const C = r2(), mails = [], tg = [];
  globalThis.fetch = async (u, o) => {
    u = String(u);
    if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    if (u.startsWith('https://api.telegram.org/')) { tg.push(JSON.parse(o.body)); return new Response('{"ok":true}', { status: 200 }); }
    return new Response('x', { status: 404 });
  };
  const jour = new Date().toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
  const site = { matchs: [{ uid: 'futur', p_home: 0.71 }, { uid: 'parti', p_home: 0.64 }],
    defi: { jour, matchs: [{ uid: 'futur', home: 'A Un', away: 'B Deux', tournoi: 'T', circuit: 'ATP', debut: iso(Date.now() + 3600e3) },
      { uid: 'parti', home: 'C Trois', away: 'D Quatre', tournoi: 'T', circuit: 'WTA', debut: iso(Date.now() - 600e3) }],
    passes: { futur: { jour, home: 'A Un', away: 'B Deux' }, parti: { jour, home: 'C Trois', away: 'D Quatre' } } } };
  C.m.set('site/algo/site.json', JSON.stringify(site));
  return { env: { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b', TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1' }, mails, tg, C, site, jour };
}
const post = (chemin, corps, h = {}) => new Request(SITE + chemin, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE, ...h }, body: JSON.stringify(corps) });
const get = (chemin, h = {}) => new Request(SITE + chemin, { headers: h });
const cookie = (r) => (r.headers.get('Set-Cookie') || '').split(';')[0];
const lienDe = (mail, cle) => new URL(mail.htmlContent.match(/href="([^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get(cle);

test('556 : jouer — compte confirmé, verrou au début, aucun % avant, pseudo', async () => {
  const { env, mails, C } = monde();
  let e = await (await worker.fetch(get('/arena/api/etat'), env)).json();
  assert.equal(e.ok, true);
  assert.equal(e.moi, null);
  const f = e.matchs.find((m) => m.uid === 'futur'), p = e.matchs.find((m) => m.uid === 'parti');
  assert.equal(f.commence, false);
  assert.equal('p_home' in f, false);                                  // jamais le % avant le début
  assert.equal(p.commence, true);
  assert.equal(p.p_home, 0.64);                                         // commencé : le % (déjà public)
  assert.equal((await worker.fetch(post('/arena/api/choix', { uid: 'futur', c: 'home' }), env)).status, 401);
  await worker.fetch(post('/compte/api/inscription', { email: 'j@exemple.fr', mdp: 'motdepasse1' }), env);
  const c = cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails.at(-1), 'verifier') }), env));
  let r = await (await worker.fetch(post('/arena/api/choix', { uid: 'futur', c: 'away' }, { Cookie: c }), env)).json();
  assert.equal(r.ok, true);
  assert.equal((await worker.fetch(post('/arena/api/choix', { uid: 'parti', c: 'home' }, { Cookie: c }), env)).status, 409);
  assert.equal((await worker.fetch(post('/arena/api/choix', { uid: 'inconnu', c: 'home' }, { Cookie: c }), env)).status, 400);
  assert.equal((await worker.fetch(post('/arena/api/choix', { uid: 'futur', c: 'nul' }, { Cookie: c }), env)).status, 400);
  assert.equal((await worker.fetch(post('/arena/api/pseudo', { pseudo: 'x' }, { Cookie: c }), env)).status, 400);
  assert.equal((await worker.fetch(post('/arena/api/pseudo', { pseudo: 'GameSetAlgo' }, { Cookie: c }), env)).status, 400);
  assert.equal((await (await worker.fetch(post('/arena/api/pseudo', { pseudo: 'Rafa Fan 7' }, { Cookie: c }), env)).json()).pseudo, 'Rafa Fan 7');
  e = await (await worker.fetch(get('/arena/api/etat', { Cookie: c }), env)).json();
  assert.equal(e.matchs.find((m) => m.uid === 'futur').choix, 'away');
  assert.equal(e.moi.pseudo, 'Rafa Fan 7');
  // le compte supprimé : ses choix aussi
  const id = [...C.m.keys()].find((k) => k.startsWith('arena/u/'));
  assert.ok(id);
  await worker.fetch(post('/compte/api/supprimer', { mdp: 'motdepasse1' }, { Cookie: c }), env);
  assert.equal(C.m.has(id), false);
});

test('556 : notation contre l’algo sur les mêmes matchs, seuil de 30, gagnant', () => {
  const passes = {}, choixA = {}, choixB = {}, choixC = {};
  for (let i = 0; i < 40; i++) {
    passes['m' + i] = { jour: '2026-11-' + String(1 + (i % 28)).padStart(2, '0'), gagnant: 'home', algo: i < 30 ? 'home' : 'away' };   // algo : 30/40
    choixA['m' + i] = { c: i < 34 ? 'home' : 'away' };                 // A : 34/40 → bat l'algo
    if (i < 35) choixB['m' + i] = { c: i < 20 ? 'home' : 'away' };      // B : 20/35
    if (i < 10) choixC['m' + i] = { c: 'home' };                        // C : 10 choix, pas classé
  }
  passes.ab = { jour: '2026-11-03', annule: true };
  choixA.ab = { c: 'home' };
  assert.deepEqual(noter(choixA, passes, '2026-11'), { n: 40, bons: 34, algo: 30 });
  const c = classer([{ id: 'a', pseudo: 'A', choix: choixA }, { id: 'b', pseudo: 'B', choix: choixB, plus: true }, { id: 'c', choix: choixC }], passes, '2026-11');
  assert.equal(SEUIL, 30);
  assert.deepEqual(c.joueurs.map((x) => [x.rang, x.pseudo, x.bat]), [[1, 'A', true], [2, 'B', false]]);
  assert.equal(c.en_course, 3);
  assert.deepEqual(c.algo, { n: 40, bons: 30, pct: 0.75 });
  assert.deepEqual(c.gagnant, { id: 'a', pseudo: 'A', plus: false });
  assert.equal(classer([], passes, '2026-10').algo.n, 0);
});

test('556 : gagnant du mois — une alerte, une seule fois, du 1er au 3', async () => {
  const { env, tg, C } = monde();
  const passes = {};
  for (let i = 0; i < 30; i++) passes['m' + i] = { jour: '2026-11-10', gagnant: 'home', algo: i < 20 ? 'home' : 'away' };
  C.m.set('site/algo/site.json', JSON.stringify({ defi: { jour: '2026-12-01', matchs: [], passes } }));
  const ch = {}; for (let i = 0; i < 30; i++) ch['m' + i] = { c: 'home' };
  C.m.set('arena/u/abc123.json', JSON.stringify({ pseudo: 'Champion', choix: ch }));
  assert.equal(await gagnantDuMois(env, Date.parse('2026-12-15T08:00:00Z')), null);   // pas le 15
  const c = await gagnantDuMois(env, Date.parse('2026-12-01T08:00:00Z'));
  assert.equal(c.gagnant.pseudo, 'Champion');
  assert.match(tg.at(-1).text, /Arena · 2026-11 : Champion a battu l'algo \(30\/30 contre 20/);
  assert.equal(await gagnantDuMois(env, Date.parse('2026-12-02T08:00:00Z')), null);   // déjà fait
  assert.ok(C.m.has('arena/gagnants/2026-11.json'));
});
