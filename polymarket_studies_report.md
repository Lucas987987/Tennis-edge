# Études Polymarket/Kalshi — rapport du 2026-12-05

```
--- polymarket_leadlag ---
Polymarket : 8 partition(s), 860823 ticks lus, 320 match(s) avec série 'match'
  book_curves_live.jsonl: 1657 courbes reconstruites | 164455 points | 4 partitions
Pinnacle   : 282 match(s) avec courbe exploitable

========================================================================
LEAD/LAG POLYMARKET vs PINNACLE — marché 'match'
265 match(s) · grille 5 min · variations, pas niveaux
========================================================================
  décalage |  corrélation | qui mène
------------------------------------------------------------------------
    -60min |       -0.010 | Polymarket devant
    -55min |       -0.004 | Polymarket devant
    -50min |       -0.003 | Polymarket devant
    -45min |       +0.003 | Polymarket devant
    -40min |       +0.010 | Polymarket devant
    -35min |       -0.003 | Polymarket devant
    -30min |       -0.002 | Polymarket devant
    -25min |       -0.010 | Polymarket devant
    -20min |       -0.003 | Polymarket devant
    -15min |       -0.005 | Polymarket devant
    -10min |       +0.002 | Polymarket devant
     -5min |       +0.016 | Polymarket devant
     +0min |       +0.093 | simultané  <<<
     +5min |       +0.061 | Pinnacle devant
    +10min |       +0.013 | Pinnacle devant
    +15min |       +0.016 | Pinnacle devant
    +20min |       -0.001 | Pinnacle devant
    +25min |       +0.008 | Pinnacle devant
    +30min |       +0.010 | Pinnacle devant
    +35min |       +0.008 | Pinnacle devant
    +40min |       +0.003 | Pinnacle devant
    +45min |       +0.000 | Pinnacle devant
    +50min |       -0.005 | Pinnacle devant
    +55min |       -0.005 | Pinnacle devant
    +60min |       +0.003 | Pinnacle devant

Maximum à +0 min (corrélation +0.093)
Seuil de bruit (95e centile sur 200 appariements factices) : +0.069
→ Le maximum dépasse la distribution nulle. Signal à confirmer
  sur davantage de matchs avant toute conclusion.
⚠️ |décalage| <= 5 min = pas de la grille. Les courbes pinnacle sont échantillonnées toutes les 5-10 min : un décalage
  de cet ordre est INDISCERNABLE de zéro, quelle que soit la corrélation.

Rapport écrit dans polymarket_leadlag_report.json

--- polymarket_studies ---
Source(s) : kalshi (8 partition(s))
  860823 ticks lus · 320 match(s) exploitables (fourchette max 10 pts)
Books      : 284 match(s), dont 282 avec pinnacle

==========================================================================
1. VALIDATION DU DÉVIGAGE — Shin(Pinnacle) vs marché de prédiction
==========================================================================
  n = 275 matchs (29081 instants, grille 5 min)
  écart moyen Shin - marché      : -0.03 pts  IC95 [-0.12 ; +0.05]
  écart médian par match : -0.05 pts

  méthode          matchs  écart moyen                IC95
  --------------------------------------------------------
  Shin                275       -0.03  [-0.12 ; +0.05]
  proportionnel       275       -0.19  [-0.34 ; -0.03]
  → plus proche de Polymarket : Shin (écart 0.03 contre 0.19 pt)

   tranche favori | matchs |  écart moyen |               IC95
  ------------------------------------------------------------
           50-60% |    69 |       +0.01 | [ -0.16 ;  +0.18]
           60-70% |    85 |       -0.13 | [ -0.54 ;  +0.28]
           70-80% |    77 |       -0.06 | [ -0.26 ;  +0.14]
           80-90% |    58 |       -0.29 | [ -0.49 ;  -0.08]
             90%+ |    31 |       +0.31 | [ -0.46 ;  +1.08]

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
      confirme |         9 |      +20.0% |     +21.1% | [ +13.9 ;  +28.3]
       infirme |         0 | trop peu
          muet |        26 |      +19.0% |     +18.8% | [ +13.8 ;  +23.8]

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

  HORS ÉCHANTILLON (décisif) — 18 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %         5   trop peu
  55 – 70 %         5   trop peu

  origine (pour mémoire) — 0 observation(s)

==============================================================================
KALSHI
==============================================================================

  HORS ÉCHANTILLON (décisif) — 34 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %        10   trop peu
  55 – 70 %        10   trop peu

  origine (pour mémoire) — 0 observation(s)

==============================================================================
→ rien de concluant hors échantillon. Laisser l'échantillon grossir.
==============================================================================

Rapport écrit dans pm_calibration_track.json

--- pm_observations ---
ResultIndex : 3967 résultats · 3863 paires · fenêtre ±5 j
6501 match(s) en contexte · 6279 avec courbe pinnacle
polymarket : 2,001,673 ticks lus · 232 observation(s)
kalshi : 860,823 ticks lus · 564 observation(s)

==========================================================================
TABLE CONSOLIDÉE — 796 observation(s)
==========================================================================
  avec résultat connu     : 52
  postérieures au gel     : 52
  avec prix pinnacle    : 786

  par marché (avec résultat) : kalshi 34 · polymarket 18

  par niveau (avec résultat) : challenger 52

  tranche de prix      n  dont après gel
  ----------------------------------------
  0 – 15 %             2               2
  15 – 30 %            5               5
  30 – 45 %           15              15
  45 – 55 %            8               8
  55 – 70 %           15              15
  70 – 85 %            5               5
  85 – 100 %           2               2

pm_observations.jsonl
  Les études lisent désormais ce fichier au lieu de reparcourir
  3,4 millions de ticks à chaque exécution.

--- kalshi_lead_track ---
HYPOTHÈSE GELÉE N°13 — Kalshi mène-t-il Pinnacle ? (gel 2026-09-05)
  horizon 45 min · seuil signal 1.0 pt · fourchette <= 2 pts
  453 observation(s) construite(s) · 182 nouvelle(s) · 38179 au journal kalshi_lead_obs.jsonl

```
