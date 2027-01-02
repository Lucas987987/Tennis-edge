// Comptes des abonnés Game Set Algo (23/11/2026, paquet 377).
//
// Décisions de Lucas : le site reste ouvert, UN match offert par jour (le match du jour), tout le reste réservé à
// l'accès Plus ; un seul accès, payé à la semaine, au mois, au trimestre ou à l'année ; pas encore de paiement
// (l'accès est donné à la main depuis /compte/admin) ; un compte utilisateur avec e-mail et mot de passe ; les
// e-mails partent par Brevo (secret BREVO_API_KEY du worker).
//
// Stockage : R2 (bucket du coffre), préfixe comptes/ — jamais servi par le site (publique ne lit que site/algo/,
// prive que prive/). Un objet par compte : comptes/u/<sha256 de l'e-mail>.json. Aucune donnée de paiement.
// Mots de passe : PBKDF2-SHA256, 100 000 tours, sel de 16 octets. Session : cookie signé (HMAC, clé tirée de
// CLE_PRIVEE), HttpOnly, Secure, SameSite=Lax, 90 jours ; un changement de mot de passe ferme toutes les sessions.
// Liens envoyés par e-mail (vérification, nouveau mot de passe) : signés, valables 48 h / 1 h, à usage unique.

import { adminVentes, factureClient, demandeAbonnement, TARIFS, PROMO_FONDATEUR, LANCEMENT, lancementActif, attribuerFondateur, renvoyerRib } from './ventes.js';   // 1043 : + offre de lancement
import { routePush, suivreCompte, clePublique } from './notifs.js';
import { lienAgenda } from './agenda.js';   // 1245   // 483 : notifications des favoris
import { creerPaiement, carteActive, modeTest, etatStripe, paiementsCarte, creerAchat } from './stripe.js';
import { repVentesEtude } from './etudes.js';   // 1100 : étude Kalshi vendue à l'unité (carte de l'administration)
import { exportFoule } from './arena.js';   // 558   // 554 : paiement par carte (Stripe Checkout)
import { vueRenouvellement, reactiverRenouvellement, arreterSiSuppression, statsRenouvellements } from './renouvellement.js';   // 1107 : renouvellement automatique
import { attributionCompte, noter, adminEntonnoir, CARTE_ADMIN, SCRIPT_CARTE } from './entonnoir.js';   // 1108 (21/12/2026, Lucas : « savoir ce qui fait vendre ») : source d'un compte, compteurs agrégés, page /compte/admin/ventes
import { adminCombines, CARTE_COMBINES } from './combines.js';   // 1141 (27/12/2026, Lucas : « fais le basket avec la NBA et les joueurs, et le foot ») : prix juste des combinés, privé

export const COOKIE_COMPTE = 'gsa_compte';
export const FORMULES = Object.freeze({ semaine: 7, mois: 31, trimestre: 92, annee: 366, offert: null, illimite: null,
  admin: null, pass_open: null });   // 1157 : pass_open = tout Plus jusqu'à la fin de l'Open d'Australie (date fixe)
// 1157 (29/12/2026, Lucas : « Oui » au PASS OPEN D'AUSTRALIE) — un produit à part, pas une promotion sur Plus : tout l'accès
// Plus jusqu'au lendemain de la finale (01/02/2027 23:59, heure de Paris), 4,99 € en paiement unique par carte, vendu dès
// le 29/12/2026 (1158, Lucas : « La vente dès maintenant ») et jusqu'au 31/01/2027 inclus (heure de Paris). Jamais de renouvellement automatique ;
// refusé à un compte qui a déjà un accès Plus en cours. Prix fixé ICI, jamais par le navigateur.
export const PASS_OPEN = Object.freeze({ prix: 4.99, vente_du: '2026-12-28T23:00:00Z', vente_jusqu_au: '2027-01-31T22:59:59Z',
  fin: '2027-02-01T22:59:59Z' });
export const passOuvert = (t = Date.now()) => t >= Date.parse(PASS_OPEN.vente_du) && t <= Date.parse(PASS_OPEN.vente_jusqu_au);                     // 380 : admin = accès Plus illimité + sections internes du site
const SESSION_J = 90, VERIF_H = 48, REINIT_H = 1, ITER = 100000;
const MAX_ECHECS = 10, BLOCAGE_MIN = 15, ENVOI_MIN_S = 120, ENVOIS_JOUR = 250;

const te = new TextEncoder();
const b64u = (u8) => btoa(String.fromCharCode(...u8)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const deb64u = (s) => Uint8Array.from(atob(String(s).replace(/-/g, '+').replace(/_/g, '/')), (c) => c.charCodeAt(0));
const hex = (u8) => [...u8].map((x) => x.toString(16).padStart(2, '0')).join('');

export function normaliser(email) {
  const e = String(email || '').trim().toLowerCase();
  return /^[^\s@<>"']{1,64}@[^\s@<>"']{1,190}\.[a-z]{2,24}$/.test(e) ? e : null;
}
export async function idCompte(email) {
  return hex(new Uint8Array(await crypto.subtle.digest('SHA-256', te.encode('gsa:' + email))));
}
function egal(a, b) {
  const x = te.encode(String(a || '')), y = te.encode(String(b || ''));
  let d = x.length ^ y.length;
  for (let i = 0; i < Math.max(x.length, y.length); i++) d |= (x[i] || 0) ^ (y[i] || 0);
  return d === 0;
}
async function cleHmac(env) {
  const base = await crypto.subtle.importKey('raw', te.encode(String(env.CLE_PRIVEE)), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const brut = new Uint8Array(await crypto.subtle.sign('HMAC', base, te.encode('comptes-gamesetalgo-v1')));
  return crypto.subtle.importKey('raw', brut, { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
}
export async function signer(env, texte) {   // 640 : exportée (lien de désinscription des annonces)
  return b64u(new Uint8Array(await crypto.subtle.sign('HMAC', await cleHmac(env), te.encode(texte))));
}
export async function hacher(mdp, selB64, iter = ITER) {
  // iter : tours PBKDF2 (variable PBKDF2_TOURS du worker pour les nouveaux mots de passe ; chaque compte garde les siens)
  iter = Math.max(10000, Math.min(100000, Number(iter) || ITER));
  const sel = selB64 ? deb64u(selB64) : crypto.getRandomValues(new Uint8Array(16));
  const k = await crypto.subtle.importKey('raw', te.encode(String(mdp)), 'PBKDF2', false, ['deriveBits']);
  const bits = new Uint8Array(await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt: sel, iterations: iter }, k, 256));
  return { sel: b64u(sel), hash: b64u(bits), iter };
}

// --------------------------------------------------------------------------------------------- stockage
const chemin = (id) => `comptes/u/${id}.json`;
export async function lire(env, id) {
  try {
    const o = await env.COFFRE.get(chemin(id));
    return o ? JSON.parse(await o.text()) : null;
  } catch (e) { return null; }
}
export async function ecrire(env, u) {
  await env.COFFRE.put(chemin(u.id), JSON.stringify(u), { httpMetadata: { contentType: 'application/json' } });
}

// 1107 (21/12/2026, Lucas : « le renouvellement automatique ») : prélèvement automatique EN ÉCHEC pendant que Stripe
// réessaie → l'accès reste GRACE_ECHEC_J jours au plus après la fin de la période payée (jamais plus) ; si le paiement
// passe, la nouvelle période part de l'ancienne échéance (ces jours ne sont pas offerts en plus, ventes.renouvellementRecu).
export const GRACE_ECHEC_J = 3;
export function abonne(u, maintenant = Date.now()) {
  const a = (u && u.acces) || {};
  if (a.formule === 'illimite' || a.formule === 'admin') return true;
  if (!a.jusqu_au) return false;
  const fin = Date.parse(a.jusqu_au), ab = u.abonnement;
  if (fin > maintenant) return true;
  return !!(ab && ab.renouvellement && ab.statut === 'echec' && ab.stripe_subscription && fin + GRACE_ECHEC_J * 86400e3 > maintenant);
}
export const estAdmin = (u) => !!u && (u.acces || {}).formule === 'admin';
// 23/11/2026 (paquet 384) : référence de virement propre au compte (6 caractères de l'identifiant), à mettre dans le
// libellé du virement pour retrouver le compte. Elle ne révèle rien : l'identifiant est une empreinte de l'e-mail.
export const referenceVirement = (u) => 'GSA-' + String(u.id || '').slice(0, 6).toUpperCase();
// 01/12/2026 (paquet 602, Lucas : « si la demande n'est pas validée 4 jours après la relance, elle est annulée
// automatiquement ») — date de la relance d'une demande (u.relance_le depuis 602 ; avant : l'historique, sinon 48 h après
// la demande) et date de son annulation automatique.
export const ANNULE_J = 4;
export function relanceDe(u) {
  if (!u || !u.demande || !u.demande.le || u.relance_demande !== u.demande.le) return null;
  if (u.relance_le) return u.relance_le;
  const h = (u.historique || []).filter((x) => /^relance/.test(String(x.demande || ''))).pop();
  return h && h.le ? h.le : new Date(Date.parse(u.demande.le) + 48 * 3600e3).toISOString();
}
export const annulationDe = (u) => { const r = relanceDe(u); return r ? new Date(Date.parse(r) + ANNULE_J * 86400e3).toISOString() : null; };
// 12/12/2026 (paquet 896, Lucas : « 1 abonné payant pour 20 comptes gratuits » → « on fait 1-2 ») — règles écrites avant :
// 1. QUESTION DE FIN D'ACCÈS : un compte confirmé, sans Plus aujourd'hui, dont un accès Plus (essai, code, parrainage,
//    abonnement) est terminé, et qui n'a pas encore répondu, voit UNE question : « Qu'est-ce qui t'a manqué pour passer
//    à Plus ? » (AVIS_CHOIX, en un appui ; un mot libre facultatif, AVIS_TEXTE_MAX caractères). « Ne plus demander »
//    compte comme une réponse (« passe »). Réponse gardée dans le compte (avis_plus), visible dans /compte/admin, et
//    signalée sur le canal Telegram du site (sans l'adresse).
// 2. USAGE DES COMPTES : à chaque ouverture du site connecté (/compte/api/moi), le jour (UTC) est noté UNE fois par jour
//    (jours_vus : les JOURS_VUS_MAX derniers ; jours_total : le compte de tous). /compte/admin montre le dernier jour,
//    les jours actifs sur 30 jours et en tout, et la liste des comptes gratuits les plus actifs. Rien d'autre (pas de
//    pages vues par compte). Écrit dans la page Confidentialité.
export const AVIS_CHOIX = ['prix', 'valeur', 'contenu', 'curieux', 'autre', 'passe'];
export const AVIS_TEXTE_MAX = 300, JOURS_VUS_MAX = 90;
export function noterVisite(u, maintenant = Date.now()) {
  const j = new Date(maintenant).toISOString().slice(0, 10);
  if (!u || u.vu_jour === j) return false;
  u.vu_jour = j;
  u.jours_vus = [...(Array.isArray(u.jours_vus) ? u.jours_vus : []), j].slice(-JOURS_VUS_MAX);
  u.jours_total = (u.jours_total || 0) + 1;
  return true;
}
export function avisDemande(u, maintenant = Date.now()) {
  const fin = Date.parse(((u && u.acces) || {}).jusqu_au || '');
  return !!u && !!u.verifie && !u.avis_plus && !estAdmin(u) && !abonne(u, maintenant) && Number.isFinite(fin) && fin <= maintenant;
}
const actifs30 = (u, maintenant = Date.now()) => {
  const d = new Date(maintenant - 29 * 86400e3).toISOString().slice(0, 10);
  return (Array.isArray(u.jours_vus) ? u.jours_vus : []).filter((j) => j >= d).length;
};
function vueCompte(u) {
  return { email: u.email, verifie: !!u.verifie, abonne: abonne(u), admin: estAdmin(u), formule: (u.acces || {}).formule || null,
    jusqu_au: (u.acces || {}).jusqu_au || null, cree: u.cree, fondateur: (u.fondateur || {}).le || null,
    reference: referenceVirement(u), paye: !!(u.acces || {}).paye, factures: u.factures || [],
    paye_reel: (u.factures || []).length > Object.values(u.achats || {}).filter((x) => x && x.numero).length,   // 978 : un vrai paiement = au moins une facture (les tests « sans facture » ne comptent pas) ; 1100 : hors factures d'achats à l'unité
    achats: Object.keys(u.achats || {}),   // 1100 : produits achetés à l'unité (étude Kalshi) ; jamais un accès Plus
    desactive: u.desactive ? { le: u.desactive.le || null, raison: u.desactive.raison || null } : null,   // 978
    acces_immediat: (u.acces_immediat || {}).le || null, fondateur_place: u.fondateur_place || null,   // 474 : toujours visible
    sans_mdp: !u.hash, google: !!u.google, relance_verif: u.relance_verif || null,   // 624
    origine: u.origine || null, verifie_le: u.verifie_le || null,   // 848
    essai: u.essai_le || null,   // 615
    fondateur_perdu: !!u.fondateur_perdu, fondateur_tarif: !!(u.acces || {}).fondateur_tarif, promo_longue: !!u.promo_longue,   // 608
    demande: u.demande ? { le: u.demande.le, formule: u.demande.formule, montant: u.demande.montant, fondateur: !!u.demande.fondateur,
      relance: relanceDe(u), annulation: annulationDe(u) } : null,   // 602
    favoris: favorisDe(u), appareils: Array.isArray(u.push) ? u.push.length : 0,   // 483
    parrainage: u.verifie && u.parrain_code ? { code: u.parrain_code, filleuls: (u.filleuls || []).length,
      semaines: (u.filleuls || []).filter((f) => f.ok).length, max_mois: PARRAIN_MAX_MOIS } : null,   // 573
    vu_jour: u.vu_jour || null, actifs_30j: actifs30(u), jours_total: u.jours_total || 0,   // 896 : usage
    avis_plus: u.avis_plus || null, avis_demande: avisDemande(u),   // 896 : question de fin d'accès
    mail_matin: !!u.mail_matin,   // 1036 : l'e-mail du matin, coché par le compte
    renouvellement: vueRenouvellement(u) };   // 1107 : renouvellement automatique (statut, formule, prochaine échéance ; jamais les identifiants Stripe)
}
// 29/11/2026 (paquet 573, Lucas : « parrainage : un ami s'inscrit avec ton lien et vous gagnez chacun une semaine Plus ») —
// chaque compte confirmé reçoit un code tiré au hasard (8 caractères, index parrainage/codes/<code>.json → compte) ;
// le lien /?parrain=<code> est retenu par la page et envoyé avec l'inscription. Quand le filleul CONFIRME son adresse
// (nouveau compte seulement, jamais soi-même), chacun reçoit PARRAIN_JOURS jours d'accès Plus (prolonge un accès en
// cours, ne touche pas à un accès illimité) ; au plus PARRAIN_MAX_MOIS parrainages récompensés par mois et par parrain.
export const PARRAIN_JOURS = 7, PARRAIN_MAX_MOIS = 5, CODE_PARRAIN = /^[A-HJ-NP-Z2-9]{8}$/;
const cleParrain = (c) => `parrainage/codes/${c}.json`;
function codeHasard() {
  const A = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789', r = crypto.getRandomValues(new Uint8Array(8));
  return [...r].map((x) => A[x % A.length]).join('');
}
export async function codeParrain(env, u) {
  if (!u || !u.verifie || u.parrain_code) return false;
  for (let i = 0; i < 5; i++) {
    const c = codeHasard();
    if (await env.COFFRE.get(cleParrain(c))) continue;
    await env.COFFRE.put(cleParrain(c), JSON.stringify({ id: u.id, le: new Date().toISOString() }), { httpMetadata: { contentType: 'application/json' } });
    u.parrain_code = c;
    return true;
  }
  return false;
}
export function offrirJours(u, jours, origine, maintenant = Date.now()) {
  const a = u.acces || {};
  if (a.formule === 'illimite' || a.formule === 'admin') return false;
  const actif = abonne(u, maintenant), depart = Math.max(maintenant, Date.parse(a.jusqu_au || 0) || 0);
  u.acces = { ...(actif ? a : { formule: 'offert' }), jusqu_au: new Date(depart + jours * 86400e3).toISOString(), ...(actif ? {} : { donne_le: new Date(maintenant).toISOString() }) };
  u.historique = [...(u.historique || []).slice(-19), { le: new Date(maintenant).toISOString(), formule: actif ? (a.formule || 'offert') : 'offert', jours, origine }];
  return true;
}
// 01/12/2026 (paquet 615, Lucas : « 3 jours offerts pour la création d'un compte + tous les comptes fondateurs qui
// existent ») — ESSAI_JOURS jours d'accès Plus, une seule fois par compte (u.essai_le), donnés quand l'adresse est
// CONFIRMÉE (pas à la simple inscription). Même règle que le parrainage (offrirJours) : prolonge un accès en cours sans
// toucher à ce qui a été payé, rien sur un accès illimité ou admin. Un accès offert n'est jamais « payé » : il ne compte
// ni dans les factures ni dans le délai du tarif fondateur (ventes.fondateurPerdu ne regarde que les accès payés).
// Durée : variable ESSAI_JOURS du worker (wrangler.toml, « 3 ») ; absente ou « 0 » = pas d'essai (interrupteur).
export const ESSAI_FONDATEURS = 'comptes/essai_fondateurs_615.json';
export const joursEssai = (env) => Math.max(0, Math.min(30, parseInt(env && env.ESSAI_JOURS, 10) || 0));
// 15/12/2026 (paquet 1010, Lucas : « je suspecte que ce soit la même personne qui recrée des comptes ») — les 3 jours
// offerts une seule fois par APPAREIL ET CONNEXION, pas seulement par adresse. Empreinte = signature HMAC (clé du worker)
// de l'adresse IP et du navigateur exact, tronquée : ni l'IP ni le navigateur ne sont stockés, l'empreinte ne se
// retourne pas. Index au coffre comptes/reseau/<empreinte>.json : [{id, email masqué, essai_le}]. Si un AUTRE compte de
// la même empreinte a eu son essai depuis moins de ESSAI_RESEAU_J jours, le nouveau compte est créé normalement mais
// sans jours offerts, et Lucas est prévenu. Interrupteur : variable ESSAI_PAR_APPAREIL = « 0 » pour couper.
export const ESSAI_RESEAU_J = 90;
const cheminReseau = (r) => `comptes/reseau/${r}.json`;
export async function empreinteReseau(req, env) {
  const ip = req && req.headers ? req.headers.get('CF-Connecting-IP') : null;
  if (!ip || !env || !env.CLE_PRIVEE) return null;
  const ua = (req.headers.get('User-Agent') || '').slice(0, 300);
  return String(await signer(env, `net|${ip}|${ua}`)).replace(/[^A-Za-z0-9_-]/g, '').slice(0, 16) || null;
}
export async function lireReseau(env, r) {
  try { const o = await env.COFFRE.get(cheminReseau(r)); return o ? JSON.parse(await o.text()) : []; } catch (e) { return []; }
}
export async function essaiDejaPris(env, u, maintenant = Date.now()) {
  if (!u || !u.reseau || String(env.ESSAI_PAR_APPAREIL || '') === '0') return null;
  const L = await lireReseau(env, u.reseau);
  return (Array.isArray(L) ? L : []).find(x => x && x.id !== u.id && x.essai_le && maintenant - Date.parse(x.essai_le) < ESSAI_RESEAU_J * 864e5) || null;
}
export async function noterReseau(env, u) {
  if (!u || !u.reseau) return;
  const L = (await lireReseau(env, u.reseau)).filter(x => x && x.id !== u.id).slice(-19);
  L.push({ id: u.id, email: masquer(u.email), essai_le: u.essai_le || null, le: new Date().toISOString() });
  await env.COFFRE.put(cheminReseau(u.reseau), JSON.stringify(L), { httpMetadata: { contentType: 'application/json' } });
}
// 02/01/2027 (paquet 1267, Lucas : « est-ce qu'on a des comptes créés plusieurs fois avec le même appareil ? ») — la
// liste pour l'admin : chaque empreinte « appareil + connexion » (index comptes/reseau/, paquet 1010) partagée par au moins
// deux comptes. Adresses masquées, jamais l'empreinte entière (6 premiers signes, pour distinguer les groupes), jamais
// d'IP ni de navigateur (ils ne sont pas stockés). Un compte supprimé depuis reste dans le groupe, marqué « supprimé ».
export async function comptesMemeAppareil(env, maintenant = Date.now()) {
  const groupes = [];
  let curseur, empreintes = 0;
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/reseau/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      empreintes++;
      const r = o.key.slice('comptes/reseau/'.length, -5);
      const L = (await lireReseau(env, r)).filter(x => x && x.id);
      const ids = [...new Set(L.map(x => x.id))];
      if (ids.length < 2) continue;
      const comptes = [];
      for (const id of ids) {
        const x = L.filter(y => y.id === id).pop();
        const u = await lire(env, id);
        comptes.push({ email: masquer((u && u.email) || '') || x.email || '?', cree: (u && u.cree) || null, confirme: (u && u.verifie_le) || null,
          essai: (u && u.essai_le) || x.essai_le || null, plus: !!(u && abonne(u)), paye: !!(u && (u.factures || []).length),
          supprime: !u, desactive: !!(u && u.desactive), vu: x.le || null });
      }
      comptes.sort((a, b) => String(a.cree || a.vu || '').localeCompare(String(b.cree || b.vu || '')));
      groupes.push({ groupe: r.slice(0, 6), comptes, dernier: comptes.reduce((m, c) => String(c.cree || c.vu || '') > m ? String(c.cree || c.vu || '') : m, '') });
    }
    curseur = l.truncated ? l.cursor : undefined;
  } while (curseur);
  groupes.sort((a, b) => b.dernier.localeCompare(a.dernier));
  return { empreintes, groupes, comptes_concernes: groupes.reduce((n, g) => n + g.comptes.length, 0) };
}
export function offrirEssai(u, jours, maintenant = Date.now()) {
  if (!u || !u.verifie || u.essai_le || !(jours > 0)) return false;
  if (!offrirJours(u, jours, `essai ${jours} jours`, maintenant)) return false;
  u.essai_le = new Date(maintenant).toISOString();
  return true;
}
// 09/12/2026 (paquet 818, Lucas : « modifier tous les mails envoyés en intégrant le basket dedans ») — ce que Plus ouvre au
// basket (EuroLeague, EuroCup, NBA en rodage), repris tel quel par les e-mails de bienvenue, d'essai, de fin d'accès offert
// et d'accès ouvert (ventes.js). Descriptif seulement : aucune cote, aucun conseil.
export const PLUS_BASKET = {
  fr: '🏀 le basket : EuroLeague, EuroCup et NBA (en rodage) — le % de l’algo, le score attendu, les stats prévues de chaque joueur, « Demande à l’algo » et le direct',
  en: '🏀 basketball: EuroLeague, EuroCup and NBA (early stage) — the algo’s %, the expected score, each player’s forecast stats, “Ask the algorithm” and live' };
// 14/12/2026 (paquet 980, Lucas : Plus doit parler du foot) — même usage que PLUS_BASKET, dans tous les e-mails.
export const PLUS_FOOT = {
  fr: '⚽ le foot : Ligue des champions, Ligue Europa, Conference League, Ligue 1, Premier League, Liga, Serie A, Bundesliga, Ligue 2 et Championship — le % de l’algo, les buts attendus, les scores probables, plus ou moins de buts, les deux équipes marquent et « Demande à l’algo »',
  en: '⚽ football: Champions League, Europa League, Conference League, Ligue 1, Premier League, LaLiga, Serie A, Bundesliga, Ligue 2 and Championship — the algo’s %, expected goals, likely scores, over/under goals, both teams to score and “Ask the algorithm”' };
export function mailEssai(u, jours, site, lang = 'fr') {
  const fr = lang !== 'en', fin = new Date((u.acces || {}).jusqu_au || Date.now());
  const jour = fin.toLocaleDateString(fr ? 'fr-FR' : 'en-GB', { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'Europe/Paris' });
  const T = fr ? [`${jours} jours d'accès Plus offerts`, `Merci d'être parmi les premiers comptes de Game Set Algo. Pour te remercier, ton accès Plus est ouvert pendant ${jours} jours, jusqu'au ${jour} : tous les matchs de tennis, de basket (EuroLeague, EuroCup, NBA) et de foot (Coupes d’Europe et 7 championnats), les % de victoire, les sets et scores probables, le score attendu et les stats des joueurs au basket, le direct et la simulation rejouable.`, 'Voir les matchs du jour', "Rien à payer et rien ne se renouvelle tout seul. Ton tarif fondateur reste garanti."]
    : [`${jours} days of Plus access on us`, `Thank you for being one of the first Game Set Algo accounts. To say thanks, your Plus access is open for ${jours} days, until ${jour}: every tennis, basketball (EuroLeague, EuroCup, NBA) and football (European cups and 7 leagues) match, win %, likely sets and scores, expected score and player stats in basketball, live and replayable simulation.`, "See today's matches", 'Nothing to pay and nothing renews by itself. Your founder price stays guaranteed.'];
  const url = String(site || 'https://gamesetalgo.com').replace(/\/+$/, '') + '/';
  return { sujet: T[0], html: cadreMail({ lang: fr ? 'fr' : 'en', surtitre: fr ? 'Cadeau' : 'Gift', titre: T[0], corps: MAIL_P(ESC(T[1])), bouton: { lib: T[2], url }, pied: [ESC(T[3])], site: url }),
    texte: `${T[1]}\n${url}\n\n${T[3]}` };
}
// 01/12/2026 (paquet 620, Lucas : « oui l'e-mail » de fin d'essai) — la veille de la fin d'un accès Plus OFFERT (essai,
// parrainage, code, cadeau), un e-mail : ce qu'il perd, son prix (tarif fondateur s'il l'a), le paiement par carte
// quand il est ouvert, et son lien de parrainage (une semaine chacun). Une seule fois par échéance (u.fin_offert_mail =
// la date de fin prévenue) ; jamais pour un accès payé, illimité ou admin, ni pour un compte qui a déjà une demande en
// cours. Cron horaire : prévient entre FIN_OFFERT_H et 1 h avant la fin.
export const FIN_OFFERT_H = 24;
const euros = (x, fr) => fr ? `${Number(x).toFixed(2).replace('.', ',')} €` : `€${Number(x).toFixed(2)}`;
// 04/12/2026 (paquet 686, Lucas : « un e-mail à la fin de l'essai avec le bilan de son essai ») — ce que l'algo a fait
// PENDANT l'accès offert : matchs terminés depuis son ouverture (bilan après match du site : pronostic figé au début du
// match, résultat), vainqueurs trouvés, la part quand l'algo était sûr à 70 % ou plus, et un exemple (ATP ou WTA de
// préférence). Tout est déjà public dans le bilan du site. Rien si moins de 10 matchs jugés. Aucune cote.
export const ESSAI_BILAN_MIN = 10;
export function bilanEssai(siteP, depuis, jusqua) {
  const A = (siteP && siteP.apres_match) || {}, J = [];
  for (const x of Object.values(A)) {
    const t = Date.parse(x && x.debut), p = x && x.prevu && x.prevu.p_home, g = x && x.reel && x.reel.gagnant;
    if (!Number.isFinite(t) || t < depuis || t > jusqua || typeof p !== 'number' || p === 0.5 || (g !== 'home' && g !== 'away')) continue;
    J.push({ x, p, juste: (p > 0.5) === (g === 'home'), sur: Math.max(p, 1 - p) });
  }
  if (J.length < ESSAI_BILAN_MIN) return null;
  const S = J.filter((j) => j.sur >= 0.7), bons = J.filter((j) => j.juste);
  const ex = bons.filter((j) => ['ATP', 'WTA'].includes(j.x.circuit)).sort((a, b) => b.sur - a.sur)[0] || bons.sort((a, b) => b.sur - a.sur)[0] || null;
  return { n: J.length, ok: bons.length, sur_n: S.length, sur_ok: S.filter((j) => j.juste).length,
    exemple: ex ? { gagnant: ex.p > 0.5 ? ex.x.home : ex.x.away, perdant: ex.p > 0.5 ? ex.x.away : ex.x.home, pct: Math.round(100 * ex.sur), score: (ex.x.reel || {}).score || '' } : null };
}
function lignesBilanEssai(B, essai, fr) {
  if (!B) return [];
  const pct = Math.round(100 * B.ok / B.n);
  const L = [fr ? `${essai ? 'Pendant ton essai' : 'Ces derniers jours'}, l'algo a jugé ${B.n} matchs terminés et trouvé ${B.ok} vainqueurs (${pct} %).`
    : `${essai ? 'During your trial' : 'Over the last few days'}, the algo called ${B.n} finished matches and found ${B.ok} winners (${pct}%).`];
  if (B.sur_n >= 5) L.push(fr ? `Quand il était sûr à 70 % ou plus : ${B.sur_ok} sur ${B.sur_n}.` : `When it was 70% sure or more: ${B.sur_ok} out of ${B.sur_n}.`);
  if (B.exemple) L.push(fr ? `Par exemple : ${B.exemple.gagnant} donné gagnant à ${B.exemple.pct} % contre ${B.exemple.perdant}${B.exemple.score ? `, victoire ${B.exemple.score}` : ''}.`
    : `For example: ${B.exemple.gagnant} given a ${B.exemple.pct}% chance against ${B.exemple.perdant}${B.exemple.score ? `, won ${B.exemple.score}` : ''}.`);
  L.push(fr ? 'Défaites comprises : tout est publié avant le match, dans le bilan du site.' : 'Misses included: everything is published before the match, in the site’s record.');
  return L;
}
export function mailFinOffert(u, site, carte, lang = 'fr', bilan = null) {
  const fr = lang !== 'en', s_ = String(site || 'https://gamesetalgo.com').replace(/\/+$/, '');
  const fin = new Date((u.acces || {}).jusqu_au || Date.now());
  const quand = fin.toLocaleString(fr ? 'fr-FR' : 'en-GB', { weekday: 'long', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Paris' });
  const fond = !!(u.fondateur_place && !u.fondateur_perdu);
  const prix = fond ? PRIX_FONDATEUR_SITE : TARIFS.mois;
  const titre = fr ? 'Ton accès Plus se termine demain' : 'Your Plus access ends tomorrow';
  const intro = fr ? `Ton accès Plus offert se termine le ${quand}. Ensuite, le % de chaque match de tennis reste gratuit et deux matchs restent offerts en entier chaque jour, au tennis, au basket et au foot.`
    : `Your free Plus access ends on ${quand}. After that, the % of every tennis match stays free and two matches stay free in full every day, in tennis, basketball and football.`;
  // 695 : le % de chaque match est gratuit ; Plus = le détail
  const perd = fr ? ['le détail de tous les matchs de tennis : score exact, sets, aces, durée, tie-breaks', PLUS_BASKET.fr, PLUS_FOOT.fr, '« Demande à l’algo » et « Trouve-moi des matchs » sur tous les matchs', 'la note de fiabilité et le badge top 30 % de confiance', 'les notifications sur tes joueurs, le direct et la simulation rejouable']
    : ['the details of every tennis match: exact score, sets, aces, length, tie-breaks', PLUS_BASKET.en, PLUS_FOOT.en, '“Ask the algorithm” and “Find me matches” on every match', 'the reliability score and the top 30% confidence badge', 'notifications for your players, live and the replayable simulation'];
  const vedette = MAIL_VEDETTE(fond ? (fr ? `Tarif fondateur · place n° ${u.fondateur_place}` : `Founder price · spot #${u.fondateur_place}`) : (fr ? 'Accès Plus' : 'Plus access'),
    fr ? `${euros(prix, true)} / mois` : `${euros(prix, false)} / month`,
    fond ? (fr ? `Prix garanti à vie tant que tu renouvelles, et l'accès 1 an à ${euros(PROMO_FONDATEUR.annee, true)}. Sans engagement, rien ne se renouvelle tout seul.` : `Price guaranteed for life as long as you renew, and 1-year access at ${euros(PROMO_FONDATEUR.annee, false)}. No commitment, nothing renews by itself.`)   // 1043
      : (fr ? 'Sans engagement : rien ne se renouvelle tout seul.' : 'No commitment: nothing renews by itself.'));
  const pay = carte ? (fr ? 'Paiement par carte en deux clics, accès ouvert tout de suite.' : 'Card payment in two clicks, access opens right away.')
    : (fr ? 'Paiement par virement, accès ouvert dès réception.' : 'Bank transfer, access opens on receipt.');
  const parr = u.parrain_code ? (fr ? `Pas encore décidé ? Partage ton lien : chaque ami qui s'inscrit vous offre une semaine de Plus, à toi et à lui. ${s_}/?parrain=${u.parrain_code}`
    : `Not sure yet? Share your link: each friend who signs up gets you both a week of Plus. ${s_}/?parrain=${u.parrain_code}`) : '';
  const BL = lignesBilanEssai(bilan, !!u.essai_le, fr);   // 686
  const corps = MAIL_P(ESC(intro)) + (BL.length ? MAIL_P(`<b>${ESC(BL[0])}</b>`) + BL.slice(1).map((x) => MAIL_P(ESC(x))).join('') : '')
    + MAIL_P(ESC(fr ? 'Avec Plus, tu gardes :' : 'With Plus, you keep:')) + MAIL_LISTE(perd.map(ESC)) + vedette + MAIL_P(ESC(pay));
  return { sujet: titre, html: cadreMail({ lang: fr ? 'fr' : 'en', surtitre: fr ? 'Fin de ton accès offert' : 'Free access ending', titre, corps,
    bouton: { lib: fr ? 'Garder mon accès Plus' : 'Keep my Plus access', url: `${s_}/#plus` }, pied: [ESC(parr), ESC(fr ? "Ce site ne donne aucun conseil de pari." : 'This site gives no betting advice.')].filter(Boolean), site: s_ }),
    texte: [intro, ...BL, ...perd, `${euros(prix, fr)}`, pay, `${s_}/#plus`, parr].filter(Boolean).join('\n') };
}
// 01/12/2026 (paquet 621, Lucas : « le parrainage visible ») — e-mail de BIENVENUE à la confirmation de l'adresse : l'accès
// offert s'il y en a un (et jusqu'à quand), ce que Plus ouvre, l'Arena, et le lien de parrainage (une semaine chacun).
export const VESTIAIRE = 'https://t.me/VestiaireAlgo';   // 1136
export function mailBienvenue(u, site, lang = 'fr') {
  const fr = lang !== 'en', s_ = String(site || 'https://gamesetalgo.com').replace(/\/+$/, '');
  const a = u.acces || {}, offert = a.formule === 'offert' && a.jusqu_au;
  const quand = offert ? new Date(a.jusqu_au).toLocaleString(fr ? 'fr-FR' : 'en-GB', { weekday: 'long', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Paris' }) : '';
  const titre = fr ? 'Bienvenue sur Game Set Algo' : 'Welcome to Game Set Algo';
  const intro = offert ? (fr ? `Ton compte est confirmé. Ton accès Plus est ouvert jusqu'au ${quand} :` : `Your account is confirmed. Your Plus access is open until ${quand}:`)
    : (fr ? 'Ton compte est confirmé. Le % de l’algo est gratuit sur chaque match de tennis et deux matchs sont offerts en entier chaque jour, au tennis, au basket et au foot ; avec Plus, tu as aussi :' : 'Your account is confirmed. The algo’s % is free on every tennis match and two matches are free in full every day, in tennis, basketball and football; with Plus you also get:');
  const plus = fr ? ['le détail de tous les matchs ATP, WTA et Challenger : score exact, sets, aces, durée, tie-breaks', PLUS_BASKET.fr, PLUS_FOOT.fr, '« Demande à l’algo » et « Trouve-moi des matchs » sur tous les matchs', 'la note de fiabilité et le badge top 30 % de confiance', 'les notifications sur tes joueurs, le direct et la simulation rejouable']
    : ['the details of every ATP, WTA and Challenger match: exact score, sets, aces, length, tie-breaks', PLUS_BASKET.en, PLUS_FOOT.en, '“Ask the algorithm” and “Find me matches” on every match', 'the reliability score and the top 30% confidence badge', 'notifications for your players, live and the replayable simulation'];
  const arena = fr ? "Chaque jour, l'Arena te propose 5 matchs de tennis, de basket ou de foot : choisis les vainqueurs, défie l'algo et tes amis." : 'Every day, the Arena gives you 5 tennis, basketball or football matches: pick the winners, challenge the algo and your friends.';
  const lien = u.parrain_code ? `${s_}/?parrain=${u.parrain_code}` : '';
  const parr = lien ? (fr ? `Une semaine de Plus pour toi, une pour ton ami : chaque ami qui s'inscrit avec ton lien vous offre 7 jours d'accès Plus à tous les deux.` : 'A week of Plus for you, one for your friend: each friend who signs up with your link gets you both 7 days of Plus access.') : '';
  // 1023 (Lucas : « une petite notification pour choisir ses favoris ») : la première chose à faire, en tête de l'e-mail
  const favs = fr ? 'Première chose à faire : choisis tes joueurs et tes équipes préférés. Tu recevras une alerte avant chacun de leurs matchs.' : 'First thing to do: pick your favourite players and teams. You will get an alert before each of their matches.';
  // 1136 (27/12/2026, Lucas) : le Telegram public, « Le vestiaire de l'algo »
  const tg = fr ? "Rejoins aussi Le vestiaire de l'algo sur Telegram : les matchs offerts, les vidéos et les discussions du jour." : "You can also join the algo's locker room on Telegram (in French): free matches, videos and daily chat.";
  const corps = MAIL_P(`<b>${ESC(favs)}</b>`) + MAIL_P(ESC(intro)) + MAIL_LISTE(plus.map(ESC)) + MAIL_P(ESC(arena)) + MAIL_P(`${ESC(tg)} <a href="${VESTIAIRE}">t.me/VestiaireAlgo</a>`) + (lien ? MAIL_P(`<b>${ESC(parr)}</b>`) + MAIL_BOITE([ESC(lien)]) : '');
  return { sujet: titre, html: cadreMail({ lang: fr ? 'fr' : 'en', surtitre: fr ? 'Compte confirmé' : 'Account confirmed', titre, corps,
    bouton: { lib: fr ? 'Choisir mes favoris' : 'Pick my favourites', url: `${s_}/?favoris=1` }, pied: [ESC(fr ? 'Ce site ne donne aucun conseil de pari.' : 'This site gives no betting advice.')], site: s_ }),
    texte: [favs, `${s_}/?favoris=1`, intro, ...plus, arena, `${tg} ${VESTIAIRE}`, parr, lien, `${s_}/`].filter(Boolean).join('\n') };
}
export async function finsOffert(env, maintenant = Date.now()) {
  let n = 0, curseur, siteP;
  const carte = carteActive(env);
  const bilanDe = async (u, a) => {                              // 686 : site_plus.json lu une seule fois, au premier besoin
    if (siteP === undefined) { try { const o = await env.COFFRE.get('site/algo/site_plus.json'); siteP = o ? JSON.parse(await o.text()) : null; } catch (e) { siteP = null; } }
    const ouvert = Date.parse(u.essai_le || '') || Date.parse(a.depuis || '') || (maintenant - 72 * 3600e3);
    try { return bilanEssai(siteP, Math.max(ouvert, maintenant - 10 * 86400e3), maintenant); } catch (e) { return null; }
  };
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      const u = await lire(env, o.key.slice('comptes/u/'.length, -5));
      const a = (u && u.acces) || {};
      if (!u || !u.verifie || a.formule !== 'offert' || a.paye || !a.jusqu_au || u.demande) continue;
      const reste = Date.parse(a.jusqu_au) - maintenant;
      if (!(reste > 3600e3 && reste <= FIN_OFFERT_H * 3600e3) || u.fin_offert_mail === a.jusqu_au) continue;
      let ok = false;
      try { ok = !!(await envoyerMail(env, u.email, mailFinOffert(u, env.SITE_URL, carte, u.lang, await bilanDe(u, a)))).ok; } catch (e) { ok = false; }
      if (!ok) continue;                                         // quota ou Brevo : réessayé à l'heure suivante
      u.fin_offert_mail = a.jusqu_au;
      u.historique = [...(u.historique || []).slice(-19), { le: new Date(maintenant).toISOString(), mail: 'fin d’accès offert' }];
      await ecrire(env, u);
      n++;
    }
    curseur = l.truncated ? l.cursor : undefined;
  } while (curseur);
  if (n) await alerte(env, `fin d'accès offert : ${n} e-mail${n > 1 ? 's' : ''} envoyé${n > 1 ? 's' : ''} (la veille de la fin)`);
  return n;
}
// Une seule fois (marqueur ESSAI_FONDATEURS) : les comptes fondateurs DÉJÀ confirmés reçoivent l'essai et un e-mail
// pour les prévenir. Lancé par le cron horaire ; les comptes confirmés ensuite le reçoivent à la confirmation.
export async function essaiFondateurs(env, maintenant = Date.now()) {
  const jours = joursEssai(env);
  if (!jours) return null;
  try { if (await env.COFFRE.get(ESSAI_FONDATEURS)) return null; } catch (e) { return null; }
  let n = 0, mails = 0, curseur;
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      const u = await lire(env, o.key.slice('comptes/u/'.length, -5));
      if (!u || !u.verifie || !u.fondateur_place || !offrirEssai(u, jours, maintenant)) continue;
      await ecrire(env, u);
      n++;
      try { if ((await envoyerMail(env, u.email, mailEssai(u, jours, env.SITE_URL, u.lang))).ok) mails++; } catch (e) { /* l'accès est donné */ }
    }
    curseur = l.truncated ? l.cursor : undefined;
  } while (curseur);
  await env.COFFRE.put(ESSAI_FONDATEURS, JSON.stringify({ le: new Date(maintenant).toISOString(), comptes: n, mails }), { httpMetadata: { contentType: 'application/json' } });
  await alerte(env, `essai ${jours} jours offert à ${n} compte${n > 1 ? 's' : ''} fondateur${n > 1 ? 's' : ''} (${mails} e-mail${mails > 1 ? 's' : ''} envoyé${mails > 1 ? 's' : ''})`);
  return { comptes: n, mails };
}
async function recompenserParrainage(env, u, maintenant = Date.now()) {
  const code = u.parrain_de;
  if (!code || !CODE_PARRAIN.test(code) || jetable(u.email)) return null;   // 893 : filleul à adresse jetable
  let idx = null;
  try { const o = await env.COFFRE.get(cleParrain(code)); idx = o ? JSON.parse(await o.text()) : null; } catch (e) { idx = null; }
  if (!idx || !idx.id || idx.id === u.id) return null;
  const p = await lire(env, idx.id);
  if (!p || !p.verifie) return null;
  const mois = new Date(maintenant).toISOString().slice(0, 7);
  p.filleuls = p.filleuls || [];
  if (p.filleuls.some((f) => f.id === u.id.slice(0, 12))) return null;
  const ok = p.filleuls.filter((f) => f.ok && String(f.le).slice(0, 7) === mois).length < PARRAIN_MAX_MOIS;
  p.filleuls.push({ id: u.id.slice(0, 12), le: new Date(maintenant).toISOString(), ok });
  if (ok) { offrirJours(p, PARRAIN_JOURS, 'parrainage', maintenant); offrirJours(u, PARRAIN_JOURS, 'filleul', maintenant); }
  u.parrainage_recompense = ok;
  await ecrire(env, p);
  await ecrire(env, u);
  await alerte(env, `parrainage : ${masquer(u.email)} confirmé, parrain ${masquer(p.email)}${ok ? ` · +${PARRAIN_JOURS} jours chacun` : ' · plafond du mois atteint, sans récompense'}`);
  return ok;
}
// 405 : coordonnées de paiement, montrées dans la section Plus au seul fondateur prévenu de l'ouverture
export const PRIX_FONDATEUR_SITE = 9.99;
// 407 : ou à tout compte qui a une demande d'abonnement en cours (montant de la demande)
function paiementDe(u, env) {
  if (!u || !u.verifie) return null;
  const montant = u.demande ? u.demande.montant : (u.fondateur_place && !u.fondateur_perdu ? PRIX_FONDATEUR_SITE : null);   // 474
  if (montant == null) return null;
  // 484 (Lucas : « je ne veux pas que mon RIB apparaisse directement sur le site ; les futurs abonnés reçoivent les
  // informations par mail ») : JAMAIS les coordonnées bancaires dans la réponse au navigateur. Elles partent seulement
  // par e-mail (demande d'abonnement, ouverture fondateurs, rappels, et le bouton « Renvoyer l'e-mail »).
  return { iban: null, montant, reference: referenceVirement(u), demande: !!u.demande };
}

// --------------------------------------------------------------------------------------------- session
export async function cookieSession(env, u) {
  const exp = Date.now() + SESSION_J * 86400e3, corps = `${u.id}.${exp}.${u.v || 0}`;
  const val = `${corps}.${await signer(env, 's|' + corps)}`;
  return `${COOKIE_COMPTE}=${val}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${SESSION_J * 86400}`;
}
function lireCookie(req, nom) {
  for (const p of (req.headers.get('Cookie') || '').split(';')) {
    const i = p.indexOf('=');
    if (i > 0 && p.slice(0, i).trim() === nom) return p.slice(i + 1).trim();
  }
  return '';
}
export async function utilisateur(req, env) {
  if (!env || !env.COFFRE || !env.CLE_PRIVEE || String(env.CLE_PRIVEE).length < 24) return null;
  const c = lireCookie(req, COOKIE_COMPTE), m = /^([0-9a-f]{64})\.(\d{10,15})\.(\d{1,9})\.([A-Za-z0-9_-]{20,})$/.exec(c);
  if (!m || Number(m[2]) < Date.now()) return null;
  if (!egal(m[4], await signer(env, `s|${m[1]}.${m[2]}.${m[3]}`))) return null;
  const u = await lire(env, m[1]);
  return u && !u.desactive && String(u.v || 0) === m[3] ? u : null;   // 971 : un compte désactivé n'a plus de session
}

// --------------------------------------------------------------------------------------------- liens par e-mail
async function lien(env, u, but, heures) {
  const exp = Date.now() + heures * 3600e3, empreinte = but === 'reinit' ? String(u.hash || '').slice(0, 12) : String(u.v || 0);
  const corps = `${u.id}.${exp}.${but}`;
  return `${corps}.${await signer(env, `l|${corps}|${empreinte}`)}`;
}
async function lireLien(env, jeton, but) {
  const m = /^([0-9a-f]{64})\.(\d{10,15})\.(verif|reinit)\.([A-Za-z0-9_-]{20,})$/.exec(String(jeton || ''));
  if (!m || m[3] !== but || Number(m[2]) < Date.now()) return null;
  const u = await lire(env, m[1]);
  if (!u) return null;
  const empreinte = but === 'reinit' ? String(u.hash || '').slice(0, 12) : String(u.v || 0);
  return egal(m[4], await signer(env, `l|${m[1]}.${m[2]}.${m[3]}|${empreinte}`)) ? u : null;
}

// --------------------------------------------------------------------------------------------- e-mails (Brevo)
export const ESC = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
// 26/11/2026 (paquet 473, Lucas : « un mail plus joli qui reprend le thème du site… pour tous les mails envoyés ») —
// CADRE COMMUN de tous les e-mails, aux couleurs du site : nuit #0E0A24, panneau #1B1342, balle #D4FF3A, cyan #2EE6FF,
// rose #FF4FAE. Tableaux et styles en ligne (seule mise en page fiable dans Gmail, Outlook, Hotmail). Le premier lien de
// l'e-mail reste le bouton (le logo n'est pas un lien). Aucune cote, aucune promesse de gain.
// 28/11/2026 (paquet 545, Lucas : « une adresse mail dédiée au projet ») : support@gamesetalgo.com (Cloudflare Email
// Routing vers la boîte de Lucas) — en pied de chaque e-mail, adresse de réponse des e-mails, mentions légales.
export const SUPPORT = 'support@gamesetalgo.com';
export const MAIL_P = (t) => `<p style="margin:0 0 14px;color:#F4F1FF;font-size:15px;line-height:1.55">${t}</p>`;
export const MAIL_FORT = (t) => `<p style="margin:0 0 14px;color:#D4FF3A;font-size:15px;line-height:1.55;font-weight:bold">${t}</p>`;
export const MAIL_BOITE = (lignes) => `<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:4px 0 16px"><tr><td bgcolor="#0E0A24" style="background:#0E0A24;border:1px solid #3A2F6E;border-radius:12px;padding:14px 16px;font-family:Menlo,Consolas,monospace;font-size:14px;line-height:1.7;color:#F4F1FF">${lignes.join('<br>')}</td></tr></table>`;
export const MAIL_LISTE = (items) => `<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:0 0 14px">${items.map((t) => `<tr><td style="padding:5px 0;color:#F4F1FF;font-size:15px;line-height:1.45"><span style="color:#D4FF3A;font-weight:bold">✓</span>&nbsp; ${t}</td></tr>`).join('')}</table>`;
export const MAIL_VEDETTE = (sur, gros, sous) => `<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:4px 0 18px"><tr><td bgcolor="#D4FF3A" style="background:#D4FF3A;border-radius:14px;padding:16px 18px">
<p style="margin:0;color:#141225;font-size:12px;font-weight:bold;letter-spacing:1px;text-transform:uppercase">${sur}</p>
<p style="margin:4px 0 0;color:#141225;font-size:26px;font-weight:900;line-height:1.2">${gros}</p>${sous ? `<p style="margin:4px 0 0;color:#141225;font-size:13px">${sous}</p>` : ''}</td></tr></table>`;
export function cadreMail({ lang = 'fr', surtitre = '', titre, corps = '', bouton = null, apres = '', pied = [], site = 'https://gamesetalgo.com' }) {
  const s_ = String(site || 'https://gamesetalgo.com').replace(/\/$/, ''), fr = lang !== 'en';
  const btn = bouton ? `<table role="presentation" cellpadding="0" cellspacing="0" style="margin:8px 0 6px"><tr><td bgcolor="#FF4FAE" style="background:#FF4FAE;border-radius:999px">
<a href="${ESC(bouton.url)}" style="display:inline-block;padding:13px 26px;color:#FFFFFF;font-size:15px;font-weight:bold;text-decoration:none">${ESC(bouton.lib)}&nbsp;→</a></td></tr></table>` : '';
  return `<!doctype html><html lang="${fr ? 'fr' : 'en'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark light"></head><body style="margin:0;padding:0;background:#0E0A24">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#0E0A24" style="background:#0E0A24"><tr><td align="center" style="padding:24px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;font-family:Arial,Helvetica,sans-serif">
<tr><td style="padding:4px 4px 18px"><span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#45F0A0;vertical-align:middle"></span>
<span style="color:#F4F1FF;font-size:18px;font-weight:900;letter-spacing:2px;vertical-align:middle">&nbsp;GAME SET ALGO</span>
<span style="color:#ABA3D6;font-size:13px;vertical-align:middle">&nbsp;tennis · basket · foot</span></td></tr>
<tr><td bgcolor="#1B1342" style="background:#1B1342;border-radius:18px;border:1px solid #3A2F6E;padding:28px 24px">
${surtitre ? `<p style="margin:0 0 6px;color:#2EE6FF;font-size:12px;font-weight:bold;letter-spacing:2px;text-transform:uppercase">${ESC(surtitre)}</p>` : ''}
<h1 style="margin:0 0 16px;color:#F4F1FF;font-size:24px;line-height:1.25">${ESC(titre)}</h1>
${corps}${btn}</td></tr>
${apres ? `<tr><td style="padding:14px 0 0">${apres}</td></tr>` : ''}
<tr><td style="padding:18px 6px 0;color:#ABA3D6;font-size:12px;line-height:1.6">${pied.filter(Boolean).join('<br>')}${pied.filter(Boolean).length ? '<br>' : ''}${fr ? 'Une question ? ' : 'A question? '}<a href="mailto:${SUPPORT}" style="color:#ABA3D6">${SUPPORT}</a><br><a href="${ESC(s_)}/#cgv" style="color:#ABA3D6">${fr ? 'Conditions de vente' : 'Terms of sale'}</a> · <a href="${ESC(s_)}/" style="color:#ABA3D6">gamesetalgo.com</a></td></tr>
</table></td></tr></table></body></html>`;
}
export function messageMail(but, url, lang) {
  const fr = lang !== 'en';
  const T = {
    verif: fr ? ['Confirme ton adresse e-mail', 'Bienvenue sur Game Set Algo. Confirme ton adresse pour activer ton compte :', 'Confirmer mon adresse', 'Ce lien est valable 48 heures.']
      : ['Confirm your email address', 'Welcome to Game Set Algo. Confirm your address to activate your account:', 'Confirm my address', 'This link is valid for 48 hours.'],
    reinit: fr ? ['Nouveau mot de passe', 'Tu as demandé à changer ton mot de passe :', 'Choisir un nouveau mot de passe', "Ce lien est valable 1 heure. Si tu n'as rien demandé, ignore cet e-mail."]
      : ['New password', 'You asked to change your password:', 'Choose a new password', "This link is valid for 1 hour. If you didn't ask, ignore this email."],
    existe: fr ? ['Ton compte Game Set Algo', 'Un compte existe déjà avec cette adresse. Si tu as oublié ton mot de passe :', 'Choisir un nouveau mot de passe', "Si tu n'as rien demandé, ignore cet e-mail."]
      : ['Your Game Set Algo account', 'An account already exists with this address. If you forgot your password:', 'Choose a new password', "If you didn't ask, ignore this email."],
    fondateur: fr ? ['Ta place fondateur est réservée', "Merci ! Ta place sur la liste d'attente fondateurs de l'accès Plus est réservée. Le paiement n'est pas encore ouvert : on te préviendra par e-mail à l'ouverture.", 'Voir Game Set Algo', "Réserver n'engage à rien. Tu peux annuler depuis « Mon compte »."]
      : ['Your founder spot is reserved', "Thank you! Your spot on the Plus founders waiting list is reserved. Payment isn't open yet: we'll email you when it opens.", 'Open Game Set Algo', 'Reserving commits you to nothing. You can cancel from "My account".'],
  }[but];
  const sur = { verif: fr ? 'Bienvenue' : 'Welcome', reinit: fr ? 'Mot de passe' : 'Password', existe: fr ? 'Ton compte' : 'Your account', fondateur: fr ? 'Liste fondateurs' : 'Founders list' }[but];
  const site = (() => { try { return new URL(url).origin; } catch (e) { return 'https://gamesetalgo.com'; } })();
  const html = cadreMail({ lang, surtitre: sur, titre: T[0], corps: MAIL_P(ESC(T[1])), bouton: { lib: T[2], url }, pied: [ESC(T[3])], site });
  return { sujet: T[0], html, texte: `${T[1]}\n${url}\n\n${T[3]}` };
}
// 23/11/2026 (paquet 385, Lucas : « recevoir une alerte dès que quelqu'un crée un compte ») : message sur le Telegram
// privé à chaque nouveau compte, confirmation d'adresse, place fondateur et code utilisé. L'adresse y est masquée
// (2 premiers caractères + domaine) ; l'adresse complète reste dans /compte/admin. Sans TELEGRAM_TOKEN ni
// TELEGRAM_CHAT_ID : rien. Un échec de Telegram ne bloque jamais le compte (3 s au plus).
export function masquer(email) {
  const [l, d] = String(email || '').split('@');
  return d ? `${l.slice(0, 2)}***@${d}` : '***';
}
// 26/11/2026 (paquet 478, Lucas : « un canal Telegram privé pour ne voir que les choses du site ») : si le secret
// TELEGRAM_SITE_CHAT_ID existe, tout ce qui vient du site (comptes, demandes, virements, visites) part dans ce canal ;
// sinon, comme avant, dans TELEGRAM_CHAT_ID. Même bot (TELEGRAM_TOKEN), ajouté administrateur du canal.
export const canalSite = (env) => env.TELEGRAM_SITE_CHAT_ID || env.TELEGRAM_CHAT_ID || null;
export async function telegramSite(env, texte) {
  const chat = canalSite(env);
  if (!env.TELEGRAM_TOKEN || !chat) return false;
  try {
    const r = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_TOKEN}/sendMessage`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: AbortSignal.timeout(3000),
      body: JSON.stringify({ chat_id: chat, text: texte, disable_web_page_preview: true }),
    });
    return r.ok;
  } catch (e) { return false; }
}
export async function alerte(env, texte) {
  return telegramSite(env, `👤 Game Set Algo · ${texte}`);
}
// 28/11/2026 (paquet 532, Lucas : « recevoir par mail également », choix « demandes + virements ») : les alertes qui
// demandent une action (demande d'abonnement, annulation, accès immédiat demandé, virement reçu) partent AUSSI par
// e-mail à l'adresse du secret ADMIN_EMAIL (Brevo, même quota que les autres e-mails). Dans ta boîte : l'adresse complète
// du client et le lien vers /compte/admin. Sans ADMIN_EMAIL ou sans Brevo : Telegram seul, comme avant. Jamais bloquant.
export function mailAlerte(texte, email, site) {
  const s_ = String(site || 'https://gamesetalgo.com').replace(/\/+$/, '');
  const corps = MAIL_P(ESC(texte)) + (email ? MAIL_P('Compte : ' + ESC(email)) : '');
  return { sujet: `Game Set Algo · ${texte}`.slice(0, 150),
    html: cadreMail({ surtitre: 'Alerte', titre: texte.charAt(0).toUpperCase() + texte.slice(1), corps,
      bouton: { lib: 'Ouvrir le tableau de bord', url: `${s_}/compte/admin` }, site: s_ }),
    texte: `${texte}${email ? '\nCompte : ' + email : ''}\n${s_}/compte/admin` };
}
// texte : celui de Telegram (adresse masquée) ; email : l'adresse du client, remise en clair dans l'e-mail.
export async function alerteAdmin(env, texte, email) {
  const tg = await alerte(env, texte);
  const a = String(env.ADMIN_EMAIL || '').trim();
  if (a.includes('@')) {
    const clair = email ? texte.split(masquer(email)).join(email) : texte;
    try { await envoyerMail(env, a, mailAlerte(clair, email, env.SITE_URL)); } catch (e) { /* Telegram suffit */ }
  }
  return tg;
}
async function quotaJour(env) {
  const cle = `comptes/envois/${new Date().toISOString().slice(0, 10)}.json`;
  let n = 0;
  try { const o = await env.COFFRE.get(cle); if (o) n = Number(JSON.parse(await o.text()).n) || 0; } catch (e) { /* 0 */ }
  if (n >= ENVOIS_JOUR) return false;
  await env.COFFRE.put(cle, JSON.stringify({ n: n + 1 }));
  return true;
}
export async function envoyerMail(env, a, m) {
  if (!env.BREVO_API_KEY) return { ok: false, raison: 'mail_non_configure' };
  if (!(await quotaJour(env))) return { ok: false, raison: 'quota' };
  const exp = String(env.MAIL_EXPEDITEUR || 'Game Set Algo <noreply@gamesetalgo.com>');
  const mm = /^(.*)<([^>]+)>$/.exec(exp);
  const rep_ = String(env.MAIL_REPONSE || SUPPORT).trim();          // 545 : « Répondre » mène au support
  const r = await fetch('https://api.brevo.com/v3/smtp/email', {
    method: 'POST',
    headers: { 'api-key': env.BREVO_API_KEY, 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ sender: mm ? { name: mm[1].trim(), email: mm[2].trim() } : { email: exp }, to: [{ email: a }],
      ...(rep_.includes('@') && a !== rep_ ? { replyTo: { email: rep_, name: 'Game Set Algo' } } : {}),
      subject: m.sujet, htmlContent: m.html, textContent: m.texte, ...(m.entetes ? { headers: m.entetes } : {}) }),   // 640 : List-Unsubscribe des annonces
  });
  return { ok: r.ok, raison: r.ok ? null : 'brevo_' + r.status };
}
export function base(req, env) {
  return String(env.SITE_URL || new URL(req.url).origin).replace(/\/+$/, '');
}

// --------------------------------------------------------------------------------------------- API
const H = { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'private, no-store',
  'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer' };
export const rep = (o, status = 200, extra = {}) => new Response(JSON.stringify(o), { status, headers: { ...H, ...extra } });

export function memeOrigine(req) {
  const o = req.headers.get('Origin');
  return !o || o === new URL(req.url).origin;
}
export async function corps(req) {
  if (!(req.headers.get('Content-Type') || '').includes('application/json')) return null;
  try { const t = await req.text(); return t.length > 4000 ? null : JSON.parse(t); } catch (e) { return null; }
}
const mdpValide = (m) => typeof m === 'string' && m.length >= 8 && m.length <= 200;

// 23/11/2026 (paquet 382) — ANTI-ROBOTS : Cloudflare Turnstile sur l'inscription et le mot de passe oublié (les deux
// envoient un e-mail : sans lui, un robot viderait les 300 envois Brevo du jour). Actif seulement si les secrets
// TURNSTILE_SITEKEY et TURNSTILE_SECRET du worker existent ; sinon tout marche comme avant.
export async function humain(req, env, jeton) {
  if (!env.TURNSTILE_SECRET) return true;
  if (!jeton || String(jeton).length > 4000) return false;
  try {
    const f = new FormData();
    f.append('secret', env.TURNSTILE_SECRET);
    f.append('response', String(jeton));
    const ip = req.headers.get('CF-Connecting-IP');
    if (ip) f.append('remoteip', ip);
    const r = await fetch('https://challenges.cloudflare.com/turnstile/v0/siteverify', { method: 'POST', body: f });
    const o = await r.json();
    return !!(o && o.success);
  } catch (e) { return false; }
}
const LANG = (b) => (b && b.lang === 'en' ? 'en' : 'fr');
// 848 (10/12/2026, Lucas : « mesurer les inscriptions ») : d'où vient un nouveau compte (« google:match », « x:basket »,
// « pages:basket »… : la source du premier passage, puis la première page), retenu à l'inscription, montré dans /compte/admin
export const ORIGINE = /^[a-z0-9_-]{1,24}:[a-z0-9_-]{1,24}$/;
const origineDe = (x) => (typeof x === 'string' && ORIGINE.test(x) ? x : null);
const COOKIE_ORIGINE = 'gsa_origine';

// 893 (Lucas, 12/12/2026 : « il peut toujours cumuler les parrainages ? », puis « fais la 1 ») : pas d'inscription par
// e-mail avec une ADRESSE JETABLE (créer de faux filleuls pour se parrainer soi-même). Le domaine de l'adresse, ou
// un de ses domaines parents, est dans JETABLES → « email_jetable ». Et un filleul à adresse jetable (compte créé avant
// ce paquet) ne déclenche aucune récompense. La connexion Google n'est pas concernée (pas d'adresse jetable).
export const JETABLES = new Set(`yopmail.com yopmail.fr yopmail.net cool.fr.nf jetable.fr.nf courriel.fr.nf moncourrier.fr.nf monemail.fr.nf monmail.fr.nf nospam.ze.tc nomail.xl.cx mega.zik.dj speed.1s.fr jetable.org jetable.com jetable.net mailinator.com mailinator.net mailinator.org guerrillamail.com guerrillamail.net guerrillamail.org guerrillamail.biz guerrillamail.de guerrillamailblock.com sharklasers.com grr.la pokemail.net spam4.me 10minutemail.com 10minutemail.net 10minutemail.co.uk 10minemail.com 20minutemail.com temp-mail.org temp-mail.io tempmail.com tempmail.net tempmail.dev tempmailo.com tempail.com tempr.email throwawaymail.com trashmail.com trashmail.net trashmail.de trash-mail.com trashmail.fr getnada.com nada.email dispostable.com maildrop.cc mailnesia.com mailcatch.com mintemail.com mohmal.com mytemp.email emailondeck.com fakeinbox.com fakemail.net fakemailgenerator.com spamgourmet.com spambox.us mailpoof.com moakt.com tmpmail.org tmpmail.net emailfake.com email-fake.com crazymailing.com discard.email discardmail.com discardmail.de mail-temp.com tempinbox.com burnermail.io inboxkitten.com mailsac.com harakirimail.com 33mail.com anonbox.net spamdecoy.net mvrht.com byom.de wegwerfmail.de wegwerfmail.net einrot.com emltmp.com 1secmail.com 1secmail.net 1secmail.org minuteinbox.com tempmailaddress.com luxusmail.org kzccv.com dropmail.me gamelug.com epaiy.com lazago.com linuzer.com securemail.edu.pl edu-mail.edu.pl tempemail.edu.pl tempmailu.edu.pl temp.edu.pl admin.edu.pl br.edu.pl unbox.edu.pl mona.edu.pl mats.edu.pl officials.edu.pl emailto.edu.pl diplo.edu.pl gogoanim.com`.split(' '));   // 971 : + les faux « .edu.pl » repérés ; 1032 : + gogoanim.com (signalé par Lucas)
export function jetable(email) {
  const d = String(email || '').toLowerCase().split('@')[1] || '';
  const p = d.split('.');
  for (let i = 0; i < p.length - 1; i++) if (JETABLES.has(p.slice(i).join('.'))) return true;
  return false;
}
// 14/12/2026 (paquet 971, Lucas : « si l'adresse mail est jetable on accepte pas la création du compte ; si le compte
// est créé, le compte est désactivé ») — trois filets, du plus sûr au plus large :
//   1. la liste fixe JETABLES ci-dessus ;
//   2. la grande liste publique (disposable-email-domains, plusieurs milliers de domaines), relue chaque semaine par le
//      workflow « Comptes - liste des adresses jetables » et rangée au coffre (CLE_JETABLES) ;
//   3. le service gratuit de DeBounce (disposable.debounce.io), interrogé avec une adresse factice du même domaine
//      (jamais l'adresse de la personne), 2,5 s au plus ; sans réponse, on laisse passer (le balayage quotidien repasse).
// Inscription refusée (« email_jetable ») ; confirmation refusée si le domaine est devenu jetable entre-temps ; et chaque
// jour, balayerJetables désactive les comptes déjà créés : plus de connexion, plus de session (v + 1), plus d'accès
// offert, place fondateur rendue. Un compte qui a PAYÉ n'est jamais désactivé : simple alerte.
export const CLE_JETABLES = 'prive/comptes/jetables.json';
const MEMO_JETABLES = { t: 0, s: null }, MEMO_DEBOUNCE = new Map();
export function domaines(email) {
  const d = String(email || '').toLowerCase().split('@')[1] || '';
  const p = d.split('.');
  const out = [];
  for (let i = 0; i < p.length - 1; i++) out.push(p.slice(i).join('.'));
  return out;
}
export async function listeJetables(env, maintenant = Date.now()) {
  if (MEMO_JETABLES.s && maintenant - MEMO_JETABLES.t < 3600e3) return MEMO_JETABLES.s;
  let s = new Set();
  try {
    const o = await env.COFFRE.get(CLE_JETABLES);
    const L = o ? JSON.parse(await o.text()) : [];
    s = new Set((Array.isArray(L) ? L : L.domaines || []).map((x) => String(x).toLowerCase()));
  } catch (e) { s = MEMO_JETABLES.s || new Set(); }
  MEMO_JETABLES.t = maintenant; MEMO_JETABLES.s = s;
  return s;
}
export async function debounceJetable(domaine, f = fetch) {
  if (!domaine || !domaine.includes('.')) return false;
  if (MEMO_DEBOUNCE.has(domaine)) return MEMO_DEBOUNCE.get(domaine);
  try {
    const r = await Promise.race([f(`https://disposable.debounce.io/?email=${encodeURIComponent('verification@' + domaine)}`, { headers: { Accept: 'application/json' } }),
      new Promise((_, ko) => setTimeout(() => ko(new Error('délai')), 2500))]);
    if (!r || !r.ok) return false;
    const j = await r.json();
    const oui = String((j || {}).disposable).toLowerCase() === 'true';
    MEMO_DEBOUNCE.set(domaine, oui);
    return oui;
  } catch (e) { return false; }
}
export async function estJetable(env, email, { externe = true, f = fetch } = {}) {
  if (jetable(email)) return true;
  const D = domaines(email);
  const L = await listeJetables(env);
  if (D.some((d) => L.has(d))) return true;
  return externe ? debounceJetable(D[0], f) : false;
}
export function desactiver(u, raison, maintenant = Date.now()) {
  const le = new Date(maintenant).toISOString();
  u.desactive = { le, raison };
  u.v = (u.v || 0) + 1;                                          // toutes les sessions tombent
  const a = u.acces || {};
  if (!a.paye && a.formule !== 'admin') u.acces = { formule: null, jusqu_au: null };
  if (u.fondateur_place) { u.historique = [...(u.historique || []).slice(-19), { le, fondateur: `place ${u.fondateur_place} rendue (compte désactivé)` }]; }
  delete u.fondateur_place; delete u.fondateur; delete u.fondateur_calcule;
  u.historique = [...(u.historique || []).slice(-19), { le, desactive: raison }];
  return u;
}
export async function balayerJetables(env, maintenant = Date.now(), f = fetch) {
  let curseur, n = 0, payes = 0, appels = 0;
  const vus = [];
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      const u = await lire(env, o.key.slice('comptes/u/'.length, -5));
      if (!u || u.desactive || estAdmin(u) || !u.email) continue;
      const externe = appels < 40;                               // au plus 40 questions à DeBounce par passage
      const D = domaines(u.email);
      if (externe && !MEMO_DEBOUNCE.has(D[0])) appels++;
      if (!(await estJetable(env, u.email, { externe, f }))) continue;
      if ((u.acces || {}).paye) { payes++; vus.push(masquer(u.email) + ' (a payé : laissé actif)'); continue; }
      desactiver(u, 'adresse jetable', maintenant);
      await ecrire(env, u);
      n++;
      vus.push(masquer(u.email));
    }
    curseur = l.truncated ? l.cursor : undefined;
  } while (curseur);
  if (n || payes) await alerte(env, `🚫 adresses jetables : ${n} compte${n > 1 ? 's' : ''} désactivé${n > 1 ? 's' : ''}${payes ? `, ${payes} payant${payes > 1 ? 's' : ''} laissé${payes > 1 ? 's' : ''} actif${payes > 1 ? 's' : ''}` : ''} — ${vus.slice(0, 10).join(', ')}`);
  return n;
}
// Une fois par jour (et tout de suite au premier passage après ce paquet) : état au coffre.
export const CLE_BALAYAGE = 'prive/comptes/balayage_jetables.json';
export async function balayageQuotidien(env, maintenant = Date.now(), f = fetch) {
  let dernier = 0;
  try { const o = await env.COFFRE.get(CLE_BALAYAGE); dernier = o ? Date.parse(JSON.parse(await o.text()).le) || 0 : 0; } catch (e) { dernier = 0; }
  // 975 : aussi dès que la liste des adresses jetables a été renvoyée au coffre après le dernier balayage (le lundi,
  // ou un lancement à la main de « Comptes - liste des adresses jetables ») — sans attendre le lendemain.
  let liste = 0;
  try { const h = typeof env.COFFRE.head === 'function' ? await env.COFFRE.head(CLE_JETABLES) : null; liste = h && h.uploaded ? new Date(h.uploaded).getTime() || 0 : 0; } catch (e) { liste = 0; }
  const nouvelle = liste > dernier;
  if (maintenant - dernier < 20 * 3600e3 && !nouvelle) return null;
  if (nouvelle) MEMO_JETABLES.t = 0;                         // relire la nouvelle liste tout de suite
  await env.COFFRE.put(CLE_BALAYAGE, JSON.stringify({ le: new Date(maintenant).toISOString() }), { httpMetadata: { contentType: 'application/json' } });
  return balayerJetables(env, maintenant, f);
}
async function inscription(req, env, b) {
  if (!(await humain(req, env, b.turnstile))) return rep({ ok: false, erreur: 'robot' }, 403);
  const email = normaliser(b.email);
  if (!email) return rep({ ok: false, erreur: 'email_invalide' }, 400);
  if (await estJetable(env, email)) {                          // 893 ; 971 : liste fixe, grande liste, DeBounce
    await alerte(env, `🚫 inscription refusée (adresse jetable) : ${masquer(email)}`);
    return rep({ ok: false, erreur: 'email_jetable' }, 400);
  }
  if (!mdpValide(b.mdp)) return rep({ ok: false, erreur: 'mdp_court' }, 400);
  const id = await idCompte(email);
  const deja = await lire(env, id);
  const maintenant = Date.now();
  if (deja && deja.desactive) return rep({ ok: false, erreur: 'desactive' }, 403);   // 971
  if (deja) {                                                   // réponse identique : on ne révèle pas qui est inscrit
    if (!deja.dernier_mail || maintenant - deja.dernier_mail > ENVOI_MIN_S * 1000) {
      deja.dernier_mail = maintenant;
      await ecrire(env, deja);
      const but = deja.verifie ? 'existe' : 'verif';
      const t = await lien(env, deja, but === 'verif' ? 'verif' : 'reinit', but === 'verif' ? VERIF_H : REINIT_H);
      await envoyerMail(env, email, messageMail(but, `${base(req, env)}/?${but === 'verif' ? 'verifier' : 'reinit'}=${t}`, LANG(b)));
    }
    return rep({ ok: true, envoye: true });
  }
  const u = { id, email, ...(await hacher(b.mdp, null, env.PBKDF2_TOURS)), v: 0, verifie: false, cree: new Date(maintenant).toISOString(),
    acces: { formule: null, jusqu_au: null }, echecs: 0, dernier_mail: maintenant, lang: LANG(b),
    ...(typeof b.parrain === 'string' && CODE_PARRAIN.test(b.parrain) ? { parrain_de: b.parrain } : {}),   // 573
    ...(origineDe(b.origine) ? { origine: b.origine } : {}) };   // 848
  u.source = attributionCompte(req, u.origine);                 // 1108 : famille de la source (+ id court du post), rien d'autre
  try { const r = await empreinteReseau(req, env); if (r) u.reseau = r; } catch (e) { /* 1010 : jamais bloquant */ }
  await ecrire(env, u);
  await noter(env, 'compte', { src: u.source });                // 1108 : +1 compte pour cette source (compteur du jour)
  await alerte(env, `nouveau compte : ${masquer(email)} (adresse pas encore confirmée)`);
  const m = await envoyerMail(env, email, messageMail('verif', `${base(req, env)}/?verifier=${await lien(env, u, 'verif', VERIF_H)}`, LANG(b)));
  return rep({ ok: true, envoye: m.ok, raison: m.raison || undefined });
}
async function connexionCompte(req, env, b) {
  const email = normaliser(b.email);
  if (!email || typeof b.mdp !== 'string') return rep({ ok: false, erreur: 'identifiants' }, 401);
  const u = await lire(env, await idCompte(email));
  if (!u) { await hacher(b.mdp, null, env.PBKDF2_TOURS); return rep({ ok: false, erreur: 'identifiants' }, 401); }   // même durée
  if (u.bloque_jusqu && u.bloque_jusqu > Date.now()) return rep({ ok: false, erreur: 'bloque' }, 429);
  const h = await hacher(b.mdp, u.sel, u.iter);
  if (!egal(h.hash, u.hash)) {
    u.echecs = (u.echecs || 0) + 1;
    if (u.echecs >= MAX_ECHECS) { u.bloque_jusqu = Date.now() + BLOCAGE_MIN * 60e3; u.echecs = 0; }
    await ecrire(env, u);
    return rep({ ok: false, erreur: 'identifiants' }, 401);
  }
  if (!u.verifie) return rep({ ok: false, erreur: 'non_verifie' }, 403);
  if (u.desactive) return rep({ ok: false, erreur: 'desactive' }, 403);   // 971
  u.echecs = 0; u.bloque_jusqu = null; u.vu = new Date().toISOString();
  await ecrire(env, u);
  return rep({ ok: true, compte: vueCompte(u) }, 200, { 'Set-Cookie': await cookieSession(env, u) });
}
// Tout ce qui suit la PREMIÈRE confirmation d'une adresse (lien e-mail ou, 624, Google) : essai, place fondateur,
// alerte, parrainage, code de parrainage, e-mail de bienvenue. Rend true si l'essai a été offert.
async function premiereConfirmation(req, env, u, lang, via = '') {
  if (!u.verifie) { u.verifie = true; u.verifie_le = new Date().toISOString(); }
  let deja = null;                                              // 1010 : un seul essai par appareil et connexion
  try { if (!u.reseau) u.reseau = await empreinteReseau(req, env); deja = await essaiDejaPris(env, u); } catch (e) { deja = null; }
  const essai = deja ? false : offrirEssai(u, joursEssai(env));  // 615 : 3 jours offerts à la confirmation
  await ecrire(env, u);
  try { await noterReseau(env, u); } catch (e) { /* jamais bloquant */ }
  if (deja) await alerte(env, `⚠️ ${masquer(u.email)} : même appareil et même connexion que ${masquer(deja.email || '?')} (essai déjà pris le ${String(deja.essai_le || '').slice(0, 10)}) — pas de jours offerts`);
  // 474 : les 100 premiers comptes confirmés sont fondateurs, automatiquement (place figée à la confirmation)
  try { if (await attribuerFondateur(env, u)) await ecrire(env, u); } catch (e) { /* recalculé à la prochaine visite */ }
  await alerte(env, `adresse confirmée${via} : ${masquer(u.email)}${u.fondateur_place ? ' · fondateur n° ' + u.fondateur_place : ''}${essai ? ` · ${joursEssai(env)} jours offerts` : ''}`);
  try { await recompenserParrainage(env, u); } catch (e) { /* 573 : jamais bloquant */ }
  try { if (await codeParrain(env, u)) await ecrire(env, u); } catch (e) { /* 573 : créé à la prochaine visite */ }
  try { await envoyerMail(env, u.email, mailBienvenue(u, base(req, env), u.lang || lang)); } catch (e) { /* 621 : jamais bloquant */ }
  return essai;
}
async function verifier(req, env, b) {
  const u = await lireLien(env, b.jeton, 'verif');
  if (!u) return rep({ ok: false, erreur: 'lien_invalide' }, 400);
  const nouveau = !u.verifie;
  if (u.desactive) return rep({ ok: false, erreur: 'desactive' }, 403);   // 971
  if (nouveau && await estJetable(env, u.email)) {              // 971 : domaine devenu jetable entre l'inscription et le lien
    desactiver(u, 'adresse jetable');
    await ecrire(env, u);
    await alerte(env, `🚫 confirmation refusée (adresse jetable), compte désactivé : ${masquer(u.email)}`);
    return rep({ ok: false, erreur: 'email_jetable' }, 403);
  }
  u.v = (u.v || 0) + 1;                                         // le lien ne sert qu'une fois
  let essai = false;
  if (nouveau) essai = await premiereConfirmation(req, env, u, LANG(b));
  else await ecrire(env, u);
  return rep({ ok: true, compte: vueCompte(u), essai: !!essai }, 200, { 'Set-Cookie': await cookieSession(env, u) });
}

// --------------------------------------------------------------------------------------------- connexion avec Google
// 02/12/2026 (paquet 624, Lucas : « on va ajouter la connexion avec Google pour que ça soit plus rapide et efficace ») —
// OpenID Connect, flux « code » côté serveur : /compte/google part chez Google (état et nonce signés dans un cookie de 10
// minutes), /compte/google/retour échange le code contre le jeton d'identité DIRECTEMENT auprès de Google (avec le secret
// du client) puis vérifie émetteur, destinataire, expiration, nonce et adresse confirmée par Google. Seule l'adresse e-mail
// est demandée (portées « openid email »). Adresse connue : connexion (et confirmation si elle ne l'était pas) ; inconnue :
// compte créé déjà confirmé, sans mot de passe (« mot de passe oublié » en crée un). Secrets GOOGLE_CLIENT_ID et
// GOOGLE_CLIENT_SECRET (deploy_algo.yml) ; sans eux, le bouton n'apparaît pas.
export const COOKIE_GOOGLE = 'gsa_google', GOOGLE_MIN = 10;
export const googleActif = (env) => !!(env.GOOGLE_CLIENT_ID && env.GOOGLE_CLIENT_SECRET);
const versAccueil = (url, cookies = []) => {
  const h = new Headers({ Location: url, 'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer' });
  for (const c of cookies) h.append('Set-Cookie', c);
  return new Response(null, { status: 302, headers: h });
};
const finGoogle = `${COOKIE_GOOGLE}=; Path=/compte/google; HttpOnly; Secure; SameSite=Lax; Max-Age=0`;
export function lireJetonGoogle(idToken, clientId, nonce, maintenant = Date.now()) {
  // le jeton vient directement de Google (échange serveur à serveur en TLS) : sa signature n'a pas à être revérifiée
  // (documentation OpenID de Google) ; ses champs, si.
  try {
    const c = JSON.parse(new TextDecoder().decode(deb64u(String(idToken).split('.')[1])));
    if (!['https://accounts.google.com', 'accounts.google.com'].includes(c.iss)) return null;
    if (c.aud !== clientId || !(c.exp * 1000 > maintenant) || c.nonce !== nonce) return null;
    if (!(c.email_verified === true || c.email_verified === 'true') || !c.email) return null;
    return { email: String(c.email), sub: String(c.sub || '') };
  } catch (e) { return null; }
}
export async function routeGoogle(req, env, url) {
  const site = base(req, env), lang = url.searchParams.get('lang') === 'en' ? 'en' : 'fr', q = lang === 'en' ? '&lang=en' : '';
  if (!googleActif(env) || !env.COFFRE || !env.CLE_PRIVEE) return versAccueil(`${site}/?google=indisponible${q}`);
  const retour = `${site}/compte/google/retour`;
  if (url.pathname === '/compte/google') {
    const r = crypto.getRandomValues(new Uint8Array(32)), etat = b64u(r.slice(0, 16)), nonce = b64u(r.slice(16));
    const parrain = String(url.searchParams.get('parrain') || '').toUpperCase();
    const corps_ = [etat, nonce, CODE_PARRAIN.test(parrain) ? parrain : '', lang, Date.now()].join('.');
    const cookie = `${COOKIE_GOOGLE}=${corps_}.${await signer(env, 'g|' + corps_)}; Path=/compte/google; HttpOnly; Secure; SameSite=Lax; Max-Age=${GOOGLE_MIN * 60}`;
    const o_ = origineDe(String(url.searchParams.get('origine') || ''));   // 848 : l'origine, à part (le cookie signé ne change pas)
    const cookieO = o_ ? `${COOKIE_ORIGINE}=${o_}; Path=/compte/google; HttpOnly; Secure; SameSite=Lax; Max-Age=${GOOGLE_MIN * 60}` : null;
    const g = new URL('https://accounts.google.com/o/oauth2/v2/auth');
    for (const [k, v] of Object.entries({ client_id: env.GOOGLE_CLIENT_ID, redirect_uri: retour, response_type: 'code', scope: 'openid email',
      state: etat, nonce, prompt: 'select_account', hl: lang })) g.searchParams.set(k, v);
    return versAccueil(g.toString(), cookieO ? [cookie, cookieO] : [cookie]);
  }
  // --- retour de Google
  const morceaux = lireCookie(req, COOKIE_GOOGLE).split('.');
  const erreur = (code) => versAccueil(`${site}/?google=${code}${q}`, [finGoogle]);
  if (morceaux.length !== 6) return erreur('expire');
  const [etat, nonce, parrain, langC, t] = morceaux, corps_ = morceaux.slice(0, 5).join('.');
  if (!egal(te.encode(morceaux[5]), te.encode(await signer(env, 'g|' + corps_))) || Date.now() - Number(t) > GOOGLE_MIN * 60e3) return erreur('expire');
  if (url.searchParams.get('error')) return erreur('annule');
  if (!url.searchParams.get('code') || url.searchParams.get('state') !== etat) return erreur('expire');
  let jeton = null;
  try {
    const f = new URLSearchParams({ code: url.searchParams.get('code'), client_id: env.GOOGLE_CLIENT_ID, client_secret: env.GOOGLE_CLIENT_SECRET,
      redirect_uri: retour, grant_type: 'authorization_code' });
    const r = await fetch('https://oauth2.googleapis.com/token', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: f });
    const o = await r.json();
    jeton = r.ok && o.id_token ? lireJetonGoogle(o.id_token, env.GOOGLE_CLIENT_ID, nonce) : null;
  } catch (e) { jeton = null; }
  if (!jeton) return erreur('refuse');
  const email = normaliser(jeton.email);
  if (!email) return erreur('refuse');
  const lg = langC === 'en' ? 'en' : 'fr', qq = lg === 'en' ? '&lang=en' : '';
  const id = await idCompte(email);
  let u = await lire(env, id), essai = false;
  if (u && u.desactive) return erreur('desactive');              // 971
  if (!u && await estJetable(env, email)) {                      // 971 : un compte Google peut porter n'importe quelle adresse
    await alerte(env, `🚫 inscription Google refusée (adresse jetable) : ${masquer(email)}`);
    return erreur('email_jetable');
  }
  if (!u) {
    u = { id, email, v: 0, verifie: false, cree: new Date().toISOString(), acces: { formule: null, jusqu_au: null }, echecs: 0, lang: lg,
      google: jeton.sub, ...(CODE_PARRAIN.test(parrain) ? { parrain_de: parrain } : {}),
      ...(origineDe(lireCookie(req, COOKIE_ORIGINE)) ? { origine: lireCookie(req, COOKIE_ORIGINE) } : { origine: 'google-connexion:inconnue' }) };   // 848
    u.source = attributionCompte(req, origineDe(lireCookie(req, COOKIE_ORIGINE)));   // 1108 : cookie du lien marqué, sinon 848
    await noter(env, 'compte', { src: u.source });              // 1108
    await alerte(env, `nouveau compte avec Google : ${masquer(email)}`);
  }
  if (u.bloque_jusqu && u.bloque_jusqu > Date.now()) return erreur('bloque');
  u.google = u.google || jeton.sub;
  u.echecs = 0; u.bloque_jusqu = null; u.vu = new Date().toISOString();
  if (!u.verifie) essai = await premiereConfirmation(req, env, u, lg, ' avec Google');
  else await ecrire(env, u);
  return versAccueil(`${site}/?bienvenue=${essai ? 'essai' : 'google'}${qq}`, [await cookieSession(env, u), finGoogle]);
}

// --------------------------------------------------------------------------------------------- confirmation : relance
// 02/12/2026 (paquet 624, Lucas : « e-mail non confirmé, il faut créer un bouton de relance ») — un nouveau lien de
// confirmation (48 h), envoyé par l'administrateur (bouton) ou automatiquement UNE fois, 20 à 48 h après l'inscription.
export async function relancerVerif(req, env, u, auto = false) {
  if (!u || u.verifie) return false;
  const m = await envoyerMail(env, u.email, messageMail('verif', `${base(req, env)}/?verifier=${await lien(env, u, 'verif', VERIF_H)}`, u.lang || 'fr'));
  if (!m.ok) return false;
  u.dernier_mail = Date.now();
  u.relance_verif = new Date().toISOString();
  u.historique = [...(u.historique || []).slice(-19), { le: u.relance_verif, mail: `relance de la confirmation (${auto ? 'automatique' : 'administrateur'})` }];
  await ecrire(env, u);
  return true;
}
export async function relancesVerif(env, maintenant = Date.now()) {
  let n = 0, curseur;
  const req = new Request(String(env.SITE_URL || 'https://gamesetalgo.com'));
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      const u = await lire(env, o.key.slice('comptes/u/'.length, -5));
      if (!u || u.verifie || u.relance_verif || !u.cree) continue;
      const age = maintenant - Date.parse(u.cree);
      if (!(age >= 20 * 3600e3 && age <= 48 * 3600e3)) continue;
      if (await relancerVerif(req, env, u, true)) n++;
    }
    curseur = l.truncated ? l.cursor : undefined;
  } while (curseur);
  if (n) await alerte(env, `confirmation relancée automatiquement : ${n} compte${n > 1 ? 's' : ''}`);
  return n;
}
async function oubli(req, env, b) {
  if (!(await humain(req, env, b.turnstile))) return rep({ ok: false, erreur: 'robot' }, 403);
  const email = normaliser(b.email);
  if (email) {
    const u = await lire(env, await idCompte(email));
    if (u && (!u.dernier_mail || Date.now() - u.dernier_mail > ENVOI_MIN_S * 1000)) {
      u.dernier_mail = Date.now();
      await ecrire(env, u);
      await envoyerMail(env, email, messageMail('reinit', `${base(req, env)}/?reinit=${await lien(env, u, 'reinit', REINIT_H)}`, LANG(b)));
    }
  }
  return rep({ ok: true, envoye: true });
}
async function reinit(req, env, b) {
  if (!mdpValide(b.mdp)) return rep({ ok: false, erreur: 'mdp_court' }, 400);
  const u = await lireLien(env, b.jeton, 'reinit');
  if (!u) return rep({ ok: false, erreur: 'lien_invalide' }, 400);
  Object.assign(u, await hacher(b.mdp, null, env.PBKDF2_TOURS));
  u.v = (u.v || 0) + 1; u.verifie = true; u.echecs = 0; u.bloque_jusqu = null;   // toutes les sessions fermées
  await ecrire(env, u);
  return rep({ ok: true, compte: vueCompte(u) }, 200, { 'Set-Cookie': await cookieSession(env, u) });
}

// 23/11/2026 (paquet 382) — RGPD : changer de mot de passe, supprimer son compte (effacement immédiat), télécharger ses
// données. Les deux premiers demandent le mot de passe actuel.
async function verifierMdp(u, mdp) {
  if (!u || typeof mdp !== 'string') return false;
  return egal((await hacher(mdp, u.sel, u.iter)).hash, u.hash);
}
async function changerMdp(req, env, b) {
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  if (!mdpValide(b.nouveau)) return rep({ ok: false, erreur: 'mdp_court' }, 400);
  if (!(await verifierMdp(u, b.ancien))) return rep({ ok: false, erreur: 'mdp_faux' }, 403);
  Object.assign(u, await hacher(b.nouveau, null, env.PBKDF2_TOURS));
  u.v = (u.v || 0) + 1;                                          // les autres sessions sont fermées
  await ecrire(env, u);
  return rep({ ok: true, compte: vueCompte(u) }, 200, { 'Set-Cookie': await cookieSession(env, u) });
}
async function supprimer(req, env, b) {
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  // 624 : compte créé avec Google, sans mot de passe : l'adresse du compte, retapée, sert de confirmation
  const sansMdp = !u.hash && typeof b.email === 'string' && normaliser(b.email) === u.email;
  if (!sansMdp && !(await verifierMdp(u, b.mdp))) return rep({ ok: false, erreur: 'mdp_faux' }, 403);
  await effacerCompte(env, u);
  return rep({ ok: true }, 200, { 'Set-Cookie': `${COOKIE_COMPTE}=; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=0` });
}
// 702 : tout ce qu'efface la suppression d'un compte (par son titulaire, ou par l'administrateur pour un compte jamais
// confirmé depuis plus de NON_CONFIRME_J jours)
export const NON_CONFIRME_J = 7;
export async function effacerCompte(env, u) {
  try { await arreterSiSuppression(env, u); } catch (e) { /* 1107 : alerte envoyée ; la suppression continue */ }
  if (u.agenda) { try { await env.COFFRE.delete(`agenda/${u.agenda}.json`); } catch (e) { /* rien */ } }   // 1245
  await env.COFFRE.delete(chemin(u.id));
  await suivreCompte(env, u.id, null);                       // 483 : plus aucune notification
  try { for (const o of (await env.COFFRE.list({ prefix: `comptes/messages/${u.id}/` })).objects || []) await env.COFFRE.delete(o.key); } catch (e) { /* 542 */ }
  try {                                                      // 696 : retiré de ses ligues privées de l'Arena
    const oa = await env.COFFRE.get(`arena/u/${u.id}.json`), ja = oa ? JSON.parse(await oa.text()) : null;
    for (const c of (ja && ja.ligues) || []) {
      const k = `arena/ligues/${String(c).replace(/[^A-Z0-9]/g, '')}.json`, ol = await env.COFFRE.get(k), L = ol ? JSON.parse(await ol.text()) : null;
      if (!L || !L.membres) continue;
      delete L.membres[u.id];
      if (L.par === u.id) L.par = Object.keys(L.membres)[0] || null;
      if (Object.keys(L.membres).length) await env.COFFRE.put(k, JSON.stringify(L), { httpMetadata: { contentType: 'application/json' } }); else await env.COFFRE.delete(k);
    }
  } catch (e) { /* la suppression continue */ }
  try { await env.COFFRE.delete(`arena/u/${u.id}.json`); } catch (e) { /* 556 : pseudo et choix de l'Arena effacés */ }
  try { if (u.parrain_code) await env.COFFRE.delete(`parrainage/codes/${u.parrain_code}.json`); } catch (e) { /* 573 */ }
  try { await env.COFFRE.delete(`jeux/u/${u.id}.json`); } catch (e) { /* 573 : records des jeux */ }
}
// 28/11/2026 (paquet 542, Lucas : « que quelqu'un qui demande un abonnement puisse envoyer une demande s'il y a un
// problème ») — UN PROBLÈME ? ÉCRIS-NOUS : depuis « Mon compte », un message (sujet + texte, 1 000 caractères au plus,
// 3 par jour) part à l'administrateur par Telegram et par e-mail (ADMIN_EMAIL, adresse du client en clair pour répondre),
// et s'affiche dans /compte/admin (« Messages des clients »). Gardé avec le compte (export) et effacé avec lui.
export const SUJETS_MESSAGE = Object.freeze(['paiement', 'acces', 'facture', 'compte', 'autre']);
export const MSG_MAX = 1000, MSG_PAR_JOUR = 3;
const LIB_SUJET = { paiement: 'paiement / virement', acces: 'accès Plus', facture: 'facture', compte: 'compte', autre: 'autre' };
async function messageClient(req, env, b) {
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  const sujet = SUJETS_MESSAGE.includes(b.sujet) ? b.sujet : 'autre';
  const texte = String(b.texte || '').replace(/\r/g, '').replace(/[\u0000-\u0008\u000b-\u001f]/g, '').trim().slice(0, MSG_MAX);
  if (texte.length < 5) return rep({ ok: false, erreur: 'vide' }, 400);
  const maintenant = new Date().toISOString(), jour = maintenant.slice(0, 10);
  const n = u.messages_jour && u.messages_jour.jour === jour ? u.messages_jour.n : 0;
  if (n >= MSG_PAR_JOUR) return rep({ ok: false, erreur: 'trop' }, 429);
  u.messages_jour = { jour, n: n + 1 };
  u.messages_total = (u.messages_total || 0) + 1;              // ordre sûr, même pour deux messages dans la même milliseconde
  u.messages = [...(u.messages || []).slice(-9), { le: maintenant, sujet, texte }];
  await ecrire(env, u);
  const id = `${maintenant.replace(/[^0-9]/g, '').slice(0, 14)}-${crypto.randomUUID().slice(0, 8)}`;
  const m = { cle: `comptes/messages/${u.id}/${id}.json`, le: maintenant, email: u.email, sujet, texte, reference: referenceVirement(u),
    demande: u.demande ? { formule: u.demande.formule, montant: u.demande.montant, le: u.demande.le } : null,
    acces_immediat: !!u.acces_immediat, abonne: abonne(u), traite: false, ordre: u.messages_total };
  await env.COFFRE.put(m.cle, JSON.stringify(m));
  await alerteAdmin(env, `message d'un client (${LIB_SUJET[sujet]}) · ${masquer(u.email)} · réf. ${m.reference}${m.demande ? ' · demande en attente' : ''} : ${texte.slice(0, 600)}`, u.email);
  return rep({ ok: true });
}
// 602 (Lucas : « pouvoir supprimer les messages reçus des clients ») : le message disparaît de l'administration ET de la
// copie gardée sur le compte du client (u.messages, mêmes date et texte).
export async function supprimerMessage(env, cle, m) {
  await env.COFFRE.delete(cle);
  const id = cle.split('/')[2], u = id ? await lire(env, id) : null;
  if (u && Array.isArray(u.messages)) {
    const avant = u.messages.length;
    u.messages = u.messages.filter((x) => !(x.le === m.le && x.texte === m.texte));
    if (u.messages.length !== avant) await ecrire(env, u);
  }
  return { ok: true };
}
export async function messagesClients(env, n = 50) {
  const cles = [];
  let cursor;
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/messages/', cursor });
    for (const o of l.objects || []) cles.push(o.key);
    cursor = l.truncated ? l.cursor : undefined;
  } while (cursor && cles.length < 2000);
  const out = [];
  for (const k of cles) {
    try { const o = await env.COFFRE.get(k); if (o) out.push(JSON.parse(await o.text())); } catch (e) { /* ignoré */ }
  }
  return out.sort((a, b) => String(b.le).localeCompare(String(a.le)) || (b.ordre || 0) - (a.ordre || 0)).slice(0, n);
}
// 26/11/2026 (paquet 476, Lucas) — FAVORIS : joueurs (noms) et matchs (identifiants) gardés sur le compte, gratuit
// compris. Ils ne donnent accès à rien de réservé : ils trient, filtrent et marquent la liste. Bornés (200 joueurs,
// 60 matchs : les plus anciens partent d'abord).
export const FAV_MAX = Object.freeze({ joueurs: 200, matchs: 60 });
export function favorisDe(u) {
  const f = (u && u.favoris) || {};
  return { joueurs: Array.isArray(f.joueurs) ? f.joueurs : [], matchs: Array.isArray(f.matchs) ? f.matchs : [] };
}
const AVIS_LIB = { prix: 'le prix', valeur: "je n'ai pas vu ce que Plus apporte", contenu: 'il manque des matchs, tournois ou sports',
  curieux: 'je regarde par curiosité', autre: 'autre chose', passe: 'ne plus demander' };
async function avisPlus(req, env, b) {
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  const choix = String(b.choix || '');
  if (!AVIS_CHOIX.includes(choix)) return rep({ ok: false, erreur: 'requete' }, 400);
  if (u.avis_plus) return rep({ ok: true, compte: vueCompte(u) });          // une seule réponse
  const texte = String(b.texte || '').replace(/[\u0000-\u001f]+/g, ' ').trim().slice(0, AVIS_TEXTE_MAX);
  u.avis_plus = { choix, le: new Date().toISOString(), ...(texte ? { texte } : {}) };
  await ecrire(env, u);
  if (choix !== 'passe') { try { await alerte(env, `avis de fin d'accès Plus : ${AVIS_LIB[choix]}${texte ? ' · « ' + texte.slice(0, 200) + ' »' : ''}`); } catch (e) { /* rien */ } }
  return rep({ ok: true, compte: vueCompte(u) });
}

async function favoris(req, env, b) {
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  const k = b.type === 'joueur' ? 'joueurs' : b.type === 'match' ? 'matchs' : null;
  const cle = String(b.cle || '').replace(/[\u0000-\u001f<>]/g, '').trim().slice(0, 120);
  if (!k || !cle) return rep({ ok: false, erreur: 'requete' }, 400);
  const F = favorisDe(u);
  F[k] = (b.actif === false ? F[k].filter((x) => x !== cle) : [cle, ...F[k].filter((x) => x !== cle)]).slice(0, FAV_MAX[k]);
  u.favoris = F;
  await ecrire(env, u);
  if (Array.isArray(u.push) && u.push.length) await suivreCompte(env, u.id, u);   // 483 : l'index des notifications suit
  return rep({ ok: true, favoris: F });
}
async function exporter(req, env) {
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  const garde = ['email', 'cree', 'verifie', 'verifie_le', 'vu', 'acces', 'historique', 'lang', 'fondateur', 'factures', 'acces_immediat',
    'fondateur_place', 'ouverture_envoyee', 'demande', 'favoris', 'push', 'messages', 'origine', 'jours_vus', 'jours_total', 'avis_plus', 'mail_matin'];   // 1036   // 542 : + ses messages ; 848 : + d'où il vient ; 896 : + jours de visite, réponse de fin d'accès
  garde.push('achats', 'achats_renonciation');   // 1100 : achats à l'unité et cases cochées avant de payer
  garde.push('abonnement');   // 1107 : renouvellement automatique (statut, dates, case cochée)
  garde.push('source');   // 1108 : la source retenue à l'inscription (famille du lien, id court du post)
  const d = Object.fromEntries(garde.filter((k) => k in u).map((k) => [k, u[k]]));
  d.mot_de_passe = 'jamais stocké en clair : seulement une empreinte (PBKDF2-SHA256)';
  return new Response(JSON.stringify(d, null, 1), { headers: { ...H, 'Content-Disposition': 'attachment; filename="mes-donnees-gamesetalgo.json"' } });
}

export async function apiCompte(req, env, url, cle = false) {
  const p = url.pathname.slice('/compte/api/'.length);
  if (!env.COFFRE || !env.CLE_PRIVEE || String(env.CLE_PRIVEE).length < 24) return rep({ ok: false, erreur: 'ferme' }, 503);
  if (p === 'moi' && req.method === 'GET') {
    const u = await utilisateur(req, env);
    // 474 : comptes confirmés avant les places automatiques : place calculée une seule fois, puis gardée
    if (u && u.verifie && !u.fondateur_calcule && !u.fondateur_place) { try { if (await attribuerFondateur(env, u)) await ecrire(env, u); } catch (e) { /* plus tard */ } }
    if (u && u.verifie && !u.parrain_code) { try { if (await codeParrain(env, u)) await ecrire(env, u); } catch (e) { /* 573 : plus tard */ } }
    if (u && noterVisite(u)) { try { await ecrire(env, u); } catch (e) { /* 896 : la prochaine fois */ } }
    return rep({ ok: true, compte: u ? vueCompte(u) : null, admin: !!cle || estAdmin(u), paiement: paiementDe(u, env), tarifs: TARIFS, promo_fondateur: PROMO_FONDATEUR, lancement: lancementActif() ? LANCEMENT : null, pass_open: passOuvert() ? { prix: PASS_OPEN.prix, fin: PASS_OPEN.fin } : null,   // 1157   // 608 ; 1043
      carte: carteActive(env) ? { test: modeTest(env) } : null,   // 554 : bouton « Payer par carte »
      turnstile: env.TURNSTILE_SECRET && env.TURNSTILE_SITEKEY ? String(env.TURNSTILE_SITEKEY) : null, google: googleActif(env) });   // 624
  }
  if (p === 'export' && req.method === 'GET') return exporter(req, env);
  if (p === 'push/cle' && req.method === 'GET') {               // 483 : clé publique des notifications
    try { return rep({ ok: true, cle: await clePublique(env) }); } catch (e) { return rep({ ok: false, erreur: 'defaut' }, 503); }
  }
  if (p === 'facture' && req.method === 'GET') return factureClient(req, env, url);        // 386 : ses propres factures
  if (req.method !== 'POST') return rep({ ok: false, erreur: 'methode' }, 405);
  if (!memeOrigine(req)) return rep({ ok: false, erreur: 'origine' }, 403);
  if (p === 'deconnexion') return rep({ ok: true }, 200, { 'Set-Cookie': `${COOKIE_COMPTE}=; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=0` });
  const b = await corps(req);
  if (!b) return rep({ ok: false, erreur: 'requete' }, 400);
  if (p === 'inscription') return inscription(req, env, b);
  if (p === 'connexion') return connexionCompte(req, env, b);
  if (p === 'verifier') return verifier(req, env, b);
  if (p === 'oubli') return oubli(req, env, b);
  if (p === 'reinit') return reinit(req, env, b);
  if (p === 'code') return utiliserCode(req, env, b);
  if (p === 'mdp') return changerMdp(req, env, b);
  if (p === 'supprimer') return supprimer(req, env, b);
  if (p === 'fondateur') return fondateur(req, env, b);
  if (p === 'acces_immediat') return accesImmediat(req, env, b);
  if (p === 'abonnement') return demandeAbonnement(req, env, b);
  if (p === 'carte') return creerPaiement(req, env, b);           // 554 : départ vers la page de paiement Stripe
  if (p === 'achat') return creerAchat(req, env, b);              // 1100 : achat à l'unité (étude Kalshi), paiement unique Stripe
  if (p === 'reactiver') return reactiverRenouvellement(req, env); // 1107 : renouvellement réactivé avant la fin de la période
  if (p === 'rib') return renvoyerRib(req, env);                  // 484 : coordonnées du virement renvoyées par e-mail
  if (p === 'favoris') return favoris(req, env, b);
  if (p === 'agenda') {                                         // 1245 : le lien d'agenda « mes joueurs, mes équipes »
    const u = await utilisateur(req, env);
    if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
    return rep({ ok: true, url: await lienAgenda(env, u, ecrire, b.nouveau === true) });
  }
  if (p === 'mail_matin') {                                     // 1036 : l'e-mail du matin, sur demande seulement
    const u = await utilisateur(req, env);
    if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
    if (!u.verifie) return rep({ ok: false, erreur: 'non_verifie' }, 403);
    if (b.actif) u.mail_matin = u.mail_matin || new Date().toISOString(); else delete u.mail_matin;
    await ecrire(env, u);
    return rep({ ok: true, compte: vueCompte(u) });
  }
  if (p === 'message') return messageClient(req, env, b);       // 542 : « Un problème ? Écris-nous »
  if (p === 'avis') return avisPlus(req, env, b);                // 896 : question de fin d'accès
  if (p === 'push') {                                           // 483 : notifications du téléphone (abonnés Plus)
    const u = await utilisateur(req, env);
    if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
    return routePush(env, u, b, rep);
  }
  return rep({ ok: false, erreur: 'inconnu' }, 404);
}

// --------------------------------------------------------------------------------------------- liste d'attente fondateurs
// 23/11/2026 (paquet 384, Lucas : « liste d'attente fondateurs sur la page Plus », « pas de compteur visible ») : un compte
// connecté et CONFIRMÉ réserve (ou annule) sa place. L'ordre des réservations décide des places ; il n'est visible que dans
// /compte/admin. Réserver ne coûte rien et n'engage à rien ; un e-mail de confirmation part une seule fois.
async function fondateur(req, env, b) {
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  if (!u.verifie) return rep({ ok: false, erreur: 'non_verifie' }, 403);
  const maintenant = new Date().toISOString();
  if (b.reserver === false) {
    if (u.fondateur) {
      delete u.fondateur;
      u.historique = [...(u.historique || []).slice(-19), { le: maintenant, fondateur: 'annule' }];
      await ecrire(env, u);
      await alerte(env, `place fondateur annulée : ${masquer(u.email)}`);
    }
    return rep({ ok: true, compte: vueCompte(u) });
  }
  if (!u.fondateur) {
    u.fondateur = { le: maintenant };
    u.historique = [...(u.historique || []).slice(-19), { le: maintenant, fondateur: 'reserve' }];
    const premier = !u.fondateur_mail;
    u.fondateur_mail = true;
    await ecrire(env, u);
    if (premier) { try { await envoyerMail(env, u.email, messageMail('fondateur', base(req, env), u.lang || LANG(b))); } catch (e) { /* la place reste réservée */ } }
    await alerte(env, `place fondateur réservée : ${masquer(u.email)}`);
  }
  return rep({ ok: true, compte: vueCompte(u) });
}

// --------------------------------------------------------------------------------------------- accès immédiat
// 24/11/2026 (paquet 403, Lucas : « paiement sans rétractation ») : avant de payer, le client coche deux cases dans la
// section Plus : il DEMANDE que l'accès commence dès réception de chaque paiement, avant la fin des 14 jours, et il
// RECONNAÎT perdre son droit de rétractation une fois l'accès ouvert (Code de la consommation, art. L221-28 13° pour un
// contenu numérique fourni sans support matériel). Les deux textes exacts, leur version, la date et la langue sont
// gardés sur le compte (preuve) ; une confirmation part par e-mail (support durable). Sans cette demande, le virement
// n'est validé dans /compte/admin que si l'admin coche « sans renonciation » : le client garde alors ses 14 jours.
// La demande peut être retirée tant qu'aucun accès payé n'est ouvert.
export const RENONCIATION_VERSION = '2026-11-24';
export const TEXTES_RENONCIATION = Object.freeze({
  fr: Object.freeze(["Je demande que mon accès Plus commence dès réception de chacun de mes paiements, avant la fin du délai de rétractation de 14 jours.",
    "Je reconnais qu'une fois l'accès ouvert, je perds mon droit de rétractation."]),
  en: Object.freeze(['I ask for my Plus access to start as soon as each of my payments is received, before the 14-day withdrawal period ends.',
    'I acknowledge that once access is open, I lose my right of withdrawal.']) });
export function mailRenonciation(r, url) {
  const fr = r.lang !== 'en', d = String(r.le).slice(0, 10).split('-').reverse().join('/');
  const t = fr ? ['Ta demande d’accès immédiat', `Le ${d}, tu as coché les deux cases suivantes sur Game Set Algo :`,
    'Garde cet e-mail : il confirme ta demande. Tu peux la retirer depuis la section Plus tant que ton accès payé n’est pas ouvert.']
    : ['Your immediate access request', `On ${d}, you ticked the following two boxes on Game Set Algo:`,
      'Keep this email: it confirms your request. You can withdraw it from the Plus section until your paid access opens.'];
  const html = cadreMail({ lang: fr ? 'fr' : 'en', surtitre: fr ? 'Accès immédiat' : 'Immediate access', titre: t[0],
    corps: MAIL_P(ESC(t[1])) + MAIL_LISTE(r.textes.map(ESC)) + MAIL_P(ESC(t[2])), pied: [`${fr ? 'Version des conditions' : 'Terms version'} ${ESC(r.version)}`], site: url });
  return { sujet: t[0], html, texte: `${t[1]}\n- ${r.textes.join('\n- ')}\n\n${t[2]}\n${url}` };
}
async function accesImmediat(req, env, b) {
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  if (!u.verifie) return rep({ ok: false, erreur: 'non_verifie' }, 403);
  const maintenant = new Date().toISOString();
  if (b.retirer === true) {
    if (u.acces_immediat && abonne(u) && (u.acces || {}).paye) return rep({ ok: false, erreur: 'deja_ouvert' }, 409);
    if (u.acces_immediat) {
      delete u.acces_immediat;
      u.historique = [...(u.historique || []).slice(-19), { le: maintenant, acces_immediat: 'retire' }];
      await ecrire(env, u);
      await alerte(env, `accès immédiat retiré : ${masquer(u.email)}`);
    }
    return rep({ ok: true, compte: vueCompte(u) });
  }
  if (b.demande !== true || b.renonce !== true) return rep({ ok: false, erreur: 'deux_cases' }, 400);
  if (!u.acces_immediat) {
    const lang = LANG(b);
    u.acces_immediat = { le: maintenant, version: RENONCIATION_VERSION, lang, textes: [...TEXTES_RENONCIATION[lang]] };
    u.historique = [...(u.historique || []).slice(-19), { le: maintenant, acces_immediat: 'demande' }];
    await ecrire(env, u);
    try { await envoyerMail(env, u.email, mailRenonciation(u.acces_immediat, base(req, env))); } catch (e) { /* la demande reste notée */ }
    await alerteAdmin(env, `accès immédiat demandé (renonciation) : ${masquer(u.email)}`, u.email);
  }
  return rep({ ok: true, compte: vueCompte(u) });
}

// --------------------------------------------------------------------------------------------- codes d'accès
// 23/11/2026 (paquet 381, Lucas) : un CODE À USAGE UNIQUE active l'accès Plus d'un compte, sans paiement. Créé depuis
// /compte/admin : formule (semaine, mois, trimestre, année, ou un nombre de jours), validité du code (il ne marche plus
// après cette date même jamais utilisé). Au coffre, seule l'empreinte du code (SHA-256) : la liste ne montre que ses
// 4 derniers caractères. Utilisation : un compte connecté et confirmé le saisit dans « Mon compte » ; le code est marqué
// utilisé par une écriture conditionnelle (deux comptes en même temps : un seul gagne). 10 essais ratés par heure au plus.
const ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789';           // sans 0/O ni 1/I : se dicte et se recopie sans erreur
const MAX_ESSAIS_CODE = 10;
const PURGE_J = 30;
export function nouveauCode() {
  const r = crypto.getRandomValues(new Uint8Array(12));
  const c = [...r].map((x) => ALPHABET[x % ALPHABET.length]).join('');
  return `GSA-${c.slice(0, 4)}-${c.slice(4, 8)}-${c.slice(8, 12)}`;
}
export function normaliserCode(c) {
  const s = String(c || '').toUpperCase().replace(/[^A-Z0-9]/g, '');
  const corps = s.startsWith('GSA') ? s.slice(3) : s;
  return corps.length === 12 ? `GSA-${corps.slice(0, 4)}-${corps.slice(4, 8)}-${corps.slice(8, 12)}` : null;
}
const cheminCode = async (code) => `comptes/codes/${hex(new Uint8Array(await crypto.subtle.digest('SHA-256', te.encode('gsa-code:' + code))))}.json`;
export async function creerCodes(env, formule, jours, validiteJours, nombre = 1, note = '') {
  if (!(formule in FORMULES) || formule === 'admin' || formule === 'illimite') return { ok: false, erreur: 'formule' };
  const j = Number(jours) > 0 ? Math.min(Number(jours), 3660) : FORMULES[formule];
  if (!j) return { ok: false, erreur: 'jours' };
  const v = Math.max(1, Math.min(Number(validiteJours) || 30, 365));
  const n = Math.max(1, Math.min(Number(nombre) || 1, 50));
  const codes = [];
  for (let i = 0; i < n; i++) {
    const code = nouveauCode(), maintenant = Date.now();
    await env.COFFRE.put(await cheminCode(code), JSON.stringify({ indice: code.slice(-4), formule, jours: j,
      cree: new Date(maintenant).toISOString(), expire: new Date(maintenant + v * 86400e3).toISOString(),
      note: String(note || '').slice(0, 80), utilise_par: null, utilise_le: null }));
    codes.push(code);
  }
  return { ok: true, codes, formule, jours: j, valide_jours: v };
}
export async function listeCodes(env) {
  const out = [];
  let curseur;
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/codes/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      try { const x = JSON.parse(await (await env.COFFRE.get(o.key)).text()); out.push(x); } catch (e) { /* ignoré */ }
    }
    curseur = l.truncated ? l.cursor : undefined;
  } while (curseur);
  return out.sort((a, b) => String(b.cree).localeCompare(String(a.cree))).slice(0, 200);
}
// 892 (Lucas, 12/12/2026 : un compte avait utilisé 3 codes d'une même offre publiée sur X) : UN SEUL CODE PAR COMPTE
// ET PAR CAMPAGNE. La campagne est la note du code (/compte/admin, champ « note »), comparée sans casse ni espaces en
// trop ; les codes sans note forment une campagne à eux seuls. Un compte qui a déjà utilisé un code de la même campagne
// reçoit « code_campagne » et le code reste libre pour un autre. Contrôle fait en relisant les codes du coffre
// (comptes/codes/, peu nombreux), donc valable aussi pour les codes utilisés avant ce paquet.
const campagne = (n) => String(n || '').trim().replace(/\s+/g, ' ').toLowerCase();
async function dejaCampagne(env, email, note, sauf) {
  const c = campagne(note);
  let curseur;
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/codes/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      if (o.key === sauf) continue;
      try {
        const x = JSON.parse(await (await env.COFFRE.get(o.key)).text());
        if (x.utilise_par === email && campagne(x.note) === c) return true;
      } catch (e) { /* ignoré */ }
    }
    curseur = l.truncated ? l.cursor : undefined;
  } while (curseur);
  return false;
}
async function utiliserCode(req, env, b) {
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  if (!u.verifie) return rep({ ok: false, erreur: 'non_verifie' }, 403);
  const heure = Math.floor(Date.now() / 3600e3);
  if (u.essais_code && u.essais_code.h === heure && u.essais_code.n >= MAX_ESSAIS_CODE) return rep({ ok: false, erreur: 'bloque' }, 429);
  const code = normaliserCode(b.code), cle = code ? await cheminCode(code) : null;
  const o = cle ? await env.COFFRE.get(cle) : null;
  let x = null;
  try { x = o ? JSON.parse(await o.text()) : null; } catch (e) { x = null; }
  const raison = !x ? 'code_invalide' : x.utilise_par ? 'code_utilise' : Date.parse(x.expire) < Date.now() ? 'code_expire' : null;
  if (raison) {
    u.essais_code = { h: heure, n: (u.essais_code && u.essais_code.h === heure ? u.essais_code.n : 0) + 1 };
    await ecrire(env, u);
    return rep({ ok: false, erreur: raison }, 400);
  }
  if (await dejaCampagne(env, u.email, x.note, cle)) return rep({ ok: false, erreur: 'code_campagne' }, 400);   // 892
  x.utilise_par = u.email; x.utilise_le = new Date().toISOString();
  const pose = await env.COFFRE.put(cle, JSON.stringify(x), { onlyIf: { etagMatches: o.etag } });
  if (!pose) return rep({ ok: false, erreur: 'code_utilise' }, 400);           // un autre compte l'a pris à l'instant
  const r = await donnerAcces(env, u.email, x.formule, x.jours, 'code ' + x.indice);
  if (r.ok) await alerte(env, `code utilisé (…${x.indice}, ${x.jours} j) : ${masquer(u.email)}`);
  return rep(r.ok ? { ok: true, compte: r.compte, jours: x.jours } : r, r.ok ? 200 : 400);
}

// --------------------------------------------------------------------------------------------- administration
// Seulement sur l'adresse workers.dev, avec la clé privée (cookie du Lab ou en-tête X-Cle) : voir worker.js.
// 478 : canaux où le bot a été ajouté ou a vu un message (getUpdates, sans accusé de réception : rien n'est consommé ;
// aucun autre outil du dépôt n'utilise getUpdates ni de webhook pour ce bot). Le jeton n'est jamais renvoyé.
async function canauxTelegram(env) {
  if (!env.TELEGRAM_TOKEN) return { ok: false, erreur: 'TELEGRAM_TOKEN absent' };
  try {
    const r = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_TOKEN}/getUpdates?allowed_updates=${encodeURIComponent('["channel_post","my_chat_member","message"]')}`,
      { signal: AbortSignal.timeout(5000) });
    const o = await r.json();
    const vus = new Map();
    for (const u of (o && o.result) || []) {
      const c = (u.channel_post || u.my_chat_member || u.message || {}).chat;
      if (c && c.id && (c.type === 'channel' || c.type === 'supergroup' || c.type === 'group')) vus.set(String(c.id), { id: String(c.id), titre: String(c.title || c.type), type: c.type });
    }
    return { ok: true, chats: [...vus.values()], actuel: env.TELEGRAM_SITE_CHAT_ID ? String(env.TELEGRAM_SITE_CHAT_ID) : null };
  } catch (e) { return { ok: false, erreur: 'telegram injoignable' }; }
}
// 978 (Lucas, 14/12/2026 : « quand le worker supprime les comptes, il faudrait que ça soit supprimé d'ici ») : les comptes
// désactivés (adresse jetable) ne sont plus listés ni comptés nulle part (liste, inscriptions, entonnoir, résumé du jour).
// Ils restent au coffre, désactivés, pour qu'une réinscription avec la même adresse reste refusée. info.desactives : leur nombre.
export async function listeComptes(env, info = {}) {
  const out = [];
  info.desactives = 0;
  let curseur;
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      const u = await lire(env, o.key.slice('comptes/u/'.length, -5));
      // 382 : un compte jamais confirmé est effacé après 30 jours (politique de confidentialité)
      if (u && !u.verifie && Date.now() - Date.parse(u.cree || 0) > PURGE_J * 86400e3) { await env.COFFRE.delete(o.key); continue; }
      if (u && u.desactive) { info.desactives++; continue; }
      if (u) out.push(vueCompte(u));
    }
    curseur = l.truncated ? l.cursor : undefined;
  } while (curseur);
  return out.sort((a, b) => String(b.cree).localeCompare(String(a.cree)));
}
export async function donnerAcces(env, email, formule, jours, origine = 'admin') {
  const e = normaliser(email);
  if (!e || !(formule in FORMULES || formule === 'retirer')) return { ok: false, erreur: 'requete' };
  const u = await lire(env, await idCompte(e));
  if (!u) return { ok: false, erreur: 'inconnu' };
  if (formule === 'retirer') u.acces = { formule: null, jusqu_au: null };
  else {
    const j = Number(jours) > 0 ? Number(jours) : FORMULES[formule];
    const depart = Math.max(Date.now(), Date.parse((u.acces || {}).jusqu_au || 0) || 0);   // prolonge un accès en cours
    u.acces = { formule, jusqu_au: (formule === 'illimite' || formule === 'admin') ? null : (j ? new Date(depart + j * 86400e3).toISOString() : null),
      donne_le: new Date().toISOString() };
    // 1157 : le pass Open finit à une date fixe (jamais avant un accès déjà en cours)
    if (formule === 'pass_open' && !(Number(jours) > 0)) u.acces.jusqu_au = new Date(Math.max(depart, Date.parse(PASS_OPEN.fin))).toISOString();
  }
  u.historique = [...(u.historique || []).slice(-19), { le: new Date().toISOString(), formule, jours: jours || null, origine }];
  await ecrire(env, u);
  return { ok: true, compte: vueCompte(u) };
}
export function pageAdmin() {
  return `<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Comptes · Game Set Algo</title><style>body{font:15px system-ui,sans-serif;background:#0e0a24;color:#f4f1ff;margin:0;padding:16px}
.c{background:#1b1342;border-radius:12px;padding:12px;margin:10px 0}input,select,button{font:inherit;padding:10px;border-radius:9px;border:1px solid #443a7a;background:#0e0a24;color:#f4f1ff;margin:4px 0;width:100%;box-sizing:border-box}
button{background:#2ee6ff;color:#0e0a24;font-weight:700;border:0}.ok{color:#7dff9a}.non{color:#ff4fae}small{color:#a99fd6}</style></head><body>
<h2>Comptes abonnés</h2>
<div class="c"><b>📈 Inscriptions</b><br><small>848 : comptes créés, confirmés et payants, jour par jour, et d'où ils viennent (source du premier passage : google, x, youtube, pages = une page Google du site, direct… ; puis la première page vue). Les comptes d'avant le 10/12/2026 : « inconnue ».</small><div id="ins"><small>…</small></div></div>
<div class="c"><b>Annonce par e-mail</b><br><small>Concours de l’Open d’Australie, aux comptes confirmés non désinscrits. 1) « Envoyer le test » (français et anglais à ADMIN_EMAIL). 2) « Envoyer à tous » : 150 au plus par jour, une fois par compte.</small><div id="an"><small>…</small></div><button type="button" id="ant">Envoyer le test</button><button type="button" id="anl">Envoyer à tous</button><button type="button" id="anp" style="background:#443a7a;color:#f4f1ff">Pause</button><div id="anr"></div></div><div class="c"><b>Lettre du lundi</b><br><small>Aux comptes gratuits confirmés non désinscrits, le lundi dès 8 h : le bilan de la semaine, la curiosité, 3 matchs à suivre, Plus. 1) « Envoyer le test » (français et anglais à ADMIN_EMAIL). 2) « Activer » : chaque lundi, 120 au plus par jour.</small><div id="hb"><small>…</small></div><button type="button" id="hbt">Envoyer le test</button><button type="button" id="hba">Activer</button><button type="button" id="hbd" style="background:#443a7a;color:#f4f1ff">Désactiver</button><div id="hbr"></div></div><div class="c"><b>E-mail du matin</b><br><small>Aux comptes qui l’ont demandé (case cochée sur le site), chaque jour dès 8 h : les matchs offerts du jour avec le % de l’algo, les matchs de leurs joueurs, le bilan d’hier. 1) « Envoyer le test » (français et anglais à ADMIN_EMAIL, un matin où il y a des matchs offerts). 2) « Activer » : 120 au plus par jour.</small><div id="mt"><small>…</small></div><button type="button" id="mtt">Envoyer le test</button><button type="button" id="mta">Activer</button><button type="button" id="mtd" style="background:#443a7a;color:#f4f1ff">Désactiver</button><div id="mtr"></div></div><div class="c" id="ent"><b>Matchs absents du site</b><br><small>Matchs à venir de la liste des prix qui ne sont pas sur le site, avec la raison ; tournois écartés faute de sol connu (donne le sol : ses matchs reviennent au passage suivant des pronostics) ; matchs du site sans courbe de prix.</small><div id="ena"><small>…</small></div></div><div class="c" id="dcx"><b>Décalages du jour (privé)</b><br><small>Retirés du site le 14/12 : sur le rejeu 2015-2026 (3 898 décalages), « gagne plus souvent » annoncé 68,1 % → réel 68,8 %, « moins souvent » 50,7 % → 50,3 % : pas d’écart qui tienne. Toujours calculés et figés avant chaque match ; le suivi réel ci-dessous dit s’ils tiennent depuis. Rien n’est conclu sous 30.</small><div id="dcl"><small>…</small></div></div>
<!-- 1108 (21/12/2026, Lucas : « savoir ce qui fait vendre ») : entonnoir des ventes par source -->
${CARTE_ADMIN}
${CARTE_COMBINES}
<div class="c"><b>Demandes en attente</b><div id="dm"><small>…</small></div></div>
<div class="c"><b>Paiements par carte (Stripe)</b><div id="st"><small>…</small></div></div>
<!-- 1107 (21/12/2026, Lucas : « le renouvellement automatique des abonnements Plus ») -->
<div class="c" id="app1267"><b>📱 Comptes du même appareil</b><br><small>Comptes confirmés depuis le même appareil et la même connexion (empreinte signée de l'adresse IP et du navigateur, ni l'une ni l'autre n'est stockée). Un seul essai offert par appareil : les suivants n'ont pas eu de jours offerts. Même wifi et même navigateur exact peuvent aussi être une même famille. Adresses masquées.</small><div id="apl"><small>…</small></div></div>
<div class="c" id="rnv"><b>🔁 Renouvellements</b><br><small>Abonnements à prélèvement automatique (case « Renouveler automatiquement » cochée au paiement par carte) : actifs par formule, résiliés en fin de période, paiements en échec, prochains prélèvements. Adresses masquées.</small><div id="rnl"><small>…</small></div></div>
<!-- 1100 (20/12/2026, Lucas : « carte dans l'admin : ventes de l'étude, sans e-mails en clair ») -->
<div class="c" id="etk"><b>📊 Étude Kalshi (achat à l’unité)</b><br><small>Ventes de la page /etudes/kalshi (19,99 €, paiement unique ; offerte aux abonnés 3 mois et 1 an en cours). Adresses masquées.</small><div id="etv"><small>…</small></div><a href="/etudes/kalshi" target="_blank" style="color:#2ee6ff">Ouvrir la page</a></div>
<div class="c"><b>Messages des clients</b><div id="msg"><small>…</small></div></div>
<div class="c"><b>Entonnoir</b><div id="en"><small>…</small></div></div>
<div class="c"><b>Pourquoi pas Plus ? · comptes actifs</b><br><small>896 : la réponse des comptes dont l’accès Plus est terminé, et les comptes gratuits qui reviennent le plus (jours d’ouverture du site connecté, sur 30 jours). Suivi depuis le 12/12/2026.</small><div id="av"><small>…</small></div></div>
<div class="c"><b>Canal Telegram du site</b><br><small>Comptes, demandes, virements, visites (une fois par heure s'il y a du nouveau, et le bilan de la veille chaque matin). 1) Crée un canal privé et ajoute le bot comme administrateur. 2) Publie un message dans le canal. 3) « Chercher mes canaux », copie l'identifiant (-100…) dans le secret GitHub TELEGRAM_SITE_CHAT_ID, relance « Déployer le worker algo ». 4) « Envoyer un test ».</small><div style="margin-top:8px"><button id="tgc">Chercher mes canaux</button> <button id="tgt">Envoyer un test</button></div><p id="tgr"></p></div>
<!-- 1073 (18/12/2026, Lucas : « un bouton Brouillon X des résultats basket, NBA ou Europe, avec la date ») : POST /brouillon/basket (worker, administrateur seulement) → workflow basket_brouillon_resultats.yml → Telegram privé -->
<div class="c" id="bxr"><b>📝 Brouillon X des résultats basket</b><br><small>Résultats de la soirée choisie (score, vainqueur, % que l’algo lui donnait avant le match, ✅/❌), puis 3 ou 4 joueurs marquants avec leur ligne de stats et leur projection (dans ou hors de la fourchette). Le post sans lien, terminé par une question, puis la réponse avec le lien. Il arrive sur ton Telegram privé ; rien n’est publié. NBA : la nuit qui suit la soirée choisie (heure de Paris). Par défaut : hier.</small>
<select id="bxz"><option value="nba">NBA (la nuit)</option><option value="europe">Europe : EuroLeague et EuroCup (la soirée)</option></select><input id="bxd" type="date"><button type="button" id="bxb">📝 Brouillon X des résultats basket</button><p id="bxm"></p></div>
<!-- 1101 (20/12/2026, Lucas : « Je veux la possibilité d'avoir les posts X résultats du foot et d'avoir le taux de réussite ») : POST /brouillon/foot (worker, administrateur seulement) → workflow foot_brouillon_resultats.yml → Telegram privé -->
<div class="c" id="fxr"><b>📝 Brouillon X des résultats foot</b><br><small>Les matchs du jour choisi (heure de Paris) : score, ce que l’algo voyait le plus probable (1/N/2 et son %, figé avant le coup d’envoi), ✅/❌, puis le taux de réussite du jour et le cumul (un % seulement à partir de 30 matchs, sinon « n &lt; 30 »). Un fil de posts de 280 caractères au plus, sans lien, puis la réponse avec le lien. En tête, pour toi seul : la référence naïve « toujours l’équipe à domicile ». Il arrive sur ton Telegram privé ; rien n’est publié. Par défaut : hier.</small>
<select id="fxz"><option value="tout">Tout (championnats et coupes)</option><option value="F1">Ligue 1</option><option value="E0">Premier League</option><option value="D1">Bundesliga</option><option value="I1">Serie A</option><option value="SP1">Liga</option><option value="F2">Ligue 2</option><option value="E1">Championship</option><option value="coupes">Coupes d’Europe (les trois)</option><option value="CL">Ligue des champions</option><option value="EL">Ligue Europa</option><option value="ECL">Conference League</option></select><input id="fxd" type="date"><button type="button" id="fxb">📝 Brouillon X des résultats foot</button><p id="fxm"></p></div>
<!-- 1076 (18/12/2026, Lucas : « une rubrique, privée pour le moment ») : la rubrique 🎯 Radar joueurs, page privée du coffre servie par le worker (/lab/radar_joueurs.html, clé privée seulement) -->
<div class="c" id="rdj"><b>🎯 Radar joueurs</b><br><small>Les signaux joueurs du jour, NBA et Europe (EuroLeague, EuroCup) : projection de l’algo face au seuil (vraie ligne en NBA quand elle existe, sinon moyenne de la saison), 5 et 10 derniers matchs, saison, face à l’adversaire, profil de l’adversaire, domicile ou extérieur, absents. Figés avant le match, jugés après contre un témoin ; CLV des lignes en NBA. Rien n’est conclu avant 30 cas.</small><a href="/lab/radar_joueurs.html" style="display:block;text-align:center;background:#2ee6ff;color:#0e0a24;font-weight:700;border-radius:9px;padding:10px;margin-top:8px;text-decoration:none">Ouvrir 🎯 Radar joueurs</a></div>
<!-- 1102 (21/12/2026, Lucas : « Créer un radar foot […] mettre en avant notre algo ») : la partie privée du radar foot, page du coffre servie par le worker (/lab/radar_foot.html, clé privée seulement) -->
<div class="c" id="rdf"><b>🎯 Radar foot</b><br><small>Les cartes du radar public de l’algo foot, figées avant le coup d’envoi, face au prix de référence 1 N 2 relevé : écart avec la probabilité sans marge, CLV de chaque carte (prix de la carte contre dernier prix avant le coup d’envoi), bilan de réussite et table d’efficacité du jour. Alerte sur le Telegram privé à chaque nouvelle carte. Rien n’est conclu avant 30 cas.</small><a href="/lab/radar_foot.html" style="display:block;text-align:center;background:#2ee6ff;color:#0e0a24;font-weight:700;border-radius:9px;padding:10px;margin-top:8px;text-decoration:none">Ouvrir 🎯 Radar foot</a></div>
<div class="c"><b>Virement reçu</b><br><small>Donne l'accès, crée la facture numérotée et l'envoie au client.</small>
<input id="vc" type="text" placeholder="e-mail ou référence (GSA-…)"><select id="vf"><option value="semaine">Semaine</option><option value="mois" selected>Mois</option><option value="trimestre">Trimestre</option><option value="annee">Année</option></select>
<input id="vm" type="text" inputmode="decimal" placeholder="montant reçu (€), ex. 9,99"><input id="vd" type="date"><label style="display:block;margin:6px 0"><input id="vfo" type="checkbox" style="width:auto"> tarif fondateur</label><label style="display:block;margin:6px 0"><input id="vsr" type="checkbox" style="width:auto"> sans renonciation (le client n'a pas demandé l'accès immédiat : il garde 14 jours de rétractation, remboursement intégral)</label><label style="display:block;margin:6px 0"><input id="vtf" type="checkbox" style="width:auto"> test sans facture (seulement tant que le secret FACTURE_VENDEUR est absent : accès ouvert, aucune facture)</label>
<button id="vb">Valider le virement</button><p id="vr"></p></div>
<div class="c"><b>Ouverture fondateurs</b><br><small>E-mail personnel aux 100 premières places (n° de place, 9,99 €/mois, paiement par carte si la carte est ouverte, sinon référence et coordonnées bancaires, accès immédiat). Par lots de 25 ; un compte n'est prévenu qu'une fois.</small><div style="margin-top:8px"><button id="oa">Aperçu</button> <button id="oe">Envoyer un lot</button></div><p id="or"></p><div id="oh" style="background:#fff;border-radius:8px;overflow:hidden"></div></div>
<div class="c"><b>Factures</b><div id="lfa"><small>…</small></div></div><div class="c"><b>Donner un accès</b><input id="e" type="email" placeholder="e-mail du compte">
<select id="f"><option value="semaine">Semaine</option><option value="mois">Mois</option><option value="trimestre">Trimestre</option><option value="annee">Année</option><option value="offert">Offert (jours ci-dessous)</option><option value="illimite">Illimité</option><option value="admin">Admin (toi : sections internes)</option><option value="retirer">Retirer l'accès</option></select>
<input id="j" type="number" min="1" placeholder="jours (facultatif)"><button id="b">Valider</button><p id="r"></p></div>
<div class="c"><b>Créer des codes à usage unique</b><select id="cf"><option value="semaine">Semaine</option><option value="mois" selected>Mois</option><option value="trimestre">Trimestre</option><option value="annee">Année</option><option value="offert">Nombre de jours ci-dessous</option></select>
<input id="cj" type="number" min="1" placeholder="jours d'accès (facultatif)"><input id="cv" type="number" min="1" max="365" value="30" placeholder="code valable (jours)">
<input id="cn" type="number" min="1" max="50" value="1" placeholder="nombre de codes"><input id="cno" type="text" maxlength="80" placeholder="note (pour qui ?)">
<button id="cb">Créer</button><pre id="cr" style="white-space:pre-wrap;font-size:16px;user-select:all"></pre></div><div class="c"><b>Liste d'attente fondateurs</b><div id="lf"><small>…</small></div><button id="cf2" style="margin-top:8px">Copier les e-mails (ordre de réservation)</button></div>
<input id="q" type="search" placeholder="chercher : e-mail ou référence de virement (GSA-…)"><div id="lc"></div><div id="l"></div>
<script>
const $=id=>document.getElementById(id);
let TOUS=[],FOND=[],DESACT=0;
function rendre(){const q=$('q').value.trim().toLowerCase(),L=TOUS.filter(c=>!q||c.email.toLowerCase().includes(q)||String(c.reference).toLowerCase().includes(q));
$('l').innerHTML='<p><small>'+L.length+' compte(s)</small></p>'+L.map(c=>{const n=FOND.indexOf(c.email);return '<div class="c"><b>'+c.email.replace(/</g,'&lt;')+'</b><br><small>créé le '+String(c.cree).slice(0,10)+(c.verifie?'':' · e-mail non confirmé')+' · virement : '+c.reference+(c.acces_immediat?' · accès immédiat demandé le '+String(c.acces_immediat).slice(0,10):' · accès immédiat non demandé')+(c.vu_jour?' · vu le '+c.vu_jour+' · actif '+c.actifs_30j+' j sur 30 · '+c.jours_total+' j en tout':'')+'</small>'+(c.avis_plus?'<br><small>avis : <span class="ok">'+(AV[c.avis_plus.choix]||c.avis_plus.choix)+'</span>'+(c.avis_plus.texte?' · « '+c.avis_plus.texte.replace(/</g,'&lt;')+' »':'')+'</small>':'')+'<br>'+(c.demande?'<span class="ok">Demande : '+c.demande.formule+' · '+String(c.demande.montant.toFixed(2)).replace('.',',')+' €'+(c.demande.fondateur?' (fondateur)':'')+' · le '+String(c.demande.le).slice(0,10)+'</span> <button data-pre="'+c.reference+'|'+c.demande.formule+'|'+c.demande.montant+'|'+(c.demande.fondateur?1:0)+'">Préremplir le virement</button><br>':'')+(c.abonne?'<span class="ok">Plus · '+(c.formule||'')+(c.jusqu_au?' jusqu’au '+c.jusqu_au.slice(0,10):'')+'</span>':'<span class="non">gratuit</span>')+(c.renouvellement?' · <span class="'+(c.renouvellement.statut==='echec'?'non':'ok')+'">🔁 '+({actif:'renouvellement actif',resiliation_programmee:'résilié (fin de période)',echec:'paiement en échec',annule:'abonnement arrêté',incomplet:'incomplet'}[c.renouvellement.statut]||c.renouvellement.statut)+(c.renouvellement.prochaine?' · prochain prélèvement le '+String(c.renouvellement.prochaine).slice(0,10):'')+(c.renouvellement.effet?' · fin le '+String(c.renouvellement.effet).slice(0,10):'')+'</span>':'')+(c.fondateur_place?' · <span class="ok">fondateur n° '+c.fondateur_place+'</span>':(n>=0?' · <span class="ok">fondateur (place à attribuer)</span>':''))+(c.verifie?'':'<br><button data-rv="'+c.email.replace(/"/g,'&quot;')+'">Renvoyer l’e-mail de confirmation</button>'+(c.relance_verif?' <small>dernière relance le '+String(c.relance_verif).slice(0,10)+'</small>':''))+(!c.verifie&&!c.abonne&&Date.now()-Date.parse(c.cree)>=7*864e5?'<br><button data-sup="'+c.email.replace(/"/g,'&quot;')+'" style="background:#f06292">Supprimer (non confirmé depuis '+Math.floor((Date.now()-Date.parse(c.cree))/864e5)+' j)</button>':'')+'</div>'}).join('');}
// 702 : supprimer un compte jamais confirmé depuis 7 jours ou plus (deux appuis : le second confirme)
document.addEventListener('click',ev=>{const b=ev.target.closest('[data-sup]');if(!b)return;if(!b.dataset.ok){b.dataset.ok='1';b.textContent='Confirmer la suppression de '+b.dataset.sup;return;}b.disabled=true;fetch('/compte/admin/api/supprimer_non_confirme',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:b.dataset.sup})}).then(r=>r.json()).then(o=>{if(o.ok){b.closest('.c').remove();}else{b.textContent='Refusé : '+(o.erreur||'?');b.disabled=false;delete b.dataset.ok;}});});
// 624 : renvoyer l'e-mail de confirmation à un compte non confirmé
document.addEventListener('click',ev=>{const b=ev.target.closest('[data-rv]');if(!b)return;b.disabled=true;fetch('/compte/admin/api/relance_verif',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:b.dataset.rv})}).then(r=>r.json()).then(o=>{b.textContent=o.ok?'E-mail renvoyé ✓':'Refusé : '+(o.erreur||'envoi impossible');if(!o.ok)b.disabled=false;});});
// 896 : réponses à « qu'est-ce qui t'a manqué ? » et comptes gratuits les plus actifs
const AV={prix:'le prix',valeur:"pas vu ce que Plus apporte",contenu:'il manque des matchs / tournois / sports',curieux:'regarde par curiosité',autre:'autre',passe:'ne plus demander'};
function avis(T){var el=document.getElementById('av');if(!el)return;var e=function(x){return String(x||'').replace(/</g,'&lt;');};
var R=T.filter(function(c){return c.avis_plus;}),m={};R.forEach(function(c){m[c.avis_plus.choix]=(m[c.avis_plus.choix]||0)+1;});
var h='<p>'+R.length+' réponse(s)'+(R.length?' : '+Object.keys(m).sort(function(a,b){return m[b]-m[a];}).map(function(k){return (AV[k]||k)+' '+m[k];}).join(' · '):'')+'</p>';
var M=R.filter(function(c){return c.avis_plus.texte;});if(M.length)h+='<ul>'+M.map(function(c){return '<li><small>'+e(c.avis_plus.le).slice(0,10)+' · '+e(c.email)+' : « '+e(c.avis_plus.texte)+' »</small></li>';}).join('')+'</ul>';
var A=T.filter(function(c){return c.verifie&&!c.abonne&&!c.admin&&c.actifs_30j>0;}).sort(function(a,b){return b.actifs_30j-a.actifs_30j||String(b.vu_jour).localeCompare(String(a.vu_jour));}).slice(0,15);
h+='<p style="margin:10px 0 2px"><b>Comptes gratuits les plus actifs (30 jours)</b></p>'+(A.length?'<table style="width:100%;border-collapse:collapse"><tr><th style="text-align:left">Compte</th><th>Jours</th><th>Vu le</th><th>Favoris</th></tr>'+A.map(function(c){return '<tr><td><small>'+e(c.email)+'</small></td><td style="text-align:center">'+c.actifs_30j+'</td><td style="text-align:center"><small>'+e(c.vu_jour).slice(5)+'</small></td><td style="text-align:center">'+(c.favoris?((c.favoris.joueurs||[]).length+(c.favoris.matchs||[]).length):0)+'</td></tr>';}).join('')+'</table>':'<small>Pas encore de visite notée.</small>');
el.innerHTML=h;}
function inscriptions(T){var el=document.getElementById('ins');if(!el)return;var J=function(x){return String(x||'').slice(0,10);},auj=new Date(),jours=[];
for(var i=0;i<14;i++){var d=new Date(auj.getTime()-i*864e5);jours.push(d.toISOString().slice(0,10));}
var paye=function(c){return !!c.paye_reel&&!c.admin;},n=T.filter(function(c){return !c.admin;}),conf=n.filter(function(c){return c.verifie;}),pay=n.filter(paye);
var pc=function(a,b){return b?Math.round(100*a/b)+' %':'—';};
var h='<p>'+n.length+' comptes · '+conf.length+' confirmés ('+pc(conf.length,n.length)+') · '+pay.length+' payants ('+pc(pay.length,conf.length)+' des confirmés)'+(DESACT?' · '+DESACT+' désactivés (adresse jetable), retirés de la liste':'')+'</p>';
h+='<table style="width:100%;border-collapse:collapse"><tr><th style="text-align:left">Jour</th><th>Créés</th><th>Confirmés</th><th>Payants</th></tr>';
jours.forEach(function(j){var c=n.filter(function(x){return J(x.cree)===j;});h+='<tr><td>'+j.slice(8,10)+'/'+j.slice(5,7)+'</td><td style="text-align:center">'+c.length+'</td><td style="text-align:center">'+c.filter(function(x){return x.verifie;}).length+'</td><td style="text-align:center">'+c.filter(paye).length+'</td></tr>';});
h+='</table>';var par=function(f){var m={};n.forEach(function(c){var k=f(c);m[k]=m[k]||[0,0,0];m[k][0]++;if(c.verifie)m[k][1]++;if(paye(c))m[k][2]++;});return Object.keys(m).sort(function(a,b){return m[b][0]-m[a][0];}).map(function(k){return [k,m[k]];});};
var tab=function(titre,L){return '<p style="margin:10px 0 2px"><b>'+titre+'</b></p><table style="width:100%;border-collapse:collapse"><tr><th style="text-align:left"></th><th>Comptes</th><th>Confirmés</th><th>Payants</th></tr>'+L.map(function(x){return '<tr><td>'+x[0].replace(/[<>&]/g,'')+'</td><td style="text-align:center">'+x[1][0]+'</td><td style="text-align:center">'+x[1][1]+'</td><td style="text-align:center">'+x[1][2]+'</td></tr>';}).join('')+'</table>';};
h+=tab('Par source',par(function(c){return c.origine?c.origine.split(':')[0]:'inconnue';}));
h+=tab('Par première page',par(function(c){return c.origine?c.origine.split(':')[1]:'inconnue';}));
el.innerHTML=h;}
function charger(){fetch('/compte/admin/api/liste',{cache:'no-store'}).then(r=>r.json()).then(o=>{TOUS=o.comptes;DESACT=o.desactives||0;try{inscriptions(TOUS);}catch(e){}try{avis(TOUS);}catch(e){}FOND=TOUS.filter(c=>c.fondateur&&c.verifie).sort((a,b)=>String(a.fondateur).localeCompare(String(b.fondateur))).map(c=>c.email);
const DEM=TOUS.filter(c=>c.demande).length;attente();$('lf').innerHTML='<small>'+DEM+' demande(s) d’abonnement en attente · '+FOND.length+' réservation(s)'+(FOND.length>100?' — '+(FOND.length-100)+' au-delà des 100 places':'')+'</small>';rendre();});}
// 532 : demandes d'abonnement en attente de virement, la plus ancienne d'abord
function attente(){const e=s=>String(s||'').replace(/</g,'&lt;'),D=TOUS.filter(c=>c.demande).sort((a,b)=>String(a.demande.le).localeCompare(String(b.demande.le)));
$('dm').innerHTML=D.length?D.map(c=>{const j=Math.max(0,Math.floor((Date.now()-Date.parse(c.demande.le))/864e5));return '<div class="c" style="background:#0e0a24"><b>'+e(c.email)+'</b><br><small>le '+String(c.demande.le).slice(0,10)+' · '+(j?'depuis '+j+' jour'+(j>1?'s':''):'aujourd’hui')+'</small><br><span class="ok">'+e(c.demande.formule)+' · '+String(Number(c.demande.montant).toFixed(2)).replace('.',',')+' €'+(c.demande.fondateur?' (fondateur)':'')+'</span><br>'+(c.demande.relance?'<small>relancé le '+String(c.demande.relance).slice(0,10)+' · <span class="non">annulation automatique le '+String(c.demande.annulation).slice(0,10)+' sans virement</span></small><br>':'')+'<small>réf. '+e(c.reference)+' · '+(c.acces_immediat?'<span class="ok">accès immédiat demandé</span>':'<span class="non">accès immédiat non demandé</span>')+'</small><br><button data-pre="'+e(c.reference)+'|'+e(c.demande.formule)+'|'+c.demande.montant+'|'+(c.demande.fondateur?1:0)+'">Préremplir le virement</button> <button data-dx="'+e(c.email)+'" style="background:#3a1430;color:#ffb3c8">Annuler la demande</button></div>';}).join(''):'<small>Aucune demande en attente.</small>';}
// 622 : annuler une demande à la main (test, doublon, abandon) — deux touchers, sans e-mail au client
document.addEventListener('click',ev=>{const b=ev.target.closest('[data-dx]');if(!b)return;if(!b.dataset.ok){b.dataset.ok='1';b.textContent='Confirmer l’annulation';setTimeout(()=>{if(b.isConnected){delete b.dataset.ok;b.textContent='Annuler la demande';}},5000);return;}
b.disabled=true;fetch('/compte/admin/api/demande_annuler',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:b.dataset.dx})}).then(r=>r.json()).then(o=>{if(o.ok)charger();else{b.disabled=false;b.textContent='Refusé : '+o.erreur;}});});
$('q').oninput=rendre;
document.addEventListener('click',ev=>{const b=ev.target.closest('[data-pre]');if(!b)return;const x=b.dataset.pre.split('|');$('vc').value=x[0];$('vf').value=x[1];$('vm').value=String(x[2]).replace('.',',');$('vfo').checked=x[3]==='1';$('vc').scrollIntoView({behavior:'smooth',block:'center'});});$('cf2').onclick=()=>{const t=FOND.join('\\n');(navigator.clipboard?navigator.clipboard.writeText(t):Promise.reject()).then(()=>{$('cf2').textContent='Copié ('+FOND.length+')';},()=>{$('lf').insertAdjacentHTML('beforeend','<pre style="white-space:pre-wrap;user-select:all">'+t.replace(/</g,'&lt;')+'</pre>');});};
$('b').onclick=()=>fetch('/compte/admin/api/acces',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({email:$('e').value,formule:$('f').value,jours:$('j').value||null})}).then(r=>r.json()).then(o=>{$('r').textContent=o.ok?'Fait.':'Refusé : '+o.erreur;charger();});
function codes(){fetch('/compte/admin/api/codes',{cache:'no-store'}).then(r=>r.json()).then(o=>{const e=s=>String(s||'').replace(/</g,'&lt;');$('lc').innerHTML='<p><small>Codes ('+o.codes.length+')</small></p>'+o.codes.map(c=>'<div class="c">…'+e(c.indice)+' · '+e(c.formule)+' '+c.jours+' j'+(c.note?' · '+e(c.note):'')+'<br><small>'+(c.utilise_par?'<span class="ok">utilisé par '+e(c.utilise_par)+' le '+String(c.utilise_le).slice(0,10)+'</span>':(Date.parse(c.expire)<Date.now()?'<span class="non">expiré</span>':'libre jusqu’au '+String(c.expire).slice(0,10)))+'</small></div>').join('')});}
$('cb').onclick=()=>fetch('/compte/admin/api/codes',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({formule:$('cf').value,jours:$('cj').value||null,validite:$('cv').value||30,nombre:$('cn').value||1,note:$('cno').value})}).then(r=>r.json()).then(o=>{$('cr').textContent=o.ok?o.codes.join('\\n')+'\\n('+o.jours+' jours d’accès, code valable '+o.valide_jours+' jours, une seule utilisation)':'Refusé : '+o.erreur;codes();});
function sources(F){if(!F[1].sources)return'';const N={moteurs:'Google et moteurs',x:'X',youtube:'YouTube',instagram:'Instagram',tiktok:'TikTok',facebook:'Facebook',partages:'Liens partagés',appli:'Appli installée',direct:'Direct ou inconnu',autres:'Autres sites'},e=s=>String(s).replace(/[<&]/g,c=>c==='<'?'&lt;':'&amp;');const tot=k=>Object.keys(N).reduce((a,f)=>a+(F[k].sources[f]||0),0);const c=(k,f)=>{const n=F[k].sources[f]||0,t=tot(k);return n+(t?' <small>('+Math.round(100*n/t)+' %)</small>':'');};const L=Object.keys(N).filter(f=>F[30].sources[f]);if(!L.length)return'';const det=F[30].sources.autres_detail||[];
return'<p style="margin:12px 0 4px"><b>D’où viennent les humains</b></p><table style="width:100%;font-size:14px"><tr><td></td><td>24 h</td><td>7 j</td><td>30 j</td></tr>'+L.map(f=>'<tr><td>'+N[f]+'</td><td>'+c(1,f)+'</td><td>'+c(7,f)+'</td><td>'+c(30,f)+'</td></tr>').join('')+'</table>'+(det.length?'<small>Autres sites (30 j) : '+det.map(x=>e(x[0])+' '+x[1]).join(', ')+'.</small><br>':'')+(F[1].reseaux&&F[1].reseaux.length?'<small>Réseaux des humains (24 h) : '+F[1].reseaux.map(x=>e(x[0])+' '+x[1]).join(', ')+'.</small><br>':'')+((F[1].hebergeurs||F[7].hebergeurs)?'<small>Écartés car venant d’un hébergeur (robots) : '+(F[1].hebergeurs||0)+' en 24 h, '+(F[7].hebergeurs||0)+' en 7 j.</small><br>':'')+'<small>Première provenance de chaque visiteur humain du jour. Les applis (Instagram, TikTok, YouTube) cachent souvent la provenance : leurs visiteurs tombent alors dans « Direct ». Lien marqué : gamesetalgo.com/?source=youtube (ou instagram, tiktok, x).</small><br>';}
function entonnoir(){fetch('/compte/admin/api/entonnoir',{cache:'no-store'}).then(r=>r.json()).then(o=>{const F=o.fenetres,T=o.total,ligne=(t,k)=>'<tr><td>'+t+'</td><td>'+F[1][k]+'</td><td>'+F[7][k]+'</td><td>'+F[30][k]+'</td></tr>';
$('en').innerHTML='<table style="width:100%;font-size:14px"><tr><td></td><td>24 h</td><td>7 j</td><td>30 j</td></tr>'+ligne('Visiteurs humains','humains')+ligne('Visiteurs (robots compris)','visiteurs')+ligne('Partages','partages')+ligne('Comptes créés','comptes')+ligne('Confirmés','confirmes')+ligne('Fondateurs','fondateurs')+'</table>'+sources(F)+'<small>Aujourd’hui en tout : '+T.comptes+' comptes, '+T.confirmes+' confirmés, '+T.fondateurs+' fondateurs, '+T.plus_payes+' Plus payés ('+T.plus_tous+' Plus en tout). Visiteurs : sans cookie, compte approché. Humains : un toucher, un clic, une touche ou la molette (depuis le 07/12 ; du 28/11 au 06/12, défilement ou 20 s visibles comptaient aussi ; avant, robots compris).</small>'+tapi(o.tennisapi||[]);});}
function tapi(J){if(!J.length)return '<p><b>TennisApi</b> <small>(reçu par le site, par jour)</small><br><small>Pas encore de mesure : elle commence au prochain direct.</small></p>';const mo=x=>(x/1048576).toLocaleString('fr-FR',{maximumFractionDigits:1})+' Mo',m30=J.reduce((a,j)=>a+j.direct_octets+j.fiches_octets,0);
return '<p style="margin:12px 0 4px"><b>TennisApi</b> <small>(reçu par le site, par jour, collecte non comptée)</small></p><table style="width:100%;font-size:13px"><tr><td>Jour</td><td>Direct</td><td>Fiches</td><td>Total</td></tr>'+J.slice(-10).reverse().map(j=>'<tr><td>'+j.jour.slice(5)+'</td><td>'+j.direct_req+' · '+mo(j.direct_octets)+'</td><td>'+j.fiches_req+' · '+mo(j.fiches_octets)+'</td><td>'+mo(j.direct_octets+j.fiches_octets)+'</td></tr>').join('')+'</table><small>'+J.length+' jour(s) mesuré(s) : '+mo(m30)+' en tout. Forfait : 10 240 Mo/mois inclus. Taille décompressée : un plafond.</small>';}
// 542 : messages des clients (« Un problème ? Écris-nous »), les plus récents d'abord ; répondre par e-mail
function messages(){fetch('/compte/admin/api/messages',{cache:'no-store'}).then(r=>r.json()).then(o=>{const e=s=>String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;'),M=o.messages||[],att=M.filter(m=>!m.traite).length;
$('msg').innerHTML=M.length?'<small>'+att+' à traiter</small>'+M.map(m=>'<div class="c" style="background:#0e0a24'+(m.traite?';opacity:.55':'')+'"><b>'+e(m.email)+'</b> <small>· '+String(m.le).slice(0,16).replace('T',' ')+' UTC · '+e(m.sujet)+' · réf. '+e(m.reference)+(m.demande?' · demande '+e(m.demande.formule)+' '+String(Number(m.demande.montant).toFixed(2)).replace('.',',')+' €':'')+(m.abonne?' · Plus':'')+'</small><p style="white-space:pre-wrap;margin:6px 0">'+e(m.texte)+'</p><a style="color:#2ee6ff" href="mailto:'+e(m.email)+'?subject='+encodeURIComponent('Game Set Algo · ta demande ('+m.reference+')')+'">Répondre par e-mail</a> · <button data-mt="'+e(m.cle)+'" data-v="'+(m.traite?0:1)+'">'+(m.traite?'Remettre à traiter':'Marquer traité')+'</button> <button data-ms="'+e(m.cle)+'" style="background:#3a1430;color:#ffb3c8">Supprimer</button></div>').join(''):'<small>Aucun message.</small>';});}
// 602 : supprimer un message (deux appuis : « Supprimer » puis « Confirmer la suppression »)
document.addEventListener('click',ev=>{const b=ev.target.closest('[data-ms]');if(!b)return;if(!b.dataset.ok){b.dataset.ok='1';b.textContent='Confirmer la suppression';setTimeout(()=>{if(b.isConnected){delete b.dataset.ok;b.textContent='Supprimer';}},5000);return;}
b.disabled=true;fetch('/compte/admin/api/messages',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cle:b.dataset.ms,supprimer:true})}).then(()=>messages());});
document.addEventListener('click',ev=>{const b=ev.target.closest('[data-mt]');if(!b)return;fetch('/compte/admin/api/messages',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cle:b.dataset.mt,traite:b.dataset.v==='1'})}).then(()=>messages());});
// 555 : l'état de Stripe et les paiements par carte reçus
function stripe(){fetch('/compte/admin/api/stripe',{cache:'no-store'}).then(r=>r.json()).then(o=>{const e=s=>String(s||'').replace(/&/g,'&amp;').replace(/</g,'&lt;'),eu=x=>x==null?'—':Number(x).toFixed(2).replace('.',',')+' €';
const ET={ferme:'<span class="non">fermé</span> : secrets STRIPE_SECRET_KEY et STRIPE_WEBHOOK_SECRET absents (virement seul)',incomplet:'<span class="non">incomplet</span> : il manque un des deux secrets (ou une clé mal copiée) — pas de bouton carte',test:'<span class="ok">mode test</span> : bouton carte visible, aucune carte réelle débitée',reel:'<span class="ok">réel</span> : paiements par carte ouverts'};
$('st').innerHTML='<p style="margin:6px 0"><small>État : </small>'+(ET[o.etat]||e(o.etat))+'</p><p style="margin:6px 0"><small>30 derniers jours (réels) : '+o.mois.n+' paiement(s), '+eu(o.mois.montant)+' · '+o.total+' en tout (tests compris)</small></p>'
+(o.paiements.length?o.paiements.map(x=>'<div style="margin:6px 0">'+(x.ok?'<span class="ok">✓</span>':'<span class="non">✗</span>')+' '+String(x.le).slice(0,16).replace('T',' ')+' · '+e(x.email||'compte inconnu')+' · '+eu(x.montant)+(x.formule?' · '+e(x.formule):'')+(x.numero?' · <a style="color:#2ee6ff" target="_blank" href="/compte/admin/facture?n='+e(x.numero)+'">'+e(x.numero)+'</a>':x.ok?' · sans facture':'')+(x.test?' · <small>test</small>':'')+(x.erreur?' · <span class="non">'+e(x.erreur)+' : à régler à la main</span>':'')+'</div>').join(''):'<small>Aucun paiement par carte.</small>');}).catch(()=>{$('st').innerHTML='<small>Lecture impossible.</small>';});}
function annonce(){fetch('/compte/admin/api/annonce',{cache:'no-store'}).then(r=>r.json()).then(o=>{if(!o.ok){$('an').innerHTML='<small>'+String(o.erreur||'').replace(/</g,'&lt;')+'</small>';return;}const t=o.etat||{},d=s=>s?String(s).slice(0,16).replace('T',' '):'—';$('an').innerHTML='<small>'+o.comptes+' comptes confirmés · '+o.recus+' reçue'+(o.recus>1?'s':'')+' · '+o.desinscrits+' désinscrit'+(o.desinscrits>1?'s':'')+' · '+o.a_envoyer+' à envoyer<br>Test : '+d(t.test_le)+' · lancée : '+d(t.lance_le)+(t.pause_le?' · en pause':'')+' · terminée : '+d(t.fini_le)+'</small>';});}
function anAct(a){$('anr').textContent='…';fetch('/compte/admin/api/annonce',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:a})}).then(r=>r.json()).then(o=>{$('anr').textContent=o.ok?(a==='test'?'✅ Test envoyé : regarde ta boîte.':a==='lancer'?'✅ Lancée : envoi à chaque heure.':'⏸ En pause.'):'Refusé : '+o.erreur;annonce();});}
$('ant').onclick=()=>anAct('test');$('anl').onclick=()=>{if(confirm('Envoyer l’annonce à tous les comptes ?'))anAct('lancer');};$('anp').onclick=()=>anAct('pause');annonce();
function hebdo(){fetch('/compte/admin/api/hebdo',{cache:'no-store'}).then(r=>r.json()).then(o=>{if(!o.ok){$('hb').innerHTML='<small>'+String(o.erreur||'').replace(/</g,'&lt;')+'</small>';return;}const d=s=>s?String(s).slice(0,16).replace('T',' '):'—',w=o.cette_semaine||{};$('hb').innerHTML='<small>'+(o.actif?'✅ Activée':'⏸ Désactivée')+' · '+o.gratuits+' comptes gratuits · test : '+d(o.test_le)+'<br>'+o.semaine+' : '+(w.fini_le?'envoyée ('+w.envoyes+')':w.rien?'rien à envoyer':(w.envoyes||0)+' envoyée'+((w.envoyes||0)>1?'s':''))+'</small>';});}
function hbAct(a){$('hbr').textContent='…';fetch('/compte/admin/api/hebdo',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:a})}).then(r=>r.json()).then(o=>{$('hbr').textContent=o.ok?(a==='test'?'✅ Test envoyé : regarde ta boîte.':a==='activer'?'✅ Activée : chaque lundi dès 8 h.':'⏸ Désactivée.'):'Refusé : '+o.erreur;hebdo();});}
function matin(){fetch('/compte/admin/api/matin',{cache:'no-store'}).then(r=>r.json()).then(o=>{if(!o.ok){$('mt').innerHTML='<small>'+String(o.erreur||'').replace(/</g,'&lt;')+'</small>';return;}const d=s=>s?String(s).slice(0,16).replace('T',' '):'—',j=o.aujourdhui||{};$('mt').innerHTML='<small>'+(o.actif?'✅ Activé':'⏸ Désactivé')+' · '+o.inscrits+' compte'+(o.inscrits>1?'s':'')+' inscrit'+(o.inscrits>1?'s':'')+' · test : '+d(o.test_le)+'<br>'+o.jour+' : '+(j.fini_le?'envoyé ('+j.envoyes+')':j.rien?'aucun match offert':(j.envoyes||0)+' envoyé'+((j.envoyes||0)>1?'s':''))+'</small>';});}
function mtAct(a){$('mtr').textContent='…';fetch('/compte/admin/api/matin',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:a})}).then(r=>r.json()).then(o=>{$('mtr').textContent=o.ok?(a==='test'?'✅ Test envoyé : regarde ta boîte.':a==='activer'?'✅ Activé : chaque matin dès 8 h.':'⏸ Désactivé.'):'Refusé : '+o.erreur;matin();});}
const RAIS={surface_inconnue:'sol du tournoi inconnu',identite_ambigue:'joueur pas reconnu',doublon_meme_match:'doublon',adversaire_a_venir:'adversaire pas encore connu',hors_algo:'hors algo (Next Gen…)',non_retenu:'plafond de matchs ou nom écrit autrement'};function entrees(){fetch('/compte/admin/api/entrees',{cache:'no-store'}).then(r=>r.json()).then(o=>{const e=s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;'),E=o.entrees,S=o.surfaces||{},h=s=>String(s||'').slice(5,16).replace('T',' ');if(!o.ok){$('ena').innerHTML='<small>'+e(o.erreur)+'</small>';return;}const sols=Object.keys(S).length?'<p><small>Sols donnés : '+Object.keys(S).map(k=>e(k)+' = '+e(S[k])+' <button type="button" data-sol="" data-sc="'+e(k)+'" style="padding:2px 6px">retirer</button>').join(' · ')+'</small></p>':'';if(!E){$('ena').innerHTML='<small>Pas encore de relevé : il arrive au prochain passage des pronostics.</small>'+sols;return;}const C=E.courbes||{},R=E.par_raison||{};let t='<small>Relevé '+h(E.genere_le)+' UTC · '+E.sur_site+' sur le site · '+E.absents_total+' absent'+(E.absents_total>1?'s':'')+(Object.keys(R).length?' ('+Object.keys(R).map(k=>e(RAIS[k]||k)+' '+R[k]).join(', ')+')':'')+'<br>Courbes de prix : '+(C.present?C.matchs+' matchs · '+C.site_sans_courbe+' du site sans courbe · '+C.courbes_sans_site+' courbes sans match du site':'fichier absent')+'</small>';t+=(E.surfaces_inconnues||[]).map(s=>'<div class="c"><b>'+e(s.tournoi)+'</b> · '+s.matchs+' match'+(s.matchs>1?'s':'')+(s.sol_annonce?' · annoncé « '+e(s.sol_annonce)+' »':'')+(S[s.cle]?' · <span class="ok">donné : '+e(S[s.cle])+'</span>':'')+'<br>'+['Hard','Clay','Grass'].map(x=>'<button type="button" data-sol="'+x+'" data-sc="'+e(s.cle)+'" style="padding:2px 8px;margin:2px">'+({Hard:'Dur',Clay:'Terre',Grass:'Gazon'})[x]+'</button>').join('')+'</div>').join('');const lig=(L,f)=>(L||[]).map(f).join('');t+='<details><summary><small>Absents ('+(E.absents||[]).length+')</small></summary><small>'+lig(E.absents,m=>'<div>'+h(m.debut)+' · '+e(m.home)+' – '+e(m.away)+' · '+e(m.tournoi)+' · <i>'+e(RAIS[m.raison]||m.raison)+'</i></div>')+'</small></details>';t+='<details><summary><small>Sur le site sans courbe ('+(E.site_sans_courbe||[]).length+')</small></summary><small>'+lig(E.site_sans_courbe,m=>'<div>'+h(m.debut)+' · '+e(m.home)+' – '+e(m.away)+' · '+e(m.tournoi)+'</div>')+'</small></details>';t+='<details><summary><small>Courbes sans match du site ('+(E.courbes_sans_site||[]).length+')</small></summary><small>'+lig(E.courbes_sans_site,m=>'<div>'+h(m.debut)+' · '+e(m.noms)+'</div>')+'</small></details>';$('ena').innerHTML=t+sols;});}document.addEventListener('click',ev=>{const b=ev.target.closest('[data-sc]');if(!b)return;b.disabled=true;fetch('/compte/admin/api/entrees',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({cle:b.dataset.sc,sol:b.dataset.sol})}).then(r=>r.json()).then(o=>{if(o.ok)entrees();else{b.disabled=false;b.textContent='Refusé : '+o.erreur;}});});entrees();
const DCT={tr:'à ce niveau de prix',sf:'sur cette surface',gc:'en Grand Chelem',v20:'gagne 2-0',p02:'perd 0-2',trois:'va en 3 sets',jeux:'jeux',hand:'écart de jeux',set1:'1er set'};function decal(){fetch('/compte/admin/api/decalages',{cache:'no-store'}).then(r=>r.json()).then(o=>{const e=s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;'),h=s=>String(s||'').slice(5,16).replace('T',' '),n1=x=>String(x).replace('.',',');if(!o.ok){$('dcl').innerHTML='<small>'+e(o.erreur)+'</small>';return;}const J=o.jour;if(!J){$('dcl').innerHTML='<small>Pas encore de fichier du jour.</small>';return;}const B=J.bilan||{},lg=(t,x)=>x&&x.n?'<div>'+t+' : '+x.v+'/'+x.n+' · annoncé '+n1(x.ann)+' % → réel '+n1(x.reel)+' % ('+(x.reel-x.ann>=0?'+':'')+n1((x.reel-x.ann).toFixed(1))+' pts)'+(x.peu?' · <i>peu de cas</i>':'')+'</div>':'<div>'+t+' : aucun jugé</div>';let t='<small>Mis à jour '+h(J.maj)+' UTC · '+(J.liste||[]).length+' décalage'+((J.liste||[]).length>1?'s':'')+' aujourd’hui<br><b>Suivi réel depuis '+e(B.depuis||'—')+'</b> ('+(B.n||0)+' jugés)'+lg('Gagne plus souvent',B.plus)+lg('Gagne moins souvent',B.moins)+'</small>';t+='<details><summary><small>Liste du jour</small></summary><small>'+(J.liste||[]).map(x=>'<div>'+(x.sens==='+'?'▲':'▼')+' '+h(x.debut)+' · <b>'+e(x.joueur)+'</b> – '+e(x.adv)+' · '+e(x.tournoi)+'<br>&nbsp;&nbsp;'+e(DCT[x.type]||x.type)+(x.q?' ('+e(x.q)+')':'')+' · '+x.v+'/'+x.n+' · annoncé '+n1(x.ann)+' % → réel '+n1(x.reel)+' % · z '+n1(x.z)+'</div>').join('')+'</small></details>';$('dcl').innerHTML=t;});}decal();
$('mtt').onclick=()=>mtAct('test');$('mta').onclick=()=>{if(confirm("Activer l'e-mail du matin pour les comptes inscrits ?"))mtAct('activer');};$('mtd').onclick=()=>mtAct('desactiver');matin();
$('hbt').onclick=()=>hbAct('test');$('hba').onclick=()=>{if(confirm('Activer la lettre du lundi pour tous les comptes gratuits ?'))hbAct('activer');};$('hbd').onclick=()=>hbAct('desactiver');hebdo();
function factures(){fetch('/compte/admin/api/factures',{cache:'no-store'}).then(r=>r.json()).then(o=>{const e=s=>String(s||'').replace(/</g,'&lt;');$('lfa').innerHTML=(o.vendeur?'':'<p class="non"><small>Secret FACTURE_VENDEUR absent : aucune facture possible.</small></p>')+(o.factures.length?o.factures.map(f=>'<div><a style="color:#2ee6ff" target="_blank" href="/compte/admin/facture?n='+e(f.numero)+'">'+e(f.numero)+'</a> · '+e(f.email)+' · '+String(f.total.toFixed(2)).replace('.',',')+' € · '+String(f.emise_le).slice(0,10)+'</div>').join(''):'<small>Aucune facture.</small>');});}
$('vd').value=new Date().toISOString().slice(0,10);
// 474 : validation en deux temps (récapitulatif puis « Confirmer »), résultat bien visible, doublon signalé
let vbArme=null;const vrBox=(ok,t)=>{const e=$('vr');e.textContent=t;e.style.cssText='margin:10px 0 0;padding:10px 12px;border-radius:10px;font-weight:bold;'+(ok?'background:#D4FF3A;color:#141225':'background:#FF6B86;color:#fff');e.scrollIntoView({block:'center'});};
const vbEnvoi=(doublon)=>{$('vb').disabled=true;$('vb').textContent='Envoi…';fetch('/compte/admin/api/virement',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({compte:$('vc').value,formule:$('vf').value,montant:$('vm').value,date:$('vd').value,fondateur:$('vfo').checked,sans_renonciation:$('vsr').checked,test_sans_facture:$('vtf').checked,confirmer_doublon:!!doublon})}).then(r=>r.json()).then(o=>{$('vb').disabled=false;$('vb').textContent='Valider le virement';$('vb').style.background='';vbArme=null;
if(o.ok){vrBox(true,'✅ Virement validé : '+(o.sans_facture?'SANS facture (test)':'facture '+o.numero)+' · accès jusqu’au '+String(o.jusqu_au).slice(0,10).split('-').reverse().join('/')+(o.mail?' · e-mail envoyé.':' · e-mail NON envoyé.')+(o.renonciation?'':' Sans renonciation : 14 jours de rétractation.'));}
else if(o.erreur==='doublon'){vrBox(false,'⚠️ Un virement a déjà été validé pour ce compte à '+String(o.le||'').slice(11,16)+' UTC. Rien n’a été fait.');const b=document.createElement('button');b.textContent='Valider quand même (2e mois)';b.style.marginTop='8px';b.onclick=()=>vbEnvoi(true);$('vr').appendChild(document.createElement('br'));$('vr').appendChild(b);}
else vrBox(false,'❌ Refusé : '+(ERR_V[o.erreur]||o.erreur));charger();factures();entonnoir();}).catch(()=>{$('vb').disabled=false;$('vb').textContent='Valider le virement';vrBox(false,'❌ Erreur réseau : rien n’a été validé.');});};
$('vb').onclick=()=>{if(!vbArme){const f=$('vf').options[$('vf').selectedIndex].text;vbArme=setTimeout(()=>{vbArme=null;$('vb').textContent='Valider le virement';$('vb').style.background='';},10000);$('vb').textContent='Confirmer : '+f+' · '+($('vm').value||'?')+' € · '+($('vc').value||'?')+($('vtf').checked?' · sans facture':'');$('vb').style.background='#FF9A3D';return;}clearTimeout(vbArme);vbEnvoi(false);};
$('tgc').onclick=()=>{$('tgr').textContent='…';fetch('/compte/admin/api/telegram',{cache:'no-store'}).then(r=>r.json()).then(o=>{if(!o.ok){$('tgr').textContent='Refusé : '+(o.erreur||'?');return;}$('tgr').textContent=(o.actuel?'Canal actuel : '+o.actuel+'. ':'Aucun canal du site : les messages partent dans le Telegram privé habituel. ')+(o.chats.length?'Trouvés : '+o.chats.map(c=>c.titre+' → '+c.id).join(' · '):'Aucun canal trouvé : ajoute le bot comme administrateur et publie un message dans le canal, puis réessaie.');});};
$('tgt').onclick=()=>{fetch('/compte/admin/api/telegram',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}).then(r=>r.json()).then(o=>{$('tgr').textContent=o.ok?'✅ Message de test envoyé'+(o.site?' dans le canal du site.':' dans le Telegram privé habituel (TELEGRAM_SITE_CHAT_ID absent).'):'❌ Échec de l’envoi.';});};
const ERR_V={vendeur_absent:'secret FACTURE_VENDEUR absent : coche « test sans facture » pour tester, ou pose le secret',fondateur_perdu:'tarif fondateur perdu (dernier mois fondateur fini depuis plus de 7 jours) : décoche « tarif fondateur »',sans_renonciation:'ce client n’a pas coché l’accès immédiat (section Plus). Demande-lui de le faire, ou coche « sans renonciation ».'};
const ERR_O={vendeur_absent:'secret FACTURE_VENDEUR absent',coordonnees_absentes:'secret VIREMENT absent (titulaire, iban, bic)',aucun_fondateur:'aucun fondateur confirmé'};
function ouv(mode){$('or').textContent='…';fetch('/compte/admin/api/ouverture',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mode})}).then(r=>r.json()).then(o=>{if(!o.ok){$('or').textContent='Refusé : '+(ERR_O[o.erreur]||o.erreur);return;}
if(mode==='apercu'){$('or').textContent=o.places+' place(s), '+o.deja+' déjà prévenue(s). Sujet : '+o.sujet;$('oh').innerHTML=o.html;}
else{$('or').textContent=o.envoyes+' envoyé(s), '+o.restants+' restant(s) sur '+o.places+(o.arret?' — arrêt : '+o.arret:'');charger();}});}
$('oa').onclick=()=>ouv('apercu');$('oe').onclick=()=>{if(confirm('Envoyer le lot suivant d’e-mails d’ouverture ?'))ouv('envoyer');};
// 1073 : le brouillon X des résultats basket (date par défaut : hier, heure de l'appareil)
(function(){const d=new Date(Date.now()-864e5),loc=x=>new Date(x.getTime()-x.getTimezoneOffset()*6e4).toISOString().slice(0,10);$('bxd').value=loc(d);$('bxd').max=loc(new Date());})();
$('bxb').onclick=()=>{$('bxb').disabled=true;$('bxm').textContent='…';fetch('/brouillon/basket',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({zone:$('bxz').value,date:$('bxd').value})}).then(r=>r.json()).then(o=>{$('bxm').textContent=(o.ok?'✅ ':'❌ ')+(o.message||'réponse illisible');}).catch(()=>{$('bxm').textContent='❌ Erreur réseau : rien n’a été lancé.';}).finally(()=>{setTimeout(()=>{$('bxb').disabled=false;},3000);});};
// 1101 : le brouillon X des résultats foot (date par défaut : hier, heure de l'appareil ; même anti double-clic que le basket)
(function(){const d=new Date(Date.now()-864e5),loc=x=>new Date(x.getTime()-x.getTimezoneOffset()*6e4).toISOString().slice(0,10);$('fxd').value=loc(d);$('fxd').max=loc(new Date());})();
$('fxb').onclick=()=>{$('fxb').disabled=true;$('fxm').textContent='…';fetch('/brouillon/foot',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({zone:$('fxz').value,date:$('fxd').value})}).then(r=>r.json()).then(o=>{$('fxm').textContent=(o.ok?'✅ ':'❌ ')+(o.message||'réponse illisible');}).catch(()=>{$('fxm').textContent='❌ Erreur réseau : rien n’a été lancé.';}).finally(()=>{setTimeout(()=>{$('fxb').disabled=false;},3000);});};
// 1100 : ventes de l'étude Kalshi (nombre, montant, adresses masquées), état du rapport au coffre
function etudeK(){fetch('/compte/admin/api/etudes',{cache:'no-store'}).then(r=>r.json()).then(o=>{const e=s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;'),eu=x=>x==null?'—':Number(x).toFixed(2).replace('.',',')+' €';
$('etv').innerHTML='<p style="margin:6px 0">'+o.n+' vente(s) réelle(s) · '+eu(o.montant)+(o.n_test?' · '+o.n_test+' en test':'')+'</p><p style="margin:6px 0"><small>Rapport au coffre : '+(o.rapport?'étude du '+e(o.rapport.date_etude)+', '+e(o.rapport.n_matchs)+' matchs':'<span class="non">absent (la page affiche « étude en cours »)</span>')+'</small></p>'
+(o.ventes||[]).map(x=>'<div style="margin:4px 0">'+(x.ok?'<span class="ok">✓</span>':'<span class="non">✗</span>')+' '+String(x.le).slice(0,16).replace('T',' ')+' · '+e(x.email||'compte inconnu')+' · '+eu(x.montant)+(x.numero?' · '+e(x.numero):'')+(x.test?' · test':'')+(x.deja?' · <span class="non">doublon à rembourser</span>':'')+(x.erreur?' · <span class="non">'+e(x.erreur)+'</span>':'')+'</div>').join('');}).catch(()=>{$('etv').innerHTML='<small>illisible</small>';});}
// 1267 : comptes du même appareil (adresses masquées)
function appareils(){fetch('/compte/admin/api/appareils',{cache:'no-store'}).then(r=>r.json()).then(o=>{const e=s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;'),d=s=>s?String(s).slice(0,10).split('-').reverse().join('/'):'—',G=o.groupes||[];
$('apl').innerHTML='<p style="margin:6px 0">'+G.length+' appareil(s) avec plusieurs comptes · '+(o.comptes_concernes||0)+' comptes concernés · '+(o.empreintes||0)+' appareils connus</p>'+(G.length?G.map(g=>'<div style="margin:8px 0;padding:6px 8px;border:1px solid #8884;border-radius:8px"><small>appareil '+e(g.groupe)+'…</small>'+g.comptes.map(c=>'<div style="margin:3px 0">'+e(c.email)+' · créé le '+d(c.cree||c.vu)+(c.essai?' · <span class="ok">essai le '+d(c.essai)+'</span>':' · sans essai')+(c.plus?' · <b>Plus</b>':'')+(c.paye?' · a payé':'')+(c.supprime?' · <small>supprimé</small>':'')+(c.desactive?' · <small>désactivé</small>':'')+'</div>').join('')+'</div>').join(''):'<p style="margin:6px 0"><small>Aucun appareil avec plusieurs comptes.</small></p>');}).catch(()=>{$('apl').textContent='Lecture impossible.';});}
// 1107 : renouvellements automatiques (adresses masquées)
function renouv(){fetch('/compte/admin/api/renouvellements',{cache:'no-store'}).then(r=>r.json()).then(o=>{const e=s=>String(s==null?'':s).replace(/&/g,'&amp;').replace(/</g,'&lt;'),eu=x=>x==null?'—':Number(x).toFixed(2).replace('.',',')+' €',d=s=>s?String(s).slice(0,10).split('-').reverse().join('/'):'—',F={mois:'1 mois',trimestre:'3 mois',annee:'1 an'},A=o.actifs||{};
const lg=x=>'<div style="margin:4px 0">'+e(x.email)+' · '+e(F[x.formule]||x.formule)+' · '+eu(x.montant)+' · '+d(x.date)+(x.acces?' · accès payé jusqu’au '+d(x.acces):'')+(x.test?' · <small>test</small>':'')+'</div>';
$('rnl').innerHTML='<p style="margin:6px 0">Actifs : '+(A.mois||0)+' × 1 mois · '+(A.trimestre||0)+' × 3 mois · '+(A.annee||0)+' × 1 an · <span class="'+(o.echecs?'non':'ok')+'">'+o.echecs+' en échec</span> · '+o.resilies_fin_periode+' résilié(s) en fin de période · '+o.arretes+' arrêté(s)'+(o.test?' · <small>'+o.test+' en test</small>':'')+'</p>'
+((o.en_echec||[]).length?'<p style="margin:6px 0"><b class="non">Paiements en échec</b></p>'+o.en_echec.map(lg).join(''):'')
+'<p style="margin:6px 0"><b>Prochains prélèvements</b></p>'+((o.prochains||[]).length?o.prochains.map(lg).join(''):'<small>Aucun.</small>')
+((o.resilies||[]).length?'<details><summary><small>Résiliés en fin de période ('+o.resilies.length+')</small></summary>'+o.resilies.map(lg).join('')+'</details>':'');}).catch(()=>{$('rnl').innerHTML='<small>Lecture impossible.</small>';});}
charger();codes();entonnoir();factures();messages();stripe();etudeK();renouv();appareils();
${SCRIPT_CARTE}
</script></body></html>`;
}
export async function adminComptes(req, env, url) {
  const p = url.pathname;
  const v = await adminVentes(req, env, url);                     // 386 : entonnoir, virements, factures
  if (v) return v;
  const vs = await adminEntonnoir(req, env, url);                 // 1108 : /compte/admin/ventes et son API (agrégés, sans adresse)
  if (vs) return vs;
  const cb = await adminCombines(req, env, url);                  // 1141 : /compte/admin/combines et ses API (privé, journal à blanc)
  if (cb) return cb;
  if (p === '/compte/admin') return new Response(pageAdmin(), { headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'private, no-store',
    'X-Robots-Tag': 'noindex', 'X-Frame-Options': 'DENY',
    'Content-Security-Policy': "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'" } });
  if (p === '/compte/admin/api/liste' && req.method === 'GET') { const info = {}; const comptes = await listeComptes(env, info); return rep({ ok: true, comptes, desactives: info.desactives }); }
  if (p === '/compte/admin/api/arena_foule' && req.method === 'GET') return rep({ ok: true, matchs: await exportFoule(env) });   // 558 : pour l'étude
  if (p === '/compte/admin/api/stripe' && req.method === 'GET') return rep({ ok: true, etat: etatStripe(env), ...(await paiementsCarte(env)) });   // 555
  if (p === '/compte/admin/api/etudes' && req.method === 'GET') return repVentesEtude(env);   // 1100 : ventes de l'étude Kalshi (adresses masquées)
  if (p === '/compte/admin/api/appareils' && req.method === 'GET') return rep({ ok: true, ...(await comptesMemeAppareil(env)) });   // 1267 (adresses masquées)
  if (p === '/compte/admin/api/renouvellements' && req.method === 'GET') return rep({ ok: true, ...(await statsRenouvellements(env)) });   // 1107 (adresses masquées)
  if (p === '/compte/admin/api/messages' && req.method === 'GET') return rep({ ok: true, messages: await messagesClients(env) });   // 542
  if (p === '/compte/admin/api/messages' && req.method === 'POST') {                                                                 // 542 : traité / à traiter
    let b = null; try { b = await req.json(); } catch (e) { b = null; }
    const cle = String((b && b.cle) || '');
    if (!/^comptes\/messages\/[A-Za-z0-9_-]{4,80}\/[0-9]{14}-[0-9a-f]{8}\.json$/.test(cle)) return rep({ ok: false, erreur: 'cle' }, 400);
    const o = await env.COFFRE.get(cle);
    if (!o) return rep({ ok: false, erreur: 'introuvable' }, 404);
    if (b.supprimer === true) return rep(await supprimerMessage(env, cle, JSON.parse(await o.text())));   // 602
    const m = JSON.parse(await o.text()); m.traite = !!b.traite; m.traite_le = m.traite ? new Date().toISOString() : null;
    await env.COFFRE.put(cle, JSON.stringify(m));
    return rep({ ok: true });
  }
  if (p === '/compte/admin/api/relance_verif' && req.method === 'POST') {                                          // 624
    if (!memeOrigine(req)) return rep({ ok: false, erreur: 'origine' }, 403);
    let b = null; try { b = await req.json(); } catch (e) { b = null; }
    const u = await lire(env, await idCompte(String((b && b.email) || '')));
    if (!u) return rep({ ok: false, erreur: 'introuvable' }, 404);
    if (u.verifie) return rep({ ok: false, erreur: 'deja confirmé' }, 400);
    return rep({ ok: await relancerVerif(req, env, u) });
  }
  // 05/12/2026 (paquet 702, Lucas : « un bouton pour supprimer un compte en attente de validation depuis plus de 7 jours »)
  if (p === '/compte/admin/api/supprimer_non_confirme' && req.method === 'POST') {
    if (!memeOrigine(req)) return rep({ ok: false, erreur: 'origine' }, 403);
    let b = null; try { b = await req.json(); } catch (e) { b = null; }
    const u = await lire(env, await idCompte(normaliser(String((b && b.email) || ''))));
    if (!u) return rep({ ok: false, erreur: 'introuvable' }, 404);
    if (u.verifie) return rep({ ok: false, erreur: 'compte confirmé' }, 400);
    if (abonne(u) || estAdmin(u)) return rep({ ok: false, erreur: 'accès en cours' }, 400);
    if (Date.now() - Date.parse(u.cree || 0) < NON_CONFIRME_J * 864e5) return rep({ ok: false, erreur: `moins de ${NON_CONFIRME_J} jours` }, 400);
    await effacerCompte(env, u);
    await alerte(env, `compte non confirmé supprimé par l'administrateur : ${masquer(u.email)}`);
    return rep({ ok: true });
  }
  if (p === '/compte/admin/api/demande_annuler' && req.method === 'POST') {                                        // 622
    if (!memeOrigine(req)) return rep({ ok: false, erreur: 'origine' }, 403);
    let b = null; try { b = await req.json(); } catch (e) { b = null; }
    const u = await lire(env, await idCompte(String((b && b.email) || '')));
    if (!u || !u.demande) return rep({ ok: false, erreur: 'aucune demande' }, 404);
    const d = u.demande, iso = new Date().toISOString();
    u.demande = null;
    u.historique = [...(u.historique || []).slice(-19), { le: iso, demande: `annulee par l'administrateur (${d.formule}, ${Number(d.montant).toFixed(2)} €)` }];
    await ecrire(env, u);
    return rep({ ok: true });
  }
  if (p === '/compte/admin/api/telegram' && req.method === 'GET') return rep(await canauxTelegram(env));          // 478
  if (p === '/compte/admin/api/telegram' && req.method === 'POST') {
    if (!memeOrigine(req)) return rep({ ok: false, erreur: 'origine' }, 403);
    const ok = await telegramSite(env, '✅ Game Set Algo · test : les messages du site arrivent bien ici.');
    return rep({ ok, site: !!env.TELEGRAM_SITE_CHAT_ID });
  }
  if (p === '/compte/admin/api/codes' && req.method === 'GET') return rep({ ok: true, codes: await listeCodes(env) });
  if (p === '/compte/admin/api/codes' && req.method === 'POST') {
    if (!memeOrigine(req)) return rep({ ok: false, erreur: 'origine' }, 403);
    const b = await corps(req);
    if (!b) return rep({ ok: false, erreur: 'requete' }, 400);
    const r = await creerCodes(env, b.formule, b.jours, b.validite, b.nombre, b.note);
    return rep(r, r.ok ? 200 : 400);
  }
  if (p === '/compte/admin/api/acces' && req.method === 'POST') {
    if (!memeOrigine(req)) return rep({ ok: false, erreur: 'origine' }, 403);
    const b = await corps(req);
    if (!b) return rep({ ok: false, erreur: 'requete' }, 400);
    const r = await donnerAcces(env, b.email, b.formule, b.jours);
    return rep(r, r.ok ? 200 : 400);
  }
  return rep({ ok: false, erreur: 'inconnu' }, 404);
}
