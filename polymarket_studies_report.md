# Études Polymarket/Kalshi — rapport du 2026-12-06

```
--- polymarket_leadlag ---
Polymarket : 8 partition(s), 929465 ticks lus, 381 match(s) avec série 'match'
  book_curves_live.jsonl: 2478 courbes reconstruites | 164704 points | 4 partitions
Pinnacle   : 326 match(s) avec courbe exploitable

========================================================================
LEAD/LAG POLYMARKET vs PINNACLE — marché 'match'
303 match(s) · grille 5 min · variations, pas niveaux
========================================================================
  décalage |  corrélation | qui mène
------------------------------------------------------------------------
    -60min |       -0.004 | Polymarket devant
    -55min |       -0.004 | Polymarket devant
    -50min |       -0.008 | Polymarket devant
    -45min |       +0.004 | Polymarket devant
    -40min |       +0.003 | Polymarket devant
    -35min |       -0.003 | Polymarket devant
    -30min |       -0.002 | Polymarket devant
    -25min |       -0.006 | Polymarket devant
    -20min |       -0.008 | Polymarket devant
    -15min |       -0.001 | Polymarket devant
    -10min |       +0.001 | Polymarket devant
     -5min |       +0.030 | Polymarket devant
     +0min |       +0.095 | simultané  <<<
     +5min |       +0.055 | Pinnacle devant
    +10min |       +0.010 | Pinnacle devant
    +15min |       +0.015 | Pinnacle devant
    +20min |       -0.013 | Pinnacle devant
    +25min |       +0.009 | Pinnacle devant
    +30min |       +0.007 | Pinnacle devant
    +35min |       +0.011 | Pinnacle devant
    +40min |       -0.006 | Pinnacle devant
    +45min |       -0.005 | Pinnacle devant
    +50min |       -0.003 | Pinnacle devant
    +55min |       -0.001 | Pinnacle devant
    +60min |       +0.001 | Pinnacle devant

Maximum à +0 min (corrélation +0.095)
Seuil de bruit (95e centile sur 200 appariements factices) : +0.076
→ Le maximum dépasse la distribution nulle. Signal à confirmer
  sur davantage de matchs avant toute conclusion.
⚠️ |décalage| <= 5 min = pas de la grille. Les courbes pinnacle sont échantillonnées toutes les 5-10 min : un décalage
  de cet ordre est INDISCERNABLE de zéro, quelle que soit la corrélation.

Rapport écrit dans polymarket_leadlag_report.json

--- polymarket_studies ---
Source(s) : kalshi (8 partition(s))
  929465 ticks lus · 381 match(s) exploitables (fourchette max 10 pts)
Books      : 342 match(s), dont 326 avec pinnacle

==========================================================================
1. VALIDATION DU DÉVIGAGE — Shin(Pinnacle) vs marché de prédiction
==========================================================================
  n = 317 matchs (31503 instants, grille 5 min)
  écart moyen Shin - marché      : -0.04 pts  IC95 [-0.11 ; +0.04]
  écart médian par match : -0.06 pts

  méthode          matchs  écart moyen                IC95
  --------------------------------------------------------
  Shin                317       -0.04  [-0.11 ; +0.04]
  proportionnel       317       -0.19  [-0.34 ; -0.04]
  → plus proche de Polymarket : Shin (écart 0.04 contre 0.19 pt)

   tranche favori | matchs |  écart moyen |               IC95
  ------------------------------------------------------------
           50-60% |    72 |       -0.02 | [ -0.19 ;  +0.15]
           60-70% |   100 |       -0.22 | [ -0.64 ;  +0.19]
           70-80% |    91 |       -0.11 | [ -0.46 ;  +0.25]
           80-90% |    66 |       -0.34 | [ -0.68 ;  -0.01]
             90%+ |    43 |       +0.26 | [ -0.30 ;  +0.82]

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
      confirme |        10 |      +12.4% |     +14.8% | [  +7.3 ;  +22.4]
       infirme |         0 | trop peu
          muet |        30 |      +14.0% |     +17.5% | [ +13.0 ;  +22.0]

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

  HORS ÉCHANTILLON (décisif) — 14 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %         3   trop peu
  55 – 70 %         3   trop peu

  origine (pour mémoire) — 0 observation(s)

==============================================================================
KALSHI
==============================================================================

  HORS ÉCHANTILLON (décisif) — 30 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %         8   trop peu
  55 – 70 %         8   trop peu

  origine (pour mémoire) — 0 observation(s)

==============================================================================
→ rien de concluant hors échantillon. Laisser l'échantillon grossir.
==============================================================================

Rapport écrit dans pm_calibration_track.json

--- pm_observations ---
ResultIndex : 3967 résultats · 3863 paires · fenêtre ±5 j
6638 match(s) en contexte · 6341 avec courbe pinnacle
polymarket : 2,708,479 ticks lus · 294 observation(s)
kalshi : 929,465 ticks lus · 668 observation(s)

==========================================================================
TABLE CONSOLIDÉE — 962 observation(s)
==========================================================================
  avec résultat connu     : 44
  postérieures au gel     : 44
  avec prix pinnacle    : 908

  par marché (avec résultat) : kalshi 30 · polymarket 14

  par niveau (avec résultat) : challenger 44

  tranche de prix      n  dont après gel
  ----------------------------------------
  0 – 15 %             2               2
  15 – 30 %            5               5
  30 – 45 %           11              11
  45 – 55 %            8               8
  55 – 70 %           11              11
  70 – 85 %            5               5
  85 – 100 %           2               2

pm_observations.jsonl
  Les études lisent désormais ce fichier au lieu de reparcourir
  3,4 millions de ticks à chaque exécution.

--- kalshi_lead_track ---
HYPOTHÈSE GELÉE N°13 — Kalshi mène-t-il Pinnacle ? (gel 2026-09-05)
  horizon 45 min · seuil signal 1.0 pt · fourchette <= 2 pts
  900 observation(s) construite(s) · 480 nouvelle(s) · 38659 au journal kalshi_lead_obs.jsonl

```
