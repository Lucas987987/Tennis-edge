# Études Polymarket/Kalshi — rapport du 2026-12-25

```
--- polymarket_leadlag ---
Polymarket : 3 partition(s), 69924 ticks lus, 28 match(s) avec série 'match'
  book_curves_live.jsonl: 0 courbes reconstruites | 0 points | 0 partitions
Pinnacle   : 0 match(s) avec courbe exploitable

❌ aucun match commun entre les ticks Polymarket et les courbes.

--- polymarket_studies ---
Source(s) : kalshi (3 partition(s))
  69924 ticks lus · 28 match(s) exploitables (fourchette max 10 pts)
Books      : 0 match(s), dont 0 avec pinnacle

❌ aucun match commun entre les ticks et les courbes.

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
6460 match(s) en contexte · 6258 avec courbe pinnacle
polymarket : 48,062,309 ticks lus · 3460 observation(s)
kalshi : 69,924 ticks lus · 0 observation(s)

==========================================================================
TABLE CONSOLIDÉE — 3460 observation(s)
==========================================================================
  avec résultat connu     : 886
  postérieures au gel     : 538
  avec prix pinnacle    : 3326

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
  47 observation(s) construite(s) · 0 nouvelle(s) · 43973 au journal kalshi_lead_obs.jsonl

```
