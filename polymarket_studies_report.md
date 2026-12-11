# Études Polymarket/Kalshi — rapport du 2026-12-11

```
--- polymarket_leadlag ---
Polymarket : 8 partition(s), 962010 ticks lus, 356 match(s) avec série 'match'
  book_curves_live.jsonl: 2653 courbes reconstruites | 286536 points | 4 partitions
Pinnacle   : 192 match(s) avec courbe exploitable

========================================================================
LEAD/LAG POLYMARKET vs PINNACLE — marché 'match'
185 match(s) · grille 5 min · variations, pas niveaux
========================================================================
  décalage |  corrélation | qui mène
------------------------------------------------------------------------
    -60min |       -0.011 | Polymarket devant
    -55min |       -0.005 | Polymarket devant
    -50min |       -0.002 | Polymarket devant
    -45min |       -0.005 | Polymarket devant
    -40min |       +0.002 | Polymarket devant
    -35min |       -0.007 | Polymarket devant
    -30min |       -0.005 | Polymarket devant
    -25min |       -0.004 | Polymarket devant
    -20min |       +0.002 | Polymarket devant
    -15min |       +0.008 | Polymarket devant
    -10min |       +0.014 | Polymarket devant
     -5min |       +0.040 | Polymarket devant  <<<
     +0min |       +0.040 | simultané
     +5min |       +0.016 | Pinnacle devant
    +10min |       +0.013 | Pinnacle devant
    +15min |       +0.000 | Pinnacle devant
    +20min |       +0.014 | Pinnacle devant
    +25min |       -0.007 | Pinnacle devant
    +30min |       +0.005 | Pinnacle devant
    +35min |       +0.003 | Pinnacle devant
    +40min |       +0.002 | Pinnacle devant
    +45min |       +0.005 | Pinnacle devant
    +50min |       -0.005 | Pinnacle devant
    +55min |       +0.008 | Pinnacle devant
    +60min |       +0.007 | Pinnacle devant

Maximum à -5 min (corrélation +0.040)
Seuil de bruit (95e centile sur 200 appariements factices) : +0.062
→ NON CONCLUANT : le maximum ne dépasse pas ce que produisent
  des paires de matchs sans rapport. Aucun lead/lag démontré.
⚠️ |décalage| <= 5 min = pas de la grille. Les courbes pinnacle sont échantillonnées toutes les 5-10 min : un décalage
  de cet ordre est INDISCERNABLE de zéro, quelle que soit la corrélation.

Rapport écrit dans polymarket_leadlag_report.json

--- polymarket_studies ---
Source(s) : kalshi (8 partition(s))
  962010 ticks lus · 355 match(s) exploitables (fourchette max 10 pts)
Books      : 202 match(s), dont 192 avec pinnacle

==========================================================================
1. VALIDATION DU DÉVIGAGE — Shin(Pinnacle) vs marché de prédiction
==========================================================================
  n = 191 matchs (22413 instants, grille 5 min)
  écart moyen Shin - marché      : -0.07 pts  IC95 [-0.19 ; +0.06]
  écart médian par match : -0.08 pts

  méthode          matchs  écart moyen                IC95
  --------------------------------------------------------
  Shin                191       -0.07  [-0.19 ; +0.06]
  proportionnel       191       -0.12  [-0.30 ; +0.07]
  → plus proche de Polymarket : Shin (écart 0.07 contre 0.12 pt)
    mais la différence entre les deux est elle-même négligeable :
    sur cet échantillon, le choix de méthode ne change rien.

   tranche favori | matchs |  écart moyen |               IC95
  ------------------------------------------------------------
           50-60% |    47 |       -0.02 | [ -0.36 ;  +0.32]
           60-70% |    67 |       -0.03 | [ -0.19 ;  +0.14]
           70-80% |    52 |       +0.09 | [ -0.25 ;  +0.44]
           80-90% |    38 |       -0.04 | [ -0.49 ;  +0.41]
             90%+ |     8 |       -0.33 | [ -0.92 ;  +0.26]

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
      confirme |         7 |      +20.0% |     +18.0% | [ +12.6 ;  +23.3]
       infirme |         0 | trop peu
          muet |         8 |      +12.4% |     +11.2% | [  +8.7 ;  +13.6]

  → pas encore assez d'écarts dans les deux groupes pour comparer.

==========================================================================
3. DIVERGENCE ≥ 5 PTS — qui a raison, le marché ou pinnacle ?
==========================================================================
  2 match(s) divergent(s) avec résultat connu — trop peu.
  Il en faut plusieurs centaines : compter quelques semaines.

Rapport écrit dans polymarket_studies_report.json

--- pm_calibration_track ---
ResultIndex : 4394 résultats · 4274 paires · fenêtre ±5 j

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

  HORS ÉCHANTILLON (décisif) — 2 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %         0   trop peu
  55 – 70 %         0   trop peu

  origine (pour mémoire) — 0 observation(s)

==============================================================================
→ rien de concluant hors échantillon. Laisser l'échantillon grossir.
==============================================================================

Rapport écrit dans pm_calibration_track.json

--- pm_observations ---
ResultIndex : 4394 résultats · 4274 paires · fenêtre ±5 j
6649 match(s) en contexte · 6423 avec courbe pinnacle
polymarket : 5,420,958 ticks lus · 134 observation(s)
kalshi : 962,010 ticks lus · 404 observation(s)

==========================================================================
TABLE CONSOLIDÉE — 538 observation(s)
==========================================================================
  avec résultat connu     : 4
  postérieures au gel     : 4
  avec prix pinnacle    : 508

  par marché (avec résultat) : kalshi 2 · polymarket 2

  par niveau (avec résultat) : challenger 4

  tranche de prix      n  dont après gel
  ----------------------------------------
  0 – 15 %             2               2
  15 – 30 %            0               0
  30 – 45 %            0               0
  45 – 55 %            0               0
  55 – 70 %            0               0
  70 – 85 %            0               0
  85 – 100 %           2               2

pm_observations.jsonl
  Les études lisent désormais ce fichier au lieu de reparcourir
  3,4 millions de ticks à chaque exécution.

--- kalshi_lead_track ---
HYPOTHÈSE GELÉE N°13 — Kalshi mène-t-il Pinnacle ? (gel 2026-09-05)
  horizon 45 min · seuil signal 1.0 pt · fourchette <= 2 pts
  909 observation(s) construite(s) · 438 nouvelle(s) · 41322 au journal kalshi_lead_obs.jsonl

```
