// Paquet 925 — une projection de joueur NBA qui bouge après le rapport des blessures : favoris « bk:j: », Plus seulement.
import test from 'node:test';
import assert from 'node:assert/strict';
import { notifsProjections, TXT_PROJ, cleAlerte, ETAT_PROJ_R2, NBA_R2, INDEX_R2 } from './notifs.js';

const T0 = Date.UTC(2026, 11, 14, 23, 7);
const A = [{ match: 'N2026_1', debut: '2026-12-15T00:30Z', id: 'N:123', nom: 'Jayson Tatum', equipe: 'Boston Celtics', avant: 23.4, apres: 27.9 },
  { match: 'N2026_2', debut: '2026-12-14T20:00Z', id: 'N:9', nom: 'X Y', equipe: 'Z', avant: 10, apres: 4 }];

function coffre(docs = {}) {
  const m = new Map(Object.entries(docs).map(([k, v]) => [k, JSON.stringify(v)]));
  return { m, get: async (k) => (m.has(k) ? { text: async () => m.get(k), etag: 'e' } : null), put: async (k, v) => { m.set(k, String(v)); } };
}

test('925 : texte du message, sans mot de pari', () => {
  assert.equal(TXT_PROJ.fr.l(A[0]), 'Jayson Tatum (Boston Celtics) : 23,4 → 27,9 points attendus, après le rapport des blessures');
  assert.equal(TXT_PROJ.fr.t(true), '📈 Projection en hausse');
  assert.equal(cleAlerte(A[0]), 'N2026_1|N:123|27.9');
  for (const l of [TXT_PROJ.fr.l(A[0]), TXT_PROJ.en.l(A[0])]) assert.ok(!/co[t]e|pa[r]i\b|march[ée]|odds|\bbet/i.test(l), l);
});

test('925 : rien sans alerte, sans suiveur ; une seule fois par alerte ; match commencé : rien', async () => {
  assert.equal((await notifsProjections({ COFFRE: coffre() }, T0)).rien, true);
  const doc = { [NBA_R2]: { projections_bougent: A } };
  assert.equal((await notifsProjections({ COFFRE: coffre(doc) }, T0)).personne, true);
  const idx = { [INDEX_R2]: { u: { a: { j: ['bk:j:N:123'], a: [{}], lang: 'fr' } } } };
  const C = coffre({ ...doc, ...idx, [ETAT_PROJ_R2]: { faits: { 'N2026_1|N:123|27.9': T0 - 3600e3 } } });
  assert.equal((await notifsProjections({ COFFRE: C }, T0)).deja, true);
  const C2 = coffre({ ...doc, ...idx });
  const r = await notifsProjections({ COFFRE: C2 }, T0);          // le compte n'existe pas dans ce coffre : rien d'envoyé…
  assert.equal(r.prevus, 1);
  const e = JSON.parse(C2.m.get(ETAT_PROJ_R2));                      // … mais l'alerte est notée : jamais deux fois
  assert.ok(e.faits['N2026_1|N:123|27.9'] && !e.faits['N2026_2|N:9|4']);
});
