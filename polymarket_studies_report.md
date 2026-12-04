# Études Polymarket/Kalshi — rapport du 2026-12-04

```
--- polymarket_leadlag ---
Polymarket : 8 partition(s), 833433 ticks lus, 317 match(s) avec série 'match'
  book_curves_live.jsonl: 2339 courbes reconstruites | 225066 points | 4 partitions
Pinnacle   : 280 match(s) avec courbe exploitable

========================================================================
LEAD/LAG POLYMARKET vs PINNACLE — marché 'match'
266 match(s) · grille 5 min · variations, pas niveaux
========================================================================
  décalage |  corrélation | qui mène
------------------------------------------------------------------------
    -60min |       -0.010 | Polymarket devant
    -55min |       +0.004 | Polymarket devant
    -50min |       -0.005 | Polymarket devant
    -45min |       -0.007 | Polymarket devant
    -40min |       +0.007 | Polymarket devant
    -35min |       -0.004 | Polymarket devant
    -30min |       +0.002 | Polymarket devant
    -25min |       -0.004 | Polymarket devant
    -20min |       -0.005 | Polymarket devant
    -15min |       -0.006 | Polymarket devant
    -10min |       +0.011 | Polymarket devant
     -5min |       +0.023 | Polymarket devant
     +0min |       +0.086 | simultané  <<<
     +5min |       +0.056 | Pinnacle devant
    +10min |       +0.007 | Pinnacle devant
    +15min |       +0.026 | Pinnacle devant
    +20min |       +0.008 | Pinnacle devant
    +25min |       +0.008 | Pinnacle devant
    +30min |       +0.018 | Pinnacle devant
    +35min |       +0.012 | Pinnacle devant
    +40min |       +0.003 | Pinnacle devant
    +45min |       +0.005 | Pinnacle devant
    +50min |       +0.001 | Pinnacle devant
    +55min |       -0.009 | Pinnacle devant
    +60min |       -0.003 | Pinnacle devant

Maximum à +0 min (corrélation +0.086)
Seuil de bruit (95e centile sur 200 appariements factices) : +0.071
→ Le maximum dépasse la distribution nulle. Signal à confirmer
  sur davantage de matchs avant toute conclusion.
⚠️ |décalage| <= 5 min = pas de la grille. Les courbes pinnacle sont échantillonnées toutes les 5-10 min : un décalage
  de cet ordre est INDISCERNABLE de zéro, quelle que soit la corrélation.

Rapport écrit dans polymarket_leadlag_report.json

--- polymarket_studies ---
Source(s) : kalshi (8 partition(s))
  833433 ticks lus · 317 match(s) exploitables (fourchette max 10 pts)
Books      : 288 match(s), dont 280 avec pinnacle

==========================================================================
1. VALIDATION DU DÉVIGAGE — Shin(Pinnacle) vs marché de prédiction
==========================================================================
  n = 273 matchs (27093 instants, grille 5 min)
  écart moyen Shin - marché      : -0.06 pts  IC95 [-0.14 ; +0.03]
  écart médian par match : -0.08 pts

  méthode          matchs  écart moyen                IC95
  --------------------------------------------------------
  Shin                273       -0.06  [-0.14 ; +0.03]
  proportionnel       273       -0.22  [-0.37 ; -0.07]
  → plus proche de Polymarket : Shin (écart 0.06 contre 0.22 pt)

   tranche favori | matchs |  écart moyen |               IC95
  ------------------------------------------------------------
           50-60% |    74 |       -0.06 | [ -0.29 ;  +0.16]
           60-70% |    79 |       -0.26 | [ -0.58 ;  +0.07]
           70-80% |    74 |       -0.04 | [ -0.24 ;  +0.17]
           80-90% |    52 |       -0.23 | [ -0.44 ;  -0.03]
             90%+ |    32 |       +0.04 | [ -0.44 ;  +0.51]

  → Shin est INDISCERNABLE du prix du marché de prédiction : le dévigage
    partout dans le projet est validé.
  ⚠️ ceci suppose que le milieu de fourchette Polymarket est non biaisé.
    Une fourchette large le rend imprécis, pas forcément faux — mais si
    l'écart varie fortement selon la tranche, suspecter Polymarket autant
    que Shin.

==========================================================================
2. LE MARCHÉ DE PRÉDICTION COMME CONFIRMATEUR — l'écart chez un book mou
   se referme-t-il mieux quand il confirme ? (mouvement ≥ 3 pts)
==========================================================================
    Polymarket |  n écarts |  CLV médian |  CLV moyen |               IC95
  --------------------------------------------------------------------
      confirme |        14 |      +12.0% |     +16.1% | [ +10.5 ;  +21.8]
       infirme |         0 | trop peu
          muet |        21 |      +15.4% |     +16.5% | [ +10.5 ;  +22.5]

  → pas encore assez d'écarts dans les deux groupes pour comparer.

==========================================================================
3. DIVERGENCE ≥ 5 PTS — qui a raison, le marché ou pinnacle ?
==========================================================================
  0 match(s) divergent(s) avec résultat connu — trop peu.
  Il en faut plusieurs centaines : compter quelques semaines.

Rapport écrit dans polymarket_studies_report.json

--- pm_calibration_track ---
ResultIndex : 3967 résultats · 3863 paires · fenêtre ±5 j

==============================================================================
HYPOTHÈSE GELÉE N°12 — calibration des marchés de prédiction
Gelée le 2026-08-24 · tranches et sens FIXÉS, non modifiables
==============================================================================
  30 – 45 % : sous-évaluée attendue   (+5,2 PM / +7,2 KX à la mesure)
  55 – 70 % : sur-évaluée attendue    (−2,8 PM / −4,7 KX)

==============================================================================
POLYMARKET
==============================================================================

  HORS ÉCHANTILLON (décisif) — 28 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %         7   trop peu
  55 – 70 %         7   trop peu

  origine (pour mémoire) — 0 observation(s)

==============================================================================
KALSHI
==============================================================================

  HORS ÉCHANTILLON (décisif) — 44 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %        12   trop peu
  55 – 70 %        12   trop peu

  origine (pour mémoire) — 0 observation(s)

==============================================================================
→ rien de concluant hors échantillon. Laisser l'échantillon grossir.
==============================================================================

Rapport écrit dans pm_calibration_track.json

--- pm_observations ---
ResultIndex : 3967 résultats · 3863 paires · fenêtre ±5 j
6479 match(s) en contexte · 6258 avec courbe pinnacle
polymarket : 1,499,239 ticks lus · 234 observation(s)
kalshi : 833,433 ticks lus · 572 observation(s)

==========================================================================
TABLE CONSOLIDÉE — 806 observation(s)
==========================================================================
  avec résultat connu     : 72
  postérieures au gel     : 72
  avec prix pinnacle    : 786

  par marché (avec résultat) : kalshi 44 · polymarket 28

  par niveau (avec résultat) : challenger 72

  tranche de prix      n  dont après gel
  ----------------------------------------
  0 – 15 %             4               4
  15 – 30 %            5               5
  30 – 45 %           19              19
  45 – 55 %           16              16
  55 – 70 %           19              19
  70 – 85 %            5               5
  85 – 100 %           4               4

pm_observations.jsonl
  Les études lisent désormais ce fichier au lieu de reparcourir
  3,4 millions de ticks à chaque exécution.

--- kalshi_lead_track ---
HYPOTHÈSE GELÉE N°13 — Kalshi mène-t-il Pinnacle ? (gel 2026-09-05)
  horizon 45 min · seuil signal 1.0 pt · fourchette <= 2 pts
  401 observation(s) construite(s) · 108 nouvelle(s) · 37997 au journal kalshi_lead_obs.jsonl

```
