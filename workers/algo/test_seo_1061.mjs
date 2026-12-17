// Paquet 1061 (17/12/2026, Lucas : « Search Console montre des adresses http:// et https://www. ») : une seule adresse
// officielle. http://gamesetalgo.com/… et https://www.gamesetalgo.com/… partent en 301 vers https://gamesetalgo.com/…
// (chemin et paramètres gardés), avant toute autre route ; rien ne change pour l'adresse officielle, l'adresse
// technique (workers.dev), les POST et les connexions WebSocket. robots.txt et le plan du site restent servis.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker, { adresseOfficielle, robotsTxt } from './worker.js';

const env = { COFFRE: { get: async () => null } };
globalThis.fetch = async () => new Response('x', { status: 404 });

test('1061 : http:// et www → 301 vers https://gamesetalgo.com, chemin et paramètres gardés', async () => {
  for (const [de, vers] of [
    ['http://gamesetalgo.com/', 'https://gamesetalgo.com/'],
    ['http://gamesetalgo.com/en/tennis-predictions-today', 'https://gamesetalgo.com/en/tennis-predictions-today'],
    ['https://www.gamesetalgo.com/apropos.html', 'https://gamesetalgo.com/apropos.html'],
    ['http://www.gamesetalgo.com/nba/equipe/miami-heat?lang=en', 'https://gamesetalgo.com/nba/equipe/miami-heat?lang=en'],
    ['https://www.gamesetalgo.com/site.json', 'https://gamesetalgo.com/site.json'],
    ['http://gamesetalgo.com/robots.txt', 'https://gamesetalgo.com/robots.txt'],
  ]) {
    const r = await worker.fetch(new Request(de), env, { waitUntil() {} });
    assert.equal(r.status, 301, de);
    assert.equal(r.headers.get('Location'), vers, de);
  }
  const h = await worker.fetch(new Request('http://gamesetalgo.com/methode.html', { method: 'HEAD' }), env, { waitUntil() {} });
  assert.equal(h.status, 301);
});

test('1061 : rien ne change pour l\'adresse officielle, l\'adresse technique, les POST et le WebSocket', async () => {
  const G = (u, o = {}) => new Request(u, o);
  assert.equal(adresseOfficielle(G('https://gamesetalgo.com/'), new URL('https://gamesetalgo.com/')), null);
  assert.equal(adresseOfficielle(G('https://algo.tennis-edge.workers.dev/'), new URL('https://algo.tennis-edge.workers.dev/')), null);
  assert.equal(adresseOfficielle(G('http://www.gamesetalgo.com/retour', { method: 'POST', body: '{}' }), new URL('http://www.gamesetalgo.com/retour')), null);
  const ws = G('http://gamesetalgo.com/live/flux', { headers: { Upgrade: 'websocket' } });
  assert.equal(adresseOfficielle(ws, new URL(ws.url)), null);
  const r = await worker.fetch(G('https://gamesetalgo.com/robots.txt'), env, { waitUntil() {} });
  assert.equal(r.status, 200);
  const t = await r.text();
  assert.equal(t, robotsTxt(true));
  assert.ok(t.includes('Allow: /') && !/Disallow: \/\s*$/m.test(t) && t.includes('Sitemap: https://gamesetalgo.com/sitemap-nba.xml'));
  const s = await worker.fetch(G('https://gamesetalgo.com/sitemap.xml'), env, { waitUntil() {} });
  assert.equal(s.status, 200);
  assert.ok((await s.text()).includes('<loc>https://gamesetalgo.com/</loc>'));
});
