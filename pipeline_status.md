# État du dernier run — Steam Pipeline

Run démarré `2026-11-20T11:35:12` · terminé `2026-12-14T15:25:56` (UTC)

**Verdict : 1 livrable(s) à vérifier**

| Livrable | Fichier | Lignes | Octets | État |
|---|---|---:|---:|---|
| Résultats match + set | `set_results.json` | 4471 | 443809 | ✅ OK |
| Pont résultats (études) | `resultats_derived.json` | 4750 | 1271323 | ✅ OK |
| Journal forward — match | `paper_trades_match.jsonl` | 350 | 188888 | ✅ OK |
| Journal forward — set 1 | `paper_trades_set1.jsonl` | 136 | 67347 | ✅ OK |
| Journal forward — set 2 | `paper_trades_set2.jsonl` | 0 | 0 | ⚠️ VIDE |
| Audit des moves (live) | `moves_detail.csv` | 53 | 9392 | ✅ OK |
| Audit des moves (historique) | `moves_detail_hist.csv` | 3868 | 656100 | ✅ OK |
| CLV réalisé du canal public | `canal_clv_detail.csv` | 879 | 143029 | ✅ OK |
| Journal du canal public | `canal_public_log.jsonl` | 862 | 447677 | ✅ OK |
| Courbes live reconstruites | `book_curves_live.jsonl` | 2318 | 14474307 | ✅ OK |


**Closings exploitables** : 89 % sur 3 jours (fenêtre t3 : 75 %, n=89) — référence 30 jours 93 % (t3 82 %). C'est le dénominateur du CLV : un match sans closing fiable ne valide ni ne réfute rien.
**Partitions** : 126 fichiers, 946.0 Mo — ⚠️ **vue partielle** (sparse-checkout : pm_ticks/kx_ticks absents de ce run). La taille réelle du dépôt est celle de la sentinelle ci-dessous, pas celle-ci.

✅ **Qualité de clôture (Q3)** : 6.9 % d'écarts > 3 % (184/2656), seuil 30.0 %
**CLV décomposé** : prime +2.26 % · dérive +2.46 % · part de la sélection 43.0 % (n=3415)
✅ **Études Polymarket** : 0 échec(s) · 3 avertissement(s) (info) (il y a 20.0h)
✅ **Taille du dépôt** : 1.28 Go (marge 2.72 Go)

Légende : ✅ produit pendant ce run · ⏳ présent mais non réécrit (le script n'a rien produit) · ⚠️ vide ou réduit à son en-tête · ❌ absent.
