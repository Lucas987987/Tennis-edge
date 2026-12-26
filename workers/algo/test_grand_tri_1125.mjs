// Paquet 1125 (26/12/2026) — le grand tri : une page générée en masse absente du plan de son sport sort de Google, même
// jamais reconstruite ; un plan illisible ou presque vide ne retire RIEN.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker, { oublierPlans, robotsTxt } from './worker.js';

const PAGE = '<!doctype html><html><body>x</body></html>';
const plan = (L) => '<urlset>' + L.map(c => `<url><loc>https://gamesetalgo.com${c}</loc></url>`).join('') + '</urlset>';
const rempli = Array.from({ length: 30 }, (_, i) => `/p${i}`);
let PLANS = {};
const lus = [];
const env = { COFFRE: { get: async k => { lus.push(k); const x = k.endsWith('.xml') ? PLANS[k.replace('site/algo/', '')] : k.endsWith('.html') ? PAGE : null;
  return x == null ? null : { size: x.length + 1, body: new Response(x).body }; } } };
globalThis.fetch = async () => new Response('x', { status: 404 });
const tag = async c => { const r = await worker.fetch(new Request('https://gamesetalgo.com' + c, { headers: { Accept: 'text/html' } }), env, { waitUntil() {} });
  assert.equal(r.status, 200, c); assert.ok((await r.text()).includes('x'), c); return r.headers.get('X-Robots-Tag'); };
const CAS = { 'sitemap.xml': ['/match/2026-12-16_aa_bb', '/joueur/jannik-sinner', '/face-a-face/aa-vs-bb', '/en/joueur/jannik-sinner'],
  'sitemap-tt.xml': ['/tennis-de-table/match/17714019'], 'sitemap-bad.xml': ['/en/badminton/match/17688620'],
  'sitemap-basket.xml': ['/basket/match/e2026-12'], 'sitemap-nba.xml': ['/nba/match/kings-celtics-2026-12-08'],
  'sitemap-foot.xml': ['/foot/match/premier-league-2026-12-26-everton-sunderland'] };

test('absente du plan : noindex, follow ; présente : rien', async () => {
  for (const [nom, L] of Object.entries(CAS)) for (const c of L) {
    PLANS = { [nom]: plan(rempli) }; oublierPlans();
    assert.equal(await tag(c), 'noindex, follow', c);
    PLANS = { [nom]: plan([...rempli, c]) }; oublierPlans();
    assert.equal(await tag(c), null, c);
  }
});

test('plan absent ou presque vide : on ne retire rien', async () => {
  for (const P of [{}, Object.fromEntries(Object.keys(CAS).map(n => [n, '<urlset></urlset>'])), Object.fromEntries(Object.keys(CAS).map(n => [n, plan(['/a'])]))]) {
    PLANS = P; oublierPlans();
    for (const L of Object.values(CAS)) for (const c of L) assert.equal(await tag(c), null, c);
  }
});

test('pages uniques jamais touchées ; plan gardé en mémoire ; liste des retraits servie, hors de robots.txt', async () => {
  PLANS = { 'sitemap.xml': plan(rempli), 'sitemap-foot.xml': plan(rempli), 'sitemap-nba.xml': plan(rempli), 'sitemap-retraits.xml': plan(['/face-a-face/a-vs-b']) };
  oublierPlans();
  for (const c of ['/tennis-predictions-today', '/matchs', '/joueurs', '/foot/pronostics-aujourd-hui', '/foot/premier-league', '/nba/matchs', '/grand-chelem/open-australie-2027']) assert.equal(await tag(c), null, c);
  await tag('/joueur/p-un'); lus.length = 0; await tag('/joueur/p-deux');
  assert.ok(!lus.includes('site/algo/sitemap.xml'));
  const r = await worker.fetch(new Request('https://gamesetalgo.com/sitemap-retraits.xml'), env, { waitUntil() {} });
  assert.equal(r.status, 200); assert.ok((await r.text()).includes('/face-a-face/a-vs-b'));
  assert.ok(!robotsTxt(true).includes('retraits'));
});
