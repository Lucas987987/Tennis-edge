// Paquet 786 (08/12/2026, Lucas : « plus de détail sur le match en live ») — la feuille de match en direct.
import test from 'node:test';
import assert from 'node:assert/strict';
import { lireFeuilleBasket, minutesDecimales, CHAMPS_FEUILLE, basketDirect } from './worker.js';

const ligne = (id, pts, jouant, fautes = 0) => ({ Player_ID: id + '   ', IsPlaying: jouant, Minutes: '12:30', Points: pts, FoulsCommited: fautes, Valuation: pts });
const feuille = (a, b) => ({
  ByQuarter: [{ Team: 'A', Quarter1: 20, Quarter2: 15, Quarter3: 0, Quarter4: 0 }, { Team: 'B', Quarter1: 18, Quarter2: 22, Quarter3: 0, Quarter4: 0 }],
  Stats: [
    { totr: { Points: a, Assistances: 9 }, PlayersStats: [1, 2, 3, 4, 5, 6].map(i => ligne('PA' + i, i, i <= 5 ? 1 : 0, i === 1 ? 4 : 0)) },
    { totr: { Points: b, Assistances: 7 }, PlayersStats: [1, 2, 3, 4, 5, 6].map(i => ligne('PB' + i, i, 1)) }]
});

test('minutes en décimal', () => {
  assert.equal(minutesDecimales('12:30'), 12.5);
  assert.equal(minutesDecimales(''), 0);
  assert.equal(CHAMPS_FEUILLE.length, 17);
});

test('feuille : quarts, totaux, joueurs dans l\'ordre des stats du site', () => {
  const f = lireFeuilleBasket(feuille(35, 40), 35, 40);
  assert.deepEqual(f.quarts, [[20, 18], [15, 22], [0, 0], [0, 0]]);
  assert.equal(f.eq[0][0], 35);
  assert.equal(f.eq[0][10], 9);                         // passes
  const j = f.joueurs.PA1;
  assert.equal(j.length, 19);
  assert.equal(j[0], 12.5);                             // minutes
  assert.equal(j[1], 1);                                // points
  assert.equal(j[15], 4);                               // fautes
  assert.equal(j[18], 1);                               // sur le terrain (équipe à 5 exactement)
  assert.equal(f.joueurs.PA6[18], 0);
  assert.equal(f.joueurs.PB1[18], 0);                   // 6 marqués « en jeu » : on n'affiche rien
});

test('feuille : remise dans l\'ordre domicile / extérieur', () => {
  const f = lireFeuilleBasket(feuille(40, 35), 35, 40);  // la source donne l'extérieur d'abord
  assert.equal(f.eq[0][0], 35);
  assert.deepEqual(f.quarts[0], [18, 20]);
});

test('feuille illisible : rien', () => {
  assert.equal(lireFeuilleBasket(null), null);
  assert.equal(lireFeuilleBasket({ Stats: [] }), null);
});

test('direct : en-tête + feuille, et le score seul si la feuille manque', async () => {
  const debut = new Date(Date.now() - 3600e3).toISOString();
  const doc = { matchs: [{ id: 'E2026_150', statut: 'a_venir', debut }, { id: 'U2026_90', statut: 'a_venir', debut }] };
  const txt = JSON.stringify(doc), env = { COFFRE: { get: async () => ({ size: txt.length, body: new Response(txt).body }) } };
  const avant = globalThis.fetch;
  globalThis.fetch = async (u) => {
    if (u.includes('Header')) return new Response(JSON.stringify({ ScoreA: '35', ScoreB: '40', Quarter: '3', RemainingPartialTime: '05:57', Live: true }));
    if (u.includes('Boxscore') && u.includes('E2026')) return new Response(JSON.stringify(feuille(35, 40)));
    return new Response('', { status: 500 });
  };
  try {
    const r = await (await basketDirect(env)).json();
    assert.equal(r.matchs.E2026_150.a, 35);
    assert.ok(r.matchs.E2026_150.joueurs.PA1);
    assert.equal(r.matchs.U2026_90.b, 40);
    assert.equal(r.matchs.U2026_90.joueurs, undefined);
  } finally { globalThis.fetch = avant; }
});
