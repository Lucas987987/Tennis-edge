# Études Polymarket/Kalshi — rapport du 2026-12-14

```
--- polymarket_leadlag ---
Polymarket : 8 partition(s), 984268 ticks lus, 352 match(s) avec série 'match'
  book_curves_live.jsonl: 2469 courbes reconstruites | 208120 points | 4 partitions
Pinnacle   : 139 match(s) avec courbe exploitable

========================================================================
LEAD/LAG POLYMARKET vs PINNACLE — marché 'match'
138 match(s) · grille 5 min · variations, pas niveaux
========================================================================
  décalage |  corrélation | qui mène
------------------------------------------------------------------------
    -60min |       +0.003 | Polymarket devant
    -55min |       -0.001 | Polymarket devant
    -50min |       -0.004 | Polymarket devant
    -45min |       -0.006 | Polymarket devant
    -40min |       +0.010 | Polymarket devant
    -35min |       +0.005 | Polymarket devant
    -30min |       -0.003 | Polymarket devant
    -25min |       +0.024 | Polymarket devant
    -20min |       -0.006 | Polymarket devant
    -15min |       -0.002 | Polymarket devant
    -10min |       +0.024 | Polymarket devant
     -5min |       +0.042 | Polymarket devant
     +0min |       +0.015 | simultané
     +5min |       +0.043 | Pinnacle devant  <<<
    +10min |       +0.014 | Pinnacle devant
    +15min |       +0.013 | Pinnacle devant
    +20min |       +0.020 | Pinnacle devant
    +25min |       -0.007 | Pinnacle devant
    +30min |       +0.003 | Pinnacle devant
    +35min |       +0.009 | Pinnacle devant
    +40min |       -0.010 | Pinnacle devant
    +45min |       -0.001 | Pinnacle devant
    +50min |       +0.019 | Pinnacle devant
    +55min |       +0.011 | Pinnacle devant
    +60min |       -0.006 | Pinnacle devant

Maximum à +5 min (corrélation +0.043)
Seuil de bruit (95e centile sur 200 appariements factices) : +0.077
→ NON CONCLUANT : le maximum ne dépasse pas ce que produisent
  des paires de matchs sans rapport. Aucun lead/lag démontré.
⚠️ |décalage| <= 5 min = pas de la grille. Les courbes pinnacle sont échantillonnées toutes les 5-10 min : un décalage
  de cet ordre est INDISCERNABLE de zéro, quelle que soit la corrélation.

Rapport écrit dans polymarket_leadlag_report.json

--- polymarket_studies ---
Source(s) : kalshi (8 partition(s))
  984268 ticks lus · 351 match(s) exploitables (fourchette max 10 pts)
Books      : 148 match(s), dont 139 avec pinnacle

==========================================================================
1. VALIDATION DU DÉVIGAGE — Shin(Pinnacle) vs marché de prédiction
==========================================================================
  n = 139 matchs (14591 instants, grille 5 min)
  écart moyen Shin - marché      : -0.08 pts  IC95 [-0.22 ; +0.06]
  écart médian par match : -0.03 pts

  méthode          matchs  écart moyen                IC95
  --------------------------------------------------------
  Shin                139       -0.08  [-0.22 ; +0.06]
  proportionnel       139       -0.31  [-0.55 ; -0.07]
  → plus proche de Polymarket : Shin (écart 0.08 contre 0.31 pt)

   tranche favori | matchs |  écart moyen |               IC95
  ------------------------------------------------------------
           50-60% |    39 |       -0.30 | [ -0.71 ;  +0.11]
           60-70% |    45 |       -0.11 | [ -0.45 ;  +0.23]
           70-80% |    33 |       +0.01 | [ -0.32 ;  +0.34]
           80-90% |    34 |       +0.06 | [ -0.26 ;  +0.37]
             90%+ |    12 |       -0.39 | [ -1.00 ;  +0.22]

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
      confirme |         4 | trop peu
       infirme |         0 | trop peu
          muet |        10 |       +3.3% |      +7.9% | [  +2.1 ;  +13.7]

  → pas encore assez d'écarts dans les deux groupes pour comparer.

==========================================================================
3. DIVERGENCE ≥ 5 PTS — qui a raison, le marché ou pinnacle ?
==========================================================================
  0 match(s) divergent(s) avec résultat connu — trop peu.
  Il en faut plusieurs centaines : compter quelques semaines.

Rapport écrit dans polymarket_studies_report.json

--- pm_calibration_track ---
ResultIndex : 4760 résultats · 4624 paires · fenêtre ±5 j

==============================================================================
HYPOTHÈSE GELÉE N°12 — calibration des marchés de prédiction
Gelée le 2026-08-24 · tranches et sens FIXÉS, non modifiables
==============================================================================
  30 – 45 % : sous-évaluée attendue   (+5,2 PM / +7,2 KX à la mesure)
  55 – 70 % : sur-évaluée attendue    (−2,8 PM / −4,7 KX)

==============================================================================
POLYMARKET
==============================================================================

  HORS ÉCHANTILLON (décisif) — 0 observation(s)

  origine (pour mémoire) — 0 observation(s)

==============================================================================
KALSHI
==============================================================================

  HORS ÉCHANTILLON (décisif) — 0 observation(s)

  origine (pour mémoire) — 0 observation(s)

==============================================================================
→ rien de concluant hors échantillon. Laisser l'échantillon grossir.
==============================================================================

Rapport écrit dans pm_calibration_track.json

--- pm_observations ---
ResultIndex : 4760 résultats · 4624 paires · fenêtre ±5 j
6662 match(s) en contexte · 6417 avec courbe pinnacle
polymarket : 7,589,423 ticks lus · 176 observation(s)
kalshi : 984,268 ticks lus · 296 observation(s)

==========================================================================
TABLE CONSOLIDÉE — 472 observation(s)
==========================================================================
  avec résultat connu     : 0
  postérieures au gel     : 0
  avec prix pinnacle    : 434

  par marché (avec résultat) : 

  par niveau (avec résultat) : 

  tranche de prix      n  dont après gel
  ----------------------------------------
  0 – 15 %             0               0
  15 – 30 %            0               0
  30 – 45 %            0               0
  45 – 55 %            0               0
  55 – 70 %            0               0
  70 – 85 %            0               0
  85 – 100 %           0               0

pm_observations.jsonl
  Les études lisent désormais ce fichier au lieu de reparcourir
  3,4 millions de ticks à chaque exécution.

--- kalshi_lead_track ---
HYPOTHÈSE GELÉE N°13 — Kalshi mène-t-il Pinnacle ? (gel 2026-09-05)
  horizon 45 min · seuil signal 1.0 pt · fourchette <= 2 pts
  717 observation(s) construite(s) · 464 nouvelle(s) · 42396 au journal kalshi_lead_obs.jsonl

```
