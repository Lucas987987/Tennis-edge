// Paquet 1122 (24/12/2026, Lucas : « le post X avec les matchs du jour de foot », comme le basket) — le bouton
// « Post X · matchs du jour » de /foot (administrateur) : même forme que le basket, pronostics publiés seulement.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const H = fs.readFileSync(new URL('../../algo/foot.html', import.meta.url), 'utf8');
const bloc = H.slice(H.indexOf('1122 : post X des matchs du jour (administrateur) */') + 52, H.indexOf('/* 1122-fin */'));
const vu = H.slice(H.indexOf('function vuJuste(m) {'), H.indexOf('function carte(m) {'));

function page(matchs, maintenant, { admin = true, comp = '' } = {}) {
  class Faux extends Date { constructor(...a) { super(...(a.length ? a : [maintenant])); } static now() { return Date.parse(maintenant); } }
  const c = vm.createContext({ Date: Faux, D: { matchs }, E: { comp }, ADMIN_V: admin, document: { addEventListener() {} }, $: () => null, rend() {},
    debut: m => new Faux(m.debut), esc: String, tx: fr => fr, principal: m => m.p ? (m.p['1n2'] ? '1n2' : Object.keys(m.p)[0]) : null, encodeURIComponent });
  vm.runInContext(vu + bloc + ';globalThis.X = { pxjTexte, pxBoutonFoot, pxjMatchs, pxjLong, PXJ, PXJ_INTERDIT };', c);
  return c.X;
}
const m = (div, comp, debut, dom, ext, p, plus = {}) => ({ id: div + dom, div, comp, debut, dom, ext, p, buts: [1.6, 1.1], ...plus });
const T = (a, n, b) => ({ '1n2': { 1: a, N: n, 2: b } });
const L = [
  m('E0', 'Premier League', '2026-12-26T12:30:00Z', 'Aston Villa', 'Leeds', T(0.55, 0.24, 0.21), { scores: [[2, 1, 0.1]] }),
  m('E1', 'Championship', '2026-12-26T12:30:00Z', 'Bolton', 'Burnley', { 'plus1.5': 0.74 }, { buts: [2, 1.4] }),
  m('E0', 'Premier League', '2026-12-26T20:00:00Z', 'Newcastle', 'Man City', T(0.36, 0.26, 0.38)),
  m('E0', 'Premier League', '2026-12-27T14:00:00Z', 'Demain', 'Apres', T(0.5, 0.25, 0.25)),
  m('F1', 'Ligue 1', '2026-12-25T20:00:00Z', 'Lens', 'Nice', T(0.6, 0.2, 0.2), { fini: true, score: [2, 0] }),
  m('F1', 'Ligue 1', '2026-12-25T20:00:00Z', 'Lyon', 'Metz', T(0.6, 0.2, 0.2), { fini: true, score: [0, 0] }),
];

test('1122 : la forme du basket, les matchs du jour seulement, l\'heure de Paris', () => {
  const t = page(L, '2026-12-26T08:00:00Z').pxjTexte(false);
  assert.ok(t.startsWith("⚽ PREMIER LEAGUE & CHAMPIONSHIP AUJOURD'HUI : 3 MATCHS PASSÉS À L'ALGO\n\n💪 Le plus net : Aston Villa à 55 % contre Leeds\n⚖️ Le plus serré : Newcastle 36 % – 38 % Man City\n🔥 Le plus de buts : Bolton – Burnley, 3,4 attendus"), t);
  assert.ok(t.includes('🕗 13h30 · Aston Villa 🆚 Leeds\n   🎯 55 % – nul 24 % – 21 % · 2,7 buts attendus'));
  assert.ok(t.includes('🕗 13h30 · Bolton 🆚 Burnley\n   🎯 Plus de 1,5 but : 74 %'));
  assert.ok(t.includes('   ⚖️ 36 % – nul 26 % – 38 % · 2,7 buts attendus\n') && !t.includes('Demain'));
  assert.ok(t.includes('📋 Hier : 1 pronostic juste sur 2, sur les % publiés avant chaque match.'));
  assert.ok(t.trim().endsWith('#GameSetAlgo #PremierLeague #Championship #Foot'));
});

test('1122 : un match commencé sort du post ; sans match aujourd\'hui, le prochain jour', () => {
  assert.equal(page(L, '2026-12-26T13:00:00Z').pxjMatchs().length, 1);
  const x = page(L, '2026-12-24T08:00:00Z');
  assert.equal(x.pxjMatchs().length, 3);
  assert.ok(x.pxBoutonFoot().includes('matchs du samedi 26 décembre (3)') && x.pxjTexte(false).includes('SAMEDI 26 DÉCEMBRE'));
  assert.ok(page(L, '2026-12-25T08:00:00Z').pxjTexte(false).includes('DEMAIN'));
  assert.equal(page([], '2026-12-24T08:00:00Z').pxBoutonFoot(), '');
});

test('1122 : court ≤ 280, aucun mot interdit, filtre de compétition, administrateur seul', () => {
  const x = page(L, '2026-12-26T08:00:00Z');
  assert.ok(x.pxjLong(x.pxjTexte(true)) <= 280);
  for (const c of [true, false]) assert.ok(!x.PXJ_INTERDIT.test(x.pxjTexte(c)));
  assert.ok(x.PXJ_INTERDIT.test('une co' + 'te') && x.PXJ_INTERDIT.test('pa' + 'riez'));
  assert.ok(page(L, '2026-12-26T08:00:00Z', { comp: 'E1' }).pxjTexte(false).startsWith("⚽ CHAMPIONSHIP AUJOURD'HUI : 1 MATCH PASSÉ À L'ALGO"));
  assert.equal(page(L, '2026-12-26T08:00:00Z', { admin: false }).pxBoutonFoot(), '');
});

test('1122 : les trois % font toujours 100', () => {
  const t = page([m('F1', 'Ligue 1', '2026-12-26T20:00:00Z', 'A', 'B', T(0.335, 0.33, 0.335))], '2026-12-26T08:00:00Z').pxjTexte(false);
  const [, a, n, b] = t.match(/(\d+) % – nul (\d+) % – (\d+) %/).map(Number);
  assert.equal(a + n + b, 100);
});
