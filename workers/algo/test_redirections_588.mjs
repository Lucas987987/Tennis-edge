// Paquet 588 (Lucas, 30/11/2026 : « Fais 1-2-3 ») : les anciennes adresses des pages joueurs (nom réuni par le
// classement, année retirée du nom) redirigent en 301 vers la page actuelle ; rien d'autre n'est redirigé.
import test from 'node:test';
import assert from 'node:assert/strict';
import { publique, redirection, viderRedirections } from './worker.js';

function env(redir, pages = {}) {
  const m = new Map(Object.entries(pages));
  if (redir) m.set('site/algo/redirections.json', JSON.stringify(redir));
  return { COFFRE: { get: async (k) => (m.has(k) ? { size: 10, body: m.get(k), json: async () => JSON.parse(m.get(k)) } : null) } };
}

test('588 : ancienne page joueur → 301 vers la page actuelle (français et anglais)', async () => {
  viderRedirections();
  globalThis.fetch = async () => new Response('x', { status: 404 });
  const E = env({ '/joueur/matias-olivero-vidal': '/joueur/matias-olivero', '/en/joueur/matias-olivero-vidal': '/en/joueur/matias-olivero' },
    { 'site/algo/joueur/matias-olivero.html': '<html>' });
  const r = await publique(new Request('https://gamesetalgo.com/joueur/matias-olivero-vidal'), '/joueur/matias-olivero-vidal', E);
  assert.equal(r.status, 301);
  assert.equal(r.headers.get('Location'), '/joueur/matias-olivero');
  const r2 = await publique(new Request('https://gamesetalgo.com/en/joueur/matias-olivero-vidal'), '/en/joueur/matias-olivero-vidal', E);
  assert.equal(r2.headers.get('Location'), '/en/joueur/matias-olivero');
  const ok = await publique(new Request('https://gamesetalgo.com/joueur/matias-olivero'), '/joueur/matias-olivero', E);
  assert.equal(ok.status, 200);                                            // une page qui existe n'est jamais redirigée
});

test('588 : jamais vers une adresse hors des pages, ni vers elle-même ; sans fichier, la 404 reste', async () => {
  viderRedirections();
  globalThis.fetch = async () => new Response('x', { status: 404 });
  const E = env({ '/joueur/a': 'https://ailleurs.example/x', '/joueur/b': '/joueur/b', '/joueur/c': '/compte/admin' });
  for (const p of ['/joueur/a', '/joueur/b', '/joueur/c']) assert.equal(await redirection(E, p), null);
  viderRedirections();
  const r = await publique(new Request('https://gamesetalgo.com/joueur/inconnu'), '/joueur/inconnu', env(null));
  assert.equal(r.status, 404);
});
