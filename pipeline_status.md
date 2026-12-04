# État du dernier run — Steam Pipeline

Run démarré `2026-11-20T11:35:12` · terminé `2026-12-04T02:32:15` (UTC)

**Verdict : 1 livrable(s) à vérifier**

| Livrable | Fichier | Lignes | Octets | État |
|---|---|---:|---:|---|
| Résultats match + set | `set_results.json` | 4033 | 432930 | ✅ OK |
| Pont résultats (études) | `resultats_derived.json` | 3965 | 1058844 | ✅ OK |
| Journal forward — match | `paper_trades_match.jsonl` | 336 | 183657 | ✅ OK |
| Journal forward — set 1 | `paper_trades_set1.jsonl` | 130 | 64749 | ✅ OK |
| Journal forward — set 2 | `paper_trades_set2.jsonl` | 0 | 0 | ⚠️ VIDE |
| Audit des moves (live) | `moves_detail.csv` | 22 | 3940 | ✅ OK |
| Audit des moves (historique) | `moves_detail_hist.csv` | 3733 | 632721 | ✅ OK |
| CLV réalisé du canal public | `canal_clv_detail.csv` | 844 | 137287 | ✅ OK |
| Journal du canal public | `canal_public_log.jsonl` | 796 | 413308 | ✅ OK |
| Courbes live reconstruites | `book_curves_live.jsonl` | 2285 | 16871096 | ✅ OK |


**Closings exploitables** : 92 % sur 3 jours (fenêtre t3 : 79 %, n=112) — référence 30 jours 92 % (t3 84 %). C'est le dénominateur du CLV : un match sans closing fiable ne valide ni ne réfute rien.
**Partitions** : 115 fichiers, 1013.7 Mo — ⚠️ **vue partielle** (sparse-checkout : pm_ticks/kx_ticks absents de ce run). La taille réelle du dépôt est celle de la sentinelle ci-dessous, pas celle-ci.

✅ **Qualité de clôture (Q3)** : 7.6 % d'écarts > 3 % (214/2832), seuil 30.0 %
**CLV décomposé** : prime +2.19 % · dérive +2.40 % · part de la sélection 42.8 % (n=3225)
✅ **Études Polymarket** : 0 échec(s) · 2 avertissement(s) (info) (il y a 22.4h)
✅ **Taille du dépôt** : 0.8 Go (marge 3.2 Go)

Légende : ✅ produit pendant ce run · ⏳ présent mais non réécrit (le script n'a rien produit) · ⚠️ vide ou réduit à son en-tête · ❌ absent.
