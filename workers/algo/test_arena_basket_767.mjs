// Paquet 767 (08/12/2026, Lucas : « ajouter le basket à l'Arena ») — le basket (EuroLeague, EuroCup) dans les 5 matchs
// du jour : règle fixe (EuroLeague d'abord, plus belle affiche, jamais les matchs offerts, jamais la confiance de
// l'algo), au plus BASKET_N places, % caché avant le début, notation depuis arena/basket.json (score final).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import worker from './worker.js';
import { candidatsBasket, candidatsAutres, noterAutres, noterEnDirect, BASKET_N, ARENA_N, viderMemoire } from './arena.js';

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
// horloge fixée à 9 h (Paris, hiver) du jour : les matchs du soir restent dans la journée
function monde(ctx, tennis = 5) {
  const vrai = Date.now, d0 = vrai(), jour = new Date().toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
  const fixe = Date.parse(jour + 'T08:00:00Z');
  Date.now = () => fixe + (vrai() - d0);
  ctx.after(() => { Date.now = vrai; });
  const C = r2(), mails = [];
  globalThis.fetch = async (u, o) => {
    u = String(u);
    if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    if (u.startsWith('https://api.telegram.org/')) return new Response('{"ok":true}', { status: 200 });
    return new Response('x', { status: 404 });
  };
  const T = Array.from({ length: tennis }, (_, i) => ({ uid: 'ten' + i, home: 'Joueur A' + i, away: 'Joueur B' + i, tournoi: 'T', circuit: 'ATP', debut: iso(Date.now() + (2 + i) * 3600e3) }));
  const site = { matchs: T.map((m) => ({ uid: m.uid, p_home: 0.6 })), defi: { jour, matchs: T, passes: {} } };
  C.m.set('site/algo/site.json', JSON.stringify(site));
  viderMemoire();
  return { env: { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b', TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1' }, C, mails, jour };
}
const t = (h) => Math.floor(Date.now() / 1000) + h * 3600;
const B = (id, comp, h, niveau, x = {}) => ({ id, comp, t: t(h), h: 'Dom ' + id, a: 'Ext ' + id, tournoi: comp === 'E' ? 'EuroLeague' : 'EuroCup', statut: 'a_venir', p_h: 0.6, niveau, ...x });
const post = (chemin, corps, h = {}) => new Request(SITE + chemin, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE, ...h }, body: JSON.stringify(corps) });
const get = (chemin, h = {}) => new Request(SITE + chemin, { headers: h });
const cookie = (r) => (r.headers.get('Set-Cookie') || '').split(';')[0];
const lienDe = (mail, cle) => new URL(mail.htmlContent.match(/href="([^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get(cle);

test('767 : règle fixe — EuroLeague d\'abord, plus belle affiche, sans les offerts, du jour et à venir, jamais la confiance', (ctx) => {
  const { jour } = monde(ctx);
  const now = Date.now();
  const doc = { matchs: [B('U1', 'U', 9, 1.9), B('E1', 'E', 10, 1.2), B('E2', 'E', 11, 1.5), B('E3', 'E', 10, 1.8, { offert: true }),
    B('E4', 'E', -1, 1.9), B('E5', 'E', 40, 1.9), B('E6', 'E', 10, 1.9, { statut: 'termine' }), { ...B('E7', 'E', 10, 1.9), p_h: undefined }] };
  const L = candidatsBasket(doc, jour, now);
  assert.deepEqual(L.map((m) => m.uid), ['basket:E2', 'basket:E1', 'basket:U1']);
  assert.deepEqual([L[0].sport, L[0].home, L[0].away, L[0].tournoi], ['basket', 'Dom E2', 'Ext E2', 'EuroLeague']);
  assert.equal('p_h' in L[0] || 'p_home' in L[0], false);                     // jamais le % dans la liste du jour
  doc.matchs[1].p_h = 0.99;                                                   // la confiance de l'algo ne change rien
  assert.deepEqual(candidatsBasket(doc, jour, now).map((m) => m.uid), ['basket:E2', 'basket:E1', 'basket:U1']);
  assert.deepEqual(candidatsBasket(null, jour, now), []);                     // sans fichier : rien
  assert.deepEqual(candidatsAutres({ basket: doc }, jour, now), []);          // le basket ne passe pas par la règle ping/badminton
  assert.equal(BASKET_N <= ARENA_N && BASKET_N >= 1, true);
});

test('767 : notation — vainqueur du score, choix de l\'algo = % publié avant le match ; le direct du tennis ne note pas le basket', () => {
  const autres = { 'basket:E1': { jour: '2026-12-09', sport: 'basket', home: 'A', away: 'B' }, 'basket:E2': { jour: '2026-12-09', sport: 'basket', home: 'C', away: 'D' },
    'basket:E3': { jour: '2026-12-09', sport: 'basket', home: 'E', away: 'F' } };
  const doc = { matchs: [{ id: 'E1', statut: 'termine', g: 2, p_h: 0.634, score: '79-88' }, { id: 'E2', statut: 'termine', g: 1, p_h: 0.5, score: '101-99' },
    { id: 'E3', statut: 'termine', p_h: 0.7 }] };                             // E3 : pas de vainqueur (score à égalité à la source) → pas noté
  assert.equal(noterAutres(autres, { basket: doc }), true);
  assert.deepEqual(autres['basket:E1'], { jour: '2026-12-09', sport: 'basket', home: 'A', away: 'B', gagnant: 'away', algo: 'home', p_home: 0.634, score: '79-88' });
  assert.deepEqual([autres['basket:E2'].gagnant, autres['basket:E2'].algo], ['home', 'home']);
  assert.equal('gagnant' in autres['basket:E3'], false);
  const passes = { 'basket:E9': { home: 'Real Madrid', away: 'Monaco', sport: 'basket', debut: '2026-12-09T19:00' } };
  noterEnDirect(passes, [{ home: 'Real Madrid', away: 'Monaco', gagnant: 'home' }], { 'basket:E9': 0.6 });
  assert.equal('gagnant' in passes['basket:E9'], false);
});

test('767 : un soir de basket — 2 places sur 5, tennis d\'abord, % caché avant le début, liste stable, vote puis notation', async (ctx) => {
  const { env, C, mails, jour } = monde(ctx);
  const bk = { matchs: [B('E2026_1', 'E', 10, 1.2), B('E2026_2', 'E', 11, 1.5), B('E2026_3', 'E', 10, 1.9, { offert: true }), B('U2026_7', 'U', 9, 1.9)] };
  C.m.set('arena/basket.json', JSON.stringify(bk)); viderMemoire();
  let e = await (await worker.fetch(get('/arena/api/etat'), env)).json();
  assert.deepEqual(e.matchs.map((m) => m.uid), ['ten0', 'ten1', 'ten2', 'basket:E2026_2', 'basket:E2026_1']);
  const m2 = e.matchs.find((m) => m.uid === 'basket:E2026_2');
  assert.deepEqual([m2.sport, m2.home, m2.away, m2.tournoi, m2.commence], ['basket', 'Dom E2026_2', 'Ext E2026_2', 'EuroLeague', false]);
  assert.equal('p_home' in m2, false);                                        // à venir : jamais le %
  // l'offert est libéré et un nouveau tennis arrive : la liste du jour ne bouge plus
  bk.matchs[2].offert = false;
  C.m.set('arena/basket.json', JSON.stringify(bk)); viderMemoire();
  e = await (await worker.fetch(get('/arena/api/etat'), env)).json();
  assert.deepEqual(e.matchs.map((m) => m.uid), ['ten0', 'ten1', 'ten2', 'basket:E2026_2', 'basket:E2026_1']);
  // vote, puis le match se joue : noté depuis le fichier du basket
  await worker.fetch(post('/compte/api/inscription', { email: 'bk@exemple.fr', mdp: 'motdepasse1' }), env);
  const c = cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails.at(-1), 'verifier') }), env));
  assert.equal((await (await worker.fetch(post('/arena/api/choix', { uid: 'basket:E2026_2', c: 'away' }, { Cookie: c }), env)).json()).ok, true);
  // commencé (heure passée), pas encore de résultat : choix verrouillé, % de l'algo visible
  bk.matchs[1] = { ...bk.matchs[1], t: t(-1), p_h: 0.62 };
  C.m.set('arena/basket.json', JSON.stringify(bk)); viderMemoire();
  assert.equal((await worker.fetch(post('/arena/api/choix', { uid: 'basket:E2026_2', c: 'home' }, { Cookie: c }), env)).status, 409);
  e = await (await worker.fetch(get('/arena/api/etat', { Cookie: c }), env)).json();
  let x = e.matchs.find((m) => m.uid === 'basket:E2026_2');
  assert.deepEqual([x.commence, x.p_home, x.choix, x.gagnant], [true, 0.62, 'away', undefined]);
  bk.matchs[1] = { ...bk.matchs[1], statut: 'termine', g: 2, score: '81-90' };
  C.m.set('arena/basket.json', JSON.stringify(bk)); viderMemoire();
  e = await (await worker.fetch(get('/arena/api/etat', { Cookie: c }), env)).json();
  x = e.matchs.find((m) => m.uid === 'basket:E2026_2');
  assert.deepEqual([x.gagnant, x.algo, x.p_home, x.choix, x.score], ['away', 'home', 0.62, 'away', '81-90']);
  assert.deepEqual([e.moi.mois.n, e.moi.mois.bons, e.moi.mois.algo], [1, 1, 0]);
  assert.equal(JSON.parse(C.m.get('arena/autres.json'))['basket:E2026_2'].sport, 'basket');
  assert.equal(JSON.parse(C.m.get(`arena/jours/${jour}.json`)).matchs.length, 5);
});

test('767 : sans basket rien ne change ; liste déjà pleine : aucun match retiré ; un seul candidat : une seule place', async (ctx) => {
  const { env, C } = monde(ctx);
  let e = await (await worker.fetch(get('/arena/api/etat'), env)).json();
  assert.deepEqual(e.matchs.map((m) => m.uid), ['ten0', 'ten1', 'ten2', 'ten3', 'ten4']);
  C.m.set('arena/basket.json', JSON.stringify({ matchs: [B('E2026_1', 'E', 10, 1.2)] })); viderMemoire();
  e = await (await worker.fetch(get('/arena/api/etat'), env)).json();
  assert.deepEqual(e.matchs.map((m) => m.uid), ['ten0', 'ten1', 'ten2', 'ten3', 'ten4']);
  const w = monde(ctx);
  w.C.m.set('arena/basket.json', JSON.stringify({ matchs: [B('E2026_1', 'E', 10, 1.2), B('E2026_3', 'E', 10, 1.9, { offert: true })] })); viderMemoire();
  e = await (await worker.fetch(get('/arena/api/etat'), w.env)).json();
  assert.deepEqual(e.matchs.map((m) => m.uid), ['ten0', 'ten1', 'ten2', 'ten3', 'basket:E2026_1']);
});

test('767 : jour creux — basket, puis ping et badminton pour compléter', async (ctx) => {
  const { env, C } = monde(ctx, 1);
  C.m.set('arena/basket.json', JSON.stringify({ matchs: [B('E2026_1', 'E', 10, 1.2), B('E2026_2', 'E', 11, 1.5), B('E2026_4', 'E', 11, 1.1)] }));
  C.m.set('site/algo/tt.json', JSON.stringify({ matchs: [{ id: 1, ligue: 'Poland', t: t(2), tournoi: 'Liga Pro', h: 'Jan A', a: 'Piotr B', statut: 'a_venir', p_h: 0.7, elo_somme: 3000 }] }));
  C.m.set('site/algo/bad.json', JSON.stringify({ matchs: [{ id: 9, t: t(5), tournoi: 'Syed Modi', epreuve: 'simple messieurs', h: 'Lee Z', a: 'Axelsen V', statut: 'a_venir', p_h: 0.45, elo_somme: 2500 }] }));
  viderMemoire();
  const e = await (await worker.fetch(get('/arena/api/etat'), env)).json();
  assert.deepEqual(e.matchs.map((m) => m.uid), ['ten0', 'basket:E2026_2', 'basket:E2026_1', 'tt:1', 'bad:9']);   // jamais plus de BASKET_N
});

test('767 : la page et le mail — basket en français et en anglais, pictogramme, aucun mot interdit ajouté', () => {
  const html = readFileSync(new URL('../../algo/arena.html', import.meta.url), 'utf8'), js = readFileSync(new URL('./arena.js', import.meta.url), 'utf8');
  assert.match(html, /basket les soirs d'EuroLeague et d'EuroCup/);
  assert.match(html, /basketball on EuroLeague and EuroCup nights/);
  assert.match(html, /jusqu'à 2 des 5 matchs sont des matchs de basket/);
  assert.match(html, /up to 2 of the 5 matches are basketball games/);
  assert.equal(html.split("m.sport==='basket'?'🏀 '").length - 1, 2);         // matchs du jour et derniers résultats
  assert.match(html, /if\(m\.sport==='basket'\)return '\/basket'/);
  assert.match(js, /basket les soirs d’EuroLeague/);
  assert.match(js, /basketball on EuroLeague and EuroCup nights/);
  for (const l of [...html.split('\n'), ...js.split('\n')].filter((x) => /basket/i.test(x) && !/^\s*\/\//.test(x)))
    for (const ph of l.split(/(?<=[.!?:;])\s|',|",/).filter((x) => /basket/i.test(x)))
      assert.doesNotMatch(ph, /\bcotes?\b|\bparis?\b|marché|pinnacle|\bvalue\b/i, ph.slice(0, 160));
});
