// Paquet 686 — l'e-mail de fin d'accès offert dit ce que l'algo a fait pendant l'essai (bilan après match du site).
import test from 'node:test';
import assert from 'node:assert/strict';
import { bilanEssai, mailFinOffert, finsOffert, ESSAI_BILAN_MIN } from './comptes.js';

const T0 = Date.parse('2026-12-03T20:00:00Z'), H = 3600e3;
function apres(n, debutH, okSur = 0.8) {
  const A = {};
  for (let i = 0; i < n; i++) {
    const p = i % 2 ? 0.75 : 0.58, juste = i / n < okSur;
    A['m' + i] = { uid: 'm' + i, debut: new Date(T0 - (debutH - i) * H).toISOString(), circuit: i === 3 ? 'ATP' : 'CH', home: 'Home' + i, away: 'Away' + i,
      prevu: { p_home: p }, reel: { gagnant: juste ? 'home' : 'away', score: '6-4 6-3' } };
  }
  return { apres_match: A };
}

test('686 : bilan de la période, sûrs à 70 %, exemple ATP/WTA d’abord ; rien sous le minimum', () => {
  const B = bilanEssai(apres(20, 40), T0 - 48 * H, T0);
  assert.equal(B.n, 20); assert.equal(B.ok, 16); assert.equal(B.sur_n, 10);
  assert.equal(B.exemple.gagnant, 'Home3'); assert.equal(B.exemple.pct, 75);
  assert.equal(bilanEssai(apres(ESSAI_BILAN_MIN - 1, 40), T0 - 48 * H, T0), null);
  assert.equal(bilanEssai(apres(20, 100), T0 - 48 * H, T0), null);                // avant l'ouverture de l'accès : rien
});

test('686 : le texte de l’e-mail, en français et en anglais, sans cote', () => {
  const B = bilanEssai(apres(20, 40), T0 - 48 * H, T0);
  const u = { essai_le: new Date(T0 - 48 * H).toISOString(), acces: { formule: 'offert', jusqu_au: new Date(T0 + 20 * H).toISOString() } };
  const fr = mailFinOffert(u, 'https://gamesetalgo.com', true, 'fr', B), en = mailFinOffert(u, 'https://gamesetalgo.com', true, 'en', B);
  assert.match(fr.texte, /Pendant ton essai, l'algo a jugé 20 matchs terminés et trouvé 16 vainqueurs \(80 %\)/);
  assert.match(fr.texte, /sûr à 70 % ou plus : \d+ sur 10/);
  assert.match(fr.texte, /Home3 donné gagnant à 75 % contre Away3, victoire 6-4 6-3/);
  assert.match(fr.texte, /Défaites comprises/);
  assert.match(en.texte, /During your trial, the algo called 20 finished matches and found 16 winners \(80%\)/);
  for (const m of [fr, en]) for (const mot of ['cote', 'odds', 'marché', 'Pinnacle', 'value']) assert.ok(!m.html.includes(mot) && !m.texte.includes(mot), mot);
  assert.ok(!mailFinOffert(u, 'https://gamesetalgo.com', true, 'fr', null).texte.includes('Pendant ton essai'));   // sans bilan : l'e-mail d'avant
});

test('686 : finsOffert lit le bilan après match du site', async () => {
  const mails = [];
  globalThis.fetch = async (u, o) => { if (String(u).startsWith('https://api.brevo.com/')) { mails.push(JSON.parse(o.body)); return new Response('{}', { status: 201 }); } return new Response('{"ok":true}'); };
  const u = { id: 'a', email: 'a@exemple.fr', verifie: true, essai_le: new Date(T0 - 48 * H).toISOString(), acces: { formule: 'offert', jusqu_au: new Date(T0 + 20 * H).toISOString() } };
  const m = new Map([['comptes/u/a.json', JSON.stringify(u)], ['site/algo/site_plus.json', JSON.stringify(apres(20, 40))]]);
  const C = { get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, x) => { m.set(k, String(x)); },
    list: async ({ prefix }) => ({ objects: [...m.keys()].filter((k) => k.startsWith(prefix)).map((key) => ({ key })), truncated: false }) };
  assert.equal(await finsOffert({ COFFRE: C, BREVO_API_KEY: 'b', SITE_URL: 'https://gamesetalgo.com' }, T0), 1);
  assert.match(mails[0].textContent || mails[0].htmlContent, /16 vainqueurs/);
});
