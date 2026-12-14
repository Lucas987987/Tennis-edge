// Paquet 999 (Lucas, 14/12/2026 : « Les plus sûrs du jour ») : /surs/jour.json — accès Plus : la liste entière ; compte
// gratuit : la version libre ; visiteur : 401 avec le bilan public seulement ; rien encore : 404 « vide ». Jamais en cache.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { publique, SURS, sursJour, SURS_PUBLIC } from './worker.js';

const CLE = 'k'.repeat(32);
function env(objets = {}) {
  const m = new Map(Object.entries(objets));
  return { CLE_PRIVEE: CLE, COFFRE: { get: async (k) => (m.has(k) ? { size: 10, body: m.get(k), json: async () => JSON.parse(m.get(k)) } : null) } };
}
const O = { 'prive/site/surs/jour.json': '{"liste":[1,2,3]}', 'prive/site/surs/libre.json': '{"offert":1,"total":3}',
  'prive/site/surs/visiteur.json': '{"compte":false,"total":3,"sports":{"tennis":3},"bilan":{"n":12}}',
  'prive/surs/journal.json': '{"entrees":{"x":{"prix":{"book":"secret"}}}}' };
const U = 'https://gamesetalgo.com' + SURS;

test('999 : Plus reçoit la liste entière, sans cache public', async () => {
  assert.equal(SURS, '/surs/jour.json');
  assert.equal(SURS_PUBLIC, true);
  const r = await publique(new Request(U, { headers: { 'X-Cle': CLE } }), SURS, env(O));
  assert.equal(r.status, 200);
  assert.equal(r.headers.get('X-Acces'), 'plus');
  assert.match(r.headers.get('Cache-Control'), /private, no-store/);
  assert.deepEqual(JSON.parse(await r.text()), { liste: [1, 2, 3] });
});

test('999 : visiteur sans compte → 401, le bilan public mais jamais un pronostic', async () => {
  const r = await sursJour(new Request(U), env(O));
  assert.equal(r.status, 401);
  assert.match(r.headers.get('Cache-Control'), /private, no-store/);
  const d = JSON.parse(await r.text());
  assert.equal(d.compte, false);
  assert.deepEqual(d.bilan, { n: 12 });
  assert.ok(!('liste' in d) && !('offert' in d));
});

test('999 : visiteur, fichier du visiteur absent ou douteux → 401 {"compte":false} tout court', async () => {
  const r = await sursJour(new Request(U), env({ 'prive/site/surs/jour.json': O['prive/site/surs/jour.json'] }));
  assert.equal(r.status, 401);
  assert.deepEqual(JSON.parse(await r.text()), { compte: false });
  // un fichier « visiteur » qui contiendrait une liste ne sort jamais
  const r2 = await sursJour(new Request(U), env({ 'prive/site/surs/visiteur.json': '{"liste":[1],"compte":true}' }));
  assert.equal(r2.status, 401);
  assert.deepEqual(JSON.parse(await r2.text()), { compte: false });
  const r3 = await sursJour(new Request(U), env({ 'prive/site/surs/visiteur.json': 'pas du json' }));
  assert.deepEqual(JSON.parse(await r3.text()), { compte: false });
});

test('999 : pas encore de fichier → 404 « vide »', async () => {
  const r = await sursJour(new Request(U, { headers: { 'X-Cle': CLE } }), env({}));
  assert.equal(r.status, 404);
  assert.deepEqual(JSON.parse(await r.text()), { vide: true });
});

test('999 : le journal privé (prix, CLV) n’est servi par aucune adresse publique', async () => {
  for (const c of ['/surs/journal.json', '/prive/surs/journal.json', '/surs/libre.json', '/surs/visiteur.json']) {
    const r = await publique(new Request('https://gamesetalgo.com' + c, { headers: { 'X-Cle': CLE } }), c, env(O));
    assert.ok(!(await r.text()).includes('secret'), c);
  }
});

test('999 : la page d’accueil appelle la route, sans mot interdit dans son bloc', () => {
  const h = readFileSync(new URL('../../algo/index.html', import.meta.url), 'utf8');
  assert.ok(h.includes("fetch('/surs/jour.json'"));
  const a = h.indexOf('// 999 : LES PLUS SÛRS DU JOUR'), b = h.indexOf('// 999 : fin des plus sûrs');
  assert.ok(a > 0 && b > a);
  const bloc = h.slice(a, b).replace(/cote_juste/g, '');
  for (const mot of ['marché', 'Pinnacle', 'value', 'pari sûr', 'à jouer', 'bookmaker', 'cote', 'odds']) assert.ok(!bloc.includes(mot), mot);
  assert.ok(!/(^|[^a-zà-ÿ])(mises?|gains?|paris?|conseillé)([^a-zà-ÿ]|$)/i.test(bloc));
  assert.ok(h.includes('Une information, pas un conseil.') && h.includes('id="surs"') && h.includes('data-t="mn_surs"'));
  assert.equal((h.match(/data-nav="/g) || []).length, 5);   // la barre du bas garde ses 5 boutons
});
