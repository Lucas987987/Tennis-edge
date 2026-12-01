// Paquet 602 (Lucas, 01/12/2026) : « si la demande de souscription n'est pas validée 4 jours après la relance, la demande
// est annulée automatiquement » ; « pouvoir supprimer les messages reçus des clients ».
import test from 'node:test';
import assert from 'node:assert/strict';
import { relancesDemandes, annulationsDemandes, mailAnnulationDemande, RELANCE_H } from './ventes.js';
import { relanceDe, annulationDe, ANNULE_J, supprimerMessage } from './comptes.js';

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
const T0 = Date.parse('2026-11-28T10:00:00Z'), H = 3600e3, J = 86400e3;
const compte = (id, d = {}) => ({ id, email: id + '@ex.fr', verifie: true, lang: 'fr', demande: { le: new Date(T0).toISOString(), formule: 'semaine', montant: 5.99, fondateur: false }, ...d });

test('602 : annulée 4 jours après la relance, une seule fois, avec e-mail et alerte', async () => {
  const { env, C, mails, alertes } = monde();
  C.m.set('comptes/u/aaa111.json', JSON.stringify(compte('aaa111')));
  assert.equal(await relancesDemandes(env, T0 + RELANCE_H * H + 60e3), 1);           // relance
  const r = JSON.parse(C.m.get('comptes/u/aaa111.json'));
  assert.equal(r.relance_le, new Date(T0 + RELANCE_H * H + 60e3).toISOString());
  const tR = Date.parse(r.relance_le);
  assert.equal(await annulationsDemandes(env, tR + ANNULE_J * J - 60e3), 0);         // pas encore
  assert.ok(JSON.parse(C.m.get('comptes/u/aaa111.json')).demande);
  assert.equal(await annulationsDemandes(env, tR + ANNULE_J * J + 60e3), 1);         // 4 jours après la relance
  const u = JSON.parse(C.m.get('comptes/u/aaa111.json'));
  assert.equal(u.demande, null);
  assert.ok(u.annulation_auto && /annulee automatiquement/.test(u.historique.at(-1).demande));
  const m = mails.at(-1);
  assert.equal(m.subject, "Ta demande d'accès Plus a été annulée");
  for (const x of ['4 jours après notre rappel', 'GSA-AAA111', "Rien n'est dû", 'refaire une demande']) assert.ok(m.textContent.includes(x), x);
  assert.ok(alertes.some((a) => a.includes('annul') && a.includes('automatiquement')));
  assert.equal(await annulationsDemandes(env, tR + 10 * J), 0);                       // jamais deux fois
});

test('602 : payée, annulée, remplacée ou abonnée entre-temps : pas d\'annulation ; index construit pour les relances d\'avant', async () => {
  const { env, C, mails } = monde();
  const le = new Date(T0).toISOString();
  const vieux = compte('bbb222', { relance_demande: le, historique: [{ le: new Date(T0 + 50 * H).toISOString(), demande: 'relance 48 h envoyée' }] });
  const paye = compte('ccc333', { relance_demande: le, acces: { formule: 'semaine', jusqu_au: '2027-01-01T00:00:00Z', paye: true } });
  const remplace = compte('ddd444', { relance_demande: '2026-11-20T10:00:00Z' });  // relance d'une ancienne demande
  for (const u of [vieux, paye, remplace]) C.m.set(`comptes/u/${u.id}.json`, JSON.stringify(u));
  assert.equal(relanceDe(vieux), new Date(T0 + 50 * H).toISOString());                // date lue dans l'historique
  assert.equal(annulationDe(vieux), new Date(T0 + 50 * H + ANNULE_J * J).toISOString());
  assert.equal(relanceDe(remplace), null);
  assert.equal(await annulationsDemandes(env, T0 + 50 * H + ANNULE_J * J + 60e3), 1);
  assert.deepEqual(Object.keys(JSON.parse(C.m.get('comptes/annulations_demandes.json'))), []);
  assert.equal(JSON.parse(C.m.get('comptes/u/bbb222.json')).demande, null);
  assert.ok(JSON.parse(C.m.get('comptes/u/ccc333.json')).demande);                     // abonné : rien
  assert.ok(JSON.parse(C.m.get('comptes/u/ddd444.json')).demande);                     // nouvelle demande pas relancée
  assert.equal(mails.length, 1);
});

test('602 : e-mail en anglais', () => {
  const m = mailAnnulationDemande(compte('fff666', { lang: 'en' }), 'https://gamesetalgo.com');
  assert.equal(m.sujet, 'Your Plus access request was cancelled');
  assert.ok(m.texte.includes('GSA-FFF666') && m.texte.includes('Nothing is owed'));
});

test('602 : supprimer un message — fichier effacé et copie retirée du compte', async () => {
  const { env, C } = monde();
  const msg = { le: '2026-11-28T22:20:00.000Z', sujet: 'paiement', texte: "J'ai fais le virement" };
  C.m.set('comptes/u/ggg777.json', JSON.stringify({ id: 'ggg777', email: 'g@ex.fr', messages: [{ le: '2026-11-27T10:00:00.000Z', sujet: 'autre', texte: 'bonjour' }, msg] }));
  const cle = 'comptes/messages/ggg777/20261128222000-abcdef12.json';
  C.m.set(cle, JSON.stringify({ cle, ...msg, email: 'g@ex.fr' }));
  assert.deepEqual(await supprimerMessage(env, cle, JSON.parse(C.m.get(cle))), { ok: true });
  assert.equal(C.m.has(cle), false);
  assert.deepEqual(JSON.parse(C.m.get('comptes/u/ggg777.json')).messages.map((x) => x.texte), ['bonjour']);
});
