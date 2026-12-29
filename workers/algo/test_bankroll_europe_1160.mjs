// Paquet 1160 (Lucas : « Problème Euroleague ») — les joueurs de l'EuroLeague et de l'EuroCup dans la liste des matchs de la
// bankroll, la lecture d'un ticket « Moustapha Fall − de 2,5 points », la table de la compétition du match. Horloge FIXÉE.
import test from 'node:test';
import assert from 'node:assert/strict';
import * as B from './bankroll.js';

const T0 = Date.parse('2026-12-29T12:54:00Z');
const QE = { points: { loi: 'empirique', table: [[2, 0.9, 0.6, 0.3, 0.1], [12, 1, 1, 1, 1, 1, 1, 1, 1, 0.9, 0.8, 0.6, 0.5, 0.4, 0.3]] } };
const EUROPE = {
  equipes: { 'E:ULK': { nom: 'FENERBAHCE TARFIN ISTANBUL' }, 'E:PAN': { nom: 'PANATHINAIKOS AKTOR ATHENS' } },
  questions_comp: { E: QE },
  matchs: [{ id: 'E2026_200', comp: 'E', debut: '2026-12-29T18:45Z', statut: 'a_venir', p_dom: 58,
    dom: { code: 'ULK', nom: 'FENERBAHCE TARFIN ISTANBUL' }, ext: { code: 'PAN', nom: 'PANATHINAIKOS AKTOR ATHENS' },
    joueurs: { dom: [{ id: 'E:P1', nom: 'FALL, MOUSTAPHA', s: { points: [5.1, 1, 10, 1] } }],
               ext: [{ id: 'E:P2', nom: 'ROGKAVOPOULOS, NIKOLAOS', s: { points: [8.2, 3, 14, 1] } }] } }] };
const D = { tennis: null, foot: null, nba: null, europe: EUROPE };

test('1160 : joueurs de l’EuroLeague dans la liste, noms remis à l’endroit', () => {
  const L = B.catalogueBankroll(D, T0);
  assert.equal(L.length, 1);
  assert.equal(L[0].comp, 'EuroLeague');
  assert.equal(L[0].nba, true, 'le choix « Joueur » est proposé');
  assert.deepEqual(L[0].joueurs.map((j) => j.nom), ['Moustapha Fall', 'Nikolaos Rogkavopoulos']);
});

test('1161 : toute la rotation (au-delà de 12), classée par nom', () => {
  const ext = [...Array(14)].map((_, k) => ({ id: `E:Q${k}`, nom: `JOUEUR${String.fromCharCode(90 - k)}, PRENOM`, s: {} })).concat([{ id: 'E:P1', nom: 'FALL, MOUSTAPHA', s: {} }]);
  const D2 = { ...D, europe: { ...EUROPE, matchs: [{ ...EUROPE.matchs[0], joueurs: { dom: [], ext } }] } };
  const J = B.catalogueBankroll(D2, T0)[0].joueurs;
  assert.equal(J.length, 15);
  assert.equal(J[0].nom, 'Moustapha Fall');
  assert.ok(J.every((j) => j.camp === 1));
});

test('1160 : le ticket Fenerbahce – Panathinaikos est lu (joueur, statistique, ligne)', () => {
  const L = B.catalogueBankroll(D, T0).map((m) => ({ s: m.s, id: m.id, a: m.a, b: m.b, debut: m.debut, joueurs: m.joueurs }));
  const r = B.lireTicketTexte('Fenerbahce Ulker - Panathinaikos\nMoustapha Fall - de 2,5\nNombre de points du joueur (+/-)\n1,60', L);
  assert.deepEqual(r.selections.map((x) => [x.id, x.m, x.j, x.stat, x.sens, x.ligne]), [['E2026_200', 'joueur', 'E:P1', 'points', -1, 2.5]]);
  assert.equal(r.cote, 1.6);
  const r2 = B.lireTicketTexte('Fenerbahce Ulker - Panathinaikos\nNikolaos Rogkavopoulos - de 8,5\nNombre de points du joueur (+/-)\n1,65', L);
  assert.deepEqual(r2.selections.map((x) => [x.j, x.ligne]), [['E:P2', 8.5]]);
  // match reconnu sans pari compris : il est signalé
  const r3 = B.lireTicketTexte('Fenerbahce Ulker - Panathinaikos\nEcart final + de 10,5\n2,10', L);
  assert.deepEqual([r3.selections.length, r3.matchs], [0, [0]]);
});

test('1160 : la cote plausible prend la table de la compétition du match', () => {
  const M = B.indexMatchs(D);
  const x = { s: 'basket', id: 'E2026_200', m: 'joueur', j: 'E:P1', camp: 0, stat: 'points', sens: -1, ligne: 2.5 };
  const avec = B.plafondCote([x], M, { parComp: { N: {}, E: QE, U: {} } });
  const sans = B.plafondCote([x], M, { parComp: { N: {}, E: {}, U: {} } });
  assert.ok(avec > 0 && avec !== sans, `${avec} / ${sans}`);
});
