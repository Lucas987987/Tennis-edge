// Paquet 1081 (18/12/2026, Lucas : « on ne peut pas se fier à GitHub. Il faut passer par le worker. ») — les absents NBA
// lus par le worker (liste des blessures ESPN de la ligue, secours : résumés des matchs), le % recalé sans Python
// (recalerNBA, miroir de basket/nba/previsions_nba.recaler_1081), la surcouche /nba_absents.json (Plus, compte, libre),
// le % figé à 6 minutes du début (la première version fait foi), l'alerte Telegram privée du soir. Sans réseau : fetch
// est remplacé. Ne lit QUE des fichiers de workers/algo (le déploiement fait un checkout partiel).
// À lancer avec : node --test workers/algo/test_nba_absents_1081.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as W from './worker.js';

const DEBUT = '2026-12-19T01:05:00.000Z';               // 20 h 05 à New York, 2 h 05 à Paris
function entree(extra = {}) {
  const J = {};
  const eq = (c, base, pts) => { for (let k = 0; k < 6; k++) J[`${base + k}`] = { c, nom: `Joueur ${c}${k}`, rot: 1, pts: pts - k, mn: 36 - 3 * k, pts0: pts - k, mn0: 36 - 3 * k, a: [(36 - 3 * k) / 48, 0.5, 0.2] }; };
  eq('dom', 100, 24); eq('ext', 200, 20);
  J['100'].nom = 'Anthony Edwards';
  J['100'].eq = 103.5;                                   // absence de 100 rejouée par GitHub (points de l'équipe sur 240 min)
  return { debut: DEBUT, dom: 'MIN', ext: 'LAL', p: 57, avec_absences: true, absents: [], incertains: [], mu0: 3.2, pente: 0.14,
    beta: [2.0, 0.8, 0.5], b914: 0.12, joueurs: J, ...extra };
}
function coffre(objets = {}) {
  const ecrits = {};
  return { ecrits, objets, COFFRE: {
    get: async (k) => k in objets ? { size: objets[k].length, text: async () => objets[k], body: new Response(objets[k]).body } : null,
    put: async (k, v) => { objets[k] = String(v); ecrits[k] = (ecrits[k] || 0) + 1; } } };
}
function blessures(L) {
  return { injuries: [{ id: '16', displayName: 'Minnesota Timberwolves', injuries: L.map(([id, status, extra = {}]) => ({ status, athlete: { displayName: `Nom ${id}`, links: [{ href: `https://www.espn.com/nba/player/_/id/${id}/nom` }] }, ...extra })) }] };
}
let FETCH = [];
function reseau(rep) {
  globalThis.fetch = async (u, o) => { FETCH.push(String(u)); const r = rep(String(u), o); if (r == null) throw new Error('hors réseau'); return new Response(typeof r === 'string' ? r : JSON.stringify(r), { status: r && r.statut || 200 }); };
}
const T = (iso) => Date.parse(iso);

test('statuts ESPN : Out, Doubtful, suspension = absent ; Questionable, Day-To-Day = incertain ; commentaire du jour du match', () => {
  assert.equal(W.statutESPN1081({ status: 'Out' }), 'Out');
  assert.equal(W.statutESPN1081({ status: 'Suspension' }), 'Out');
  assert.equal(W.statutESPN1081({ status: 'Doubtful' }), 'Doubtful');
  assert.equal(W.statutESPN1081({ status: 'Questionable' }), 'Questionable');
  assert.equal(W.statutESPN1081({ status: 'Day-To-Day' }), 'Questionable');
  assert.equal(W.statutESPN1081({ type: { name: 'INJURY_STATUS_OUT' } }), 'Out');
  assert.equal(W.statutESPN1081({ status: 'Probable' }), null);
  assert.equal(W.statutESPN1081({ status: 'Available' }), null);
  const dtd = (c, date) => ({ status: 'Day-To-Day', date, shortComment: c });
  assert.equal(W.statutESPN1081(dtd('Edwards (hamstring) has been ruled out for Thursday\'s game.', '2026-12-18T19:40Z'), '2026-12-18'), 'Out');
  assert.equal(W.statutESPN1081(dtd('Edwards is listed as doubtful.', '2026-12-18T19:40Z'), '2026-12-18'), 'Doubtful');
  assert.equal(W.statutESPN1081(dtd('Edwards is probable.', '2026-12-18T19:40Z'), '2026-12-18'), null);
  // un commentaire de la veille ne compte pas (il parle d'un autre match)
  assert.equal(W.statutESPN1081(dtd('Edwards was ruled out for Wednesday\'s game.', '2026-12-17T20:00Z'), '2026-12-18'), 'Questionable');
  assert.equal(W.idESPN1081({ id: '4594268' }), '4594268');
  assert.equal(W.idESPN1081({ uid: 's:40~l:46~a:4594268' }), '4594268');
  assert.equal(W.idESPN1081({ links: [{ href: 'https://www.espn.com/nba/player/_/id/4594268/anthony-edwards' }] }), '4594268');
  assert.equal(W.lireBlessuresESPN1081({ rien: 1 }), null);
  // le résumé d'un match (forme lue par basket/nba/collecte_nba.py)
  const r = W.lireBlessuresESPN1081({ injuries: [{ team: { abbreviation: 'MIN' }, injuries: [{ athlete: { id: '100', displayName: 'Anthony Edwards' }, status: 'Out' }] }] });
  assert.equal(r['100'].nom, 'Anthony Edwards');
});

test('recalerNBA : mêmes annoncés que GitHub → son %, un absent de plus → % recalé, union, sans b914, plafond', () => {
  const e = entree();
  assert.equal(W.recalerNBA(e, [], []).p, 57);                       // raccourci : rien de neuf
  const sans = W.recalerNBA(e, [], [], false);
  assert.ok(sans.p > 0 && sans.p < 100);
  const r = W.recalerNBA(e, ['100'], []);
  assert.ok(r.p < sans.p - 3, `${r.p} < ${sans.p}`);               // Edwards absent : le % de Minnesota baisse
  assert.equal(r.p0, W.recalerNBA(e, [], [], false).p0);            // le % sans absent ne dépend pas des absents
  // incertain : compté pour moitié dans le modèle, gardé dans la rotation
  const q = W.recalerNBA(e, [], ['100']);
  assert.ok(q.p < sans.p && q.p > r.p);
  // un absent déjà retiré par GitHub reste retiré (union)
  const e2 = entree({ absents: ['101'], avec_absences: true, p: 50 });
  assert.equal(W.recalerNBA(e2, [], []).p, 50);
  assert.deepEqual(W.recalerNBA(e2, [], [], false), W.recalerNBA(e2, ['101'], [], false));
  // sans correction 914 : le modèle seul
  const e3 = entree({ b914: null });
  const m = W.recalerNBA(e3, ['100'], [], false).p;
  assert.equal(m, Math.floor(100 / (1 + Math.exp(-0.14 * (3.2 + (2.0 * -(36 / 48)) + (0.8 * -0.5) + (0.5 * -0.2)))) * 10 + 0.5) / 10);
  // sans entrées : rien
  assert.equal(W.recalerNBA(null, [], []), null);
  assert.equal(W.recalerNBA({ joueurs: {} }, [], []), null);
  // la ligne « Edwards absent : 57 % → 49 % »
  const b = W.bougeNBA1081(e, new Set(['100']), 49, 57);
  assert.deepEqual(b, { noms: ['Anthony Edwards'], camp: 'dom', avant: 57, apres: 49 });
  assert.equal(W.bougeNBA1081(e, new Set(['100']), 54, 57), null);   // moins de 5 points : rien
  assert.deepEqual(W.bougeNBA1081(e, new Set(['200']), 49, 57), { noms: ['Joueur ext0'], camp: 'ext', avant: 43, apres: 51 });
});

test('les matchs du soir : dès 17 h UTC, ou 3 h avant un match plus tôt ; jamais un match commencé', () => {
  const E = { matchs: { a: { debut: '2026-12-19T01:00Z' }, b: { debut: '2026-12-18T17:00Z' }, c: { debut: '2026-12-20T01:00Z' } } };
  assert.deepEqual(W.matchsSoir1081(E, T('2026-12-18T16:30Z')).map(x => x[0]), ['b']);
  assert.deepEqual(W.matchsSoir1081(E, T('2026-12-18T17:12Z')).map(x => x[0]), ['a']);
  assert.deepEqual(W.matchsSoir1081(E, T('2026-12-19T00:50Z')).map(x => x[0]), ['a']);
  assert.deepEqual(W.matchsSoir1081(E, T('2026-12-19T02:00Z')).map(x => x[0]), []);
});

function etatInitial(e = entree()) {
  const libre = { matchs: [{ id: 'N2026_1', p_dom: 57 }, { id: 'N2026_2', verrou: true }] };
  return coffre({ [W.NBA_ENTREES]: JSON.stringify({ genere_le: '2026-12-18T16:40:00Z', doc: 'DOC1', matchs: { N2026_1: e, N2026_2: { ...e, dom: 'BOS', ext: 'NY' } } }),
    'site/algo/nba_libre.json': JSON.stringify(libre) });
}

test('nbaAbsents : une lecture pour toute la ligue, surcouche Plus / compte / libre, rien hors des passages', async () => {
  W.viderEntrees1081(); FETCH = [];
  const env = etatInitial();
  reseau(u => u.endsWith('/injuries') ? blessures([['100', 'Out'], ['999', 'Out'], ['102', 'Day-To-Day']]) : null);
  assert.equal(await W.nbaAbsents(env, T('2026-12-18T19:43:00Z')), 'rien');       // pas une minute de passage
  assert.equal(FETCH.length, 0);
  assert.equal(await W.nbaAbsents(env, T('2026-12-18T19:42:00Z')), 'lu');
  assert.deepEqual(FETCH, [W.ESPN_NBA + '/injuries']);                          // une seule requête pour les deux matchs
  const P = JSON.parse(env.objets[W.NBA_ABS.plus]), x = P.matchs.N2026_1;
  assert.equal(P.doc, 'DOC1');
  assert.equal(x.base, 57);
  assert.equal(x.p, W.recalerNBA(entree(), ['100'], ['102']).p);
  assert.deepEqual(x.absents.dom, [['N:100', 'Nom 100', 'Out']]);
  assert.deepEqual(x.incertains.dom, [['N:102', 'Nom 102', 'Questionable']]);
  assert.equal(x.lu, '2026-12-18T19:42:00.000Z');
  assert.ok(!x.fige);
  // compte : le match verrouillé n'a que son % ; libre : seulement le match ouvert
  const C = JSON.parse(env.objets[W.NBA_ABS.compte]), L = JSON.parse(env.objets[W.NBA_ABS.libre]);
  assert.deepEqual(Object.keys(C.matchs.N2026_2).sort(), ['base', 'debut', 'lu', 'p']);
  assert.ok(C.matchs.N2026_1.absents);
  assert.deepEqual(Object.keys(L.matchs), ['N2026_1']);
  // hors saison, sans entrées : rien
  assert.equal(await W.nbaAbsents(env, T('2026-08-18T19:42:00Z')), 'hors_saison');
  W.viderEntrees1081();
  assert.equal(await W.nbaAbsents(coffre({}), T('2026-12-18T19:42:00Z')), 'sans_entrees');
  W.viderEntrees1081();
  const vieux = coffre({ [W.NBA_ENTREES]: JSON.stringify({ genere_le: '2026-12-16T10:00:00Z', matchs: { N2026_1: entree() } }) });
  assert.equal(await W.nbaAbsents(vieux, T('2026-12-18T19:42:00Z')), 'sans_entrees');   // entrées trop anciennes
  assert.deepEqual(Object.keys(vieux.ecrits), []);
});

test('nbaAbsents : % figé à 6 minutes du début, la première version fait foi ; lecture ratée → dernier % récent', async () => {
  W.viderEntrees1081();
  const env = etatInitial();
  reseau(u => u.endsWith('/injuries') ? blessures([['100', 'Out']]) : null);
  assert.equal(await W.nbaAbsents(env, T('2026-12-19T00:52:00Z')), 'lu');
  const p1 = JSON.parse(env.objets[W.NBA_ABS.plus]).matchs.N2026_1.p;
  assert.ok(!JSON.parse(env.objets[W.NBA_ABS.plus]).matchs.N2026_1.fige);
  // 00:59 : 6 minutes avant le début, minute hors passage → passage de figeage ; ESPN muet → le dernier % recalé
  reseau(() => null);
  assert.equal(await W.nbaAbsents(env, T('2026-12-19T00:59:00Z')), 'echec');
  let x = JSON.parse(env.objets[W.NBA_ABS.plus]).matchs.N2026_1;
  assert.deepEqual(x.fige, { p: p1, le: '2026-12-19T00:59:00.000Z' });
  // 01:00 : déjà figé → rien ; 01:02 (passage) lecture réussie avec un autre absent → le % bouge, le figé ne bouge plus
  assert.equal(await W.nbaAbsents(env, T('2026-12-19T01:00:00Z')), 'rien');
  reseau(u => u.endsWith('/injuries') ? blessures([['100', 'Out'], ['101', 'Out']]) : null);
  assert.equal(await W.nbaAbsents(env, T('2026-12-19T01:02:00Z')), 'lu');
  x = JSON.parse(env.objets[W.NBA_ABS.plus]).matchs.N2026_1;
  assert.notEqual(x.p, p1);
  assert.deepEqual(x.fige, { p: p1, le: '2026-12-19T00:59:00.000Z' });
  // après le début : le figé reste (libre aussi : le match est commencé), plus de recalcul
  W.viderEntrees1081();
  assert.equal(await W.nbaAbsents(env, T('2026-12-19T01:12:00Z')), 'rien');     // plus aucun match du soir à venir
  const env2 = etatInitial();
  env2.objets[W.NBA_ABS.plus] = env.objets[W.NBA_ABS.plus];
  env2.objets[W.NBA_ENTREES] = JSON.stringify({ genere_le: '2026-12-18T16:40:00Z', doc: 'DOC1', matchs: { N2026_1: entree(), N2026_3: { ...entree(), debut: '2026-12-19T03:00:00.000Z' } } });
  W.viderEntrees1081();
  assert.equal(await W.nbaAbsents(env2, T('2026-12-19T01:12:00Z')), 'lu');
  const L = JSON.parse(env2.objets[W.NBA_ABS.libre]).matchs;
  assert.deepEqual(L.N2026_1, { debut: DEBUT, fige: { p: p1, le: '2026-12-19T00:59:00.000Z' } });
  // lecture ratée sans % récent : pas de figé du tout (le dernier % de GitHub fait foi)
  W.viderEntrees1081();
  const env3 = etatInitial();
  reseau(() => null);
  assert.equal(await W.nbaAbsents(env3, T('2026-12-19T00:59:00Z')), 'echec');
  assert.equal(JSON.parse(env3.objets[W.NBA_ABS.plus]).matchs.N2026_1, undefined);
});

test('nbaAbsents : secours par les résumés des matchs, alerte Telegram privée une fois par soir', async () => {
  W.viderEntrees1081(); FETCH = [];
  const env = etatInitial();
  reseau(u => u.includes('/summary?event=1') ? { injuries: [{ team: { abbreviation: 'MIN' }, injuries: [{ athlete: { id: '100', displayName: 'Anthony Edwards' }, status: 'Out' }] }] } : u.includes('/summary') ? { injuries: [] } : null);
  assert.equal(await W.nbaAbsents(env, T('2026-12-18T19:42:00Z')), 'lu');
  assert.equal(JSON.parse(env.objets[W.NBA_ABS.plus]).matchs.N2026_1.source, 'resumes');
  assert.ok(FETCH.filter(u => u.includes('/summary')).length <= W.NBA_ABS_RESUMES);
  // un soir sans aucune lecture : à 23 h (Paris) un message privé, une seule fois
  W.viderEntrees1081();
  const env2 = { ...etatInitial(), TELEGRAM_TOKEN: 'x', TELEGRAM_CHAT_ID: '1' };
  const tg = [];
  reseau((u, o) => { if (u.includes('api.telegram.org')) { tg.push(JSON.parse(o.body).text); return { ok: true }; } return null; });
  assert.equal(await W.nbaAbsents(env2, T('2026-12-18T20:02:00Z')), 'echec');   // 21 h à Paris : pas encore
  assert.equal(tg.length, 0);
  assert.equal(await W.nbaAbsents(env2, T('2026-12-18T22:02:00Z')), 'echec');   // 23 h à Paris
  assert.equal(await W.nbaAbsents(env2, T('2026-12-18T22:12:00Z')), 'echec');
  assert.equal(tg.length, 1);
  assert.ok(/NBA/.test(tg[0]) && !/%/.test(tg[0]));
  // un soir où une lecture a réussi : pas d'alerte
  W.viderEntrees1081();
  const env3 = { ...etatInitial(), TELEGRAM_TOKEN: 'x', TELEGRAM_CHAT_ID: '1' };
  const tg3 = [];
  reseau(u => u.endsWith('/injuries') ? blessures([]) : null);
  assert.equal(await W.nbaAbsents(env3, T('2026-12-18T18:02:00Z')), 'lu');
  reseau((u, o) => { if (u.includes('api.telegram.org')) { tg3.push(1); return { ok: true }; } return null; });
  assert.equal(await W.nbaAbsents(env3, T('2026-12-18T22:02:00Z')), 'echec');
  assert.equal(tg3.length, 0);
});

test('accès : /nba_absents.json comme /nba.json (Plus complet, sans accès : version libre) ; branché sur le cron de la minute', async () => {
  const objets = { [W.NBA_ABS.plus]: '{"acces":"plus"}', [W.NBA_ABS.compte]: '{"acces":"compte"}', [W.NBA_ABS.libre]: '{"acces":"libre"}' };
  const env = { ...coffre(objets), CLE_PRIVEE: 'c'.repeat(30) };
  const lire = async (h = {}) => { const r = await W.default.fetch(new Request('https://gamesetalgo.com/nba_absents.json', { headers: h }), env, { waitUntil() {} }); return [r.status, r.headers.get('X-Acces'), await r.text()]; };
  assert.deepEqual(await lire(), [200, 'libre', '{"acces":"libre"}']);
  assert.deepEqual(await lire({ 'X-Cle': 'c'.repeat(30) }), [200, 'plus', '{"acces":"plus"}']);
  delete objets[W.NBA_ABS.libre];
  assert.equal((await lire())[0], 404);                              // jamais la version complète en secours
  const fs = await import('node:fs');
  const src = fs.readFileSync(new URL('./worker.js', import.meta.url), 'utf8');
  assert.ok(src.includes('nbaAbsents(env, (event && event.scheduledTime) || Date.now()).catch(() => null)'));
  // le worker ne publie jamais un % sans entrées : aucune écriture
  W.viderEntrees1081();
  const env0 = coffre({});
  reseau(() => blessures([['100', 'Out']]));
  await W.nbaAbsents(env0, T('2026-12-18T19:42:00Z'));
  assert.deepEqual(Object.keys(env0.ecrits), []);
});
