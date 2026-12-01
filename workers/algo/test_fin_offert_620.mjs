// Paquet 620 — e-mail la veille de la fin d'un accès Plus offert : une seule fois par échéance, jamais pour un accès
// payé ou un compte qui a une demande en cours ; tarif fondateur s'il l'a ; lien de parrainage ; aucun conseil de pari.
import test from 'node:test';
import assert from 'node:assert/strict';
import { finsOffert, mailFinOffert, FIN_OFFERT_H } from './comptes.js';

const H = 3600e3;
function r2(comptes) {
  const m = new Map(comptes.map((u) => [`comptes/u/${u.id}.json`, JSON.stringify(u)]));
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, x) => { m.set(k, String(x)); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }) };
}
const T0 = Date.parse('2026-12-03T20:00:00Z');
const cpt = (id, h, extra = {}) => ({ id, email: `${id}@exemple.fr`, verifie: true, acces: { formule: 'offert', jusqu_au: new Date(T0 + h * H).toISOString() }, ...extra });

test('620 : la veille, une fois ; ni payé, ni demande, ni trop tôt, ni trop tard', async () => {
  const mails = [], alertes = [];
  globalThis.fetch = async (u, o) => {
    u = String(u);
    if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    if (u.startsWith('https://api.telegram.org/')) { alertes.push(JSON.parse(o.body).text); return new Response('{"ok":true}'); }
    return new Response('x', { status: 404 });
  };
  const C = r2([cpt('a', 20, { fondateur_place: 3, parrain_code: 'ABCDEFGH' }), cpt('b', 30), cpt('c', 0.5),
    cpt('d', 20, { acces: { formule: 'mois', paye: true, jusqu_au: new Date(T0 + 20 * H).toISOString() } }),
    cpt('e', 20, { demande: { formule: 'mois', montant: 9.99 } }), cpt('f', 10, { verifie: false })]);
  const env = { COFFRE: C, BREVO_API_KEY: 'b', TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1', SITE_URL: 'https://gamesetalgo.com', STRIPE_SECRET_KEY: 'rk_live_x', STRIPE_WEBHOOK_SECRET: 'whsec_y' };
  assert.equal(await finsOffert(env, T0), 1);
  assert.equal(mails.length, 1);
  const m = mails[0];
  assert.equal(m.to[0].email, 'a@exemple.fr');
  assert.match(m.subject, /Ton accès Plus se termine demain/);
  assert.match(m.htmlContent, /Tarif fondateur · place n° 3/);
  assert.match(m.htmlContent, /9,99 €/);
  assert.match(m.htmlContent, /Paiement par carte/);
  assert.match(m.htmlContent, /\?parrain=ABCDEFGH/);
  assert.match(m.htmlContent, /#plus/);
  assert.ok(!/cote|marché|Pinnacle/i.test(m.htmlContent));
  assert.ok(alertes.some((t) => /fin d'accès offert : 1 e-mail envoyé/.test(t)));
  assert.equal(await finsOffert(env, T0 + H), 0);                    // jamais deux fois pour la même échéance
  assert.equal(FIN_OFFERT_H, 24);
});

test('620 : sans place fondateur, le prix normal ; sans carte, le virement ; en anglais', () => {
  const u = cpt('x', 20);
  const fr = mailFinOffert(u, 'https://gamesetalgo.com', false, 'fr');
  assert.match(fr.html, /19,99 € \/ mois/); assert.match(fr.html, /virement/); assert.ok(!/parrain=/.test(fr.html));
  const en = mailFinOffert(u, 'https://gamesetalgo.com', true, 'en');
  assert.match(en.sujet, /Your Plus access ends tomorrow/); assert.match(en.html, /€19\.99 \/ month/);
});
