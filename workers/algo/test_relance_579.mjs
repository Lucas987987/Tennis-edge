// Paquet 579 (Lucas, 30/11/2026 : « il faut lui envoyer un mail automatiquement si l'accès Plus n'est pas activé sous
// 48 h ») : une demande d'abonnement sans virement après 48 h reçoit UN e-mail de relance ; Lucas est prévenu.
import test from 'node:test';
import assert from 'node:assert/strict';
import { relancesDemandes, fixerDemande, mailRelanceDemande, RELANCE_H } from './ventes.js';

function r2() {
  const m = new Map();
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, x) => { m.set(k, String(x)); return { key: k }; },
    delete: async (k) => { m.delete(k); }, list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }) };
}
function monde() {
  const C = r2(), mails = [], alertes = [];
  globalThis.fetch = async (u, o) => {
    u = String(u);
    if (u.startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); }
    if (u.startsWith('https://api.telegram.org/')) { alertes.push(String(o && o.body)); return new Response('{"ok":true}', { status: 200 }); }
    return new Response('x', { status: 404 });
  };
  const env = { CLE_PRIVEE: 'k'.repeat(40), COFFRE: C, BREVO_API_KEY: 'b', VIREMENT: JSON.stringify({ titulaire: 'Lucas', iban: 'FR76 0000' }),
    TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1' };
  return { env, C, mails, alertes };
}
const T0 = Date.parse('2026-11-28T10:00:00Z');
const compte = (id, d = {}) => ({ id, email: id + '@ex.fr', verifie: true, lang: 'fr', demande: { le: new Date(T0).toISOString(), formule: 'semaine', montant: 5.99, fondateur: false }, ...d });

test('579 : une seule relance après 48 h, avec virement, référence et annulation possible', async () => {
  const { env, C, mails } = monde();
  for (const u of [compte('aaa111'), compte('bbb222', { verifie: false }), compte('ccc333', { acces: { formule: 'mois', jusqu_au: '2026-12-31T00:00:00Z', paye: true } }),
    compte('ddd444', { demande: null })]) C.m.set(`comptes/u/${u.id}.json`, JSON.stringify(u));
  assert.equal(await relancesDemandes(env, T0 + 47 * 3600e3), 0);                    // 47 h : trop tôt
  assert.equal(mails.length, 0);
  assert.ok(C.m.has('comptes/relances_demandes.json'));
  assert.equal(await relancesDemandes(env, T0 + RELANCE_H * 3600e3 + 60e3), 1);       // 48 h : relance
  assert.equal(mails.length, 1);
  const m = mails[0];
  assert.equal(m.to[0].email, 'aaa111@ex.fr');
  assert.equal(m.subject, 'Ton accès Plus attend ton virement');
  for (const x of ['FR76 0000', 'GSA-AAA111', '5,99 €', 'Réponds simplement', 'Annule la demande']) assert.ok(m.textContent.includes(x), x);
  const u = JSON.parse(C.m.get('comptes/u/aaa111.json'));
  assert.equal(u.relance_demande, u.demande.le);
  assert.equal(await relancesDemandes(env, T0 + 80 * 3600e3), 0);                    // jamais deux fois
  assert.equal(mails.length, 1);
});

test('579 : demande payée ou annulée entre-temps : pas de relance ; nouvelle demande suivie', async () => {
  const { env, C, mails } = monde();
  C.m.set('comptes/relances_demandes.json', '{}');
  const u = { id: 'eee555', email: 'e@ex.fr', verifie: true, lang: 'en' };
  await fixerDemande(env, u, 'mois', new Date(T0).toISOString());   // 1043 : plus de semaine
  assert.equal(JSON.parse(C.m.get('comptes/relances_demandes.json')).eee555, new Date(T0).toISOString());
  C.m.set('comptes/u/eee555.json', JSON.stringify({ ...u, demande: null }));            // payée ou annulée
  assert.equal(await relancesDemandes(env, T0 + 50 * 3600e3), 0);
  assert.equal(mails.length, 0);
  assert.deepEqual(JSON.parse(C.m.get('comptes/relances_demandes.json')), {});
});

test('579 : e-mail en anglais', () => {
  const m = mailRelanceDemande(compte('fff666', { lang: 'en' }), null, 'https://gamesetalgo.com');
  assert.equal(m.sujet, 'Your Plus access is waiting for your transfer');
  assert.ok(m.texte.includes('GSA-FFF666'));
});
