# Études Polymarket/Kalshi — rapport du 2026-12-12

```
--- polymarket_leadlag ---
Polymarket : 8 partition(s), 925444 ticks lus, 345 match(s) avec série 'match'
  book_curves_live.jsonl: 1794 courbes reconstruites | 191826 points | 4 partitions
Pinnacle   : 105 match(s) avec courbe exploitable

========================================================================
LEAD/LAG POLYMARKET vs PINNACLE — marché 'match'
104 match(s) · grille 5 min · variations, pas niveaux
========================================================================
  décalage |  corrélation | qui mène
------------------------------------------------------------------------
    -60min |       -0.001 | Polymarket devant
    -55min |       -0.009 | Polymarket devant
    -50min |       -0.001 | Polymarket devant
    -45min |       -0.009 | Polymarket devant
    -40min |       +0.010 | Polymarket devant
    -35min |       +0.003 | Polymarket devant
    -30min |       -0.009 | Polymarket devant
    -25min |       +0.001 | Polymarket devant
    -20min |       +0.013 | Polymarket devant
    -15min |       +0.000 | Polymarket devant
    -10min |       +0.014 | Polymarket devant
     -5min |       +0.050 | Polymarket devant
     +0min |       +0.054 | simultané  <<<
     +5min |       +0.019 | Pinnacle devant
    +10min |       +0.024 | Pinnacle devant
    +15min |       +0.008 | Pinnacle devant
    +20min |       +0.002 | Pinnacle devant
    +25min |       +0.010 | Pinnacle devant
    +30min |       -0.001 | Pinnacle devant
    +35min |       +0.010 | Pinnacle devant
    +40min |       +0.013 | Pinnacle devant
    +45min |       -0.006 | Pinnacle devant
    +50min |       -0.002 | Pinnacle devant
    +55min |       +0.010 | Pinnacle devant
    +60min |       +0.015 | Pinnacle devant

Maximum à +0 min (corrélation +0.054)
Seuil de bruit (95e centile sur 200 appariements factices) : +0.063
→ NON CONCLUANT : le maximum ne dépasse pas ce que produisent
  des paires de matchs sans rapport. Aucun lead/lag démontré.
⚠️ |décalage| <= 5 min = pas de la grille. Les courbes pinnacle sont échantillonnées toutes les 5-10 min : un décalage
  de cet ordre est INDISCERNABLE de zéro, quelle que soit la corrélation.

Rapport écrit dans polymarket_leadlag_report.json

--- polymarket_studies ---
Source(s) : kalshi (8 partition(s))
  925444 ticks lus · 344 match(s) exploitables (fourchette max 10 pts)
Books      : 119 match(s), dont 105 avec pinnacle

==========================================================================
1. VALIDATION DU DÉVIGAGE — Shin(Pinnacle) vs marché de prédiction
==========================================================================
  n = 104 matchs (13618 instants, grille 5 min)
  écart moyen Shin - marché      : -0.14 pts  IC95 [-0.27 ; -0.01]
  écart médian par match : -0.14 pts

  méthode          matchs  écart moyen                IC95
  --------------------------------------------------------
  Shin                104       -0.14  [-0.27 ; -0.01]
  proportionnel       104       -0.25  [-0.47 ; -0.02]
  → plus proche de Polymarket : Shin (écart 0.14 contre 0.25 pt)

   tranche favori | matchs |  écart moyen |               IC95
  ------------------------------------------------------------
           50-60% |    29 |       -0.45 | [ -0.97 ;  +0.07]
           60-70% |    36 |       -0.22 | [ -0.47 ;  +0.03]
           70-80% |    30 |       -0.06 | [ -0.31 ;  +0.20]
           80-90% |    18 |       -0.25 | [ -0.52 ;  +0.03]

  → biais détectable (-0.14 pts) mais SOUS le seuil de matérialité
    de 0.5 pt. Statistiquement réel, pratiquement sans effet :
    aucune décision du projet ne change pour un tel décalage.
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
      confirme |         8 |      +16.0% |     +14.4% | [  +9.0 ;  +19.8]
       infirme |         0 | trop peu
          muet |         4 | trop peu

  → pas encore assez d'écarts dans les deux groupes pour comparer.

==========================================================================
3. DIVERGENCE ≥ 5 PTS — qui a raison, le marché ou pinnacle ?
==========================================================================
  0 match(s) divergent(s) avec résultat connu — trop peu.
  Il en faut plusieurs centaines : compter quelques semaines.

Rapport écrit dans polymarket_studies_report.json

--- pm_calibration_track ---
ResultIndex : 4534 résultats · 4408 paires · fenêtre ±5 j

==============================================================================
HYPOTHÈSE GELÉE N°12 — calibration des marchés de prédiction
Gelée le 2026-08-24 · tranches et sens FIXÉS, non modifiables
==============================================================================
  30 – 45 % : sous-évaluée attendue   (+5,2 PM / +7,2 KX à la mesure)
  55 – 70 % : sur-évaluée attendue    (−2,8 PM / −4,7 KX)

==============================================================================
POLYMARKET
==============================================================================

  HORS ÉCHANTILLON (décisif) — 24 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %         8   trop peu
  55 – 70 %         8   trop peu

  origine (pour mémoire) — 0 observation(s)

==============================================================================
KALSHI
==============================================================================

  HORS ÉCHANTILLON (décisif) — 4 observation(s)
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
ResultIndex : 4534 résultats · 4408 paires · fenêtre ±5 j
6600 match(s) en contexte · 6361 avec courbe pinnacle
polymarket : 5,951,422 ticks lus · 138 observation(s)
kalshi : 925,444 ticks lus · 238 observation(s)

==========================================================================
TABLE CONSOLIDÉE — 376 observation(s)
==========================================================================
  avec résultat connu     : 28
  postérieures au gel     : 28
  avec prix pinnacle    : 318

  par marché (avec résultat) : polymarket 24 · kalshi 4

  par niveau (avec résultat) : challenger 28

  tranche de prix      n  dont après gel
  ----------------------------------------
  0 – 15 %             2               2
  15 – 30 %            4               4
  30 – 45 %            8               8
  45 – 55 %            0               0
  55 – 70 %            8               8
  70 – 85 %            4               4
  85 – 100 %           2               2

pm_observations.jsonl
  Les études lisent désormais ce fichier au lieu de reparcourir
  3,4 millions de ticks à chaque exécution.

--- kalshi_lead_track ---
HYPOTHÈSE GELÉE N°13 — Kalshi mène-t-il Pinnacle ? (gel 2026-09-05)
  horizon 45 min · seuil signal 1.0 pt · fourchette <= 2 pts
  430 observation(s) construite(s) · 203 nouvelle(s) · 41525 au journal kalshi_lead_obs.jsonl

```
