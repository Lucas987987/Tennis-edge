// 1136 (27/12/2026, Lucas : « il faut partager un peu plus de vidéos ») — « Le vestiaire de l'algo » : un lancement par heure,
// à :22, de 9 h à 18 h (heure de Paris) ; un refus de GitHub n'est pas noté.
import test from 'node:test';
import assert from 'node:assert/strict';
import { vestiaireHeure, VESTIAIRE_AUTO } from './worker.js';
import { mailBienvenue, VESTIAIRE } from './comptes.js';

const coffre = () => { const m = new Map(); return { m, async get(k) { return m.has(k) ? { text: async () => m.get(k) } : null; }, async put(k, v) { m.set(k, v); } }; };

test('1136 : une fois par heure, à :22, de 9 h à 18 h à Paris', async () => {
  const avant = globalThis.fetch, appels = []; let statut = 204;
  globalThis.fetch = async (u, o) => { appels.push({ u: String(u), corps: JSON.parse(o.body) }); return new Response(null, { status: statut }); };
  try {
    const env = { GH_TOKEN: 'g', COFFRE: coffre() }, t = (h, mn = 22) => Date.UTC(2026, 11, 28, h, mn);
    assert.equal(await vestiaireHeure(env, t(9, 7)), 'hors_minute');
    assert.equal(await vestiaireHeure(env, t(7)), 'hors_heure');      // 8 h 22 à Paris
    assert.equal(await vestiaireHeure(env, t(18)), 'hors_heure');     // 19 h 22
    assert.equal(appels.length, 0);
    statut = 500;
    assert.equal(await vestiaireHeure(env, t(8)), 'refus_500');
    assert.equal(env.COFFRE.m.has(VESTIAIRE_AUTO), false);
    statut = 204;
    assert.equal(await vestiaireHeure(env, t(8)), 'lancee');
    assert.equal(await vestiaireHeure(env, t(8)), 'deja');
    assert.equal(await vestiaireHeure(env, t(17)), 'lancee');         // 18 h 22
    assert.match(appels.at(-1).u, /vestiaire\.yml\/dispatches$/);
    assert.deepEqual(appels.at(-1).corps, { ref: 'main', inputs: { essai: 'non' } });
    assert.equal(await vestiaireHeure({ COFFRE: coffre() }, t(9)), 'sans_jeton');
  } finally { globalThis.fetch = avant; }
});

test("1136 : l'e-mail de bienvenue donne le lien, en français et en anglais", () => {
  assert.equal(VESTIAIRE, 'https://t.me/VestiaireAlgo');
  const u = { email: 'a@b.fr', favoris: [] };
  for (const l of ['fr', 'en']) {
    const m = JSON.stringify(mailBienvenue(u, 'https://gamesetalgo.com', l));
    assert.ok(m.split('https://t.me/VestiaireAlgo').length >= 3, l);      // version texte et version HTML
    assert.ok(m.includes(l === 'fr' ? 'Rejoins aussi Le vestiaire' : 'locker room on Telegram'), l);
  }
});
