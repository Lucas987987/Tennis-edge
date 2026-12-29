// 1141 (27/12/2026, Lucas : « fais le basket avec la NBA et les joueurs, et le foot » ; books utilisés : Winamax, Betclic)
// — LE PRIX JUSTE D'UN COMBINÉ D'UN MÊME MATCH (« Créer son pari »), PRIVÉ (/compte/admin/combines).
//
// RÈGLES (écrites avant le code) :
// 1. PRIVÉ : la page et ses API ne vivent que sous /compte/admin (même protection que toute l'administration, jamais sur
//    gamesetalgo.com). Rien n'est affiché sur le site public. Aucun conseil : l'outil donne un prix juste et un écart.
// 2. FOOT : la probabilité d'un combiné est la somme des scores exacts qui le réalisent, dans la grille de l'algo
//    (λ, μ, ρ du match, la même que « Demande à l'algo »). Si un prix de référence 1 N 2 a été relevé pour ce match
//    (/bc/foot_direct.json, coffre), la grille est aussi RECALÉE : λ et μ choisis pour que les % 1 et 2 de la grille
//    égalent ceux de la référence (marge retirée proportionnellement), ρ inchangé ; le combiné est alors recalculé.
//    Étude : foot/etude_combines_foot.py (verdicts dans combines_donnees.js).
// 3. NBA : % de chaque élément = celui de l'algo (paliers 1110 pour l'équipe, tables « au moins N » 795/913 pour les
//    joueurs, comme la page basket). Les liens viennent de basket/nba/etude_combines_nba.py (copule gaussienne :
//    corrélations par famille et niveau de minutes). Probabilité du combiné = tirages d'une loi normale multivariée
//    (TIRAGES, graine fixe : même saisie → même réponse). L'indépendance (produit des %) est toujours montrée à côté.
// 4. JOURNAL À BLANC : « Noter » enregistre au coffre (prive/combines/journal.json) le combiné, le book, sa cote et nos
//    prix — aucune mise réelle. Les combinés sont jugés automatiquement quand le résultat est dans les fichiers du site
//    (foot : score, à 90 minutes en coupe ; NBA : score et feuille des joueurs). Bilan : nombre jugé, réussite réelle
//    contre réussite annoncée, rendement à blanc à mise fixe, écart moyen au prix juste. Rien n'est conclu avant 30.
// 5. Le journal garde au plus JOURNAL_MAX lignes ; jamais d'export.
import { rep } from './comptes.js';
import { DONNEES_COMBINES } from './combines_donnees.js';

export const CLE_JOURNAL = 'prive/combines/journal.json';
export const JOURNAL_MAX = 3000;
export const TIRAGES = 40000;
export const BOOKS = Object.freeze({ winamax: 'Winamax', betclic: 'Betclic' });
export const STATS_NBA = Object.freeze(['points', 'rebonds', 'passes', 't3_reussis']);
export const LIB_STATS = Object.freeze({ points: 'points', rebonds: 'rebonds', passes: 'passes', t3_reussis: 'tirs à 3 réussis' });
const NOMS18 = ['minutes', 'points', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'lf_reussis', 'lf_tentes', 'rebonds_off',
  'rebonds_def', 'rebonds', 'passes', 'interceptions', 'pertes', 'contres', 'fautes', 'fautes_provoquees', 'evaluation'];
const MAX_LEGS = 6;

// ── outils numériques ────────────────────────────────────────────────────────────────────────────────────────────────
export function phiInv(u) {                                    // Acklam (même formule que l'étude Python)
  u = Math.min(1 - 1e-9, Math.max(1e-9, u));
  const a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00];
  const b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01, -1.328068155288572e+01];
  const c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00];
  const d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00];
  if (u < 0.02425) { const q = Math.sqrt(-2 * Math.log(u)); return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1); }
  if (u > 1 - 0.02425) { const q = Math.sqrt(-2 * Math.log(1 - u)); return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1); }
  const q = u - 0.5, r = q * q;
  return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1);
}
export function generateur(graine) {                           // mulberry32 → uniformes ; normales par Box-Muller
  let s = graine >>> 0, reste = null;
  const u = () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  return { u, n: () => { if (reste !== null) { const r = reste; reste = null; return r; } const a = Math.max(u(), 1e-12), b = u(), m = Math.sqrt(-2 * Math.log(a)); reste = m * Math.sin(2 * Math.PI * b); return m * Math.cos(2 * Math.PI * b); } };
}
export function cholesky(R) {                                  // R symétrique ; rétrécit les corrélations si non définie positive
  const n = R.length;
  for (let essai = 0; essai < 60; essai++) {
    const k = Math.pow(0.95, essai), L = Array.from({ length: n }, () => new Array(n).fill(0));
    let ok = true;
    for (let i = 0; i < n && ok; i++) for (let j = 0; j <= i; j++) {
      let s = (i === j ? 1 : R[i][j] * k);
      for (let m = 0; m < j; m++) s -= L[i][m] * L[j][m];
      if (i === j) { if (s <= 1e-9) { ok = false; break; } L[i][i] = Math.sqrt(s); } else L[i][j] = s / L[j][j];
    }
    if (ok) return L;
  }
  return R.map((l, i) => l.map((_, j) => (i === j ? 1 : 0)));
}
// P(σ_k z_k ≥ s_k pour tout k), z ~ N(0, R) : tirages, graine fixe
export function jointCopule(R, seuils, tirages = TIRAGES, graine = 1141) {
  const n = seuils.length, L = cholesky(R), g = generateur(graine), e = new Array(n), z = new Array(n);
  let ok = 0;
  for (let t = 0; t < tirages; t++) {
    for (let i = 0; i < n; i++) e[i] = g.n();
    let tous = true;
    for (let i = 0; i < n && tous; i++) { let v = 0; for (let j = 0; j <= i; j++) v += L[i][j] * e[j]; z[i] = v; if (v < seuils[i]) tous = false; }
    if (tous) ok++;
  }
  return ok / tirages;
}

// ── foot ─────────────────────────────────────────────────────────────────────────────────────────────────────────────
export function grilleFoot(l, u, r) {                          // la même que algo/foot.html (957)
  const f = k => { let x = 1; for (let i = 2; i <= k; i++) x *= i; return x; };
  const P = (k, m) => Math.exp(-m) * Math.pow(m, k) / f(k);
  const g = []; let t = 0;
  for (let x = 0; x <= 10; x++) { g.push([]); for (let y = 0; y <= 10; y++) {
    let v = P(x, l) * P(y, u);
    if (x === 0 && y === 0) v *= 1 - l * u * r; else if (x === 0 && y === 1) v *= 1 + l * r; else if (x === 1 && y === 0) v *= 1 + u * r; else if (x === 1 && y === 1) v *= 1 - r;
    v = Math.max(v, 0); g[x].push(v); t += v; } }
  return g.map(l2 => l2.map(v => v / t));
}
// éléments du foot : clé → condition sur le score (x domicile, y extérieur)
export const ELEMENTS_FOOT = Object.freeze({
  '1': ['Victoire domicile', (x, y) => x > y], 'N': ['Match nul', (x, y) => x === y], '2': ['Victoire extérieur', (x, y) => x < y],
  '1N': ['Domicile ou nul', (x, y) => x >= y], 'N2': ['Nul ou extérieur', (x, y) => x <= y], '12': ['Pas de nul', (x, y) => x !== y],
  'plus1.5': ['Plus de 1,5 but', (x, y) => x + y >= 2], 'plus2.5': ['Plus de 2,5 buts', (x, y) => x + y >= 3], 'plus3.5': ['Plus de 3,5 buts', (x, y) => x + y >= 4],
  'moins1.5': ['Moins de 1,5 but', (x, y) => x + y <= 1], 'moins2.5': ['Moins de 2,5 buts', (x, y) => x + y <= 2], 'moins3.5': ['Moins de 3,5 buts', (x, y) => x + y <= 3],
  'btts': ['Les deux marquent', (x, y) => x > 0 && y > 0], 'btts_non': ['Les deux ne marquent pas', (x, y) => x === 0 || y === 0],
  'dom1': ['Domicile marque', (x, y) => x >= 1], 'dom2': ['Domicile marque 2 buts ou plus', (x, y) => x >= 2],
  'ext1': ['Extérieur marque', (x, y) => y >= 1], 'ext2': ['Extérieur marque 2 buts ou plus', (x, y) => y >= 2],
  'dom_net': ['Domicile ne prend pas de but', (x, y) => y === 0], 'ext_net': ['Extérieur ne prend pas de but', (x, y) => x === 0],
  'ecart_dom2': ['Domicile gagne de 2 buts ou plus', (x, y) => x - y >= 2], 'ecart_ext2': ['Extérieur gagne de 2 buts ou plus', (x, y) => y - x >= 2],
});
export function probaFoot(g, cles) {                           // {joint, elements: [p], produit}
  const ok = cles.filter(k => ELEMENTS_FOOT[k]);
  let j = 0; const p = ok.map(() => 0);
  for (let x = 0; x <= 10; x++) for (let y = 0; y <= 10; y++) {
    const v = g[x][y]; let tous = true;
    ok.forEach((k, i) => { if (ELEMENTS_FOOT[k][1](x, y)) p[i] += v; else tous = false; });
    if (tous) j += v;
  }
  return { joint: j, elements: p, produit: p.reduce((a, b) => a * b, 1) };
}
const p12 = g => { let a = 0, b = 0; for (let x = 0; x <= 10; x++) for (let y = 0; y <= 10; y++) { if (x > y) a += g[x][y]; else if (x < y) b += g[x][y]; } return [a, b]; };
// λ, μ tels que les % 1 et 2 de la grille égalent la référence (Newton à 2 dimensions, différences finies) ; null si échec
export function recalerFoot(l, u, r, ref1, ref2) {
  if (!(ref1 > 0 && ref2 > 0 && ref1 + ref2 < 1)) return null;
  let a = Math.log(Math.max(l, 0.05)), b = Math.log(Math.max(u, 0.05));
  for (let it = 0; it < 40; it++) {
    const f = (aa, bb) => { const q = p12(grilleFoot(Math.exp(aa), Math.exp(bb), r)); return [q[0] - ref1, q[1] - ref2]; };
    const F = f(a, b);
    if (Math.abs(F[0]) < 1e-6 && Math.abs(F[1]) < 1e-6) return [Math.exp(a), Math.exp(b)];
    const h = 1e-4, Fa = f(a + h, b), Fb = f(a, b + h);
    const J = [[(Fa[0] - F[0]) / h, (Fb[0] - F[0]) / h], [(Fa[1] - F[1]) / h, (Fb[1] - F[1]) / h]];
    const det = J[0][0] * J[1][1] - J[0][1] * J[1][0];
    if (!isFinite(det) || Math.abs(det) < 1e-12) return null;
    let da = (J[1][1] * F[0] - J[0][1] * F[1]) / det, db = (-J[1][0] * F[0] + J[0][0] * F[1]) / det;
    const m = Math.max(Math.abs(da), Math.abs(db)); if (m > 0.5) { da *= 0.5 / m; db *= 0.5 / m; }
    a -= da; b -= db;
    if (Math.exp(a) > 8 || Math.exp(b) > 8 || Math.exp(a) < 0.02 || Math.exp(b) < 0.02) return null;
  }
  const q = p12(grilleFoot(Math.exp(a), Math.exp(b), r));
  return Math.abs(q[0] - ref1) < 1e-3 && Math.abs(q[1] - ref2) < 1e-3 ? [Math.exp(a), Math.exp(b)] : null;
}
// prix 1 N 2 → % sans marge (proportionnel)
export function sansMarge(prix) {
  if (!Array.isArray(prix) || prix.length !== 3 || !prix.every(x => x > 1)) return null;
  const inv = prix.map(x => 1 / x), s = inv.reduce((a, b) => a + b, 0);
  return inv.map(x => x / s);
}
export function calculFoot(m, cles, ref) {
  const g = grilleFoot(m.buts[0], m.buts[1], m.rho), algo = probaFoot(g, cles);
  const out = { algo };
  if (ref) {
    const lu = recalerFoot(m.buts[0], m.buts[1], m.rho, ref[0], ref[2]);
    if (lu) out.recale = probaFoot(grilleFoot(lu[0], lu[1], m.rho), cles);
  }
  return out;
}

// ── NBA ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
export function pAuMoinsStat(loi, T, att, n) {                 // la même que algo/basket.html (764, 918)
  n = Math.ceil(n);
  if (n <= 0) return 1;
  const lire = c => {
    const v = t => (c < t.length ? t[c] : 0);
    if (att <= T[0][0]) return v(T[0]);
    for (let i = 1; i < T.length; i++) { const a = T[i - 1], b = T[i]; if (att <= b[0]) return v(a) + (v(b) - v(a)) * (att - a[0]) / (b[0] - a[0]); }
    return v(T[T.length - 1]);
  };
  if (loi === 'empirique_decalee') {
    const L = T[T.length - 1];
    if (att <= L[0]) return Math.min(1, Math.max(0, lire(n)));
    const S = t => (t <= 0 ? 1 : t < L.length ? L[t] : 0), x = n - (att - L[0]), hi = Math.ceil(x), f = Math.min(1, Math.max(0, hi - x));
    return Math.min(1, Math.max(0, S(hi) * (1 - f) + S(hi - 1) * f));
  }
  return Math.min(1, Math.max(0, lire(n)));
}
export const tierNba = (min, T = DONNEES_COMBINES.nba.tiers) => (min < T[0] ? 0 : min < T[1] ? 1 : 2);
const ORDRE_EQ = ['D', 'X', 'S', 'T'];
// corrélation entre deux éléments (même règle que basket/nba/etude_combines_nba.rho) ; élément :
//   équipe {g:'eq', v:'D'|'X'|'S'|'T'} ; joueur {g:'jo', id, camp (0 dom, 1 ext), min, s}
export function rhoNba(a, b, L = DONNEES_COMBINES.nba.liens) {
  const g = k => (typeof L[k] === 'number' ? L[k] : 0);
  if (a.g === 'eq' && b.g === 'eq') {
    if (a.v === b.v) return 1;
    const k = [a.v, b.v].sort((x, y) => ORDRE_EQ.indexOf(x) - ORDRE_EQ.indexOf(y));
    return g(`eq|${k[0]}|${k[1]}`);
  }
  if (a.g === 'eq') [a, b] = [b, a];
  if (b.g === 'eq') {
    const t = tierNba(a.min);
    if (b.v === 'T') return g(`jo|${a.s}|total|${t}`);
    if (b.v === 'S') { const r = g(`jo|${a.s}|marge|${t}`); return a.camp === 0 ? r : -r; }
    const own = a.camp === 0 ? 'D' : 'X';
    return g(`jo|${a.s}|${b.v === own ? 'equipe' : 'adverse'}|${t}`);
  }
  if (a.id === b.id) {
    if (a.s === b.s) return 1;
    const k = [a.s, b.s].sort((x, y) => STATS_NBA.indexOf(x) - STATS_NBA.indexOf(y));
    return g(`mj|${k[0]}|${k[1]}|${tierNba(a.min)}`);
  }
  const fam = a.camp === b.camp ? 'co' : 'op', tt = [tierNba(a.min), tierNba(b.min)].sort().join('|');
  return g(`${fam}|${[a.s, b.s].sort().join('|')}|${tt}`);
}
// éléments NBA complets : {g, …, sens: 1 (au moins) | −1 (au plus / sous), p (probabilité de l'événement)}
export function calculNba(els, tirages = TIRAGES) {
  const ok = els.filter(e => e && e.p > 0 && e.p < 1).slice(0, MAX_LEGS);
  if (!ok.length) return null;
  const produit = ok.reduce((a, e) => a * e.p, 1);
  if (ok.length === 1) return { joint: ok[0].p, produit, elements: ok.map(e => e.p) };
  for (let i = 0; i < ok.length; i++) for (let j = i + 1; j < ok.length; j++)          // deux fois le même élément
    if (ok[i].g === ok[j].g && ok[i].g === 'eq' && ok[i].v === ok[j].v && ok[i].sens === -ok[j].sens && ok[i].n <= ok[j].n && ok[i].sens === -1) return { joint: 0, produit, elements: ok.map(e => e.p), contradictoire: true };
  const R = ok.map((a, i) => ok.map((b, j) => (i === j ? 1 : a.sens * b.sens * rhoNba(a, b))));
  const s = ok.map(e => phiInv(1 - e.p));
  return { joint: jointCopule(R, s, tirages), produit, elements: ok.map(e => e.p) };
}
// % d'un palier d'équipe : fam ∈ total, ecart, pts_dom, pts_ext ; p(≥ seuil) lu dans les paliers publiés
export function pPalier(m, fam, s) {
  if (fam === 'gagne') return s === 'dom' ? m.p_dom / 100 : 1 - m.p_dom / 100;
  const b = ((m.paliers || {})[fam] || {}).seuils || [];
  const x = b.find(z => z.s === s);
  return x ? x.p / 100 : null;
}
export const FAM_V = Object.freeze({ total: 'T', ecart: 'S', pts_dom: 'D', pts_ext: 'X' });
// une saisie de la page → élément complet (avec p), ou null
export function elementNba(m, q, questions) {
  if (q.t === 'gagne') return { g: 'eq', v: 'S', n: 1, sens: q.e === 'dom' ? 1 : -1, p: pPalier(m, 'gagne', q.e), lib: `Victoire ${q.e === 'dom' ? m.dom.nom : m.ext.nom}` };
  if (q.t === 'palier') {
    const p = pPalier(m, q.f, q.s); if (p == null) return null;
    const sens = q.sens === -1 ? -1 : 1, lib = { total: 'Total du match', ecart: `Écart ${m.dom.nom}`, pts_dom: `Points ${m.dom.nom}`, pts_ext: `Points ${m.ext.nom}` }[q.f];
    return { g: 'eq', v: FAM_V[q.f], n: q.s, sens, p: sens === 1 ? p : 1 - p, lib: `${lib} ${sens === 1 ? 'au moins' : 'moins de'} ${q.s}` };
  }
  if (q.t === 'joueur') {
    const camp = q.camp === 1 ? 1 : 0, L = ((m.joueurs || {})[camp ? 'ext' : 'dom'] || []), j = L.find(z => z.id === q.id);
    if (!j || !STATS_NBA.includes(q.s)) return null;
    const ligne = (j.s || {})[q.s], C = (questions || {})[q.s], mn = ((j.s || {}).minutes || [0])[0];
    if (!ligne || !C || !C.table) return null;
    // 1176 : le % « au moins N » propre au joueur (j.t, études 1168-1174), le même que sur sa fiche ; sinon la table commune
    const tj = ((j.t || {})[q.s]) || null, pj = tj && q.n >= 1 && q.n <= tj.length ? tj[q.n - 1] : null;
    const p = pj != null ? pj : pAuMoinsStat(C.loi, C.table, ligne[0], q.n), sens = q.sens === -1 ? -1 : 1;
    return { g: 'jo', id: q.id, camp, min: mn, s: q.s, n: q.n, sens, p: sens === 1 ? p : 1 - p,
      lib: `${j.nom} ${sens === 1 ? 'au moins' : 'moins de'} ${q.n} ${LIB_STATS[q.s]}` };
  }
  return null;
}

// ── jugement ─────────────────────────────────────────────────────────────────────────────────────────────────────────
export function jugerFoot(cles, score) {
  if (!Array.isArray(score) || score.length !== 2) return null;
  const [x, y] = score.map(Number);
  return cles.every(k => ELEMENTS_FOOT[k] && ELEMENTS_FOOT[k][1](x, y));
}
export function jugerNba(qs, fin) {                            // fin : match terminé (pd, pe, joueurs.dom/ext[].r)
  if (!fin || fin.pd == null || fin.pe == null) return null;
  const val = { D: fin.pd, X: fin.pe, S: fin.pd - fin.pe, T: fin.pd + fin.pe };
  for (const q of qs) {
    let v;
    if (q.t === 'gagne') { v = val.S; if (!(q.e === 'dom' ? v >= 1 : v <= -1)) return false; continue; }
    if (q.t === 'palier') v = val[FAM_V[q.f]];
    else if (q.t === 'joueur') {
      const j = (((fin.joueurs || {})[q.camp === 1 ? 'ext' : 'dom']) || []).find(z => z.id === q.id);
      if (!j || !Array.isArray(j.r)) return null;                 // pas de feuille : en attente (ou n'a pas joué : annulé plus loin)
      v = j.r[NOMS18.indexOf(q.s)];
      if (v == null) return null;
    } else return null;
    const n = q.t === 'palier' ? q.s : q.n;
    if (!((q.sens === -1) ? v < n : v >= n)) return false;
  }
  return true;
}
export function bilan(J) {                                     // lignes jugées → réussite, rendement à blanc (mise 1)
  const L = J.filter(e => e.issue === 'gagne' || e.issue === 'perdu'), n = L.length;
  if (!n) return { n: 0 };
  const g = L.filter(e => e.issue === 'gagne').length, att = L.reduce((a, e) => a + (e.p_juste || 0), 0) / n;
  const gain = L.reduce((a, e) => a + (e.issue === 'gagne' ? e.cote - 1 : -1), 0);
  const ec = L.reduce((a, e) => a + (e.cote * (e.p_juste || 0) - 1), 0) / n;
  return { n, gagnes: g, reussite: g / n, annoncee: att, rendement: gain / n, ecart_moyen: ec, conclu: n >= 30 };
}

// ── coffre ───────────────────────────────────────────────────────────────────────────────────────────────────────────
async function lire(env, cle) { try { const o = await env.COFFRE.get(cle); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; } }
async function lireJournal(env) { const j = await lire(env, CLE_JOURNAL); return Array.isArray(j && j.lignes) ? j.lignes : []; }
async function ecrireJournal(env, L) { await env.COFFRE.put(CLE_JOURNAL, JSON.stringify({ paquet: 1141, lignes: L.slice(-JOURNAL_MAX) })); }

function compactFoot(doc, prix) {
  const now = Date.now();
  return ((doc && doc.matchs) || []).filter(m => m && !m.fini && !m.attente && Array.isArray(m.buts) && m.rho != null && Date.parse(m.debut || '') > now - 3 * 3600e3)
    .slice(0, 200).map(m => {
      const c = (((prix || {}).matchs || {})[m.id] || {}).j;
      const der = Array.isArray(c) && c.length === 3 ? c.map(z => { const L = (z && z.c) || []; return L.length ? L[L.length - 1][1] : null; }) : null;
      return { id: m.id, debut: m.debut, comp: m.comp || m.div, dom: m.dom, ext: m.ext, buts: m.buts, rho: m.rho, ref: der ? sansMarge(der) : null };
    });
}
function compactNba(doc) {
  const now = Date.now();
  const L = ((doc && doc.matchs) || []).filter(m => m && m.statut === 'a_venir' && Date.parse(m.debut || '') > now - 3 * 3600e3).slice(0, 40);
  return L.map(m => ({ id: m.id, debut: m.debut, dom: m.dom, ext: m.ext, p_dom: m.p_dom, paliers: m.paliers || null,
    joueurs: Object.fromEntries(['dom', 'ext'].map(c => [c, (((m.joueurs || {})[c]) || []).filter(j => ((j.s || {}).minutes || [0])[0] >= DONNEES_COMBINES.nba.min_minutes)
      .slice(0, 9).map(j => {
        const t = Object.fromEntries(STATS_NBA.filter(s => ((j.t || {})[s] || []).length).map(s => [s, j.t[s]]));   // 1176 : % propres au joueur
        return Object.assign({ id: j.id, nom: j.nom, incertain: j.incertain ? 1 : 0, s: Object.fromEntries(['minutes', ...STATS_NBA].filter(s => (j.s || {})[s]).map(s => [s, j.s[s]])) },
          Object.keys(t).length ? { t } : {});
      })])) }));
}
async function juger(env, L) {                                 // juge les lignes en attente dont le match est fini
  const att = L.filter(e => !e.issue || e.issue === 'attente');
  if (!att.length) return false;
  let foot = null, nba = null, change = false;
  if (att.some(e => e.sport === 'foot')) foot = await lire(env, 'site/algo/foot.json');
  if (att.some(e => e.sport === 'nba')) nba = await lire(env, 'site/algo/nba_plus.json');
  const finis = {};
  ((foot && foot.matchs) || []).forEach(m => { if (m && m.id && m.fini && m.score) finis['foot:' + m.id] = m; });
  ((nba && nba.matchs) || []).forEach(m => { if (m && m.statut === 'termine') finis['nba:' + m.id] = m; });
  for (const e of att) {
    const f = finis[e.sport + ':' + e.match];
    if (!f) { if (Date.now() - Date.parse(e.debut || 0) > 10 * 86400e3) { e.issue = 'annule'; change = true; } continue; }
    let r = null;
    if (e.sport === 'foot') r = jugerFoot(e.cles, Array.isArray(f.s90) ? f.s90 : f.score);
    else {
      r = jugerNba(e.qs, f);
      if (r === null && Date.now() - Date.parse(e.debut || 0) > 2 * 86400e3) { e.issue = 'annule'; change = true; continue; }   // joueur absent de la feuille : comme un book (annulé)
    }
    if (r === null) continue;
    e.issue = r ? 'gagne' : 'perdu'; e.juge = new Date().toISOString(); change = true;
  }
  return change;
}

export async function adminCombines(req, env, url) {
  const p = url.pathname;
  if (p === '/compte/admin/combines' && req.method === 'GET') return new Response(pageCombines(), { headers: { 'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'private, no-store', 'X-Robots-Tag': 'noindex', 'X-Frame-Options': 'DENY', 'Referrer-Policy': 'no-referrer',
    'Content-Security-Policy': "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'" } });
  if (p === '/compte/admin/api/combines/matchs' && req.method === 'GET') {
    const [foot, prix, nba] = await Promise.all([lire(env, 'site/algo/foot.json'), lire(env, 'prive/site/bilan_cotes/foot_direct.json'), lire(env, 'site/algo/nba_plus.json')]);
    return rep({ ok: true, foot: compactFoot(foot, prix), nba: compactNba(nba), questions: (((nba || {}).questions_comp || {}).N) || {},
      verdicts: { foot: DONNEES_COMBINES.foot.verdicts, nba: DONNEES_COMBINES.nba.verdicts } });
  }
  if (p === '/compte/admin/api/combines/journal' && req.method === 'GET') {
    const L = await lireJournal(env);
    if (await juger(env, L)) await ecrireJournal(env, L);
    const parBook = {};
    Object.keys(BOOKS).forEach(b => { parBook[b] = bilan(L.filter(e => e.book === b)); });
    return rep({ ok: true, lignes: L.slice(-100).reverse(), bilan: bilan(L), par_book: parBook,
      par_sport: { foot: bilan(L.filter(e => e.sport === 'foot')), nba: bilan(L.filter(e => e.sport === 'nba')) } });
  }
  if (p === '/compte/admin/api/combines/noter' && req.method === 'POST') {
    let b = null; try { b = await req.json(); } catch (e) { b = null; }
    const err = verifierNote(b);
    if (err) return rep({ ok: false, erreur: err }, 400);
    const L = await lireJournal(env);
    L.push({ t: new Date().toISOString(), sport: b.sport, match: b.match, debut: b.debut, dom: String(b.dom).slice(0, 60), ext: String(b.ext).slice(0, 60),
      cles: b.sport === 'foot' ? b.cles : undefined, qs: b.sport === 'nba' ? b.qs : undefined, libs: (b.libs || []).map(x => String(x).slice(0, 90)).slice(0, MAX_LEGS),
      book: b.book, cote: Math.round(b.cote * 100) / 100, p_algo: b.p_algo, p_indep: b.p_indep, p_recale: b.p_recale ?? null,
      p_juste: b.p_recale ?? b.p_algo, issue: 'attente' });
    await ecrireJournal(env, L);
    return rep({ ok: true, n: L.length });
  }
  return null;
}
export function verifierNote(b) {
  if (!b || typeof b !== 'object') return 'corps';
  if (!['foot', 'nba'].includes(b.sport)) return 'sport';
  if (!BOOKS[b.book]) return 'book';
  if (!(typeof b.cote === 'number' && b.cote > 1.01 && b.cote < 1000)) return 'cote';
  if (!(typeof b.p_algo === 'number' && b.p_algo > 0 && b.p_algo < 1)) return 'p_algo';
  if (typeof b.match !== 'string' || !b.match || b.match.length > 80) return 'match';
  if (b.sport === 'foot' && !(Array.isArray(b.cles) && b.cles.length >= 2 && b.cles.length <= MAX_LEGS && b.cles.every(k => ELEMENTS_FOOT[k]))) return 'elements';
  if (b.sport === 'nba' && !(Array.isArray(b.qs) && b.qs.length >= 2 && b.qs.length <= MAX_LEGS && b.qs.every(q => q && ['gagne', 'palier', 'joueur'].includes(q.t)))) return 'elements';
  return null;
}

// ── la page ──────────────────────────────────────────────────────────────────────────────────────────────────────────
export const CARTE_COMBINES = `<div class="c"><b>🧩 Combinés (privé)</b><br><small>1141 : prix juste d'un « Créer son pari » foot ou NBA, comparé à Winamax / Betclic, journal à blanc.</small><br><a href="/compte/admin/combines" style="color:#2ee6ff">Ouvrir</a></div>`;

export function pageCombines() {
  // les fonctions de calcul sont envoyées telles quelles à la page (une seule source)
  const F = [phiInv, generateur, cholesky, jointCopule, grilleFoot, probaFoot, recalerFoot, pAuMoinsStat, rhoNba, calculNba, pPalier, elementNba]
    .map(f => f.toString()).join('\n');
  const consts = `var __name=function(f){return f;};   // 1148 : wrangler (keepNames) glisse des __name(…) dans le code des fonctions
const TIRAGES=${TIRAGES},MAX_LEGS=${MAX_LEGS},STATS_NBA=${JSON.stringify(STATS_NBA)},LIB_STATS=${JSON.stringify(LIB_STATS)},FAM_V=${JSON.stringify(FAM_V)},ORDRE_EQ=${JSON.stringify(ORDRE_EQ)},BOOKS=${JSON.stringify(BOOKS)};
const DONNEES_COMBINES=${JSON.stringify(DONNEES_COMBINES)};const tierNba=(min,T=DONNEES_COMBINES.nba.tiers)=>(min<T[0]?0:min<T[1]?1:2);
const p12=${p12.toString()};
const ELEMENTS_FOOT={${Object.entries(ELEMENTS_FOOT).map(([k, v]) => `${JSON.stringify(k)}:[${JSON.stringify(v[0])},${v[1].toString()}]`).join(',')}};`;
  return `<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Combinés · Game Set Algo</title><style>
body{font:15px system-ui,sans-serif;background:#0e0a24;color:#f4f1ff;margin:0;padding:14px;max-width:760px;margin:auto}
.c{background:#1b1342;border-radius:12px;padding:12px;margin:10px 0}h1{font-size:20px;margin:6px 0}h2{font-size:16px;margin:4px 0 8px}
small,.m{color:#a99fd6}button,input,select{font:inherit;padding:10px;border-radius:9px;border:1px solid #443a7a;background:#0e0a24;color:#f4f1ff;box-sizing:border-box}
button.on,button.p{background:#2ee6ff;color:#0e0a24;font-weight:700;border:0}.ong{display:flex;gap:6px}.ong button{flex:1}
select,input{width:100%}label{display:block;margin:8px 0 2px;color:#a99fd6;font-size:13px}
.el{display:flex;justify-content:space-between;gap:8px;padding:8px 0;border-top:1px solid #2c2360}.el:first-child{border-top:0}
.ch{display:flex;flex-wrap:wrap;gap:6px}.ch button{padding:8px 10px;font-size:14px}.ch button.on{background:#2ee6ff;color:#0e0a24}
.gros{font-size:26px;font-weight:800}.ok{color:#5ef08a}.non{color:#ff7a90}.lig{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.t{background:#0e0a24;border-radius:10px;padding:10px}.t b{display:block;font-size:20px}table{width:100%;border-collapse:collapse;font-size:13px}
td,th{padding:6px 4px;border-top:1px solid #2c2360;text-align:left;vertical-align:top}a{color:#2ee6ff}
</style></head><body>
<h1>🧩 Combinés d'un même match</h1>
<p class="m">Privé. Le prix juste d'un combiné selon l'algo, à comparer à la cote du book. Rien n'est conclu avant 30 combinés jugés.</p>
<div class="ong"><button id="o_foot" class="on">⚽ Foot</button><button id="o_nba">🏀 NBA</button></div>
<div class="c"><label>Match</label><select id="match"></select><div id="elts"></div></div>
<div class="c" id="sel"><small>Choisis au moins 2 éléments.</small></div>
<div class="c"><h2>Cote du book</h2><div class="lig"><div><label>Book</label><select id="book">${Object.entries(BOOKS).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}</select></div>
<div><label>Cote du combiné</label><input id="cote" inputmode="decimal" placeholder="ex. 3,45"></div></div><div id="ecart" style="margin-top:8px"></div>
<button class="p" id="noter" style="width:100%;margin-top:8px">Noter à blanc (aucune mise)</button><div id="msg"></div></div>
<div class="c"><h2>Journal à blanc</h2><div id="bil"><small>…</small></div><div id="jr"></div></div>
<p><a href="/compte/admin">← Administration</a></p>
<script>
${consts}
${F}
const $=i=>document.getElementById(i),e=s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;'),pc=p=>(100*p).toFixed(1).replace('.',',')+' %',cj=p=>p>0?(1/p).toFixed(2).replace('.',','):'—';
let D=null,sport='foot',choix=[],res=null;
function matchs(){return sport==='foot'?D.foot:D.nba;}
function m0(){return matchs().find(m=>m.id===$('match').value);}
function remplir(){const L=matchs();$('match').innerHTML=L.length?L.map(m=>'<option value="'+e(m.id)+'">'+e(new Date(m.debut).toLocaleString('fr-FR',{weekday:'short',day:'2-digit',hour:'2-digit',minute:'2-digit'}))+' · '+e(sport==='foot'?m.dom+' – '+m.ext:m.dom.nom+' – '+m.ext.nom)+'</option>').join(''):'<option>Aucun match à venir</option>';choix=[];elements();}
function bouton(cle,lib,p){const on=choix.some(c=>JSON.stringify(c)===JSON.stringify(cle));return '<button data-c=\\''+e(JSON.stringify(cle))+'\\' class="'+(on?'on':'')+'">'+e(lib)+(p!=null?' · '+pc(p):'')+'</button>';}
function elements(){const m=m0();if(!m){$('elts').innerHTML='';calculer();return;}
 if(sport==='foot'){const g=grilleFoot(m.buts[0],m.buts[1],m.rho);
  const grp=[['Résultat',['1','N','2','1N','N2','12','ecart_dom2','ecart_ext2']],['Buts',['plus1.5','plus2.5','plus3.5','moins1.5','moins2.5','moins3.5']],['Équipes',['btts','btts_non','dom1','dom2','ext1','ext2','dom_net','ext_net']]];
  $('elts').innerHTML='<small>Domicile : '+e(m.dom)+' · Extérieur : '+e(m.ext)+(m.ref?' · prix de référence relevé ✓':' · pas de prix de référence')+'</small>'+grp.map(([t,ks])=>'<label>'+t+'</label><div class="ch">'+ks.map(k=>bouton(k,ELEMENTS_FOOT[k][0],probaFoot(g,[k]).joint)).join('')+'</div>').join('');}
 else{let h='<label>Victoire</label><div class="ch">'+bouton({t:'gagne',e:'dom'},m.dom.nom,m.p_dom/100)+bouton({t:'gagne',e:'ext'},m.ext.nom,1-m.p_dom/100)+'</div>';
  const P=m.paliers||{};[['total','Total du match'],['ecart','Écart '+m.dom.nom+' (négatif : '+m.ext.nom+')'],['pts_dom','Points '+m.dom.nom],['pts_ext','Points '+m.ext.nom]].forEach(([f,t])=>{const S=((P[f]||{}).seuils)||[];if(!S.length)return;
   h+='<label>'+e(t)+'</label><div class="ch">'+S.map(z=>bouton({t:'palier',f,s:z.s,sens:1},'≥ '+z.s,z.p/100)+bouton({t:'palier',f,s:z.s,sens:-1},'< '+z.s,1-z.p/100)).join('')+'</div>';});
  ['dom','ext'].forEach((c,ci)=>{(m.joueurs[c]||[]).forEach(j=>{h+='<label>'+e(j.nom)+(j.incertain?' (incertain)':'')+' · '+e((c==='dom'?m.dom:m.ext).nom)+'</label><div class="ch">';
   STATS_NBA.forEach(s=>{const L=j.s[s];const C=D.questions[s];if(!L||!C)return;const base=Math.max(1,Math.round(L[0]));[base-2,base,base+2].filter(n=>n>=1).forEach(n=>{const q={t:'joueur',camp:ci,id:j.id,s,n,sens:1},el=elementNba(m,q,D.questions);if(el)h+=bouton(q,n+'+ '+LIB_STATS[s],el.p);});});h+='</div>';});});
  $('elts').innerHTML=h;}
 document.querySelectorAll('#elts button').forEach(b=>b.onclick=()=>{const c=JSON.parse(b.dataset.c),i=choix.findIndex(x=>JSON.stringify(x)===JSON.stringify(c));if(i>=0)choix.splice(i,1);else if(choix.length<MAX_LEGS)choix.push(c);elements();});
 calculer();}
function calculer(){const m=m0();res=null;if(!m||choix.length<2){$('sel').innerHTML='<small>Choisis au moins 2 éléments (6 au plus).</small>';ecart();return;}
 let libs,algo,indep,recale=null,note='';
 if(sport==='foot'){const g=grilleFoot(m.buts[0],m.buts[1],m.rho),r=probaFoot(g,choix);libs=choix.map(k=>ELEMENTS_FOOT[k][0]);algo=r.joint;indep=r.produit;
  if(m.ref){const lu=recalerFoot(m.buts[0],m.buts[1],m.rho,m.ref[0],m.ref[2]);if(lu)recale=probaFoot(grilleFoot(lu[0],lu[1],m.rho),choix).joint;}
  note='Grille des scores de l\\'algo'+(recale!=null?' ; « recalé » : même grille, % 1 et 2 alignés sur le prix de référence relevé (marge retirée).':'.');}
 else{const els=choix.map(q=>elementNba(m,q,D.questions)).filter(Boolean);libs=els.map(x=>x.lib);const r=calculNba(els);if(!r){$('sel').innerHTML='<small>Calcul impossible.</small>';return;}algo=r.joint;indep=r.produit;
  note=r.contradictoire?'Éléments contradictoires.':'% de chaque élément : ceux de l\\'algo ; liens : étude 1141 (tirages).';}
 res={libs,algo,indep,recale};const juste=recale!=null?recale:algo;
 $('sel').innerHTML='<h2>Ton combiné</h2>'+libs.map(l=>'<div class="el"><span>'+e(l)+'</span></div>').join('')+'<div class="lig" style="margin-top:8px"><div class="t"><small>Prix juste'+(recale!=null?' (recalé)':' (algo)')+'</small><b>'+cj(juste)+'</b><small>'+pc(juste)+'</small></div><div class="t"><small>Si on multipliait les %</small><b>'+cj(indep)+'</b><small>effet du lien × '+(indep>0?(algo/indep).toFixed(2).replace('.',','):'—')+'</small></div></div>'+(recale!=null?'<p class="m">Algo seul : '+cj(algo)+' ('+pc(algo)+')</p>':'')+'<p class="m">'+e(note)+'</p>';ecart();}
function coteSaisie(){const v=parseFloat(String($('cote').value).replace(',','.'));return isFinite(v)&&v>1.01?v:null;}
function ecart(){const c=coteSaisie();if(!res||!c){$('ecart').innerHTML='';return;}const juste=res.recale!=null?res.recale:res.algo,x=c*juste-1;
 $('ecart').innerHTML='<p>Cote du book '+c.toFixed(2).replace('.',',')+' contre prix juste '+cj(juste)+' : <b class="'+(x>0?'ok':'non')+'">'+(x>0?'+':'')+(100*x).toFixed(1).replace('.',',')+' %</b></p><small>Au-dessus de 0 : le book paie plus que le prix juste de l\\'algo. Rien n\\'est prouvé avant 30 combinés jugés.</small>';}
$('cote').oninput=ecart;
$('noter').onclick=()=>{const m=m0(),c=coteSaisie();if(!m||!res||!c){$('msg').innerHTML='<small class="non">Choisis un combiné et tape la cote.</small>';return;}
 const b={sport,match:m.id,debut:m.debut,dom:sport==='foot'?m.dom:m.dom.nom,ext:sport==='foot'?m.ext:m.ext.nom,libs:res.libs,book:$('book').value,cote:c,p_algo:res.algo,p_indep:res.indep,p_recale:res.recale};
 if(sport==='foot')b.cles=choix.slice();else b.qs=choix.slice();
 fetch('/compte/admin/api/combines/noter',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(r=>r.json()).then(o=>{$('msg').innerHTML=o.ok?'<small class="ok">Noté ('+o.n+' au journal).</small>':'<small class="non">Refusé : '+e(o.erreur)+'</small>';journal();}).catch(()=>{$('msg').innerHTML='<small class="non">Erreur réseau : rien n\\'est noté.</small>';});};
function blk(t,b){if(!b||!b.n)return '<p><b>'+t+'</b> : aucun combiné jugé.</p>';return '<p><b>'+t+'</b> : '+b.n+' jugés · réussite '+pc(b.reussite)+' (annoncée '+pc(b.annoncee)+') · rendement à blanc <b class="'+(b.rendement>0?'ok':'non')+'">'+(b.rendement>0?'+':'')+(100*b.rendement).toFixed(1).replace('.',',')+' %</b> · écart moyen au prix juste '+(100*b.ecart_moyen).toFixed(1).replace('.',',')+' %'+(b.conclu?'':' · <small>moins de 30 : rien de conclu</small>')+'</p>';}
function journal(){fetch('/compte/admin/api/combines/journal',{cache:'no-store'}).then(r=>r.json()).then(o=>{$('bil').innerHTML=blk('Tout',o.bilan)+blk('Winamax',o.par_book.winamax)+blk('Betclic',o.par_book.betclic)+blk('Foot',o.par_sport.foot)+blk('NBA',o.par_sport.nba);
 $('jr').innerHTML=o.lignes.length?'<table><tr><th>Match</th><th>Combiné</th><th>Book</th><th>Issue</th></tr>'+o.lignes.map(l=>'<tr><td>'+e(l.dom+' – '+l.ext)+'</td><td>'+e((l.libs||[]).join(' + '))+'<br><small>juste '+cj(l.p_juste)+'</small></td><td>'+e(BOOKS[l.book]||l.book)+' '+String(l.cote).replace('.',',')+'</td><td class="'+(l.issue==='gagne'?'ok':l.issue==='perdu'?'non':'')+'">'+e({gagne:'✅',perdu:'❌',annule:'annulé',attente:'en attente'}[l.issue]||l.issue)+'</td></tr>').join('')+'</table>':'<small>Rien de noté.</small>';}).catch(()=>{$('bil').innerHTML='<small>Lecture impossible.</small>';});}
$('o_foot').onclick=()=>{sport='foot';$('o_foot').className='on';$('o_nba').className='';remplir();};
$('o_nba').onclick=()=>{sport='nba';$('o_nba').className='on';$('o_foot').className='';remplir();};
$('match').onchange=()=>{choix=[];elements();};
fetch('/compte/admin/api/combines/matchs',{cache:'no-store'}).then(r=>r.json()).then(o=>{D=o;remplir();}).catch(()=>{$('elts').innerHTML='<small>Lecture impossible.</small>';});
journal();
</script></body></html>`;
}
