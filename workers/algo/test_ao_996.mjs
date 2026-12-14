// Paquet 996 (14/12/2026) — préparer l'Open d'Australie 2027 : la journée du défi suit Melbourne pendant le concours
// (elle ouvre la veille à midi, heure de Paris), les matchs du tournoi passent avant le basket et le foot, la liste de
// la veille reste affichée à midi tant que le nouveau défi n'est pas choisi, et la vidéo du matin ne part jamais sur
// un match déjà commencé. Hors concours, rien ne change.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { jourDefi, concoursDuJour, dansConcours, CONCOURS, phase } from './concours.js';
import { lireDefi, viderMemoire, ARENA_N } from './arena.js';
import { choixVideoMatin, videoDuMatin, VIDEO_AUTO, VIDEO_MARGE_MIN } from './worker.js';

const C = CONCOURS[0];
const U = (s) => Date.parse(s + ':00Z');
function r2(fichiers = {}) {
  const m = new Map(Object.entries(fichiers).map(([k, v]) => [k, JSON.stringify(v)]));
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => { m.set(k, String(v)); return { key: k }; } };
}
const AO = (i, debut, femmes = false) => ({ uid: 'ao' + i, home: 'Joueur A' + i, away: 'Joueur B' + i,
  tournoi: femmes ? 'Australian Open Women Singles' : 'Australian Open Men Singles', circuit: femmes ? 'WTA' : 'ATP', debut });
const basket = (id, t) => ({ id, comp: 'E', t: Math.floor(t / 1000), h: 'Dom ' + id, a: 'Ext ' + id, tournoi: 'EuroLeague', statut: 'a_venir', p_h: 0.6, niveau: 1.5 });
const site = (jour, matchs) => ({ matchs: matchs.map((m) => ({ uid: m.uid, p_home: 0.6, debut: m.debut })), defi: { jour, matchs, passes: {} } });

test('996 : le jour du défi — la veille à midi pendant le concours, la journée de Paris sinon, jamais en arrière', () => {
  assert.equal(C.ouvre_veille_h, 12);
  const cas = [['2027-01-15T15:00', '2027-01-15'], ['2027-01-16T10:59', '2027-01-16'], ['2027-01-16T11:00', '2027-01-17'],
    ['2027-01-16T23:30', '2027-01-17'], ['2027-01-17T10:59', '2027-01-17'], ['2027-01-17T11:00', '2027-01-18'],
    ['2027-01-31T10:59', '2027-01-31'], ['2027-01-31T11:00', '2027-01-31'], ['2027-01-31T22:59', '2027-01-31'],
    ['2027-01-31T23:00', '2027-02-01'], ['2027-02-01T15:00', '2027-02-01'], ['2026-12-14T15:00', '2026-12-14']];
  for (const [t, j] of cas) assert.equal(jourDefi(U(t)), j, t);
  let avant = '';
  for (let t = U('2027-01-15T00:00'); t < U('2027-02-03T00:00'); t += 30 * 60e3) { const j = jourDefi(t); assert.ok(j >= avant, new Date(t).toISOString()); avant = j; }
  assert.equal(jourDefi(U('2027-01-16T13:00'), []), '2027-01-16');             // sans concours : la journée de Paris
  assert.equal(concoursDuJour('2027-01-17'), C);
  assert.equal(concoursDuJour('2027-01-16'), null);
  assert.equal(concoursDuJour('2027-02-01'), null);
  // même règle, mêmes dates que simulateur/vitrine.py
  const py = readFileSync(new URL('../../simulateur/vitrine.py', import.meta.url), 'utf8');
  assert.ok(py.includes(`'du': '${C.du}', 'au': '${C.au}', 'ouvre_veille_h': ${C.ouvre_veille_h}`));
});

test('996 : pendant le concours, la liste ouvre la veille et le tournoi passe avant le basket', async () => {
  viderMemoire();
  const maintenant = U('2027-01-19T13:30');                                    // 14 h 30 à Paris, la veille
  const T = Array.from({ length: 5 }, (_, i) => AO(i, `2027-01-20T0${i}:00`, i % 2 === 1));   // la nuit (1 h → 5 h à Paris)
  const env = { COFFRE: r2({ 'site/algo/site.json': site('2027-01-20', T),
    'arena/basket.json': { matchs: [basket('E1', U('2027-01-20T19:00')), basket('E2', U('2027-01-20T19:30'))] } }) };
  const d = await lireDefi(env, null, maintenant);
  assert.equal(d.jour, '2027-01-20');
  assert.deepEqual(d.matchs.map((m) => m.uid), ['ao0', 'ao1', 'ao2', 'ao3', 'ao4']);   // 5 matchs du tournoi, aucun basket
  assert.equal(d.matchs.length, ARENA_N);
  assert.equal(d.demarres.length, 0);                                          // tous encore ouverts aux choix
  assert.ok(env.COFFRE.m.has('arena/jours/2027-01-20.json') && !env.COFFRE.m.has('arena/jours/2027-01-19.json'));
  for (const m of d.matchs) assert.equal(dansConcours(C, { ...d.passes[m.uid], tournoi: m.tournoi }), true);   // jour noté = jour des matchs
  assert.equal(phase(C, maintenant), 'en_cours');
  // le lendemain matin (9 h à Paris) : même journée, les matchs de la nuit sont verrouillés
  viderMemoire();
  const d2 = await lireDefi(env, null, U('2027-01-20T08:00'));
  assert.equal(d2.jour, '2027-01-20');
  assert.deepEqual(d2.matchs.map((m) => m.uid), ['ao0', 'ao1', 'ao2', 'ao3', 'ao4']);
  assert.equal(d2.demarres.length, 5);
});

test('996 : fin de tournoi — les matchs du tournoi d\'abord, les autres sports complètent', async () => {
  viderMemoire();
  const maintenant = U('2027-01-27T13:30');
  const T = [AO(0, '2027-01-28T03:30', true), AO(1, '2027-01-28T08:30', true)];   // les deux demi-finales dames
  const env = { COFFRE: r2({ 'site/algo/site.json': site('2027-01-28', T),
    'arena/basket.json': { matchs: [basket('E1', U('2027-01-28T19:00')), basket('E2', U('2027-01-28T19:30'))] } }) };
  const d = await lireDefi(env, null, maintenant);
  assert.deepEqual(d.matchs.map((m) => m.uid), ['ao0', 'ao1', 'basket:E1', 'basket:E2']);
});

test('996 : à midi, la liste de la veille reste affichée tant que le nouveau défi n\'est pas choisi', async () => {
  viderMemoire();
  const T = [AO(0, '2027-01-19T01:00'), AO(1, '2027-01-19T08:30')];
  const J19 = { jour: '2027-01-19', matchs: T.map((m) => ({ ...m, sport: 'tennis' })), verrous: { ao0: 'x', ao1: 'x' } };
  const env = { COFFRE: r2({ 'site/algo/site.json': site('2027-01-19', T), 'arena/jours/2027-01-19.json': J19,
    'arena/selection.json': { ao0: '2027-01-19', ao1: '2027-01-19' } }) };
  const d = await lireDefi(env, null, U('2027-01-19T11:05'));                  // 12 h 05 à Paris : le site n'a pas encore le défi du 20
  assert.equal(d.jour, '2027-01-19');
  assert.deepEqual(d.matchs.map((m) => m.uid), ['ao0', 'ao1']);
  assert.equal(env.COFFRE.m.has('arena/jours/2027-01-20.json'), false);        // rien n'est écrit pour le 20
  // le passage suivant du site apporte le défi du 20 : la liste change
  viderMemoire();
  env.COFFRE.m.set('site/algo/site.json', JSON.stringify(site('2027-01-20', [AO(5, '2027-01-20T00:30')])));
  const d2 = await lireDefi(env, null, U('2027-01-19T11:40'));
  assert.equal(d2.jour, '2027-01-20');
  assert.deepEqual(d2.matchs.map((m) => m.uid), ['ao5']);
});

test('996 : hors concours, rien ne change (journée de Paris, places du basket réservées)', async () => {
  viderMemoire();
  const maintenant = U('2027-02-10T13:30');
  const T = Array.from({ length: 5 }, (_, i) => ({ uid: 'ten' + i, home: 'A' + i, away: 'B' + i, tournoi: 'Doha', circuit: 'WTA', debut: `2027-02-10T1${5 + i % 4}:00` }));
  const env = { COFFRE: r2({ 'site/algo/site.json': site('2027-02-10', T),
    'arena/basket.json': { matchs: [basket('E1', U('2027-02-10T19:00')), basket('E2', U('2027-02-10T19:30'))] } }) };
  const d = await lireDefi(env, null, maintenant);
  assert.equal(d.jour, '2027-02-10');
  assert.deepEqual(d.matchs.map((m) => m.uid), ['ten0', 'ten1', 'ten2', 'basket:E1', 'basket:E2']);
  // un défi daté du lendemain n'est jamais ouvert la veille hors concours
  viderMemoire();
  const env2 = { COFFRE: r2({ 'site/algo/site.json': site('2027-02-11', T) }) };
  const d2 = await lireDefi(env2, null, maintenant);
  assert.deepEqual(d2.matchs, []);
});

test('996 : la vidéo du matin ne part pas sur un match commencé', async () => {
  const t = U('2027-02-20T07:07');                                             // 8 h 07 à Paris
  const S = (h1, h2) => ({ match_du_jour: { uid: 'm1' }, match_offert: h2 ? { uid: 'm2' } : null,
    matchs: [{ uid: 'm1', debut: h1 }, ...(h2 ? [{ uid: 'm2', debut: h2 }] : [])] });
  assert.deepEqual(choixVideoMatin(S('2027-02-20T08:00', null), t), { uid: null });            // session de nuit : comme avant
  assert.deepEqual(choixVideoMatin(S('2027-02-20T01:30', '2027-02-20T08:30'), t), { uid: 'm2' });   // match du jour joué : le second offert
  assert.deepEqual(choixVideoMatin(S('2027-02-20T01:30', '2027-02-20T03:00'), t), { saute: true });
  assert.deepEqual(choixVideoMatin(S('2027-02-20T01:30', null), t), { saute: true });
  assert.deepEqual(choixVideoMatin(S(new Date(t + (VIDEO_MARGE_MIN - 1) * 60e3).toISOString(), null), t), { saute: true });   // trop tard pour la faire
  assert.deepEqual(choixVideoMatin(null, t), { uid: null });                                   // sans fichier : comme avant
  assert.deepEqual(choixVideoMatin({ match_du_jour: { uid: 'x' }, matchs: [] }, t), { uid: null });
  assert.deepEqual(choixVideoMatin({ match_du_jour: { uid: 'm1' }, matchs: [{ uid: 'm1', debut_utc: '2027-02-20T09:00:00+00:00' }] }, t), { uid: null });

  const appels = [], tg = [];
  globalThis.fetch = async (u, o) => {
    if (String(u).startsWith('https://api.telegram.org/')) { tg.push(JSON.parse(o.body).text); return new Response('{"ok":true}', { status: 200 }); }
    appels.push(JSON.parse(o.body)); return new Response(null, { status: 204 });
  };
  const env = { GH_TOKEN: 'g', TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1', COFFRE: r2({ 'site/algo/site.json': S('2027-02-20T01:30', '2027-02-20T08:30') }) };
  assert.equal(await videoDuMatin(env, t), 'lancee');
  assert.deepEqual(appels.at(-1), { ref: 'main', inputs: { youtube: 'true', adresse: 'true', uid: 'm2' } });
  assert.equal(JSON.parse(env.COFFRE.m.get(VIDEO_AUTO)).uid, 'm2');
  assert.equal(await videoDuMatin(env, t + 3600e3), 'deja');
  const env2 = { GH_TOKEN: 'g', TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1', COFFRE: r2({ 'site/algo/site.json': S('2027-02-20T01:30', '2027-02-20T02:00') }) };
  assert.equal(await videoDuMatin(env2, t), 'commence');
  assert.equal(appels.length, 1);                                              // aucune vidéo lancée
  assert.equal(tg.length, 1);                                                  // Lucas prévenu, une seule fois
  assert.ok(tg[0].includes('pas de vidéo du matin'));
  assert.equal(await videoDuMatin(env2, t + 3600e3), 'deja');
  assert.equal(tg.length, 1);
});

test('996 : la page de l\'Arena et l\'e-mail d\'annonce disent quand jouer', () => {
  const page = readFileSync(new URL('../../algo/arena.html', import.meta.url), 'utf8');
  assert.ok(page.includes('ouvre la veille à midi') && page.includes('open at noon (Paris time) the day before'));
  assert.ok(page.includes("E.jour>jourIci()"));
  const an = readFileSync(new URL('./annonces.js', import.meta.url), 'utf8');
  assert.ok(an.includes('chaque journée ouvre la veille à midi'));
});
