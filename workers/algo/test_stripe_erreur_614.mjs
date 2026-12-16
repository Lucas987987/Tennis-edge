// Paquet 614 — session Stripe refusée : l'alerte privée donne le code, le paramètre et le message de Stripe
// (diagnostic sans ouvrir le Dashboard), jamais la clé ; le client voit « carte indisponible ».
import test from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.js';

const CLE = 'k'.repeat(40), SITE = 'https://gamesetalgo.com';
function r2() {
  const m = new Map(), v = new Map();
  return { m,
    get: async (k) => (m.has(k) ? { body: m.get(k), size: m.get(k).length, etag: 'e' + (v.get(k) || 0), text: async () => m.get(k) } : null),
    put: async (k, x, o = {}) => {
      if (o.onlyIf && o.onlyIf.etagMatches && o.onlyIf.etagMatches !== 'e' + (v.get(k) || 0)) return null;
      m.set(k, String(x)); v.set(k, (v.get(k) || 0) + 1); return { key: k };
    },
    delete: async (k) => { m.delete(k); v.delete(k); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }) };
}
const post = (chemin, corps, h = {}) => new Request(SITE + chemin, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: SITE, ...h }, body: JSON.stringify(corps) });
const cookie = (r) => (r.headers.get('Set-Cookie') || '').split(';')[0];
const lienDe = (mail, cle) => new URL(mail.htmlContent.match(/href="([^"]+)"/)[1].replace(/&amp;/g, '&')).searchParams.get(cle);

test('614 : session refusée — message et paramètre de Stripe dans l\'alerte, pas la clé', async () => {
  const C = r2(), mails = [], alertes = [];
  globalThis.fetch = async (u, o) => {
    u = String(u);
    if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    if (u === 'https://api.stripe.com/v1/checkout/sessions') {
      return new Response(JSON.stringify({ error: { type: 'invalid_request_error', param: 'payment_method_types',
        message: 'Your account cannot currently make live charges.\nVisit the Dashboard.' } }), { status: 400 });
    }
    if (u.startsWith('https://api.telegram.org/')) { alertes.push(JSON.parse(o.body).text); return new Response('{"ok":true}', { status: 200 }); }
    return new Response('x', { status: 404 });
  };
  const env = { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b', STRIPE_SECRET_KEY: 'rk_live_secretXYZ', STRIPE_WEBHOOK_SECRET: 'whsec_y',
    TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1' };
  await worker.fetch(post('/compte/api/inscription', { email: 'c@exemple.fr', mdp: 'motdepasse1' }), env);
  const c = cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails.at(-1), 'verifier') }), env));
  await worker.fetch(post('/compte/api/acces_immediat', { demande: true, renonce: true }, { Cookie: c }), env);
  const r = await worker.fetch(post('/compte/api/carte', { formule: 'mois' }, { Cookie: c }), env);
  assert.equal(r.status, 502);
  assert.equal((await r.json()).erreur, 'carte_indisponible');
  const a = alertes.find((t) => t.includes('session refusée'));
  assert.ok(a, alertes.join(' | '));
  assert.match(a, /400 · invalid_request_error/);
  assert.match(a, /paramètre payment_method_types/);
  assert.match(a, /« Your account cannot currently make live charges\. Visit the Dashboard\. »/);
  assert.ok(!a.includes('secretXYZ') && !a.includes('c@exemple.fr'));
});

test('614 : carte seule via allowed_payment_method_types, version d\'API fixée', async () => {
  const C = r2(), mails = [], sessions = [];
  globalThis.fetch = async (u, o) => {
    u = String(u);
    if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    if (u === 'https://api.stripe.com/v1/checkout/sessions') {
      sessions.push({ p: new URLSearchParams(o.body), h: o.headers });
      return new Response(JSON.stringify({ id: 'cs_live_1', url: 'https://checkout.stripe.com/c/pay/cs_live_1' }), { status: 200 });
    }
    return new Response('{"ok":true}', { status: 200 });
  };
  const env = { CLE_PRIVEE: CLE, COFFRE: C, BREVO_API_KEY: 'b', STRIPE_SECRET_KEY: 'rk_live_x', STRIPE_WEBHOOK_SECRET: 'whsec_y' };
  await worker.fetch(post('/compte/api/inscription', { email: 'd@exemple.fr', mdp: 'motdepasse1' }), env);
  const c = cookie(await worker.fetch(post('/compte/api/verifier', { jeton: lienDe(mails.at(-1), 'verifier') }), env));
  await worker.fetch(post('/compte/api/acces_immediat', { demande: true, renonce: true }, { Cookie: c }), env);
  const r = await (await worker.fetch(post('/compte/api/carte', { formule: 'mois' }, { Cookie: c }), env)).json();
  assert.equal(r.ok, true);
  const { p, h } = sessions.at(-1);
  assert.equal(p.get('allowed_payment_method_types[0]'), 'card');
  assert.equal(p.get('payment_method_types[0]'), null);                    // refusé par Stripe depuis 2026-11-18.endive
  assert.equal(h['Stripe-Version'], '2026-11-18.endive');
  assert.equal(p.get('line_items[0][price_data][unit_amount]'), '999');   // 1043 : le mois à 9,99 €
});
