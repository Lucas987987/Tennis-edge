// 26/11/2026 (paquet 483, Lucas : « que les abonnés reçoivent des notifications quand un joueur ou un match est en
// favori et qu'il se passe quelque chose ») — NOTIFICATIONS DU TÉLÉPHONE (Web Push) POUR LES FAVORIS, abonnés Plus.
//
// Événements (choisis par Lucas) : le matin « joue aujourd'hui », le début du match, chaque break, la fin de chaque set,
// le résultat final (avec ce que l'algo avait annoncé). Seuls les matchs de la liste du site (site.json) sont suivis :
// un favori, c'est un joueur (nom du site) ou un match (uid du site).
//
// Comment :
//  • clés VAPID créées une fois par le worker et gardées dans le coffre R2 (notifs/vapid.json) : aucun secret à poser ;
//  • abonnement du téléphone (POST /compte/api/push) : gardé sur le compte et dans un index (notifs/index.json) qui ne
//    contient que les comptes ayant au moins un appareil — la tâche de chaque minute ne lit que cet index ;
//  • chaque minute (cron « * * * * * ») : s'il y a au moins un appareil, lecture du direct (live(), même cache et même
//    quota TennisApi que les visiteurs), rapprochement avec la liste du site (mêmes règles que la page), comparaison avec
//    l'état précédent (notifs/etat.json), envoi ;
//  • l'accès Plus est vérifié sur le compte au moment de l'envoi ; un appareil refusé (404/410) est retiré ;
//  • message chiffré (RFC 8291, aes128gcm) et signé (RFC 8292, VAPID), avec WebCrypto seulement ;
//  • garde-fous : 80 notifications par compte et par jour ; un break n'est annoncé que si exactement un jeu a été joué
//    depuis la minute précédente ET que le serveur a changé (sinon la donnée est douteuse : rien) ; jamais de break
//    dans un jeu décisif ; un match déjà avancé quand on le découvre n'a pas de « début ».
// Rien n'est envoyé hors abonnés Plus, SAUF (642, Lucas : « notifications gratuites pour les matchs du jour ») le message
// du matin des matchs offerts du jour, pour tout compte confirmé qui a activé les notifications. Aucune cote. Le journal n'écrit ni adresse ni clé.
// Retrait : retirer le cron « * * * * * » de wrangler.toml (plus aucun envoi) ; les appareils restent enregistrés.
import { lire, ecrire, abonne } from './comptes.js';
import { pctDirect } from './moteur.js';   // 511 : le % en direct de la page, dans la notification de fin de set

const te = new TextEncoder();
export const VAPID_R2 = 'notifs/vapid.json', INDEX_R2 = 'notifs/index.json', ETAT_R2 = 'notifs/etat.json';
export const MAX_APPAREILS = 5, MAX_PAR_JOUR = 80, CONTACT = 'mailto:support@gamesetalgo.com';   // 545
export const HOTES_PUSH = [/^fcm\.googleapis\.com$/, /(^|\.)push\.services\.mozilla\.com$/, /(^|\.)notify\.windows\.com$/,
  /(^|\.)push\.apple\.com$/, /^web\.push\.apple\.com$/];

// ------------------------------------------------------------------ outils
export const b64u = (u8) => btoa(String.fromCharCode(...new Uint8Array(u8))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
export const deb64u = (s) => {
  s = String(s || '').replace(/-/g, '+').replace(/_/g, '/');
  return Uint8Array.from(atob(s + '='.repeat((4 - s.length % 4) % 4)), (c) => c.charCodeAt(0));
};
export const concat = (...L) => { const n = L.reduce((a, x) => a + x.length, 0), o = new Uint8Array(n); let i = 0; for (const x of L) { o.set(x, i); i += x.length; } return o; };
async function hkdf(sel, ikm, info, n) {
  const k = await crypto.subtle.importKey('raw', ikm, 'HKDF', false, ['deriveBits']);
  return new Uint8Array(await crypto.subtle.deriveBits({ name: 'HKDF', hash: 'SHA-256', salt: sel, info }, k, n * 8));
}
export async function lireJson(env, k) {
  try { const o = await env.COFFRE.get(k); return o ? { doc: JSON.parse(await o.text()), etag: o.etag } : { doc: null, etag: null }; }
  catch (e) { return { doc: null, etag: null }; }
}

// ------------------------------------------------------------------ clés VAPID (créées une fois, gardées dans R2)
let VAPID_MEMOIRE = null;
export const viderVapidMemoire = () => { VAPID_MEMOIRE = null; };
export async function clesVapid(env) {
  if (VAPID_MEMOIRE) return VAPID_MEMOIRE;
  let { doc } = await lireJson(env, VAPID_R2);
  if (!doc || !doc.jwk || !doc.publique) {
    const p = await crypto.subtle.generateKey({ name: 'ECDSA', namedCurve: 'P-256' }, true, ['sign', 'verify']);
    const nouv = { publique: b64u(await crypto.subtle.exportKey('raw', p.publicKey)), jwk: await crypto.subtle.exportKey('jwk', p.privateKey),
      cree: new Date().toISOString() };
    await env.COFFRE.put(VAPID_R2, JSON.stringify(nouv));
    doc = (await lireJson(env, VAPID_R2)).doc || nouv;            // deux créations simultanées : la dernière écrite gagne pour tous
  }
  VAPID_MEMOIRE = doc;
  return doc;
}
export async function jetonVapid(env, endpoint, maintenant = Date.now()) {
  const v = await clesVapid(env);
  const aud = new URL(endpoint).origin;
  const tete = b64u(te.encode(JSON.stringify({ typ: 'JWT', alg: 'ES256' })));
  const corps = b64u(te.encode(JSON.stringify({ aud, exp: Math.floor(maintenant / 1000) + 12 * 3600, sub: CONTACT })));
  const k = await crypto.subtle.importKey('jwk', v.jwk, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['sign']);
  const sig = await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, k, te.encode(tete + '.' + corps));
  return { jwt: `${tete}.${corps}.${b64u(sig)}`, k: v.publique };
}

// ------------------------------------------------------------------ chiffrement (RFC 8291, aes128gcm)
export async function chiffrer(texte, p256dh, auth) {
  const ua = deb64u(p256dh), secret = deb64u(auth);
  const eph = await crypto.subtle.generateKey({ name: 'ECDH', namedCurve: 'P-256' }, true, ['deriveBits']);
  const asPub = new Uint8Array(await crypto.subtle.exportKey('raw', eph.publicKey));
  const uaCle = await crypto.subtle.importKey('raw', ua, { name: 'ECDH', namedCurve: 'P-256' }, false, []);
  const partage = new Uint8Array(await crypto.subtle.deriveBits({ name: 'ECDH', public: uaCle }, eph.privateKey, 256));
  const ikm = await hkdf(secret, partage, concat(te.encode('WebPush: info\0'), ua, asPub), 32);
  const sel = crypto.getRandomValues(new Uint8Array(16));
  const cek = await hkdf(sel, ikm, te.encode('Content-Encoding: aes128gcm\0'), 16);
  const nonce = await hkdf(sel, ikm, te.encode('Content-Encoding: nonce\0'), 12);
  const aes = await crypto.subtle.importKey('raw', cek, 'AES-GCM', false, ['encrypt']);
  const chiffre = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv: nonce }, aes, concat(te.encode(texte), new Uint8Array([2]))));
  return concat(sel, new Uint8Array([0, 0, 16, 0]), new Uint8Array([asPub.length]), asPub, chiffre);
}

export function appareilValide(a) {
  try {
    const u = new URL(String(a && a.endpoint));
    const k = a.keys || {};
    return u.protocol === 'https:' && HOTES_PUSH.some((r) => r.test(u.hostname)) && String(a.endpoint).length <= 1000
      && deb64u(k.p256dh).length === 65 && deb64u(k.auth).length === 16;
  } catch (e) { return false; }
}

// Un envoi : renvoie le code HTTP du service de notification (201 = accepté ; 404/410 = appareil à retirer).
export async function envoyerPush(env, appareil, message, ttl = 600) {
  const { jwt, k } = await jetonVapid(env, appareil.e);
  const corps = await chiffrer(JSON.stringify(message), appareil.k, appareil.s);
  try {
    const r = await fetch(appareil.e, { method: 'POST', body: corps, headers: { Authorization: `vapid t=${jwt}, k=${k}`,
      'Content-Encoding': 'aes128gcm', 'Content-Type': 'application/octet-stream', TTL: String(ttl), Urgency: 'high' } });
    return r.status;
  } catch (e) { return 0; }
}

// ------------------------------------------------------------------ index des comptes qui ont un appareil
export function entreeIndex(u) {
  const f = (u && u.favoris) || {}, A = (u && u.push) || [];
  if (!A.length) return null;
  return { j: Array.isArray(f.joueurs) ? f.joueurs : [], m: Array.isArray(f.matchs) ? f.matchs : [], a: A, lang: u.lang === 'en' ? 'en' : 'fr',
    ...(u.notifs_nuit ? { nuit: 1 } : {}), ...(u.reveil_non ? { reveil_non: 1 } : {}) };   // 1001 : alertes aussi la nuit (choix du compte) ; réveil de l'Open refusé
}
// 14/12/2026 (paquet 1001, Lucas : « Je veux tout pour l'Open ») — HEURES DE SILENCE PENDANT L'OPEN D'AUSTRALIE. Les matchs
// de Melbourne se jouent de 1 h à midi, heure de Paris : les alertes du direct (début, break, set, résultat) des favoris
// réveillaient les abonnés. Du 10 au 31 janvier, de 23 h à 7 h (Paris), elles ne partent plus, sauf pour un compte qui
// l'a demandé (u.notifs_nuit, case sur la page « Le réveil de l'Open »). Rien n'est rattrapé à 7 h en rafale : le
// « réveil de l'Open » (workers/algo/open.js) résume la nuit, favoris compris. Hors de ces dates : rien ne change.
export const SILENCES = Object.freeze([{ du: '2027-01-10', au: '2027-01-31', de: 23, a: 7 }]);
export function silence(maintenant = Date.now(), liste = SILENCES) {
  const j = new Date(maintenant).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
  const h = Number(new Intl.DateTimeFormat('en-GB', { hour: 'numeric', hourCycle: 'h23', timeZone: 'Europe/Paris' }).format(new Date(maintenant)));
  return liste.some((s) => j >= s.du && j <= s.au && (s.de > s.a ? (h >= s.de || h < s.a) : (h >= s.de && h < s.a)));
}
export async function majIndex(env, id, entree) {
  for (let i = 0; i < 4; i++) {
    const { doc, etag } = await lireJson(env, INDEX_R2);
    const I = doc && doc.u ? doc : { v: 1, u: {} };
    if (entree) I.u[id] = entree; else delete I.u[id];
    const r = await env.COFFRE.put(INDEX_R2, JSON.stringify(I), etag ? { onlyIf: { etagMatches: etag } } : {});
    if (r) return true;                                             // sinon : écrit entre-temps par un autre, on recommence
  }
  return false;
}
// Appelé quand les favoris ou les appareils d'un compte changent (et à sa suppression : u = null).
export async function suivreCompte(env, id, u) {
  try { const e = u ? entreeIndex(u) : null; const { doc } = await lireJson(env, INDEX_R2);
    if (!e && !(doc && doc.u && doc.u[id])) return; await majIndex(env, id, e); } catch (e) { /* jamais bloquant */ }
}

// POST /compte/api/push : { appareil: {endpoint, keys:{p256dh, auth}} } pour l'ajouter, { retirer: endpoint }, { essai: true }.
export async function routePush(env, u, b, rep) {
  u.push = Array.isArray(u.push) ? u.push : [];
  if (b.retirer) {
    u.push = u.push.filter((a) => a.e !== String(b.retirer));
    await ecrire(env, u); await suivreCompte(env, u.id, u);
    return rep({ ok: true, appareils: u.push.length });
  }
  if (!abonne(u) && !u.verifie) return rep({ ok: false, erreur: 'confirmation' }, 403);   // 642 : comptes gratuits confirmés aussi
  const T_ = TXT[u.lang === 'en' ? 'en' : 'fr'];
  if (b.appareil) {
    if (!appareilValide(b.appareil)) return rep({ ok: false, erreur: 'requete' }, 400);
    const a = { e: String(b.appareil.endpoint), k: b.appareil.keys.p256dh, s: b.appareil.keys.auth, le: new Date().toISOString() };
    u.push = [a, ...u.push.filter((x) => x.e !== a.e)].slice(0, MAX_APPAREILS);
    await ecrire(env, u); await suivreCompte(env, u.id, u);
    const code = await envoyerPush(env, a, { titre: T_.pret_t, texte: abonne(u) ? T_.pret : T_.pret_libre, url: '/', tag: 'gsa-pret' });
    return rep({ ok: true, appareils: u.push.length, envoi: code });
  }
  if (b.essai) {
    let n = 0;
    for (const a of u.push) if ((await envoyerPush(env, a, { titre: TXT[u.lang === 'en' ? 'en' : 'fr'].pret_t, texte: TXT[u.lang === 'en' ? 'en' : 'fr'].essai, url: '/', tag: 'gsa-essai' })) < 300) n++;
    return rep({ ok: true, envoyes: n, appareils: u.push.length });
  }
  return rep({ ok: false, erreur: 'requete' }, 400);
}

// ------------------------------------------------------------------ textes
export const TXT = {
  fr: { pret_t: 'Game Set Algo', pret: 'Notifications activées : tes favoris, et chaque matin les matchs offerts du jour.',
    pret_libre: 'Notifications activées : chaque matin, les matchs offerts du jour.',   // 642
    off_t: (n) => (n > 1 ? `🎁 Les ${n} matchs offerts du jour` : '🎁 Le match offert du jour'),
    off: (L) => L.join(' · ') + '. Le % de l\'algo est ouvert à tous.',
    off_ligne: (m, h) => `${m.home} – ${m.away} à ${h}`, essai: 'Test réussi : les notifications arrivent bien.',
    matin_t: '⭐ Tes favoris jouent aujourd\'hui', matin: (L) => L.join(' · ') + '. Le pronostic de l\'algo est en ligne.',
    ligne: (j, h, adv, p) => `${j} à ${h} contre ${adv}${p != null ? ` (algo : ${p} %)` : ''}`,   // 686 : + le % de l'algo
    debut: (m) => `C'est parti : ${m.home} – ${m.away}`, debut_t: '▶️ Début du match',
    brk_t: (j) => `🎾 Break de ${j}`, brk: (j, sc, s) => `${sc} dans le ${s === 1 ? '1er' : s + 'e'} set`,
    set_t: (j, s) => `Set ${s} pour ${j}`, set: (sc) => `Sets : ${sc}`,
    fin_t: (g, p) => `🏁 ${g} bat ${p}`,
    fin: (sc, algo) => `${sc}. ${algo}`,
    algo_ok: (j, p) => `L'algo le donnait gagnant à ${p} % ✅`, algo_ko: (j, p) => `L'algo donnait ${j} à ${p} % ❌`,
    direct: (j, p) => `L'algo donne maintenant ${j} gagnant à ${p} %` },
  en: { pret_t: 'Game Set Algo', pret: 'Notifications on: your favourites, and every morning the free matches of the day.',
    pret_libre: 'Notifications on: every morning, the free matches of the day.',   // 642
    off_t: (n) => (n > 1 ? `🎁 Today's ${n} free matches` : "🎁 Today's free match"),
    off: (L) => L.join(' · ') + ". The algo's % is open to everyone.",
    off_ligne: (m, h) => `${m.home} – ${m.away} at ${h}`, essai: 'Test passed: notifications arrive.',
    matin_t: '⭐ Your favourites play today', matin: (L) => L.join(' · ') + '. The algo\'s forecast is online.',
    ligne: (j, h, adv, p) => `${j} at ${h} vs ${adv}${p != null ? ` (algo: ${p}%)` : ''}`,
    debut: (m) => `Under way: ${m.home} – ${m.away}`, debut_t: '▶️ Match started',
    brk_t: (j) => `🎾 Break for ${j}`, brk: (j, sc, s) => `${sc} in set ${s}`,
    set_t: (j, s) => `Set ${s} to ${j}`, set: (sc) => `Sets: ${sc}`,
    fin_t: (g, p) => `🏁 ${g} beats ${p}`,
    fin: (sc, algo) => `${sc}. ${algo}`,
    algo_ok: (j, p) => `The algo had them winning at ${p}% ✅`, algo_ko: (j, p) => `The algo had ${j} at ${p}% ❌`,
    direct: (j, p) => `The algo now has ${j} winning at ${p}%` },
};

// ------------------------------------------------------------------ rapprochement direct ↔ liste du site (comme la page)
const motsNom = (n) => new Set(String(n || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
  .replace(/[^a-z\s-]/g, ' ').split(/[\s-]+/).filter((w) => w.length >= 2));
// 575 : comme arena.js — un mot du nom de famille (pas seulement un prénom commun) ; a = nom du site, b = source
const memeJoueur = (a, b) => {
  const A = [...motsNom(a)], B = motsNom(b), premier = String(a || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().split(/[\s-]+/)[0];
  for (const w of A) if (B.has(w) && (w !== premier || A.length === 1 || B.size === 1)) return true;
  return false;
};
const t0 = (m) => Date.parse(m.debut_utc || (m.debut && !/[zZ]|[+-]\d\d:?\d\d$/.test(m.debut) ? m.debut + 'Z' : m.debut));
export function relier(siteMatchs, x) {
  const commence = ((x.score_home && x.score_home.sets) || []).length > 0 || !!x.interrompu;
  for (const m of siteMatchs || []) {
    const t = t0(m);
    if (x.debut && Number.isFinite(t) && Math.abs(x.debut * 1000 - t) > (commence ? 40 : 8) * 3600e3) continue;
    if (memeJoueur(m.home, x.home) && memeJoueur(m.away, x.away)) return { m, inverse: false };
    if (memeJoueur(m.home, x.away) && memeJoueur(m.away, x.home)) return { m, inverse: true };
  }
  return null;
}
// Score orienté comme sur le site (home du site d'abord)
export function oriente(x, inverse) {
  const h = (inverse ? x.score_away : x.score_home) || {}, a = (inverse ? x.score_home : x.score_away) || {};
  const srv = x.serveur ? ((x.serveur === 'home') !== inverse ? 'h' : 'a') : null;
  return { h: (h.sets || []).map(Number), a: (a.sets || []).map(Number), srv };
}
export const setFini = (g, o) => (Math.max(g, o) >= 6 && Math.abs(g - o) >= 2) || (Math.max(g, o) === 7 && Math.min(g, o) >= 5);
export function setsGagnes(s) {
  let h = 0, a = 0;
  s.h.forEach((g, i) => { const o = s.a[i] || 0; if (setFini(g, o)) { if (g > o) h++; else a++; } });
  return { h, a };
}

// Événements entre deux états (p = avant, c = maintenant), pour le match du site m. Sans p : seulement le début.
export function evenements(m, p, c, meilleurDes = 3) {
  const E = [];
  const jeux = (s) => s.h.reduce((x, y) => x + y, 0) + s.a.reduce((x, y) => x + y, 0);
  if (!p) {
    if (jeux(c) <= 1 && c.h.length <= 1) E.push({ type: 'debut' });
    return E;
  }
  const gp = setsGagnes(p), gc = setsGagnes(c), aGagner = Math.ceil((meilleurDes || 3) / 2);
  const dh = c.h.reduce((x, y) => x + y, 0) - p.h.reduce((x, y) => x + y, 0), da = c.a.reduce((x, y) => x + y, 0) - p.a.reduce((x, y) => x + y, 0);
  // break : un seul jeu depuis la minute précédente, serveur connu avant et après, et changé ; pas un jeu décisif ;
  // pas le jeu qui finit un set (la fin du set le dira)
  if (dh + da === 1 && dh >= 0 && da >= 0 && p.srv && c.srv && p.srv !== c.srv) {
    let i = -1;
    for (let x = 0; x < c.h.length; x++) if ((c.h[x] || 0) !== (p.h[x] || 0) || (c.a[x] || 0) !== (p.a[x] || 0)) { i = x; break; }
    const gagnant = dh === 1 ? 'h' : 'a';
    const decisif = i >= 0 && (p.h[i] || 0) === 6 && (p.a[i] || 0) === 6;
    if (i >= 0 && !decisif && gagnant !== p.srv && !setFini(c.h[i] || 0, c.a[i] || 0))
      E.push({ type: 'break', qui: gagnant, set: i + 1, score: `${c.h[i] || 0}-${c.a[i] || 0}` });   // 519 : dans l'ordre des noms
  }
  // fin de set (sauf le set qui finit le match : le résultat le dira)
  for (let n = gp.h + gp.a + 1; n <= gc.h + gc.a; n++) {
    const i = n - 1, g = c.h[i], o = c.a[i] || 0;
    if (g === undefined) continue;
    const qui = g > o ? 'h' : 'a';
    const apres = { h: c.h.slice(0, n), a: c.a.slice(0, n) }, w = setsGagnes(apres);
    if (w.h >= aGagner || w.a >= aGagner) continue;
    // 519 (Lucas : « le score devrait apparaître 4-6 au lieu de 6-4 ») : le score du set dans l'ordre des noms du message
    E.push({ type: 'set', qui, set: n, sets: `${w.h}-${w.a}`, score: `${g}-${o}` });
  }
  return E;
}

export function message(e, m, lang, pct) {
  const T = TXT[lang] || TXT.fr, nom = (q) => (q === 'h' ? m.home : m.away);
  const url = '/#match=' + encodeURIComponent(m.uid), tag = 'gsa-' + m.uid;
  if (e.type === 'debut') return { titre: T.debut_t, texte: T.debut(m), url, tag };
  if (e.type === 'break') return { titre: T.brk_t(nom(e.qui)), texte: `${m.home} – ${m.away} · ${T.brk(nom(e.qui), e.score, e.set)}`, url, tag };
  if (e.type === 'set') {
    // 511 : le % en direct de la page (même moteur) après le set, si on a pu le calculer
    const d = Number.isFinite(e.p_direct) ? (e.p_direct >= 0.5 ? T.direct(m.home, Math.round(e.p_direct * 100)) : T.direct(m.away, Math.round((1 - e.p_direct) * 100))) : '';
    return { titre: T.set_t(nom(e.qui), e.set), texte: `${m.home} – ${m.away} · ${e.score} · ${T.set(e.sets)}` + (d ? ` · ${d}` : ''), url, tag };
  }
  if (e.type === 'fin') {
    const g = nom(e.qui), p = nom(e.qui === 'h' ? 'a' : 'h');
    let algo = '';
    if (Number.isFinite(pct)) {
      const fav = pct >= 0.5 ? 'h' : 'a', pf = Math.round((fav === 'h' ? pct : 1 - pct) * 100);
      algo = fav === e.qui ? T.algo_ok(g, pf) : T.algo_ko(nom(fav), pf);
    }
    return { titre: T.fin_t(g, p), texte: algo ? T.fin(e.score, algo) : e.score, url, tag };
  }
  return null;
}

// ------------------------------------------------------------------ qui reçoit quoi
export function interesses(I, m) {
  const out = [];
  for (const [id, e] of Object.entries((I && I.u) || {}))
    if ((e.m || []).includes(m.uid) || (e.j || []).includes(m.home) || (e.j || []).includes(m.away)) out.push(id);
  return out;
}

let SITE_MEMOIRE = null;
async function listeSite(env, maintenant) {
  if (SITE_MEMOIRE && maintenant - SITE_MEMOIRE.le < 5 * 60e3) return SITE_MEMOIRE.matchs;
  const { doc } = await lireJson(env, 'site/algo/site.json');
  SITE_MEMOIRE = { le: maintenant, matchs: (doc && doc.matchs) || [], sigma: ((doc && doc.live_reevaluation) || {}).sigma || {} };
  return SITE_MEMOIRE.matchs;
}
// 511 : le % en direct après un set — même moteur que la page.
// 519 (Lucas : « la notification est partie vite et le site a mis à jour le % gagnant, qui apparaît différent ») : la
// page calcule son % avec la feuille de stats du match (points gagnés au service) ; sans elle, le moteur garde le %
// d'avant le match et les deux % diffèrent. lireStats (donné par le worker) passe par /live/stats : la même feuille que
// la page (gardée 60 s, partagée avec les visiteurs, plafond du jour et réserve du quota respectés), au plus une
// requête par fin de set d'un match suivi. Sans lireStats : la feuille du coffre si elle a moins de 10 min.
export async function pctApresSet(env, m, x, inverse, maintenant = Date.now(), lireStats = null) {
  try {
    let stats = null;
    if (lireStats) { try { stats = (await lireStats(x.id)) || null; } catch (e) { stats = null; } }
    if (!stats) {
      const { doc } = await lireJson(env, `live/stats/${x.id}.json`);
      if (doc && doc.stats && maintenant - (doc.maj || 0) < 10 * 60e3) stats = doc.stats;
    }
    const p = pctDirect(m, { x, inverse }, (SITE_MEMOIRE && SITE_MEMOIRE.sigma) || {}, stats);
    return Number.isFinite(p) ? p : null;
  } catch (e) { return null; }
}
export const viderSiteMemoire = () => { SITE_MEMOIRE = null; };

// Envoie à chaque compte intéressé (accès Plus vérifié), au plus MAX_PAR_JOUR par jour ; retire les appareils refusés.
async function distribuer(env, I, etat, envois, ttl, journal) {
  const jour = new Date().toISOString().slice(0, 10);
  if (!etat.compte || etat.compte.jour !== jour) etat.compte = { jour, n: {} };
  const comptes = new Map();
  let n = 0;
  for (const { id, msg } of envois) {
    if ((etat.compte.n[id] || 0) >= MAX_PAR_JOUR) continue;
    if (!comptes.has(id)) comptes.set(id, await lire(env, id));
    const u = comptes.get(id);
    if (!u || (!abonne(u) && !(msg.libre && u.verifie)) || !Array.isArray(u.push) || !u.push.length) continue;   // 642 : libre = matchs offerts
    const morts = [];
    const { libre: _l, ...envoi } = msg;
    for (const a of u.push) {
      const code = await envoyerPush(env, a, envoi, ttl);
      if (code === 404 || code === 410) morts.push(a.e);
      else if (code >= 200 && code < 300) n++;
    }
    etat.compte.n[id] = (etat.compte.n[id] || 0) + 1;
    if (morts.length) { u.push = u.push.filter((a) => !morts.includes(a.e)); await ecrire(env, u); await suivreCompte(env, id, u); }
  }
  if (journal) journal(`notifications : ${envois.length} prévues, ${n} envoyées`);
  return n;
}

// 931 : une notification à des comptes CONFIRMÉS précis (Arena, « Bats la projection »), même plafond quotidien que les
// autres ; « libre » : pas besoin de l'accès Plus (la question vient d'un match offert). État à part.
export async function pousserComptes(env, envois, cleEtat = 'notifs/etat_arena.json', ttl = 12 * 3600) {
  if (!env.COFFRE || !envois.length) return 0;
  const { doc: I } = await lireJson(env, INDEX_R2);
  if (!I || !I.u) return 0;
  const { doc: e0 } = await lireJson(env, cleEtat);
  const etat = e0 || {};
  const n = await distribuer(env, I, etat, envois.map((x) => ({ id: x.id, msg: { ...x.msg, libre: true } })), ttl);
  await env.COFFRE.put(cleEtat, JSON.stringify(etat));
  return n;
}

// ------------------------------------------------------------------ chaque minute : le direct
export async function notifsDirect(env, lireDirect, maintenant = Date.now(), lireStats = null) {
  if (!env.COFFRE) return { envoyes: 0 };
  const { doc: I } = await lireJson(env, INDEX_R2);
  if (!I || !I.u || !Object.keys(I.u).length) return { envoyes: 0, rien: true };   // aucun appareil : rien du tout
  const direct = await lireDirect();
  if (!direct || !direct.ok) return { envoyes: 0 };
  const site = await listeSite(env, maintenant);
  const { doc: e0 } = await lireJson(env, ETAT_R2);
  const avant = JSON.stringify(e0 || {}), etat = e0 || {};
  etat.matchs = etat.matchs || {}; etat.fini = etat.fini || {};
  const envois = [];
  const muet = silence(maintenant);                                    // 1001 : la nuit pendant l'Open, sauf choix du compte
  const pour = (m, ev, pct) => { for (const id of interesses(I, m)) if (!muet || (I.u[id] || {}).nuit) envois.push({ id, msg: message(ev, m, (I.u[id] || {}).lang, pct) }); };
  for (const x of [...(direct.matchs || []), ...(direct.interrompus || [])]) {
    if (!x || !x.id || etat.fini[x.id]) continue;
    const r = relier(site, x);
    if (!r || !interesses(I, r.m).length) continue;
    const c = oriente(x, r.inverse), k = String(x.id), p = etat.matchs[k];
    for (const ev of evenements(r.m, p ? p.s : null, c, r.m.meilleur_des)) {
      if (ev.type === 'set') ev.p_direct = await pctApresSet(env, r.m, x, r.inverse, maintenant, lireStats);   // 511 ; 519
      pour(r.m, ev, r.m.p_home);
    }
    if (!p || JSON.stringify(p.s) !== JSON.stringify(c) || maintenant - (p.vu || 0) > 30 * 60e3) etat.matchs[k] = { uid: r.m.uid, s: c, vu: maintenant };
  }
  for (const x of direct.termines || []) {
    if (!x || !x.id || etat.fini[x.id] || maintenant - (x.fin || 0) > 30 * 60e3) continue;
    const r = relier(site, x);
    if (!r || !interesses(I, r.m).length) continue;
    const c = oriente(x, r.inverse), gagnant = x.gagnant ? ((x.gagnant === 'home') !== r.inverse ? 'h' : 'a') : null;
    etat.fini[x.id] = maintenant; delete etat.matchs[String(x.id)];
    if (!gagnant) continue;
    const sc = c.h.map((g, i) => (gagnant === 'h' ? `${g}-${c.a[i] || 0}` : `${c.a[i] || 0}-${g}`)).join(' ');
    pour(r.m, { type: 'fin', qui: gagnant, score: sc }, r.m.p_home);
  }
  for (const [k, v] of Object.entries(etat.matchs)) if (maintenant - (v.vu || 0) > 6 * 3600e3) delete etat.matchs[k];
  for (const [k, v] of Object.entries(etat.fini)) if (maintenant - v > 48 * 3600e3) delete etat.fini[k];
  const n = envois.length ? await distribuer(env, I, etat, envois.filter((x) => x.msg), 600) : 0;
  const texte = JSON.stringify(etat);
  if (texte !== avant) await env.COFFRE.put(ETAT_R2, texte);   // rien de neuf : aucune écriture
  return { envoyes: n, prevus: envois.length };
}

// ------------------------------------------------------------------ le matin : « tes favoris jouent aujourd'hui »
export function heureParis(iso, lang) {
  const d = new Date(iso);
  if (!Number.isFinite(d.getTime())) return '';
  return new Intl.DateTimeFormat(lang === 'en' ? 'en-GB' : 'fr-FR', { hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Paris' })
    .format(d).replace(':', lang === 'en' ? ':' : ' h ');
}
export async function notifsMatin(env, maintenant = Date.now()) {
  if (!env.COFFRE) return { envoyes: 0 };
  const { doc: I } = await lireJson(env, INDEX_R2);
  if (!I || !I.u || !Object.keys(I.u).length) return { envoyes: 0, rien: true };
  const { doc: e0 } = await lireJson(env, ETAT_R2);
  const etat = e0 || {};
  const jour = new Date(maintenant).toISOString().slice(0, 10);
  if (etat.matin === jour) return { envoyes: 0, deja: true };
  const site = await listeSite(env, maintenant);
  const fin = maintenant + 24 * 3600e3;
  const aVenir = site.filter((m) => { const t = t0(m); return Number.isFinite(t) && t >= maintenant - 3600e3 && t < fin; });
  const envois = [];
  for (const [id, e] of Object.entries(I.u)) {
    const T = TXT[e.lang] || TXT.fr, L = [];
    for (const m of aVenir.sort((a, b) => t0(a) - t0(b))) {
      const fj = (e.j || []).includes(m.home) ? m.home : (e.j || []).includes(m.away) ? m.away : (e.m || []).includes(m.uid) ? m.home : null;
      if (!fj) continue;
      // 686 (Lucas : « alertes sur les joueurs suivis ») : le % de l'algo pour le joueur suivi, dès le message du matin (abonnés Plus)
      const pf = typeof m.p_home === 'number' ? Math.round(100 * (fj === m.home ? m.p_home : 1 - m.p_home)) : null;
      L.push(T.ligne(fj, heureParis(m.debut_utc || t0(m), e.lang), fj === m.home ? m.away : m.home, pf));
    }
    if (L.length) envois.push({ id, msg: { titre: T.matin_t, texte: T.matin(L.slice(0, 6)) + (L.length > 6 ? ` (+${L.length - 6})` : ''), url: '/', tag: 'gsa-matin' } });
  }
  etat.matin = jour;
  const n = envois.length ? await distribuer(env, I, etat, envois, 6 * 3600) : 0;
  await env.COFFRE.put(ETAT_R2, JSON.stringify(etat));
  return { envoyes: n, prevus: envois.length };
}

// ------------------------------------------------------------------ 642 : les matchs offerts du jour, à tous
// Une fois par jour (heure de Paris, de 8 h à 13 h, cron horaire), dès que le match du jour du jour est publié : le match
// du jour et le second match offert (site.json), avec leur heure. Pour tout compte qui a un appareil : Plus, ou gratuit
// confirmé. Les matchs déjà commencés ne sont pas annoncés.
const heureDeParis = (t) => Number(new Intl.DateTimeFormat('en-GB', { hour: 'numeric', hourCycle: 'h23', timeZone: 'Europe/Paris' }).format(new Date(t)));
const jourDeParis = (t) => new Date(t).toLocaleDateString('sv-SE', { timeZone: 'Europe/Paris' });
export async function notifsOfferts(env, maintenant = Date.now()) {
  if (!env.COFFRE) return { envoyes: 0 };
  const h = heureDeParis(maintenant);
  if (h < 8 || h > 20) return { envoyes: 0, heure: true };
  const auj = jourDeParis(maintenant), demain = jourDeParis(maintenant + 24 * 3600e3);
  const { doc: I } = await lireJson(env, INDEX_R2);
  if (!I || !I.u || !Object.keys(I.u).length) return { envoyes: 0, rien: true };
  const { doc: e0 } = await lireJson(env, ETAT_R2);
  const etat = e0 || {};
  const { doc: site } = await lireJson(env, 'site/algo/site.json');
  const mdj = site && site.match_du_jour;
  // 1001 (Open d'Australie) : le match offert bascule à midi sur la nuit à venir — son jour est alors DEMAIN ; il est
  // annoncé l'après-midi (jusqu'à 20 h), une fois. Hors tournoi : le jour même, de 8 h à 13 h, comme avant.
  const jour = mdj && mdj.jour === demain ? demain : auj;
  if (jour === auj && h > 13) return { envoyes: 0, heure: true };
  if (etat.offerts === jour || (etat.offerts && etat.offerts > jour)) return { envoyes: 0, deja: true };
  if (!mdj || mdj.jour !== jour) return { envoyes: 0, attente: true };            // pas encore choisi : l'heure suivante
  const ms = [mdj, site.match_offert].filter((x) => x && x.uid && x.jour === jour)
    .map((x) => (site.matchs || []).find((m) => m.uid === x.uid)).filter((m) => m && Number.isFinite(t0(m)) && t0(m) > maintenant)
    .sort((a, b) => t0(a) - t0(b));
  etat.offerts = jour;
  const envois = [];
  if (ms.length) {
    for (const [id, e] of Object.entries(I.u)) {
      const T = TXT[e.lang] || TXT.fr;
      envois.push({ id, msg: { titre: T.off_t(ms.length), texte: T.off(ms.map((m) => T.off_ligne(m, heureParis(m.debut_utc || t0(m), e.lang)))),
        url: '/', tag: 'gsa-offerts', libre: true } });
    }
  }
  const n = envois.length ? await distribuer(env, I, etat, envois, 6 * 3600) : 0;
  await env.COFFRE.put(ETAT_R2, JSON.stringify(etat));
  return { envoyes: n, prevus: envois.length };
}

// ------------------------------------------------------------------ 854 : BASKET, les équipes et les joueurs suivis
// 10/12/2026 (paquet 854, Lucas : « alertes sur les équipes et les joueurs suivis ») — favoris « bk:eq:<comp>:<code> »
// (équipe) et « bk:j:<id> » (joueur), posés sur la page basket. Une fois par jour de Paris (cron horaire, de 9 h à 14 h,
// dès que la page basket du matin est passée ; à 14 h au plus tard avec ce qu'il y a) : les matchs des 20 prochaines heures
// (le soir en Europe, la nuit en NBA) où joue une équipe suivie ou un joueur suivi. Le % de l'algo est dans le message
// (il est gratuit avec un compte confirmé sur la page basket, paquet 846) ; les points attendus d'un joueur : Plus
// seulement. Pour tout compte confirmé qui a un appareil. État à part (notifs/etat_basket.json). Aucune cote.
export const ETAT_BASKET_R2 = 'notifs/etat_basket.json', BASKET_R2 = ['site/algo/basket.json', 'site/algo/nba.json'];
export const TXT_BK = {
  fr: { t: (n) => (n > 1 ? '🏀 Tes favoris jouent' : '🏀 Ton favori joue'),
    eq: (n, adv, h, pc) => `${n} – ${adv} à ${h}` + (pc != null ? ` (l'algo : ${n} ${pc} %)` : ''),
    j: (n, eq, adv, h, pts) => `${n} (${eq}) contre ${adv} à ${h}` + (pts != null ? ` : ${String(pts).replace('.', ',')} points attendus` : ''),
    s: (n, v, st, N) => `🎯 ${n} : l'algo attend ${String(v).replace('.', ',')} ${LIB_SEUIL.fr[st] || st} (ton seuil : ${N})` },
  en: { t: (n) => (n > 1 ? '🏀 Your favourites play' : '🏀 Your favourite plays'),
    eq: (n, adv, h, pc) => `${n} vs ${adv} at ${h}` + (pc != null ? ` (the algo: ${n} ${pc}%)` : ''),
    j: (n, eq, adv, h, pts) => `${n} (${eq}) vs ${adv} at ${h}` + (pts != null ? `: ${pts} points expected` : ''),
    s: (n, v, st, N) => `🎯 ${n}: the algo expects ${v} ${LIB_SEUIL.en[st] || st} (your threshold: ${N})` },
};
// 941 (13/12/2026, Lucas : « alerte seuil atteint ») : favori « bk:s:<id joueur>:<stat>:<N> », posé depuis la carte « Match
// par match » de la fiche joueur. Dans l'alerte du jour des favoris (accès Plus : la valeur de l'algo en fait partie) : une
// ligne quand la valeur de l'algo pour ce match atteint au moins N. Aucune cote, aucun conseil.
export const LIB_SEUIL = { fr: { points: 'points', rebonds: 'rebonds', passes: 'passes', t3_reussis: 'paniers à 3 points', pts_reb_pas: 'pts+reb+pas', minutes: 'minutes' },
  en: { points: 'points', rebonds: 'rebounds', passes: 'assists', t3_reussis: '3-pointers', pts_reb_pas: 'pts+reb+ast', minutes: 'minutes' } };
export function seuilsDe(favs) {
  const S = {};
  for (const k of favs) {
    const m = /^bk:s:(.+):([a-z0-9_]+):(-?\d+)$/.exec(String(k));
    if (m) (S[m[1]] = S[m[1]] || []).push([m[2], Number(m[3])]);
  }
  return S;
}
export const nomBk = (x) => String((x && (x.usuel || x.nom)) || '');
export function nomJoueurBk(n) {                                    // « VEZENKOV, SASHA » → « Sasha Vezenkov »
  const s = String(n || '').trim();
  if (!s.includes(',')) return s;
  const [f, p] = s.split(',').map((x) => x.trim()), maj = (x) => x.toLowerCase().replace(/(^|[\s\-'’])\S/g, (c) => c.toUpperCase());
  return maj(p + ' ' + f);
}
export function lignesBasket(matchs, favs, plus, lang, maintenant) {
  const T = TXT_BK[lang] || TXT_BK.fr, L = [], fin = maintenant + 20 * 3600e3;
  const M = matchs.filter((m) => m && m.statut === 'a_venir' && Number.isFinite(Date.parse(m.debut)) && Date.parse(m.debut) > maintenant && Date.parse(m.debut) <= fin)
    .sort((a, b) => Date.parse(a.debut) - Date.parse(b.debut));
  const SE = plus ? seuilsDe(favs) : {};
  for (const m of M) {
    const h = heureParis(m.debut, lang);
    for (const c of ['dom', 'ext']) {
      const x = m[c], adv = m[c === 'dom' ? 'ext' : 'dom'];
      if (x && favs.has(`bk:eq:${m.comp}:${x.code}`)) {
        const pc = typeof m.p_dom === 'number' ? Math.round(c === 'dom' ? m.p_dom : 100 - m.p_dom) : null;
        L.push(T.eq(nomBk(x), nomBk(adv), h, pc));
      }
    }
    for (const c of ['dom', 'ext']) {
      for (const j of ((m.joueurs || {})[c] || [])) {
        if (!j || !favs.has(`bk:j:${j.id}`)) continue;
        const s = j.s && j.s.points, pts = plus && Array.isArray(s) && typeof s[0] === 'number' ? Math.round(s[0] * 10) / 10 : null;
        L.push(T.j(nomJoueurBk(j.nom), nomBk(m[c]), nomBk(m[c === 'dom' ? 'ext' : 'dom']), h, pts));
      }
      for (const j of ((m.joueurs || {})[c] || [])) {                           // 941 : seuils atteints
        for (const [st, N] of ((j && SE[j.id]) || [])) {
          const v = st === 'pts_reb_pas' ? ((j.c || {}).pts_reb_pas || [])[0] : ((j.s || {})[st] || [])[0];
          if (typeof v === 'number' && v >= N) L.push(T.s(nomJoueurBk(j.nom), Math.round(v * 10) / 10, st, N));
        }
      }
    }
  }
  return L;
}
export async function notifsBasket(env, maintenant = Date.now()) {
  if (!env.COFFRE) return { envoyes: 0 };
  const h = heureDeParis(maintenant);
  if (h < 9 || h > 14) return { envoyes: 0, heure: true };
  const jour = jourDeParis(maintenant);
  const { doc: I } = await lireJson(env, INDEX_R2);
  const qui = I && I.u ? Object.entries(I.u).filter(([, e]) => (e.j || []).some((k) => String(k).startsWith('bk:'))) : [];
  if (!qui.length) return { envoyes: 0, rien: true };
  const { doc: e0 } = await lireJson(env, ETAT_BASKET_R2);
  const etat = e0 || {};
  if (etat.jour === jour) return { envoyes: 0, deja: true };
  const docs = [];
  for (const k of BASKET_R2) { const { doc } = await lireJson(env, k); if (doc && Array.isArray(doc.matchs)) docs.push(doc); }
  const frais = docs.some((d) => d.genere_le && jourDeParis(Date.parse(d.genere_le)) === jour);
  if (!frais && h < 14) return { envoyes: 0, attente: true };                     // la page du matin n'est pas passée : l'heure suivante
  const matchs = docs.flatMap((d) => d.matchs);
  const envois = [];
  for (const [id, e] of qui) {
    const u = await lire(env, id);
    if (!u || !(u.verifie || abonne(u))) continue;
    const favs = new Set((e.j || []).filter((k) => String(k).startsWith('bk:')));
    const L = lignesBasket(matchs, favs, abonne(u), e.lang, maintenant);
    if (!L.length) continue;
    const T = TXT_BK[e.lang] || TXT_BK.fr;
    envois.push({ id, msg: { titre: T.t(L.length), texte: L.slice(0, 5).join(' · ') + (L.length > 5 ? ` (+${L.length - 5})` : ''),
      url: e.lang === 'en' ? '/basket?lang=en' : '/basket', tag: 'gsa-basket', libre: true } });
  }
  etat.jour = jour;
  const n = envois.length ? await distribuer(env, I, etat, envois, 8 * 3600) : 0;
  await env.COFFRE.put(ETAT_BASKET_R2, JSON.stringify(etat));
  return { envoyes: n, prevus: envois.length };
}

// ------------------------------------------------------------------ 1239 : BASKET, début et fin des matchs suivis
// 31/12/2026 (paquet 1239, Lucas : « suivre un joueur ou une équipe… une alerte quand son match commence ou se termine »)
// — le foot avait déjà les trois alertes (961) ; au basket, seule l'alerte du matin existait (854). Comme au foot, dans le
// cron HORAIRE, pour les équipes suivies (« bk:eq:<comp>:<code> », le favori déjà posé sur la page basket) :
//   1. le début : les matchs qui commencent autour de ce passage (de 25 min avant à 40 min après) ;
//   2. le résultat final : le score réel (pd, pe) dès que le document du site marque le match terminé, ou — NBA — dès que
//      le direct (ESPN, /basket/direct.json) le dit fini. En Europe, l'en-tête du direct ne dit pas « fini » : on attend le
//      document (on ne devine jamais une fin).
// Compte confirmé avec un appareil (« libre »), sans accès Plus, comme au foot. JAMAIS DEUX FOIS : l'état
// (notifs/etat_basket_matchs.json : une marque par match et par alerte, gardée 4 jours) est écrit AVANT l'envoi. Aucune
// cote, aucun conseil, aucun %.
export const ETAT_BK_MATCHS_R2 = 'notifs/etat_basket_matchs.json';
export const BK_AVANT_MIN = 25, BK_APRES_MIN = 40, BK_FIN_H = 30, BK_GARDE_J = 4;
export const TXT_BK_M = {
  fr: { debut_t: () => '🏀 Début du match', debut: (m, h, parti) => `${nomBk(m.dom)} – ${nomBk(m.ext)} : ` + (parti ? `c'est parti (${h})` : `début à ${h}`),
    fin_t: () => '🏀 Résultat final', fin: (m, s) => `${nomBk(m.dom)} ${s[0]}-${s[1]} ${nomBk(m.ext)}` },
  en: { debut_t: () => '🏀 Tip-off', debut: (m, h, parti) => `${nomBk(m.dom)} vs ${nomBk(m.ext)}: ` + (parti ? `under way (${h})` : `tip-off at ${h}`),
    fin_t: () => '🏀 Final score', fin: (m, s) => `${nomBk(m.dom)} ${s[0]}-${s[1]} ${nomBk(m.ext)}` },
};
export const scoreBk = (m, direct) => {
  if (m.statut === 'termine' && Number.isInteger(m.pd) && Number.isInteger(m.pe)) return [m.pd, m.pe];
  const d = direct && direct[m.id];
  return String(m.id || '')[0] === 'N' && d && d.live === false && Number.isInteger(d.a) && Number.isInteger(d.b) && d.a !== d.b ? [d.a, d.b] : null;
};
export function evenementsBasketMatchs(matchs, direct, etat, maintenant) {
  const faits = (etat && etat.faits) || {}, vus = new Set(), ev = { debut: [], fin: [] };
  const M = (matchs || []).filter((m) => m && m.id && m.dom && m.ext && m.dom.code && m.ext.code && Number.isFinite(Date.parse(m.debut)) && !vus.has(m.id) && vus.add(m.id))
    .sort((a, b) => Date.parse(a.debut) - Date.parse(b.debut) || String(a.id).localeCompare(String(b.id)));
  for (const m of M) {
    const t = Date.parse(m.debut), sc = scoreBk(m, direct);
    if (!sc && m.statut !== 'termine' && !faits['d|' + m.id] && t > maintenant - BK_APRES_MIN * 60e3 && t <= maintenant + BK_AVANT_MIN * 60e3) ev.debut.push(m);
    if (sc && !faits['f|' + m.id] && t < maintenant && t > maintenant - BK_FIN_H * 3600e3) ev.fin.push([m, sc]);
  }
  return ev;
}
export function lignesBasketMatchs(type, L, favs, lang, maintenant) {
  const T = TXT_BK_M[lang] || TXT_BK_M.fr, out = [];
  for (const x of L || []) {
    const m = type === 'fin' ? x[0] : x;
    if (!['dom', 'ext'].some((c) => favs.has(`bk:eq:${m.comp}:${m[c].code}`))) continue;
    out.push(type === 'fin' ? T.fin(m, x[1]) : T.debut(m, heureParis(m.debut, lang), Date.parse(m.debut) <= maintenant));
  }
  return out;
}
export async function notifsBasketMatchs(env, lireDirect = null, maintenant = Date.now()) {
  if (!env.COFFRE) return { envoyes: 0 };
  const docs = [];
  for (const k of BASKET_R2) { const { doc } = await lireJson(env, k); if (doc && Array.isArray(doc.matchs)) docs.push(doc); }
  if (!docs.length) return { envoyes: 0, rien: true };
  const matchs = docs.flatMap((d) => d.matchs);
  const { doc: e0 } = await lireJson(env, ETAT_BK_MATCHS_R2);
  const etat = e0 || {};
  etat.faits = Object.fromEntries(Object.entries(etat.faits || {}).filter(([, t]) => maintenant - t < BK_GARDE_J * 86400e3));
  const nbaEnCours = matchs.some((m) => m && String(m.id || '')[0] === 'N' && m.statut !== 'termine' && Date.parse(m.debut) < maintenant && maintenant - Date.parse(m.debut) < 5 * 3600e3);
  let direct = null;
  if (lireDirect && nbaEnCours) { try { direct = (await lireDirect()) || null; } catch (e) { direct = null; } }
  const ev = evenementsBasketMatchs(matchs, direct, etat, maintenant);
  if (!ev.debut.length && !ev.fin.length) return { envoyes: 0, calme: true };
  for (const m of ev.debut) etat.faits['d|' + m.id] = maintenant;                  // l'état d'abord : jamais deux fois
  for (const [m] of ev.fin) etat.faits['f|' + m.id] = maintenant;
  await env.COFFRE.put(ETAT_BK_MATCHS_R2, JSON.stringify(etat));
  const { doc: I } = await lireJson(env, INDEX_R2);
  const qui = I && I.u ? Object.entries(I.u).filter(([, e]) => (e.j || []).some((k) => String(k).startsWith('bk:eq:'))) : [];
  if (!qui.length) return { envoyes: 0, personne: true };
  const lots = { fin: [], debut: [] };
  for (const [id, e] of qui) {
    const favs = new Set((e.j || []).filter((k) => String(k).startsWith('bk:eq:'))), T = TXT_BK_M[e.lang] || TXT_BK_M.fr;
    for (const type of ['fin', 'debut']) {
      const L = lignesBasketMatchs(type, ev[type], favs, e.lang, maintenant);
      if (!L.length) continue;
      lots[type].push({ id, msg: { titre: T[type + '_t'](L.length), texte: L.slice(0, 5).join(' · ') + (L.length > 5 ? ` (+${L.length - 5})` : ''),
        url: e.lang === 'en' ? '/basket?lang=en' : '/basket', tag: 'gsa-basket-' + type, libre: true } });
    }
  }
  let n = 0, prevus = 0;
  for (const [type, ttl] of [['fin', 6 * 3600], ['debut', 3600]]) {
    if (!lots[type].length) continue;
    prevus += lots[type].length;
    n += await distribuer(env, I, etat, lots[type], ttl);
  }
  if (prevus) await env.COFFRE.put(ETAT_BK_MATCHS_R2, JSON.stringify(etat));
  return { envoyes: n, prevus };
}

// ------------------------------------------------------------------ 961 : FOOT, les équipes suivies
// 13/12/2026 (paquet 961, Lucas : « étendre au foot ce qui existe pour le basket ») — favori « ft:eq:<div>:<équipe> »
// (ex. « ft:eq:F1:Lens »), posé sur la page foot (⭐ sur le détail d'un match). Trois alertes, dans le cron horaire :
//   1. « joue aujourd'hui » : une fois par jour de Paris (de 8 h à 13 h), les matchs du jour encore à venir, avec l'heure
//      de Paris et le % de victoire de l'algo quand le 1N2 est publié dans ce championnat (gratuit avec un compte
//      confirmé sur la page foot, comme au basket) ;
//   2. le coup d'envoi : les matchs qui commencent autour de ce passage (de 40 min avant à 25 min après : le cron est
//      horaire, les coups d'envoi tombent à :00, :15, :30 ou :45) ;
//   3. le résultat final : le score, dès que le direct (ESPN, /foot/direct.json) ou le coffre le donne.
// Comme au basket : pour tout compte confirmé qui a un appareil (« libre »), sans accès Plus. JAMAIS DEUX FOIS : l'état
// (notifs/etat_foot.json : le jour de l'alerte du matin, et une marque par match et par alerte, gardée 4 jours) est
// écrit au coffre AVANT l'envoi. Une marque vaut pour tous : un match déjà annoncé ne l'est plus, même à qui suit
// l'équipe ensuite. Aucune cote, aucun conseil.
export const ETAT_FOOT_R2 = 'notifs/etat_foot.json', FOOT_R2 = 'site/algo/foot.json';
export const FOOT_AVANT_MIN = 25, FOOT_APRES_MIN = 40, FOOT_FIN_H = 30, FOOT_GARDE_J = 4;
export const cleFoot = (div, nom) => `ft:eq:${div}:${nom}`;
export const TXT_FT = {
  fr: { jour_t: (n) => (n > 1 ? "⚽ Tes équipes jouent aujourd'hui" : "⚽ Ton équipe joue aujourd'hui"),
    jour: (m, h, n, pc) => `${m.dom} – ${m.ext} à ${h}` + (pc != null ? ` (l'algo : ${n} ${pc} %)` : ''),
    debut_t: () => "⚽ Coup d'envoi", debut: (m, h, parti) => `${m.dom} – ${m.ext} : ` + (parti ? `c'est parti (${h})` : `coup d'envoi à ${h}`),
    fin_t: () => '⚽ Résultat final', fin: (m, s) => `${m.dom} ${s[0]}-${s[1]} ${m.ext}` },
  en: { jour_t: (n) => (n > 1 ? '⚽ Your teams play today' : '⚽ Your team plays today'),
    jour: (m, h, n, pc) => `${m.dom} vs ${m.ext} at ${h}` + (pc != null ? ` (the algo: ${n} ${pc}%)` : ''),
    debut_t: () => '⚽ Kick-off', debut: (m, h, parti) => `${m.dom} vs ${m.ext}: ` + (parti ? `under way (${h})` : `kick-off at ${h}`),
    fin_t: () => '⚽ Full time', fin: (m, s) => `${m.dom} ${s[0]}-${s[1]} ${m.ext}` },
};
const scoreFoot = (m, direct) => {
  if (m.fini && Array.isArray(m.score) && m.score.length === 2 && m.score.every((x) => Number.isInteger(x))) return [m.score[0], m.score[1]];
  const d = direct && direct[m.id];
  return d && d.etat === 'fini' && Number.isInteger(d.a) && Number.isInteger(d.b) ? [d.a, d.b] : null;
};
// Ce qu'il y a à annoncer maintenant, sans rien changer à l'état : { jour: [match], debut: [match], fin: [[match, score]] }
// (« jour » vaut null hors de la fenêtre du matin ou si l'alerte du jour est déjà partie).
export function evenementsFoot(matchs, direct, etat, maintenant) {
  const faits = (etat && etat.faits) || {}, vus = new Set(), M = [];
  for (const m of matchs || []) {
    if (!m || !m.id || !m.dom || !m.ext || !Number.isFinite(Date.parse(m.debut)) || vus.has(m.id)) continue;
    vus.add(m.id); M.push(m);
  }
  M.sort((a, b) => Date.parse(a.debut) - Date.parse(b.debut) || String(a.id).localeCompare(String(b.id)));
  const h = heureDeParis(maintenant), auj = jourDeParis(maintenant), ev = { jour: null, debut: [], fin: [] };
  if (h >= 8 && h <= 13 && !(etat && etat.jour === auj))
    ev.jour = M.filter((m) => !m.fini && Date.parse(m.debut) > maintenant && jourDeParis(Date.parse(m.debut)) === auj);
  for (const m of M) {
    const t = Date.parse(m.debut), s = scoreFoot(m, direct);
    if (!s && !m.fini && !faits['d|' + m.id] && t > maintenant - FOOT_APRES_MIN * 60e3 && t <= maintenant + FOOT_AVANT_MIN * 60e3) ev.debut.push(m);
    if (s && !faits['f|' + m.id] && t < maintenant && t > maintenant - FOOT_FIN_H * 3600e3) ev.fin.push([m, s]);
  }
  return ev;
}
// 995 (14/12/2026, Lucas : « les alertes des équipes suivies, aussi en Coupe d'Europe ») — un match de coupe porte les
// noms ESPN (« CL:date:dom:ext ») alors que l'équipe est suivie sous son identité de championnat (« ft:eq:E0:Arsenal »).
// La clé « clubs » du bloc de chaque coupe (documents du foot, paquet 988 : nom ESPN → [championnat, nom]) fait le lien.
// Un club connu seulement par les coupes reste suivi sous « ft:eq:CL:<nom ESPN> » (les deux clés sont acceptées).
export const COUPES_FT = ['CL', 'EL', 'ECL'];
export function liensCoupes(doc) {
  const out = {};
  for (const c of COUPES_FT) {
    const t = doc && doc.competitions && doc.competitions[c] && doc.competitions[c].clubs;
    if (!t || typeof t !== 'object') continue;
    for (const [n, v] of Object.entries(t)) if (Array.isArray(v) && v.length === 2 && v[0] && v[1] && !out[n]) out[n] = [String(v[0]), String(v[1])];
  }
  return out;
}
// Les clés de favori qui désignent l'équipe « dom » ou « ext » d'un match (une seule en championnat, jusqu'à quatre en coupe :
// le nom ESPN sous chaque coupe — un favori posé un soir de Ligue des champions vaut aussi en Ligue Europa — et le championnat).
export function clesEquipe(m, c, liens) {
  const K = [cleFoot(m.div, m[c])];
  if (COUPES_FT.includes(m.div)) {
    for (const d of COUPES_FT) if (d !== m.div) K.push(cleFoot(d, m[c]));
    const v = liens && Object.prototype.hasOwnProperty.call(liens, m[c]) ? liens[m[c]] : null;
    if (v) K.push(cleFoot(v[0], v[1]));
  }
  return K;
}
// Les lignes d'un compte pour une alerte (une ligne par match, même s'il suit les deux équipes).
export function lignesFoot(type, L, favs, lang, maintenant, liens = null) {
  const T = TXT_FT[lang] || TXT_FT.fr, out = [];
  for (const x of L || []) {
    const m = type === 'fin' ? x[0] : x;
    const suit = (k) => clesEquipe(m, k, liens).some((cle) => favs.has(cle));
    const c = suit('dom') ? 'dom' : suit('ext') ? 'ext' : null;
    if (!c) continue;
    const h = heureParis(m.debut, lang);
    if (type === 'fin') out.push(T.fin(m, x[1]));
    else if (type === 'debut') out.push(T.debut(m, h, Date.parse(m.debut) <= maintenant));
    else {
      const q = m.p && m.p['1n2'], v = q && q[c === 'dom' ? '1' : '2'];
      out.push(T.jour(m, h, m[c], typeof v === 'number' ? Math.round(100 * v) : null));
    }
  }
  return out;
}
export async function notifsFoot(env, lireDirect = null, maintenant = Date.now()) {
  if (!env.COFFRE) return { envoyes: 0 };
  const { doc } = await lireJson(env, FOOT_R2);
  if (!doc || !Array.isArray(doc.matchs)) return { envoyes: 0, rien: true };       // pas de données : rien n'est marqué
  const { doc: e0 } = await lireJson(env, ETAT_FOOT_R2);
  const etat = e0 || {};
  etat.faits = Object.fromEntries(Object.entries(etat.faits || {}).filter(([, t]) => maintenant - t < FOOT_GARDE_J * 86400e3));
  const proches = doc.matchs.some((m) => m && !(m.fini && Array.isArray(m.score)) && Math.abs(Date.parse(m.debut) - maintenant) < 5 * 3600e3 && Date.parse(m.debut) < maintenant);
  let direct = null;
  if (lireDirect && proches) { try { direct = (await lireDirect()) || null; } catch (e) { direct = null; } }
  const liens = liensCoupes(doc);                                                  // 995 : coupe → identité de championnat
  try {                                                                            // 995 : la veille des buts (matchs de coupe proches)
    const V = veilleCoupes(doc.matchs, liens, maintenant), { doc: v0 } = await lireJson(env, FOOT_VEILLE_R2);
    if (JSON.stringify(V) !== JSON.stringify((v0 && v0.matchs) || [])) await env.COFFRE.put(FOOT_VEILLE_R2, JSON.stringify({ t: maintenant, matchs: V }));
  } catch (e) { /* jamais bloquant pour les trois alertes */ }
  const ev = evenementsFoot(doc.matchs, direct, etat, maintenant);
  if (!ev.jour && !ev.debut.length && !ev.fin.length) return { envoyes: 0, calme: true };
  // l'état d'abord (jamais deux fois, même si l'envoi s'interrompt), pour tous les matchs, suivis ou non
  if (ev.jour) etat.jour = jourDeParis(maintenant);
  for (const m of ev.debut) etat.faits['d|' + m.id] = maintenant;
  for (const [m] of ev.fin) etat.faits['f|' + m.id] = maintenant;
  await env.COFFRE.put(ETAT_FOOT_R2, JSON.stringify(etat));
  const { doc: I } = await lireJson(env, INDEX_R2);
  const qui = I && I.u ? Object.entries(I.u).filter(([, e]) => (e.j || []).some((k) => String(k).startsWith('ft:eq:'))) : [];
  if (!qui.length) return { envoyes: 0, personne: true };
  const lots = { fin: [], debut: [], jour: [] };
  for (const [id, e] of qui) {
    const favs = new Set((e.j || []).filter((k) => String(k).startsWith('ft:eq:'))), T = TXT_FT[e.lang] || TXT_FT.fr;
    for (const type of ['fin', 'debut', 'jour']) {
      const L = lignesFoot(type, ev[type], favs, e.lang, maintenant, liens);
      if (!L.length) continue;
      lots[type].push({ id, msg: { titre: T[type + '_t'](L.length), texte: L.slice(0, 5).join(' · ') + (L.length > 5 ? ` (+${L.length - 5})` : ''),
        url: e.lang === 'en' ? '/foot?lang=en' : '/foot', tag: 'gsa-foot-' + type, libre: true } });   // libre : compte confirmé, sans Plus
    }
  }
  let n = 0, prevus = 0;
  for (const [type, ttl] of [['fin', 6 * 3600], ['debut', 3600], ['jour', 8 * 3600]]) {
    if (!lots[type].length) continue;
    prevus += lots[type].length;
    n += await distribuer(env, I, etat, lots[type], ttl);
  }
  if (prevus) await env.COFFRE.put(ETAT_FOOT_R2, JSON.stringify(etat));             // le compteur du jour par compte
  return { envoyes: n, prevus };
}

// ------------------------------------------------------------------ 995 : FOOT, les buts des matchs de coupe suivis
// 14/12/2026 (paquet 995, Lucas : « coup d'envoi, buts si le direct le permet, résultat ») — les trois alertes du 961
// passent dans le cron HORAIRE : un but y arriverait une heure trop tard. Les buts des matchs de COUPE passent donc par le
// cron de la minute, en deux temps pour ne presque rien lire hors des soirs de match :
//   1. à chaque passage horaire, notifsFoot écrit la VEILLE (notifs/foot_veille.json) : les matchs de coupe pas encore
//      finis qui commencent dans les 75 minutes ou ont commencé depuis moins de 3 h 30, avec les clés de favori de
//      chaque équipe (nom ESPN et identité de championnat) ;
//   2. chaque minute, notifsButsFoot lit la veille (une lecture) ; s'il y a un match en cours, il lit le direct des coupes
//      concernées (ESPN, comme /foot/direct.json) et compare le score au dernier score vu (notifs/etat_foot_buts.json) :
//      un score qui monte = une alerte « But ! » aux comptes qui suivent l'une des deux équipes. La première lecture d'un
//      match ne fait que poser le score (pas d'alerte) ; un but annulé corrige le score sans alerte ; un match fini au
//      direct n'est plus relu. L'état est écrit AVANT l'envoi (jamais deux fois). Compte confirmé, sans accès Plus.
// Le résultat final reste l'alerte « fin » du passage horaire. Aucune cote, aucun conseil.
export const FOOT_VEILLE_R2 = 'notifs/foot_veille.json', ETAT_BUTS_R2 = 'notifs/etat_foot_buts.json';
export const VEILLE_AVANT_MIN = 75, VEILLE_APRES_MIN = 210, BUTS_GARDE_H = 8;
export const TXT_BUT = {
  fr: { t: () => '⚽ But !', l: (m, a, b, qui, d) => (qui ? `But de ${qui} ! ` : '') + `${m.dom} ${a}-${b} ${m.ext}` + (d ? ` (${d})` : '') },
  en: { t: () => '⚽ Goal!', l: (m, a, b, qui, d) => (qui ? `${qui} score! ` : '') + `${m.dom} ${a}-${b} ${m.ext}` + (d ? ` (${d})` : '') },
};
export function veilleCoupes(matchs, liens, maintenant) {
  const out = [], vus = new Set();
  for (const m of matchs || []) {
    if (!m || !m.id || !m.dom || !m.ext || !COUPES_FT.includes(m.div) || vus.has(m.id)) continue;
    const t = Date.parse(m.debut);
    if (!Number.isFinite(t) || (m.fini && Array.isArray(m.score)) || t > maintenant + VEILLE_AVANT_MIN * 60e3 || t <= maintenant - VEILLE_APRES_MIN * 60e3) continue;
    vus.add(m.id);
    out.push({ id: m.id, div: m.div, debut: m.debut, dom: m.dom, ext: m.ext, k: { dom: clesEquipe(m, 'dom', liens), ext: clesEquipe(m, 'ext', liens) } });
  }
  return out.sort((a, b) => Date.parse(a.debut) - Date.parse(b.debut) || String(a.id).localeCompare(String(b.id)));
}
// Les buts à annoncer (sans rien envoyer) : { buts: [{ m, a, b, cote, detail }], vus: { id: [a, b, t, fini] } }.
export function butsFoot(enCours, direct, vus, maintenant) {
  const buts = [], S = { ...(vus || {}) };
  for (const m of enCours || []) {
    const d = direct && direct[m.id];
    if (!d || !Number.isInteger(d.a) || !Number.isInteger(d.b) || d.a < 0 || d.b < 0) continue;
    const p = S[m.id];
    if (Array.isArray(p) && (d.a > p[0] || d.b > p[1]) && d.a + d.b > p[0] + p[1])
      buts.push({ m, a: d.a, b: d.b, cote: d.a > p[0] && d.b > p[1] ? null : d.a > p[0] ? 'dom' : 'ext', detail: d.etat === 'live' ? String(d.detail || '').slice(0, 12) : '' });
    S[m.id] = [d.a, d.b, maintenant, d.etat === 'fini' ? 1 : 0];
  }
  return { buts, vus: S };
}
export async function notifsButsFoot(env, lireDirect = null, maintenant = Date.now()) {
  if (!env.COFFRE || !lireDirect) return { envoyes: 0 };
  const { doc: V } = await lireJson(env, FOOT_VEILLE_R2);
  const live = ((V && V.matchs) || []).filter((m) => m && m.id && m.k && Date.parse(m.debut) <= maintenant && maintenant < Date.parse(m.debut) + VEILLE_APRES_MIN * 60e3);
  if (!live.length) return { envoyes: 0, calme: true };
  const { doc: e0 } = await lireJson(env, ETAT_BUTS_R2);
  const etat = e0 || {};
  etat.s = Object.fromEntries(Object.entries(etat.s || {}).filter(([, v]) => Array.isArray(v) && maintenant - v[2] < BUTS_GARDE_H * 3600e3));
  const enCours = live.filter((m) => !(etat.s[m.id] && etat.s[m.id][3]));
  if (!enCours.length) return { envoyes: 0, calme: true };
  let direct = null;
  try { direct = (await lireDirect([...new Set(enCours.map((m) => m.div))])) || null; } catch (e) { direct = null; }
  if (!direct) return { envoyes: 0, sans_direct: true };
  const avant = JSON.stringify(etat.s), { buts, vus } = butsFoot(enCours, direct, etat.s, maintenant);
  for (const [k, v] of Object.entries(vus)) if (etat.s[k] && etat.s[k][0] === v[0] && etat.s[k][1] === v[1] && etat.s[k][3] === v[3]) vus[k] = etat.s[k];   // rien de neuf : pas d'écriture
  etat.s = vus;
  if (JSON.stringify(etat.s) !== avant) await env.COFFRE.put(ETAT_BUTS_R2, JSON.stringify(etat));   // l'état d'abord
  if (!buts.length) return { envoyes: 0 };
  const { doc: I } = await lireJson(env, INDEX_R2);
  const lots = [];
  for (const [id, e] of I && I.u ? Object.entries(I.u) : []) {
    const favs = new Set((e.j || []).filter((k) => String(k).startsWith('ft:eq:')));
    if (!favs.size) continue;
    const T = TXT_BUT[e.lang] || TXT_BUT.fr;
    const L = buts.filter((x) => [...x.m.k.dom, ...x.m.k.ext].some((k) => favs.has(k))).map((x) => T.l(x.m, x.a, x.b, x.cote ? x.m[x.cote] : null, x.detail));
    if (L.length) lots.push({ id, msg: { titre: T.t(), texte: L.slice(0, 5).join(' · '), url: e.lang === 'en' ? '/foot?lang=en' : '/foot', tag: 'gsa-foot-but', libre: true } });
  }
  if (!lots.length) return { envoyes: 0, personne: true };
  const n = await distribuer(env, I, etat, lots, 600);
  await env.COFFRE.put(ETAT_BUTS_R2, JSON.stringify(etat));                         // le compteur du jour par compte
  return { envoyes: n, prevus: lots.length };
}

// ------------------------------------------------------------------ 925 : NBA, une projection de joueur qui bouge
// 13/12/2026 (paquet 925, Lucas : « on fait tout ») — quand le rapport officiel des blessures fait bouger les points attendus
// d'un joueur suivi (« bk:j:<id> ») d'au moins 2,5 points et 15 % (basket/nba/previsions_nba.py, alertes_projections :
// doc.projections_bougent du fichier complet), une notification, accès Plus seulement, une seule fois par joueur, match
// et nouvelle valeur, avant le début du match. État à part (notifs/etat_projections.json). Aucune cote.
export const ETAT_PROJ_R2 = 'notifs/etat_projections.json', NBA_R2 = 'site/algo/nba.json';
export const TXT_PROJ = {
  fr: { t: (h) => (h ? '📈 Projection en hausse' : '📉 Projection en baisse'),
    l: (a) => `${nomJoueurBk(a.nom)} (${a.equipe || ''}) : ${String(a.avant).replace('.', ',')} → ${String(a.apres).replace('.', ',')} points attendus, après le rapport des blessures` },
  en: { t: (h) => (h ? '📈 Projection up' : '📉 Projection down'),
    l: (a) => `${nomJoueurBk(a.nom)} (${a.equipe || ''}): ${a.avant} → ${a.apres} points expected, after the injury report` },
};
export const cleAlerte = (a) => `${a.match}|${a.id}|${a.apres}`;
export async function notifsProjections(env, maintenant = Date.now()) {
  if (!env.COFFRE) return { envoyes: 0 };
  const { doc } = await lireJson(env, NBA_R2);
  const A = ((doc && doc.projections_bougent) || []).filter((a) => a && a.id && Number.isFinite(Date.parse(a.debut)) && Date.parse(a.debut) > maintenant);
  if (!A.length) return { envoyes: 0, rien: true };
  const { doc: I } = await lireJson(env, INDEX_R2);
  const qui = I && I.u ? Object.entries(I.u).filter(([, e]) => (e.j || []).some((k) => String(k).startsWith('bk:j:'))) : [];
  if (!qui.length) return { envoyes: 0, personne: true };
  const { doc: e0 } = await lireJson(env, ETAT_PROJ_R2);
  const etat = e0 || {};
  const faits = Object.fromEntries(Object.entries(etat.faits || {}).filter(([, t]) => maintenant - t < 3 * 86400e3));
  const nouvelles = A.filter((a) => !faits[cleAlerte(a)]);
  if (!nouvelles.length) return { envoyes: 0, deja: true };
  const envois = [];
  for (const [id, e] of qui) {
    const favs = new Set(e.j || []);
    const L = nouvelles.filter((a) => favs.has(`bk:j:${a.id}`));
    if (!L.length) continue;
    const T = TXT_PROJ[e.lang] || TXT_PROJ.fr;
    envois.push({ id, msg: { titre: T.t(L[0].apres > L[0].avant), texte: L.slice(0, 3).map(T.l).join(' · '),
      url: e.lang === 'en' ? '/basket?lang=en' : '/basket', tag: 'gsa-projection' } });   // pas « libre » : Plus seulement
  }
  for (const a of nouvelles) faits[cleAlerte(a)] = maintenant;
  etat.faits = faits;
  const n = envois.length ? await distribuer(env, I, etat, envois, 6 * 3600) : 0;
  await env.COFFRE.put(ETAT_PROJ_R2, JSON.stringify(etat));
  return { envoyes: n, prevus: envois.length };
}

// ------------------------------------------------------------------ 510 : TENNIS DE TABLE
// 27/11/2026 (paquet 510, Lucas : « ok pour le système de favoris sur le tennis de table ») — mêmes favoris (préfixe
// « tt: » : joueur « tt:<nom> », match « tt:<numéro> »), mêmes appareils, même réserve Plus. La source est la page du
// tennis de table (site/algo/tt.json, refaite chaque heure par tennis_de_table/pronostics_tt.py) : il n'y a pas de
// direct point par point, donc trois messages seulement — le matin (« tes favoris jouent aujourd'hui »), le début
// (match vu commencé), le résultat (avec ce que l'algo avait annoncé, figé à l'heure prévue). Lu au plus une fois par
// passage horaire (genere_le inchangé : rien). État à part (notifs/etat_tt.json) : pas de conflit avec le tennis.
export const ETAT_TT_R2 = 'notifs/etat_tt.json', TT_R2 = 'site/algo/tt.json', TT_URL = '/tennis-de-table';
export const TXT_TT = {
  fr: { matin_t: '🏓 Tes favoris jouent aujourd\'hui', debut_t: '▶️ Début du match (tennis de table)' },
  en: { matin_t: '🏓 Your favourites play today', debut_t: '▶️ Match started (table tennis)' },
};
// 27/11/2026 (paquet 521, Lucas : « les favoris et les notifications » du badminton) — exactement le même système que
// le tennis de table (préfixe « bad: », page site/algo/bad.json refaite chaque heure par
// badminton/pronostics_badminton.py, état à part notifs/etat_bad.json) : le matin, le début, le résultat.
export const ETAT_BAD_R2 = 'notifs/etat_bad.json', BAD_R2 = 'site/algo/bad.json', BAD_URL = '/badminton';
export const TXT_BAD = {
  fr: { matin_t: '🏸 Tes favoris jouent aujourd\'hui', debut_t: '▶️ Début du match (badminton)' },
  en: { matin_t: '🏸 Your favourites play today', debut_t: '▶️ Match started (badminton)' },
};
export const SPORTS_PAGE = Object.freeze({
  tt: { prefixe: 'tt:', etat: ETAT_TT_R2, source: TT_R2, url: TT_URL, txt: TXT_TT, tag: 'gsa-tt-' },
  bad: { prefixe: 'bad:', etat: ETAT_BAD_R2, source: BAD_R2, url: BAD_URL, txt: TXT_BAD, tag: 'gsa-bad-' },
});
export function interessesPage(I, m, S = SPORTS_PAGE.tt) {
  const out = [], km = S.prefixe + m.id, kh = S.prefixe + m.h, ka = S.prefixe + m.a;
  for (const [id, e] of Object.entries((I && I.u) || {}))
    if ((e.m || []).includes(km) || (e.j || []).includes(kh) || (e.j || []).includes(ka)) out.push(id);
  return out;
}
export const interessesTT = (I, m) => interessesPage(I, m, SPORTS_PAGE.tt);
const scoreTT = (m) => { let h = 0, a = 0; for (const [x, y] of m.manches || []) { if (x > y) h++; else if (y > x) a++; } return [h, a]; };
export function messagePage(type, m, lang, S = SPORTS_PAGE.tt) {
  const T = TXT[lang] || TXT.fr, U = S.txt[lang] || S.txt.fr, tag = S.tag + m.id, url = S.url;
  const mm = { home: m.h, away: m.a };
  if (type === 'debut') return { titre: U.debut_t, texte: T.debut(mm), url, tag };
  if (type === 'fin') {
    const qui = m.g === 1 ? 'h' : 'a', g = qui === 'h' ? m.h : m.a, p = qui === 'h' ? m.a : m.h;
    const [sh, sa] = scoreTT(m), sc = qui === 'h' ? `${sh}-${sa}` : `${sa}-${sh}`;
    let algo = '';
    if (Number.isFinite(m.p_h)) {
      const fav = m.p_h >= 0.5 ? 'h' : 'a', pf = Math.round((fav === 'h' ? m.p_h : 1 - m.p_h) * 100);
      algo = fav === qui ? T.algo_ok(g, pf) : T.algo_ko(fav === 'h' ? m.h : m.a, pf);
    }
    return { titre: T.fin_t(g, p), texte: algo ? T.fin(sc, algo) : sc, url, tag };
  }
  return null;
}
export const messageTT = (type, m, lang) => messagePage(type, m, lang, SPORTS_PAGE.tt);
export async function notifsPage(env, S, maintenant = Date.now()) {
  if (!env.COFFRE) return { envoyes: 0 };
  const { doc: I } = await lireJson(env, INDEX_R2);
  if (!I || !I.u || !Object.values(I.u).some((e) => [...(e.j || []), ...(e.m || [])].some((k) => String(k).startsWith(S.prefixe))))
    return { envoyes: 0, rien: true };                              // aucun favori de ce sport : rien du tout
  const { doc: e0 } = await lireJson(env, S.etat);
  const etat = e0 || {}, jour = new Date(maintenant).toISOString().slice(0, 10);
  const matinDu = new Date(maintenant).getUTCHours() >= 7 && etat.matin !== jour;
  const { doc: D } = await lireJson(env, S.source);
  if (!D || !Array.isArray(D.matchs) || (D.genere_le === etat.genere && !matinDu)) return { envoyes: 0 };
  etat.vus = etat.vus || {};
  const envois = [];
  for (const m of D.matchs) {
    if (!m || m.id == null) continue;
    const ids = interessesPage(I, m, S), k = String(m.id), v = etat.vus[k];
    if (!ids.length) continue;
    let type = null;
    const age = maintenant - m.t * 1000;                         // un vieux match (favori ajouté après coup) : rien
    if (m.statut === 'en_cours' && !v && age < 3 * 3600e3) type = 'debut';
    else if (m.statut === 'termine' && (m.g === 1 || m.g === 2) && (!v || v.e !== 'fin') && age < 8 * 3600e3) type = 'fin';
    if (!type) continue;
    etat.vus[k] = { e: type, le: maintenant };
    if (!etat.genere) continue;                                  // tout premier passage : on note, on n'envoie rien
    for (const id of ids) envois.push({ id, msg: messagePage(type, m, (I.u[id] || {}).lang, S) });
  }
  if (matinDu) {
    etat.matin = jour;
    const fin = maintenant + 24 * 3600e3, p = S.prefixe;
    const aVenir = D.matchs.filter((m) => m.statut === 'a_venir' && m.t * 1000 >= maintenant && m.t * 1000 < fin).sort((a, b) => a.t - b.t);
    for (const [id, e] of Object.entries(I.u)) {
      const T = TXT[e.lang] || TXT.fr, U = S.txt[e.lang] || S.txt.fr, L = [];
      for (const m of aVenir) {
        const fj = (e.j || []).includes(p + m.h) ? m.h : (e.j || []).includes(p + m.a) ? m.a : (e.m || []).includes(p + m.id) ? m.h : null;
        if (fj) L.push(T.ligne(fj, heureParis(new Date(m.t * 1000).toISOString(), e.lang), fj === m.h ? m.a : m.h));
      }
      if (L.length) envois.push({ id, msg: { titre: U.matin_t, texte: T.matin(L.slice(0, 6)) + (L.length > 6 ? ` (+${L.length - 6})` : ''), url: S.url, tag: S.tag + 'matin' } });
    }
  }
  for (const [k, v] of Object.entries(etat.vus)) if (maintenant - ((v && v.le) || 0) > 72 * 3600e3) delete etat.vus[k];
  etat.genere = D.genere_le;
  const n = envois.length ? await distribuer(env, I, etat, envois.filter((x) => x.msg), 3600) : 0;
  await env.COFFRE.put(S.etat, JSON.stringify(etat));
  return { envoyes: n, prevus: envois.length };
}
export const notifsTT = (env, maintenant = Date.now()) => notifsPage(env, SPORTS_PAGE.tt, maintenant);
export const notifsBad = (env, maintenant = Date.now()) => notifsPage(env, SPORTS_PAGE.bad, maintenant);   // 521

// GET /compte/api/push/cle : la clé publique VAPID (pour pushManager.subscribe)
export async function clePublique(env) { return (await clesVapid(env)).publique; }
