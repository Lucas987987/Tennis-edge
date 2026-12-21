// 1107 (21/12/2026, Lucas : « le RENOUVELLEMENT AUTOMATIQUE des abonnements Plus (prélèvement automatique), par Stripe »)
//
// RÈGLES (écrites avant le code, reprises dans les conditions de vente, article 5 bis) :
// 1. OPTION AU PAIEMENT PAR CARTE : la case « Renouveler automatiquement (résiliable à tout moment en 3 clics) » est
//    DÉCOCHÉE par défaut, proposée pour 1 mois, 3 mois et 1 an (la semaine n'est plus vendue au public depuis 1043 :
//    jamais de renouvellement pour elle). Sans la case : le parcours de 554 ne change pas (paiement unique).
//    Avec la case : Stripe Checkout en mode « subscription », prix récurrent (price_data) fixé ICI par le serveur
//    (ventes.fixerDemande : tarifs, place fondateur, offre de lancement), jamais un prix venu du navigateur.
// 2. PRIX DES RENOUVELLEMENTS : celui de la première période, gardé tant que l'abonnement n'est pas résilié (c'est ce
//    que Stripe prélève avec un price_data récurrent). Le webhook revérifie chaque montant, au centime, contre ce prix
//    ET contre la liste des prix du serveur pour la formule (prixLegitimes) : un montant faux n'ouvre rien.
// 3. ACCÈS : la première période s'ouvre exactement comme un paiement unique (ventes.virementRecu : facture F2026-…,
//    e-mail, alerte). Chaque renouvellement payé (invoice.paid, billing_reason « subscription_cycle ») prolonge
//    u.acces.jusqu_au d'UNE période (comptes.FORMULES : 31, 92 ou 366 jours, comme un paiement unique), avec une facture
//    sur le même compteur. La première facture Stripe (« subscription_create ») ne fait RIEN : checkout.session.completed
//    a déjà ouvert l'accès et facturé. Jamais un accès sans paiement vérifié (signature, compte, abonnement, montant).
// 4. ÉCHEC DE PAIEMENT (invoice.payment_failed) : statut « echec », un e-mail par facture Stripe (lien pour mettre la
//    carte à jour : portail client Stripe). L'accès reste jusqu'à jusqu_au, puis GRACE_ECHEC_J = 3 jours AU PLUS pendant
//    que Stripe réessaie (comptes.abonne). Si le paiement passe, la nouvelle période part de l'ancienne échéance (les jours
//    de tolérance ne sont pas offerts en plus) ; si Stripe abandonne (abonnement annulé), l'accès s'arrête.
// 5. RÉSILIATION EN 3 CLICS (Code de la consommation, art. L215-1-1 et D215-1 à D215-3) : « Mon compte » → bouton
//    « Résilier mon abonnement » (clic 1) → page /compte/resilier qui rappelle formule, date de fin et conséquences →
//    « Résilier » (clic 2) → « Confirmer la résiliation » (clic 3) → Stripe cancel_at_period_end=true, page de
//    confirmation et E-MAIL d'accusé de réception avec la date de prise d'effet (fin de la période payée). Gratuit, sans
//    questionnaire ni contre-offre. Identification : la session du site, OU le lien signé de chaque e-mail (rappel,
//    reçu, échec), OU un lien envoyé à l'adresse du compte depuis la page elle-même (sans mot de passe). Réactivable
//    tant que la période Stripe n'est pas finie. En échec de paiement, la résiliation arrête tout de suite l'abonnement
//    Stripe (plus aucune tentative), sans retirer l'accès déjà payé.
// 6. RAPPELS AVANT ÉCHÉANCE (cron du matin, une fois par jour) : 1 an → 45 jours avant (loi Chatel, art. L215-1 : entre
//    3 mois et 1 mois avant), 3 mois → 31 jours avant, 1 mois → aucun (pas obligatoire ; RAPPEL_MOIS_ACTIF = true pour un
//    rappel 3 jours avant). Montant, date, lien direct de résiliation. Un seul rappel par abonnement et par échéance
//    (marqueur comptes/rappels_renouvellement/<abonnement>_<échéance>.json).
// 7. DÉGRADATION : un événement pas encore activé côté Stripe ne casse rien. Sans invoice.paid, le cron vérifie chaque
//    échéance dépassée en interrogeant Stripe (facture lue avec la clé secrète, donc sûre) ; sinon Lucas est prévenu.
//    Sans customer.subscription.updated/deleted, les statuts viennent des actions du site et du cron.
// Aucun numéro de carte, aucune clé dans ce fichier ; les identifiants Stripe (cus_…, sub_…) sont opaques. Les e-mails
// des clients ne vont jamais dans un journal : alertes Telegram avec l'adresse masquée (comptes.masquer).
import { utilisateur, lire, ecrire, rep, alerteAdmin, masquer, envoyerMail, signer, cadreMail, MAIL_P, MAIL_FORT, MAIL_BOITE, MAIL_VEDETTE,
  ESC, memeOrigine, idCompte, normaliser } from './comptes.js';
import { TARIFS, LANCEMENT, PROMO_FONDATEUR, PRIX_FONDATEUR, PLACES_FONDATEUR, virementRecu, renouvellementRecu, fondateurPerdu, estPrixFondateur, htmlFacture } from './ventes.js';
import { STRIPE_VERSION } from './stripe.js';
import { metaSource, sourceDeMeta, sourceValide, noter } from './entonnoir.js';   // 1108 : source de l'abonnement, compteurs agrégés (renouvellements, échecs, résiliations)

// ── réglages (un seul endroit) ────────────────────────────────────────────────────────────────────────────────────
export const RENOUVELABLES = Object.freeze(['mois', 'trimestre', 'annee']);          // jamais la semaine (plus vendue)
export const PERIODES = Object.freeze({ mois: Object.freeze({ interval: 'month', count: 1 }),
  trimestre: Object.freeze({ interval: 'month', count: 3 }), annee: Object.freeze({ interval: 'year', count: 1 }) });
// moyens de paiement du prélèvement : la carte ; le prélèvement SEPA viendra plus tard (passer sepa_debit à true ET
// activer « SEPA Direct Debit » dans le Dashboard Stripe). Même paramètre que le paiement unique (614).
export const MOYENS_RENOUVELLEMENT = Object.freeze({ card: true, sepa_debit: false });
export const RAPPEL_J = Object.freeze({ annee: 45, trimestre: 31, mois: 3 });
export const RAPPEL_MOIS_ACTIF = false;                                            // 1 mois : rappel désactivé par défaut
export const RESIL_JETON_J = 400;                                                  // durée des liens signés des e-mails
export const LIEN_RESIL_MIN = 10;                                                  // un lien envoyé par compte / 10 min
export const ECHEANCE_RETARD_H = 36;                                               // échéance dépassée : le cron vérifie
// version des conditions de vente acceptées à la souscription (la même que CGV_VERSION d'algo/index.html : un test veille)
export const CGV_VERSION_SERVEUR = '21/12/2026 (2)';
export const TEXTE_CASE = Object.freeze({ fr: 'Renouveler automatiquement (résiliable à tout moment en 3 clics)',
  en: 'Renew automatically (cancel any time in 3 clicks)' });

const API = 'https://api.stripe.com/v1/';
const LIBF = { fr: { mois: '1 mois', trimestre: '3 mois', annee: '1 an' }, en: { mois: '1 month', trimestre: '3 months', annee: '1 year' } };
const RYTHME = { fr: { mois: 'chaque mois', trimestre: 'tous les 3 mois', annee: 'chaque année' }, en: { mois: 'every month', trimestre: 'every 3 months', annee: 'every year' } };
const STATUTS = { actif: 'actif', resiliation_programmee: 'résilié (fin de période)', echec: 'paiement en échec', annule: 'arrêté', incomplet: 'incomplet' };
const iso = (t = Date.now()) => new Date(t).toISOString();
const jj = (d) => String(d || '').slice(0, 10).split('-').reverse().join('/');
const prix = (x, fr) => fr ? Number(x).toFixed(2).replace('.', ',') + ' €' : '€' + Number(x).toFixed(2);
const site = (env) => String((env && env.SITE_URL) || 'https://gamesetalgo.com').replace(/\/$/, '');
const idOk = (x, pre) => typeof x === 'string' && new RegExp(`^${pre}_[A-Za-z0-9_]{1,250}$`).test(x);
const lireJson = async (env, k) => { try { const o = await env.COFFRE.get(k); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; } };
const poser = (env, k, o) => env.COFFRE.put(k, JSON.stringify(o), { httpMetadata: { contentType: 'application/json' } });
const historique = (u, x) => { u.historique = [...(u.historique || []).slice(-19), { le: iso(), ...x }]; };
function egal(a, b) {
  a = String(a); b = String(b);
  let d = a.length ^ b.length;
  for (let i = 0; i < Math.max(a.length, b.length); i++) d |= (a.charCodeAt(i) || 0) ^ (b.charCodeAt(i) || 0);
  return d === 0;
}

export const moyensRenouvellement = () => Object.keys(MOYENS_RENOUVELLEMENT).filter((k) => MOYENS_RENOUVELLEMENT[k]);
export const joursRappel = (formule) => formule === 'mois' ? (RAPPEL_MOIS_ACTIF ? RAPPEL_J.mois : 0) : (RAPPEL_J[formule] || 0);
// tous les prix que le serveur peut demander pour une formule (grille, offre de lancement, tarifs fondateurs)
export function prixLegitimes(formule) {
  if (!(formule in TARIFS)) return [];
  const s = new Set([TARIFS[formule]]);
  if (formule in LANCEMENT && typeof LANCEMENT[formule] === 'number') s.add(LANCEMENT[formule]);
  if (formule in PROMO_FONDATEUR) s.add(PROMO_FONDATEUR[formule]);
  if (formule === 'mois') s.add(PRIX_FONDATEUR);
  return [...s].filter((x) => x > 0);
}
// un renouvellement automatique en cours (le prochain prélèvement aura lieu, ou Stripe réessaie)
export function renouvellementActif(u) {
  const a = (u && u.abonnement) || null;
  return !!(a && a.renouvellement && a.stripe_subscription && (a.statut === 'actif' || a.statut === 'echec'));
}
// fin de la période suivante, en mois civils (estimation tant que Stripe n'a pas répondu)
export function finEstimee(formule, depuis = Date.now()) {
  const P = PERIODES[formule], d = new Date(depuis);
  if (!P) return null;
  if (P.interval === 'year') d.setUTCFullYear(d.getUTCFullYear() + P.count); else d.setUTCMonth(d.getUTCMonth() + P.count);
  return d.toISOString();
}
// ce que voient le client (/compte/api/moi) et l'administration : jamais les identifiants Stripe
export function vueRenouvellement(u) {
  const a = (u && u.abonnement) || null;
  if (!a || !a.stripe_subscription) return null;
  return { actif: renouvellementActif(u), statut: a.statut || null, formule: a.formule || null, montant: a.montant ?? null,
    prochaine: a.renouvellement ? (a.fin_periode || null) : null, fin_periode: a.fin_periode || null,
    effet: (a.resiliation && a.resiliation.effet) || null, reactivable: reactivable(a), test: !!a.test };
}
const reactivable = (a, maintenant = Date.now()) => !!(a && a.statut === 'resiliation_programmee' && !a.resiliation_a_relancer
  && Date.parse(a.fin_periode || 0) > maintenant && !(a.resiliation && a.resiliation.immediate));

// ── Stripe (API REST, version fixée comme le paiement unique) ──────────────────────────────────────────────────────
async function appelStripe(env, chemin, params = null, methode = 'POST') {
  try {
    const r = await fetch(API + chemin, { method: methode, ...(params ? { body: params.toString() } : {}),
      headers: { Authorization: `Bearer ${env.STRIPE_SECRET_KEY}`, 'Content-Type': 'application/x-www-form-urlencoded', 'Stripe-Version': STRIPE_VERSION } });
    const o = await r.json().catch(() => null);
    return { ok: r.ok && !!o && !o.error, status: r.status, o };
  } catch (e) { return { ok: false, status: 0, o: null }; }
}
const resumeErreur = (r) => { const er = (r && r.o && r.o.error) || {}; return `${r ? r.status : 0}${er.code || er.type ? ' · ' + String(er.code || er.type).slice(0, 60) : ''}`; };
// fin de période d'un abonnement Stripe (avant 2025 : sur l'abonnement ; depuis : sur chaque élément)
export function finPeriodeStripe(sub) {
  const t = (sub && (sub.current_period_end || (((sub.items || {}).data || [])[0] || {}).current_period_end)) || null;
  return t ? iso(Number(t) * 1000) : null;
}
// abonnement et metadata d'une facture Stripe (nouvelle forme « parent.subscription_details », ancienne forme acceptée)
export function abonnementDeFacture(inv) {
  const p = inv && inv.parent && inv.parent.subscription_details;
  const l = (((inv && inv.lines) || {}).data || [])[0] || {};
  const s = (p && p.subscription) || (inv && inv.subscription) || l.subscription
    || (((l.parent || {}).subscription_item_details || {}).subscription) || null;
  return typeof s === 'string' ? s : (s && s.id) || null;
}
function metaFacture(inv) {
  const p = inv && inv.parent && inv.parent.subscription_details;
  const l = (((inv && inv.lines) || {}).data || [])[0] || {};
  return (p && p.metadata) || (inv && inv.subscription_details && inv.subscription_details.metadata) || l.metadata || {};
}
function periodeFacture(inv) {
  const l = (((inv && inv.lines) || {}).data || []).find((x) => x && x.period && x.period.end);
  return l ? { du: iso(l.period.start * 1000), au: iso(l.period.end * 1000) } : null;
}
// le compte d'un abonnement : metadata posée à la souscription, sinon l'index du coffre ; toujours revérifié
async function compteDe(env, sub, meta) {
  let u = /^[0-9a-f]{16,128}$/.test(String((meta && meta.compte) || '')) ? await lire(env, meta.compte) : null;
  if (!u && idOk(sub, 'sub')) { const x = await lireJson(env, `comptes/abonnements/${sub}.json`); if (x && x.compte) u = await lire(env, x.compte); }
  return u && u.abonnement && u.abonnement.stripe_subscription === sub ? u : null;
}

// ── liens signés (e-mails) ───────────────────────────────────────────────────────────────────────────────────────
export async function jetonResiliation(env, u, maintenant = Date.now()) {
  const a = (u && u.abonnement) || {};
  if (!a.stripe_subscription) return null;
  const exp = Math.floor(maintenant / 1000) + RESIL_JETON_J * 86400;
  return `${u.id}.${exp}.${await signer(env, `resil|${u.id}|${exp}|${a.stripe_subscription}`)}`;
}
export async function lireJetonResiliation(env, j) {
  const m = /^([0-9a-f]{64})\.(\d{9,11})\.([A-Za-z0-9_-]{20,})$/.exec(String(j || ''));
  if (!m || Number(m[2]) * 1000 < Date.now()) return null;
  const u = await lire(env, m[1]);
  if (!u || u.desactive || !u.abonnement || !u.abonnement.stripe_subscription) return null;
  return egal(m[3], await signer(env, `resil|${m[1]}|${m[2]}|${u.abonnement.stripe_subscription}`)) ? u : null;
}
export async function lienResiliation(env, u) {
  const j = await jetonResiliation(env, u);
  return `${site(env)}/compte/resilier${j ? '?j=' + j : ''}${u.lang === 'en' ? (j ? '&' : '?') + 'lang=en' : ''}`;
}
const lienCarte = async (env, u) => `${site(env)}/compte/carte?j=${await jetonResiliation(env, u)}${u.lang === 'en' ? '&lang=en' : ''}`;

// ── 1. départ vers Stripe (appelé par stripe.creerPaiement quand la case est cochée) ───────────────────────────────
// d : la demande fixée par le serveur (ventes.fixerDemande) ; le compte est connecté, confirmé, avec l'accès immédiat.
export async function creerAbonnementAuto(env, u, formule, d, lang) {
  if (!RENOUVELABLES.includes(formule) || !(formule in TARIFS)) return rep({ ok: false, erreur: 'renouvellement_formule' }, 400);
  if (renouvellementActif(u)) return rep({ ok: false, erreur: 'deja_renouvellement' }, 409);
  if (!prixLegitimes(formule).includes(d.montant)) return rep({ ok: false, erreur: 'formule' }, 400);
  const P = PERIODES[formule], cents = Math.round(d.montant * 100), a = u.abonnement || {};
  const nom = `${lang === 'en' ? 'Game Set Algo Plus subscription' : 'Abonnement Plus Game Set Algo'}, ${LIBF[lang][formule]}${d.fondateur ? (lang === 'en' ? ' (founder price)' : ' (tarif fondateur)') : ''}`;
  const p = new URLSearchParams();
  p.set('mode', 'subscription');
  moyensRenouvellement().forEach((m, i) => p.set(`allowed_payment_method_types[${i}]`, m));
  if (idOk(a.stripe_customer, 'cus')) p.set('customer', a.stripe_customer); else p.set('customer_email', u.email);   // client Stripe déjà connu : le même
  p.set('client_reference_id', u.id);
  p.set('locale', lang);
  p.set('line_items[0][quantity]', '1');
  p.set('line_items[0][price_data][currency]', 'eur');
  p.set('line_items[0][price_data][unit_amount]', String(cents));
  p.set('line_items[0][price_data][recurring][interval]', P.interval);
  p.set('line_items[0][price_data][recurring][interval_count]', String(P.count));
  p.set('line_items[0][price_data][product_data][name]', nom);
  const meta = { compte: u.id, formule, montant: d.montant.toFixed(2), fondateur: d.fondateur ? '1' : '0', type: 'abonnement_auto',
    cgv: CGV_VERSION_SERVEUR, renonciation: String(((u.acces_immediat || {}).version) || ''), ...metaSource(d.source || u.source) };   // 1108 : + source, post (d.source posée par stripe.creerPaiement)
  for (const [k, v] of Object.entries(meta)) { p.set(`metadata[${k}]`, v); p.set(`subscription_data[metadata][${k}]`, v); }
  p.set('subscription_data[description]', `Game Set Algo Plus ${formule} ${u.id.slice(0, 6).toUpperCase()}`);
  p.set('success_url', `${site(env)}/?paiement=ok#plus`);
  p.set('cancel_url', `${site(env)}/?paiement=annule#plus`);
  p.set('expires_at', String(Math.floor(Date.now() / 1000) + 3600));
  const r = await appelStripe(env, 'checkout/sessions', p);
  if (!r.ok || !r.o.url || !r.o.id) {
    const er = (r.o && r.o.error) || {}, msg = String(er.message || '').replace(/\s+/g, ' ').slice(0, 300);
    await alerteAdmin(env, `Stripe : session d'abonnement refusée (${resumeErreur(r)})${er.param ? ' · paramètre ' + String(er.param).slice(0, 80) : ''}${msg ? ' · « ' + msg + ' »' : ''} pour ${masquer(u.email)}`, u.email);
    return rep({ ok: false, erreur: 'carte_indisponible' }, 502);
  }
  // la case cochée est gardée comme preuve (texte exact, langue, version des conditions, prix et rythme annoncés)
  u.carte = { session: r.o.id, le: iso(), formule, montant: d.montant, renouvellement: { le: iso(), texte: TEXTE_CASE[lang], lang, cgv: CGV_VERSION_SERVEUR,
    montant: d.montant, rythme: RYTHME.fr[formule] } };
  historique(u, { renouvellement: `demande ${formule} ${d.montant}` });
  await ecrire(env, u);
  return rep({ ok: true, url: r.o.url, test: /^(sk|rk)_test_/.test(String(env.STRIPE_SECRET_KEY || '')), renouvellement: true });
}

// ── 2. webhooks (même endpoint /stripe/webhook ; signature déjà vérifiée par stripe.webhookStripe) ──────────────────
export const EVENEMENTS_ABONNEMENT = Object.freeze(['invoice.paid', 'invoice.payment_failed', 'customer.subscription.updated', 'customer.subscription.deleted']);
export const estEvenementAbonnement = (type, s) => EVENEMENTS_ABONNEMENT.includes(type)
  || ((type === 'checkout.session.completed' || type === 'checkout.session.async_payment_succeeded') && s && s.mode === 'subscription');
export async function webhookAbonnement(env, req, evt, ok) {
  const type = String(evt.type || ''), o = (evt.data && evt.data.object) || {};
  const eid = String(evt.id || '').replace(/[^A-Za-z0-9_]/g, '').slice(0, 120);
  const marque = eid ? `paiements/stripe_evt/${eid}.json` : null;                  // idempotence par événement
  if (marque && await lireJson(env, marque)) return ok({ deja: true });
  let r;
  if (type.startsWith('checkout.session.')) r = await sessionAbonnement(env, req, o);
  else if (type === 'invoice.paid') r = await facturePayee(env, req, o);
  else if (type === 'invoice.payment_failed') r = await factureEchec(env, req, o);
  else r = await majAbonnement(env, req, o, type === 'customer.subscription.deleted', Number(evt.created) || 0);
  if (r && r.reessayer) return new Response('reessayer', { status: 500 });        // Stripe renverra l'événement
  if (marque && !(r && r.attente)) await poser(env, marque, { type, le: iso(), ...(r || {}) });
  return ok(r || {});
}

// 2a. checkout.session.completed (mode subscription) : la première période, exactement comme un paiement unique
async function sessionAbonnement(env, req, s) {
  if (s.payment_status !== 'paid') return { attente: true };                       // SEPA plus tard : async_payment_succeeded
  const marque = `paiements/stripe/${String(s.id || '').replace(/[^A-Za-z0-9_]/g, '').slice(0, 120)}.json`;
  if (!s.id || await lireJson(env, marque)) return { deja: true };
  const m = s.metadata || {}, formule = m.formule, montant = Number(m.montant), cents = Math.round(montant * 100);
  const u = /^[0-9a-f]{16,128}$/.test(String(m.compte || '')) ? await lire(env, m.compte) : null;
  const sub = typeof s.subscription === 'string' ? s.subscription : (s.subscription && s.subscription.id) || null;
  const cus = typeof s.customer === 'string' ? s.customer : (s.customer && s.customer.id) || null;
  const note = (x) => poser(env, marque, { session: s.id, le: iso(), test: s.livemode === false, montant: Number(s.amount_total || 0) / 100,
    formule: RENOUVELABLES.includes(formule) ? formule : null, abonnement: true, ...x });
  if (!u || m.type !== 'abonnement_auto' || !RENOUVELABLES.includes(formule) || !prixLegitimes(formule).includes(montant) || s.currency !== 'eur'
    || Number(s.amount_total) !== cents || !idOk(sub, 'sub')) {
    await note({ erreur: 'incoherent', compte: m.compte || null });
    await alerteAdmin(env, `Stripe : abonnement reçu ${(Number(s.amount_total || 0) / 100).toFixed(2).replace('.', ',')} € mais INCOHÉRENT (compte, formule, montant ou abonnement) · session ${s.id} · à régler à la main`, u ? u.email : undefined);
    return { erreur: 'incoherent' };
  }
  // la vraie fin de période (et le client) chez Stripe ; sans réponse : estimée, corrigée par les événements suivants
  const g = await appelStripe(env, `subscriptions/${sub}`, null, 'GET');
  const fin = (g.ok && finPeriodeStripe(g.o)) || finEstimee(formule);
  const fondateur = m.fondateur === '1' && !fondateurPerdu(u);
  const lien = await lienResiliation(env, { ...u, abonnement: { stripe_subscription: sub } });
  const r = await virementRecu(env, { compte: u.email, formule, montant: montant.toFixed(2), date: iso().slice(0, 10), moyen: 'carte',
    ref_paiement: (typeof s.invoice === 'string' && s.invoice) || sub, fondateur, sans_renonciation: true, confirmer_doublon: true, test_sans_facture: true,
    auto: { prochaine: fin, montant, lien, lang: u.lang === 'en' ? 'en' : 'fr' } }, req);
  if (!r.ok && r.erreur === 'numero') return { reessayer: true };
  await note({ compte: u.id, ok: !!r.ok, numero: r.numero || null, erreur: r.ok ? null : r.erreur });
  // l'abonnement est noté MÊME si l'accès n'a pas pu s'ouvrir : il doit rester résiliable (Lucas est prévenu)
  const u2 = (await lire(env, u.id)) || u;
  const consentement = (u2.carte && u2.carte.session === s.id && u2.carte.renouvellement) || (u2.carte && u2.carte.renouvellement) || null;
  u2.abonnement = { stripe_customer: idOk(cus, 'cus') ? cus : ((u2.abonnement || {}).stripe_customer || null), stripe_subscription: sub, formule, montant,
    fondateur, statut: 'actif', fin_periode: fin, renouvellement: true, cree_le: iso(), renouvellements: 0, cgv: String(m.cgv || '').slice(0, 40),
    renonciation: String(m.renonciation || '').slice(0, 40), consentement, test: s.livemode === false, maj_evt: Math.floor(Date.now() / 1000),
    source: sourceDeMeta(m) || sourceValide(u2.source) || null };   // 1108 : la source suit l'abonnement (renouvellements, résiliation)
  if (u2.carte) delete u2.carte;
  historique(u2, { renouvellement: `souscrit ${formule} ${montant}` });
  await ecrire(env, u2);
  await poser(env, `comptes/abonnements/${sub}.json`, { compte: u.id, le: iso() });
  if (!r.ok) await alerteAdmin(env, `Stripe : abonnement ${montant.toFixed(2).replace('.', ',')} € pour ${masquer(u.email)} mais accès NON ouvert (${r.erreur}) · à régler à la main`, u.email);
  else await alerteAdmin(env, `🔁 renouvellement automatique souscrit (${LIBF.fr[formule]}, ${prix(montant, true)}) : ${masquer(u.email)} · prochain prélèvement le ${jj(fin)}`, u.email);
  if (r.ok) await noter(env, 'abo', { src: u2.abonnement.source, formule, mode: 'auto', montant, test: s.livemode === false });   // 1108
  return { ouvert: !!r.ok, abonnement: true };
}

// 2b. invoice.paid : la première facture (subscription_create) ne fait rien ; un cycle prolonge d'une période
export async function facturePayee(env, req, inv, viaApi = false) {
  const raison = String(inv.billing_reason || ''), sub = abonnementDeFacture(inv);
  if (raison === 'subscription_create') return { premiere: true };                 // déjà ouvert par checkout.session.completed
  if (!idOk(sub, 'sub')) return { ignore: 'sans_abonnement' };
  if (raison !== 'subscription_cycle') {
    const u0 = await compteDe(env, sub, metaFacture(inv));
    if (Number(inv.amount_paid) > 0) await alerteAdmin(env, `Stripe : facture d'abonnement payée (${raison || 'raison inconnue'}) ${(Number(inv.amount_paid) / 100).toFixed(2).replace('.', ',')} € · ${u0 ? masquer(u0.email) : 'compte inconnu'} · rien d'automatique, à vérifier`, u0 ? u0.email : undefined);
    return { ignore: raison || 'raison' };
  }
  const marque = `paiements/stripe/${String(inv.id || '').replace(/[^A-Za-z0-9_]/g, '').slice(0, 120)}.json`;   // idempotence par facture
  if (!idOk(inv.id, 'in') || await lireJson(env, marque)) return { deja: true };
  const u = await compteDe(env, sub, metaFacture(inv));
  const a = (u && u.abonnement) || {}, attendu = Number(a.montant), cents = Math.round(attendu * 100);
  const note = (x) => poser(env, marque, { session: inv.id, le: iso(), test: inv.livemode === false, montant: Number(inv.amount_paid || 0) / 100,
    formule: RENOUVELABLES.includes(a.formule) ? a.formule : null, abonnement: true, renouvellement: true, ...x });
  if (!u || !RENOUVELABLES.includes(a.formule) || !prixLegitimes(a.formule).includes(attendu) || inv.currency !== 'eur' || Number(inv.amount_paid) !== cents) {
    await note({ erreur: 'incoherent', compte: u ? u.id : null });
    await alerteAdmin(env, `Stripe : renouvellement reçu ${(Number(inv.amount_paid || 0) / 100).toFixed(2).replace('.', ',')} € mais INCOHÉRENT (compte, abonnement ou montant) · facture ${inv.id} · accès NON prolongé, à régler à la main`, u ? u.email : undefined);
    return { erreur: 'incoherent' };
  }
  const fondateur = !!a.fondateur && estPrixFondateur(a.formule, attendu) && !!u.fondateur_place && u.fondateur_place <= PLACES_FONDATEUR;
  const r = await renouvellementRecu(env, { id: u.id, formule: a.formule, montant: attendu.toFixed(2), ref_paiement: inv.id, fondateur, test_sans_facture: true }, req);
  if (!r.ok && r.erreur === 'numero') return { reessayer: true };
  await note({ compte: u.id, ok: !!r.ok, numero: r.numero || null, erreur: r.ok ? null : r.erreur });
  if (!r.ok) {
    await alerteAdmin(env, `Stripe : renouvellement reçu ${prix(attendu, true)} pour ${masquer(u.email)} mais accès NON prolongé (${r.erreur}) · à régler à la main`, u.email);
    return { erreur: r.erreur };
  }
  const per = periodeFacture(inv), u2 = (await lire(env, u.id)) || u, a2 = u2.abonnement || a;
  const fin = (per && per.au) || finEstimee(a.formule, Date.parse(a2.fin_periode || 0) || Date.now());
  const resilieAvant = a2.statut === 'resiliation_programmee';
  u2.abonnement = { ...a2, statut: resilieAvant ? a2.statut : 'actif', fin_periode: fin, renouvellements: (a2.renouvellements || 0) + 1,
    derniere_facture: r.numero || null, dernier_paiement: iso() };
  delete u2.abonnement.echec;
  await ecrire(env, u2);
  // reçu par e-mail : facture, période, prochaine échéance, lien direct de résiliation
  const lang = u2.lang === 'en' ? 'en' : 'fr', lien = await lienResiliation(env, u2);
  const mm = mailRenouvellementRecu({ lang, formule: a.formule, montant: attendu, du: r.du, au: r.jusqu_au, prochaine: resilieAvant ? null : fin, lien, site: site(env),
    facture: r.facture ? htmlFacture(r.facture, true) : '' });
  const envoi = await envoyerMail(env, u2.email, mm);
  await noter(env, 'renouvellement', { src: a2.source || u2.source, formule: a.formule, montant: attendu, test: inv.livemode === false });   // 1108
  await alerteAdmin(env, `🔁 renouvellement automatique reçu ${prix(attendu, true)} (${LIBF.fr[a.formule]}) : ${masquer(u2.email)} · ${r.numero ? 'facture ' + r.numero : 'SANS FACTURE (FACTURE_VENDEUR absent)'} · accès jusqu'au ${jj(r.jusqu_au)}${resilieAvant ? ' · ATTENTION : résiliation déjà demandée, à rembourser si besoin' : ''}${viaApi ? ' · rattrapé par le contrôle du matin (événement invoice.paid absent ?)' : ''}`, u2.email);
  return { prolonge: true, numero: r.numero || null, mail: !!envoi.ok };
}

// 2c. invoice.payment_failed : statut « echec », un e-mail par facture, l'accès payé reste
async function factureEchec(env, req, inv) {
  const sub = abonnementDeFacture(inv);
  if (String(inv.billing_reason || '') === 'subscription_create') return { ignore: 'premiere' };   // Checkout montre l'échec
  const u = idOk(sub, 'sub') ? await compteDe(env, sub, metaFacture(inv)) : null;
  if (!u) return { ignore: 'compte' };
  const a = u.abonnement, deja = a.echec && a.echec.facture === inv.id && a.echec.mail;
  const prochain = Number(inv.next_payment_attempt) > 0 ? iso(Number(inv.next_payment_attempt) * 1000) : null;
  u.abonnement = { ...a, statut: a.statut === 'resiliation_programmee' ? a.statut : 'echec',
    echec: { le: iso(), facture: String(inv.id || '').slice(0, 120), tentatives: Number(inv.attempt_count) || 1, prochain_essai: prochain, mail: !!deja } };
  let mail = false;
  if (!deja) {
    const lang = u.lang === 'en' ? 'en' : 'fr';
    const m = await envoyerMail(env, u.email, mailEchec({ lang, formule: a.formule, montant: a.montant, jusqu: (u.acces || {}).jusqu_au, prochain,
      lienCarte: await lienCarte(env, u), lien: await lienResiliation(env, u), site: site(env) }));
    mail = !!m.ok;
    u.abonnement.echec.mail = mail;
    await noter(env, 'echec', { src: a.source || u.source, formule: a.formule, test: !!a.test });   // 1108 : une fois par facture
    await alerteAdmin(env, `🔁 prélèvement en ÉCHEC (${LIBF.fr[a.formule] || a.formule}, ${prix(a.montant || 0, true)}) : ${masquer(u.email)} · tentative ${Number(inv.attempt_count) || 1}${prochain ? ' · nouvel essai le ' + jj(prochain) : ' · plus de nouvel essai prévu'} · accès payé jusqu'au ${jj((u.acces || {}).jusqu_au)}`, u.email);
  }
  historique(u, { renouvellement: 'echec ' + String(inv.id || '').slice(0, 40) });
  await ecrire(env, u);
  return { echec: true, mail };
}

// 2d. customer.subscription.updated / deleted : le statut suit Stripe ; l'accès déjà payé n'est JAMAIS retiré
async function majAbonnement(env, req, sub, supprime, cree) {
  const u = idOk(sub.id, 'sub') ? await compteDe(env, sub.id, sub.metadata || {}) : null;
  if (!u) return { ignore: 'compte' };
  const a = u.abonnement;
  if (cree && a.maj_evt && cree < a.maj_evt) return { ignore: 'ancien' };        // événement plus vieux que l'état connu
  const st = String(sub.status || ''), fin = finPeriodeStripe(sub) || a.fin_periode;
  const lang = u.lang === 'en' ? 'en' : 'fr';
  let statut = a.statut, mail = null;
  const nouveau = { ...a, fin_periode: fin, maj_evt: cree || a.maj_evt || null, stripe_statut: st.slice(0, 30) };
  if (supprime || ['canceled', 'unpaid', 'incomplete_expired'].includes(st)) {
    statut = 'annule';
    Object.assign(nouveau, { statut, renouvellement: false, annule_le: a.annule_le || iso() });
    if (a.statut !== 'annule' && a.statut !== 'resiliation_programmee') {      // arrêt non demandé par le client (échecs)
      mail = mailArret({ lang, formule: a.formule, jusqu: (u.acces || {}).jusqu_au, site: site(env) });
      await noter(env, 'arret', { src: a.source || u.source, formule: a.formule, test: !!a.test });   // 1108
      await alerteAdmin(env, `🔁 abonnement ARRÊTÉ par Stripe (${st || 'supprimé'}) : ${masquer(u.email)} · accès payé jusqu'au ${jj((u.acces || {}).jusqu_au)}, pas au-delà`, u.email);
    }
  } else if (sub.cancel_at_period_end) {
    statut = 'resiliation_programmee';
    Object.assign(nouveau, { statut, renouvellement: false });
    if (a.statut !== 'resiliation_programmee' && a.statut !== 'annule') await noter(env, 'resiliation', { src: a.source || u.source, formule: a.formule, test: !!a.test });   // 1108 : résilié ailleurs (portail)
    if (!(a.resiliation && a.resiliation.mail)) {                                // résilié ailleurs (portail Stripe) : accusé quand même
      const effet = (u.acces || {}).jusqu_au || fin;
      nouveau.resiliation = { ...(a.resiliation || {}), le: (a.resiliation && a.resiliation.le) || iso(), effet, via: (a.resiliation && a.resiliation.via) || 'portail', mail: true };
      mail = mailResiliation({ lang, formule: a.formule, le: nouveau.resiliation.le, effet, site: site(env), reactivable: true });
      await alerteAdmin(env, `🔁 résiliation (fin de période) reçue de Stripe : ${masquer(u.email)} · effet ${jj(effet)}`, u.email);
    }
  } else if (st === 'past_due') {
    statut = 'echec'; nouveau.statut = statut;
  } else if (st === 'active' || st === 'trialing') {
    statut = 'actif';
    Object.assign(nouveau, { statut, renouvellement: true });
    delete nouveau.resiliation; delete nouveau.resiliation_a_relancer;
    if (a.statut === 'echec') delete nouveau.echec;
  } else if (st === 'incomplete') { statut = 'incomplet'; nouveau.statut = statut; }
  u.abonnement = nouveau;
  if (statut !== a.statut) historique(u, { renouvellement: `${a.statut || '?'} → ${statut}` });
  await ecrire(env, u);
  if (mail) await envoyerMail(env, u.email, mail);
  return { statut };
}

// ── 3. résiliation en 3 clics, réactivation, carte ──────────────────────────────────────────────────────────────────
// via : 'site' (session), 'lien' (lien signé d'un e-mail), 'suppression' (compte supprimé)
export async function resilierRenouvellement(env, u, via = 'site') {
  if (!renouvellementActif(u)) return { ok: false, erreur: 'aucun' };
  const a = u.abonnement, immediate = a.statut === 'echec';                         // en échec : plus aucune tentative
  const r = immediate ? await appelStripe(env, `subscriptions/${a.stripe_subscription}`, null, 'DELETE')
    : await appelStripe(env, `subscriptions/${a.stripe_subscription}`, new URLSearchParams({ cancel_at_period_end: 'true' }));
  const u2 = (await lire(env, u.id)) || u, a2 = u2.abonnement || a;
  const effet = (u2.acces || {}).jusqu_au || a2.fin_periode, le = iso();
  u2.abonnement = { ...a2, statut: immediate ? 'annule' : 'resiliation_programmee', renouvellement: false, maj_evt: Math.floor(Date.now() / 1000),
    resiliation: { le, effet, via, stripe_ok: !!r.ok, immediate, mail: false } };
  if (immediate) u2.abonnement.annule_le = le;
  if (!r.ok) u2.abonnement.resiliation_a_relancer = true;                           // le cron réessaie chaque matin
  historique(u2, { renouvellement: `resiliation (${via})${r.ok ? '' : ' — Stripe à relancer'}` });
  if (via !== 'suppression') await noter(env, 'resiliation', { src: a2.source || u2.source, formule: a.formule, test: !!a2.test });   // 1108
  await ecrire(env, u2);
  const lang = u2.lang === 'en' ? 'en' : 'fr';
  const m = await envoyerMail(env, u2.email, mailResiliation({ lang, formule: a.formule, le, effet, site: site(env), reactivable: !immediate }));
  if (m.ok) { u2.abonnement.resiliation.mail = true; await ecrire(env, u2); }
  await alerteAdmin(env, `🔁 résiliation ${immediate ? 'immédiate (paiement en échec)' : '(fin de période)'} : ${masquer(u2.email)} · ${LIBF.fr[a.formule] || a.formule} · accès jusqu'au ${jj(effet)} · via ${via}${r.ok ? '' : ` · ÉCHEC Stripe (${resumeErreur(r)}) : le contrôle du matin réessaie ; sinon à faire dans le Dashboard`}`, u2.email);
  return { ok: true, effet, mail: !!m.ok, stripe: !!r.ok, immediate };
}
export async function reactiverRenouvellement(req, env) {
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  const a = u.abonnement || {};
  if (!reactivable(a)) return rep({ ok: false, erreur: 'reactivation_impossible' }, 409);
  const r = await appelStripe(env, `subscriptions/${a.stripe_subscription}`, new URLSearchParams({ cancel_at_period_end: 'false' }));
  if (!r.ok) {
    await alerteAdmin(env, `Stripe : réactivation refusée (${resumeErreur(r)}) pour ${masquer(u.email)}`, u.email);
    return rep({ ok: false, erreur: 'carte_indisponible' }, 502);
  }
  u.abonnement = { ...a, statut: 'actif', renouvellement: true, reactive_le: iso(), maj_evt: Math.floor(Date.now() / 1000) };
  delete u.abonnement.resiliation;
  historique(u, { renouvellement: 'reactive' });
  await ecrire(env, u);
  const lang = u.lang === 'en' ? 'en' : 'fr';
  await envoyerMail(env, u.email, mailReactivation({ lang, formule: a.formule, montant: a.montant, prochaine: a.fin_periode, lien: await lienResiliation(env, u), site: site(env) }));
  await alerteAdmin(env, `🔁 renouvellement RÉACTIVÉ : ${masquer(u.email)} · prochain prélèvement le ${jj(a.fin_periode)}`, u.email);
  return rep({ ok: true, prochaine: a.fin_periode });
}
// compte supprimé par son titulaire : l'abonnement Stripe s'arrête tout de suite (plus aucun prélèvement)
export async function arreterSiSuppression(env, u) {
  const a = (u && u.abonnement) || {};
  if (!a.stripe_subscription || a.statut === 'annule') return false;
  const r = await appelStripe(env, `subscriptions/${a.stripe_subscription}`, null, 'DELETE');
  try { await env.COFFRE.delete(`comptes/abonnements/${a.stripe_subscription}.json`); } catch (e) { /* rien */ }
  await alerteAdmin(env, `🔁 compte supprimé avec un abonnement Stripe : ${masquer(u.email)} · ${r.ok ? 'abonnement arrêté' : `ARRÊT REFUSÉ (${resumeErreur(r)}) : à arrêter dans le Dashboard`}`, u.email);
  return r.ok;
}

// ── pages /compte/resilier et /compte/carte (HTML du serveur, sans script) ─────────────────────────────────────────
const T = {
  fr: { titre: 'Résilier mon abonnement', h_moi: 'Mon abonnement Plus', formule: 'Formule', montant: 'Prix de chaque période', prochaine: 'Prochain prélèvement prévu le',
    acces: 'Accès Plus payé jusqu’au', statut: 'Statut', effet: 'Ce qui se passe si tu résilies :',
    effets: (d) => [`Aucun nouveau prélèvement ne sera fait.`, `Ton accès Plus reste ouvert jusqu’au ${d} (fin de la période déjà payée), puis s’arrête.`,
      'La période en cours n’est pas remboursée.', 'La résiliation est gratuite. Un e-mail te confirme la demande et la date de prise d’effet.',
      'Tu peux changer d’avis et réactiver le renouvellement depuis « Mon compte » avant cette date.'],
    effets_echec: (d) => ['Le paiement en échec n’est plus réessayé : aucun prélèvement ne sera fait.', `Ton accès Plus reste ouvert jusqu’au ${d}, puis s’arrête.`,
      'La résiliation est gratuite. Un e-mail te confirme la demande.'],
    resilier: 'Résilier', garder: 'Garder mon abonnement', conf_t: 'Confirmer la résiliation ?',
    conf_txt: (f, d) => `Tu résilies ton abonnement Plus ${f}. Il prendra fin le ${d} ; aucun nouveau prélèvement ne sera fait.`, confirmer: 'Confirmer la résiliation',
    fait_t: 'Résiliation enregistrée', fait_txt: (d) => `C’est fait : aucun nouveau prélèvement. Ton accès Plus reste ouvert jusqu’au ${d}.`,
    fait_mail: 'Un e-mail de confirmation (accusé de réception) vient de partir à l’adresse de ton compte.', fait_mail_ko: 'L’e-mail de confirmation n’a pas pu partir : garde cette page (copie d’écran) ou écris à support@gamesetalgo.com.',
    fait_stripe_ko: 'Ta demande est enregistrée à cette date ; elle est transmise à notre prestataire de paiement.',
    aucun: 'Aucun renouvellement automatique n’est actif sur ce compte : il n’y a rien à résilier.', deja: (d) => `Ton abonnement est déjà résilié : aucun nouveau prélèvement, accès Plus jusqu’au ${d}.`,
    reactiver_txt: 'Changé d’avis ? Le bouton « Réactiver le renouvellement » est dans « Mon compte ».', connecte_t: 'Identifie-toi pour résilier',
    connecte_txt: 'Pour retrouver ton abonnement, connecte-toi à ton compte, ou reçois un lien de résiliation à l’adresse e-mail du compte (aucun mot de passe demandé).',
    connexion: 'Me connecter', email: 'Adresse e-mail du compte', envoyer: 'Recevoir le lien de résiliation',
    envoye: 'Si un abonnement avec renouvellement automatique existe pour cette adresse, un lien de résiliation vient d’y être envoyé (valable 400 jours). Pense à regarder les indésirables.',
    refuse: 'Demande refusée : recharge la page et recommence.', retour: 'Retour à Game Set Algo', aide: 'Une question ? support@gamesetalgo.com',
    carte_ko: 'La mise à jour de la carte n’est pas disponible pour le moment. Écris à support@gamesetalgo.com : on t’envoie un lien de paiement.', carte_t: 'Mettre à jour ma carte' },
  en: { titre: 'Cancel my subscription', h_moi: 'My Plus subscription', formule: 'Plan', montant: 'Price of each period', prochaine: 'Next payment scheduled on',
    acces: 'Plus access paid until', statut: 'Status', effet: 'What happens if you cancel:',
    effets: (d) => ['No further payment will be taken.', `Your Plus access stays open until ${d} (end of the period already paid), then stops.`,
      'The current period is not refunded.', 'Cancelling is free. An email confirms your request and the date it takes effect.',
      'You can change your mind and reactivate renewal from "My account" before that date.'],
    effets_echec: (d) => ['The failed payment is no longer retried: no payment will be taken.', `Your Plus access stays open until ${d}, then stops.`,
      'Cancelling is free. An email confirms your request.'],
    resilier: 'Cancel', garder: 'Keep my subscription', conf_t: 'Confirm cancellation?',
    conf_txt: (f, d) => `You are cancelling your Plus subscription (${f}). It will end on ${d}; no further payment will be taken.`, confirmer: 'Confirm cancellation',
    fait_t: 'Cancellation recorded', fait_txt: (d) => `Done: no further payment. Your Plus access stays open until ${d}.`,
    fait_mail: 'A confirmation email (acknowledgement of receipt) has just been sent to your account address.', fait_mail_ko: 'The confirmation email could not be sent: keep this page (screenshot) or write to support@gamesetalgo.com.',
    fait_stripe_ko: 'Your request is recorded as of today; it is being passed on to our payment provider.',
    aucun: 'No automatic renewal is active on this account: there is nothing to cancel.', deja: (d) => `Your subscription is already cancelled: no further payment, Plus access until ${d}.`,
    reactiver_txt: 'Changed your mind? The "Reactivate renewal" button is in "My account".', connecte_t: 'Identify yourself to cancel',
    connecte_txt: 'To find your subscription, log in to your account, or receive a cancellation link at the account email address (no password needed).',
    connexion: 'Log in', email: 'Account email address', envoyer: 'Get the cancellation link',
    envoye: 'If a subscription with automatic renewal exists for this address, a cancellation link has just been sent to it (valid for 400 days). Check your spam folder.',
    refuse: 'Request refused: reload the page and try again.', retour: 'Back to Game Set Algo', aide: 'A question? support@gamesetalgo.com',
    carte_ko: 'Card update is not available right now. Write to support@gamesetalgo.com and we will send you a payment link.', carte_t: 'Update my card' } };
const ENTETES_PAGE = { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'private, no-store', 'X-Robots-Tag': 'noindex', 'X-Frame-Options': 'DENY',
  'Referrer-Policy': 'no-referrer', 'X-Content-Type-Options': 'nosniff',
  'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'" };
function page(lang, titre, corps, status = 200) {
  const L = T[lang];
  return new Response(`<!doctype html><html lang="${lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>${ESC(titre)} · Game Set Algo</title><style>body{margin:0;background:#0E0A24;color:#F4F1FF;font:16px/1.55 system-ui,Arial,sans-serif}main{max-width:560px;margin:0 auto;padding:22px 16px}
.c{background:#1B1342;border:1px solid #3A2F6E;border-radius:18px;padding:22px 20px;margin:14px 0}h1{font-size:24px;margin:0 0 12px}.m{color:#ABA3D6;font-size:14px}
dl{margin:0 0 12px}dt{color:#ABA3D6;font-size:13px;margin-top:8px}dd{margin:0;font-weight:700}ul{padding-left:20px}li{margin:4px 0}
button,.b{display:inline-block;font:inherit;font-weight:700;padding:12px 20px;border-radius:999px;border:0;background:#FF4FAE;color:#fff;text-decoration:none;cursor:pointer;margin:6px 6px 0 0}
.b2{background:transparent;border:1px solid #3A2F6E;color:#F4F1FF}input{font:inherit;padding:10px;border-radius:10px;border:1px solid #3A2F6E;background:#0E0A24;color:#F4F1FF;width:100%;box-sizing:border-box;margin:6px 0}
.ok{color:#45F0A0;font-weight:700}a{color:#2EE6FF}</style></head><body><main><p style="font-weight:900;letter-spacing:2px">● GAME SET ALGO</p><div class="c"><h1>${ESC(titre)}</h1>${corps}</div>
<p class="m"><a href="${lang === 'en' ? '/?lang=en' : '/'}">${ESC(L.retour)}</a> · ${ESC(L.aide)} · <a href="/#cgv">${lang === 'en' ? 'Terms of sale' : 'Conditions de vente'}</a></p></main></body></html>`, { status, headers: ENTETES_PAGE });
}
const recap = (L, lang, u) => {
  const a = u.abonnement, acc = (u.acces || {}).jusqu_au;
  return `<dl><dt>${ESC(L.formule)}</dt><dd>${ESC(LIBF[lang][a.formule] || a.formule)} · ${ESC(RYTHME[lang][a.formule] || '')}</dd><dt>${ESC(L.montant)}</dt><dd>${ESC(prix(a.montant || 0, lang === 'fr'))}</dd>`
    + (a.renouvellement && a.fin_periode ? `<dt>${ESC(L.prochaine)}</dt><dd>${ESC(jj(a.fin_periode))}</dd>` : '')
    + (acc ? `<dt>${ESC(L.acces)}</dt><dd>${ESC(jj(acc))}</dd>` : '') + `<dt>${ESC(L.statut)}</dt><dd>${ESC(lang === 'fr' ? (STATUTS[a.statut] || a.statut) : String(a.statut || '').replace(/_/g, ' '))}</dd></dl>`;
};
const champs = (o) => Object.entries(o).filter(([, v]) => v != null && v !== '').map(([k, v]) => `<input type="hidden" name="${ESC(k)}" value="${ESC(v)}">`).join('');
async function jetonForm(env, u) { return signer(env, `resil-form|${u.id}|${(u.abonnement || {}).stripe_subscription || ''}`); }
// identification : session du site, ou lien signé (paramètre j)
async function qui(req, env, j) {
  const s = await utilisateur(req, env);
  if (s) return { u: s, via: 'site', j: null };
  const u = j ? await lireJetonResiliation(env, j) : null;
  return u ? { u, via: 'lien', j } : { u: null, via: null, j: null };
}
export async function pageRenouvellement(req, env, url) {
  if (!env.COFFRE || !env.CLE_PRIVEE || String(env.CLE_PRIVEE).length < 24) return new Response('Page introuvable.', { status: 404 });
  let f = null;
  if (req.method === 'POST') {
    if (!memeOrigine(req)) return new Response('origine', { status: 403 });
    const t = await req.text();
    if (t.length > 4000) return new Response('requete', { status: 400 });
    f = new URLSearchParams(t);
  } else if (req.method !== 'GET' && req.method !== 'HEAD') return new Response(null, { status: 405 });
  const j = (f && f.get('j')) || url.searchParams.get('j') || '';
  const { u, via } = await qui(req, env, j);
  const lang = ((f && f.get('lang')) || url.searchParams.get('lang') || (u && u.lang)) === 'en' ? 'en' : 'fr', L = T[lang];
  if (url.pathname === '/compte/carte') return pageCarte(env, u, lang);
  if (!u) {
    if (f && f.get('action') === 'lien') { await envoyerLienResiliation(env, f.get('email')); return page(lang, L.titre, `<p class="ok">${ESC(L.envoye)}</p>`); }
    const suite = encodeURIComponent('/compte/resilier' + (lang === 'en' ? '?lang=en' : ''));
    return page(lang, L.connecte_t, `<p>${ESC(L.connecte_txt)}</p><p><a class="b" href="/?suite=${suite}&amp;compte=connexion${lang === 'en' ? '&amp;lang=en' : ''}">${ESC(L.connexion)}</a></p>
<form method="post" action="/compte/resilier">${champs({ action: 'lien', lang })}<label for="e">${ESC(L.email)}</label><input id="e" name="email" type="email" autocomplete="email" required><button type="submit" class="b2">${ESC(L.envoyer)}</button></form>`);
  }
  const a = u.abonnement || {}, acces = (u.acces || {}).jusqu_au || a.fin_periode;
  if (!renouvellementActif(u)) {
    if (f && f.get('etape') === 'valider' && a.resiliation && a.resiliation.le) return page(lang, L.fait_t, `<p class="ok">${ESC(L.fait_txt(jj(a.resiliation.effet || acces)))}</p>`);
    const corps = a.statut === 'resiliation_programmee' ? `<p>${ESC(L.deja(jj((a.resiliation && a.resiliation.effet) || acces)))}</p>${reactivable(a) ? `<p class="m">${ESC(L.reactiver_txt)}</p>` : ''}` : `<p>${ESC(L.aucun)}</p>`;
    return page(lang, L.titre, (a.stripe_subscription ? recap(L, lang, u) : '') + corps);
  }
  const base_ = { j: via === 'lien' ? j : null, lang, c: await jetonForm(env, u) };
  const etape = f ? f.get('etape') : null;
  if (f && !egal(f.get('c') || '', base_.c)) return page(lang, L.titre, `<p>${ESC(L.refuse)}</p>`, 403);
  const lienRetour = `<a class="b b2" href="${lang === 'en' ? '/?lang=en' : '/'}">${ESC(L.garder)}</a>`;
  if (etape === 'valider') {                                                        // clic 3 : la résiliation
    const r = await resilierRenouvellement(env, u, via);
    if (!r.ok) return page(lang, L.titre, `<p>${ESC(L.aucun)}</p>`);
    return page(lang, L.fait_t, `<p class="ok">${ESC(L.fait_txt(jj(r.effet)))}</p><p>${ESC(r.mail ? L.fait_mail : L.fait_mail_ko)}</p>${r.stripe ? '' : `<p class="m">${ESC(L.fait_stripe_ko)}</p>`}${r.immediate ? '' : `<p class="m">${ESC(L.reactiver_txt)}</p>`}`);
  }
  if (etape === 'confirmer') {                                                      // clic 2 → confirmation
    return page(lang, L.conf_t, `<p>${ESC(L.conf_txt(LIBF[lang][a.formule] || a.formule, jj(acces)))}</p>
<form method="post" action="/compte/resilier">${champs({ ...base_, etape: 'valider' })}<button type="submit" id="valider">${ESC(L.confirmer)}</button>${lienRetour}</form>`);
  }
  // arrivée (après le clic 1 dans « Mon compte », ou depuis le lien d'un e-mail) : récapitulatif et conséquences
  const eff = a.statut === 'echec' ? L.effets_echec(jj(acces)) : L.effets(jj(acces));
  return page(lang, L.titre, recap(L, lang, u) + `<p><b>${ESC(L.effet)}</b></p><ul>${eff.map((x) => `<li>${ESC(x)}</li>`).join('')}</ul>
<form method="post" action="/compte/resilier">${champs({ ...base_, etape: 'confirmer' })}<button type="submit" id="resilier">${ESC(L.resilier)}</button>${lienRetour}</form>`);
}
// lien de résiliation demandé depuis la page, sans être connecté : envoyé SEULEMENT à l'adresse du compte, s'il a un
// renouvellement actif ; même réponse dans tous les cas (rien n'est révélé) ; une fois par 10 minutes et par compte
async function envoyerLienResiliation(env, email) {
  const e = normaliser(email);
  if (!e) return false;
  const u = await lire(env, await idCompte(e));
  if (!u || u.desactive || !renouvellementActif(u)) return false;
  if (u.lien_resil_le && Date.now() - Date.parse(u.lien_resil_le) < LIEN_RESIL_MIN * 60e3) return false;
  u.lien_resil_le = iso();
  await ecrire(env, u);
  const lang = u.lang === 'en' ? 'en' : 'fr', fr = lang === 'fr', lien = await lienResiliation(env, u);
  const sujet = fr ? 'Ton lien pour résilier ton abonnement Plus' : 'Your link to cancel your Plus subscription';
  const m = await envoyerMail(env, u.email, { sujet, texte: `${sujet}\n${lien}`,
    html: cadreMail({ lang, surtitre: fr ? 'Résiliation' : 'Cancellation', titre: sujet, site: site(env),
      corps: MAIL_P(ESC(fr ? 'Tu as demandé un lien pour résilier ton abonnement Plus. Ce lien ouvre directement la page de résiliation (3 clics, gratuit).' : 'You asked for a link to cancel your Plus subscription. It opens the cancellation page directly (3 clicks, free).')),
      bouton: { lib: fr ? 'Résilier mon abonnement' : 'Cancel my subscription', url: lien }, pied: [ESC(fr ? 'Pas toi ? Ignore cet e-mail : rien ne change.' : 'Not you? Ignore this email: nothing changes.')] }) });
  return !!m.ok;
}
// mise à jour de la carte : session du portail client Stripe (à activer dans le Dashboard), puis retour sur le site
async function pageCarte(env, u, lang) {
  const L = T[lang], a = (u && u.abonnement) || {};
  if (!u) return page(lang, L.carte_t, `<p>${ESC(L.connecte_txt)}</p><p><a class="b" href="/?compte=connexion">${ESC(L.connexion)}</a></p>`);
  if (!idOk(a.stripe_customer, 'cus')) return page(lang, L.carte_t, `<p>${ESC(L.carte_ko)}</p>`);
  const r = await appelStripe(env, 'billing_portal/sessions', new URLSearchParams({ customer: a.stripe_customer, return_url: `${site(env)}/#plus`, locale: lang }));
  if (r.ok && /^https:\/\/billing\.stripe\.com\//.test(String(r.o.url || ''))) return new Response(null, { status: 303, headers: { Location: r.o.url, 'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer' } });
  await alerteAdmin(env, `Stripe : portail client indisponible (${resumeErreur(r)}) pour ${masquer(u.email)} · activer le portail dans le Dashboard`, u.email);
  return page(lang, L.carte_t, `<p>${ESC(L.carte_ko)}</p>`);
}

// ── 4. le matin : rappels avant échéance, résiliations à relancer, échéances dépassées ─────────────────────────────
export async function quotidienRenouvellement(env, maintenant = Date.now()) {
  const n = { rappels: 0, relances: 0, rattrapes: 0, alertes: 0 };
  if (!env || !env.COFFRE) return n;
  let curseur;
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      const u = await lire(env, o.key.slice('comptes/u/'.length, -5));
      const a = (u && u.abonnement) || null;
      if (!a || !a.stripe_subscription || u.desactive) continue;
      try {
        if (a.resiliation_a_relancer) n.relances += await relancerResiliation(env, u);
        else if (renouvellementActif(u)) {                                         // actif, ou en échec (Stripe réessaie)
          if (a.statut === 'actif' && await rappelEcheance(env, u, maintenant)) n.rappels++;
          const fin = Date.parse(a.fin_periode || 0);
          if (fin && fin + ECHEANCE_RETARD_H * 3600e3 < maintenant) { const x = await controlerEcheance(env, u); n.rattrapes += x === 'rattrape' ? 1 : 0; n.alertes += x === 'alerte' ? 1 : 0; }
        }
      } catch (e) { /* le lendemain */ }
    }
    curseur = l.truncated ? l.cursor : undefined;
  } while (curseur);
  return n;
}
async function rappelEcheance(env, u, maintenant) {
  const a = u.abonnement, J = joursRappel(a.formule), fin = Date.parse(a.fin_periode || 0);
  if (!J || !fin) return false;
  const reste = fin - maintenant;
  if (reste <= 0 || reste > J * 86400e3) return false;
  const marque = `comptes/rappels_renouvellement/${a.stripe_subscription}_${String(a.fin_periode).slice(0, 10)}.json`;
  if (await lireJson(env, marque)) return false;                                   // un seul rappel par échéance
  const lang = u.lang === 'en' ? 'en' : 'fr';
  const m = await envoyerMail(env, u.email, mailRappel({ lang, formule: a.formule, montant: a.montant, echeance: a.fin_periode, lien: await lienResiliation(env, u), site: site(env) }));
  if (!m.ok) return false;                                                         // réessayé demain
  await poser(env, marque, { le: iso(maintenant), compte: u.id, formule: a.formule, echeance: a.fin_periode });
  u.abonnement = { ...a, rappel: { echeance: a.fin_periode, le: iso(maintenant) } };
  await ecrire(env, u);
  return true;
}
async function relancerResiliation(env, u) {
  const a = u.abonnement, imm = !!(a.resiliation && a.resiliation.immediate);
  const r = imm ? await appelStripe(env, `subscriptions/${a.stripe_subscription}`, null, 'DELETE')
    : await appelStripe(env, `subscriptions/${a.stripe_subscription}`, new URLSearchParams({ cancel_at_period_end: 'true' }));
  if (!r.ok && r.status !== 404) return 0;
  u.abonnement = { ...a, resiliation: { ...(a.resiliation || {}), stripe_ok: true, relancee_le: iso() } };
  delete u.abonnement.resiliation_a_relancer;
  await ecrire(env, u);
  await alerteAdmin(env, `🔁 résiliation transmise à Stripe au second essai : ${masquer(u.email)}`, u.email);
  return 1;
}
// échéance dépassée sans facture reçue : on demande à Stripe (lecture avec la clé secrète : sûre). Rien n'est ouvert sans
// une facture « paid » de cycle, au bon montant (facturePayee revérifie tout).
async function controlerEcheance(env, u) {
  const a = u.abonnement;
  const r = await appelStripe(env, `subscriptions/${a.stripe_subscription}?expand%5B%5D=latest_invoice`, null, 'GET');
  const inv = r.ok && r.o.latest_invoice && typeof r.o.latest_invoice === 'object' ? r.o.latest_invoice : null;
  if (inv && inv.status === 'paid' && inv.billing_reason === 'subscription_cycle') {
    const x = await facturePayee(env, null, { ...inv, parent: inv.parent || { subscription_details: { subscription: a.stripe_subscription, metadata: { compte: u.id } } } }, true);
    if (x.prolonge) return 'rattrape';
  }
  if (r.ok && r.o && ['canceled', 'unpaid', 'incomplete_expired', 'past_due'].includes(String(r.o.status || ''))) {
    await majAbonnement(env, null, r.o, false, 0);
    return 'statut';
  }
  const u2 = (await lire(env, u.id)) || u, a2 = u2.abonnement;
  if (a2.alerte_echeance === a2.fin_periode) return 'deja';
  u2.abonnement = { ...a2, alerte_echeance: a2.fin_periode };
  await ecrire(env, u2);
  await alerteAdmin(env, `🔁 échéance du ${jj(a2.fin_periode)} dépassée sans paiement reçu : ${masquer(u2.email)} · vérifier dans Stripe que l'endpoint reçoit invoice.paid et invoice.payment_failed`, u2.email);
  return 'alerte';
}

// ── 5. administration (carte « 🔁 Renouvellements ») : adresses masquées ────────────────────────────────────────────
export async function statsRenouvellements(env, maintenant = Date.now()) {
  const out = { actifs: { mois: 0, trimestre: 0, annee: 0 }, resilies_fin_periode: 0, echecs: 0, arretes: 0, test: 0, prochains: [], resilies: [], en_echec: [] };
  let curseur;
  do {
    const l = await env.COFFRE.list({ prefix: 'comptes/u/', cursor: curseur, limit: 1000 });
    for (const o of l.objects || []) {
      const u = await lire(env, o.key.slice('comptes/u/'.length, -5)), a = (u && u.abonnement) || null;
      if (!a || !a.stripe_subscription) continue;
      if (a.test) out.test++;
      const ligne = { email: masquer(u.email), formule: a.formule, montant: a.montant ?? null, date: a.fin_periode || null, test: !!a.test };
      if (renouvellementActif(u)) {
        if (a.formule in out.actifs) out.actifs[a.formule]++;
        if (a.statut === 'echec') { out.echecs++; out.en_echec.push({ ...ligne, acces: (u.acces || {}).jusqu_au || null }); }
        else if (Date.parse(a.fin_periode || 0) > maintenant) out.prochains.push(ligne);
      } else if (a.statut === 'resiliation_programmee') { out.resilies_fin_periode++; out.resilies.push({ ...ligne, date: (a.resiliation && a.resiliation.effet) || a.fin_periode || null }); }
      else if (a.statut === 'annule') out.arretes++;
    }
    curseur = l.truncated ? l.cursor : undefined;
  } while (curseur);
  out.prochains.sort((x, y) => String(x.date).localeCompare(String(y.date)));
  out.prochains = out.prochains.slice(0, 30);
  return out;
}

// ── e-mails (cadre commun du site ; aucune cote, aucune promesse de gain) ──────────────────────────────────────────
const boite = (L) => MAIL_BOITE(L.map(ESC));
export function mailRenouvellementRecu({ lang = 'fr', formule, montant, du, au, prochaine, lien, site: s_, facture = '' }) {
  const fr = lang !== 'en', sujet = fr ? 'Ton abonnement Plus est renouvelé' : 'Your Plus subscription has renewed';
  const L = fr ? [`Formule : ${LIBF.fr[formule]} (${RYTHME.fr[formule]})`, `Montant prélevé : ${prix(montant, true)}`, `Période : du ${jj(du)} au ${jj(au)}`, ...(prochaine ? [`Prochain prélèvement : le ${jj(prochaine)}`] : [])]
    : [`Plan: ${LIBF.en[formule]} (${RYTHME.en[formule]})`, `Amount charged: ${prix(montant, false)}`, `Period: ${jj(du)} to ${jj(au)}`, ...(prochaine ? [`Next payment: ${jj(prochaine)}`] : [])];
  const html = cadreMail({ lang, surtitre: fr ? 'Reçu de paiement' : 'Payment receipt', titre: sujet + ' 🔁', site: s_,
    corps: MAIL_P(ESC(fr ? 'Merci ! Le prélèvement automatique est passé : ton accès Plus continue sans interruption.' : 'Thank you! The automatic payment went through: your Plus access continues without interruption.'))
      + MAIL_VEDETTE(fr ? 'Accès ouvert jusqu’au' : 'Access open until', ESC(jj(au)), '') + boite(L)
      + MAIL_P(ESC(fr ? 'Résiliable à tout moment en 3 clics, avec effet à la fin de la période payée :' : 'Cancel any time in 3 clicks, effective at the end of the paid period:')) + MAIL_P(`<a href="${ESC(lien)}" style="color:#2EE6FF">${ESC(fr ? 'Résilier mon abonnement' : 'Cancel my subscription')}</a>`),
    bouton: { lib: fr ? 'Voir les matchs du jour' : 'See today’s matches', url: s_ + '/' },
    apres: facture ? `<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td bgcolor="#FFFFFF" style="background:#FFFFFF;border-radius:14px;padding:6px 12px">${facture}</td></tr></table>` : '' });
  return { sujet: `${sujet} · Game Set Algo`, html, texte: [sujet + '.', ...L, `${fr ? 'Résilier' : 'Cancel'} : ${lien}`].join('\n') };
}
export function mailEchec({ lang = 'fr', formule, montant, jusqu, prochain, lienCarte: lc, lien, site: s_ }) {
  const fr = lang !== 'en', sujet = fr ? 'Ton paiement Plus n’est pas passé' : 'Your Plus payment did not go through';
  const t = fr ? [`Le prélèvement de ${prix(montant || 0, true)} pour ton abonnement Plus (${LIBF.fr[formule] || formule}) a été refusé (carte expirée, plafond, opposition…).`,
    `Ton accès Plus reste ouvert jusqu’au ${jj(jusqu)}.${prochain ? ` Un nouvel essai est prévu le ${jj(prochain)}.` : ''} Si aucun paiement n’aboutit, l’abonnement s’arrête, sans frais ni pénalité, et l’accès se ferme au plus tard 3 jours après cette date.`,
    'Pour continuer, mets ta carte à jour en un clic (page sécurisée de Stripe) :']
    : [`The ${prix(montant || 0, false)} payment for your Plus subscription (${LIBF.en[formule] || formule}) was declined (expired card, limit, block…).`,
      `Your Plus access stays open until ${jj(jusqu)}.${prochain ? ` Another attempt is scheduled on ${jj(prochain)}.` : ''} If no payment succeeds, the subscription stops, with no fee or penalty, and access closes at the latest 3 days after that date.`,
      'To continue, update your card in one click (Stripe secure page):'];
  const html = cadreMail({ lang, surtitre: fr ? 'Paiement en échec' : 'Payment failed', titre: sujet, site: s_, corps: t.map((x) => MAIL_P(ESC(x))).join(''),
    bouton: { lib: fr ? 'Mettre à jour ma carte' : 'Update my card', url: lc },
    pied: [`${ESC(fr ? 'Tu préfères arrêter ? Résilier :' : 'Prefer to stop? Cancel:')} <a href="${ESC(lien)}" style="color:#ABA3D6">${ESC(fr ? 'résilier mon abonnement' : 'cancel my subscription')}</a>`] });
  return { sujet: `${sujet} · Game Set Algo`, html, texte: [...t, lc, `${fr ? 'Résilier' : 'Cancel'} : ${lien}`].join('\n') };
}
export function mailResiliation({ lang = 'fr', formule, le, effet, site: s_, reactivable: re = true }) {
  const fr = lang !== 'en', sujet = fr ? `Résiliation enregistrée : ton abonnement Plus s’arrête le ${jj(effet)}` : `Cancellation recorded: your Plus subscription ends on ${jj(effet)}`;
  const L = fr ? [`Abonnement : Plus ${LIBF.fr[formule] || formule}`, `Demande reçue le : ${jj(le)}`, `Prise d’effet : le ${jj(effet)} (fin de la période payée)`, 'Nouveau prélèvement : aucun']
    : [`Subscription: Plus ${LIBF.en[formule] || formule}`, `Request received on: ${jj(le)}`, `Takes effect: ${jj(effet)} (end of the paid period)`, 'Further payment: none'];
  const t = fr ? ['Nous accusons réception de ta demande de résiliation. Elle est gratuite et ne demande rien d’autre de ta part.',
    `Ton accès Plus reste ouvert jusqu’au ${jj(effet)}, puis s’arrête. La période en cours n’est pas remboursée (conditions de vente, article 5 bis).`,
    ...(re ? ['Changé d’avis ? Tu peux réactiver le renouvellement depuis « Mon compte » avant cette date.'] : [])]
    : ['We acknowledge receipt of your cancellation request. It is free and requires nothing else from you.',
      `Your Plus access stays open until ${jj(effet)}, then stops. The current period is not refunded (terms of sale, article 5 bis).`,
      ...(re ? ['Changed your mind? You can reactivate renewal from "My account" before that date.'] : [])];
  const html = cadreMail({ lang, surtitre: fr ? 'Accusé de réception' : 'Acknowledgement of receipt', titre: sujet, site: s_,
    corps: MAIL_P(ESC(t[0])) + boite(L) + t.slice(1).map((x) => MAIL_P(ESC(x))).join(''), bouton: { lib: fr ? 'Ouvrir Game Set Algo' : 'Open Game Set Algo', url: s_ + '/' },
    pied: [ESC(fr ? 'Garde cet e-mail : il confirme ta résiliation et sa date de prise d’effet.' : 'Keep this email: it confirms your cancellation and the date it takes effect.')] });
  return { sujet: `${sujet} · Game Set Algo`, html, texte: [t[0], ...L, ...t.slice(1)].join('\n') };
}
export function mailRappel({ lang = 'fr', formule, montant, echeance, lien, site: s_ }) {
  const fr = lang !== 'en', sujet = fr ? `Ton abonnement Plus se renouvelle le ${jj(echeance)}` : `Your Plus subscription renews on ${jj(echeance)}`;
  const L = fr ? [`Formule : ${LIBF.fr[formule] || formule}`, `Date du prélèvement : le ${jj(echeance)}`, `Montant : ${prix(montant || 0, true)}`, `Nouvelle période : ${LIBF.fr[formule] || formule}`]
    : [`Plan: ${LIBF.en[formule] || formule}`, `Payment date: ${jj(echeance)}`, `Amount: ${prix(montant || 0, false)}`, `New period: ${LIBF.en[formule] || formule}`];
  const t = fr ? ['Petit rappel : ton abonnement Plus se renouvelle automatiquement à la date ci-dessous.',
    `Tu n’as rien à faire pour continuer. Si tu ne souhaites pas le reconduire, tu peux le résilier gratuitement, en 3 clics, avant le ${jj(echeance)} : aucun prélèvement ne sera fait et ton accès restera ouvert jusqu’à la fin de la période payée.`]
    : ['A quick reminder: your Plus subscription renews automatically on the date below.',
      `Nothing to do to continue. If you don't want it renewed, you can cancel it for free, in 3 clicks, before ${jj(echeance)}: no payment will be taken and your access stays open until the end of the paid period.`];
  const html = cadreMail({ lang, surtitre: fr ? 'Rappel avant échéance' : 'Renewal reminder', titre: sujet, site: s_,
    corps: MAIL_P(ESC(t[0])) + boite(L) + MAIL_P(ESC(t[1])), bouton: { lib: fr ? 'Résilier mon abonnement' : 'Cancel my subscription', url: lien },
    pied: [ESC(fr ? 'Ce rappel t’est envoyé avant chaque échéance (Code de la consommation, art. L215-1).' : 'This reminder is sent before each renewal date (French Consumer Code, art. L215-1).')] });
  return { sujet: `${sujet} · Game Set Algo`, html, texte: [t[0], ...L, t[1], `${fr ? 'Résilier' : 'Cancel'} : ${lien}`].join('\n') };
}
export function mailArret({ lang = 'fr', formule, jusqu, site: s_ }) {
  const fr = lang !== 'en', sujet = fr ? 'Ton abonnement Plus est arrêté' : 'Your Plus subscription has stopped';
  const t = fr ? [`Aucun paiement n’a abouti malgré plusieurs essais : ton abonnement Plus (${LIBF.fr[formule] || formule}) est arrêté, sans frais ni pénalité.`,
    `Ton accès Plus payé reste ouvert jusqu’au ${jj(jusqu)}. Tu peux reprendre un accès quand tu veux depuis la section Plus.`]
    : [`No payment succeeded despite several attempts: your Plus subscription (${LIBF.en[formule] || formule}) has stopped, with no fee or penalty.`,
      `Your paid Plus access stays open until ${jj(jusqu)}. You can get access again any time from the Plus section.`];
  return { sujet: `${sujet} · Game Set Algo`, html: cadreMail({ lang, surtitre: fr ? 'Abonnement arrêté' : 'Subscription stopped', titre: sujet, site: s_, corps: t.map((x) => MAIL_P(ESC(x))).join(''),
    bouton: { lib: fr ? 'Ouvrir la section Plus' : 'Open the Plus section', url: s_ + '/#plus' } }), texte: t.join('\n') };
}
export function mailReactivation({ lang = 'fr', formule, montant, prochaine, lien, site: s_ }) {
  const fr = lang !== 'en', sujet = fr ? 'Renouvellement automatique réactivé' : 'Automatic renewal reactivated';
  const t = fr ? `Ton abonnement Plus (${LIBF.fr[formule] || formule}) continue : prochain prélèvement de ${prix(montant || 0, true)} le ${jj(prochaine)}. Résiliable à tout moment en 3 clics.`
    : `Your Plus subscription (${LIBF.en[formule] || formule}) continues: next payment of ${prix(montant || 0, false)} on ${jj(prochaine)}. Cancel any time in 3 clicks.`;
  return { sujet: `${sujet} · Game Set Algo`, html: cadreMail({ lang, surtitre: fr ? 'Abonnement' : 'Subscription', titre: sujet, site: s_, corps: MAIL_FORT(ESC(t)),
    bouton: { lib: fr ? 'Résilier mon abonnement' : 'Cancel my subscription', url: lien } }), texte: `${t}\n${lien}` };
}
