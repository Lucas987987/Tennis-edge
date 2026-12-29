// 28/12/2026 (paquet 1142, Lucas : « Je veux un suivi bankroll sur le site. On peut rentrer manuellement les tickets et
// mettre une photo ou un partage du pari. Il faudrait que le site puisse valider automatiquement en fonction du résultat.
// Et les personnes peuvent faire un concours de bankroll pour gagner des abos. Il y aurait la nôtre. Il faut qu'il nous
// batte pour être éligible. ») — Décisions de Lucas (28/12) : concours en bankroll FICTIVE ; « la nôtre » est celle de
// Lucas, à la main, « pour montrer comment utiliser l'algo » ; photo lue GRATUITEMENT et jamais enregistrée ; bankroll
// publique ou privée au choix du joueur ; ouvert à tout compte gratuit.
//
// RÈGLES (écrites avant le code)
// 1. COMPTE : un compte confirmé (gratuit) suffit. Stockage au coffre : bankroll/u/<compte>.json (réglages + tickets,
//    au plus TICKETS_MAX, les plus anciens jugés partent d'abord). La photo d'un ticket est lue SUR LE TÉLÉPHONE
//    (lecteur de texte embarqué, /lecteur/…, servi par le site) : elle n'est jamais envoyée ni enregistrée, seul le
//    ticket reconnu (et corrigé par le joueur) l'est.
// 2. TICKET : 1 à 10 sélections, une cote totale (celle du book), une mise. Chaque sélection est soit un MARCHÉ VÉRIFIABLE
//    sur un match du site (foot : 1 N 2, double chance, plus/moins de X,5 buts, les deux marquent ; tennis : vainqueur ;
//    basket NBA, EuroLeague, EuroCup : vainqueur, total plus/moins, handicap ; NBA : points, rebonds, passes,
//    points + rebonds + passes, tirs à 3 réussis d'un joueur, plus/moins de X,5), soit « autre » (texte libre, résultat
//    donné par le joueur). Un ticket entièrement vérifiable est jugé AUTOMATIQUEMENT avec les résultats des fichiers du
//    site (foot : score à 90 minutes en coupe ; NBA : feuille du joueur) ; un joueur absent de la feuille → sélection
//    annulée, comme chez un book. Sélection annulée : sa cote est retirée si elle est connue, sinon le ticket est
//    remboursé. Un ticket avec « autre » est « non vérifié » : jamais au concours, signalé comme tel s'il est public.
// 3. HEURE : vérifiée ici, jamais celle du téléphone. Un ticket saisi après le début d'un de ses matchs est « tardif » :
//    gardé dans le suivi, signalé, jamais au concours.
// 4. CONCOURS DU MOIS (heure de Paris), FICTIF, gratuit, sans obligation d'achat ni argent réel : chaque participant part
//    de JETONS jetons le 1er. Ticket du concours : entièrement vérifiable, saisi avant le premier match, mise ≤ MISE_MAX_PART
//    des jetons disponibles (jetons − mises en cours), au plus CONCOURS_JOUR tickets par jour, et cote PLAUSIBLE :
//    cote ≤ PLAUSIBLE × (cote juste de l'algo des sélections ; une sélection sans % de l'algo compte pour COTE_INCONNUE).
//    Classement : jetons à la fin (mises en cours rendues). ÉLIGIBLE au lot : au moins CONCOURS_MIN tickets jugés et
//    plus de jetons que la bankroll de Game Set Algo (celle du compte administrateur, ses tickets du concours sont
//    publics). Lot : un accès Plus, donné à la main par Lucas ; le 1er du mois, une alerte lui donne le gagnant (comme
//    l'Arena). Aucun conseil : le site ne propose aucun pari, il compte ceux que le joueur a saisis.
// 5. PUBLIC : un joueur peut rendre sa bankroll publique (pseudo de l'Arena, ou « Joueur XXXX ») : bilan et tickets
//    visibles à /bankroll?p=<pseudo>. Privée par défaut. Aucun e-mail n'est jamais montré.
import { utilisateur, rep, memeOrigine, corps, alerteAdmin, estAdmin } from './comptes.js';
import { catalogueDe } from './ticket.js';
import { pseudoParDefaut, memeJoueur } from './arena.js';
import { pAuMoinsStat } from './combines.js';

export const TICKETS_MAX = 500, SEL_MAX = 10, JETONS = 1000, MISE_MAX_PART = 0.10, CONCOURS_JOUR = 5, CONCOURS_MIN = 10;
export const PLAUSIBLE = 1.5, COTE_INCONNUE = 2.5, JOURS_MATCHS = 7;
export const STATS_JOUEUR = Object.freeze({ points: 'Points', rebonds: 'Rebonds', passes: 'Passes', pra: 'Points + rebonds + passes', t3: 'Tirs à 3 réussis' });
const NOMS18 = ['minutes', 'points', 't2_reussis', 't2_tentes', 't3_reussis', 't3_tentes', 'lf_reussis', 'lf_tentes', 'rebonds_off',
  'rebonds_def', 'rebonds', 'passes', 'interceptions', 'pertes', 'contres', 'fautes', 'fautes_provoquees', 'evaluation'];
const STAT_IX = { points: [1], rebonds: [10], passes: [11], pra: [1, 10, 11], t3: [4] };
const STAT_TABLE = { points: 'points', rebonds: 'rebonds', passes: 'passes', t3: 't3_reussis' };
const cle = (id) => `bankroll/u/${id}.json`, CLE_ATTENTE = 'bankroll/attente.json', cleConcours = (m) => `bankroll/concours/${m}.json`;
const jourParis = (t) => new Date(t).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
export const moisParis = (t) => jourParis(t).slice(0, 7);
const r2 = (x) => Math.round(x * 100) / 100;
const instant = (d) => { const s = String(d || ''); return Date.parse(/(Z|[+-]\d\d:?\d\d)$/.test(s) ? s : s + 'Z'); };
const ligneOk = (x) => typeof x === 'number' && isFinite(x) && Math.abs(x) < 1000 && Math.abs(x * 2 % 2) === 1;   // toujours X,5

async function lireJ(env, k) { try { const o = await env.COFFRE.get(k); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; } }
async function lireE(env, k) { const o = await env.COFFRE.get(k); if (!o) return { x: null, etag: null }; try { return { x: JSON.parse(await o.text()), etag: o.etag }; } catch (e) { return { x: null, etag: o.etag }; } }
const ecrire = (env, k, x, etag) => env.COFFRE.put(k, JSON.stringify(x), { httpMetadata: { contentType: 'application/json' }, ...(etag ? { onlyIf: { etagMatches: etag } } : {}) });

// ── les sélections ───────────────────────────────────────────────────────────────────────────────────────────────────
// sélection : {s:'foot'|'tennis'|'basket', id, m, …, debut, a, b} ; m :
//   foot   'res' {k: 1|N|2|1N|N2|12} · 'buts' {sens: 1 plus|-1 moins, ligne} · 'btts' {k: 'oui'|'non'}
//   tennis 'vainqueur' {k: 1|2}
//   basket 'vainqueur' {k: 1|2} · 'total' {sens, ligne} · 'handicap' {k: 1|2, ligne (ex. −5,5 : gagne de 6 ou plus)}
//          'joueur' {j (id), nom, stat, sens, ligne, camp: 0|1} (NBA)
//   'autre' {texte} : non vérifiable
export function verifierSelection(x) {
  if (!x || typeof x !== 'object') return 'selection';
  if (x.m === 'autre') return typeof x.texte === 'string' && x.texte.trim().length >= 3 && x.texte.length <= 140 ? null : 'texte';
  if (!['foot', 'tennis', 'basket'].includes(x.s) || typeof x.id !== 'string' || !x.id || x.id.length > 80) return 'match';
  const sens = x.sens === 1 || x.sens === -1;
  if (x.s === 'foot') {
    if (x.m === 'res') return ['1', 'N', '2', '1N', 'N2', '12'].includes(x.k) ? null : 'choix';
    if (x.m === 'buts') return sens && ligneOk(x.ligne) && x.ligne > 0 && x.ligne < 15 ? null : 'ligne';
    if (x.m === 'btts') return ['oui', 'non'].includes(x.k) ? null : 'choix';
    return 'marche';
  }
  if (x.s === 'tennis') return x.m === 'vainqueur' && ['1', '2'].includes(x.k) ? null : 'marche';
  if (x.m === 'vainqueur') return ['1', '2'].includes(x.k) ? null : 'choix';
  if (x.m === 'total') return sens && ligneOk(x.ligne) && x.ligne > 50 ? null : 'ligne';
  if (x.m === 'handicap') return ['1', '2'].includes(x.k) && ligneOk(x.ligne) && Math.abs(x.ligne) < 60 ? null : 'ligne';
  if (x.m === 'joueur') return STATS_JOUEUR[x.stat] && sens && ligneOk(x.ligne) && x.ligne > 0 && typeof x.j === 'string' && x.j.length <= 40 && (x.camp === 0 || x.camp === 1) ? null : 'joueur';
  return 'marche';
}
export function libelle(x) {
  const ab = `${x.a || '?'} – ${x.b || '?'}`, sens = x.sens === 1 ? 'Plus de' : 'Moins de', l = String(x.ligne).replace('.', ',');
  const eq = (k) => (k === '1' ? x.a : x.b) || (k === '1' ? 'domicile' : 'extérieur');
  if (x.m === 'autre') return x.texte;
  if (x.m === 'res') return `${ab} : ${{ 1: `victoire ${x.a}`, N: 'match nul', 2: `victoire ${x.b}`, '1N': `${x.a} ou nul`, N2: `nul ou ${x.b}`, 12: 'pas de nul' }[x.k]}`;
  if (x.m === 'buts') return `${ab} : ${sens.toLowerCase()} ${l} buts`;
  if (x.m === 'btts') return `${ab} : les deux marquent ${x.k === 'oui' ? 'oui' : 'non'}`;
  if (x.m === 'vainqueur') return `${ab} : victoire ${eq(x.k)}`;
  if (x.m === 'total') return `${ab} : total ${sens.toLowerCase()} ${l}`;
  if (x.m === 'handicap') return `${ab} : ${eq(x.k)} ${x.ligne > 0 ? '+' : ''}${l}`;
  if (x.m === 'joueur') return `${x.nom || 'Joueur'} (${ab}) : ${sens.toLowerCase()} ${l} ${STATS_JOUEUR[x.stat].toLowerCase()}`;
  return ab;
}

// ── jugement d'une sélection : true (passe), false (perdue), 'annule', undefined (pas encore) ──────────────────────────
// R : résultats {foot: {id: [x, y]}, basket: {id: {pd, pe, joueurs}}, tennis: [{home, away, gagnant, debut}]}
export function jugerSelection(x, R) {
  if (x.m === 'autre') return x.resultat === 'gagne' ? true : x.resultat === 'perdu' ? false : x.resultat === 'annule' ? 'annule' : undefined;
  if (x.s === 'foot') {
    const sc = (R.foot || {})[x.id];
    if (!Array.isArray(sc)) return undefined;
    const [a, b] = sc.map(Number);
    if (x.m === 'res') return { 1: a > b, N: a === b, 2: a < b, '1N': a >= b, N2: a <= b, 12: a !== b }[x.k];
    if (x.m === 'buts') return x.sens === 1 ? a + b > x.ligne : a + b < x.ligne;
    if (x.m === 'btts') return (a > 0 && b > 0) === (x.k === 'oui');
  }
  if (x.s === 'basket') {
    const f = (R.basket || {})[x.id];
    if (!f || f.pd == null || f.pe == null) return undefined;
    const d = f.pd - f.pe;
    if (x.m === 'vainqueur') return x.k === '1' ? d > 0 : d < 0;
    if (x.m === 'total') return x.sens === 1 ? f.pd + f.pe > x.ligne : f.pd + f.pe < x.ligne;
    if (x.m === 'handicap') return (x.k === '1' ? d : -d) + x.ligne > 0;
    if (x.m === 'joueur') {
      const L = ((f.joueurs || {})[x.camp === 1 ? 'ext' : 'dom']) || [], j = L.find((z) => z && z.id === x.j);
      if (!j || !Array.isArray(j.r) || !(Number(j.r[0]) > 0)) return 'annule';            // pas sur la feuille, ou 0 minute
      const v = STAT_IX[x.stat].reduce((s, i) => s + Number(j.r[i] || 0), 0);
      return x.sens === 1 ? v > x.ligne : v < x.ligne;
    }
  }
  if (x.s === 'tennis') {
    const t0 = instant(x.debut);
    for (const f of R.tennis || []) {
      if (!f || !f.gagnant) continue;
      if (f.debut && Number.isFinite(t0) && (f.debut * 1000 < t0 - 6 * 3600e3 || f.debut * 1000 - t0 > 40 * 3600e3)) continue;
      const droit = memeJoueur(x.a, f.home) && memeJoueur(x.b, f.away), inverse = memeJoueur(x.a, f.away) && memeJoueur(x.b, f.home);
      if (!droit && !inverse) continue;
      if (/retir|walk ?over|w\/o|default|abandon|forfait/i.test(String((f.statut && f.statut.texte) || ''))) return 'annule';
      const g = droit ? f.gagnant : (f.gagnant === 'home' ? 'away' : 'home');
      return (g === 'home') === (x.k === '1');
    }
    return undefined;
  }
  return undefined;
}
// issue d'un ticket : {issue: 'gagne'|'perdu'|'annule'|'attente', cote (corrigée des annulées)}
export function jugerTicket(t, R) {
  const res = t.sel.map((x) => jugerSelection(x, R));
  if (res.some((r) => r === false)) return { issue: 'perdu', cote: t.cote };
  if (res.some((r) => r === undefined)) return { issue: 'attente', cote: t.cote };
  const ann = t.sel.filter((x, i) => res[i] === 'annule');
  if (!ann.length) return { issue: 'gagne', cote: t.cote };
  if (ann.length === t.sel.length) return { issue: 'annule', cote: 1 };
  if (ann.every((x) => typeof x.cote === 'number' && x.cote > 1)) return { issue: 'gagne', cote: r2(t.cote / ann.reduce((p, x) => p * x.cote, 1)) };
  return { issue: 'annule', cote: 1 };                                    // cote de la sélection annulée inconnue : remboursé
}
export const gainNet = (t) => (t.issue === 'gagne' ? t.mise * (t.cote_finale || t.cote) - t.mise : t.issue === 'perdu' ? -t.mise : 0);

// ── bilans ───────────────────────────────────────────────────────────────────────────────────────────────────────────
export function bilan(tickets, depart) {
  const J = tickets.filter((t) => t.issue === 'gagne' || t.issue === 'perdu').sort((a, b) => (a.juge || a.t).localeCompare(b.juge || b.t));
  let solde = depart, mises = 0, gagnes = 0;
  const courbe = [r2(solde)];
  for (const t of J) { solde += gainNet(t); mises += t.mise; if (t.issue === 'gagne') gagnes++; courbe.push(r2(solde)); }
  const enJeu = tickets.filter((t) => t.issue === 'attente').reduce((s, t) => s + t.mise, 0);
  return { depart, solde: r2(solde), benefice: r2(solde - depart), mises: r2(mises), roi: mises ? r2(100 * (solde - depart) / mises) : null,
    n: J.length, gagnes, reussite: J.length ? r2(100 * gagnes / J.length) : null, en_jeu: r2(enJeu), en_attente: tickets.filter((t) => t.issue === 'attente').length,
    cote_moyenne: J.length ? r2(J.reduce((s, t) => s + t.cote, 0) / J.length) : null, courbe: courbe.slice(-120) };
}
export function etatConcours(tickets, mois) {
  const C = tickets.filter((t) => t.concours && t.mois === mois);
  const J = C.filter((t) => t.issue === 'gagne' || t.issue === 'perdu' || t.issue === 'annule');
  const net = C.reduce((s, t) => s + gainNet(t), 0), enJeu = C.filter((t) => t.issue === 'attente').reduce((s, t) => s + t.mise, 0);
  return { jetons: r2(JETONS + net), disponibles: r2(JETONS + net - enJeu), en_jeu: r2(enJeu), n: C.length,
    juges: J.filter((t) => t.issue !== 'annule').length, mise_max: r2(Math.max(0, (JETONS + net - enJeu) * MISE_MAX_PART)) };
}
export function classerConcours(L, officiel) {               // L : [{id, pseudo, etat}] ; officiel : id du compte de Game Set Algo
  const off = L.find((x) => x.id === officiel);
  const seuil = off ? off.etat.jetons : JETONS;
  const lignes = L.map((x) => ({ id: x.id, pseudo: x.pseudo, jetons: x.etat.jetons, juges: x.etat.juges, officiel: x.id === officiel,
    eligible: x.id !== officiel && x.etat.juges >= CONCOURS_MIN && x.etat.jetons > seuil }))
    .sort((a, b) => b.jetons - a.jetons || b.juges - a.juges || (a.pseudo < b.pseudo ? -1 : 1));
  lignes.forEach((l, i) => { l.rang = i + 1; });
  return { lignes, seuil, gagnant: lignes.find((l) => l.eligible) || null };
}

// ── plausibilité de la cote (concours) ───────────────────────────────────────────────────────────────────────────────
function pEcartAuMoins(m, s) {                                 // P(écart domicile ≥ s), s entier, d'après les paliers publiés
  const S = (((m.paliers || {}).ecart || {}).seuils || []).slice().sort((a, b) => a.s - b.s);
  return interpoler(S, s);
}
function pTotalAuMoins(m, s) { return interpoler((((m.paliers || {}).total || {}).seuils || []).slice().sort((a, b) => a.s - b.s), s); }
function interpoler(S, s) {
  if (!S.length || s < S[0].s || s > S[S.length - 1].s) return null;
  for (let i = 0; i < S.length; i++) {
    if (S[i].s === s) return S[i].p / 100;
    if (i && S[i].s > s) { const a = S[i - 1], b = S[i]; return (a.p + (b.p - a.p) * (s - a.s) / (b.s - a.s)) / 100; }
  }
  return null;
}
// % de l'algo pour une sélection (null si inconnu). M : {cle 's:id' → {s, p, brut}} ; Q : tables « au moins N » de la NBA
export function pAlgo(x, M, Q) {
  const m = M[`${x.s}:${x.id}`];
  if (!m) return null;
  if (x.s === 'foot') {
    const p = m.p || {};
    if (x.m === 'res') return p[x.k] ?? null;
    if (x.m === 'buts' && [1.5, 2.5, 3.5].includes(x.ligne)) return p[(x.sens === 1 ? '+' : '-') + x.ligne] ?? null;
    if (x.m === 'btts') return p[x.k === 'oui' ? 'btts' : 'btts-non'] ?? null;
    return null;
  }
  if (x.m === 'vainqueur') return (m.p || {})[x.k] ?? null;
  const b = m.brut;
  if (!b) return null;
  if (x.m === 'total') { const p = pTotalAuMoins(b, Math.ceil(x.ligne)); return p == null ? null : x.sens === 1 ? p : 1 - p; }
  if (x.m === 'handicap') {                                    // équipe 1, ligne L : écart > −L ; équipe 2 : écart < L
    if (x.k === '1') return pEcartAuMoins(b, Math.ceil(-x.ligne));
    const p = pEcartAuMoins(b, Math.ceil(x.ligne)); return p == null ? null : 1 - p;
  }
  if (x.m === 'joueur' && STAT_TABLE[x.stat] && Q && Q[STAT_TABLE[x.stat]]) {
    const L = ((b.joueurs || {})[x.camp === 1 ? 'ext' : 'dom']) || [], j = L.find((z) => z.id === x.j), ligne = j && (j.s || {})[STAT_TABLE[x.stat]];
    if (!ligne) return null;
    const n = Math.ceil(x.ligne), t = ((j.t || {})[STAT_TABLE[x.stat]]) || null;   // 1168 : table propre au joueur si branchée
    const p = t && n >= 1 && n <= t.length ? t[n - 1] : pAuMoinsStat(Q[STAT_TABLE[x.stat]].loi, Q[STAT_TABLE[x.stat]].table, ligne[0], n);
    return x.sens === 1 ? p : 1 - p;
  }
  return null;
}
export function plafondCote(sel, M, Q) {
  let c = PLAUSIBLE;
  // 1160 : Q = { parComp: { N, E, U } } — la table « au moins N » de la compétition du match (lettre de tête de son id)
  for (const x of sel) { const q = Q && Q.parComp ? Q.parComp[String(x.id || '')[0]] : Q; const p = pAlgo(x, M, q); c *= (p && p > 0.01) ? 1 / p : COTE_INCONNUE; }
  return r2(c);
}

// ── lecture du texte d'une photo de ticket (sur le téléphone) ────────────────────────────────────────────────────────
// texte (lu par le lecteur embarqué) → {cote, mise, selections: [{match (index), m, …}]} ; toujours corrigé par le joueur
export const sansAccent = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
export function lireTicketTexte(texte, matchs) {
  // 1144 (28/12/2026, Lucas : « il ne reconnaît pas » ses tickets Winamax « MyCombi » et Betclic « MyMatch ») : plusieurs
  // sélections d'un même match. Chaque ligne « + de / - de / plus de / moins de X,5 » ouvre une sélection ; son contexte va de
  // la fin de la précédente au début de la ligne de la suivante (le libellé est avant chez Betclic, après chez Winamax).
  const T = sansAccent(texte).replace(/\r/g, ''), lignes = T.split('\n').map((l) => l.trim()).filter(Boolean);
  const nombre = (s) => Number(String(s).replace(',', '.'));
  const mots = (n) => sansAccent(n).split(/[^a-z0-9]+/).filter((w) => w.length >= 4);
  // les matchs cités : les deux équipes (ou joueurs) ont au moins un mot de 4 lettres ou plus dans le texte
  const trouves = [];
  matchs.forEach((m, i) => {
    const A = mots(m.a), B = mots(m.b);
    const pos = (W) => { let best = -1; for (const w of W) { const k = T.indexOf(w); if (k >= 0 && (best < 0 || k < best)) best = k; } return best; };
    const pa = pos(A), pb = pos(B);
    if (pa >= 0 && pb >= 0) trouves.push({ i, pos: Math.min(pa, pb), score: A.filter((w) => T.includes(w)).length + B.filter((w) => T.includes(w)).length });
  });
  trouves.sort((x, y) => x.pos - y.pos || y.score - x.score);
  const uniques = []; for (const t of trouves) if (!uniques.some((u) => Math.abs(u.pos - t.pos) < 40)) uniques.push(t);
  const sel = [];
  const LIGNE = /(?:^|[\s(])(\+|-|–|plus|moins)\s*(?:de\s+)?(\d{1,3}[.,]5)(?![\d])/g;
  uniques.forEach((u, n) => {
    const m = matchs[u.i], fin = n + 1 < uniques.length ? uniques[n + 1].pos : T.length;
    const debutBloc = T.indexOf('\n', u.pos) >= 0 && T.indexOf('\n', u.pos) < fin ? T.indexOf('\n', u.pos) : u.pos;
    const bloc = T.slice(debutBloc, fin);
    const occ = [...bloc.matchAll(LIGNE)].map((o) => ({ k: o.index, f: o.index + o[0].length, sens: /^(\+|plus)$/.test(o[1]) ? 1 : -1, ligne: nombre(o[2]) }));
    const base = { match: u.i, s: m.s, id: m.id, a: m.a, b: m.b, debut: m.debut };
    const joueurDe = (ctx) => (m.joueurs || []).find((j) => { const W = mots(j.nom); return W.length && W.some((w) => w.length >= 5 && ctx.includes(w)) && W.filter((w) => ctx.includes(w)).length >= Math.min(2, W.length); });
    const statDe = (ctx) => (/points.*rebonds.*passes|performance|pts\s*\+\s*reb/.test(ctx) ? 'pra' : /rebond/.test(ctx) ? 'rebonds' : /passe/.test(ctx) ? 'passes' : /(3 points|tirs? a 3|3pts|paniers? a 3)/.test(ctx) ? 't3' : /point/.test(ctx) ? 'points' : null);
    const lu = (ctx, o) => {
      const j = m.s === 'basket' ? joueurDe(ctx) : null, st = statDe(ctx);
      if (j && st) return { ...base, m: 'joueur', j: j.id, nom: j.nom, camp: j.camp, stat: st, sens: o.sens, ligne: o.ligne };
      if (m.s === 'foot' && /but/.test(ctx)) return { ...base, m: 'buts', sens: o.sens, ligne: o.ligne };
      if (m.s === 'basket' && /total|points|score/.test(ctx) && o.ligne > 50) return { ...base, m: 'total', sens: o.sens, ligne: o.ligne };
      if (m.s === 'basket' && /handicap|ecart/.test(ctx)) return null;
      return null;
    };
    if (occ.length) {
      occ.forEach((o, i) => {
        const avant = i ? occ[i - 1].f : 0, ligneSuivante = i + 1 < occ.length ? bloc.lastIndexOf('\n', occ[i + 1].k) : bloc.length;
        const ctx = bloc.slice(avant, Math.max(ligneSuivante, o.f));
        const x = lu(ctx, o); if (x) sel.push(x);
      });
    }
    if (!occ.length || !sel.some((x) => x.match === u.i)) {
      if (m.s === 'foot' && /deux equipes marquent|les 2 equipes/.test(bloc)) sel.push({ ...base, m: 'btts', k: /\bnon\b/.test(bloc) ? 'non' : 'oui' });
      else if (m.s === 'foot' && /\bnul\b|match nul/.test(bloc)) sel.push({ ...base, m: 'res', k: 'N' });
      else if (!occ.length) {
        const A = mots(m.a), B = mots(m.b);
        const k = B.some((w) => bloc.includes(w)) && !A.some((w) => bloc.includes(w)) ? '2' : '1';
        sel.push({ ...base, m: m.s === 'foot' ? 'res' : 'vainqueur', k });
      }
    }
  });
  // cote : « cote totale » sinon le dernier nombre à deux décimales entre 1,01 et 1000
  const cotes = []; for (const l of lignes) for (const c of l.matchAll(/(?<![\d.,])(\d{1,3}[.,]\d{2})(?![\d.,])/g)) { const v = nombre(c[1]); if (v > 1.01 && v < 1000 && !/€|\beur(?:os?)?\b|\bmise\b|\bgain/.test(l)) cotes.push(v); }
  const tot = /cote\s*(?:totale|combinee)?\s*:?\s*(\d{1,3}[.,]\d{2})/.exec(T);
  const mise = /mise\s*(?:totale)?\s*:?\s*(\d{1,5}(?:[.,]\d{1,2})?)\s*(?:€|eur)/.exec(T);
  return { cote: tot ? nombre(tot[1]) : cotes.length ? cotes[cotes.length - 1] : null, mise: mise ? nombre(mise[1]) : null, selections: sel.slice(0, SEL_MAX),
    matchs: uniques.map((u) => u.i) };   // 1160 : les matchs reconnus (même sans sélection lue), pour un message juste
}

// 1146 (28/12/2026, Lucas : « ça ne fonctionne pas » — le lecteur tesseract.js ne démarrait pas sur son téléphone) : un lecteur
// à nous, plus simple : le moteur Tesseract seul (/lecteur/tesseract-core-*.wasm.js) et la langue française, dans un worker
// servi ici. Essayé en vrai (Chrome sans écran) sur les quatre tickets de Lucas : texte lu, tickets reconnus.
export const LECTEUR_WORKER = `// lecteur de tickets (paquet 1146) : le moteur Tesseract (wasm, /lecteur/), langue française ; reçoit des pixels en gris,
// renvoie le texte. Tout se passe sur le téléphone : la photo n'est jamais envoyée.
'use strict';
var api = null, M = null, etape = 'moteur';
function simd() { try { return WebAssembly.validate(new Uint8Array([0, 97, 115, 109, 1, 0, 0, 0, 1, 5, 1, 96, 0, 1, 123, 3, 2, 1, 0, 10, 10, 1, 8, 0, 65, 0, 253, 15, 253, 98, 11])); } catch (e) { return false; } }
async function demarrer() {
  etape = 'moteur';
  importScripts('/lecteur/' + (simd() ? 'tesseract-core-simd-lstm.wasm.js' : 'tesseract-core-lstm.wasm.js'));
  M = await TesseractCore({});
  etape = 'langue';
  var r = await fetch('/lecteur/fra.traineddata.gz');
  if (!r.ok) throw new Error('langue ' + r.status);
  var d = new Uint8Array(await r.arrayBuffer());
  if (d[0] === 0x1f && d[1] === 0x8b) d = new Uint8Array(await new Response(new Blob([d]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
  M.FS.writeFile('/fra.traineddata', d);
  var a = new M.TessBaseAPI();
  if (a.Init('/', 'fra', 1) !== 0) throw new Error('init');
  a.SetPageSegMode(3);
  api = a;
}
self.onmessage = async function (e) {
  try {
    if (!api) await demarrer();
    etape = 'lecture';
    var x = e.data, px = new Uint8Array(x.pixels), ptr = M._malloc(px.length);
    M.HEAPU8.set(px, ptr);
    api.SetImage(ptr, x.l, x.h, 1, x.l);   // un pointeur : Tesseract ne copie pas l'image, elle doit vivre jusqu'à la lecture
    var t = api.GetUTF8Text();
    M._free(ptr);
    self.postMessage({ ok: true, texte: t });
  } catch (err) {
    self.postMessage({ ok: false, etape: etape, message: String((err && err.message) || err).slice(0, 200) });
  }
};
`;

// la même lecture, envoyée telle quelle à la page (une seule source)
export function scriptLecture() {
  // 1148 : wrangler (esbuild, keepNames) glisse des appels __name(…) dans le code des fonctions : on les rend inoffensifs
  return `'use strict';var __name=function(f){return f;};var SEL_MAX=${SEL_MAX};var sansAccent=${sansAccent.toString()};\nvar lireTicketTexte=${lireTicketTexte.toString()};\n`;
}

// ── données du site ──────────────────────────────────────────────────────────────────────────────────────────────────
let MEM = { t: 0, v: null };
export const viderBankroll = () => { MEM = { t: 0, v: null }; CACHE_C = { t: 0, m: '', v: null }; };   // 1152 : + le classement
async function donnees(env, maintenant) {
  if (MEM.v && maintenant - MEM.t < 60e3) return MEM.v;
  const lire = (n) => lireJ(env, 'site/algo/' + n);
  const [tennis, foot, bp, np] = await Promise.all(['site.json', 'foot.json', 'basket_plus.json', 'nba_plus.json'].map(lire));
  const europe = bp || await lire('basket.json'), nba = np || await lire('nba.json');
  MEM = { t: maintenant, v: { tennis, foot, europe, nba } };
  return MEM.v;
}
// 1144 : les matchs du catalogue public (à venir) ET les matchs de basket commencés ou finis : un ticket saisi après le début
// (« tardif ») reste possible dans le suivi, jamais au concours
export function catalogueTout(D) {
  const L = catalogueDe(D), vus = new Set(L.map((m) => `${m.s}:${m.id}`));
  for (const d of [D.nba, D.europe]) for (const m of (d && d.matchs) || []) {
    if (!m || m.statut === 'a_venir' || vus.has(`basket:${m.id}`)) continue;
    const t = instant(m.debut), nom = (c) => (((d.equipes || {})[`${m.comp}:${c && c.code ? c.code : c}`]) || {}).nom || (c && c.nom) || c;
    if (!Number.isFinite(t)) continue;
    const p = typeof m.p_dom === 'number' ? m.p_dom / 100 : null;
    L.push({ s: 'basket', id: String(m.id), t, a: nom(m.dom), b: nom(m.ext), comp: { N: 'NBA', E: 'EuroLeague', U: 'EuroCup' }[m.comp] || 'Basket', p: p ? { 1: p, 2: 1 - p } : {} });
  }
  return L;
}
export function indexMatchs(D) {                               // 's:id' → {s, p, brut} ; tous les matchs, à venir ou non
  const M = {};
  for (const m of catalogueTout(D)) M[`${m.s}:${m.id}`] = { s: m.s, p: m.p, t: m.t, a: m.a, b: m.b };
  for (const d of [D.nba, D.europe]) for (const m of (d && d.matchs) || []) if (m && M[`basket:${m.id}`]) M[`basket:${m.id}`].brut = m;
  return M;
}
export function resultatsDe(D, termines) {
  const R = { foot: {}, basket: {}, tennis: termines || [] };
  for (const m of (D.foot && D.foot.matchs) || []) if (m && m.fini && Array.isArray(m.score)) R.foot[String(m.id)] = Array.isArray(m.s90) ? m.s90 : m.score;
  for (const d of [D.nba, D.europe]) for (const m of (d && d.matchs) || []) if (m && m.statut === 'termine' && m.pd != null) R.basket[String(m.id)] = { pd: m.pd, pe: m.pe, joueurs: m.joueurs };
  return R;
}
// 1161 (29/12/2026, Lucas : « Je n'ai pas le joueur Fall ») : toute la rotation de chaque équipe (20 au plus, au lieu des 12
// premiers : en Europe, la rotation des 5 derniers matchs dépasse souvent 12 et Moustapha Fall, 13e de Panathinaikos, était
// coupé), classée par nom dans chaque équipe pour la retrouver vite.
const JOUEURS_MAX = 20;
export function catalogueBankroll(D, maintenant) {             // la liste de la page : 48 h passées (tickets tardifs) et 7 jours à venir, joueurs, jamais un %
  // 1160 (29/12/2026, Lucas : « Problème Euroleague ») : les joueurs de l'EuroLeague et de l'EuroCup aussi (jusqu'ici, la NBA
  // seule) — sans eux, un ticket « Moustapha Fall − de 2,5 points » ne trouvait aucune sélection. Noms « NOM, Prénom » de
  // l'Europe remis dans l'ordre « Prénom Nom » pour la liste (la lecture du ticket compare des mots : l'ordre n'y change rien).
  const nbaJ = {}, joliNom = (n) => { const x = String(n || ''); const k = x.indexOf(', '); const t = k > 0 ? `${x.slice(k + 2)} ${x.slice(0, k)}` : x; return /^[^a-z]*$/.test(t) ? t.toLowerCase().replace(/(^|[\s'-])\S/g, (c) => c.toUpperCase()) : t; };
  for (const d of [D.nba, D.europe]) for (const m of (d && d.matchs) || []) if (m) nbaJ[String(m.id)] = ['dom', 'ext'].flatMap((c, camp) => (((m.joueurs || {})[c]) || []).slice(0, JOUEURS_MAX).map((j) => ({ id: j.id, nom: joliNom(j.nom), camp })).sort((x, y) => x.nom.localeCompare(y.nom, 'fr')));
  return catalogueTout(D).filter((m) => m.t > maintenant - 2 * 86400e3 && m.t < maintenant + JOURS_MATCHS * 86400e3).sort((x, y) => x.t - y.t)
    .map((m) => ({ s: m.s, id: m.id, a: m.a, b: m.b, comp: m.comp, debut: new Date(m.t).toISOString(), commence: m.t <= maintenant || undefined, nba: !!nbaJ[m.id], joueurs: nbaJ[m.id] || undefined }));
}

// ── le compte ────────────────────────────────────────────────────────────────────────────────────────────────────────
async function pseudoDe(env, u) { const a = await lireJ(env, `arena/u/${u.id}.json`); return (a && a.pseudo) || pseudoParDefaut(u.id); }
export const slug = (p) => sansAccent(p).replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 30);
function vueTicket(t) {
  return { id: t.id, t: t.t, sel: t.sel.map((x) => ({ lib: libelle(x), m: x.m, resultat: x.m === 'autre' ? x.resultat || null : undefined })), cote: t.cote,
    cote_finale: t.cote_finale, mise: t.mise, issue: t.issue, concours: !!t.concours, tardif: !!t.tardif, verifie: !t.sel.some((x) => x.m === 'autre'), gain: r2(gainNet(t)) };
}
async function majAttente(env, id, n) {
  for (let e = 0; e < 4; e++) {
    const { x, etag } = await lireE(env, CLE_ATTENTE);
    const a = { ...(x || {}) };
    if (n > 0) a[id] = n; else delete a[id];
    if (JSON.stringify(a) === JSON.stringify(x || {})) return;
    if (await ecrire(env, CLE_ATTENTE, a, etag)) return;
  }
}
async function inscrireConcours(env, mois, id) {
  for (let e = 0; e < 4; e++) {
    const { x, etag } = await lireE(env, cleConcours(mois));
    const c = x || { mois, ids: [] };
    if (c.ids.includes(id)) return;
    c.ids.push(id);
    if (await ecrire(env, cleConcours(mois), c, etag)) return;
  }
}
const nouvelId = () => [...crypto.getRandomValues(new Uint8Array(6))].map((b) => b.toString(16).padStart(2, '0')).join('');

export function validerTicket(b, u, M, Q, doc, maintenant) {   // → {ticket} ou {erreur}
  if (!b || !Array.isArray(b.sel) || !b.sel.length || b.sel.length > SEL_MAX) return { erreur: 'selections' };
  for (const x of b.sel) { const e = verifierSelection(x); if (e) return { erreur: e }; }
  if (!(typeof b.cote === 'number' && b.cote >= 1.01 && b.cote <= 1000)) return { erreur: 'cote' };
  if (!(typeof b.mise === 'number' && b.mise > 0 && b.mise <= 1e6)) return { erreur: 'mise' };
  const sel = b.sel.map((x) => {
    if (x.m === 'autre') return { m: 'autre', texte: x.texte.trim().slice(0, 140) };
    const m = M[`${x.s}:${x.id}`];
    if (!m) return null;
    const y = { s: x.s, id: x.id, m: x.m, a: m.a, b: m.b, debut: new Date(m.t).toISOString() };
    for (const k of ['k', 'sens', 'ligne', 'stat', 'j', 'camp']) if (x[k] !== undefined) y[k] = x[k];
    if (x.m === 'joueur') y.nom = String(x.nom || '').slice(0, 60);
    if (typeof x.cote === 'number' && x.cote > 1 && x.cote < 1000) y.cote = r2(x.cote);
    return y;
  });
  if (sel.some((x) => !x)) return { erreur: 'match_inconnu' };
  const cles = sel.filter((x) => x.m !== 'autre').map((x) => `${x.s}:${x.id}:${x.m}:${x.k || ''}:${x.j || ''}:${x.stat || ''}:${x.ligne ?? ''}`);
  if (new Set(cles).size !== cles.length) return { erreur: 'doublon' };
  const tardif = sel.some((x) => x.m !== 'autre' && Date.parse(x.debut) <= maintenant);
  const t = { id: nouvelId(), t: new Date(maintenant).toISOString(), mois: moisParis(maintenant), sel, cote: r2(b.cote), mise: r2(b.mise), issue: 'attente' };
  if (tardif) t.tardif = true;
  if (b.concours) {
    if (sel.some((x) => x.m === 'autre')) return { erreur: 'concours_non_verifiable' };
    if (tardif) return { erreur: 'concours_tardif' };
    const etat = etatConcours(doc.tickets, t.mois);
    if (t.mise > etat.mise_max + 1e-9) return { erreur: 'concours_mise', mise_max: etat.mise_max };
    const jour = jourParis(maintenant);
    if (doc.tickets.filter((y) => y.concours && jourParis(Date.parse(y.t)) === jour).length >= CONCOURS_JOUR) return { erreur: 'concours_jour' };
    const plafond = plafondCote(sel, M, Q);
    if (t.cote > plafond) return { erreur: 'concours_cote', plafond };
    t.concours = true;
  }
  return { ticket: t };
}

// 1152 (28/12/2026, Lucas : « Il faut mettre le nom de game set algo et pas Lucas ») : le compte de Game Set Algo est aussi
// reconnu par la clé privée (cleAdmin, passée par le worker) ou par l'adresse ADMIN_EMAIL, pas seulement la formule « admin ».
export const estOfficiel = (u, env, cleAdmin = false) => !!u && (estAdmin(u) || !!cleAdmin
  || (!!(env && env.ADMIN_EMAIL) && String(u.email || '').trim().toLowerCase() === String(env.ADMIN_EMAIL).trim().toLowerCase()));
export async function apiBankroll(req, env, url, lireTermines = null, maintenant = Date.now(), cleAdmin = false) {
  const p = url.pathname;
  if (!p.startsWith('/bankroll/api/')) return null;
  const route = p.slice('/bankroll/api/'.length);
  if (route === 'lecteur_worker.js' && req.method === 'GET') return new Response(LECTEUR_WORKER, { headers: { 'Content-Type': 'text/javascript; charset=utf-8', 'Cache-Control': 'public, max-age=3600', 'X-Content-Type-Options': 'nosniff' } });
  if (route === 'lecture.js' && req.method === 'GET') return new Response(scriptLecture(), { headers: { 'Content-Type': 'text/javascript; charset=utf-8', 'Cache-Control': 'public, max-age=300', 'X-Content-Type-Options': 'nosniff' } });
  if (route === 'concours' && req.method === 'GET') return rep({ ok: true, ...(await vueConcours(env, maintenant, lireTermines)) });
  if (route === 'profil' && req.method === 'GET') return profil(env, url.searchParams.get('p') || '', maintenant);
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, connecte: false }, 401);
  if (!u.verifie) return rep({ ok: false, erreur: 'compte_non_confirme' }, 403);
  const D = await donnees(env, maintenant);
  if (route === 'matchs' && req.method === 'GET') return rep({ ok: true, matchs: catalogueBankroll(D, maintenant) });
  const { x: lu, etag } = await lireE(env, cle(u.id));
  const doc = lu || { id: u.id, public: false, depart: 100, tickets: [] };
  let marque = false;
  const off = estOfficiel(u, env, cleAdmin);
  if (off && (!doc.officiel || doc.pseudo !== 'Game Set Algo')) { Object.assign(doc, { officiel: true, public: true, pseudo: 'Game Set Algo' }); marque = true; }   // la bankroll de Game Set Algo
  if (route === 'moi' && req.method === 'GET') {
    if (marque && await ecrire(env, cle(u.id), doc, etag)) { await majPublics(env, u.id, 'game-set-algo'); return apiBankroll(req, env, url, lireTermines, maintenant, cleAdmin); }
    if (doc.tickets.some((t) => t.issue === 'attente')) {
      const termines = lireTermines ? await lireTermines().catch(() => []) : [];
      if (jugerDoc(doc, resultatsDe(D, termines), maintenant)) { await ecrire(env, cle(u.id), doc, etag); await majAttente(env, u.id, doc.tickets.filter((t) => t.issue === 'attente').length); }
    }
    const mois = moisParis(maintenant);
    return rep({ ok: true, connecte: true, pseudo: off ? 'Game Set Algo' : await pseudoDe(env, u), public: !!doc.public, depart: doc.depart, officiel: off,
      bilan: bilan(doc.tickets, doc.depart), concours: { mois, ...etatConcours(doc.tickets, mois), jetons_depart: JETONS, min: CONCOURS_MIN, par_jour: CONCOURS_JOUR },
      tickets: doc.tickets.slice(-200).reverse().map(vueTicket) });
  }
  if (req.method !== 'POST') return rep({ ok: false, erreur: 'methode' }, 405);
  if (!memeOrigine(req)) return rep({ ok: false, erreur: 'origine' }, 403);
  const b = await corps(req);
  if (!b) return rep({ ok: false, erreur: 'corps' }, 400);
  if (route === 'ticket') {
    const qc = (d, k) => (((d || {}).questions_comp || {})[k]) || {};   // 1160 : la table de chaque compétition
    const M = indexMatchs(D), Q = { parComp: { N: qc(D.nba, 'N'), E: qc(D.europe, 'E'), U: qc(D.europe, 'U') } };
    const v = validerTicket(b, u, M, Q, doc, maintenant);
    if (v.erreur) return rep({ ok: false, ...v }, 400);
    doc.tickets.push(v.ticket);
    elaguer(doc);
    if (!(await ecrire(env, cle(u.id), doc, etag))) return rep({ ok: false, erreur: 'reessayer' }, 409);
    await majAttente(env, u.id, doc.tickets.filter((t) => t.issue === 'attente').length);
    if (v.ticket.concours) await inscrireConcours(env, v.ticket.mois, u.id);
    return rep({ ok: true, ticket: vueTicket(v.ticket) });
  }
  if (route === 'supprimer') {
    const i = doc.tickets.findIndex((t) => t.id === b.id);
    if (i < 0) return rep({ ok: false, erreur: 'introuvable' }, 404);
    const t = doc.tickets[i];
    if (t.concours && t.mois === moisParis(maintenant) && t.sel.some((x) => Date.parse(x.debut) <= maintenant)) return rep({ ok: false, erreur: 'concours_commence' }, 400);
    doc.tickets.splice(i, 1);
    if (!(await ecrire(env, cle(u.id), doc, etag))) return rep({ ok: false, erreur: 'reessayer' }, 409);
    await majAttente(env, u.id, doc.tickets.filter((y) => y.issue === 'attente').length);
    return rep({ ok: true });
  }
  if (route === 'resultat') {                                  // seulement les sélections « autre » (non vérifiables)
    const t = doc.tickets.find((y) => y.id === b.id);
    if (!t || !t.sel[b.i] || t.sel[b.i].m !== 'autre' || !['gagne', 'perdu', 'annule'].includes(b.resultat)) return rep({ ok: false, erreur: 'resultat' }, 400);
    t.sel[b.i].resultat = b.resultat;
    jugerDoc(doc, resultatsDe(D, []), maintenant);
    if (!(await ecrire(env, cle(u.id), doc, etag))) return rep({ ok: false, erreur: 'reessayer' }, 409);
    return rep({ ok: true, ticket: vueTicket(t) });
  }
  if (route === 'reglages') {
    if (typeof b.public === 'boolean') doc.public = b.public;
    if (typeof b.depart === 'number' && b.depart > 0 && b.depart <= 1e7) doc.depart = r2(b.depart);
    if (doc.public && !doc.officiel) doc.pseudo = await pseudoDe(env, u);
    if (!(await ecrire(env, cle(u.id), doc, etag))) return rep({ ok: false, erreur: 'reessayer' }, 409);
    await majPublics(env, u.id, doc.public ? slug(doc.pseudo) : null);
    return rep({ ok: true, public: doc.public, depart: doc.depart });
  }
  return rep({ ok: false, erreur: 'route' }, 404);
}
function elaguer(doc) {
  while (doc.tickets.length > TICKETS_MAX) {
    const i = doc.tickets.findIndex((t) => t.issue !== 'attente');
    if (i < 0) break;
    doc.tickets.splice(i, 1);
  }
}
export function jugerDoc(doc, R, maintenant) {
  let change = false;
  for (const t of doc.tickets) {
    if (t.issue !== 'attente') continue;
    const j = jugerTicket(t, R);
    if (j.issue === 'attente') {                               // 10 jours sans résultat : annulé (match reporté, fichier perdu)
      const dernier = Math.max(...t.sel.filter((x) => x.debut).map((x) => Date.parse(x.debut)), 0);
      if (!t.sel.some((x) => x.m === 'autre') && dernier && maintenant - dernier > 10 * 86400e3) { t.issue = 'annule'; t.cote_finale = 1; t.juge = new Date(maintenant).toISOString(); change = true; }
      continue;
    }
    t.issue = j.issue; t.cote_finale = j.cote; t.juge = new Date(maintenant).toISOString(); change = true;
  }
  return change;
}
async function majPublics(env, id, s) {
  for (let e = 0; e < 4; e++) {
    const { x, etag } = await lireE(env, 'bankroll/publics.json');
    const P = { ...(x || {}) };
    for (const [k, v] of Object.entries(P)) if (v === id) delete P[k];
    if (s) { let k = s || 'joueur', n = 2; while (P[k] && P[k] !== id) k = `${s}-${n++}`; P[k] = id; }
    if (await ecrire(env, 'bankroll/publics.json', P, etag)) return;
  }
}
async function profil(env, p, maintenant) {
  const P = (await lireJ(env, 'bankroll/publics.json')) || {}, id = P[slug(p)];
  const doc = id && await lireJ(env, cle(id));
  if (!doc || !doc.public) return rep({ ok: false, erreur: 'introuvable' }, 404);
  return rep({ ok: true, pseudo: doc.pseudo, bilan: bilan(doc.tickets, doc.depart), tickets: doc.tickets.slice(-100).reverse().map(vueTicket),
    concours: etatConcours(doc.tickets, moisParis(maintenant)) });
}
let CACHE_C = { t: 0, m: '', v: null };
async function vueConcours(env, maintenant, lireTermines) {
  const mois = moisParis(maintenant);
  if (CACHE_C.v && CACHE_C.m === mois && maintenant - CACHE_C.t < 120e3) return CACHE_C.v;
  const c = (await lireJ(env, cleConcours(mois))) || { ids: [] }, L = [];
  let officiel = null, ticketsOfficiels = [];
  for (const id of c.ids.slice(0, 2000)) {
    const doc = await lireJ(env, cle(id));
    if (!doc) continue;
    const estOff = !!(doc.officiel);
    if (estOff) { officiel = id; ticketsOfficiels = doc.tickets.filter((t) => t.concours && t.mois === mois).slice(-50).reverse().map(vueTicket); }
    const a = await lireJ(env, `arena/u/${id}.json`);
    L.push({ id, pseudo: estOff ? 'Game Set Algo' : ((a && a.pseudo) || doc.pseudo || pseudoParDefaut(id)), etat: etatConcours(doc.tickets, mois) });
  }
  const cl = classerConcours(L, officiel);
  const v = { mois, jetons_depart: JETONS, min: CONCOURS_MIN, classement: cl.lignes.map(({ id, ...r }) => r), seuil: cl.seuil, officiels: ticketsOfficiels };
  CACHE_C = { t: maintenant, m: mois, v };
  return v;
}

// ── le passage du cron : juge les tickets en attente (au plus toutes les 10 minutes), alerte du gagnant le 1er ──────
export async function cronBankroll(env, maintenant = Date.now(), lireTermines = null) {
  if (new Date(maintenant).getUTCMinutes() % 10 !== 4) return 'rien';
  const A = (await lireJ(env, CLE_ATTENTE)) || {}, ids = Object.keys(A);
  let n = 0;
  if (ids.length) {
    const D = await donnees(env, maintenant), termines = lireTermines ? await lireTermines().catch(() => []) : [], R = resultatsDe(D, termines);
    for (const id of ids.slice(0, 300)) {
      const { x: doc, etag } = await lireE(env, cle(id));
      if (!doc) { await majAttente(env, id, 0); continue; }
      if (jugerDoc(doc, R, maintenant) && await ecrire(env, cle(id), doc, etag)) n++;
      await majAttente(env, id, doc.tickets.filter((t) => t.issue === 'attente').length);
    }
  }
  await gagnantConcours(env, maintenant);
  return n ? 'juge' : 'rien';
}
export async function gagnantConcours(env, maintenant = Date.now()) {
  const precedent = moisParis(Date.parse(moisParis(maintenant) + '-01T12:00:00Z') - 5 * 86400e3);
  const k = `bankroll/gagnants/${precedent}.json`;
  if (await lireJ(env, k)) return null;
  const c = await lireJ(env, cleConcours(precedent));
  if (!c || !c.ids.length) { await ecrire(env, k, { mois: precedent, gagnant: null }); return null; }
  const L = []; let officiel = null;
  for (const id of c.ids) {
    const doc = await lireJ(env, cle(id)); if (!doc) continue;
    if (doc.tickets.some((t) => t.concours && t.mois === precedent && t.issue === 'attente')) return null;     // tout doit être jugé
    if (doc.officiel) officiel = id;
    const a = await lireJ(env, `arena/u/${id}.json`);
    L.push({ id, pseudo: doc.officiel ? 'Game Set Algo' : ((a && a.pseudo) || doc.pseudo || pseudoParDefaut(id)), etat: etatConcours(doc.tickets, precedent) });
  }
  const cl = classerConcours(L, officiel);
  await ecrire(env, k, { mois: precedent, gagnant: cl.gagnant ? { id: cl.gagnant.id, pseudo: cl.gagnant.pseudo, jetons: cl.gagnant.jetons } : null, seuil: cl.seuil, participants: L.length });
  await alerteAdmin(env, cl.gagnant
    ? `🏆 Concours bankroll ${precedent} : ${cl.gagnant.pseudo} gagne (${cl.gagnant.jetons} jetons, Game Set Algo à ${cl.seuil}). Lot à donner à la main (compte ${cl.gagnant.id}).`
    : `Concours bankroll ${precedent} : aucun joueur éligible (${L.length} participants, Game Set Algo à ${cl.seuil} jetons).`).catch(() => null);
  return cl.gagnant;
}
