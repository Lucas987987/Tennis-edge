# Études Polymarket/Kalshi — rapport du 2026-11-30

```
--- polymarket_leadlag ---
Polymarket : 8 partition(s), 1047474 ticks lus, 406 match(s) avec série 'match'
  book_curves_live.jsonl: 2803 courbes reconstruites | 221189 points | 4 partitions
Pinnacle   : 351 match(s) avec courbe exploitable

========================================================================
LEAD/LAG POLYMARKET vs PINNACLE — marché 'match'
329 match(s) · grille 5 min · variations, pas niveaux
========================================================================
  décalage |  corrélation | qui mène
------------------------------------------------------------------------
    -60min |       -0.001 | Polymarket devant
    -55min |       -0.004 | Polymarket devant
    -50min |       -0.008 | Polymarket devant
    -45min |       -0.007 | Polymarket devant
    -40min |       -0.006 | Polymarket devant
    -35min |       -0.004 | Polymarket devant
    -30min |       -0.006 | Polymarket devant
    -25min |       +0.001 | Polymarket devant
    -20min |       +0.004 | Polymarket devant
    -15min |       -0.001 | Polymarket devant
    -10min |       +0.023 | Polymarket devant
     -5min |       +0.038 | Polymarket devant
     +0min |       +0.133 | simultané  <<<
     +5min |       +0.055 | Pinnacle devant
    +10min |       +0.023 | Pinnacle devant
    +15min |       +0.004 | Pinnacle devant
    +20min |       +0.015 | Pinnacle devant
    +25min |       +0.006 | Pinnacle devant
    +30min |       +0.010 | Pinnacle devant
    +35min |       -0.007 | Pinnacle devant
    +40min |       +0.005 | Pinnacle devant
    +45min |       +0.001 | Pinnacle devant
    +50min |       -0.001 | Pinnacle devant
    +55min |       -0.008 | Pinnacle devant
    +60min |       +0.005 | Pinnacle devant

Maximum à +0 min (corrélation +0.133)
Seuil de bruit (95e centile sur 200 appariements factices) : +0.072
→ Le maximum dépasse la distribution nulle. Signal à confirmer
  sur davantage de matchs avant toute conclusion.
⚠️ |décalage| <= 5 min = pas de la grille. Les courbes pinnacle sont échantillonnées toutes les 5-10 min : un décalage
  de cet ordre est INDISCERNABLE de zéro, quelle que soit la corrélation.

Rapport écrit dans polymarket_leadlag_report.json

--- polymarket_studies ---
Source(s) : kalshi (8 partition(s))
  1047474 ticks lus · 406 match(s) exploitables (fourchette max 10 pts)
Books      : 371 match(s), dont 351 avec pinnacle

==========================================================================
1. VALIDATION DU DÉVIGAGE — Shin(Pinnacle) vs marché de prédiction
==========================================================================
  n = 344 matchs (34317 instants, grille 5 min)
  écart moyen Shin - marché      : +0.02 pts  IC95 [-0.06 ; +0.11]
  écart médian par match : +0.04 pts

  méthode          matchs  écart moyen                IC95
  --------------------------------------------------------
  Shin                344       +0.02  [-0.06 ; +0.11]
  proportionnel       344       -0.09  [-0.23 ; +0.05]
  → plus proche de Polymarket : Shin (écart 0.02 contre 0.09 pt)
    mais la différence entre les deux est elle-même négligeable :
    sur cet échantillon, le choix de méthode ne change rien.

   tranche favori | matchs |  écart moyen |               IC95
  ------------------------------------------------------------
           50-60% |    93 |       +0.09 | [ -0.04 ;  +0.23]
           60-70% |   104 |       +0.02 | [ -0.20 ;  +0.24]
           70-80% |    90 |       +0.03 | [ -0.53 ;  +0.58]
           80-90% |    72 |       +0.00 | [ -0.18 ;  +0.19]
             90%+ |    46 |       +0.14 | [ -0.15 ;  +0.43]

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
      confirme |        19 |      +10.0% |     +18.2% | [  +6.6 ;  +29.7]
       infirme |         0 | trop peu
          muet |        43 |       +8.2% |     +13.2% | [  +9.2 ;  +17.2]

  → pas encore assez d'écarts dans les deux groupes pour comparer.

==========================================================================
3. DIVERGENCE ≥ 5 PTS — qui a raison, le marché ou pinnacle ?
==========================================================================
  0 match(s) divergent(s) avec résultat connu — trop peu.
  Il en faut plusieurs centaines : compter quelques semaines.

Rapport écrit dans polymarket_studies_report.json

--- pm_calibration_track ---
ResultIndex : 3950 résultats · 3847 paires · fenêtre ±5 j

==============================================================================
HYPOTHÈSE GELÉE N°12 — calibration des marchés de prédiction
Gelée le 2026-08-24 · tranches et sens FIXÉS, non modifiables
==============================================================================
  30 – 45 % : sous-évaluée attendue   (+5,2 PM / +7,2 KX à la mesure)
  55 – 70 % : sur-évaluée attendue    (−2,8 PM / −4,7 KX)

==============================================================================
POLYMARKET
==============================================================================

  HORS ÉCHANTILLON (décisif) — 48 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %        14   trop peu
  55 – 70 %        14   trop peu

  origine (pour mémoire) — 0 observation(s)

==============================================================================
KALSHI
==============================================================================

  HORS ÉCHANTILLON (décisif) — 76 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %        21     38.4%     47.6%    +9.2  [ -10.0 ;  +29.2]
                        il faudrait ~107 obs pour trancher à cet écart (86 manquantes)
  55 – 70 %        21     61.6%     47.6%   -14.0  [ -33.3 ;   +6.0]
                        il faudrait ~47 obs pour trancher à cet écart (26 manquantes)

  origine (pour mémoire) — 0 observation(s)

==============================================================================
→ rien de concluant hors échantillon. Laisser l'échantillon grossir.
==============================================================================

Rapport écrit dans pm_calibration_track.json

--- pm_observations ---
ResultIndex : 3950 résultats · 3847 paires · fenêtre ±5 j
6327 match(s) en contexte · 6112 avec courbe pinnacle
polymarket : 2,470,599 ticks lus · 356 observation(s)
kalshi : 1,047,474 ticks lus · 740 observation(s)

==========================================================================
TABLE CONSOLIDÉE — 1096 observation(s)
==========================================================================
  avec résultat connu     : 124
  postérieures au gel     : 124
  avec prix pinnacle    : 1020

  par marché (avec résultat) : kalshi 76 · polymarket 48

  par niveau (avec résultat) : challenger 124

  tranche de prix      n  dont après gel
  ----------------------------------------
  0 – 15 %             4               4
  15 – 30 %           12              12
  30 – 45 %           35              35
  45 – 55 %           22              22
  55 – 70 %           35              35
  70 – 85 %           12              12
  85 – 100 %           4               4

pm_observations.jsonl
  Les études lisent désormais ce fichier au lieu de reparcourir
  3,4 millions de ticks à chaque exécution.

--- kalshi_lead_track ---
HYPOTHÈSE GELÉE N°13 — Kalshi mène-t-il Pinnacle ? (gel 2026-09-05)
  horizon 45 min · seuil signal 1.0 pt · fourchette <= 2 pts
  1469 observation(s) construite(s) · 690 nouvelle(s) · 36999 au journal kalshi_lead_obs.jsonl

```
