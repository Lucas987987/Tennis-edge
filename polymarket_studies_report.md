# Études Polymarket/Kalshi — rapport du 2026-12-01

```
--- polymarket_leadlag ---
Polymarket : 8 partition(s), 1063982 ticks lus, 416 match(s) avec série 'match'
  book_curves_live.jsonl: 3522 courbes reconstruites | 314247 points | 4 partitions
Pinnacle   : 345 match(s) avec courbe exploitable

========================================================================
LEAD/LAG POLYMARKET vs PINNACLE — marché 'match'
327 match(s) · grille 5 min · variations, pas niveaux
========================================================================
  décalage |  corrélation | qui mène
------------------------------------------------------------------------
    -60min |       -0.004 | Polymarket devant
    -55min |       +0.001 | Polymarket devant
    -50min |       -0.014 | Polymarket devant
    -45min |       -0.004 | Polymarket devant
    -40min |       +0.005 | Polymarket devant
    -35min |       -0.007 | Polymarket devant
    -30min |       -0.003 | Polymarket devant
    -25min |       +0.004 | Polymarket devant
    -20min |       -0.001 | Polymarket devant
    -15min |       +0.001 | Polymarket devant
    -10min |       +0.028 | Polymarket devant
     -5min |       +0.033 | Polymarket devant
     +0min |       +0.134 | simultané  <<<
     +5min |       +0.059 | Pinnacle devant
    +10min |       +0.004 | Pinnacle devant
    +15min |       +0.003 | Pinnacle devant
    +20min |       +0.019 | Pinnacle devant
    +25min |       +0.016 | Pinnacle devant
    +30min |       +0.016 | Pinnacle devant
    +35min |       -0.005 | Pinnacle devant
    +40min |       +0.012 | Pinnacle devant
    +45min |       -0.001 | Pinnacle devant
    +50min |       +0.005 | Pinnacle devant
    +55min |       -0.011 | Pinnacle devant
    +60min |       -0.004 | Pinnacle devant

Maximum à +0 min (corrélation +0.134)
Seuil de bruit (95e centile sur 200 appariements factices) : +0.069
→ Le maximum dépasse la distribution nulle. Signal à confirmer
  sur davantage de matchs avant toute conclusion.
⚠️ |décalage| <= 5 min = pas de la grille. Les courbes pinnacle sont échantillonnées toutes les 5-10 min : un décalage
  de cet ordre est INDISCERNABLE de zéro, quelle que soit la corrélation.

Rapport écrit dans polymarket_leadlag_report.json

--- polymarket_studies ---
Source(s) : kalshi (8 partition(s))
  1063982 ticks lus · 416 match(s) exploitables (fourchette max 10 pts)
Books      : 388 match(s), dont 345 avec pinnacle

==========================================================================
1. VALIDATION DU DÉVIGAGE — Shin(Pinnacle) vs marché de prédiction
==========================================================================
  n = 333 matchs (33249 instants, grille 5 min)
  écart moyen Shin - marché      : +0.00 pts  IC95 [-0.07 ; +0.08]
  écart médian par match : -0.01 pts

  méthode          matchs  écart moyen                IC95
  --------------------------------------------------------
  Shin                333       +0.00  [-0.07 ; +0.08]
  proportionnel       333       -0.06  [-0.19 ; +0.08]
  → plus proche de Polymarket : Shin (écart 0.00 contre 0.06 pt)
    mais la différence entre les deux est elle-même négligeable :
    sur cet échantillon, le choix de méthode ne change rien.

   tranche favori | matchs |  écart moyen |               IC95
  ------------------------------------------------------------
           50-60% |    91 |       +0.04 | [ -0.12 ;  +0.19]
           60-70% |    93 |       +0.06 | [ -0.16 ;  +0.29]
           70-80% |    90 |       -0.15 | [ -0.62 ;  +0.33]
           80-90% |    72 |       -0.07 | [ -0.25 ;  +0.11]
             90%+ |    41 |       +0.11 | [ -0.16 ;  +0.39]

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
      confirme |        21 |       +9.1% |      +9.8% | [  +6.8 ;  +12.7]
       infirme |         2 | trop peu
          muet |        33 |      +14.5% |     +14.1% | [  +9.9 ;  +18.3]

  → pas encore assez d'écarts dans les deux groupes pour comparer.

==========================================================================
3. DIVERGENCE ≥ 5 PTS — qui a raison, le marché ou pinnacle ?
==========================================================================
  0 match(s) divergent(s) avec résultat connu — trop peu.
  Il en faut plusieurs centaines : compter quelques semaines.

Rapport écrit dans polymarket_studies_report.json

--- pm_calibration_track ---
ResultIndex : 3961 résultats · 3857 paires · fenêtre ±5 j

==============================================================================
HYPOTHÈSE GELÉE N°12 — calibration des marchés de prédiction
Gelée le 2026-08-24 · tranches et sens FIXÉS, non modifiables
==============================================================================
  30 – 45 % : sous-évaluée attendue   (+5,2 PM / +7,2 KX à la mesure)
  55 – 70 % : sur-évaluée attendue    (−2,8 PM / −4,7 KX)

==============================================================================
POLYMARKET
==============================================================================

  HORS ÉCHANTILLON (décisif) — 42 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %        11   trop peu
  55 – 70 %        11   trop peu

  origine (pour mémoire) — 0 observation(s)

==============================================================================
KALSHI
==============================================================================

  HORS ÉCHANTILLON (décisif) — 64 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %        17     39.8%     41.2%    +1.4  [ -18.2 ;  +24.2]
                        il faudrait ~4817 obs pour trancher à cet écart (4800 manquantes)
  55 – 70 %        17     60.2%     52.9%    -7.3  [ -29.2 ;  +13.6]
                        il faudrait ~175 obs pour trancher à cet écart (158 manquantes)

  origine (pour mémoire) — 0 observation(s)

==============================================================================
→ rien de concluant hors échantillon. Laisser l'échantillon grossir.
==============================================================================

Rapport écrit dans pm_calibration_track.json

--- pm_observations ---
ResultIndex : 3961 résultats · 3857 paires · fenêtre ±5 j
6503 match(s) en contexte · 6176 avec courbe pinnacle
polymarket : 1,983,312 ticks lus · 320 observation(s)
kalshi : 1,063,982 ticks lus · 774 observation(s)

==========================================================================
TABLE CONSOLIDÉE — 1094 observation(s)
==========================================================================
  avec résultat connu     : 106
  postérieures au gel     : 106
  avec prix pinnacle    : 962

  par marché (avec résultat) : kalshi 64 · polymarket 42

  par niveau (avec résultat) : challenger 106

  tranche de prix      n  dont après gel
  ----------------------------------------
  0 – 15 %             5               5
  15 – 30 %           10              10
  30 – 45 %           28              28
  45 – 55 %           20              20
  55 – 70 %           28              28
  70 – 85 %           10              10
  85 – 100 %           5               5

pm_observations.jsonl
  Les études lisent désormais ce fichier au lieu de reparcourir
  3,4 millions de ticks à chaque exécution.

--- kalshi_lead_track ---
HYPOTHÈSE GELÉE N°13 — Kalshi mène-t-il Pinnacle ? (gel 2026-09-05)
  horizon 45 min · seuil signal 1.0 pt · fourchette <= 2 pts
  1609 observation(s) construite(s) · 853 nouvelle(s) · 37852 au journal kalshi_lead_obs.jsonl

```
