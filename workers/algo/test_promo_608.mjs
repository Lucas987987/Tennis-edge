// Paquet 608 (Lucas, 01/12/2026) : promos fondateurs — revues au paquet 1043 (16/12/2026, « on fait ta grille et on
// supprime le prix à la semaine ») : mois 9,99 € pour tous, 3 mois 24,99 €, 1 an 69,99 € ; offre de lancement 1 an à
// 49,99 € jusqu'au 31/01/2027 ; fondateurs (place active) : 1 an à 49,99 € à CHAQUE achat ; plus de semaine.
import test from 'node:test';
import assert from 'node:assert/strict';
import { montantDemande, estPrixFondateur, fixerDemande, PROMO_FONDATEUR, TARIFS, LANCEMENT, lancementActif } from './ventes.js';

const AVANT = Date.parse('2027-01-31T20:00:00Z'), APRES = Date.parse('2027-02-01T00:00:00Z');   // 21 h et 1 h à Paris

test('1043 : grille et montants', () => {
  assert.deepEqual({ ...TARIFS }, { mois: 9.99, trimestre: 24.99, annee: 69.99 });
  assert.deepEqual({ ...PROMO_FONDATEUR }, { annee: 49.99 });
  assert.equal(LANCEMENT.annee, 49.99);
  assert.ok(lancementActif(AVANT) && !lancementActif(APRES));
  assert.equal(montantDemande('annee', 100, false, APRES), 49.99);                // fondateur : toujours
  assert.equal(montantDemande('annee', 100, true, APRES), 49.99);                 // à chaque achat
  assert.equal(montantDemande('annee', 101, false, AVANT), 49.99);                // offre de lancement
  assert.equal(montantDemande('annee', null, false, APRES), 69.99);               // après l'offre
  assert.equal(montantDemande('trimestre', 12, false, AVANT), 24.99);
  assert.equal(montantDemande('mois', 12, true), 9.99);
  assert.equal(montantDemande('mois', null), 9.99);
  assert.equal(montantDemande('semaine', 12), null);                              // plus de semaine
  assert.ok(estPrixFondateur('annee', 49.99) && estPrixFondateur('mois', 9.99) && !estPrixFondateur('annee', 69.99) && !estPrixFondateur('trimestre', 24.99));
});

test('1043 : demande — l année fondateur à chaque achat ; l offre de lancement n est pas un tarif fondateur', async () => {
  const env = {};
  const u = { id: 'a', email: 'a@ex.fr', fondateur_place: 7 };
  let r = await fixerDemande(env, u, 'annee', '2026-12-01T10:00:00Z');
  assert.equal(r.montant, 49.99); assert.equal(r.fondateur, true); assert.equal(u.demande.fondateur, true);
  const v = { id: 'b', email: 'b@ex.fr', fondateur_place: 7, promo_longue: { le: '2026-12-01', formule: 'annee' } };
  r = await fixerDemande(env, v, 'annee', '2027-03-02T10:00:00Z');
  assert.equal(r.montant, 49.99); assert.equal(r.fondateur, true);                // encore, après l'offre de lancement
  r = await fixerDemande(env, v, 'trimestre', '2026-12-02T10:00:00Z');
  assert.equal(r.montant, TARIFS.trimestre); assert.equal(r.fondateur, false);
  const w = { id: 'c', email: 'c@ex.fr', fondateur_place: 7, acces: { paye: true, fondateur_tarif: true, jusqu_au: '2026-10-01T00:00:00Z' } };
  r = await fixerDemande(env, w, 'annee', '2026-12-02T10:00:00Z');                // tarif fondateur perdu (retard)
  assert.equal(r.montant, 49.99); assert.equal(r.fondateur, false);               // l'offre de lancement, sans tarif fondateur
  r = await fixerDemande(env, w, 'annee', '2027-02-02T10:00:00Z');
  assert.equal(r.montant, 69.99);
});
