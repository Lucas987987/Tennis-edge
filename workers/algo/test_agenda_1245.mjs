// 1245 : l'agenda « mes joueurs, mes équipes » (.ics) — événements des favoris, format RFC 5545, lien personnel.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import * as A from './agenda.js';

const t0 = Date.parse('2026-12-31T10:00:00Z');
const docs = {
  tennis: [{ uid: 'u1', home: 'Jannik Sinner', away: 'Carlos Alcaraz', debut_utc: '2027-01-02T08:00:00Z', tournoi: 'Brisbane' },
    { uid: 'u2', home: 'A', away: 'B', debut_utc: '2027-01-02T09:00:00Z' }, { uid: 'u3', home: 'Jannik Sinner', away: 'C', debut_utc: '2027-02-20T09:00:00Z' }],
  basket: [{ id: 'E2026_150', comp: 'E', debut: '2027-01-01T19:45:00Z', dom: { code: 'PAR', nom: 'PARIS', usuel: 'Paris' }, ext: { code: 'RED', usuel: 'Crvena Zvezda' } },
    { id: 'E2026_149', comp: 'E', debut: '2026-12-30T19:45:00Z', statut: 'termine', dom: { code: 'PAR' }, ext: { code: 'X' } }],
  foot: [{ id: 'f1', div: 'F1', dom: 'Lens', ext: 'Lille', debut: '2027-01-03T16:00:00Z' }, { id: 'f2', div: 'CL', dom: 'Lens', ext: 'Ajax', debut: '2027-01-04T20:00:00Z' }],
  liens: {},
};

test('1245 : événements — seulement les favoris, 10 jours, terminés exclus, triés, sans %', () => {
  const ev = A.evenementsAgenda(docs, { joueurs: ['Jannik Sinner', 'bk:eq:E:PAR', 'ft:eq:F1:Lens'], matchs: ['u2'] }, t0);
  assert.deepEqual(ev.map((e) => e.uid), ['b-E2026_150', 't-u1', 't-u2', 'f-f1']);
  assert.equal(ev[0].titre, '🏀 Paris – Crvena Zvezda'); assert.equal(ev[3].lieu, 'Ligue 1');
  assert.ok(ev[1].url.startsWith('https://gamesetalgo.com/?match=u1'));
  const ev2 = A.evenementsAgenda(docs, { joueurs: ['ft:eq:CL:Lens'] }, t0, 'en');                // coupe : clé de la coupe
  assert.deepEqual(ev2.map((e) => e.uid), ['f-f2']); assert.ok(ev2[0].url.endsWith('&lang=en'));
  assert.deepEqual(A.evenementsAgenda(docs, {}, t0), []);
  assert.ok(!/%|cote/.test(JSON.stringify(ev)));
});

test('1245 : ics — RFC 5545 (CRLF, pliage, échappement, UTC)', () => {
  const ev = A.evenementsAgenda(docs, { joueurs: ['Jannik Sinner'] }, t0);
  ev[0].lieu = 'Brisbane, Australie; tournoi ' + 'x'.repeat(90);
  const s = A.ics(ev, 'fr', t0);
  assert.ok(s.startsWith('BEGIN:VCALENDAR\r\nVERSION:2.0\r\n') && s.endsWith('END:VCALENDAR\r\n'));
  assert.ok(s.includes('DTSTART:20270102T080000Z') && s.includes('DTEND:20270102T100000Z') && s.includes('UID:t-u1@gamesetalgo.com'));
  assert.ok(s.includes('Brisbane\\, Australie\\; tournoi'));
  for (const l of s.split('\r\n')) assert.ok(new TextEncoder().encode(l).length <= 75, l);
  assert.ok(!/\n(?!\s|[A-Z])/.test(s.replace(/\r\n/g, '')));
});

test('1245 : servirAgenda — jeton inconnu ou annulé : 404 ; bon jeton : le calendrier', async () => {
  const m = new Map(), env = { COFFRE: { get: async (k) => (m.has(k) ? { text: async () => m.get(k) } : null), put: async (k, v) => m.set(k, String(v)), delete: async (k) => m.delete(k) } };
  m.set('site/algo/site.json', JSON.stringify({ matchs: docs.tennis }));
  const comptes = { c1: { id: 'c1', favoris: { joueurs: ['Jannik Sinner'], matchs: [] } } };
  const lire = async (e, id) => comptes[id] || null, ecrire = async (e, u) => { comptes[u.id] = u; };
  assert.equal((await A.servirAgenda(env, 'court', lire, t0)).status, 404);
  const url = await A.lienAgenda(env, comptes.c1, ecrire);
  const j = url.match(/agenda\/([^.]+)\.ics$/)[1];
  assert.ok(A.jetonValide(j) && url.startsWith('https://gamesetalgo.com/agenda/'));
  const r = await A.servirAgenda(env, j, lire, t0);
  assert.equal(r.status, 200); assert.equal(r.headers.get('Content-Type'), 'text/calendar; charset=utf-8');
  assert.ok((await r.text()).includes('SUMMARY:🎾 Jannik Sinner – Carlos Alcaraz'));
  assert.equal(await A.lienAgenda(env, comptes.c1, ecrire), url);                                // stable
  const url2 = await A.lienAgenda(env, comptes.c1, ecrire, true);
  assert.notEqual(url2, url); assert.equal((await A.servirAgenda(env, j, lire, t0)).status, 404); // l'ancien est annulé
  const w = fs.readFileSync(new URL('./worker.js', import.meta.url), 'utf8'), c = fs.readFileSync(new URL('./comptes.js', import.meta.url), 'utf8');
  assert.ok(w.includes("return servirAgenda(env, ag[1], lireCompte)") && c.includes("if (p === 'agenda')") && c.includes('agenda/${u.agenda}.json'));
});
