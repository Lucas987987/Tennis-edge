// Paquets 961 et 962 (13/12/2026, Lucas : « étendre au foot ce qui existe pour le basket »).
// 961 : alertes des équipes suivies au foot (favoris « ft:eq:<div>:<équipe> ») — joue aujourd'hui, coup d'envoi, résultat
//       final ; compte confirmé (sans Plus), jamais deux fois, heure de Paris.
// 962 : le foot dans le défi du jour de l'Arena — sport secondaire (jours creux), seulement si le 1N2 est publié, % caché
//       avant le début, % hors match nul, match nul = ne compte pour personne.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker, { footDirectMatchs } from './worker.js';
import * as N from './notifs.js';
import { evenementsFoot, lignesFoot, notifsFoot, cleFoot, ETAT_FOOT_R2, FOOT_R2, INDEX_R2 } from './notifs.js';
import { docFoot, candidatsFoot, candidatsAutres, noterAutres, noterEnDirect, viderMemoire, ARENA_N } from './arena.js';

// ------------------------------------------------------------------ 961
const P = { '1n2': { 1: 0.52, N: 0.26, 2: 0.22 }, 'plus2.5': 0.55 };
const F = (div, date, hUtc, dom, ext, x = {}) => ({ id: `${div}:${date}:${dom}:${ext}`, div, comp: div, date, debut: `${date}T${hUtc}Z`, dom, ext, p: P, ...x });
const T9 = Date.UTC(2026, 11, 12, 8, 7);                                         // samedi 12/12, 9 h 07 à Paris
const MATCHS = [
  F('F1', '2026-12-12', '20:00', 'Lens', 'Paris SG'),                            // 21 h à Paris
  F('E0', '2026-12-12', '15:00', 'Arsenal', 'Chelsea', { p: { 'plus2.5': 0.6 } }),   // 1N2 non publié : pas de %
  F('F1', '2026-12-12', '23:30', 'Nice', 'Lyon'),                                // 0 h 30 le 13 à Paris : pas « aujourd'hui »
  F('F1', '2026-12-13', '16:00', 'Rennes', 'Lille'),
  F('F1', '2026-12-11', '20:00', 'Monaco', 'Nantes', { fini: true, score: [2, 1] }),
];

test('961 : « joue aujourd\'hui » — le jour et l\'heure de Paris, le % seulement si le 1N2 est publié', () => {
  const ev = evenementsFoot(MATCHS, null, {}, T9);
  assert.deepEqual(ev.jour.map((m) => m.dom), ['Arsenal', 'Lens']);              // Nice (0 h 30 demain à Paris) et Rennes : non
  assert.deepEqual(ev.debut, []);
  const favs = new Set([cleFoot('F1', 'Paris SG'), cleFoot('E0', 'Arsenal'), cleFoot('F1', 'Nice'), 'Sinner', 'bk:eq:E:ASV']);
  assert.deepEqual(lignesFoot('jour', ev.jour, favs, 'fr', T9), ['Arsenal – Chelsea à 16 h 00', "Lens – Paris SG à 21 h 00 (l'algo : Paris SG 22 %)"]);
  assert.deepEqual(lignesFoot('jour', ev.jour, new Set([cleFoot('F1', 'Lens'), cleFoot('F1', 'Paris SG')]), 'en', T9), ['Lens vs Paris SG at 21:00 (the algo: Lens 52%)']);   // les deux équipes suivies : une ligne
  assert.deepEqual(lignesFoot('jour', ev.jour, new Set([cleFoot('E0', 'Lens')]), 'fr', T9), []);   // même nom, autre championnat : non
  assert.equal(evenementsFoot(MATCHS, null, {}, Date.UTC(2026, 11, 12, 5, 7)).jour, null);     // 6 h à Paris : trop tôt
  assert.equal(evenementsFoot(MATCHS, null, {}, Date.UTC(2026, 11, 12, 14, 7)).jour, null);    // 15 h : trop tard
  assert.equal(evenementsFoot(MATCHS, null, { jour: '2026-12-12' }, T9).jour, null);           // déjà partie aujourd'hui
  for (const l of lignesFoot('jour', ev.jour, favs, 'fr', T9)) assert.ok(!/co[t]e|pa[r]i\b|march[ée]|va[l]ue/i.test(l), l);
});

test('961 : coup d\'envoi (fenêtre autour du passage horaire) et résultat final (direct ou coffre), une marque par match', () => {
  const t = Date.UTC(2026, 11, 12, 20, 7);                                       // 21 h 07 à Paris
  const M = [F('F1', '2026-12-12', '20:00', 'Lens', 'Paris SG'), F('I1', '2026-12-12', '20:30', 'Milan', 'Roma'), F('SP1', '2026-12-12', '20:45', 'Betis', 'Getafe'),
    F('D1', '2026-12-12', '19:15', 'Mainz', 'Köln'), F('E0', '2026-12-12', '17:30', 'Arsenal', 'Chelsea', { attente: true }),
    F('F1', '2026-12-11', '20:00', 'Monaco', 'Nantes', { fini: true, score: [2, 1] }), F('F1', '2026-12-10', '12:00', 'Brest', 'Metz', { fini: true, score: [0, 0] })];
  const direct = { 'E0:2026-12-12:Arsenal:Chelsea': { a: 3, b: 1, etat: 'fini', detail: 'FT' }, 'D1:2026-12-12:Mainz:Köln': { a: 1, b: 0, etat: 'live', detail: "52'" } };
  let ev = evenementsFoot(M, direct, {}, t);
  assert.deepEqual(ev.debut.map((m) => m.dom), ['Lens', 'Milan']);               // 20:45 : au passage suivant ; 19:15 : déjà annoncé une heure avant
  assert.deepEqual(ev.fin.map(([m, s]) => [m.dom, s]), [['Monaco', [2, 1]], ['Arsenal', [3, 1]]]);   // Brest : plus de 30 h
  const favs = new Set([cleFoot('F1', 'Lens'), cleFoot('I1', 'Roma'), cleFoot('E0', 'Chelsea')]);
  assert.deepEqual(lignesFoot('debut', ev.debut, favs, 'fr', t), ["Lens – Paris SG : c'est parti (21 h 00)", "Milan – Roma : coup d'envoi à 21 h 30"]);
  assert.deepEqual(lignesFoot('fin', ev.fin, favs, 'fr', t), ['Arsenal 3-1 Chelsea']);
  assert.deepEqual(lignesFoot('fin', ev.fin, favs, 'en', t), ['Arsenal 3-1 Chelsea']);
  // les marques posées : plus rien
  const faits = {};
  for (const m of ev.debut) faits['d|' + m.id] = t;
  for (const [m] of ev.fin) faits['f|' + m.id] = t;
  ev = evenementsFoot(M, direct, { faits }, t + 60e3);
  assert.deepEqual([ev.debut.length, ev.fin.length], [0, 0]);
  // un match déjà terminé (direct) n'est pas annoncé « coup d'envoi » ; un doublon d'identifiant ne compte qu'une fois
  ev = evenementsFoot([M[0], M[0]], { [M[0].id]: { a: 1, b: 1, etat: 'fini' } }, {}, t);
  assert.deepEqual([ev.debut.length, ev.fin.length], [0, 1]);
});

function coffre(docs = {}) {
  const m = new Map(Object.entries(docs).map(([k, v]) => [k, JSON.stringify(v)]));
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k), body: m.get(k), size: m.get(k).length, etag: 'e' } : null), put: async (k, v) => { m.set(k, String(v)); return { key: k }; } };
}
async function telephone(n) {
  const p = await crypto.subtle.generateKey({ name: 'ECDH', namedCurve: 'P-256' }, true, ['deriveBits']);
  const pub = new Uint8Array(await crypto.subtle.exportKey('raw', p.publicKey)), auth = crypto.getRandomValues(new Uint8Array(16));
  return { e: `https://fcm.googleapis.com/fcm/send/tel${n}`, k: N.b64u(pub), s: N.b64u(auth) };
}

test('961 : notifsFoot — compte confirmé sans Plus servi, non confirmé non, jamais deux fois, état écrit au coffre', async () => {
  const tA = await telephone('A'), tB = await telephone('B'), tC = await telephone('C');
  const fav = [cleFoot('F1', 'Lens')];
  const C = coffre({
    [FOOT_R2]: { matchs: MATCHS },
    [INDEX_R2]: { v: 1, u: { a: { j: fav, m: [], a: [tA], lang: 'fr' }, b: { j: fav, m: [], a: [tB], lang: 'en' }, c: { j: ['Sinner', 'bk:eq:E:ASV'], m: [], a: [tC], lang: 'fr' } } },
    'comptes/u/a.json': { id: 'a', email: 'a@exemple.fr', verifie: true, acces: { formule: null, jusqu_au: null }, push: [tA] },   // gratuit, confirmé
    'comptes/u/b.json': { id: 'b', email: 'b@exemple.fr', verifie: false, acces: { formule: null, jusqu_au: null }, push: [tB] },  // non confirmé
    'comptes/u/c.json': { id: 'c', email: 'c@exemple.fr', verifie: true, acces: { formule: null, jusqu_au: null }, push: [tC] },   // ne suit pas le foot
  });
  const env = { COFFRE: C, CLE_PRIVEE: 'k'.repeat(40) };
  const envois = [];
  const vraiFetch = globalThis.fetch;
  globalThis.fetch = async (u) => { envois.push(String(u)); return new Response('', { status: 201 }); };
  try {
    let lectures = 0;
    const direct = async () => { lectures++; return { 'F1:2026-12-12:Lens:Paris SG': { a: 0, b: 2, etat: 'fini', detail: 'FT' } }; };
    // 9 h 07 : « joue aujourd'hui », au seul compte confirmé qui suit Lens ; aucun match commencé : le direct n'est pas lu
    let r = await notifsFoot(env, direct, T9);
    assert.deepEqual([r.envoyes, r.prevus, lectures], [1, 2, 0]);
    assert.deepEqual(envois, [tA.e]);
    assert.equal(JSON.parse(C.m.get(ETAT_FOOT_R2)).jour, '2026-12-12');
    // une heure après (et le même passage rejoué) : rien
    assert.equal((await notifsFoot(env, direct, T9)).calme, true);
    assert.equal((await notifsFoot(env, direct, T9 + 3600e3)).calme, true);
    assert.equal(envois.length, 1);
    // 21 h 07 : coup d'envoi de Lens – Paris SG (le direct ne dit pas encore « fini »)
    const t21 = Date.UTC(2026, 11, 12, 20, 7);
    r = await notifsFoot(env, async () => ({}), t21);
    assert.deepEqual([r.envoyes, envois.length], [1, 2]);
    assert.equal((await notifsFoot(env, async () => ({}), t21 + 60e3)).calme, true);
    // 23 h 07 : résultat final par le direct, une seule fois ; puis le coffre donne aussi le score : toujours rien
    const t23 = Date.UTC(2026, 11, 12, 22, 7);
    r = await notifsFoot(env, direct, t23);
    assert.deepEqual([r.envoyes, envois.length, lectures], [1, 3, 1]);
    C.m.set(FOOT_R2, JSON.stringify({ matchs: MATCHS.map((m) => (m.dom === 'Lens' ? { ...m, fini: true, score: [0, 2] } : m)) }));
    r = await notifsFoot(env, direct, t23 + 3600e3);                           // Nice – Lyon commence (personne ne suit) : marqué, rien d'envoyé
    assert.deepEqual([r.envoyes, r.prevus, envois.length], [0, 0, 3]);
    const etat = JSON.parse(C.m.get(ETAT_FOOT_R2));
    assert.deepEqual(Object.keys(etat.faits).sort(), ['d|F1:2026-12-12:Lens:Paris SG', 'f|F1:2026-12-12:Lens:Paris SG', 'f|F1:2026-12-11:Monaco:Nantes', 'd|F1:2026-12-12:Nice:Lyon'].sort());
    assert.equal(etat.compte.n.a, 3);
    // l'état est écrit AVANT l'envoi : un envoi qui échoue ne rejoue pas l'alerte
    const C2 = coffre({ [FOOT_R2]: { matchs: MATCHS }, [INDEX_R2]: JSON.parse(C.m.get(INDEX_R2)), 'comptes/u/a.json': JSON.parse(C.m.get('comptes/u/a.json')) });
    const lent = { ...C2, get: async (k) => { if (k === 'comptes/u/a.json') throw new Error('panne'); return C2.get(k); } };
    await notifsFoot({ COFFRE: lent, CLE_PRIVEE: 'k'.repeat(40) }, null, T9).catch(() => null);
    assert.equal(JSON.parse(C2.m.get(ETAT_FOOT_R2)).jour, '2026-12-12');
    // sans données du foot : rien n'est marqué (le passage suivant réessaie)
    const C3 = coffre({ [INDEX_R2]: JSON.parse(C.m.get(INDEX_R2)) });
    assert.equal((await notifsFoot({ COFFRE: C3 }, null, T9)).rien, true);
    assert.equal(C3.m.has(ETAT_FOOT_R2), false);
  } finally { globalThis.fetch = vraiFetch; }
});

test('961 : le worker — footDirectMatchs relu par les alertes, cron horaire', async () => {
  assert.equal(typeof footDirectMatchs, 'function');
  assert.deepEqual(await footDirectMatchs({ COFFRE: coffre() }), {});            // sans coffre garni : rien, sans erreur
  const { readFileSync } = await import('node:fs');
  const w = readFileSync(new URL('./worker.js', import.meta.url), 'utf8');
  const cron = w.split("if (c === '7 * * * *')")[1].split('\n')[1];
  assert.ok(cron.includes('notifsFoot(env, () => footDirectMatchs(env)).catch(() => null)'));
});

// ------------------------------------------------------------------ 962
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
function monde(ctx, tennis = 5) {                                                // horloge fixée à 9 h (Paris, hiver) du jour
  const vrai = Date.now, d0 = vrai(), jour = new Date().toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
  const fixe = Date.parse(jour + 'T08:00:00Z'), vraiFetch = globalThis.fetch;
  Date.now = () => fixe + (vrai() - d0);
  ctx.after(() => { Date.now = vrai; globalThis.fetch = vraiFetch; });
  const C = r2(), mails = [];
  globalThis.fetch = async (u, o) => {
    u = String(u);
    if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    if (u.startsWith('https://api.telegram.org/')) return new Response('{"ok":true}', { status: 200 });
    return new Response('x', { status: 404 });
  };
  const T = Array.from({ length: tennis }, (_, i) => ({ uid: 'ten' + i, home: 'Joueur A' + i, away: 'Joueur B' + i, tournoi: 'T', circuit: 'ATP', debut: iso(Date.now() + (2 + i) * 3600e3) }));
  C.m.set('site/algo/site.json', JSON.stringify({ matchs: T.map((m) => ({ uid: m.uid, p_home: 0.6 })), defi: { jour, matchs: T, passes: {} } }));
  viderMemoire();
  return { env: { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b', TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1' }, C, mails, jour };
}
const dans = (h) => new Date(Date.now() + h * 3600e3).toISOString().slice(0, 16) + 'Z';
const G = (div, nom, h, x = {}) => ({ id: `${div}:${nom}`, div, comp: div === 'F1' ? 'Ligue 1' : div, debut: dans(h), dom: 'Dom ' + nom, ext: 'Ext ' + nom,
  p: { '1n2': { 1: 0.5, N: 0.25, 2: 0.25 }, 'plus2.5': 0.6 }, ...x });
const post = (chemin, corps, h = {}) => new Request(SITE + chemin, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE, ...h }, body: JSON.stringify(corps) });
const get = (chemin, h = {}) => new Request(SITE + chemin, { headers: h });
const cookie = (r) => (r.headers.get('Set-Cookie') || '').split(';')[0];
const lienDe = (mail, cle) => new URL(mail.htmlContent.match(/href="([^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get(cle);

test('962 : docFoot — seulement les matchs au 1N2 publié, % hors match nul, statut, nul = annulé', () => {
  const d = docFoot({ offerts: ['F1:o'], matchs: [
    { id: 'F1:a', div: 'F1', comp: 'Ligue 1', debut: '2026-12-12T20:00Z', dom: 'Lens', ext: 'Paris SG', p: { '1n2': { 1: 0.22, N: 0.26, 2: 0.52 } } },
    { id: 'E0:b', div: 'E0', comp: 'Premier League', debut: '2026-12-12T15:00Z', dom: 'Arsenal', ext: 'Chelsea', p: { 'plus2.5': 0.6 } },   // 1N2 non publié : pas proposé
    { id: 'F1:c', div: 'F1', comp: 'Ligue 1', debut: '2026-12-12T20:00Z', dom: 'A', ext: 'B' },                                         // version sans % : pas proposé
    { id: 'F1:o', div: 'F1', comp: 'Ligue 1', debut: '2026-12-12T20:00Z', dom: 'C', ext: 'D', p: P },
    { id: 'F1:f', div: 'F1', comp: 'Ligue 1', debut: '2026-12-11T20:00Z', dom: 'E', ext: 'F', p: P, fini: true, score: [0, 2] },
    { id: 'F1:n', div: 'F1', comp: 'Ligue 1', debut: '2026-12-11T20:00Z', dom: 'G', ext: 'H', p: P, fini: true, score: [1, 1] },
    { id: 'F1:w', div: 'F1', comp: 'Ligue 1', debut: '2026-12-12T12:00Z', dom: 'I', ext: 'J', p: P, attente: true }] });
  assert.deepEqual(d.matchs.map((m) => m.id), ['F1:a', 'F1:o', 'F1:f', 'F1:n', 'F1:w']);
  const a = d.matchs[0];
  assert.deepEqual([a.h, a.a, a.tournoi, a.statut, a.t, a.p_h], ['Lens', 'Paris SG', 'Ligue 1', 'a_venir', Date.parse('2026-12-12T20:00Z') / 1000, 0.2973]);   // 0,22 / 0,74
  assert.equal(d.matchs[1].offert, true);
  assert.deepEqual([d.matchs[2].statut, d.matchs[2].g, d.matchs[2].score], ['termine', 2, '0-2']);
  assert.deepEqual([d.matchs[3].statut, d.matchs[3].nul, d.matchs[3].score, d.matchs[3].g], ['annule', true, '1-1', undefined]);
  assert.equal(d.matchs[4].statut, 'en_cours');
  assert.deepEqual(docFoot(null), { matchs: [] });
});

test('962 : règle fixe du foot (championnat puis heure, sans offert, jamais la confiance) ; à tour de rôle avec le ping et le badminton', (ctx) => {
  const { jour } = monde(ctx);
  const now = Date.now();
  const brut = { offerts: ['F1:off'], matchs: [G('E0', 'e1', 3), G('F1', 'f2', 9), G('F1', 'f1', 5), G('F1', 'off', 4), G('F1', 'passe', -1), G('F1', 'demain', 40),
    G('SP1', 'sans', 4, { p: { btts: 0.5 } })] };
  const L = candidatsFoot(docFoot(brut), jour, now);
  assert.deepEqual(L.map((m) => m.uid), ['foot:F1:f1', 'foot:F1:f2', 'foot:E0:e1']);
  assert.deepEqual([L[0].sport, L[0].home, L[0].away, L[0].tournoi], ['foot', 'Dom f1', 'Ext f1', 'Ligue 1']);
  assert.equal('p_h' in L[0] || 'p_home' in L[0], false);                        // jamais le % dans la liste du jour
  brut.matchs[1].p['1n2'] = { 1: 0.98, N: 0.01, 2: 0.01 };                       // la confiance de l'algo ne change rien
  assert.deepEqual(candidatsFoot(docFoot(brut), jour, now).map((m) => m.uid), ['foot:F1:f1', 'foot:F1:f2', 'foot:E0:e1']);
  const t = (h) => Math.floor(now / 1000) + h * 3600;
  const tt = { matchs: [{ id: 1, t: t(3), h: 'P1', a: 'P2', statut: 'a_venir', p_h: 0.6, elo_somme: 10 }, { id: 2, t: t(4), h: 'P3', a: 'P4', statut: 'a_venir', p_h: 0.6, elo_somme: 5 }] };
  const bad = { matchs: [{ id: 9, t: t(3), h: 'B1', a: 'B2', statut: 'a_venir', p_h: 0.6, elo_somme: 10 }] };
  assert.deepEqual(candidatsAutres({ tt, bad, foot: docFoot(brut) }, jour, now).map((m) => m.uid), ['foot:F1:f1', 'tt:1', 'bad:9', 'foot:F1:f2', 'tt:2', 'foot:E0:e1']);
  assert.deepEqual(candidatsAutres({ tt, bad }, jour, now).map((m) => m.uid), ['tt:1', 'bad:9', 'tt:2']);   // sans foot : rien ne change
});

test('962 : notation — vainqueur du score, favori de l\'algo hors nul, match nul = ne compte pour personne ; le direct du tennis ne note pas le foot', () => {
  const autres = { 'foot:F1:f': { jour: '2026-12-11', sport: 'foot', home: 'E', away: 'F' }, 'foot:F1:n': { jour: '2026-12-11', sport: 'foot', home: 'G', away: 'H' } };
  const doc = docFoot({ matchs: [{ id: 'F1:f', div: 'F1', debut: '2026-12-11T20:00Z', dom: 'E', ext: 'F', p: P, fini: true, score: [0, 2] },
    { id: 'F1:n', div: 'F1', debut: '2026-12-11T20:00Z', dom: 'G', ext: 'H', p: P, fini: true, score: [1, 1] }] });
  assert.equal(noterAutres(autres, { foot: doc }), true);
  assert.deepEqual(autres['foot:F1:f'], { jour: '2026-12-11', sport: 'foot', home: 'E', away: 'F', gagnant: 'away', algo: 'home', p_home: 0.7027, score: '0-2' });
  assert.deepEqual([autres['foot:F1:n'].annule, autres['foot:F1:n'].nul, autres['foot:F1:n'].score, 'gagnant' in autres['foot:F1:n']], [true, true, '1-1', false]);
  const passes = { 'foot:F1:x': { home: 'Lens', away: 'Paris SG', sport: 'foot', debut: '2026-12-12T20:00' } };
  noterEnDirect(passes, [{ home: 'Lens', away: 'Paris SG', gagnant: 'home' }], { 'foot:F1:x': 0.6 });
  assert.equal('gagnant' in passes['foot:F1:x'], false);
});

test('962 : un jour creux — le foot complète les 5, % caché avant le début, vote, verrou, notation, match nul', async (ctx) => {
  const { env, C, mails, jour } = monde(ctx, 3);                                 // 3 matchs de tennis seulement
  const foot = { offerts: ['F1:off'], matchs: [G('F1', 'un', 10), G('F1', 'deux', 11), G('F1', 'off', 9), G('E0', 'sans', 9, { p: { 'plus2.5': 0.6 } }), G('I1', 'trois', 9)] };
  const ecrire = () => { C.m.set('site/algo/foot.json', JSON.stringify(foot)); viderMemoire(); };
  ecrire();
  let e = await (await worker.fetch(get('/arena/api/etat'), env)).json();
  assert.deepEqual(e.matchs.map((m) => m.uid), ['ten0', 'ten1', 'ten2', 'foot:F1:un', 'foot:F1:deux']);
  assert.equal(e.matchs.length, ARENA_N);
  for (const m of e.matchs.filter((x) => x.sport === 'foot')) {
    assert.deepEqual([m.commence, m.tournoi, 'p_home' in m, 'algo' in m], [false, 'Ligue 1', false, false]);   // à venir : jamais le %
  }
  assert.ok(!JSON.stringify(e.matchs).includes('0.6667'));
  // la liste du jour gardée au coffre ne contient pas le % non plus
  assert.ok(!/p_h|p_home|1n2/.test(C.m.get(`arena/jours/${jour}.json`)));
  // vote, puis le match commence : verrou, % visible (hors nul : 0,5 / 0,75)
  await worker.fetch(post('/compte/api/inscription', { email: 'ft@exemple.fr', mdp: 'motdepasse1' }), env);
  const c = cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails.at(-1), 'verifier') }), env));
  assert.equal((await (await worker.fetch(post('/arena/api/choix', { uid: 'foot:F1:un', c: 'away' }, { Cookie: c }), env)).json()).ok, true);
  assert.equal((await (await worker.fetch(post('/arena/api/choix', { uid: 'foot:F1:deux', c: 'home' }, { Cookie: c }), env)).json()).ok, true);
  e = await (await worker.fetch(get('/arena/api/etat', { Cookie: c }), env)).json();
  assert.equal('p_home' in e.matchs.find((m) => m.uid === 'foot:F1:un'), false);   // même après son vote : pas avant le début
  foot.matchs[0] = { ...foot.matchs[0], debut: dans(-1), attente: true };
  foot.matchs[1] = { ...foot.matchs[1], debut: dans(-1), attente: true };
  ecrire();
  assert.equal((await worker.fetch(post('/arena/api/choix', { uid: 'foot:F1:un', c: 'home' }, { Cookie: c }), env)).status, 409);
  e = await (await worker.fetch(get('/arena/api/etat', { Cookie: c }), env)).json();
  let x = e.matchs.find((m) => m.uid === 'foot:F1:un');
  assert.deepEqual([x.commence, x.p_home, x.choix, x.gagnant], [true, 0.6667, 'away', undefined]);
  // résultats : « un » gagné par l'extérieur, « deux » match nul
  foot.matchs[0] = { ...foot.matchs[0], attente: undefined, fini: true, score: [1, 3] };
  foot.matchs[1] = { ...foot.matchs[1], attente: undefined, fini: true, score: [2, 2] };
  ecrire();
  e = await (await worker.fetch(get('/arena/api/etat', { Cookie: c }), env)).json();
  x = e.matchs.find((m) => m.uid === 'foot:F1:un');
  assert.deepEqual([x.gagnant, x.algo, x.p_home, x.choix, x.score], ['away', 'home', 0.6667, 'away', '1-3']);
  const y = e.matchs.find((m) => m.uid === 'foot:F1:deux');
  assert.deepEqual([y.annule, y.nul, y.score, y.gagnant], [true, true, '2-2', undefined]);
  assert.deepEqual([e.moi.mois.n, e.moi.mois.bons, e.moi.mois.algo], [1, 1, 0]);   // le nul ne compte ni pour le joueur ni pour l'algo
  assert.equal(JSON.parse(C.m.get('arena/autres.json'))['foot:F1:un'].sport, 'foot');
});

test('965 : le foot passe avant le tennis (2 places au plus, comme le basket) ; sans fichier du foot, rien ne change', async (ctx) => {
  const { env, C } = monde(ctx, 5);
  C.m.set('site/algo/foot.json', JSON.stringify({ matchs: [G('F1', 'un', 10), G('F1', 'deux', 11), G('E0', 'trois', 12)] })); viderMemoire();
  const e = await (await worker.fetch(get('/arena/api/etat'), env)).json();
  assert.deepEqual(e.matchs.map((m) => m.sport).sort(), ['foot', 'foot', 'tennis', 'tennis', 'tennis']);
  const vide = monde(ctx, 3);
  const e3 = await (await worker.fetch(get('/arena/api/etat'), vide.env)).json();
  assert.deepEqual(e3.matchs.map((m) => m.uid), ['ten0', 'ten1', 'ten2']);
});
