// 1108 (21/12/2026, Lucas : « savoir ce qui fait vendre : visites par source → comptes → achats → abonnements Plus →
// renouvellements / résiliations ») — compteurs agrégés par jour (pages, sources, posts), robots et fichiers écartés,
// cookie de provenance d'un lien marqué (30 jours, Path=/compte, refusé si « ne pas suivre »), attribution source →
// compte → achat / abonnement (metadata Stripe « source », « post »), renouvellement, échec, résiliation, paiements test
// exclus, AUCUNE adresse IP / navigateur / identifiant / adresse d'origine gardé, administration protégée et sans adresse,
// résumé Telegram du lundi une seule fois, mémoire 848 limitée à 30 jours (index.html), confidentialité FR/EN.
// Horloge FIXÉE ; bouchons R2, Stripe, Brevo, Telegram ; ne lit que workers/algo et algo/index.html.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

// ── horloge fixée (Date.now ET new Date() sans argument) ───────────────────────────────────────────────────────────
const DEBUT = Date.parse('2026-12-21T10:00:00Z');                    // un lundi
let MAINTENANT = DEBUT;
const D0 = Date;
class DateFixe extends D0 {
  constructor(...a) { if (a.length) super(...a); else super(MAINTENANT); }
  static now() { return MAINTENANT; }
}
globalThis.Date = DateFixe;

const { default: worker } = await import('./worker.js');
const E = await import('./entonnoir.js');

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com', DEV = 'https://algo.tennis-edge.workers.dev', WH = 'whsec_essai';
const VENDEUR = JSON.stringify({ nom: 'Test EI', adresse: '1 rue du Court\n50100 Cherbourg', siret: '123 456 789 00012' });
const IP = '203.0.113.77', UA = 'Mozilla/5.0 (Linux; Android 14; Pixel) AppleWebKit/537.36 Chrome/131 Mobile NavEssai1108';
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
function monde() {
  const C = r2(), mails = [], sessions = [], tg = [];
  C.m.set('site/algo/index.html', '<!doctype html><title>accueil</title>');
  C.m.set('site/algo/foot.html', '<!doctype html><title>foot</title>');
  C.m.set('site/algo/arena.html', '<!doctype html><title>arena</title>');
  globalThis.fetch = async (u, o = {}) => {
    u = String(u);
    if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    if (u.startsWith('https://api.telegram.org/')) { tg.push(JSON.parse(o.body).text); return new Response('{"ok":true}', { status: 200 }); }
    if (u.startsWith('https://api.stripe.com/v1/')) {
      const chemin = u.slice('https://api.stripe.com/v1/'.length), p = new URLSearchParams(o.body || '');
      if (chemin === 'checkout/sessions') { sessions.push(p); const n = sessions.length; return new Response(JSON.stringify({ id: 'cs_test_' + n, url: 'https://checkout.stripe.com/c/pay/cs_test_' + n }), { status: 200 }); }
      if (/^subscriptions\//.test(chemin)) return new Response(JSON.stringify({ id: chemin.split('/')[1], status: 'active', cancel_at_period_end: false,
        items: { data: [{ current_period_end: Math.floor((MAINTENANT + 92 * 86400e3) / 1000) }] } }), { status: 200 });
      return new Response('{"error":{"type":"x"}}', { status: 404 });
    }
    return new Response('x', { status: 404 });
  };
  const env = { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b', STRIPE_SECRET_KEY: 'sk_test_abc', STRIPE_WEBHOOK_SECRET: WH,
    TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1', FACTURE_VENDEUR: VENDEUR };
  return { env, C, mails, sessions, tg };
}
// une navigation de navigateur (ctx.waitUntil attendu à la fin)
async function ouvrir(W, chemin, h = {}, cf = null) {
  const att = [], ctx = { waitUntil: (p) => att.push(p) };
  const req = new Request(SITE + chemin, { headers: { 'User-Agent': UA, Accept: 'text/html', 'Sec-Fetch-Dest': 'document', 'Sec-Fetch-Mode': 'navigate',
    'CF-Connecting-IP': IP, ...h } });
  if (cf) Object.defineProperty(req, 'cf', { value: cf });
  const r = await worker.fetch(req, W.env, ctx);
  await Promise.all(att);
  return r;
}
const jour = (W, t = MAINTENANT) => JSON.parse(W.C.m.get(E.PREFIXE_JOURS + new D0(t).toISOString().slice(0, 10) + '.json') || 'null');
const ventes = (W, t = MAINTENANT) => JSON.parse(W.C.m.get(E.PREFIXE_VENTES + new D0(t).toISOString().slice(0, 10) + '.json') || 'null');
const post = (chemin, corps, h = {}) => new Request(SITE + chemin, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE, 'User-Agent': UA, 'CF-Connecting-IP': IP, ...h }, body: JSON.stringify(corps) });
const get = (chemin, h = {}, base = SITE) => new Request(base + chemin, { headers: h });
const cookie = (r) => (r.headers.get('Set-Cookie') || '').split(';')[0];
const lienDe = (mail, cle) => new URL(mail.htmlContent.match(/href="([^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get(cle);
async function signe(corps) {
  const t = Math.floor(Date.now() / 1000);
  const k = await crypto.subtle.importKey('raw', new TextEncoder().encode(WH), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const s = [...new Uint8Array(await crypto.subtle.sign('HMAC', k, new TextEncoder().encode(`${t}.${corps}`)))].map((x) => x.toString(16).padStart(2, '0')).join('');
  return `t=${t},v1=${s}`;
}
let NEVT = 0;
async function wh(W, type, objet) {
  const corps = JSON.stringify({ id: 'evt_' + (++NEVT), type, created: Math.floor(Date.now() / 1000), data: { object: objet } });
  const r = await worker.fetch(new Request(SITE + '/stripe/webhook', { method: 'POST', headers: { 'Stripe-Signature': await signe(corps) }, body: corps }), W.env);
  return r.status === 200 ? r.json() : { status: r.status };
}
async function client(W, email, h = {}, corps = {}) {
  await worker.fetch(post('/compte/api/inscription', { email, mdp: 'motdepasse1', ...corps }, h), W.env);
  return cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(W.mails.at(-1), 'verifier') }, h), W.env));
}
const compte = (W, c) => JSON.parse(W.C.m.get(`comptes/u/${c.split('=')[1].split('.')[0]}.json`));
const meta = (p) => { const o = {}; for (const [k, v] of p) { const m = /^metadata\[(.+)\]$/.exec(k); if (m) o[m[1]] = v; } return o; };

test('1108 : une page ouverte = compteurs du jour (source, page d’entrée, post) ; interne, robots, fichiers, préchargements écartés', async () => {
  MAINTENANT = DEBUT;
  const W = monde();
  const r = await ouvrir(W, '/?source=x&p=AB12', { Referer: 'https://t.co/xyz' });
  assert.equal(r.status, 200);
  const c = r.headers.get('Set-Cookie') || '';
  assert.match(c, /^gsa_source=x\.ab12;/);
  assert.match(c, /Path=\/compte/); assert.match(c, /HttpOnly/); assert.match(c, /Secure/); assert.match(c, /SameSite=Lax/); assert.match(c, /Max-Age=2592000/);
  assert.equal(r.headers.get('Cache-Control'), 'private, no-store');
  await ouvrir(W, '/foot', { Referer: 'https://www.google.fr/' });                                  // organique
  await ouvrir(W, '/arena', { Referer: 'https://www.lequipe.fr/tennis/article' });                 // autre site
  await ouvrir(W, '/foot', {});                                                                    // direct
  await ouvrir(W, '/foot', { Referer: SITE + '/', 'Sec-Fetch-Site': 'same-origin' });              // lien interne
  await ouvrir(W, '/?utm_source=telegram&utm_campaign=ao-1', {});                                  // utm_*
  await ouvrir(W, '/', { 'User-Agent': 'Mozilla/5.0 (compatible; Googlebot/2.1)' });               // robot déclaré
  await ouvrir(W, '/', {}, { asn: 16509 });                                                        // hébergeur
  await ouvrir(W, '/', { 'User-Agent': '' });                                                      // sans navigateur
  await ouvrir(W, '/', { 'Sec-Purpose': 'prefetch' });                                             // préchargement
  await ouvrir(W, '/donnees.json', { 'Sec-Fetch-Dest': 'empty', Accept: '*/*' });                  // un fichier
  await ouvrir(W, '/', { 'Sec-Fetch-Dest': 'iframe' });
  await ouvrir(W, '/?video=1', {});                                                                // rendu des vidéos
  await ouvrir(W, '/page-qui-n-existe-pas', {});                                                   // 404
  const x = jour(W);
  assert.deepEqual(x.v, { x: 1, google: 1, autre: 1, direct: 1, telegram: 1 });
  assert.deepEqual(x.e, { accueil: 2, foot: 2, arena: 1 });
  assert.deepEqual(x.pv, { accueil: 2, foot: 3, arena: 1 });
  assert.deepEqual(x.posts, { 'x:ab12': 1, 'telegram:ao-1': 1 });
  assert.equal(x.robots, 3);
  // vie privée : ni IP, ni navigateur, ni adresse d'origine, ni identifiant dans les compteurs
  const tout = [...W.C.m.entries()].filter(([k]) => k.startsWith('stats/')).map(([, v]) => v).join('\n');
  for (const mot of [IP, 'NavEssai1108', 'lequipe', 't.co', 'google.fr', 'Pixel']) assert.ok(!tout.includes(mot), mot);
  assert.deepEqual(Object.keys(x).sort(), ['e', 'jour', 'posts', 'pv', 'robots', 'v']);
});

test('1108 : « ne pas suivre » (GPC / DNT) = pas de cookie, compteur agrégé quand même ; source inventée → « autre »', async () => {
  MAINTENANT = DEBUT;
  const W = monde();
  const a = await ouvrir(W, '/?source=x&p=zz', { 'Sec-GPC': '1' });
  const b = await ouvrir(W, '/?source=x', { DNT: '1' });
  assert.equal(a.headers.get('Set-Cookie'), null); assert.equal(b.headers.get('Set-Cookie'), null);
  const c = await ouvrir(W, '/?source=nimporte-quoi-123&p=Q1');
  assert.match(c.headers.get('Set-Cookie'), /^gsa_source=autre\.q1;/);
  const d = await ouvrir(W, '/?source=x&p=<script>');                                               // id invalide : ignoré
  assert.match(d.headers.get('Set-Cookie'), /^gsa_source=x;/);
  const k = await ouvrir(W, '/etudes/kalshi?source=reddit&p=r1');                                  // page de l'étude (1100)
  assert.equal(k.status, 200); assert.match(k.headers.get('Set-Cookie'), /^gsa_source=reddit\.r1;/);
  assert.deepEqual(jour(W).v, { x: 3, autre: 1, reddit: 1 });
  assert.equal(jour(W).e.etude_kalshi, 1);
  assert.equal(E.normaliserSource('Twitter'), 'x'); assert.equal(E.normaliserSource('tg'), 'telegram'); assert.equal(E.normaliserSource(''), null);
  assert.equal(E.pageCle('/en/etudes/kalshi'), 'etude_kalshi'); assert.equal(E.pageCle('/foot/radar'), 'foot_radar'); assert.equal(E.pageCle('/actu/open'), 'actu');
});

test('1108 : attribution source → compte → achat de l’étude / Plus unique / Plus auto → renouvellement, échec, résiliation', async () => {
  MAINTENANT = DEBUT;
  const W = monde();
  // 1. arrivé par un post X marqué : le cookie suit l'inscription (Path=/compte)
  const ck = cookie(await ouvrir(W, '/?source=x&p=ab12', { Referer: 'https://t.co/q' }));
  const c1 = await client(W, 'aline@exemple.fr', { Cookie: ck }, { origine: 'direct:accueil' });
  assert.deepEqual(compte(W, c1).source, { s: 'x', p: 'ab12' });                                // le lien marqué passe avant 848
  await worker.fetch(post('/compte/api/acces_immediat', { demande: true, renonce: true }, { Cookie: c1 + '; ' + ck }), W.env);
  const r1 = await (await worker.fetch(post('/compte/api/carte', { formule: 'mois' }, { Cookie: c1 + '; ' + ck }), W.env)).json();
  assert.equal(r1.ok, true, JSON.stringify(r1));
  const m1 = meta(W.sessions.at(-1));
  assert.equal(m1.source, 'x'); assert.equal(m1.post, 'ab12');
  assert.equal(W.sessions.at(-1).get('payment_intent_data[metadata][source]'), 'x');
  const cents1 = Number(W.sessions.at(-1).get('line_items[0][price_data][unit_amount]'));
  const w1 = await wh(W, 'checkout.session.completed', { id: 'cs_test_1', mode: 'payment', payment_status: 'paid', currency: 'eur', amount_total: cents1, metadata: m1, livemode: true });
  assert.equal(w1.ouvert, true, JSON.stringify(w1));
  await wh(W, 'checkout.session.completed', { id: 'cs_test_1', mode: 'payment', payment_status: 'paid', currency: 'eur', amount_total: cents1, metadata: m1, livemode: true });   // doublon Stripe
  // 2. venue de Google (848, sans lien marqué) : achat de l'étude, metadata source=google
  const c2 = await client(W, 'bruno@exemple.fr', {}, { origine: 'google:match' });
  assert.deepEqual(compte(W, c2).source, { s: 'google', p: null });
  const r2_ = await (await worker.fetch(post('/compte/api/achat', { produit: 'etude_kalshi', demande: true, renonce: true }, { Cookie: c2 }), W.env)).json();
  assert.equal(r2_.ok, true, JSON.stringify(r2_));
  const m2 = meta(W.sessions.at(-1));
  assert.equal(m2.source, 'google'); assert.equal('post' in m2, false);
  const w2 = await wh(W, 'checkout.session.completed', { id: 'cs_test_2', mode: 'payment', payment_status: 'paid', currency: 'eur', amount_total: 1999, metadata: m2, livemode: true });
  assert.equal(w2.achat, true, JSON.stringify(w2));
  // 3. arrivée par Telegram : abonnement 3 mois à renouvellement automatique
  const ck3 = cookie(await ouvrir(W, '/foot?source=telegram&p=tg7'));
  const c3 = await client(W, 'carla@exemple.fr', { Cookie: ck3 });
  await worker.fetch(post('/compte/api/acces_immediat', { demande: true, renonce: true }, { Cookie: c3 + '; ' + ck3 }), W.env);
  const r3 = await (await worker.fetch(post('/compte/api/carte', { formule: 'trimestre', renouveler: true }, { Cookie: c3 + '; ' + ck3 }), W.env)).json();
  assert.equal(r3.ok, true, JSON.stringify(r3));
  const p3 = W.sessions.at(-1), m3 = meta(p3), cents3 = Number(p3.get('line_items[0][price_data][unit_amount]'));
  assert.equal(m3.source, 'telegram'); assert.equal(p3.get('subscription_data[metadata][source]'), 'telegram'); assert.equal(p3.get('subscription_data[metadata][post]'), 'tg7');
  const w3 = await wh(W, 'checkout.session.completed', { id: 'cs_test_3', mode: 'subscription', payment_status: 'paid', currency: 'eur', amount_total: cents3, metadata: m3,
    subscription: 'sub_3', customer: 'cus_3', invoice: 'in_p3', livemode: true });
  assert.equal(w3.ouvert, true, JSON.stringify(w3));
  const id3 = compte(W, c3).id;
  assert.deepEqual(compte(W, c3).abonnement.source, { s: 'telegram', p: 'tg7' });
  // renouvellement payé, puis échec, puis résiliation depuis le portail Stripe
  const inv = (id, extra = {}) => ({ id, object: 'invoice', billing_reason: 'subscription_cycle', currency: 'eur', livemode: true,
    parent: { subscription_details: { subscription: 'sub_3', metadata: { compte: id3 } } }, ...extra });
  const w4 = await wh(W, 'invoice.paid', inv('in_c1', { amount_paid: cents3, lines: { data: [{ period: { start: 1, end: Math.floor((MAINTENANT + 184 * 86400e3) / 1000) } }] } }));
  assert.equal(w4.prolonge, true, JSON.stringify(w4));
  await wh(W, 'invoice.payment_failed', inv('in_c2', { amount_due: cents3, attempt_count: 1 }));
  await wh(W, 'invoice.payment_failed', inv('in_c2', { amount_due: cents3, attempt_count: 2 }));   // même facture : compté une fois
  await wh(W, 'customer.subscription.updated', { id: 'sub_3', object: 'subscription', status: 'active', cancel_at_period_end: true, metadata: { compte: id3 },
    items: { data: [{ current_period_end: Math.floor((MAINTENANT + 92 * 86400e3) / 1000) }] } });
  await wh(W, 'customer.subscription.updated', { id: 'sub_3', object: 'subscription', status: 'active', cancel_at_period_end: true, metadata: { compte: id3 },
    items: { data: [{ current_period_end: Math.floor((MAINTENANT + 92 * 86400e3) / 1000) }] } });   // répété : une seule résiliation
  // 4. un paiement Stripe en mode TEST ne compte pas
  const c5 = await client(W, 'dede@exemple.fr', { Cookie: ck });
  await worker.fetch(post('/compte/api/acces_immediat', { demande: true, renonce: true }, { Cookie: c5 + '; ' + ck }), W.env);
  await worker.fetch(post('/compte/api/carte', { formule: 'mois' }, { Cookie: c5 + '; ' + ck }), W.env);
  const m5 = meta(W.sessions.at(-1)), cents5 = Number(W.sessions.at(-1).get('line_items[0][price_data][unit_amount]'));
  await wh(W, 'checkout.session.completed', { id: 'cs_test_' + W.sessions.length, mode: 'payment', payment_status: 'paid', currency: 'eur', amount_total: cents5, metadata: m5, livemode: false });

  const v = ventes(W);
  assert.deepEqual(v.c.compte, { x: 2, google: 1, telegram: 1 });
  assert.deepEqual(v.c.abo, { x: 1, telegram: 1 });
  assert.deepEqual(v.c.achat, { google: 1 });
  assert.deepEqual(v.c.renouvellement, { telegram: 1 });
  assert.deepEqual(v.c.echec, { telegram: 1 });
  assert.deepEqual(v.c.resiliation, { telegram: 1 });
  assert.deepEqual(v.abo, { 'mois|unique|x': 1, 'trimestre|auto|telegram': 1 });
  assert.equal(v.tests, 1);
  assert.equal(v.eur.total, cents1 + 1999 + 2 * cents3);
  assert.deepEqual(v.eur.src, { x: cents1, google: 1999, telegram: 2 * cents3 });
  assert.deepEqual(v.eur.type, { unique: cents1, achat: 1999, auto: cents3, renouvellement: cents3 });
  assert.deepEqual(v.posts['x:ab12'], { compte: 2, abo: 1, eur: cents1 });
  assert.deepEqual(v.posts['telegram:tg7'], { compte: 1, abo: 1, eur: 2 * cents3, renouvellement: 1, echec: 1, resiliation: 1 });
  // jamais d'e-mail ni d'identifiant de compte dans les compteurs
  const tout = [...W.C.m.entries()].filter(([k]) => k.startsWith('stats/entonnoir/')).map(([, x]) => x).join('\n');
  for (const mot of ['@', id3, compte(W, c1).id, 'cs_test', 'sub_3', 'cus_', IP]) assert.ok(!tout.includes(mot), mot);
  // la source fait partie des données téléchargeables du compte (droit d'accès)
  const ex = await (await worker.fetch(get('/compte/api/export', { Cookie: c1 }), W.env)).json();
  assert.deepEqual(ex.source, { s: 'x', p: 'ab12' });

  // 5. tableau de bord : entonnoir par source, posts, abonnements, revenu
  const st = await (await worker.fetch(get('/compte/admin/api/ventes_sources?periode=7', { 'X-Cle': CLE }, DEV), W.env)).json();
  assert.equal(st.ok, true);
  const sx = st.sources.find((s) => s.source === 'x'), stg = st.sources.find((s) => s.source === 'telegram');
  assert.equal(sx.visites, 1); assert.equal(sx.comptes, 2); assert.equal(sx.ventes, 1); assert.equal(sx.t_compte, 200);
  assert.equal(stg.eur, 2 * cents3); assert.equal(stg.abos_auto, 1); assert.equal(stg.renouvellements, 1);
  assert.equal(st.sources[0].source, 'telegram');                                                // trié par revenu
  assert.equal(st.posts[0].post, 'tg7'); assert.equal(st.posts[0].visites, 1);
  assert.equal(st.total.eur, cents1 + 1999 + 2 * cents3); assert.equal(st.paiements_test, 1);
  assert.deepEqual(st.abonnements.sort((a, b) => a.formule.localeCompare(b.formule)), [{ formule: 'mois', mode: 'unique', n: 1 }, { formule: 'trimestre', mode: 'auto', n: 1 }]);
  const brut = JSON.stringify(st);
  assert.ok(!brut.includes('@') && !brut.includes(id3));
  const st30 = await (await worker.fetch(get('/compte/admin/api/ventes_sources?periode=tout', { 'X-Cle': CLE }, DEV), W.env)).json();
  assert.equal(st30.total.comptes, 4);
});

test('1108 : la fenêtre de 7 jours exclut les jours plus anciens ; 30 jours et « depuis le début » les reprennent', async () => {
  const W = monde();
  MAINTENANT = DEBUT - 20 * 86400e3;
  await ouvrir(W, '/?source=x');
  await E.noterVente(W.env, 'achat', { src: { s: 'x' }, montant: 19.99 });
  MAINTENANT = DEBUT;
  await ouvrir(W, '/?source=x');
  const s7 = await E.statsVentes(W.env, '7'), s30 = await E.statsVentes(W.env, '30'), st = await E.statsVentes(W.env, 'tout');
  assert.equal(s7.total.visites, 1); assert.equal(s7.total.eur, 0);
  assert.equal(s30.total.visites, 2); assert.equal(s30.total.eur, 1999);
  assert.equal(st.total.visites, 2); assert.equal(st.periode.depuis, null);
});

test('1108 : administration protégée (jamais sur gamesetalgo.com, clé exigée), carte dans /compte/admin, aucune adresse, pas d’export', async () => {
  MAINTENANT = DEBUT;
  const W = monde();
  await client(W, 'eve@exemple.fr');
  assert.equal((await worker.fetch(get('/compte/admin/ventes'), W.env)).status, 404);
  assert.equal((await worker.fetch(get('/compte/admin/api/ventes_sources'), W.env)).status, 404);
  assert.equal((await worker.fetch(get('/compte/admin/ventes', {}, DEV), W.env)).status, 303);
  assert.equal((await worker.fetch(get('/compte/admin/api/ventes_sources', {}, DEV), W.env)).status, 303);
  const r = await worker.fetch(get('/compte/admin/ventes', { 'X-Cle': CLE }, DEV), W.env);
  assert.equal(r.status, 200);
  assert.match(r.headers.get('Cache-Control'), /no-store/); assert.equal(r.headers.get('X-Robots-Tag'), 'noindex');
  const h = await r.text();
  assert.ok(h.includes('📈 Ventes et sources') && h.includes('Posts les plus efficaces') && h.includes('?source='));
  assert.ok(!/csv|download|télécharger/i.test(h), 'aucun export');
  assert.ok(!h.includes('@exemple'));
  const adm = await (await worker.fetch(get('/compte/admin', { 'X-Cle': CLE }, DEV), W.env)).text();
  assert.ok(adm.includes('id="vsrc"') && adm.includes('/compte/admin/ventes') && adm.includes('function ventesSrc('));
  // les scripts des deux pages se compilent (aucune erreur de syntaxe)
  for (const page of [h, adm]) for (const m of page.matchAll(/<script>([\s\S]*?)<\/script>/g)) assert.doesNotThrow(() => new vm.Script(m[1]));
  // le générateur produit le format attendu (exécuté dans un bac à sable, sans réseau)
  const el = {}, doc = { getElementById: (id) => el[id] || (el[id] = { id, value: id === 'gs' ? 'x' : id === 'gp' ? '/foot' : '', addEventListener() {}, set innerHTML(v) { this._h = v; }, hidden: false, textContent: '' }),
    querySelectorAll: () => [] };
  const code = h.match(/<script>([\s\S]*?)<\/script>/)[1];
  vm.runInNewContext(code, { document: doc, fetch: () => new Promise(() => {}), navigator: {}, Date: D0, Math, String, Number, encodeURIComponent, Promise });
  assert.match(el.gl.textContent, /^https:\/\/gamesetalgo\.com\/foot\?source=x&p=\d{4}[a-z]$/);
});

test('1108 : résumé Telegram du lundi matin, une seule fois par semaine, avec meilleure source et meilleur post', async () => {
  const W = monde();
  MAINTENANT = DEBUT;                                                                              // lundi 21/12 : activité de la semaine
  await ouvrir(W, '/?source=x&p=ab12', { Referer: 'https://t.co/a' });
  await ouvrir(W, '/foot', { Referer: 'https://www.google.com/' });
  await E.noterVente(W.env, 'compte', { src: { s: 'x', p: 'ab12' } });
  await E.noterVente(W.env, 'abo', { src: { s: 'x', p: 'ab12' }, formule: 'annee', mode: 'auto', montant: 49.99 });
  MAINTENANT = Date.parse('2026-12-27T09:00:00Z');                                                 // dimanche : rien
  assert.equal(await E.resumeHebdoVentes(W.env), 'hors_heure');
  MAINTENANT = Date.parse('2026-12-28T05:30:00Z');                                                 // lundi 6 h 30 (Paris) : trop tôt
  assert.equal(await E.resumeHebdoVentes(W.env), 'hors_heure');
  MAINTENANT = Date.parse('2026-12-28T07:07:00Z');                                                 // lundi 8 h 07 (Paris)
  assert.equal(await E.resumeHebdoVentes(W.env), 'envoye');
  MAINTENANT = Date.parse('2026-12-28T08:07:00Z');
  assert.equal(await E.resumeHebdoVentes(W.env), 'deja');
  assert.equal(W.tg.length, 1);
  const t = W.tg[0];
  assert.match(t, /semaine du 21\/12 au 27\/12/);
  assert.match(t, /Visites : 2 \(/); assert.match(t, /Comptes créés : 1/); assert.match(t, /Ventes : 1 /); assert.match(t, /Revenu : 49,99 €/);
  assert.match(t, /Meilleure source : X \(Twitter\)/); assert.match(t, /Meilleur post : X \(Twitter\) « ab12 »/);
  for (const mot of ['@', IP, 'cote', 'pari']) assert.ok(!t.includes(mot), mot);
  // le cron horaire du worker l'appelle
  const src = fs.readFileSync(new URL('./worker.js', import.meta.url), 'utf-8');
  assert.ok(src.includes('resumeHebdoVentes(env).catch(() => null)'));
  // les jours de plus de 25 mois sont effacés au passage
  const W2 = monde();
  W2.C.m.set(E.PREFIXE_JOURS + '2024-01-01.json', '{"jour":"2024-01-01","v":{"x":1}}');
  W2.C.m.set(E.PREFIXE_JOURS + '2026-12-01.json', '{"jour":"2026-12-01","v":{"x":1}}');
  MAINTENANT = Date.parse('2026-12-28T07:07:00Z');
  assert.equal(await E.resumeHebdoVentes(W2.env), 'envoye');
  assert.equal(W2.C.m.has(E.PREFIXE_JOURS + '2024-01-01.json'), false);
  assert.equal(W2.C.m.has(E.PREFIXE_JOURS + '2026-12-01.json'), true);
});

test('1108 : algo/index.html — provenance 848 oubliée après 30 jours, rien si « ne pas suivre » ; confidentialité FR et EN', async () => {
  const page = fs.readFileSync(new URL('../../algo/index.html', import.meta.url), 'utf-8');
  assert.equal(page.split('href="methode.html"').length - 1, 2);
  assert.ok(!page.includes('capture'));
  const s = page.match(/<script>(\/\* 848[\s\S]*?)<\/script>/)[1];
  const lancer = (stock, { search = '', referrer = '', gpc = false } = {}) => {
    const L = { getItem: (k) => (k in stock ? stock[k] : null), setItem: (k, v) => { stock[k] = String(v); }, removeItem: (k) => { delete stock[k]; } };
    vm.runInNewContext(s, { localStorage: L, location: { search, pathname: '/', hostname: 'gamesetalgo.com' }, document: { referrer }, navigator: { globalPrivacyControl: gpc },
      URLSearchParams, URL, Date: DateFixe, String });
    return stock;
  };
  MAINTENANT = DEBUT;
  assert.equal(lancer({}, { search: '?source=x' }).gsa_origine, 'x:accueil');
  assert.equal(lancer({}, { search: '?source=x' }).gsa_origine_t, String(DEBUT));
  const frais = lancer({ gsa_origine: 'google:match', gsa_origine_t: String(DEBUT - 5 * 86400e3) }, { search: '?source=x' });
  assert.equal(frais.gsa_origine, 'google:match');                                               // moins de 30 jours : gardée
  const vieux = lancer({ gsa_origine: 'google:match', gsa_origine_t: String(DEBUT - 31 * 86400e3) }, { search: '?source=x' });
  assert.equal(vieux.gsa_origine, 'x:accueil');                                                  // plus de 30 jours : oubliée
  const ancien = lancer({ gsa_origine: 'google:match' }, {});                                    // d'avant 1108 (sans date)
  assert.equal(ancien.gsa_origine, 'direct:accueil');
  assert.deepEqual(lancer({}, { search: '?source=x', gpc: true }), {});                          // « ne pas suivre »
  assert.ok(page.includes("localStorage.setItem('gsa_origine',s+':'+l)"));                       // 848 inchangé
  const conf = page.slice(page.indexOf("if (page === 'confidentialite')"), page.indexOf("<h2>Conditions d'utilisation</h2>"));
  assert.ok(conf.includes('« gsa_source »') && conf.includes('30 jours au plus') && conf.includes('Provenance des inscriptions et des achats'));
  assert.ok(conf.includes('"gsa_source"') && conf.includes('Where sign-ups and purchases come from') && conf.includes('30 days at most'));
  assert.ok(conf.includes('nous ne présentons pas cette provenance comme une mesure d\'audience anonyme'));
  assert.ok(!conf.includes('un seul cookie') && !conf.includes('single cookie'));
});
