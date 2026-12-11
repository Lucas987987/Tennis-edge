# État du dernier run — Steam Pipeline

Run démarré `2026-11-20T11:35:12` · terminé `2026-12-11T16:19:22` (UTC)

**Verdict : 1 livrable(s) à vérifier**

| Livrable | Fichier | Lignes | Octets | État |
|---|---|---:|---:|---|
| Résultats match + set | `set_results.json` | 4303 | 427264 | ✅ OK |
| Pont résultats (études) | `resultats_derived.json` | 4393 | 1175029 | ✅ OK |
| Journal forward — match | `paper_trades_match.jsonl` | 345 | 187315 | ✅ OK |
| Journal forward — set 1 | `paper_trades_set1.jsonl` | 132 | 65610 | ✅ OK |
| Journal forward — set 2 | `paper_trades_set2.jsonl` | 0 | 0 | ⚠️ VIDE |
| Audit des moves (live) | `moves_detail.csv` | 49 | 8828 | ✅ OK |
| Audit des moves (historique) | `moves_detail_hist.csv` | 3868 | 655911 | ✅ OK |
| CLV réalisé du canal public | `canal_clv_detail.csv` | 867 | 141015 | ✅ OK |
| Journal du canal public | `canal_public_log.jsonl` | 829 | 430761 | ✅ OK |
| Courbes live reconstruites | `book_curves_live.jsonl` | 2604 | 21930115 | ✅ OK |


**Closings exploitables** : 95 % sur 3 jours (fenêtre t3 : 86 %, n=106) — référence 30 jours 93 % (t3 84 %). C'est le dénominateur du CLV : un match sans closing fiable ne valide ni ne réfute rien.
**Partitions** : 123 fichiers, 948.2 Mo — ⚠️ **vue partielle** (sparse-checkout : pm_ticks/kx_ticks absents de ce run). La taille réelle du dépôt est celle de la sentinelle ci-dessous, pas celle-ci.

✅ **Qualité de clôture (Q3)** : 6.9 % d'écarts > 3 % (190/2749), seuil 30.0 %
**CLV décomposé** : prime +2.26 % · dérive +2.46 % · part de la sélection 43.0 % (n=3415)
✅ **Études Polymarket** : 0 échec(s) · 2 avertissement(s) (info) (il y a 20.3h)
✅ **Taille du dépôt** : 1.23 Go (marge 2.77 Go)

Légende : ✅ produit pendant ce run · ⏳ présent mais non réécrit (le script n'a rien produit) · ⚠️ vide ou réduit à son en-tête · ❌ absent.
