// 1141 : outil privé des combinés (workers/algo/combines.js) — calculs, jugement, routes, page.
// Horloge FIXÉE (règle des tests node du dépôt).
import assert from 'node:assert/strict';
import vm from 'node:vm';
import * as C from './combines.js';

const MAINTENANT = Date.parse('2026-12-27T18:00:00Z');
const vraiNow = Date.now;
Date.now = () => MAINTENANT;
const proche = (a, b, tol, msg) => assert.ok(Math.abs(a - b) <= tol, `${msg} : ${a} contre ${b}`);

// ── outils ──
proche(C.phiInv(0.5), 0, 1e-9, 'Φ⁻¹(0,5)');
proche(C.phiInv(0.975), 1.959964, 1e-4, 'Φ⁻¹(0,975)');
proche(C.phiInv(0.01), -2.326348, 1e-4, 'Φ⁻¹(0,01)');
proche(C.jointCopule([[1, 0], [0, 1]], [C.phiInv(0.6), C.phiInv(0.5)]), 0.4 * 0.5, 0.01, 'indépendance');
proche(C.jointCopule([[1, 0.999], [0.999, 1]], [0, 0]), 0.5, 0.02, 'lien parfait');
assert.equal(C.jointCopule([[1, 0.3], [0.3, 1]], [0.1, 0.2]), C.jointCopule([[1, 0.3], [0.3, 1]], [0.1, 0.2]), 'graine fixe : même réponse');
const L = C.cholesky([[1, 0.99, -0.99], [0.99, 1, 0.99], [-0.99, 0.99, 1]]);      // non définie positive : rétrécie, jamais d'échec
assert.ok(L.every(l => l.every(Number.isFinite)));

// ── foot : la grille et les combinés (valeurs du Python modele_foot.grille) ──
const g = C.grilleFoot(1.45, 1.05, -0.05);
proche(g.flat().reduce((a, b) => a + b, 0), 1, 1e-9, 'grille normalisée');
const r = C.probaFoot(g, ['1', 'plus2.5']);
proche(r.joint, 0.2576049344049221, 1e-9, '1 + plus 2,5');
proche(r.elements[0], 0.45667139911792565, 1e-9, '% du 1');
proche(r.elements[1], 0.45618665894597243, 1e-9, '% plus 2,5');
proche(C.probaFoot(g, ['btts', 'plus2.5']).joint, 0.3726024342349951, 1e-9, 'btts + plus 2,5');
assert.ok(C.probaFoot(g, ['1', '2']).joint === 0, 'contradictoire');
assert.ok(C.probaFoot(g, ['1', 'inconnu']).elements.length === 1, 'clé inconnue ignorée');
// recalage sur une référence
const lu = C.recalerFoot(1.45, 1.05, -0.05, 0.40, 0.33);
assert.ok(lu, 'recalage trouvé');
const g2 = C.grilleFoot(lu[0], lu[1], -0.05);
proche(C.probaFoot(g2, ['1']).joint, 0.40, 1e-4, 'recalé : 1');
proche(C.probaFoot(g2, ['2']).joint, 0.33, 1e-4, 'recalé : 2');
assert.equal(C.recalerFoot(1.4, 1.1, 0, 0.7, 0.4), null, 'référence impossible');
const sm = C.sansMarge([2.0, 3.5, 4.0]);
proche(sm.reduce((a, b) => a + b, 0), 1, 1e-12, 'sans marge');
assert.equal(C.sansMarge([1.0, 3, 4]), null);
const cf = C.calculFoot({ buts: [1.45, 1.05], rho: -0.05 }, ['1', 'plus2.5'], [0.4, 0.27, 0.33]);
assert.ok(cf.recale && cf.recale.joint > 0 && cf.recale.joint < cf.recale.elements[0]);

// ── NBA : corrélations (mêmes valeurs que basket/nba/etude_combines_nba.rho) ──
const a = { g: 'jo', s: 'points', camp: 0, min: 34, id: 'a' }, b = { g: 'jo', s: 'passes', camp: 0, min: 34, id: 'a' };
const S = { g: 'eq', v: 'S' }, T = { g: 'eq', v: 'T' }, d = { g: 'jo', s: 'points', camp: 1, min: 27, id: 'c' }, e2 = { g: 'jo', s: 'rebonds', camp: 0, min: 20, id: 'b' };
proche(C.rhoNba(a, b), 0.0995, 1e-9, 'même joueur');
proche(C.rhoNba(a, S), 0.1313, 1e-9, 'joueur domicile / écart');
proche(C.rhoNba(d, S), -0.1143, 1e-9, 'joueur extérieur / écart');
proche(C.rhoNba(S, d), -0.1143, 1e-9, 'symétrie');
proche(C.rhoNba(a, d), 0.032, 1e-9, 'adversaires');
proche(C.rhoNba(a, T), 0.2002, 1e-9, 'joueur / total');
proche(C.rhoNba(a, e2), -0.0134, 1e-9, 'coéquipiers');
proche(C.rhoNba(S, T), -0.0077, 1e-9, 'écart / total');
assert.equal(C.rhoNba(a, a), 1);
// copule : même réponse que l'étude Python (400 000 tirages : 0,1693)
const j3 = C.calculNba([{ ...a, sens: 1, p: 0.45 }, { ...S, n: 1, sens: 1, p: 0.62 }, { ...T, n: 220, sens: 1, p: 0.5 }]);
proche(j3.joint, 0.16925, 0.006, 'copule NBA');
proche(j3.produit, 0.45 * 0.62 * 0.5, 1e-12, 'produit');
// sens « moins de » : P(A et non B) = P(A) − P(A et B)
const pab = C.calculNba([{ ...a, sens: 1, p: 0.45 }, { ...T, n: 220, sens: 1, p: 0.5 }]).joint;
const panb = C.calculNba([{ ...a, sens: 1, p: 0.45 }, { ...T, n: 220, sens: -1, p: 0.5 }]).joint;
proche(pab + panb, 0.45, 0.01, 'complément');
assert.equal(C.calculNba([]), null);
// éléments depuis un match publié
const Q = { points: { loi: 'empirique', table: [[10, 0.99, 0.98, 0.97, 0.95, 0.93, 0.9, 0.87, 0.83, 0.78, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1], [20, 1, 1, 1, 1, 1, 1, 1, 1, 1, 0.97, 0.95, 0.92, 0.9, 0.86, 0.82, 0.78, 0.74, 0.7, 0.62, 0.5, 0.42, 0.35, 0.27, 0.2, 0.15]] } };
const M = { id: 'N2026_1', statut: 'a_venir', debut: '2026-12-28T00:30:00Z', p_dom: 62, dom: { code: 'OKC', nom: 'Oklahoma City' }, ext: { code: 'DET', nom: 'Detroit' },
  paliers: { total: { seuils: [{ s: 215, p: 60, cj: 1.67 }, { s: 220, p: 50, cj: 2 }] }, ecart: { seuils: [] }, pts_dom: { seuils: [] }, pts_ext: { seuils: [] } },
  joueurs: { dom: [{ id: 'N:1', nom: 'Joueur A', s: { minutes: [34, 30, 38, 1], points: [20, 14, 27, 1] } }], ext: [] } };
const eg = C.elementNba(M, { t: 'gagne', e: 'ext' }, Q);
proche(eg.p, 0.38, 1e-12, 'victoire extérieur'); assert.equal(eg.sens, -1);
const ep = C.elementNba(M, { t: 'palier', f: 'total', s: 220, sens: -1 }, Q);
proche(ep.p, 0.5, 1e-12, 'total moins de 220');
assert.equal(C.elementNba(M, { t: 'palier', f: 'total', s: 999 }, Q), null, 'palier absent');
const ej = C.elementNba(M, { t: 'joueur', camp: 0, id: 'N:1', s: 'points', n: 20 }, Q);
proche(ej.p, 0.5, 1e-12, 'table « au moins N » (même lecture que la page)');
assert.equal(ej.min, 34);
assert.equal(C.elementNba(M, { t: 'joueur', camp: 0, id: 'N:9', s: 'points', n: 20 }, Q), null);
assert.equal(C.elementNba(M, { t: 'joueur', camp: 0, id: 'N:1', s: 'minutes', n: 20 }, Q), null, 'statistique hors outil');

// ── jugement ──
assert.equal(C.jugerFoot(['1', 'plus2.5'], [2, 1]), true);
assert.equal(C.jugerFoot(['1', 'plus2.5'], [1, 0]), false);
assert.equal(C.jugerFoot(['1'], null), null);
const fin = { pd: 112, pe: 104, joueurs: { dom: [{ id: 'N:1', r: [35, 24, 0, 0, 3, 7, 0, 0, 1, 5, 6, 8, 1, 2, 0, 2, 0, 20] }], ext: [] } };
assert.equal(C.jugerNba([{ t: 'gagne', e: 'dom' }, { t: 'joueur', camp: 0, id: 'N:1', s: 'points', n: 20 }], fin), true);
assert.equal(C.jugerNba([{ t: 'gagne', e: 'ext' }], fin), false);
assert.equal(C.jugerNba([{ t: 'palier', f: 'total', s: 220, sens: -1 }], fin), true);
assert.equal(C.jugerNba([{ t: 'palier', f: 'ecart', s: 9 }], fin), false);
assert.equal(C.jugerNba([{ t: 'joueur', camp: 0, id: 'N:1', s: 'passes', n: 8 }], fin), true);
assert.equal(C.jugerNba([{ t: 'joueur', camp: 0, id: 'N:7', s: 'points', n: 8 }], fin), null, 'pas sur la feuille');
const B = C.bilan([{ issue: 'gagne', cote: 3, p_juste: 0.3 }, { issue: 'perdu', cote: 3, p_juste: 0.3 }, { issue: 'attente', cote: 9 }]);
assert.equal(B.n, 2); proche(B.rendement, 0.5, 1e-12, 'rendement à blanc'); proche(B.ecart_moyen, -0.1, 1e-12, 'écart au prix juste'); assert.equal(B.conclu, false);
assert.deepEqual(C.bilan([]), { n: 0 });

// ── vérification des notes ──
const ok = { sport: 'foot', book: 'winamax', cote: 3.4, p_algo: 0.3, match: 'F1:x', cles: ['1', 'plus2.5'] };
assert.equal(C.verifierNote(ok), null);
assert.equal(C.verifierNote({ ...ok, book: 'unibet' }), 'book');
assert.equal(C.verifierNote({ ...ok, cote: 1 }), 'cote');
assert.equal(C.verifierNote({ ...ok, cles: ['1'] }), 'elements');
assert.equal(C.verifierNote({ ...ok, cles: ['1', 'x'] }), 'elements');
assert.equal(C.verifierNote({ ...ok, sport: 'tennis' }), 'sport');
assert.equal(C.verifierNote({ ...ok, sport: 'nba', cles: undefined, qs: [{ t: 'gagne' }, { t: 'joueur' }] }), null);

// ── routes (coffre simulé) ──
const coffre = new Map();
const env = { COFFRE: { get: async k => (coffre.has(k) ? { text: async () => coffre.get(k) } : null), put: async (k, v) => { coffre.set(k, v); } } };
coffre.set('site/algo/foot.json', JSON.stringify({ matchs: [
  { id: 'F1:a', debut: '2026-12-28T20:00:00Z', dom: 'Lens', ext: 'Nice', buts: [1.45, 1.05], rho: -0.05 },
  { id: 'F1:b', debut: '2026-12-26T20:00:00Z', dom: 'Lyon', ext: 'Brest', fini: true, score: [3, 1], buts: [1.6, 0.9], rho: -0.04 }] }));
coffre.set('prive/site/bilan_cotes/foot_direct.json', JSON.stringify({ matchs: { 'F1:a': { j: [{ c: [['t', 2.2], ['t', 2.1]] }, { c: [['t', 3.4]] }, { c: [['t', 3.6]] }] } } }));
coffre.set('site/algo/nba_plus.json', JSON.stringify({ matchs: [M], questions_comp: { N: Q } }));
const appel = async (chemin, methode = 'GET', corps) => {
  const req = new Request('https://algo.example' + chemin, { method: methode, headers: { 'Content-Type': 'application/json' }, body: corps ? JSON.stringify(corps) : undefined });
  const rp = await C.adminCombines(req, env, new URL(req.url));
  return rp;
};
assert.equal(await appel('/compte/autre'), null, 'hors de ses routes');
const page = await appel('/compte/admin/combines');
assert.equal(page.status, 200);
assert.match(page.headers.get('X-Robots-Tag'), /noindex/);
const mt = await (await appel('/compte/admin/api/combines/matchs')).json();
assert.equal(mt.foot.length, 1, 'seuls les matchs à venir');
assert.ok(mt.foot[0].ref && Math.abs(mt.foot[0].ref.reduce((x, y) => x + y, 0) - 1) < 1e-9, 'référence sans marge (dernier prix)');
assert.equal(mt.nba.length, 1); assert.equal(mt.nba[0].joueurs.dom.length, 1); assert.ok(mt.questions.points);
assert.equal((await appel('/compte/admin/api/combines/noter', 'POST', { ...ok, book: 'pmu' })).status, 400);
let o = await (await appel('/compte/admin/api/combines/noter', 'POST', { ...ok, match: 'F1:b', debut: '2026-12-26T20:00:00Z', dom: 'Lyon', ext: 'Brest', libs: ['Victoire domicile', 'Plus de 2,5 buts'], p_indep: 0.2 })).json();
assert.equal(o.ok, true);
o = await (await appel('/compte/admin/api/combines/noter', 'POST', { sport: 'nba', book: 'betclic', cote: 2.9, p_algo: 0.31, match: 'N2026_1', debut: M.debut, dom: 'OKC', ext: 'DET',
  qs: [{ t: 'gagne', e: 'dom' }, { t: 'joueur', camp: 0, id: 'N:1', s: 'points', n: 20 }], libs: ['a', 'b'] })).json();
assert.equal(o.n, 2);
let jr = await (await appel('/compte/admin/api/combines/journal')).json();
assert.equal(jr.bilan.n, 1, 'le match de foot fini est jugé');
assert.equal(jr.lignes.find(l => l.sport === 'foot').issue, 'gagne');
assert.equal(jr.lignes.find(l => l.sport === 'nba').issue, 'attente');
assert.ok(JSON.parse(coffre.get(C.CLE_JOURNAL)).lignes.length === 2, 'journal écrit au coffre');
// le match NBA se termine
coffre.set('site/algo/nba_plus.json', JSON.stringify({ matchs: [{ ...M, statut: 'termine', ...fin }], questions_comp: { N: Q } }));
jr = await (await appel('/compte/admin/api/combines/journal')).json();
assert.equal(jr.lignes.find(l => l.sport === 'nba').issue, 'gagne');
assert.equal(jr.par_book.betclic.n, 1);

// ── la page : son script tourne (stubs) et calcule comme le module ──
const html = await page.text();
assert.ok(!/capture/i.test(html));
const script = html.split('<script>')[1].split('</script>')[0];
const els = {};
const doc = { getElementById: id => (els[id] ||= { innerHTML: '', value: '', className: '', dataset: {}, set onclick(f) { this._c = f; }, set oninput(f) {}, set onchange(f) {} }), querySelectorAll: () => [] };
const fetchStub = async u => ({ json: async () => (String(u).includes('matchs') ? mt : jr) });
const ctx = vm.createContext({ document: doc, fetch: fetchStub, JSON, Math, Date, String, Number, Array, Object, isFinite, parseFloat, console });
vm.runInContext(script, ctx);
await new Promise(res => setTimeout(res, 20));
assert.match(els.match.innerHTML, /Lens/, 'liste des matchs');
assert.ok(Math.abs(vm.runInContext("probaFoot(grilleFoot(1.45,1.05,-0.05),['1','plus2.5']).joint", ctx) - r.joint) < 1e-12, 'page = module');

Date.now = vraiNow;
console.log('test_combines_1141 : ok');
