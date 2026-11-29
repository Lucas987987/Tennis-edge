# Études Polymarket/Kalshi — rapport du 2026-11-29

```
--- polymarket_leadlag ---
Polymarket : 8 partition(s), 1054110 ticks lus, 435 match(s) avec série 'match'
  book_curves_live.jsonl: 2136 courbes reconstruites | 146553 points | 4 partitions
Pinnacle   : 362 match(s) avec courbe exploitable

========================================================================
LEAD/LAG POLYMARKET vs PINNACLE — marché 'match'
333 match(s) · grille 5 min · variations, pas niveaux
========================================================================
  décalage |  corrélation | qui mène
------------------------------------------------------------------------
    -60min |       -0.002 | Polymarket devant
    -55min |       -0.009 | Polymarket devant
    -50min |       +0.000 | Polymarket devant
    -45min |       -0.016 | Polymarket devant
    -40min |       +0.002 | Polymarket devant
    -35min |       +0.006 | Polymarket devant
    -30min |       -0.009 | Polymarket devant
    -25min |       +0.000 | Polymarket devant
    -20min |       +0.008 | Polymarket devant
    -15min |       -0.003 | Polymarket devant
    -10min |       +0.027 | Polymarket devant
     -5min |       +0.025 | Polymarket devant
     +0min |       +0.155 | simultané  <<<
     +5min |       +0.065 | Pinnacle devant
    +10min |       +0.017 | Pinnacle devant
    +15min |       +0.012 | Pinnacle devant
    +20min |       +0.013 | Pinnacle devant
    +25min |       +0.004 | Pinnacle devant
    +30min |       +0.007 | Pinnacle devant
    +35min |       +0.007 | Pinnacle devant
    +40min |       +0.008 | Pinnacle devant
    +45min |       -0.007 | Pinnacle devant
    +50min |       -0.006 | Pinnacle devant
    +55min |       +0.002 | Pinnacle devant
    +60min |       -0.001 | Pinnacle devant

Maximum à +0 min (corrélation +0.155)
Seuil de bruit (95e centile sur 200 appariements factices) : +0.081
→ Le maximum dépasse la distribution nulle. Signal à confirmer
  sur davantage de matchs avant toute conclusion.
⚠️ |décalage| <= 5 min = pas de la grille. Les courbes pinnacle sont échantillonnées toutes les 5-10 min : un décalage
  de cet ordre est INDISCERNABLE de zéro, quelle que soit la corrélation.

Rapport écrit dans polymarket_leadlag_report.json

--- polymarket_studies ---
Source(s) : kalshi (8 partition(s))
  1054110 ticks lus · 435 match(s) exploitables (fourchette max 10 pts)
Books      : 380 match(s), dont 362 avec pinnacle

==========================================================================
1. VALIDATION DU DÉVIGAGE — Shin(Pinnacle) vs marché de prédiction
==========================================================================
  n = 350 matchs (34011 instants, grille 5 min)
  écart moyen Shin - marché      : -0.01 pts  IC95 [-0.09 ; +0.07]
  écart médian par match : +0.01 pts

  méthode          matchs  écart moyen                IC95
  --------------------------------------------------------
  Shin                350       -0.01  [-0.09 ; +0.07]
  proportionnel       350       -0.04  [-0.18 ; +0.10]
  → plus proche de Polymarket : Shin (écart 0.01 contre 0.04 pt)
    mais la différence entre les deux est elle-même négligeable :
    sur cet échantillon, le choix de méthode ne change rien.

   tranche favori | matchs |  écart moyen |               IC95
  ------------------------------------------------------------
           50-60% |    95 |       +0.14 | [ -0.04 ;  +0.32]
           60-70% |   107 |       -0.05 | [ -0.39 ;  +0.28]
           70-80% |    91 |       +0.06 | [ -0.27 ;  +0.39]
           80-90% |    77 |       -0.14 | [ -0.31 ;  +0.03]
             90%+ |    50 |       +0.01 | [ -0.27 ;  +0.28]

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
      confirme |        20 |       +9.8% |     +17.5% | [  +6.6 ;  +28.5]
       infirme |         0 | trop peu
          muet |        45 |       +8.2% |     +13.1% | [  +9.4 ;  +16.9]

  → pas encore assez d'écarts dans les deux groupes pour comparer.

==========================================================================
3. DIVERGENCE ≥ 5 PTS — qui a raison, le marché ou pinnacle ?
==========================================================================
  0 match(s) divergent(s) avec résultat connu — trop peu.
  Il en faut plusieurs centaines : compter quelques semaines.

Rapport écrit dans polymarket_studies_report.json

--- pm_calibration_track ---
ResultIndex : 3937 résultats · 3834 paires · fenêtre ±5 j

==============================================================================
HYPOTHÈSE GELÉE N°12 — calibration des marchés de prédiction
Gelée le 2026-08-24 · tranches et sens FIXÉS, non modifiables
==============================================================================
  30 – 45 % : sous-évaluée attendue   (+5,2 PM / +7,2 KX à la mesure)
  55 – 70 % : sur-évaluée attendue    (−2,8 PM / −4,7 KX)

==============================================================================
POLYMARKET
==============================================================================

  HORS ÉCHANTILLON (décisif) — 54 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %        14   trop peu
  55 – 70 %        14   trop peu

  origine (pour mémoire) — 0 observation(s)

==============================================================================
KALSHI
==============================================================================

  HORS ÉCHANTILLON (décisif) — 82 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %        21     38.3%     38.1%    -0.2  [ -17.6 ;  +20.8]
                        il faudrait ~160191 obs pour trancher à cet écart (160170 manquantes)
  55 – 70 %        21     61.6%     57.1%    -4.5  [ -25.1 ;  +13.9]
                        il faudrait ~449 obs pour trancher à cet écart (428 manquantes)

  origine (pour mémoire) — 0 observation(s)

==============================================================================
→ rien de concluant hors échantillon. Laisser l'échantillon grossir.
==============================================================================

Rapport écrit dans pm_calibration_track.json

--- pm_observations ---
ResultIndex : 3937 résultats · 3834 paires · fenêtre ±5 j
6155 match(s) en contexte · 6060 avec courbe pinnacle
polymarket : 2,746,490 ticks lus · 380 observation(s)
kalshi : 1,054,110 ticks lus · 760 observation(s)

==========================================================================
TABLE CONSOLIDÉE — 1140 observation(s)
==========================================================================
  avec résultat connu     : 136
  postérieures au gel     : 136
  avec prix pinnacle    : 1080

  par marché (avec résultat) : kalshi 82 · polymarket 54

  par niveau (avec résultat) : challenger 136

  tranche de prix      n  dont après gel
  ----------------------------------------
  0 – 15 %             6               6
  15 – 30 %           14              14
  30 – 45 %           35              35
  45 – 55 %           26              26
  55 – 70 %           35              35
  70 – 85 %           14              14
  85 – 100 %           6               6

pm_observations.jsonl
  Les études lisent désormais ce fichier au lieu de reparcourir
  3,4 millions de ticks à chaque exécution.

--- kalshi_lead_track ---
HYPOTHÈSE GELÉE N°13 — Kalshi mène-t-il Pinnacle ? (gel 2026-09-05)
  horizon 45 min · seuil signal 1.0 pt · fourchette <= 2 pts
  1649 observation(s) construite(s) · 528 nouvelle(s) · 36309 au journal kalshi_lead_obs.jsonl

```
