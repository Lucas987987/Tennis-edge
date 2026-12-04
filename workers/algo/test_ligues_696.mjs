// Paquet 696 — ligues privées de l'Arena : créer, rejoindre par code, classement entre membres, quitter, compte supprimé.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { classerLigue, nomLigue, nouveauCode, CODE_LIGUE, cleLigue, LIGUES_MAX, viderMemoire } from './arena.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com';
function r2() {
  const m = new Map();
  return { m,
    get: async (k) => (m.has(k) ? { body: m.get(k), size: m.get(k).length, etag: 'e', text: async () => m.get(k) } : null),
    put: async (k, x) => { m.set(k, String(x)); return { key: k }; },
    delete: async (k) => { m.delete(k); },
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
  const site = { matchs: [], defi: { jour, matchs: [{ uid: 'futur', home: 'A Un', away: 'B Deux', tournoi: 'T', circuit: 'ATP', debut: iso(Date.now() + 3600e3) }],
    passes: { futur: { jour, home: 'A Un', away: 'B Deux' } } } };
  C.m.set('site/algo/site.json', JSON.stringify(site));
  return { env: { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b', TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1' }, mails, tg, C };
}
const post = (chemin, corps, h = {}) => new Request(SITE + chemin, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE, ...h }, body: JSON.stringify(corps) });
const get = (chemin, h = {}) => new Request(SITE + chemin, { headers: h });
const cookie = (r) => (r.headers.get('Set-Cookie') || '').split(';')[0];
const lienDe = (mail, cle) => new URL(mail.htmlContent.match(/href="([^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get(cle);

test('696 : noms, codes et classement d’une ligue (bons choix d’abord, jamais les identifiants côté page)', () => {
  assert.equal(nomLigue('  Tennis   du bureau '), 'Tennis du bureau');
  for (const x of ['ab', 'x'.repeat(31), '<script>', 'Ligue GameSetAlgo']) assert.equal(nomLigue(x), null, x);
  let i = 0; const code = nouveauCode((n) => Uint8Array.from({ length: n }, () => i++ * 7));
  assert.ok(CODE_LIGUE.test(code), code);
  const L = { membres: { a: { p: 'Ancien' }, b: { p: 'Bea' }, c: { p: 'Cid' } } };
  const c = { joueurs: [{ id: 'a', pseudo: 'Ana', n: 30, bons: 20, algo: 18, serie: 4 }], course: [{ id: 'b', pseudo: 'Bea', n: 10, bons: 8, algo: 9 }, { id: 'z', pseudo: 'Hors', n: 40, bons: 39, algo: 1 }] };
  const G = classerLigue(L, c);
  assert.deepEqual(G.map((x) => [x.rang, x.pseudo, x.bons, x.n, x.bat]), [[1, 'Ana', 20, 30, true], [2, 'Bea', 8, 10, false], [3, 'Cid', 0, 0, false]]);
});

test('696 : créer, inviter, rejoindre, classement des membres, quitter, compte supprimé', async () => {
  viderMemoire();
  const { env, mails, tg, C } = monde();
  env.TELEGRAM_SITE_CHAT_ID = '-100';
  const joueur = async (email) => {
    await worker.fetch(post('/compte/api/inscription', { email, mdp: 'motdepasse1' }), env);
    return cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails.at(-1), 'verifier') }), env));
  };
  const a = await joueur('a@exemple.fr'), b = await joueur('b@exemple.fr');
  assert.equal((await worker.fetch(post('/arena/api/ligue_creer', { nom: 'Tennis du bureau' }), env)).status, 401);
  assert.equal((await worker.fetch(post('/arena/api/ligue_creer', { nom: 'x' }, { Cookie: a }), env)).status, 400);
  await worker.fetch(post('/arena/api/pseudo', { pseudo: 'Lucas' }, { Cookie: a }), env);
  let r = await (await worker.fetch(post('/arena/api/ligue_creer', { nom: 'Tennis du bureau' }, { Cookie: a }), env)).json();
  assert.equal(r.ok, true); assert.ok(CODE_LIGUE.test(r.code)); assert.equal(r.membres, 1);
  const code = r.code;
  assert.ok(tg.some((x) => /nouvelle ligue privée/.test(x.text) && !/Tennis du bureau/.test(x.text)));   // jamais le nom de la ligue dans le canal
  // l'invitation : nom, membres, créateur (pseudo) ; aucun compte requis
  let v = await (await worker.fetch(get('/arena/api/ligue?code=' + code), env)).json();
  assert.deepEqual([v.ok, v.nom, v.membres, v.par, v.pleine], [true, 'Tennis du bureau', 1, 'Lucas', false]);
  assert.equal((await worker.fetch(get('/arena/api/ligue?code=ZZZZZZ'), env)).status, 404);
  assert.equal((await worker.fetch(post('/arena/api/ligue_rejoindre', { code: 'ZZZZZZ' }, { Cookie: b }), env)).status, 404);
  r = await (await worker.fetch(post('/arena/api/ligue_rejoindre', { code: code.toLowerCase() }, { Cookie: b }), env)).json();
  assert.equal(r.ok, true); assert.equal(r.membres, 2);
  r = await (await worker.fetch(post('/arena/api/ligue_rejoindre', { code }, { Cookie: b }), env)).json();   // deux fois : rien ne change
  assert.equal(r.membres, 2);
  // le classement de la ligue dans l'état : pseudos et scores, jamais d'identifiant ni de choix
  await worker.fetch(post('/arena/api/choix', { uid: 'futur', c: 'home' }, { Cookie: b }), env);
  let e = await (await worker.fetch(get('/arena/api/etat', { Cookie: b }), env)).json();
  const g = e.moi.ligues[0];
  assert.equal(g.nom, 'Tennis du bureau'); assert.equal(g.membres, 2); assert.equal(g.admin, false);
  assert.deepEqual(g.joueurs.map((x) => x.pseudo).sort(), ['Joueur ' + g.joueurs.find((x) => x.moi).pseudo.slice(-4), 'Lucas'].sort());
  for (const x of g.joueurs) { assert.equal('id' in x, false); assert.equal('choix' in x, false); }
  assert.equal(JSON.stringify(e.moi.ligues).includes('home'), false);
  // le pseudo suit dans la ligue
  await worker.fetch(post('/arena/api/pseudo', { pseudo: 'Bea 2' }, { Cookie: b }), env);
  assert.ok(Object.values(JSON.parse(C.m.get(cleLigue(code))).membres).some((m) => m.p === 'Bea 2'));
  // le créateur part : la ligue reste, confiée au plus ancien membre ; le dernier part : la ligue disparaît
  r = await (await worker.fetch(post('/arena/api/ligue_quitter', { code }, { Cookie: a }), env)).json();
  assert.equal(r.membres, 1);
  e = await (await worker.fetch(get('/arena/api/etat', { Cookie: b }), env)).json();
  assert.equal(e.moi.ligues[0].admin, true);
  e = await (await worker.fetch(get('/arena/api/etat', { Cookie: a }), env)).json();
  assert.deepEqual(e.moi.ligues, []);
  // compte supprimé : retiré de ses ligues (ici la dernière : la ligue disparaît)
  await worker.fetch(post('/compte/api/supprimer', { mdp: 'motdepasse1' }, { Cookie: b }), env);
  assert.equal(C.m.has(cleLigue(code)), false);
});

test('696 : 5 ligues au plus par joueur', async () => {
  viderMemoire();
  const { env, mails } = monde();
  await worker.fetch(post('/compte/api/inscription', { email: 'm@exemple.fr', mdp: 'motdepasse1' }), env);
  const c = cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails.at(-1), 'verifier') }), env));
  for (let i = 0; i < LIGUES_MAX; i++) assert.equal((await (await worker.fetch(post('/arena/api/ligue_creer', { nom: 'Ligue ' + i }, { Cookie: c }), env)).json()).ok, true);
  assert.equal((await worker.fetch(post('/arena/api/ligue_creer', { nom: 'Ligue de trop' }, { Cookie: c }), env)).status, 409);
});

test('697 : site.json — sans compte la version libre, compte confirmé site_compte.json, abonné le complet', async () => {
  viderMemoire();
  const { env, mails, C } = monde();
  C.m.set('site/algo/site_libre.json', '{"acces":"libre"}'); C.m.set('site/algo/site_compte.json', '{"acces":"compte"}');
  let r = await worker.fetch(get('/site.json'), env);
  assert.equal(r.headers.get('X-Acces'), 'libre'); assert.equal((await r.json()).acces, 'libre');
  await worker.fetch(post('/compte/api/inscription', { email: 'p@exemple.fr', mdp: 'motdepasse1' }), env);
  const nv = cookie(await worker.fetch(post('/compte/api/connexion', { email: 'p@exemple.fr', mdp: 'motdepasse1' }), env));
  if (nv) assert.equal((await worker.fetch(get('/site.json', { Cookie: nv }), env)).headers.get('X-Acces'), 'libre');   // pas encore confirmé
  const c = cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails.at(-1), 'verifier') }), env));
  // l'essai Plus terminé : le compte gratuit reçoit le % de chaque match
  for (const [k, v] of C.m) if (k.startsWith('comptes/') && v.includes('p@exemple.fr')) { const u = JSON.parse(v); u.acces = {}; C.m.set(k, JSON.stringify(u)); }
  r = await worker.fetch(get('/site.json', { Cookie: c }), env);
  assert.equal(r.headers.get('X-Acces'), 'compte'); assert.equal((await r.json()).acces, 'compte');
  C.m.delete('site/algo/site_compte.json');                                   // avant le premier passage de pages.yml
  r = await worker.fetch(get('/site.json', { Cookie: c }), env);
  assert.equal((await r.json()).acces, 'libre');
});
