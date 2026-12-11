// Paquet 888 (Lucas, 11/12/2026 : « ok pour le mail du lundi ») : la lettre du lundi aux comptes gratuits — rien sans
// test puis activation, le lundi dès 8 h (Paris), une fois par semaine et par compte, jamais aux abonnés Plus ni aux
// désinscrits, lien de désinscription, aucune cote.
import test from 'node:test';
import assert from 'node:assert/strict';
import { envoiHebdo, adminHebdo, mailHebdo, paris, eligible } from './hebdo.js';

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
  const env = { CLE_PRIVEE: 'k'.repeat(40), COFFRE: C, BREVO_API_KEY: 'b', ADMIN_EMAIL: 'admin@ex.fr', TELEGRAM_TOKEN: 't', TELEGRAM_CHAT_ID: '1' };
  return { env, C, mails, alertes };
}
const LUNDI_9H = Date.parse('2026-12-14T08:00:00Z');   // lundi 14/12/2026, 9 h à Paris
const compte = (id, d = {}) => ({ id, email: id + '@ex.fr', verifie: true, lang: 'fr', ...d });
function site(C) {
  const A = {};
  for (let i = 0; i < 12; i++) A['m' + i] = { debut: '2026-12-1' + (i % 2 ? '0' : '1') + 'T12:00:00Z', circuit: 'ATP', home: 'Jannik Sinner', away: 'B' + i,
    prevu: { p_home: 0.8 }, reel: { gagnant: i < 9 ? 'home' : 'away', score: '6-4 6-4' } };
  C.m.set('site/algo/site_plus.json', JSON.stringify({ apres_match: A }));
  C.m.set('prive/site/hebdo.json', JSON.stringify({ semaine: '2026-W51', curiosite: { fr: 'Carlos Alcaraz gagne 80 % de ses matchs allés au set décisif (24 sur 30).',
    en: 'Carlos Alcaraz wins 80% of his deciding-set matches (24 of 30).', url: '/records#curiosites-atp' },
  a_suivre: [{ home: 'Jannik Sinner', away: 'Carlos Alcaraz', tournoi: 'Exhibition', circuit: 'ATP', debut: '2026-12-15T18:00', fav: 'Jannik Sinner', pct: 56 }] }));
}

test('888 : heure de Paris et semaine ISO', () => {
  assert.deepEqual(paris(LUNDI_9H), { j: 1, h: 9, lundi: '2026-12-14', semaine: '2026-W51' });
  assert.equal(paris(Date.parse('2026-12-14T06:30:00Z')).h, 7);
  assert.equal(paris(Date.parse('2027-01-04T10:00:00Z')).semaine, '2027-W01');
  assert.equal(paris(Date.parse('2026-12-31T10:00:00Z')).semaine, '2026-W53');
});

test('888 : rien sans activation ; activation seulement après un test', async () => {
  const { env, C, mails } = monde();
  site(C);
  C.m.set('comptes/u/aaa111.json', JSON.stringify(compte('aaa111')));
  assert.equal(await envoiHebdo(env, LUNDI_9H), null);
  const req = (action) => new Request('https://x.workers.dev/compte/admin/api/hebdo', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action }) });
  const url = new URL('https://x.workers.dev/compte/admin/api/hebdo');
  let r = await (await adminHebdo(req('activer'), env, url)).json();
  assert.equal(r.ok, false);
  r = await (await adminHebdo(req('test'), env, url)).json();
  assert.equal(r.ok, true);
  assert.equal(mails.length, 2);
  assert.ok(mails[0].subject.startsWith('[TEST] '));
  r = await (await adminHebdo(req('activer'), env, url)).json();
  assert.equal(r.ok, true);
  assert.equal(await adminHebdo(new Request('https://x.workers.dev/autre'), env, new URL('https://x.workers.dev/autre')), null);
});

test('888 : le lundi dès 8 h, aux comptes gratuits seulement, une fois par semaine', async () => {
  const { env, C, mails, alertes } = monde();
  site(C);
  C.m.set('hebdo/etat.json', JSON.stringify({ actif: '2026-12-11T00:00:00Z', test_le: '2026-12-11T00:00:00Z' }));
  const plus = { acces: { formule: 'mois', jusqu_au: '2027-01-31T00:00:00Z', paye: true } };
  for (const u of [compte('aaa111'), compte('bbb222', { lang: 'en' }), compte('ccc333', plus), compte('ddd444', { sans_annonces: '2026-12-01' }),
    compte('eee555', { verifie: false })]) C.m.set(`comptes/u/${u.id}.json`, JSON.stringify(u));
  assert.equal(await envoiHebdo(env, Date.parse('2026-12-14T06:30:00Z')), null);          // 7 h 30 à Paris : trop tôt
  assert.equal(await envoiHebdo(env, Date.parse('2026-12-17T10:00:00Z')), null);          // jeudi : trop tard
  const r = await envoiHebdo(env, LUNDI_9H);
  assert.deepEqual(r, { envoyes: 2, reste: false });
  assert.deepEqual(mails.map((m) => m.to[0].email).sort(), ['aaa111@ex.fr', 'bbb222@ex.fr']);
  const fr = mails.find((m) => m.to[0].email === 'aaa111@ex.fr'), en = mails.find((m) => m.to[0].email === 'bbb222@ex.fr');
  assert.match(fr.subject, /^La semaine de l'algo : 9 vainqueurs trouvés sur 12$/);
  assert.match(en.subject, /^The algo's week: 9 winners found out of 12$/);
  for (const x of ['Le bilan de la semaine', 'Carlos Alcaraz gagne 80 %', 'À suivre cette semaine', 'Jannik Sinner – Carlos Alcaraz', 'Passer à Plus', 'stop-annonces']) assert.ok(fr.htmlContent.includes(x), x);
  assert.ok(fr.headers['List-Unsubscribe'].includes('/compte/stop-annonces?i=aaa111'));
  for (const m of mails) assert.doesNotMatch(m.htmlContent + m.textContent, /\bcotes?\b|\bodds\b|pinnacle|march[ée]|\bvalue\b/i);
  assert.equal(JSON.parse(C.m.get('comptes/u/aaa111.json')).hebdo, '2026-W51');
  assert.ok(alertes.some((a) => a.includes('lettre du lundi 2026-W51 envoyée')));
  assert.equal(await envoiHebdo(env, LUNDI_9H + 3600e3), null);                         // semaine finie : plus rien
  assert.equal(mails.length, 2);
});

test('888 : rien une semaine sans bilan ni curiosité', async () => {
  const { env, C, mails } = monde();
  C.m.set('hebdo/etat.json', JSON.stringify({ actif: '2026-12-11T00:00:00Z', test_le: '2026-12-11T00:00:00Z' }));
  C.m.set('comptes/u/aaa111.json', JSON.stringify(compte('aaa111')));
  assert.deepEqual(await envoiHebdo(env, LUNDI_9H), { envoyes: 0, reste: false });
  assert.equal(mails.length, 0);
  assert.ok(JSON.parse(C.m.get('hebdo/etat.json')).semaines['2026-W51'].rien);
});

test('888 : sans bilan, la curiosité seule ; le marqueur de la semaine', () => {
  const m = mailHebdo('fr', 'https://gamesetalgo.com', 'https://gamesetalgo.com/compte/stop-annonces?i=x&s=y', null,
    { curiosite: { fr: 'Une curiosité.', en: 'A curiosity.', url: '/records' }, a_suivre: [] });
  assert.equal(m.sujet, "La semaine de l'algo");
  assert.ok(m.html.includes('Une curiosité.') && !m.html.includes('Le bilan de la semaine') && !m.html.includes('À suivre'));
  assert.equal(eligible(compte('a', { hebdo: '2026-W51' }), '2026-W51'), false);
  assert.equal(eligible(compte('a', { hebdo: '2026-W50' }), '2026-W51'), true);
});
