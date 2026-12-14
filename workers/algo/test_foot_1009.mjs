// Paquet 1009 : la composition d'un match de foot relue en direct (/foot/compo.json) et le document public des équipes
// (/foot/equipes.json). Des faits : un côté sans onze complet n'est jamais rendu, et la route ne relaie que les matchs
// du document du foot, dans leur fenêtre.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker, { lireCompoFoot, footCompo, FOOT_COMPO, FOOT_EQUIPES, COMPO_AVANT_MS, COMPO_APRES_MS, ESPN_FOOT } from './worker.js';

const joueur = (k, starter, place) => ({ starter, jersey: String(k), formationPlace: place === undefined ? undefined : String(place),
  athlete: { displayName: 'Joueur ' + k }, position: { abbreviation: k === 1 ? 'G' : 'M' } });
const cote = (homeAway, n, extra = {}) => ({ homeAway, formation: '4-3-3', team: { id: homeAway === 'home' ? '10' : '20' },
  roster: [...Array.from({ length: n }, (_, i) => joueur(i + 1, true, n - i)), joueur(30, false), joueur(31, false), { starter: false, athlete: {} }], ...extra });
const coffre = (objets) => ({ COFFRE: { get: async (k) => k in objets ? { size: objets[k].length, body: objets[k], text: async () => objets[k] } : null } });
const T0 = Date.UTC(2026, 11, 14, 20, 0);
const doc = (extra = {}) => JSON.stringify({ matchs: [{ id: 'F1:2026-12-14:Lens:Nice', debut: '2026-12-14T20:00Z', espn: ['fra.1', '740001'], ...extra },
  { id: 'F1:2026-12-14:Lyon:Brest', debut: '2026-12-14T20:00Z' }] });
const lien = id => new URL('https://gamesetalgo.com' + FOOT_COMPO + '?m=' + encodeURIComponent(id));

test('1009 : lecture du résumé — onze complet seulement, système, banc, ordre des places', () => {
  const c = lireCompoFoot({ rosters: [cote('home', 11), cote('away', 10)] });
  assert.deepEqual(Object.keys(c), ['dom']);                                  // 10 titulaires : rien pour ce côté
  assert.equal(c.dom.sys, '4-3-3');
  assert.equal(c.dom.onze.length, 11);
  assert.deepEqual(c.dom.onze[0], ['11', 'Joueur 11', 'M']);                  // trié par place de formation
  assert.deepEqual(c.dom.banc, [['30', 'Joueur 30', 'M'], ['31', 'Joueur 31', 'M']]);   // un remplaçant sans nom : écarté
  assert.equal(lireCompoFoot({ rosters: [cote('home', 11, { formation: 'x<script>' })] }).dom.sys, '');
  for (const brut of [null, undefined, {}, [], 'x', { rosters: 'x' }, { rosters: [null, 3, {}] }, { rosters: [{ homeAway: 'home', roster: 'x' }] }])
    assert.deepEqual(lireCompoFoot(brut), {});
  // avant la publication : l'effectif est listé sans titulaire → rien
  assert.deepEqual(lireCompoFoot({ rosters: [{ homeAway: 'home', roster: Array.from({ length: 25 }, (_, i) => joueur(i, false)) }] }), {});
  // le côté peut venir de l'identifiant d'équipe de l'en-tête
  const parId = lireCompoFoot({ header: { competitions: [{ competitors: [{ homeAway: 'away', id: '20' }] }] }, rosters: [{ ...cote('away', 11), homeAway: undefined }] });
  assert.deepEqual(Object.keys(parId), ['ext']);
});

test('1009 : la route ne relit que les matchs du document, dans leur fenêtre', async () => {
  const appels = [];
  const lire = async (u) => { appels.push(u); return { ok: true, text: async () => JSON.stringify({ rosters: [cote('home', 11), cote('away', 11)] }) }; };
  const env = coffre({ 'site/algo/foot_libre.json': doc() });
  const r = await footCompo(env, lien('F1:2026-12-14:Lens:Nice'), T0 - 3600e3, lire);
  assert.equal(r.status, 200);
  const j = await r.json();
  assert.deepEqual(Object.keys(j.compo).sort(), ['dom', 'ext']);
  assert.deepEqual(appels, [`${ESPN_FOOT}/fra.1/summary?event=740001`]);
  assert.match(r.headers.get('Cache-Control'), /max-age=60/);
  for (const [id, quand] of [['F1:2026-12-14:Lyon:Brest', T0], ['inconnu', T0], ['F1:2026-12-14:Lens:Nice', T0 - COMPO_AVANT_MS - 60e3],
    ['F1:2026-12-14:Lens:Nice', T0 + COMPO_APRES_MS + 60e3]]) {
    const x = await footCompo(env, lien(id), quand, lire);
    assert.equal(x.status, 404);
    assert.deepEqual(await x.json(), {});
  }
  assert.equal((await footCompo(env, new URL('https://gamesetalgo.com' + FOOT_COMPO), T0, lire)).status, 400);
  assert.equal(appels.length, 1);                                             // aucun autre appel à la source
  // un identifiant de source mal formé n'est jamais relayé
  for (const espn of [['fra.1/../x', '1'], ['fra.1', '1?x=2'], ['fra.1'], 'fra.1', null])
    assert.equal((await footCompo(coffre({ 'site/algo/foot_libre.json': doc({ espn }) }), lien('F1:2026-12-14:Lens:Nice'), T0, lire)).status, 404);
  assert.equal(appels.length, 1);
  // source en panne ou illisible : une réponse vide, jamais une erreur
  for (const panne of [async () => { throw new Error('x'); }, async () => ({ ok: false }), async () => ({ ok: true, text: async () => '<html>' })]) {
    const x = await footCompo(env, lien('F1:2026-12-14:Lens:Nice'), T0, panne);
    assert.equal(x.status, 200);
    assert.deepEqual((await x.json()).compo, {});
  }
  assert.equal((await footCompo({}, lien('F1:2026-12-14:Lens:Nice'), T0, lire)).status, 404);   // sans coffre
});

test('1009 : /foot/equipes.json — public, 404 vide tant que le document manque', async () => {
  const req = new Request('https://gamesetalgo.com' + FOOT_EQUIPES);
  const vide = await worker.fetch(req, coffre({}), { waitUntil() {} });
  assert.equal(vide.status, 404);
  assert.equal(await vide.text(), '{}');
  const corps = JSON.stringify({ maj: 'x', equipes: { 'F1|Lens': { effectif: [['A', 'G', '1', 30, 'France']] } } });
  const ok = await worker.fetch(req, coffre({ 'site/algo/foot/equipes.json': corps }), { waitUntil() {} });
  assert.equal(ok.status, 200);
  assert.equal(await ok.text(), corps);
  assert.match(ok.headers.get('Cache-Control'), /public/);
});
