# État du dernier run — Steam Pipeline

Run démarré `2026-11-20T11:35:12` · terminé `2026-11-30T09:43:16` (UTC)

**Verdict : 1 livrable(s) à vérifier**

| Livrable | Fichier | Lignes | Octets | État |
|---|---|---:|---:|---|
| Résultats match + set | `set_results.json` | 4022 | 431732 | ✅ OK |
| Pont résultats (études) | `resultats_derived.json` | 3946 | 1053984 | ✅ OK |
| Journal forward — match | `paper_trades_match.jsonl` | 331 | 180679 | ✅ OK |
| Journal forward — set 1 | `paper_trades_set1.jsonl` | 126 | 62334 | ✅ OK |
| Journal forward — set 2 | `paper_trades_set2.jsonl` | 0 | 0 | ⚠️ VIDE |
| Audit des moves (live) | `moves_detail.csv` | 32 | 5749 | ✅ OK |
| Audit des moves (historique) | `moves_detail_hist.csv` | 3626 | 614081 | ✅ OK |
| CLV réalisé du canal public | `canal_clv_detail.csv` | 821 | 133280 | ✅ OK |
| Journal du canal public | `canal_public_log.jsonl` | 782 | 405121 | ✅ OK |
| Courbes live reconstruites | `book_curves_live.jsonl` | 2674 | 14543005 | ✅ OK |


**Closings exploitables** : 95 % sur 3 jours (fenêtre t3 : 86 %, n=94) — référence 30 jours 92 % (t3 84 %). C'est le dénominateur du CLV : un match sans closing fiable ne valide ni ne réfute rien.
**Partitions** : 113 fichiers, 903.0 Mo — ⚠️ **vue partielle** (sparse-checkout : pm_ticks/kx_ticks absents de ce run). La taille réelle du dépôt est celle de la sentinelle ci-dessous, pas celle-ci.

✅ **Qualité de clôture (Q3)** : 7.8 % d'écarts > 3 % (222/2841), seuil 30.0 %
**CLV décomposé** : prime +2.14 % · dérive +2.43 % · part de la sélection 42.6 % (n=3135)
✅ **Études Polymarket** : 0 échec(s) · 2 avertissement(s) (info) (il y a 20.0h)
✅ **Taille du dépôt** : 0.62 Go (marge 3.38 Go)

Légende : ✅ produit pendant ce run · ⏳ présent mais non réécrit (le script n'a rien produit) · ⚠️ vide ou réduit à son en-tête · ❌ absent.
