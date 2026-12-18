// Paquet 1077 (18/12/2026, Lucas : « Est-ce que l'on peut avoir en direct les buteurs et passeurs ? Cartons etc. Les
// stats ? ») — la feuille d'un match de foot en direct : /foot/match.json?m=<id du site> (chronologie, statistiques,
// compositions relues sur le résumé public du match), les buts du tableau pour la carte de la liste (clé « bu »).
// Sans réseau : fetch est remplacé ; les formes sont celles des réponses ESPN (summary?event= : header, keyEvents,
// boxscore, rosters ; scoreboard : competitions[].details). À lancer avec : node --test workers/algo/test_foot_direct_1077.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as W from './worker.js';

const worker = W.default;
function env(objets = {}) {
  return { COFFRE: { get: async (k) => k in objets ? { size: objets[k].length, body: objets[k], text: async () => objets[k], json: async () => JSON.parse(objets[k]) } : null } };
}
const ID = 'I1:2026-12-18:Frosinone:Lazio';
const cpt = (score = ['2', '6'], state = 'in', detail = "88'") => ({ id: '704512', date: '2026-12-18T19:45Z',
  status: { displayClock: detail, period: 2, type: { name: 'STATUS_SECOND_HALF', state, completed: state === 'post', detail, shortDetail: detail } },
  competitors: [{ id: '2999', homeAway: 'home', score: score[0], team: { id: '2999', displayName: 'Frosinone' } },
    { id: '112', homeAway: 'away', score: score[1], team: { id: '112', displayName: 'Lazio' } }] });
const ke = (id, text, type, minute, equipe, noms, extra = {}) => ({ id, type: { id: '0', text, type }, clock: { value: 0, displayValue: minute },
  team: equipe ? { id: equipe } : undefined, participants: noms.map(n => ({ athlete: { displayName: n } })), scoringPlay: false, ...extra });
const RESUME = {
  header: { id: '704512', competitions: [cpt()] },
  keyEvents: [
    ke('1', 'Kickoff', 'kickoff', "0'", null, []),
    ke('2', 'Goal', 'goal', "12'", '112', ['Taty Castellanos', 'Mattia Zaccagni'], { scoringPlay: true }),
    ke('3', 'Goal', 'goal', "20'", '2999', ['Matías Soulé'], { scoringPlay: true, text: 'Goal! Frosinone 1, Lazio 1. Matías Soulé (Frosinone) left footed shot. Assisted by Luca Mazzitelli following a fast break.' }),
    ke('4', 'Yellow Card', 'yellow-card', "27'", '2999', ['Ilario Monterisi']),
    ke('5', 'Goal - Header', 'goal---header', "33'", '112', ['Mattéo Guendouzi', 'Gustav Isaksen'], { scoringPlay: true }),
    ke('6', 'Penalty - Scored', 'penalty---scored', "41'", '112', ['Taty Castellanos'], { scoringPlay: true }),
    ke('7', 'Own Goal', 'own-goal', "45'+2'", '112', ['Ilario Monterisi'], { scoringPlay: true }),
    ke('8', 'Halftime', 'halftime', "45'", null, []),
    ke('9', 'Substitution', 'substitution', "46'", '2999', ['Kaio Jorge', 'Marvin Çuni'], { text: 'Substitution, Frosinone. Kaio Jorge replaces Marvin Çuni.' }),
    ke('10', 'Goal', 'goal', "54'", '112', ['Taty Castellanos', 'Mattia Zaccagni'], { scoringPlay: true }),
    ke('11', 'VAR - Goal Disallowed', 'var', "58'", '2999', ['Kaio Jorge']),
    ke('12', 'Goal', 'goal', "65'", '2999', ['Kaio Jorge', 'Matías Soulé'], { scoringPlay: true }),
    ke('13', 'Penalty - Missed', 'penalty---missed', "70'", '2999', ['Matías Soulé']),
    ke('14', 'Yellow Card', 'yellow-card', "74'", '2999', ['Ilario Monterisi']),
    ke('15', 'Red Card', 'red-card', "74'", '2999', ['Ilario Monterisi']),
    ke('16', 'Goal', 'goal', "80'", '112', ['Pedro'], { scoringPlay: true }),
    ke('17', 'Substitution', 'substitution', "84'", '112', ['Tijjani Noslin', 'Taty Castellanos'])],
  boxscore: { teams: [   // l'ordre de la source n'est pas garanti : le côté vient de l'identifiant de l'équipe
    { team: { id: '112' }, statistics: [{ name: 'possessionPct', displayValue: '58.8' }, { name: 'totalShots', displayValue: '17' }, { name: 'shotsOnTarget', displayValue: '9' },
      { name: 'wonCorners', displayValue: '6' }, { name: 'foulsCommitted', displayValue: '11' }, { name: 'totalPasses', displayValue: '512' }, { name: 'accuratePasses', displayValue: '457' },
      { name: 'passPct', displayValue: '0.9' }, { name: 'saves', displayValue: '2' }] },
    { team: { id: '2999' }, statistics: [{ name: 'possessionPct', displayValue: '41.2' }, { name: 'totalShots', displayValue: '9' }, { name: 'shotsOnTarget', displayValue: '4' },
      { name: 'wonCorners', displayValue: '4' }, { name: 'foulsCommitted', displayValue: '14' }, { name: 'totalPasses', displayValue: '356' }, { name: 'accuratePasses', displayValue: '289' }] }] },
  rosters: [{ homeAway: 'home', formation: '4-4-2', team: { id: '2999' }, roster: Array.from({ length: 11 }, (_, i) => ({ starter: true, jersey: String(i + 1), formationPlace: String(i + 1), athlete: { displayName: i === 2 ? 'Ilario Monterisi' : `Joueur ${i + 1}` }, position: { abbreviation: 'M' } })) }] };
const TABLEAU = { events: [{ id: '704512', date: '2026-12-18T19:45Z', competitions: [{ ...cpt(), details: [
  { type: { id: '70', text: 'Goal' }, clock: { displayValue: "12'" }, team: { id: '112' }, scoringPlay: true, redCard: false, yellowCard: false, penaltyKick: false, ownGoal: false, shootout: false, athletesInvolved: [{ displayName: 'Taty Castellanos' }] },
  { type: { id: '94', text: 'Yellow Card' }, clock: { displayValue: "27'" }, team: { id: '2999' }, scoringPlay: false, yellowCard: true, athletesInvolved: [{ displayName: 'Ilario Monterisi' }] },
  { type: { id: '98', text: 'Penalty - Scored' }, clock: { displayValue: "41'" }, team: { id: '112' }, scoringPlay: true, penaltyKick: true, athletesInvolved: [{ displayName: 'Taty Castellanos' }] },
  { type: { id: '93', text: 'Red Card' }, clock: { displayValue: "74'" }, team: { id: '2999' }, scoringPlay: false, redCard: true, athletesInvolved: [{ displayName: 'Ilario Monterisi' }] },
  { type: { id: '70', text: 'Goal' }, clock: { displayValue: "90'+1'" }, team: { id: '2999' }, scoringPlay: true, shootout: true, athletesInvolved: [{ displayName: 'Tir au but' }] }] }] }] };
const NOMS = { I1: { Frosinone: 'Frosinone', Lazio: 'Lazio' } };

test('1077 : le résumé ESPN → chronologie, mi-temps, statistiques, compositions', () => {
  const f = W.lireResumeFoot(RESUME);
  assert.equal(f.etat, 'live'); assert.equal(f.detail, "88'"); assert.equal(f.a, 2); assert.equal(f.b, 6);
  const types = f.ev.map(e => e[1]);
  assert.deepEqual(types, ['but', 'but', 'jaune', 'but', 'pen', 'csc', 'mt', 'remp', 'but', 'var', 'but', 'penrate', 'jaune2', 'but', 'remp']);   // coup d'envoi ignoré, rouge en double retiré
  assert.deepEqual(f.ev[0], ["12'", 'but', 'ext', 'Taty Castellanos', 'Mattia Zaccagni']);
  assert.deepEqual(f.ev[1], ["20'", 'but', 'dom', 'Matías Soulé', 'Luca Mazzitelli']);                        // passeur lu dans le texte, accents gardés
  assert.deepEqual(f.ev[5], ["45'+2'", 'csc', 'ext', 'Ilario Monterisi', '']);
  assert.deepEqual(f.ev[6], ["45'", 'mt', '', '', '1-4']); assert.deepEqual(f.mt, [1, 4]);
  assert.deepEqual(f.ev[7], ["46'", 'remp', 'dom', 'Kaio Jorge', 'Marvin Çuni']);
  assert.deepEqual(f.ev[9], ["58'", 'var', 'dom', 'Kaio Jorge', 'refuse']);
  assert.deepEqual(f.ev[12], ["74'", 'jaune2', 'dom', 'Ilario Monterisi', '']);
  assert.deepEqual(f.ev[14], ["84'", 'remp', 'ext', 'Tijjani Noslin', 'Taty Castellanos']);                   // sans texte : participants (entrant, sortant)
  assert.deepEqual(f.st.possession, [41.2, 58.8]); assert.deepEqual(f.st.tirs, [9, 17]); assert.deepEqual(f.st.passes_reussies, [289, 457]);
  assert.ok(!('arrets' in f.st));                                                                              // une statistique d'un seul côté : rien
  assert.equal(f.compo.dom.sys, '4-4-2'); assert.equal(f.compo.dom.onze[2][1], 'Ilario Monterisi'); assert.ok(!f.compo.ext);
  for (const brut of [null, {}, [], 'x', { header: { competitions: [null] } }, { keyEvents: 'x', boxscore: { teams: [null, { statistics: 'x' }] } }]) {
    const v = W.lireResumeFoot(brut);
    assert.ok(Array.isArray(v.ev) && v.ev.length === 0 && !v.st && !v.compo, JSON.stringify(brut));
  }
  const avant = W.lireResumeFoot({ ...RESUME, header: { competitions: [cpt(['0', '0'], 'pre', '20:45')] } });
  assert.equal(avant.etat, 'pre'); assert.deepEqual(avant.ev, []); assert.ok(!avant.st);
});

test('1077 : contre son camp — le côté est vérifié avec le score (jamais deviné)', () => {
  const cotes = { 1: 'dom', 2: 'ext' };
  const L = [W.evenementFoot({ type: { text: 'Own Goal' }, clock: { displayValue: "9'" }, team: { id: '1' }, scoringPlay: true, ownGoal: true, athletesInvolved: [{ displayName: 'Défenseur Dom' }] }, cotes)];
  assert.deepEqual(W.finirEvenementsFoot(L.map(e => [...e]), 0, 1)[0].slice(0, 3), ["9'", 'csc', 'ext']);      // attribué au camp du joueur : inversé, le score colle
  assert.deepEqual(W.finirEvenementsFoot(L.map(e => [...e]), 1, 0)[0].slice(0, 3), ["9'", 'csc', 'dom']);      // déjà juste : gardé
  assert.deepEqual(W.finirEvenementsFoot(L.map(e => [...e]), 3, 3)[0].slice(0, 3), ["9'", 'csc', 'dom']);      // le score ne tranche pas : gardé tel quel
  assert.equal(W.evenementFoot({ type: { text: 'Goal Kick' }, clock: { displayValue: "3'" } }, cotes), null);
  assert.equal(W.evenementFoot({ type: { text: 'Goal' }, shootout: true, scoringPlay: true }, cotes), null);
});

test('1077 : le tableau donne les buts et les rouges de la carte (sans requête de plus)', () => {
  const ids = {};
  const o = W.lireTableauFoot(TABLEAU, 'I1', NOMS, ids);
  assert.deepEqual(o[ID].bu, [["12'", 'but', 'ext', 'Taty Castellanos'], ["41'", 'pen', 'ext', 'Taty Castellanos'], ["74'", 'rouge', 'dom', 'Ilario Monterisi']]);
  assert.deepEqual(ids, { [ID]: '704512' });
  const sans = W.lireTableauFoot({ events: [{ ...TABLEAU.events[0], competitions: [cpt()] }] }, 'I1', NOMS);
  assert.deepEqual(sans[ID], { a: 2, b: 6, etat: 'live', detail: "88'" });                                     // pas de « details » : la forme d'avant
});

function monde(debut, extra = {}) {
  const libre = JSON.stringify({ matchs: [{ id: ID, div: 'I1', debut, dom: 'Frosinone', ext: 'Lazio', ...extra }, { id: 'I1:2099-01-01:A:B', div: 'I1', debut: '2099-01-01T20:00Z' }] });
  return env({ 'site/algo/foot_libre.json': libre, 'site/algo/foot_noms.json': JSON.stringify(NOMS) });
}
function fauxFetch(resume = RESUME) {
  const vus = [];
  const lire = async (u, o) => { vus.push([String(u), o && o.cf ? o.cf.cacheTtl : null]); await new Promise(r => setTimeout(r, 5));
    return new Response(JSON.stringify(String(u).includes('/summary?event=') ? resume : TABLEAU)); };
  return { vus, lire };
}
const U = (id = ID) => new URL('https://gamesetalgo.com/foot/match.json?m=' + encodeURIComponent(id));

test('1077 : /foot/match.json — 200 demandes simultanées = UNE lecture du tableau et UNE du résumé par période', async () => {
  W.FEUILLES_FOOT.clear();
  const t0 = Date.parse('2026-12-18T21:13:00Z'), E = monde('2026-12-18T19:45Z'), { vus, lire } = fauxFetch();
  const R = await Promise.all(Array.from({ length: 200 }, () => W.footMatch(E, U(), t0, lire, null)));
  assert.ok(R.every(r => r.status === 200));
  assert.deepEqual(vus, [[`${W.ESPN_FOOT}/ita.1/scoreboard`, 30], [`${W.ESPN_FOOT}/ita.1/summary?event=704512`, 30]]);   // le même tableau que /foot/direct.json (même cache)
  const j = await R[0].json();
  assert.equal(j.etat, 'live'); assert.equal(j.ev[0][3], 'Taty Castellanos'); assert.ok(j.st && j.compo && j.maj);
  assert.equal(R[0].headers.get('Cache-Control'), 'public, max-age=30');
  await Promise.all(Array.from({ length: 50 }, () => W.footMatch(E, U(), t0 + 29e3, lire, null)));
  assert.equal(vus.length, 2);                                                                                  // même période : rien de plus
  await Promise.all(Array.from({ length: 50 }, () => W.footMatch(E, U(), t0 + 31e3, lire, null)));
  assert.equal(vus.length, 4);                                                                                  // période suivante : une lecture de plus (tableau + résumé)
});

test('1077 : match terminé → 1 h de cache ; identifiant de source (1009) → pas de tableau', async () => {
  W.FEUILLES_FOOT.clear();
  const fini = { ...RESUME, header: { competitions: [cpt(['2', '6'], 'post', 'FT')] } };
  const t0 = Date.parse('2026-12-18T22:10:00Z'), E = monde('2026-12-18T19:45Z', { espn: ['ita.1', '704512'] }), { vus, lire } = fauxFetch(fini);
  const r = await W.footMatch(E, U(), t0, lire, null);
  assert.equal(r.status, 200); assert.equal((await r.json()).etat, 'fini');
  assert.deepEqual(vus, [[`${W.ESPN_FOOT}/ita.1/summary?event=704512`, 30]]);                                   // moins de 3 h après le coup d'envoi : 30 s à la source
  assert.equal(r.headers.get('Cache-Control'), 'public, max-age=3600');
  await W.footMatch(E, U(), t0 + 1800e3, lire, null);
  assert.equal(vus.length, 1);                                                                                  // terminé : gardé 1 h
  W.FEUILLES_FOOT.clear();
  await W.footMatch(E, U(), Date.parse('2026-12-19T09:00:00Z'), lire, null);
  assert.deepEqual(vus[1], [`${W.ESPN_FOOT}/ita.1/summary?event=704512`, 3600]);                                 // le lendemain : 1 h à la source aussi
});

test('1077 : le cache d\'arête est demandé avant tout, puis rempli', async () => {
  W.FEUILLES_FOOT.clear();
  const ranges = new Map(), cache = { match: async k => ranges.get(k) ? ranges.get(k).clone() : undefined, put: async (k, r) => { ranges.set(k, r); } };
  const t0 = Date.parse('2026-12-18T21:13:00Z'), E = monde('2026-12-18T19:45Z'), { vus, lire } = fauxFetch();
  const r1 = await W.footMatch(E, U(), t0, lire, cache);
  assert.equal(r1.status, 200);
  assert.deepEqual([...ranges.keys()], ['https://gamesetalgo.com/foot/match.json?m=' + encodeURIComponent(ID)]);
  W.FEUILLES_FOOT.clear();                                                                                      // un autre isolat : le cache d'arête répond
  const r2 = await W.footMatch(E, U(), t0 + 1000, lire, cache);
  assert.equal(r2.status, 200); assert.equal(vus.length, 2); assert.equal((await r2.json()).ev.length, 15);
});

test('1077 : refus — id mal formé, match inconnu, pas commencé, non rattaché ; jamais d\'adresse du visiteur', async () => {
  W.FEUILLES_FOOT.clear();
  const t0 = Date.parse('2026-12-18T21:13:00Z'), { vus, lire } = fauxFetch();
  assert.equal((await W.footMatch(monde('2026-12-18T19:45Z'), new URL('https://gamesetalgo.com/foot/match.json'), t0, lire, null)).status, 400);
  assert.equal((await W.footMatch(monde('2026-12-18T19:45Z'), U('https://evil.example/x'), t0, lire, null)).status, 400);
  assert.equal((await W.footMatch(monde('2026-12-18T19:45Z'), U('I1:2026-12-18:Inconnu:Lazio'), t0, lire, null)).status, 404);
  assert.equal((await W.footMatch(monde('2026-12-18T19:45Z'), U('I1:2099-01-01:A:B'), t0, lire, null)).status, 404);     // pas commencé
  assert.equal(vus.length, 0);
  W.FEUILLES_FOOT.clear();
  const autresNoms = env({ 'site/algo/foot_libre.json': JSON.stringify({ matchs: [{ id: ID, div: 'I1', debut: '2026-12-18T19:45Z' }] }), 'site/algo/foot_noms.json': JSON.stringify({ I1: {} }) });
  const r = await W.footMatch(autresNoms, U(), t0, lire, null);
  assert.equal(r.status, 404); assert.deepEqual(vus.map(v => v[0]), [`${W.ESPN_FOOT}/ita.1/scoreboard`]);            // non rattaché : pas de résumé
});

test('1077 : la route passe par le worker (public, sans compte)', async () => {
  W.FEUILLES_FOOT.clear();
  const debut = new Date(Date.now() - 80 * 60e3).toISOString().slice(0, 16) + 'Z';
  const id = `I1:${W.jourLondres(debut)}:Frosinone:Lazio`;
  const libre = JSON.stringify({ matchs: [{ id, div: 'I1', debut, espn: ['ita.1', '704512'] }] });
  const vus = [], avant = globalThis.fetch;
  globalThis.fetch = async (u) => { vus.push(String(u)); return new Response(JSON.stringify(RESUME)); };
  try {
    const r = await worker.fetch(new Request('https://gamesetalgo.com/foot/match.json?m=' + encodeURIComponent(id)), env({ 'site/algo/foot_libre.json': libre }), { waitUntil() {} });
    assert.equal(r.status, 200); assert.equal((await r.json()).ev[1][3], 'Matías Soulé');
    assert.deepEqual(vus, [`${W.ESPN_FOOT}/ita.1/summary?event=704512`]);
  } finally { globalThis.fetch = avant; }
});
