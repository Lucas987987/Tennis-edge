// Paquet 1069 (18/12/2026, Lucas : « être mieux trouvé et cité par les IA (ChatGPT, Claude, Perplexity, Gemini,
// Copilot) ; je ne bloque AUCUN robot ») : robots.txt de gamesetalgo.com avec un bloc accueillant par robot des IA (chaque
// bloc répète les mêmes règles que « * », car un robot qui a son bloc ignore « * ») et une ligne qui indique /llms.txt ;
// /llms.txt servi en 200 (texte brut, cache public) sur l'adresse officielle, refusé (404, noindex) sur workers.dev ;
// aucun mot interdit (pas de conseil, pas de prix d'un tiers), jamais de pronostic ITF.
import test from 'node:test';
import assert from 'node:assert/strict';
import worker, { robotsTxt, ROBOTS_IA, ROBOTS_REGLES, SITEMAPS, LLMS_TXT } from './worker.js';

const env = { COFFRE: { get: async () => null } };
globalThis.fetch = async () => new Response('x', { status: 404 });
const G = (u, o = {}) => worker.fetch(new Request(u, o), env, { waitUntil() {} });
const REGLES = ['Allow: /', 'Disallow: /compte/', 'Disallow: /live', 'Disallow: /admin'];
const IA = ['OAI-SearchBot', 'ChatGPT-User', 'GPTBot', 'Claude-SearchBot', 'Claude-User', 'ClaudeBot', 'PerplexityBot',
  'Perplexity-User', 'Google-Extended', 'Applebot', 'Applebot-Extended', 'Bingbot', 'CCBot', 'Meta-ExternalAgent',
  'Bytespider', 'Amazonbot', 'DuckAssistBot', 'MistralAI-User'];

// Lecture d'un robots.txt comme un robot : les groupes (lignes User-agent consécutives + leurs règles).
function groupes(t) {
  const G_ = []; let g = null, regles = false;
  for (const brut of t.split('\n')) {
    const l = brut.replace(/#.*$/, '').trim();
    if (!l) continue;
    const [k, ...v] = l.split(':'); const cle = k.trim().toLowerCase(), val = v.join(':').trim();
    if (cle === 'user-agent') { if (!g || regles) { g = { ua: [], regles: [] }; G_.push(g); regles = false; } g.ua.push(val.toLowerCase()); }
    else if (cle === 'allow' || cle === 'disallow') { regles = true; if (g) g.regles.push(`${k.trim()}: ${val}`); }
  }
  return G_;
}

test('1069 : robots.txt officiel — mêmes règles pour tous, un bloc par robot des IA, chacun répète les Disallow', async () => {
  const r = await G('https://gamesetalgo.com/robots.txt');
  assert.equal(r.status, 200);
  assert.equal(r.headers.get('Content-Type'), 'text/plain; charset=utf-8');
  const t = await r.text();
  assert.equal(t, robotsTxt(true));
  assert.deepEqual(ROBOTS_REGLES, REGLES);
  assert.deepEqual([...ROBOTS_IA].sort(), [...IA].sort());
  const gs = groupes(t);
  const etoile = gs.find(g => g.ua.includes('*'));
  assert.ok(etoile);
  assert.deepEqual(etoile.regles, REGLES);                                         // règles d'avant, inchangées
  for (const ua of IA) {
    const g = gs.find(x => x.ua.includes(ua.toLowerCase()));
    assert.ok(g, ua);
    assert.deepEqual(g.regles, REGLES, ua);                                        // chaque bloc répète tout
    assert.ok(!g.regles.includes('Disallow: /'), ua);                              // aucun robot bloqué
  }
  assert.equal(gs.length, IA.length + 1);
  assert.ok(!/^Disallow: \/\s*$/m.test(t));
  // les six plans du site, et la ligne de commentaire vers /llms.txt
  assert.deepEqual(SITEMAPS, ['sitemap.xml', 'sitemap-tt.xml', 'sitemap-bad.xml', 'sitemap-basket.xml', 'sitemap-nba.xml', 'sitemap-foot.xml']);
  for (const s of SITEMAPS) assert.ok(t.includes(`Sitemap: https://gamesetalgo.com/${s}\n`), s);
  assert.equal((t.match(/^Sitemap: /gm) || []).length, 6);
  assert.match(t, /^#[^\n]*https:\/\/gamesetalgo\.com\/llms\.txt$/m);
});

test('1069 : workers.dev reste fermé à tous (Disallow: /)', async () => {
  assert.equal(robotsTxt(false), 'User-agent: *\nDisallow: /\n');
  const r = await G('https://algo.tennis-edge.workers.dev/robots.txt');
  assert.equal(await r.text(), 'User-agent: *\nDisallow: /\n');
});

test('1069 : /llms.txt — 200 en texte brut avec cache public sur gamesetalgo.com, 404 noindex sur workers.dev', async () => {
  const r = await G('https://gamesetalgo.com/llms.txt');
  assert.equal(r.status, 200);
  assert.equal(r.headers.get('Content-Type'), 'text/plain; charset=utf-8');
  assert.match(r.headers.get('Cache-Control'), /^public, max-age=\d+$/);
  assert.equal(r.headers.get('X-Content-Type-Options'), 'nosniff');
  assert.equal(await r.text(), LLMS_TXT);
  const h = await G('https://gamesetalgo.com/llms.txt', { method: 'HEAD' });
  assert.equal(h.status, 200);
  assert.equal(await h.text(), '');
  const w = await G('https://algo.tennis-edge.workers.dev/llms.txt');
  assert.equal(w.status, 404);
  assert.match(w.headers.get('X-Robots-Tag'), /noindex/);
  assert.ok(!(await w.text()).includes('Game Set Algo'));
  const p = await G('https://gamesetalgo.com/llms.txt', { method: 'POST', body: 'x' });
  assert.equal(p.status, 405);
  const ww = await G('https://www.gamesetalgo.com/llms.txt');                     // www → l'adresse officielle
  assert.equal(ww.status, 301);
  assert.equal(ww.headers.get('Location'), 'https://gamesetalgo.com/llms.txt');
});

test('1069 : /llms.txt au format llmstxt.org, liens absolus vers des pages publiques, aucun mot interdit', () => {
  const t = LLMS_TXT;
  const l = t.split('\n');
  assert.equal(l[0], '# Game Set Algo');
  assert.equal((t.match(/^# /gm) || []).length, 1);                              // un seul titre H1
  assert.ok(l.find(x => x.trim()).startsWith('# ') && /^> \S/.test(l[2]));          // puis le résumé en citation
  for (const s of ['## Pages principales', '## Contrôle public', '## Pronostics par sport', '## Accès', '## English', '## Optional'])
    assert.ok(l.includes(s), s);
  assert.ok(t.indexOf('## Pages principales') < t.indexOf('## English'));         // le français d'abord
  const liens = [...t.matchAll(/\[([^\]]+)\]\(([^)]+)\)/g)].map(m => m[2]);
  assert.ok(liens.length >= 15);
  for (const u of liens) assert.match(u, /^https:\/\/(gamesetalgo\.com\/|x\.com\/GameSetAlgo$|www\.youtube\.com\/@GameSetAlgo$|www\.instagram\.com\/gamesetalgo\/$)/, u);
  for (const u of ['https://gamesetalgo.com/', 'https://gamesetalgo.com/methode.html', 'https://gamesetalgo.com/apropos.html',
    'https://gamesetalgo.com/accuracy', 'https://gamesetalgo.com/bilan-saison', 'https://gamesetalgo.com/tennis-predictions-today',
    'https://gamesetalgo.com/en/tennis-predictions-today', 'https://gamesetalgo.com/basket', 'https://gamesetalgo.com/nba/matchs',
    'https://gamesetalgo.com/foot', 'https://gamesetalgo.com/tennis-de-table', 'https://gamesetalgo.com/badminton', 'https://gamesetalgo.com/#plus'])
    assert.ok(liens.includes(u), u);
  // jamais de page privée, du direct, d'un compte ni de l'adresse technique
  for (const u of liens) assert.ok(!/\/(compte|live|admin|lab|tableau|prive)(\/|$)|workers\.dev/.test(u), u);
  // chaque lien porte une courte description (sauf les réseaux, section Optional)
  for (const x of l.filter(x => x.startsWith('- [') && x.includes('gamesetalgo.com'))) assert.match(x, /\): \S/, x);
  // le prix de Plus est celui du site (ventes.js : TARIFS.mois = 9.99)
  assert.ok(t.includes('9,99 € par mois') && t.includes('€9.99 a month'));
  // faits du site : indépendant, simulé 20 000 fois, publié avant, Brier et calibration publics, ITF sans pronostic, 18+
  for (const f of ['indépendant', '20 000 fois', 'point par point', 'publié avant le match', 'Brier', 'calibration',
    'ITF', 'jamais de pronostic', '09 74 75 13 13', '18+', 'Joueurs Info Service', '20 novembre 2026'])
    assert.ok(t.includes(f), f);
  // aucun mot interdit (aucun conseil, aucune cote de bookmaker, aucun nom de book)
  for (const re of [/march[ée]/i, /pinnacle/i, /value/i, /parier/i, /\bparis?\b/i, /bookmaker/i, /oddspapi/i, /closing/i,
    /cl[ôo]ture/i, /\bodds\b/i, /\bmarket/i, /\bbet\b/i, /betting/i, /ticket/i, /garanti/i, /capture/i])
    assert.ok(!re.test(t), String(re));
  // ITF : jamais un % ni un pronostic annoncé
  for (const x of l.filter(x => /ITF/.test(x))) assert.match(x, /jamais de pronostic|No forecasts on ITF/, x);
});
