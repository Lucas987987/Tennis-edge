// Paquet 1036 (Lucas, 16/12/2026) : l'e-mail du matin — sur demande seulement, rien sans test puis activation, dès 8 h
// (Paris), une fois par jour et par compte, lien « ne plus recevoir » en un clic, aucune cote.
import test from 'node:test';
import assert from 'node:assert/strict';
import { envoiMatin, adminMatin, mailMatin, offertsDuJour, favorisDuJour, eligible, stopMatin, lienStopMatin } from './matin.js';
import { apiCompte } from './comptes.js';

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
const H9 = Date.parse('2026-12-16T08:00:00Z');   // mercredi 16/12/2026, 9 h à Paris
const compte = (id, d = {}) => ({ id, email: id + '@ex.fr', verifie: true, lang: 'fr', ...d });
function donnees(C, jour = '2026-12-16') {
  C.m.set('site/algo/site.json', JSON.stringify({ match_du_jour: { uid: 'a', jour }, match_offert: { uid: 'b', jour },
    matchs: [{ uid: 'a', home: 'Jannik Sinner', away: 'Carlos Alcaraz', tournoi: 'Exhibition', debut: '2026-12-16T17:00:00', p_home: 0.62, simulation: true },
      { uid: 'b', home: 'Iga Swiatek', away: 'Coco Gauff', tournoi: 'Exhibition', debut: '2026-12-16T15:00:00', p_home: 0.58, simulation: true },
      { uid: 'c', home: 'Arthur Fils', away: 'Ugo Humbert', tournoi: 'Exhibition', debut: '2026-12-16T13:00:00', p_home: 0.51, verrou: true },
      { uid: 'd', home: 'Passé Hier', away: 'X', debut: '2026-12-15T13:00:00', p_home: 0.7 }] }));
  C.m.set('site/algo/foot_libre.json', JSON.stringify({ offerts: ['f1'], matchs: [{ id: 'f1', dom: 'Paris SG', ext: 'Lens', comp: 'Ligue 1', debut: '2026-12-16T20:00:00Z', p: { '1n2': { 1: 0.6, N: 0.22, 2: 0.18 } } }] }));
  C.m.set('site/algo/nba_libre.json', JSON.stringify({ matchs: [{ id: 'n1', offert: true, comp: 'N', dom: { code: 'BOS', nom: 'Boston Celtics' }, ext: { code: 'LAL', nom: 'Los Angeles Lakers' }, debut: '2026-12-17T00:30:00Z', p_dom: 64 }] }));
}

test('rien sans activation, ni sans demande du compte', async () => {
  const { env, C, mails } = monde();
  donnees(C);
  C.m.set('comptes/u/a1.json', JSON.stringify(compte('a1', { mail_matin: '2026-12-15T10:00:00Z' })));
  assert.equal(await envoiMatin(env, H9), null);
  assert.equal(mails.length, 0);
  assert.equal(eligible(compte('x'), '2026-12-16'), false);                       // pas coché : jamais
  assert.equal(eligible(compte('x', { mail_matin: 'oui', verifie: false }), '2026-12-16'), false);
  assert.equal(eligible(compte('x', { mail_matin: 'oui', desactive: { le: 'x' } }), '2026-12-16'), false);
  assert.equal(eligible(compte('x', { mail_matin: 'oui', matin: '2026-12-16' }), '2026-12-16'), false);   // déjà reçu aujourd'hui
});

test('test, activation, envoi une fois par jour aux seuls inscrits', async (ctx) => {
  // 1054 : adminMatin lit l'heure réelle (Date.now) — on la fige au 16/12 9 h, sinon le test casse dès le lendemain
  const dn = Date.now; Date.now = () => H9; ctx.after(() => { Date.now = dn; });
  const { env, C, mails, alertes } = monde();
  donnees(C);
  C.m.set('comptes/u/a1.json', JSON.stringify(compte('a1', { mail_matin: '2026-12-15T10:00:00Z', favoris: { joueurs: ['Arthur Fils', 'ft:eq:L1:Paris SG'], matchs: [] } })));
  C.m.set('comptes/u/a2.json', JSON.stringify(compte('a2')));                       // pas inscrit
  C.m.set('comptes/u/a3.json', JSON.stringify(compte('a3', { mail_matin: 'x', lang: 'en' })));
  const req = (a) => new Request('https://w.dev/compte/admin/api/matin', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action: a }) });
  const url = new URL('https://w.dev/compte/admin/api/matin');
  assert.equal((await (await adminMatin(req('activer'), env, url)).json()).ok, false);   // test d'abord
  const t = await (await adminMatin(req('test'), env, url)).json();
  assert.equal(t.ok, true, JSON.stringify(t));
  assert.equal(mails.length, 2); assert.ok(mails.every((m) => m.subject.startsWith('[TEST] ') && m.to[0].email === 'admin@ex.fr'));
  mails.length = 0;
  assert.equal((await (await adminMatin(req('activer'), env, url)).json()).ok, true);
  assert.ok(alertes.some((a) => a.includes('matin')));
  assert.equal(await envoiMatin(env, Date.parse('2026-12-16T06:30:00Z')), null);
  const r = await envoiMatin(env, H9);
  assert.equal(r.envoyes, 2);
  assert.deepEqual(mails.map((m) => m.to[0].email).sort(), ['a1@ex.fr', 'a3@ex.fr']);
  const fr = mails.find((m) => m.to[0].email === 'a1@ex.fr');
  assert.match(fr.subject, /^Ce matin : /);
  for (const x of ['Jannik Sinner', 'Iga Swiatek', 'Paris SG', 'Boston Celtics', 'Arthur Fils', '62 %', 'nul 22 %', 'le % sur le site']) assert.ok(fr.textContent.includes(x), x);
  assert.ok(!fr.textContent.includes('Passé Hier'));
  assert.ok(fr.headers['List-Unsubscribe'].includes('/compte/stop-matin?i=a1&s='));
  assert.equal(fr.headers['List-Unsubscribe-Post'], 'List-Unsubscribe=One-Click');
  for (const mot of ['cote', 'pari ', 'parier', 'value', 'Pinnacle', 'marché']) assert.ok(!fr.textContent.replace('aucun conseil de pari', '').includes(mot), mot);
  const en = mails.find((m) => m.to[0].email === 'a3@ex.fr');
  assert.match(en.subject, /^This morning: /);
  assert.equal(JSON.parse(C.m.get('comptes/u/a1.json')).matin, '2026-12-16');
  mails.length = 0;
  assert.equal(await envoiMatin(env, H9 + 3600e3), null);                         // fini pour aujourd'hui
  assert.equal(mails.length, 0);
});

test('attend le match du jour jusqu’à 11 h, rien un jour sans match offert', async () => {
  const { env, C, mails } = monde();
  donnees(C, '2026-12-15');                                                          // match du jour pas encore choisi
  C.m.set('matin/etat.json', JSON.stringify({ actif: 'x', test_le: 'x' }));
  C.m.set('comptes/u/a1.json', JSON.stringify(compte('a1', { mail_matin: 'x' })));
  assert.deepEqual(await envoiMatin(env, H9), { envoyes: 0, attente: true });
  C.m.set('site/algo/site.json', JSON.stringify({ matchs: [] }));
  C.m.delete('site/algo/foot_libre.json'); C.m.delete('site/algo/nba_libre.json');
  const r = await envoiMatin(env, Date.parse('2026-12-16T10:10:00Z'));             // 11 h 10 : avec ce qu'il y a
  assert.equal(r.rien, true); assert.equal(mails.length, 0);
  assert.equal(await envoiMatin(env, Date.parse('2026-12-16T11:10:00Z')), null);
});

test('le compte coche et décoche ; le lien un clic désinscrit', async () => {
  const { env, C } = monde();
  C.m.set('comptes/u/abcd1234.json', JSON.stringify(compte('abcd1234', { mail_matin: 'x' })));
  const stop = await lienStopMatin(env, { id: 'abcd1234' });
  const u = new URL(stop);
  const r = await stopMatin(new Request(stop, { method: 'POST' }), env, u);
  assert.equal(r.status, 200);
  assert.equal(JSON.parse(C.m.get('comptes/u/abcd1234.json')).mail_matin, undefined);
  const faux = new URL('https://gamesetalgo.com/compte/stop-matin?i=abcd1234&s=faux');
  assert.equal((await stopMatin(new Request(faux), env, faux)).status, 400);
  // API du compte : sans connexion, refus
  const req = new Request('https://gamesetalgo.com/compte/api/mail_matin', { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: 'https://gamesetalgo.com' }, body: JSON.stringify({ actif: true }) });
  const x = await apiCompte(req, env, new URL(req.url));
  assert.equal(x.status, 401);
});

test('contenu : favoris du tennis seulement, % masqué si verrou, aucun match commencé', () => {
  const S = { matchs: [{ uid: 'c', home: 'Arthur Fils', away: 'Ugo Humbert', debut: '2026-12-16T13:00:00', p_home: 0.51, verrou: true },
    { uid: 'e', home: 'Arthur Fils', away: 'Y', debut: '2026-12-16T07:00:00', p_home: 0.6 }] };
  const F = favorisDuJour({ favoris: { joueurs: ['Arthur Fils'] } }, S, H9);
  assert.equal(F.length, 1); assert.equal(F[0].pa, null);
  assert.deepEqual(offertsDuJour({}, H9), []);
  const m = mailMatin('fr', 'https://gamesetalgo.com', 'https://x/stop', [{ sport: 'tennis', t: H9 + 3600e3, quoi: 'X', a: 'A', b: 'B', pa: 60, pb: 40 }], [], null, H9);
  assert.ok(m.texte.includes('Suis tes joueurs') && m.html.includes('/?favoris=1'));
  assert.ok(m.html.includes('Ne plus recevoir'));
});
