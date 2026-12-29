// Paiement par carte bancaire (Stripe Checkout) — 29/11/2026, paquet 554, Lucas : « j'attends le numéro de SIRET et on
// va pouvoir mettre les factures et paiement avec Stripe » → « Prépare ça ».
//
// Même modèle que le virement : un paiement unique par période (semaine, mois, trimestre, année), RIEN ne se renouvelle
// tout seul, aucune carte n'est gardée par le site. Le prix vient d'ICI (ventes.fixerDemande : tarifs, place fondateur),
// jamais du navigateur. Avant de payer, le client a coché les deux cases « accès immédiat » (renonciation, paquet 403).
//
// 1. POST /compte/api/carte {formule} : compte connecté et confirmé → session Stripe Checkout (paiement unique, carte
//    seulement, Apple Pay / Google Pay compris) → le navigateur part sur la page de paiement de Stripe.
// 2. POST /stripe/webhook : Stripe prévient du paiement (événement signé, vérifié avec STRIPE_WEBHOOK_SECRET, 5 min de
//    tolérance). Le montant et la devise sont revérifiés, puis le paiement suit EXACTEMENT le chemin d'un virement reçu
//    (ventes.virementRecu, moyen « carte ») : accès ouvert, facture numérotée F2026-…, e-mail, alerte. Un même paiement
//    n'est jamais compté deux fois (marqueur paiements/stripe/<session>.json). Remboursement ou litige : alerte à Lucas,
//    rien d'automatique.
//
// Secrets du worker (jamais dans le dépôt) : STRIPE_SECRET_KEY (sk_test_… pour essayer, sk_live_… en vrai) et
// STRIPE_WEBHOOK_SECRET (whsec_…). Sans les deux : pas de bouton carte, le virement reste seul.
import { utilisateur, lire, ecrire, rep, alerteAdmin, masquer, envoyerMail, base, abonne, PASS_OPEN, passOuvert } from './comptes.js';   // 1157 : pass Open
import { TARIFS, fixerDemande, virementRecu, fondateurPerdu, PRODUITS, achatRecu } from './ventes.js';
import { accesEtude, TEXTES_ACHAT, ACHAT_VERSION, mailRenonciationAchat } from './etudes.js';   // 1100 : achats à l'unité
import { creerAbonnementAuto, estEvenementAbonnement, webhookAbonnement } from './renouvellement.js';   // 1107 : renouvellement automatique (option)
import { attributionPaiement, metaSource, sourceDeMeta, sourceValide, noter } from './entonnoir.js';   // 1108 : source du paiement (metadata « source », « post ») et compteurs agrégés

const te = new TextEncoder();
const hex = (u8) => [...u8].map((x) => x.toString(16).padStart(2, '0')).join('');
const LIB = { fr: { semaine: '1 semaine', mois: '1 mois', trimestre: '3 mois', annee: '1 an', pass_open: 'pass Open d’Australie 2027' },
  en: { semaine: '1 week', mois: '1 month', trimestre: '3 months', annee: '1 year', pass_open: 'Australian Open 2027 pass' } };
export const TOLERANCE_S = 300;
export const API_STRIPE = 'https://api.stripe.com/v1/checkout/sessions';
export const STRIPE_VERSION = '2026-11-18.endive';

export const carteActive = (env) => !!(env && /^(sk|rk)_(test|live)_/.test(String(env.STRIPE_SECRET_KEY || '')) && String(env.STRIPE_WEBHOOK_SECRET || '').startsWith('whsec_'));
export const modeTest = (env) => /^(sk|rk)_test_/.test(String((env && env.STRIPE_SECRET_KEY) || ''));
const jourUtc = () => new Date().toISOString().slice(0, 10);
const site = (env) => String(env.SITE_URL || 'https://gamesetalgo.com').replace(/\/$/, '');

function egal(a, b) {
  a = String(a); b = String(b);
  if (a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}
// En-tête Stripe-Signature : « t=<horodatage>,v1=<HMAC-SHA256 hex de "t.corps">[,v1=…] »
export async function verifierSignature(secret, entete, corps, maintenant = Date.now()) {
  let t = null; const v1 = [];
  for (const p of String(entete || '').split(',')) {
    const i = p.indexOf('='), k = p.slice(0, i).trim(), v = p.slice(i + 1).trim();
    if (k === 't') t = v; else if (k === 'v1') v1.push(v);
  }
  if (!secret || !t || !/^\d{1,12}$/.test(t) || !v1.length) return false;
  if (Math.abs(maintenant / 1000 - Number(t)) > TOLERANCE_S) return false;
  const cle = await crypto.subtle.importKey('raw', te.encode(String(secret)), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const attendu = hex(new Uint8Array(await crypto.subtle.sign('HMAC', cle, te.encode(`${t}.${corps}`))));
  return v1.some((x) => egal(x, attendu));
}

// --------------------------------------------------------------------------------------------- 1. départ vers Stripe
export async function creerPaiement(req, env, b) {
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  if (!u.verifie) return rep({ ok: false, erreur: 'non_verifie' }, 403);
  if (!carteActive(env)) return rep({ ok: false, erreur: 'carte_fermee' }, 503);
  const formule = b && b.formule;
  const pass = formule === 'pass_open';                             // 1157 : le pass Open d'Australie (prix et dates fixes)
  if (!(formule in TARIFS) && !pass) return rep({ ok: false, erreur: 'formule' }, 400);
  if (!(u.acces_immediat && u.acces_immediat.le)) return rep({ ok: false, erreur: 'sans_renonciation' }, 400);
  if (pass && !passOuvert()) return rep({ ok: false, erreur: 'pass_ferme' }, 400);
  // un accès PAYÉ (ou illimité) en cours : le pass n'apporterait rien ; les 3 jours offerts à l'inscription ne comptent pas
  if (pass && abonne(u) && ((u.acces || {}).paye || ['illimite', 'admin'].includes((u.acces || {}).formule))) return rep({ ok: false, erreur: 'deja_plus' }, 409);
  const d = pass ? { montant: PASS_OPEN.prix, fondateur: false } : await fixerDemande(env, u, formule);   // prix du serveur
  const lang = b.lang === 'en' ? 'en' : 'fr', cents = Math.round(d.montant * 100);
  // 1107 (21/12/2026, Lucas : « le renouvellement automatique ») : case « Renouveler automatiquement » cochée → Checkout en
  // mode abonnement (renouvellement.js), au MÊME prix du serveur. Case absente : rien ne change ci-dessous (paiement unique).
  const src = attributionPaiement(req, u);                          // 1108 : lien marqué (cookie, 30 j), sinon la source du compte
  d.source = src;                                                    // 1108 : relue par creerAbonnementAuto (metadata de l'abonnement)
  if (b.renouveler === true && !pass) return creerAbonnementAuto(env, u, formule, d, lang);   // 1157 : jamais pour le pass
  const p = new URLSearchParams();
  p.set('mode', 'payment');
  // 614 : depuis la version d'API 2026-11-18.endive (celle du compte), Stripe refuse payment_method_types sur une session
  // Checkout (400) : la carte seule passe par allowed_payment_method_types. Version d'API fixée ci-dessous (STRIPE_VERSION)
  // pour qu'un changement de version par défaut du compte ne casse plus le paiement.
  p.set('allowed_payment_method_types[0]', 'card');
  p.set('customer_email', u.email);
  p.set('client_reference_id', u.id);
  p.set('locale', lang);
  p.set('line_items[0][quantity]', '1');
  p.set('line_items[0][price_data][currency]', 'eur');
  p.set('line_items[0][price_data][unit_amount]', String(cents));
  p.set('line_items[0][price_data][product_data][name]', `${lang === 'en' ? 'Game Set Algo Plus access' : 'Accès Plus Game Set Algo'}, ${LIB[lang][formule]}${d.fondateur ? (lang === 'en' ? ' (founder price)' : ' (tarif fondateur)') : ''}`);
  const meta = { compte: u.id, formule, montant: d.montant.toFixed(2), fondateur: d.fondateur ? '1' : '0', ...metaSource(src) };   // 1108 : + source, post
  for (const [k, v] of Object.entries(meta)) { p.set(`metadata[${k}]`, v); p.set(`payment_intent_data[metadata][${k}]`, v); }
  p.set('payment_intent_data[description]', `Game Set Algo Plus ${formule} ${u.id.slice(0, 6).toUpperCase()}`);
  p.set('success_url', `${site(env)}/?paiement=ok#plus`);
  p.set('cancel_url', `${site(env)}/?paiement=annule#plus`);
  p.set('expires_at', String(Math.floor(Date.now() / 1000) + 3600));
  let s = null;
  try {
    const r = await fetch(API_STRIPE, { method: 'POST', body: p.toString(),
      headers: { Authorization: `Bearer ${env.STRIPE_SECRET_KEY}`, 'Content-Type': 'application/x-www-form-urlencoded', 'Stripe-Version': STRIPE_VERSION } });
    s = await r.json().catch(() => null);
    if (!r.ok || !s || !s.url || !s.id) {
      // 614 : le message et le paramètre de Stripe dans l'alerte privée (diagnostic sans ouvrir le Dashboard)
      const er = (s && s.error) || {}, msg = String(er.message || '').replace(/\s+/g, ' ').slice(0, 300);
      await alerteAdmin(env, `Stripe : session refusée (${r.status}${er.code || er.type ? ' · ' + String(er.code || er.type) : ''})${er.param ? ' · paramètre ' + String(er.param).slice(0, 80) : ''}${msg ? ' · « ' + msg + ' »' : ''} pour ${masquer(u.email)}`, u.email);
      return rep({ ok: false, erreur: 'carte_indisponible' }, 502);
    }
  } catch (e) { return rep({ ok: false, erreur: 'carte_indisponible' }, 502); }
  u.carte = { session: s.id, le: new Date().toISOString(), formule, montant: d.montant };
  await ecrire(env, u);
  return rep({ ok: true, url: s.url, test: modeTest(env) });
}

// --------------------------------------------------------------------------------------------- 1 bis. achat à l'unité
// 1100 (20/12/2026, Lucas : « vendre l'étude détaillée Kalshi vs Pinnacle au tennis en PAIEMENT UNIQUE à 19,99 € ») —
// POST /compte/api/achat {produit, demande, renonce, lang} : compte connecté et confirmé, sans accès au produit, LES
// DEUX CASES cochées à chaque achat (même mécanisme que le paquet 403 : textes exacts, version, date et langue gardés sur
// le compte dans u.achats_renonciation[produit], confirmation par e-mail la première fois) → session Stripe Checkout
// au prix du serveur (PRODUITS), metadata.produit pour que le webhook distingue l'achat d'un abonnement.
export async function creerAchat(req, env, b) {
  const u = await utilisateur(req, env);
  if (!u) return rep({ ok: false, erreur: 'connexion' }, 401);
  if (!u.verifie) return rep({ ok: false, erreur: 'non_verifie' }, 403);
  const produit = b && b.produit, P = PRODUITS[produit];
  if (!P) return rep({ ok: false, erreur: 'produit' }, 400);
  if (accesEtude(u).ok) return rep({ ok: false, erreur: 'deja_acces' }, 409);
  if (b.demande !== true || b.renonce !== true) return rep({ ok: false, erreur: 'deux_cases' }, 400);
  if (!carteActive(env)) return rep({ ok: false, erreur: 'carte_fermee' }, 503);
  const lang = b.lang === 'en' ? 'en' : 'fr', maintenant = new Date().toISOString(), cents = Math.round(P.prix * 100);
  u.achats_renonciation = { ...(u.achats_renonciation || {}) };
  const premiere = !u.achats_renonciation[produit];
  u.achats_renonciation[produit] = { le: maintenant, version: ACHAT_VERSION, lang, textes: [...TEXTES_ACHAT[lang]] };
  u.historique = [...(u.historique || []).slice(-19), { le: maintenant, achat_renonciation: produit }];
  const p = new URLSearchParams();
  p.set('mode', 'payment');
  p.set('allowed_payment_method_types[0]', 'card');
  p.set('customer_email', u.email);
  p.set('client_reference_id', u.id);
  p.set('locale', lang);
  p.set('line_items[0][quantity]', '1');
  p.set('line_items[0][price_data][currency]', 'eur');
  p.set('line_items[0][price_data][unit_amount]', String(cents));
  p.set('line_items[0][price_data][product_data][name]', `${P.nom_public[lang]} · Game Set Algo`);
  const meta = { compte: u.id, produit, montant: P.prix.toFixed(2), ...metaSource(attributionPaiement(req, u)) };   // 1108 : + source, post
  for (const [k, v] of Object.entries(meta)) { p.set(`metadata[${k}]`, v); p.set(`payment_intent_data[metadata][${k}]`, v); }
  p.set('payment_intent_data[description]', `Game Set Algo ${produit} ${u.id.slice(0, 6).toUpperCase()}`);
  const page = `${site(env)}${P.page}`, q = lang === 'en' ? 'lang=en&' : '';
  p.set('success_url', `${page}?${q}paiement=ok`);
  p.set('cancel_url', `${page}?${q}paiement=annule`);
  p.set('expires_at', String(Math.floor(Date.now() / 1000) + 3600));
  let s = null;
  try {
    const r = await fetch(API_STRIPE, { method: 'POST', body: p.toString(),
      headers: { Authorization: `Bearer ${env.STRIPE_SECRET_KEY}`, 'Content-Type': 'application/x-www-form-urlencoded', 'Stripe-Version': STRIPE_VERSION } });
    s = await r.json().catch(() => null);
    if (!r.ok || !s || !s.url || !s.id) {
      const er = (s && s.error) || {}, msg = String(er.message || '').replace(/\s+/g, ' ').slice(0, 300);
      await alerteAdmin(env, `Stripe : session d'achat refusée (${r.status}${er.code || er.type ? ' · ' + String(er.code || er.type) : ''})${er.param ? ' · paramètre ' + String(er.param).slice(0, 80) : ''}${msg ? ' · « ' + msg + ' »' : ''} pour ${masquer(u.email)}`, u.email);
      await ecrire(env, u);                                         // les cases cochées restent notées (preuve)
      return rep({ ok: false, erreur: 'carte_indisponible' }, 502);
    }
  } catch (e) { await ecrire(env, u); return rep({ ok: false, erreur: 'carte_indisponible' }, 502); }
  u.achat_en_cours = { session: s.id, le: maintenant, produit, montant: P.prix };
  await ecrire(env, u);
  if (premiere) { try { await envoyerMail(env, u.email, mailRenonciationAchat(u.achats_renonciation[produit], P, base(req, env))); } catch (e) { /* la demande reste notée */ } }
  return rep({ ok: true, url: s.url, test: modeTest(env) });
}

// --------------------------------------------------------------------------------------------- 2. paiement confirmé
const lireJson = async (env, k) => { try { const o = await env.COFFRE.get(k); return o ? JSON.parse(await o.text()) : null; } catch (e) { return null; } };
export async function webhookStripe(req, env) {
  const ok = (o = {}) => new Response(JSON.stringify({ recu: true, ...o }), { status: 200, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
  if (!env.COFFRE || !env.STRIPE_WEBHOOK_SECRET) return new Response(null, { status: 404 });
  const corps = await req.text();
  if (corps.length > 200000 || !(await verifierSignature(env.STRIPE_WEBHOOK_SECRET, req.headers.get('Stripe-Signature'), corps)))
    return new Response('signature', { status: 400 });
  let evt = null;
  try { evt = JSON.parse(corps); } catch (e) { return new Response('json', { status: 400 }); }
  const type = String(evt.type || ''), s = (evt.data && evt.data.object) || {};
  // 1107 : abonnements à renouvellement automatique (session « subscription », factures, statut) — idempotence par
  // événement et par facture ; un événement pas encore activé chez Stripe ne casse rien (renouvellement.js, règle 7)
  if (estEvenementAbonnement(type, s)) return webhookAbonnement(env, req, evt, ok);
  if (type === 'charge.refunded' || type === 'charge.dispute.created') {
    const m = s.metadata || {}, u = m.compte ? await lire(env, m.compte) : null;
    await alerteAdmin(env, `Stripe : ${type === 'charge.refunded' ? 'remboursement' : 'LITIGE ouvert'} ${((s.amount_refunded || s.amount || 0) / 100).toFixed(2).replace('.', ',')} € · ${u ? masquer(u.email) : 'compte inconnu'} · l'accès n'est pas modifié tout seul`, u ? u.email : undefined);
    return ok();
  }
  if (type !== 'checkout.session.completed' && type !== 'checkout.session.async_payment_succeeded') return ok({ ignore: type });
  if (s.payment_status !== 'paid') return ok({ attente: true });
  const marque = `paiements/stripe/${String(s.id || '').replace(/[^A-Za-z0-9_]/g, '').slice(0, 120)}.json`;
  if (!s.id || await lireJson(env, marque)) return ok({ deja: true });
  const m = s.metadata || {}, formule = m.formule, montant = Number(m.montant);
  const u = /^[0-9a-f]{16,128}$/.test(String(m.compte || '')) ? await lire(env, m.compte) : null;
  if (m.produit) return webhookAchat(env, req, s, m, u, marque, ok);   // 1100 : achat à l'unité (jamais l'abonnement)
  const note = async (o) => env.COFFRE.put(marque, JSON.stringify({ session: s.id, le: new Date().toISOString(), test: s.livemode === false,
    montant: Number(s.amount_total || 0) / 100, formule: (formule in TARIFS || formule === 'pass_open') ? formule : null, ...o }),
    { httpMetadata: { contentType: 'application/json' } });
  const passOk = formule === 'pass_open' && Math.round(montant * 100) === Math.round(PASS_OPEN.prix * 100);   // 1157
  if (!u || !(formule in TARIFS || passOk) || !(montant > 0) || s.currency !== 'eur' || Number(s.amount_total) !== Math.round(montant * 100)) {
    await note({ erreur: 'incoherent', compte: m.compte || null });
    await alerteAdmin(env, `Stripe : paiement reçu ${(Number(s.amount_total || 0) / 100).toFixed(2).replace('.', ',')} € mais INCOHÉRENT (compte, formule ou montant) · session ${s.id} · à régler à la main`, u ? u.email : undefined);
    return ok({ erreur: 'incoherent' });
  }
  const r = await virementRecu(env, { compte: u.email, formule, montant: montant.toFixed(2), date: jourUtc(), moyen: 'carte',
    ref_paiement: s.payment_intent || s.id, fondateur: m.fondateur === '1' && !fondateurPerdu(u),
    sans_renonciation: true, confirmer_doublon: true, test_sans_facture: true }, req);
  if (!r.ok && r.erreur === 'numero') return new Response('reessayer', { status: 500 });   // compteur de factures occupé : Stripe renverra
  await note({ compte: u.id, ok: !!r.ok, numero: r.numero || null, erreur: r.ok ? null : r.erreur });
  if (!r.ok) await alerteAdmin(env, `Stripe : paiement reçu ${montant.toFixed(2).replace('.', ',')} € pour ${masquer(u.email)} mais accès NON ouvert (${r.erreur}) · à régler à la main`, u.email);
  else if (u.carte) { const u2 = await lire(env, u.id); if (u2) { delete u2.carte; await ecrire(env, u2); } }
  if (r.ok) await noter(env, 'abo', { src: sourceDeMeta(m) || sourceValide(u.source), formule, mode: 'unique', montant, test: s.livemode === false });   // 1108
  return ok({ ouvert: !!r.ok });
}

// 1100 : achat à l'unité confirmé par Stripe — compte, produit, devise et montant (celui du SERVEUR, au centime)
// revérifiés ; incohérent → rien n'est ouvert, alerte. Le marqueur paiements/stripe/<session>.json garde le produit.
async function webhookAchat(env, req, s, m, u, marque, ok) {
  const P = PRODUITS[m.produit], cents = P ? Math.round(P.prix * 100) : -1;
  const note = async (o) => env.COFFRE.put(marque, JSON.stringify({ session: s.id, le: new Date().toISOString(), test: s.livemode === false,
    montant: Number(s.amount_total || 0) / 100, formule: null, produit: P ? m.produit : null, ...o }),
    { httpMetadata: { contentType: 'application/json' } });
  if (!u || !P || s.currency !== 'eur' || Number(s.amount_total) !== cents || Math.round(Number(m.montant) * 100) !== cents) {
    await note({ erreur: 'incoherent', compte: m.compte || null });
    await alerteAdmin(env, `Stripe : achat reçu ${(Number(s.amount_total || 0) / 100).toFixed(2).replace('.', ',')} € mais INCOHÉRENT (compte, produit ou montant) · session ${s.id} · à régler à la main`, u ? u.email : undefined);
    return ok({ erreur: 'incoherent' });
  }
  const r = await achatRecu(env, { id: u.id, produit: m.produit, montant: P.prix.toFixed(2), date: jourUtc(), moyen: 'carte',
    ref_paiement: s.payment_intent || s.id, test_sans_facture: true }, req);
  if (!r.ok && r.erreur === 'numero') return new Response('reessayer', { status: 500 });   // compteur occupé : Stripe renverra
  await note({ compte: u.id, ok: !!r.ok, numero: r.numero || null, erreur: r.ok ? null : r.erreur, deja: !!r.deja });
  if (!r.ok) await alerteAdmin(env, `Stripe : achat reçu ${P.prix.toFixed(2).replace('.', ',')} € pour ${masquer(u.email)} mais NON ouvert (${r.erreur}) · à régler à la main`, u.email);
  if (r.ok && !r.deja) await noter(env, 'achat', { src: sourceDeMeta(m) || sourceValide(u.source), montant: P.prix, test: s.livemode === false });   // 1108
  return ok({ achat: !!r.ok });
}

// --------------------------------------------------------------------------------------------- 3. administration
// 29/11/2026 (paquet 555, Lucas : « paiements dans l'admin ») — l'état de Stripe (fermé, test, réel, incomplet) et les
// paiements par carte reçus (marqueurs paiements/stripe/), du plus récent au plus ancien, avec le compte et la facture.
export function etatStripe(env) {
  const k = String((env && env.STRIPE_SECRET_KEY) || ''), w = String((env && env.STRIPE_WEBHOOK_SECRET) || '');
  if (!k && !w) return 'ferme';
  if (!carteActive(env)) return 'incomplet';
  return modeTest(env) ? 'test' : 'reel';
}
export async function paiementsCarte(env, n = 100) {
  const cles = []; let cursor;
  do {
    const l = await env.COFFRE.list({ prefix: 'paiements/stripe/', cursor });
    for (const o of l.objects || []) cles.push(o.key);
    cursor = l.truncated ? l.cursor : undefined;
  } while (cursor && cles.length < 2000);
  const L = [];
  for (const k of cles) { const x = await lireJson(env, k); if (x) L.push(x); }
  L.sort((a, b) => String(b.le).localeCompare(String(a.le)));
  const emails = {};
  const out = [];
  for (const x of L.slice(0, n)) {
    if (x.compte && !(x.compte in emails)) { const u = await lire(env, x.compte); emails[x.compte] = u ? u.email : null; }
    out.push({ le: x.le, email: x.compte ? emails[x.compte] : null, montant: x.montant ?? null, formule: x.formule || null,
      numero: x.numero || null, ok: !!x.ok, erreur: x.erreur || null, test: !!x.test, session: x.session, produit: x.produit || null });   // 1100
  }
  const depuis = Date.now() - 30 * 86400e3, reels = L.filter((x) => x.ok && !x.test && Date.parse(x.le) > depuis);
  return { paiements: out, total: L.length, mois: { n: reels.length, montant: Math.round(reels.reduce((a, x) => a + (Number(x.montant) || 0), 0) * 100) / 100 } };
}
