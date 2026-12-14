// ARENA · « DÉFIE L'ALGO » — 29/11/2026, paquet 556, Lucas : « on doit travailler sur l'Arena pour que les personnes
// créent des comptes gratuits pour les transformer par la suite. L'Arena deviendrait un « Défie l'algo ». »
// Décisions de Lucas : abonnés Plus dans le même classement (leur lot : +1 semaine) ; les 5 matchs par la somme des Elo
// (règle neutre, simulateur/vitrine.choisir_defi) ; l'option « 3 sets » plus tard.
//
// Chaque jour, un compte CONFIRMÉ choisit le vainqueur des 5 matchs du défi (site.json → defi.matchs : l'affiche
// seulement). Le choix se change jusqu'au début du match puis il est VERROUILLÉ : l'heure est vérifiée ici, jamais celle
// du navigateur. Le % de l'algo n'est montré qu'une fois le match commencé (comme pour tout visiteur sans Plus) ; le
// choix de l'algo comparé est son pronostic JUGÉ (figé au début du match, celui du bilan public), donné par
// defi.passes une fois le match fini. Abandons et forfaits ne comptent pour personne.
// Classement du mois (heure de Paris) : seulement les joueurs d'au moins SEUIL choix jugés (« on ne conclut rien sur
// moins de 30 ») ; la ligne de l'algo est toujours là. « Bat l'algo » : plus de bons choix que l'algo SUR LES MÊMES
// matchs. Lot : une semaine d'accès Plus (abonné : +1 semaine) au meilleur joueur qui bat l'algo — Lucas le donne à la
// main ; le 1er du mois, une alerte lui donne le gagnant. Gratuit, sans obligation d'achat, sans mise : ce n'est pas un
// pari. Stockage R2 : arena/u/<compte>.json (pseudo, choix), arena/classement.json (cache), arena/gagnants/<mois>.json.
// 29/11/2026 (paquet 557, Lucas : « recevoir un message Telegram quand un joueur s'inscrit à l'Arena », « qu'il reçoive un
// mail qui confirme son inscription », « un classement en direct », « une petite flamme à côté du pseudo quand il
// enchaîne les bons résultats ») :
//   INSCRIPTION = le premier choix (ou le premier pseudo) d'un compte : e-mail de bienvenue + message dans le canal
//   Telegram du site, une seule fois ;
//   EN DIRECT : un match du défi fini est noté dès que le direct le voit terminé (/live/termines, aucune requête
//   TennisApi en plus), avec le choix de l'algo tiré de son % au début du match ; la notation officielle (vitrine, le
//   pronostic jugé du bilan) la remplace ensuite. Abandons et forfaits : attendus de la notation officielle. Classement
//   recalculé chaque minute au plus, la page se rafraîchit seule ;
//   FLAMME 🔥 : SERIE_MIN bons choix de suite ou plus (les plus récents, tous mois confondus), à côté du pseudo.
import { utilisateur, lire, rep, memeOrigine, corps, alerteAdmin, abonne, envoyerMail, cadreMail, MAIL_P, MAIL_LISTE, telegramSite, masquer } from './comptes.js';
import { pousserComptes } from './notifs.js';   // 931 : résultat de « Bats la projection »
import { concoursVisible, phase as phaseConcours, etatConcours, classerConcours, vueConcours, dansConcours, choisirChampion, cleConcours, texteFinConcours, jourDefi, concoursDuJour } from './concours.js';   // 630 ; 996
import { apiOpenEtat, enregistrerTableau, enregistrerPrefs } from './open.js';   // 1001 : l'Open d'Australie (mon tableau, réveil)

export const SEUIL = 30, CACHE_MIN = 1, SERIE_MIN = 3, GARDE_J = 120, PSEUDO = /^[\p{L}\p{N} _.\-]{3,20}$/u;
const jourParis = (t) => new Date(t).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
const moisParis = (t) => jourParis(t).slice(0, 7);
const tUtc = (m) => { const d = String((m && (m.debut_utc || m.debut)) || ''); const x = Date.parse(/[zZ]|[+-]\d\d:?\d\d$/.test(d) ? d : d + 'Z'); return Number.isFinite(x) ? x : NaN; };
const lireJson = async (env, k) => { try { const o = await env.COFFRE.get(k); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; } };
const ecrireJson = (env, k, x) => env.COFFRE.put(k, JSON.stringify(x), { httpMetadata: { contentType: 'application/json' } });
const cleJoueur = (id) => `arena/u/${id}.json`;

// 29/11/2026 (paquet 558, Lucas : « une fois le vote enregistré, voir le choix global des joueurs contre l'algo ;
// enregistrer ces données pour analyser plus tard si le choix des joueurs peut améliorer l'algo ; communiquer quand
// l'algo et les joueurs avaient raison ») — LA FOULE : par match, le nombre de choix pour chaque joueur (et la part des
// abonnés Plus), tenu à jour à chaque vote (arena/foule/<match>.json, écriture conditionnelle : deux votes en même
// temps ne s'écrasent pas). Montrée à un joueur une fois SON choix enregistré, et à tous une fois le match commencé ;
// le choix de l'algo, lui, n'apparaît toujours qu'au début du match. Une fois le match jugé officiellement, le fichier
// reçoit le vainqueur, le % et le choix de l'algo : c'est la base de l'étude future (règle du projet : apprendre sur
// une période, juger sur la suivante, rien avant 1 000 matchs, même sens sur les deux périodes) — RIEN n'entre dans
// l'algo d'ici là. Chaque matin, le bilan de la veille part dans le canal Telegram du site (pour les posts).
export const cleFoule = (uid) => `arena/foule/${String(uid).replace(/[^A-Za-z0-9_.-]/g, '_').slice(0, 120)}.json`;
export async function majFoule(env, m, jour, avant, apres, plus, maintenant = Date.now()) {
  const k = cleFoule(m.uid);
  for (let essai = 0; essai < 6; essai++) {
    const o = await env.COFFRE.get(k);
    let f = null;
    try { f = o ? JSON.parse(await o.text()) : null; } catch (e) { f = null; }
    f = f || { uid: m.uid, jour, home: m.home, away: m.away, tournoi: m.tournoi || null, circuit: m.circuit || null, debut: m.debut,
      h: 0, a: 0, h_plus: 0, a_plus: 0, premier: new Date(maintenant).toISOString() };
    const bouge = (c, pl, dlt) => {
      if (c === 'home') { f.h = Math.max(0, f.h + dlt); if (pl) f.h_plus = Math.max(0, f.h_plus + dlt); }
      if (c === 'away') { f.a = Math.max(0, f.a + dlt); if (pl) f.a_plus = Math.max(0, f.a_plus + dlt); }
    };
    if (avant) bouge(avant.c, !!avant.p, -1);
    if (apres) bouge(apres, !!plus, 1);
    f.maj = new Date(maintenant).toISOString();
    const r = await env.COFFRE.put(k, JSON.stringify(f), { httpMetadata: { contentType: 'application/json' }, ...(o ? { onlyIf: { etagMatches: o.etag } } : {}) });
    if (r) return f;
  }
  return null;
}
export const vueFoule = (f) => (f && (f.h + f.a) > 0 ? { n: f.h + f.a, home: f.h, away: f.a } : null);
export const pseudoParDefaut = (id) => 'Joueur ' + String(id || '').slice(-4).toUpperCase();

const mots = (n) => new Set(String(n || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z\s-]/g, ' ').split(/[\s-]+/).filter((w) => w.length >= 2));
// 30/11/2026 (paquet 575, Lucas : Ficovich – Jarry de 19 h 30 noté « Jarry vainqueur » dès le matin) — avant, UN mot
// commun suffisait : « Juan » et « Nicolas » reliaient n'importe quel match terminé entre un Juan et un Nicolas.
// Maintenant : un mot du NOM de famille (tout sauf le premier mot du nom du site) ; le premier mot ne compte que si la
// source n'écrit qu'un mot (« Wu Y. », nom de famille en tête). a = nom du site, b = nom de la source.
export const memeJoueur = (a, b) => {
  const A = [...mots(a)], B = mots(b), premier = String(a || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().split(/[\s-]+/)[0];
  for (const w of A) if (B.has(w) && (w !== premier || A.length === 1 || B.size === 1)) return true;
  return false;
};
const ABANDON = /retir|walk ?over|w\/o|default|abandon|forfait/i;
// 557 : un match du défi pas encore noté, vu terminé dans le direct → noté tout de suite (provisoire)
export function noterEnDirect(passes, termines, pct) {
  for (const [u, x] of Object.entries(passes)) {
    if (x.gagnant || x.annule || typeof pct[u] !== 'number' || (x.sport && x.sport !== 'tennis') || /^(tt|bad|basket|foot):/.test(u)) continue;   // 559 : le direct, c'est le tennis ; 962 : + foot
    const t0 = tUtc(x);
    for (const f of termines || []) {
      if (!f || !f.gagnant || ABANDON.test(String((f.statut && f.statut.texte) || ''))) continue;
      // 575 : un match terminé qui a commencé plus de 6 h AVANT l'heure prévue n'est pas celui du défi (un match retardé,
      // lui, commence après l'heure prévue : jusqu'à 40 h, comme avant)
      if (f.debut && Number.isFinite(t0) && (f.debut * 1000 < t0 - 6 * 3600e3 || f.debut * 1000 - t0 > 40 * 3600e3)) continue;
      const droit = memeJoueur(x.home, f.home) && memeJoueur(x.away, f.away), inverse = memeJoueur(x.home, f.away) && memeJoueur(x.away, f.home);
      if (!droit && !inverse) continue;
      const g = droit ? f.gagnant : (f.gagnant === 'home' ? 'away' : 'home');
      Object.assign(x, { gagnant: g, algo: pct[u] > 0.5 ? 'home' : 'away', p_home: pct[u], provisoire: true });
      break;
    }
  }
  return passes;
}
// 29/11/2026 (paquet 559, Lucas : « oui, fais ça » — compléter avec le ping-pong et le badminton les jours où le tennis
// manque, pendant la trêve) — LA LISTE DU JOUR (arena/jours/<jour>.json) : d'abord les matchs de tennis du défi
// (vitrine.choisir_defi), puis, une fois le défi tennis du jour choisi et s'il en manque, les plus belles affiches du
// tennis de table et du badminton À TOUR DE RÔLE (somme des Elo de chaque sport : les Elo de deux sports ne se comparent
// pas), à venir, du jour, sans leurs matchs offerts. Une fois dans la liste, un match y reste ; elle ne dépasse jamais
// ARENA_N. arena/selection.json garde les matchs de l'Arena des DEFI_JOURS derniers jours : seuls eux comptent (joueurs
// et algo). Le ping et le badminton sont notés depuis leurs fichiers (tt.json, bad.json : pronostic figé à l'heure
// prévue, vainqueur, annulation) et gardés dans arena/autres.json. Même règle partout : le % de l'algo n'apparaît qu'au
// début du match.
// 08/12/2026 (paquet 767, Lucas : « ajouter le basket à l'Arena ») — LE BASKET (EuroLeague, EuroCup), sur le modèle du
// ping et du badminton : son fichier (arena/basket.json, un petit extrait fait par basket/arena_basket.py à chaque
// passage du basket ; hors de site/, jamais servi au public) a la même forme que tt.json et bad.json (id, t, h, a,
// tournoi, statut, p_h, g, offert), donc le même chemin : heure réelle, % montré seulement au début du match, notation
// depuis le fichier (le % publié avant le match, figé ; vainqueur = le score, jamais de match nul), arena/autres.json.
// Une différence, voulue : les soirs de match, le basket a sa PLACE dans les 5 (au plus BASKET_N matchs, réservés avant
// de compléter par le tennis), au lieu de n'arriver que les jours creux. Règle fixe : l'EuroLeague d'abord, puis la plus
// belle affiche (somme des % de victoires des deux équipes cette saison), puis le plus tôt ; sans les matchs offerts du
// basket ; jamais selon la confiance de l'algo. Sans fichier du basket (ou sans match ce jour-là), rien ne change.
// 13/12/2026 (paquet 962, Lucas : « ajoute le foot comme source de matchs du défi ») — LE FOOT, sport secondaire comme le
// ping et le badminton : il ne complète la liste que les jours où il manque des matchs (après le tennis et le basket),
// à tour de rôle avec eux (foot, ping, badminton). Son fichier est celui de la page (site/algo/foot.json, version
// complète, lue ici côté worker seulement), ramené par docFoot à la forme de tt.json : même chemin ensuite (% caché
// jusqu'au début, notation depuis le fichier, arena/autres.json). Seuls les matchs dont le 1N2 est publié dans leur
// championnat sont proposés (sinon l'algo n'a pas de favori : pas de match). Le défi reste « qui gagne ? » : le favori
// de l'algo est l'équipe au plus grand % de victoire, son % est donné HORS MATCH NUL (p1 / (p1 + p2)), et un match nul
// ne compte pour personne (comme un abandon au tennis). Règle fixe : l'ordre des championnats (FOOT_ORDRE), puis le
// plus tôt ; sans les matchs offerts du foot ; jamais selon la confiance de l'algo.
export const ARENA_N = 5, DEFI_JOURS = 40, BASKET_N = 2;
// 965 (13/12/2026, Lucas : « le foot passe avant le tennis et le ping-pong ») : comme le basket, au plus FOOT_N places
// sont réservées au foot les jours où il y en a (avant le tennis) ; le tennis prend les autres, puis ping et badminton.
export const FOOT_N = 2;
export const FOOT_R2 = 'site/algo/foot.json', FOOT_ORDRE = ['F1', 'E0', 'SP1', 'I1', 'D1', 'F2', 'E1'];
const SPORTS = [['tt', 'site/algo/tt.json'], ['bad', 'site/algo/bad.json']];
const SOURCES = [...SPORTS, ['basket', 'arena/basket.json']];   // 767 : les fichiers lus par l'Arena (ping, badminton, basket)
export function docFoot(doc) {                                   // 962 : foot.json → la forme de tt.json (id, t, h, a, tournoi, statut, p_h, g, offert)
  const off = new Set((doc && Array.isArray(doc.offerts) && doc.offerts) || []), matchs = [];
  for (const m of (doc && Array.isArray(doc.matchs) && doc.matchs) || []) {
    const q = m && m.p && m.p['1n2'], t = Date.parse(m && m.debut);
    if (!q || !m.id || !m.dom || !m.ext || !Number.isFinite(t)) continue;
    const p1 = q['1'], p2 = q['2'];
    if (typeof p1 !== 'number' || typeof p2 !== 'number' || typeof q.N !== 'number' || !(p1 + p2 > 0)) continue;
    const x = { id: String(m.id), t: Math.floor(t / 1000), h: m.dom, a: m.ext, tournoi: m.comp || m.div || null, div: m.div || null,
      statut: 'a_venir', p_h: Math.round(1e4 * p1 / (p1 + p2)) / 1e4, ...(m.offert || off.has(m.id) ? { offert: true } : {}) };
    if (m.fini && Array.isArray(m.score) && m.score.length === 2) {
      const [a, b] = m.score.map(Number);
      x.score = `${a}-${b}`;
      if (a === b) { x.statut = 'annule'; x.nul = true; } else { x.statut = 'termine'; x.g = a > b ? 1 : 2; }
    } else if (m.fini || m.attente) x.statut = 'en_cours';
    matchs.push(x);
  }
  return { matchs };
}
export function candidatsFoot(doc, jour, maintenant) {           // 962 : du jour (Paris), à venir, sans les offerts, règle fixe
  const rang = (m) => { const i = FOOT_ORDRE.indexOf(m.div); return i < 0 ? FOOT_ORDRE.length : i; };
  return ((doc && doc.matchs) || []).filter((m) => m.statut === 'a_venir' && !m.offert && typeof m.p_h === 'number' && Number(m.t) * 1000 > maintenant
    && jourParis(Number(m.t) * 1000) === jour).sort((a, b) => rang(a) - rang(b) || a.t - b.t || String(a.id).localeCompare(String(b.id)))
    .map((m) => ({ uid: `foot:${m.id}`, sport: 'foot', home: m.h, away: m.a, tournoi: m.tournoi || null, circuit: null,
      debut: isoMin(Number(m.t)), debut_utc: new Date(Number(m.t) * 1000).toISOString() }));
}
const isoMin = (t) => new Date(t * 1000).toISOString().slice(0, 16);
let MEMOIRE = new WeakMap();
export const viderMemoire = () => { MEMOIRE = new WeakMap(); };
async function lireJsonCourt(env, k, ttl = 30e3) {             // site.json, tt.json, bad.json, basket : relus au plus toutes les 30 s
  let M = MEMOIRE.get(env.COFFRE);
  if (!M) { M = new Map(); MEMOIRE.set(env.COFFRE, M); }
  const x = M.get(k);
  if (x && Date.now() - x.le < ttl) return x.v;
  const v = await lireJson(env, k);
  M.set(k, { le: Date.now(), v });
  return v;
}
export function candidatsAutres(docs, jour, maintenant) {
  const L = {};
  for (const [sp, doc] of Object.entries(docs)) {
    if (sp !== 'tt' && sp !== 'bad') continue;                       // 767 : le basket a sa propre règle (candidatsBasket)
    L[sp] = ((doc && doc.matchs) || []).filter((m) => m.statut === 'a_venir' && !m.offert && typeof m.p_h === 'number' && Number(m.t) * 1000 > maintenant
      && jourParis(Number(m.t) * 1000) === jour).sort((a, b) => (b.elo_somme || 0) - (a.elo_somme || 0) || a.t - b.t || String(a.id).localeCompare(String(b.id)))
      .map((m) => ({ uid: `${sp}:${m.id}`, sport: sp, home: m.h, away: m.a, tournoi: m.tournoi || null,
        circuit: sp === 'tt' ? (m.ligue || null) : (m.epreuve || null), debut: isoMin(Number(m.t)), debut_utc: new Date(Number(m.t) * 1000).toISOString() }));
  }
  const out = [], tt = L.tt || [], bad = L.bad || [], foot = candidatsFoot(docs.foot, jour, maintenant);   // 962 : + foot, à tour de rôle
  for (let i = 0; i < Math.max(tt.length, bad.length, foot.length); i++) { if (foot[i]) out.push(foot[i]); if (tt[i]) out.push(tt[i]); if (bad[i]) out.push(bad[i]); }
  return out;
}
// 767 : les matchs de basket du jour (heure de Paris), à venir, sans les matchs offerts, dans l'ordre de la règle fixe
export function candidatsBasket(doc, jour, maintenant) {
  return ((doc && doc.matchs) || []).filter((m) => m.statut === 'a_venir' && !m.offert && typeof m.p_h === 'number' && Number(m.t) * 1000 > maintenant
    && jourParis(Number(m.t) * 1000) === jour)
    .sort((a, b) => Number(a.comp !== 'E') - Number(b.comp !== 'E') || (b.niveau || 0) - (a.niveau || 0) || a.t - b.t || String(a.id).localeCompare(String(b.id)))
    .map((m) => ({ uid: `basket:${m.id}`, sport: 'basket', home: m.h, away: m.a, tournoi: m.tournoi || null, circuit: null,
      debut: isoMin(Number(m.t)), debut_utc: new Date(Number(m.t) * 1000).toISOString() }));
}
export function noterAutres(autres, docs) {
  let change = false;
  const index = {};
  for (const [sp, doc] of Object.entries(docs)) for (const m of (doc && doc.matchs) || []) index[`${sp}:${m.id}`] = m;
  for (const [uid, x] of Object.entries(autres)) {
    if (x.gagnant || x.annule) continue;
    const m = index[uid];
    if (!m) continue;
    if (m.statut === 'annule') { x.annule = true; if (m.nul) Object.assign(x, { nul: true, score: m.score || null, p_home: m.p_h }); change = true; continue; }   // 962 : foot, match nul
    if (m.statut === 'termine' && (m.g === 1 || m.g === 2) && typeof m.p_h === 'number') {
      Object.assign(x, { gagnant: m.g === 1 ? 'home' : 'away', algo: m.p_h >= 0.5 ? 'home' : 'away', p_home: m.p_h,
        score: Array.isArray(m.manches) && m.manches.length ? m.manches.map((s_) => s_.join('-')).join(' ')
          : ((uid.startsWith('basket:') || uid.startsWith('foot:')) && typeof m.score === 'string' ? m.score : null) });   // 767 : basket, le score final ; 962 : foot
      change = true;
    }
  }
  return change;
}
export async function lireDefi(env, lireTermines = null, maintenant = Date.now()) {
  const s = await lireJsonCourt(env, 'site/algo/site.json');
  const d = (s && s.defi) || {};
  const pct = {};                                                    // le % de l'algo (montré seulement après le début)
  for (const m of (s && s.matchs) || []) if (typeof m.p_home === 'number') pct[m.uid] = m.p_home;
  const docs = {};
  for (const [sp, k] of SOURCES) docs[sp] = await lireJsonCourt(env, k);
  docs.foot = docFoot(await lireJsonCourt(env, FOOT_R2));           // 962 : le foot, ramené à la même forme
  const demarres = [];                                               // ping, badminton : commencés selon leur fichier (heure réelle)
  for (const [sp, doc] of Object.entries(docs)) for (const m of (doc && doc.matchs) || []) {
    if (typeof m.p_h === 'number') pct[`${sp}:${m.id}`] = m.p_h;
    if (m.statut && m.statut !== 'a_venir' || Number(m.t) * 1000 <= maintenant) demarres.push(`${sp}:${m.id}`);
  }
  const aujourdhui = jourDefi(maintenant);   // 996 : pendant un concours, la journée ouvre la veille à midi
  let cleJ = `arena/jours/${aujourdhui}.json`, jourL = aujourdhui;
  let sel = await lireJson(env, 'arena/selection.json');
  const autres = (await lireJson(env, 'arena/autres.json')) || {};
  let selChange = false, autresChange = false;
  if (!sel) { sel = {}; for (const [u, x] of Object.entries(d.passes || {})) sel[u] = x.jour; selChange = true; }   // 556-558 : tout le défi tennis
  let J = (await lireJson(env, cleJ)) || { jour: aujourdhui, matchs: [] };
  // 996 : à midi, quand la journée du lendemain ouvre, le défi du site n'est pas encore choisi (passage suivant) : en
  // attendant, la liste de la journée précédente reste affichée (rien n'y est ajouté) au lieu d'une page vide.
  if (!J.matchs.length && d.jour && d.jour !== aujourdhui && aujourdhui !== jourParis(maintenant)) {
    const Jp = await lireJson(env, `arena/jours/${d.jour}.json`);
    if (Jp && Array.isArray(Jp.matchs) && Jp.matchs.length) { J = Jp; jourL = d.jour; cleJ = `arena/jours/${d.jour}.json`; }
  }
  const avantN = J.matchs.length, pris = new Set(J.matchs.map((x) => x.uid));
  if (d.jour === aujourdhui) {
    // 996 : pendant un concours (Open d'Australie), les matchs du tournoi passent AVANT le basket et le foot — c'est la
    // règle 1 du concours (« défi 100 % tournoi ») ; les places réservées (767, 965) ne laissaient qu'une place au tennis
    // les soirs de basket et de foot. Les autres sports complètent s'il reste des places, comme d'habitude.
    const CJ = concoursDuJour(aujourdhui);
    if (CJ) for (const m of d.matchs || []) if (J.matchs.length < ARENA_N && !pris.has(m.uid) && CJ.motif.test(String(m.tournoi || ''))) { J.matchs.push({ ...m, sport: 'tennis' }); pris.add(m.uid); }
    // 767 : les soirs de basket, au plus BASKET_N places lui sont réservées (le tennis prend les autres) ; un match déjà
    // dans la liste n'est jamais retiré, et la liste ne dépasse jamais ARENA_N
    const dejaBasket = J.matchs.filter((m) => m.sport === 'basket').length;
    const B = candidatsBasket(docs.basket, aujourdhui, maintenant).filter((m) => !pris.has(m.uid)).slice(0, Math.max(0, BASKET_N - dejaBasket));
    const dejaFoot = J.matchs.filter((m) => m.sport === 'foot').length;   // 965 : le foot avant le tennis
    const F = candidatsFoot(docs.foot, aujourdhui, maintenant).filter((m) => !pris.has(m.uid)).slice(0, Math.max(0, FOOT_N - dejaFoot));
    B.push(...F);
    for (const m of d.matchs || []) if (J.matchs.length < ARENA_N - B.length && !pris.has(m.uid)) { J.matchs.push({ ...m, sport: 'tennis' }); pris.add(m.uid); }
    for (const m of B) {
      if (J.matchs.length >= ARENA_N) break;
      J.matchs.push(m); pris.add(m.uid);
      autres[m.uid] = { jour: aujourdhui, sport: m.sport, home: m.home, away: m.away, tournoi: m.tournoi, circuit: m.circuit, debut: m.debut };
      autresChange = true;
    }
    if (J.matchs.length < ARENA_N) {
      for (const m of candidatsAutres(docs, aujourdhui, maintenant)) {
        if (J.matchs.length >= ARENA_N) break;
        if (pris.has(m.uid)) continue;
        J.matchs.push(m); pris.add(m.uid);
        autres[m.uid] = { jour: aujourdhui, sport: m.sport, home: m.home, away: m.away, tournoi: m.tournoi, circuit: m.circuit, debut: m.debut };
        autresChange = true;
      }
    }
  }
  if (J.matchs.length !== avantN) {
    await ecrireJson(env, cleJ, J);
    for (const m of J.matchs) if (!sel[m.uid]) { sel[m.uid] = aujourdhui; selChange = true; }
  }
  // 573 (Lucas : « suivre les vrais horaires ») : l'heure de début suit les fichiers du jour (un match retardé reste
  // ouvert jusqu'à sa vraie heure). Un match vu une fois commencé le reste (J.verrous) : le % de l'algo a pu s'afficher,
  // on ne rouvre jamais les choix, même si l'heure recule ensuite.
  const heure = {};
  for (const m of (s && s.matchs) || []) if (m.uid && (m.debut_utc || m.debut)) heure[m.uid] = { debut: m.debut, debut_utc: m.debut_utc || null };
  for (const [sp, doc] of Object.entries(docs)) for (const m of (doc && doc.matchs) || [])
    if (Number(m.t) > 0) heure[`${sp}:${m.id}`] = { debut: isoMin(Number(m.t)), debut_utc: new Date(Number(m.t) * 1000).toISOString() };
  J.verrous = J.verrous || {};
  let verrouChange = false;
  for (const m of J.matchs) {
    const h = heure[m.uid];
    if (h && !J.verrous[m.uid]) { m.debut = h.debut; m.debut_utc = h.debut_utc; }
    if (!J.verrous[m.uid] && (!(tUtc(m) > maintenant) || demarres.includes(m.uid))) { J.verrous[m.uid] = new Date(maintenant).toISOString(); verrouChange = true; }
    if (J.verrous[m.uid] && !demarres.includes(m.uid)) demarres.push(m.uid);
  }
  if (verrouChange && J.matchs.length) await ecrireJson(env, cleJ, J);
  if (noterAutres(autres, docs)) autresChange = true;
  const limite = jourParis(maintenant - DEFI_JOURS * 86400e3);
  for (const [u, j] of Object.entries(sel)) if (String(j) < limite) { delete sel[u]; selChange = true; }
  for (const [u, x] of Object.entries(autres)) if (String(x.jour) < limite) { delete autres[u]; autresChange = true; }
  if (selChange) await ecrireJson(env, 'arena/selection.json', sel);
  if (autresChange) await ecrireJson(env, 'arena/autres.json', autres);
  const passes = {};
  for (const [u, x] of Object.entries(d.passes || {})) if (sel[u]) passes[u] = JSON.parse(JSON.stringify(x));
  for (const [u, x] of Object.entries(autres)) if (sel[u]) passes[u] = { ...x };
  for (const m of J.matchs) if (!passes[m.uid]) passes[m.uid] = { jour: jourL, home: m.home, away: m.away, tournoi: m.tournoi, debut: m.debut, sport: m.sport };
  if (lireTermines) { try { noterEnDirect(passes, await lireTermines(), pct); } catch (e) { /* la notation officielle suivra */ } }
  return { jour: J.matchs.length || d.jour === aujourdhui ? jourL : (d.jour || null), matchs: J.matchs, passes, pct, demarres };
}
// 557 : bons choix de suite, en partant du plus récent match noté (tous mois confondus)
export function serie(choix, passes) {
  const L = Object.entries(choix || {}).map(([u, c]) => [passes[u], c]).filter(([x]) => x && x.gagnant && !x.annule)
    .sort((a, b) => tUtc(b[0]) - tUtc(a[0]));
  let n = 0;
  for (const [x, c] of L) { if (c.c !== x.gagnant) break; n++; }
  return n;
}

// 29/11/2026 (paquet 573, Lucas : « des badges dans l'Arena et les jeux ») — calculés sur ce que le site garde (les
// choix des DEFI_JOURS derniers jours, les records des jeux) : 10 jours d'affilée avec au moins un choix ; une semaine
// (lundi-dimanche, au moins 10 choix jugés) où l'on bat l'algo ; 10 bons choix de suite ; 20 de série à « Plus ou
// moins ? » ; 100 points à « Algo Smash ».
export const BADGES = Object.freeze(['assidu', 'bat_semaine', 'serie10', 'pom20', 'smash100']);
const lundi = (jour) => { const d = new Date(jour + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7)); return d.toISOString().slice(0, 10); };
export function badges(j, passes) {
  const out = [], choix = (j && j.choix) || {};
  const jours = [...new Set(Object.values(choix).map((c) => c && c.jour).filter(Boolean))].sort();
  let suite = 0, max = 0, avant = null;
  for (const d of jours) { suite = avant && Date.parse(d) - Date.parse(avant) === 864e5 ? suite + 1 : 1; max = Math.max(max, suite); avant = d; }
  if (max >= 10) out.push('assidu');
  const sem = {}, L = [];
  for (const [u, c] of Object.entries(choix)) {
    const x = passes && passes[u];
    if (!x || x.annule || !x.gagnant) continue;
    const w = sem[lundi(String(x.jour))] = sem[lundi(String(x.jour))] || { n: 0, b: 0, a: 0 };
    w.n++; w.b += Number(c.c === x.gagnant); w.a += Number(x.algo === x.gagnant);
    L.push([tUtc(x), c.c === x.gagnant]);
  }
  if (Object.values(sem).some((w) => w.n >= 10 && w.b > w.a)) out.push('bat_semaine');
  let s = 0, m = 0;
  for (const [, ok] of L.sort((a, b) => a[0] - b[0])) { s = ok ? s + 1 : 0; m = Math.max(m, s); }
  if (m >= 10) out.push('serie10');
  const jx = (j && j.jeux) || {};
  if ((jx.pom || 0) >= 20) out.push('pom20');
  if ((jx.smash || 0) >= 100) out.push('smash100');
  return out;
}

// --------------------------------------------------------------------------------------------- classement
export function noter(choix, passes, mois) {
  let n = 0, bons = 0, algo = 0;
  for (const [u, c] of Object.entries(choix || {})) {
    const x = passes[u];
    if (!x || x.annule || !x.gagnant || String(x.jour).slice(0, 7) !== mois) continue;
    n++; bons += Number(c.c === x.gagnant); algo += Number(x.algo === x.gagnant);
  }
  return { n, bons, algo };
}
export function classer(joueurs, passes, mois) {
  const L = [];
  for (const j of joueurs) {
    const s = noter(j.choix, passes, mois);
    if (s.n) L.push({ id: j.id, pseudo: j.pseudo || pseudoParDefaut(j.id), plus: !!j.plus, ia: !!j.ia, ...s, pct: s.bons / s.n, bat: s.bons > s.algo, serie: serie(j.choix, passes), badges: badges(j, passes) });
  }
  const classes = L.filter((x) => x.n >= SEUIL).sort((a, b) => b.pct - a.pct || b.bons - a.bons || b.n - a.n || String(a.id).localeCompare(String(b.id)));
  classes.forEach((x, i) => { x.rang = i + 1; });
  let n = 0, bons = 0;
  for (const x of Object.values(passes)) if (x && !x.annule && x.gagnant && String(x.jour).slice(0, 7) === mois) { n++; bons += Number(x.algo === x.gagnant); }
  // 690 : les IA (Haiku, Sonnet) sont classées comme les joueurs, mais jamais gagnantes du lot ni comptées parmi les humains
  const gagnant = classes.find((x) => x.bat && !x.ia) || null, H_ = L.filter((x) => !x.ia);
  const course = L.filter((x) => x.n < SEUIL).sort((a, b) => b.bons - a.bons || b.n - a.n || String(a.id).localeCompare(String(b.id)));
  return { mois, seuil: SEUIL, algo: { n, bons, pct: n ? bons / n : null }, joueurs: classes, course, en_course: H_.length,
    battent: classes.filter((x) => x.bat && !x.ia).length, battent_tous: H_.filter((x) => x.bons > x.algo).length,   // 689 : tous joueurs, même sous le seuil
    gagnant: gagnant ? { id: gagnant.id, pseudo: gagnant.pseudo, plus: gagnant.plus } : null };
}
async function tousLesJoueurs(env) {
  const cles = []; let cursor;
  do {
    const l = await env.COFFRE.list({ prefix: 'arena/u/', cursor });
    for (const o of l.objects || []) cles.push(o.key);
    cursor = l.truncated ? l.cursor : undefined;
  } while (cursor && cles.length < 20000);
  const out = [];
  for (const k of cles) { const j = await lireJson(env, k); if (j) out.push({ ...j, id: k.slice('arena/u/'.length, -5) }); }
  return out;
}
export async function classement(env, maintenant = Date.now(), forcer = false, mois = moisParis(maintenant), lireTermines = null) {
  const c = await lireJson(env, 'arena/classement.json');
  if (!forcer && c && c.mois === mois && maintenant - Date.parse(c.le) < CACHE_MIN * 60e3) return c;
  const { passes } = await lireDefi(env, lireTermines, maintenant);   // 601 : la même heure partout (mois passés compris)
  const J = await tousLesJoueurs(env);
  const r = { le: new Date(maintenant).toISOString(), ...classer(J, passes, mois) };
  r.humains = await lireJson(env, cleHumains(mois));                  // 689 : calculé chaque matin
  // 630 : le classement du concours en cours (Open d'Australie…), calculé au même moment sur les mêmes joueurs
  const C = concoursVisible(maintenant);
  if (C && phaseConcours(C, maintenant) !== 'avant') {
    let champions = {};
    try { champions = ((await lireJson(env, cleConcours(C))) || {}).champions || {}; } catch (e) { champions = {}; }
    r.concours = classerConcours(J, passes, C, champions);
  }
  if (mois === moisParis(maintenant)) await ecrireJson(env, 'arena/classement.json', r);
  return r;
}
const vuePublique = (c) => ({ mois: c.mois, seuil: c.seuil, algo: c.algo, en_course: c.en_course, battent: c.battent, le: c.le, serie_min: SERIE_MIN,
  battent_tous: c.battent_tous || 0, humains: c.humains ? { matchs: c.humains.matchs, votes: c.humains.votes, foule: c.humains.foule, algo: c.humains.algo, egalites: c.humains.egalites, le: c.humains.le } : null,   // 689
  joueurs: c.joueurs.slice(0, 50).map(({ rang, pseudo, n, bons, algo, pct, bat, plus, ia, serie: sr, badges: bg }) => ({ rang, pseudo, n, bons, algo, pct, bat, plus, ia: !!ia, serie: sr || 0, badges: bg || [] })),
  course: (c.course || []).slice(0, 30).map(({ pseudo, n, bons, plus, ia, serie: sr, badges: bg }) => ({ pseudo, n, bons, plus, ia: !!ia, serie: sr || 0, badges: bg || [] })) });

// 557 : inscription à l'Arena — e-mail de bienvenue et message dans le canal du site, une seule fois par compte
export function mailArena(u, pseudo, site) {
  const fr = u.lang !== 'en', url = String(site || 'https://gamesetalgo.com').replace(/\/$/, '') + '/arena';
  const T = fr ? { sujet: "Bienvenue dans l'Arena 🏟️ · Game Set Algo", titre: "Ton inscription à l'Arena est confirmée",
    intro: `Te voilà dans « Défie l'algo » ! Ton pseudo : ${pseudo} (tu peux le changer sur la page de l'Arena).`,
    regles: ['Chaque jour, 5 matchs (tennis, basket les soirs d’EuroLeague et d’EuroCup, foot, ping-pong ou badminton les jours creux) : choisis le vainqueur avant le début', "L'algo joue les mêmes matchs", 'Classement du mois dès 30 choix jugés',
      "Bats l'algo sur le mois : une semaine d'accès Plus à gagner", '🔥 Enchaîne les bons choix : la flamme s’allume à côté de ton pseudo'],
    bouton: 'Jouer les matchs du jour', pied: ["Gratuit, sans mise : ce n'est pas un pari. Le règlement est sur la page de l'Arena.", 'Une question ? Réponds simplement à cet e-mail.'] }
    : { sujet: 'Welcome to the Arena 🏟️ · Game Set Algo', titre: 'Your Arena entry is confirmed',
      intro: `You're in "Beat the algo"! Your nickname: ${pseudo} (you can change it on the Arena page).`,
      regles: ["Every day, 5 matches (tennis, basketball on EuroLeague and EuroCup nights, football, table tennis or badminton on quiet days): pick the winner before the start", 'The algo plays the same matches', 'Monthly ranking from 30 judged picks',
        'Beat the algo over the month: a week of Plus access to win', '🔥 String right picks together: the flame lights up next to your nickname'],
      bouton: "Play today's matches", pied: ['Free, no stake: this is not a bet. The rules are on the Arena page.', 'A question? Just reply to this email.'] };
  const esc = (x) => String(x).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const html = cadreMail({ lang: fr ? 'fr' : 'en', surtitre: 'Arena', titre: T.titre, site, corps: MAIL_P(esc(T.intro)) + MAIL_LISTE(T.regles.map(esc)),
    bouton: { lib: T.bouton, url }, pied: T.pied.map(esc) });
  return { sujet: T.sujet, html, texte: [T.intro, ...T.regles.map((x) => '- ' + x), `${T.bouton} : ${url}`, ...T.pied].join('\n') };
}
// 01/12/2026 (paquet 621, Lucas : « le bouche-à-oreille, que les partages amènent les partages ») — DÉFIE UN AMI : le
// lien du défi (/arena?defi=<code>) est le code de PARRAINAGE du joueur (comptes.js) : l'ami qui crée son compte avec ce
// lien reçoit aussi la semaine du parrainage. Une fois connecté, l'ami « relève le défi » : les deux comptes deviennent
// rivaux (j.rivaux = {id: jour}, au plus RIVAUX_MAX). Chacun voit le score DU JOUR de l'autre, seulement sur les
// matchs déjà jugés : les choix eux-mêmes ne sont jamais montrés (personne ne peut copier).
export const RIVAUX_MAX = 20, CODE_DEFI = /^[A-HJ-NP-Z2-9]{8}$/;
const cleCode = (c) => `parrainage/codes/${c}.json`;
export function noterJour(choix, matchs, passes) {
  // le score du jour sur les matchs du défi : bons, jugés, algo, et la grille (b bon, m mauvais, a annulé, p en attente, x pas de choix)
  let n = 0, bons = 0, algo = 0;
  const grille = matchs.map((m) => {
    const x = passes[m.uid] || {}, c = (choix || {})[m.uid];
    if (x.annule) return 'a';
    if (!x.gagnant) return c ? 'p' : 'x';
    if (!c) return 'x';
    n++; bons += Number(c.c === x.gagnant); algo += Number(x.algo === x.gagnant);
    return c.c === x.gagnant ? 'b' : 'm';
  });
  return { n, bons, algo, grille };
}
async function rivauxDuJour(env, j, matchs, passes) {
  const ids = Object.entries((j && j.rivaux) || {}).sort((a, b) => String(b[1]).localeCompare(String(a[1]))).slice(0, 5).map(([id]) => id);
  const out = [];
  for (const id of ids) {
    const r = await lireJson(env, cleJoueur(id));
    if (!r) continue;
    const s = noterJour(r.choix, matchs, passes);
    out.push({ pseudo: r.pseudo || pseudoParDefaut(id), bons: s.bons, n: s.n });          // jamais ses choix
  }
  return out;
}
async function idDuCode(env, code) {
  const c = String(code || '').toUpperCase();
  if (!CODE_DEFI.test(c)) return null;
  const x = await lireJson(env, cleCode(c));
  return x && x.id ? x.id : null;
}
async function inscrit(env, u, pseudo) {
  let n = 0;
  try { n = ((await env.COFFRE.list({ prefix: 'arena/u/' })).objects || []).length; } catch (e) { n = 0; }
  try { await envoyerMail(env, u.email, mailArena(u, pseudo, String(env.SITE_URL || 'https://gamesetalgo.com'))); } catch (e) { /* le jeu continue */ }
  try { await telegramSite(env, `🏟️ Game Set Algo · nouveau joueur dans l'Arena : ${pseudo} (${masquer(u.email)})${abonne(u) ? ' · abonné Plus' : ''} · ${n} joueur${n > 1 ? 's' : ''} en tout`); } catch (e) { /* idem */ }
}

// 04/12/2026 (paquet 696, Lucas : « on garde la public + privée ») — LIGUES PRIVÉES, sur le modèle des jeux entre amis :
// un joueur crée une ligue (un nom), reçoit un code de 6 caractères et un lien /arena?ligue=<code> à partager. Les
// membres voient le classement du mois de LEUR ligue (pseudo et scores, jamais les choix), avec l'algo en face ; le
// classement public, son seuil de 30 choix et son lot restent la seule référence (une ligue ne donne aucun lot).
// Le classement d'une ligue se lit dans le classement du mois déjà calculé (arena/classement.json, une lecture par ligue,
// aucune lecture par membre) : rangé au nombre de bons choix du mois, puis au %, puis au nombre de choix.
// Stockage R2 : arena/ligues/<code>.json = { nom, par, cree, membres: { id: { p: pseudo, le: jour } } } ; j.ligues = [codes].
export const CODE_LIGUE = /^[A-HJ-NP-Z2-9]{6}$/, NOM_LIGUE = /^[\p{L}\p{N} _.'’\-]{3,30}$/u, LIGUES_MAX = 5, MEMBRES_MAX = 50;
const ALPHA = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
export const cleLigue = (c) => `arena/ligues/${c}.json`;
export function nouveauCode(alea = (n) => crypto.getRandomValues(new Uint8Array(n))) {
  return Array.from(alea(6), (x) => ALPHA[x % ALPHA.length]).join('');
}
export function nomLigue(x) {
  const n = String(x || '').trim().replace(/\s+/g, ' ');
  return NOM_LIGUE.test(n) && !/gamesetalgo|game set algo|admin/i.test(n) ? n : null;
}
export function classerLigue(L, c) {
  const par = new Map([...((c && c.joueurs) || []), ...((c && c.course) || [])].map((x) => [x.id, x]));
  const lignes = Object.entries((L && L.membres) || {}).map(([id, m]) => {
    const x = par.get(id) || { n: 0, bons: 0, algo: 0, serie: 0 };
    return { id, pseudo: x.pseudo || (m && m.p) || pseudoParDefaut(id), n: x.n || 0, bons: x.bons || 0, algo: x.algo || 0, serie: x.serie || 0, bat: (x.n || 0) > 0 && x.bons > x.algo };
  }).sort((a, b) => b.bons - a.bons || (b.n ? b.bons / b.n : 0) - (a.n ? a.bons / a.n : 0) || b.n - a.n || String(a.pseudo).localeCompare(String(b.pseudo)));
  lignes.forEach((x, i) => { x.rang = i + 1; });
  return lignes;
}
async function vueLigues(env, j, c, uid) {
  const out = [];
  for (const code of ((j && j.ligues) || []).slice(0, LIGUES_MAX)) {
    const L = await lireJson(env, cleLigue(code));
    if (!L || !L.membres || !L.membres[uid]) continue;
    out.push({ code, nom: L.nom, membres: Object.keys(L.membres).length, admin: L.par === uid,
      joueurs: classerLigue(L, c).map(({ id, ...x }) => ({ ...x, moi: id === uid })) });       // jamais les identifiants
  }
  return out;
}

// --------------------------------------------------------------------------------------------- API
// 927 (13/12/2026, Lucas : « On fait tout ») — « BATS LA PROJECTION » : une question NBA par jour (basket/nba/arena_proj_nba.py,
// arena/nba_proj.json, choisie dans les matchs OFFERTS : rien de l'accès Plus). Le joueur de l'Arena dit si le joueur NBA
// marquera PLUS ou MOINS que la projection de l'algo. Le choix se change jusqu'au début du match (heure vérifiée ici) ; la
// valeur gardée est celle MONTRÉE au moment du choix (la projection peut bouger ensuite avec le rapport des blessures).
// Jugé : plus si réel > v, moins si réel < v ; égalité ou question annulée : ne compte pas. Un jeu gratuit, sans mise.
// Classement à part (il n'entre pas dans celui du défi) : ici, le bilan personnel seulement.
export const CLE_PROJ = 'arena/nba_proj.json', PROJ_RECENTS = 7, PROJ_SEUIL = 10, PROJ_TOP = 10;
// 931 : index des choix par question (arena/proj_choix/<question>.json = {compte: {c, v, p: pseudo}}, écriture
// conditionnelle comme la foule), bilan du mois (arena/proj_mois/<mois>.json = {joueurs: {compte: {p, n, bons}}}) tenu
// une fois par question jugée (arena/proj_etat.json), classement du mois : au moins PROJ_SEUIL réponses jugées.
export const cleProjChoix = (qid) => `arena/proj_choix/${String(qid).replace(/[^A-Za-z0-9_.:-]/g, '_').slice(0, 120)}.json`;
export async function majIndexProj(env, qid, uid, x) {
  const k = cleProjChoix(qid);
  for (let essai = 0; essai < 6; essai++) {
    const o = await env.COFFRE.get(k);
    let f = null;
    try { f = o ? JSON.parse(await o.text()) : null; } catch (e) { f = null; }
    f = f || {};
    f[uid] = x;
    const r = await env.COFFRE.put(k, JSON.stringify(f), { httpMetadata: { contentType: 'application/json' }, ...(o ? { onlyIf: { etagMatches: o.etag } } : {}) });
    if (!r) continue;
    if (o) return f;
    const v = await lireJson(env, k);                                   // première écriture (sans condition) : vérifiée
    if (v && v[uid] && v[uid].c === x.c) return v;
  }
  return null;
}
export function classementProj(M, uid = null) {
  const L = Object.entries((M && M.joueurs) || {}).filter(([, x]) => x.n >= PROJ_SEUIL)
    .sort((a, b) => b[1].bons - a[1].bons || b[1].bons / b[1].n - a[1].bons / a[1].n || b[1].n - a[1].n || String(a[0]).localeCompare(String(b[0])));
  const rangs = L.map(([id, x], i) => ({ id, p: x.p, n: x.n, bons: x.bons, rang: i + 1 }));
  const moi = uid ? rangs.find((x) => x.id === uid) || null : null;
  return { seuil: PROJ_SEUIL, top: rangs.slice(0, PROJ_TOP).map(({ id: _i, ...x }) => x), moi: moi ? { rang: moi.rang, n: moi.n, bons: moi.bons } : null,
    joueurs: Object.keys((M && M.joueurs) || {}).length };
}
const fr1 = (v) => String(v).replace('.', ',');
export async function quotidienProj(env, maintenant = Date.now(), pousser = pousserComptes) {
  if (!env.COFFRE) return null;
  const h = Number(new Date(maintenant).toLocaleString('en-GB', { timeZone: 'Europe/Paris', hour: '2-digit', hour12: false }));
  if (!(h >= 8 && h <= 21)) return { nuit: true };                     // jugé et notifié le jour seulement (rien ne se perd la nuit)
  const doc = await lireJson(env, CLE_PROJ);
  const etat = (await lireJson(env, 'arena/proj_etat.json')) || { faits: {} };
  etat.faits = etat.faits || {};
  const envois = [];
  let change = false;
  for (const q of (doc && doc.questions) || []) {
    if (etat.faits[q.id] || (typeof q.reel !== 'number' && !q.annule)) continue;
    etat.faits[q.id] = q.jour; change = true;
    if (q.annule) continue;
    const idx = (await lireJson(env, cleProjChoix(q.id))) || {};
    const mois = String(q.jour).slice(0, 7), cleM = `arena/proj_mois/${mois}.json`;
    const M = (await lireJson(env, cleM)) || { mois, joueurs: {} };
    M.q = M.q || [];
    const dejaCompte = M.q.includes(q.id);                             // une question n'est comptée qu'une fois dans le mois
    for (const [uid, x] of Object.entries(idx)) {
      const r = jugerProj(x, q);
      if (!r) continue;
      if (r !== 'egal' && !dejaCompte) {
        const t = M.joueurs[uid] || { p: x.p || pseudoParDefaut(uid), n: 0, bons: 0 };
        t.n++; if (r === 'bon') t.bons++; if (x.p) t.p = x.p;
        M.joueurs[uid] = t;
      }
      envois.push({ id: uid, msg: { titre: r === 'bon' ? '✅ Bats la projection : bien vu' : r === 'rate' ? '❌ Bats la projection : raté' : '= Bats la projection : égalité',
        texte: `${q.nom} : ${fr1(q.reel)} points (ta ligne : ${fr1(x.v)}, tu avais dit ${x.c === 'plus' ? 'plus' : 'moins'}). La question du jour t'attend.`,
        url: '/arena', tag: 'gsa-arena-proj' } });
    }
    if (!dejaCompte) { M.q.push(q.id); await ecrireJson(env, cleM, M); }
    await ecrireJson(env, 'arena/proj_etat.json', etat);              // après chaque question
  }
  const limite = jourParis(maintenant - 40 * 86400e3);
  etat.faits = Object.fromEntries(Object.entries(etat.faits).filter(([, j]) => String(j) >= limite));
  if (change) await ecrireJson(env, 'arena/proj_etat.json', etat);
  let n = 0;
  if (envois.length) { try { n = await pousser(env, envois); } catch (e) { n = 0; } }
  return { jugees: change, envois: envois.length, envoyes: n };
}
export function jugerProj(choix, q) {
  if (!choix || !q || q.annule || typeof q.reel !== 'number' || typeof choix.v !== 'number') return null;
  if (q.reel === choix.v) return 'egal';
  return (q.reel > choix.v) === (choix.c === 'plus') ? 'bon' : 'rate';
}
export function bilanProj(pj, Q) {
  const B = { n: 0, bons: 0 };
  const parId = Object.fromEntries((Q || []).map((q) => [q.id, q]));
  for (const [id, x] of Object.entries(pj || {})) {
    const r = jugerProj(x, parId[id]);
    if (r === 'bon' || r === 'rate') { B.n++; if (r === 'bon') B.bons++; }
  }
  return B;
}
export function vueProj(doc, pj, maintenant) {
  const Q = (doc && doc.questions) || [];
  const ouverte = (q) => !q.annule && typeof q.reel !== 'number' && tUtc(q) > maintenant;
  const q = Q.filter(ouverte).sort((a, b) => tUtc(a) - tUtc(b))[0] || null;
  const enCours = Q.filter((x) => !x.annule && typeof x.reel !== 'number' && !(tUtc(x) > maintenant) && pj && pj[x.id]);
  const vue = (x) => ({ id: x.id, jour: x.jour, nom: x.nom, equipe: x.equipe, adv: x.adv, debut: x.debut, stat: x.stat || 'points', v: x.v,
    ...(typeof x.reel === 'number' ? { reel: x.reel } : {}), ...(x.annule ? { annule: true } : {}),
    ...(pj && pj[x.id] ? { choix: pj[x.id].c, v_choix: pj[x.id].v, resultat: jugerProj(pj[x.id], x) } : {}) });
  const recents = Q.filter((x) => typeof x.reel === 'number' || x.annule).sort((a, b) => String(b.jour).localeCompare(String(a.jour))).slice(0, PROJ_RECENTS);
  return { question: q ? vue(q) : null, en_cours: enCours.map(vue), recents: recents.map(vue), bilan: bilanProj(pj, Q) };
}

export async function apiArena(req, env, url, lireTermines = null) {
  if (!env.COFFRE) return rep({ ok: false, erreur: 'ferme' }, 503);
  const p = url.pathname.slice('/arena/api/'.length), maintenant = Date.now();
  if (p === 'open' && req.method === 'GET') return apiOpenEtat(req, env, maintenant);   // 1001 : mon tableau de l'Open d'Australie
  if (p === 'etat' && req.method === 'GET') {
    const [u, d] = await Promise.all([utilisateur(req, env), lireDefi(env, lireTermines)]);
    const j = u ? (await lireJson(env, cleJoueur(u.id))) || {} : null;
    const mois = moisParis(maintenant);
    const voit = (uid, commence) => commence || !!(j && j.choix && j.choix[uid]);   // 558 : après SON vote, ou match commencé
    const F = {};
    await Promise.all([...d.matchs.map((m) => m.uid), ...Object.keys(d.passes)].filter((v, i, a) => a.indexOf(v) === i)
      .map(async (uid) => { F[uid] = vueFoule(await lireJson(env, cleFoule(uid))); }));
    const IA = (await lireJson(env, `arena/ia/${d.jour}.json`)) || {};   // 690 : choix et raisons des IA, montrés une fois le match commencé
    const matchs = d.matchs.map((m) => {
      const x = d.passes[m.uid] || {}, commence = !(tUtc(m) > maintenant) || (d.demarres || []).includes(m.uid) || !!x.gagnant || !!x.annule;
      return { uid: m.uid, sport: m.sport || 'tennis', home: m.home, away: m.away, tournoi: m.tournoi, circuit: m.circuit, debut: m.debut, commence,
        ...(commence && typeof (x.p_home ?? d.pct[m.uid]) === 'number' ? { p_home: x.p_home ?? d.pct[m.uid] } : {}),
        ...(x.gagnant ? { gagnant: x.gagnant, algo: x.algo, score: x.score || null, provisoire: !!x.provisoire } : {}), ...(x.annule ? { annule: true, ...(x.nul ? { nul: true, score: x.score || null } : {}) } : {}),   // 962 : foot, match nul
        ...(j && j.choix && j.choix[m.uid] ? { choix: j.choix[m.uid].c } : {}), ...(voit(m.uid, commence) && F[m.uid] ? { foule: F[m.uid] } : {}),
        ...(commence && IA[m.uid] ? { ia: IA[m.uid] } : {}) };
    });
    const recents = Object.entries(d.passes).filter(([u_]) => !d.matchs.some((m) => m.uid === u_))
      .filter(([, x]) => x.gagnant || x.annule).sort((a, b) => String(b[1].debut).localeCompare(String(a[1].debut))).slice(0, 15)
      .map(([u_, x]) => ({ uid: u_, sport: x.sport || 'tennis', home: x.home, away: x.away, tournoi: x.tournoi, jour: x.jour, gagnant: x.gagnant || null, algo: x.algo || null,
        p_home: x.p_home ?? null, annule: !!x.annule, ...(x.nul ? { nul: true, score: x.score || null } : {}), ...(j && j.choix && j.choix[u_] ? { choix: j.choix[u_].c } : {}), ...(F[u_] ? { foule: F[u_] } : {}) }));
    const c = await classement(env, maintenant, false, moisParis(maintenant), lireTermines);
    let H = null;
    try { H = await historiqueMois(env, maintenant, lireTermines); } catch (e) { H = null; }   // 601 : jamais bloquant
    let concours = null;                                                // 630 : concours des grands tournois
    const C = concoursVisible(maintenant);
    if (C) {
      try {
        const { etat, tableau } = await etatConcours(env, C, maintenant);
        concours = vueConcours(C, etat, tableau, c.concours || null, j, u && u.id, d.passes, maintenant);
        for (const m of matchs) if (dansConcours(C, { ...m, jour: d.jour })) m.concours = true;
      } catch (e) { concours = null; }
    }
    return rep({ ok: true, jour: d.jour, matchs, recents, classement: vuePublique(c), historique: vueHistorique(H, u && u.id), concours,
      moi: u ? { verifie: !!u.verifie, pseudo: (j && j.pseudo) || pseudoParDefaut(u.id), mois: noter((j && j.choix) || {}, d.passes, mois),
        code: u.verifie ? u.parrain_code || null : null, aujourdhui: noterJour((j && j.choix) || {}, d.matchs, d.passes),   // 621
        rivaux: j ? await rivauxDuJour(env, j, d.matchs, d.passes) : [],
        serie: serie((j && j.choix) || {}, d.passes), inscrit: !!(j && j.cree), badges: badges(j || {}, d.passes),   // 573
        rang: (c.joueurs.find((x) => x.id === u.id) || {}).rang || null,
        carte: carte(j || {}, d.passes, vueHistorique(H, u.id), mois, noter((j && j.choix) || {}, d.passes, mois), (c.joueurs.find((x) => x.id === u.id) || {}).rang || null),   // 871
        ligues: j && u.verifie ? await vueLigues(env, j, c, u.id) : [] } : null });   // 696
  }
  if (p === 'proj' && req.method === 'GET') {                             // 927 : « Bats la projection »
    const [u, doc] = await Promise.all([utilisateur(req, env), lireJsonCourt(env, CLE_PROJ)]);
    const j = u ? (await lireJson(env, cleJoueur(u.id))) || {} : null;
    const M = await lireJsonCourt(env, `arena/proj_mois/${moisParis(maintenant)}.json`);   // 931 : classement du mois
    return rep({ ok: true, ...vueProj(doc, (j && j.pj) || {}, maintenant), connecte: !!u, verifie: !!(u && u.verifie),
      mois: moisParis(maintenant), classement: classementProj(M, u && u.id) });
  }
  if (p === 'defi' && req.method === 'GET') {                             // 621 : qui me défie ? (pseudo seulement)
    const id = await idDuCode(env, url.searchParams.get('code'));
    if (!id) return rep({ ok: false, erreur: 'code' }, 404);
    const r = await lireJson(env, cleJoueur(id));
    return rep({ ok: true, pseudo: (r && r.pseudo) || pseudoParDefaut(id) });
  }
  if (p === 'ligue' && req.method === 'GET') {                           // 696 : l'invitation (nom, nombre de membres, créateur)
    const code = String(url.searchParams.get('code') || '').toUpperCase();
    const L = CODE_LIGUE.test(code) ? await lireJson(env, cleLigue(code)) : null;
    if (!L) return rep({ ok: false, erreur: 'ligue' }, 404);
    const par = (L.membres && L.membres[L.par]) || {};
    return rep({ ok: true, code, nom: L.nom, membres: Object.keys(L.membres || {}).length, par: par.p || null, pleine: Object.keys(L.membres || {}).length >= MEMBRES_MAX });
  }
  if (p === 'concours_noms' && req.method === 'GET') {                   // 630 : les 128 de chaque tableau (sans aucun %)
    const C = concoursVisible(maintenant);
    if (!C) return rep({ ok: false, erreur: 'concours' }, 404);
    const { tableau } = await etatConcours(env, C, maintenant);
    return rep({ ok: true, cle: C.cle, noms: Object.fromEntries(Object.entries(tableau).map(([k, x]) => [k, x.noms])) });
  }
  if (req.method !== 'POST') return rep({ ok: false, erreur: 'methode' }, 405);
  if (!memeOrigine(req)) return rep({ ok: false, erreur: 'origine' }, 403);
  const b = await corps(req);
  if (!b) return rep({ ok: false, erreur: 'requete' }, 400);
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  if (!u.verifie) return rep({ ok: false, erreur: 'non_verifie' }, 403);
  const avant = await lireJson(env, cleJoueur(u.id)), nouveau = !avant;
  const j = avant || { cree: new Date(maintenant).toISOString(), choix: {} };
  if (p === 'defi') {                                                    // 621 : relever le défi d'un ami
    const id = await idDuCode(env, b.code);
    if (!id) return rep({ ok: false, erreur: 'code' }, 404);
    if (id === u.id) return rep({ ok: false, erreur: 'soi' }, 400);
    const jour = jourParis(maintenant);
    const garde = (x, autre) => { x.rivaux = Object.fromEntries(Object.entries({ ...(x.rivaux || {}), [autre]: jour })
      .sort((a, c) => String(c[1]).localeCompare(String(a[1]))).slice(0, RIVAUX_MAX)); };
    garde(j, id);
    if (!j.pseudo) j.pseudo = pseudoParDefaut(u.id);
    await ecrireJson(env, cleJoueur(u.id), j);
    const r = await lireJson(env, cleJoueur(id));
    if (r) { garde(r, u.id); await ecrireJson(env, cleJoueur(id), r); }
    if (nouveau) await inscrit(env, u, j.pseudo);
    try { await telegramSite(env, `⚔️ Game Set Algo · défi relevé : ${j.pseudo} contre ${(r && r.pseudo) || pseudoParDefaut(id)}`); } catch (e) { /* le jeu continue */ }
    return rep({ ok: true, rival: (r && r.pseudo) || pseudoParDefaut(id) });
  }
  if (p === 'proj') {                                                    // 927 : plus ou moins que la projection
    const doc = await lireJson(env, CLE_PROJ);
    const q = ((doc && doc.questions) || []).find((x) => x.id === String(b.id || ''));
    if (!q || q.annule || typeof q.reel === 'number' || typeof q.v !== 'number') return rep({ ok: false, erreur: 'question' }, 404);
    if (!(tUtc(q) > maintenant)) return rep({ ok: false, erreur: 'commence' }, 409);
    if (b.c !== 'plus' && b.c !== 'moins') return rep({ ok: false, erreur: 'choix' }, 400);
    const limite = jourParis(maintenant - 60 * 86400e3);
    j.pj = Object.fromEntries(Object.entries(j.pj || {}).filter(([, x]) => String(x.jour || '') >= limite));
    j.pj[q.id] = { c: b.c, v: q.v, jour: q.jour, t: new Date(maintenant).toISOString() };
    if (!j.pseudo) j.pseudo = pseudoParDefaut(u.id);
    await ecrireJson(env, cleJoueur(u.id), j);
    await majIndexProj(env, q.id, u.id, { c: b.c, v: q.v, p: j.pseudo });   // 931
    if (nouveau) await inscrit(env, u, j.pseudo);
    return rep({ ok: true, choix: b.c, v: q.v });
  }
  if (p === 'ligue_creer' || p === 'ligue_rejoindre' || p === 'ligue_quitter') {   // 696 : ligues privées
    j.ligues = (j.ligues || []).filter((x) => CODE_LIGUE.test(x));
    if (!j.pseudo) j.pseudo = pseudoParDefaut(u.id);
    const jour = jourParis(maintenant);
    let code = String(b.code || '').toUpperCase(), L = null;
    if (p === 'ligue_creer') {
      const nom = nomLigue(b.nom);
      if (!nom) return rep({ ok: false, erreur: 'nom_ligue' }, 400);
      if (j.ligues.length >= LIGUES_MAX) return rep({ ok: false, erreur: 'ligues_max' }, 409);
      code = null;
      for (let i = 0; i < 6 && !code; i++) { const k = nouveauCode(); if (!(await lireJson(env, cleLigue(k)))) code = k; }
      if (!code) return rep({ ok: false, erreur: 'defaut' }, 503);
      L = { nom, par: u.id, cree: new Date(maintenant).toISOString(), membres: { [u.id]: { p: j.pseudo, le: jour } } };
    } else {
      if (!CODE_LIGUE.test(code)) return rep({ ok: false, erreur: 'ligue' }, 404);
      L = await lireJson(env, cleLigue(code));
      if (!L || !L.membres) return rep({ ok: false, erreur: 'ligue' }, 404);
      if (p === 'ligue_rejoindre') {
        if (!L.membres[u.id]) {
          if (j.ligues.length >= LIGUES_MAX) return rep({ ok: false, erreur: 'ligues_max' }, 409);
          if (Object.keys(L.membres).length >= MEMBRES_MAX) return rep({ ok: false, erreur: 'ligue_pleine' }, 409);
        }
        L.membres[u.id] = { p: j.pseudo, le: (L.membres[u.id] || {}).le || jour };
      } else {
        delete L.membres[u.id];
        if (L.par === u.id) L.par = Object.entries(L.membres).sort((a, c) => String(a[1].le).localeCompare(String(c[1].le)))[0]?.[0] || null;   // la plus ancienne garde la ligue
      }
    }
    if (p === 'ligue_quitter') { j.ligues = j.ligues.filter((x) => x !== code); if (Object.keys(L.membres).length) await ecrireJson(env, cleLigue(code), L); else await env.COFFRE.delete(cleLigue(code)); }
    else { await ecrireJson(env, cleLigue(code), L); if (!j.ligues.includes(code)) j.ligues.push(code); }
    await ecrireJson(env, cleJoueur(u.id), j);
    if (nouveau) await inscrit(env, u, j.pseudo);
    if (p === 'ligue_creer') { try { await telegramSite(env, `🏟️ Game Set Algo · nouvelle ligue privée dans l'Arena (créée par ${j.pseudo})`); } catch (e) { /* le jeu continue */ } }
    return rep({ ok: true, code, nom: L.nom, membres: Object.keys(L.membres).length });
  }
  if (p === 'open_tableau') {                                            // 1001 : mon tableau (quarts, demies, finale, titre)
    const err = await enregistrerTableau(env, j, b, maintenant);
    if (err) return rep({ ok: false, erreur: err }, err === 'ferme' ? 409 : err === 'concours' ? 404 : 400);
    if (!j.pseudo) j.pseudo = pseudoParDefaut(u.id);
    j.plus = abonne(u);
    await ecrireJson(env, cleJoueur(u.id), j);
    if (nouveau) await inscrit(env, u, j.pseudo);
    return rep({ ok: true, circuit: b.circuit, pseudo: j.pseudo, nouveau });
  }
  if (p === 'open_prefs') {                                              // 1001 : réveil de l'Open (e-mail, notification), alertes la nuit
    const err = await enregistrerPrefs(env, u, b);
    if (err) return rep({ ok: false, erreur: err }, 409);
    return rep({ ok: true, prefs: { reveil_mail: !!u.reveil_mail, reveil_notif: !u.reveil_non, nuit: !!u.notifs_nuit } });
  }
  if (p === 'champion') {                                                // 630 : le champion désigné avant le tableau final
    const C = concoursVisible(maintenant);
    if (!C) return rep({ ok: false, erreur: 'concours' }, 404);
    const { tableau } = await etatConcours(env, C, maintenant);
    const err = choisirChampion(j, C, tableau, String(b.circuit || ''), b.nom == null ? null : String(b.nom), maintenant);
    if (err) return rep({ ok: false, erreur: err }, err === 'ferme' ? 409 : 400);
    if (!j.pseudo) j.pseudo = pseudoParDefaut(u.id);
    j.plus = abonne(u);
    await ecrireJson(env, cleJoueur(u.id), j);
    if (nouveau) await inscrit(env, u, j.pseudo);
    return rep({ ok: true, circuit: b.circuit, nom: ((j.concours[C.cle] || {})[b.circuit] || {}).n || null, nouveau });
  }
  if (p === 'pseudo') {
    const ps = String(b.pseudo || '').trim().replace(/\s+/g, ' ');
    if (!PSEUDO.test(ps) || /gamesetalgo|game set algo|admin|algo$/i.test(ps)) return rep({ ok: false, erreur: 'pseudo' }, 400);
    j.pseudo = ps;
    await ecrireJson(env, cleJoueur(u.id), j);
    for (const code of j.ligues || []) {                                   // 696 : le pseudo suit dans ses ligues
      try { const L = await lireJson(env, cleLigue(code)); if (L && L.membres && L.membres[u.id]) { L.membres[u.id].p = ps; await ecrireJson(env, cleLigue(code), L); } } catch (e) { /* rien */ }
    }
    if (nouveau) await inscrit(env, u, ps);
    return rep({ ok: true, pseudo: ps, nouveau });
  }
  if (p === 'choix') {
    const d = await lireDefi(env);
    const m = d.matchs.find((x) => x.uid === b.uid);
    if (!m) return rep({ ok: false, erreur: 'match' }, 400);
    if (!['home', 'away', null].includes(b.c ?? null)) return rep({ ok: false, erreur: 'choix' }, 400);
    const px = d.passes[m.uid] || {};
    if (!(tUtc(m) > maintenant) || (d.demarres || []).includes(m.uid) || px.gagnant || px.annule)
      return rep({ ok: false, erreur: 'commence' }, 409);                                     // verrouillé au début du match
    j.choix = j.choix || {};
    const ancien = j.choix[m.uid] || null, plus = abonne(u);
    if (b.c) j.choix[m.uid] = { c: b.c, le: new Date(maintenant).toISOString(), jour: d.jour, p: plus };
    else delete j.choix[m.uid];
    const limite = jourParis(maintenant - GARDE_J * 86400e3);
    for (const [k, x] of Object.entries(j.choix)) if (String(x.jour || '') < limite) delete j.choix[k];
    j.plus = abonne(u);
    if (!j.pseudo) j.pseudo = pseudoParDefaut(u.id);
    await ecrireJson(env, cleJoueur(u.id), j);
    let f = null;
    if (!ancien || ancien.c !== (b.c || null)) { try { f = await majFoule(env, m, d.jour, ancien, b.c || null, plus, maintenant); } catch (e) { f = null; } }
    else f = await lireJson(env, cleFoule(m.uid));
    if (nouveau) await inscrit(env, u, j.pseudo);
    return rep({ ok: true, uid: m.uid, c: b.c || null, nouveau, ...(b.c && vueFoule(f) ? { foule: vueFoule(f) } : {}) });
  }
  return rep({ ok: false, erreur: 'inconnu' }, 404);
}

// --------------------------------------------------------------------------------------------- le 1er du mois
// Le gagnant du mois écoulé (meilleur joueur qui a battu l'algo, au moins SEUIL choix jugés) part en alerte à Lucas,
// une seule fois ; il donne le lot à la main (« Donner un accès » : 1 semaine, ou +1 semaine pour un abonné).
export async function gagnantDuMois(env, maintenant = Date.now()) {
  if (!env.COFFRE || Number(jourParis(maintenant).slice(8, 10)) > 3) return null;   // du 1er au 3 du mois seulement
  const mois = moisParis(new Date(new Date(maintenant).toISOString().slice(0, 8) + '01T12:00:00Z').getTime() - 86400e3);
  const k = `arena/gagnants/${mois}.json`;
  if (await lireJson(env, k)) return null;
  try { const { passes } = await lireDefi(env, null, maintenant); await majHumains(env, passes, mois, maintenant); } catch (e) { /* l'archive du matin reste */ }   // 689
  const c = await classement(env, maintenant, true, mois);
  try { const H = await lireJson(env, cleHumains(mois)); if (H) await telegramSite(env, texteHumainsMois(H, c, env.SITE_URL)); } catch (e) { /* rien */ }   // 689 : le post du mois
  const g = c.gagnant, u = g ? await lire(env, g.id) : null;
  await ecrireJson(env, k, { mois, le: new Date(maintenant).toISOString(), gagnant: g, ...archiveMois(c) });   // 601 : tout le classement
  await alerteAdmin(env, g
    ? `🏟️ Arena · ${mois} : ${g.pseudo} a battu l'algo (${c.joueurs.find((x) => x.id === g.id).bons}/${c.joueurs.find((x) => x.id === g.id).n} contre ${c.joueurs.find((x) => x.id === g.id).algo} pour l'algo). Lot à donner : ${g.plus ? '+1 semaine sur son accès Plus' : '1 semaine d’accès Plus'} (Donner un accès)`
    : `🏟️ Arena · ${mois} : personne n'a battu l'algo (${c.joueurs.length} joueur(s) classé(s), algo ${c.algo.bons}/${c.algo.n}).`, u ? u.email : undefined);
  return c;
}

// --------------------------------------------------------------------------------------------- 601 : les mois passés
// 01/12/2026 (Lucas : « l'historique de chaque mois, par exemple novembre 7/8 »). Le classement de chaque mois écoulé est
// archivé avec le gagnant (arena/gagnants/AAAA-MM.json) : l'algo, le podium, et le score de chaque joueur (privé : chacun
// ne reçoit que le sien). Une archive d'avant 601 est complétée une fois, tant que ses matchs sont encore dans le défi.
export const HISTO_MOIS = 12, HISTO_CACHE_MIN = 60;
export function archiveMois(c) {
  const scores = {};
  for (const x of [...(c.joueurs || []), ...(c.course || [])]) if (x.id) scores[x.id] = { n: x.n, bons: x.bons, algo: x.algo, rang: x.rang || null };
  return { algo: c.algo, joueurs: (c.joueurs || []).length, battent: c.battent || 0, en_course: c.en_course || 0, classement: vuePublique(c), scores };
}
export async function historiqueMois(env, maintenant = Date.now(), lireTermines = null) {
  const h = await lireJson(env, 'arena/historique.json'), courant = moisParis(maintenant);
  if (h && h.courant === courant && maintenant - Date.parse(h.le) < HISTO_CACHE_MIN * 60e3) return h;
  const cles = []; let cursor;
  do {
    const l = await env.COFFRE.list({ prefix: 'arena/gagnants/', cursor });
    for (const o of l.objects || []) cles.push(o.key);
    cursor = l.truncated ? l.cursor : undefined;
  } while (cursor);
  const mois = [];
  for (const k of cles.filter((x) => /\/\d{4}-\d\d\.json$/.test(x)).sort().reverse()) {
    let a = await lireJson(env, k);
    if (!a || !a.mois || a.mois >= courant) continue;
    if (!a.classement) {
      try {
        const c = await classement(env, maintenant, true, a.mois, lireTermines);
        if (c.algo && c.algo.n) { a = { ...a, ...archiveMois(c), gagnant: a.gagnant || null }; await ecrireJson(env, k, a); }
      } catch (e) { /* on montrera l'archive telle quelle */ }
    }
    mois.push(a);
    if (mois.length >= HISTO_MOIS) break;
  }
  const r = { le: new Date(maintenant).toISOString(), courant, mois };
  await ecrireJson(env, 'arena/historique.json', r);
  return r;
}
// 11/12/2026 (paquet 871, Lucas : « On fait déjà ça mais oui améliore le système », après l'étude de Tennis Temple) —
// LA CARTE DU JOUEUR, calculée sur ce que le site garde déjà (aucune écriture de plus) : sur 12 mois (les mois archivés
// + le mois en cours) le nombre de bons choix, le % et le NIVEAU (1 + un niveau tous les NIVEAU_PAS bons choix, sur 12
// mois glissants : il peut redescendre si l'on ne joue plus) ; le rang de chaque mois ; toi contre l'algo sur les mêmes
// matchs ; et TES JOUEURS (ceux que tu choisis le plus, sur les DEFI_JOURS derniers jours) avec ta réussite sur eux.
// Seulement pour le joueur connecté ; jamais les choix des autres.
export const NIVEAU_PAS = 10, CARTE_JOUEURS = 8;
export function carte(j, passes, hist, mois, moisScore, rangMois) {
  const H = (hist || []).filter((h) => h.moi && h.moi.n).map((h) => ({ mois: h.mois, n: h.moi.n, bons: h.moi.bons, algo: h.moi.algo, rang: h.moi.rang || null }));
  const cur = moisScore && moisScore.n ? [{ mois, n: moisScore.n, bons: moisScore.bons, algo: moisScore.algo, rang: rangMois || null }] : [];
  const M = [...cur, ...H].slice(0, 13);
  const n = M.reduce((t, x) => t + x.n, 0), bons = M.reduce((t, x) => t + x.bons, 0), algo = M.reduce((t, x) => t + (x.algo || 0), 0);
  const P = {};
  for (const [u, c] of Object.entries((j && j.choix) || {})) {
    const x = passes && passes[u];
    if (!x || x.annule || !x.gagnant || !c || !c.c) continue;
    const nom = c.c === 'home' ? x.home : x.away;
    if (!nom) continue;
    const q = P[nom] = P[nom] || { nom, n: 0, bons: 0 };
    q.n++; q.bons += Number(c.c === x.gagnant);
  }
  const joueurs = Object.values(P).sort((a, b) => b.n - a.n || b.bons - a.bons || a.nom.localeCompare(b.nom)).slice(0, CARTE_JOUEURS);
  return { n, bons, algo, niveau: 1 + Math.floor(bons / NIVEAU_PAS), vers: bons % NIVEAU_PAS, pas: NIVEAU_PAS,
    mois: M.map(({ mois: m, n: nn, bons: b, rang }) => ({ mois: m, n: nn, bons: b, rang })), joueurs };
}

// ce que reçoit la page : le podium public, et le score du seul joueur connecté
export function vueHistorique(H, id) {
  return (H && H.mois || []).map((a) => ({ mois: a.mois, algo: a.algo || { n: 0, bons: 0, pct: null }, joueurs: a.joueurs || 0, battent: a.battent || 0,
    gagnant: a.gagnant ? a.gagnant.pseudo : null,
    podium: ((a.classement || {}).joueurs || []).slice(0, 3).map(({ rang, pseudo, bons, n, bat }) => ({ rang, pseudo, bons, n, bat: !!bat })),
    ...(id && a.scores && a.scores[id] ? { moi: a.scores[id] } : {}) }));
}

// --------------------------------------------------------------------------------------------- 558 : chaque matin
// 1. ARCHIVE : chaque match jugé officiellement reçoit, dans son fichier de foule, le vainqueur et le choix de l'algo.
// 2. BILAN de la veille dans le canal Telegram du site : la majorité des joueurs et l'algo, match par match, avec les
//    matchs où l'algo ET les joueurs avaient raison (de quoi publier). Rien si personne n'a joué.
// 3. Le gagnant du mois (du 1er au 3).
export function majorite(f) {
  if (!f || f.h === f.a) return null;
  return f.h > f.a ? 'home' : 'away';
}
export async function archiverFoule(env, passes) {
  let n = 0;
  for (const [uid, x] of Object.entries(passes || {})) {
    if (!(x.gagnant || x.annule) || x.provisoire) continue;
    const k = cleFoule(uid), f = await lireJson(env, k);
    if (!f || f.juge_le) continue;
    Object.assign(f, x.annule ? { annule: true } : { gagnant: x.gagnant, algo: x.algo, p_home: x.p_home ?? null, score: x.score || null }, { juge_le: new Date().toISOString() });
    await ecrireJson(env, k, f);
    n++;
  }
  return n;
}
export function texteBilanArena(jour, lignes) {
  const L = lignes.filter((x) => x.f && (x.f.h + x.f.a) > 0 && x.gagnant);
  if (!L.length) return null;
  const nom = (x, c) => (c === 'home' ? x.home : x.away);
  let fj = 0, al = 0;
  const det = L.map((x) => {
    const maj = majorite(x.f), n = x.f.h + x.f.a, part = maj ? Math.round(100 * (maj === 'home' ? x.f.h : x.f.a) / n) : 50;
    const okF = maj === x.gagnant, okA = x.algo === x.gagnant;
    fj += Number(okF); al += Number(okA);
    return `${okF ? '✅' : '❌'}${okA ? '✅' : '❌'} ${x.home} – ${x.away} : joueurs ${maj ? part + ' % ' + nom(x, maj) : '50/50'} (${n} vote${n > 1 ? 's' : ''}), algo ${nom(x, x.algo)}${typeof x.p_home === 'number' ? ' (' + Math.round(100 * (x.algo === 'home' ? x.p_home : 1 - x.p_home)) + ' %)' : ''} → ${nom(x, x.gagnant)} gagne`;
  });
  const deux = L.filter((x) => majorite(x.f) === x.gagnant && x.algo === x.gagnant).map((x) => `${x.home} – ${x.away}`);
  return [`🏟️ Arena · ${jour.split('-').reverse().slice(0, 2).join('/')} : ${L.length} match${L.length > 1 ? 's' : ''} jugé${L.length > 1 ? 's' : ''}`,
    `Majorité des joueurs : ${fj}/${L.length} · algo : ${al}/${L.length}`, '(1er signe : les joueurs, 2e : l’algo)', ...det,
    ...(deux.length ? [`🎯 L'algo et les joueurs avaient raison : ${deux.join(' · ')}`] : [])].join('\n');
}
// 04/12/2026 (paquet 689, Lucas : « un classement mensuel Humains contre l'algo, même si pour le moment personne ne défie
// l'algo ») — sur les matchs du défi du mois : la MAJORITÉ des joueurs contre l'algo (mêmes matchs ; un 50/50 n'est pas
// compté), les votes, et combien de joueurs ont fait mieux que l'algo sur leurs propres matchs. Calculé chaque matin
// (arena/humains/<mois>.json, quelques lectures de foule), affiché dans l'Arena, et le 1er du mois un post tout prêt part
// dans le canal du site. Aucune cote, aucune mise : un jeu gratuit.
export function humainsContreAlgo(lignes) {
  let matchs = 0, votes = 0, foule = 0, algo = 0, egalites = 0;
  for (const x of lignes || []) {
    const f = x && x.f;
    if (!f || !x.gagnant || x.annule || (f.h + f.a) <= 0) continue;
    const maj = majorite(f);
    if (!maj) { egalites++; continue; }
    matchs++; votes += f.h + f.a; foule += Number(maj === x.gagnant); algo += Number(x.algo === x.gagnant);
  }
  return { matchs, votes, foule, algo, egalites };
}
export const cleHumains = (mois) => `arena/humains/${mois}.json`;
export async function majHumains(env, passes, mois, maintenant = Date.now()) {
  const lignes = [];
  for (const [uid, x] of Object.entries(passes || {})) {
    if (String(x.jour).slice(0, 7) !== mois || !x.gagnant || x.annule) continue;
    lignes.push({ ...x, f: await lireJson(env, cleFoule(uid)) });
  }
  const r = { mois, le: new Date(maintenant).toISOString(), defi: lignes.length, ...humainsContreAlgo(lignes) };
  await ecrireJson(env, cleHumains(mois), r);
  return r;
}
const NOMS_MOIS = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'];
export function texteHumainsMois(H, c, site = 'https://gamesetalgo.com') {
  const m = NOMS_MOIS[Number(String(H.mois).slice(5, 7)) - 1] || H.mois, url = `${String(site).replace(/\/+$/, '')}/arena?source=x`;
  const joueurs = (c && c.en_course) || 0, battent = (c && c.battent_tous) || 0, A = (c && c.algo) || { bons: 0, n: 0 };
  if (!H.matchs) return [`🏟️ Humains contre l'algo · ${m}`, A.n ? `L'algo : ${A.bons}/${A.n} sur les matchs du défi.` : '',
    "Personne ne l'a encore défié. 5 matchs par jour, gratuit : à toi de jouer 👇", ...iaLignes(c), url, '#GameSetAlgo #Tennis'].filter(Boolean).join('\n');
  return [`🏟️ Humains contre l'algo · ${m}`, `La majorité des joueurs : ${H.foule}/${H.matchs} · l'algo : ${H.algo}/${H.matchs} (mêmes matchs)`,
    `${joueurs} joueur${joueurs > 1 ? 's' : ''} · ${battent} ${battent > 1 ? 'ont' : 'a'} fait mieux que l'algo sur ses matchs`,
    H.foule > H.algo ? "Les humains devant ce mois-ci. Le mois prochain, l'algo veut sa revanche 👇" : H.foule < H.algo ? "L'algo devant ce mois-ci. Qui le battra le mois prochain ? 👇" : 'Égalité parfaite ce mois-ci 👇',
    ...iaLignes(c), url, '#GameSetAlgo #Tennis'].join('\n');
}
// 690 : le score des IA du mois (classées ou en course), dans le post
function iaLignes(c) {
  const I = [...((c && c.joueurs) || []), ...((c && c.course) || [])].filter((x) => x.ia && x.n);
  return I.length ? [I.map((x) => `${x.pseudo} ${x.bons}/${x.n}`).join(' · ')] : [];
}
export async function quotidienArena(env, maintenant = Date.now(), lireTermines = null) {
  if (!env.COFFRE) return null;
  const d = await lireDefi(env);
  try { await archiverFoule(env, d.passes); } catch (e) { /* demain */ }
  try {
    const hier = jourParis(maintenant - 86400e3), cle = `arena/bilans/${hier}.json`;
    if (!(await lireJson(env, cle))) {
      const lignes = [];
      for (const [uid, x] of Object.entries(d.passes)) if (x.jour === hier && x.gagnant) lignes.push({ ...x, uid, f: await lireJson(env, cleFoule(uid)) });
      lignes.sort((a, b) => String(a.debut).localeCompare(String(b.debut)));
      const t = texteBilanArena(hier, lignes);
      if (t && await telegramSite(env, t)) await ecrireJson(env, cle, { jour: hier, le: new Date(maintenant).toISOString() });
    }
  } catch (e) { /* demain */ }
  try { await majHumains(env, d.passes, moisParis(maintenant - 86400e3), maintenant); } catch (e) { /* demain */ }   // 689
  try { await finConcours(env, maintenant); } catch (e) { /* demain */ }   // 630
  void lireTermines;
  return gagnantDuMois(env, maintenant);
}
// 630 : après la finale (dans les 3 jours) — classement du concours archivé et gagnant envoyé à Lucas, une seule fois
export async function finConcours(env, maintenant = Date.now()) {
  const C = concoursVisible(maintenant);
  if (!C || phaseConcours(C, maintenant) !== 'fini' || jourParis(maintenant) > jourParis(Date.parse(C.au + 'T12:00:00Z') + 3 * 86400e3)) return null;
  const k = cleConcours(C), etat = (await lireJson(env, k)) || { cle: C.cle };
  if (etat.fini) return null;
  await etatConcours(env, C, maintenant);                                // les champions, si la finale vient d'être jouée
  const c = await classement(env, maintenant, true, moisParis(maintenant));
  const cc = c.concours;
  if (!cc) return null;
  const e2 = (await lireJson(env, k)) || etat;
  const g = cc.gagnant, u = g ? await lire(env, g.id) : null;
  await ecrireJson(env, k, { ...e2, fini: new Date(maintenant).toISOString(), gagnant: g, classement: { algo: cc.algo, joueurs: cc.joueurs.slice(0, 50) } });
  await alerteAdmin(env, texteFinConcours(C, cc, e2), u ? u.email : undefined);
  return cc;
}
export async function exportFoule(env) {
  const out = []; let cursor;
  do {
    const l = await env.COFFRE.list({ prefix: 'arena/foule/', cursor });
    for (const o of l.objects || []) { const f = await lireJson(env, o.key); if (f) out.push(f); }
    cursor = l.truncated ? l.cursor : undefined;
  } while (cursor && out.length < 20000);
  return out.sort((a, b) => String(a.debut).localeCompare(String(b.debut)));
}
