# Études Polymarket/Kalshi — rapport du 2026-12-16

```
--- polymarket_leadlag ---
Polymarket : 8 partition(s), 770570 ticks lus, 269 match(s) avec série 'match'
  book_curves_live.jsonl: 2444 courbes reconstruites | 224916 points | 4 partitions
Pinnacle   : 145 match(s) avec courbe exploitable

========================================================================
LEAD/LAG POLYMARKET vs PINNACLE — marché 'match'
142 match(s) · grille 5 min · variations, pas niveaux
========================================================================
  décalage |  corrélation | qui mène
------------------------------------------------------------------------
    -60min |       +0.004 | Polymarket devant
    -55min |       -0.015 | Polymarket devant
    -50min |       +0.001 | Polymarket devant
    -45min |       +0.018 | Polymarket devant
    -40min |       +0.008 | Polymarket devant
    -35min |       +0.004 | Polymarket devant
    -30min |       -0.002 | Polymarket devant
    -25min |       +0.027 | Polymarket devant
    -20min |       +0.009 | Polymarket devant
    -15min |       -0.011 | Polymarket devant
    -10min |       +0.020 | Polymarket devant
     -5min |       +0.052 | Polymarket devant  <<<
     +0min |       +0.014 | simultané
     +5min |       +0.029 | Pinnacle devant
    +10min |       +0.012 | Pinnacle devant
    +15min |       +0.011 | Pinnacle devant
    +20min |       +0.027 | Pinnacle devant
    +25min |       +0.007 | Pinnacle devant
    +30min |       +0.017 | Pinnacle devant
    +35min |       +0.004 | Pinnacle devant
    +40min |       -0.019 | Pinnacle devant
    +45min |       +0.007 | Pinnacle devant
    +50min |       +0.011 | Pinnacle devant
    +55min |       +0.007 | Pinnacle devant
    +60min |       -0.014 | Pinnacle devant

Maximum à -5 min (corrélation +0.052)
Seuil de bruit (95e centile sur 200 appariements factices) : +0.071
→ NON CONCLUANT : le maximum ne dépasse pas ce que produisent
  des paires de matchs sans rapport. Aucun lead/lag démontré.
⚠️ |décalage| <= 5 min = pas de la grille. Les courbes pinnacle sont échantillonnées toutes les 5-10 min : un décalage
  de cet ordre est INDISCERNABLE de zéro, quelle que soit la corrélation.

Rapport écrit dans polymarket_leadlag_report.json

--- polymarket_studies ---
Source(s) : kalshi (8 partition(s))
  770570 ticks lus · 268 match(s) exploitables (fourchette max 10 pts)
Books      : 156 match(s), dont 145 avec pinnacle

==========================================================================
1. VALIDATION DU DÉVIGAGE — Shin(Pinnacle) vs marché de prédiction
==========================================================================
  n = 145 matchs (15496 instants, grille 5 min)
  écart moyen Shin - marché      : -0.10 pts  IC95 [-0.23 ; +0.03]
  écart médian par match : -0.04 pts

  méthode          matchs  écart moyen                IC95
  --------------------------------------------------------
  Shin                145       -0.10  [-0.23 ; +0.03]
  proportionnel       145       -0.24  [-0.48 ; +0.00]
  → plus proche de Polymarket : Shin (écart 0.10 contre 0.24 pt)

   tranche favori | matchs |  écart moyen |               IC95
  ------------------------------------------------------------
           50-60% |    36 |       -0.17 | [ -0.45 ;  +0.11]
           60-70% |    40 |       -0.11 | [ -0.48 ;  +0.26]
           70-80% |    34 |       -0.01 | [ -0.31 ;  +0.29]
           80-90% |    39 |       +0.11 | [ -0.18 ;  +0.39]
             90%+ |    19 |       -0.40 | [ -0.81 ;  -0.00]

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
      confirme |        15 |       +0.0% |      +3.0% | [  -1.2 ;   +7.3]
       infirme |         0 | trop peu
          muet |         6 |       +0.0% |      +4.1% | [  -1.6 ;   +9.8]

  → pas encore assez d'écarts dans les deux groupes pour comparer.

==========================================================================
3. DIVERGENCE ≥ 5 PTS — qui a raison, le marché ou pinnacle ?
==========================================================================
  1 match(s) divergent(s) avec résultat connu — trop peu.
  Il en faut plusieurs centaines : compter quelques semaines.

Rapport écrit dans polymarket_studies_report.json

--- pm_calibration_track ---
ResultIndex : 4846 résultats · 4704 paires · fenêtre ±5 j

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
ResultIndex : 4846 résultats · 4704 paires · fenêtre ±5 j
6671 match(s) en contexte · 6415 avec courbe pinnacle
polymarket : 7,275,665 ticks lus · 160 observation(s)
kalshi : 770,570 ticks lus · 314 observation(s)

==========================================================================
TABLE CONSOLIDÉE — 474 observation(s)
==========================================================================
  avec résultat connu     : 0
  postérieures au gel     : 0
  avec prix pinnacle    : 428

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
  838 observation(s) construite(s) · 621 nouvelle(s) · 43017 au journal kalshi_lead_obs.jsonl

```
