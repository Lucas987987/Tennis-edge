// Paquet 608 (Lucas, 01/12/2026) : « des promos fondateurs sur les abonnements 3 mois et 1 an » — 24,99 € et 89,99 €,
// premier achat seulement ; le mois fondateur ne change pas ; au-delà des 100 places ou tarif perdu : prix normal.
import test from 'node:test';
import assert from 'node:assert/strict';
import { montantDemande, estPrixFondateur, fixerDemande, PROMO_FONDATEUR, TARIFS } from './ventes.js';

test('608 : montants', () => {
  assert.deepEqual({ ...PROMO_FONDATEUR }, { trimestre: 24.99, annee: 89.99 });
  assert.equal(montantDemande('trimestre', 12), 24.99);
  assert.equal(montantDemande('annee', 100), 89.99);
  assert.equal(montantDemande('annee', 101), TARIFS.annee);                        // au-delà des 100 places
  assert.equal(montantDemande('trimestre', null), TARIFS.trimestre);
  assert.equal(montantDemande('trimestre', 12, true), TARIFS.trimestre);           // promo déjà utilisée
  assert.equal(montantDemande('mois', 12, true), 9.99);                            // le mois fondateur reste
  assert.equal(montantDemande('semaine', 12), TARIFS.semaine);
  assert.ok(estPrixFondateur('annee', 89.99) && estPrixFondateur('mois', 9.99) && !estPrixFondateur('annee', 169.99));
});

test('608 : demande — promo une seule fois, perdue avec le tarif fondateur', async () => {
  const env = {};
  const u = { id: 'a', email: 'a@ex.fr', fondateur_place: 7 };
  let r = await fixerDemande(env, u, 'annee', '2026-12-01T10:00:00Z');
  assert.equal(r.montant, 89.99); assert.equal(r.fondateur, true); assert.equal(u.demande.fondateur, true);
  const v = { id: 'b', email: 'b@ex.fr', fondateur_place: 7, promo_longue: { le: '2026-12-01', formule: 'annee' } };
  r = await fixerDemande(env, v, 'trimestre', '2026-12-02T10:00:00Z');
  assert.equal(r.montant, TARIFS.trimestre); assert.equal(r.fondateur, false);
  const w = { id: 'c', email: 'c@ex.fr', fondateur_place: 7, acces: { paye: true, fondateur_tarif: true, jusqu_au: '2026-10-01T00:00:00Z' } };
  r = await fixerDemande(env, w, 'trimestre', '2026-12-02T10:00:00Z');            // tarif fondateur perdu (retard)
  assert.equal(r.montant, TARIFS.trimestre);
});
