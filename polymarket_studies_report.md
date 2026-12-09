# Études Polymarket/Kalshi — rapport du 2026-12-09

```
--- polymarket_leadlag ---
Polymarket : 8 partition(s), 929618 ticks lus, 362 match(s) avec série 'match'
  book_curves_live.jsonl: 4081 courbes reconstruites | 415558 points | 4 partitions
Pinnacle   : 300 match(s) avec courbe exploitable

========================================================================
LEAD/LAG POLYMARKET vs PINNACLE — marché 'match'
283 match(s) · grille 5 min · variations, pas niveaux
========================================================================
  décalage |  corrélation | qui mène
------------------------------------------------------------------------
    -60min |       +0.005 | Polymarket devant
    -55min |       -0.008 | Polymarket devant
    -50min |       +0.000 | Polymarket devant
    -45min |       +0.014 | Polymarket devant
    -40min |       +0.001 | Polymarket devant
    -35min |       -0.001 | Polymarket devant
    -30min |       -0.012 | Polymarket devant
    -25min |       +0.000 | Polymarket devant
    -20min |       -0.001 | Polymarket devant
    -15min |       +0.006 | Polymarket devant
    -10min |       +0.019 | Polymarket devant
     -5min |       +0.057 | Polymarket devant  <<<
     +0min |       +0.044 | simultané
     +5min |       +0.015 | Pinnacle devant
    +10min |       +0.008 | Pinnacle devant
    +15min |       +0.005 | Pinnacle devant
    +20min |       +0.007 | Pinnacle devant
    +25min |       +0.006 | Pinnacle devant
    +30min |       +0.006 | Pinnacle devant
    +35min |       +0.005 | Pinnacle devant
    +40min |       +0.003 | Pinnacle devant
    +45min |       +0.002 | Pinnacle devant
    +50min |       -0.008 | Pinnacle devant
    +55min |       -0.004 | Pinnacle devant
    +60min |       -0.004 | Pinnacle devant

Maximum à -5 min (corrélation +0.057)
Seuil de bruit (95e centile sur 200 appariements factices) : +0.059
→ NON CONCLUANT : le maximum ne dépasse pas ce que produisent
  des paires de matchs sans rapport. Aucun lead/lag démontré.
⚠️ |décalage| <= 5 min = pas de la grille. Les courbes pinnacle sont échantillonnées toutes les 5-10 min : un décalage
  de cet ordre est INDISCERNABLE de zéro, quelle que soit la corrélation.

Rapport écrit dans polymarket_leadlag_report.json

--- polymarket_studies ---
Source(s) : kalshi (8 partition(s))
  929618 ticks lus · 361 match(s) exploitables (fourchette max 10 pts)
Books      : 326 match(s), dont 300 avec pinnacle

==========================================================================
1. VALIDATION DU DÉVIGAGE — Shin(Pinnacle) vs marché de prédiction
==========================================================================
  n = 295 matchs (31808 instants, grille 5 min)
  écart moyen Shin - marché      : -0.04 pts  IC95 [-0.13 ; +0.05]
  écart médian par match : -0.09 pts

  méthode          matchs  écart moyen                IC95
  --------------------------------------------------------
  Shin                295       -0.04  [-0.13 ; +0.05]
  proportionnel       295       -0.16  [-0.33 ; +0.00]
  → plus proche de Polymarket : Shin (écart 0.04 contre 0.16 pt)

   tranche favori | matchs |  écart moyen |               IC95
  ------------------------------------------------------------
           50-60% |    67 |       +0.15 | [ -0.25 ;  +0.54]
           60-70% |   100 |       +0.01 | [ -0.13 ;  +0.16]
           70-80% |    79 |       -0.09 | [ -0.47 ;  +0.30]
           80-90% |    58 |       +0.02 | [ -0.29 ;  +0.34]
             90%+ |    27 |       +0.18 | [ -0.11 ;  +0.47]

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
      confirme |        16 |      +17.4% |     +17.3% | [ +11.7 ;  +23.0]
       infirme |         0 | trop peu
          muet |        16 |       +9.8% |     +10.2% | [  +8.3 ;  +12.0]

  → pas encore assez d'écarts dans les deux groupes pour comparer.

==========================================================================
3. DIVERGENCE ≥ 5 PTS — qui a raison, le marché ou pinnacle ?
==========================================================================
  2 match(s) divergent(s) avec résultat connu — trop peu.
  Il en faut plusieurs centaines : compter quelques semaines.

Rapport écrit dans polymarket_studies_report.json

--- pm_calibration_track ---
ResultIndex : 4179 résultats · 4068 paires · fenêtre ±5 j

==============================================================================
HYPOTHÈSE GELÉE N°12 — calibration des marchés de prédiction
Gelée le 2026-08-24 · tranches et sens FIXÉS, non modifiables
==============================================================================
  30 – 45 % : sous-évaluée attendue   (+5,2 PM / +7,2 KX à la mesure)
  55 – 70 % : sur-évaluée attendue    (−2,8 PM / −4,7 KX)

==============================================================================
POLYMARKET
==============================================================================

  HORS ÉCHANTILLON (décisif) — 2 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %         0   trop peu
  55 – 70 %         0   trop peu

  origine (pour mémoire) — 0 observation(s)

==============================================================================
KALSHI
==============================================================================

  HORS ÉCHANTILLON (décisif) — 6 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %         2   trop peu
  55 – 70 %         2   trop peu

  origine (pour mémoire) — 0 observation(s)

==============================================================================
→ rien de concluant hors échantillon. Laisser l'échantillon grossir.
==============================================================================

Rapport écrit dans pm_calibration_track.json

--- pm_observations ---
ResultIndex : 4179 résultats · 4068 paires · fenêtre ±5 j
6793 match(s) en contexte · 6517 avec courbe pinnacle
polymarket : 4,768,267 ticks lus · 236 observation(s)
kalshi : 929,618 ticks lus · 640 observation(s)

==========================================================================
TABLE CONSOLIDÉE — 876 observation(s)
==========================================================================
  avec résultat connu     : 8
  postérieures au gel     : 8
  avec prix pinnacle    : 802

  par marché (avec résultat) : kalshi 6 · polymarket 2

  par niveau (avec résultat) : challenger 8

  tranche de prix      n  dont après gel
  ----------------------------------------
  0 – 15 %             0               0
  15 – 30 %            0               0
  30 – 45 %            2               2
  45 – 55 %            4               4
  55 – 70 %            2               2
  70 – 85 %            0               0
  85 – 100 %           0               0

pm_observations.jsonl
  Les études lisent désormais ce fichier au lieu de reparcourir
  3,4 millions de ticks à chaque exécution.

--- kalshi_lead_track ---
HYPOTHÈSE GELÉE N°13 — Kalshi mène-t-il Pinnacle ? (gel 2026-09-05)
  horizon 45 min · seuil signal 1.0 pt · fourchette <= 2 pts
  1368 observation(s) construite(s) · 531 nouvelle(s) · 40542 au journal kalshi_lead_obs.jsonl

```
