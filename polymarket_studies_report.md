# Études Polymarket/Kalshi — rapport du 2026-12-03

```
--- polymarket_leadlag ---
Polymarket : 8 partition(s), 826443 ticks lus, 317 match(s) avec série 'match'
  book_curves_live.jsonl: 2753 courbes reconstruites | 286305 points | 4 partitions
Pinnacle   : 281 match(s) avec courbe exploitable

========================================================================
LEAD/LAG POLYMARKET vs PINNACLE — marché 'match'
259 match(s) · grille 5 min · variations, pas niveaux
========================================================================
  décalage |  corrélation | qui mène
------------------------------------------------------------------------
    -60min |       -0.013 | Polymarket devant
    -55min |       -0.001 | Polymarket devant
    -50min |       -0.008 | Polymarket devant
    -45min |       +0.001 | Polymarket devant
    -40min |       +0.002 | Polymarket devant
    -35min |       -0.004 | Polymarket devant
    -30min |       +0.009 | Polymarket devant
    -25min |       -0.005 | Polymarket devant
    -20min |       -0.007 | Polymarket devant
    -15min |       -0.012 | Polymarket devant
    -10min |       +0.011 | Polymarket devant
     -5min |       +0.038 | Polymarket devant
     +0min |       +0.087 | simultané  <<<
     +5min |       +0.053 | Pinnacle devant
    +10min |       +0.014 | Pinnacle devant
    +15min |       +0.007 | Pinnacle devant
    +20min |       +0.012 | Pinnacle devant
    +25min |       +0.008 | Pinnacle devant
    +30min |       +0.024 | Pinnacle devant
    +35min |       +0.004 | Pinnacle devant
    +40min |       +0.004 | Pinnacle devant
    +45min |       +0.006 | Pinnacle devant
    +50min |       +0.008 | Pinnacle devant
    +55min |       -0.022 | Pinnacle devant
    +60min |       -0.011 | Pinnacle devant

Maximum à +0 min (corrélation +0.087)
Seuil de bruit (95e centile sur 200 appariements factices) : +0.065
→ Le maximum dépasse la distribution nulle. Signal à confirmer
  sur davantage de matchs avant toute conclusion.
⚠️ |décalage| <= 5 min = pas de la grille. Les courbes pinnacle sont échantillonnées toutes les 5-10 min : un décalage
  de cet ordre est INDISCERNABLE de zéro, quelle que soit la corrélation.

Rapport écrit dans polymarket_leadlag_report.json

--- polymarket_studies ---
Source(s) : kalshi (8 partition(s))
  826443 ticks lus · 317 match(s) exploitables (fourchette max 10 pts)
Books      : 298 match(s), dont 281 avec pinnacle

==========================================================================
1. VALIDATION DU DÉVIGAGE — Shin(Pinnacle) vs marché de prédiction
==========================================================================
  n = 272 matchs (26612 instants, grille 5 min)
  écart moyen Shin - marché      : -0.02 pts  IC95 [-0.11 ; +0.06]
  écart médian par match : -0.06 pts

  méthode          matchs  écart moyen                IC95
  --------------------------------------------------------
  Shin                272       -0.02  [-0.11 ; +0.06]
  proportionnel       272       -0.14  [-0.30 ; +0.01]
  → plus proche de Polymarket : Shin (écart 0.02 contre 0.14 pt)

   tranche favori | matchs |  écart moyen |               IC95
  ------------------------------------------------------------
           50-60% |    76 |       -0.10 | [ -0.33 ;  +0.13]
           60-70% |    76 |       -0.08 | [ -0.29 ;  +0.14]
           70-80% |    69 |       -0.23 | [ -0.53 ;  +0.08]
           80-90% |    57 |       -0.13 | [ -0.34 ;  +0.08]
             90%+ |    34 |       +0.23 | [ -0.09 ;  +0.55]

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
      confirme |        15 |      +10.2% |     +15.8% | [ +10.4 ;  +21.1]
       infirme |         2 | trop peu
          muet |        19 |      +11.7% |     +14.3% | [  +9.0 ;  +19.6]

  → pas encore assez d'écarts dans les deux groupes pour comparer.

==========================================================================
3. DIVERGENCE ≥ 5 PTS — qui a raison, le marché ou pinnacle ?
==========================================================================
  0 match(s) divergent(s) avec résultat connu — trop peu.
  Il en faut plusieurs centaines : compter quelques semaines.

Rapport écrit dans polymarket_studies_report.json

--- pm_calibration_track ---
ResultIndex : 3965 résultats · 3861 paires · fenêtre ±5 j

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
  30 – 45 %         8   trop peu
  55 – 70 %         8   trop peu

  origine (pour mémoire) — 0 observation(s)

==============================================================================
KALSHI
==============================================================================

  HORS ÉCHANTILLON (décisif) — 48 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %        13   trop peu
  55 – 70 %        13   trop peu

  origine (pour mémoire) — 0 observation(s)

==============================================================================
→ rien de concluant hors échantillon. Laisser l'échantillon grossir.
==============================================================================

Rapport écrit dans pm_calibration_track.json

--- pm_observations ---
ResultIndex : 3965 résultats · 3861 paires · fenêtre ±5 j
6475 match(s) en contexte · 6225 avec courbe pinnacle
polymarket : 1,539,040 ticks lus · 248 observation(s)
kalshi : 826,443 ticks lus · 594 observation(s)

==========================================================================
TABLE CONSOLIDÉE — 842 observation(s)
==========================================================================
  avec résultat connu     : 76
  postérieures au gel     : 76
  avec prix pinnacle    : 796

  par marché (avec résultat) : kalshi 48 · polymarket 28

  par niveau (avec résultat) : challenger 76

  tranche de prix      n  dont après gel
  ----------------------------------------
  0 – 15 %             4               4
  15 – 30 %            6               6
  30 – 45 %           21              21
  45 – 55 %           14              14
  55 – 70 %           21              21
  70 – 85 %            6               6
  85 – 100 %           4               4

pm_observations.jsonl
  Les études lisent désormais ce fichier au lieu de reparcourir
  3,4 millions de ticks à chaque exécution.

--- kalshi_lead_track ---
HYPOTHÈSE GELÉE N°13 — Kalshi mène-t-il Pinnacle ? (gel 2026-09-05)
  horizon 45 min · seuil signal 1.0 pt · fourchette <= 2 pts
  590 observation(s) construite(s) · 37 nouvelle(s) · 37889 au journal kalshi_lead_obs.jsonl

```
