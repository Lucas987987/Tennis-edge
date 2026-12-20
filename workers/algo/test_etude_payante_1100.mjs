// 1100 (20/12/2026, Lucas : « vendre l'étude détaillée Kalshi vs Pinnacle au tennis en PAIEMENT UNIQUE à 19,99 € ;
// offerte seulement aux abonnements de 3 mois ou plus en cours ; pas de droit de rétractation ») — prix du serveur,
// accès (trimestre/année oui, semaine/mois non, admin, achat), deux cases obligatoires, webhook (achat ≠ abonnement,
// doublon ignoré, montant faux refusé), facture numérotée, rapport et images protégés, page sans rapport (« étude en
// cours »), carte de l'administration (adresses masquées). Horloge FIXÉE ; bouchons R2, Stripe, Brevo, Telegram ; ne lit
// aucun fichier hors du worker.
import test from 'node:test';
import assert from 'node:assert/strict';

// ── horloge fixée (Date.now ET new Date() sans argument) ─────────────────────────────────────────────────────────────
const FIXE = Date.parse('2026-12-20T10:00:00Z');
const D0 = Date;
class DateFixe extends D0 {
  constructor(...a) { if (a.length) super(...a); else super(FIXE); }
  static now() { return FIXE; }
}
globalThis.Date = DateFixe;

const { default: worker } = await import('./worker.js');
const { PRODUITS } = await import('./ventes.js');
const { accesEtude, pageVente, pageRapport, chiffresPublics, TEXTES_ACHAT } = await import('./etudes.js');

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com', TECH = 'https://algo.tennis-edge.workers.dev', WH = 'whsec_essai';
const VENDEUR = JSON.stringify({ nom: 'Lucas Test EI', adresse: '1 rue du Court\n50100 Cherbourg', siret: '123 456 789 00012' });
function r2() {
  const m = new Map(), v = new Map();
  return { m,
    get: async (k) => (m.has(k) ? { body: m.get(k), size: m.get(k).length, etag: 'e' + (v.get(k) || 0), text: async () => m.get(k) } : null),
    put: async (k, x, o = {}) => {
      if (o.onlyIf && o.onlyIf.etagMatches && o.onlyIf.etagMatches !== 'e' + (v.get(k) || 0)) return null;
      m.set(k, typeof x === 'string' ? x : String(x)); v.set(k, (v.get(k) || 0) + 1); return { key: k };
    },
    delete: async (k) => { m.delete(k); v.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }) };
}
// Rapport au schéma réel de scripts/etude_kalshi_pinnacle_complete.py (paquet 1099), valeurs inventées ; 3,217 est une
// valeur « témoin » qui ne doit JAMAIS apparaître sans accès
const st = (n, fav, abs = 0.6, p1 = 0.8) => ({ n_matchs: n, n_instants: n * 50,
  fav: { moyen: fav, median: fav, ic_bootstrap_match: [fav - 0.1, fav + 0.1], ic_normal_match: [fav - 0.1, fav + 0.1], moyen_instants: fav, ic_naif_instants: [fav - 0.01, fav + 0.01] },
  home: { moyen: 0.02, median: 0.01, ic_bootstrap_match: [-0.05, 0.08], ic_normal_match: [-0.05, 0.08], moyen_instants: 0.02, ic_naif_instants: [0.01, 0.03] },
  absolu: { moyen: abs, median: abs - 0.1, ic_bootstrap_match: [abs - 0.05, abs + 0.05] }, part_instants_moins_1pt: p1, part_moins_1pt_moyenne_par_match: p1 - 0.02 });
const RAPPORT = {
  etude: 'kalshi_pinnacle_complete', paquet: 1099, date_etude: '20/12/2026', genere_le: '2026-12-20T08:12:00',
  parametres: { grille_min: 5, fourchette_max_pts: 10, seuil_meme_prix_pts: 0.5, seuil_ecart_absolu_pts: 1, n_min_matchs: 30, n_bootstrap: 2000,
    max_lag_min: 60, fraicheur_direct_min: 10, direct_max_h: 5, leadlag_max_h: 48, devigage: 'Shin (polymarket_common.shin_ph)', book: 'pinnacle' },
  regle_titre: '« même prix » seulement si …',
  donnees: { partitions_kalshi: 120, ticks_lus: 9000000, ticks_valides: 8000000, premier_jour_kalshi: '2026-08-20', dernier_jour_kalshi: '2026-12-19', courbes: {}, courbes_dans_la_periode_kalshi: 9000 },
  appariement: { matchs_kalshi: 5200, apparies: 4800, taux: 0.923, modes: { exact: 4500, date: 200, inverse: 100 }, ambigus: 12,
    matchs_kalshi_par_circuit: { ATP: 2000, WTA: 1900, Challenger: 1300 }, apparies_par_circuit: { ATP: 1900, WTA: 1800, Challenger: 1100 },
    comparables_avant: 4632, comparables_direct: 3000, apparies_sans_instant_avant: 168, part_des_courbes_couvertes_par_kalshi: 0.53 },
  global: st(4632, -0.0123, 0.61, 0.8012),
  par_tranche: { '50–60 %': st(1200, 3.217), '60–70 %': st(1100, -0.05), '90 %+': st(300, 0.1) },
  par_circuit: { ATP: st(1800, 0.01), WTA: st(1700, -0.02), Challenger: st(1100, 0.0) },
  par_phase: { avant: st(4632, -0.0123), direct: st(3000, 0.4, 2.1, 0.4) },
  par_horizon: { '> 24 h': st(2000, 0.02), '< 1 h': st(4000, -0.01) },
  par_mois: { '2026-10': st(1000, 0.01), '2026-11': st(2000, -0.02) },
  verdict: { code: 'meme_prix', titre: 'Tennis : Kalshi et Pinnacle donnent le même prix', phrase: 'Aucun écart systématique (moins de 0,5 point).' },
  verdicts_par_circuit: { ATP: 'meme_prix', WTA: 'meme_prix', Challenger: 'sans_biais' },
  resolution: { ecart_median_courbe_min: 6.2, ecart_median_kalshi_min: 1, seuil_min: 2, grille_1_min_possible: false },
  lead_lag: { grille_principale: { grille_min: 5, n_paires: 3000, max_lag_min: 60, profil: { '-10.0': 0.1, '-5.0': 0.2, '0.0': 0.5, '5.0': 0.25, '10.0': 0.1 },
    lag_optimal_min: 0, correlation_max: 0.5, seuil_bruit_95: 0.05, n_appariements_factices: 200, paires_factices_moyennes: 2900, concluant: false },
  grille_1_min: { raison: 'résolution insuffisante' } },
  phrase_avance: 'Kalshi et Pinnacle bougent ensemble : aucun décalage mesurable au-delà de 5 min.' };
const PNG = '\x89PNG-essai';

function monde({ stripe = true, rapport = true, images = true, vendeur = true } = {}) {
  const C = r2(), mails = [], sessions = [], alertes = [];
  globalThis.fetch = async (u, o) => {
    u = String(u);
    if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    if (u === 'https://api.stripe.com/v1/checkout/sessions') {
      const p = new URLSearchParams(o.body); sessions.push({ p, auth: o.headers.Authorization });
      return new Response(JSON.stringify({ id: 'cs_test_' + sessions.length, url: 'https://checkout.stripe.com/c/pay/cs_test_' + sessions.length }), { status: 200 });
    }
    if (u.startsWith('https://api.telegram.org/')) { alertes.push(String(o && o.body)); return new Response('{"ok":true}', { status: 200 }); }
    return new Response('x', { status: 404 });
  };
  const env = { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b', TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1' };
  if (stripe) Object.assign(env, { STRIPE_SECRET_KEY: 'sk_test_abc', STRIPE_WEBHOOK_SECRET: WH });
  if (vendeur) env.FACTURE_VENDEUR = VENDEUR;
  if (rapport) C.m.set('prive/etudes/kalshi_pinnacle_complete.json', JSON.stringify(RAPPORT));
  if (images) { C.m.set('prive/etudes/kalshi_pinnacle_tennis.png', PNG); C.m.set('prive/etudes/kalshi_pinnacle_circuits.png', PNG); }
  return { env, mails, sessions, C, alertes };
}
const post = (chemin, corps, h = {}) => new Request(SITE + chemin, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE, ...h }, body: JSON.stringify(corps) });
const get = (chemin, h = {}, base = SITE) => new Request(base + chemin, { headers: h });
const cookie = (r) => (r.headers.get('Set-Cookie') || '').split(';')[0];
const lienDe = (mail, cle) => new URL(mail.htmlContent.match(/href="([^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get(cle);
async function client(env, mails, email = 'client@exemple.fr') {
  await worker.fetch(post('/compte/api/inscription', { email, mdp: 'motdepasse1' }), env);
  return cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails.at(-1), 'verifier') }), env));
}
const idDe = async (email) => [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode('gsa:' + email)))].map((x) => x.toString(16).padStart(2, '0')).join('');
async function compte(C, email) { return JSON.parse(C.m.get(`comptes/u/${await idDe(email)}.json`)); }
async function poser(C, email, f) { const u = await compte(C, email); f(u); C.m.set(`comptes/u/${u.id}.json`, JSON.stringify(u)); }
const jours = (n) => new Date(FIXE + n * 86400e3).toISOString();
async function signe(corps, secret = WH, t = Math.floor(FIXE / 1000)) {
  const k = await crypto.subtle.importKey('raw', new TextEncoder().encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const s = [...new Uint8Array(await crypto.subtle.sign('HMAC', k, new TextEncoder().encode(`${t}.${corps}`)))].map((x) => x.toString(16).padStart(2, '0')).join('');
  return `t=${t},v1=${s}`;
}
const evenement = (id, meta, montant, extra = {}) => JSON.stringify({ id: 'evt_' + id, type: 'checkout.session.completed',
  data: { object: { id, payment_status: 'paid', currency: 'eur', amount_total: montant, metadata: meta, payment_intent: 'pi_' + id, livemode: false, ...extra } } });
const wh = async (env, corps) => worker.fetch(new Request(SITE + '/stripe/webhook', { method: 'POST', headers: { 'Stripe-Signature': await signe(corps) }, body: corps }), env);
const page = async (env, c, q = '', base = SITE, h = {}) => { const r = await worker.fetch(get('/etudes/kalshi' + q, { Accept: 'text/html', ...(c ? { Cookie: c } : {}), ...h }, base), env); return { r, h: await r.text() }; };
const INTERDITS_PUBLICS = [/pinnacle/i, /march[ée]/i, /\bcotes?\b/i, /\bodds\b/i, /\bvalue\b/i, /\bmarkets?\b/i];

test('1100 : prix du serveur 1999 centimes, deux cases obligatoires, metadata produit', async () => {
  const { env, mails, sessions, C } = monde();
  assert.equal(PRODUITS.etude_kalshi.prix, 19.99);
  assert.equal(PRODUITS.etude_kalshi.designation, 'Étude Kalshi vs Pinnacle — rapport complet');
  const c = await client(env, mails);
  // sans les deux cases (ou une seule) : refus, aucune session
  for (const b of [{}, { demande: true }, { renonce: true }, { demande: 'oui', renonce: true }]) {
    const r = await worker.fetch(post('/compte/api/achat', { produit: 'etude_kalshi', ...b }, { Cookie: c }), env);
    assert.equal(r.status, 400); assert.equal((await r.json()).erreur, 'deux_cases');
  }
  assert.equal(sessions.length, 0);
  assert.equal((await worker.fetch(post('/compte/api/achat', { produit: 'autre', demande: true, renonce: true }, { Cookie: c }), env)).status, 400);
  assert.equal((await worker.fetch(post('/compte/api/achat', { produit: 'etude_kalshi', demande: true, renonce: true }), env)).status, 401);
  // prix envoyé par le navigateur : ignoré
  const r = await (await worker.fetch(post('/compte/api/achat', { produit: 'etude_kalshi', demande: true, renonce: true, montant: '0.01', prix: 1 }, { Cookie: c }), env)).json();
  assert.equal(r.ok, true); assert.match(r.url, /^https:\/\/checkout\.stripe\.com\//);
  const p = sessions.at(-1).p;
  assert.equal(p.get('mode'), 'payment');
  assert.equal(p.get('line_items[0][price_data][unit_amount]'), '1999');
  assert.equal(p.get('line_items[0][price_data][currency]'), 'eur');
  assert.equal(p.get('metadata[produit]'), 'etude_kalshi');
  assert.equal(p.get('metadata[montant]'), '19.99');
  assert.equal(p.get('metadata[formule]'), null);                                   // jamais une formule d'abonnement
  assert.equal(p.get('success_url'), SITE + '/etudes/kalshi?paiement=ok');
  assert.doesNotMatch(p.get('line_items[0][price_data][product_data][name]'), /pinnacle/i);
  // les deux textes exacts gardés sur le compte (preuve), e-mail de confirmation, accès Plus intact
  const u = await compte(C, 'client@exemple.fr');
  assert.deepEqual(u.achats_renonciation.etude_kalshi.textes, [...TEXTES_ACHAT.fr]);
  assert.equal(u.achats_renonciation.etude_kalshi.le, new Date(FIXE).toISOString());
  assert.match(TEXTES_ACHAT.fr[1], /L221-28 13°/);
  assert.match(mails.at(-1).subject, /accès immédiat/);
  assert.equal(u.achat_en_cours.session, 'cs_test_1');
  assert.equal((u.acces || {}).jusqu_au || null, null);
  // sans Stripe : 503 (les cases d'abord)
  delete env.STRIPE_SECRET_KEY;
  assert.equal((await worker.fetch(post('/compte/api/achat', { produit: 'etude_kalshi', demande: true, renonce: true }, { Cookie: c }), env)).status, 503);
});

test('1100 : accès — trimestre et année en cours oui ; mois, semaine, offert, expiré non ; admin, illimité, achat oui', () => {
  const T = (formule, j) => ({ verifie: true, acces: { formule, jusqu_au: j == null ? null : jours(j) } });
  assert.equal(accesEtude(T('trimestre', 30)).ok, true);
  assert.equal(accesEtude(T('annee', 200)).raison, 'abonnement');
  for (const f of ['mois', 'semaine', 'offert']) assert.equal(accesEtude(T(f, 20)).ok, false, f);
  assert.equal(accesEtude(T('trimestre', -1)).ok, false);                            // fini : plus d'accès
  assert.equal(accesEtude({ acces: { formule: 'admin' } }).raison, 'admin');
  assert.equal(accesEtude({ acces: { formule: 'illimite' } }).raison, 'illimite');
  assert.equal(accesEtude({ acces: { formule: 'mois', jusqu_au: jours(-90) }, achats: { etude_kalshi: { le: jours(-1) } } }).raison, 'achat');
  assert.equal(accesEtude(null).ok, false);
});

test('1100 : abonnés trimestre/année → rapport ; mois/semaine → page de vente', async () => {
  const { env, mails, C } = monde();
  const c = await client(env, mails, 'abo@exemple.fr');
  for (const f of ['trimestre', 'annee']) {
    await poser(C, 'abo@exemple.fr', (u) => { u.acces = { formule: f, jusqu_au: jours(40) }; });
    const { r, h } = await page(env, c);
    assert.equal(r.status, 200);
    assert.match(h, /Kalshi vs Pinnacle au tennis — rapport complet/);
    assert.match(h, /Offert avec ton abonnement Plus/);
    assert.match(h, /window\.print\(\)/); assert.match(h, /@media print/);
    assert.match(r.headers.get('X-Robots-Tag') || '', /noindex/);
    assert.equal(r.headers.get('Cache-Control'), 'private, no-store');
    assert.doesNotMatch(h, /csv/i);                                                    // jamais d'export
    // l'achat est refusé : accès déjà là
    assert.equal((await worker.fetch(post('/compte/api/achat', { produit: 'etude_kalshi', demande: true, renonce: true }, { Cookie: c }), env)).status, 409);
  }
  for (const f of ['mois', 'semaine']) {
    await poser(C, 'abo@exemple.fr', (u) => { u.acces = { formule: f, jusqu_au: jours(10) }; });
    const { h } = await page(env, c);
    assert.match(h, /Acheter le rapport · 19,99 €/);
    assert.match(h, new RegExp(`Ton accès Plus actuel \\(1 ${f === 'mois' ? 'mois' : 'semaine'}\\)`));
    assert.doesNotMatch(h, /rapport complet<\/h1>/);
  }
});

test('1100 : page de vente publique — trois chiffres lus dans le rapport, rien d’autre, aucun mot interdit', async () => {
  const { env } = monde();
  const { r, h } = await page(env, null);
  assert.equal(r.status, 200);
  assert.match(h, /4\u202f632/);                                                      // matchs comparés
  assert.match(h, /−0,01/);                                                           // écart moyen côté favori
  assert.match(h, /80 %/);                                                            // part du temps à moins de 1 point
  assert.match(h, /19,99 €/);
  assert.match(h, /Offert avec un abonnement Plus de 3 mois ou 1 an/); assert.match(h, /href="\/#plus"/);
  assert.match(h, /href="\/\?compte=connexion&amp;suite=%2Fetudes%2Fkalshi"/);
  assert.match(h, /href="\/\?compte=inscription&amp;suite=%2Fetudes%2Fkalshi"/);
  assert.match(h, /une grande plateforme de référence/);
  for (const re of INTERDITS_PUBLICS) assert.doesNotMatch(h, re, String(re));
  for (const x of ['3,22', '3.22', '4\u202f800', '6,2', 'bougent ensemble', 'Shin', 'kalshi_pinnacle_tennis.png']) assert.ok(!h.includes(x), x);
  // anglais
  const en = (await page(env, null, '?lang=en')).h;
  assert.match(en, /4,632/); assert.match(en, /€19\.99/); assert.match(en, /lang="en"/);
  for (const re of INTERDITS_PUBLICS) assert.doesNotMatch(en, re, String(re));
  // les chiffres changent avec le rapport (jamais codés en dur)
  env.COFFRE.m.set('prive/etudes/kalshi_pinnacle_complete.json', JSON.stringify({ ...RAPPORT, global: st(5001, 0.034, 0.5, 0.851) }));
  const h2 = (await page(env, null)).h;
  assert.match(h2, /5\u202f001/); assert.match(h2, /\+0,03/); assert.match(h2, /85 %/);
  assert.deepEqual(chiffresPublics(null), null);
});

test('1100 : achat par webhook → accès, facture, accès Plus intact ; doublon ignoré ; montant faux refusé', async () => {
  const { env, mails, sessions, C } = monde();
  const c = await client(env, mails, 'achat@exemple.fr');
  await poser(C, 'achat@exemple.fr', (u) => { u.acces = { formule: 'mois', jusqu_au: jours(5), paye: true }; });
  const avant = await compte(C, 'achat@exemple.fr');
  await worker.fetch(post('/compte/api/achat', { produit: 'etude_kalshi', demande: true, renonce: true }, { Cookie: c }), env);
  const meta = { compte: sessions.at(-1).p.get('metadata[compte]'), produit: 'etude_kalshi', montant: '19.99' };
  // montant payé faux, ou montant des métadonnées faux, ou produit inconnu : rien n'est ouvert
  for (const [id, m, cents] of [['cs_test_8', meta, 999], ['cs_test_7', { ...meta, montant: '9.99' }, 999], ['cs_test_6', { ...meta, produit: 'inconnu' }, 1999]]) {
    assert.equal((await (await wh(env, evenement(id, m, cents))).json()).erreur, 'incoherent', id);
  }
  assert.equal((await compte(C, 'achat@exemple.fr')).achats, undefined);
  assert.equal((await page(env, c)).r.status, 200);
  assert.match((await page(env, c)).h, /Acheter le rapport/);
  // le bon paiement
  const corps = evenement('cs_test_1', meta, 1999);
  const o = await (await wh(env, corps)).json();
  assert.equal(o.achat, true);
  const u = await compte(C, 'achat@exemple.fr');
  assert.ok(u.achats.etude_kalshi);
  assert.equal(u.achats.etude_kalshi.montant, 19.99);
  assert.deepEqual(u.acces, avant.acces);                                             // ni ouvert, ni prolongé
  assert.equal(u.acces.jusqu_au, jours(5));
  assert.equal(u.achat_en_cours, undefined);
  assert.equal(u.factures.length, 1);
  const f = JSON.parse(C.m.get(`factures/${u.factures[0]}.json`));
  assert.match(f.numero, /^F2026-\d{4}$/);
  assert.equal(f.designation, 'Étude Kalshi vs Pinnacle — rapport complet');
  assert.equal(f.total, 19.99); assert.equal(f.prix_unitaire, 19.99);
  assert.equal(f.periode, undefined);
  assert.equal(f.vendeur.mention_tva, 'TVA non applicable, art. 293 B du CGI');
  assert.equal(f.paiement.moyen, 'carte bancaire (Stripe)'); assert.equal(f.paiement.reference, 'pi_cs_test_1');
  assert.equal(f.retractation.renonciation_le, new Date(FIXE).toISOString());
  // la facture du client (page « Mon compte ») : libellé, mention de TVA, renonciation, pas de « du … au … »
  const fh = await (await worker.fetch(get('/compte/api/facture?n=' + f.numero, { Cookie: c }), env)).text();
  assert.match(fh, /Étude Kalshi vs Pinnacle — rapport complet/); assert.match(fh, /TVA non applicable, art\. 293 B du CGI/);
  assert.match(fh, /renonciation au droit de rétractation/); assert.doesNotMatch(fh, /du \d\d\/\d\d\/\d{4} au/);
  assert.match(mails.at(-1).subject, /Ton étude est disponible · facture F2026-/);
  // l'acheteur voit le rapport (badge « Acheté ») ; Mon compte liste l'achat ; il ne devient pas abonné
  const pr = await page(env, c);
  assert.match(pr.h, /rapport complet<\/h1>/); assert.match(pr.h, /Acheté/);
  const moi = (await (await worker.fetch(get('/compte/api/moi', { Cookie: c }), env)).json()).compte;
  assert.deepEqual(moi.achats, ['etude_kalshi']);
  assert.equal(moi.jusqu_au, jours(5));
  // Stripe renvoie le même événement : ignoré
  assert.equal((await (await wh(env, corps)).json()).deja, true);
  assert.equal((await compte(C, 'achat@exemple.fr')).factures.length, 1);
  // compte sans abonnement : l'achat n'ouvre pas Plus
  const c2 = await client(env, mails, 'nu@exemple.fr');
  await worker.fetch(post('/compte/api/achat', { produit: 'etude_kalshi', demande: true, renonce: true }, { Cookie: c2 }), env);
  const meta2 = { compte: sessions.at(-1).p.get('metadata[compte]'), produit: 'etude_kalshi', montant: '19.99' };
  assert.equal((await (await wh(env, evenement('cs_test_2', meta2, 1999))).json()).achat, true);
  const m2 = (await (await worker.fetch(get('/compte/api/moi', { Cookie: c2 }), env)).json()).compte;
  assert.equal(m2.abonne, false); assert.equal(m2.jusqu_au, null); assert.equal(m2.paye_reel, false);
  assert.equal((await compte(C, 'nu@exemple.fr')).factures[0] > f.numero, true);      // même compteur, sans trou
});

test('1100 : rapport et images protégés (403/404 sans accès), aucune route JSON', async () => {
  const { env, mails, C } = monde();
  const img = (c, nom = 'kalshi_pinnacle_tennis.png', base = SITE, h = {}) => worker.fetch(get('/etudes/kalshi/img/' + nom, { ...(c ? { Cookie: c } : {}), ...h }, base), env);
  assert.equal((await img(null)).status, 403);
  const c = await client(env, mails, 'mois@exemple.fr');
  await poser(C, 'mois@exemple.fr', (u) => { u.acces = { formule: 'mois', jusqu_au: jours(20) }; });
  const r403 = await img(c);
  assert.equal(r403.status, 403); assert.doesNotMatch(await r403.text(), /PNG/);
  for (const ch of ['/etudes/kalshi.json', '/etudes/kalshi/rapport.json', '/etudes/kalshi/img/../kalshi_pinnacle_complete.json', '/etudes/kalshi/img/kalshi_pinnacle_complete.json']) {
    const r = await worker.fetch(get(ch, { Cookie: c }), env);
    assert.ok([403, 404].includes(r.status), ch + ' ' + r.status);
    assert.doesNotMatch(await r.text(), /comparables_avant|4632/);
  }
  assert.equal((await worker.fetch(get('/prive/etudes/kalshi_pinnacle_complete.json'), env)).status, 401);
  assert.equal((await worker.fetch(get('/prive/etudes/kalshi_pinnacle_complete.json', { 'X-Cle': CLE }), env)).status, 404);
  // avec accès : l'image, privée ; un autre nom : 404
  await poser(C, 'mois@exemple.fr', (u) => { u.acces = { formule: 'annee', jusqu_au: jours(300) }; });
  const ok = await img(c);
  assert.equal(ok.status, 200); assert.equal(ok.headers.get('Content-Type'), 'image/png'); assert.equal(ok.headers.get('Cache-Control'), 'private, no-store');
  assert.equal((await img(c, 'autre.png')).status, 404);
  assert.equal((await img(c, 'kalshi_pinnacle_complete.json')).status, 404);
  const { h } = await page(env, c);
  assert.match(h, /src="\/etudes\/kalshi\/img\/kalshi_pinnacle_tennis\.png"/);
  assert.match(h, /src="\/etudes\/kalshi\/img\/kalshi_pinnacle_circuits\.png"/);
  // la clé du Lab (adresse technique) ouvre le rapport et les images
  assert.equal((await img(null, 'kalshi_pinnacle_tennis.png', TECH, { 'X-Cle': CLE })).status, 200);
  const lab = await page(env, null, '', TECH, { 'X-Cle': CLE });
  assert.match(lab.h, /Accès Lab/);
  // sans clé sur l'adresse technique : redirigé vers gamesetalgo.com (jamais le rapport)
  const t = await worker.fetch(get('/etudes/kalshi', { Accept: 'text/html' }, TECH), env);
  assert.equal(t.status, 302); assert.equal(t.headers.get('Location'), SITE + '/etudes/kalshi');
});

test('1100 : rendu complet depuis le JSON (tableaux, avance, appariement, méthode, limites, Polymarket « bientôt »)', async () => {
  const h = pageRapport({ lang: 'fr', rapports: { kalshi_pinnacle: RAPPORT }, images: ['kalshi_pinnacle_tennis.png'], acces: 'achat' });
  for (const x of ['Par tranche de probabilité du favori', '50–60 %', '+3,22', 'Par circuit', 'Challenger', 'Sans écart systématique', 'Avant le début', 'En direct',
    '&gt; 24 h', 'oct. 2026', 'nov. 2026', 'Qui bouge en premier ?', 'bougent ensemble', '<svg', 'résolution insuffisante', 'Appariement et données', '92,3 %',
    '4\u202f500 / 200 / 100', 'Méthode', 'Shin', 'Limites', 'toutes les ~6 minutes', 'aucun conseil de pari', 'Polymarket ↔ Pinnacle', 'Polymarket ↔ Kalshi', 'Bientôt',
    'Étude du 20/12/2026', 'Tennis : Kalshi et Pinnacle donnent le même prix']) assert.ok(h.includes(x), x);
  assert.doesNotMatch(h, /\bvalue\b/i);
  // un rapport Polymarket au même schéma apparaît dès qu'il existe ; le champ « source » est affiché
  const h2 = pageRapport({ lang: 'en', rapports: { kalshi_pinnacle: { ...RAPPORT, source: 'coffre R2' }, polymarket_pinnacle: { ...RAPPORT, date_etude: '27/12/2026' } }, acces: 'abonnement' });
  assert.match(h2, /Study of 27\/12\/2026/); assert.match(h2, /Source : coffre R2/); assert.match(h2, /Coming soon/);   // Polymarket ↔ Kalshi toujours à venir
  assert.match(h2, /Download as PDF/);
});

test('1100 : sans rapport au coffre — « étude en cours » (avec ou sans accès), pas de bouton d’achat', async () => {
  const { env, mails, C } = monde({ rapport: false, images: false });
  const { h } = await page(env, null);
  assert.match(h, /L’étude est en cours/); assert.doesNotMatch(h, /id="acheter"/);
  const c = await client(env, mails, 'rien@exemple.fr');
  assert.doesNotMatch((await page(env, c)).h, /id="acheter"/);
  await poser(C, 'rien@exemple.fr', (u) => { u.acces = { formule: 'admin' }; });
  const a = await page(env, c);
  assert.match(a.h, /Étude en cours/); assert.match(a.h, /Accès administrateur/);
  assert.equal((await worker.fetch(get('/etudes/kalshi/img/kalshi_pinnacle_tennis.png', { Cookie: c }), env)).status, 404);
  assert.match(pageVente({ lang: 'en' }), /Study in progress|study is in progress/);
});

test('1100 : retour du paiement, compte non confirmé, carte fermée', async () => {
  const { env, mails } = monde({ stripe: false });
  await worker.fetch(post('/compte/api/inscription', { email: 'pasconf@exemple.fr', mdp: 'motdepasse1' }), env);
  const cx = cookie(await worker.fetch(post('/compte/api/connexion', { email: 'pasconf@exemple.fr', mdp: 'motdepasse1' }), env));
  if (cx) assert.match((await page(env, cx)).h, /Confirme d’abord ton adresse/);
  const c = await client(env, mails, 'ok@exemple.fr');
  assert.match((await page(env, c)).h, /Le paiement par carte ouvre très bientôt/);
  assert.match((await page(env, c, '?paiement=ok')).h, /Paiement reçu : ouverture du rapport en cours/);
  assert.match((await page(env, c, '?paiement=annule')).h, /Paiement annulé : rien n’a été débité/);
});

test('1100 : carte de l’administration — nombre, montant, adresses masquées', async () => {
  const { env, mails, sessions, C } = monde();
  const c = await client(env, mails, 'acheteur.long@exemple.fr');
  await worker.fetch(post('/compte/api/achat', { produit: 'etude_kalshi', demande: true, renonce: true }, { Cookie: c }), env);
  await wh(env, evenement('cs_test_1', { compte: sessions.at(-1).p.get('metadata[compte]'), produit: 'etude_kalshi', montant: '19.99' }, 1999, { livemode: true }));
  const r = await worker.fetch(get('/compte/admin/api/etudes', { 'X-Cle': CLE }, TECH), env);
  const o = await r.json();
  assert.equal(o.ok, true); assert.equal(o.n, 1); assert.equal(o.montant, 19.99); assert.equal(o.prix, 19.99);
  assert.equal(o.ventes[0].email, 'ac***@exemple.fr');
  assert.doesNotMatch(JSON.stringify(o), /acheteur\.long@/);
  assert.deepEqual(o.rapport, { date_etude: '20/12/2026', n_matchs: 4632 });
  assert.equal((await worker.fetch(get('/compte/admin/api/etudes', {}, TECH), env)).status, 303);       // sans clé : connexion
  assert.equal((await worker.fetch(get('/compte/admin/api/etudes', { 'X-Cle': CLE }), env)).status, 404);   // jamais sur gamesetalgo.com
  const { pageAdmin } = await import('./comptes.js');
  const pa = pageAdmin();
  assert.match(pa, /Étude Kalshi \(achat à l’unité\)/); assert.match(pa, /etudeK\(\)/);
  new Function(pa.split('<script>')[1].split('</script>')[0]);                      // le script de la page reste valide (analysé, pas lancé)
  assert.ok(C.m.has('paiements/stripe/cs_test_1.json'));
  assert.equal(JSON.parse(C.m.get('paiements/stripe/cs_test_1.json')).produit, 'etude_kalshi');
});
