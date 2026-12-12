# État du dernier run — Steam Pipeline

Run démarré `2026-11-20T11:35:12` · terminé `2026-12-12T15:56:44` (UTC)

**Verdict : 1 livrable(s) à vérifier**

| Livrable | Fichier | Lignes | Octets | État |
|---|---|---:|---:|---|
| Résultats match + set | `set_results.json` | 4367 | 433549 | ✅ OK |
| Pont résultats (études) | `resultats_derived.json` | 4497 | 1203342 | ✅ OK |
| Journal forward — match | `paper_trades_match.jsonl` | 347 | 187900 | ✅ OK |
| Journal forward — set 1 | `paper_trades_set1.jsonl` | 133 | 65897 | ✅ OK |
| Journal forward — set 2 | `paper_trades_set2.jsonl` | 0 | 0 | ⚠️ VIDE |
| Audit des moves (live) | `moves_detail.csv` | 40 | 7154 | ✅ OK |
| Audit des moves (historique) | `moves_detail_hist.csv` | 3868 | 655986 | ✅ OK |
| CLV réalisé du canal public | `canal_clv_detail.csv` | 873 | 141960 | ✅ OK |
| Journal du canal public | `canal_public_log.jsonl` | 839 | 435935 | ✅ OK |
| Courbes live reconstruites | `book_curves_live.jsonl` | 1705 | 14617942 | ✅ OK |


**Closings exploitables** : 100 % sur 3 jours (fenêtre t3 : 87 %, n=75) — référence 30 jours 94 % (t3 83 %). C'est le dénominateur du CLV : un match sans closing fiable ne valide ni ne réfute rien.
**Partitions** : 123 fichiers, 945.6 Mo — ⚠️ **vue partielle** (sparse-checkout : pm_ticks/kx_ticks absents de ce run). La taille réelle du dépôt est celle de la sentinelle ci-dessous, pas celle-ci.

✅ **Qualité de clôture (Q3)** : 6.8 % d'écarts > 3 % (184/2694), seuil 30.0 %
**CLV décomposé** : prime +2.26 % · dérive +2.46 % · part de la sélection 43.0 % (n=3415)
✅ **Études Polymarket** : 0 échec(s) · 2 avertissement(s) (info) (il y a 18.7h)
✅ **Taille du dépôt** : 1.25 Go (marge 2.75 Go)

Légende : ✅ produit pendant ce run · ⏳ présent mais non réécrit (le script n'a rien produit) · ⚠️ vide ou réduit à son en-tête · ❌ absent.
