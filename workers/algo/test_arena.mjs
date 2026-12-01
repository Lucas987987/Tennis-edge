// Paquet 556 — Arena « Défie l'algo » : choix d'un compte confirmé, verrouillé au début du match (heure du serveur),
// aucun % avant le début, notation contre l'algo sur les mêmes matchs, classement à partir de 30 choix, gagnant du mois.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { classer, noter, gagnantDuMois, historiqueMois, vueHistorique, SEUIL, viderMemoire } from './arena.js';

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
  C.m.set('site/algo/site.json', JSON.stringify({ defi: { jour: '2026-12-01', matchs: [], passes } })); viderMemoire();
  const ch = {}; for (let i = 0; i < 30; i++) ch['m' + i] = { c: 'home' };
  C.m.set('arena/u/abc123.json', JSON.stringify({ pseudo: 'Champion', choix: ch }));
  assert.equal(await gagnantDuMois(env, Date.parse('2026-12-15T08:00:00Z')), null);   // pas le 15
  const c = await gagnantDuMois(env, Date.parse('2026-12-01T08:00:00Z'));
  assert.equal(c.gagnant.pseudo, 'Champion');
  assert.match(tg.at(-1).text, /Arena · 2026-11 : Champion a battu l'algo \(30\/30 contre 20/);
  assert.equal(await gagnantDuMois(env, Date.parse('2026-12-02T08:00:00Z')), null);   // déjà fait
  assert.ok(C.m.has('arena/gagnants/2026-11.json'));
});

test('557 : inscription — e-mail de bienvenue et message Telegram, une seule fois', async () => {
  const { env, mails, tg } = monde();
  env.TELEGRAM_SITE_CHAT_ID = '-100';
  await worker.fetch(post('/compte/api/inscription', { email: 'k@exemple.fr', mdp: 'motdepasse1' }), env);
  const c = cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails.at(-1), 'verifier') }), env));
  const avant = mails.length;
  let r = await (await worker.fetch(post('/arena/api/choix', { uid: 'futur', c: 'home' }, { Cookie: c }), env)).json();
  assert.equal(r.nouveau, true);
  assert.equal(mails.length, avant + 1);
  assert.match(mails.at(-1).subject, /Bienvenue dans l'Arena/);
  assert.match(mails.at(-1).htmlContent, /Défie l'algo|D&#39;éfie|Défie/);
  assert.match(mails.at(-1).htmlContent, /\/arena/);
  assert.match(tg.at(-1).text, /nouveau joueur dans l'Arena : Joueur [0-9A-F]{4} \(k\*\*\*@exemple\.fr\) · 1 joueur en tout/);
  r = await (await worker.fetch(post('/arena/api/choix', { uid: 'futur', c: 'away' }, { Cookie: c }), env)).json();
  assert.equal(r.nouveau, false);
  assert.equal(mails.length, avant + 1);                                         // une seule fois
});

test('557 : noté en direct dès la fin du match, puis la notation officielle ; flamme', async () => {
  const { noterEnDirect, serie } = await import('./arena.js');
  const passes = { a: { jour: '2026-11-29', home: 'Jannik Sinner', away: 'Carlos Alcaraz', debut: '2026-11-29T10:00' },
    b: { jour: '2026-11-29', home: 'Iga Swiatek', away: 'Coco Gauff', debut: '2026-11-29T11:00' },
    c: { jour: '2026-11-29', home: 'A Un', away: 'B Deux', debut: '2026-11-29T12:00', gagnant: 'home', algo: 'away' } };
  const debut = Date.parse('2026-11-29T10:00:00Z') / 1000;
  noterEnDirect(passes, [{ home: 'Alcaraz C.', away: 'Sinner J.', gagnant: 'home', debut },                 // inversé
    { home: 'Swiatek I.', away: 'Gauff C.', gagnant: 'away', debut, statut: { texte: 'Retired' } }], { a: 0.58, b: 0.7, c: 0.2 });
  assert.deepEqual([passes.a.gagnant, passes.a.algo, passes.a.provisoire], ['away', 'home', true]);
  assert.equal(passes.b.gagnant, undefined);                                    // abandon : on attend l'officiel
  assert.equal(passes.c.algo, 'away');                                           // déjà noté : pas touché
  const P = {}; const ch = {};
  for (let i = 0; i < 6; i++) { P['m' + i] = { gagnant: 'home', debut: `2026-11-2${i}T10:00` }; ch['m' + i] = { c: i < 2 ? 'away' : 'home' }; }
  assert.equal(serie(ch, P), 4);
  ch.m5.c = 'away';
  assert.equal(serie(ch, P), 0);
});

test('558 : la foule — comptée à chaque vote, montrée après son vote, archivée au jugement, bilan du matin', async () => {
  const { env, mails, tg, C } = monde();
  env.TELEGRAM_SITE_CHAT_ID = '-100';
  const joueur = async (email) => {
    await worker.fetch(post('/compte/api/inscription', { email, mdp: 'motdepasse1' }), env);
    return cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails.at(-1), 'verifier') }), env));
  };
  const a = await joueur('a1@exemple.fr'), b = await joueur('b1@exemple.fr'), c = await joueur('c1@exemple.fr');
  let r = await (await worker.fetch(post('/arena/api/choix', { uid: 'futur', c: 'home' }, { Cookie: a }), env)).json();
  assert.deepEqual(r.foule, { n: 1, home: 1, away: 0 });
  r = await (await worker.fetch(post('/arena/api/choix', { uid: 'futur', c: 'away' }, { Cookie: b }), env)).json();
  assert.deepEqual(r.foule, { n: 2, home: 1, away: 1 });
  r = await (await worker.fetch(post('/arena/api/choix', { uid: 'futur', c: 'away' }, { Cookie: a }), env)).json();   // A change d'avis
  assert.deepEqual(r.foule, { n: 2, home: 0, away: 2 });
  // C n'a pas voté : il ne voit pas la foule d'un match à venir
  let e = await (await worker.fetch(get('/arena/api/etat', { Cookie: c }), env)).json();
  assert.equal('foule' in e.matchs.find((m) => m.uid === 'futur'), false);
  e = await (await worker.fetch(get('/arena/api/etat', { Cookie: a }), env)).json();
  const fm = e.matchs.find((m) => m.uid === 'futur');
  assert.deepEqual(fm.foule, { n: 2, home: 0, away: 2 });
  assert.equal('p_home' in fm, false);                                          // toujours pas le % de l'algo avant le début
  // retrait d'un vote
  r = await (await worker.fetch(post('/arena/api/choix', { uid: 'futur', c: null }, { Cookie: b }), env)).json();
  const f = JSON.parse(C.m.get('arena/foule/futur.json'));
  assert.deepEqual([f.h, f.a, f.h_plus, f.a_plus], [0, 1, 0, 0]);
  // jugé officiellement → archivé ; le bilan de la veille part dans le canal du site
  const { archiverFoule, texteBilanArena, quotidienArena } = await import('./arena.js');
  const site = JSON.parse(C.m.get('site/algo/site.json'));
  const hier = new Date(Date.now() - 86400e3).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
  site.defi.passes.futur = { ...site.defi.passes.futur, jour: hier, debut: '2026-11-28T18:00', gagnant: 'away', algo: 'away', p_home: 0.38, score: '4-6 3-6' };
  C.m.set('site/algo/site.json', JSON.stringify(site)); viderMemoire();
  assert.equal(await archiverFoule(env, site.defi.passes), 1);
  const g = JSON.parse(C.m.get('arena/foule/futur.json'));
  assert.deepEqual([g.gagnant, g.algo, g.p_home], ['away', 'away', 0.38]);
  assert.equal(await archiverFoule(env, site.defi.passes), 0);                   // une seule fois
  await quotidienArena(env);
  // 01/12/2026 : du 1er au 3 du mois, l'alerte du gagnant du mois (« Arena · AAAA-MM ») part aussi : on lit le bilan du jour
  const t = tg.filter((x) => /Arena · \d\d\/\d\d/.test(x.text)).at(-1).text;
  assert.match(t, /Majorité des joueurs : 1\/1 · algo : 1\/1/);
  assert.match(t, /✅✅ A Un – B Deux : joueurs 100 % B Deux \(1 vote\), algo B Deux \(62 %\) → B Deux gagne/);
  assert.match(t, /🎯 L'algo et les joueurs avaient raison : A Un – B Deux/);
  const n = tg.length; await quotidienArena(env);
  assert.equal(tg.filter((x) => /Arena · \d\d\/\d\d/.test(x.text)).length, tg.slice(0, n).filter((x) => /Arena · \d\d\/\d\d/.test(x.text)).length);   // pas deux fois
  assert.equal(texteBilanArena('2026-11-28', []), null);
  // export pour l'étude (administration, avec la clé)
  const x = await (await worker.fetch(new Request('https://algo.tennis-edge.workers.dev/compte/admin/api/arena_foule', { headers: { 'X-Cle': CLE } }), env)).json();
  assert.equal(x.matchs.length, 1);
  assert.equal(x.matchs[0].gagnant, 'away');
});

test('559 : jours creux — complété par le ping et le badminton à tour de rôle, jamais retiré, noté depuis leurs fichiers', async (ctx) => {
  // 568 : horloge fixée à 9 h (Paris) du jour : les matchs à +5 h et +6 h restent dans la journée, même le soir
  const vrai = Date.now, d0 = vrai(), j0 = new Date().toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
  const fixe = Date.parse(j0 + 'T08:00:00Z');
  Date.now = () => fixe + (vrai() - d0);
  ctx.after(() => { Date.now = vrai; });
  const { env, mails, C, jour } = monde();
  viderMemoire();
  const t = (h) => Math.floor(Date.now() / 1000) + h * 3600;
  const tt = { matchs: [
    { id: 1, ligue: 'Poland', t: t(2), tournoi: 'Liga Pro', h: 'Jan A', a: 'Piotr B', statut: 'a_venir', p_h: 0.7, elo_somme: 3000 },
    { id: 2, ligue: 'Poland', t: t(3), tournoi: 'Liga Pro', h: 'Ola C', a: 'Ewa D', statut: 'a_venir', p_h: 0.6, elo_somme: 3200, offert: true },
    { id: 3, ligue: 'International', t: t(4), tournoi: 'WTT', h: 'Ma L', a: 'Fan Z', statut: 'a_venir', p_h: 0.55, elo_somme: 3100 },
    { id: 4, ligue: 'Poland', t: t(-1), tournoi: 'Liga Pro', h: 'X Y', a: 'Z W', statut: 'en_cours', p_h: 0.5, elo_somme: 4000 }] };
  const bad = { matchs: [{ id: 9, t: t(5), tournoi: 'Syed Modi', epreuve: 'simple messieurs', h: 'Lee Zii Jia', a: 'Axelsen V', statut: 'a_venir', p_h: 0.45, elo_somme: 2500 },
    { id: 8, t: t(6), tournoi: 'Syed Modi', epreuve: 'simple dames', h: 'An S', a: 'Yamaguchi A', statut: 'a_venir', p_h: 0.5, elo_somme: 2400 }] };
  C.m.set('site/algo/tt.json', JSON.stringify(tt));
  C.m.set('site/algo/bad.json', JSON.stringify(bad));
  let e = await (await worker.fetch(get('/arena/api/etat'), env)).json();
  assert.deepEqual(e.matchs.map((m) => m.uid), ['futur', 'parti', 'tt:3', 'bad:9', 'tt:1']);   // tennis d'abord, puis à tour de rôle (Elo de chaque sport)
  assert.equal(e.matchs.find((m) => m.uid === 'tt:3').sport, 'tt');
  assert.equal('p_home' in e.matchs.find((m) => m.uid === 'bad:9'), false);       // à venir : jamais le %
  // un nouveau tennis du jour ensuite : la liste est pleine, rien n'est retiré
  const s = JSON.parse(C.m.get('site/algo/site.json'));
  s.defi.matchs.push({ uid: 'tard', home: 'E', away: 'F', tournoi: 'T', circuit: 'ATP', debut: '2030-01-01T10:00' });
  C.m.set('site/algo/site.json', JSON.stringify(s)); viderMemoire();
  e = await (await worker.fetch(get('/arena/api/etat'), env)).json();
  assert.deepEqual(e.matchs.map((m) => m.uid), ['futur', 'parti', 'tt:3', 'bad:9', 'tt:1']);
  // on vote pour un match de ping, il se joue, il est noté depuis tt.json (pronostic figé)
  await worker.fetch(post('/compte/api/inscription', { email: 'p@exemple.fr', mdp: 'motdepasse1' }), env);
  const c = cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails.at(-1), 'verifier') }), env));
  assert.equal((await (await worker.fetch(post('/arena/api/choix', { uid: 'tt:3', c: 'away' }, { Cookie: c }), env)).json()).ok, true);
  tt.matchs[2] = { ...tt.matchs[2], t: t(-2), statut: 'termine', g: 2, bon: false, manches: [[9, 11], [8, 11], [11, 5], [7, 11]] };
  C.m.set('site/algo/tt.json', JSON.stringify(tt)); viderMemoire();
  e = await (await worker.fetch(get('/arena/api/etat', { Cookie: c }), env)).json();
  const m3 = e.matchs.find((m) => m.uid === 'tt:3');
  assert.deepEqual([m3.gagnant, m3.algo, m3.p_home, m3.choix, m3.score], ['away', 'home', 0.55, 'away', '9-11 8-11 11-5 7-11']);
  assert.equal(e.moi.mois.n, 1);
  assert.equal(e.moi.mois.bons, 1);
  assert.equal(JSON.parse(C.m.get('arena/autres.json'))['tt:3'].gagnant, 'away');
  assert.equal(JSON.parse(C.m.get(`arena/jours/${jour}.json`)).matchs.length, 5);
});

test('573 : vrais horaires — un match retardé reste ouvert, un match vu commencé ne se rouvre jamais', async () => {
  const { env, mails, C } = monde();
  viderMemoire();
  const s = JSON.parse(C.m.get('site/algo/site.json'));
  // « parti » était prévu il y a 10 min mais il est retardé d'une heure : le fichier du jour le dit
  s.matchs.find((m) => m.uid === 'parti').debut_utc = new Date(Date.now() + 3600e3).toISOString();
  C.m.set('site/algo/site.json', JSON.stringify(s)); viderMemoire();
  let e = await (await worker.fetch(get('/arena/api/etat'), env)).json();
  const p = e.matchs.find((m) => m.uid === 'parti');
  assert.equal(p.commence, false);
  assert.equal('p_home' in p, false);                                   // pas de % avant la vraie heure
  await worker.fetch(post('/compte/api/inscription', { email: 'r@exemple.fr', mdp: 'motdepasse1' }), env);
  const c = cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails.at(-1), 'verifier') }), env));
  assert.equal((await (await worker.fetch(post('/arena/api/choix', { uid: 'parti', c: 'home' }, { Cookie: c }), env)).json()).ok, true);
  // « futur » : vu commencé (heure dépassée), puis le fichier recule l'heure → il reste verrouillé
  const s2 = JSON.parse(C.m.get('site/algo/site.json'));
  s2.matchs.find((m) => m.uid === 'futur').debut_utc = new Date(Date.now() - 60e3).toISOString();
  C.m.set('site/algo/site.json', JSON.stringify(s2)); viderMemoire();
  e = await (await worker.fetch(get('/arena/api/etat'), env)).json();
  assert.equal(e.matchs.find((m) => m.uid === 'futur').commence, true);
  s2.matchs.find((m) => m.uid === 'futur').debut_utc = new Date(Date.now() + 7200e3).toISOString();
  C.m.set('site/algo/site.json', JSON.stringify(s2)); viderMemoire();
  e = await (await worker.fetch(get('/arena/api/etat'), env)).json();
  assert.equal(e.matchs.find((m) => m.uid === 'futur').commence, true);
  assert.equal((await worker.fetch(post('/arena/api/choix', { uid: 'futur', c: 'home' }, { Cookie: c }), env)).status, 409);
});

test('573 : badges — 10 jours d\'affilée, une semaine contre l\'algo, 10 de suite, records des jeux', async () => {
  const { badges } = await import('./arena.js');
  const choix = {}, passes = {};
  for (let i = 0; i < 12; i++) for (const h of ['10', '14']) {      // du lundi 2 au vendredi 13 novembre 2026, 2 matchs par jour
    const jour = `2026-11-${String(2 + i).padStart(2, '0')}`, u = 'm' + i + (h === '14' ? 'b' : '');
    choix[u] = { c: 'home', jour };
    passes[u] = { jour, debut: jour + 'T' + h + ':00', gagnant: 'home', algo: i % 2 ? 'home' : 'away' };
  }
  assert.deepEqual(badges({ choix, jeux: { pom: 21, smash: 99 } }, passes), ['assidu', 'bat_semaine', 'serie10', 'pom20']);
  delete choix.m5; delete choix.m5b;                                  // un jour manqué : plus de 10 jours d'affilée
  passes.m3.gagnant = 'away'; passes.m8.gagnant = 'away';             // des erreurs : plus de série de 10
  assert.deepEqual(badges({ choix, jeux: { smash: 120 } }, passes), ['bat_semaine', 'smash100']);
  assert.deepEqual(badges({}, {}), []);
});

test('601 : les mois passés — archive complète, ancienne archive complétée une fois, podium public, score de chacun pour lui seul', async () => {
  const { env, C } = monde();
  const passes = {};
  for (let i = 0; i < 8; i++) passes['n' + i] = { jour: '2026-11-29', gagnant: 'home', algo: i < 7 ? 'home' : 'away' };
  for (let i = 0; i < 30; i++) passes['o' + i] = { jour: '2026-10-10', gagnant: 'home', algo: i < 20 ? 'home' : 'away' };
  C.m.set('site/algo/site.json', JSON.stringify({ defi: { jour: '2026-12-01', matchs: [], passes } })); viderMemoire();
  const chN = {}, chO = {};
  for (let i = 0; i < 8; i++) chN['n' + i] = { c: i < 5 ? 'home' : 'away' };
  for (let i = 0; i < 30; i++) chO['o' + i] = { c: 'home' };
  C.m.set('arena/u/abc123.json', JSON.stringify({ pseudo: 'Champion', choix: { ...chN, ...chO } }));
  C.m.set('arena/u/zzz999.json', JSON.stringify({ pseudo: 'Autre', choix: { n0: { c: 'away' } } }));
  // octobre : archivé par 601 (tout le classement) ; novembre : archive d'avant 601 (sans classement)
  await gagnantDuMois(env, Date.parse('2026-11-01T08:00:00Z'));
  const oct = JSON.parse(C.m.get('arena/gagnants/2026-10.json'));
  assert.equal(oct.gagnant.pseudo, 'Champion');
  assert.deepEqual([oct.algo.bons, oct.algo.n, oct.joueurs, oct.classement.joueurs[0].pseudo], [20, 30, 1, 'Champion']);
  assert.deepEqual(oct.scores.abc123, { n: 30, bons: 30, algo: 20, rang: 1 });
  C.m.set('arena/gagnants/2026-11.json', JSON.stringify({ mois: '2026-11', le: '2026-12-01T07:00:00Z', gagnant: null, algo: { n: 8, bons: 7 }, joueurs: 0, battent: 0 }));
  C.m.set('arena/gagnants/2026-12.json', JSON.stringify({ mois: '2026-12', gagnant: null }));      // mois en cours : ignoré
  const t = Date.parse('2026-12-01T09:00:00Z');
  const H = await historiqueMois(env, t);
  assert.deepEqual(H.mois.map((a) => a.mois), ['2026-11', '2026-10']);
  const nov = JSON.parse(C.m.get('arena/gagnants/2026-11.json'));
  assert.deepEqual([nov.algo.bons, nov.algo.n, nov.gagnant, nov.scores.abc123.bons, nov.scores.zzz999.n], [7, 8, null, 5, 1]);   // complétée
  const V = vueHistorique(H, 'abc123');
  assert.deepEqual(V[0].moi, { n: 8, bons: 5, algo: 7, rang: null });
  assert.equal(V[1].gagnant, 'Champion');
  assert.deepEqual(V[1].podium, [{ rang: 1, pseudo: 'Champion', bons: 30, n: 30, bat: true }]);
  assert.equal(JSON.stringify(vueHistorique(H, 'zzz999')).includes('"bons":5'), false);            // jamais le score d'un autre
  assert.equal(JSON.stringify(vueHistorique(H, null)).includes('scores'), false);
  C.m.delete('arena/u/abc123.json');                                                                 // en cache : pas recalculé
  assert.equal((await historiqueMois(env, t + 600e3)).mois.length, 2);
  // la page reçoit l'historique
  const e = await (await worker.fetch(get('/arena/api/etat'), env)).json();
  assert.ok(Array.isArray(e.historique));
});
