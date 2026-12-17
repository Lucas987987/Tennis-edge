// Paquet 1059 (17/12/2026, Lucas : « On doit travailler sur les vidéos foot pour les partages ») — les vidéos foot
// « L'algo rejoue le match » : le bouton 🎬 (POST /video/foot, administrateur seul) et la vidéo automatique du jour
// (videoFootJour : une fois par jour de Paris, à :37 de 14 h à 18 h, seulement s'il y a un match foot à venir ce jour-là).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { videoFoot, videoFootJour, matchFootDuJour, VIDEO_FOOT_MATCH, VIDEO_FOOT_AUTO } from './worker.js';

const CLE = 'x'.repeat(30);
function coffre() {
  const m = new Map();
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => { m.set(k, v); } };
}
const req = (corps, entetes = { 'X-Cle': CLE }) => new Request('https://gamesetalgo.com/video/foot', {
  method: 'POST', headers: { 'Content-Type': 'application/json', Origin: 'https://gamesetalgo.com', ...entetes }, body: JSON.stringify(corps) });
const ID = 'F1:2026-12-20:Lens:Paris SG';

test('1059 : format des identifiants de match foot', () => {
  for (const x of [ID, 'E0:2026-12-20:Man City:Nott\'m Forest', 'CL:2026-12-09:Real Madrid:Bodø/Glimt', 'ECL:2027-02-19:Union St.-Gilloise:FC København',
    'SP1:2026-12-21:Ath Bilbao:Sociedad', 'D1:2026-12-20:1. FC Heidenheim 1846:Bayern Munich'])
    assert.ok(VIDEO_FOOT_MATCH.test(x), x);
  for (const x of ['F1:2026-12-20:Lens', 'XX:2026-12-20:A:B', 'F1:26-12-20:A:B', 'F1:2026-12-20:A:B;rm -rf', 'F1:2026-12-20:<x>:B', 'F1:2026-12-20:A:B:C', '../F1:2026-12-20:A:B', 'F1:2026-12-20:A:"B"'])
    assert.ok(!VIDEO_FOOT_MATCH.test(x), x);
});

test('1059 : le bouton 🎬 lance foot_video.yml (match, youtube oui/non), 20 s entre deux demandes', async () => {
  const appels = [];
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body), auth: o.headers.Authorization }); return new Response(null, { status: 204 }); };
  const env = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  let r = await videoFoot(req({ id: ID }), env);
  assert.equal(r.status, 202);
  assert.match(appels[0].u, /\/actions\/workflows\/foot_video\.yml\/dispatches$/);
  assert.deepEqual(appels[0].corps, { ref: 'main', inputs: { match: ID, youtube: 'false' } });
  const o = await r.json();
  assert.ok(o.ok && !JSON.stringify(o).includes('g"'));                       // le jeton n'est jamais renvoyé
  r = await videoFoot(req({ id: ID, youtube: true }), env);
  assert.equal(r.status, 429);                                                // double clic
  const env2 = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  r = await videoFoot(req({ id: ID, youtube: true }), env2);
  assert.equal(r.status, 202);
  assert.deepEqual(appels[1].corps.inputs, { match: ID, youtube: 'true' });
  const env3 = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  r = await videoFoot(req({ id: ID, youtube: 'oui' }), env3);                 // seul « true » publie sur YouTube
  assert.deepEqual(appels[2].corps.inputs, { match: ID, youtube: 'false' });
});

test('1059 : refusé sans être administrateur, depuis une autre origine, ou avec un identifiant douteux', async () => {
  let n = 0;
  globalThis.fetch = async () => { n++; return new Response(null, { status: 204 }); };
  const env = { CLE_PRIVEE: CLE, GH_TOKEN: 'g', COFFRE: coffre() };
  assert.equal((await videoFoot(req({ id: ID }, {}), env)).status, 403);
  assert.equal((await videoFoot(req({ id: ID }, { 'X-Cle': CLE, Origin: 'https://exemple.com' }), env)).status, 403);
  assert.equal((await videoFoot(req({ id: ID + ';x' }), env)).status, 400);
  assert.equal((await videoFoot(req({ id: 'F1:2026-12-20:..:B' }), env)).status, 400);
  assert.equal((await videoFoot(new Request('https://gamesetalgo.com/video/foot'), env)).status, 405);
  assert.equal((await videoFoot(req({ id: ID }), { CLE_PRIVEE: CLE })).status, 503);
  assert.equal(n, 0);
  globalThis.fetch = async () => new Response(null, { status: 422 });
  assert.equal((await videoFoot(req({ id: ID }), env)).status, 502);           // GitHub refuse : rien n'est noté
});

test('1059 : la vidéo du jour — une fois par jour de Paris, à :37 de 14 h à 18 h, seulement un jour de match à venir', async () => {
  const appels = []; let statut = 204;
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body) }); return new Response(null, { status: statut }); };
  const env = { GH_TOKEN: 'g', COFFRE: coffre() };
  const soir = { id: ID, div: 'F1', debut: '2026-12-20T19:45:00Z', dom: 'Lens', ext: 'Paris SG' };
  env.COFFRE.m.set('site/algo/foot_libre.json', JSON.stringify({ matchs: [soir, { id: 'x', div: 'F1', debut: '2026-12-19T19:00:00Z', fini: true }] }));
  const t = (h, mn = 37, j = 20) => Date.UTC(2026, 11, j, h, mn);
  assert.equal(await videoFootJour(env, t(13, 7)), 'hors_minute');            // 14 h 07 à Paris : pas la bonne minute
  assert.equal(await videoFootJour(env, t(12)), 'hors_heure');                // 13 h 37 à Paris
  statut = 500;
  assert.equal(await videoFootJour(env, t(13)), 'refus_500');                 // 14 h 37 : refus, pas noté
  assert.equal(env.COFFRE.m.has(VIDEO_FOOT_AUTO), false);
  statut = 204;
  assert.equal(await videoFootJour(env, t(14)), 'lancee');
  assert.match(appels.at(-1).u, /foot_video\.yml\/dispatches$/);
  assert.deepEqual(appels.at(-1).corps, { ref: 'main', inputs: { match: '', youtube: 'true' } });
  assert.equal(JSON.parse(env.COFFRE.m.get(VIDEO_FOOT_AUTO)).jour, '2026-12-20');
  assert.equal(await videoFootJour(env, t(15)), 'deja');
  assert.equal(await videoFootJour(env, t(18)), 'hors_heure');                // 19 h 37
  const n = appels.length;
  assert.equal(await videoFootJour(env, t(14, 37, 21)), 'pas_de_match');      // lendemain : aucun match → rien, rien de noté
  assert.equal(appels.length, n);
  assert.equal(await videoFootJour({ GH_TOKEN: 'g', COFFRE: coffre() }, t(14)), 'pas_de_match');   // pas de document
  assert.equal(await videoFootJour({ COFFRE: coffre() }, t(14)), 'sans_jeton');
  // été (heure d'été à Paris : UTC+2) : 14 h 37 à Paris = 12 h 37 UTC
  const ete = { GH_TOKEN: 'g', COFFRE: coffre() };
  ete.COFFRE.m.set('site/algo/foot_libre.json', JSON.stringify({ matchs: [{ ...soir, debut: '2027-05-01T19:00:00Z' }] }));
  assert.equal(await videoFootJour(ete, Date.UTC(2027, 4, 1, 12, 37)), 'lancee');
});

test('1059 : un match du jour = pas commencé (30 min de marge), pas fini, ce jour de Paris', () => {
  const t = Date.UTC(2026, 11, 20, 13, 37);
  const m = (debut, x = {}) => ({ debut, ...x });
  assert.equal(matchFootDuJour({ matchs: [m('2026-12-20T19:45:00Z')] }, t), true);
  assert.equal(matchFootDuJour({ matchs: [m('2026-12-20T14:00:00Z')] }, t), false);   // dans 23 min : trop tard
  assert.equal(matchFootDuJour({ matchs: [m('2026-12-20T19:45:00Z', { fini: true })] }, t), false);
  assert.equal(matchFootDuJour({ matchs: [m('2026-12-20T19:45:00Z', { attente: true })] }, t), false);
  assert.equal(matchFootDuJour({ matchs: [m('2026-12-20T23:30:00Z')] }, t), false);   // 0 h 30 à Paris : le lendemain
  assert.equal(matchFootDuJour({ matchs: [m('pas une date')] }, t), false);
  assert.equal(matchFootDuJour(null, t), false);
});

test('1059 : branchements du worker (route, cron de la minute, ancienne vidéo du soir de Ligue des champions remplacée)', () => {
  const w = fs.readFileSync(new URL('./worker.js', import.meta.url), 'utf8');
  assert.ok(w.includes("if (url.pathname === '/video/foot') return videoFoot(req, env);"));
  const minute = w.split("if (c === '* * * * *') {")[1].split("if (c === '7 * * * *')")[0];
  assert.ok(minute.includes('videoFootJour(env, (event && event.scheduledTime) || Date.now()).catch(() => null)'));
  const heure = w.split("if (c === '7 * * * *')")[1].split('\n')[1];
  assert.ok(!heure.includes('videoFootCL(env).catch'));
  assert.ok(!/GH_TOKEN[^\n]*console\.log|console\.log[^\n]*GH_TOKEN/.test(w));
});
