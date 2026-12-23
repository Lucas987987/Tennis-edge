# Études Polymarket/Kalshi — rapport du 2026-12-23

```
--- polymarket_leadlag ---
Polymarket : 5 partition(s), 201614 ticks lus, 71 match(s) avec série 'match'
  book_curves_live.jsonl: 57 courbes reconstruites | 2250 points | 1 partitions
Pinnacle   : 3 match(s) avec courbe exploitable

========================================================================
LEAD/LAG POLYMARKET vs PINNACLE — marché 'match'
3 match(s) · grille 5 min · variations, pas niveaux
========================================================================
  décalage |  corrélation | qui mène
------------------------------------------------------------------------
    -60min |       -0.015 | Polymarket devant
    -55min |       -0.015 | Polymarket devant
    -50min |       -0.012 | Polymarket devant
    -45min |       -0.159 | Polymarket devant
    -40min |       -0.096 | Polymarket devant
    -35min |       -0.021 | Polymarket devant
    -30min |       -0.001 | Polymarket devant
    -25min |       -0.031 | Polymarket devant
    -20min |       -0.011 | Polymarket devant
    -15min |       +0.083 | Polymarket devant
    -10min |       -0.010 | Polymarket devant
     -5min |       +0.049 | Polymarket devant
     +0min |       -0.073 | simultané
     +5min |       +0.194 | Pinnacle devant  <<<
    +10min |       -0.010 | Pinnacle devant
    +15min |       -0.007 | Pinnacle devant
    +20min |       -0.007 | Pinnacle devant
    +25min |       -0.007 | Pinnacle devant
    +30min |       -0.009 | Pinnacle devant
    +35min |       -0.009 | Pinnacle devant
    +40min |       -0.014 | Pinnacle devant
    +45min |       -0.012 | Pinnacle devant
    +50min |       +0.166 | Pinnacle devant
    +55min |       -0.030 | Pinnacle devant
    +60min |       -0.013 | Pinnacle devant

Maximum à +5 min (corrélation +0.194)
Seuil de bruit (95e centile sur 174 appariements factices) : +0.173
→ Le maximum dépasse la distribution nulle. Signal à confirmer
  sur davantage de matchs avant toute conclusion.
⚠️ |décalage| <= 5 min = pas de la grille. Les courbes pinnacle sont échantillonnées toutes les 5-10 min : un décalage
  de cet ordre est INDISCERNABLE de zéro, quelle que soit la corrélation.

Rapport écrit dans polymarket_leadlag_report.json

--- polymarket_studies ---
Source(s) : kalshi (5 partition(s))
  201614 ticks lus · 71 match(s) exploitables (fourchette max 10 pts)
Books      : 4 match(s), dont 3 avec pinnacle

==========================================================================
1. VALIDATION DU DÉVIGAGE — Shin(Pinnacle) vs marché de prédiction
==========================================================================
  n = 3 matchs (272 instants, grille 5 min)
  écart moyen Shin - marché      : +0.69 pts  IC95 [-0.10 ; +1.48]
  écart médian par match : +1.02 pts

  méthode          matchs  écart moyen                IC95
  --------------------------------------------------------
  Shin                  3       +0.69  [-0.10 ; +1.48]
  proportionnel         3       +0.61  [-0.19 ; +1.41]
  → plus proche de Polymarket : proportionnel (écart 0.61 contre 0.69 pt)
    mais la différence entre les deux est elle-même négligeable :
    sur cet échantillon, le choix de méthode ne change rien.

   tranche favori | matchs |  écart moyen |               IC95
  ------------------------------------------------------------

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
      confirme |         0 | trop peu
       infirme |         0 | trop peu
          muet |         0 | trop peu

  → pas encore assez d'écarts dans les deux groupes pour comparer.

==========================================================================
3. DIVERGENCE ≥ 5 PTS — qui a raison, le marché ou pinnacle ?
==========================================================================
  0 match(s) divergent(s) avec résultat connu — trop peu.
  Il en faut plusieurs centaines : compter quelques semaines.

Rapport écrit dans polymarket_studies_report.json

--- pm_calibration_track ---
ResultIndex : 5183 résultats · 5028 paires · fenêtre ±5 j

==============================================================================
HYPOTHÈSE GELÉE N°12 — calibration des marchés de prédiction
Gelée le 2026-08-24 · tranches et sens FIXÉS, non modifiables
==============================================================================
  30 – 45 % : sous-évaluée attendue   (+5,2 PM / +7,2 KX à la mesure)
  55 – 70 % : sur-évaluée attendue    (−2,8 PM / −4,7 KX)

==============================================================================
POLYMARKET
==============================================================================

  HORS ÉCHANTILLON (décisif) — 538 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %       128     38.2%     40.6%    +2.4  [  -5.7 ;  +11.1]
                        il faudrait ~1512 obs pour trancher à cet écart (1384 manquantes)
  55 – 70 %       126     61.7%     59.5%    -2.2  [ -10.9 ;   +6.0]
                        il faudrait ~1927 obs pour trancher à cet écart (1801 manquantes)

  origine (pour mémoire) — 348 observation(s)
  tranche           n   annoncé   observé    écart          IC95 écart
  --------------------------------------------------------------------
  30 – 45 %        95     37.5%     42.1%    +4.6  [  -4.8 ;  +14.6]
  55 – 70 %        97     62.3%     58.8%    -3.6  [ -13.5 ;   +5.7]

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
ResultIndex : 5183 résultats · 5028 paires · fenêtre ±5 j
6464 match(s) en contexte · 6262 avec courbe pinnacle
polymarket : 48,062,309 ticks lus · 3466 observation(s)
kalshi : 201,614 ticks lus · 6 observation(s)

==========================================================================
TABLE CONSOLIDÉE — 3472 observation(s)
==========================================================================
  avec résultat connu     : 886
  postérieures au gel     : 538
  avec prix pinnacle    : 3338

  par marché (avec résultat) : polymarket 886

  par niveau (avec résultat) : challenger 398 · wta 194 · atp 172 · grand_chelem 122

  tranche de prix      n  dont après gel
  ----------------------------------------
  0 – 15 %            28              17
  15 – 30 %          114              66
  30 – 45 %          223             128
  45 – 55 %          154             116
  55 – 70 %          223             126
  70 – 85 %          116              68
  85 – 100 %          28              17

pm_observations.jsonl
  Les études lisent désormais ce fichier au lieu de reparcourir
  3,4 millions de ticks à chaque exécution.

--- kalshi_lead_track ---
HYPOTHÈSE GELÉE N°13 — Kalshi mène-t-il Pinnacle ? (gel 2026-09-05)
  horizon 45 min · seuil signal 1.0 pt · fourchette <= 2 pts
  508 observation(s) construite(s) · 0 nouvelle(s) · 43973 au journal kalshi_lead_obs.jsonl

```
