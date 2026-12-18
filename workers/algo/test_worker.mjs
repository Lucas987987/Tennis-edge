// Worker « algo » (23/10/2026) : coffre fermé sans la clé, site public servi, liste alignée sur coffre.py.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import worker, { PRIVES } from './worker.js';

const CLE = 'k'.repeat(40);
const coffre = { 'prive/h19_signal_log.jsonl': '{"a":1}\n' };
const env = { CLE_PRIVEE: CLE, COFFRE: { get: async (k) => (k in coffre ? { body: coffre[k] } : null) } };
const req = (chemin, h = {}, method = 'GET') => new Request('https://algo.tennis-edge.workers.dev' + chemin, { method, headers: h });

test('coffre : sans clé ou mauvaise clé → 401, rien ne sort', async () => {
  for (const h of [{}, { 'X-Cle': 'mauvaise' }, { 'X-Cle': CLE + 'x' }]) {
    const r = await worker.fetch(req('/prive/h19_signal_log.jsonl', h), env);
    assert.equal(r.status, 401);
    assert.ok(!(await r.text()).includes('"a"'));
  }
});

test('coffre : bonne clé → fichier, jamais en cache public', async () => {
  const r = await worker.fetch(req('/prive/h19_signal_log.jsonl', { 'X-Cle': CLE, Origin: 'https://lucas987987.github.io' }), env);
  assert.equal(r.status, 200);
  assert.equal(await r.text(), '{"a":1}\n');
  assert.match(r.headers.get('Cache-Control'), /no-store/);
  assert.equal(r.headers.get('Access-Control-Allow-Origin'), 'https://lucas987987.github.io');
});

test('coffre : autre origine que le Lab → pas d’autorisation CORS ; nom hors liste → 404 ; clé courte → fermé', async () => {
  const r = await worker.fetch(req('/prive/h19_signal_log.jsonl', { 'X-Cle': CLE, Origin: 'https://exemple.com' }), env);
  assert.equal(r.headers.get('Access-Control-Allow-Origin'), null);
  assert.equal((await worker.fetch(req('/prive/..%2F.env', { 'X-Cle': CLE }), env)).status, 404);
  assert.equal((await worker.fetch(req('/prive/h19_signal_log.jsonl', { 'X-Cle': 'court' }), { ...env, CLE_PRIVEE: 'court' })).status, 503);
});

test('site public : page et données relues sur GitHub Pages, le reste → 404', async () => {
  const vus = [];
  globalThis.fetch = async (u) => { vus.push(u); return new Response('<!doctype html>ok', { status: 200 }); };
  const r = await worker.fetch(req('/'), env);
  assert.equal(r.status, 200);
  assert.match(r.headers.get('Content-Security-Policy'), /frame-ancestors 'none'/);
  // 377 : données complètes réservées — sans accès et sans copie R2, jamais de secours GitHub (503) ; avec la clé : servies
  assert.equal((await worker.fetch(req('/donnees.json'), env)).status, 503);
  const plein = await worker.fetch(req('/donnees.json', { 'X-Cle': CLE }), env);
  assert.equal(plein.headers.get('Content-Type'), 'application/json; charset=utf-8');
  assert.match(plein.headers.get('Cache-Control'), /no-store/);
  assert.equal((await worker.fetch(req('/Tennis_Edge_Lab/live/pronostics.json'), env)).status, 404);
  assert.deepEqual(vus, ['https://lucas987987.github.io/Tennis-edge/algo/index.html', 'https://lucas987987.github.io/Tennis-edge/algo/donnees.json']);
});

test('liste du coffre identique à scripts/coffre.py', () => {
  const py = fs.readFileSync(new URL('../../scripts/coffre.py', import.meta.url), 'utf8');
  const bloc = py.slice(py.indexOf('GROUPES = {'), py.indexOf("GROUPES['lab_entrees']"));
  const noms = [...bloc.matchAll(/'([^']+\.(?:jsonl|json))'/g)].map((m) => m[1].split('/').pop());
  assert.deepEqual([...new Set(noms)].sort(), [...PRIVES].sort());
});

// 04/11/2026 — vidéo à la demande
const post = (corps, h = {}) => new Request('https://algo.tennis-edge.workers.dev/video',
  { method: 'POST', headers: { 'Content-Type': 'application/json', ...h }, body: JSON.stringify(corps) });
const UID = '2026-11-04_tommy_paul_daniel_merida';

test('vidéo : sans clé → 401 ; sans jeton → 503 ; uid douteux → 400 ; GET → 405', async () => {
  globalThis.fetch = async () => { throw new Error('GitHub ne doit pas être appelé'); };
  assert.equal((await worker.fetch(post({ uid: UID }), { ...env, GH_TOKEN: 't' })).status, 401);
  assert.equal((await worker.fetch(post({ uid: UID }, { 'X-Cle': CLE }), env)).status, 503);
  for (const u of ['../x', '', '2026-11-04_A B', 'rien']) {
    assert.equal((await worker.fetch(post({ uid: u }, { 'X-Cle': CLE }), { ...env, GH_TOKEN: 't' })).status, 400);
  }
  assert.equal((await worker.fetch(req('/video', { 'X-Cle': CLE }), { ...env, GH_TOKEN: 't' })).status, 405);
});

test('vidéo : bonne clé → workflow vidéo lancé pour ce match, puis 3 minutes d’attente', async () => {
  const appels = [], store = {};
  const env2 = { ...env, GH_TOKEN: 'jeton', COFFRE: { get: async (k) => (k in store ? { text: async () => store[k] } : null),
                                                     put: async (k, v) => { store[k] = v; } } };
  globalThis.fetch = async (u, o) => { appels.push([u, JSON.parse(o.body), o.headers.Authorization]); return new Response(null, { status: 204 }); };
  const r = await worker.fetch(post({ uid: UID }, { 'X-Cle': CLE }), env2);
  assert.equal(r.status, 202);
  assert.match(appels[0][0], /actions\/workflows\/video_simulation\.yml\/dispatches$/);
  assert.deepEqual(appels[0][1], { ref: 'main', inputs: { uid: UID, adresse: 'false', seed: '' } });
  assert.equal(appels[0][2], 'Bearer jeton');
  assert.ok(!JSON.stringify(await r.clone().json()).includes('jeton'));
  assert.equal((await worker.fetch(post({ uid: UID }, { 'X-Cle': CLE }), env2)).status, 429);
  assert.equal(appels.length, 1);
});

test('vidéo : mode « resume » → workflow du résumé 3D, seulement l’uid', async () => {
  const appels = [], store = {};
  const env2 = { ...env, GH_TOKEN: 'jeton', COFFRE: { get: async (k) => (k in store ? { text: async () => store[k] } : null),
                                                     put: async (k, v) => { store[k] = v; } } };
  globalThis.fetch = async (u, o) => { appels.push([u, JSON.parse(o.body)]); return new Response(null, { status: 204 }); };
  const r = await worker.fetch(post({ uid: UID, mode: 'resume' }, { 'X-Cle': CLE }), env2);
  assert.equal(r.status, 202);
  assert.match(appels[0][0], /actions\/workflows\/video_resume\.yml\/dispatches$/);
  assert.deepEqual(appels[0][1], { ref: 'main', inputs: { uid: UID } });
  assert.match((await r.json()).message, /Résumé lancé/);
});

// 06/11/2026 — scores en direct
import { compacterLive, live } from './worker.js';
const EV = { id: 7, startTimestamp: 1793990000, tournament: { name: 'Paris', category: { name: 'ATP' } },
  homeTeam: { name: 'Taylor Fritz' }, awayTeam: { name: 'Carlos Alcaraz' }, status: { type: 'inprogress', description: '2nd set' },
  firstToServe: 2, homeScore: { current: 1, period1: 6, period2: 3, point: '30' },
  awayScore: { current: 0, period1: 4, period2: 2, point: '15' } };
const DOUBLE = { ...EV, id: 8, homeTeam: { name: 'A / B', subTeams: [{}] }, awayTeam: { name: 'C / D' } };

test('live : un simple avec « subTeams: [] » (format réel de TennisApi) est gardé', () => {
  const simple = { ...EV, id: 9, homeTeam: { name: 'Kimmer Coppejans', subTeams: [] }, awayTeam: { name: 'Jurij Rodionov', subTeams: [] } };
  const double = { ...EV, id: 10, homeTeam: { name: 'A / B', subTeams: [{ name: 'A' }, { name: 'B' }] }, awayTeam: { name: 'C / D', subTeams: [{}, {}] } };
  assert.deepEqual(compacterLive([simple, double]).map(m => m.id), [9]);
});

test('live : simples seulement, score compacté, serveur', () => {
  const [m, ...reste] = compacterLive([EV, DOUBLE]);
  assert.equal(reste.length, 0);
  assert.deepEqual(m.score_home, { sets: [6, 3], tb: [null, null], gagnes: 1, point: '30' });
  assert.equal(m.serveur, 'away');
  assert.equal(m.statut.type, 'inprogress');
});

test('live : une requête TennisApi pour plusieurs visiteurs, clé jamais renvoyée', async () => {
  let appels = 0;
  const stock = {};
  const envL = { RAPIDAPI_KEY: 'secret-tennis', COFFRE: { get: async k => (k in stock ? { text: async () => stock[k] } : null),
                                                         put: async (k, v) => { stock[k] = v; } } };
  globalThis.fetch = async (u, o) => { appels++; assert.equal(o.headers['X-RapidAPI-Key'], 'secret-tennis');
    return new Response(JSON.stringify({ events: [EV] }), { status: 200 }); };
  const r1 = await worker.fetch(req('/live'), envL);
  const r2 = await worker.fetch(req('/live'), envL);
  const t = await r2.text();
  assert.equal(appels, 1);
  assert.ok(!t.includes('secret-tennis'));
  assert.equal(JSON.parse(t).matchs[0].home, 'Taylor Fritz');
  assert.equal(r1.status, 200);
});

test('live : sans clé → réponse vide expliquée, pas d’erreur', async () => {
  const o = await (await live(req('/live'), {})).json();
  assert.ok(Array.isArray(o.matchs));
});

// 06/11/2026 — statistiques en direct
import { compacterStats } from './worker.js';
const DOC_STATS = { statistics: [
  { period: 'ALL', groups: [{ statisticsItems: [{ key: 'aces', homeValue: 3, awayValue: 1 }, { key: 'firstServeAccuracy', homeValue: 20, homeTotal: 30, awayValue: 18, awayTotal: 25 }] }] },
  { period: '1ST', groups: [{ statisticsItems: [{ key: 'aces', homeValue: 2, awayValue: 0 }] }] }] };

test('stats : période ALL seulement, valeurs et totaux', () => {
  const s = compacterStats(DOC_STATS);
  assert.deepEqual(s.aces, [3, null, 1, null]);
  assert.deepEqual(s.firstServeAccuracy, [20, 30, 18, 25]);
  assert.equal(compacterStats({}), null);
});

test('stats : id douteux → 400 ; une requête par minute et par match ; plafond respecté', async () => {
  let appels = 0; const stock = {};
  const envS = { RAPIDAPI_KEY: 'k', LIVE_STATS_PLAFOND: '2', COFFRE: { get: async k => (k in stock ? { text: async () => stock[k] } : null), put: async (k, v) => { stock[k] = v; } } };
  globalThis.fetch = async (u) => { appels++; assert.match(u, /\/api\/tennis\/event\/\d+\/statistics$/); return new Response(JSON.stringify(DOC_STATS), { status: 200 }); };
  assert.equal((await worker.fetch(req('/live/stats?id=../x'), envS)).status, 400);
  const a = await (await worker.fetch(req('/live/stats?id=11'), envS)).json();
  await worker.fetch(req('/live/stats?id=11'), envS);
  assert.equal(appels, 1);
  assert.equal(a.stats.aces[0], 3);
  await worker.fetch(req('/live/stats?id=12'), envS);
  const c = await (await worker.fetch(req('/live/stats?id=13'), envS)).json();
  assert.equal(appels, 2);
  assert.equal(c.plafond, true);
});

// 06/11/2026 (paquet 210) — point par point en direct
import { compacterPoints } from './worker.js';
test('points : suite des points comme points_match.py, jeu en cours sans vainqueur', () => {
  const doc = { pointByPoint: [{ set: 1, games: [
    { game: 1, score: { serving: 1, scoring: 1 }, points: [{ homePoint: '15', awayPoint: '0' }, { homePoint: '30', awayPoint: '0' }, { homePoint: '40', awayPoint: '0' }] },
    { game: 2, score: { serving: 2, scoring: -1 }, points: [{ homePoint: '0', awayPoint: '15' }, { homePoint: '15', awayPoint: '15' }] }] }] };
  assert.deepEqual(compacterPoints(doc), [[1, 1, 1, 'HHHH', 1], [1, 2, 2, 'AH', null]]);
  assert.equal(compacterPoints({}), null);
});

test('points : /live/points passe par le même cache et le même plafond', async () => {
  let appels = 0; const stock = {};
  const envP = { RAPIDAPI_KEY: 'k', COFFRE: { get: async k => (k in stock ? { text: async () => stock[k] } : null), put: async (k, v) => { stock[k] = v; } } };
  globalThis.fetch = async (u) => { appels++; assert.match(u, /\/point-by-point$/); return new Response(JSON.stringify({ pointByPoint: [] }), { status: 200 }); };
  const o = await (await worker.fetch(req('/live/points?id=77'), envP)).json();
  await worker.fetch(req('/live/points?id=77'), envP);
  assert.equal(appels, 1);
  assert.equal(o.ok, true);
  assert.equal(o.jeux, null);
});

// 13/11/2026 (paquet 256) — fraîcheur du direct adaptée au quota TennisApi du jour
import { fraicheurLive, LIVE_TTL_MS, LIVE_TTL_MIN_MS, LIVE_TTL_MAX_MS } from './worker.js';

test('direct : 3 s quand le quota est large, plus long quand il se resserre, 60 s sous la réserve', () => {
  assert.equal(fraicheurLive(14000, 4 * 3600, 3000), LIVE_TTL_MIN_MS);             // 11 000 dispo sur 4 h → 1,3 s, borné à 3
  assert.equal(fraicheurLive(4000, 20 * 3600, 3000), 60000);                       // 1 000 dispo sur 20 h → 72 s, borné à 60
  assert.equal(fraicheurLive(13000, 24 * 3600, 3000), 8640);                        // 10 000 dispo sur 24 h → 8,64 s
  assert.equal(fraicheurLive(13000, 2 * 3600, 3000), LIVE_TTL_MIN_MS);              // renouvellement proche → 3 s
  assert.equal(fraicheurLive(2500, 3600, 3000), LIVE_TTL_MAX_MS);                   // sous la réserve
  assert.equal(fraicheurLive(NaN, 3600, 3000), LIVE_TTL_MS);                        // en-têtes absents → 10 s
  for (const r of [0, 3001, 5000, 9000, 15000]) for (const s of [0, 60, 3600, 86400]) {
    const t = fraicheurLive(r, s, 3000);
    assert.ok(t >= LIVE_TTL_MIN_MS && t <= LIVE_TTL_MAX_MS);
  }
});

test('direct : le quota ne peut pas descendre sous la réserve à cause du direct', () => {
  // simulation d'une journée de 24 h regardée sans interruption, collecte à part : 1 000 requêtes réparties
  let restant = 15000, t = 0, collecte = 0;
  const FIN = 24 * 3600 * 1000;
  while (t < FIN) {
    restant--;                                                                     // une requête /live
    const pas = fraicheurLive(restant, (FIN - t) / 1000, 3000);
    const c = Math.floor((t + pas) / 86400) - Math.floor(t / 86400);              // ≈ 1 000 par jour
    restant -= c; collecte += c; t += pas;
  }
  assert.ok(collecte >= 990);
  assert.ok(restant >= 1500, `restant ${restant}`);                                // la réserve des feuilles de match tient
});

test('direct : la fraîcheur vient des en-têtes de TennisApi, jamais la clé ni le quota dans la réponse', async () => {
  const stock = {};
  const envL = { RAPIDAPI_KEY: 'secret-tennis', COFFRE: { get: async k => (k in stock ? { text: async () => stock[k] } : null),
                                                         put: async (k, v) => { stock[k] = v; } } };
  const vrai = Date.now; let decal = 0;
  Date.now = () => vrai() + decal;
  try {
    let appels = 0;
    globalThis.fetch = async () => { appels++; return new Response(JSON.stringify({ events: [EV] }), { status: 200,
      headers: { 'x-ratelimit-requests-remaining': '12345', 'x-ratelimit-requests-reset': '3600' } }); };
    decal = 10 * 60 * 1000;                                                        // copie précédente périmée
    const o = await (await worker.fetch(req('/live'), envL)).json();
    assert.equal(appels, 1);
    assert.equal(o.ttl, LIVE_TTL_MIN_MS);
    assert.ok(!JSON.stringify(o).includes('12345') && !JSON.stringify(o).includes('secret-tennis'));
    decal += 2000; await worker.fetch(req('/live'), envL); assert.equal(appels, 1); // 2 s plus tard : même copie
    decal += 1500; await worker.fetch(req('/live'), envL); assert.equal(appels, 2); // 3,5 s : nouvelle requête
  } finally { Date.now = vrai; }
});

test('direct : la page redemande les scores toutes les 3 s', () => {
  const page = fs.readFileSync(new URL('../../algo/index.html', import.meta.url), 'utf-8');
  assert.match(page, /setInterval\(chargerLive, 3000\)/);
});

test('direct : statistiques et point par point s’arrêtent quand le quota lu passe sous la réserve', async () => {
  const { QUOTA_VU } = await import('./worker.js');
  const stock = {};
  const envS = { RAPIDAPI_KEY: 'k', COFFRE: { get: async k => (k in stock ? { text: async () => stock[k] } : null), put: async (k, v) => { stock[k] = v; } } };
  let appels = 0;
  globalThis.fetch = async () => { appels++; return new Response(JSON.stringify(DOC_STATS), { status: 200,
    headers: { 'x-ratelimit-requests-remaining': '2999' } }); };
  const avant = QUOTA_VU.restant;
  try {
    QUOTA_VU.restant = 9000;
    await worker.fetch(req('/live/stats?id=9001'), envS);
    assert.equal(appels, 1);
    assert.equal(QUOTA_VU.restant, 2999);                                          // relu dans la réponse
    const o = await (await worker.fetch(req('/live/stats?id=9002'), envS)).json();
    assert.equal(appels, 1);
    assert.equal(o.plafond, true);
  } finally { QUOTA_VU.restant = avant; }
});


// 13/11/2026 (paquet 264) — modèles des joueurs 3D : servis depuis la copie du site, jamais d'ailleurs
test('modèles 3D : relus sur la copie GitHub Pages du site, binaire, sinon 502', async () => {
  const vus = [];
  globalThis.fetch = async (u) => { vus.push(String(u)); return new Response(new Uint8Array(200000), { status: 200, headers: { 'content-length': '200000', 'content-type': 'application/octet-stream' } }); };
  const r = await worker.fetch(req('/modeles/joueurs3d.bin'), {});
  assert.equal(r.status, 200);
  assert.equal(r.headers.get('content-type'), 'application/octet-stream');
  assert.equal(vus.length, 1);
  assert.ok(vus[0].startsWith('https://lucas987987.github.io/Tennis-edge/algo/modeles/joueurs3d.bin'));
  globalThis.fetch = async () => new Response('<html>404</html>', { status: 404, headers: { 'content-type': 'text/html' } });
  assert.equal((await worker.fetch(req('/modeles/joueurs3d.bin'), {})).status, 502);
  assert.equal((await worker.fetch(req('/modeles/autre.bin'), {})).status, 404);
});

// 21/11/2026 (paquet 328) — site « pro » : données allégées, mentions légales, aperçu, polices locales
test('site léger : site.json, site_plus.json, editeur.json, partage.png et polices servis avec le bon type', async () => {
  const vus = [];
  globalThis.fetch = async (u) => { vus.push(String(u)); return new Response('x', { status: 200 }); };
  assert.equal((await worker.fetch(req('/site.json', { 'X-Cle': CLE }), env)).headers.get('Content-Type'), 'application/json; charset=utf-8');
  const types = { '/site_plus.json': 'application/json; charset=utf-8',
    '/editeur.json': 'application/json; charset=utf-8', '/partage.png': 'image/png', '/polices/barlow-400.woff2': 'font/woff2' };
  for (const [c, t] of Object.entries(types)) {
    const r = await worker.fetch(req(c), env);
    assert.equal(r.status, 200, c);
    assert.equal(r.headers.get('Content-Type'), t, c);
  }
  assert.ok(vus.includes('https://lucas987987.github.io/Tennis-edge/algo/polices/barlow-400.woff2'));
  assert.match((await worker.fetch(req('/polices/barlow-400.woff2'), env)).headers.get('Cache-Control'), /max-age=604800/);
  for (const c of ['/polices/a%2Fb.woff2', '/polices/x.ttf', '/polices/', '/algo/site.json']) assert.equal((await worker.fetch(req(c), env)).status, 404, c);
});

test('CSP : plus aucune police chez Google', async () => {
  globalThis.fetch = async () => new Response('<!doctype html>ok', { status: 200 });
  const csp = (await worker.fetch(req('/'), env)).headers.get('Content-Security-Policy');
  assert.ok(!csp.includes('googleapis') && !csp.includes('gstatic'));
  assert.match(csp, /font-src 'self'/);
});

test('modèles 3D : la version demandée par la page sert de clé de cache', async () => {
  const vus = [];
  globalThis.fetch = async (u) => { vus.push(String(u)); return new Response(new Uint8Array(200000), { status: 200, headers: { 'content-length': '200000', 'content-type': 'application/octet-stream' } }); };
  await worker.fetch(req('/modeles/joueurs3d.bin?v=326'), {});
  await worker.fetch(req('/modeles/joueurs3d.bin?v=abc'), {});
  assert.ok(vus[0].endsWith('joueurs3d.bin?v=326'));
  assert.ok(vus[1].endsWith('joueurs3d.bin?v=283'));
});

// 22/11/2026 (paquet 334) — site servi par R2 d'abord ; Lab et tableau privés, seulement sur workers.dev
const R2 = { 'site/algo/index.html': '<!doctype html>depuis-r2', 'prive/site/Tennis_Edge_Lab/index.html': '<!doctype html>lab-prive',
  'prive/site/Tennis_Edge_Lab/live/data.json': '{"clv":1}', 'prive/site/index.html': '<!doctype html>tableau',
  'site/algo/modeles/joueurs3d.bin': 'x'.repeat(200000) };
const envR2 = { CLE_PRIVEE: CLE, COFFRE: { get: async (k) => (k in R2 ? { body: R2[k], size: R2[k].length } : null) } };
const surMarque = (chemin, h = {}, method = 'GET', body) => new Request('https://gamesetalgo.com' + chemin, { method, headers: h, body });
const surDev = (chemin, h = {}, method = 'GET', body) => new Request('https://algo.tennis-edge.workers.dev' + chemin, { method, headers: h, body });

test('334 : la page publique vient de R2, GitHub Pages seulement en secours', async () => {
  let appels = 0;
  globalThis.fetch = async () => { appels++; return new Response('<!doctype html>pages', { status: 200 }); };
  const r = await worker.fetch(surMarque('/'), envR2);
  assert.equal(await r.text(), '<!doctype html>depuis-r2');
  assert.equal(appels, 0);
  assert.match(r.headers.get('Content-Security-Policy'), /default-src 'self'/);
  const s = await worker.fetch(surMarque('/methode.html'), envR2);
  assert.equal(await s.text(), '<!doctype html>pages');
  assert.equal(appels, 1);
  const m = await worker.fetch(surMarque('/modeles/joueurs3d.bin?v=326'), envR2);
  assert.equal(m.status, 200);
  assert.equal(appels, 1, 'modèle 3D lu dans R2');
});

test('334 : Lab et tableau introuvables sur gamesetalgo.com, même avec la clé', async () => {
  globalThis.fetch = async () => new Response('absent', { status: 404 });
  for (const c of ['/lab/', '/lab/index.html', '/tableau/', '/connexion']) {
    const r = await worker.fetch(surMarque(c, { 'X-Cle': CLE }), envR2);
    assert.equal(r.status, 404, c);
    assert.ok(!(await r.text()).includes('lab-prive'));
  }
});

test('334 : sans connexion, le Lab renvoie vers /connexion et ne livre rien', async () => {
  const r = await worker.fetch(surDev('/lab/', { Accept: 'text/html' }), envR2);
  assert.equal(r.status, 303);
  assert.equal(r.headers.get('Location'), '/connexion?suite=%2Flab%2F');
  const j = await worker.fetch(surDev('/lab/live/data.json'), envR2);
  assert.equal(j.status, 401);
  assert.ok(!(await j.text()).includes('clv'));
  const faux = await worker.fetch(surDev('/lab/', { Cookie: 'te_acces=faux' }), envR2);
  assert.equal(faux.status, 401);
});

test('334 : connexion avec la clé → cookie de session, puis Lab et tableau servis, jamais en cache', async () => {
  const mauvais = await worker.fetch(surDev('/connexion', { 'Content-Type': 'application/x-www-form-urlencoded' }, 'POST', 'cle=mauvaise&suite=%2Flab%2F'), envR2);
  assert.equal(mauvais.status, 401);
  assert.equal(mauvais.headers.get('Set-Cookie'), null);
  const ok = await worker.fetch(surDev('/connexion', { 'Content-Type': 'application/x-www-form-urlencoded' }, 'POST', `cle=${CLE}&suite=%2Flab%2F`), envR2);
  assert.equal(ok.status, 303);
  assert.equal(ok.headers.get('Location'), '/lab/');
  const cookie = ok.headers.get('Set-Cookie');
  assert.match(cookie, /^te_acces=[A-Za-z0-9_-]{20,}; Path=\/; HttpOnly; Secure; SameSite=Lax/);
  assert.ok(!cookie.includes(CLE), 'la clé elle-même ne part jamais dans le cookie');
  const c = { Cookie: cookie.split(';')[0] };
  const lab = await worker.fetch(surDev('/lab/', c), envR2);
  assert.equal(await lab.text(), '<!doctype html>lab-prive');
  assert.equal(lab.headers.get('Cache-Control'), 'private, no-store');
  assert.equal(lab.headers.get('X-Robots-Tag'), 'noindex, nofollow');
  const d = await worker.fetch(surDev('/lab/live/data.json', c), envR2);
  assert.equal(d.headers.get('Content-Type'), 'application/json; charset=utf-8');
  assert.equal(await (await worker.fetch(surDev('/tableau/', c), envR2)).text(), '<!doctype html>tableau');
  const autre = await worker.fetch(surDev('/connexion', { 'Content-Type': 'application/x-www-form-urlencoded' }, 'POST', `cle=${CLE}&suite=https%3A%2F%2Fexemple.com`), envR2);
  assert.equal(autre.headers.get('Location'), '/lab/', 'jamais de redirection vers un autre site');
  const sortie = await worker.fetch(surDev('/deconnexion', c), envR2);
  assert.match(sortie.headers.get('Set-Cookie'), /Max-Age=0/);
});

test('334 : pas de sortie du dossier privé', async () => {
  for (const c of ['/lab/%2e%2e/x', '/lab/a/%2E%2E/%2E%2E/prive/h19_signal_log.jsonl']) {
    const r = await worker.fetch(surDev(c, { 'X-Cle': CLE }), envR2);
    assert.ok([404, 400].includes(r.status), c + ' ' + r.status);
  }
});

// 23/11/2026 (paquet 388) — résultats dès la fin du match
import { suivreTermines, finDeMatch } from './worker.js';
test('388 : un match qui quitte le direct est vérifié une fois ; fini → score final et vainqueur gardés', async () => {
  const fini = { ...EV, status: { type: 'finished', description: 'Ended' }, winnerCode: 1,
    homeScore: { current: 2, period1: 6, period2: 6 }, awayScore: { current: 0, period1: 4, period2: 3 } };
  const demandes = [];
  const avant = { matchs: compacterLive([EV, { ...EV, id: 11 }]) };
  const apres = { matchs: compacterLive([{ ...EV, id: 11 }]) };
  const d = await suivreTermines({}, avant, apres, async (id) => { demandes.push(id); return fini; });
  assert.deepEqual(demandes, [7]);
  assert.equal(d.termines.length, 1);
  assert.equal(d.termines[0].gagnant, 'home');
  assert.deepEqual(d.termines[0].score_home.sets, [6, 6]);
  // au rafraîchissement suivant : plus de requête pour ce match
  const d2 = await suivreTermines({}, { ...apres, ...d }, apres, async (id) => { demandes.push(id); return fini; });
  assert.deepEqual(demandes, [7]);
  assert.equal(d2.termines.length, 1);
  // pas encore « finished » (coupure du flux, match toujours en cours) : réessayé, 3 fois au plus
  let n = 0;
  let e = { termines: [], a_verifier: [] };
  for (let i = 0; i < 5; i++) e = await suivreTermines({}, i === 0 ? avant : { ...apres, ...e }, apres, async () => { n++; return { ...EV, status: { type: 'inprogress' } }; });
  assert.equal(n, 3);
  assert.equal(finDeMatch({ ...EV, status: { type: 'inprogress' } }), null);
});

test('388 : /live renvoie les matchs terminés (et les garde si TennisApi tombe)', async () => {
  const stock = {};
  const envL = { RAPIDAPI_KEY: 'k', COFFRE: { get: async k => (k in stock ? { text: async () => stock[k] } : null), put: async (k, v) => { stock[k] = v; } } };
  let etape = 0;
  globalThis.fetch = async (u) => {
    if (String(u).endsWith('/events/live')) return new Response(JSON.stringify({ events: etape === 0 ? [EV] : [] }), { status: 200 });
    if (String(u).endsWith('/event/7')) return new Response(JSON.stringify({ event: { ...EV, status: { type: 'finished' }, winnerCode: 2 } }), { status: 200 });
    return new Response('x', { status: 404 });
  };
  const { viderLiveMemoire } = await import('./worker.js');
  viderLiveMemoire();
  await worker.fetch(req('/live'), envL);
  etape = 1;
  viderLiveMemoire();
  stock['live/en_cours.json'] = JSON.stringify({ ...JSON.parse(stock['live/en_cours.json']), maj: 0 });
  const o = await (await worker.fetch(req('/live'), envL)).json();
  assert.equal(o.matchs.length, 0);
  assert.equal(o.termines, undefined);                         // le direct ne transporte pas la liste
  const t = await (await worker.fetch(req('/live/termines'), envL)).json();
  assert.equal(t.termines.length, 1);
  assert.equal(t.termines[0].gagnant, 'away');
  // TennisApi en panne : les terminés restent
  viderLiveMemoire();
  stock['live/en_cours.json'] = JSON.stringify({ ...JSON.parse(stock['live/en_cours.json']), maj: 0 });
  globalThis.fetch = async () => { throw new Error('panne'); };
  const t2 = await (await worker.fetch(req('/live/termines'), envL)).json();
  assert.equal(t2.termines.length, 1);
});

// 23/11/2026 (paquet 391) — appli installable et fichiers à empreinte
test('391 : fichiers à empreinte gardés un an, service worker jamais en cache, manifeste', async () => {
  const stock = { 'site/algo/app-0123456789ab.js': 'var x=1;', 'site/algo/sw.js': '//sw', 'site/algo/manifest.webmanifest': '{}' };
  const envP = { COFFRE: { get: async (k) => (k in stock ? { body: stock[k], size: stock[k].length, text: async () => stock[k] } : null) } };
  let r = await worker.fetch(req('/app-0123456789ab.js'), envP);
  assert.equal(r.status, 200);
  assert.match(r.headers.get('Cache-Control'), /max-age=31536000, immutable/);
  assert.match(r.headers.get('Content-Type'), /javascript/);
  r = await worker.fetch(req('/sw.js'), envP);
  assert.equal(r.headers.get('Cache-Control'), 'no-cache');
  r = await worker.fetch(new Request('https://gamesetalgo.com/manifest.webmanifest'), envP);   // 415 : seulement sur le site
  assert.match(r.headers.get('Content-Type'), /manifest\+json/);
  assert.equal((await worker.fetch(req('/app-zz.js'), envP)).status, 404);
  assert.equal((await worker.fetch(req('/app-0123456789ab.js.map'), envP)).status, 404);
});

// 24/11/2026 (paquet 411) — feuille d'un match terminé : définitive, gardée 24 h (une seule requête TennisApi)
test('411 : stats d’un match terminé marquées final et gardées 24 h ; match en cours : 60 s', async () => {
  const { ttlDetail, STATS_FINAL_TTL_MS, STATS_TTL_MS } = await import('./worker.js');
  assert.equal(ttlDetail('stats', { final: true }), STATS_FINAL_TTL_MS);
  assert.equal(ttlDetail('stats', { final: false }), STATS_TTL_MS);
  assert.equal(ttlDetail('points', null), 30000);
  let appels = 0; const stock = { 'live/en_cours.json': JSON.stringify({ maj: Date.now(), termines: [{ id: 987654, fin: Date.now() }] }) };
  const envF = { RAPIDAPI_KEY: 'k', LIVE_STATS_PLAFOND: '100000', COFFRE: { get: async k => (k in stock ? { text: async () => stock[k] } : null), put: async (k, v) => { stock[k] = v; } } };
  globalThis.fetch = async () => { appels++; return new Response(JSON.stringify(DOC_STATS), { status: 200 }); };
  const a = await (await worker.fetch(req('/live/stats?id=987654'), envF)).json();
  assert.equal(a.final, true);
  assert.equal(a.stats.aces[0], 3);
  const b = await (await worker.fetch(req('/live/stats?id=987655'), envF)).json();   // pas dans les terminés
  assert.equal(b.final, undefined);
  assert.equal(appels, 2);
  await worker.fetch(req('/live/stats?id=987654'), envF);
  assert.equal(appels, 2);                                                            // gardée
});

// 24/11/2026 (paquet 415) — l'appli ne s'installe que depuis gamesetalgo.com
test('415 : pas de manifeste hors de gamesetalgo.com', async () => {
  const r = await worker.fetch(new Request('https://algo.tennis-edge.workers.dev/manifest.webmanifest'), { CLE_PRIVEE: CLE });
  assert.equal(r.status, 404);
  const r2 = await worker.fetch(new Request('https://gamesetalgo.com/manifest.webmanifest'), { CLE_PRIVEE: CLE, COFFRE: { get: async () => null } });
  assert.notEqual(r2.status, 405);
});

// 24/11/2026 (paquet 417) — référencement
test('417 : robots.txt, sitemap.xml, www → gamesetalgo.com, adresse technique jamais indexée', async () => {
  const envS = { CLE_PRIVEE: CLE, COFFRE: { get: async () => null } };
  let r = await worker.fetch(new Request('https://gamesetalgo.com/robots.txt'), envS);
  let t = await r.text();
  assert.match(t, /Allow: \//); assert.match(t, /Disallow: \/compte\//); assert.match(t, /Sitemap: https:\/\/gamesetalgo\.com\/sitemap\.xml/);
  // 1069 : un bloc par robot des IA, chacun avec les mêmes règles que « * » (un robot qui a son bloc ignore « * »)
  for (const b of t.split(/\n\s*\n/).filter(b => /^User-agent:/m.test(b)))
    for (const l of ['Allow: /', 'Disallow: /compte/', 'Disallow: /live', 'Disallow: /admin']) assert.ok(b.split('\n').includes(l), b + ' · ' + l);
  assert.match(t, /^User-agent: GPTBot$/m); assert.match(t, /^# .*https:\/\/gamesetalgo\.com\/llms\.txt$/m);
  r = await worker.fetch(new Request('https://algo.tennis-edge.workers.dev/robots.txt'), envS);
  assert.equal(await r.text(), 'User-agent: *\nDisallow: /\n');
  r = await worker.fetch(new Request('https://gamesetalgo.com/sitemap.xml'), envS);
  t = await r.text();
  assert.match(r.headers.get('Content-Type'), /xml/);
  for (const p of ['/', '/methode.html', '/apropos.html']) assert.ok(t.includes(`<loc>https://gamesetalgo.com${p}</loc>`), p);
  r = await worker.fetch(new Request('https://www.gamesetalgo.com/methode.html?lang=en'), envS);
  assert.equal(r.status, 301);
  assert.equal(r.headers.get('Location'), 'https://gamesetalgo.com/methode.html?lang=en');
  globalThis.fetch = async () => new Response('<html></html>', { status: 200 });
  r = await worker.fetch(new Request('https://algo.tennis-edge.workers.dev/'), envS);
  assert.equal(r.headers.get('X-Robots-Tag'), 'noindex, nofollow');
  r = await worker.fetch(new Request('https://gamesetalgo.com/'), envS);
  assert.equal(r.headers.get('X-Robots-Tag'), null);
});

test('418 : pages des matchs et des joueurs servies depuis R2, plan du site publié', async () => {
  const stock = { 'site/algo/match/2026-11-20_aa_bb.html': '<h1>match</h1>', 'site/algo/joueur/aaa-bbb.html': '<h1>joueur</h1>',
    'site/algo/matchs.html': '<h1>matchs</h1>', 'site/algo/sitemap.xml': '<urlset>complet</urlset>' };
  const envS = { CLE_PRIVEE: CLE, COFFRE: { get: async (k) => (k in stock ? { body: stock[k], size: stock[k].length, text: async () => stock[k] } : null) } };
  for (const [u, t] of [['/match/2026-11-20_aa_bb', 'match'], ['/joueur/aaa-bbb', 'joueur'], ['/matchs', 'matchs']]) {
    const r = await worker.fetch(new Request('https://gamesetalgo.com' + u), envS);
    assert.equal(r.status, 200, u);
    assert.match(r.headers.get('Content-Type'), /text\/html/);
    assert.match(await r.text(), new RegExp(t));
  }
  globalThis.fetch = async () => new Response('x', { status: 404 });
  assert.equal((await worker.fetch(new Request('https://gamesetalgo.com/match/../secret'), envS)).status, 404);
  const s = await worker.fetch(new Request('https://gamesetalgo.com/sitemap.xml'), envS);
  assert.equal(await s.text(), '<urlset>complet</urlset>');
});

test('419 : tournois, bilans de la semaine et pages anglaises servis depuis R2', async () => {
  const stock = { 'site/algo/tournoi/atp-basel-2026.html': '<h1>tournoi</h1>', 'site/algo/bilan/2026-s47.html': '<h1>bilan</h1>',
    'site/algo/en/match/2026-11-20_aa_bb.html': '<h1>enmatch</h1>', 'site/algo/en/tournois.html': '<h1>entournois</h1>',
    'site/algo/bilans.html': '<h1>bilans</h1>' };
  const envS = { CLE_PRIVEE: CLE, COFFRE: { get: async (k) => (k in stock ? { body: stock[k], size: stock[k].length, text: async () => stock[k] } : null) } };
  for (const [u, t] of [['/tournoi/atp-basel-2026', 'tournoi'], ['/bilan/2026-s47', 'bilan'], ['/en/match/2026-11-20_aa_bb', 'enmatch'],
    ['/en/tournois', 'entournois'], ['/bilans', 'bilans']]) {
    const r = await worker.fetch(new Request('https://gamesetalgo.com' + u), envS);
    assert.equal(r.status, 200, u);
    assert.match(await r.text(), new RegExp(t));
  }
  globalThis.fetch = async () => new Response('x', { status: 404 });
  for (const u of ['/bilan/2026-47', '/en/../secret', '/tournoi/ABC'])
    assert.equal((await worker.fetch(new Request('https://gamesetalgo.com' + u), envS)).status, 404, u);
});

// 25/11/2026 (paquet 427) — un match interrompu (pluie) reste dans le direct avec son score jusqu'à la reprise ou la fin
import { interrompuDe, VERIF_INTERROMPU_MS } from './worker.js';
test('427 : interrompu gardé avec son score, revérifié toutes les 10 min, puis terminé', async () => {
  const pluie = { ...EV, status: { type: 'interrupted', description: 'Interrupted' },
    homeScore: { current: 1, period1: 6, period2: 5 }, awayScore: { current: 0, period1: 3, period2: 4 } };
  assert.equal(interrompuDe({ ...EV, status: { type: 'inprogress' } }), null);
  const avant = { matchs: compacterLive([EV]) }, apres = { matchs: [] };
  let n = 0;
  const d = await suivreTermines({}, avant, apres, async () => { n++; return pluie; });
  assert.equal(n, 1);
  assert.equal(d.interrompus.length, 1);
  assert.equal(d.interrompus[0].interrompu, true);
  assert.deepEqual(d.interrompus[0].score_home.sets, [6, 5]);
  assert.equal(d.interrompus[0].statut.type, 'interrupted');
  // tout de suite après : pas de nouvelle requête, toujours gardé
  const d2 = await suivreTermines({}, { ...apres, ...d }, apres, async () => { n++; return pluie; });
  assert.equal(n, 1);
  assert.equal(d2.interrompus.length, 1);
  // 10 minutes plus tard : revérifié ; fini → passe dans les terminés
  d2.interrompus[0].verifie -= VERIF_INTERROMPU_MS;
  const fin = { ...pluie, status: { type: 'finished' }, winnerCode: 1 };
  const d3 = await suivreTermines({}, { ...apres, ...d2 }, apres, async () => { n++; return fin; });
  assert.equal(n, 2);
  assert.equal(d3.interrompus.length, 0);
  assert.equal(d3.termines.length, 1);
  // de retour dans le flux (reprise) : plus dans les interrompus
  const d4 = await suivreTermines({}, { ...apres, ...d }, { matchs: compacterLive([EV]) }, async () => { n++; return pluie; });
  assert.equal(d4.interrompus.length, 0);
});

test('427 : /live renvoie les interrompus avec les matchs en cours', async () => {
  const { viderLiveMemoire } = await import('./worker.js');
  const stock = {};
  const envL = { RAPIDAPI_KEY: 'k', COFFRE: { get: async k => (k in stock ? { text: async () => stock[k] } : null), put: async (k, v) => { stock[k] = v; } } };
  const pluie = { ...EV, status: { type: 'interrupted', description: 'Interrupted' } };
  let etape = 0;
  globalThis.fetch = async (u) => {
    if (String(u).endsWith('/events/live')) return new Response(JSON.stringify({ events: etape === 0 ? [EV] : [] }), { status: 200 });
    if (String(u).endsWith('/event/7')) return new Response(JSON.stringify({ event: pluie }), { status: 200 });
    return new Response('x', { status: 404 });
  };
  viderLiveMemoire();
  await worker.fetch(new Request('https://gamesetalgo.com/live'), envL);
  etape = 1; viderLiveMemoire(); delete stock['live/en_cours.json'] ;
  stock['live/en_cours.json'] = JSON.stringify({ ok: true, maj: 0, matchs: compacterLive([EV]), termines: [], a_verifier: [] });
  const o = await (await worker.fetch(new Request('https://gamesetalgo.com/live'), envL)).json();
  assert.equal(o.matchs.length, 1);
  assert.equal(o.matchs[0].interrompu, true);
  assert.equal(o.interrompus, undefined);
});

// 25/11/2026 (paquet 431) — une page ouverte sur workers.dev part vers gamesetalgo.com
import { versSiteOfficiel } from './worker.js';
test('431 : pages de workers.dev redirigées vers gamesetalgo.com, rien d’autre', async () => {
  const nav = (u, accept = 'text/html,application/xhtml+xml') => new Request(u, { headers: { Accept: accept } });
  const r = await worker.fetch(nav('https://algo.tennis-edge.workers.dev/matchs?x=1'), {});
  assert.equal(r.status, 302);
  assert.equal(r.headers.get('Location'), 'https://gamesetalgo.com/matchs?x=1');
  for (const u of ['https://algo.tennis-edge.workers.dev/?video=1', 'https://algo.tennis-edge.workers.dev/lab/',
    'https://algo.tennis-edge.workers.dev/connexion', 'https://algo.tennis-edge.workers.dev/compte/admin'])
    assert.equal(versSiteOfficiel(nav(u), new URL(u)), false, u);
  const j = 'https://algo.tennis-edge.workers.dev/donnees.json';
  assert.equal(versSiteOfficiel(nav(j, '*/*'), new URL(j)), false);
  const s = 'https://algo.tennis-edge.workers.dev/sons/frappes.mp3';
  assert.equal(versSiteOfficiel(nav(s), new URL(s)), false);
  assert.equal(versSiteOfficiel(nav('https://algo.tennis-edge.workers.dev/'), new URL('https://algo.tennis-edge.workers.dev/')), true);
});

// 25/11/2026 (paquet 432) — l'administrateur (clé privée) reste sur workers.dev : boutons vidéo et X accessibles
import { redirigerVersOfficiel } from './worker.js';
test('432 : avec la clé privée, pas de redirection ; sans, redirection', async () => {
  const u = 'https://algo.tennis-edge.workers.dev/';
  const nav = (h = {}) => new Request(u, { headers: { Accept: 'text/html', ...h } });
  assert.equal(await redirigerVersOfficiel(nav(), new URL(u), { CLE_PRIVEE: CLE }), true);
  assert.equal(await redirigerVersOfficiel(nav({ 'X-Cle': CLE }), new URL(u), { CLE_PRIVEE: CLE }), false);
  const r = await worker.fetch(nav({ 'X-Cle': CLE }), { CLE_PRIVEE: CLE, COFFRE: { get: async () => null } });
  assert.notEqual(r.status, 302);
  const c = await worker.fetch(new Request('https://algo.tennis-edge.workers.dev/connexion?suite=/'), { CLE_PRIVEE: CLE });
  assert.match(await c.text(), /name="suite" value="\/"/);
});

// 25/11/2026 (paquet 433) — direct en continu : l'objet DirectLive pousse le direct aux téléphones connectés
import { DirectLive, prochainTour, FLUX_PAS_MIN_MS, FLUX_PAS_MAX_MS, viderLiveMemoire as viderLive433 } from './worker.js';
test('433 : réveil juste après la fin de fraîcheur, borné entre 1 s et 60 s', () => {
  const t = 1_000_000;
  assert.equal(prochainTour({ maj: t, ttl: 3000 }, t), t + 3150);
  assert.equal(prochainTour({ maj: t - 10000, ttl: 3000 }, t), t + FLUX_PAS_MIN_MS);
  assert.equal(prochainTour({ maj: t, ttl: 600000 }, t), t + FLUX_PAS_MAX_MS);
  assert.ok(prochainTour(null, t) > t);
});
test('433 : connexion → direct envoyé tout de suite ; envoi seulement quand les matchs changent ; arrêt sans téléphone', async () => {
  viderLive433();
  let doc = { ok: true, maj: Date.now(), ttl: 3000, matchs: [{ id: 1, home: 'A', away: 'B', score_home: { sets: [3] } }], termines: [] };
  const envD = { COFFRE: { get: async () => ({ text: async () => JSON.stringify(doc) }), put: async () => {} } };
  const socks = [];
  const ctx = { getWebSockets: () => socks, acceptWebSocket: s => socks.push(s), setWebSocketAutoResponse() {},
    storage: { a: null, async getAlarm() { return this.a; }, async setAlarm(x) { this.a = x; } } };
  const recu = [];
  const sock = { send: m => recu.push(JSON.parse(m)), close() {} };
  const R0 = globalThis.Response;
  globalThis.WebSocketPair = function () { return { 0: { client: true }, 1: sock }; };
  globalThis.Response = class extends R0 { constructor(b, i = {}) { if (i.status === 101) { super(null, { status: 200 }); this.ouverte = true; this.webSocket = i.webSocket; } else super(b, i); } };
  try {
    const d = new DirectLive(ctx, envD);
    assert.equal((await d.fetch(new Request('https://x/live/flux'))).status, 426);           // pas un WebSocket
    const r = await d.fetch(new Request('https://x/live/flux', { headers: { Upgrade: 'websocket' } }));
    assert.ok(r.ouverte && r.webSocket.client);
    assert.equal(recu.length, 1); assert.equal(recu[0].matchs[0].id, 1);
    assert.ok(!JSON.stringify(recu[0]).includes('RAPIDAPI'));
    assert.ok(ctx.storage.a > 0);
    await d.alarm(); assert.equal(recu.length, 2);                                            // premier tour : envoi
    viderLive433(); doc = { ...doc, maj: Date.now() + 1 };                                    // même score, autre heure
    await d.alarm(); assert.equal(recu.length, 2);                                            // rien de nouveau : rien n'est envoyé
    viderLive433(); doc = { ...doc, maj: Date.now() + 2, matchs: [{ id: 1, home: 'A', away: 'B', score_home: { sets: [4] } }] };
    await d.alarm(); assert.equal(recu.length, 3); assert.deepEqual(recu[2].matchs[0].score_home.sets, [4]);
    socks.length = 0; ctx.storage.a = null;
    await d.alarm(); assert.equal(ctx.storage.a, null);                                       // personne : plus de réveil
  } finally { globalThis.Response = R0; delete globalThis.WebSocketPair; viderLive433(); }
});
test('433 : /live/flux passe par l’objet ; sans objet configuré, 503 (la page garde la redemande classique)', async () => {
  const r = await worker.fetch(new Request('https://gamesetalgo.com/live/flux', { headers: { Upgrade: 'websocket' } }), {});
  assert.equal(r.status, 503);
  let nom = null;
  const DIRECT = { idFromName: n => (nom = n), get: () => ({ fetch: async () => new Response('ok-objet') }) };
  const r2 = await worker.fetch(new Request('https://gamesetalgo.com/live/flux', { headers: { Upgrade: 'websocket' } }), { DIRECT });
  assert.equal(await r2.text(), 'ok-objet'); assert.equal(nom, 'direct');
});
test('433 : la page ouvre le direct poussé et ne redemande /live que s’il ne marche pas', () => {
  const page = fs.readFileSync(new URL('../../algo/index.html', import.meta.url), 'utf-8');
  assert.match(page, /new WebSocket\('wss:\/\/' \+ location\.host \+ '\/live\/flux'\)/);
  assert.match(page, /if \(fluxActif\(\)\) return;/);
  assert.match(page, /if \(document\.hidden\) fermerFlux\(\); else \{ ouvrirFlux\(\);/);
  assert.match(page, /ws\.send\('ping'\)/);
});

// 25/11/2026 (paquet 434) — mesure privée de ce que le site reçoit de TennisApi (requêtes, octets par jour)
import { cumulerConso, tailleOctets, CONSO_R2 } from './worker.js';
import { consoTennisApi } from './ventes.js';
test('434 : cumul par jour, remis à zéro le lendemain ; octets en UTF-8', () => {
  assert.equal(tailleOctets('é'), 2);
  const a = cumulerConso(null, 1, 100, '2026-11-25');
  assert.deepEqual(cumulerConso(a, 2, 50, '2026-11-25'), { jour: '2026-11-25', requetes: 3, octets: 150 });
  assert.deepEqual(cumulerConso(a, 1, 10, '2026-11-26'), { jour: '2026-11-26', requetes: 1, octets: 10 });
});
test('434 : /live mesure sans rien montrer ; la carte admin lit direct et fiches', async () => {
  viderLive433();
  const stock = { 'live/compteur/2026-11-24.json': JSON.stringify({ n: 7, o: 7000 }),
    [CONSO_R2]: JSON.stringify({ direct: [{ jour: '2026-11-24', requetes: 100, octets: 5e6 }] }) };
  const envL = { RAPIDAPI_KEY: 'k', COFFRE: { get: async k => (k in stock ? { text: async () => stock[k] } : null),
    put: async (k, v) => { stock[k] = v; }, list: async ({ prefix }) => ({ objects: Object.keys(stock).filter(k => k.startsWith(prefix)).sort().map(key => ({ key })) }) } };
  const corps = JSON.stringify({ events: [EV] });
  globalThis.fetch = async () => new Response(corps, { status: 200 });
  const t = await (await worker.fetch(req('/live'), envL)).text();
  assert.ok(!t.includes('conso') && !t.includes('octets'));
  const doc = JSON.parse(stock['live/en_cours.json']);
  assert.equal(doc.conso.requetes, 1); assert.equal(doc.conso.octets, tailleOctets(corps));
  const J = await consoTennisApi(envL);
  const hier = J.find(j => j.jour === '2026-11-24');
  assert.equal(hier.direct_req, 100); assert.equal(hier.fiches_req, 7); assert.equal(hier.fiches_octets, 7000);
  assert.ok(J.find(j => j.jour === doc.conso.jour).direct_octets > 0);
  viderLive433();
});
test('434 : au changement de jour, la veille est archivée (60 jours gardés)', async () => {
  viderLive433();
  const stock = { 'live/en_cours.json': JSON.stringify({ ok: true, maj: 1, ttl: 3000, matchs: [], termines: [], conso: { jour: '2000-01-01', requetes: 9, octets: 900 } }) };
  const envL = { RAPIDAPI_KEY: 'k', COFFRE: { get: async k => (k in stock ? { text: async () => stock[k] } : null), put: async (k, v) => { stock[k] = v; } } };
  globalThis.fetch = async () => new Response(JSON.stringify({ events: [] }), { status: 200 });
  await worker.fetch(req('/live'), envL);
  assert.deepEqual(JSON.parse(stock[CONSO_R2]).direct, [{ jour: '2000-01-01', requetes: 9, octets: 900 }]);
  assert.equal(JSON.parse(stock['live/en_cours.json']).conso.requetes, 1);
  viderLive433();
});

// 25/11/2026 (paquet 435) — sauvegarde quotidienne des comptes, codes et factures (14 jours gardés)
import { sauvegarderComptes, JOURS_SAUVES } from './ventes.js';
test('435 : comptes, codes et factures copiés chaque jour ; au-delà de 14 jours, les plus anciens partent', async () => {
  const s = { 'comptes/u/a.json': '{"email":"a"}', 'comptes/codes/x.json': '{"c":1}', 'factures/F1.json': '{"n":1}', 'live/en_cours.json': '{}' };
  for (let i = 1; i <= JOURS_SAUVES; i++) s[`sauvegardes/comptes/2026-10-${String(i).padStart(2, '0')}/comptes/u/a.json`] = 'vieux';
  const C = { get: async k => (k in s ? { text: async () => s[k] } : null), put: async (k, v) => { s[k] = v; }, delete: async k => { delete s[k]; },
    list: async ({ prefix, cursor }) => { const t = Object.keys(s).filter(k => k.startsWith(prefix)).sort(); const d = cursor ? +cursor : 0;
      return { objects: t.slice(d, d + 2).map(key => ({ key })), truncated: d + 2 < t.length, cursor: String(d + 2) }; } };
  assert.equal(await sauvegarderComptes({ COFFRE: C }, '2026-11-25'), 3);
  assert.equal(s['sauvegardes/comptes/2026-11-25/comptes/u/a.json'], '{"email":"a"}');
  assert.equal(s['sauvegardes/comptes/2026-11-25/factures/F1.json'], '{"n":1}');
  assert.ok(!('sauvegardes/comptes/2026-11-25/live/en_cours.json' in s));
  assert.ok(!('sauvegardes/comptes/2026-10-01/comptes/u/a.json' in s));           // le plus ancien est parti
  assert.ok('sauvegardes/comptes/2026-10-02/comptes/u/a.json' in s);
  assert.equal(s['comptes/u/a.json'], '{"email":"a"}');                            // l'original n'a pas bougé
});

// 25/11/2026 (paquet 436) — /compte/admin sans clé → connexion qui ramène à l'administration (et non au Lab)
test('436 : /compte/admin → connexion ?suite=/compte/admin ; la connexion y renvoie', async () => {
  const r = await worker.fetch(new Request('https://algo.tennis-edge.workers.dev/compte/admin'), { CLE_PRIVEE: CLE });
  assert.equal(r.status, 303); assert.equal(r.headers.get('Location'), '/connexion?suite=%2Fcompte%2Fadmin');
  const c = await worker.fetch(new Request('https://algo.tennis-edge.workers.dev/connexion?suite=/compte/admin'), { CLE_PRIVEE: CLE });
  assert.match(await c.text(), /name="suite" value="\/compte\/admin"/);
  const g = await worker.fetch(new Request('https://gamesetalgo.com/compte/admin'), { CLE_PRIVEE: CLE });
  assert.equal(g.status, 404);
});

// 25/11/2026 (paquet 444) — clé IndexNow servie par le site
import { INDEXNOW_CLE } from './worker.js';
test('444 : /<clé>.txt renvoie la clé IndexNow', async () => {
  const r = await worker.fetch(new Request(`https://gamesetalgo.com/${INDEXNOW_CLE}.txt`), {});
  assert.equal(r.status, 200); assert.equal(await r.text(), INDEXNOW_CLE);
  assert.match(INDEXNOW_CLE, /^[0-9a-f]{32}$/);
});

test('537 : image de partage d’un match servie depuis R2 (cache court) ; absente → image générique', async () => {
  const stock = { 'site/algo/partage/match/2026-11-28_aa_bb.png': 'PNGMATCH', 'site/algo/en/partage/tt/123.png': 'PNGTT',
    'site/algo/partage.png': 'PNGGENERIQUE' };
  const envS = { CLE_PRIVEE: CLE, COFFRE: { get: async (k) => (k in stock ? { body: stock[k], size: stock[k].length, text: async () => stock[k] } : null) } };
  globalThis.fetch = async () => new Response('x', { status: 404 });
  let r = await worker.fetch(new Request('https://gamesetalgo.com/partage/match/2026-11-28_aa_bb.png'), envS);
  assert.equal(r.status, 200); assert.equal(await r.text(), 'PNGMATCH');
  assert.equal(r.headers.get('Content-Type'), 'image/png'); assert.equal(r.headers.get('Cache-Control'), 'public, max-age=3600');
  r = await worker.fetch(new Request('https://gamesetalgo.com/en/partage/tt/123.png'), envS);
  assert.equal(await r.text(), 'PNGTT');
  r = await worker.fetch(new Request('https://gamesetalgo.com/partage/match/2020-01-01_vieux_match.png'), envS);
  assert.equal(r.status, 200); assert.equal(await r.text(), 'PNGGENERIQUE');
  for (const u of ['/partage/match/../secret.png', '/partage/autre/x.png', '/partage/match/X.png'])
    assert.equal((await worker.fetch(new Request('https://gamesetalgo.com' + u), envS)).status, 404, u);
});

test('540 : page Grand Chelem servie depuis R2 (fr et en)', async () => {
  const stock = { 'site/algo/grand-chelem/open-australie-2027.html': '<h1>ao</h1>', 'site/algo/en/grand-chelem/open-australie-2027.html': '<h1>aoen</h1>' };
  const envS = { CLE_PRIVEE: CLE, COFFRE: { get: async (k) => (k in stock ? { body: stock[k], size: stock[k].length, text: async () => stock[k] } : null) } };
  for (const [u, t] of [['/grand-chelem/open-australie-2027', 'ao'], ['/en/grand-chelem/open-australie-2027', 'aoen']]) {
    const r = await worker.fetch(new Request('https://gamesetalgo.com' + u), envS);
    assert.equal(r.status, 200, u); assert.match(await r.text(), new RegExp(t));
  }
  globalThis.fetch = async () => new Response('x', { status: 404 });
  assert.equal((await worker.fetch(new Request('https://gamesetalgo.com/grand-chelem/../x'), envS)).status, 404);
});

test('761 : basket lancé — sans accès Plus, la version libre ; avec accès, le fichier complet', async () => {
  const R2 = { 'site/algo/basket_libre.json': '{"acces":"libre"}', 'site/algo/basket.json': '{"complet":1}' };
  const e = { ...env, COFFRE: { get: async (k) => (k in R2 ? { body: R2[k] } : (k in coffre ? { body: coffre[k] } : null)) } };
  const libre = await worker.fetch(req('/basket.json'), e);
  assert.equal(libre.status, 200);
  assert.equal(libre.headers.get('X-Acces'), 'libre');
  assert.equal(await libre.text(), '{"acces":"libre"}');
  const plus = await worker.fetch(req('/basket.json', { 'X-Cle': CLE }), e);
  assert.equal(await plus.text(), '{"complet":1}');
});

import { lireEnTeteBasket, basketDirect } from './worker.js';
test('764 : basket en direct — en-tête officiel lu, seulement les matchs en cours', async () => {
  assert.equal(lireEnTeteBasket({ ScoreA: '', ScoreB: '' }), null);
  assert.deepEqual(lireEnTeteBasket({ ScoreA: '45', ScoreB: 40, Quarter: '3', RemainingPartialTime: '05:12', Live: true }), { a: 45, b: 40, q: 3, t: '05:12', live: true });
  const t0 = Date.parse('2026-12-10T19:45:00Z');
  const doc = { matchs: [{ id: 'E2026_151', debut: '2026-12-10T19:45Z', statut: 'a_venir' }, { id: 'E2026_152', debut: '2026-12-10T22:00Z', statut: 'a_venir' },
    { id: 'U2026_80', debut: '2026-12-10T19:00Z', statut: 'termine' }] };
  const e = { COFFRE: { get: async k => (k === 'site/algo/basket_libre.json' ? { body: JSON.stringify(doc) } : null) } };
  const vus = [];
  globalThis.fetch = async u => { vus.push(u); return new Response(JSON.stringify({ ScoreA: 50, ScoreB: 48, Quarter: 3, RemainingPartialTime: '04:00', Live: true })); };
  const r = await basketDirect(e, t0 + 3600e3);
  const j = await r.json();
  assert.deepEqual(Object.keys(j.matchs), ['E2026_151']);
  assert.deepEqual(vus, ['https://live.euroleague.net/api/Header?gamecode=151&seasoncode=E2026', 'https://live.euroleague.net/api/Boxscore?gamecode=151&seasoncode=E2026']);   // 786 : + la feuille
});
