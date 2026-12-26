// Paquet 1129 (Lucas : « Passe ton ticket à l'algo ») : jamais un % dans la liste publique, le calcul sur le serveur,
// un ticket par jour sans Plus, un match commencé refusé, rien d'enregistré des matchs choisis.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker, { APPLI_FR_EN, PUBLICS } from './worker.js';
import { ticket, catalogueDe, choixFoot, viderTicket, TICKET_MATCHS, TICKET_CALCUL, prendreTicket } from './ticket.js';

const CLE = 'k'.repeat(32), T0 = Date.parse('2026-12-27T10:00:00Z');
const F = {
  'site/algo/site.json': { matchs: [
    { uid: 't1', debut_utc: '2026-12-27T15:00:00+00:00', home: 'A. Un', away: 'B. Deux', circuit: 'CH', tournoi: 'Canberra', p_home: 0.6 },
    { uid: 't2', debut: '2026-12-27T09:00', home: 'C', away: 'D', circuit: 'CH', tournoi: 'Canberra', p_home: 0.6 },
    { uid: 't3', debut_utc: '2026-12-27T15:00Z', home: 'E', away: 'G', circuit: 'ITF', tournoi: 'M15', p_home: 0.6 }] },
  'site/algo/foot.json': { matchs: [
    { id: 'f1', debut: '2026-12-27T14:00Z', dom: 'Coventry', ext: 'Chelsea', comp: 'Premier League', p: { '1n2': { 1: 0.2, N: 0.3, 2: 0.5 }, 'plus2.5': 0.6, btts: 0.55, 'corners_le_plus': { 1: 0.3, N: 0.1, 2: 0.6 } } }] },
  'site/algo/nba_plus.json': { equipes: { 'N:LAL': { nom: 'Los Angeles Lakers' } }, matchs: [
    { id: 'n1', comp: 'N', debut: '2026-12-28T01:00Z', dom: 'LAL', ext: 'BOS', statut: 'a_venir', p_dom: 40 },
    { id: 'n2', comp: 'N', debut: '2026-12-28T01:00Z', dom: 'LAL', ext: 'BOS', statut: 'termine', p_dom: 40 }] },
};
function env(extra = {}) {
  viderTicket();
  const m = new Map(Object.entries({ ...F, ...extra }).map(([k, v]) => [k, { t: JSON.stringify(v), e: 1 }]));
  return { m, CLE_PRIVEE: CLE, COFFRE: {
    get: async (k) => { const o = m.get(k); return o ? { etag: String(o.e), size: o.t.length, body: o.t, text: async () => o.t, json: async () => JSON.parse(o.t) } : null; },
    put: async (k, v, o) => { const a = m.get(k), c = (o || {}).onlyIf || {}; if (c.etagMatches && (!a || String(a.e) !== c.etagMatches)) return null; if (c.etagDoesNotMatch && a) return null; m.set(k, { t: v, e: a ? a.e + 1 : 1 }); return {}; } } };
}
const U = (p) => new URL('https://gamesetalgo.com' + p);
const calc = (e, choix, h = {}, cle = false, t = T0) => ticket(new Request(U(TICKET_CALCUL), { method: 'POST', headers: { 'Content-Type': 'application/json', 'CF-Connecting-IP': '1.2.3.4', 'User-Agent': 'x', ...h }, body: JSON.stringify({ choix }) }), e, U(TICKET_CALCUL), cle, t);
const DEUX = [{ s: 'tennis', id: 't1', c: '1' }, { s: 'foot', id: 'f1', c: '2' }];

test('1129 : la liste publique, sans aucun %, sans match commencé ni ITF', async () => {
  const r = await ticket(new Request(U(TICKET_MATCHS)), env(), U(TICKET_MATCHS), false, T0), s = await r.text(), d = JSON.parse(s);
  assert.deepEqual(d.matchs.map((m) => m.id), ['f1', 't1', 'n1']);
  assert.ok(!/0\.\d|"p"|p_home|p_dom/.test(s.replace(/"debut":"[^"]*"/g, '')));
  assert.equal(d.matchs[2].a, 'Los Angeles Lakers');
  assert.deepEqual([...d.matchs[0].choix].sort(), ['+2.5', '-2.5', '1', '2', 'N', 'btts', 'btts-non'].sort());
  assert.match(r.headers.get('Cache-Control'), /no-store/);
});
test('1129 : visiteur — le total et le plus fragile, jamais le % de chaque match ; un seul par jour', async () => {
  const e = env(), r = await calc(e, DEUX), d = await r.json();
  assert.equal(r.status, 200);
  assert.deepEqual(d, { total: 0.3, fragile: 1, acces: 'visiteur', reste: 0 });
  const r2 = await calc(e, DEUX); assert.equal(r2.status, 429); assert.deepEqual(await r2.json(), { erreur: 'limite', acces: 'visiteur' });
  assert.equal((await calc(e, DEUX, { 'CF-Connecting-IP': '5.6.7.8' })).status, 200);
  const j = e.m.get('stats/ticket/2026-12-27.json').t;
  assert.ok(!/1\.2\.3\.4|t1|f1|Chelsea/.test(j));                             // ni adresse IP, ni matchs choisis
  assert.equal((await calc(e, DEUX, {}, false, T0 + 3600e3)).status, 429);
});
test('1129 : le lendemain, on repart de zéro et les empreintes de la veille sont effacées', async () => {
  const e = env({ 'stats/ticket/2026-12-26.json': { jour: '2026-12-26', u: { vabc: 1, vdef: 1 }, n: { visiteur: 2 } } });
  assert.equal((await calc(e, DEUX)).status, 200);
  assert.deepEqual(JSON.parse(e.m.get('stats/ticket/2026-12-26.json').t), { jour: '2026-12-26', n: { visiteur: 2 }, personnes: 2 });
});
test('1129 : Plus (clé privée) — le % de chaque match, plusieurs tickets', async () => {
  const e = env(); for (let i = 0; i < 5; i++) { const r = await calc(e, DEUX, {}, true); assert.equal(r.status, 200); const d = await r.json(); assert.deepEqual(d.p, [0.6, 0.5]); assert.equal(d.acces, 'plus'); }
});
test('1129 : refus sans consommer le ticket du jour', async () => {
  const e = env();
  assert.equal((await calc(e, DEUX.slice(0, 1))).status, 400);                 // un seul match : on lirait son % sans compte
  assert.equal((await calc(e, [DEUX[1], { ...DEUX[1], c: '+2.5' }])).status, 400);
  assert.equal((await calc(e, [DEUX[0], { s: 'tennis', id: 't2', c: '1' }])).status, 409);   // commencé
  assert.equal((await calc(e, [DEUX[0], { s: 'foot', id: 'f1', c: 'constructor' }])).status, 409);
  assert.equal((await calc(e, [DEUX[0], null])).status, 400);
  assert.equal((await calc(e, DEUX, { Origin: 'https://ailleurs.example' })).status, 403);
  assert.equal((await ticket(new Request(U(TICKET_CALCUL)), e, U(TICKET_CALCUL), false, T0)).status, 405);
  assert.equal((await calc(e, DEUX)).status, 200);
});
test('1129 : coffre qui refuse l’écriture → rien n’est donné', async () => {
  const e = env(); e.COFFRE.put = async () => null;
  assert.equal((await calc(e, DEUX)).status, 503);
  assert.equal((await prendreTicket(e, 'x', 'visiteur', T0)).ok, false);
});
test('1129 : les contraires font 100 %, les valeurs douteuses sont écartées', () => {
  const c = choixFoot({ '1n2': { 1: 0.2, N: 0.3, 2: 0.5 }, 'plus1.5': 0.8, btts: null, 'plus3.5': 1 });
  assert.ok(Math.abs(c['+1.5'] + c['-1.5'] - 1) < 1e-9 && !('btts' in c) && !('+3.5' in c));
  assert.deepEqual(catalogueDe({}), []);
});
test('1129 : adresses servies, en français et en anglais', async () => {
  assert.equal(PUBLICS['/ticket'], 'ticket.html'); assert.equal(PUBLICS['/en/ticket'], 'ticket.html'); assert.equal(APPLI_FR_EN['/ticket'], '/en/ticket');
  const r = await worker.fetch(new Request('https://gamesetalgo.com' + TICKET_MATCHS), env(), { waitUntil() {} });
  assert.equal(r.status, 200); assert.ok(Array.isArray((await r.json()).matchs));
});
