// 1107 (21/12/2026, Lucas : « le RENOUVELLEMENT AUTOMATIQUE des abonnements Plus (prélèvement automatique), par Stripe ») —
// sans case : paiement unique inchangé ; avec case : Checkout « subscription » au prix du serveur ; 1re facture sans
// double accès ; renouvellement = exactement une période ; montant faux refusé ; doublons ignorés (événement et facture) ;
// échec de paiement (e-mail, 3 jours au plus) ; résiliation en 3 clics (cancel_at_period_end, accusé par e-mail, accès
// gardé jusqu'à la fin) ; réactivation ; rappels 1 an à 45 j et 3 mois à 31 j, une seule fois ; échéance rattrapée sans
// invoice.paid ; étude offerte liée à 3 mois / 1 an actifs ; administration (adresses masquées) ; compte supprimé.
// Horloge FIXÉE (réglable) ; bouchons Stripe, R2, Brevo, Telegram ; ne lit que workers/algo et algo/index.html.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

// ── horloge fixée (Date.now ET new Date() sans argument), avancée à la main par les tests ─────────────────────────────
const DEBUT = Date.parse('2026-12-21T10:00:00Z');
let MAINTENANT = DEBUT;
const D0 = Date;
class DateFixe extends D0 {
  constructor(...a) { if (a.length) super(...a); else super(MAINTENANT); }
  static now() { return MAINTENANT; }
}
globalThis.Date = DateFixe;
const JOUR = 86400e3;
const iso = (t) => new D0(t).toISOString();

const { default: worker } = await import('./worker.js');
const { abonne } = await import('./comptes.js');
const { accesEtude } = await import('./etudes.js');
const { rappels } = await import('./ventes.js');
const R = await import('./renouvellement.js');

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com', DEV = 'https://algo.tennis-edge.workers.dev', WH = 'whsec_essai';
const VENDEUR = JSON.stringify({ nom: 'Lucas Test EI', adresse: '1 rue du Court\n50100 Cherbourg', siret: '123 456 789 00012' });
function r2() {
  const m = new Map(), v = new Map();
  return { m,
    get: async (k) => (m.has(k) ? { body: m.get(k), size: m.get(k).length, etag: 'e' + (v.get(k) || 0), text: async () => m.get(k) } : null),
    put: async (k, x, o = {}) => {
      if (o.onlyIf && o.onlyIf.etagMatches && o.onlyIf.etagMatches !== 'e' + (v.get(k) || 0)) return null;
      m.set(k, String(x)); v.set(k, (v.get(k) || 0) + 1); return { key: k };
    },
    delete: async (k) => { m.delete(k); v.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).sort().map((key) => ({ key })), truncated: false }) };
}
// bouchon Stripe : sessions Checkout, abonnements (fin de période calculée comme Stripe : mois civils), portail client
function ajoute(t, interval, count) { const d = new D0(t); if (interval === 'year') d.setUTCFullYear(d.getUTCFullYear() + count); else d.setUTCMonth(d.getUTCMonth() + count); return d.getTime(); }
function monde({ vendeur = true } = {}) {
  const C = r2(), mails = [], sessions = [], appels = [], subs = new Map(), alertes = [];
  globalThis.fetch = async (u, o = {}) => {
    u = String(u);
    if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    if (u.startsWith('https://api.telegram.org/')) { alertes.push(String(o.body)); return new Response('{"ok":true}', { status: 200 }); }
    if (u.startsWith('https://api.stripe.com/v1/')) {
      const chemin = u.slice('https://api.stripe.com/v1/'.length), p = new URLSearchParams(o.body || '');
      appels.push({ methode: o.method || 'GET', chemin, p, auth: o.headers && o.headers.Authorization });
      if (chemin === 'checkout/sessions') {
        const n = sessions.length + 1; sessions.push({ p });
        if (p.get('mode') === 'subscription') subs.set('sub_' + n, { id: 'sub_' + n, status: 'active', cancel_at_period_end: false, customer: 'cus_' + n,
          interval: p.get('line_items[0][price_data][recurring][interval]'), count: Number(p.get('line_items[0][price_data][recurring][interval_count]')), debut: MAINTENANT });
        return new Response(JSON.stringify({ id: 'cs_test_' + n, url: 'https://checkout.stripe.com/c/pay/cs_test_' + n }), { status: 200 });
      }
      const m = /^subscriptions\/(sub_[A-Za-z0-9_]+)/.exec(chemin);
      if (m && subs.has(m[1])) {
        const s = subs.get(m[1]);
        if ((o.method || 'GET') === 'DELETE') s.status = 'canceled';
        if (o.method === 'POST' && p.has('cancel_at_period_end')) s.cancel_at_period_end = p.get('cancel_at_period_end') === 'true';
        const fin = Math.floor(ajoute(s.debut, s.interval, s.count) / 1000);
        return new Response(JSON.stringify({ id: s.id, object: 'subscription', status: s.status, cancel_at_period_end: s.cancel_at_period_end, customer: s.customer,
          items: { data: [{ current_period_end: fin }] }, latest_invoice: s.latest_invoice || 'in_rien', metadata: {} }), { status: 200 });
      }
      if (chemin === 'billing_portal/sessions') return new Response(JSON.stringify({ url: 'https://billing.stripe.com/p/session/test_1' }), { status: 200 });
      return new Response(JSON.stringify({ error: { type: 'invalid_request_error' } }), { status: 404 });
    }
    return new Response('x', { status: 404 });
  };
  const env = { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b', STRIPE_SECRET_KEY: 'sk_test_abc', STRIPE_WEBHOOK_SECRET: WH, TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1' };
  if (vendeur) env.FACTURE_VENDEUR = VENDEUR;
  return { env, C, mails, sessions, appels, subs, alertes };
}
const post = (chemin, corps, h = {}, base = SITE) => new Request(base + chemin, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: base, ...h }, body: JSON.stringify(corps) });
const get = (chemin, h = {}, base = SITE) => new Request(base + chemin, { headers: h });
const form = (champs, h = {}) => new Request(SITE + '/compte/resilier', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded', Origin: SITE, ...h }, body: new URLSearchParams(champs).toString() });
const cookie = (r) => (r.headers.get('Set-Cookie') || '').split(';')[0];
const lienDe = (mail, cle) => new URL(mail.htmlContent.match(/href="([^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get(cle);
const champ = (html, nom) => { const m = new RegExp(`name="${nom}" value="([^"]+)"`).exec(html); return m ? m[1].replace(/&amp;/g, '&') : null; };
async function signe(corps) {
  const t = Math.floor(Date.now() / 1000);
  const k = await crypto.subtle.importKey('raw', new TextEncoder().encode(WH), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const s = [...new Uint8Array(await crypto.subtle.sign('HMAC', k, new TextEncoder().encode(`${t}.${corps}`)))].map((x) => x.toString(16).padStart(2, '0')).join('');
  return `t=${t},v1=${s}`;
}
let NEVT = 0;
async function wh(env, type, objet, id = 'evt_' + (++NEVT), cree = Math.floor(Date.now() / 1000)) {
  const corps = JSON.stringify({ id, type, created: cree, data: { object: objet } });
  const r = await worker.fetch(new Request(SITE + '/stripe/webhook', { method: 'POST', headers: { 'Stripe-Signature': await signe(corps) }, body: corps }), env);
  return { status: r.status, o: r.status === 200 ? await r.json() : null };
}
async function client(W, email) {
  await worker.fetch(post('/compte/api/inscription', { email, mdp: 'motdepasse1' }), W.env);
  return cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(W.mails.at(-1), 'verifier') }), W.env));
}
const moi = async (W, c) => (await (await worker.fetch(get('/compte/api/moi', { Cookie: c }), W.env)).json()).compte;
const compte = (W, c) => { const id = c.split('=')[1].split('.')[0]; return JSON.parse(W.C.m.get(`comptes/u/${id}.json`)); };
const factureCycle = (id, sub, compteId, cents, debut, fin, extra = {}) => ({ id, object: 'invoice', billing_reason: 'subscription_cycle', amount_paid: cents, currency: 'eur', livemode: false,
  parent: { subscription_details: { subscription: sub, metadata: { compte: compteId } } }, lines: { data: [{ period: { start: Math.floor(debut / 1000), end: Math.floor(fin / 1000) } }] }, ...extra });
// souscription complète : compte, deux cases, case « Renouveler automatiquement », paiement confirmé par Stripe
async function souscrire(W, email, formule) {
  const c = await client(W, email);
  await worker.fetch(post('/compte/api/acces_immediat', { demande: true, renonce: true }, { Cookie: c }), W.env);
  const r = await (await worker.fetch(post('/compte/api/carte', { formule, renouveler: true }, { Cookie: c }), W.env)).json();
  assert.equal(r.ok, true, JSON.stringify(r));
  const n = W.sessions.length, p = W.sessions.at(-1).p, meta = {};
  for (const [k, v] of p) { const m = /^metadata\[(.+)\]$/.exec(k); if (m) meta[m[1]] = v; }
  const cents = Number(p.get('line_items[0][price_data][unit_amount]'));
  const e = await wh(W.env, 'checkout.session.completed', { id: 'cs_test_' + n, object: 'checkout.session', mode: 'subscription', payment_status: 'paid', currency: 'eur',
    amount_total: cents, metadata: meta, subscription: 'sub_' + n, customer: 'cus_' + n, invoice: 'in_premiere_' + n, livemode: false });
  assert.equal(e.o.ouvert, true, JSON.stringify(e));
  return { c, sub: 'sub_' + n, cents, meta, id: meta.compte };
}

test('1107 : sans la case, le paiement unique de 554 ne change pas (mêmes paramètres Stripe, rien de récurrent)', async () => {
  MAINTENANT = DEBUT;
  const W = monde();
  const c = await client(W, 'u1@exemple.fr');
  await worker.fetch(post('/compte/api/acces_immediat', { demande: true, renonce: true }, { Cookie: c }), W.env);
  const r = await (await worker.fetch(post('/compte/api/carte', { formule: 'mois' }, { Cookie: c }), W.env)).json();
  assert.equal(r.ok, true);
  assert.equal(r.renouvellement, undefined);
  const p = W.sessions.at(-1).p;
  assert.deepEqual([...p.keys()].sort(), ['allowed_payment_method_types[0]', 'cancel_url', 'client_reference_id', 'customer_email', 'expires_at',
    'line_items[0][price_data][currency]', 'line_items[0][price_data][product_data][name]', 'line_items[0][price_data][unit_amount]', 'line_items[0][quantity]',
    'locale', 'metadata[compte]', 'metadata[fondateur]', 'metadata[formule]', 'metadata[montant]', 'mode', 'payment_intent_data[description]',
    'payment_intent_data[metadata][compte]', 'payment_intent_data[metadata][fondateur]', 'payment_intent_data[metadata][formule]',
    'payment_intent_data[metadata][montant]', 'success_url',
    'metadata[source]', 'payment_intent_data[metadata][source]'].sort());   // 1108 (21/12/2026, Lucas : « savoir ce qui fait vendre ») : + la source du paiement
  assert.equal(p.get('metadata[source]'), 'inconnue');                       // 1108 : ni lien marqué ni provenance 848
  assert.equal(p.get('mode'), 'payment');
  // le paiement unique confirmé : accès ouvert, aucun abonnement, e-mail « Rien ne se renouvelle tout seul »
  const meta = { compte: p.get('metadata[compte]'), formule: 'mois', montant: p.get('metadata[montant]'), fondateur: p.get('metadata[fondateur]') };
  const e = await wh(W.env, 'checkout.session.completed', { id: 'cs_test_1', mode: 'payment', payment_status: 'paid', currency: 'eur', amount_total: Math.round(Number(meta.montant) * 100), metadata: meta, payment_intent: 'pi_1', livemode: false });
  assert.equal(e.o.ouvert, true);
  const m = await moi(W, c);
  assert.equal(m.abonne, true);
  assert.equal(m.renouvellement, null);
  assert.equal(compte(W, c).abonnement, undefined);
  assert.match(W.mails.find((x) => /accès Plus est ouvert/.test(x.subject)).htmlContent, /Rien ne se renouvelle tout seul/);
  assert.equal(W.appels.filter((x) => x.chemin.startsWith('subscriptions')).length, 0);
});

test('1107 : avec la case, Checkout « subscription » au prix du SERVEUR (jamais celui du navigateur), metadata, carte seule', async () => {
  MAINTENANT = DEBUT;
  const W = monde();
  const c = await client(W, 'u2@exemple.fr');
  // les deux cases d'abord, comme pour le paiement unique
  assert.equal((await (await worker.fetch(post('/compte/api/carte', { formule: 'annee', renouveler: true }, { Cookie: c }), W.env)).json()).erreur, 'sans_renonciation');
  await worker.fetch(post('/compte/api/acces_immediat', { demande: true, renonce: true }, { Cookie: c }), W.env);
  assert.equal((await worker.fetch(post('/compte/api/carte', { formule: 'semaine', renouveler: true }, { Cookie: c }), W.env)).status, 400);   // la semaine n'est plus vendue
  const r = await (await worker.fetch(post('/compte/api/carte', { formule: 'annee', renouveler: true, montant: '0.01', unit_amount: 1 }, { Cookie: c }), W.env)).json();
  assert.equal(r.ok, true);
  assert.equal(r.renouvellement, true);
  assert.match(r.url, /^https:\/\/checkout\.stripe\.com\//);
  const p = W.sessions.at(-1).p;
  assert.equal(p.get('mode'), 'subscription');
  assert.equal(p.get('line_items[0][price_data][unit_amount]'), '4999');                 // fondateur / offre de lancement : 49,99 €
  assert.equal(p.get('line_items[0][price_data][recurring][interval]'), 'year');
  assert.equal(p.get('line_items[0][price_data][recurring][interval_count]'), '1');
  assert.equal(p.get('allowed_payment_method_types[0]'), 'card');
  assert.equal(p.get('allowed_payment_method_types[1]'), null);                          // SEPA prévu, désactivé
  assert.equal(p.get('metadata[type]'), 'abonnement_auto');
  assert.equal(p.get('subscription_data[metadata][type]'), 'abonnement_auto');
  assert.equal(p.get('metadata[formule]'), 'annee');
  assert.equal(p.get('metadata[montant]'), '49.99');
  assert.equal(p.get('metadata[cgv]'), R.CGV_VERSION_SERVEUR);
  assert.equal(p.get('metadata[renonciation]'), '2026-11-24');
  assert.equal(p.get('customer_email'), 'u2@exemple.fr');
  assert.ok(![...p.keys()].some((k) => k.startsWith('payment_intent_data')));             // interdit en mode abonnement
  // la case cochée est gardée comme preuve (texte exact)
  assert.equal(compte(W, c).carte.renouvellement.texte, R.TEXTE_CASE.fr);
  // la version des conditions envoyée à Stripe est celle de la page
  const page = fs.readFileSync(new URL('../../algo/index.html', import.meta.url), 'utf-8');
  assert.ok(page.includes(`const CGV_VERSION = '${R.CGV_VERSION_SERVEUR}'`));
  assert.ok(page.includes(R.TEXTE_CASE.fr) && page.includes(R.TEXTE_CASE.en));
  // 3 mois : tous les 3 mois au prix de la grille
  const c2 = await client(W, 'u3@exemple.fr');
  await worker.fetch(post('/compte/api/acces_immediat', { demande: true, renonce: true }, { Cookie: c2 }), W.env);
  await worker.fetch(post('/compte/api/carte', { formule: 'trimestre', renouveler: true }, { Cookie: c2 }), W.env);
  const p2 = W.sessions.at(-1).p;
  assert.deepEqual([p2.get('line_items[0][price_data][unit_amount]'), p2.get('line_items[0][price_data][recurring][interval]'), p2.get('line_items[0][price_data][recurring][interval_count]')], ['2499', 'month', '3']);
  assert.deepEqual(R.prixLegitimes('mois').sort(), [9.99]);
  assert.equal(R.joursRappel('mois'), 0);
});

test('1107 : souscription → accès d\'une période, facture, abonnement noté ; la 1re facture Stripe ne double rien ; doublons ignorés', async () => {
  MAINTENANT = DEBUT;
  const W = monde();
  const S = await souscrire(W, 'u4@exemple.fr', 'mois');
  let u = compte(W, S.c);
  assert.equal(u.acces.jusqu_au, iso(DEBUT + 31 * JOUR));
  assert.equal(u.factures.length, 1);
  assert.deepEqual([u.abonnement.statut, u.abonnement.renouvellement, u.abonnement.formule, u.abonnement.montant, u.abonnement.stripe_subscription, u.abonnement.stripe_customer],
    ['actif', true, 'mois', 9.99, S.sub, 'cus_' + S.sub.slice(4)]);
  assert.equal(u.abonnement.fin_periode, '2027-01-21T10:00:00.000Z');                   // lue chez Stripe
  assert.equal(u.abonnement.consentement.texte, R.TEXTE_CASE.fr);
  assert.equal(u.carte, undefined);
  const f = JSON.parse(W.C.m.get(`factures/${u.factures[0]}.json`));
  assert.match(f.designation, /renouvellement automatique/);
  assert.equal(f.total, 9.99);
  const mail = W.mails.find((x) => /accès Plus est ouvert/.test(x.subject));
  assert.match(mail.htmlContent, /prochain prélèvement de 9,99 € le 21\/01\/2027/);
  assert.match(mail.htmlContent, /\/compte\/resilier\?j=/);
  // ce que voit le client : jamais d'identifiant Stripe
  const m = await moi(W, S.c);
  assert.deepEqual([m.renouvellement.actif, m.renouvellement.statut, m.renouvellement.prochaine], [true, 'actif', '2027-01-21T10:00:00.000Z']);
  assert.ok(!/sub_|cus_/.test(JSON.stringify(m)));
  // invoice.paid de la 1re facture (subscription_create) : rien de plus
  const e = await wh(W.env, 'invoice.paid', { ...factureCycle('in_premiere_1', S.sub, S.id, S.cents, DEBUT, DEBUT + 31 * JOUR), billing_reason: 'subscription_create' });
  assert.equal(e.o.premiere, true);
  u = compte(W, S.c);
  assert.equal(u.factures.length, 1);
  assert.equal(u.acces.jusqu_au, iso(DEBUT + 31 * JOUR));
  // la même session renvoyée par Stripe (autre événement) : ignorée
  const e2 = await wh(W.env, 'checkout.session.completed', { id: 'cs_test_1', mode: 'subscription', payment_status: 'paid', currency: 'eur', amount_total: S.cents, metadata: S.meta, subscription: S.sub, customer: 'cus_1', livemode: false });
  assert.equal(e2.o.deja, true);
  assert.equal(compte(W, S.c).factures.length, 1);
  // un deuxième abonnement automatique sur le même compte : refusé
  assert.equal((await worker.fetch(post('/compte/api/carte', { formule: 'annee', renouveler: true }, { Cookie: S.c }), W.env)).status, 409);
  // montant ou type faux dans la session : rien d'ouvert
  const c2 = await client(W, 'u5@exemple.fr');
  await worker.fetch(post('/compte/api/acces_immediat', { demande: true, renonce: true }, { Cookie: c2 }), W.env);
  await worker.fetch(post('/compte/api/carte', { formule: 'mois', renouveler: true }, { Cookie: c2 }), W.env);
  const p = W.sessions.at(-1).p, meta = { compte: p.get('metadata[compte]'), formule: 'mois', montant: '9.99', type: 'abonnement_auto' };
  assert.equal((await wh(W.env, 'checkout.session.completed', { id: 'cs_test_9', mode: 'subscription', payment_status: 'paid', currency: 'eur', amount_total: 100, metadata: meta, subscription: 'sub_9', livemode: false })).o.erreur, 'incoherent');
  assert.equal((await wh(W.env, 'checkout.session.completed', { id: 'cs_test_8', mode: 'subscription', payment_status: 'paid', currency: 'eur', amount_total: 999, metadata: { ...meta, montant: '0.01' }, subscription: 'sub_8', livemode: false })).o.erreur, 'incoherent');
  assert.equal((await moi(W, c2)).abonne, false);
});

test('1107 : renouvellement payé → exactement une période de plus, facture et reçu ; montant faux refusé ; doublons ignorés', async () => {
  MAINTENANT = DEBUT;
  const W = monde();
  const S = await souscrire(W, 'u6@exemple.fr', 'mois');
  const fin0 = Date.parse(compte(W, S.c).acces.jusqu_au);
  MAINTENANT = Date.parse('2027-01-21T11:00:00Z');                                     // Stripe prélève à l'échéance
  const debut = Date.parse('2027-01-21T10:00:00Z'), fin = Date.parse('2027-02-21T10:00:00Z');
  // montant faux : refusé, rien de prolongé
  let e = await wh(W.env, 'invoice.paid', factureCycle('in_faux', S.sub, S.id, 1999, debut, fin));
  assert.equal(e.o.erreur, 'incoherent');
  assert.equal(compte(W, S.c).acces.jusqu_au, iso(fin0));
  // autre abonnement que celui du compte : ignoré
  e = await wh(W.env, 'invoice.paid', factureCycle('in_autre', 'sub_inconnu', S.id, S.cents, debut, fin));
  assert.equal(compte(W, S.c).acces.jusqu_au, iso(fin0));
  // le bon prélèvement
  const id = 'evt_cycle_ok';
  e = await wh(W.env, 'invoice.paid', factureCycle('in_cycle_1', S.sub, S.id, S.cents, debut, fin), id);
  assert.equal(e.o.prolonge, true, JSON.stringify(e));
  let u = compte(W, S.c);
  assert.equal(u.acces.jusqu_au, iso(fin0 + 31 * JOUR));                               // exactement une période
  assert.equal(u.factures.length, 2);
  assert.equal(u.abonnement.fin_periode, iso(fin));
  assert.equal(u.abonnement.renouvellements, 1);
  assert.ok(abonne(u));
  const f = JSON.parse(W.C.m.get(`factures/${u.factures[1]}.json`));
  assert.match(f.numero, /^F2027-\d{4}$/);
  assert.match(f.designation, /1 mois.*renouvellement automatique/);
  assert.deepEqual(f.periode, { du: iso(fin0).slice(0, 10), au: iso(fin0 + 31 * JOUR).slice(0, 10) });
  assert.equal(f.paiement.reference, 'in_cycle_1');
  assert.ok(f.retractation.renonciation_le);
  const recu = W.mails.at(-1);
  assert.match(recu.subject, /renouvelé/);
  assert.match(recu.htmlContent, /Prochain prélèvement : le 21\/02\/2027/);
  assert.match(recu.htmlContent, /\/compte\/resilier\?j=/);
  assert.match(recu.htmlContent, /TVA non applicable, art\. 293 B du CGI/);
  // le même événement renvoyé, puis la même facture sous un autre événement : rien de plus
  assert.equal((await wh(W.env, 'invoice.paid', factureCycle('in_cycle_1', S.sub, S.id, S.cents, debut, fin), id)).o.deja, true);
  assert.equal((await wh(W.env, 'invoice.paid', factureCycle('in_cycle_1', S.sub, S.id, S.cents, debut, fin))).o.deja, true);
  u = compte(W, S.c);
  assert.equal(u.factures.length, 2);
  assert.equal(u.acces.jusqu_au, iso(fin0 + 31 * JOUR));
  // signature fausse : refus
  const corps = JSON.stringify({ id: 'evt_x', type: 'invoice.paid', data: { object: factureCycle('in_x', S.sub, S.id, S.cents, debut, fin) } });
  assert.equal((await worker.fetch(new Request(SITE + '/stripe/webhook', { method: 'POST', headers: { 'Stripe-Signature': 't=1,v1=00' }, body: corps }), W.env)).status, 400);
  // l'administration voit le paiement renouvelé (liste des paiements par carte)
  const adm = await (await worker.fetch(get('/compte/admin/api/stripe', { 'X-Cle': CLE }, DEV), W.env)).json();
  assert.ok(adm.paiements.some((x) => x.session === 'in_cycle_1' && x.ok && x.numero === u.factures[1]));
});

test('1107 : échec de paiement → e-mail (une fois par facture), accès jusqu\'à la fin + 3 jours au plus, paiement repassé = suite exacte, arrêt par Stripe', async () => {
  MAINTENANT = DEBUT;
  const W = monde();
  const S = await souscrire(W, 'u7@exemple.fr', 'mois');
  const fin0 = Date.parse(compte(W, S.c).acces.jusqu_au);
  MAINTENANT = fin0 - 3600e3;
  const n0 = W.mails.length;
  const inv = { ...factureCycle('in_echec_1', S.sub, S.id, S.cents, fin0, fin0 + 31 * JOUR), amount_paid: 0, attempt_count: 1, next_payment_attempt: Math.floor((fin0 + 2 * JOUR) / 1000) };
  let e = await wh(W.env, 'invoice.payment_failed', inv);
  assert.equal(e.o.echec, true);
  assert.equal(W.mails.length, n0 + 1);
  const m = W.mails.at(-1);
  assert.match(m.subject, /n’est pas passé/);
  assert.match(m.htmlContent, /\/compte\/carte\?j=/);
  assert.match(m.htmlContent, /\/compte\/resilier\?j=/);
  assert.equal(compte(W, S.c).abonnement.statut, 'echec');
  e = await wh(W.env, 'invoice.payment_failed', { ...inv, attempt_count: 2 });              // nouvel essai raté, même facture
  assert.equal(W.mails.length, n0 + 1);
  assert.equal((await moi(W, S.c)).renouvellement.statut, 'echec');
  // mettre la carte à jour : portail client Stripe
  const rc = await worker.fetch(get('/compte/carte', { Cookie: S.c }), W.env);
  assert.equal(rc.status, 303);
  assert.match(rc.headers.get('Location'), /^https:\/\/billing\.stripe\.com\//);
  // tolérance : 3 jours au plus après la fin de la période payée
  assert.equal(abonne(compte(W, S.c), fin0 + 2 * JOUR), true);
  assert.equal(abonne(compte(W, S.c), fin0 + 3 * JOUR + 1), false);
  // le paiement passe au 2e jour : la nouvelle période part de l'ancienne échéance (les jours de tolérance ne sont pas offerts)
  MAINTENANT = fin0 + 2 * JOUR;
  e = await wh(W.env, 'invoice.paid', factureCycle('in_echec_1', S.sub, S.id, S.cents, fin0, fin0 + 31 * JOUR));
  assert.equal(e.o.prolonge, true);
  let u = compte(W, S.c);
  assert.equal(u.acces.jusqu_au, iso(fin0 + 31 * JOUR));
  assert.equal(u.abonnement.statut, 'actif');
  assert.equal(u.abonnement.echec, undefined);
  // deuxième client : échecs puis Stripe abandonne → arrêté, e-mail, l'accès payé n'est pas retiré, pas de tolérance au-delà
  MAINTENANT = DEBUT;
  const B = await souscrire(W, 'u8@exemple.fr', 'mois');
  const finB = Date.parse(compte(W, B.c).acces.jusqu_au);
  MAINTENANT = finB - 3600e3;
  await wh(W.env, 'invoice.payment_failed', { ...factureCycle('in_echec_b', B.sub, B.id, B.cents, finB, finB + 31 * JOUR), amount_paid: 0, attempt_count: 1 });
  MAINTENANT = finB + JOUR;
  e = await wh(W.env, 'customer.subscription.deleted', { id: B.sub, object: 'subscription', status: 'canceled', cancel_at_period_end: false, metadata: { compte: B.id } });
  assert.equal(e.o.statut, 'annule');
  u = compte(W, B.c);
  assert.equal(u.abonnement.renouvellement, false);
  assert.equal(u.acces.jusqu_au, iso(finB));                                           // rien retiré, rien ajouté
  assert.equal(abonne(u, finB - 1), true);
  assert.equal(abonne(u, finB + 1), false);                                            // plus de tolérance une fois arrêté
  assert.match(W.mails.at(-1).subject, /arrêté/);
});

test('1107 : résiliation en 3 clics → cancel_at_period_end, page et e-mail d\'accusé, accès gardé jusqu\'à la fin, réactivation', async () => {
  MAINTENANT = DEBUT;
  const W = monde();
  const S = await souscrire(W, 'u9@exemple.fr', 'trimestre');
  const fin = compte(W, S.c).acces.jusqu_au;
  // clic 1 : « Résilier mon abonnement » (Mon compte) → la page récapitule
  let r = await worker.fetch(get('/compte/resilier', { Cookie: S.c }), W.env);
  assert.equal(r.status, 200);
  assert.equal(r.headers.get('Referrer-Policy'), 'no-referrer');
  let h = await r.text();
  assert.match(h, /Résilier mon abonnement/);
  assert.match(h, /3 mois/);
  assert.match(h, /24,99 €/);
  assert.ok(h.includes(fin.slice(0, 10).split('-').reverse().join('/')));
  assert.match(h, /n’est pas remboursée/);
  assert.match(h, /id="resilier"/);
  assert.ok(!/sub_|cus_/.test(h));
  const c = champ(h, 'c');
  assert.ok(c);
  // sans le jeton du formulaire, ou depuis un autre site : refus
  assert.equal((await worker.fetch(form({ etape: 'valider' }, { Cookie: S.c }), W.env)).status, 403);
  assert.equal((await worker.fetch(form({ etape: 'valider', c }, { Cookie: S.c, Origin: 'https://malveillant.example' }), W.env)).status, 403);
  assert.equal(W.appels.filter((x) => x.methode === 'POST' && x.chemin === S.sub).length, 0);
  // clic 2 : « Résilier » → confirmation
  r = await worker.fetch(form({ etape: 'confirmer', c }, { Cookie: S.c }), W.env);
  h = await r.text();
  assert.match(h, /Confirmer la résiliation/);
  assert.match(h, /id="valider"/);
  // clic 3 : « Confirmer la résiliation »
  const n0 = W.mails.length;
  r = await worker.fetch(form({ etape: 'valider', c: champ(h, 'c') }, { Cookie: S.c }), W.env);
  h = await r.text();
  assert.match(h, /Résiliation enregistrée/);
  assert.match(h, /accusé de réception/);
  const appel = W.appels.find((x) => x.methode === 'POST' && x.chemin === `subscriptions/${S.sub}`);
  assert.equal(appel.p.get('cancel_at_period_end'), 'true');
  assert.equal(W.mails.length, n0 + 1);
  const acc = W.mails.at(-1);
  assert.match(acc.subject, new RegExp(`Résiliation enregistrée : ton abonnement Plus s’arrête le ${fin.slice(0, 10).split('-').reverse().join('\\/')}`));
  assert.match(acc.htmlContent, /Accusé de réception/i);
  assert.match(acc.htmlContent, /Nouveau prélèvement : aucun/);
  let u = compte(W, S.c);
  assert.equal(u.abonnement.statut, 'resiliation_programmee');
  assert.equal(u.abonnement.renouvellement, false);
  assert.equal(u.abonnement.resiliation.effet, fin);
  assert.equal(u.acces.jusqu_au, fin);                                                 // accès déjà payé gardé
  assert.equal(abonne(u, Date.parse(fin) - 1), true);
  assert.equal(abonne(u, Date.parse(fin) + 1), false);
  // l'événement de Stripe qui suit ne renvoie pas un deuxième accusé
  await wh(W.env, 'customer.subscription.updated', { id: S.sub, object: 'subscription', status: 'active', cancel_at_period_end: true, metadata: { compte: S.id }, items: { data: [{ current_period_end: Math.floor(Date.parse('2027-03-21T10:00:00Z') / 1000) }] } });
  assert.equal(W.mails.length, n0 + 1);
  let m = await moi(W, S.c);
  assert.deepEqual([m.renouvellement.statut, m.renouvellement.actif, m.renouvellement.reactivable, m.renouvellement.effet], ['resiliation_programmee', false, true, fin]);
  // la page dit que c'est déjà résilié
  assert.match(await (await worker.fetch(get('/compte/resilier', { Cookie: S.c }), W.env)).text(), /déjà résilié/);
  // réactivation avant la fin
  const ra = await (await worker.fetch(post('/compte/api/reactiver', {}, { Cookie: S.c }), W.env)).json();
  assert.equal(ra.ok, true);
  assert.equal(W.appels.filter((x) => x.methode === 'POST' && x.chemin === `subscriptions/${S.sub}`).at(-1).p.get('cancel_at_period_end'), 'false');
  u = compte(W, S.c);
  assert.deepEqual([u.abonnement.statut, u.abonnement.renouvellement], ['actif', true]);
  // un vieil événement « cancel_at_period_end » arrivé en retard ne défait pas la réactivation
  MAINTENANT += 5000;
  const vieux = await wh(W.env, 'customer.subscription.updated', { id: S.sub, object: 'subscription', status: 'active', cancel_at_period_end: true, metadata: { compte: S.id } }, 'evt_vieux', Math.floor(Date.now() / 1000) - 60);
  assert.equal(vieux.o.ignore, 'ancien');
  assert.equal(compte(W, S.c).abonnement.statut, 'actif');
  assert.equal((await worker.fetch(post('/compte/api/reactiver', {}, { Cookie: S.c }), W.env)).status, 409);   // déjà actif
  // résiliation par le LIEN SIGNÉ d'un e-mail, sans être connecté
  const j = new URL(W.mails.at(-1).htmlContent.match(/href="([^"]*\/compte\/resilier\?j=[^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get('j');
  r = await worker.fetch(get('/compte/resilier?j=' + encodeURIComponent(j)), W.env);
  h = await r.text();
  assert.match(h, /id="resilier"/);
  assert.equal(champ(h, 'j'), j);
  h = await (await worker.fetch(form({ etape: 'confirmer', c: champ(h, 'c'), j }), W.env)).text();
  h = await (await worker.fetch(form({ etape: 'valider', c: champ(h, 'c'), j }), W.env)).text();
  assert.match(h, /Résiliation enregistrée/);
  assert.equal(compte(W, S.c).abonnement.resiliation.via, 'lien');
  // résilié depuis le portail Stripe (événement seul) : statut suivi et accusé de réception envoyé quand même
  const P = await souscrire(W, 'u9b@exemple.fr', 'mois');
  const nP = W.mails.length;
  const ev = await wh(W.env, 'customer.subscription.updated', { id: P.sub, object: 'subscription', status: 'active', cancel_at_period_end: true, metadata: { compte: P.id } });
  assert.equal(ev.o.statut, 'resiliation_programmee');
  assert.equal(W.mails.length, nP + 1);
  assert.match(W.mails.at(-1).subject, /Résiliation enregistrée/);
  assert.equal(compte(W, P.c).abonnement.resiliation.via, 'portail');
  // un lien trafiqué ne donne rien
  assert.match(await (await worker.fetch(get('/compte/resilier?j=' + encodeURIComponent(j.slice(0, -2) + 'xx')), W.env)).text(), /Identifie-toi/);
});

test('1107 : page de résiliation sans connexion → « Me connecter » ou lien envoyé à l\'adresse du compte (rien n\'est révélé)', async () => {
  MAINTENANT = DEBUT;
  const W = monde();
  const S = await souscrire(W, 'u10@exemple.fr', 'mois');
  let h = await (await worker.fetch(get('/compte/resilier'), W.env)).text();
  assert.match(h, /Identifie-toi pour résilier/);
  assert.ok(h.includes('/?suite=%2Fcompte%2Fresilier&amp;compte=connexion'));
  const n0 = W.mails.length;
  h = await (await worker.fetch(form({ action: 'lien', email: 'inconnu@exemple.fr' }), W.env)).text();
  const reponse = h.match(/<p class="ok">([^<]+)<\/p>/)[1];
  assert.equal(W.mails.length, n0);
  h = await (await worker.fetch(form({ action: 'lien', email: 'U10@exemple.fr' }), W.env)).text();
  assert.equal(h.match(/<p class="ok">([^<]+)<\/p>/)[1], reponse);                    // même réponse
  assert.equal(W.mails.length, n0 + 1);
  assert.equal(W.mails.at(-1).to[0].email, 'u10@exemple.fr');
  assert.match(W.mails.at(-1).htmlContent, /\/compte\/resilier\?j=/);
  await worker.fetch(form({ action: 'lien', email: 'u10@exemple.fr' }), W.env);         // 10 minutes entre deux liens
  assert.equal(W.mails.length, n0 + 1);
  void S;
});

test('1107 : rappels avant échéance — 1 an à 45 jours, 3 mois à 31 jours, une seule fois ; 1 mois : aucun ; pas de rappel « fin d\'accès »', async () => {
  // 1 an
  MAINTENANT = DEBUT;
  let W = monde();
  const A = await souscrire(W, 'u11@exemple.fr', 'annee');
  const finA = Date.parse(compte(W, A.c).abonnement.fin_periode);
  assert.equal(finA, Date.parse('2027-12-21T10:00:00Z'));
  let n0 = W.mails.length;
  MAINTENANT = finA - 46 * JOUR; assert.equal((await R.quotidienRenouvellement(W.env, MAINTENANT)).rappels, 0);
  MAINTENANT = finA - 45 * JOUR + 3600e3; assert.equal((await R.quotidienRenouvellement(W.env, MAINTENANT)).rappels, 1);
  const rap = W.mails.at(-1);
  assert.equal(W.mails.length, n0 + 1);
  assert.match(rap.subject, /se renouvelle le 21\/12\/2027/);
  assert.match(rap.htmlContent, /Montant : 49,99 €/);
  assert.match(rap.htmlContent, /\/compte\/resilier\?j=/);
  assert.match(rap.htmlContent, /L215-1/);
  MAINTENANT += 3600e3; assert.equal((await R.quotidienRenouvellement(W.env, MAINTENANT)).rappels, 0);   // une seule fois
  MAINTENANT += JOUR; assert.equal((await R.quotidienRenouvellement(W.env, MAINTENANT)).rappels, 0);
  assert.equal(W.mails.length, n0 + 1);
  // 3 mois
  MAINTENANT = DEBUT;
  W = monde();
  const T = await souscrire(W, 'u12@exemple.fr', 'trimestre');
  const finT = Date.parse(compte(W, T.c).abonnement.fin_periode);
  assert.equal(finT, Date.parse('2027-03-21T10:00:00Z'));
  n0 = W.mails.length;
  MAINTENANT = finT - 32 * JOUR; assert.equal((await R.quotidienRenouvellement(W.env, MAINTENANT)).rappels, 0);
  MAINTENANT = finT - 31 * JOUR + 3600e3; assert.equal((await R.quotidienRenouvellement(W.env, MAINTENANT)).rappels, 1);
  assert.match(W.mails.at(-1).htmlContent, /24,99 €/);
  MAINTENANT += JOUR; assert.equal((await R.quotidienRenouvellement(W.env, MAINTENANT)).rappels, 0);
  assert.equal(W.mails.length, n0 + 1);
  // 1 mois : aucun rappel (désactivé par défaut), et pas l'e-mail « ton accès se termine » des paiements uniques
  MAINTENANT = DEBUT;
  W = monde();
  const M = await souscrire(W, 'u13@exemple.fr', 'mois');
  n0 = W.mails.length;
  MAINTENANT = Date.parse(compte(W, M.c).abonnement.fin_periode) - 2 * JOUR;
  assert.equal((await R.quotidienRenouvellement(W.env, MAINTENANT)).rappels, 0);
  assert.equal(await rappels(W.env, MAINTENANT), 0);
  assert.equal(W.mails.length, n0);
  // après résiliation, le rappel de fin d'accès des paiements uniques revient (plus de prélèvement)
  const u = compte(W, M.c); u.abonnement.statut = 'resiliation_programmee'; u.abonnement.renouvellement = false;
  W.C.m.set(`comptes/u/${u.id}.json`, JSON.stringify(u));
  assert.equal(await rappels(W.env, MAINTENANT), 1);
});

test('1107 : échéance dépassée sans invoice.paid (événement pas activé) → facture lue chez Stripe, ou alerte ; jamais d\'accès sans paiement', async () => {
  MAINTENANT = DEBUT;
  const W = monde();
  const S = await souscrire(W, 'u14@exemple.fr', 'mois');
  const B = await souscrire(W, 'u15@exemple.fr', 'mois');
  const fin = Date.parse(compte(W, S.c).abonnement.fin_periode), acc0 = compte(W, S.c).acces.jusqu_au, accB = compte(W, B.c).acces.jusqu_au;
  W.subs.get(S.sub).latest_invoice = factureCycle('in_rattrape', S.sub, S.id, S.cents, fin, fin + 31 * JOUR, { status: 'paid' });
  MAINTENANT = fin + 2 * JOUR;
  const n = await R.quotidienRenouvellement(W.env, MAINTENANT);
  assert.equal(n.rattrapes, 1);
  assert.equal(n.alertes, 1);                                                          // B : aucune facture payée → Lucas prévenu
  assert.equal(compte(W, S.c).acces.jusqu_au, iso(Date.parse(acc0) + 31 * JOUR));
  assert.equal(compte(W, B.c).acces.jusqu_au, accB);
  assert.equal((await R.quotidienRenouvellement(W.env, MAINTENANT + 3600e3)).alertes, 0);   // une alerte par échéance
  // l'événement invoice.paid qui arriverait ensuite : déjà compté
  assert.equal((await wh(W.env, 'invoice.paid', factureCycle('in_rattrape', S.sub, S.id, S.cents, fin, fin + 31 * JOUR))).o.deja, true);
});

test('1107 : l\'étude payante offerte reste liée à un 3 mois / 1 an ACTIF (pas au mois, plus après la fin)', async () => {
  MAINTENANT = DEBUT;
  const W = monde();
  const T = await souscrire(W, 'u16@exemple.fr', 'trimestre');
  const M = await souscrire(W, 'u17@exemple.fr', 'mois');
  assert.deepEqual(accesEtude(compte(W, T.c)), { ok: true, raison: 'abonnement' });
  assert.equal(accesEtude(compte(W, M.c)).ok, false);
  const fin = Date.parse(compte(W, T.c).acces.jusqu_au);
  assert.equal(accesEtude(compte(W, T.c), fin + JOUR).ok, false);                      // fin, sans renouvellement payé
  // renouvelé : toujours offerte ; résilié puis fini : plus offerte
  MAINTENANT = Date.parse(compte(W, T.c).abonnement.fin_periode) + 3600e3;
  await wh(W.env, 'invoice.paid', factureCycle('in_t2', T.sub, T.id, T.cents, MAINTENANT, MAINTENANT + 92 * JOUR));
  const fin2 = Date.parse(compte(W, T.c).acces.jusqu_au);
  assert.equal(fin2, fin + 92 * JOUR);
  assert.equal(accesEtude(compte(W, T.c), fin + JOUR).ok, true);
  assert.equal(accesEtude(compte(W, T.c), fin2 + JOUR).ok, false);
});

test('1107 : administration — carte « 🔁 Renouvellements » (adresses masquées), statut dans la fiche ; compte supprimé → abonnement arrêté', async () => {
  MAINTENANT = DEBUT;
  const W = monde();
  const A = await souscrire(W, 'abonne.annuel@exemple.fr', 'annee');
  const M = await souscrire(W, 'abonne.mensuel@exemple.fr', 'mois');
  const E = await souscrire(W, 'abonne.echec@exemple.fr', 'mois');
  MAINTENANT = Date.parse(compte(W, E.c).acces.jusqu_au) - 3600e3;
  await wh(W.env, 'invoice.payment_failed', { ...factureCycle('in_e', E.sub, E.id, 0, MAINTENANT, MAINTENANT), attempt_count: 1 });
  MAINTENANT = DEBUT;
  const o = await (await worker.fetch(get('/compte/admin/api/renouvellements', { 'X-Cle': CLE }, DEV), W.env)).json();
  assert.equal(o.ok, true);
  assert.deepEqual(o.actifs, { mois: 2, trimestre: 0, annee: 1 });
  assert.equal(o.echecs, 1);
  assert.equal(o.prochains.length, 2);
  assert.ok(!JSON.stringify(o).includes('abonne.annuel@') && JSON.stringify(o).includes('ab***@exemple.fr'));
  assert.equal((await worker.fetch(get('/compte/admin/api/renouvellements'), W.env)).status, 404);   // jamais sur le site public
  const page = await (await worker.fetch(get('/compte/admin', { 'X-Cle': CLE }, DEV), W.env)).text();
  assert.ok(page.includes('id="rnv"') && page.includes('🔁 Renouvellements') && page.includes("renouv();"));
  const liste = await (await worker.fetch(get('/compte/admin/api/liste', { 'X-Cle': CLE }, DEV), W.env)).json();
  assert.equal(liste.comptes.find((c) => c.email === 'abonne.mensuel@exemple.fr').renouvellement.statut, 'actif');
  // le titulaire supprime son compte : l'abonnement Stripe est arrêté tout de suite
  const r = await worker.fetch(post('/compte/api/supprimer', { mdp: 'motdepasse1' }, { Cookie: M.c }), W.env);
  assert.equal(r.status, 200);
  assert.ok(W.appels.some((x) => x.methode === 'DELETE' && x.chemin === `subscriptions/${M.sub}`));
  assert.equal(W.subs.get(M.sub).status, 'canceled');
  void A;
});
