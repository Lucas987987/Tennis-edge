# État du dernier run — Steam Pipeline

Run démarré `2026-11-20T11:35:12` · terminé `2026-12-13T14:31:46` (UTC)

**Verdict : 1 livrable(s) à vérifier**

| Livrable | Fichier | Lignes | Octets | État |
|---|---|---:|---:|---|
| Résultats match + set | `set_results.json` | 4421 | 438778 | ✅ OK |
| Pont résultats (études) | `resultats_derived.json` | 4627 | 1238154 | ✅ OK |
| Journal forward — match | `paper_trades_match.jsonl` | 348 | 188198 | ✅ OK |
| Journal forward — set 1 | `paper_trades_set1.jsonl` | 134 | 66311 | ✅ OK |
| Journal forward — set 2 | `paper_trades_set2.jsonl` | 0 | 0 | ⚠️ VIDE |
| Audit des moves (live) | `moves_detail.csv` | 46 | 8118 | ✅ OK |
| Audit des moves (historique) | `moves_detail_hist.csv` | 3868 | 656080 | ✅ OK |
| CLV réalisé du canal public | `canal_clv_detail.csv` | 876 | 142482 | ✅ OK |
| Journal du canal public | `canal_public_log.jsonl` | 847 | 440015 | ✅ OK |
| Courbes live reconstruites | `book_curves_live.jsonl` | 1949 | 12089020 | ✅ OK |


**Closings exploitables** : 99 % sur 3 jours (fenêtre t3 : 85 %, n=79) — référence 30 jours 93 % (t3 83 %). C'est le dénominateur du CLV : un match sans closing fiable ne valide ni ne réfute rien.
**Partitions** : 123 fichiers, 945.0 Mo — ⚠️ **vue partielle** (sparse-checkout : pm_ticks/kx_ticks absents de ce run). La taille réelle du dépôt est celle de la sentinelle ci-dessous, pas celle-ci.

✅ **Qualité de clôture (Q3)** : 6.9 % d'écarts > 3 % (182/2656), seuil 30.0 %
**CLV décomposé** : prime +2.26 % · dérive +2.46 % · part de la sélection 43.0 % (n=3415)
✅ **Études Polymarket** : 0 échec(s) · 2 avertissement(s) (info) (il y a 18.5h)
✅ **Taille du dépôt** : 1.26 Go (marge 2.74 Go)

Légende : ✅ produit pendant ce run · ⏳ présent mais non réécrit (le script n'a rien produit) · ⚠️ vide ou réduit à son en-tête · ❌ absent.
