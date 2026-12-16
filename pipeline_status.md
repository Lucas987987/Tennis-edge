# État du dernier run — Steam Pipeline

Run démarré `2026-11-20T11:35:12` · terminé `2026-12-16T12:46:53` (UTC)

**Verdict : 1 livrable(s) à vérifier**

| Livrable | Fichier | Lignes | Octets | État |
|---|---|---:|---:|---|
| Résultats match + set | `set_results.json` | 4568 | 453618 | ✅ OK |
| Pont résultats (études) | `resultats_derived.json` | 4939 | 1323884 | ✅ OK |
| Journal forward — match | `paper_trades_match.jsonl` | 350 | 188888 | ✅ OK |
| Journal forward — set 1 | `paper_trades_set1.jsonl` | 136 | 67347 | ✅ OK |
| Journal forward — set 2 | `paper_trades_set2.jsonl` | 0 | 0 | ⚠️ VIDE |
| Audit des moves (live) | `moves_detail.csv` | 48 | 8634 | ✅ OK |
| Audit des moves (historique) | `moves_detail_hist.csv` | 3868 | 656221 | ✅ OK |
| CLV réalisé du canal public | `canal_clv_detail.csv` | 882 | 143534 | ✅ OK |
| Journal du canal public | `canal_public_log.jsonl` | 867 | 450311 | ✅ OK |
| Courbes live reconstruites | `book_curves_live.jsonl` | 2563 | 19817239 | ✅ OK |


**Closings exploitables** : 93 % sur 3 jours (fenêtre t3 : 82 %, n=112) — référence 30 jours 94 % (t3 84 %). C'est le dénominateur du CLV : un match sans closing fiable ne valide ni ne réfute rien.
**Partitions** : 126 fichiers, 948.1 Mo — ⚠️ **vue partielle** (sparse-checkout : pm_ticks/kx_ticks absents de ce run). La taille réelle du dépôt est celle de la sentinelle ci-dessous, pas celle-ci.

✅ **Qualité de clôture (Q3)** : 6.7 % d'écarts > 3 % (178/2647), seuil 30.0 %
**CLV décomposé** : prime +2.26 % · dérive +2.46 % · part de la sélection 43.0 % (n=3415)
✅ **Études Polymarket** : 0 échec(s) · 2 avertissement(s) (info) (il y a 12.1h)
✅ **Taille du dépôt** : 1.39 Go (marge 2.61 Go)

Légende : ✅ produit pendant ce run · ⏳ présent mais non réécrit (le script n'a rien produit) · ⚠️ vide ou réduit à son en-tête · ❌ absent.
