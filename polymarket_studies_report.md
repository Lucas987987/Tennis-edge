# Études Polymarket/Kalshi — rapport du 2026-12-17

```
--- polymarket_leadlag ---
Polymarket : 8 partition(s), 748128 ticks lus, 255 match(s) avec série 'match'
  book_curves_live.jsonl: 1986 courbes reconstruites | 229144 points | 4 partitions
Pinnacle   : 125 match(s) avec courbe exploitable

========================================================================
LEAD/LAG POLYMARKET vs PINNACLE — marché 'match'
124 match(s) · grille 5 min · variations, pas niveaux
========================================================================
  décalage |  corrélation | qui mène
------------------------------------------------------------------------
    -60min |       -0.016 | Polymarket devant
    -55min |       -0.014 | Polymarket devant
    -50min |       -0.004 | Polymarket devant
    -45min |       +0.022 | Polymarket devant
    -40min |       -0.006 | Polymarket devant
    -35min |       -0.011 | Polymarket devant
    -30min |       +0.005 | Polymarket devant
    -25min |       +0.010 | Polymarket devant
    -20min |       +0.008 | Polymarket devant
    -15min |       -0.008 | Polymarket devant
    -10min |       +0.033 | Polymarket devant
     -5min |       +0.050 | Polymarket devant  <<<
     +0min |       +0.012 | simultané
     +5min |       +0.022 | Pinnacle devant
    +10min |       +0.011 | Pinnacle devant
    +15min |       +0.012 | Pinnacle devant
    +20min |       +0.012 | Pinnacle devant
    +25min |       +0.032 | Pinnacle devant
    +30min |       +0.007 | Pinnacle devant
    +35min |       +0.010 | Pinnacle devant
    +40min |       +0.004 | Pinnacle devant
    +45min |       +0.003 | Pinnacle devant
    +50min |       +0.000 | Pinnacle devant
    +55min |       -0.007 | Pinnacle devant
    +60min |       -0.024 | Pinnacle devant

Maximum à -5 min (corrélation +0.050)
Seuil de bruit (95e centile sur 200 appariements factices) : +0.071
→ NON CONCLUANT : le maximum ne dépasse pas ce que produisent
  des paires de matchs sans rapport. Aucun lead/lag démontré.
⚠️ |décalage| <= 5 min = pas de la grille. Les courbes pinnacle sont échantillonnées toutes les 5-10 min : un décalage
  de cet ordre est INDISCERNABLE de zéro, quelle que soit la corrélation.

Rapport écrit dans polymarket_leadlag_report.json

--- polymarket_studies ---
Source(s) : kalshi (8 partition(s))
  748128 ticks lus · 255 match(s) exploitables (fourchette max 10 pts)
Books      : 131 match(s), dont 125 avec pinnacle

==========================================================================
1. VALIDATION DU DÉVIGAGE — Shin(Pinnacle) vs marché de prédiction
==========================================================================
  n = 125 matchs (16102 instants, grille 5 min)
  écart moyen Shin - marché      : -0.09 pts  IC95 [-0.21 ; +0.03]
  écart médian par match : -0.11 pts

  méthode          matchs  écart moyen                IC95
  --------------------------------------------------------
  Shin                125       -0.09  [-0.21 ; +0.03]
  proportionnel       125       -0.18  [-0.42 ; +0.05]
  → plus proche de Polymarket : Shin (écart 0.09 contre 0.18 pt)
    mais la différence entre les deux est elle-même négligeable :
    sur cet échantillon, le choix de méthode ne change rien.

   tranche favori | matchs |  écart moyen |               IC95
  ------------------------------------------------------------
           50-60% |    29 |       -0.33 | [ -0.60 ;  -0.06]
           60-70% |    37 |       -0.25 | [ -0.56 ;  +0.05]
           70-80% |    31 |       -0.07 | [ -0.28 ;  +0.14]
           80-90% |    30 |       +0.19 | [ -0.08 ;  +0.45]
             90%+ |    15 |       -0.10 | [ -0.46 ;  +0.27]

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
      confirme |        14 |       +0.0% |      +3.3% | [  -1.3 ;   +7.8]
       infirme |         0 | trop peu
          muet |         2 | trop peu

  → pas encore assez d'écarts dans les deux groupes pour comparer.

==========================================================================
3. DIVERGENCE ≥ 5 PTS — qui a raison, le marché ou pinnacle ?
==========================================================================
  2 match(s) divergent(s) avec résultat connu — trop peu.
  Il en faut plusieurs centaines : compter quelques semaines.

Rapport écrit dans polymarket_studies_report.json

--- pm_calibration_track ---
ResultIndex : 5082 résultats · 4932 paires · fenêtre ±5 j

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
ResultIndex : 5082 résultats · 4932 paires · fenêtre ±5 j
6613 match(s) en contexte · 6394 avec courbe pinnacle
polymarket : 6,279,425 ticks lus · 102 observation(s)
kalshi : 748,128 ticks lus · 264 observation(s)

==========================================================================
TABLE CONSOLIDÉE — 366 observation(s)
==========================================================================
  avec résultat connu     : 4
  postérieures au gel     : 4
  avec prix pinnacle    : 344

  par marché (avec résultat) : kalshi 2 · polymarket 2

  par niveau (avec résultat) : challenger 4

  tranche de prix      n  dont après gel
  ----------------------------------------
  0 – 15 %             1               1
  15 – 30 %            1               1
  30 – 45 %            0               0
  45 – 55 %            0               0
  55 – 70 %            0               0
  70 – 85 %            2               2
  85 – 100 %           0               0

pm_observations.jsonl
  Les études lisent désormais ce fichier au lieu de reparcourir
  3,4 millions de ticks à chaque exécution.

--- kalshi_lead_track ---
HYPOTHÈSE GELÉE N°13 — Kalshi mène-t-il Pinnacle ? (gel 2026-09-05)
  horizon 45 min · seuil signal 1.0 pt · fourchette <= 2 pts
  1124 observation(s) construite(s) · 130 nouvelle(s) · 43480 au journal kalshi_lead_obs.jsonl

```
