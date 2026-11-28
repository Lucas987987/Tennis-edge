// Paquet 549 — recherche de joueur : la page est servie, les listes des fiches aussi ; la recherche trouve un joueur
// quel que soit l'ordre des mots, les accents ou les majuscules.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { PUBLICS } from './worker.js';
import { EVENEMENTS } from './ventes.js';

const page = readFileSync(new URL('../../algo/recherche.html', import.meta.url), 'utf8');
const fn = (nom) => page.match(new RegExp(`function ${nom}\\([^)]*\\)\\{[\\s\\S]*?\\n(?=function |textes\\(\\);)`))[0];
const outils = new Function(`${fn('norm')}${fn('chercher')}return { norm, chercher };`)();

test('549 : adresses servies et événement compté', () => {
  for (const p of ['/recherche', '/en/recherche']) assert.equal(PUBLICS[p], 'recherche.html');
  assert.equal(PUBLICS['/tt_joueurs.json'], 'tt_joueurs.json');
  assert.equal(PUBLICS['/bad_joueurs.json'], 'bad_joueurs.json');
  assert.ok(EVENEMENTS.includes('recherche'));
  assert.ok(page.includes('noindex, follow'));
});

test('549 : la recherche trouve le joueur (ordre, accents, début de mot)', () => {
  const { norm, chercher } = outils;
  const L = [['Jannik Sinner', 'tennis'], ['Lee Zii Jia', 'bad'], ['Łukasz Kowalski', 'tt'], ['Sinnerová Anna', 'tt'], ['Lee Chong Wei', 'bad']]
    .map(([n, sp]) => ({ n, k: norm(n), s: 'x', sp }));
  assert.deepEqual(chercher('sinner', L).map((j) => j.n), ['Jannik Sinner', 'Sinnerová Anna']);
  assert.deepEqual(chercher('jia lee', L).map((j) => j.n), ['Lee Zii Jia']);
  assert.deepEqual(chercher('lukasz KOW', L).map((j) => j.n), ['Łukasz Kowalski']);
  assert.deepEqual(chercher('lee', L).map((j) => j.n).sort(), ['Lee Chong Wei', 'Lee Zii Jia']);
  assert.deepEqual(chercher('zzz', L), []);
});

test('550 / 551 : face-à-face du tennis et pages « Comment l’algo calcule » du ping et du badminton', async () => {
  const { PAGES_SEO, INDEX_SEO } = await import('./worker.js');
  for (const p of ['/face-a-face/carlos-alcaraz-vs-jannik-sinner', '/en/face-a-face/carlos-alcaraz-vs-jannik-sinner']) assert.ok(PAGES_SEO.test(p), p);
  assert.ok(!PAGES_SEO.test('/face-a-face/../prive'));
  assert.equal(INDEX_SEO['/face-a-face'], 'face-a-face.html');
  assert.equal(INDEX_SEO['/en/face-a-face'], 'en/face-a-face.html');
  assert.equal(INDEX_SEO['/badminton/methode'], 'badminton/methode.html');
  assert.equal(INDEX_SEO['/en/tennis-de-table/methode'], 'en/tennis-de-table/methode.html');
  assert.ok(EVENEMENTS.includes('page_face-a-face'));
});
