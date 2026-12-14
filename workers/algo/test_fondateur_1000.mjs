// Paquet 1000 : la page des comptes affiche la place fondateur réellement attribuée (celle des e-mails et de Telegram),
// plus un rang recalculé (n° 20 affiché pour une place n° 12 reprise d'un compte désactivé).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

test('1000 : numéro de fondateur = fondateur_place', () => {
  const s = readFileSync(new URL('./comptes.js', import.meta.url), 'utf8');
  assert.ok(s.includes("c.fondateur_place?' · <span class=\"ok\">fondateur n° '+c.fondateur_place+'</span>'"));
  assert.ok(!s.includes("fondateur n° '+(n+1)"));
});
