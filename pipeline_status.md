# État du dernier run — Steam Pipeline

Run démarré `2026-11-20T11:35:12` · terminé `2026-12-09T12:48:39` (UTC)

**Verdict : 1 livrable(s) à vérifier**

| Livrable | Fichier | Lignes | Octets | État |
|---|---|---:|---:|---|
| Résultats match + set | `set_results.json` | 4171 | 414269 | ✅ OK |
| Pont résultats (études) | `resultats_derived.json` | 4179 | 1116861 | ✅ OK |
| Journal forward — match | `paper_trades_match.jsonl` | 341 | 185413 | ✅ OK |
| Journal forward — set 1 | `paper_trades_set1.jsonl` | 132 | 65610 | ✅ OK |
| Journal forward — set 2 | `paper_trades_set2.jsonl` | 0 | 0 | ⚠️ VIDE |
| Audit des moves (live) | `moves_detail.csv` | 53 | 9445 | ✅ OK |
| Audit des moves (historique) | `moves_detail_hist.csv` | 3868 | 655911 | ✅ OK |
| CLV réalisé du canal public | `canal_clv_detail.csv` | 861 | 140093 | ✅ OK |
| Journal du canal public | `canal_public_log.jsonl` | 819 | 425576 | ✅ OK |
| Courbes live reconstruites | `book_curves_live.jsonl` | 3996 | 31065583 | ✅ OK |


**Closings exploitables** : 94 % sur 3 jours (fenêtre t3 : 82 %, n=173) — référence 30 jours 92 % (t3 82 %). C'est le dénominateur du CLV : un match sans closing fiable ne valide ni ne réfute rien.
**Partitions** : 123 fichiers, 951.6 Mo — ⚠️ **vue partielle** (sparse-checkout : pm_ticks/kx_ticks absents de ce run). La taille réelle du dépôt est celle de la sentinelle ci-dessous, pas celle-ci.

✅ **Qualité de clôture (Q3)** : 6.8 % d'écarts > 3 % (190/2787), seuil 30.0 %
**CLV décomposé** : prime +2.26 % · dérive +2.46 % · part de la sélection 43.0 % (n=3415)
✅ **Études Polymarket** : 0 échec(s) · 2 avertissement(s) (info) (il y a 21.0h)
✅ **Taille du dépôt** : 1.06 Go (marge 2.94 Go)

Légende : ✅ produit pendant ce run · ⏳ présent mais non réécrit (le script n'a rien produit) · ⚠️ vide ou réduit à son en-tête · ❌ absent.
