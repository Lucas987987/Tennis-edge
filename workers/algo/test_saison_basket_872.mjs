// Paquet 872 (11/12/2026) : les pages Google de la saison du basket — /basket/<euroleague|eurocup>/<projection|
// classement-algo|stats-avancees> et leurs versions anglaises — sont servies depuis le coffre R2 comme les autres pages
// du basket. À lancer avec : node --test workers/algo/test_saison_basket_872.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import * as W from './worker.js';

test('872 : les nouvelles adresses sont des pages du basket', () => {
  for (const c of ['euroleague', 'eurocup']) for (const p of ['projection', 'classement-algo', 'stats-avancees']) {
    assert.ok(W.PAGES_BASKET.test(`/basket/${c}/${p}`), p);
    assert.ok(W.PAGES_BASKET.test(`/en/basket/${c}/${p}`), p);
  }
  for (const ko of ['/basket/euroleague/', '/basket/nba/projection', '/basket/euroleague/projection.html', '/basket/eurocup/autre',
    '/basket/euroleague/projection/x', '/basket/projection']) assert.ok(!W.PAGES_BASKET.test(ko), ko);
});

test('872 : servie depuis site/algo/basket/<comp>/<page>.html', async () => {
  const vus = [];
  const env = { COFFRE: { get: async k => { vus.push(k); return k === 'site/algo/basket/euroleague/projection.html' ? { body: 'page' } : null; } } };
  const r = await W.pageBasket(new Request('https://gamesetalgo.com/basket/euroleague/projection'), '/basket/euroleague/projection', env);
  assert.equal(r.status, 200);
  assert.equal(await r.text(), 'page');
  assert.ok(vus.includes('site/algo/basket/euroleague/projection.html'));
});
