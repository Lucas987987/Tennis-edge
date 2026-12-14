// Paquet 988 : les pages Google des Coupes d'Europe (la coupe, un match de coupe, un club connu seulement par les coupes)
// passent par PAGES_FOOT ; les pages d'avant passent toujours ; rien d'autre n'est ouvert.
import test from 'node:test';
import assert from 'node:assert/strict';
import { PAGES_FOOT, PARTAGE_IMG } from './worker.js';

test('988 : pages des coupes', () => {
  for (const ok of ['/foot/ligue-des-champions', '/foot/ligue-europa', '/foot/conference-league', '/en/foot/ligue-des-champions',
    '/foot/match/ligue-des-champions-2026-12-16-paris-saint-germain-bayern-munich', '/en/foot/match/ligue-europa-2027-01-21-lyon-fc-porto',
    '/foot/match/conference-league-2026-12-17-a-b', '/foot/equipe/europe-almaty', '/en/foot/equipe/europe-fk-bodo-glimt']) assert.ok(PAGES_FOOT.test(ok), ok);
});

test('988 : les pages de championnat ne changent pas', () => {
  for (const ok of ['/foot/ligue-1', '/foot/liga', '/foot/ligue-2/statistiques', '/foot/bilan', '/foot/match/ligue-1-2026-12-14-paris-sg-le-mans',
    '/foot/equipe/ligue-1-paris-sg', '/en/foot/equipe/premier-league-arsenal', '/en/foot/championship/statistiques']) assert.ok(PAGES_FOOT.test(ok), ok);
});

test('988 : rien d\'autre n\'est ouvert', () => {
  for (const ko of ['/foot/ligue-des-champions/statistiques', '/foot/match/ligue-des-champions-a-b', '/foot/match/coupe-du-monde-2026-12-16-a-b',
    '/foot/equipe/europe', '/foot/equipe/europe-', '/foot/equipe/monde-almaty', '/foot/europe', '/foot/ligue-des-champions/', '/foot/direct.json',
    '/foot/decalages.json', '/foot/prive', '/foot/match/ligue-europa-2026-12-16-A-B', '/foot/equipe/europe-../x', '/foot/ligue-des-championsx',
    '/fr/foot/ligue-europa', '/foot/match/ligue-9-2026-12-14-a-b']) assert.ok(!PAGES_FOOT.test(ko), ko);
});

test('988 : image de partage d\'un match de coupe', () => {
  assert.ok(PARTAGE_IMG.test('/partage/foot/ligue-des-champions-2026-12-16-paris-saint-germain-bayern-munich.png'));
  assert.ok(PARTAGE_IMG.test('/en/partage/foot/conference-league-2026-12-17-a-b.png'));
});
