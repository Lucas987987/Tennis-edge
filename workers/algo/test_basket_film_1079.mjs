// Paquet 1079 (18/12/2026, Lucas : « LE FILM DU MATCH en direct » pour le basket ; « sur la carte de la liste, le
// meilleur marqueur de chaque équipe sous le score ») — /basket/match.json?m=<id du site> : la chronologie lisible d'un
// match d'EuroLeague, d'EuroCup ou de NBA, construite depuis le jeu par jeu (live.euroleague.net/api/PlayByPlay ; résumé
// ESPN « plays »), et les clés « mm » / « se » de /basket/direct.json. Sans réseau : fetch est remplacé ; les formes sont
// celles que lisent basket/collecte_pbp.py (FirstQuarter… ExtraTime : MARKERTIME, CODETEAM, PLAYER_ID, PLAYTYPE, PLAYER,
// POINTS_A, POINTS_B) et basket/nba/collecte_pbp_nba.py (plays : period.number, clock.displayValue, team.id, type.text,
// participants[].athlete.id, scoringPlay, scoreValue, shootingPlay, pointsAttempted, homeScore, awayScore).
// À lancer avec : node --test workers/algo/test_basket_film_1079.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as W from './worker.js';

const worker = W.default;
function env(objets = {}) {
  return { COFFRE: { get: async (k) => k in objets ? { size: objets[k].length, body: new Response(objets[k]).body, text: async () => objets[k], json: async () => JSON.parse(objets[k]) } : null } };
}
// ---------------------------------------------------------------- Europe : une réponse PlayByPlay fabriquée
const NOMS_EU = { P1: 'HEZONJA, MARIO', P2: 'DE COLO, NANDO', P3: 'MOREAU, LUCAS', P9: 'GARNIER, HUGO', Q1: 'PETROVIC, MARKO', Q2: 'ROSSI, DARIO' };
function europe({ codeA = true, live = false, fin = true, prolong = false } = {}) {
  const Q = { 1: [], 2: [], 3: [], 4: [], 5: [] };
  let a = 0, b = 0, n = 0;
  const e = (q, t, c, p, ty, extra = {}) => {
    const v = { '2FGM': 2, '3FGM': 3, FTM: 1 }[ty] || 0;
    if (v) { if (c === 'BAS') a += v; else b += v; }
    Q[q].push({ TYPE: 0, NUMBEROFPLAY: ++n, CODETEAM: c ? c + '  ' : '', PLAYER_ID: p ? p + ' ' : '', PLAYTYPE: ty, PLAYER: NOMS_EU[p] || (p.startsWith('CO') ? 'COACH, X' : ''),
      TEAM: c, DORSAL: '', MINUTE: 0, MARKERTIME: t, POINTS_A: v ? a : null, POINTS_B: v ? (b || null) : null, COMMENT: '', PLAYINFO: ty, ...extra });
  };
  e(1, '', '', '', 'BP'); e(1, '09:59', 'BAS', '', 'JB');
  e(1, '09:40', 'BAS', 'P1', '2FGM');                                      // 2-0 (POINTS_B nul à 0, comme la source)
  e(1, '09:20', 'PAR', 'Q1', '3FGM'); e(1, '09:20', 'PAR', 'Q2', 'AS');      // 2-3 : changement de leader, passe de Rossi
  e(1, '09:00', 'BAS', 'P2', '3FGM');                                      // 5-3 : changement
  e(1, '08:40', 'PAR', 'Q1', '2FGM');                                      // 5-5 : égalité
  for (let k = 0; k < 4; k++) e(1, `0${7 - k}:30`, 'BAS', 'P1', k % 2 ? '3FGM' : '2FGM');   // 15-5 : série 10-0, Hezonja 12 pts
  e(1, '03:00', 'PAR', '', 'TOUT'); e(1, '02:59', '', '', 'TOUT_TV');      // temps mort (la pause télé ne compte pas)
  e(1, '02:00', 'BAS', 'P3', 'CMT'); e(1, '01:50', 'BAS', 'CO_A', 'C');    // faute technique d'un joueur, puis de l'entraîneur
  e(1, '00:00', '', '', 'EP');
  e(2, '09:00', 'BAS', 'P1', '2FGM'); e(2, '08:30', 'BAS', 'P1', '3FGM'); e(2, '08:00', 'BAS', 'P1', '3FGM');   // 23-5 : Hezonja 20 pts, série 18-0
  for (let k = 0; k < 10; k++) { e(2, `07:${String(50 - k).padStart(2, '0')}`, 'BAS', 'P1', 'D'); }                // 10 rebonds : double-double
  e(2, '06:00', 'PAR', 'Q2', 'CMU');                                        // antisportive
  e(2, '05:00', 'BAS', 'P3', 'CMU');                                        // 2e (technique + antisportive) : expulsé
  for (let k = 0; k < 5; k++) e(2, `04:${String(50 - k).padStart(2, '0')}`, 'PAR', 'Q1', 'CM');                  // 5 fautes : il sort
  e(2, '00:00', '', '', 'EP');
  // 3e et 4e quart-temps : Paris revient (23-5 → 60-60)
  for (let k = 0; k < 12; k++) e(3, `0${9 - Math.floor(k / 2)}:${k % 2 ? '10' : '40'}`, 'PAR', 'Q2', '3FGM');      // 23-41 ; série 36-0, Rossi 36 pts
  e(3, '00:00', '', '', 'EP');
  for (let k = 0; k < 6; k++) e(4, `0${9 - k}:00`, 'BAS', 'P2', '3FGM');                                        // 41-41
  e(4, '02:30', 'BAS', 'P2', '2FGM');                                       // 43-41 (avant les 2 dernières minutes)
  e(4, '01:40', 'PAR', 'Q1', '2FGA'); e(4, '01:39', 'BAS', 'P9', 'D');      // fin serrée : chaque action
  e(4, '01:20', 'BAS', 'P9', '2FGM'); e(4, '01:20', 'BAS', 'P2', 'AS');     // 45-41, passe de De Colo
  e(4, '01:00', 'PAR', 'Q2', 'TO'); e(4, '00:59', 'BAS', 'P9', 'ST');
  e(4, '00:40', 'PAR', 'Q2', '3FGM');                                       // 45-44
  e(4, '00:20', 'BAS', 'P9', 'CM'); e(4, '00:20', 'PAR', 'Q1', 'RV');
  e(4, '00:20', 'PAR', 'Q2', 'FTM'); e(4, '00:20', 'PAR', 'Q2', 'FTA');     // 45-45
  e(4, '00:05', 'PAR', '', 'TOUT');
  if (prolong) {
    e(4, '00:00', '', '', 'EP');
    e(5, '', '', '', 'BP'); e(5, '04:00', 'PAR', 'Q2', '2FGM'); e(5, '03:00', 'BAS', 'P9', '2FGM'); e(5, '00:00', '', '', 'EP');   // 47-47 : 2e prolongation
    e(5, '', '', '', 'BP'); e(5, '03:00', 'BAS', 'P2', '3FGM'); e(5, '00:00', '', '', 'EP');
  } else e(4, '00:01', 'BAS', 'P9', '2FGM');                               // 47-45
  if (fin) e(prolong ? 5 : 4, '', '', '', 'EG');
  const o = { Live: live, TeamA: 'BASKONIA', TeamB: 'PARIS BASKETBALL', ActualQuarter: prolong ? 5 : 4, FirstQuarter: Q[1], SecondQuarter: Q[2], ThirdQuarter: Q[3], ForthQuarter: Q[4], ExtraTime: Q[5] };
  if (codeA) { o.CodeTeamA = 'BAS'; o.CodeTeamB = 'PAR'; }
  return o;
}
const types = f => f.ev.map(e => e[2]);
const trouve = (f, type, pred = () => true) => f.ev.filter(e => e[2] === type && pred(e));

test('1079 : noms — « HEZONJA, MARIO » → « Mario Hezonja » ; noms courts de la carte', () => {
  assert.equal(W.nomBasket1079('HEZONJA, MARIO'), 'Mario Hezonja');
  assert.equal(W.nomBasket1079('DE COLO, NANDO'), 'Nando De Colo');
  assert.equal(W.nomBasket1079("O'NEALE, ROYCE"), "Royce O'Neale");
  assert.equal(W.nomBasket1079('LeBron James'), 'LeBron James');                     // NBA : tel quel
  assert.equal(W.nomBasket1079(null), '');
  assert.equal(W.nomCourt1079('HEZONJA, MARIO'), 'Hezonja');
  assert.equal(W.nomCourt1079('DE COLO, NANDO'), 'De Colo');
  assert.equal(W.nomCourt1079('Shai Gilgeous-Alexander'), 'Gilgeous-Alexander');
  assert.equal(W.nomCourt1079('Jaren Jackson Jr.'), 'Jackson Jr.');
  assert.equal(W.nomCourt1079('Nikola Jokic'), 'Jokic');
});

test('1079 : Europe — le jeu par jeu → le film (règles des temps forts)', () => {
  const A = W.actionsEurope1079(europe());
  assert.equal(A.etat, 'fini');
  assert.ok(A.L.every(x => x.k !== 'pas' || x.nom));
  const f = W.filmBasket1079(A.L, false, true);
  assert.equal(f.a, 47); assert.equal(f.b, 45); assert.equal(f.fini, true); assert.ok(!f.se);
  // paniers à 3 points, avec le passeur
  assert.deepEqual(f.ev.find(e => e[2] === 'p3'), [1, '09:20', 'p3', 'b', 'Marko Petrovic', '', 2, 3, 0, 'Dario Rossi']);
  // changements de leader et égalités (pas le premier panier)
  const leads = trouve(f, 'lead');
  assert.deepEqual(leads.slice(0, 2).map(e => [e[3], e[6], e[7]]), [['b', 2, 3], ['a', 5, 3]]);
  assert.deepEqual(trouve(f, 'egal')[0].slice(6, 8), [5, 5]);
  assert.equal(f.nb.lead, leads.length); assert.equal(f.nb.egal, trouve(f, 'egal').length);
  // séries ≥ 8-0, placées sur leur dernier panier
  const series = trouve(f, 'serie').map(e => [e[3], e[5], e[6], e[7], e[8]]);
  assert.deepEqual(series[0], ['a', '18-0', 23, 5, 1]);                          // 10-0 du 1er quart-temps prolongé au 2e : une seule série
  assert.ok(series.some(s => s[0] === 'b' && s[1] === '36-0'));
  // plus gros écart de chaque équipe
  assert.deepEqual(trouve(f, 'ecart').map(e => [e[3], e[5]]).sort(), [['a', '+18'], ['b', '+18']]);
  // fins de période (la dernière d'un match fini devient « Fin du match » sur la page)
  assert.deepEqual(trouve(f, 'fq').map(e => [e[5], e[6], e[7]]), [['1', 15, 5], ['2', 23, 5], ['3', 23, 41]]);
  // temps morts (sans la pause télé), techniques, antisportive, expulsion au cumul, 5 fautes
  assert.equal(trouve(f, 'tm').length, 2);
  assert.deepEqual(trouve(f, 'tech').map(e => [e[4], e[5]]), [['Lucas Moreau', ''], ['', 'coach']]);
  assert.deepEqual(trouve(f, 'anti').map(e => e[4]), ['Dario Rossi', 'Lucas Moreau']);
  assert.deepEqual(trouve(f, 'disq').map(e => [e[4], e[5], e[8]]), [['Lucas Moreau', 'cumul', 1]]);
  assert.deepEqual(trouve(f, 'f5').map(e => [e[4], e[5]]), [['Marko Petrovic', '5']]);
  // caps : 20 points, 30 points, double-double
  assert.ok(trouve(f, 'cap', e => e[4] === 'Mario Hezonja' && e[5] === '20').length === 1);
  assert.ok(trouve(f, 'cap', e => e[4] === 'Mario Hezonja' && e[5] === 'dd').length === 1);
  assert.ok(trouve(f, 'cap', e => e[4] === 'Dario Rossi' && e[5] === '30').length === 1);
  // fin serrée (2 dernières minutes, écart ≤ 6 avant l'action) : toutes les actions, temps forts
  const act = trouve(f, 'act');
  assert.deepEqual(act.map(e => e[5]), ['r2', 'reb_d', 'p2', 'perte', 'inter', 'p3', 'faute', 'lf', 'rlf', 'p2']);
  assert.ok(act.every(e => e[8] === 1 && e[0] === 4));
  assert.equal(act[2][9], 'Nando De Colo');                                       // le passeur de la fin serrée
  assert.equal(trouve(f, 'tm').pop()[8], 1);                                       // le temps mort de la fin serrée aussi
  assert.ok(!trouve(f, 'act', e => e[1] === '02:30').length);                     // 2:30 : pas encore la fin serrée
  // le dernier changement de leader d'un match fini, dans le 4e quart-temps, est un temps fort
  const der = leads[leads.length - 1];
  assert.equal(der[5], 'dernier'); assert.equal(der[8], 1);
  // un temps fort reste un temps fort ; « Tout » garde l'ordre du match
  for (const e of f.ev) assert.equal(e.length, 10);
  assert.ok(['serie', 'ecart', 'fq', 'anti', 'disq', 'f5', 'cap', 'act'].every(t => f.ev.filter(e => e[2] === t).every(e => e[8] === 1)));
  assert.ok(f.ev.filter(e => e[2] === 'p3').every(e => e[8] === 0));
});

test('1079 : Europe — équipes A/B déduites des points, direct en cours (série en cours), prolongations', () => {
  const sans = W.filmBasket1079(W.actionsEurope1079(europe({ codeA: false })).L, false, true);
  assert.equal(sans.a, 47); assert.equal(sans.b, 45); assert.equal(trouve(sans, 'lead')[0][3], 'b');
  // en direct, coupé après la remontée du 3e quart-temps : série en cours 36-0
  const brut = europe({ live: true, fin: false }); brut.ForthQuarter = []; brut.ThirdQuarter = brut.ThirdQuarter.filter(e => e.PLAYTYPE !== 'EP');
  const A = W.actionsEurope1079(brut);
  assert.equal(A.etat, 'live');
  const f = W.filmBasket1079(A.L, false, false);
  assert.deepEqual(f.se, ['b', 36]); assert.equal(trouve(f, 'serie+')[0][5], '36-0');
  assert.ok(!trouve(f, 'serie', e => e[3] === 'b').length);
  assert.equal(f.q, 3); assert.equal(f.t, '04:10');
  // deux prolongations dans le même tableau : périodes 5 et 6, « Fin du temps réglementaire » à égalité
  const p = W.filmBasket1079(W.actionsEurope1079(europe({ prolong: true })).L, false, true);
  assert.deepEqual(trouve(p, 'fq').map(e => [e[5], e[6], e[7]]).slice(3), [['4', 45, 45], ['5', 47, 47]]);
  assert.equal(p.q, 6); assert.equal(p.a, 50); assert.equal(p.b, 47);
  for (const x of [null, [], 'x', {}, { FirstQuarter: 'x' }, { FirstQuarter: [null, 3, { PLAYTYPE: 'ZZZ' }] }]) {
    const r = W.actionsEurope1079(x);
    assert.ok(r === null || (r.etat === 'pre' && r.L.length === 0), JSON.stringify(x));
  }
});

// ---------------------------------------------------------------- NBA : un résumé ESPN fabriqué
const LABELS = ['MIN', 'FG', '3PT', 'FT', 'OREB', 'DREB', 'REB', 'AST', 'STL', 'BLK', 'TO', 'PF', '+/-', 'PTS'];
const ATH = { 10: 'Jayson Tatum', 11: 'Jaylen Brown', 12: 'Jrue Holiday', 20: 'Jalen Brunson', 21: 'Josh Hart', 22: 'Mitchell Robinson' };
function nba({ etat = 'in', fini = false } = {}) {
  let hs = 0, as = 0, n = 0;
  const plays = [];
  const P = (q, clock, team, texte, ty, ids, extra = {}) => {
    if (extra.scoringPlay) { if (team === '2') hs += extra.scoreValue; else as += extra.scoreValue; }
    plays.push({ id: String(++n), sequenceNumber: String(n), period: { number: q, displayValue: `${q}th Quarter` }, clock: { displayValue: clock }, team: team ? { id: team } : undefined,
      type: { id: '0', text: ty }, text: texte, participants: ids.map(i => ({ athlete: { id: String(i) } })), scoringPlay: false, scoreValue: 0, shootingPlay: false,
      homeScore: hs, awayScore: as, wallclock: '2026-12-18T01:00:00Z', ...extra });
  };
  P(1, '12:00', '2', 'Robinson vs. Tatum (Holiday gains possession)', 'Jumpball', [22, 10, 12]);
  P(1, '11:40', '2', 'Jayson Tatum makes 26-foot three point jumper (Jrue Holiday assists)', 'Jump Shot', [10, 12], { scoringPlay: true, scoreValue: 3, shootingPlay: true, pointsAttempted: 3 });
  for (let k = 0; k < 3; k++) P(1, `11:${String(20 - k * 5).padStart(2, '0')}`, '2', 'Jaylen Brown makes driving layup', 'Driving Layup Shot', [11], { scoringPlay: true, scoreValue: 2, shootingPlay: true, pointsAttempted: 2 });   // 9-0 : série
  P(1, '10:50', '18', "Jayson Tatum blocks Jalen Brunson 's 2-foot layup", 'Layup Shot', [20, 10], { shootingPlay: true, pointsAttempted: 2 });
  P(1, '10:49', '2', 'Jayson Tatum defensive rebound', 'Defensive Rebound', [10]);
  P(1, '10:30', '2', 'Jaylen Brown bad pass (Josh Hart steals)', 'Bad Pass\nTurnover', [11, 21]);
  P(1, '10:10', '18', 'Jalen Brunson makes 24-foot three point pullup jump shot', 'Pullup Jump Shot', [20], { scoringPlay: true, scoreValue: 3, shootingPlay: true, pointsAttempted: 3 });
  P(1, '10:00', '18', 'Knicks Full timeout', 'Full Timeout', []);
  P(1, '9:59', '', 'Official TV timeout', 'Official Timeout', []);
  P(1, '9:30', '2', 'Josh Hart technical foul', 'Technical Foul', [21]);
  P(1, '9:20', '2', 'Defensive 3-seconds (Mitchell Robinson)', 'Defensive 3-Seconds Technical', [22]);
  P(1, '9:10', '18', 'Jrue Holiday flagrant foul type 2', 'Flagrant Foul Type 2', [12]);
  P(1, '9:10', '', 'Jrue Holiday ejected', 'Ejection', [12]);
  for (let k = 0; k < 6; k++) P(1, `8:${String(50 - k).padStart(2, '0')}`, '18', 'Mitchell Robinson personal foul', 'Personal Foul', [22]);   // 6 fautes en NBA
  P(1, '0.0', '', 'End of the 1st Quarter', 'End Period', []);
  P(2, '11:30', '18', 'Jalen Brunson makes free throw 1 of 2', 'Free Throw - 1 of 2', [20], { scoringPlay: true, scoreValue: 1, shootingPlay: true, pointsAttempted: 1 });
  P(2, '11:30', '18', 'Jalen Brunson misses free throw 2 of 2', 'Free Throw - 2 of 2', [20], { shootingPlay: true, pointsAttempted: 1 });
  P(2, '11:00', '18', 'Josh Hart enters the game for Jalen Brunson', 'Substitution', [21, 20]);
  P(2, '42.5', '18', 'Jalen Brunson makes 25-foot three point jumper', 'Jump Shot', [20], { scoringPlay: true, scoreValue: 3, shootingPlay: true, pointsAttempted: 3 });
  if (fini) P(4, '0.0', '', 'End of Game', 'End Game', []);
  const cpt = (h, id, abbr, nom, sc) => ({ id, homeAway: h, score: String(sc), team: { id, abbreviation: abbr, displayName: nom }, linescores: [{ value: 9 }, { value: 0 }] });
  const ath = (ids, pts) => ids.map((i, k) => ({ athlete: { id: String(i), displayName: ATH[i], shortName: ATH[i] }, stats: ['20', '1-2', '0-0', '0-0', '0', '1', '1', '0', '0', '0', '0', '0', '+1', String(pts[k])] }));
  return { header: { id: '401', competitions: [{ competitors: [cpt('home', '2', 'BOS', 'Boston Celtics', hs), cpt('away', '18', 'NY', 'New York Knicks', as)],
    status: { period: 2, displayClock: '0:42', type: { state: etat, name: fini ? 'STATUS_FINAL' : 'STATUS_IN_PROGRESS', completed: fini } } }] },
  boxscore: { players: [{ team: { id: '18', abbreviation: 'NY' }, statistics: [{ labels: LABELS, athletes: ath([20, 21, 22], [7, 0, 0]) }] },
    { team: { id: '2', abbreviation: 'BOS' }, statistics: [{ labels: LABELS, athletes: ath([10, 11, 12], [3, 6, 0]) }] }] }, plays };
}

test('1079 : NBA — le résumé ESPN (« plays ») → le film', () => {
  const A = W.actionsNBA1079(nba());
  assert.equal(A.etat, 'live'); assert.equal(A.noms['10'], 'Jayson Tatum');
  const f = W.filmBasket1079(A.L, true, false);
  assert.equal(f.a, 9); assert.equal(f.b, 7); assert.equal(f.q, 2); assert.equal(f.t, '00:42');
  assert.deepEqual(trouve(f, 'p3').map(e => [e[4], e[9], e[6], e[7]]), [['Jayson Tatum', 'Jrue Holiday', 3, 0], ['Jalen Brunson', '', 9, 3], ['Jalen Brunson', '', 9, 7]]);
  assert.deepEqual(trouve(f, 'serie').map(e => [e[3], e[5]]), [['a', '9-0']]);
  assert.deepEqual(trouve(f, 'tm').map(e => e[3]), ['b']);                          // le temps mort de la télévision ne compte pas
  assert.deepEqual(trouve(f, 'tech').map(e => e[4]), ['Josh Hart']);               // la technique « 3 secondes » n'en est pas une
  assert.deepEqual(trouve(f, 'anti').map(e => [e[4], e[5]]), [['Jrue Holiday', '2']]);
  assert.deepEqual(trouve(f, 'disq').map(e => [e[4], e[5]]), [['Jrue Holiday', 'eject']]);
  assert.deepEqual(trouve(f, 'f5').map(e => [e[4], e[5]]), [['Mitchell Robinson', '5'], ['Mitchell Robinson', '6']]);
  assert.deepEqual(trouve(f, 'fq').map(e => [e[5], e[6], e[7]]), [['1', 9, 3]]);
  assert.deepEqual(trouve(f, 'ecart').map(e => [e[3], e[5]]), [['a', '+9']]);
  // contre, interception, passe : comptés pour les joueurs (pas de ligne hors fin serrée)
  const L = A.L;
  assert.ok(L.some(x => x.k === 'contre' && x.nom === 'Jayson Tatum' && x.c === 'a'));
  assert.ok(L.some(x => x.k === 'inter' && x.nom === 'Josh Hart' && x.c === 'b'));
  assert.ok(L.some(x => x.k === 'pas' && x.nom === 'Jrue Holiday'));
  assert.ok(!L.some(x => /substitution|jump/i.test(x.k)));
  const fin = W.actionsNBA1079(nba({ etat: 'post', fini: true }));
  assert.equal(fin.etat, 'fini');
  assert.equal(W.actionsNBA1079({ header: { competitions: [{ status: { type: { state: 'pre' } } }] } }).etat, 'pre');
  for (const x of [null, 'x', [], { plays: 'x' }, { plays: [null, { period: 'x' }] }]) { const r = W.actionsNBA1079(x); assert.ok(r === null || r.L.length === 0, JSON.stringify(x)); }
});

test('1079 : carte de la liste — meilleur marqueur (Boxscore, résumé NBA) et série en cours', () => {
  const box = { Stats: [
    { totr: { Points: 80 }, PlayersStats: [{ Player_ID: 'Q1 ', Player: 'PETROVIC, MARKO', Points: 12 }, { Player_ID: 'Q2', Player: 'ROSSI, DARIO', Points: 21 }] },
    { totr: { Points: 77 }, PlayersStats: [{ Player_ID: 'P1', Player: 'HEZONJA, MARIO', Points: 18 }, { Player_ID: 'P2', Player: 'DE COLO, NANDO', Points: 9 }, { Player_ID: 'X', Player: '', Points: 30 }] }] };
  assert.deepEqual(W.meilleursEurope1079(box, 77, 80), [['Hezonja', 18], ['Rossi', 21]]);   // la source donne l'extérieur d'abord : remis domicile / extérieur
  assert.deepEqual(W.meilleursEurope1079(box, 80, 77), [['Rossi', 21], ['Hezonja', 18]]);
  assert.equal(W.meilleursEurope1079({ Stats: [] }), null);
  assert.equal(W.meilleursEurope1079({ Stats: [{ PlayersStats: [] }, { PlayersStats: [{ Player: 'A, B', Points: 0 }] }] }), null);
  assert.deepEqual(W.meilleursNBA1079(nba()), [['Brown', 6], ['Brunson', 7]]);
  assert.deepEqual(W.serieEnCours1079([[0, 0], [2, 0], [5, 0], [5, 0], [7, 0], [9, 0]]), ['a', 9]);
  assert.equal(W.serieEnCours1079([[2, 0], [5, 0], [5, 2], [7, 2]]), null);
  assert.deepEqual(W.serieEnCours1079([[10, 2], [10, 5], [10, 7], [10, 10], ['x', null]]), ['b', 8]);
});

// ---------------------------------------------------------------- la route : une lecture par match et par période
const IDE = 'E2026_150', IDN = 'N2026_401';
// 1237 : les tirs placés de l'EuroLeague (api/Points) — COMPORTEMENT VOULU CHANGÉ : en Europe, deux lectures par période
// (jeu par jeu + tirs), lues ensemble ; en NBA, toujours une seule (le résumé ESPN porte les positions)
const POINTS = { Rows: [{ TEAM: 'PAR', ID_ACTION: '3FGM', COORD_X: -700, COORD_Y: 50 }, { TEAM: 'PAR', ID_ACTION: 'FTM', COORD_X: 0, COORD_Y: 0 }] };
function monde(debut, extra = {}) {
  return env({ 'site/algo/basket_libre.json': JSON.stringify({ matchs: [{ id: IDE, comp: 'E', debut, statut: 'a_venir', ...extra }, { id: 'E2026_999', debut: '2099-01-01T20:00Z' }] }),
    'site/algo/nba_libre.json': JSON.stringify({ matchs: [{ id: IDN, comp: 'N', debut, statut: 'a_venir', ...extra }] }) });
}
function fauxFetch(eu = europe({ live: true, fin: false }), espn = nba()) {
  const vus = [];
  const lire = async (u, o) => { vus.push([String(u), o && o.cf ? o.cf.cacheTtl : null, o && o.headers ? o.headers['User-Agent'] : null]); await new Promise(r => setTimeout(r, 5));
    return new Response(JSON.stringify(String(u).includes('PlayByPlay') ? eu : String(u).includes('/api/Points') ? POINTS : espn)); };
  return { vus, lire };
}
const U = id => new URL('https://gamesetalgo.com/basket/match.json?m=' + encodeURIComponent(id));

test('1079 : /basket/match.json — 200 demandes simultanées = UNE lecture du jeu par jeu par période (Europe et NBA)', async () => {
  W.FILMS_BASKET.clear();
  const t0 = Date.parse('2026-12-18T20:45:00Z'), E = monde('2026-12-18T19:45Z'), { vus, lire } = fauxFetch();
  const R = await Promise.all(Array.from({ length: 200 }, () => W.basketMatch(E, U(IDE), t0, lire, null)));
  assert.ok(R.every(r => r.status === 200));
  assert.deepEqual(vus.map(v => v.slice(0, 2)), [['https://live.euroleague.net/api/PlayByPlay?gamecode=150&seasoncode=E2026', 30],
    ['https://live.euroleague.net/api/Points?gamecode=150&seasoncode=E2026', 30]]);   // même hôte que le direct ; 1237 : + les tirs
  const j = await R[0].json();
  assert.equal(j.etat, 'live'); assert.equal(j.a, 47); assert.equal(j.b, 45);                          // pas de fin de match (EG) : en cours assert.ok(Array.isArray(j.ev) && j.ev.length > 20 && j.maj && j.nb);
  assert.equal(R[0].headers.get('Cache-Control'), 'public, max-age=30');
  await Promise.all(Array.from({ length: 50 }, () => W.basketMatch(E, U(IDE), t0 + 29e3, lire, null)));
  assert.equal(vus.length, 2);                                                                                   // même période : rien de plus
  await Promise.all(Array.from({ length: 200 }, () => W.basketMatch(E, U(IDE), t0 + 31e3, lire, null)));
  assert.equal(vus.length, 4);                                                                                   // période suivante : une lecture de plus (×2 : 1237)
  const RN = await Promise.all(Array.from({ length: 200 }, () => W.basketMatch(E, U(IDN), t0, lire, null)));
  assert.ok(RN.every(r => r.status === 200));
  assert.equal(vus.length, 5);
  assert.deepEqual(vus[4], [`${W.ESPN_NBA}/summary?event=401`, 30, 'Mozilla/5.0 (GameSetAlgo direct basket ; lecture seule)']);   // la même lecture que le direct NBA
  const jn = await RN[0].json();
  assert.equal(jn.etat, 'live'); assert.equal(jn.ev.find(e => e[2] === 'p3')[4], 'Jayson Tatum');
});

test('1079 : match terminé → 1 h de cache ; cache d\'arête demandé avant tout ; série en cours', async () => {
  W.FILMS_BASKET.clear();
  const t0 = Date.parse('2026-12-18T22:10:00Z'), { vus, lire } = fauxFetch(europe(), nba({ etat: 'post', fini: true }));
  const E = monde('2026-12-18T19:45Z', { statut: 'termine' });
  const r = await W.basketMatch(E, U(IDE), t0, lire, null);
  assert.equal(r.status, 200); const j = await r.json();
  assert.equal(j.etat, 'fini'); assert.equal(j.t, ''); assert.ok(!j.se);
  assert.equal(r.headers.get('Cache-Control'), 'public, max-age=3600');
  assert.equal(vus[0][1], 3600);                                                                                 // terminé d'après le site : 1 h à la source
  assert.equal(vus[1][1], 3600);                                                                                 // 1237 : les tirs aussi
  await W.basketMatch(E, U(IDE), t0 + 1800e3, lire, null);
  assert.equal(vus.length, 2);
  const rn = await W.basketMatch(E, U(IDN), t0, lire, null);
  assert.equal((await rn.json()).etat, 'fini'); assert.equal(vus[2][1], 3600);
  // le cache d'arête
  W.FILMS_BASKET.clear();
  const ranges = new Map(), cache = { match: async k => ranges.get(k) ? ranges.get(k).clone() : undefined, put: async (k, x) => { ranges.set(k, x); } };
  await W.basketMatch(E, U(IDE), t0, lire, cache);
  assert.deepEqual([...ranges.keys()], ['https://gamesetalgo.com/basket/match.json?m=' + IDE]);
  W.FILMS_BASKET.clear();
  const n = vus.length, r2 = await W.basketMatch(E, U(IDE), t0 + 1000, lire, cache);
  assert.equal(r2.status, 200); assert.equal(vus.length, n);                                                     // un autre isolat : le cache d'arête répond
  // en direct, une série en cours ≥ 8-0 est rendue (« se »)
  W.FILMS_BASKET.clear();
  const brut = europe({ live: true, fin: false }); brut.ForthQuarter = []; brut.ThirdQuarter = brut.ThirdQuarter.filter(e => e.PLAYTYPE !== 'EP');
  const f2 = fauxFetch(brut);
  const js = await (await W.basketMatch(monde('2026-12-18T19:45Z'), U(IDE), Date.parse('2026-12-18T20:45:00Z'), f2.lire, null)).json();
  assert.deepEqual(js.se, ['b', 36]);
});

test('1079 : refus — id mal formé, adresse du visiteur, match inconnu, pas commencé, trop ancien ; source en panne', async () => {
  W.FILMS_BASKET.clear();
  const t0 = Date.parse('2026-12-18T20:45:00Z'), E = monde('2026-12-18T19:45Z'), { vus, lire } = fauxFetch();
  for (const id of ['', 'E2026_150&gamecode=1', 'https://evil.example/x', 'X2026_1', 'E2026_12345', '../E2026_150']) {
    const r = await W.basketMatch(E, U(id), t0, lire, null);
    assert.equal(r.status, 400, id);
  }
  assert.equal((await W.basketMatch(E, U('E2026_151'), t0, lire, null)).status, 404);
  assert.equal((await W.basketMatch(E, U('E2026_999'), t0, lire, null)).status, 404);                          // pas commencé
  assert.equal((await W.basketMatch(E, U(IDE), Date.parse('2026-12-20T09:00:00Z'), lire, null)).status, 404);   // plus de 36 h après
  assert.equal(vus.length, 0);
  W.FILMS_BASKET.clear();
  const panne = async () => new Response('', { status: 503 });
  const r = await W.basketMatch(E, U(IDE), t0, panne, null);
  assert.equal(r.status, 502); assert.equal(r.headers.get('Cache-Control'), 'public, max-age=30');
});

test('1079 : /basket/direct.json garde sa forme et ajoute mm (et se) sans requête de plus', async () => {
  W.FILMS_BASKET.clear();
  const debut = new Date(Date.now() - 3600e3).toISOString();
  const box = { ByQuarter: [{ Quarter1: 20, Quarter2: 25 }, { Quarter1: 18, Quarter2: 27 }], Stats: [
    { totr: { Points: 45 }, PlayersStats: [{ Player_ID: 'P1', Player: 'HEZONJA, MARIO', Points: 18, IsPlaying: 1, Minutes: '15:00' }] },
    { totr: { Points: 45 }, PlayersStats: [{ Player_ID: 'Q2', Player: 'ROSSI, DARIO', Points: 21, IsPlaying: 0, Minutes: '17:30' }] }] };
  const objets = { 'site/algo/basket_libre.json': JSON.stringify({ matchs: [{ id: IDE, statut: 'a_venir', debut }] }), 'site/algo/nba_libre.json': JSON.stringify({ matchs: [{ id: IDN, statut: 'a_venir', debut }] }) };
  const vus = [], avant = globalThis.fetch;
  const brut = europe({ live: true, fin: false }); brut.ForthQuarter = []; brut.ThirdQuarter = brut.ThirdQuarter.filter(e => e.PLAYTYPE !== 'EP');
  globalThis.fetch = async (u) => { u = String(u); vus.push(u);
    if (u.includes('/Header?')) return new Response(JSON.stringify({ ScoreA: '45', ScoreB: '45', Quarter: '3', RemainingPartialTime: '04:10', Live: true }));
    if (u.includes('/Boxscore?')) return new Response(JSON.stringify(box));
    if (u.includes('/PlayByPlay?')) return new Response(JSON.stringify(brut));
    if (u.includes('summary?event=401')) return new Response(JSON.stringify(nba()));
    return new Response('', { status: 404 }); };
  try {
    let d = await (await W.basketDirect(env(objets))).json();
    assert.deepEqual(d.matchs[IDE].mm, [['Hezonja', 18], ['Rossi', 21]]); assert.equal(d.matchs[IDE].a, 45); assert.ok(d.matchs[IDE].joueurs.P1);
    assert.ok(!d.matchs[IDE].se);                                                                                // Europe : sans film lu, pas de série
    assert.deepEqual(d.matchs[IDN].mm, [['Brown', 6], ['Brunson', 7]]); assert.equal(d.matchs[IDN].a, 9);
    assert.ok(!d.matchs[IDN].se);                                                                                // la série 9-0 a été coupée
    assert.equal(vus.filter(u => u.includes('PlayByPlay')).length, 0);                                           // le direct ne lit jamais le jeu par jeu
    // le film vient d'être lu (une fiche ouverte) : la carte reçoit la série en cours, depuis la mémoire
    await W.basketMatch(env(objets), U(IDE), Date.now(), globalThis.fetch, null);
    const n = vus.length;
    d = await (await W.basketDirect(env(objets))).json();
    assert.deepEqual(d.matchs[IDE].se, ['b', 36]);
    assert.equal(vus.slice(n).filter(u => u.includes('PlayByPlay')).length, 0);
  } finally { globalThis.fetch = avant; }
});

test('1079 : la route passe par le worker (public, sans compte)', async () => {
  W.FILMS_BASKET.clear();
  const debut = new Date(Date.now() - 80 * 60e3).toISOString();
  const libre = JSON.stringify({ matchs: [{ id: IDN, comp: 'N', debut, statut: 'a_venir' }] });
  const vus = [], avant = globalThis.fetch;
  globalThis.fetch = async (u) => { vus.push(String(u)); return new Response(JSON.stringify(nba())); };
  try {
    const r = await worker.fetch(new Request('https://gamesetalgo.com/basket/match.json?m=' + IDN), env({ 'site/algo/nba_libre.json': libre }), { waitUntil() {} });
    assert.equal(r.status, 200); const j = await r.json();
    assert.equal(j.etat, 'live'); assert.ok(j.ev.length > 5);
    assert.deepEqual(vus, [`${W.ESPN_NBA}/summary?event=401`]);
    const r2 = await worker.fetch(new Request('https://gamesetalgo.com/basket/match.json?m=https%3A%2F%2Fevil.example'), env({ 'site/algo/nba_libre.json': libre }), { waitUntil() {} });
    assert.equal(r2.status, 400); assert.equal(vus.length, 1);
  } finally { globalThis.fetch = avant; }
});

test('1235 : le déroulé du match (séries, temps en tête, écarts, changements de leader)', () => {
  const f = W.filmBasket1079(W.actionsEurope1079(europe()).L, false, true);
  assert.ok(f.dr);
  assert.equal(f.dr.serie.a, 22); assert.equal(f.dr.serie.b, 36);          // la plus grosse des séries du film (18-0 puis 22-0)
  assert.equal(f.dr.ecart.a, 18); assert.equal(f.dr.ecart.b, 18);
  assert.equal(f.dr.lead, f.nb.lead); assert.equal(f.dr.egal, f.nb.egal);
  assert.ok(f.dr.tete.a > 0 && f.dr.tete.b > 0 && f.dr.tete.a + f.dr.tete.b <= 4 * 600 + 300);
  // à la main : 'a' mène de 00:00 à 05:00 du 1er quart (300 s), puis 'b' jusqu'à la fin du quart (300 s)
  const L = [{ k: 'p2', q: 1, t: '10:00', c: 'a', pts: 2, id: 'x' }, { k: 'p2', q: 1, t: '05:00', c: 'b', pts: 3, id: 'y' }, { k: 'finq', q: 1, t: '00:00' }];
  const g = W.filmBasket1079(L, false, false);
  assert.deepEqual(g.dr.tete, { a: 300, b: 300 }); assert.equal(g.dr.lead, 1); assert.deepEqual(g.dr.ecart, { a: 2, b: 1 });
});

test('1237 : tirs placés — Europe (api/Points) et NBA (coordonnées ESPN), le déroulé et les tirs dans la réponse', async () => {
  assert.deepEqual(W.tirsEurope1237({ Rows: [{ TEAM: 'PAR', ID_ACTION: '3FGM', COORD_X: -700, COORD_Y: 50, ID_PLAYER: 'P1 ' }, { team: 'MAD', player: 'DOE, JOHN', id_action: '2fga', coord_x: '10', coord_y: '20' },
    { TEAM: 'PAR', ID_ACTION: 'FTA', COORD_X: 0, COORD_Y: 0 }, { TEAM: 'XXX', ID_ACTION: '2FGM', COORD_X: 0, COORD_Y: 0 }, { TEAM: 'PAR', ID_ACTION: '2FGM', COORD_X: 'a', COORD_Y: 0 }, null] }, 'PAR', 'MAD', { P1: 'Mario Hezonja' }),
    [['a', -700, 50, 3, 1, 'Mario Hezonja'], ['b', 10, 20, 2, 0, 'John Doe']]);
  assert.equal(W.tirsEurope1237(null, 'A', 'B'), null); assert.equal(W.tirsEurope1237({ x: 1 }, 'A', 'B'), null);
  const j = { header: { competitions: [{ competitors: [{ homeAway: 'home', team: { id: '1' } }, { homeAway: 'away', team: { id: '2' } }], status: { type: { state: 'in' } } }] },
    plays: [{ period: { number: 1 }, clock: { displayValue: '11:00' }, team: { id: '1' }, shootingPlay: true, scoringPlay: true, scoreValue: 3, pointsAttempted: 3, coordinate: { x: 2, y: 3 }, type: { text: 'Jump Shot' }, text: 'x makes three point', homeScore: 3, awayScore: 0 },
      { period: { number: 1 }, clock: { displayValue: '10:40' }, team: { id: '2' }, shootingPlay: true, scoringPlay: false, pointsAttempted: 2, coordinate: { x: 25.04, y: 7 }, type: { text: 'Layup' }, text: 'y misses layup' },
      { period: { number: 1 }, clock: { displayValue: '10:30' }, team: { id: '2' }, shootingPlay: true, scoringPlay: true, scoreValue: 1, coordinate: { x: -214748340, y: -214748365 }, type: { text: 'Free Throw 1 of 2' }, text: 'y makes free throw' }] };
  assert.deepEqual(W.actionsNBA1079(j).T, [['a', 2, 3, 3, 1, ''], ['b', 25, 7, 2, 0, '']]);
  W.FILMS_BASKET.clear();
  const { lire } = fauxFetch(), jr = await (await W.basketMatch(monde('2026-12-18T19:45Z'), U(IDE), Date.parse('2026-12-18T20:45:00Z'), lire, null)).json();
  assert.ok(jr.dr && jr.dr.serie && jr.dr.tete && jr.dr.ecart);                                             // 1235 : le déroulé arrive bien au site
  assert.ok(Array.isArray(jr.ti) && jr.ti.every(t => t.length === 6 && ['a', 'b'].includes(t[0])));
  W.FILMS_BASKET.clear();
  const panne = async (u, o) => String(u).includes('/api/Points') ? new Response('', { status: 500 }) : lire(u, o);
  const jp = await (await W.basketMatch(monde('2026-12-18T19:45Z'), U(IDE), Date.parse('2026-12-18T20:45:00Z'), panne, null)).json();
  assert.equal(jp.etat, 'live'); assert.ok(!jp.ti);                                                         // tirs en panne : le film reste
  W.FILMS_BASKET.clear();
  const jet = async (u, o) => { if (String(u).includes('/api/Points')) throw new Error('x'); return lire(u, o); };
  assert.equal((await W.basketMatch(monde('2026-12-18T19:45Z'), U(IDE), Date.parse('2026-12-18T20:45:00Z'), jet, null)).status, 200);
});
