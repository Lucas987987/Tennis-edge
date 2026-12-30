# Études Polymarket/Kalshi — rapport du 2026-12-30

```
--- polymarket_leadlag ---
Polymarket : 117 partition(s), 48062309 ticks lus, 3121 match(s) avec série 'match'
  book_curves_live.jsonl: 0 courbes reconstruites | 0 points | 0 partitions
Pinnacle   : 0 match(s) avec courbe exploitable

❌ aucun match commun entre les ticks Polymarket et les courbes.

--- polymarket_studies ---
Source(s) : polymarket (117 partition(s))
  48062309 ticks lus · 3113 match(s) exploitables (fourchette max 10 pts)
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
PMSTUDY_FAIL: pm_observations.py EN ÉCHEC (code 124)

--- kalshi_lead_track ---
HYPOTHÈSE GELÉE N°13 — Kalshi mène-t-il Pinnacle ? (gel 2026-09-05)
  horizon 45 min · seuil signal 1.0 pt · fourchette <= 2 pts
  ⚠️ aucune partition Kalshi (parts/kx_ticks_*.jsonl*).
  aucune observation exploitable ce run.

```
