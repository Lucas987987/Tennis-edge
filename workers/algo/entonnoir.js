// 1108 (21/12/2026, Lucas : « savoir ce qui fait vendre : visites par source → comptes créés → achats → abonnements Plus
// → renouvellements / résiliations ») — ENTONNOIR DES VENTES PAR SOURCE, privé (/compte/admin/ventes).
//
// RÈGLES (vie privée, écrites avant le code) :
// 1. VISITES = COMPTEURS AGRÉGÉS PAR JOUR, rien d'autre. Le worker compte une ouverture de PAGE (navigation du navigateur,
//    réponse HTML 2xx) sur gamesetalgo.com : +1 pour la page clé, et si l'on arrive d'ailleurs (pas d'un lien interne)
//    +1 « visite » pour la source et pour la page d'entrée. AUCUNE adresse IP, aucun navigateur, aucune empreinte, aucun
//    identifiant, aucune adresse d'origine n'est gardé : la source est déduite du lien marqué (?source=x, sinon utm_source)
//    ou, à défaut, du nom de domaine d'origine ramené à une famille (google, moteurs, x, telegram…) — le domaine lui-même
//    n'est pas stocké. Robots écartés : navigateur déclaré robot ou vide, réseau d'hébergeur (ventes.ROBOT, hebergeur),
//    préchargements, fichiers (seules les réponses HTML comptent). Les robots écartés font un seul total par jour.
//    Ce compteur S'AJOUTE à ceux de 386/479/536 (visiteurs uniques du jour, signe humain) sans les remplacer.
// 2. ATTRIBUTION D'UN COMPTE OU D'UN PAIEMENT : seulement le lien marqué. Arrivé par ?source=x[&p=<id court>], le
//    navigateur reçoit le cookie gsa_source (« x » ou « x.<id> », 30 jours au plus, HttpOnly, Secure, SameSite=Lax,
//    Path=/compte : il n'est renvoyé qu'aux adresses du compte — inscription, connexion Google, paiement — jamais aux
//    pages ni à un tiers). Il ne contient ni identifiant ni date. Navigateur qui demande de ne pas être suivi (Sec-GPC: 1
//    ou DNT: 1) : pas de cookie (les compteurs agrégés restent). Sans cookie : la provenance de 848 (stockage local, 30
//    jours au plus depuis 1108), sinon « inconnue ». À la création du compte, la source (famille + id court du post) est
//    gardée sur le compte (u.source) ; au paiement, elle part dans les metadata Stripe « source » et « post » (cookie
//    d'abord, sinon celle du compte).
// 3. VENTES : compteurs agrégés par jour, par source : comptes, achats de l'étude (1100), abonnements Plus par formule ×
//    source × type (unique / auto, 1107 ; un virement compte comme « unique »), renouvellements, échecs de prélèvement,
//    résiliations (demandées) et arrêts (par Stripe), montant encaissé en centimes. Les paiements Stripe en mode test ne
//    comptent pas (un total « tests » à part). Jamais d'e-mail, jamais d'identifiant de compte dans ces compteurs.
// 4. ADMINISTRATION : /compte/admin (carte « 📈 Ventes et sources ») et /compte/admin/ventes (7 j, 30 j, depuis le
//    début ; entonnoir par source, pages clés, posts X, revenu par source, générateur de liens). Protégées comme tout
//    /compte/admin (jamais sur gamesetalgo.com, clé privée). Aucune donnée nominative, aucun export.
// 5. RÉSUMÉ HEBDOMADAIRE : le lundi de 8 h à 12 h (Paris), cron horaire, une seule fois par semaine (marqueur
//    stats/entonnoir/hebdo/<lundi>.json) dans le canal Telegram privé du site. Les jours de plus de 25 mois sont effacés.
import { rep, telegramSite } from './comptes.js';
import { ROBOT, hebergeur } from './ventes.js';

// ── réglages (un seul endroit) ─────────────────────────────────────────────────────────────────────────────────────
export const MEMO_JOURS = 30;                                         // durée du cookie de provenance
export const COOKIE_SOURCE = 'gsa_source';
export const PREFIXE_JOURS = 'stats/entonnoir/jours/', PREFIXE_VENTES = 'stats/entonnoir/ventes/', PREFIXE_HEBDO = 'stats/entonnoir/hebdo/';
export const GARDE_JOURS = 760;                                       // ≈ 25 mois, puis effacé
export const POSTS_MAX_JOUR = 300;                                    // au-delà : « _autres » (pas de clés sans fin)
export const HEBDO_HEURES_PARIS = [8, 9, 10, 11];                     // le lundi matin
export const ID_POST = /^[a-z0-9-]{1,16}$/;
// familles de sources (ordre d'affichage) et libellés
export const SOURCES = Object.freeze(['x', 'google', 'moteurs', 'direct', 'telegram', 'youtube', 'instagram', 'tiktok', 'facebook',
  'reddit', 'email', 'partage', 'appli', 'pages', 'autre', 'inconnue']);
export const LIB_SOURCES = Object.freeze({ x: 'X (Twitter)', google: 'Google', moteurs: 'Autres moteurs', direct: 'Direct', telegram: 'Telegram',
  youtube: 'YouTube', instagram: 'Instagram', tiktok: 'TikTok', facebook: 'Facebook', reddit: 'Reddit', email: 'E-mail', partage: 'Partages',
  appli: 'Appli installée', pages: 'Pages du site', autre: 'Autres', inconnue: 'Inconnue' });
// ?source= écrit à la main dans un lien : alias → famille ; inconnu → « autre » (personne ne peut créer de clés)
const ALIAS = { x: 'x', twitter: 'x', tw: 'x', google: 'google', gg: 'google', bing: 'moteurs', qwant: 'moteurs', duckduckgo: 'moteurs',
  telegram: 'telegram', tg: 'telegram', youtube: 'youtube', yt: 'youtube', instagram: 'instagram', ig: 'instagram', insta: 'instagram',
  tiktok: 'tiktok', facebook: 'facebook', fb: 'facebook', reddit: 'reddit', email: 'email', mail: 'email', newsletter: 'email', lettre: 'email',
  partage: 'partage', share: 'partage', parrain: 'partage', ligue: 'partage', appli: 'appli', app: 'appli', pwa: 'appli', direct: 'direct',
  pages: 'pages', bluesky: 'autre', threads: 'autre', linkedin: 'autre', discord: 'autre', whatsapp: 'autre' };
export const PAGES = Object.freeze(['accueil', 'foot', 'foot_radar', 'etude_kalshi', 'actu', 'basket', 'match', 'joueur', 'tournoi', 'bilan', 'arena', 'autres']);
export const LIB_PAGES = Object.freeze({ accueil: '/ (accueil)', foot: '/foot', foot_radar: '/foot/radar', etude_kalshi: '/etudes/kalshi',
  actu: '/actu/…', basket: '/basket', match: '/match/…', joueur: '/joueur/…', tournoi: '/tournoi/…', bilan: '/bilan/…', arena: '/arena', autres: 'autres pages' });
const TYPES_VENTE = ['compte', 'achat', 'abo', 'renouvellement', 'echec', 'resiliation', 'arret'];
const FORMULES_ABO = ['semaine', 'mois', 'trimestre', 'annee'];

const jourUtc = (t = Date.now()) => new Date(t).toISOString().slice(0, 10);
const cents = (x) => Math.max(0, Math.round((Number(x) || 0) * 100));

// ── sources ────────────────────────────────────────────────────────────────────────────────────────────────────────
export function normaliserSource(s) {
  const k = String(s || '').toLowerCase().replace(/[^a-z0-9_-]/g, '').slice(0, 24);
  if (!k) return null;
  return ALIAS[k] || (SOURCES.includes(k) ? k : 'autre');
}
// famille d'un nom de domaine d'origine (jamais stocké : seule la famille sert)
export function familleReferer(ref, hote) {
  let H = '';
  try { H = new URL(String(ref)).hostname.toLowerCase().replace(/^www\./, ''); } catch (e) { return 'direct'; }
  if (!H) return 'direct';
  if (H === String(hote || '').replace(/^www\./, '') || H === 'gamesetalgo.com') return 'interne';
  if (/(^|\.)google\.[a-z.]+$|^com\.google\.android\.googlequicksearchbox$/.test(H)) return 'google';
  if (/(^|\.)bing\.com$|duckduckgo\.com$|qwant\.com$|ecosia\.org$|(^|\.)yahoo\.[a-z.]+$|search\.brave\.com$|(^|\.)yandex\.[a-z]+$/.test(H)) return 'moteurs';
  if (/^(x\.com|t\.co|twitter\.com|mobile\.twitter\.com|mobile\.x\.com)$/.test(H)) return 'x';
  if (/(^|\.)t\.me$|(^|\.)telegram\.(org|me)$/.test(H)) return 'telegram';
  if (/(^|\.)youtube\.com$|^youtu\.be$|^com\.google\.android\.youtube$/.test(H)) return 'youtube';
  if (/(^|\.)instagram\.com$/.test(H)) return 'instagram';
  if (/(^|\.)tiktok\.com$/.test(H)) return 'tiktok';
  if (/(^|\.)facebook\.com$|^fb\.com$|(^|\.)messenger\.com$/.test(H)) return 'facebook';
  if (/(^|\.)reddit\.com$/.test(H)) return 'reddit';
  if (/mail\.|outlook\.|(^|\.)gmail\.com$/.test(H)) return 'email';
  return 'autre';
}
export function idPost(x) {
  const k = String(x || '').toLowerCase().trim();
  return ID_POST.test(k) ? k : null;
}
// page clé d'un chemin (le préfixe /en ne change rien)
export function pageCle(chemin) {
  const P = String(chemin || '/').replace(/^\/en(?=\/|$)/, '') || '/';
  if (P === '/' || P === '/index.html') return 'accueil';
  if (P === '/foot/radar' || P.startsWith('/foot/radar/')) return 'foot_radar';
  if (P === '/foot' || P === '/foot.html' || P.startsWith('/foot/')) return 'foot';
  if (P === '/etudes/kalshi' || P.startsWith('/etudes/kalshi/')) return 'etude_kalshi';
  if (P.startsWith('/actu/')) return 'actu';
  if (P === '/basket' || P === '/basket.html' || P.startsWith('/basket/') || P.startsWith('/nba')) return 'basket';
  if (P.startsWith('/match/')) return 'match';
  if (P.startsWith('/joueur/')) return 'joueur';
  if (P.startsWith('/tournoi/') || P.startsWith('/grand-chelem/')) return 'tournoi';
  if (P.startsWith('/bilan')) return 'bilan';
  if (P === '/arena' || P === '/arena.html') return 'arena';
  return 'autres';
}

// ── 1. navigation : à compter ? (aucune donnée gardée ici, seulement la décision) ─────────────────────────────────
const PRECHARGE = /prefetch|prerender|preview/i;
const RENDU_VIDEO = /[?&](video|carte|bilan|semaine|projections)=/;
export function navigation(req, url) {
  if (!req || req.method !== 'GET') return null;
  if (/\.(?!html$)[a-z0-9]{1,8}$/i.test(url.pathname)) return null;                   // un fichier, pas une page
  if (/^\/(compte|stripe|live|prive|lab|tableau|video|brouillon|stats|retour|vendor|connexion)(\/|$)/.test(url.pathname)) return null;
  const h = (k) => req.headers.get(k) || '';
  const dest = h('Sec-Fetch-Dest');
  if (dest && dest !== 'document') return null;                                       // image, script, iframe…
  if (!dest && !/text\/html/i.test(h('Accept'))) return null;
  if (PRECHARGE.test(h('Sec-Purpose')) || PRECHARGE.test(h('Purpose')) || PRECHARGE.test(h('X-Purpose')) || PRECHARGE.test(h('X-Moz'))) return null;
  if (RENDU_VIDEO.test(url.search)) return null;                                      // pages rendues pour les vidéos
  const ua = h('User-Agent');
  if (!ua || ROBOT.test(ua) || hebergeur(req)) return { robot: true };
  const page = pageCle(url.pathname);
  const explicite = normaliserSource(url.searchParams.get('source') || url.searchParams.get('utm_source'));
  const p = explicite ? idPost(url.searchParams.get('p') || url.searchParams.get('utm_content') || url.searchParams.get('utm_campaign')) : null;
  const ref = h('Referer');
  const interne = !explicite && (h('Sec-Fetch-Site') === 'same-origin' || (ref && familleReferer(ref, url.hostname) === 'interne'));
  const source = explicite || (ref ? familleReferer(ref, url.hostname) : 'direct');
  const refus = h('Sec-GPC') === '1' || h('DNT') === '1';
  return { page, interne, source: interne ? null : source, p, memo: explicite && !refus ? { s: explicite, p } : null };
}
export function cookieMemo(m) {
  return `${COOKIE_SOURCE}=${m.s}${m.p ? '.' + m.p : ''}; Path=/compte; Max-Age=${MEMO_JOURS * 86400}; HttpOnly; Secure; SameSite=Lax`;
}
export function lireMemo(req) {
  for (const x of ((req && req.headers.get('Cookie')) || '').split(';')) {
    const i = x.indexOf('=');
    if (i > 0 && x.slice(0, i).trim() === COOKIE_SOURCE) {
      const [s, p] = x.slice(i + 1).trim().split('.');
      const f = normaliserSource(s);
      return f ? { s: f, p: idPost(p) } : null;
    }
  }
  return null;
}
// mise à jour d'un objet du coffre, avec reprise si un autre passage a écrit entre-temps (etag)
async function majObjet(env, cle, init, f) {
  for (let essai = 0; essai < 5; essai++) {
    const o = await env.COFFRE.get(cle);
    let x = init();
    try { if (o) x = { ...x, ...JSON.parse(await o.text()) }; } catch (e) { /* repart de zéro */ }
    f(x);
    const r = await env.COFFRE.put(cle, JSON.stringify(x), o ? { onlyIf: { etagMatches: o.etag } } : {});
    if (r) return true;
  }
  return false;
}
const plus = (o, k, n = 1) => { o[k] = (o[k] || 0) + n; };
const clePost = (o, k) => (k in o || Object.keys(o).length < POSTS_MAX_JOUR ? k : '_autres');
export async function compterNavigation(env, n, maintenant = Date.now()) {
  if (!env || !env.COFFRE || !n) return false;
  const jour = jourUtc(maintenant);
  return majObjet(env, PREFIXE_JOURS + jour + '.json', () => ({ jour, v: {}, e: {}, pv: {}, posts: {}, robots: 0 }), (x) => {
    if (n.robot) { x.robots = (x.robots || 0) + 1; return; }
    plus(x.pv, n.page);
    if (n.interne || !n.source) return;
    plus(x.v, n.source); plus(x.e, n.page);
    if (n.p) plus(x.posts, clePost(x.posts, n.source + ':' + n.p));
  });
}
// appelée sur la réponse d'une page de gamesetalgo.com (worker.fetch) : compte si c'est une vraie page (HTML 2xx) et
// pose le cookie de provenance d'un lien marqué. La page elle-même n'est pas modifiée.
export async function finPage(req, url, env, ctx, r) {
  let n = null;
  try { n = navigation(req, url); } catch (e) { n = null; }
  if (!n || !r || r.status < 200 || r.status >= 300 || !/^text\/html/i.test(r.headers.get('Content-Type') || '')) return r;
  if (ctx && ctx.waitUntil) ctx.waitUntil(compterNavigation(env, n).catch(() => false));
  if (!n.memo) return r;
  const h = new Headers(r.headers);
  h.append('Set-Cookie', cookieMemo(n.memo));
  h.set('Cache-Control', 'private, no-store');                                        // une réponse avec cookie n'est jamais partagée
  return new Response(r.body, { status: r.status, statusText: r.statusText, headers: h });
}

// ── 2. attribution d'un compte ou d'un paiement ────────────────────────────────────────────────────────────────────
// provenance de 848 (« google:match », « x:accueil »…) → famille ; « pages » = premier passage depuis une page du site
export function sourceDOrigine(o) {
  const s = String(o || '').split(':')[0];
  return s ? { s: normaliserSource(s) || 'inconnue', p: null } : null;
}
export function sourceValide(x) {
  return x && typeof x === 'object' && SOURCES.includes(x.s) ? { s: x.s, p: idPost(x.p) } : null;
}
// création de compte : cookie du lien marqué, sinon provenance de 848, sinon inconnue
export function attributionCompte(req, origine) {
  return lireMemo(req) || sourceDOrigine(origine) || { s: 'inconnue', p: null };
}
// paiement : cookie du lien marqué (30 j), sinon la source du compte, sinon sa provenance 848
export function attributionPaiement(req, u) {
  return lireMemo(req) || sourceValide(u && u.source) || sourceDOrigine(u && u.origine) || { s: 'inconnue', p: null };
}
export function metaSource(src) {
  const s = sourceValide(src) || { s: 'inconnue', p: null };
  return s.p ? { source: s.s, post: s.p } : { source: s.s };
}
export function sourceDeMeta(m) {
  const s = normaliserSource(m && m.source);
  return s ? { s, p: idPost(m.post) } : null;
}

// ── 3. ventes : compteurs agrégés ──────────────────────────────────────────────────────────────────────────────────
// type : compte | achat | abo | renouvellement | echec | resiliation | arret ; o : { src, formule, mode, montant, test }
export async function noterVente(env, type, o = {}, maintenant = Date.now()) {
  if (!env || !env.COFFRE || !TYPES_VENTE.includes(type)) return false;
  const jour = jourUtc(maintenant), src = sourceValide(o.src) || { s: 'inconnue', p: null };
  return majObjet(env, PREFIXE_VENTES + jour + '.json', () => ({ jour, c: {}, abo: {}, eur: { total: 0, src: {}, type: {} }, posts: {}, tests: 0 }), (x) => {
    if (o.test) { x.tests = (x.tests || 0) + 1; return; }
    x.c[type] = x.c[type] || {};
    plus(x.c[type], src.s);
    if (type === 'abo') {
      const f = FORMULES_ABO.includes(o.formule) ? o.formule : 'autre', m = o.mode === 'auto' ? 'auto' : 'unique';
      plus(x.abo, `${f}|${m}|${src.s}`);
    }
    const c = ['achat', 'abo', 'renouvellement'].includes(type) ? cents(o.montant) : 0;
    if (c) {
      x.eur.total = (x.eur.total || 0) + c; plus(x.eur.src, src.s, c);
      plus(x.eur.type, type === 'abo' ? (o.mode === 'auto' ? 'auto' : 'unique') : type, c);
    }
    if (src.p) {
      const k = clePost(x.posts, src.s + ':' + src.p), P = x.posts[k] || (x.posts[k] = {});
      plus(P, type); if (c) plus(P, 'eur', c);
    }
  });
}
// jamais bloquant pour l'appelant
export const noter = (env, type, o) => noterVente(env, type, o).catch(() => false);

// ── 4. lecture (administration, résumé) ────────────────────────────────────────────────────────────────────────────
async function lireJours(env, prefixe, depuis, jusqua) {
  const out = []; let cursor;
  do {
    const l = await env.COFFRE.list({ prefix: prefixe, cursor });
    for (const o of l.objects || []) {
      const j = o.key.slice(prefixe.length, -5);
      if ((depuis && j < depuis) || (jusqua && j > jusqua)) continue;
      try { const b = await env.COFFRE.get(o.key); if (b) out.push(JSON.parse(await b.text())); } catch (e) { /* ignoré */ }
    }
    cursor = l.truncated ? l.cursor : undefined;
  } while (cursor);
  return out;
}
const vide = () => ({ visites: 0, comptes: 0, achats: 0, abos: 0, abos_unique: 0, abos_auto: 0, renouvellements: 0, echecs: 0, resiliations: 0, arrets: 0, eur: 0 });
const taux = (a, b) => (b > 0 ? Math.round((a / b) * 1000) / 10 : null);
// période : '7' | '30' | 'tout' ; ou { depuis, jusqua } (jours UTC inclus)
export async function statsVentes(env, periode = '7', maintenant = Date.now()) {
  let depuis = null, jusqua = jourUtc(maintenant);
  if (periode && typeof periode === 'object') { depuis = periode.depuis; jusqua = periode.jusqua || jusqua; }
  else if (periode !== 'tout') depuis = jourUtc(maintenant - ((Number(periode) === 30 ? 30 : 7) - 1) * 86400e3);
  const J = await lireJours(env, PREFIXE_JOURS, depuis, jusqua), V = await lireJours(env, PREFIXE_VENTES, depuis, jusqua);
  const src = {}, pages = {}, posts = {}, abos = {}, parJour = {}, tot = vide();
  let robots = 0, tests = 0;
  const S = (k) => src[k] || (src[k] = vide()), PO = (k) => posts[k] || (posts[k] = { visites: 0, comptes: 0, ventes: 0, eur: 0 });
  const D = (j) => parJour[j] || (parJour[j] = { jour: j, visites: 0, comptes: 0, ventes: 0, eur: 0 });
  for (const x of J) {
    robots += x.robots || 0;
    for (const [k, n] of Object.entries(x.v || {})) { S(k).visites += n; tot.visites += n; D(x.jour).visites += n; }
    for (const [k, n] of Object.entries(x.pv || {})) (pages[k] || (pages[k] = { vues: 0, entrees: 0 })).vues += n;
    for (const [k, n] of Object.entries(x.e || {})) (pages[k] || (pages[k] = { vues: 0, entrees: 0 })).entrees += n;
    for (const [k, n] of Object.entries(x.posts || {})) PO(k).visites += n;
  }
  const CH = { compte: 'comptes', achat: 'achats', abo: 'abos', renouvellement: 'renouvellements', echec: 'echecs', resiliation: 'resiliations', arret: 'arrets' };
  for (const x of V) {
    tests += x.tests || 0;
    for (const [t, par] of Object.entries(x.c || {})) {
      const ch = CH[t]; if (!ch) continue;
      for (const [k, n] of Object.entries(par)) {
        S(k)[ch] += n; tot[ch] += n;
        if (t === 'compte') D(x.jour).comptes += n;
        if (t === 'achat' || t === 'abo') D(x.jour).ventes += n;
      }
    }
    for (const [k, n] of Object.entries(x.abo || {})) {
      const [f, m, s] = k.split('|');
      abos[f + '|' + m] = (abos[f + '|' + m] || 0) + n;
      if (m === 'auto') { S(s).abos_auto += n; tot.abos_auto += n; } else { S(s).abos_unique += n; tot.abos_unique += n; }
    }
    for (const [k, c] of Object.entries((x.eur && x.eur.src) || {})) { S(k).eur += c; tot.eur += c; D(x.jour).eur += c; }
    for (const [k, P] of Object.entries(x.posts || {})) {
      const q = PO(k); q.comptes += P.compte || 0; q.ventes += (P.achat || 0) + (P.abo || 0); q.eur += P.eur || 0;
    }
  }
  const sources = Object.entries(src).map(([s, x]) => ({ source: s, libelle: LIB_SOURCES[s] || s, ...x, ventes: x.achats + x.abos,
    t_compte: taux(x.comptes, x.visites), t_vente: taux(x.achats + x.abos, x.visites), t_compte_vente: taux(x.achats + x.abos, x.comptes) }))
    .sort((a, b) => b.eur - a.eur || b.ventes - a.ventes || b.comptes - a.comptes || b.visites - a.visites || SOURCES.indexOf(a.source) - SOURCES.indexOf(b.source));
  const lp = Object.entries(posts).map(([k, x]) => { const [s, p] = k.split(':'); return { source: s, post: p || k, ...x }; })
    .sort((a, b) => b.eur - a.eur || b.ventes - a.ventes || b.comptes - a.comptes || b.visites - a.visites).slice(0, 50);
  return { ok: true, periode: depuis ? { depuis, jusqua } : { depuis: null, jusqua }, total: { ...tot, ventes: tot.achats + tot.abos,
    t_compte: taux(tot.comptes, tot.visites), t_vente: taux(tot.achats + tot.abos, tot.visites) }, sources,
    pages: PAGES.filter((k) => pages[k]).map((k) => ({ page: k, libelle: LIB_PAGES[k], ...pages[k] })),
    posts: lp, abonnements: Object.entries(abos).map(([k, n]) => { const [formule, mode] = k.split('|'); return { formule, mode, n }; }),
    jours: Object.values(parJour).sort((a, b) => (a.jour < b.jour ? -1 : 1)), robots_ecartes: robots, paiements_test: tests };
}

// ── 5. résumé hebdomadaire (Telegram privé du site) ────────────────────────────────────────────────────────────────
const eurTxt = (c) => (c / 100).toFixed(2).replace('.', ',') + ' €';
const jjmm = (j) => j.slice(8, 10) + '/' + j.slice(5, 7);
export function heureParis(t) {
  const p = new Intl.DateTimeFormat('fr-FR', { timeZone: 'Europe/Paris', weekday: 'short', hour: '2-digit', hourCycle: 'h23' }).formatToParts(new Date(t));
  return { jour: (p.find((x) => x.type === 'weekday') || {}).value || '', heure: Number((p.find((x) => x.type === 'hour') || {}).value) };
}
export function texteHebdo(st, depuis, jusqua) {
  const T = st.total, top = st.sources.filter((s) => s.visites > 0).sort((a, b) => b.visites - a.visites).slice(0, 4);
  const best = st.sources.find((s) => s.eur > 0 || s.ventes > 0) || st.sources.find((s) => s.comptes > 0) || null;
  const post = st.posts[0] || null;
  const L = [`📈 Game Set Algo · ventes et sources · semaine du ${jjmm(depuis)} au ${jjmm(jusqua)}`,
    `Visites : ${T.visites}${top.length ? ' (' + top.map((s) => `${s.libelle} ${s.visites}`).join(', ') + ')' : ''}`,
    `Comptes créés : ${T.comptes}${T.t_compte != null ? ` · ${String(T.t_compte).replace('.', ',')} % des visites` : ''}`,
    `Ventes : ${T.ventes} (étude ${T.achats}, Plus unique ${T.abos_unique}, Plus auto ${T.abos_auto}) · renouvellements ${T.renouvellements}`,
    `Revenu : ${eurTxt(T.eur)}`,
    `Échecs de prélèvement ${T.echecs} · résiliations ${T.resiliations} · arrêts ${T.arrets}`,
    best ? `🏆 Meilleure source : ${best.libelle} (${best.comptes} compte${best.comptes > 1 ? 's' : ''}, ${best.ventes} vente${best.ventes > 1 ? 's' : ''}, ${eurTxt(best.eur)})` : '🏆 Meilleure source : rien à signaler',
    post ? `🎯 Meilleur post : ${LIB_SOURCES[post.source] || post.source} « ${post.post} » (${post.visites} visites, ${post.comptes} comptes, ${post.ventes} ventes, ${eurTxt(post.eur)})` : '🎯 Meilleur post : aucun lien marqué ?source=x&p=… cette semaine',
    'Détail : /compte/admin/ventes'];
  return L.join('\n');
}
export async function resumeHebdoVentes(env, maintenant = Date.now()) {
  if (!env || !env.COFFRE) return 'sans_coffre';
  const P = heureParis(maintenant);
  if (!/^lun/i.test(P.jour) || !HEBDO_HEURES_PARIS.includes(P.heure)) return 'hors_heure';
  const lundi = jourUtc(maintenant), marque = PREFIXE_HEBDO + lundi + '.json';
  if (await env.COFFRE.get(marque)) return 'deja';
  const depuis = jourUtc(maintenant - 7 * 86400e3), jusqua = jourUtc(maintenant - 86400e3);   // lundi → dimanche précédents
  const st = await statsVentes(env, { depuis, jusqua }, maintenant);
  const ok = await telegramSite(env, texteHebdo(st, depuis, jusqua));
  if (!ok) return 'echec';                                                            // réessayé à l'heure suivante
  await env.COFFRE.put(marque, JSON.stringify({ le: new Date(maintenant).toISOString(), depuis, jusqua }));
  try { await purger(env, maintenant); } catch (e) { /* la semaine prochaine */ }
  return 'envoye';
}
async function purger(env, maintenant) {
  const limite = jourUtc(maintenant - GARDE_JOURS * 86400e3);
  for (const pre of [PREFIXE_JOURS, PREFIXE_VENTES, PREFIXE_HEBDO]) {
    const l = await env.COFFRE.list({ prefix: pre });
    for (const o of l.objects || []) if (o.key.slice(pre.length, -5) < limite) await env.COFFRE.delete(o.key);
  }
}

// ── 6. administration (/compte/admin/…, déjà protégé par worker.js : jamais sur gamesetalgo.com, clé privée) ───────
export async function adminEntonnoir(req, env, url) {
  const p = url.pathname;
  if (p === '/compte/admin/api/ventes_sources' && req.method === 'GET') {
    const per = url.searchParams.get('periode');
    return rep(await statsVentes(env, per === '30' || per === 'tout' ? per : '7'));
  }
  if (p === '/compte/admin/ventes' && req.method === 'GET') return new Response(pageVentes(), { headers: { 'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'private, no-store', 'X-Robots-Tag': 'noindex', 'X-Frame-Options': 'DENY', 'Referrer-Policy': 'no-referrer',
    'Content-Security-Policy': "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'" } });
  return null;
}
// carte de /compte/admin (HTML + script, insérés par comptes.pageAdmin)
export const CARTE_ADMIN = `<div class="c" id="vsrc"><b>📈 Ventes et sources</b><br><small>1108 : 7 derniers jours — visites (comptées par jour, sans identifiant) → comptes → ventes, par source du lien. Aucune adresse.</small><div id="vsl"><small>…</small></div><a href="/compte/admin/ventes" style="color:#2ee6ff">Ouvrir le tableau détaillé et le générateur de liens</a></div>`;
export const SCRIPT_CARTE = `function ventesSrc(){fetch('/compte/admin/api/ventes_sources?periode=7',{cache:'no-store'}).then(r=>r.json()).then(o=>{const T=o.total||{},e=s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;'),eu=c=>(c/100).toFixed(2).replace('.',',')+' €',b=(o.sources||[]).find(s=>s.ventes>0||s.eur>0)||(o.sources||[]).find(s=>s.comptes>0);
$('vsl').innerHTML='<p style="margin:6px 0">'+T.visites+' visites → '+T.comptes+' comptes → '+T.ventes+' ventes · <b>'+eu(T.eur||0)+'</b></p><small>Meilleure source : '+(b?e(b.libelle)+' ('+b.ventes+' vente(s), '+eu(b.eur)+')':'—')+(o.posts&&o.posts[0]?' · meilleur post : '+e(o.posts[0].post):'')+'</small>';}).catch(()=>{$('vsl').innerHTML='<small>Lecture impossible.</small>';});}ventesSrc();`;

export function pageVentes() {
  const srcOpts = ['x', 'telegram', 'youtube', 'instagram', 'tiktok', 'facebook', 'reddit', 'email', 'partage'].map((s) => `<option value="${s}">${LIB_SOURCES[s]}</option>`).join('');
  return `<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Ventes et sources · Game Set Algo</title><style>
body{font:15px system-ui,sans-serif;background:#0e0a24;color:#f4f1ff;margin:0;padding:14px;max-width:760px;margin:auto}
.c{background:#1b1342;border-radius:12px;padding:12px;margin:10px 0}h1{font-size:20px;margin:6px 0}h2{font-size:16px;margin:4px 0 8px}
small,.m{color:#a99fd6}.per{display:flex;gap:6px}.per button{flex:1}button,input,select{font:inherit;padding:10px;border-radius:9px;border:1px solid #443a7a;background:#0e0a24;color:#f4f1ff;box-sizing:border-box}
button.on,button.p{background:#2ee6ff;color:#0e0a24;font-weight:700;border:0}.tu{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}
.t{background:#0e0a24;border-radius:10px;padding:10px}.t b{display:block;font-size:22px}.t small{font-size:12px}
.s{padding:8px 0;border-top:1px solid #2c2360}.s:first-child{border-top:0}.l{display:flex;justify-content:space-between;gap:8px}
.bar{height:6px;border-radius:3px;background:#2ee6ff;margin-top:5px;min-width:2px}.f{font-size:13px;color:#cfc8f5;margin-top:3px}
table{width:100%;border-collapse:collapse;font-size:14px}td,th{padding:6px 4px;border-top:1px solid #2c2360;text-align:right}td:first-child,th:first-child{text-align:left}th{color:#a99fd6;font-weight:500;border-top:0}
.j{display:flex;align-items:flex-end;gap:2px;height:70px}.j div{flex:1;background:#2ee6ff;border-radius:3px 3px 0 0;min-height:1px}
.lien{word-break:break-all;background:#0e0a24;border-radius:9px;padding:10px;margin:8px 0;font-family:ui-monospace,monospace;font-size:14px}
label{display:block;margin:6px 0 2px;color:#a99fd6;font-size:13px}input,select{width:100%}a{color:#2ee6ff}
@media(min-width:600px){.tu{grid-template-columns:repeat(4,1fr)}}</style></head><body>
<p><a href="/compte/admin">← Comptes</a></p><h1>📈 Ventes et sources</h1>
<div class="per" role="group" aria-label="Période"><button type="button" data-per="7" class="on">7 jours</button><button type="button" data-per="30">30 jours</button><button type="button" data-per="tout">Depuis le début</button></div>
<div id="out"><p class="m">…</p></div>
<div class="c"><h2>🔗 Lien à mettre dans un post</h2><small>Un identifiant court par post (lettres, chiffres, tiret ; 16 au plus) : il apparaît dans « Posts les plus efficaces » dès le premier clic. Rien n'est enregistré ici.</small>
<label for="gs">Où je publie</label><select id="gs">${srcOpts}</select>
<label for="gp">Page visée</label><select id="gp"><option value="/">Accueil (tennis)</option><option value="/foot">/foot</option><option value="/foot/radar">/foot/radar</option><option value="/basket">/basket</option><option value="/etudes/kalshi">/etudes/kalshi</option><option value="/arena">/arena</option><option value="">Autre chemin…</option></select>
<input id="gc" placeholder="/actu/…" hidden>
<label for="gi">Identifiant du post</label><input id="gi" maxlength="16" autocomplete="off">
<div class="lien" id="gl"></div><button type="button" class="p" id="gk">Copier le lien</button><p id="gr" class="m"></p></div>
<p class="m"><small>Visites : ouvertures de page arrivant d'ailleurs que le site, comptées par jour et par source (lien marqué ?source=…, sinon famille du site d'origine), sans cookie ni identifiant ; robots et préchargements écartés. Comptes et ventes : source du dernier lien marqué (30 jours au plus), sinon celle du compte ; paiements Stripe en mode test exclus. Aucune adresse, aucun export.</small></p>
<script>
const $=id=>document.getElementById(id),e=s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;'),eu=c=>(Number(c||0)/100).toFixed(2).replace('.',',')+' €',pc=x=>x==null?'—':String(x).replace('.',',')+' %',dt=j=>j?j.slice(8,10)+'/'+j.slice(5,7):'';
const FORM={semaine:'1 semaine',mois:'1 mois',trimestre:'3 mois',annee:'1 an',autre:'autre'};const pl=(n,m)=>n+' '+m+(n>1?'s':'');
function rendre(o){const T=o.total||{},S=o.sources||[],mx=Math.max(1,...S.map(s=>s.visites));
let h='<div class="c"><div class="tu"><div class="t"><b>'+T.visites+'</b><small>visites</small></div><div class="t"><b>'+T.comptes+'</b><small>comptes · '+pc(T.t_compte)+'</small></div><div class="t"><b>'+T.ventes+'</b><small>ventes · '+pc(T.t_vente)+'</small></div><div class="t"><b>'+eu(T.eur)+'</b><small>encaissé</small></div></div>'
+'<p class="m" style="margin:8px 0 0"><small>'+(o.periode&&o.periode.depuis?'Du '+dt(o.periode.depuis)+' au '+dt(o.periode.jusqua):'Depuis le début')+' · étude '+T.achats+' · Plus unique '+T.abos_unique+' · Plus auto '+T.abos_auto+' · renouvellements '+T.renouvellements+' · échecs '+T.echecs+' · résiliations '+T.resiliations+' · arrêts '+T.arrets+' · robots écartés '+o.robots_ecartes+(o.paiements_test?' · '+o.paiements_test+' paiement(s) test exclus':'')+'</small></p></div>';
h+='<div class="c"><h2>Entonnoir par source</h2>'+(S.length?S.map(s=>'<div class="s"><div class="l"><b>'+e(s.libelle)+'</b><b>'+eu(s.eur)+'</b></div><div class="bar" style="width:'+Math.round(100*s.visites/mx)+'%" title="'+s.visites+' visites"></div><div class="f">'+pl(s.visites,'visite')+' → '+pl(s.comptes,'compte')+' ('+pc(s.t_compte)+') → '+pl(s.ventes,'vente')+' ('+pc(s.t_vente)+' des visites, '+pc(s.t_compte_vente)+' des comptes)</div><div class="f m">étude '+s.achats+' · Plus unique '+s.abos_unique+' · auto '+s.abos_auto+' · renouv. '+s.renouvellements+' · résil. '+s.resiliations+'</div></div>').join(''):'<small>Rien encore sur cette période.</small>')+'</div>';
const P=o.posts||[];h+='<div class="c"><h2>🎯 Posts les plus efficaces</h2>'+(P.length?'<table><tr><th>Post</th><th>Visites</th><th>Comptes</th><th>Ventes</th><th>€</th></tr>'+P.map(p=>'<tr><td>'+e(p.post)+' <small>'+e(p.source)+'</small></td><td>'+p.visites+'</td><td>'+p.comptes+'</td><td>'+p.ventes+'</td><td>'+eu(p.eur)+'</td></tr>').join('')+'</table>':'<small>Aucun lien marqué ?source=…&amp;p=… sur cette période : utilise le générateur plus bas.</small>')+'</div>';
const G=o.pages||[];h+='<div class="c"><h2>Pages clés</h2>'+(G.length?'<table><tr><th>Page</th><th>Ouvertures</th><th>Entrées</th></tr>'+G.map(g=>'<tr><td>'+e(g.libelle)+'</td><td>'+g.vues+'</td><td>'+g.entrees+'</td></tr>').join('')+'</table><small>Entrées : la première page vue en arrivant d’ailleurs.</small>':'<small>—</small>')+'</div>';
const A=o.abonnements||[];h+='<div class="c"><h2>Abonnements Plus</h2>'+(A.length?'<table><tr><th>Formule</th><th>Type</th><th>Nombre</th></tr>'+A.map(a=>'<tr><td>'+e(FORM[a.formule]||a.formule)+'</td><td>'+(a.mode==='auto'?'renouvellement auto':'paiement unique')+'</td><td>'+a.n+'</td></tr>').join('')+'</table>':'<small>Aucun sur cette période.</small>')+'</div>';
const J=o.jours||[],mj=Math.max(1,...J.map(j=>j.eur));h+='<div class="c"><h2>Revenu par jour</h2>'+(J.length?'<div class="j">'+J.map(j=>'<div style="height:'+Math.max(1,Math.round(70*j.eur/mj))+'px" title="'+dt(j.jour)+' : '+eu(j.eur)+', '+j.visites+' visites, '+j.comptes+' comptes, '+j.ventes+' ventes"></div>').join('')+'</div><small>'+dt(J[0].jour)+' → '+dt(J[J.length-1].jour)+' · toucher une barre : le détail du jour.</small>':'<small>—</small>')+'</div>';
$('out').innerHTML=h;}
function charger(per){document.querySelectorAll('[data-per]').forEach(b=>b.classList.toggle('on',b.dataset.per===per));fetch('/compte/admin/api/ventes_sources?periode='+per,{cache:'no-store'}).then(r=>r.json()).then(rendre).catch(()=>{$('out').innerHTML='<p class="m">Lecture impossible.</p>';});}
document.querySelectorAll('[data-per]').forEach(b=>b.onclick=()=>charger(b.dataset.per));
const d=new Date();$('gi').value=String(d.getDate()).padStart(2,'0')+String(d.getMonth()+1).padStart(2,'0')+'abcdefghjkmnpqrstuvwxyz'[Math.floor(Math.random()*23)];
function lien(){const s=$('gs').value,c=$('gp').value,ch=c||($('gc').value.trim()||'/'),i=$('gi').value.toLowerCase().replace(/[^a-z0-9-]/g,'').slice(0,16);$('gc').hidden=!!c;
const u='https://gamesetalgo.com'+(ch.charAt(0)==='/'?ch:'/'+ch)+'?source='+encodeURIComponent(s)+(i?'&p='+i:'');$('gl').textContent=u;return u;}
['gs','gp','gc','gi'].forEach(k=>$(k).addEventListener('input',lien));lien();
$('gk').onclick=()=>{const u=lien();(navigator.clipboard?navigator.clipboard.writeText(u):Promise.reject()).then(()=>{$('gr').textContent='✅ Copié.';}).catch(()=>{$('gr').textContent='Sélectionne le lien et copie-le à la main.';});};
charger('7');
</script></body></html>`;
}
