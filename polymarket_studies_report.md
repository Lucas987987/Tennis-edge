# Études Polymarket/Kalshi — rapport du 2026-12-08

```
--- polymarket_leadlag ---
Polymarket : 8 partition(s), 994739 ticks lus, 381 match(s) avec série 'match'
  book_curves_live.jsonl: 3701 courbes reconstruites | 356665 points | 4 partitions
Pinnacle   : 340 match(s) avec courbe exploitable

========================================================================
LEAD/LAG POLYMARKET vs PINNACLE — marché 'match'
323 match(s) · grille 5 min · variations, pas niveaux
========================================================================
  décalage |  corrélation | qui mène
------------------------------------------------------------------------
    -60min |       +0.001 | Polymarket devant
    -55min |       -0.009 | Polymarket devant
    -50min |       -0.003 | Polymarket devant
    -45min |       +0.014 | Polymarket devant
    -40min |       +0.004 | Polymarket devant
    -35min |       -0.004 | Polymarket devant
    -30min |       -0.012 | Polymarket devant
    -25min |       -0.002 | Polymarket devant
    -20min |       -0.009 | Polymarket devant
    -15min |       +0.005 | Polymarket devant
    -10min |       +0.018 | Polymarket devant
     -5min |       +0.048 | Polymarket devant
     +0min |       +0.055 | simultané  <<<
     +5min |       +0.026 | Pinnacle devant
    +10min |       +0.010 | Pinnacle devant
    +15min |       +0.003 | Pinnacle devant
    +20min |       -0.003 | Pinnacle devant
    +25min |       +0.012 | Pinnacle devant
    +30min |       +0.009 | Pinnacle devant
    +35min |       -0.000 | Pinnacle devant
    +40min |       -0.002 | Pinnacle devant
    +45min |       +0.003 | Pinnacle devant
    +50min |       -0.004 | Pinnacle devant
    +55min |       -0.002 | Pinnacle devant
    +60min |       +0.001 | Pinnacle devant

Maximum à +0 min (corrélation +0.055)
Seuil de bruit (95e centile sur 200 appariements factices) : +0.065
→ NON CONCLUANT : le maximum ne dépasse pas ce que produisent
  des paires de matchs sans rapport. Aucun lead/lag démontré.
⚠️ |décalage| <= 5 min = pas de la grille. Les courbes pinnacle sont échantillonnées toutes les 5-10 min : un décalage
  de cet ordre est INDISCERNABLE de zéro, quelle que soit la corrélation.

Rapport écrit dans polymarket_leadlag_report.json

--- polymarket_studies ---
Source(s) : kalshi (8 partition(s))
  994739 ticks lus · 381 match(s) exploitables (fourchette max 10 pts)
Books      : 362 match(s), dont 340 avec pinnacle

==========================================================================
1. VALIDATION DU DÉVIGAGE — Shin(Pinnacle) vs marché de prédiction
==========================================================================
  n = 335 matchs (36359 instants, grille 5 min)
  écart moyen Shin - marché      : -0.02 pts  IC95 [-0.10 ; +0.06]
  écart médian par match : -0.07 pts

  méthode          matchs  écart moyen                IC95
  --------------------------------------------------------
  Shin                335       -0.02  [-0.10 ; +0.06]
  proportionnel       335       -0.15  [-0.30 ; +0.00]
  → plus proche de Polymarket : Shin (écart 0.02 contre 0.15 pt)

   tranche favori | matchs |  écart moyen |               IC95
  ------------------------------------------------------------
           50-60% |    77 |       +0.17 | [ -0.18 ;  +0.53]
           60-70% |   115 |       -0.06 | [ -0.29 ;  +0.17]
           70-80% |    96 |       -0.14 | [ -0.57 ;  +0.29]
           80-90% |    69 |       -0.17 | [ -0.56 ;  +0.22]
             90%+ |    33 |       +0.46 | [ -0.15 ;  +1.07]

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
      confirme |        18 |      +16.4% |     +16.9% | [ +11.8 ;  +22.0]
       infirme |         0 | trop peu
          muet |        24 |      +11.8% |     +14.0% | [ +10.3 ;  +17.7]

  → pas encore assez d'écarts dans les deux groupes pour comparer.

==========================================================================
3. DIVERGENCE ≥ 5 PTS — qui a raison, le marché ou pinnacle ?
==========================================================================
  1 match(s) divergent(s) avec résultat connu — trop peu.
  Il en faut plusieurs centaines : compter quelques semaines.

Rapport écrit dans polymarket_studies_report.json

--- pm_calibration_track ---
ResultIndex : 4073 résultats · 3967 paires · fenêtre ±5 j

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

  HORS ÉCHANTILLON (décisif) — 12 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %         3   trop peu
  55 – 70 %         3   trop peu

  origine (pour mémoire) — 0 observation(s)

==============================================================================
→ rien de concluant hors échantillon. Laisser l'échantillon grossir.
==============================================================================

Rapport écrit dans pm_calibration_track.json

--- pm_observations ---
ResultIndex : 4073 résultats · 3967 paires · fenêtre ±5 j
6758 match(s) en contexte · 6487 avec courbe pinnacle
polymarket : 3,794,561 ticks lus · 256 observation(s)
kalshi : 994,739 ticks lus · 708 observation(s)

==========================================================================
TABLE CONSOLIDÉE — 964 observation(s)
==========================================================================
  avec résultat connu     : 14
  postérieures au gel     : 14
  avec prix pinnacle    : 902

  par marché (avec résultat) : kalshi 12 · polymarket 2

  par niveau (avec résultat) : challenger 14

  tranche de prix      n  dont après gel
  ----------------------------------------
  0 – 15 %             1               1
  15 – 30 %            1               1
  30 – 45 %            3               3
  45 – 55 %            4               4
  55 – 70 %            3               3
  70 – 85 %            1               1
  85 – 100 %           1               1

pm_observations.jsonl
  Les études lisent désormais ce fichier au lieu de reparcourir
  3,4 millions de ticks à chaque exécution.

--- kalshi_lead_track ---
HYPOTHÈSE GELÉE N°13 — Kalshi mène-t-il Pinnacle ? (gel 2026-09-05)
  horizon 45 min · seuil signal 1.0 pt · fourchette <= 2 pts
  972 observation(s) construite(s) · 763 nouvelle(s) · 40011 au journal kalshi_lead_obs.jsonl

```
