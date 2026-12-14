// Paquet 1001 (14/12/2026, Lucas : « Je veux tout pour l'Open ») — l'Open d'Australie dans le worker : mon tableau à
// remplir (règles, points, classement, tableau de l'algo caché jusqu'au premier match), le réveil de l'Open (notification
// et e-mail, préférences respectées), le silence des alertes la nuit, le match offert et la vidéo de la nuit à venir.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { sections, validerTableau, tableauAlgo, resultats, points, classerTableaux, etatOpen, enregistrerTableau, enregistrerPrefs,
  reveilOpen, texteReveil, mailReveil, concoursOpen, cleReveil, ETAT_REVEIL, OPEN, POINTS } from './open.js';
import { silence, SILENCES, entreeIndex, notifsOfferts, INDEX_R2, ETAT_R2 } from './notifs.js';
import { videoDuMatin, VIDEO_AUTO, PAGES_SEO } from './worker.js';

const U = (s) => Date.parse(s + ':00Z');
function r2(fichiers = {}) {
  const m = new Map(Object.entries(fichiers).map(([k, v]) => [k, JSON.stringify(v)]));
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => { m.set(k, String(v)); return { key: k }; },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }) };
}
const nom = (i) => `Joueur ${String.fromCharCode(65 + Math.floor(i / 26))}${String.fromCharCode(65 + i % 26)}`;
// un tableau inventé : la place 0 de chaque section est tête de série ; plus la place est petite, plus le joueur est fort
function bloc({ attente = [], avance = null } = {}) {
  const places = Array.from({ length: 128 }, (_, i) => (attente.includes(i) ? null : [nom(i), i % 16 === 0 ? String(i / 16 + 1) : null, i % 16 === 5 ? 'FRA' : 'AUS']));
  const joueurs = places.map((x, i) => x && { n: x[0], t: x[1], i, p: [90, 80, 70, 60, 50, 40, 30].map((v) => Math.max(0.1, v - i / 2)) }).filter(Boolean);
  return { statut: 'pret', places, avance: avance || Array(128).fill(0), joueurs };
}
const C = concoursOpen();
const bon = () => ({ qf: [0, 16, 32, 48, 64, 80, 96, 112].map(nom), df: [0, 32, 64, 96].map(nom), f: [0, 64].map(nom), t: nom(0) });

test('1001 : le tirage en 8 sections, et un tableau rempli valable ou non', () => {
  const S = sections(bloc({ attente: [3] }));
  assert.equal(S.length, 8);
  assert.equal(S[0].length, 16);
  assert.deepEqual(S[0][0], [nom(0), '1', 'AUS']);
  assert.equal(S[0][3], null);                                              // un qualifié pas encore connu
  assert.equal(sections({ places: [] }), null);
  assert.equal(sections(null), null);
  assert.equal(validerTableau(S, bon()), null);
  assert.equal(validerTableau(null, bon()), 'tableau');
  assert.equal(validerTableau(S, { ...bon(), qf: bon().qf.slice(0, 7) }), 'forme');
  assert.equal(validerTableau(S, { ...bon(), qf: [nom(16), ...bon().qf.slice(1)] }), 'quart');       // pas dans sa section
  assert.equal(validerTableau(S, { ...bon(), qf: ['Inconnu', ...bon().qf.slice(1)] }), 'quart');
  assert.equal(validerTableau(S, { ...bon(), df: [nom(48), nom(32), nom(64), nom(96)] }), 'demie'); // pas un de ses deux quarts
  assert.equal(validerTableau(S, { ...bon(), f: [nom(96), nom(64)] }), 'finale');
  assert.equal(validerTableau(S, { ...bon(), t: nom(32) }), 'titre');
});

test("1001 : le tableau de l'algo suit la même règle, depuis le tableau simulé", () => {
  assert.deepEqual(tableauAlgo(bloc()), bon());                               // le plus fort de chaque section, puis de chaque quart…
  assert.equal(tableauAlgo({ joueurs: [] }), null);
  assert.equal(tableauAlgo(bloc({ attente: Array.from({ length: 16 }, (_, i) => i) })), null);   // une section entière inconnue
});

test('1001 : résultats, points (1, 2, 4, 8) et classement', () => {
  const av = Array(128).fill(0);
  [0, 16, 32, 49, 64, 80, 96, 112].forEach((i) => { av[i] = 4; });            // les 8 quart-de-finalistes (49 a sorti 48)
  [0, 49, 64, 96].forEach((i) => { av[i] = 5; });
  [0, 96].forEach((i) => { av[i] = 6; });
  av[96] = 7;
  const R = resultats(bloc({ avance: av }));
  assert.deepEqual(R.qf, [0, 16, 32, 49, 64, 80, 96, 112].map(nom));
  assert.deepEqual(R.df, [0, 49, 64, 96].map(nom));
  assert.deepEqual(R.f, [0, 96].map(nom));
  assert.equal(R.t, nom(96));
  const s = points(bon(), R);
  assert.deepEqual(s.bons, { qf: 7, df: 3, f: 1, t: 0 });
  assert.equal(s.pts, 7 * POINTS.qf + 3 * POINTS.df + 1 * POINTS.f);
  assert.equal(points(bon(), resultats(bloc())).pts, 0);                      // rien n'est joué : zéro point
  assert.deepEqual(resultats(bloc()), { qf: Array(8).fill(null), df: Array(4).fill(null), f: [null, null], t: null });
  const parfait = { qf: R.qf, df: R.df, f: R.f, t: R.t };
  assert.equal(points(parfait, R).pts, 8 + 8 + 8 + 8);
  const J = [{ id: 'a', pseudo: 'Ana', concours: { [C.cle]: { tableau: { ATP: { ...bon(), le: '2027-01-15T10:00:00Z' } } } } },
    { id: 'b', pseudo: 'Bob', concours: { [C.cle]: { tableau: { ATP: { ...parfait, le: '2027-01-16T10:00:00Z' } } } } },
    { id: 'c', pseudo: 'Sans tableau', concours: { [C.cle]: { ATP: { n: nom(0) } } } }];
  const K = classerTableaux(J, C, { ATP: R, WTA: resultats(null) }, { ATP: bon() });
  assert.deepEqual(K.joueurs.map((x) => [x.rang, x.pseudo, x.pts]), [[1, 'Bob', 32], [2, 'Ana', 17]]);
  assert.equal(K.algo, 17);
  assert.equal(K.n, 2);
});

test("1001 : enregistrer son tableau avant le premier match seulement ; l'algo figé au même moment", async () => {
  const env = { COFFRE: r2({ [C.tableau]: { circuits: { ATP: bloc(), WTA: bloc() } } }) };
  const avant = U('2027-01-16T20:00'), apres = U('2027-01-17T00:01');
  const j = { choix: {} };
  assert.equal(await enregistrerTableau(env, j, { circuit: 'ATP', ...bon() }, avant), null);
  assert.deepEqual(j.concours[C.cle].tableau.ATP.qf, bon().qf);
  assert.ok(j.concours[C.cle].tableau.ATP.le.startsWith('2027-01-16'));
  assert.equal(await enregistrerTableau(env, j, { circuit: 'XXX', ...bon() }, avant), 'circuit');
  assert.equal(await enregistrerTableau(env, j, { circuit: 'WTA', ...bon(), t: nom(5) }, avant), 'titre');
  assert.equal(await enregistrerTableau(env, j, { circuit: 'WTA', ...bon() }, apres), 'ferme');   // verrouillé à 1 h, heure de Paris
  assert.equal(j.concours[C.cle].tableau.WTA, undefined);
  const e1 = await etatOpen(env, C, avant);
  assert.deepEqual(e1.etat.tableau_algo.ATP, bon());
  // après le verrou, le tableau simulé bouge (résultats) : le tableau de l'algo ne change plus
  const b2 = bloc(); b2.joueurs.forEach((x) => { if (x.i === 1) x.p = [100, 100, 100, 100, 100, 100, 100]; });
  env.COFFRE.m.set(C.tableau, JSON.stringify({ circuits: { ATP: b2, WTA: b2 } }));
  const e2 = await etatOpen(env, C, apres);
  assert.deepEqual(e2.etat.tableau_algo.ATP, bon());
  // tableau pas encore tiré : rien à remplir
  assert.equal(await enregistrerTableau({ COFFRE: r2({}) }, { choix: {} }, { circuit: 'ATP', ...bon() }, avant), 'tableau');
});

test('1001 : préférences — e-mail du réveil, notification, alertes la nuit ; jamais contre une désinscription', async () => {
  const env = { COFFRE: r2({}) };
  const u = { id: 'u1', email: 'a@exemple.fr', verifie: true, push: [{ e: 'https://fcm.googleapis.com/x', k: 'k', s: 's' }] };
  assert.equal(await enregistrerPrefs(env, u, { reveil_mail: true, nuit: true, reveil_notif: false }), null);
  assert.ok(u.reveil_mail && u.notifs_nuit && u.reveil_non);
  assert.deepEqual([entreeIndex(u).nuit, entreeIndex(u).reveil_non], [1, 1]);
  assert.equal(JSON.parse(env.COFFRE.m.get(INDEX_R2)).u.u1.nuit, 1);          // l'index des appareils suit
  assert.equal(await enregistrerPrefs(env, u, { reveil_mail: false, nuit: false, reveil_notif: true }), null);
  assert.ok(!u.reveil_mail && !u.notifs_nuit && !u.reveil_non);
  assert.equal(entreeIndex(u).nuit, undefined);
  const stop = { id: 'u2', email: 'b@exemple.fr', verifie: true, sans_annonces: '2026-12-10T00:00:00Z' };
  assert.equal(await enregistrerPrefs(env, stop, { reveil_mail: true }), 'annonces');
  assert.equal(stop.reveil_mail, undefined);
});

test('1001 : le silence de la nuit pendant le tournoi (23 h → 7 h, heure de Paris), jamais hors de ses dates', () => {
  assert.deepEqual([SILENCES[0].du, SILENCES[0].au, SILENCES[0].de, SILENCES[0].a], ['2027-01-10', '2027-01-31', 23, 7]);
  assert.equal(silence(U('2027-01-20T02:00')), true);                          // 3 h à Paris
  assert.equal(silence(U('2027-01-19T22:30')), true);                          // 23 h 30
  assert.equal(silence(U('2027-01-20T05:59')), true);                          // 6 h 59
  assert.equal(silence(U('2027-01-20T06:00')), false);                         // 7 h
  assert.equal(silence(U('2027-01-20T21:59')), false);                         // 22 h 59
  assert.equal(silence(U('2027-02-10T02:00')), false);                         // hors tournoi : rien ne change
  assert.equal(silence(U('2026-12-14T02:00')), false);
  const n = readFileSync(new URL('./notifs.js', import.meta.url), 'utf8');
  assert.ok(n.includes("if (!muet || (I.u[id] || {}).nuit) envois.push"));
});

const R = { jour: '2027-01-20', jour_txt: { fr: 'nuit du 19 au 20 janvier', en: 'night of 19 to 20 January' }, k: 24, n: 31,
  surprise: { uid: 'x', gagnant: 'Petit Poucet', perdant: 'Grand Favori', p: 0.82 },
  matchs: [{ uid: 'a', g: 'Petit Poucet', p: 'Grand Favori', s: '6-4 6-4 6-4', ok: false, c: 'ATP' }, { uid: 'b', g: 'Ma Favorite', p: 'Autre', s: '6-1 6-2', ok: true, c: 'WTA' }],
  titre: { ATP: [['Numéro Un', '1', 31.2]], WTA: [['Numéro Une', '1', 28.0]] } };

test("1001 : le texte du réveil — résultats, surprise, favoris, chances de titre ; rien d'interdit", () => {
  const t = texteReveil(R, 'fr', ['Ma Favorite']);
  assert.ok(t.titre.includes("Le réveil de l'Open") && t.titre.includes('nuit du 19 au 20 janvier'));
  assert.ok(t.texte.includes('24 vainqueurs sur 31') && t.texte.includes('Petit Poucet bat Grand Favori') && t.texte.includes('82 %'));
  assert.ok(t.texte.includes('⭐ Ma Favorite bat Autre') && t.texte.includes('Numéro Un en tête'));
  const en = texteReveil(R, 'en');
  assert.ok(en.texte.includes('24 of 31 winners') && !en.texte.includes('⭐'));
  const m = mailReveil(R, 'fr', 'https://gamesetalgo.com', 'https://gamesetalgo.com/compte/stop-annonces?i=u&s=x');
  assert.ok(m.html.includes('/grand-chelem/open-australie-2027/reveil') && m.html.includes('stop-annonces'));
  assert.equal(m.entetes['List-Unsubscribe'], '<https://gamesetalgo.com/compte/stop-annonces?i=u&s=x>');
  for (const x of [t.texte, en.texte, m.texte, m.html]) for (const mot of ['cote', 'odds', 'marché', 'Pinnacle', 'value', 'pari']) assert.ok(!x.includes(mot), mot);
});

test("1001 : le réveil part une fois par matin du tournoi, à ceux qui le veulent", async () => {
  const mails = [];
  globalThis.fetch = async (u, o) => {
    if (String(u).startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    return new Response('{}', { status: 200 });
  };
  const comptes = {
    'comptes/u/oui.json': { id: 'oui', email: 'oui@exemple.fr', verifie: true, reveil_mail: '2027-01-10', lang: 'fr' },
    'comptes/u/non.json': { id: 'non', email: 'non@exemple.fr', verifie: true, lang: 'fr' },                          // n'a rien demandé
    'comptes/u/stop.json': { id: 'stop', email: 'stop@exemple.fr', verifie: true, reveil_mail: '2027-01-10', sans_annonces: '2027-01-12' },
    'comptes/u/flou.json': { id: 'flou', email: 'flou@exemple.fr', verifie: false, reveil_mail: '2027-01-10' },       // adresse non confirmée
  };
  const env = { BREVO_API_KEY: 'b', CLE_PRIVEE: 'k'.repeat(40), COFFRE: r2({ ...comptes, [cleReveil()]: R }) };
  assert.deepEqual(await reveilOpen(env, U('2027-01-20T04:30')), { envoyes: 0, heure: true });            // 5 h 30 : trop tôt
  assert.deepEqual(await reveilOpen(env, U('2026-12-20T06:30')), { envoyes: 0, hors: true });             // hors tournoi
  assert.deepEqual(await reveilOpen(env, U('2027-01-21T06:30')), { envoyes: 0, attente: true });          // le résumé du 21 n'est pas publié
  const r = await reveilOpen(env, U('2027-01-20T06:30'));                                                 // 7 h 30 à Paris
  assert.equal(r.mails, 1);
  assert.deepEqual(mails.map((m) => m.to[0].email), ['oui@exemple.fr']);
  assert.ok(mails[0].subject.includes("réveil de l'Open"));
  assert.equal(JSON.parse(env.COFFRE.m.get(ETAT_REVEIL)).reveil, '2027-01-20');
  assert.deepEqual(await reveilOpen(env, U('2027-01-20T07:30')), { envoyes: 0, deja: true });             // une seule fois
  assert.equal(mails.length, 1);
  assert.ok(OPEN.du <= '2027-01-17' && OPEN.au >= '2027-02-01');
});

test('1001 : le match offert de la nuit à venir est annoncé l\'après-midi, une fois', async () => {
  globalThis.fetch = async () => new Response('', { status: 201 });
  const site = (jour, debut) => ({ match_du_jour: { uid: 'm1', jour }, matchs: [{ uid: 'm1', home: 'A', away: 'B', debut }] });
  const I = { v: 1, u: {} };                                                   // aucun appareil : rien n'est envoyé, mais l'état se lit
  const env = { COFFRE: r2({ [INDEX_R2]: { v: 1, u: { x: { j: [], m: [], a: [{ e: 'https://fcm.googleapis.com/x', k: 'k', s: 's' }], lang: 'fr' } } },
    'site/algo/site.json': site('2027-01-20', '2027-01-20T00:30'), [ETAT_R2]: { offerts: '2027-01-19' } }) };
  void I;
  const r1 = await notifsOfferts(env, U('2027-01-19T14:10'));                  // 15 h 10 à Paris : le match de la nuit du 20
  assert.equal(r1.prevus, 1);
  assert.equal(JSON.parse(env.COFFRE.m.get(ETAT_R2)).offerts, '2027-01-20');
  assert.equal((await notifsOfferts(env, U('2027-01-19T15:10'))).deja, true);
  assert.equal((await notifsOfferts(env, U('2027-01-20T08:10'))).deja, true);  // le lendemain matin : déjà annoncé
  // hors tournoi : le jour même, le matin seulement
  const env2 = { COFFRE: r2({ [INDEX_R2]: JSON.parse(env.COFFRE.m.get(INDEX_R2)), 'site/algo/site.json': site('2027-02-10', '2027-02-10T18:00') }) };
  assert.equal((await notifsOfferts(env2, U('2027-02-10T14:10'))).heure, true); // 15 h 10 : trop tard, comme avant
  assert.equal((await notifsOfferts(env2, U('2027-02-10T09:10'))).prevus, 1);
});

test('1001 : la vidéo du jour attend le match de la nuit à venir pendant l\'Open', async () => {
  const appels = [];
  globalThis.fetch = async (u, o) => { appels.push(JSON.parse(o.body)); return new Response(null, { status: 204 }); };
  const site = (jour, debut) => ({ match_du_jour: { uid: 'm1', jour }, matchs: [{ uid: 'm1', debut }] });
  const env = { GH_TOKEN: 'g', COFFRE: r2({ 'site/algo/site.json': site('2027-01-19', '2027-01-19T00:30') }) };
  assert.equal(await videoDuMatin(env, U('2027-01-19T11:07')), 'attente');     // 12 h 07 à Paris : le match du 20 n'est pas encore choisi
  env.COFFRE.m.set('site/algo/site.json', JSON.stringify(site('2027-01-20', '2027-01-20T00:30')));
  assert.equal(await videoDuMatin(env, U('2027-01-19T12:07')), 'lancee');      // 13 h 07 : la vidéo de la nuit à venir
  assert.deepEqual(appels.at(-1).inputs, { youtube: 'true', adresse: 'true' });
  assert.equal(JSON.parse(env.COFFRE.m.get(VIDEO_AUTO)).jour, '2027-01-20');
  assert.equal(await videoDuMatin(env, U('2027-01-19T13:07')), 'deja');
  assert.equal(await videoDuMatin(env, U('2027-01-20T08:07')), 'deja');        // le lendemain matin : rien sur un match joué
  assert.equal(await videoDuMatin(env, U('2027-01-20T17:07')), 'hors_heure');
  assert.equal(appels.length, 1);
});

test('1001 : routes — les pages du tournoi et les trois appels de l\'Arena', () => {
  for (const c of ['/grand-chelem/open-australie-2027/reveil', '/en/grand-chelem/open-australie-2027/cette-nuit', '/grand-chelem/open-australie-2027/jannik-sinner',
    '/grand-chelem/open-australie-2027']) assert.equal(PAGES_SEO.test(c), true, c);
  for (const c of ['/grand-chelem/open-australie-2027/a/b', '/grand-chelem/open-australie-2027/', '/grand-chelem/open-australie-2027/A']) assert.equal(PAGES_SEO.test(c), false, c);
  const a = readFileSync(new URL('./arena.js', import.meta.url), 'utf8');
  for (const x of ["p === 'open' && req.method === 'GET'", "p === 'open_tableau'", "p === 'open_prefs'"]) assert.ok(a.includes(x), x);
  const w = readFileSync(new URL('./worker.js', import.meta.url), 'utf8');
  assert.ok(w.includes('reveilOpen(env).catch(() => null)'));
  assert.ok(readFileSync(new URL('./concours.js', import.meta.url), 'utf8').includes('DÉCISION DE LUCAS du 14/12/2026'));
});

test("1001 : GET /arena/api/open — le tirage pour tous ; le tableau de l'algo seulement après le premier match", async () => {
  const { apiArena } = await import('./arena.js');
  const vrai = Date.now;
  const env = { CLE_PRIVEE: 'k'.repeat(40), COFFRE: r2({ [C.tableau]: { circuits: { ATP: bloc({ attente: [3] }), WTA: bloc() } },
    'arena/u/a.json': { pseudo: 'Ana', concours: { [C.cle]: { tableau: { ATP: { ...bon(), le: '2027-01-15T10:00:00Z' } } } } } }) };
  const appel = async (t) => { Date.now = () => t; try { const r = await apiArena(new Request('https://gamesetalgo.com/arena/api/open'), env, new URL('https://gamesetalgo.com/arena/api/open')); return await r.json(); } finally { Date.now = vrai; } };
  const avant = await appel(U('2027-01-16T20:00'));
  assert.equal(avant.ok, true);
  assert.equal(avant.ouvert, true);
  assert.equal(avant.connecte, false);
  assert.equal(avant.circuits.ATP.sections.length, 8);
  assert.equal(avant.circuits.ATP.attente, true);                             // un qualifié encore attendu
  assert.equal('algo' in avant, false);                                       // jamais avant le verrou
  assert.equal('classement' in avant, false);
  assert.equal(JSON.stringify(avant).includes('"p":['), false);               // aucune chance tour par tour dans la réponse
  const apres = await appel(U('2027-01-18T09:00'));
  assert.equal(apres.ouvert, false);
  assert.deepEqual(apres.algo.ATP, bon());
  assert.equal(apres.classement.n, 1);
  assert.deepEqual(apres.classement.joueurs[0], { rang: 1, pseudo: 'Ana', pts: 0, titres: 0, plus: false });
  assert.equal(JSON.stringify(apres).includes('"p":['), false);
});
