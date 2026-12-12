// Paquet 903 — le widget à intégrer : seulement les matchs offerts du jour (jamais un match réservé), autorisé en cadre
// partout, sans script ; la page /integrer donne le code à copier.
import test from 'node:test';
import assert from 'node:assert/strict';
import { publique } from './worker.js';
import { matchsWidget, pageWidget, viderWidget } from './widget.js';

const SITE = { match_du_jour: { uid: 'sinner_rune' }, match_offert: { uid: 'b' }, matchs: [
  { uid: 'sinner_rune', home: 'Jannik Sinner', away: 'Holger Rune', p_home: 0.72, circuit: 'ATP', surface: 'Hard', tournoi: 'Brisbane', debut_utc: '2027-01-02T09:00:00+00:00' },
  { uid: 'b', home: 'Iga Swiatek', away: 'Coco Gauff', p_home: 0.41, circuit: 'WTA', surface: 'Hard', tournoi: 'Brisbane', debut_utc: '2027-01-02T11:00:00+00:00' },
  { uid: 'c', home: 'X Y', away: 'Z W', verrou: true, circuit: 'CH' }] };
const env = (site) => ({ COFFRE: { get: async (k) => (k === 'site/algo/site_libre.json' && site ? { text: async () => JSON.stringify(site) } : null) } });

test('903 : les matchs offerts seulement, dans l’ordre', () => {
  assert.deepEqual(matchsWidget(SITE).map((m) => m.uid), ['sinner_rune', 'b']);
  assert.deepEqual(matchsWidget({ match_du_jour: { uid: 'c' }, matchs: SITE.matchs }), []);   // réservé : jamais
  const h = pageWidget(matchsWidget(SITE), false, 'sombre', Date.UTC(2027, 0, 1));
  assert.match(h, /72 %/); assert.match(h, /59 %/); assert.match(h, /\/match\/sinner_rune\?source=widget/);
  assert.doesNotMatch(h, /<script/i); assert.doesNotMatch(h, /cote|odds|pari/i);
  assert.match(pageWidget([], true, 'clair'), /No free match right now/);
});

test('903 : la route — cadre autorisé partout, page d’intégration non', async () => {
  viderWidget();
  const r = await publique(new Request('https://gamesetalgo.com/widget?theme=clair'), '/widget', env(SITE));
  assert.equal(r.status, 200);
  assert.match(r.headers.get('Content-Security-Policy'), /frame-ancestors \*/);
  assert.equal(r.headers.get('X-Frame-Options'), null);
  const t = await r.text();
  assert.match(t, /Sinner/); assert.match(t, /#FFFFFF/);
  const e = await publique(new Request('https://gamesetalgo.com/en/widget'), '/en/widget', env(SITE));
  assert.match(await e.text(), /match of the day/);
  const i = await publique(new Request('https://gamesetalgo.com/integrer'), '/integrer', env(SITE));
  const ti = await i.text();
  assert.match(ti, /Intègre l’algo sur ton site/); assert.match(ti, /&lt;iframe src=&quot;https:\/\/gamesetalgo.com\/widget/);
  assert.equal(i.headers.get('X-Frame-Options'), 'DENY');
  viderWidget();
  const v = await publique(new Request('https://gamesetalgo.com/widget'), '/widget', env(null));
  assert.match(await v.text(), /Pas de match offert/);
});
