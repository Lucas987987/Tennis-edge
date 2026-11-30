// Paquet 575 (Lucas, 30/11/2026) : Ficovich – Jarry (19 h 30) noté « Jarry vainqueur » dès le matin, relié à un autre
// match terminé par les seuls prénoms « Juan » et « Nicolas ». Le nom de famille doit correspondre.
import test from 'node:test';
import assert from 'node:assert/strict';
import { memeJoueur, noterEnDirect } from './arena.js';

test('575 : un prénom commun ne suffit plus, le nom de famille oui', () => {
  assert.equal(memeJoueur('Juan Pablo Ficovich', 'Juan Manuel Cerundolo'), false);
  assert.equal(memeJoueur('Nicolas Jarry', 'Nicolas Mejia'), false);
  assert.equal(memeJoueur('Nicolas Jarry', 'Jarry N.'), true);
  assert.equal(memeJoueur('Nicolas Jarry', 'Nicolás Jarry'), true);
  assert.equal(memeJoueur('Juan Pablo Ficovich', 'Ficovich J. P.'), true);
  assert.equal(memeJoueur('Sergio Luis Hernandez Ramirez', 'Hernandez Ramirez S. L.'), true);
  assert.equal(memeJoueur('Wu Yibing', 'Wu Y.'), true);                 // nom de famille en tête, source abrégée
  assert.equal(memeJoueur('Wu Yibing', 'Wu Tung-Lin'), false);
});

test('575 : le match du soir n\'est pas noté avec un match terminé le matin', () => {
  const t0 = Date.parse('2026-11-30T18:30:00Z'), pct = { u: 0.23 };
  const passes = () => ({ u: { jour: '2026-11-30', home: 'Juan Pablo Ficovich', away: 'Nicolas Jarry', debut: '2026-11-30T18:30', debut_utc: '2026-11-30T18:30:00Z', sport: 'tennis' } });
  let p = noterEnDirect(passes(), [{ home: 'Juan Manuel Cerundolo', away: 'Nicolas Mejia', gagnant: 'away', debut: (t0 - 10 * 3600e3) / 1000 }], pct);
  assert.equal(p.u.gagnant, undefined);
  p = noterEnDirect(passes(), [{ home: 'Ficovich J. P.', away: 'Jarry N.', gagnant: 'away', debut: (t0 - 10 * 3600e3) / 1000 }], pct);
  assert.equal(p.u.gagnant, undefined);                                   // 10 h avant l'heure prévue : pas ce match
  p = noterEnDirect(passes(), [{ home: 'Ficovich J. P.', away: 'Jarry N.', gagnant: 'away', debut: (t0 + 2 * 3600e3) / 1000 }], pct);
  assert.equal(p.u.gagnant, 'away');                                      // retardé de 2 h : bien noté
});
