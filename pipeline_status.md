# État du dernier run — Steam Pipeline

Run démarré `2026-11-20T11:35:12` · terminé `2026-12-19T06:19:11` (UTC)

**Verdict : 1 livrable(s) à vérifier**

| Livrable | Fichier | Lignes | Octets | État |
|---|---|---:|---:|---|
| Résultats match + set | `set_results.json` | 4661 | 500224 | ✅ OK |
| Pont résultats (études) | `resultats_derived.json` | 5183 | 1391195 | ✅ OK |
| Journal forward — match | `paper_trades_match.jsonl` | 351 | 189205 | ✅ OK |
| Journal forward — set 1 | `paper_trades_set1.jsonl` | 137 | 67842 | ✅ OK |
| Journal forward — set 2 | `paper_trades_set2.jsonl` | 0 | 0 | ⚠️ VIDE |
| Audit des moves (live) | `moves_detail.csv` | 17 | 3085 | ✅ OK |
| Audit des moves (historique) | `moves_detail_hist.csv` | 3868 | 656395 | ✅ OK |
| CLV réalisé du canal public | `canal_clv_detail.csv` | 883 | 143693 | ✅ OK |
| Journal du canal public | `canal_public_log.jsonl` | 871 | 452309 | ✅ OK |
| Courbes live reconstruites | `book_curves_live.jsonl` | 950 | 8243875 | ✅ OK |


**Closings exploitables** : 96 % sur 3 jours (fenêtre t3 : 93 %, n=55) — référence 30 jours 94 % (t3 84 %). C'est le dénominateur du CLV : un match sans closing fiable ne valide ni ne réfute rien.
**Partitions** : 118 fichiers, 933.3 Mo — ⚠️ **vue partielle** (sparse-checkout : pm_ticks/kx_ticks absents de ce run). La taille réelle du dépôt est celle de la sentinelle ci-dessous, pas celle-ci.

✅ **Qualité de clôture (Q3)** : 6.5 % d'écarts > 3 % (166/2553), seuil 30.0 %
**CLV décomposé** : prime +2.26 % · dérive +2.46 % · part de la sélection 43.0 % (n=3415)
✅ **Études Polymarket** : 0 échec(s) · 2 avertissement(s) (info) (il y a 19.6h)
✅ **Taille du dépôt** : 1.47 Go (marge 2.53 Go)

Légende : ✅ produit pendant ce run · ⏳ présent mais non réécrit (le script n'a rien produit) · ⚠️ vide ou réduit à son en-tête · ❌ absent.
