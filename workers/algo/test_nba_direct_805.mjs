// Paquet 805 (08/12/2026, Lucas : « le direct NBA comme l'Europe ») — le résumé ESPN rendu dans la forme du direct européen.
// Réponses fabriquées d'après la forme que lit la collecte (basket/nba/collecte_nba.py : header.competitions[0].competitors
// avec homeAway / score / linescores, status.period, boxscore.players[].statistics[0] avec labels ou keys et athletes).
import test from 'node:test';
import assert from 'node:assert/strict';
import { lireResumeNBA, chronoNBA, basketDirect, CHAMPS_FEUILLE, ESPN_NBA, NBA_DIRECT_MAX } from './worker.js';

const LABELS = ['MIN', 'FG', '3PT', 'FT', 'OREB', 'DREB', 'REB', 'AST', 'STL', 'BLK', 'TO', 'PF', '+/-', 'PTS'];
const joueur = (id, stats, plus = {}) => ({ athlete: { id: String(id), displayName: 'Joueur ' + id }, starter: true, stats, ...plus });
const bloc = (code, athletes, cles = { labels: LABELS }) => ({ team: { abbreviation: code, id: code === 'BOS' ? '2' : '13' }, statistics: [{ ...cles, athletes }] });
const resume = (plus = {}) => ({
  header: { competitions: [{ date: '2026-12-09T00:30Z',
    competitors: [   // ESPN donne l'extérieur d'abord dans la feuille ; ici le domicile d'abord dans l'en-tête
      { homeAway: 'home', score: '58', team: { abbreviation: 'BOS', id: '2' }, linescores: [{ displayValue: '30' }, { displayValue: '28' }] },
      { homeAway: 'away', score: '61', team: { abbreviation: 'LAL', id: '13' }, linescores: [{ displayValue: '27' }, { displayValue: '34' }] }],
    status: { period: 3, displayClock: '7:05', type: { state: 'in', name: 'STATUS_IN_PROGRESS', completed: false } } }] },
  boxscore: { players: [
    bloc('LAL', [joueur(1966, ['20', '8-15', '3-7', '4-5', '1', '6', '7', '9', '2', '1', '3', '4', '+6', '23']),
      joueur(77, [], { didNotPlay: true, reason: 'COACH\'S DECISION' })]),
    bloc('BOS', [joueur(4065648, ['18', '6-11', '2-5', '0-0', '0', '4', '4', '3', '1', '0', '2', '5', '-3', '14']),
      { athlete: {}, stats: ['1'] }])] },
  ...plus });

test('chrono ESPN → « mm:ss »', () => {
  assert.equal(chronoNBA('7:05'), '07:05');
  assert.equal(chronoNBA('12:00'), '12:00');
  assert.equal(chronoNBA('32.4'), '00:32');
  assert.equal(chronoNBA('0.0'), '00:00');
  assert.equal(chronoNBA(''), null);
  assert.equal(chronoNBA(undefined), null);
});

test('résumé en cours : même forme que l\'Europe, domicile d\'abord', () => {
  const e = lireResumeNBA(resume());
  assert.equal(e.a, 58);                                 // domicile (BOS)
  assert.equal(e.b, 61);                                 // extérieur (LAL)
  assert.equal(e.q, 3);
  assert.equal(e.t, '07:05');
  assert.equal(e.live, true);
  assert.deepEqual(e.quarts, [[30, 27], [28, 34], [0, 0], [0, 0]]);
  const j = e.joueurs['1966'];
  assert.equal(j.length, 19);                            // minutes + 17 valeurs + sur le terrain
  assert.equal(j.length, CHAMPS_FEUILLE.length + 2);
  assert.deepEqual(j, [20, 23, 5, 8, 3, 7, 4, 5, 1, 6, 7, 9, 2, 3, 1, 4, 0, 0, 0]);
  //                  min pts 2r 2t 3r 3t lfr lft ro rd reb pas int pertes contres fautes fp éval terrain
  assert.equal(e.joueurs['77'], undefined);              // n'a pas joué : sauté
  assert.equal(Object.keys(e.joueurs).length, 2);        // le joueur sans identifiant est sauté
  // totaux : somme des joueurs (pas de boxscore.teams), points = le score ; domicile en premier
  assert.equal(e.eq.length, 2);
  assert.equal(e.eq[0].length, 17);
  assert.equal(e.eq[0][0], 58);
  assert.equal(e.eq[1][0], 61);
  assert.equal(e.eq[0][10], 3);                          // passes de BOS
  assert.equal(e.eq[1][10], 9);                          // passes de LAL
  assert.equal(e.eq[1][14], 4);                          // fautes de LAL
});

test('totaux d\'équipe ESPN quand ils sont lisibles, sinon la somme des joueurs', () => {
  const teams = [
    { team: { abbreviation: 'LAL' }, statistics: [{ name: 'fieldGoalsMade-fieldGoalsAttempted', displayValue: '22-45' }, { name: 'threePointFieldGoalsMade-threePointFieldGoalsAttempted', displayValue: '7-18' },
      { name: 'freeThrowsMade-freeThrowsAttempted', displayValue: '10-12' }, { name: 'totalRebounds', displayValue: '25' }, { name: 'assists', displayValue: '15' }, { name: 'fouls', displayValue: '9' }] },
    { team: { abbreviation: 'BOS' }, statistics: [{ abbreviation: 'FG', displayValue: '20-44' }, { abbreviation: '3PT', displayValue: '6-20' }, { abbreviation: 'REB', displayValue: '21' }, { name: 'inconnu' }] }];
  const r = resume();
  r.boxscore.teams = teams;
  const e = lireResumeNBA(r);
  assert.deepEqual(e.eq[1].slice(0, 7), [61, 15, 27, 7, 18, 10, 12]);     // LAL : tirs à 2 = total − 3 points
  assert.equal(e.eq[1][9], 25);
  assert.equal(e.eq[1][10], 15);
  assert.equal(e.eq[1][14], 9);
  assert.deepEqual(e.eq[0].slice(0, 5), [58, 14, 24, 6, 20]);             // BOS par les abréviations
  assert.equal(e.eq[0][10], 3);                                           // passes absentes des totaux : la somme des joueurs
});

test('match fini : live faux, score et périodes gardés ; prolongation', () => {
  const r = resume();
  const c = r.header.competitions[0];
  c.status = { period: 5, displayClock: '0.0', type: { state: 'post', name: 'STATUS_FINAL', completed: true } };
  c.competitors[0].score = 121; c.competitors[1].score = 118;
  c.competitors.forEach(x => { x.linescores = [{ value: 30 }, { value: 28 }, { value: 25 }, { value: 27 }, { value: 11 }]; });
  const e = lireResumeNBA(r);
  assert.equal(e.live, false);
  assert.equal(e.a, 121);
  assert.equal(e.b, 118);
  assert.equal(e.q, 5);
  assert.equal(e.t, null);
  assert.equal(e.quarts.length, 5);
});

test('lecture défensive : pas commencé, suspendu, champs absents, formes inattendues', () => {
  for (const x of [null, undefined, 3, 'x', [], {}, { header: {} }, { header: { competitions: [] } }, { header: { competitions: [{ competitors: 'x' }] } }])
    assert.equal(lireResumeNBA(x), null);
  const pre = resume(); pre.header.competitions[0].status.type = { state: 'pre', name: 'STATUS_SCHEDULED' };
  assert.equal(lireResumeNBA(pre), null);
  const sansDom = resume(); sansDom.header.competitions[0].competitors.shift();
  assert.equal(lireResumeNBA(sansDom), null);
  const sansScore = resume(); delete sansScore.header.competitions[0].competitors[0].score;
  assert.equal(lireResumeNBA(sansScore), null);
  const susp = resume(); susp.header.competitions[0].status.type = { state: 'post', name: 'STATUS_SUSPENDED', completed: false };
  assert.equal(lireResumeNBA(susp).live, true);          // pas marqué terminé
  // sans statut, sans feuille, sans périodes : le score seul
  const nu = resume({ boxscore: null });
  delete nu.header.competitions[0].status;
  nu.header.competitions[0].competitors.forEach(c => { delete c.linescores; });
  const e = lireResumeNBA(nu);
  assert.deepEqual(e, { a: 58, b: 61, q: null, t: null, live: true, quarts: [] });
  // feuille d'une autre forme : pas d'erreur
  const bizarre = resume({ boxscore: { players: [null, 3, { statistics: 'x' }, { statistics: [{ labels: LABELS, athletes: [null, { athlete: { id: 5 }, stats: 'x' }] }] }], teams: [null, { statistics: [null] }] } });
  const b = lireResumeNBA(bizarre);
  assert.equal(b.joueurs, undefined);
  assert.equal(b.eq, undefined);
});

test('vieilles feuilles : noms longs (keys) et minutes « mm:ss » ; sans étiquettes, l\'ordre habituel', () => {
  const KEYS = ['minutes', 'fieldGoalsMade-fieldGoalsAttempted', 'threePointFieldGoalsMade-threePointFieldGoalsAttempted', 'freeThrowsMade-freeThrowsAttempted',
    'offensiveRebounds', 'defensiveRebounds', 'rebounds', 'assists', 'steals', 'blocks', 'turnovers', 'fouls', 'plusMinus', 'points'];
  const r = resume();
  r.boxscore.players = [bloc('LAL', [joueur(1, ['12:30', '4-9', '1-3', '2-2', '0', '3', '3', '2', '0', '1', '1', '2', '0', '11'])], { keys: KEYS }),
    bloc('BOS', [joueur(2, ['30', '10-20', '4-9', '5-6', '2', '8', '', '6', '1', '2', '4', '6', '+1', '29'])], {})];
  const e = lireResumeNBA(r);
  assert.deepEqual(e.joueurs['1'].slice(0, 6), [12.5, 11, 3, 6, 1, 3]);
  assert.equal(e.joueurs['2'][1], 29);
  assert.equal(e.joueurs['2'][10], 10);                  // rebonds vides : offensifs + défensifs
  assert.equal(e.joueurs['2'][15], 6);                   // 6 fautes
});

test('direct : la NBA à côté de l\'Europe, un résumé ESPN par match en cours (au plus 12)', async () => {
  const t0 = Date.parse('2026-12-09T02:00:00Z'), debut = new Date(t0 - 3600e3).toISOString();
  const nba = { matchs: [{ id: 'N2026_401810001', statut: 'a_venir', debut }, { id: 'N2026_401810002', statut: 'termine', debut },
    { id: 'N2026_401810003', statut: 'a_venir', debut: new Date(t0 + 3600e3).toISOString() }, { id: 'N2026_401810004', statut: 'a_venir', debut: new Date(t0 - 15 * 3600e3).toISOString() },
    { id: 'N2026_401810005', statut: 'a_venir', debut }, { id: 'N2026_401810006', statut: 'a_venir', debut }, { id: 'pas-un-id', statut: 'a_venir', debut },
    ...Array.from({ length: 15 }, (_, i) => ({ id: 'N2026_4019' + (10000 + i), statut: 'a_venir', debut }))] };
  const eur = { matchs: [{ id: 'E2026_150', statut: 'a_venir', debut }] };
  const cles = [], env = { COFFRE: { get: async k => { cles.push(k); const t = JSON.stringify(k.endsWith('nba_libre.json') ? nba : k.endsWith('basket_libre.json') ? eur : null); return { size: t.length, body: new Response(t).body }; } } };
  const avant = globalThis.fetch, vus = [];
  globalThis.fetch = async (u, o) => {
    vus.push([u, o]);
    if (u.includes('Header')) return new Response(JSON.stringify({ ScoreA: '35', ScoreB: '40', Quarter: '3', RemainingPartialTime: '05:57', Live: true }));
    if (u.endsWith('summary?event=401810001')) return new Response(JSON.stringify(resume()));
    if (u.endsWith('summary?event=401810005')) return new Response('<html>pas du JSON');
    if (u.endsWith('summary?event=401810006')) throw new Error('réseau');
    return new Response('', { status: 500 });
  };
  try {
    const rep = await basketDirect(env, t0), r = await rep.json();
    assert.equal(rep.headers.get('Cache-Control'), 'public, max-age=20');
    assert.ok(cles.includes('site/algo/nba_libre.json') && cles.includes('site/algo/basket_libre.json'));
    assert.equal(r.matchs.E2026_150.a, 35);                              // l'Europe inchangée
    const n = r.matchs.N2026_401810001;
    assert.deepEqual([n.a, n.b, n.q, n.t, n.live], [58, 61, 3, '07:05', true]);
    assert.ok(n.joueurs['1966'] && n.eq.length === 2 && n.quarts.length === 4);
    assert.deepEqual(Object.keys(r.matchs).sort(), ['E2026_150', 'N2026_401810001']);   // terminé, pas commencé, trop vieux, illisible, en erreur : rien
    const espn = vus.filter(([u]) => u.startsWith(ESPN_NBA + '/summary?event='));
    assert.equal(espn.length, NBA_DIRECT_MAX);
    assert.equal(NBA_DIRECT_MAX, 12);
    assert.ok(espn.every(([, o]) => o.cf.cacheTtl === 30 && o.cf.cacheEverything === true));
    assert.ok(!vus.some(([u]) => u.includes('401810002') || u.includes('401810003') || u.includes('401810004')));
  } finally { globalThis.fetch = avant; }
});

test('direct : sans document NBA (pas encore publiée), l\'Europe seule', async () => {
  const debut = new Date(Date.now() - 3600e3).toISOString(), txt = JSON.stringify({ matchs: [{ id: 'U2026_90', statut: 'a_venir', debut }] });
  const env = { COFFRE: { get: async k => (k.endsWith('basket_libre.json') ? { size: txt.length, body: new Response(txt).body } : null) } };
  const avant = globalThis.fetch;
  globalThis.fetch = async u => (u.includes('Header') ? new Response(JSON.stringify({ ScoreA: 10, ScoreB: 12, Quarter: 1, RemainingPartialTime: '03:00', Live: true })) : new Response('', { status: 500 }));
  try {
    const r = await (await basketDirect(env)).json();
    assert.deepEqual(Object.keys(r.matchs), ['U2026_90']);
  } finally { globalThis.fetch = avant; }
});
