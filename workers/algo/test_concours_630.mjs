// Paquet 630 — concours des grands tournois dans l'Arena (Open d'Australie 2027) : classement sur les seuls matchs du
// tournoi, départage par les champions trouvés, choix des champions avant le premier match, lot d'un mois.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';
import { CONCOURS, concoursVisible, phase, dansConcours, lireTableau, classerConcours, choisirChampion, texteFinConcours } from './concours.js';
import { SEUIL } from './arena.js';

const C = CONCOURS[0], CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com';
const T = (d) => Date.parse(d);
const tab = { circuits: { ATP: { joueurs: [{ n: 'Zed Fort', t: 1, p: [90, 80, 70, 60, 50, 40, 30] }, { n: 'Abel Bas', t: null, p: [10, 5, 1, 0, 0, 0, 0.1] }] },
  WTA: { joueurs: [{ n: 'Mia Haut', t: 1, p: [90, 80, 70, 60, 50, 40, 100] }, { n: 'Ana Moy', t: 2, p: [80, 0, 0, 0, 0, 0, 0] }] } } };

test('630 : dates, phases et matchs du concours', () => {
  assert.equal(concoursVisible(T('2026-12-01T12:00:00Z')), null);
  assert.equal(concoursVisible(T('2026-12-02T12:00:00Z')).cle, 'ao-2027');
  assert.equal(phase(C, T('2027-01-16T12:00:00Z')), 'avant');
  assert.equal(phase(C, T('2027-01-17T12:00:00Z')), 'en_cours');
  assert.equal(phase(C, T('2027-02-01T12:00:00Z')), 'fini');
  assert.equal(concoursVisible(T('2027-03-01T12:00:00Z')), null);
  assert.ok(dansConcours(C, { tournoi: 'Australian Open', jour: '2027-01-20' }));
  assert.ok(!dansConcours(C, { tournoi: 'Australian Open', jour: '2027-01-14' }));     // qualifications : hors concours
  assert.ok(!dansConcours(C, { tournoi: 'ATP Challenger Nonthaburi', jour: '2027-01-20' }));
  assert.ok(!dansConcours(C, { tournoi: 'Australian Open', jour: '2027-01-20', sport: 'tt' }));
});

test('630 : tableau — noms par ordre alphabétique (jamais l’ordre des %), favori de l’algo, champion', () => {
  const x = lireTableau(tab);
  assert.deepEqual(x.ATP.noms, ['Abel Bas', 'Zed Fort']);
  assert.equal(x.ATP.favori, 'Zed Fort'); assert.equal(x.ATP.champion, null);
  assert.equal(x.WTA.champion, 'Mia Haut');
});

test('630 : classement du concours — seuls les matchs du tournoi, seuil, départage par les champions', () => {
  const passes = {}, choixA = {}, choixB = {};
  for (let i = 0; i < SEUIL + 2; i++) {
    passes['ao' + i] = { jour: '2027-01-20', tournoi: 'Australian Open', gagnant: 'home', algo: i % 2 ? 'home' : 'away' };
    choixA['ao' + i] = { c: i < SEUIL ? 'home' : 'away' }; choixB['ao' + i] = { c: i < SEUIL ? 'home' : 'away' };
  }
  passes.autre = { jour: '2027-01-20', tournoi: 'ATP Challenger X', gagnant: 'home', algo: 'away' };
  choixA.autre = { c: 'home' };
  const j = (id, choix, ch) => ({ id, pseudo: id, choix, concours: { 'ao-2027': ch } });
  const c = classerConcours([j('a', choixA, { ATP: { n: 'Zed Fort' } }), j('b', choixB, { ATP: { n: 'Zed Fort' }, WTA: { n: 'Mia Haut' } })], passes, C, { WTA: 'Mia Haut' });
  assert.equal(c.joueurs.length, 2);
  assert.equal(c.joueurs[0].id, 'b');                                  // même score : 1 champion trouvé contre 0
  assert.equal(c.joueurs[0].n, SEUIL + 2);                              // le match hors tournoi ne compte pas
  assert.equal(c.joueurs[0].bat, true); assert.equal(c.gagnant.id, 'b');
  assert.match(texteFinConcours(C, c, { champions: { WTA: 'Mia Haut' } }), /b a battu l'algo .* 1 mois d'accès Plus .*Dames : Mia Haut/);
});

test('630 : choix du champion — un nom du tableau, verrouillé au premier match', () => {
  const x = lireTableau(tab), j = {};
  assert.equal(choisirChampion(j, C, x, 'ATP', 'Abel Bas', T('2027-01-16T10:00:00Z')), null);
  assert.equal(j.concours['ao-2027'].ATP.n, 'Abel Bas');
  assert.equal(choisirChampion(j, C, x, 'ATP', 'Inconnu', T('2027-01-16T10:00:00Z')), 'nom');
  assert.equal(choisirChampion(j, C, x, 'XXX', 'Abel Bas', T('2027-01-16T10:00:00Z')), 'circuit');
  assert.equal(choisirChampion(j, C, x, 'ATP', 'Zed Fort', T('2027-01-17T00:00:01Z')), 'ferme');
  assert.equal(j.concours['ao-2027'].ATP.n, 'Abel Bas');
});

// dépend de l'heure réelle : seulement pendant l'annonce du concours (avant le tableau final)
test('630 : API — concours annoncé, noms sans %, champion enregistré pour un compte confirmé', { skip: !concoursVisible() || phase(C) !== 'avant' }, async () => {
  const m = new Map(), mails = [];
  const R = { get: async (k) => (m.has(k) ? { text: async () => m.get(k), body: m.get(k) } : null), put: async (k, x) => { m.set(k, String(x)); return { key: k }; },
    delete: async (k) => { m.delete(k); }, list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }) };
  globalThis.fetch = async (u, o) => { u = String(u); if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    return new Response('{"ok":true}', { status: 200 }); };
  m.set('site/algo/site.json', JSON.stringify({ matchs: [], defi: {} }));
  m.set('site/algo/tableau_ao.json', JSON.stringify(tab));
  const env = { CLE_PRIVEE: CLE, COFFRE: R, BREVO_API_KEY: 'b', TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1' };
  const post = (ch, b, h = {}) => new Request(SITE + ch, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE, ...h }, body: JSON.stringify(b) });
  let e = await (await worker.fetch(new Request(SITE + '/arena/api/etat'), env)).json();
  assert.equal(e.concours.cle, 'ao-2027'); assert.equal(e.concours.phase, 'avant');
  assert.equal(e.concours.champion.ouvert, true); assert.deepEqual(e.concours.champion.algo, { ATP: 'Zed Fort', WTA: 'Mia Haut' });
  const n = await (await worker.fetch(new Request(SITE + '/arena/api/concours_noms'), env)).json();
  assert.deepEqual(n.noms.ATP, ['Abel Bas', 'Zed Fort']); assert.ok(!JSON.stringify(n).includes('80'));
  assert.equal((await worker.fetch(post('/arena/api/champion', { circuit: 'ATP', nom: 'Abel Bas' }), env)).status, 401);
  await worker.fetch(post('/compte/api/inscription', { email: 'c@exemple.fr', mdp: 'motdepasse1' }), env);
  const jeton = new URL(mails.at(-1).htmlContent.match(/href="([^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get('verifier');
  const ck = ((await worker.fetch(post('/compte/api/verifier', { jeton }), env)).headers.get('Set-Cookie') || '').split(';')[0];
  const r = await (await worker.fetch(post('/arena/api/champion', { circuit: 'ATP', nom: 'Abel Bas' }, { Cookie: ck }), env)).json();
  assert.equal(r.ok, true); assert.equal(r.nom, 'Abel Bas');
  assert.equal((await worker.fetch(post('/arena/api/champion', { circuit: 'ATP', nom: 'Personne' }, { Cookie: ck }), env)).status, 400);
  e = await (await worker.fetch(new Request(SITE + '/arena/api/etat', { headers: { Cookie: ck } }), env)).json();
  assert.deepEqual(e.concours.champion.moi, { ATP: 'Abel Bas' });
});

test('631 : /tableau_<tournoi>.json — complet pour Plus, version libre sinon, jamais un autre fichier', async () => {
  const m = new Map([['site/algo/tableau_indian-wells-2027.json', '{"complet":true}'], ['site/algo/tableau_indian-wells-2027_libre.json', '{"complet":false}']]);
  const R = { get: async (k) => (m.has(k) ? { text: async () => m.get(k), body: m.get(k), json: async () => JSON.parse(m.get(k)) } : null), put: async () => null,
    list: async () => ({ objects: [], truncated: false }) };
  const env = { CLE_PRIVEE: CLE, COFFRE: R };
  globalThis.fetch = async () => new Response('x', { status: 404 });
  const r = await worker.fetch(new Request(SITE + '/tableau_indian-wells-2027.json'), env);
  assert.equal(r.headers.get('X-Acces'), 'libre'); assert.deepEqual(await r.json(), { complet: false });
  const p = await worker.fetch(new Request(SITE + '/tableau_indian-wells-2027.json', { headers: { 'X-Cle': CLE } }), env);
  assert.equal(p.headers.get('X-Acces'), 'plus'); assert.deepEqual(await p.json(), { complet: true });
  assert.equal((await worker.fetch(new Request(SITE + '/tableau_../site.json'), env)).status, 404);
});

test('734 : tableau tiré, qualifiés en attente — les inscrits ouvrent le choix des champions, l’algo attend les 128', () => {
  const doc = { circuits: { ATP: { statut: 'incomplet', connus: 112, inscrits: ['Zed Fort', 'Abel Bas', 'Émile Cœur'] },
    WTA: { statut: 'incomplet', connus: 20 } } };
  const x = lireTableau(doc);
  assert.deepEqual(x.ATP.noms, ['Abel Bas', 'Émile Cœur', 'Zed Fort']);
  assert.equal(x.ATP.favori, null); assert.equal(x.ATP.provisoire, true);
  assert.equal(x.WTA, undefined);                                        // pas encore tiré : pas de liste
  const j = {};
  assert.equal(choisirChampion(j, C, x, 'ATP', 'Abel Bas', T('2027-01-15T10:00:00Z')), null);
  assert.equal(choisirChampion(j, C, x, 'WTA', 'Mia Haut', T('2027-01-15T10:00:00Z')), 'circuit');
  assert.equal(lireTableau(tab).ATP.provisoire, undefined);              // tableau complet : comme avant
});
